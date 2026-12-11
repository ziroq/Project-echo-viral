from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)

def test_health():
    r=client.get("/health")
    assert r.status_code==200 and r.json()["status"]=="ok"

def test_home():
    r=client.get("/")
    assert r.status_code==200 and "ECHO VIRAL" in r.text

def test_invalid_job_id():
    assert client.get("/api/jobs/not-valid").status_code==400
