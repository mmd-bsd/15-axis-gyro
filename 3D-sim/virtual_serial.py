import serial
import time

# Change COM5 to your virtual port
ser = serial.Serial('COM7', 115200)
time.sleep(2)  # Give time for the port to initialize

roll = 0
pitch = 0
yaw = 0

try:
    while True:
        line = f"{roll},{pitch},{yaw}\n"
        ser.write(line.encode())
        print(f"Sent: {line.strip()}")
        roll += 1
        yaw += 1
        pitch += 5
        if yaw > 360:
            yaw = 0 
        if pitch > 360:
            pitch = 0
        if roll > 360:
            roll = 0
            
        time.sleep(0.033)  # wait for 1 second
except KeyboardInterrupt:
    print("Stopped by user.")
finally:
    ser.close()
