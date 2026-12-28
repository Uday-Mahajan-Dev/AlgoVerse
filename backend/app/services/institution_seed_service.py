import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.institution import Institution
from app.models.university import University


class InstitutionSeedService:
    @staticmethod
    def seed_university_network(db: Session) -> dict:
        """
        Idempotent seed for the University Network:
        - University of Mumbai (VERIFIED)
        - Vidyalankar Institute of Technology (VERIFIED, affiliated, Wadala Mumbai, email_domains: ['vit.edu.in'])
        - Departments: IT, CS, EXTC, MECH
        """
        # 1. University of Mumbai
        mu = db.scalar(
            select(University).where(University.name == "University of Mumbai")
        )
        if not mu:
            mu = University(
                id=uuid.uuid4(),
                name="University of Mumbai",
                short_name="MU",
                state="Maharashtra",
                city="Mumbai",
                website="https://mu.ac.in",
                status="VERIFIED",
            )
            db.add(mu)
            db.flush()

        # 2. Vidyalankar Institute of Technology
        vit = db.scalar(
            select(Institution).where(
                Institution.name == "Vidyalankar Institute of Technology"
            )
        )
        if not vit:
            vit = Institution(
                id=uuid.uuid4(),
                name="Vidyalankar Institute of Technology",
                university_id=mu.id,
                city="Mumbai",
                state="Maharashtra",
                address="Vidyalankar Campus, Vidyalankar College Road, Wadala (East), Mumbai 400037",
                website="https://vit.edu.in",
                official_email="principal@vit.edu.in",
                email_domains=["vit.edu.in"],
                status="VERIFIED",
            )
            db.add(vit)
            db.flush()
        else:
            # Ensure university_id, domains, status are correct
            if vit.university_id != mu.id:
                vit.university_id = mu.id
            if "vit.edu.in" not in vit.email_domains:
                vit.email_domains = list(set(vit.email_domains + ["vit.edu.in"]))
            if vit.status != "VERIFIED":
                vit.status = "VERIFIED"
            db.flush()

        # 3. Departments
        depts_spec = [
            ("Information Technology", "IT"),
            ("Computer Engineering", "CS"),
            ("Electronics and Telecommunication Engineering", "EXTC"),
            ("Mechanical Engineering", "MECH"),
        ]

        seeded_depts = []
        for name, code in depts_spec:
            dept = db.scalar(
                select(Department).where(
                    Department.institution_id == vit.id,
                    Department.name == name,
                )
            )
            if not dept:
                dept = Department(
                    id=uuid.uuid4(),
                    institution_id=vit.id,
                    name=name,
                    code=code,
                )
                db.add(dept)
                db.flush()
            seeded_depts.append(dept)

        db.commit()
        return {
            "university": mu,
            "institution": vit,
            "departments": seeded_depts,
        }

