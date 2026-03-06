from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.deps import get_db, get_current_user
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.ticket import Ticket as TicketSchema, TicketCreate, TicketUpdate
from app.services.wf import wf_engine

router = APIRouter()

@router.get("/", response_model=List[TicketSchema])
def read_tickets(
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    project: Optional[str] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Retrieve tickets.
    """
    query = db.query(Ticket)
    if project:
        query = query.filter(Ticket.project_name == project)
    if status:
        query = query.filter(Ticket.status == status)
    
    tickets = query.offset(skip).limit(limit).all()
    return tickets

@router.post("/", response_model=TicketSchema)
def create_ticket(
    *,
    db: Session = Depends(get_db),
    ticket_in: TicketCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Create new ticket. Only SE and QA can create.
    """
    if current_user.role not in ["SE", "QA"]:
        raise HTTPException(status_code=403, detail="Not enough permissions")
        
    db_obj = Ticket(
        **ticket_in.model_dump(),
        owner_id=current_user.id
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.patch("/{id}", response_model=TicketSchema)
def update_ticket(
    *,
    db: Session = Depends(get_db),
    id: int,
    ticket_in: TicketUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Update a ticket.
    """
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    # Check workflow if status is changing
    if ticket_in.status and ticket_in.status != ticket.status:
        wf_engine.validate_ticket_transition(ticket.status, ticket_in.status)
        wf_engine.check_permission(current_user, ticket, "update_status")
    
    update_data = ticket_in.model_dump(exclude_unset=True)
    for field in update_data:
        setattr(ticket, field, update_data[field])
    
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket

@router.get("/{id}", response_model=TicketSchema)
def read_ticket(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Get ticket by ID.
    """
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket
