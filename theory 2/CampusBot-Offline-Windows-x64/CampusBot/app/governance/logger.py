import os
import time
from pathlib import Path

def log_audit(user: str, role: str, skill_name: str, status: str, duration: float, request_id: str):
    """Logs the details of an execution event to both the local project directory and system APPDATA."""
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    log_line = (
        f"{timestamp} | "
        f"Request ID: {request_id} | "
        f"User: {user} | "
        f"Role: {role} | "
        f"Skill: {skill_name} | "
        f"Status: {status} | "
        f"Duration: {duration:.3f}s\n"
    )

    # 1. Write to local project logs folder
    try:
        project_root = Path(__file__).resolve().parents[2]
        local_log_dir = project_root / "logs"
        local_log_dir.mkdir(exist_ok=True)
        local_log_path = local_log_dir / "audit.log"
        with open(local_log_path, "a", encoding="utf-8") as f:
            f.write(log_line)
    except Exception:
        pass  # Silently ignore if folder is read-only

    # 2. Write to system LOCALAPPDATA folder as specified in requirements
    localappdata = os.getenv("LOCALAPPDATA")
    if localappdata:
        try:
            sys_log_dir = Path(localappdata) / "CampusBot Offline" / "logs"
            sys_log_dir.mkdir(parents=True, exist_ok=True)
            sys_log_path = sys_log_dir / "audit.log"
            with open(sys_log_path, "a", encoding="utf-8") as f:
                f.write(log_line)
        except Exception:
            pass
