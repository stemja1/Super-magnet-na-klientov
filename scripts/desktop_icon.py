"""Generate the desktop icon from a simple two-pole magnet shape."""
import struct
from pathlib import Path


def icon():
    side = 64
    pixels = bytearray()
    for y in reversed(range(side)):
        for x in range(side):
            radius = (x - 31.5)**2 + (y - 34)**2
            on = (y >= 34 and 10**2 <= radius < 22**2) or (
                10 <= y < 34 and (10 <= x < 22 or 42 <= x < 54))
            color = (41, 213, 183) if on else (15, 23, 42)
            if on and y < 19:
                color = (240, 253, 250)
            pixels.extend((*reversed(color), 255))
    data = struct.pack("<IiiHH6I", 40, side, side*2, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    data += pixels + bytes(side**2 // 8)
    return struct.pack("<HHHBBBBHHII", 0, 1, 1, side, side, 0, 0, 1, 32, len(data), 22) + data


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "frontend/src-tauri/icons/app.ico"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(icon())
