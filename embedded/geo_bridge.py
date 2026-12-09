
import os
import sys
import time
import threading
import subprocess
import warnings
from pathlib import Path

from wokwi_client import WokwiClientSync

ROOT = Path(__file__).resolve().parent
DIAGRAM = ROOT / "diagram.json"
FACE_SCRIPT = ROOT / "face_verify.py"

TOKEN = os.getenv("WOKWI_CLI_TOKEN")
FIRMWARE_REMOTE = "GeoVault.hex"

if not TOKEN:
    raise SystemExit(
        "ERROR: WOKWI_CLI_TOKEN is not set in this PowerShell window."
    )

if not DIAGRAM.is_file():
    raise SystemExit(f"ERROR: Missing file: {DIAGRAM}")

if not FACE_SCRIPT.is_file():
    raise SystemExit(f"ERROR: Missing file: {FACE_SCRIPT}")

hex_files = [
    p for p in ROOT.glob("*.ino.hex")
    if "with_bootloader" not in p.name.lower()
]

if not hex_files:
    hex_files = [
        p for p in ROOT.glob("*.hex")
        if "with_bootloader" not in p.name.lower()
    ]

if not hex_files:
    raise SystemExit(
        f"ERROR: No compiled HEX file found in {ROOT}"
    )

FIRMWARE = max(hex_files, key=lambda p: p.stat().st_mtime)

client = WokwiClientSync(TOKEN)
verification_running = threading.Lock()
shutdown = threading.Event()


def verify_face_and_reply():
    """Run face verification and return its result to the simulator."""
    if not verification_running.acquire(blocking=False):
        print("[BRIDGE] Verification already running.", flush=True)
        return

    try:
        print("[BRIDGE] Launching face verification...", flush=True)

        result = subprocess.run(
            [sys.executable, str(FACE_SCRIPT)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.stdout:
            print("[FACE OUTPUT]", result.stdout, flush=True)

        if result.stderr:
            print("[FACE ERRORS]", result.stderr, flush=True)

        if result.returncode == 0 and "RESULT: FACE_OK" in result.stdout:
            response = "FACE_OK\n"
        else:
            response = "FACE_FAIL\n"

        print(
            f"[BRIDGE] Sending {response.strip()} to Arduino.",
            flush=True
        )
        client.serial_write(response)

    except subprocess.TimeoutExpired:
        print("[BRIDGE] Face verification timed out.", flush=True)
        try:
            client.serial_write("FACE_FAIL\n")
        except Exception as exc:
            print(f"[BRIDGE] Could not send failure: {exc}", flush=True)

    except Exception as exc:
        print(f"[BRIDGE] Verification error: {exc}", flush=True)
        try:
            client.serial_write("FACE_FAIL\n")
        except Exception as send_exc:
            print(f"[BRIDGE] Serial write failed: {send_exc}", flush=True)

    finally:
        verification_running.release()


def on_serial_line(raw_line):
    """Print each Arduino line and react to authentication requests."""
    try:
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            return

        print(f"[ARDUINO] {line}", flush=True)

        if line.startswith("AUTH_REQUEST:"):
            print("[BRIDGE] Authentication request received.", flush=True)
            threading.Thread(
                target=verify_face_and_reply,
                daemon=True
            ).start()

    except Exception as exc:
        print(f"[BRIDGE] Serial callback error: {exc}", flush=True)


try:
    print("[BRIDGE] Connecting to Wokwi...", flush=True)
    print(client.connect(), flush=True)

    print("[BRIDGE] Uploading circuit...", flush=True)
    client.upload_file("diagram.json", str(DIAGRAM))

    print(f"[BRIDGE] Uploading firmware {FIRMWARE.name}...", flush=True)
    client.upload_file(FIRMWARE_REMOTE, str(FIRMWARE))

    print("[BRIDGE] Starting simulation...", flush=True)
    client.start_simulation(firmware=FIRMWARE_REMOTE)

    print("[BRIDGE] Starting serial monitor...", flush=True)
    client.serial_monitor(on_serial_line)

    print("[BRIDGE] Advancing simulated time...", flush=True)
    print("[BRIDGE] Press Ctrl+C to stop.", flush=True)

    sim_seconds = 1.0

    while not shutdown.is_set():
        client.wait_until_simulation_time(sim_seconds)
        sim_seconds += 1.0
        time.sleep(0.05)

except KeyboardInterrupt:
    print("\n[BRIDGE] Stopping...", flush=True)

except Exception as exc:
    print(f"\n[BRIDGE] Fatal error: {type(exc).__name__}: {exc}", flush=True)

finally:
    shutdown.set()
    try:
        client.disconnect()
    except Exception as exc:
        print(f"[BRIDGE] Disconnect message: {exc}", flush=True)

    print("[BRIDGE] Stopped.", flush=True)
