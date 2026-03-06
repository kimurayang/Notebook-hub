# NB 研發專案問題追蹤系統 (NB-PT) 測試計畫書

本計畫旨在驗證 NB-PT MVP 版本之核心功能與業務流轉邏輯。

## 1. 測試環境準備
- **資料庫**: 已啟動 PostgreSQL 並執行 Alembic 遷移。
- **後端**: FastAPI 伺服器已啟動 (`uvicorn app.main:app`)。
- **工具**: 建議使用 `pytest` (自動化) 或 `Postman` (手動)。

## 2. 核心功能測試場景 (Test Scenarios)

### 場景 A: 使用者認證與權限 (Auth & RBAC)
- [ ] **TC-01: 使用者註冊** - 驗證不同角色 (SE, Engineer, QA) 是否能成功註冊。
- [ ] **TC-02: 使用者登入** - 驗證登入後是否回傳正確的 JWT Token。
- [ ] **TC-03: 權限隔離** - 驗證 Engineer 角色是否無法建立 Ticket（預期回傳 403）。

### 場景 B: 問題生命週期 (Ticket Workflow)
- [ ] **TC-04: 建立問題** - 由 QA 建立一個新的專案問題，初始狀態應為 `Open`。
- [ ] **TC-05: 指派子任務** - 由 SE 針對該問題建立兩個子任務 (BIOS 與 EE)。
- [ ] **TC-06: 狀態跳轉驗證** - 驗證是否能從 `Open` 跳轉至 `Analyzing` (合法)；驗證是否能從 `Open` 直接跳轉至 `Verifying` (非法，預期 400)。

### 場景 C: 技術對策追蹤 (Technical Tracking)
- [ ] **TC-07: 工程師填寫對策** - BIOS 工程師填寫 Root Cause 與 Injection Version。
- [ ] **TC-08: 跨部門檢視** - 驗證 Ticket 詳情頁是否能同時看到不同部門的對策資訊。

### 場景 D: 結案流程 (Closing Flow)
- [ ] **TC-09: 版本導入驗證** - 當所有子任務完成後，QA 將狀態改為 `Verifying` 並最終 `Closed`。

## 3. 手動測試 API 指令 (cURL 範例)

### 註冊使用者 (SE 角色)
```cmd
curl -X POST "http://localhost:8000/register" -H "Content-Type: application/json" -d "{\"username\":\"se_admin\", \"password\":\"password123\", \"full_name\":\"System Manager\", \"role\":\"SE\"}"
```

### 登入並取得 Token
```cmd
curl -X POST "http://localhost:8000/login" -d "username=se_admin&password=password123"
```
