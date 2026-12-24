from __future__ import annotations

import hmac
import os
import threading
import traceback
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_file

import Quran

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

API_KEY = os.getenv("RENDERER_API_KEY", "").strip()
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "renderer_output"
OUTPUT_DIR.mkdir(exist_ok=True)

jobs: dict[str, dict] = {}
lock = threading.Lock()
render_lock = threading.Lock()


def authorized():
    if not API_KEY:
        return False
    return hmac.compare_digest(request.headers.get("X-Renderer-Key", ""), API_KEY)


def run_render(job_id: str, payload: dict | None = None):
    output_path = OUTPUT_DIR / f"{job_id}.mp4"
    with lock:
        jobs[job_id] = {"status": "rendering", "error": None}

    try:
        # The renderer uses shared Manim working files; serialize renders per instance.
        with render_lock:
            if payload:
                from quran_renderer.render import render_custom
                metadata = render_custom(payload, str(output_path))
                title = metadata["title"]
            else:
                Quran.render_one(str(output_path))
                title_file = BASE_DIR / "title.txt"
                title = title_file.read_text(encoding="utf-8").strip() if title_file.exists() else ""
                metadata = {}

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RuntimeError("لم يتم إنشاء ملف الفيديو")

        with lock:
            jobs[job_id] = {
                "status": "completed",
                "error": None,
                "title": title,
                "file": str(output_path),
                "size": output_path.stat().st_size,
                "metadata": metadata,
            }
    except Exception as exc:
        traceback.print_exc()
        with lock:
            jobs[job_id] = {"status": "failed", "error": str(exc)}


@app.get("/")
def health():
    return "Quran renderer is running"


@app.post("/render")
def start_render():
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if payload is not None:
        if not isinstance(payload, dict):
            return jsonify({"error": "يجب إرسال كائن JSON صالح."}), 400
        required = {"surah", "ayah_start", "ayah_end"}
        if not required.issubset(payload):
            return jsonify({"error": "بيانات السورة ونطاق الآيات مطلوبة."}), 400
        for field in ("surah", "ayah_start", "ayah_end"):
            if isinstance(payload[field], bool) or not isinstance(payload[field], int):
                return jsonify({"error": "أرقام السورة والآيات يجب أن تكون أعداداً صحيحة."}), 400
        if payload["surah"] < 1 or payload["ayah_start"] < 1 or payload["ayah_end"] < payload["ayah_start"]:
            return jsonify({"error": "نطاق السورة والآيات غير صالح."}), 400

    job_id = uuid.uuid4().hex
    with lock:
        jobs[job_id] = {"status": "queued", "error": None}

    threading.Thread(target=run_render, args=(job_id, payload), daemon=True).start()
    return jsonify({"job_id": job_id, "status": "queued"}), 202


@app.get("/render/<job_id>")
def render_status(job_id):
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401

    with lock:
        job = jobs.get(job_id)

    if job is None:
        return jsonify({"error": "job_not_found"}), 404

    result = {"job_id": job_id, **job}
    if job.get("status") == "completed":
        result["download_path"] = f"/render/{job_id}/download"
    return jsonify(result)


@app.get("/render/<job_id>/download")
def download_render(job_id):
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401

    with lock:
        job = jobs.get(job_id)

    if not job or job.get("status") != "completed":
        return jsonify({"error": "video_not_ready"}), 409

    path = Path(job["file"])
    if not path.exists():
        return jsonify({"error": "video_file_missing"}), 404

    return send_file(
        path,
        mimetype="video/mp4",
        as_attachment=True,
        download_name=f"Quran_{job_id}.mp4",
    )


@app.delete("/render/<job_id>")
def cleanup_render(job_id):
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401

    with lock:
        job = jobs.pop(job_id, None)

    if not job:
        return jsonify({"error": "job_not_found"}), 404

    file_path = job.get("file")
    if file_path:
        try:
            Path(file_path).unlink(missing_ok=True)
        except OSError as exc:
            return jsonify({"error": "cleanup_failed", "details": str(exc)}), 500

    return jsonify({"status": "deleted", "job_id": job_id})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
