"""ESAS – Email Summary Automation System (Copilot Hybrid)

Production-ready skeleton with:
- Outlook integration (win32com)
- ConversationID-based deduplication
- Azure OpenAI / Copilot backend integration (strict JSON)
- Local data processing (project/priority/status/due_date)
- Persistence with SQLite
- Excel export with formatting (project band + conditional colors)

Usage examples:
  python esas.py --mode daily --output-dir ./out
  python esas.py --mode weekly --days 7 --include-closed --output-dir ./out

Notes:
- Recommended to run via Windows Task Scheduler for daily automation.
- Set environment variables (or create .env file):
    AZURE_OPENAI_API_KEY=...
    AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com
    AZURE_OPENAI_DEPLOYMENT=<deployment_name>
    AZURE_OPENAI_API_VERSION=2024-02-15-preview

"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd
import requests

# Optional (Windows only)
try:
    import win32com.client  # type: ignore
except Exception:  # pragma: no cover
    win32com = None

# Optional for Excel formatting
from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


# -----------------------------
# Config / Logging
# -----------------------------

def load_dotenv(dotenv_path: Path) -> None:
    """Minimal .env loader (so we don't require python-dotenv).

    Lines:
      KEY=VALUE
    Comments (#) supported.
    """
    if not dotenv_path.exists():
        return
    for line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)


def setup_logging(log_dir: Path, level: str = "INFO") -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"esas_{dt.date.today().strftime('%Y%m%d')}.log"

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


@dataclass
class AzureOpenAIConfig:
    api_key: str
    endpoint: str
    deployment: str
    api_version: str

    @property
    def url(self) -> str:
        # Chat Completions endpoint
        # https://{resource}.openai.azure.com/openai/deployments/{deployment}/chat/completions?api-version=...
        base = self.endpoint.rstrip("/")
        return f"{base}/openai/deployments/{self.deployment}/chat/completions?api-version={self.api_version}"


# -----------------------------
# Outlook Email Model
# -----------------------------

@dataclass
class EmailItem:
    subject: str
    body: str
    sender: str
    received_time: dt.datetime
    conversation_id: Optional[str] = None
    conversation_topic: Optional[str] = None

    def safe_body_preview(self, n: int = 120) -> str:
        s = (self.body or "").replace("\n", " ").replace("\r", " ")
        return s[:n]


# -----------------------------
# Outlook Fetch
# -----------------------------


def fetch_outlook_emails(folder_name: str, since: dt.datetime) -> List[EmailItem]:
    """Fetch emails from Outlook (Windows only).

    Args:
        folder_name: Inbox by default. (Only Inbox is implemented in skeleton.)
        since: fetch messages received >= since.

    Returns:
        list[EmailItem]
    """
    if win32com is None:
        raise RuntimeError("win32com is not available. This must run on Windows with pywin32 installed.")

    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    # DefaultFolder 6 == Inbox
    inbox = outlook.GetDefaultFolder(6)
    folder = inbox  # extend later for other folders

    items = folder.Items
    items.Sort("[ReceivedTime]", True)

    results: List[EmailItem] = []

    # Restrict via loop (Outlook restrict needs locale-specific format; keep safe)
    for msg in items:
        try:
            rt = msg.ReceivedTime
            if rt is None:
                continue
            # pywin32 returns datetime
            if rt < since:
                break

            subject = str(getattr(msg, "Subject", "") or "")
            body = str(getattr(msg, "Body", "") or "")
            sender = str(getattr(msg, "SenderName", "") or "")
            conv_id = getattr(msg, "ConversationID", None)
            conv_topic = getattr(msg, "ConversationTopic", None)

            results.append(
                EmailItem(
                    subject=subject,
                    body=body,
                    sender=sender,
                    received_time=rt,
                    conversation_id=str(conv_id) if conv_id else None,
                    conversation_topic=str(conv_topic) if conv_topic else None,
                )
            )
        except Exception as ex:
            logging.warning("Failed to parse an Outlook item: %s", ex)

    logging.info("Fetched %d emails since %s", len(results), since.isoformat())
    return results


# -----------------------------
# Deduplication
# -----------------------------

PREFIX_RE = re.compile(r"^(?:(?:RE|FW|FWD)\s*:\s*)+", re.IGNORECASE)


def normalize_subject(subject: str) -> str:
    s = subject.strip()
    s = PREFIX_RE.sub("", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def dedupe_emails(emails: List[EmailItem]) -> Tuple[List[EmailItem], Dict[str, str]]:
    """Deduplicate emails by conversation_id/topic; keep the newest per thread.

    Returns:
        deduped_emails, key_map (issue_key -> reason)
    """
    best_by_key: Dict[str, EmailItem] = {}
    reason_by_key: Dict[str, str] = {}

    for e in emails:
        if e.conversation_id:
            key = e.conversation_id
            reason = "ConversationID"
        elif e.conversation_topic:
            key = f"topic:{e.conversation_topic.lower()}"
            reason = "ConversationTopic"
        else:
            key = f"subj:{normalize_subject(e.subject)}|from:{e.sender.lower()}"
            reason = "Subject+Sender"

        prev = best_by_key.get(key)
        if prev is None or e.received_time > prev.received_time:
            best_by_key[key] = e
            reason_by_key[key] = reason

    deduped = list(best_by_key.values())
    deduped.sort(key=lambda x: x.received_time, reverse=True)
    logging.info("Deduped emails: %d -> %d", len(emails), len(deduped))
    return deduped, reason_by_key


# -----------------------------
# AI Client (Azure OpenAI / Copilot backend)
# -----------------------------


def build_prompt(email: EmailItem) -> str:
    # Keep prompt stable for parsing; avoid requesting markdown.
    return (
        "你是企業專案管理助理，請針對以下Email內容輸出嚴格JSON（不要加上```，不要加註解）。\n"
        "要求：\n"
        "1) issue：一句話總結問題\n"
        "2) status：條列目前狀況（array）\n"
        "3) impact：對時程/品質/風險的影響（若無請寫'None'）\n"
        "4) action：具體待辦事項（array）\n"
        "5) owner：主要負責單位/人（例如 RD/PM/EE/NV/Vendor）\n"
        "6) priority：High/Medium/Low\n"
        "7) due_date：YYYY-MM-DD 或空字串\n"
        "8) others：其他補充\n"
        "JSON schema: {\"issue\":\"\",\"status\":[],\"impact\":\"\",\"action\":[],\"owner\":\"\",\"priority\":\"High|Medium|Low\",\"due_date\":\"\",\"others\":\"\"}\n\n"
        f"Subject: {email.subject}\n"
        f"From: {email.sender}\n"
        "Body:\n"
        f"{email.body}\n"
    )


def call_azure_openai(cfg: AzureOpenAIConfig, email: EmailItem, timeout: int = 40, retries: int = 3) -> Dict[str, Any]:
    headers = {
        "Content-Type": "application/json",
        "api-key": cfg.api_key,
    }

    payload: Dict[str, Any] = {
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": build_prompt(email)},
        ],
        "temperature": 0.2,
    }

    # If supported by your API version, this strongly enforces JSON output
    payload["response_format"] = {"type": "json_object"}

    last_err: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(cfg.url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code >= 400:
                logging.error(
                    "AI HTTP %s. body=%s", resp.status_code, resp.text[:500]
                )
                # Retry on rate limit or transient errors
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                    sleep_s = 2 ** attempt
                    time.sleep(sleep_s)
                    continue
                resp.raise_for_status()

            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return parse_ai_json(content)

        except requests.exceptions.RequestException as ex:
            last_err = ex
            logging.error("AI request failed (attempt %d/%d): %s", attempt, retries, ex)
            if attempt < retries:
                time.sleep(2 ** attempt)
            continue
        except Exception as ex:
            last_err = ex
            logging.error("AI parse failed (attempt %d/%d): %s", attempt, retries, ex)
            if attempt < retries:
                time.sleep(2 ** attempt)
            continue

    raise RuntimeError(f"AI call failed after {retries} attempts: {last_err}")


def parse_ai_json(text: str) -> Dict[str, Any]:
    """Parse model output as JSON with fallback extraction."""
    # First try direct json
    try:
        return json.loads(text)
    except Exception:
        pass

    # Try to find a JSON object inside text
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass

    # Fallback
    logging.warning("AI output not valid JSON, using fallback. preview=%s", text[:200])
    return {
        "issue": "(AI解析失敗) 請參考原信件內容",
        "status": [],
        "impact": "None",
        "action": [],
        "owner": "",
        "priority": "Medium",
        "due_date": "",
        "others": "AI output not valid JSON",
        "raw": text[:1000],
    }


# -----------------------------
# Data Processing
# -----------------------------

PROJECT_RULES = [
    (re.compile(r"\bN1X\b", re.IGNORECASE), "N1x"),
    (re.compile(r"\bH7607\b", re.IGNORECASE), "H7607"),
    (re.compile(r"\bH7407\b", re.IGNORECASE), "H7407"),
    (re.compile(r"\bH7606\b", re.IGNORECASE), "H7606"),
    (re.compile(r"PR2", re.IGNORECASE), "PR2"),
    (re.compile(r"COMPUTEX", re.IGNORECASE), "Computex"),
    (re.compile(r"NVIDIA|INCIDENT", re.IGNORECASE), "NVIDIA"),
    (re.compile(r"BSOD|SD7\.0|SD\s*7\.0", re.IGNORECASE), "SD/IO"),
]


def classify_project(subject: str) -> str:
    for pat, name in PROJECT_RULES:
        if pat.search(subject or ""):
            return name
    return "Other"


HIGH_KW = ["delay", "urgent", "fail", "bsod", "incident", "risk", "critical", "block"]
LOW_KW = ["fyi", "training", "錄影", "課程", "權限", "leave", "核准"]


def enhance_priority(text: str, ai_priority: str) -> str:
    t = (text or "").lower()
    if any(k in t for k in HIGH_KW):
        return "High"
    if any(k.lower() in t for k in [x.lower() for x in LOW_KW]):
        return "Low"
    if ai_priority in ("High", "Medium", "Low"):
        return ai_priority
    return "Medium"


def normalize_due_date(s: str) -> str:
    s = (s or "").strip()
    if not s:
        return ""
    # accept YYYY-MM-DD
    try:
        d = dt.datetime.strptime(s, "%Y-%m-%d").date()
        return d.strftime("%Y-%m-%d")
    except Exception:
        return ""


def format_detailed_summary(ai: Dict[str, Any]) -> str:
    issue = ai.get("issue", "")
    status = ai.get("status", []) or []
    impact = ai.get("impact", "")
    action = ai.get("action", []) or []
    owner = ai.get("owner", "")

    status_lines = "\n".join([f"- {x}" for x in status]) if status else "- None"
    action_lines = "\n".join([f"- {x}" for x in action]) if action else "- None"

    return (
        f"[Issue]\n{issue}\n\n"
        f"[Status]\n{status_lines}\n\n"
        f"[Impact]\n{impact}\n\n"
        f"[Action]\n{action_lines}\n\n"
        f"[Owner]\n{owner}\n"
    )


# -----------------------------
# SQLite Store (Status tracking)
# -----------------------------


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS issues (
                issue_key TEXT PRIMARY KEY,
                subject TEXT,
                project TEXT,
                owner TEXT,
                priority TEXT,
                status TEXT,
                due_date TEXT,
                first_seen TEXT,
                last_seen TEXT
            );
            """
        )
        conn.commit()


def upsert_issue(
    db_path: Path,
    issue_key: str,
    subject: str,
    project: str,
    owner: str,
    priority: str,
    status: str,
    due_date: str,
    today: dt.date,
) -> None:
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "SELECT first_seen, last_seen FROM issues WHERE issue_key=?",
            (issue_key,),
        )
        row = cur.fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO issues(issue_key, subject, project, owner, priority, status, due_date, first_seen, last_seen)
                VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (
                    issue_key,
                    subject,
                    project,
                    owner,
                    priority,
                    status,
                    due_date,
                    today.isoformat(),
                    today.isoformat(),
                ),
            )
        else:
            conn.execute(
                """
                UPDATE issues
                SET subject=?, project=?, owner=?, priority=?, status=?, due_date=?, last_seen=?
                WHERE issue_key=?
                """,
                (
                    subject,
                    project,
                    owner,
                    priority,
                    status,
                    due_date,
                    today.isoformat(),
                    issue_key,
                ),
            )
        conn.commit()


def load_all_issues(db_path: Path) -> Dict[str, Dict[str, Any]]:
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "SELECT issue_key, subject, project, owner, priority, status, due_date, first_seen, last_seen FROM issues"
        )
        data: Dict[str, Dict[str, Any]] = {}
        for r in cur.fetchall():
            data[r[0]] = {
                "issue_key": r[0],
                "subject": r[1],
                "project": r[2],
                "owner": r[3],
                "priority": r[4],
                "status": r[5],
                "due_date": r[6],
                "first_seen": r[7],
                "last_seen": r[8],
            }
        return data


# -----------------------------
# Excel Output
# -----------------------------


def apply_excel_formatting(xlsx_path: Path) -> None:
    wb = load_workbook(xlsx_path)
    ws = wb.active

    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    # column widths (simple heuristic)
    for col_idx in range(1, ws.max_column + 1):
        name = ws.cell(row=1, column=col_idx).value
        max_len = len(str(name)) if name else 10
        for r in range(2, ws.max_row + 1):
            v = ws.cell(row=r, column=col_idx).value
            if v is None:
                continue
            max_len = max(max_len, min(60, len(str(v))))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(60, max(12, max_len + 2))

    # wrap text for summary/action/others
    col_names = [ws.cell(row=1, column=i).value for i in range(1, ws.max_column + 1)]
    for target in ("摘要內容", "Action Item", "Others"):
        if target in col_names:
            c = col_names.index(target) + 1
            for r in range(2, ws.max_row + 1):
                ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")

    def add_cf(col_name: str, mapping: Dict[str, str]) -> None:
        if col_name not in col_names:
            return
        col_idx = col_names.index(col_name) + 1
        col_letter = get_column_letter(col_idx)
        rng = f"{col_letter}2:{col_letter}{ws.max_row}"
        for val, color in mapping.items():
            ws.conditional_formatting.add(
                rng,
                FormulaRule(formula=[f'${col_letter}2="{val}"'], fill=PatternFill("solid", fgColor=color)),
            )

    add_cf("Priority", {"High": "FFC7CE", "Medium": "FFEB9C", "Low": "C6EFCE"})
    add_cf("Status", {"Open": "F8CBAD", "Tracking": "BDD7EE", "Closed": "D9D9D9"})

    # project color band
    project_colors = {
        "N1x": "DDEBF7",
        "H7607": "E2EFDA",
        "H7407": "FFF2CC",
        "H7606": "FCE4D6",
        "PR2": "FFF2CC",
        "SD/IO": "DAE3F3",
        "Computex": "EAD1DC",
        "NVIDIA": "F8CBAD",
        "Quality/Factory": "D9E1F2",
        "Training": "E7E6E6",
        "HR": "E2F0D9",
        "IT/SharePoint": "D0CECE",
        "Other": "FFFFFF",
    }
    if "Project" in col_names:
        proj_idx = col_names.index("Project") + 1
        for r in range(2, ws.max_row + 1):
            val = str(ws.cell(row=r, column=proj_idx).value or "Other")
            ws.cell(row=r, column=proj_idx).fill = PatternFill("solid", fgColor=project_colors.get(val, "FFFFFF"))

    wb.save(xlsx_path)


# -----------------------------
# Main
# -----------------------------


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ESAS - Email Summary Automation System")
    p.add_argument("--mode", choices=["daily", "weekly"], default="daily")
    p.add_argument("--days", type=int, default=None, help="Lookback days (weekly default=7)")
    p.add_argument("--folder", default="Inbox")
    p.add_argument("--output-dir", default="./out")
    p.add_argument("--db", default="./out/esas.db")
    p.add_argument("--include-closed", action="store_true", help="Include closed issues in report")
    p.add_argument("--close-after-days", type=int, default=None, help="Grace period for closing issues (daily=3, weekly=10)")
    p.add_argument("--log-level", default="INFO")
    return p.parse_args()


def get_ai_config() -> AzureOpenAIConfig:
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "").strip()
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview").strip()

    missing = [k for k, v in [
        ("AZURE_OPENAI_API_KEY", api_key),
        ("AZURE_OPENAI_ENDPOINT", endpoint),
        ("AZURE_OPENAI_DEPLOYMENT", deployment),
    ] if not v]

    if missing:
        raise RuntimeError(f"Missing required env vars: {', '.join(missing)}")

    return AzureOpenAIConfig(api_key=api_key, endpoint=endpoint, deployment=deployment, api_version=api_version)


def build_rows(
    emails: List[EmailItem],
    key_reason: Dict[str, str],
    db_path: Path,
    today: dt.date,
    ai_cfg: AzureOpenAIConfig,
    close_after_days: int = 3,
) -> Tuple[List[List[Any]], List[str]]:

    existing = load_all_issues(db_path)
    seen_keys: set[str] = set()

    rows: List[List[Any]] = []

    # Map each email to issue_key used in dedupe
    # Recompute same key rule as in dedupe
    def issue_key_for(e: EmailItem) -> str:
        if e.conversation_id:
            return e.conversation_id
        if e.conversation_topic:
            return f"topic:{e.conversation_topic.lower()}"
        return f"subj:{normalize_subject(e.subject)}|from:{e.sender.lower()}"

    for e in emails:
        issue_key = issue_key_for(e)
        seen_keys.add(issue_key)

        ai = call_azure_openai(ai_cfg, e)

        project = classify_project(e.subject)
        owner = (ai.get("owner") or "").strip() or e.sender
        priority = enhance_priority(f"{e.subject} {e.body}", str(ai.get("priority", "Medium")))
        due_date = normalize_due_date(str(ai.get("due_date", "")))

        prev = existing.get(issue_key)
        if prev is None:
            status = "Open"
        else:
            last_seen = prev.get("last_seen")
            if last_seen == today.isoformat():
                status = prev.get("status", "Open")  # 同一天重跑維持原狀態
            else:
                status = "Tracking"

        # Persist
        upsert_issue(
            db_path=db_path,
            issue_key=issue_key,
            subject=e.subject,
            project=project,
            owner=owner,
            priority=priority,
            status=status,
            due_date=due_date,
            today=today,
        )

        summary = format_detailed_summary(ai)
        action_item = "; ".join(ai.get("action") or [])
        others = str(ai.get("others", ""))

        rows.append([
            project,
            e.subject,
            summary,
            owner,
            action_item,
            others,
            priority,
            status,
            due_date,
        ])

        logging.info(
            "Processed: key=%s (%s), subj=%s, prio=%s, owner=%s, preview=%s",
            issue_key,
            key_reason.get(issue_key, ""),
            e.subject[:80],
            priority,
            owner,
            e.safe_body_preview(),
        )

    # Closed issues (optional)
    closed_subjects: List[str] = []
    if existing:
        for k, v in existing.items():
            if k not in seen_keys and v.get("status") != "Closed":
                last_seen_str = v.get("last_seen", today.isoformat())
                try:
                    last_seen_date = dt.datetime.strptime(last_seen_str, "%Y-%m-%d").date()
                except Exception:
                    last_seen_date = today

                if (today - last_seen_date).days >= close_after_days:
                    # Mark closed in DB (do NOT update last_seen)
                    with sqlite3.connect(db_path) as conn:
                        conn.execute(
                            "UPDATE issues SET status='Closed' WHERE issue_key=?",
                            (k,)
                        )
                        conn.commit()
                    closed_subjects.append(v.get("subject", ""))

    return rows, closed_subjects


def export_report(rows: List[List[Any]], out_path: Path) -> None:
    cols = ["Project", "主旨", "摘要內容", "負責人員", "Action Item", "Others", "Priority", "Status", "Due Date"]
    df = pd.DataFrame(rows, columns=cols)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(out_path, index=False, engine="openpyxl")
    apply_excel_formatting(out_path)


def main() -> None:
    args = parse_args()

    out_dir = Path(args.output_dir)
    load_dotenv(Path(".env"))
    setup_logging(out_dir / "logs", args.log_level)

    db_path = Path(args.db)
    init_db(db_path)

    today = dt.date.today()

    days = args.days
    if days is None:
        days = 1 if args.mode == "daily" else 7

    since = dt.datetime.now() - dt.timedelta(days=days)

    # Fetch emails
    emails = fetch_outlook_emails(args.folder, since)
    deduped, key_reason = dedupe_emails(emails)

    # AI config
    ai_cfg = get_ai_config()

    close_after = args.close_after_days
    if close_after is None:
        close_after = 3 if args.mode == "daily" else 10

    # Build rows
    rows, closed = build_rows(deduped, key_reason, db_path, today, ai_cfg, close_after)

    if args.include_closed:
        # append closed from DB
        all_issues = load_all_issues(db_path)
        for v in all_issues.values():
            if v.get("status") == "Closed":
                rows.append([
                    v.get("project", "Other"),
                    v.get("subject", ""),
                    "[Issue]\n(Closed)\n\n[Status]\n- Not seen in this run\n\n[Impact]\nNone\n\n[Action]\n- None\n\n[Owner]\n" + (v.get("owner") or ""),
                    v.get("owner", ""),
                    "",
                    "",
                    v.get("priority", "Medium"),
                    "Closed",
                    v.get("due_date", ""),
                ])

    stamp = today.strftime("%Y%m%d")
    out_file = out_dir / ("Daily_Report_" + stamp + ".xlsx" if args.mode == "daily" else "Weekly_Report_" + stamp + ".xlsx")
    export_report(rows, out_file)

    logging.info("Report written: %s", out_file)
    if closed:
        logging.info("Closed threads this run: %d", len(closed))


if __name__ == "__main__":
    main()
