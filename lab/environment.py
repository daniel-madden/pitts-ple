import os
import platform
import shutil
import subprocess
from pathlib import Path

from .storage import PLE, ROOT


def command(*args, cwd=ROOT):
    try:
        return subprocess.check_output(
            args, cwd=cwd, timeout=4, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def inspect():
    mem = (
        int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
        * 1024
    )
    cpu = len(os.sched_getaffinity(0))
    cg = Path("/sys/fs/cgroup")
    if (cg / "cpu.max").exists():
        q, p = (cg / "cpu.max").read_text().split()
        if q.isdigit():
            cpu = min(cpu, int(q) / int(p))
    if (cg / "memory.max").exists():
        limit = (cg / "memory.max").read_text().strip()
        if limit.isdigit():
            mem = min(mem, int(limit) - int((cg / "memory.current").read_text()))
    return {
        "System": f"{platform.system()} · {platform.machine()}",
        "CPUs": cpu,
        "Available memory": f"{mem / 2**30:.1f} GiB",
        "Free disk": f"{shutil.disk_usage(ROOT).free / 2**30:.1f} GiB",
        "GPU": command("nvidia-smi", "--query-gpu=name", "--format=csv,noheader")
        or "Unknown",
        "Python": platform.python_version(),
        "Git": command("git", "--version"),
        "uv": command("uv", "--version"),
        "Docker": command("docker", "info", "--format", "{{.ServerVersion}}")
        or "Start Docker Engine",
        "Harbor": command("harbor", "--version")
        or "Install Harbor 0.20.0 with websockets",
        "PLE": command("git", "rev-parse", "HEAD", cwd=PLE)
        if (PLE / "kit").is_dir()
        else "Run scripts/upstream.sh",
    }
