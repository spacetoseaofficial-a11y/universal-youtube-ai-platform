import json, os, datetime as dt
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from .config import settings
SCOPES=["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube.readonly"]
def _fernet():
    if not settings.token_encryption_key: raise HTTPException(503,"TOKEN_ENCRYPTION_KEY is not configured")
    try: return Fernet(settings.token_encryption_key.encode())
    except Exception: raise HTTPException(500,"TOKEN_ENCRYPTION_KEY is invalid")
def encrypt_credentials(raw): return _fernet().encrypt(raw.encode()).decode()
def decrypt_credentials(raw):
    try: return _fernet().decrypt(raw.encode()).decode()
    except (InvalidToken,ValueError): raise HTTPException(500,"Could not decrypt saved YouTube credentials")
def make_flow(state=None):
    p=Path(settings.google_client_secrets_file)
    if not p.exists(): raise HTTPException(503,f"Google OAuth client JSON not found: {p}")
    from google_auth_oauthlib.flow import Flow
    return Flow.from_client_secrets_file(str(p),scopes=SCOPES,state=state,redirect_uri=settings.youtube_oauth_redirect_uri)
def youtube_service(channel):
    if not channel.encrypted_credentials: raise HTTPException(409,"Connect YouTube to this channel first")
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    info=json.loads(decrypt_credentials(channel.encrypted_credentials))
    creds=Credentials.from_authorized_user_info(info,SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request()); channel.encrypted_credentials=encrypt_credentials(creds.to_json())
    if not creds.valid: raise HTTPException(401,"YouTube authorization expired; reconnect")
    return build("youtube","v3",credentials=creds,cache_discovery=False)
def upload_video(channel,path,title,description,tags,privacy_status="private",publish_at=None,category_id="22"):
    if privacy_status not in {"private","unlisted","public"}: raise HTTPException(422,"Invalid privacy_status")
    if publish_at:
        try:
            when=dt.datetime.fromisoformat(publish_at.replace("Z","+00:00"))
            if when.tzinfo is None: raise ValueError()
        except ValueError: raise HTTPException(422,"publish_at must be ISO-8601 with timezone")
        if when<=dt.datetime.now(dt.timezone.utc): raise HTTPException(422,"publish_at must be in the future")
        if privacy_status!="private": raise HTTPException(422,"Scheduled videos must be private")
    if not os.path.isfile(path): raise HTTPException(404,"Video file not found")
    body={"snippet":{"title":title[:100],"description":description,"tags":tags[:500],"categoryId":category_id},"status":{"privacyStatus":privacy_status}}
    if publish_at: body["status"]["publishAt"]=publish_at
    from googleapiclient.http import MediaFileUpload
    req=youtube_service(channel).videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(path,mimetype="video/*",chunksize=8*1024*1024,resumable=True),notifySubscribers=True)
    response=None
    while response is None: _,response=req.next_chunk()
    return response
