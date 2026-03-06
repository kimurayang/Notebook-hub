from fastapi import HTTPException
from app.models.ticket import Ticket
from app.models.user import User

class WorkflowEngine:
    # Status transitions for Ticket
    # Open -> Analyzing -> Pending Injection -> Verifying -> Closed
    TICKET_TRANSITIONS = {
        "Open": ["Analyzing", "Closed"],
        "Analyzing": ["Pending Injection", "Open"],
        "Pending Injection": ["Verifying"],
        "Verifying": ["Closed", "Analyzing"],
        "Closed": ["Open"]
    }

    @staticmethod
    def validate_ticket_transition(current_status: str, new_status: str):
        if new_status not in WorkflowEngine.TICKET_TRANSITIONS.get(current_status, []):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status transition from {current_status} to {new_status}"
            )

    @staticmethod
    def check_permission(user: User, ticket: Ticket, action: str):
        # RBAC logic from SDD
        # SE (Owner) can do anything to the ticket
        # Engineer can update their own sub-tasks
        # QA (Reporter) can create and verify
        
        if user.role == "SE":
            return True
            
        if action == "update_subtask":
            # Handled in sub-task logic
            return True
            
        if action == "verify" and user.role == "QA":
            return True
            
        if ticket.owner_id == user.id:
            return True
            
        raise HTTPException(
            status_code=403,
            detail="Permission denied"
        )

wf_engine = WorkflowEngine()
