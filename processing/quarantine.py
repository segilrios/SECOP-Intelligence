"""Retain rejected input copies without altering their source."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from uuid import uuid4


def _store(path: Path, content: bytes):
    if path.is_symlink():
        raise ValueError("Destino simbólico no permitido")
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("El archivo de cuarentena existente no coincide")
        return
    temp = path.with_name(path.name + "." + str(uuid4()) + ".part")
    try:
        with temp.open("xb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temp.exists():
            temp.unlink()


def quarantine_company(source: Path, directory: Path, reason: str) -> dict:
    if source.is_symlink() or not source.is_file() or directory.is_symlink() or not directory.is_dir():
        raise ValueError("Origen o carpeta de cuarentena inválidos")
    before = source.stat()
    data = source.read_bytes()
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("El archivo cambió durante la copia")
    digest = sha256(data).hexdigest()
    name = f"empresa-{digest}.csv"
    _store(directory / name, data)
    report = {"sha256": digest, "file": name, "reason": reason,
              "rejectedAt": datetime.now(timezone.utc).isoformat()}
    report_path = directory / f"empresa-{digest}.reason.json"
    if not report_path.exists():
        _store(report_path, json.dumps(report, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    return report
