# Voicifonix — Interactive AI Music Tutor

Voicifonix is a browser-based music learning studio with an AI tutor, mini lessons, a quick-practice quiz, and a microphone-based pitch checker. The pitch checker analyzes audio locally in your browser; microphone audio is not uploaded.

## Features

- **Music tutor:** Ask questions about notes, scales, chords, rhythm, and music theory.
- **Mini lessons:** Use the bundled lessons, or optionally load lessons from Supabase.
- **Quick practice:** Answer short music-reading and theory questions.
- **Pitch checker:** Check a played note using your microphone. Microphone access requires HTTPS (or localhost during development).

## Deploy on Render

Deploy the repository as **one Docker Web Service** using the included `render.yaml` Blueprint or `Dockerfile`. The FastAPI app serves both the frontend (`static/index.html` and its assets) and the `/api/...` endpoints. Do not deploy `static/` as a separate static site: the frontend calls the API on the same origin, and splitting it would require additional routing and configuration.

1. In Render, create a Blueprint from this repository, or create a Docker Web Service connected to this repository.
2. Keep the included Docker build and start configuration. It installs the Python dependencies, packages `main.py` and `static/`, and starts Uvicorn on Render's `PORT`.
3. Set environment variables as needed (see below), then deploy. Render checks `/health` to confirm the service is running.
4. Open the deployed service URL. The frontend is served from `/` and its assets from `/static/`.

### Environment variables

| Variable | Required? | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | No | Enables Gemini-powered tutor answers. Without it, Voicifonix provides built-in demo responses. Keep this secret in Render's environment settings; never commit it. |
| `GEMINI_MODEL` | No | Gemini model name; defaults to `gemini-2.5-flash`. |
| `SUPABASE_URL` | No | Supabase project URL for the optional lesson library. |
| `SUPABASE_ANON_KEY` | No | Supabase anon key used to read public lesson content. Do not use a service-role key. |

Gemini usage may incur charges. If Supabase is not configured or its lesson request fails, Voicifonix falls back to the bundled lessons.

## Optional Supabase lesson library

1. Run [`supabase/schema.sql`](supabase/schema.sql) in the Supabase SQL editor.
2. Add `SUPABASE_URL` and `SUPABASE_ANON_KEY` to the Render service's environment settings.
3. Redeploy if needed. The schema enables row-level security and grants public read access to lesson content; keep privileged keys out of the frontend and repository.

## Local development

Use Python 3.11 or newer. From the repository root:

```bash
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Then open <http://localhost:8000>. Without `GEMINI_API_KEY`, the app still loads and provides demo tutor responses. Browser microphone access is available on localhost.

## Run with Docker

```bash
docker build -t voicifonix .
docker run --rm -p 8000:8000 -e GEMINI_API_KEY="your-key" voicifonix
```

Open <http://localhost:8000>. Omit the `GEMINI_API_KEY` option to use demo tutor responses.

## Optional Cloudflare setup

Cloudflare can be placed in front of Render when using a custom domain. Keep Render as the origin and follow the current Render custom-domain and Cloudflare DNS instructions. Configure available WAF and rate-limiting protections as appropriate. Voicifonix also sends baseline security headers; these are defense in depth, not a replacement for protecting secrets or configuring edge protections.
