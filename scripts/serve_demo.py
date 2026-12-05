import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ui_port = os.getenv("PORT", "10000")
    api_port = os.getenv("TRUSTCHAIN_INTERNAL_API_PORT", "8000")
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), env.get("PYTHONPATH")]))
    env["API_URL"] = f"http://127.0.0.1:{api_port}"
    commands = [
        ["uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", api_port],
        ["streamlit", "run", "app/app.py", "--server.headless=true",
         "--server.address=0.0.0.0", f"--server.port={ui_port}"],
    ]

    def stop(_signum, _frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    children = []
    try:
        for command in commands:
            children.append(subprocess.Popen([sys.executable, "-m", *command], cwd=ROOT, env=env))
        while True:
            for child in children:
                if child.poll() is not None:
                    return child.returncode or 1
            time.sleep(0.25)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
