from __future__ import annotations

import hmac
import os
import re
import shutil
import subprocess
import threading
import tempfile
import traceback
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_file

# Register the repository-bundled Arabic font before importing Manim/Pango.
# Render's native Python runtime does not build the Dockerfile, so Docker-only
# font installation is not sufficient.
BASE_DIR = Path(__file__).resolve().parent


def register_bundled_arabic_font() -> str:
    source = BASE_DIR / "Amiri-Regular.ttf"
    if not source.is_file():
        raise RuntimeError(f"ملف الخط العربي غير موجود: {source}")

    font_dir = Path.home() / ".local" / "share" / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    target = font_dir / "Amiri-Regular.ttf"
    if not target.is_file() or target.stat().st_size != source.stat().st_size:
        shutil.copy2(source, target)

    fc_cache = shutil.which("fc-cache")
    if not fc_cache:
        raise RuntimeError("fontconfig (fc-cache) غير متاح في بيئة تشغيل محرك القرآن.")
    subprocess.run([fc_cache, "-f", str(font_dir)], check=True, capture_output=True, text=True)

    fc_match = shutil.which("fc-match")
    if not fc_match:
        raise RuntimeError("fontconfig (fc-match) غير متاح للتحقق من الخط العربي.")
    result = subprocess.run(
        [fc_match, "-f", "%{family}", "Amiri"],
        check=True, capture_output=True, text=True,
    )
    if "Amiri" not in result.stdout:
        raise RuntimeError(f"تعذر تسجيل خط Amiri؛ الخط المطابق حالياً: {result.stdout.strip()}")
    print(f"[fonts] Arabic font registered and verified: {result.stdout.strip()}", flush=True)
    return result.stdout.strip()


ARABIC_FONT_FAMILY = register_bundled_arabic_font()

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
        jobs[job_id] = {"status": "rendering", "progress": 3, "stage": "starting", "message": "تم استلام المهمة وتجهيز بيئة الرندر.", "error": None}

    def report_progress(progress: int, stage: str, message: str):
        with lock:
            current = jobs.get(job_id, {})
            if current.get("status") == "rendering":
                current.update({"progress": max(int(current.get("progress", 0)), int(progress)), "stage": stage, "message": message})
                jobs[job_id] = current

    try:
        # The renderer uses shared Manim working files; serialize renders per instance.
        with render_lock:
            if payload:
                from quran_renderer.render import render_custom
                metadata = render_custom(payload, str(output_path), progress_callback=report_progress)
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
                "progress": 100,
                "stage": "completed",
                "message": "اكتمل الفيديو بنجاح، وهو جاهز للنقل إلى مكتبتك.",
                "error": None,
                "title": title,
                "file": str(output_path),
                "size": output_path.stat().st_size,
                "metadata": metadata,
            }
    except Exception as exc:
        traceback.print_exc()
        with lock:
            jobs[job_id] = {"status": "failed", "progress": 0, "stage": "failed", "message": "توقفت المعالجة بسبب خطأ.", "error": str(exc)}


@app.get("/")
def health():
    return "Quran renderer is running"



@app.get("/catalog")
def catalog():
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401
    from quran_renderer.audio import RECITER_NAMES
    from quran_renderer.config import MOTIF_KEYS, RECITERS, STYLE_PRESETS
    from quran_renderer.data import QURAN_DATA

    surahs = []
    for index, surah in enumerate(QURAN_DATA["data"]["surahs"], start=1):
        surahs.append({
            "number": index,
            "name": surah["name"],
            "english_name": surah.get("englishName", ""),
            "ayah_count": len(surah["ayahs"]),
        })
    return jsonify({
        "surahs": surahs,
        "reciters": [{"id": key, "name": RECITER_NAMES.get(key, key)} for key in RECITERS],
        "styles": [{"id": key, "name": value["name"]} for key, value in STYLE_PRESETS.items()],
        "motifs": MOTIF_KEYS,
        "aspect_ratios": ["9:16"],
        "max_ayahs_per_video": 5,
    })


@app.post("/estimate")
def estimate_render():
    if not authorized():
        return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "يجب إرسال بيانات تقدير صالحة."}), 400
    try:
        surah = int(payload["surah"])
        ayah_start = int(payload["ayah_start"])
        ayah_end = int(payload["ayah_end"])
        reciter = str(payload.get("reciter") or "ar.husary")
        from quran_renderer.audio import RECITER_NAMES, download_audio
        from quran_renderer.config import RECITERS
        from mutagen.mp3 import MP3
        from quran_renderer.data import QURAN_DATA

        if not 1 <= surah <= len(QURAN_DATA["data"]["surahs"]):
            raise ValueError("رقم السورة غير صالح.")
        ayah_count = len(QURAN_DATA["data"]["surahs"][surah - 1]["ayahs"])
        if not 1 <= ayah_start <= ayah_end <= ayah_count or ayah_end - ayah_start > 4:
            raise ValueError("اختر نطاقاً صحيحاً من آية واحدة إلى خمس آيات.")
        if reciter not in RECITERS:
            raise ValueError("القارئ المحدد غير مدعوم.")

        durations = []
        with tempfile.TemporaryDirectory(prefix="nasamat-estimate-") as temp_dir:
            for number in range(ayah_start, ayah_end + 1):
                audio_path = Path(temp_dir) / f"ayah-{number}.mp3"
                download_audio(surah, number, str(audio_path), reciter=reciter)
                durations.append(float(MP3(str(audio_path)).info.length))
        total = round(sum(durations), 2)
        return jsonify({
            "estimated_duration_seconds": round(total),
            "estimated_duration_exact": total,
            "ayah_count": len(durations),
            "reciter": reciter
        })
    except (KeyError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc) or "بيانات التقدير غير صالحة."}), 400
    except Exception as exc:
        return jsonify({"error": "تعذر حساب مدة التلاوة حالياً.", "details": str(exc)[:200]}), 502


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

    requested_job_id = payload.pop("job_id", None) if payload else None
    if requested_job_id is not None and (
        not isinstance(requested_job_id, str) or
        not re.fullmatch(r"[a-f0-9-]{32,36}", requested_job_id)
    ):
        return jsonify({"error": "معرّف المهمة غير صالح."}), 400
    job_id = requested_job_id or uuid.uuid4().hex
    with lock:
        existing = jobs.get(job_id)
        if existing and existing.get("status") in {"queued", "rendering", "completed"}:
            return jsonify({"job_id": job_id, "status": existing["status"], "reused": True}), 200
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
