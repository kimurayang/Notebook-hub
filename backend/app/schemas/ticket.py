from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime
from uuid import UUID
from .sub_task import SubTask

class TicketBase(BaseModel):
    title: str
    description: Optional[str] = None
    project_name: str
    phase: str  # EVT, DVT, PVT
    severity: str
    status: str = "Open"

class TicketCreate(TicketBase):
    pass

class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    project_name: Optional[str] = None
    phase: Optional[str] = None
    severity: Optional[str] = None
    status: Optional[str] = None
    owner_id: Optional[UUID] = None

class Ticket(TicketBase):
    id: int
    owner_id: UUID
    created_at: datetime
    sub_tasks: List[SubTask] = []
    
    model_config = ConfigDict(from_attributes=True)
