"""
One-off maintenance script to ensure the private 'educator-documents' bucket
exists in Supabase Storage with appropriate size and mime type constraints.

Usage:
    python backend/scripts/create_storage_bucket.py
Required Environment Variables:
    SUPABASE_URL
    SUPABASE_SERVICE_ROLE_KEY
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.services.supabase_storage_service import SupabaseStorageService, BUCKET_NAME


def main():
    print("Checking Supabase Storage configuration...")
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured in environment or .env.")
        sys.exit(1)

    print(f"Target Bucket: {BUCKET_NAME} (Private)")
    print(f"Supabase URL: {settings.SUPABASE_URL}")

    success = SupabaseStorageService.ensure_bucket_exists(BUCKET_NAME)
    if success:
        print(f"SUCCESS: Private bucket '{BUCKET_NAME}' is ready in Supabase Storage.")
    else:
        print(f"FAILURE: Could not create or verify bucket '{BUCKET_NAME}'. Check logs above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
