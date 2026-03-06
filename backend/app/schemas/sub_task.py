from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime, date

class SubTaskBase(BaseModel):
    department: str
    root_cause: Optional[str] = None
    solution: Optional[str] = None
    inject_version: Optional[str] = None
    inject_date: Optional[date] = None
    status: str = "Analyzing"

class SubTaskCreate(SubTaskBase):
    assignee_id: str

class SubTaskUpdate(BaseModel):
    root_cause: Optional[str] = None
    solution: Optional[str] = None
    inject_version: Optional[str] = None
    inject_date: Optional[date] = None
    status: Optional[str] = None
    assignee_id: Optional[str] = None

class SubTask(SubTaskBase):
    id: int
    ticket_id: int
    assignee_id: str
    
    model_config = ConfigDict(from_attributes=True)
