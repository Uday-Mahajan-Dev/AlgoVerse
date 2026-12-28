import hashlib
import io
import logging
from typing import Any
import requests
from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)

BUCKET_NAME = "educator-documents"
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
SIGNED_URL_EXPIRY_SECONDS = 300  # 5 minutes


class SupabaseStorageService:
    @classmethod
    def _headers(cls) -> dict[str, str]:
        key = settings.SUPABASE_SERVICE_ROLE_KEY.strip()
        return {
            "Authorization": f"Bearer {key}",
            "apikey": key,
        }

    @classmethod
    def is_configured(cls) -> bool:
        return bool(settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY)

    @classmethod
    def ensure_bucket_exists(cls, bucket_name: str = BUCKET_NAME) -> bool:
        """Create the private storage bucket if it does not already exist."""
        if not cls.is_configured():
            logger.warning("Supabase storage not configured; skipping bucket creation check.")
            return False

        base_url = settings.SUPABASE_URL.rstrip("/")
        headers = cls._headers()

        # Check if bucket exists
        check_url = f"{base_url}/storage/v1/bucket/{bucket_name}"
        try:
            resp = requests.get(check_url, headers=headers, timeout=10)
            if resp.status_code == 200:
                return True
            if resp.status_code == 404:
                # Create private bucket
                create_url = f"{base_url}/storage/v1/bucket"
                payload = {
                    "id": bucket_name,
                    "name": bucket_name,
                    "public": False,
                }
                c_resp = requests.post(create_url, headers={"Content-Type": "application/json", **headers}, json=payload, timeout=10)
                if c_resp.status_code in (200, 201):
                    logger.info("Created private Supabase bucket '%s'", bucket_name)
                    return True
                else:
                    logger.error("Failed to create bucket '%s': HTTP %d %s", bucket_name, c_resp.status_code, c_resp.text)
                    return False
        except Exception as e:
            logger.error("Error ensuring Supabase bucket exists: %s", e)
            return False
        return False

    @classmethod
    def validate_and_process_document(
        cls,
        file_bytes: bytes,
        original_filename: str,
    ) -> tuple[bytes, str, str]:
        """
        Validates file size (max 5MB) and file format using magic bytes (JPEG, PNG, PDF only).
        Strips EXIF metadata from images with Pillow; keeps PDFs unchanged.
        Returns (clean_bytes, mime_type, sha256_hash).
        """
        # 1. Size check
        if len(file_bytes) > MAX_FILE_BYTES:
            raise ValueError(
                f"File size exceeds the 5 MB limit ({len(file_bytes) / (1024 * 1024):.2f} MB)."
            )

        if len(file_bytes) < 4:
            raise ValueError("File is empty or corrupted.")

        # 2. Magic byte check
        mime_type = None
        ext = ""

        # JPEG magic bytes: FF D8 FF
        if file_bytes.startswith(b"\xff\xd8\xff"):
            mime_type = "image/jpeg"
            ext = "jpg"
        # PNG magic bytes: 89 50 4E 47 0D 0A 1A 0A
        elif file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            mime_type = "image/png"
            ext = "png"
        # PDF magic bytes: 25 50 44 46 2D (%PDF-)
        elif file_bytes.startswith(b"%PDF-"):
            mime_type = "application/pdf"
            ext = "pdf"
        else:
            raise ValueError(
                "Invalid file format. Only JPEG, PNG, and PDF files are allowed. "
                "The file contents do not match supported document magic bytes."
            )

        # 3. Strip EXIF from images using Pillow; leave PDF unchanged
        clean_bytes = file_bytes
        if mime_type in ("image/jpeg", "image/png"):
            try:
                img = Image.open(io.BytesIO(file_bytes))
                # Create a new clean image copy with identical pixel data without EXIF metadata
                out_buf = io.BytesIO()
                # If image has an alpha channel and is saved as JPEG, convert to RGB
                format_name = "JPEG" if mime_type == "image/jpeg" else "PNG"
                if format_name == "JPEG" and img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                img.save(out_buf, format=format_name, quality=95)
                clean_bytes = out_buf.getvalue()
            except Exception as e:
                logger.warning("Could not strip EXIF using Pillow, using original bytes: %s", e)
                clean_bytes = file_bytes

        sha256 = hashlib.sha256(clean_bytes).hexdigest()
        return clean_bytes, mime_type, sha256

    @classmethod
    def upload_file(
        cls,
        storage_path: str,
        file_bytes: bytes,
        mime_type: str,
        bucket_name: str = BUCKET_NAME,
    ) -> bool:
        """Upload binary content to Supabase private bucket."""
        if not cls.is_configured():
            logger.warning("Supabase storage not configured; storing file reference locally.")
            return True

        base_url = settings.SUPABASE_URL.rstrip("/")
        headers = {
            "Content-Type": mime_type,
            "x-upsert": "true",
            **cls._headers(),
        }
        url = f"{base_url}/storage/v1/object/{bucket_name}/{storage_path}"
        try:
            resp = requests.post(url, headers=headers, data=file_bytes, timeout=20)
            if resp.status_code in (200, 201):
                return True
            logger.error("Supabase upload failed: HTTP %d %s", resp.status_code, resp.text)
            return False
        except Exception as e:
            logger.error("Supabase upload exception: %s", e)
            return False

    @classmethod
    def create_signed_url(
        cls,
        storage_path: str,
        expires_in: int = SIGNED_URL_EXPIRY_SECONDS,
        bucket_name: str = BUCKET_NAME,
    ) -> str:
        """Generate a temporary signed URL (5 minutes) for a private storage object."""
        if not cls.is_configured():
            # In test/mock mode without Supabase credentials
            return f"https://mock-storage.algoverse.internal/{bucket_name}/{storage_path}?expires_in={expires_in}"

        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/sign/{bucket_name}/{storage_path}"
        headers = {
            "Content-Type": "application/json",
            **cls._headers(),
        }
        try:
            resp = requests.post(url, headers=headers, json={"expiresIn": expires_in}, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                signed_path = data.get("signedURL")
                if signed_path:
                    if signed_path.startswith("http"):
                        return signed_path
                    return f"{base_url}/storage/v1{signed_path}"
            logger.error("Supabase signed URL generation failed: HTTP %d %s", resp.status_code, resp.text)
            raise RuntimeError(f"Failed to generate signed URL: HTTP {resp.status_code}")
        except Exception as e:
            logger.error("Supabase signed URL exception: %s", e)
            raise

    @classmethod
    def delete_file(
        cls,
        storage_path: str,
        bucket_name: str = BUCKET_NAME,
    ) -> bool:
        """Delete an object from Supabase private storage."""
        if not cls.is_configured():
            return True

        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/{bucket_name}/{storage_path}"
        headers = cls._headers()
        try:
            resp = requests.delete(url, headers=headers, timeout=10)
            return resp.status_code in (200, 204, 404)
        except Exception as e:
            logger.error("Supabase delete object exception: %s", e)
            return False
