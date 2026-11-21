"""Durable Telegram outbox for the demo trial; never exposes credentials."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]


class TelegramOutbox:
    def __init__(self,home):
        self.path=Path(home)/"telegram_outbox.sqlite3"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS messages (key TEXT PRIMARY KEY, text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, due REAL NOT NULL DEFAULT 0, created REAL NOT NULL, message_id INTEGER, error TEXT)")

    def db(self):
        return sqlite3.connect(self.path,timeout=10)

    def enqueue(self,key,text):
        with self.db() as db:
            db.execute("INSERT OR IGNORE INTO messages(key,text,created) VALUES(?,?,?)",(key,text,time.time()))

    def stats(self):
        with self.db() as db:
            counts=dict(db.execute("SELECT status,COUNT(*) FROM messages GROUP BY status").fetchall())
            error=db.execute("SELECT error FROM messages WHERE error IS NOT NULL ORDER BY created DESC LIMIT 1").fetchone()
        return dict(counts=counts,last_error=error[0] if error else None)

    def flush_once(self):
        # A lease prevents daemon, watchdog and report processes sending the
        # same queued event concurrently. Transport timeouts may still require
        # a retry; the Telegram API has no client idempotency key.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT key,text,attempts FROM messages WHERE status!='sent' AND due<=? ORDER BY created LIMIT 1",(time.time(),)).fetchone()
            if not row:
                return None
            key,text,attempts=row
            db.execute("UPDATE messages SET status='sending',due=?,attempts=attempts+1 WHERE key=?",(time.time()+60,key))
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT/".env")
            token=os.getenv("TELEGRAM_BOT_TOKEN")
            chat=os.getenv("TELEGRAM_CHAT_ID")
            if not token or not chat:
                raise RuntimeError("Telegram credentials missing")
            request=Request("https://api.telegram.org/bot"+token+"/sendMessage",
                            data=urlencode(dict(chat_id=chat,text=text,disable_web_page_preview="true")).encode(),method="POST")
            with urlopen(request,timeout=8) as response:
                result=json.load(response)
            if not result.get("ok"):
                raise RuntimeError("Telegram did not confirm delivery")
            message_id=int(result["result"]["message_id"])
            with self.db() as db:
                db.execute("UPDATE messages SET status='sent',message_id=?,error=NULL WHERE key=?",(message_id,key))
            return dict(key=key,delivered=True,message_id=message_id)
        except Exception as exc:
            # Exception strings can contain the bot URL/token; store only type
            # and an HTTP status, never str(exc) or the request URL.
            error=type(exc).__name__+(f" HTTP {exc.code}" if isinstance(exc,HTTPError) else "")
            with self.db() as db:
                db.execute("UPDATE messages SET status='pending',due=?,error=? WHERE key=?",(time.time()+min(300,5*2**min(attempts,6)),error,key))
            return dict(key=key,delivered=False,error=error)

    def worker(self,stop):
        while not stop.is_set():
            try:
                self.flush_once()
            except Exception:
                pass
            stop.wait(2)
