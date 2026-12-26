#!/usr/bin/env python3
"""Small, dependency-free GLB 2.0 inspector and validator."""
from __future__ import annotations
import argparse, json, struct
from pathlib import Path
from typing import Any

GLB_MAGIC = b"glTF"
JSON_CHUNK = 0x4E4F534A

class GLBError(ValueError):
    """Raised when a GLB file is malformed or does not meet requirements."""

def read_glb(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    raw = file_path.read_bytes()
    if len(raw) < 20:
        raise GLBError(f"GLB demasiado pequeno ({len(raw)} bytes).")
    magic, version, total_length = struct.unpack_from("<4sII", raw, 0)
    if magic != GLB_MAGIC:
        raise GLBError("Cabecera no valida: se esperaba el magic glTF.")
    if version != 2:
        raise GLBError(f"Version GLB no compatible: {version}; se requiere 2.")
    if total_length != len(raw):
        raise GLBError(f"Longitud GLB inconsistente: cabecera={total_length}, archivo={len(raw)}.")
    offset, document, chunk_types = 12, None, []
    while offset < total_length:
        if offset + 8 > total_length:
            raise GLBError("Chunk GLB truncado: faltan los 8 bytes de cabecera.")
        chunk_length, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        end = offset + chunk_length
        if end > total_length:
            raise GLBError("Chunk GLB apunta mas alla del final del archivo.")
        chunk = raw[offset:end]
        offset = end
        chunk_types.append(chunk_type)
        if chunk_type == JSON_CHUNK:
            if document is not None:
                raise GLBError("El GLB contiene mas de un chunk JSON.")
            try:
                document = json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\0"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise GLBError(f"Chunk JSON no valido: {exc}") from exc
    if document is None:
        raise GLBError("No se encontro el chunk JSON obligatorio.")
    if document.get("asset", {}).get("version") != "2.0":
        raise GLBError("El documento no declara asset.version=2.0.")
    skins, animations = document.get("skins") or [], document.get("animations") or []
    result = {
        "path": str(file_path), "size_bytes": len(raw), "version": version,
        "asset_version": document.get("asset", {}).get("version"),
        "meshes": len(document.get("meshes") or []), "nodes": len(document.get("nodes") or []),
        "skins": len(skins), "animations": len(animations),
        "skin_names": [item.get("name", f"skin_{i}") for i, item in enumerate(skins)],
        "animation_names": [item.get("name", f"animation_{i}") for i, item in enumerate(animations)],
        "chunk_types": chunk_types, "document": document,
    }
    return result

def validate_glb(path: str | Path, *, require_skin: bool = True,
                 require_animations: bool = True, min_animations: int = 1) -> dict[str, Any]:
    info = read_glb(path)
    if info["meshes"] < 1:
        raise GLBError("El modelo no contiene mallas.")
    if require_skin and info["skins"] < 1:
        raise GLBError("El modelo no contiene un esqueleto (skins/joints).")
    if require_animations and info["animations"] < min_animations:
        raise GLBError(f"El modelo solo contiene {info['animations']} animaciones; se requieren al menos {min_animations}.")
    if require_skin and not any(len(skin.get("joints") or []) >= 2 for skin in info["document"].get("skins", [])):
        raise GLBError("El esqueleto no tiene suficientes articulaciones (minimo 2).")
    info.pop("document", None)
    return info

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--allow-unrigged", action="store_true")
    parser.add_argument("--allow-static", action="store_true")
    parser.add_argument("--min-animations", type=int, default=1)
    args = parser.parse_args()
    try:
        result = validate_glb(args.model, require_skin=not args.allow_unrigged,
            require_animations=not args.allow_static, min_animations=max(0, args.min_animations))
    except (OSError, GLBError) as exc:
        parser.exit(2, f"ERROR GLB: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
