import os
import argparse
import datetime as dt
import logging
import re
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from outlook_scraper import get_outlook_emails
from llm_processor import extract_decision, init_llamacpp
from llm_consolidation import run_consolidation

# -----------------------------
# Configuration
# -----------------------------
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
IGNORE_SENDERS = [s.strip().lower() for s in os.getenv("IGNORE_SENDERS", "").split(",") if s.strip()]
IGNORE_SUBJECTS = [s.strip().lower() for s in os.getenv("IGNORE_SUBJECTS", "").split(",") if s.strip()]

# LLM 模式設定
# LLM_PROVIDER=openai (預設) 或 ollama
LLM_PROVIDER    = os.getenv("LLM_PROVIDER", "openai").lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# 依 Provider 決定實際使用的參數
if LLM_PROVIDER == "ollama":
    _LLM_BASE_URL = OLLAMA_BASE_URL
    _LLM_MODEL    = OLLAMA_MODEL
    _LLM_API_KEY  = "ollama"  # Ollama 不驗證 key
    _LLM_PROVIDER = "ollama"
elif LLM_PROVIDER == "llamacpp":
    _LLM_BASE_URL = None
    _LLM_MODEL    = ""
    _LLM_API_KEY  = ""
    _LLM_PROVIDER = "llamacpp"
    # llamacpp 特有設定
    LLAMACPP_MODEL_PATH   = os.getenv("LLAMACPP_MODEL_PATH", "")
    LLAMACPP_N_GPU_LAYERS = int(os.getenv("LLAMACPP_N_GPU_LAYERS", "-1"))
    LLAMACPP_N_CTX        = int(os.getenv("LLAMACPP_N_CTX", "8192"))
else:
    _LLM_BASE_URL = None
    _LLM_MODEL    = OPENAI_MODEL
    _LLM_API_KEY  = OPENAI_API_KEY
    _LLM_PROVIDER = "openai"

# -----------------------------
# Logging Setup
# -----------------------------
def setup_logging(log_dir: Path, level: str = "INFO") -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"pipeline_{dt.date.today().strftime('%Y%m%d')}.log"
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )

# -----------------------------
# Post-processing
# -----------------------------
def clean_subject(subject: str) -> str:
    """過濾掉 RE:, FW:, [External], 回覆: 等字眼"""
    s = subject
    while True:
        prev = s
        # 移除行首的 re: fw: 回覆: 轉寄: 等等 (不分大小寫)
        s = re.sub(r'(?i)^\s*(re|fw|fwd|回覆|回复|轉寄)\s*:?\s*', '', s)
        # 移除 [External]
        s = re.sub(r'(?i)\[external\]\s*', '', s)
        if s == prev:
            break
    return s.strip()

def get_project(subject: str) -> str:
    """Project 分類 (Rule-based)"""
    subj_upper = subject.upper()

    # 1. 優先匹配專案關鍵字 (進行收斂判定，解決 GL9767 含有 N1x 優先選 N1x 的問題)
    # N1 / N1x 系列都歸類為 N1x
    if re.search(r'\bN1X?\b', subj_upper):
        return "N1x"
    
    # H7606 系列 (含 H7606GP, H7606GM) 都歸類為 H7606G
    if "H7606" in subj_upper:
        return "H7606G"
        
    # H7407/H7607 系列 (含 H7407B, H7407, H7607, H7607B, H7607BA) 都歸類為 H7607BA
    if "H7407" in subj_upper or "H7607" in subj_upper:
        return "H7607BA"

    # SQE
    if "SQE" in subj_upper:
        return "SQE"

    # 2. 若皆不符合，再使用正則表達式擷取其他可能型號 (例如 GU605 等)
    match = re.search(r'(?<![A-Za-z0-9])([A-Za-z]{1,2}\d{3,4}[A-Za-z]{0,3})(?![A-Za-z0-9])', subject)
    if match:
        val = match.group(1).upper()
        # 進行保險轉換，確保提取出的細微型號也能順利歸類
        if val in ("H7606GP", "H7606GM", "H7606"):
            return "H7606G"
        if val in ("H7407B", "H7407", "H7607", "H7607B", "H7607BA"):
            return "H7607BA"
        if val in ("N1", "N1X"):
            return "N1x"
        return val

    return "Others"


def enforce_priority(priority: str, issue: str, status: str) -> str:
    """Priority 補強 (安全機制)"""
    issue_lower = issue.lower()
    if "fail" in issue_lower or "bug" in issue_lower:
        return "High"
    if status == "FYI":
        return "Low"
    return priority.capitalize() if priority else "Medium"

def enforce_status(status: str, priority: str, current_status: str) -> str:
    """Status 規則"""
    curr_stat_lower = current_status.lower()
    if priority == "High":
        return "Open"
    elif "tracking" in curr_stat_lower:
        return "Tracking"
    elif "done" in curr_stat_lower or "pass" in curr_stat_lower:
        return "Close"
    else:
        # Default fallback if not closed or tracking
        return "Open"

# -----------------------------
# Formatting Excel Output
# -----------------------------
def apply_excel_formatting(xlsx_path: Path) -> None:
    wb = load_workbook(xlsx_path)
    ws = wb.active

    # Header style
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    # ── 欄寬設定（依使用者指定）──────────────────────────────
    # 匯出後欄位順序：A=MessageSubject, B=From, C=ReceivedTime,
    #                 D=Project, E=Summary, F=Owner, G=ActionItem,
    #                 H=Priority, I=Status, J=DueDate, K=Others
    col_width_map = {
        "A": 50,   # MessageSubject
        "B": 15,   # From
        "C": 15,   # ReceivedTime
        "D": 15,   # Project
        "E": 60,   # Summary（長文字保留較寬）
        "F": 15,   # Owner
        "G": 50,   # ActionItem
        "H": 12,   # Priority
        "I": 12,   # Status
        "J": 15,   # DueDate
        "K": 40,   # Others
    }
    for col_letter, width in col_width_map.items():
        ws.column_dimensions[col_letter].width = width

    # ── 全部資料列套用自動換行（wrap_text）──────────────────
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=ws.max_column):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    # ── 條件格式（Priority / Status 顏色）──────────────────
    col_names = [ws.cell(row=1, column=i).value for i in range(1, ws.max_column + 1)]

    def add_cf(col_name: str, mapping: Dict[str, str]) -> None:
        if col_name not in col_names: return
        col_idx = col_names.index(col_name) + 1
        col_letter = get_column_letter(col_idx)
        rng = f"{col_letter}2:{col_letter}{ws.max_row}"
        for val, color in mapping.items():
            ws.conditional_formatting.add(
                rng, FormulaRule(formula=[f'${col_letter}2="{val}"'], fill=PatternFill("solid", fgColor=color))
            )

    add_cf("Priority", {"High": "FFC7CE", "Medium": "FFEB9C", "Low": "C6EFCE"})
    add_cf("Status", {"Open": "F8CBAD", "Tracking": "BDD7EE", "Close": "D9D9D9", "FYI": "E2EFDA"})

    wb.save(xlsx_path)


# -----------------------------
# LLM Config Resolver
# -----------------------------
def resolve_llm_config(provider_override: str = None) -> Dict[str, Any]:
    """
    解析 LLM Provider 設定。
    provider_override 有値時作為 CLI 覆寫，否則讀取 .env 的 LLM_PROVIDER。

    支援 provider 值：
      cloud   / openai   → 使用 OpenAI API
      local   / llamacpp → 使用 llama-cpp-python 直接推理
      ollama             → 使用 Ollama Server
    """
    provider = (provider_override or LLM_PROVIDER).lower()

    if provider in ("local", "llamacpp"):
        model_path   = os.getenv("LLAMACPP_MODEL_PATH", "")
        n_gpu_layers = int(os.getenv("LLAMACPP_N_GPU_LAYERS", "-1"))
        n_ctx        = int(os.getenv("LLAMACPP_N_CTX", "8192"))
        return {
            "provider":      "llamacpp",
            "api_key":       "",
            "model":         "",
            "base_url":      None,
            "model_path":    model_path,
            "n_gpu_layers":  n_gpu_layers,
            "n_ctx":         n_ctx,
        }
    elif provider == "ollama":
        return {
            "provider":  "ollama",
            "api_key":   "ollama",
            "model":     OLLAMA_MODEL,
            "base_url":  OLLAMA_BASE_URL,
        }
    else:  # cloud / openai
        return {
            "provider":  "openai",
            "api_key":   OPENAI_API_KEY,
            "model":     OPENAI_MODEL,
            "base_url":  None,
        }


# -----------------------------
# Main Execution
# -----------------------------
def run_pipeline(
    days_back: int,
    output_dir: Path,
    llm_config: Dict[str, Any],
    date_from: dt.date = None,
    date_to: dt.date = None,
    consolidate: bool = False,
):
    if date_from:
        label = f"{date_from} ～ {date_to}" if date_to else str(date_from)
        logging.info(f"開始執行 Pipeline，指定日期範圍：{label}...")
    else:
        logging.info(f"開始執行 Pipeline，抓取過去 {days_back} 天的 Email...")
    emails = get_outlook_emails(days_back=days_back, date_from=date_from, date_to=date_to)
    
    if not emails:
        logging.info("沒有找到信件，結束執行。")
        return

    # ── 增量更新邏輯 (Incremental Sync) ──
    processed_cache_file = output_dir / "processed_emails.json"
    processed_keys = set()
    import json
    if processed_cache_file.exists():
        try:
            with open(processed_cache_file, "r", encoding="utf-8") as f:
                processed_keys = set(json.load(f))
        except Exception as e:
            logging.warning(f"無法讀取 {processed_cache_file}: {e}")

    new_emails = []
    for email in emails:
        conv_id = email.get("conversation_id", "")
        recv_time = str(email.get("received_time", ""))
        if f"{conv_id}_{recv_time}" in processed_keys:
            continue
        new_emails.append(email)

    logging.info(f"過濾已處理信件後，剩餘 {len(new_emails)} 封新信件需要分析。")
    if not new_emails:
        return
    emails = new_emails

    # 延後載入 LLM 模型，確保不會干擾 Windows COM (Outlook) 的初始化
    if llm_config.get("provider") == "llamacpp":
        ok = init_llamacpp(
            model_path=llm_config["model_path"],
            n_gpu_layers=llm_config["n_gpu_layers"],
            n_ctx=llm_config["n_ctx"],
        )
        if not ok:
            logging.error("模型載入失敗，終止執行。")
            return

    logging.info(f"開始透過 LLM 分析 {len(emails)} 封信件...")
    
    run_date = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_rows = []
    
    # Optional deduplication logic by ConversationId before LLM could save API calls.
    # For now, following V2 spec processing each email.
    
    for email in emails:
        sender = email.get("from", "").lower()
        subject = email.get("subject", "").lower()
        
        if IGNORE_SENDERS and any(ign in sender for ign in IGNORE_SENDERS):
            logging.info(f"略過信件 (符合 From 黑名單): {email.get('subject')}")
            continue
            
        if IGNORE_SUBJECTS and any(ign in subject for ign in IGNORE_SUBJECTS):
            logging.info(f"略過信件 (符合 Subject 黑名單): {email.get('subject')}")
            continue

        logging.info(f"處理信件: {email.get('subject')}")
        llm_result = extract_decision(
            email,
            api_key=llm_config["api_key"],
            model=llm_config["model"],
            base_url=llm_config["base_url"],
            provider=llm_config["provider"],
        )
        
        # 1. Summary 組裝
        summary = (
            f"【Issue】{llm_result.get('issue', '')}\n"
            f"【Background】{llm_result.get('background', '')}\n"
            f"【Current Status】{llm_result.get('current_status', '')}\n"
            f"【Impact】{llm_result.get('impact', '')}\n"
            f"【Next Step】{llm_result.get('next_step', '')}"
        )
        
        # 先清理 Subject
        clean_subj = clean_subject(email.get('subject', ''))

        # 2. Project 分類 (從乾淨的主旨判斷)
        project = get_project(clean_subj)
        
        # 3. Priority 補強
        priority = enforce_priority(
            priority=llm_result.get('priority', ''),
            issue=llm_result.get('issue', ''),
            status=llm_result.get('status', '')
        )
        
        # 4. Status 規則
        status = enforce_status(
            status=llm_result.get('status', ''),
            priority=priority,
            current_status=llm_result.get('current_status', '')
        )
        
        # 5. 檢查是否被標記 (個人專屬提醒)
        others_note = ""
        body_text = email.get("body", "")
        
        # 為了避免歷史郵件中的 To/Cc/From 或是 email 網址含有 ashton 導致誤判，先進行清理
        clean_lines = []
        for line in body_text.splitlines():
            line_strip = line.strip()
            # 排除以郵件頭開頭的行 (不分大小寫)
            if re.match(r'^(to|cc|from|sent|subject|收件者|副本|寄件者|傳送時間|主旨)\s*:', line_strip, re.IGNORECASE):
                continue
            # 排除含有 email 格式的行，避免 <Ashton_Yang@asus.com> 觸發
            if '@' in line_strip and any(ext in line_strip.lower() for ext in ['.com', '.cn', '.tw', '.org', '.net']):
                continue
            clean_lines.append(line)
        clean_body = "\n".join(clean_lines)

        # 強 Tag: @Ashton 或 @Ashton Yang(楊柏彥) (不分大小寫)
        if re.search(r'@Ashton\b|@Ashton Yang\(楊柏彥\)', clean_body, re.IGNORECASE):
            others_note = "⚠️ 需優先處理 (信件中被 Tag @Ashton)"
            priority = "High"  # 強制將 Priority 設為 High 以觸發紅色底色
            status = "Open"    # 被 Tag 必須處理，強制保持 Open
        # 一般提及: 獨立單字 ashton (不分大小寫)
        elif re.search(r'\bashton\b', clean_body, re.IGNORECASE):
            others_note = "⚠️ 需優先處理 (信件內文提及 Ashton)"
            priority = "High"  # 強制將 Priority 設為 High 以觸發紅色底色
            status = "Open"    # 提及也強制保持 Open

        
        # Assemble Row (v2.0: 五段式摘要欄位 + IsTrackable)
        row = {
            "ConversationId": email.get('conversation_id', ''),
            "RunDate": run_date,
            "MessageSubject": clean_subj,
            "From": email.get('from', ''),
            "ReceivedTime": email.get('received_time', ''),
            "Project": project,
            # 五段式摘要欄位
            "Issue":         llm_result.get('issue', ''),
            "Background":    llm_result.get('background', ''),
            "CurrentStatus": llm_result.get('current_status', ''),
            "Impact":        llm_result.get('impact', ''),
            # 相容舊欄位名稱
            "Summary":    summary,
            "Owner":      llm_result.get('owner', ''),
            "ActionItem": llm_result.get('next_step', ''),
            "Priority":   priority,
            "Status":     status,
            "DueDate":    llm_result.get('due_date', ''),
            "IsTrackable": llm_result.get('is_trackable', True),
            "Others":     others_note
        }
        # 記錄已處理
        processed_keys.add(f"{email.get('conversation_id', '')}_{str(email.get('received_time', ''))}")

    # ── 更新快取檔案 ──
    try:
        processed_cache_file.parent.mkdir(parents=True, exist_ok=True)
        with open(processed_cache_file, "w", encoding="utf-8") as f:
            json.dump(list(processed_keys), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.warning(f"無法寫入 {processed_cache_file}: {e}")

    # ── 去重：同一 ConversationId 保留最新一封 ─────────────────────────────
    df = pd.DataFrame(report_rows)
    df = df.sort_values(by="ReceivedTime", ascending=False)
    df = df.drop_duplicates(subset=["ConversationId"], keep="first") if "ConversationId" in df.columns else df

    # ── v2.0：直接推送到 NB-PT，不產生 Excel ─────────────────────────────
    import requests
    logging.info(f"開始推送 {len(df)} 筆解析結果至 NB-PT Dashboard...")
    nb_pt_api_url = "http://localhost:8051/api/v1/tickets/ai-import"
    success_count = 0
    skipped_count = 0

    for idx, r in df.iterrows():
        is_trackable = bool(r.get("IsTrackable", True))
        priority = str(r.get("Priority", "Medium")) if pd.notna(r.get("Priority")) else "Medium"

        # 本地預篩：Low priority 或 not trackable 不送出
        if not is_trackable or priority.lower() == "low":
            skipped_count += 1
            logging.debug(f"略過低價值信件：{r.get('MessageSubject', '')[:60]}")
            continue

        payload = {
            "conversation_id": str(r.get("ConversationId", "") or ""),
            "project":         str(r.get("Project", "") or ""),
            "is_trackable":    is_trackable,
            "priority":        priority,
            "issue":           str(r.get("Issue", "") or ""),
            "background":      str(r.get("Background", "") or ""),
            "current_status":  str(r.get("CurrentStatus", "") or ""),
            "impact":          str(r.get("Impact", "") or ""),
            "next_step":       str(r.get("ActionItem", "") or ""),
            "owner":           str(r.get("Owner", "Unassigned") or "Unassigned"),
            "due_date":        str(r.get("DueDate", "") or ""),
        }

        # 必要欄位防呆：conversation_id 或 project 為空則略過
        if not payload["conversation_id"] or not payload["project"]:
            skipped_count += 1
            continue

        try:
            resp = requests.post(nb_pt_api_url, json=payload, timeout=8)
            if resp.status_code in (200, 201):
                success_count += 1
            elif resp.status_code == 204:
                skipped_count += 1  # 後端主動略過（Low priority）
            else:
                logging.warning(f"NB-PT 回應異常 ({resp.status_code}): {resp.text[:200]}")
        except requests.exceptions.RequestException as e:
            logging.error(f"無法連線至 NB-PT 後端，請確認後端已啟動 (http://localhost:8000): {e}")
            break

    logging.info(f"NB-PT 推送完成 - 成功: {success_count} 筆，略過: {skipped_count} 筆")


def parse_date(s: str) -> dt.date:
    """將 YYYY-MM-DD 或 M/D 格式轉成 date 物件"""
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        try:
            d = dt.datetime.strptime(s, "%m/%d")
            return d.replace(year=dt.date.today().year).date()
        except ValueError:
            raise argparse.ArgumentTypeError(f"日期格式錯誤：{s}，請使用 YYYY-MM-DD 或 MM/DD")

def main():
    parser = argparse.ArgumentParser(
        description="ESAS V2 Python Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""範例：
  python v2_pipeline.py                           # 預設：抓過去 1 天 + .env 的 LLM設定
  python v2_pipeline.py --provider cloud          # 強制使用 OpenAI API
  python v2_pipeline.py --provider local          # 強制使用本地 GGUF (llama-cpp-python)
  python v2_pipeline.py --date 5/13 --provider local  # 指定日期 + 本地模型
"""
    )
    parser.add_argument("--days", type=int, default=1,
                        help="抓取過去幾天的信件 (預設: 1)")
    parser.add_argument("--date", type=parse_date, default=None, metavar="YYYY-MM-DD",
                        help="指定起始日期，例如 2026-05-13 或 5/13")
    parser.add_argument("--date-to", type=parse_date, default=None, metavar="YYYY-MM-DD",
                        help="指定結束日期（配合 --date 使用）")
    parser.add_argument("--outdir", type=str, default="./out",
                        help="報表輸出目錄")
    parser.add_argument("--consolidate", action="store_true",
                        help="是否啟用 LLM 主旨整併與分組功能")
    parser.add_argument(
        "--provider",
        choices=["cloud", "local", "ollama"],
        default=None,
        metavar="PROVIDER",
        help=(
            "LLM 提供者 (cloud/local/ollama)。"
            "未指定時使用 .env 中的 LLM_PROVIDER 設定。"
        )
    )
    args = parser.parse_args()

    out_dir = Path(args.outdir)
    setup_logging(out_dir / "logs")

    # 解析 LLM 設定（CLI > .env 優先級）
    llm_config = resolve_llm_config(provider_override=args.provider)
    provider = llm_config["provider"]

    # 列印啟動資訊
    if provider == "llamacpp":
        logging.info("LLM 模式：本地 GGUF (llama-cpp-python)")
        logging.info(f"  模型路徑：{llm_config['model_path']}")
        logging.info(f"  GPU Layers: {llm_config['n_gpu_layers']}, n_ctx: {llm_config['n_ctx']}")
        if not llm_config["model_path"]:
            logging.error("尚未設定 LLAMACPP_MODEL_PATH，請在 .env 中填入 GGUF 模型路徑。")
            return
    elif provider == "ollama":
        logging.info(f"LLM 模式：Ollama ({llm_config['model']}) @ {llm_config['base_url']}")
    else:  # openai / cloud
        if not llm_config["api_key"]:
            logging.warning("尚未設定 OPENAI_API_KEY，LLM 分析將失效。")
        logging.info(f"LLM 模式：OpenAI API ({llm_config['model']})")

    run_pipeline(
        days_back=args.days,
        output_dir=out_dir,
        llm_config=llm_config,
        date_from=args.date,
        date_to=args.date_to,
        consolidate=args.consolidate,
    )

if __name__ == "__main__":
    main()


