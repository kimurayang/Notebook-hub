import pytest
import sys
import os
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# 將後端根目錄加入搜尋路徑
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.core.deps import get_db
from app.models.base import Base

# --- SQLite 測試資料庫設定 ---
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 覆蓋 get_db 依賴
def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

# --- 測試案例 ---
BASE_URL = "http://testserver"

@pytest.mark.anyio
async def test_full_workflow():
    # 建立資料表
    Base.metadata.create_all(bind=engine)

    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as ac:
        # 1. 註冊 SE 帳號
        se_data = {
            "username": "test_se",
            "password": "password123",
            "full_name": "Senior SE",
            "role": "SE"
        }
        response = await ac.post("/register", json=se_data)
        assert response.status_code == 200
        
        # 2. 登入 SE
        login_data = {"username": "test_se", "password": "password123"}
        response = await ac.post("/login", data=login_data)
        assert response.status_code == 200
        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. 建立 Ticket
        ticket_data = {
            "title": "DVT: S3 Resume Fail",
            "description": "System hangs when resuming from S3 mode.",
            "project_name": "Project Apollo",
            "phase": "DVT",
            "severity": "Critical",
            "status": "Open"
        }
        response = await ac.post("/api/v1/tickets/", json=ticket_data, headers=headers)
        assert response.status_code == 200
        ticket_id = response.json()["id"]

        # 4. 更新狀態 (Open -> Analyzing)
        response = await ac.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "Analyzing"}, headers=headers)
        assert response.status_code == 200
        assert response.json()["status"] == "Analyzing"

        # 5. 驗證非法跳轉 (Analyzing -> Verifying 預期失敗)
        response = await ac.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "Verifying"}, headers=headers)
        assert response.status_code == 400
        
    print("\n✅ SQLite 記憶體模式測試成功完成！")

if __name__ == "__main__":
    pytest.main([__file__])
