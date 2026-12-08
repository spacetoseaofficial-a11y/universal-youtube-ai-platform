import uuid, datetime as dt
from sqlalchemy import String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
def uid(): return uuid.uuid4().hex
def now(): return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
class Channel(Base):
    __tablename__="channels"
    id:Mapped[str]=mapped_column(String(32),primary_key=True,default=uid)
    slug:Mapped[str]=mapped_column(String(80),unique=True,index=True)
    name:Mapped[str]=mapped_column(String(200))
    niche:Mapped[str]=mapped_column(String(200),default="")
    language:Mapped[str]=mapped_column(String(30),default="English")
    settings:Mapped[dict]=mapped_column(JSON,default=dict)
    youtube_channel_id:Mapped[str|None]=mapped_column(String(100),nullable=True)
    youtube_channel_title:Mapped[str|None]=mapped_column(String(200),nullable=True)
    encrypted_credentials:Mapped[str|None]=mapped_column(Text,nullable=True)
    created_at:Mapped[dt.datetime]=mapped_column(DateTime,default=now)
class Project(Base):
    __tablename__="projects"
    id:Mapped[str]=mapped_column(String(32),primary_key=True,default=uid)
    channel_id:Mapped[str]=mapped_column(ForeignKey("channels.id"),index=True)
    title:Mapped[str]=mapped_column(String(300))
    topic:Mapped[str]=mapped_column(Text,default="")
    status:Mapped[str]=mapped_column(String(30),default="research")
    created_at:Mapped[dt.datetime]=mapped_column(DateTime,default=now)
class ResearchRun(Base):
    __tablename__="research_runs"
    id:Mapped[str]=mapped_column(String(32),primary_key=True,default=uid)
    channel_id:Mapped[str]=mapped_column(ForeignKey("channels.id"),index=True)
    project_id:Mapped[str|None]=mapped_column(String(32),nullable=True)
    topic:Mapped[str]=mapped_column(Text)
    youtube_results:Mapped[list]=mapped_column(JSON,default=list)
    ai_reviews:Mapped[dict]=mapped_column(JSON,default=dict)
    created_at:Mapped[dt.datetime]=mapped_column(DateTime,default=now)
class UploadRecord(Base):
    __tablename__="uploads"
    id:Mapped[str]=mapped_column(String(32),primary_key=True,default=uid)
    channel_id:Mapped[str]=mapped_column(ForeignKey("channels.id"),index=True)
    youtube_video_id:Mapped[str]=mapped_column(String(40))
    title:Mapped[str]=mapped_column(String(100))
    privacy_status:Mapped[str]=mapped_column(String(20))
    publish_at:Mapped[str|None]=mapped_column(String(40),nullable=True)
    created_at:Mapped[dt.datetime]=mapped_column(DateTime,default=now)
