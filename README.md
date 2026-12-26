# Voici-Fonix — Audio Engine

The pitch/harmony backend for the Voici-Fonix SATB vocal analyzer. It does not
use Spleeter or any ML stem-separation model — it uses `librosa` pYIN pitch
tracking and chroma-based key detection to analyze a voice or song, then
pitch-shifts the melody into each SATB part's comfortable tessitura.

## Endpoints

- `GET /health` — liveness check; also reports whether Supabase env vars are set.
- `POST /api/analyze` — upload an audio file, get back its detected pitch/note,
  musical key, duration and sample rate.
- `POST /api/split` — upload an audio file (optionally a `start_sec`/`end_sec`
  window), render it into soprano/alto/tenor/bass versions, upload them to the
  `voice-parts` Supabase Storage bucket, and insert a row into
  `separated_stems`. If `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` are not
  set, it still renders the four parts and returns them (HTTP 503, "degraded")
  instead of failing outright — useful for local testing.

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `SUPABASE_URL` | No | Project URL, for persisting rendered parts |
| `SUPABASE_SERVICE_ROLE_KEY` | No | Service-role key — server-side only, never shipped to a client |
| `PORT` | Set by Render | The server binds to this at runtime (see `Dockerfile`) |

## Deploy on Render

Already wired as the `voici-fonix_gh` Docker web service — this repo's
`Dockerfile` installs `ffmpeg`/`libsndfile1` (needed by `librosa`/`soundfile`),
installs `requirements.txt`, and starts Uvicorn on Render's `$PORT`. `render.yaml`
is included for reference/Blueprint use.

## Local development

```bash
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
