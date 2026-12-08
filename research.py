import asyncio, httpx
from .config import settings
async def youtube_search(topic,max_results=15):
    if not settings.youtube_api_key: return {"configured":False,"message":"YOUTUBE_API_KEY missing","items":[]}
    async with httpx.AsyncClient(timeout=30) as c:
        r=await c.get("https://www.googleapis.com/youtube/v3/search",params={"part":"snippet","q":topic,"type":"video","maxResults":min(max(1,max_results),25),"order":"relevance","key":settings.youtube_api_key}); r.raise_for_status(); data=r.json()
        ids=[x["id"]["videoId"] for x in data.get("items",[]) if x.get("id",{}).get("videoId")]
        details={}
        if ids:
            d=await c.get("https://www.googleapis.com/youtube/v3/videos",params={"part":"snippet,statistics,contentDetails","id":",".join(ids),"key":settings.youtube_api_key}); d.raise_for_status(); details={x["id"]:x for x in d.json().get("items",[])}
    out=[]
    for x in data.get("items",[]):
        vid=x.get("id",{}).get("videoId")
        if not vid: continue
        z=details.get(vid,{})
        out.append({"video_id":vid,"url":f"https://www.youtube.com/watch?v={vid}","title":x["snippet"].get("title"),"channel":x["snippet"].get("channelTitle"),"published_at":x["snippet"].get("publishedAt"),"description":x["snippet"].get("description"),"views":z.get("statistics",{}).get("viewCount"),"duration":z.get("contentDetails",{}).get("duration")})
    return {"configured":True,"items":out}
async def _openai(prompt):
    async with httpx.AsyncClient(timeout=90) as c:
        r=await c.post("https://api.openai.com/v1/responses",headers={"Authorization":f"Bearer {settings.openai_api_key}"},json={"model":settings.openai_model,"input":prompt}); r.raise_for_status(); j=r.json()
    return "\n".join(t.get("text","") for x in j.get("output",[]) for t in x.get("content",[]) if t.get("type")=="output_text")
async def _gemini(prompt):
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    async with httpx.AsyncClient(timeout=90) as c:
        r=await c.post(url,params={"key":settings.gemini_api_key},json={"contents":[{"parts":[{"text":prompt}]}]}); r.raise_for_status(); j=r.json()
    return "\n".join(x.get("text","") for x in j.get("candidates",[{}])[0].get("content",{}).get("parts",[]))
async def _claude(prompt):
    headers={"x-api-key":settings.anthropic_api_key,"anthropic-version":"2023-06-01","content-type":"application/json"}
    async with httpx.AsyncClient(timeout=90) as c:
        r=await c.post("https://api.anthropic.com/v1/messages",headers=headers,json={"model":settings.anthropic_model,"max_tokens":2500,"messages":[{"role":"user","content":prompt}]}); r.raise_for_status(); j=r.json()
    return "\n".join(x.get("text","") for x in j.get("content",[]) if x.get("type")=="text")
async def multi_ai_review(topic,channel_name,niche,videos):
    prompt=(f"Independent YouTube research reviewer. Channel={channel_name}; niche={niche}; topic={topic}. "
      "Analyze the supplied YouTube results as discovery leads, NOT proof. Suggest audience questions, useful angles, repeated claims needing independent verification, and missing evidence. Do not invent facts or sources. Mark claims verified/unverified/disputed based only on supplied evidence. Return research brief, not finished script.\n"+str(videos))
    jobs={}
    if settings.openai_api_key: jobs["openai_chatgpt"]=_openai(prompt)
    if settings.gemini_api_key: jobs["google_gemini"]=_gemini(prompt)
    if settings.anthropic_api_key: jobs["anthropic_claude"]=_claude(prompt)
    if not jobs: return {"status":"not_configured","message":"Add AI provider API keys in .env. ChatGPT subscription does not automatically include an OpenAI API key.","reviews":{}}
    names=list(jobs); vals=await asyncio.gather(*jobs.values(),return_exceptions=True); reviews={}
    for n,v in zip(names,vals): reviews[n]={"status":"error","error":str(v)} if isinstance(v,Exception) else {"status":"ok","review":v}
    return {"status":"completed","reviews":reviews}
async def research_topic(topic,channel_name,niche):
    yt=await youtube_search(topic); ai=await multi_ai_review(topic,channel_name,niche,yt.get("items",[]))
    return {"topic":topic,"youtube":yt,"multi_ai":ai,"warning":"YouTube metadata and AI reviews are research leads, not proof. Verify important claims against primary/authoritative sources."}
