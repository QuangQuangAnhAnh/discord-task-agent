"""
Listener — nghe các channel, khi CHỦ bị @tag thì gom thành 1 Request bỏ vào khay intake,
và post kết quả (khay outbound) trả về channel + tag người order.

Chạy bằng tài khoản CHỦ (selfbot) để nghe/POST ngay trong channel bạn có mặt.
⚠️ Selfbot (discord.py-self) VI PHẠM ToS Discord — rủi ro khoá acc. Chỉ chạy local, tự chịu.
   Nếu không muốn: set LISTENER_IS_SELFBOT=false + dùng 1 bot thường được add vào server.

Chạy:  python -m agent.listener
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid

import discord  # discord.py-self nếu selfbot, hoặc discord.py nếu bot thường

from .config import Config
from . import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s listener %(message)s")
log = logging.getLogger("listener")

CFG = Config.load()
CFG.require("listener_token", "owner_id")
BOX = store.ensure(CFG.data_dir)
CHANNEL_IDS: set[int] = set()

client = discord.Client()


def _norm(s: str) -> str:
    return (s or "").lower().replace("-", "").replace("_", "").replace(" ", "")


def _is_owner_mentioned(msg) -> bool:
    # nghe theo CHỦ (owner_id) — dù listener chạy bằng chính acc chủ hay bot khác
    if any(m.id == CFG.owner_id for m in msg.mentions):
        return True
    return client.user is not None and client.user.id == CFG.owner_id and client.user in msg.mentions


def _resolve_channels():
    want = [_norm(c) for c in CFG.watch_channels]
    ids = {int(c) for c in CFG.watch_channels if c.isdigit()}
    for g in client.guilds:
        if CFG.watch_guild and g.name.strip().lower() != CFG.watch_guild.strip().lower():
            continue
        for ch in getattr(g, "text_channels", []):
            if ch.id in ids or any(_norm(ch.name) == w or _norm(ch.name).startswith(w) for w in want):
                CHANNEL_IDS.add(ch.id)
                log.info("watch channel: #%s (%s)", ch.name, ch.id)


async def _capture(msg):
    req = {
        "id": f"{int(time.time())}_{msg.author.id}_{uuid.uuid4().hex[:8]}",
        "text": msg.content or "",
        "requester_id": msg.author.id,
        "requester_name": str(msg.author),
        "channel_id": msg.channel.id,
        "channel_name": getattr(msg.channel, "name", str(msg.channel.id)),
        "jump_url": getattr(msg, "jump_url", ""),
        "extra": {},
    }
    store.put(BOX["intake"], req["id"], req)
    try:
        await msg.add_reaction("🚀")
    except Exception as e:
        log.warning("react fail: %s", e)
    log.info("captured từ %s @ #%s: %r", req["requester_name"], req["channel_name"], req["text"][:60])


@client.event
async def on_ready():
    log.info("listener online: %s (owner=%s)", client.user, CFG.owner_id)
    _resolve_channels()
    client.loop.create_task(outbound_loop())
    client.loop.create_task(catchup())


@client.event
async def on_message(msg):
    if msg.channel.id not in CHANNEL_IDS:
        return
    if client.user is not None and msg.author.id == client.user.id:
        return
    if msg.content and _is_owner_mentioned(msg):
        await _capture(msg)


async def catchup():
    """Bù các @tag lọt lúc listener offline: quét history, tag chưa có 🚀 (trong 24h)."""
    try:
        cutoff = discord.utils.utcnow() - __import__("datetime").timedelta(hours=24)
    except Exception:
        cutoff = None
    n = 0
    for cid in list(CHANNEL_IDS):
        ch = client.get_channel(cid)
        if not ch:
            continue
        try:
            async for m in ch.history(limit=40):
                if cutoff and m.created_at < cutoff:
                    break
                if client.user and m.author.id == client.user.id:
                    continue
                if not m.content or not _is_owner_mentioned(m):
                    continue
                if any(str(r.emoji) == "🚀" and getattr(r, "me", False) for r in m.reactions):
                    continue
                await _capture(m)
                n += 1
        except Exception:
            log.exception("catchup fail ch=%s", cid)
    log.info("catchup: bù %d tag", n)


async def outbound_loop():
    """Post kết quả (bot ghi vào outbound/) về channel + tag người order."""
    seen: set[str] = set()
    while True:
        try:
            for p in store.list_new(BOX["outbound"]):
                if p.name in seen:
                    continue
                seen.add(p.name)
                try:
                    r = store.read(p)
                    cid = int(r.get("channel_id") or 0)
                    if cid not in CHANNEL_IDS:
                        log.warning("outbound: channel %s ngoài watch → bỏ", cid)
                        store.move(p, BOX["done"]); continue
                    ch = client.get_channel(cid) or await client.fetch_channel(cid)
                    oid = r.get("requester_id")
                    content = (f"<@{oid}> " if oid else "") + (r.get("message") or "")
                    files = [discord.File(f) for f in (r.get("files") or []) if __import__("pathlib").Path(f).exists()][:10]
                    await ch.send(content=content, files=files) if files else await ch.send(content=content)
                    log.info("posted → #%s tag=%s", cid, oid)
                    store.move(p, BOX["done"])
                except Exception:
                    log.exception("outbound fail %s", p.name)
                    seen.discard(p.name)
        except Exception:
            log.exception("outbound_loop iteration fail")
        await asyncio.sleep(4)


if __name__ == "__main__":
    client.run(CFG.listener_token, log_handler=None)
