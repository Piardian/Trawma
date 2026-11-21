from io import BytesIO
import json
from urllib.error import HTTPError

from pragma import demo_telegram as tg


class Response(BytesIO):
    def __enter__(self):return self
    def __exit__(self,*args):self.close()


def test_delivery_is_persistent_and_deduplicated(tmp_path,monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN","testsecret")
    monkeypatch.setenv("TELEGRAM_CHAT_ID","123")
    calls=[]
    def send(req,**kwargs):
        calls.append(req)
        return Response(json.dumps(dict(ok=True,result=dict(message_id=12))).encode())
    monkeypatch.setattr(tg,"urlopen",send)
    box=tg.TelegramOutbox(tmp_path)
    box.enqueue("deal:1","filled demo order")
    box.enqueue("deal:1","duplicate")
    assert box.flush_once()["delivered"]
    box=tg.TelegramOutbox(tmp_path)
    assert box.flush_once() is None
    assert len(calls)==1
    assert box.stats()["counts"]=={"sent":1}


def test_failed_delivery_stays_queued_and_does_not_leak_token(tmp_path,monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN","testsecret")
    monkeypatch.setenv("TELEGRAM_CHAT_ID","123")
    def error(*args,**kwargs):raise HTTPError("https://bad/testsecret",503,"testsecret",{},None)
    monkeypatch.setattr(tg,"urlopen",error)
    box=tg.TelegramOutbox(tmp_path);box.enqueue("deal:1","filled")
    result=box.flush_once()
    assert not result["delivered"]
    assert box.stats()["counts"]=={"pending":1}
    assert "testsecret" not in str(box.stats())
    assert box.flush_once() is None


def test_active_delivery_lease_prevents_second_worker_send(tmp_path):
    box=tg.TelegramOutbox(tmp_path);box.enqueue("deal:1","filled")
    with box.db() as db:db.execute("UPDATE messages SET status='sending',due=99999999999")
    assert tg.TelegramOutbox(tmp_path).flush_once() is None
