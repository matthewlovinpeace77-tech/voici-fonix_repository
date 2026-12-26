import io
import os
import tempfile
from typing import Optional

import numpy as np
import librosa
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

app = FastAPI(title="Voici-Fonix Audio Engine")

# --- Security hardening -----------------------------------------------------
# CORS: locked to real frontend origins only (env-driven, no wildcard). Set
# ALLOWED_ORIGINS as a comma-separated list on the Render service, e.g.
# "https://voicifonix.com,https://app.voicifonix.com".
_default_origins = "http://localhost:3000,http://localhost:5173"
ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", _default_origins).split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

# Host header validation: rejects requests claiming to be for a host this
# service doesn't own (defends against host-header poisoning / cache attacks).
_default_hosts = "voici-fonix-gh.onrender.com,localhost,127.0.0.1"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", _default_hosts).split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

# Rate limiting: per-IP, so one client can't hammer the (CPU-heavy) audio
# endpoints or run up Supabase storage costs.
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))  # 25 MB default


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "microphone=(), camera=(), geolocation=()"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Never leak stack traces / internals to the client.
    return JSONResponse(status_code=500, content={"status": "error", "detail": "Internal server error"})


def _check_upload_size(data: bytes):
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)}MB limit")

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

_supabase = None


def get_supabase():
    """Lazily creates the Supabase client. Returns None if env vars are unset
    so the API still works (degraded: no persistence) in preview/dev."""
    global _supabase
    if _supabase is not None:
        return _supabase
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        return None
    from supabase import create_client

    _supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    return _supabase


# Comfortable center-of-range target for each SATB part (Hz), used when
# pitch-shifting a melody line into that part's tessitura.
VOICE_RANGES = {
    "soprano": (261.63, 1046.50),  # C4 - C6
    "alto": (174.61, 698.46),      # F3 - F5
    "tenor": (130.81, 523.25),     # C3 - C5
    "bass": (87.31, 349.23),       # F2 - F4
}

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl-Schmuckler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def load_audio(data: bytes):
    with tempfile.NamedTemporaryFile(suffix=".audio") as tmp:
        tmp.write(data)
        tmp.flush()
        y, sr = librosa.load(tmp.name, sr=None, mono=True)
    return y, sr


def analyze_pitch(y: np.ndarray, sr: int) -> dict:
    if len(y) < sr * 0.05:
        return {"mean_hz": None, "note": None, "confidence": 0.0}
    f0, _voiced_flag, voiced_prob = librosa.pyin(
        y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"), sr=sr
    )
    mask = ~np.isnan(f0)
    voiced = f0[mask]
    if len(voiced) == 0:
        return {"mean_hz": None, "note": None, "confidence": 0.0}
    mean_hz = float(np.median(voiced))
    return {
        "mean_hz": round(mean_hz, 2),
        "note": librosa.hz_to_note(mean_hz),
        "confidence": round(float(np.mean(voiced_prob[mask])), 3),
    }


def detect_key(y: np.ndarray, sr: int) -> str:
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = chroma.mean(axis=1)
    best_score, best_key = -1.0, "C Major"
    for i in range(12):
        maj_corr = np.corrcoef(np.roll(MAJOR_PROFILE, i), chroma_mean)[0, 1]
        min_corr = np.corrcoef(np.roll(MINOR_PROFILE, i), chroma_mean)[0, 1]
        if maj_corr > best_score:
            best_score, best_key = maj_corr, f"{PITCH_CLASSES[i]} Major"
        if min_corr > best_score:
            best_score, best_key = min_corr, f"{PITCH_CLASSES[i]} Minor"
    return best_key


def render_voice_part(y: np.ndarray, sr: int, part: str, source_hz: Optional[float]) -> np.ndarray:
    lo, hi = VOICE_RANGES[part]
    target_hz = (lo * hi) ** 0.5  # geometric center of the part's comfortable range
    src_hz = source_hz or target_hz
    n_steps = float(np.clip(12 * np.log2(target_hz / src_hz), -12, 12))
    return librosa.effects.pitch_shift(y, sr=sr, n_steps=n_steps)


@app.get("/health")
def health():
    return {"status": "online", "supabase_connected": get_supabase() is not None}


@app.post("/api/analyze")
@limiter.limit("20/minute")
async def analyze_audio(request: Request, file: UploadFile = File(...)):
    data = await file.read()
    _check_upload_size(data)
    y, sr = load_audio(data)
    return {
        "pitch": analyze_pitch(y, sr),
        "key": detect_key(y, sr),
        "duration_sec": round(len(y) / sr, 2),
        "sample_rate": sr,
    }


@app.post("/api/split")
@limiter.limit("5/minute")
async def split_voice_parts(
    request: Request,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    audio_file_id: str = Form(...),
    song_section_id: Optional[str] = Form(None),
    start_sec: Optional[float] = Form(None),
    end_sec: Optional[float] = Form(None),
):
    data = await file.read()
    _check_upload_size(data)
    y, sr = load_audio(data)

    if start_sec is not None and end_sec is not None:
        y = y[int(start_sec * sr): int(end_sec * sr)]

    pitch = analyze_pitch(y, sr)
    sb = get_supabase()
    urls: dict[str, Optional[str]] = {}

    for part in VOICE_RANGES:
        rendered = render_voice_part(y, sr, part, pitch["mean_hz"])
        buf = io.BytesIO()
        sf.write(buf, rendered, sr, format="WAV")
        buf.seek(0)

        if sb:
            path = f"{user_id}/{audio_file_id}/{part}.wav"
            sb.storage.from_("voice-parts").upload(
                path, buf.read(), {"content-type": "audio/wav", "upsert": "true"}
            )
            urls[part] = sb.storage.from_("voice-parts").get_public_url(path)
        else:
            urls[part] = None

    if not sb:
        return JSONResponse(
            status_code=503,
            content={
                "status": "degraded",
                "detail": "SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set — parts were rendered but not persisted",
                "detected_key": detect_key(y, sr),
                "urls": urls,
            },
        )

    sb.table("separated_stems").insert(
        {
            "audio_file_id": audio_file_id,
            "song_section_id": song_section_id,
            "soprano_url": urls.get("soprano"),
            "alto_url": urls.get("alto"),
            "tenor_url": urls.get("tenor"),
            "bass_url": urls.get("bass"),
            "status": "completed",
        }
    ).execute()

    return {"status": "success", "detected_key": detect_key(y, sr), "urls": urls}
