# SDD – ESAS System Design Document (Copilot Hybrid)

> **版本**：v1.1.1

---

## 1. 架構總覽（Architecture）

### 1.1 Runtime location
- **Python Orchestrator（本地）**：
  - Outlook 擷取、去重、分類、Priority/Status/Due Date 處理、Excel 產出
- **AI（雲端/企業端點）**：
  - Azure OpenAI（或企業 Copilot backend）負責語意理解與結構化摘要
- **持久化（本地）**：
  - SQLite（status tracking & 去重 key historical）

### 1.2 Data Flow
1. **Fetch Emails** from Outlook
2. **Deduplicate** by `ConversationID` (preferred)
3. **AI Analyze** email body → returns strict JSON
4. **Data Processing**
   - Project classify
   - Priority hybrid
   - Status tracking with SQLite
   - Normalize Due Date
5. **Export Excel** with formatting

---

## 2. 模組設計（Modules）

### 2.1 config
- 讀取環境變數（或 .env）
- 支援：
  - AZURE_OPENAI_API_KEY
  - AZURE_OPENAI_ENDPOINT (https://{resource}.openai.azure.com)
  - AZURE_OPENAI_DEPLOYMENT
  - AZURE_OPENAI_API_VERSION

### 2.2 outlook_client
- 透過 `win32com.client` 取得 Outlook items
- 欄位：subject, body, sender, received_time, conversation_id, conversation_topic

### 2.3 dedupe
- Key priority:
  1. conversation_id
  2. conversation_topic
  3. normalized_subject + sender (fallback)

### 2.4 ai_client
- 呼叫 Azure OpenAI Chat Completions REST
- 使用 `response_format={"type":"json_object"}`（若端點支援）
- 嚴格 JSON schema
- Retry/backoff
- 完整 logging (status code, response body)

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
