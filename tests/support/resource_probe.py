"""Only invoked in the optional disposable probe image."""

import os
import resource
import shutil
import time
from pathlib import Path

from .simulator import OUTPUT, harness, session, write


def main():
    start = time.monotonic()
    for path in ("/tmp", "/home/test"):
        (Path(path) / "marker").write_text("fixture")
        print(path, shutil.disk_usage(path))
    assert os.statvfs("/probe").f_flag & os.ST_RDONLY
    with harness(
        {"synthetic": [[write("example")], "done"], "pause": ["stall"]}
    ) as server:
        trial = session(server, "synthetic")
        assert trial["files"][OUTPUT] == b"example" and trial["terminal"] == "done"
        assert session(server, "pause", cancel=True)["terminal"] == "done"
        assert server.startup < 120
        print("startup seconds", server.startup)
        print("processes", len(list(Path("/proc").glob("[0-9]*"))))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "wall seconds",
        time.monotonic() - start,
        "CPU seconds",
        usage.ru_utime + usage.ru_stime,
        "peak KiB",
        usage.ru_maxrss,
    )
    for k in ("cpu.max", "memory.max", "pids.max"):
        print(k, (Path("/sys/fs/cgroup") / k).read_text().strip())


if __name__ == "__main__":
    main()
