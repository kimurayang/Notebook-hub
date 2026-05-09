# ESAS – Email Summary Automation System (Copilot Hybrid)

> **版本**：v2.0 (Power Automate Hybrid design)
> 
> **架構**：Outlook → Power Automate (AI Builder) → ESAS_temp.xlsx → Python Orchestrator → 最終 Excel 報表

---

## 1. 目標（Objective）
建立一套可穩定每日/每週執行的自動化系統：
- 從 Outlook 抓取指定範圍信件（每日/每週）
- 由 AI 產生「工程可執行」的詳細摘要（含 Issue/Status/Impact/Action/Owner）
- 由 Python 實作可控的商業邏輯（去重、分類、Priority、Status、Due Date）
- 自動輸出 Excel 追蹤報表（含色彩與篩選友善格式）

---

## 2. 使用者（Users / Persona）
- **RD**：快速掌握技術問題、責任分工、待辦與風險
- **PM**：追蹤時程、風險（Priority）、跨天狀態（Status）
- **Manager**：看 Top issues + risk 的 weekly 概況

---

## 3. 範圍（Scope）
### In-scope
- Power Automate: Outlook 抓信與 AI Builder 摘要 (無須 API Key)
- 暫存 Excel: Power Automate 寫入的標準 Table (需包含 ConversationId)
- Data processing (Python): 讀取暫存 Excel，執行 Project 分類、狀態追蹤 (SQLite)、以及去重
- Excel 報表輸出（每日/每週）+ 條件格式（顏色）
- 排程：Windows Task Scheduler 觸發 Python 腳本讀取同步後的 OneDrive 資料夾

### Out-of-scope（v1）
- Teams/Planner/Jira 自動建單（可列 v2）
- Web dashboard（Power BI 可列 v2）

---

## 4. 報表欄位（Data Model）
| 欄位 | 說明 |
|---|---|
| Project | 主旨/內容關鍵字分類（可配置） |
| 主旨 | Email subject |
| 摘要內容 | **詳細摘要**（含 Issue/Status/Impact/Action/Owner） |
| 負責人員 | AI抽取（RD/PM/EE/NV/Vendor...） |
| Action Item | AI抽取的具體待辦（條列/一句話） |
| Others | 風險、補充、連結、附件提示 |
| Priority | High/Medium/Low（AI + rule hybrid） |
| Status | Open/Tracking/Closed（跨天追蹤） |
| Due Date | AI抽取或由人手回填（格式化） |

---

## 5. 功能需求（Functional Requirements）
### FR1 Email Extraction
- 支援 `daily`（預設抓今天）與 `weekly`（預設抓最近 7 天）
- 可指定時間窗（--since / --days）
- 可指定 Outlook 資料夾（預設 Inbox）

### FR2 Thread Deduplication
- 優先使用 Outlook 原生欄位 `ConversationID` / `ConversationTopic`
- 若抓不到 ConversationID（例如測試資料），使用正規化主旨 + Sender 的 fallback key

### FR3 AI Summary (Copilot)
- AI 必須輸出 **嚴格 JSON**（便於解析與落欄）
- 內容必須足夠讓 RD/PM **不需回去翻信**即可決策

### FR4 Data Processing
- Project 分類（可配置 mapping）
- Priority：AI + rule 規則覆蓋（fail/delay/BSOD/incident 等強制 High）
- Status tracking：必須有持久化（SQLite）避免每次執行「失憶」
  - 同日重跑時維持原狀態，跨日再次出現則轉為 Tracking。
  - 加入 Closed 寬限期（--close-after-days），未出現且超過寬限期才標記 Closed，並保留原始 last_seen。

### FR5 Excel Output
- 產出 `Daily_Report_YYYYMMDD.xlsx` 與 `Weekly_Report_YYYYMMDD.xlsx`
- 套用顏色：Priority/Status 條件格式 + Project 色帶
- 支援 filter、freeze header、wrap text

### FR6 Scheduler
- 由 Windows Task Scheduler 每天固定時間（例如 18:00）觸發

---

## 6. 非功能需求（NFR）
- **可靠性**：API失敗需可重試/記錄；不中斷整批產出
- **可觀測性**：logging（INFO/WARN/ERROR）
- **資安**：不得在程式碼 hardcode key；使用環境變數 / .env
- **維護性**：Project mapping、keyword rules、prompt 可配置

---

## 7. 驗收標準（Acceptance Criteria）
- [ ] 每日可自動產出報表（>= 50 封信 5 分鐘內）
- [ ] 同一 conversation 不會重複列（去重正確率高）
- [ ] AI 產出可解析 JSON，欄位不缺失（缺失時有 fallback）
- [ ] Status 跨天追蹤可正確標示 Open/Tracking/Closed
- [ ] Excel 具顏色與可讀性（wrap/filter/freeze）

---

## 8. 風險與對策
- **AI 回傳不符合 JSON** → 加 `response_format=json_object` + parser fallback + logging
- **ConversationID 不可用** → fallback 去重 key
- **公司網路限制** → 支援代理設定（requests proxies）
- **機敏資料** → 僅在內網呼叫企業核准的 Azure OpenAI / Copilot
