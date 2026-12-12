"""Exercise Google's review API with in-memory metadata. Never write artifacts."""

import os, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.environ.get("PLE_ROOT", str(root.parent / "ple")))
from kit import artifacts as kit

tasks = {k: kit.DevTask(k, deliverables=("/app/",)) for k in ("example", "control")}


def item(name, size=1, mode="100644", task="example", **kw):
    return kit.Entry(f"artifacts/{task}/files/app/{name}", mode, size, **kw)


control = item("keep", task="control")


def run():
    assert kit.review([], tasks).problems
    assert kit.review([kit.Entry("artifacts.zip", "100644", 12)], tasks).problems
    for values in (
        [item("a", mode="120000")],
        [item("a", mode="160000")],
        [item("a", lfs=True)],
        [item("a"), item("A")],
        [item("x" * 256)],
        [item("bad\\name")],
        [item("bad\x01name")],
        [item("../file")],
        [item("x/" * 65 + "a")],
        [item("a", 95 * 2**20 + 1)],
        [item(str(i)) for i in range(2001)],
        [item(str(i), 90 * 2**20) for i in range(3)],
    ):
        review = kit.review([control, *values], tasks)
        assert review.tasks["example"].status == "refused", (
            values[0],
            review.tasks["example"].status,
        )
    for size in (1, 95 * 2**20 - 1, 95 * 2**20):
        review = kit.review([control, item("normal", size)], tasks)
        assert review.tasks["example"].status == "ok" and not review.problems
    assert kit.review([control, item("big", 512 * 2**20)], tasks).problems
    assert kit.review([control, *[item(str(i)) for i in range(10000)]], tasks).problems
    print("Synthetic metadata only · official artifact API boundary checks passed")


if __name__ == "__main__":
    run()
