from sqlalchemy import Column, String
from .base import Base, GUID
import uuid

class User(Base):
    __tablename__ = "users"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    role = Column(String(20), nullable=False)  # SE, Engineer, QA

    def __repr__(self):
        return f"<User {self.username}>"
