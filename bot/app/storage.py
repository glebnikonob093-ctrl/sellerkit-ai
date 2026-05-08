"""Простое локальное хранилище ассетов (картинок/видео).

В MVP всё лежит на диске рядом с SQLite (`./data/assets/...`). API раздаёт
файлы через `/assets/{name}`. В проде заменяем на S3/R2 — интерфейс остаётся
тем же.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoredFile:
    name: str
    path: Path
    url_path: str  # path served by FastAPI, e.g. /assets/abc.png
    bytes_size: int


class LocalAssetStorage:
    def __init__(self, base_dir: Path, *, url_prefix: str = "/assets") -> None:
        self._base = base_dir
        self._base.mkdir(parents=True, exist_ok=True)
        self._url_prefix = url_prefix

    def save(self, content: bytes, *, suffix: str) -> StoredFile:
        digest = hashlib.sha1(content).hexdigest()[:16]
        ts = int(time.time() * 1000)
        suffix = suffix.lstrip(".") or "bin"
        name = f"{ts}_{digest}.{suffix}"
        path = self._base / name
        with path.open("wb") as f:
            f.write(content)
        return StoredFile(
            name=name,
            path=path,
            url_path=f"{self._url_prefix}/{name}",
            bytes_size=len(content),
        )

    def open(self, name: str) -> bytes:
        path = self._base / name
        if not path.is_file():
            raise FileNotFoundError(name)
        return path.read_bytes()

    def absolute(self, name: str) -> Path:
        return self._base / name


def make_default_storage(database_url: str) -> LocalAssetStorage:
    """Place asset dir alongside the SQLite file when possible."""
    if database_url.startswith("sqlite"):
        # sqlite+aiosqlite:///./data/app.db -> ./data
        sep = database_url.split("///", 1)
        if len(sep) == 2 and sep[1].endswith(".db"):
            db_path = Path(sep[1])
            base = db_path.parent / "assets"
            return LocalAssetStorage(base)
    return LocalAssetStorage(Path("./data/assets"))


def detect_image_suffix(mime: str) -> str:
    return {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/webp": "webp",
    }.get(mime, "png")
