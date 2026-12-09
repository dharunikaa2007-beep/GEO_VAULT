
import sys
import threading
import subprocess
from pathlib import Path

import serial

ROOT = Path(__file__).resolve().parent
FACE_SCRIPT = ROOT / "face_verify.py"
PORT = "rfc2217://localhost:4000"
BAUD_RATE = 9600

ser = None
verification_lock = threading.Lock()


def verify_face():
    """Run the existing face verifier and send its result to Arduino."""
    if not verification_lock.acquire(blocking=False):
        print("[Python] Face verification is already running.")
        return

    try:
        print("\n[Python] Starting face verification...")
        print("[Python] Look at the camera and press SPACE to verify.")
        print("[Python] Press ESC in the camera window to cancel.")

        try:
            result = subprocess.run(
                [sys.executable, "-u", str(FACE_SCRIPT)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60
            )

            output = result.stdout or ""
            errors = result.stderr or ""

            if output:
                print("\n--- Face verification output ---")
                print(output, end="" if output.endswith("\n") else "\n")

            if errors:
                print("\n--- Face verification errors ---")
                print(errors)

            # Grant access only for an explicit successful result.
            if "RESULT: FACE_OK" in output:
                response = "FACE_OK"
            else:
                response = "FACE_FAIL"

        except subprocess.TimeoutExpired:
            print("[Python] Face verification timed out.")
            response = "FACE_FAIL"

        except Exception as exc:
            print(f"[Python] Face verification error: {exc}")
            response = "FACE_FAIL"

        ser.write((response + "\n").encode("utf-8"))
        ser.flush()
        print(f"[Python] Sent to Arduino: {response}\n")

    finally:
        verification_lock.release()


def read_arduino():
    """Print Arduino messages and start verification when requested."""
    while True:
        try:
            line = ser.readline().decode("utf-8", errors="replace").strip()

            if not line:
                continue

            print(f"\n[Arduino] {line}")

            if line.startswith("AUTH_REQUEST:"):
                verify_face()

        except (serial.SerialException, OSError) as exc:
            print(f"\n[Bridge] Serial connection error: {exc}")
            break
        except Exception as exc:
            print(f"\n[Bridge] Error: {exc}")


def main():
    global ser

    if not FACE_SCRIPT.is_file():
        print(f"ERROR: Face script not found: {FACE_SCRIPT}")
        return

    try:
        print("[Bridge] Connecting to Wokwi on port 4000...")
        ser = serial.serial_for_url(
            PORT,
            baudrate=BAUD_RATE,
            timeout=1
        )

        print("[Bridge] Connected!")
        print("[Bridge] Keep the Wokwi simulation running.")
        print("[Bridge] Enter the PIN below when Arduino requests it.")
        print("[Bridge] Type quit to stop the bridge.\n")

        reader = threading.Thread(target=read_arduino, daemon=True)
        reader.start()

        while True:
            try:
                command = input(
                    "Serial input (PIN when requested, or quit): "
                ).strip()

                if command.lower() == "quit":
                    break

                if command:
                    ser.write((command + "\n").encode("utf-8"))
                    ser.flush()
                    print(f"[Bridge] Sent input: {command}")

            except EOFError:
                break

    except Exception as exc:
        print(f"[Bridge] Could not connect: {exc}")
        print("[Bridge] Check that Wokwi is running and port 4000 is available.")

    finally:
        if ser is not None:
            ser.close()
        print("[Bridge] Stopped.")


if __name__ == "__main__":
    main()
