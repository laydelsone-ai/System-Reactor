"""Verify the GLB container, skin and required animation clips."""
from __future__ import annotations

import json
import struct
from pathlib import Path

path = Path("modelo/personaje.glb")
if not path.is_file() or path.stat().st_size < 1024:
    raise SystemExit("El GLB falta o es demasiado pequeño.")
data = path.read_bytes()
if data[:4] != b"glTF":
    raise SystemExit("Cabecera GLB inválida.")
_, version, total_length = struct.unpack_from("<4sII", data, 0)
if version != 2 or total_length != len(data):
    raise SystemExit("Versión o longitud GLB incorrecta.")
chunk_length, chunk_type = struct.unpack_from("<II", data, 12)
if chunk_type != 0x4E4F534A or 20 + chunk_length > len(data):
    raise SystemExit("El primer chunk JSON del GLB no es válido.")
document = json.loads(data[20:20 + chunk_length].decode("utf-8").rstrip(" \t\r\n\0"))
animations = {item.get("name", "") for item in document.get("animations", [])}
required = {"idle", "walk", "jog", "sprint", "stick_ready", "stick_swing"}
missing = sorted(required - animations)
if missing:
    raise SystemExit(
        "Faltan clips de animación en el GLB: "
        + ", ".join(missing)
        + "; detectados: "
        + ", ".join(sorted(animations))
    )
if not document.get("skins"):
    raise SystemExit("El GLB no contiene un esqueleto/skin exportado.")
print("GLB OK: rig + " + ", ".join(sorted(animations)))
