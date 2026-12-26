# Voicifonix

Voicifonix analyzes audio pitch with librosa pYIN tracking and musical key with
chroma analysis, then pitch-shifts the melody into soprano, alto, tenor, and
bass ranges. It does not use a stem-separation model. The frontend is hosted
on Render, audio processing runs as a Python service on Google Cloud Run, and
Supabase provides Storage and database persistence.

## Services

- **Render** serves the static app in `frontend/`.
- **Google Cloud Run** runs the FastAPI audio engine from `main.py` using the
  included `Dockerfile`.
- **Supabase** stores rendered parts in the public `voice-parts` Storage bucket
  and records them in `separated_stems`.

The Supabase service-role key is used only by the Cloud Run service. Never add
it to the frontend or commit it to the repository.

## Deploy

1. In Supabase, create a project and a public Storage bucket named
   `voice-parts`. Create the table used by `main.py`:

   ```sql
   create table public.separated_stems (
     id uuid primary key default gen_random_uuid(),
     audio_file_id text not null,
     song_section_id text,
     soprano_url text,
     alto_url text,
     tenor_url text,
     bass_url text,
     status text not null,
     created_at timestamptz not null default now()
   );
   ```

   The bucket must be public because the API returns public audio URLs.
2. Deploy the repository to Cloud Run from the repository root:

   ```sh
   gcloud run deploy voicifonix-audio --source . --region us-central1 \
     --allow-unauthenticated \
     --set-env-vars "SUPABASE_URL=https://YOUR_PROJECT.supabase.co,ALLOWED_ORIGINS=https://voicifonix.onrender.com,ALLOWED_HOSTS=*.run.app,localhost,127.0.0.1" \
     --set-secrets "SUPABASE_SERVICE_ROLE_KEY=SUPABASE_SERVICE_ROLE_KEY:latest"
   ```

   Create the `SUPABASE_SERVICE_ROLE_KEY` secret in Google Secret Manager
   before deployment, and grant the Cloud Run service identity access to read
   it. Copy the deployed service URL.
3. Connect this repository to Render as a Blueprint. Set the `AUDIO_API_URL`
   build environment variable to the Cloud Run service URL. The Blueprint
   builds and publishes only `frontend/`; it does not deploy the Python API.
4. If Render assigns a different frontend URL, update `ALLOWED_ORIGINS` on
   Cloud Run to that exact origin and redeploy the service.

The frontend build requires Node.js and writes a runtime `config.js` from
`AUDIO_API_URL`. For local development, start the API with the command below,
then run `AUDIO_API_URL=http://localhost:8000 node scripts/build-frontend.mjs`
and serve `frontend/` with any static web server.

## Local API development

```sh
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

`GET /health` reports service status and Supabase connectivity. `POST
/api/analyze` detects pitch and key; `POST /api/split` renders and persists the
four voice parts. Audio uploads are limited to 25 MB by default.
