from sqlalchemy import Column, Integer, String, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from .base import Base, GUID

class SubTask(Base):
    __tablename__ = "sub_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False)
    department = Column(String(20), nullable=False)  # BIOS, EE, ME, SW
    assignee_id = Column(GUID(), ForeignKey("users.id"), nullable=False)
    root_cause = Column(Text, nullable=True)
    solution = Column(Text, nullable=True)
    inject_version = Column(String(50), nullable=True)
    inject_date = Column(Date, nullable=True)
    status = Column(String(20), nullable=False, default="Analyzing")

    ticket = relationship("Ticket", back_populates="sub_tasks")
    assignee = relationship("User", foreign_keys=[assignee_id])

    def __repr__(self):
        return f"<SubTask {self.id}: {self.department}>"
