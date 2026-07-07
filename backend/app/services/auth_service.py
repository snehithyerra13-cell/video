from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.user import User
from app.schemas.user import UserCreate
from app.core.security import get_password_hash, verify_password, create_access_token

class AuthService:
    def signup(self, db: Session, user_in: UserCreate) -> User:
        # Check if user already exists
        existing_user = db.query(User).filter(
            (User.email == user_in.email) | (User.username == user_in.username)
        ).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username or email already registered"
            )
        
        # Hash password and create user
        hashed_password = get_password_hash(user_in.password)
        db_user = User(
            username=user_in.username,
            email=user_in.email,
            hashed_password=hashed_password,
            is_admin=False # Default to False, can be updated in DB
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user

    def login(self, db: Session, username: str, password: str) -> str:
        # Find user by username
        user = db.query(User).filter(User.username == username).first()
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Generate token
        token_data = {"sub": user.username, "user_id": user.id, "is_admin": user.is_admin}
        return create_access_token(token_data)

auth_service = AuthService()
