#!/usr/bin/env python3
import argparse
import csv
import io
import pathlib
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REMOTE_SNAPSHOT_COMMAND = ".local/bin/gpu-user-snapshot"


def parse_snapshot(server, text):
    if "__GPU_INVENTORY__" not in text or "__GPU_PROCESSES__" not in text:
        raise ValueError("invalid GPU snapshot")

    inventory_text, process_text = text.split("__GPU_PROCESSES__", 1)
    inventory_text = inventory_text.split("__GPU_INVENTORY__", 1)[1]
    gpus = {}
    for row in csv.reader(io.StringIO(inventory_text.strip())):
        if len(row) < 3:
            continue
        uuid, index, name = (item.strip() for item in row[:3])
        gpus[uuid] = {"gpu_index": index, "gpu_name": name}

    usage = {}
    process_counts = {}
    for row in csv.reader(io.StringIO(process_text.strip())):
        if len(row) < 4:
            continue
        uuid, _pid, username, memory_mib = (item.strip() for item in row[:4])
        if uuid not in gpus or not memory_mib.isdigit():
            continue
        key = (uuid, username or "unknown")
        usage[key] = usage.get(key, 0) + int(memory_mib) * 1024 * 1024
        process_counts[key] = process_counts.get(key, 0) + 1

    result = []
    for uuid, gpu in sorted(gpus.items(), key=lambda item: int(item[1]["gpu_index"])):
        users = [
            (username, memory_bytes, process_counts[(gpu_uuid, username)])
            for (gpu_uuid, username), memory_bytes in usage.items()
            if gpu_uuid == uuid
        ]
        users.sort(key=lambda item: (-item[1], item[0]))
        if not users:
            users = [("Free", 0, 0)]
        for rank, (username, memory_bytes, process_count) in enumerate(users[:2], 1):
            result.append(
                {
                    "server": server,
                    "uuid": uuid,
                    "gpu_index": gpu["gpu_index"],
                    "gpu_name": gpu["gpu_name"],
                    "rank": str(rank),
                    "username": username,
                    "process_count": process_count,
                    "vram_bytes": memory_bytes,
                }
            )
    return result


def _escape_label(value):
    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def _labels(row):
    names = ("server", "uuid", "gpu_index", "gpu_name", "rank", "username")
    return ",".join(f'{name}="{_escape_label(row[name])}"' for name in names)


def render_metrics(rows, poll_success):
    lines = [
        "# HELP gpu_user_vram_bytes GPU memory allocated by a ranked Linux user.",
        "# TYPE gpu_user_vram_bytes gauge",
    ]
    for row in rows:
        labels = _labels(row)
        lines.append(f"gpu_user_vram_bytes{{{labels}}} {row['vram_bytes']}")
    lines.extend(
        [
            "# HELP gpu_user_process_count GPU processes owned by a ranked Linux user.",
            "# TYPE gpu_user_process_count gauge",
        ]
    )
    for row in rows:
        labels = _labels(row)
        lines.append(f"gpu_user_process_count{{{labels}}} {row['process_count']}")
    lines.extend(
        [
            "# HELP gpu_user_poll_success Whether the latest SSH user poll succeeded.",
            "# TYPE gpu_user_poll_success gauge",
        ]
    )
    for server, success in sorted(poll_success.items()):
        lines.append(
            f'gpu_user_poll_success{{server="{_escape_label(server)}"}} {int(bool(success))}'
        )
    return "\n".join(lines) + "\n"


def read_targets(path):
    targets = []
    for raw_line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        if not raw_line or raw_line.startswith("#"):
            continue
        fields = raw_line.split("\t")
        if len(fields) not in (3, 4):
            raise ValueError(f"invalid target row: {raw_line}")
        name, destination, port = fields[:3]
        key_file = fields[3] if len(fields) == 4 and fields[3] else "id_ed25519_teamgpu"
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name + key_file):
            raise ValueError(f"invalid target name or key: {name}")
        if not re.fullmatch(r"[A-Za-z0-9._@:-]+", destination) or not port.isdigit():
            raise ValueError(f"invalid SSH target: {destination}")
        targets.append(
            {
                "name": name,
                "destination": destination,
                "server": destination.rsplit("@", 1)[-1],
                "port": port,
                "key_file": key_file,
            }
        )
    return targets


def poll_target(target, secrets_dir):
    key_path = pathlib.Path(secrets_dir) / target["key_file"]
    command = [
        "ssh",
        "-i",
        str(key_path),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=8",
        "-o",
        "StrictHostKeyChecking=yes",
        "-p",
        target["port"],
        target["destination"],
        REMOTE_SNAPSHOT_COMMAND,
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=20, check=True)
    return parse_snapshot(target["server"], completed.stdout)


class MetricsState:
    def __init__(self):
        self._lock = threading.Lock()
        self._metrics = ""

    def set(self, metrics):
        with self._lock:
            self._metrics = metrics

    def get(self):
        with self._lock:
            return self._metrics


def make_handler(state):
    class MetricsHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/", "/metrics"):
                self.send_error(404)
                return
            payload = state.get().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, _format, *_args):
            return

    return MetricsHandler


def poll_forever(targets, secrets_dir, interval, state):
    rows_by_server = {}
    while True:
        poll_success = {target["server"]: 0 for target in targets}
        with ThreadPoolExecutor(max_workers=max(1, len(targets))) as executor:
            futures = {
                executor.submit(poll_target, target, secrets_dir): target for target in targets
            }
            for future in as_completed(futures):
                target = futures[future]
                try:
                    rows_by_server[target["server"]] = future.result()
                    poll_success[target["server"]] = 1
                except (OSError, subprocess.SubprocessError, ValueError) as error:
                    print(f"{target['server']}: {error}", file=sys.stderr, flush=True)
        rows = [row for server_rows in rows_by_server.values() for row in server_rows]
        state.set(render_metrics(rows, poll_success))
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", required=True)
    parser.add_argument("--secrets-dir", required=True)
    parser.add_argument("--listen", default="127.0.0.1:9840")
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()

    targets = read_targets(args.targets)
    state = MetricsState()
    polling_thread = threading.Thread(
        target=poll_forever,
        args=(targets, args.secrets_dir, args.interval, state),
        daemon=True,
    )
    polling_thread.start()
    host, port = args.listen.rsplit(":", 1)
    ThreadingHTTPServer((host, int(port)), make_handler(state)).serve_forever()


if __name__ == "__main__":
    main()
