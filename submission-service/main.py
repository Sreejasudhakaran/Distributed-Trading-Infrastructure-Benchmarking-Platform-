from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import os
import shutil
from sandbox import build_and_run, stop_container, trigger_load_test

app = FastAPI()

SUBMISSIONS_DIR = "submissions"
os.makedirs(SUBMISSIONS_DIR, exist_ok=True)


@app.post("/submit")
async def submit_code(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None
):
    if not file.filename.endswith(".cpp"):
        raise HTTPException(status_code=400, detail="Only .cpp files accepted")

    temp_path = os.path.join(SUBMISSIONS_DIR, file.filename)
    with open(temp_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    result = build_and_run(temp_path)

    if result["status"] == "compile_error":
        raise HTTPException(status_code=422, detail=result["detail"])

    # Auto-trigger load test in background once container is up
    if result.get("host_port"):
        background_tasks.add_task(
            trigger_load_test,
            submission_id=result["submission_id"],
            host_port=result["host_port"]
        )

    return JSONResponse(content=result)


@app.delete("/container/{container_id}")
async def teardown(container_id: str):
    stop_container(container_id)
    return {"status": "stopped", "container_id": container_id}


@app.get("/health")
async def health():
    return {"status": "ok"}