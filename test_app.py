from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
import uuid

def test_health():
    assert TestClient(app).get('/health').json()['status']=='ok'
def test_auth_required():
    assert TestClient(app).get('/channels').status_code==401
def test_create_channel():
    c=TestClient(app); h={'Authorization':f'Bearer {settings.admin_token}'}
    r=c.post('/channels',headers=h,json={'slug':'test-'+uuid.uuid4().hex[:8],'name':'Test channel'})
    assert r.status_code==201, r.text
