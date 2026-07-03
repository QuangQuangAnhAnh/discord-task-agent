"""
File-queue đơn giản để 2 tiến trình (listener + bot) trao đổi + lưu trạng thái.
Mỗi 'khay' là 1 thư mục chứa file .json.

Luồng thư mục (dưới data/):
  intake/       listener ghi yêu cầu mới  → bot đọc
  awaiting/     bot đã DM chủ, chờ ❤️      (kèm dm_message_id)
  outbound/     bot ghi kết quả cần post  → listener post về channel
  done/         đã xong (lưu vết)
"""
from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path

BOXES = ("intake", "awaiting", "outbound", "done")


def ensure(data_dir: Path) -> dict:
    box = {b: Path(data_dir) / b for b in BOXES}
    for p in box.values():
        p.mkdir(parents=True, exist_ok=True)
    return box


def _to_jsonable(obj):
    if is_dataclass(obj):
        return {k: _to_jsonable(v) for k, v in asdict(obj).items()}
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    return obj


def put(box: Path, name: str, payload) -> Path:
    box.mkdir(parents=True, exist_ok=True)
    p = box / (name if name.endswith(".json") else name + ".json")
    p.write_text(json.dumps(_to_jsonable(payload), ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def read(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def move(src: Path, dst_box: Path, new_name: str | None = None) -> Path:
    dst_box.mkdir(parents=True, exist_ok=True)
    dst = dst_box / (new_name or src.name)
    src.rename(dst)
    return dst


def list_new(box: Path):
    """Trả các file .json trong khay, cũ→mới."""
    return sorted(Path(box).glob("*.json"))
