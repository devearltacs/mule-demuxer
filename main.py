import gc
import json
import os
import re
import shutil
import subprocess
import time
import zipfile

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI()

# --- CONFIG ---
FFMPEG_CMD = "ffmpeg"
FFPROBE_CMD = "ffprobe"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORAGE_ROOT = os.path.join(BASE_DIR, "storage", "videos")
STATUS_FILE = os.path.join(BASE_DIR, "job_status.json")

current_process = None
last_processed_name = "MULE_EXPORT"

OUT_PATH = os.path.join(STORAGE_ROOT, "EXTRACTED")
UPLOAD_DIR = os.path.join(STORAGE_ROOT, "UPLOADS")
SUBFOLDERS = ["GAMEPLAY", "FACECAM", "SHORTS"]


def setup_folders():
    for p in [UPLOAD_DIR, OUT_PATH] + [os.path.join(OUT_PATH, s) for s in SUBFOLDERS]:
        os.makedirs(p, exist_ok=True)


setup_folders()


def wipe_data():
    gc.collect()
    if os.path.exists(STORAGE_ROOT):
        for item in os.listdir(STORAGE_ROOT):
            if item.endswith(".zip"):
                try:
                    os.chmod(os.path.join(STORAGE_ROOT, item), 0o777)
                    os.remove(os.path.join(STORAGE_ROOT, item))
                except:
                    pass
    for folder in [UPLOAD_DIR, OUT_PATH]:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
            except:
                pass
    setup_folders()


def update_status(data):
    try:
        with open(STATUS_FILE, "w") as f:
            json.dump(data, f)
    except:
        pass


@app.get("/cleanup")
async def manual_cleanup():
    wipe_data()
    update_status({"status": "idle", "percent": 0, "file": "System Cleaned"})
    return {"status": "cleaned"}


def ffmpeg_worker(input_path):
    global current_process, last_processed_name
    try:
        name = os.path.splitext(os.path.basename(input_path))[0]
        last_processed_name = name
        update_status(
            {
                "status": "processing",
                "percent": 0.1,
                "elapsed": "00:00:00",
                "file": name,
            }
        )

        dur_cmd = f'{FFPROBE_CMD} -v error -show_entries format=duration -of csv=p=0 "{input_path}"'
        duration = float(subprocess.check_output(dur_cmd, shell=True).decode().strip())

        track_cmd = f'{FFPROBE_CMD} -v error -select_streams v -show_entries stream=index -of csv=p=0 "{input_path}"'
        tracks = len(
            subprocess.check_output(track_cmd, shell=True).decode().strip().split("\n")
        )

        gp_out = os.path.join(OUT_PATH, "GAMEPLAY", f"GP_{name}.mov")
        fc_out = os.path.join(OUT_PATH, "FACECAM", f"FC_{name}.mov")
        sh_out = os.path.join(OUT_PATH, "SHORTS", f"SH_{name}.mov")

        # --- THE OVERNIGHT CLARITY ENGINE ---
        # -preset p7: Slowest/Best quality
        # -rc constqp -qp 15: Constant quantization (Lossless-leaning)
        # -spatial-aq 1: Keeps texture detail (grass, walls, skin)

        if tracks >= 2:
            cmd = (
                f'{FFMPEG_CMD} -y -progress pipe:1 -i "{input_path}" '
                f'-filter_complex "[0:v:0]split=2[v1][v2]; [v1]crop=1920:1080:0:0[gp_v]; [v2]crop=1920:1080:1920:0[fc_v]; [0:a:0][0:a:1]amix=inputs=2[mixed_a]" '
                # Gameplay: Video Part 1 + Audio Track 1 ONLY
                f'-map "[gp_v]" -map 0:a:1 -c:v h264_nvenc -preset p7 -rc constqp -qp 15 -spatial-aq 1 -c:a pcm_s24le "{gp_out}" '
                # Facecam: Video Part 2 + Audio Track 2 ONLY
                f'-map "[fc_v]" -map 0:a:2 -c:v h264_nvenc -preset p7 -rc constqp -qp 17 -spatial-aq 1 -c:a pcm_s24le "{fc_out}" '
                # Shorts: Vertical Video + Mixed Audio
                f'-map 0:v:1 -map "[mixed_a]" -c:v h264_nvenc -preset p7 -rc constqp -qp 15 -spatial-aq 1 -c:a pcm_s24le "{sh_out}"'
            )
        else:
            cmd = (
                f'{FFMPEG_CMD} -y -progress pipe:1 -i "{input_path}" '
                f'-filter_complex "[0:v:0]split=2[v1][v2]; [v1]crop=1920:1080:0:0[gp_v]; [v2]crop=1920:1080:1920:0[fc_v]" '
                f'-map "[gp_v]" -map 0:a:1 -c:v h264_nvenc -preset p7 -rc constqp -qp 15 -spatial-aq 1 -c:a pcm_s24le "{gp_out}" '
                f'-map "[fc_v]" -map 0:a:2 -c:v h264_nvenc -preset p7 -rc constqp -qp 17 -spatial-aq 1 -c:a pcm_s24le "{fc_out}"'
            )

        current_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            shell=True,
            creationflags=0x08000000,
        )

        for line in current_process.stdout:
            time_match = re.search(r"out_time_ms=(\d+)", line)
            if time_match:
                secs = int(time_match.group(1)) / 1000000
                percent = min(99.9, round((secs / duration) * 100, 1))
                update_status(
                    {
                        "status": "processing",
                        "percent": percent,
                        "elapsed": f"{int(secs // 60):02d}:{int(secs % 60):02d}",
                        "file": name,
                    }
                )

        current_process.wait()
        update_status({"status": "complete", "percent": 100, "file": name})
    except Exception as e:
        update_status({"status": "error", "message": str(e)})


@app.get("/zip")
async def zip_files():
    zip_filename = f"{last_processed_name}.zip"
    zip_path = os.path.join(STORAGE_ROOT, zip_filename)
    if os.path.exists(zip_path):
        try:
            os.remove(zip_path)
        except:
            pass
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as zipf:
        for root, _, files in os.walk(OUT_PATH):
            for file in files:
                if file.endswith(".mov"):
                    zipf.write(os.path.join(root, file), file)
    return FileResponse(
        zip_path, media_type="application/x-zip-compressed", filename=zip_filename
    )


@app.get("/cancel")
async def cancel_task():
    global current_process
    if current_process:
        subprocess.run(f"taskkill /F /T /PID {current_process.pid}", shell=True)
        current_process = None
    update_status({"status": "idle", "percent": 0, "file": "Cancelled"})
    return {"status": "ok"}


@app.post("/upload")
async def upload_video(request: Request, background_tasks: BackgroundTasks):
    wipe_data()
    total = int(request.headers.get("content-length", 0))
    filename = request.headers.get("x-filename", "video.mp4")
    file_path = os.path.join(UPLOAD_DIR, filename)
    received = 0
    with open(file_path, "wb") as f:
        async for chunk in request.stream():
            f.write(chunk)
            received += len(chunk)
            if total > 0:
                update_status(
                    {
                        "status": "uploading",
                        "percent": round((received / total) * 100, 1),
                        "file": filename,
                    }
                )
    background_tasks.add_task(ffmpeg_worker, file_path)
    return {"status": "ok"}


@app.get("/status")
async def get_status():
    if not os.path.exists(STATUS_FILE):
        return {"status": "idle"}
    with open(STATUS_FILE, "r") as f:
        return json.load(f)


app.mount("/", StaticFiles(directory="static", html=True), name="static")
