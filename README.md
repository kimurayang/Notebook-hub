# NB 研發專案問題追蹤系統 (NB-PT)

本專案是一個專為筆記型電腦研發工程師設計的問題追蹤系統，支援 EVT/DVT/PVT 階段的問題管理、根因分析與版本導入追蹤。

## 專案結構
- `backend/`: 使用 FastAPI + SQLAlchemy + PostgreSQL 構建。
- `frontend/`: 使用 React + TypeScript + Tailwind CSS 構建。

## 快速啟動指南

### 1. 後端環境設定
1. 進入後端目錄：
   ```cmd
   cd backend
   ```
2. 安裝相依套件：
   ```cmd
   pip install -r requirements.txt
   ```
3. 設定環境變數：
   將 `.env.example` 複製為 `.env` 並修改資料庫連線資訊：
   ```cmd
   copy .env.example .env
   ```
4. 執行資料庫遷移：
   ```cmd
   alembic revision --autogenerate -m "Initial migration"
   alembic upgrade head
   ```
5. 啟動伺服器：
   ```cmd
   uvicorn app.main:app --reload
   ```

### 2. 前端環境設定
1. 進入前端目錄：
   ```cmd
   cd frontend
   ```
2. 初始化 Vite 專案（若尚未執行）：
   ```cmd
   npm create vite@latest . -- --template react-ts
   ```
3. 安裝相依套件：
   ```cmd
   npm install
   npm install -D tailwindcss postcss autoprefixer
   npx tailwindcss init -p
   ```
4. 啟動開發環境：
   ```cmd
   npm run dev
   ```

## 核心功能說明
- **JWT 認證**：支援 SE、Engineer、QA 三種角色。
- **Ticket 管理**：核心問題追蹤，包含自動狀態流轉驗證。
- **Sub-task 系統**：支援跨部門（BIOS/EE/ME/SW）並行處理同一問題。
- **版本導入追蹤**：強制要求填寫根因與導入版本。
