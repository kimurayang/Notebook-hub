# NB 研發專案問題追蹤系統 (NB-PT) TODO List

## 階段 1: 環境建置與資料架構
- [x] 1.1 建立後端專案目錄結構
- [x] 1.2 撰寫 `backend/requirements.txt`
- [x] 1.3 定義 SQLAlchemy 模型 (`User`, `Ticket`, `SubTask`)
- [ ] 1.4 初始化 Alembic 並執行資料庫遷移 (設定檔已備妥，待環境安裝後執行)

## 階段 2: 後端核心業務邏輯
- [x] 2.1 實作 JWT 認證與 User API
- [x] 2.2 實作 Ticket 與 SubTask CRUD API
- [x] 2.3 實作 Workflow Engine (狀態跳轉與權限驗證)

## 階段 3: 前端介面開發
- [x] 3.1 建立 React 專案並配置 Tailwind/shadcn
- [x] 3.2 實作身份驗證機制 (Auth Context & Login Page)
- [x] 3.3 實作 API Service 層 (Axios/Fetch 封裝)
- [x] 3.4 實作問題列表頁面 (Dashboard & Filter Bar)
- [x] 3.5 實作問題詳情頁與 Sub-task 呈現

## 階段 4: 整合與測試
- [ ] 4.1 撰寫後端單元測試
- [ ] 4.2 執行端對端 (E2E) 測試與驗證

## 驗證進度紀錄
- [2026-03-06] 初始化 TODO List 與目錄結構。
