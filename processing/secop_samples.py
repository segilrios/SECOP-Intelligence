"""Store bounded SECOP samples with an atomic manifest as the completion marker."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

from processing.secop import latest_processes


def _atomic_write(path: Path, content: bytes):
    temporary = path.with_suffix(path.suffix + ".part")
    with temporary.open("xb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def collect_sample(directory: Path, limit: int = 20) -> dict:
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("La carpeta de muestras no existe o es un enlace simbólico")
    return save_sample(directory, latest_processes(limit))


def save_sample(directory: Path, result: dict) -> dict:
    """Persist the complete bounded response selected by the n8n workflow."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("La carpeta de muestras no existe o es un enlace simbólico")
    identifier = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + str(uuid4())
    raw = json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf-8")
    filename = f"{identifier}.json"
    manifest = {"dataset": "p6dx-8zbt", "coverage": "full", "source": result["source"], "filters": result["filters"],
                "retrievedAt": result["retrievedAt"], "count": len(result["items"]),
                "file": filename, "sha256": hashlib.sha256(raw).hexdigest()}
    _atomic_write(directory / filename, raw)
    _atomic_write(directory / f"{identifier}.manifest.json",
                  json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    return {**manifest, "manifestFile": f"{identifier}.manifest.json"}
