from sqlalchemy import Column, Integer, String, Text, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import relationship
from .base import Base, GUID

class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    project_name = Column(String(100), nullable=False)
    phase = Column(String(20), nullable=False)  # EVT, DVT, PVT
    severity = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="Open")
    owner_id = Column(GUID(), ForeignKey("users.id"), nullable=False)
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())

    owner = relationship("User", foreign_keys=[owner_id])
    sub_tasks = relationship("SubTask", back_populates="ticket", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Ticket {self.id}: {self.title}>"
