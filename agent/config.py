"""Load cấu hình từ biến môi trường (.env). Không hardcode secret nào."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _ids(raw: str) -> set[int]:
    return {int(t) for t in (raw or "").replace(";", ",").split(",") if t.strip().isdigit()}


def _list(raw: str) -> list[str]:
    return [t.strip() for t in (raw or "").split(",") if t.strip()]


@dataclass
class Config:
    # Bot "bộ não" — DM cho chủ + nhận ❤️ duyệt (tài khoản BOT thường)
    bot_token: str = ""
    # Chủ agent — người nhận DM + thả ❤️ duyệt (Discord user id của bạn)
    owner_id: int = 0
    # Plugin xử lý công việc: 'plugins.echo.handler' hoặc '...:ClassName'
    plugin: str = "plugins.echo.handler"
    data_dir: Path = field(default_factory=lambda: Path("data"))

    # Listener (nghe @mention). Dùng selfbot (tài khoản cá nhân) HOẶC bot trong server bạn có.
    listener_token: str = ""            # SELFBOT_USER_TOKEN hoặc bot token của listener
    listener_is_selfbot: bool = True    # True = discord.py-self (⚠️ vi phạm ToS Discord)
    watch_guild: str = ""               # tên guild để resolve channel theo tên
    watch_channels: list = field(default_factory=list)  # tên/id channel cần nghe

    @classmethod
    def load(cls) -> "Config":
        c = cls()
        c.bot_token = os.environ.get("BOT_TOKEN", "").strip()
        c.owner_id = int(os.environ.get("OWNER_ID", "0").strip() or 0)
        c.plugin = os.environ.get("PLUGIN", c.plugin).strip()
        c.data_dir = Path(os.environ.get("DATA_DIR", "data").strip() or "data")
        c.listener_token = os.environ.get("LISTENER_TOKEN", "").strip()
        c.listener_is_selfbot = os.environ.get("LISTENER_IS_SELFBOT", "true").strip().lower() != "false"
        c.watch_guild = os.environ.get("WATCH_GUILD", "").strip()
        c.watch_channels = _list(os.environ.get("WATCH_CHANNELS", ""))
        return c

    def require(self, *keys: str) -> None:
        missing = [k for k in keys if not getattr(self, k, None)]
        if missing:
            raise SystemExit(f"[config] Thiếu biến môi trường bắt buộc: {missing} — điền vào .env")
