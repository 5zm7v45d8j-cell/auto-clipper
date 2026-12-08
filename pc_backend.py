"""Authenticated local PC API for the Auto-Clipper iOS companion app.

Expose this service only on a trusted private network (e.g. Tailscale). Do not
port-forward it to the public internet.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
INBOX_DIR = BASE_DIR / "media" / "inbox"
CLIPS_DIR = BASE_DIR / "clips_out"
QUEUE_FILE = BASE_DIR / "pending_approval.json"
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
MAX_UPLOAD_BYTES = int(os.getenv("AUTO_CLIPPER_MAX_UPLOAD_BYTES", str(4 * 1024**3)))

app = FastAPI(title="Auto-Clipper PC Backend", version="0.1.0")
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


class JobRequest(BaseModel):
    media_id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    title: str = Field(default="Creator", min_length=1, max_length=80)
    topic: str = Field(default="GTA 6", min_length=1, max_length=120)
    threshold: float = Field(default=0.62, ge=0.0, le=1.0)


class ApprovalRequest(BaseModel):
    approved: bool
    rights_confirmed: bool


def require_token(authorization: Optional[str] = Header(default=None)) -> None:
    configured = os.getenv("AUTO_CLIPPER_API_TOKEN", "").strip()
    if len(configured) < 32:
        raise HTTPException(status_code=503, detail="PC-Backend nicht konfiguriert: AUTO_CLIPPER_API_TOKEN muss mindestens 32 Zeichen haben.")
    expected = f"Bearer {configured}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Ungültiger oder fehlender API-Token.")


def _read_queue() -> dict:
    if not QUEUE_FILE.exists():
        return {"clips": []}
    try:
        data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Freigabe-Warteschlange ist nicht lesbar.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("clips"), list):
        raise HTTPException(status_code=500, detail="Ungültiges Format der Freigabe-Warteschlange.")
    return data


def _write_queue(data: dict) -> None:
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = QUEUE_FILE.with_name(f".{QUEUE_FILE.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, QUEUE_FILE)
    finally:
        temporary.unlink(missing_ok=True)


def _run_job(job_id: str, media_path: Path, title: str, topic: str, threshold: float) -> None:
    output_dir = CLIPS_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(BASE_DIR / "auto_clipper.py"), str(media_path),
        "--streamer", title, "--topic", topic, "--threshold", str(threshold),
        "--output-dir", str(output_dir), "--queue-file", str(QUEUE_FILE),
    ]
    with _jobs_lock:
        _jobs[job_id]["status"] = "processing"
        _jobs[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
    try:
        result = subprocess.run(command, cwd=BASE_DIR, capture_output=True, text=True, timeout=24 * 60 * 60)
        with _jobs_lock:
            _jobs[job_id].update({
                "status": "completed" if result.returncode == 0 else "failed",
                "return_code": result.returncode,
                "log": (result.stdout + "\n" + result.stderr)[-12000:],
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "manifest": str(output_dir / "manifest.json") if (output_dir / "manifest.json").is_file() else None,
            })
    except subprocess.TimeoutExpired:
        with _jobs_lock:
            _jobs[job_id].update({"status": "failed", "error": "Job nach 24 Stunden abgebrochen."})
    except Exception as exc:
        with _jobs_lock:
            _jobs[job_id].update({"status": "failed", "error": str(exc)[:1000]})


@app.get("/health")
def health():
    return {"ok": True, "service": "auto-clipper-pc", "version": app.version}


@app.post("/media/upload", dependencies=[Depends(require_token)])
async def upload_media(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Nicht unterstütztes Videoformat.")
    media_id = str(uuid.uuid4())
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    destination = INBOX_DIR / f"{media_id}{suffix}"
    size = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Video überschreitet das konfigurierte Upload-Limit.")
                output.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    return {"media_id": media_id, "filename": destination.name, "size_bytes": size}


@app.post("/jobs", status_code=202, dependencies=[Depends(require_token)])
def create_job(request: JobRequest, background_tasks: BackgroundTasks):
    matches = list(INBOX_DIR.glob(request.media_id + ".*"))
    media_path = next((p for p in matches if p.suffix.lower() in ALLOWED_EXTENSIONS and p.is_file()), None)
    if media_path is None:
        raise HTTPException(status_code=404, detail="Hochgeladene Quelldatei nicht gefunden.")
    job_id = str(uuid.uuid4())
    job = {
        "job_id": job_id, "media_id": request.media_id, "title": request.title,
        "topic": request.topic, "threshold": request.threshold, "status": "queued",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with _jobs_lock:
        _jobs[job_id] = job
    background_tasks.add_task(_run_job, job_id, media_path, request.title, request.topic, request.threshold)
    return job


@app.get("/jobs", dependencies=[Depends(require_token)])
def list_jobs():
    with _jobs_lock:
        return {"jobs": list(reversed(list(_jobs.values())))[0:100]}


@app.get("/jobs/{job_id}", dependencies=[Depends(require_token)])
def get_job(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job nicht gefunden.")
        return dict(job)


@app.get("/clips", dependencies=[Depends(require_token)])
def list_clips():
    queue = _read_queue()
    return {"clips": [
        {key: item.get(key) for key in (
            "clip_id", "streamer", "start", "end", "duration", "score", "output_file",
            "title", "approval_status", "rights_confirmed", "uploaded_targets"
        )}
        for item in queue["clips"] if isinstance(item, dict)
    ]}


def _clip_path(clip: dict) -> Path:
    raw = Path(str(clip.get("output_file", "")))
    candidate = raw if raw.is_absolute() else BASE_DIR / raw
    resolved = candidate.resolve()
    try:
        resolved.relative_to(CLIPS_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Clip-Pfad liegt außerhalb des Clip-Verzeichnisses.") from exc
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="Clip-Datei noch nicht vorhanden.")
    return resolved


@app.get("/clips/{clip_id}/video", dependencies=[Depends(require_token)])
def get_clip_video(clip_id: str):
    queue = _read_queue()
    clip = next((item for item in queue["clips"] if isinstance(item, dict) and item.get("clip_id") == clip_id), None)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip nicht gefunden.")
    path = _clip_path(clip)
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@app.post("/clips/{clip_id}/approval", dependencies=[Depends(require_token)])
def set_clip_approval(clip_id: str, request: ApprovalRequest):
    if request.approved and not request.rights_confirmed:
        raise HTTPException(status_code=400, detail="Freigabe setzt eine ausdrückliche Rechtebestätigung voraus.")
    queue = _read_queue()
    clip = next((item for item in queue["clips"] if isinstance(item, dict) and item.get("clip_id") == clip_id), None)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip nicht gefunden.")
    clip["approval_status"] = "approved" if request.approved else "rejected"
    clip["rights_confirmed"] = bool(request.rights_confirmed) if request.approved else False
    _write_queue(queue)
    return {"clip_id": clip_id, "approval_status": clip["approval_status"], "rights_confirmed": clip["rights_confirmed"]}
