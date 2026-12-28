import uuid
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.custom_problem import CustomProblem
from app.models.institution import Institution
from app.models.quiz import Quiz
from app.models.user import User
from app.schemas.explore import (
    ExploreProblemItem,
    ExplorePublicContentResponse,
    ExploreQuizItem,
)


class ExploreService:

    @classmethod
    def get_public_content(
        cls,
        db: Session,
        q: Optional[str] = None,
        institution_id: Optional[uuid.UUID] = None,
        content_type: Optional[str] = "all",
    ) -> ExplorePublicContentResponse:
        problems_list: list[ExploreProblemItem] = []
        quizzes_list: list[ExploreQuizItem] = []

        include_problems = content_type in ("all", "problems", None)
        include_quizzes = content_type in ("all", "quizzes", None)

        if include_problems:
            p_query = (
                select(CustomProblem, User, Institution)
                .join(User, CustomProblem.teacher_id == User.id)
                .outerjoin(Institution, CustomProblem.institution_id == Institution.id)
                .where(
                    CustomProblem.visibility == "PUBLIC",
                    CustomProblem.is_published.is_(True),
                    CustomProblem.is_hidden.is_(False),
                )
            )
            if institution_id:
                p_query = p_query.where(CustomProblem.institution_id == institution_id)
            if q:
                clean_q = f"%{q.strip().lower()}%"
                p_query = p_query.where(
                    or_(
                        func.lower(CustomProblem.title).like(clean_q),
                        func.lower(CustomProblem.description).like(clean_q),
                        func.lower(User.first_name).like(clean_q),
                        func.lower(User.last_name).like(clean_q),
                        func.lower(User.username).like(clean_q),
                        func.lower(Institution.name).like(clean_q),
                    )
                )
            p_rows = db.execute(p_query.order_by(CustomProblem.created_at.desc())).all()
            for prob, usr, inst in p_rows:
                t_name = f"{usr.first_name or ''} {usr.last_name or ''}".strip() or usr.username
                problems_list.append(
                    ExploreProblemItem(
                        id=prob.id,
                        title=prob.title,
                        description=prob.description,
                        teacher_id=prob.teacher_id,
                        teacher_name=t_name,
                        institution_id=prob.institution_id,
                        institution_name=inst.name if inst else None,
                        created_at=prob.created_at,
                    )
                )

        if include_quizzes:
            q_query = (
                select(Quiz, User, Institution)
                .join(User, Quiz.teacher_id == User.id)
                .outerjoin(Institution, Quiz.institution_id == Institution.id)
                .where(
                    Quiz.visibility == "PUBLIC",
                    Quiz.is_published.is_(True),
                    Quiz.is_hidden.is_(False),
                )
            )
            if institution_id:
                q_query = q_query.where(Quiz.institution_id == institution_id)
            if q:
                clean_q = f"%{q.strip().lower()}%"
                q_query = q_query.where(
                    or_(
                        func.lower(Quiz.title).like(clean_q),
                        func.lower(Quiz.description).like(clean_q),
                        func.lower(User.first_name).like(clean_q),
                        func.lower(User.last_name).like(clean_q),
                        func.lower(User.username).like(clean_q),
                        func.lower(Institution.name).like(clean_q),
                    )
                )
            q_rows = db.execute(q_query.order_by(Quiz.created_at.desc())).all()
            for q_obj, usr, inst in q_rows:
                t_name = f"{usr.first_name or ''} {usr.last_name or ''}".strip() or usr.username
                from app.models.quiz_question import QuizQuestion
                q_count = (
                    db.scalar(
                        select(func.count(QuizQuestion.id)).where(QuizQuestion.quiz_id == q_obj.id)
                    )
                    or 0
                )
                quizzes_list.append(
                    ExploreQuizItem(
                        id=q_obj.id,
                        title=q_obj.title,
                        description=q_obj.description,
                        teacher_id=q_obj.teacher_id,
                        teacher_name=t_name,
                        institution_id=q_obj.institution_id,
                        institution_name=inst.name if inst else None,
                        question_count=q_count,
                        time_per_question_seconds=q_obj.time_per_question_seconds,
                        created_at=q_obj.created_at,
                    )
                )

        return ExplorePublicContentResponse(
            problems=problems_list,
            quizzes=quizzes_list,
        )

