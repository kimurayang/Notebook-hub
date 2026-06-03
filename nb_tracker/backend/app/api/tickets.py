from typing import Any, List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.deps import get_db, get_current_user
from app.models.ticket import Ticket
from app.models.user import User
from app.models.project import Project
from app.models.comment import Comment as CommentModel
from app.schemas.ticket import Ticket as TicketSchema, TicketCreate, TicketUpdate, AITicketImport
from app.services.wf import wf_engine

from fastapi.responses import StreamingResponse
import pandas as pd
import io

router = APIRouter()

# ─────────────────────────────────────────────────────────────────────────────
# Excel 匯出 (保留給人工使用)
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/export/excel")
def export_tickets_excel(
    db: Session = Depends(get_db),
    project: Optional[str] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
) -> Any:
    query = db.query(Ticket)
    if project:
        query = query.filter(Ticket.project_name == project)
    if status:
        query = query.filter(Ticket.status == status)
    tickets = query.all()
    data = []
    for t in tickets:
        data.append({
            "ID": t.id,
            "Project": t.project.name if t.project else "N/A",
            "Phase": t.phase,
            "Severity": t.severity,
            "Status": t.status,
            "Description": t.title,
            "Owner": t.owner.full_name if t.owner else "N/A",
            "Created At": t.created_at.strftime("%Y-%m-%d %H:%M") if t.created_at else ""
        })
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Tickets')
    output.seek(0)
    headers = {'Content-Disposition': 'attachment; filename="nb_tickets_export.xlsx"'}
    return StreamingResponse(output, headers=headers,
                             media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


# ─────────────────────────────────────────────────────────────────────────────
# 列表查詢
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/", response_model=List[TicketSchema])
def read_tickets(
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    project: Optional[str] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
) -> Any:
    query = db.query(Ticket)
    if project:
        query = query.filter(Ticket.project_name == project)
    if status:
        query = query.filter(Ticket.status == status)
    tickets = query.offset(skip).limit(limit).all()
    return tickets


# ─────────────────────────────────────────────────────────────────────────────
# 人工建立 Ticket
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/", response_model=TicketSchema)
def create_ticket(
    *,
    db: Session = Depends(get_db),
    ticket_in: TicketCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    if current_user.role not in ["SE", "QA"]:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    db_obj = Ticket(**ticket_in.model_dump(), owner_id=current_user.id)
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj


# ─────────────────────────────────────────────────────────────────────────────
# AI 自動匯入端點 (v2.0)：ConversationId 智慧分流
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/ai-import", response_model=TicketSchema)
def ai_import_ticket(
    *,
    db: Session = Depends(get_db),
    ticket_in: AITicketImport,
) -> Any:
    """
    ESAS AI v2.0 推送端點。
    分流邏輯：
      - is_trackable=False 或 priority=Low → 略過，不寫入 Dashboard
      - ConversationId 已存在 → 路徑 B：以 Comment 形式附加最新進展
      - ConversationId 不存在 → 路徑 A：建立全新 Ticket (Pending Review)
    """

    # ── 0. 智慧篩選：低價值信件直接略過 ───────────────────────────────────
    if not ticket_in.is_trackable or ticket_in.priority.lower() == "low":
        raise HTTPException(
            status_code=204,
            detail=f"Skipped: is_trackable={ticket_in.is_trackable}, priority={ticket_in.priority}"
        )

    # ── 1. 組裝五段式摘要 ────────────────────────────────────────────────
    five_part = (
        f"**【Issue】**\n{ticket_in.issue}\n\n"
        f"**【Background】**\n{ticket_in.background}\n\n"
        f"**【Current Status】**\n{ticket_in.current_status}\n\n"
        f"**【Impact】**\n{ticket_in.impact}\n\n"
        f"**【Next Step】**\n{ticket_in.next_step}"
    )

    # ── 2. ConversationId 查詢 ───────────────────────────────────────────
    existing_ticket = db.query(Ticket).filter(
        Ticket.conversation_id == ticket_in.conversation_id
    ).first()

    if existing_ticket:
        # ── 路徑 B：更新現有 Ticket，附加 AI Comment ────────────────────
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        comment_body = (
            f"**AI 自動更新** ({timestamp})\n\n"
            f"{five_part}\n\n"
            f"**負責人 (AI建議):** {ticket_in.owner}  |  **預計完成:** {ticket_in.due_date}"
        )
        new_comment = CommentModel(
            ticket_id=existing_ticket.id,
            author_name="ESAS AI",
            content=comment_body,
        )
        existing_ticket.ai_owner = ticket_in.owner
        existing_ticket.ai_action = ticket_in.next_step
        db.add(new_comment)
        db.commit()
        db.refresh(existing_ticket)
        return existing_ticket

    # ── 路徑 A：建立全新 Ticket ──────────────────────────────────────────

    # 3. 找或建立 Project
    project = db.query(Project).filter(Project.name == ticket_in.project).first()
    if not project:
        project = Project(name=ticket_in.project, description="由 ESAS AI 自動建立")
        db.add(project)
        db.commit()
        db.refresh(project)

    # 4. 尋找預設負責人 (優先取 SE 角色)
    owner = db.query(User).filter(User.role == "SE").first()
    if not owner:
        owner = db.query(User).first()
        if not owner:
            raise HTTPException(status_code=500, detail="資料庫中無可用使用者，請先建立帳號")

    # 5. 建立 Ticket
    title = ticket_in.issue[:255] if ticket_in.issue else "AI 匯入事件"
    severity = ticket_in.priority if ticket_in.priority in ["High", "Medium", "Low"] else "Medium"

    db_obj = Ticket(
        title=title,
        description=five_part,
        project_id=project.id,
        phase="EVT",
        severity=severity,
        status="Pending Review",
        owner_id=owner.id,
        conversation_id=ticket_in.conversation_id,
        ai_owner=ticket_in.owner,
        ai_action=ticket_in.next_step,
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj


# ─────────────────────────────────────────────────────────────────────────────
# 觸發 ESAS 同步 (Local LLM)
# ─────────────────────────────────────────────────────────────────────────────
import subprocess
import os
import sys

@router.post("/trigger-esas", response_model=dict)
def trigger_esas(
    current_user: User = Depends(get_current_user),
) -> Any:
    import datetime
    try:
        # 硬寫死路徑，完全跳過 __file__ / os.getcwd() 推算問題
        ESAS_ROOT   = r"D:\Python\ESAS"
        esas_script = os.path.join(ESAS_ROOT, "v2_pipeline.py")

        if not os.path.exists(esas_script):
            raise HTTPException(status_code=500, detail=f"v2_pipeline.py not found at: {esas_script}")

        # 優先使用 ESAS 專屬 .venv
        python_exe = os.path.join(ESAS_ROOT, ".venv", "Scripts", "python.exe")
        if not os.path.exists(python_exe):
            python_exe = sys.executable  # Fallback

        # 把 stderr 寫入 log 檔，方便診斷問題
        log_dir  = os.path.join(ESAS_ROOT, "out", "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "trigger_esas_stderr.log")
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(f"\n[{datetime.datetime.now()}] CMD: {python_exe} {esas_script} --provider local\n")

        stderr_f = open(log_path, "a", encoding="utf-8")

        # 背景執行，不等待結果
        subprocess.Popen(
            [python_exe, esas_script, "--provider", "local"],
            cwd=ESAS_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=stderr_f
        )
        return {
            "message": "ESAS pipeline started in background",
            "python":  python_exe,
            "script":  esas_script,
            "log":     log_path,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ─────────────────────────────────────────────────────────────────────────────
# 更新 Ticket (包含一鍵 Approve)
# ─────────────────────────────────────────────────────────────────────────────
@router.patch("/{id}", response_model=TicketSchema)
def update_ticket(
    *,
    db: Session = Depends(get_db),
    id: int,
    ticket_in: TicketUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if ticket_in.status and ticket_in.status != ticket.status:
        wf_engine.validate_ticket_transition(ticket.status, ticket_in.status)
        wf_engine.check_permission(current_user, ticket, "update_status")
        if ticket_in.status in ["Verifying", "Closed"]:
            wf_engine.validate_closing_readiness(ticket)

    update_data = ticket_in.model_dump(exclude_unset=True)
    for field in update_data:
        setattr(ticket, field, update_data[field])

    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


# ─────────────────────────────────────────────────────────────────────────────
# 查詢單一 Ticket
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/{id}", response_model=TicketSchema)
def read_ticket(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


# ─────────────────────────────────────────────────────────────────────────────
# 刪除 Ticket
# ─────────────────────────────────────────────────────────────────────────────
@router.delete("/{id}", response_model=TicketSchema)
def delete_ticket(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    if current_user.role not in ["SE", "QA"]:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    db.delete(ticket)
    db.commit()
    return ticket

# ─────────────────────────────────────────────────────────────────────────────
# 清除 Ticket 的所有 Comments (Approve 專用)
# ─────────────────────────────────────────────────────────────────────────────
@router.delete("/{id}/comments", response_model=dict)
def delete_ticket_comments(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    ticket = db.query(Ticket).filter(Ticket.id == id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    
    db.query(CommentModel).filter(CommentModel.ticket_id == id).delete()
    db.commit()
    return {"message": "All comments deleted successfully"}
