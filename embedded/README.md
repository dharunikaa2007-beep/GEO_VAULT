# GeoVault

GeoVault is an experimental vault prototype that combines two-channel location verification, face recognition, and a tamper switch. Access is granted only when all three checks pass.

## How it works

- Arduino Uno firmware handles the access checks and tamper-switch state.
- A Python and OpenCV verifier detects and recognizes faces using Haar Cascade and LBPH.
- A Python serial bridge sends the face-verification result to the firmware.
- The hardware workflow can be simulated with Wokwi.

## Technology

Arduino Uno, Python, OpenCV, Haar Cascade, LBPH, serial communication, PlatformIO, and Wokwi.

## Privacy

Face images are not included in this repository. Use only images you have permission to use, and keep the local `face_data/` folder out of public commits.

## Scope

This is a research prototype, not production-ready security software. The report also proposes a Spatially-Blinded Cancellable Deep Face Vault extension; that design is not implemented as part of this working prototype.
