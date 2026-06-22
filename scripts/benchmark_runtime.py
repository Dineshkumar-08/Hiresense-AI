#!/usr/bin/env python3
"""
Benchmark the ranking engine runtime and memory footprint.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import psutil
except ImportError:  # pragma: no cover - optional dependency
    psutil = None


MAX_TIME_LIMIT_SEC = 300.0
MAX_MEMORY_LIMIT_GB = 16.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark HireSense ranking runtime.")
    parser.add_argument(
        "--output",
        default="outputs/benchmark-runtime.json",
        help="Path to the JSON benchmark report.",
    )
    parser.add_argument(
        "--poll-ms",
        type=int,
        default=1000,
        help="Polling interval for memory sampling in milliseconds.",
    )
    return parser.parse_args()


def benchmark_run(output_path: Path, poll_ms: int) -> int:
    peak_rss_bytes = 0
    stop_event = threading.Event()
    tracked_process = psutil.Process() if psutil is not None else None

    def sample_memory() -> None:
        nonlocal peak_rss_bytes
        if tracked_process is None:
            return
        interval = max(poll_ms, 10) / 1000.0
        while not stop_event.is_set():
            try:
                rss = tracked_process.memory_info().rss
                peak_rss_bytes = max(peak_rss_bytes, rss)
            except (psutil.Error, OSError):
                pass
            time.sleep(interval)

    monitor = threading.Thread(target=sample_memory, daemon=True)
    monitor.start()

    start_time = time.perf_counter()
    stdout = ""
    stderr = ""
    returncode = 0
    try:
        from rank import main as rank_main

        original_argv = list(sys.argv)
        sys.argv = ["rank.py"]
        try:
            returncode = rank_main()
        finally:
            sys.argv = original_argv
    except Exception as exc:  # pragma: no cover - surfaced in benchmark output
        returncode = 1
        stderr = repr(exc)
    finally:
        elapsed_time = time.perf_counter() - start_time
        stop_event.set()
        monitor.join(timeout=1.0)
        if tracked_process is not None:
            try:
                peak_rss_bytes = max(peak_rss_bytes, tracked_process.memory_info().rss)
            except (psutil.Error, OSError):
                pass

    report = {
        "command": [sys.executable, "rank.py"],
        "returncode": returncode,
        "elapsed_seconds": round(elapsed_time, 4),
        "peak_memory_bytes": peak_rss_bytes,
        "peak_memory_gb": round(peak_rss_bytes / (1024 ** 3), 4),
        "time_limit_seconds": MAX_TIME_LIMIT_SEC,
        "memory_limit_gb": MAX_MEMORY_LIMIT_GB,
        "time_within_limit": elapsed_time <= MAX_TIME_LIMIT_SEC,
        "memory_within_limit": (peak_rss_bytes / (1024 ** 3)) <= MAX_MEMORY_LIMIT_GB,
        "stdout": stdout,
        "stderr": stderr,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))
    if returncode != 0:
        return returncode
    return 0 if report["time_within_limit"] and report["memory_within_limit"] else 1


if __name__ == "__main__":
    args = parse_args()
    raise SystemExit(benchmark_run(Path(args.output), args.poll_ms))
