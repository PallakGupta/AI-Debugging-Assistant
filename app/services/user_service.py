from sqlalchemy.orm import Session

from app.auth.hashing import hash_password, verify_password
from app.db.models.user import User
from app.schemas.user import UserCreate


class UserService:

    @staticmethod
    def get_user_by_email(db: Session, email: str):
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def create_user(db: Session, user: UserCreate):

        existing_user = UserService.get_user_by_email(db, user.email)

        if existing_user:
            raise ValueError("Email already registered")

        db_user = User(
            name=user.name,
            email=user.email,
            hashed_password=hash_password(user.password),
        )

        db.add(db_user)
        db.commit()
        db.refresh(db_user)

        return db_user

    @staticmethod
    def authenticate_user(
        db: Session,
        email: str,
        password: str,
    ):

        user = UserService.get_user_by_email(db, email)

        if not user:
            return None

        if not verify_password(
            password,
            user.hashed_password,
        ):
            return None

        return user