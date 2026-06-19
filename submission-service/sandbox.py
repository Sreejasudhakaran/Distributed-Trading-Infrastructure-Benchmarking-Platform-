import docker
import os
import shutil
import uuid
import httpx

client = docker.from_env()

SUBMISSIONS_DIR = "submissions"
SANDBOX_IMAGE_BASE = "contestant-sandbox"

def build_and_run(cpp_filepath: str) -> dict:
    submission_id = str(uuid.uuid4())[:8]
    build_dir = os.path.join(SUBMISSIONS_DIR, submission_id)
    os.makedirs(build_dir, exist_ok=True)

    # Copy contestant code + Dockerfile into a temp build context
    shutil.copy(cpp_filepath, os.path.join(build_dir, "submission.cpp"))
    shutil.copy("compiler/Dockerfile.sandbox", os.path.join(build_dir, "Dockerfile"))

    image_tag = f"{SANDBOX_IMAGE_BASE}:{submission_id}"

    # Build the image — compilation happens here
    try:
        image, build_logs = client.images.build(
            path=build_dir,
            tag=image_tag,
            rm=True
        )
    except docker.errors.BuildError as e:
        return {"status": "compile_error", "detail": str(e)}

    # Run with strict resource limits
    try:
        container = client.containers.run(
            image_tag,
            detach=True,
            cpu_period=100000,
            cpu_quota=100000,       # 1 full CPU core
            mem_limit="256m",
            memswap_limit="256m",   # disable swap
            pids_limit=64,          # prevent fork bombs
            network_mode="bridge",
            read_only=True,
            tmpfs={"/tmp": "size=64m"},
            ports={"8080/tcp": None}  # auto-assign host port
        )
    except docker.errors.ContainerError as e:
        return {"status": "runtime_error", "detail": str(e)}

    container.reload()
    host_port = container.ports.get("8080/tcp")

    return {
        "status": "running",
        "submission_id": submission_id,
        "container_id": container.id[:12],
        "host_port": host_port[0]["HostPort"] if host_port else None
    }


def stop_container(container_id: str):
    try:
        container = client.containers.get(container_id)
        container.stop(timeout=5)
        container.remove()
    except docker.errors.NotFound:
        pass

BOT_FLEET_URL = "http://bot-fleet:8001"

async def trigger_load_test(submission_id: str, host_port: str):
    import asyncio
    await asyncio.sleep(3)  # wait for container to bind
    
    target_url = f"http://host.docker.internal:{host_port}"
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            resp = await client.post(
                f"{BOT_FLEET_URL}/start-load-test",
                json={
                    "target_url": target_url,
                    "submission_id": submission_id,
                    "num_bots": 50,
                    "orders_per_bot": 20
                }
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}