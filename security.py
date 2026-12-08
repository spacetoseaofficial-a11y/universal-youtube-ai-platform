import secrets
from fastapi import Header, HTTPException
from .config import settings
def require_admin(authorization:str|None=Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401,"Missing Bearer token")
    if not secrets.compare_digest(authorization[7:].strip(),settings.admin_token):
        raise HTTPException(401,"Invalid token")
    return True
