# SDD – ESAS System Design Document (Copilot Hybrid)

> **版本**：v2.0 (Power Automate Hybrid)

---

## 1. 架構總覽（Architecture）

### 1.1 Runtime location
- **Power Automate（雲端）**：
  - Outlook 擷取、AI Builder (Run a prompt) 語意理解與結構化摘要、寫入暫存 Excel。
- **Python Orchestrator（本地）**：
  - 讀取暫存 Excel、去重、狀態追蹤、Excel 產出。
- **持久化（本地）**：
  - SQLite（status tracking & 歷史紀錄）。

### 1.2 Data Flow
1. **Power Automate** fetch emails from Outlook.
2. **AI Builder** analyzes body → JSON.
3. Power Automate writes to **ESAS_temp.xlsx** (OneDrive sync).
4. **Python** reads ESAS_temp.xlsx.
5. **Data Processing** (Deduplicate by ConversationId, Status tracking with SQLite).
6. **Export Excel** with formatting.

---

## 2. 模組設計（Modules）

### 2.1 config (已簡化)
- 不再需要管理 API Key 的 `.env`。
- 透過 argparse 接收參數 (如 `--input ESAS_temp.xlsx`)。

### 2.2 pandas_client
- 透過 `pandas.read_excel` 讀取 Power Automate 產出的暫存檔。
- 必備欄位：ConversationId, MessageSubject, Summary, Priority, etc.

### 2.3 dedupe
- Key priority:
  1. ConversationId
  2. MessageSubject

### 2.5 processor
- **Project classification**：keyword mapping（可配置）
- **Priority engine**：AI priority + rule override
- **Due Date**：從 AI 或文字中正規化為 YYYY-MM-DD（可空）

### 2.6 store (SQLite)
- 表：`issues`
  - issue_key (PK): conversation_id 或 fallback key
  - subject
  - project
  - owner
  - priority
  - status
  - due_date
  - last_seen (date)
  - first_seen (date)

#### Status rules
- 本次 run 出現：
  - 若不存在於 DB → **Open**
  - 若存在且 last_seen == today → **維持 DB 原狀態** (避免同日 Open 被刷成 Tracking)
  - 若存在且 last_seen < today → **Tracking**
- 本次 run 未出現：
  - 若 `today - last_seen >= close_after_days` (預設 daily=3, weekly=10) → 標成 **Closed**。
  - 標記為 Closed 時**不更新 last_seen**，避免影響後續追蹤。

### 2.7 excel_writer
- pandas 寫檔
- openpyxl 套用：
  - header style
  - freeze panes
  - wrap text
  - filter
  - conditional formatting
  - project color band

---

## 3. Prompt 設計（AI Contract）

### 3.1 Required JSON schema
AI 必須回傳下列 JSON（不得含 markdown code fence）：

```json
{
  "issue": "string",
  "status": ["string", "..."],
  "impact": "string",
  "action": ["string", "..."],
  "owner": "string",
  "priority": "High|Medium|Low",
  "due_date": "YYYY-MM-DD or empty",
  "others": "string"
}
```

### 3.2 Summary formatting for Excel
Python 會將 JSON 轉成可讀的詳細摘要：

```
[Issue]
...

[Status]
- ...

[Impact]
...

[Action]
- ...

[Owner]
...
```

---

## 4. 介面（CLI）

```
python esas.py --mode daily --output-dir C:\Reports --folder Inbox
python esas.py --mode weekly --days 7 --include-closed
```

---

## 5. 錯誤處理與觀測性
- requests error 捕捉 `RequestException`
- HTTP status code 401/403/429/5xx 皆記錄
- AI 回傳非 JSON：
  - 嘗試抽出 JSON substring
  - 失敗則填入 fallback summary + Priority=Medium

---

## 6. 安全性
- API key 透過環境變數或 .env
- 日誌不可記錄完整 email body（可記錄 hash/前 N 字）

---

## 7. Dependencies
- Python 3.10+
- pandas
- openpyxl
- requests
- pywin32（僅 Windows）
- （可選）python-dotenv
