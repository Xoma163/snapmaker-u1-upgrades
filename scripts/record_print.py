"""Record the U1 camera while Moonraker reports an active print."""

import argparse
from datetime import datetime
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import signal
import subprocess
from threading import Event
from time import monotonic
from urllib.request import Request, urlopen
from uuid import uuid4


ACTIVE = {"printing", "paused"}
INACTIVE = {"standby", "complete", "cancelled", "error"}
LOG = logging.getLogger("record_print")


def get_status(request):
    with urlopen(request, timeout=5) as response:
        stats = json.load(response)["result"]["status"]["print_stats"]
    state = stats["state"]
    if not isinstance(state, str):
        raise ValueError("Invalid print_stats.state")
    return state, stats.get("filename", "")


def start_recording(ffmpeg, stream, output):
    run = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_" + uuid4().hex[:8]
    folder = output / run
    folder.mkdir()
    with (folder / "ffmpeg.log").open("wb") as errors:
        process = subprocess.Popen(
            [ffmpeg, "-hide_banner", "-loglevel", "warning", "-nostats",
             "-rw_timeout", "10000000", "-i", stream,
             "-map", "0:v:0", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
             "-f", "segment",
             "-segment_time", "600", "-reset_timestamps", "1", "part_%04d.mkv"],
            cwd=folder, stdin=subprocess.PIPE, stderr=errors,
        )
    LOG.info("Recording started: %s", folder)
    return process


def stop_recording(process):
    try:
        process.communicate(b"q\n", timeout=15)
    except subprocess.TimeoutExpired:
        LOG.warning("FFmpeg did not stop in 15 seconds; forcing exit")
        process.kill()
        process.communicate()
    LOG.info("Recording stopped (FFmpeg exit code: %s)", process.returncode)


def monitor(request, ffmpeg, stream, output, interval, shutdown):
    process = None
    previous = None
    try:
        while not shutdown.is_set():
            started = monotonic()
            if process is not None and process.poll() is not None:
                LOG.warning("FFmpeg exited (%s); see ffmpeg.log in last recording folder",
                            process.returncode)
                process.stdin.close()
                process = None

            try:
                state, filename = get_status(request)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                LOG.warning("Cannot read Moonraker status: %s", error)
            else:
                if (state, filename) != previous:
                    LOG.info("Moonraker: %s; file: %r", state, filename)
                    previous = state, filename
                if shutdown.is_set():
                    break
                if state in ACTIVE and process is None:
                    try:
                        process = start_recording(ffmpeg, stream, output)
                    except OSError as error:
                        LOG.error("Cannot start recording: %s", error)
                elif state in INACTIVE and process is not None:
                    stop_recording(process)
                    process = None

            shutdown.wait(max(0, interval - (monotonic() - started)))
    finally:
        if process is not None:
            stop_recording(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--moonraker", required=True, help="Moonraker base URL, e.g. http://printer.local")
    parser.add_argument("--stream", help="HTTP H.264 stream URL (defaults to /webcam/stream.h264 on the Moonraker host)")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data/output/print-recordings")
    parser.add_argument("--interval", type=int, default=60, help="Status poll interval in seconds")
    args = parser.parse_args()
    if args.interval < 1:
        parser.error("--interval must be at least 1 second")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("ffmpeg not found on PATH")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), RotatingFileHandler(
            output / "recorder.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        )],
    )
    base = args.moonraker.rstrip("/")
    request = Request(base + "/printer/objects/query?print_stats")
    api_key = os.environ.get("MOONRAKER_API_KEY")
    if api_key:
        request.add_header("X-Api-Key", api_key)

    shutdown = Event()
    signal.signal(signal.SIGINT, lambda *_: shutdown.set())
    signal.signal(signal.SIGTERM, lambda *_: shutdown.set())
    LOG.info("Polling every %s seconds; output: %s", args.interval, output)
    monitor(request, ffmpeg, args.stream or base + "/webcam/stream.h264",
            output, args.interval, shutdown)


if __name__ == "__main__":
    main()
