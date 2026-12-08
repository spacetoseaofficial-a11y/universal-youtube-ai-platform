# Universal YouTube AI Platform — MVP

Rebuilt from the uploaded Claude ZIP and the two Bash uploads. The two Bash files had identical SHA-256 hashes. This MVP adds Google OAuth per channel, YouTube public search, optional AI review from OpenAI/Gemini/Anthropic, encrypted OAuth credentials, resumable video upload and scheduled publishing.

## Included
- Multiple channel profiles, projects, and research history.
- YouTube Data API v3 search (requires `YOUTUBE_API_KEY`).
- Independent AI reviews from configured providers only. No provider is treated as connected unless its key is configured.
- Google OAuth with `youtube.upload` and `youtube.readonly` scopes.
- OAuth credentials encrypted at rest.
- Resumable upload. Default privacy is private; scheduled publish uses private + future `publishAt`.
- Explicit `approved=true` required for upload.
- API docs at `/docs`.

## Not yet included
This is not a completed auto-editor. Scene-level lawful clip matching/licensing checks, TTS, timeline rendering, subtitles, thumbnails, detailed QC, YouTube Analytics, and remote ChatGPT MCP OAuth remain future modules. Research results are leads, not proof. Check important facts against primary/authoritative sources.

## Setup
1. Use Python 3.11+ and run `pip install -r requirements.txt`.
2. In Google Cloud Console create a project, enable YouTube Data API v3, configure OAuth consent, create OAuth client type Web application, and add redirect URI `http://localhost:8000/auth/youtube/callback`.
3. Save downloaded OAuth client JSON as `client_secret.json` in this project folder.
4. Copy `.env.example` to `.env`. Generate secrets:
   - `python -c "import secrets; print(secrets.token_urlsafe(48))"` for `APP_SECRET` and a different value for `ADMIN_TOKEN`.
   - `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` for `TOKEN_ENCRYPTION_KEY`.
5. Add `YOUTUBE_API_KEY` and optional AI provider keys. ChatGPT subscription does not automatically include an OpenAI API key; API usage/billing is separate. Never paste keys into chat or commit `.env`.
6. Start: `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
7. Open `http://127.0.0.1:8000/docs`, Authorize with `Bearer YOUR_ADMIN_TOKEN`, then create channel profiles.
8. Call `/auth/youtube/start/{channel_id}`; open returned URL, select the correct Google account/channel and approve permissions.
9. Research with `POST /channels/{id}/research`.
10. Upload via `/channels/{id}/youtube/upload` multipart form. Set `approved=true`. For scheduling, set a future ISO-8601 time with timezone and keep `privacy_status=private`.

## Security
Do not expose this development server publicly or use default secrets. Hosted deployment needs HTTPS, proper user authentication, CSRF/rate limiting, secret management, database migrations and applicable Google OAuth verification. Keep `.env`, OAuth JSON, database and backups private. A parent/guardian may need to supervise account setup, API terms and publishing. Google quota, review, account eligibility and processing may still block uploads.

The app seeds two initial channel profiles on startup: Gojo Verse and SPACE TO SEA. You can add more through `POST /channels`.
