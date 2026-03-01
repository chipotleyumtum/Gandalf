"""
Serial bridge between Streamlit and the Arduino.

Usage:
    ctrl = ArduinoController("COM3")   # Windows
    ctrl = ArduinoController("/dev/ttyUSB0")  # Linux/Mac
    ctrl.send("WALK")
    ctrl.send("STOP")
    pir = ctrl.sensor_triggered   # True if PIR detected motion
"""

import threading
import time
import serial
import serial.tools.list_ports


class ArduinoController:
    def __init__(self, port: str, baud: int = 9600):
        self._lock            = threading.Lock()
        self._ser             = None
        self.sensor_triggered = False
        self._last_command    = None
        self._running         = False
        self._connect(port, baud)

    def _connect(self, port: str, baud: int):
        try:
            self._ser     = serial.Serial(port, baud, timeout=1)
            self._running = True
            # Wait for Arduino to finish resetting after serial open
            time.sleep(2)
            threading.Thread(target=self._read_loop, daemon=True).start()
            print(f"Arduino connected on {port}")
        except Exception as e:
            print(f"Arduino connection failed on {port}: {e}")
            self._ser = None

    def _read_loop(self):
        """Background thread: reads SENSOR:0/1 lines from Arduino."""
        while self._running and self._ser:
            try:
                raw  = self._ser.readline()
                line = raw.decode("utf-8", errors="ignore").strip()
                if line.startswith("SENSOR:"):
                    val = int(line.split(":")[1])
                    with self._lock:
                        self.sensor_triggered = bool(val)
            except Exception:
                pass

    def send(self, command: str):
        """Send WALK or STOP to Arduino (only if changed)."""
        if command == self._last_command:
            return
        if self._ser and self._ser.is_open:
            try:
                self._ser.write(f"{command}\n".encode())
                self._last_command = command
            except Exception as e:
                print(f"Arduino send error: {e}")

    @property
    def connected(self) -> bool:
        return self._ser is not None and self._ser.is_open

    def close(self):
        self._running = False
        if self._ser and self._ser.is_open:
            self._ser.close()

    @staticmethod
    def list_ports() -> list[str]:
        return sorted(p.device for p in serial.tools.list_ports.comports())
