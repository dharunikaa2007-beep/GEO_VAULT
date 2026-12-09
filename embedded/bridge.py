"""
Serial bridge for a PHYSICAL Arduino only.
Do not run this against Wokwi's browser Serial Monitor: they cannot normally
share one serial connection. In Wokwi, type the protocol commands manually.

Install:
    py -m pip install pyserial opencv-contrib-python

Before using:
1. Train and validate face_verify.py with your own permitted test images.
2. Edit SERIAL_PORT below (e.g. COM5) after checking Device Manager.
3. Ensure Arduino baud rate is 9600.
4. This starter bridge asks for the PIN in the terminal, then opens the camera.
"""
from pathlib import Path
import time
import serial
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
AUTHORIZED_DIR = ROOT / "face_data" / "authorized"
MODEL_PATH = ROOT / "lbph_model.yml"
SERIAL_PORT = "COM5"  # CHANGE this to your Arduino's COM port.
BAUD_RATE = 9600
FACE_THRESHOLD = 65.0
CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

def detect_largest_face(gray, detector):
    faces = detector.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return gray[y:y+h, x:x+w]

def face_check(recognizer):
    detector = cv2.CascadeClassifier(CASCADE_PATH)
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("ERROR: camera could not be opened")
        return False
    print("Press SPACE to check face; ESC to reject.")
    passed = False
    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
            view = frame.copy()
            for x, y, w, h in faces:
                cv2.rectangle(view, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(view, "SPACE: verify | ESC: reject", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2)
            cv2.imshow("GeoVault", view)
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                passed = False
                break
            if key == 32:
                face = detect_largest_face(gray, detector)
                if face is None:
                    print("No face detected.")
                    passed = False
                else:
                    label, distance = recognizer.predict(cv2.resize(face, (200, 200)))
                    passed = label == 1 and distance <= FACE_THRESHOLD
                    print(f"LBPH distance={distance:.2f}; passed={passed}")
                break
    finally:
        cam.release()
        cv2.destroyAllWindows()
    return passed

def main():
    if not hasattr(cv2, "face"):
        raise RuntimeError("Install opencv-contrib-python: py -m pip install opencv-contrib-python")
    if not MODEL_PATH.exists():
        raise FileNotFoundError("Run face_verify.py first to create lbph_model.yml")
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(MODEL_PATH))

    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.2) as ser:
        time.sleep(2)  # Arduino resets when serial port opens.
        print(f"Connected on {SERIAL_PORT}. Waiting for AUTH_REQUEST...")
        attempt_id = None
        while True:
            line = ser.readline().decode("utf-8", errors="replace").strip()
            if not line:
                continue
            print("ARDUINO:", line)
            if line.startswith("AUTH_REQUEST:"):
                attempt_id = line.split(":", 1)[1].strip()
                pin = input(f"Enter PIN for attempt {attempt_id}: ").strip()
                ser.write(f"PIN:{attempt_id}:{pin}\n".encode())
            elif line.startswith("FACE_REQUIRED:"):
                current = line.split(":", 1)[1].strip()
                if current != attempt_id:
                    print("Ignoring face request for unexpected attempt.")
                    continue
                passed = face_check(recognizer)
                verdict = "OK" if passed else "FAIL"
                ser.write(f"FACE:{current}:{verdict}\n".encode())
                attempt_id = None

if __name__ == "__main__":
    main()
