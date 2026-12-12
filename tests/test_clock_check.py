"""Check that an unreadable container clock is never treated as synchronized."""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/clock_check.sh"


def measure(fake_docker):
    command = f'source "$1"; date() {{ echo 1000; }}; docker() {{ {fake_docker}; }}; clock_skew'
    return subprocess.run(
        ["bash", "-o", "pipefail", "-c", command, "_", str(SCRIPT)], capture_output=True, text=True
    )


def test_clock_difference():
    result = measure("echo 900")
    assert result.returncode == 0
    assert result.stdout.strip() == "100"


def test_missing_or_invalid_clock_fails_closed():
    for fake_docker in ("return 1", "echo invalid", "echo ''"):
        result = measure(fake_docker)
        assert result.returncode != 0


def test_slow_docker_exec_cannot_mask_clock_skew(tmp_path):
    counter = tmp_path / "counter"
    counter.write_text("0")
    command = (
        'source "$1"; counter_path="$2"; date() { n=$(cat "$counter_path"); '
        'if [ "$n" = 0 ]; then echo 1 > "$counter_path"; echo 1000; else echo 1300; fi; }; '
        "docker() { echo 1000; }; clock_skew"
    )
    result = subprocess.run(
        ["bash", "-o", "pipefail", "-c", command, "_", str(SCRIPT), str(counter)],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
