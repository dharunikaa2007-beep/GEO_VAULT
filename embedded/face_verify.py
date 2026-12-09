
"""
GeoVault Face Verification Module
LBPH face-recognition baseline.

Requirements:
    py -m pip install opencv-contrib-python numpy

Project structure:
    GeoVault/
        face_verify.py
        haarcascade_frontalface_default.xml
        face_data/
            authorized/
                face1.jpg
                face2.jpeg
                ...

Run:
    python face_verify.py

Educational prototype only.
No liveness detection or anti-spoofing.
"""

from pathlib import Path
import sys
import time

import cv2
import numpy as np


# ==================================================
# 1. CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parent

AUTHORIZED_DIR = ROOT / "face_data" / "authorized"

MODEL_PATH = ROOT / "lbph_model.yml"

CASCADE_PATH = ROOT / "haarcascade_frontalface_default.xml"

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp"
}

MINIMUM_IMAGES = 5
FACE_SIZE = (200, 200)
MATCH_THRESHOLD = 65.0


# ==================================================
# 2. LOAD FACE DETECTOR
# ==================================================

def load_detector():
    if not CASCADE_PATH.is_file():
        raise FileNotFoundError(
            "\nHaar Cascade XML file is missing!\n"
            f"Expected location:\n{CASCADE_PATH}\n\n"
            "Download the official file from:\n"
            "https://raw.githubusercontent.com/opencv/"
            "opencv/master/data/haarcascades/"
            "haarcascade_frontalface_default.xml\n\n"
            "Save it next to face_verify.py."
        )

    detector = cv2.CascadeClassifier(
        str(CASCADE_PATH)
    )

    if detector.empty():
        raise RuntimeError(
            "Haar Cascade XML exists but could not be loaded."
        )

    print("Face detector loaded successfully.")
    return detector


# ==================================================
# 3. DETECT LARGEST FACE
# ==================================================

def detect_largest_face(gray, detector):
    if gray is None or gray.size == 0:
        return None

    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80)
    )

    if len(faces) == 0:
        return None

    x, y, w, h = max(
        faces,
        key=lambda item: item[2] * item[3]
    )

    return gray[y:y + h, x:x + w]


# ==================================================
# 4. LOAD TRAINING IMAGES
# ==================================================

def load_training_faces(detector):
    if not AUTHORIZED_DIR.is_dir():
        raise FileNotFoundError(
            f"\nAuthorized image folder not found:\n"
            f"{AUTHORIZED_DIR}\n\n"
            "Create face_data/authorized and place "
            "the authorized person's images inside."
        )

    images = []
    labels = []

    files = sorted(
        path for path in AUTHORIZED_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTENSIONS
    )

    print("\nAuthorized image folder:")
    print(AUTHORIZED_DIR)
    print("Image files found:", len(files))

    if not files:
        raise RuntimeError(
            "No JPG, JPEG, PNG, or BMP images found."
        )

    for path in files:
        image = cv2.imread(str(path))

        if image is None:
            print("SKIPPED - Cannot read:", path.name)
            continue

        gray = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2GRAY
        )

        face = detect_largest_face(
            gray,
            detector
        )

        if face is None:
            print("SKIPPED - No face detected:", path.name)
            continue

        face = cv2.resize(face, FACE_SIZE)

        images.append(face)
        labels.append(1)

        print("OK - Face detected:", path.name)

    print("\nUsable face images:", len(images))

    if len(images) < MINIMUM_IMAGES:
        raise RuntimeError(
            f"Need at least {MINIMUM_IMAGES} usable face images; "
            f"found {len(images)}.\n"
            "Use clear images with varied lighting and angles. "
            "Check which images were skipped above."
        )

    return images, labels


# ==================================================
# 5. TRAIN LBPH MODEL
# ==================================================

def train_model(detector):
    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "cv2.face is missing. Install "
            "opencv-contrib-python in the Python "
            "environment used by IDLE."
        )

    if not hasattr(
        cv2.face, "LBPHFaceRecognizer_create"
    ):
        raise RuntimeError(
            "LBPH face recognizer is unavailable."
        )

    images, labels = load_training_faces(detector)

    recognizer = cv2.face.LBPHFaceRecognizer_create()

    recognizer.train(
        images,
        np.asarray(labels, dtype=np.int32)
    )

    recognizer.write(str(MODEL_PATH))

    print("\nTraining completed successfully.")
    print("Training images:", len(images))
    print("Model saved:", MODEL_PATH)

    return recognizer


# ==================================================
# 6. WEBCAM FACE VERIFICATION
# ==================================================

def verify_once(recognizer, detector):
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        camera.release()
        raise RuntimeError(
            "Camera unavailable. Close other camera apps "
            "and check Windows camera permissions."
        )

    print("\nCamera opened successfully.")
    print("Press SPACE to verify.")
    print("Press ESC to cancel.")

    result = False

    try:
        while True:
            ok, frame = camera.read()

            if not ok or frame is None:
                print("ERROR: Could not read camera frame.")
                break

            gray = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            display = frame.copy()

            faces = detector.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(80, 80)
            )

            for x, y, w, h in faces:
                cv2.rectangle(
                    display,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )

            cv2.putText(
                display,
                "SPACE: Verify | ESC: Cancel",
                (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            cv2.imshow(
                "GeoVault Face Verification",
                display
            )

            key = cv2.waitKey(1) & 0xFF

            if key == 27:
                print("Verification cancelled.")
                break

            if key == 32:
                start = time.perf_counter()

                face = detect_largest_face(
                    gray,
                    detector
                )

                if face is None:
                    print("No face detected.")
                    print("Decision: FACE_FAIL")
                    result = False
                    break

                face = cv2.resize(
                    face,
                    FACE_SIZE
                )

                label, distance = recognizer.predict(face)

                elapsed = (
                    time.perf_counter() - start
                )

                result = (
                    label == 1
                    and distance <= MATCH_THRESHOLD
                )

                print(
                    f"Predicted label: {label}"
                )
                print(
                    f"LBPH distance: {distance:.2f}"
                )
                print(
                    "Decision:",
                    "FACE_OK" if result else "FACE_FAIL"
                )
                print(
                    f"Verification time: {elapsed:.3f} seconds"
                )

                break

    finally:
        camera.release()
        cv2.destroyAllWindows()

    return result


# ==================================================
# 7. MAIN PROGRAM
# ==================================================

def main():
    print("GeoVault Face Verification")
    print("OpenCV version:", cv2.__version__)

    try:
        detector = load_detector()

        recognizer = train_model(detector)

        result = verify_once(
            recognizer,
            detector
        )

        print(
            "\nRESULT:",
            "FACE_OK" if result else "FACE_FAIL"
        )

        return 0 if result else 1

    except Exception as exc:
        print("\nERROR:", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
