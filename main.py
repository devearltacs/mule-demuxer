import json
import os
import shutil
import subprocess
import time
import uuid
import zipfile

from fastapi import BackgroundTasks, FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from mule_ffmpeg import MuleFFmpeg

app = FastAPI()

STORAGE = "storage"
UPLOAD_DIR = os.path.join(STORAGE, "uploads")
EXPORT_DIR = os.path.join(STORAGE, "exports")
REGISTRY_FILE = os.path.join(STORAGE, "registry.json")

for p in [UPLOAD_DIR, EXPORT_DIR]:
    os.makedirs(p, exist_ok=True)

progress_store = {}


def get_reg():
    if not os.path.exists(REGISTRY_FILE):
        return []
    with open(REGISTRY_FILE, "r") as f:
        return json.load(f)


def set_reg(data):
    with open(REGISTRY_FILE, "w") as f:
        json.dump(data, f)


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())[:6]
    save_path = os.path.join(UPLOAD_DIR, f"{file_id}_{file.filename}")
    with open(save_path, "wb") as b:
        shutil.copyfileobj(file.file, b)
    mule = MuleFFmpeg(save_path)
    entry = {
        "id": file_id,
        "filename": file.filename,
        "path": save_path,
        "size": os.stat(save_path).st_size,
        "v_tracks": len(mule.get_video_streams()),
        "created": time.time(),
        "status": "Ready",
        "download": None,
    }
    reg = get_reg()
    reg.append(entry)
    set_reg(reg)
    return entry


@app.get("/files")
async def list_files():
    return get_reg()


@app.get("/progress")
async def get_progress():
    return progress_store


@app.post("/process")
async def process_batch(req: Request, bg: BackgroundTasks):
    data = await req.json()
    bg.add_task(run_batch_logic, data["ids"], data["editor"])
    return {"ok": True}


@app.post("/reset")
async def reset_system():
    # Thorough cleanup
    if os.path.exists(STORAGE):
        shutil.rmtree(STORAGE)
    for p in [UPLOAD_DIR, EXPORT_DIR]:
        os.makedirs(p, exist_ok=True)
    if os.path.exists(REGISTRY_FILE):
        os.remove(REGISTRY_FILE)
    global progress_store
    progress_store = {}
    return {"status": "System Reset"}


def run_batch_logic(ids, editor):
    global progress_store
    reg = get_reg()
    zip_name = f"MULE_BATCH_{int(time.time())}.zip"
    zip_path = os.path.join(EXPORT_DIR, zip_name)

    # Immediate state update
    for f in reg:
        if f["id"] in ids:
            f["status"] = "Processing"
    set_reg(reg)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as zipf:
        for file_id in ids:
            f = next(item for item in reg if item["id"] == file_id)
            mule = MuleFFmpeg(f["path"])
            v_indices = mule.get_video_streams()
            for i, v_idx in enumerate(v_indices):
                label = "Gameplay" if i == 0 else ("Shorts" if i == 1 else f"Track_{i}")
                out_name = f"{label}_{f['filename']}.mov"
                temp_path = os.path.join(EXPORT_DIR, out_name)
                for p in mule.extract_with_progress(v_idx, temp_path, editor):
                    progress_store[file_id] = p
                zipf.write(temp_path, arcname=os.path.join(f["filename"], out_name))
                os.remove(temp_path)
            f["status"] = "Done"
            f["download"] = f"/download/{zip_name}"
            set_reg(reg)


@app.get("/download/{filename}")
async def download(filename: str):
    return FileResponse(os.path.join(EXPORT_DIR, filename), filename=filename)


app.mount("/", StaticFiles(directory="static", html=True))

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
