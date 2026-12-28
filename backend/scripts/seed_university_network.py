#!/usr/bin/env python3
"""
seed_university_network.py

Idempotently seeds the foundation university network data:
- University of Mumbai (VERIFIED)
- Vidyalankar Institute of Technology (VERIFIED, affiliated, Wadala Mumbai)
- Departments: IT, CS, EXTC, MECH
"""
import sys
from pathlib import Path

# Ensure app package is discoverable
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.db.session import SessionLocal
from app.services.institution_seed_service import InstitutionSeedService


def main():
    db = SessionLocal()
    try:
        res = InstitutionSeedService.seed_university_network(db)
        print("Successfully seeded University Network:")
        print(f"  - University: {res['university'].name} ({res['university'].id})")
        print(f"  - Institution: {res['institution'].name} ({res['institution'].id})")
        print(f"  - Departments: {len(res['departments'])} departments seeded.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

