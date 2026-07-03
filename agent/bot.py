"""
Bot "bộ não" — nạp plugin (Handler), điều phối:
  intake (listener ghi) → handler.process() → DM CHỦ bản xem trước + ❤️
  → CHỦ thả ❤️ → handler.deliver() → ghi outbound (listener post trả người order)

Chạy bằng 1 BOT thường (BOT_TOKEN). Chạy:  python -m agent.bot
"""
from __future__ import annotations

import asyncio
import logging

import discord

from .config import Config
from .plugin import Request, Preview, Result, load_handler
from . import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s bot %(message)s")
log = logging.getLogger("bot")

CFG = Config.load()
CFG.require("bot_token", "owner_id")
BOX = store.ensure(CFG.data_dir)
HANDLER = load_handler(CFG.plugin)
log.info("plugin: %s", CFG.plugin)

intents = discord.Intents.default()
intents.reactions = True
intents.dm_messages = True
bot = discord.Client(intents=intents)

HEARTS = ("❤", "♥", "🧡", "💛", "💚", "💙", "💜", "💖", "💗", "🩷")


async def _dm_owner(text: str, files=None):
    owner = await bot.fetch_user(CFG.owner_id)
    kw = {}
    if files:
        kw["files"] = [discord.File(f) for f in files
                       if __import__("pathlib").Path(f).exists()][:10]
    return await owner.send(text[:1990], **kw)


def _req_from(d: dict) -> Request:
    return Request(id=d["id"], text=d.get("text", ""), requester_id=d.get("requester_id", 0),
                   requester_name=d.get("requester_name", ""), channel_id=d.get("channel_id", 0),
                   channel_name=d.get("channel_name", ""), jump_url=d.get("jump_url", ""),
                   extra=d.get("extra", {}))


async def process_loop():
    seen: set[str] = set()
    log.info("process_loop watching %s", BOX["intake"])
    while True:
        try:
            for p in store.list_new(BOX["intake"]):
                if p.name in seen:
                    continue
                seen.add(p.name)
                try:
                    req = _req_from(store.read(p))
                    if not HANDLER.should_handle(req):
                        store.move(p, BOX["done"]); continue
                    log.info("process %s: %r", req.id, req.text[:60])
                    prev: Preview = await asyncio.to_thread(HANDLER.process, req)
                    if not prev.ok:
                        await _dm_owner(f"❌ Xử lý yêu cầu của {req.requester_name} lỗi:\n{prev.error}")
                        store.move(p, BOX["done"]); continue
                    body = (f"🆕 **Yêu cầu từ {req.requester_name}** · #{req.channel_name}\n"
                            f"> {req.text[:300]}\n\n{prev.summary}\n\n"
                            f"→ Thả ❤️ để DUYỆT & giao.")
                    msg = await _dm_owner(body, files=prev.files)
                    store.put(BOX["awaiting"], req.id, {
                        "request": store._to_jsonable(req), "preview_summary": prev.summary,
                        "preview_data": prev.data, "dm_message_id": msg.id})
                    store.move(p, BOX["done"], new_name=f"intake_{p.name}")
                    log.info("DM chủ duyệt %s (msg=%s)", req.id, msg.id)
                except Exception:
                    log.exception("process fail %s", p.name)
                    seen.discard(p.name)
        except Exception:
            log.exception("process_loop iteration fail")
        await asyncio.sleep(3)


@bot.event
async def on_ready():
    log.info("bot online: %s (owner=%s)", bot.user, CFG.owner_id)
    bot.loop.create_task(process_loop())


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    try:
        if payload.user_id != CFG.owner_id:
            return
        if not any(h in str(payload.emoji) for h in HEARTS):
            return
        target = None
        for f in store.list_new(BOX["awaiting"]):
            rec = store.read(f)
            if rec.get("dm_message_id") == payload.message_id:
                target = (f, rec); break
        if not target:
            return
        f, rec = target
        proc = f.with_suffix(".processing")
        try:
            f.rename(proc)
        except Exception:
            return
        req = _req_from(rec["request"])
        prev = Preview(summary=rec.get("preview_summary", ""), data=rec.get("preview_data", {}))
        try:
            res: Result = await asyncio.to_thread(HANDLER.deliver, req, prev)
        except Exception as e:
            await _dm_owner(f"❌ deliver lỗi cho {req.requester_name}: {str(e)[:200]}")
            store.move(proc, BOX["done"]); return
        if res.ok:
            store.put(BOX["outbound"], req.id, {
                "channel_id": req.channel_id, "requester_id": req.requester_id,
                "message": res.message, "files": res.files})
            await _dm_owner(f"✅ Đã duyệt + giao cho {req.requester_name} (#{req.channel_name}).")
        else:
            await _dm_owner(f"⚠️ deliver báo lỗi: {res.error}")
        store.move(proc, BOX["done"], new_name=req.id + ".done.json")
        log.info("delivered %s ok=%s", req.id, res.ok)
    except Exception:
        log.exception("on_raw_reaction_add fail")


if __name__ == "__main__":
    bot.run(CFG.bot_token, log_handler=None)
