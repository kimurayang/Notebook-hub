from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_current_user
from app.models.sub_task import SubTask
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.sub_task import SubTask as SubTaskSchema, SubTaskCreate, SubTaskUpdate

router = APIRouter()

@router.post("/", response_model=SubTaskSchema)
def create_sub_task(
    *,
    db: Session = Depends(get_db),
    sub_task_in: SubTaskCreate,
    ticket_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Create new sub-task for a ticket. Only SE can do this.
    """
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
        
    if current_user.role != "SE":
        raise HTTPException(status_code=403, detail="Only SE can create sub-tasks")
    
    db_obj = SubTask(
        **sub_task_in.model_dump(),
        ticket_id=ticket_id
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.patch("/{id}", response_model=SubTaskSchema)
def update_sub_task(
    *,
    db: Session = Depends(get_db),
    id: int,
    sub_task_in: SubTaskUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Update a sub-task. Engineers can only update assigned tasks.
    """
    sub_task = db.query(SubTask).filter(SubTask.id == id).first()
    if not sub_task:
        raise HTTPException(status_code=404, detail="SubTask not found")
    
    # Permission check
    if current_user.role != "SE" and sub_task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    update_data = sub_task_in.model_dump(exclude_unset=True)
    for field in update_data:
        setattr(sub_task, field, update_data[field])
    
    db.add(sub_task)
    db.commit()
    db.refresh(sub_task)
    return sub_task

@router.get("/by-ticket/{ticket_id}", response_model=List[SubTaskSchema])
def read_sub_tasks_by_ticket(
    *,
    db: Session = Depends(get_db),
    ticket_id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Get all sub-tasks for a ticket.
    """
    sub_tasks = db.query(SubTask).filter(SubTask.ticket_id == ticket_id).all()
    return sub_tasks
