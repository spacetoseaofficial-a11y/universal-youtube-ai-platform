import os, tempfile
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config import settings
from .db import Base, engine, get_db, SessionLocal
from .models import Channel, Project, ResearchRun, UploadRecord
from .security import require_admin
from .youtube import make_flow, encrypt_credentials, youtube_service, upload_video
from .research import research_topic

Base.metadata.create_all(bind=engine)
app=FastAPI(title="Universal YouTube AI Platform",version="1.0.0",description="Multi-channel research and YouTube publishing MVP")
app.state.oauth_states={}

@app.on_event("startup")
def seed_default_channels():
    db=SessionLocal()
    try:
        defaults=[
          {"slug":"gojo-verse","name":"Gojo Verse","niche":"Anime powerscaling and VS debates","language":"Hindi/Hinglish","settings":{"script_language":"Hindi/Hinglish","metadata_language":"English","style":"natural conversational, debate-led, evidence-aware"}},
          {"slug":"space-to-sea","name":"SPACE TO SEA","niche":"Space, Earth, ocean science and mysteries","language":"Hindi/Hinglish","settings":{"script_language":"Hindi/Hinglish","metadata_language":"English","style":"curiosity-led, science-first, source-checked"}}
        ]
        for item in defaults:
            if not db.query(Channel).filter_by(slug=item["slug"]).first():
                db.add(Channel(**item))
        db.commit()
    finally:
        db.close()

class ChannelIn(BaseModel):
    slug:str=Field(min_length=2,max_length=80,pattern=r"^[a-z0-9-]+$")
    name:str=Field(min_length=2,max_length=200)
    niche:str=""
    language:str="English"
    settings:dict={}
class ProjectIn(BaseModel):
    title:str=Field(min_length=1,max_length=300)
    topic:str=""
class ResearchIn(BaseModel):
    topic:str=Field(min_length=3,max_length=500)
    project_id:str|None=None

def channel_out(c):
    return {"id":c.id,"slug":c.slug,"name":c.name,"niche":c.niche,"language":c.language,"settings":c.settings,
      "youtube_connected":bool(c.encrypted_credentials),"youtube_channel_id":c.youtube_channel_id,"youtube_channel_title":c.youtube_channel_title}

@app.get("/",response_class=HTMLResponse)
def home():
    return """<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>Universal YouTube AI Platform</title><style>body{font:16px system-ui;max-width:850px;margin:35px auto;padding:0 16px;background:#101827;color:#edf2f7}a{color:#7dd3fc}.box{background:#1e293b;padding:18px;border-radius:12px;margin:14px 0}</style></head><body><h1>Universal YouTube AI Platform</h1><p>Backend is running.</p><div class='box'><h2>API</h2><p><a href='/docs'>Open interactive API docs</a></p><p><a href='/health'>Health check</a></p></div><div class='box'><p>YouTube connection is per channel. Uploads default to private. Public publishing and scheduling require explicit approval.</p></div></body></html>"""

@app.get("/health")
def health(): return {"status":"ok","app":"Universal YouTube AI Platform"}

@app.post("/channels",dependencies=[Depends(require_admin)],status_code=201)
def create_channel(body:ChannelIn,db:Session=Depends(get_db)):
    if db.query(Channel).filter_by(slug=body.slug).first(): raise HTTPException(409,"Channel slug already exists")
    c=Channel(**body.model_dump()); db.add(c); db.commit(); db.refresh(c); return channel_out(c)

@app.get("/channels",dependencies=[Depends(require_admin)])
def list_channels(db:Session=Depends(get_db)):
    return [channel_out(c) for c in db.query(Channel).order_by(Channel.created_at).all()]

@app.post("/channels/{channel_id}/projects",dependencies=[Depends(require_admin)],status_code=201)
def create_project(channel_id:str,body:ProjectIn,db:Session=Depends(get_db)):
    if not db.get(Channel,channel_id): raise HTTPException(404,"Channel not found")
    p=Project(channel_id=channel_id,title=body.title,topic=body.topic); db.add(p); db.commit(); db.refresh(p)
    return {"id":p.id,"channel_id":p.channel_id,"title":p.title,"topic":p.topic,"status":p.status}

@app.post("/channels/{channel_id}/research",dependencies=[Depends(require_admin)])
async def research(channel_id:str,body:ResearchIn,db:Session=Depends(get_db)):
    c=db.get(Channel,channel_id)
    if not c: raise HTTPException(404,"Channel not found")
    if body.project_id and not db.query(Project).filter_by(id=body.project_id,channel_id=channel_id).first(): raise HTTPException(404,"Project not found in this channel")
    try: result=await research_topic(body.topic,c.name,c.niche)
    except Exception as e: raise HTTPException(502,f"Research provider failed: {type(e).__name__}: {e}")
    row=ResearchRun(channel_id=channel_id,project_id=body.project_id,topic=body.topic,youtube_results=result["youtube"].get("items",[]),ai_reviews=result["multi_ai"])
    db.add(row); db.commit(); result["research_id"]=row.id; return result

@app.get("/channels/{channel_id}/research",dependencies=[Depends(require_admin)])
def research_history(channel_id:str,db:Session=Depends(get_db)):
    if not db.get(Channel,channel_id): raise HTTPException(404,"Channel not found")
    return [{"id":r.id,"topic":r.topic,"created_at":r.created_at.isoformat()} for r in db.query(ResearchRun).filter_by(channel_id=channel_id).order_by(ResearchRun.created_at.desc()).limit(50).all()]

@app.get("/auth/youtube/start/{channel_id}",dependencies=[Depends(require_admin)])
def youtube_oauth_start(channel_id:str,db:Session=Depends(get_db)):
    if not db.get(Channel,channel_id): raise HTTPException(404,"Channel not found")
    flow=make_flow(); url,state=flow.authorization_url(access_type="offline",include_granted_scopes="true",prompt="consent")
    app.state.oauth_states[state]=channel_id
    return {"authorization_url":url,"instructions":"Open the URL, select the correct Google account/channel, review requested permissions and approve."}

@app.get("/auth/youtube/callback")
def youtube_oauth_callback(request:Request,db:Session=Depends(get_db)):
    state=request.query_params.get("state")
    channel_id=app.state.oauth_states.pop(state,None) if state else None
    if not channel_id: raise HTTPException(400,"OAuth state is missing, expired, or already used. Start connection again.")
    flow=make_flow(state=state)
    try: flow.fetch_token(authorization_response=str(request.url))
    except Exception as e: raise HTTPException(400,f"Google OAuth failed: {e}")
    c=db.get(Channel,channel_id)
    if not c: raise HTTPException(404,"Channel not found")
    service=build_youtube(flow.credentials)
    me=service.channels().list(part="id,snippet",mine=True).execute()
    items=me.get("items",[])
    if not items: raise HTTPException(400,"No YouTube channel found for the selected Google account")
    chosen=items[0]; c.youtube_channel_id=chosen["id"]; c.youtube_channel_title=chosen["snippet"]["title"]
    c.encrypted_credentials=encrypt_credentials(flow.credentials.to_json()); db.commit()
    return HTMLResponse(f"<h2>YouTube connected successfully</h2><p>Channel: {c.youtube_channel_title}</p><p>Return to the platform.</p>")

def build_youtube(creds):
    from googleapiclient.discovery import build
    return build("youtube","v3",credentials=creds,cache_discovery=False)

@app.get("/channels/{channel_id}/youtube/me",dependencies=[Depends(require_admin)])
def youtube_me(channel_id:str,db:Session=Depends(get_db)):
    c=db.get(Channel,channel_id)
    if not c: raise HTTPException(404,"Channel not found")
    result=youtube_service(c).channels().list(part="id,snippet,statistics",mine=True).execute(); db.commit(); return result

@app.post("/channels/{channel_id}/youtube/upload",dependencies=[Depends(require_admin)])
def youtube_upload(channel_id:str,approved:bool=Form(...),title:str=Form(...),description:str=Form(""),tags:str=Form(""),
                   privacy_status:str=Form("private"),publish_at:str|None=Form(None),video:UploadFile=File(...),db:Session=Depends(get_db)):
    if approved is not True: raise HTTPException(403,"Explicit upload approval is required")
    c=db.get(Channel,channel_id)
    if not c: raise HTTPException(404,"Channel not found")
    suffix=Path(video.filename or "").suffix.lower()
    if suffix not in {".mp4",".mov",".avi",".mkv",".webm"}: raise HTTPException(415,"Supported formats: mp4, mov, avi, mkv, webm")
    fd,tmp=tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd,"wb") as f:
            while chunk:=video.file.read(1024*1024): f.write(chunk)
        result=upload_video(c,tmp,title,description,[x.strip() for x in tags.split(",") if x.strip()],privacy_status,publish_at)
    finally:
        try: os.unlink(tmp)
        except OSError: pass
    vid=result["id"]; db.add(UploadRecord(channel_id=channel_id,youtube_video_id=vid,title=title[:100],privacy_status=privacy_status,publish_at=publish_at)); db.commit()
    return {"status":"uploaded","video_id":vid,"url":f"https://www.youtube.com/watch?v={vid}","privacy_status":privacy_status,"publish_at":publish_at}

@app.get("/channels/{channel_id}/uploads",dependencies=[Depends(require_admin)])
def uploads(channel_id:str,db:Session=Depends(get_db)):
    if not db.get(Channel,channel_id): raise HTTPException(404,"Channel not found")
    return [{"video_id":x.youtube_video_id,"title":x.title,"privacy_status":x.privacy_status,"publish_at":x.publish_at,"created_at":x.created_at.isoformat()} for x in db.query(UploadRecord).filter_by(channel_id=channel_id).order_by(UploadRecord.created_at.desc()).limit(100).all()]
