
import serial

try:
    ser = serial.serial_for_url(
        "rfc2217://localhost:4000",
        baudrate=9600,
        timeout=2
    )
    print("Connected to Wokwi serial server!")
    ser.close()

except Exception as e:
    print("Connection failed:", e)
