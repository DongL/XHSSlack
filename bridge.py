"""Read-only Slack commands. No network access on import."""
import html
import http.client
import json
import re
import threading
import time
from dataclasses import dataclass, field

HELP = ("在频道里输入 @xhs 搜索 大宁周末市集，或 @xhs 最新 CRWV。\n"
        "在该搜索的同一条讨论串中回复 @xhs 详情 1 或 @xhs 评论 1。\n"
        "每次最多显示 5 篇笔记，编号 10 分钟内有效。@xhs 状态 可检查登录。")
MAX_NOTES = 5
MAX_COMMENTS = 5
TTL = 600


class Notice(Exception):
    """Only controlled, user-safe strings may be raised here."""


class XHS:
    def __init__(self, token, port=18060):
        self.token, self.port = token, port

    def request(self, route, payload=None):
        if route not in {"login/status", "login/qrcode", "feeds/search", "feeds/detail"}:
            raise ValueError("Unsupported local route")
        headers = {"Authorization": "Bearer " + self.token}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, ensure_ascii=False).encode()
        # localhost only, no environment proxy and no redirects
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=85)
        try:
            conn.request("GET" if data is None else "POST", "/api/v1/" + route, data, headers)
            resp = conn.getresponse()
            if resp.status == 401:
                raise Notice("本地服务认证失败，请在 Mac 上重新启动。")
            if resp.status != 200:
                raise Notice(f"本地接口返回 HTTP {resp.status}。请在小红书 App 检查账号状态和笔记可见性，遇到限制请停止使用。")
            raw = resp.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise Notice("本次返回数据过大，未处理。")
            res = json.loads(raw)
        except (OSError, http.client.HTTPException, ValueError):
            raise Notice("Mac 本地服务连接失败、超时或返回格式异常。请检查终端和网络。") from None
        finally:
            conn.close()
        if not isinstance(res, dict) or res.get("success") is not True or not isinstance(res.get("data"), dict):
            raise Notice("小红书未返回有效结果，请先在 App 检查账号状态。")
        return res["data"]

    def status(self):
        return self.request("login/status").get("is_logged_in") is True

    def search(self, query, latest):
        args = {"keyword": query}
        if latest:
            args["filters"] = {"sort_by": "最新"}
        result = self.request("feeds/search", args)
        if "feeds" not in result:
            raise Notice("搜索结果格式有变化。请检查服务版本。")
        return result["feeds"] or []

    def detail(self, note):
        data = self.request("feeds/detail", {
            "feed_id": note.ident, "xsec_token": note.token, "load_all_comments": False
        })
        return data.get("data", data)


def clean(s, size):
    if not isinstance(s, (str, int)):
        return ""
    value = " ".join(str(s).split())
    value = re.sub(r"(?i)\S*(?:xsec_?token=|xox[baprs]-|xapp-)\S*", "[已隐藏]", value)
    return value if len(value) <= size else value[:size-1] + "…"


@dataclass(frozen=True)
class Note:
    ident: str
    token: str = field(repr=False)
    label: str = ""


def notes_from(rows):
    notes = []
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("modelType", "note") != "note":
            continue
        card = row.get("noteCard")
        ident, token = row.get("id"), row.get("xsecToken")
        if not isinstance(card, dict) or not isinstance(ident, str) or not ident or ident in ids:
            continue
        if not isinstance(token, str) or not token:
            continue
        stats, user = card.get("interactInfo") or {}, card.get("user") or {}
        title = clean(card.get("displayTitle"), 70) or "无标题笔记"
        name = clean(user.get("nickname") or user.get("nickName"), 28) or "未显示昵称"
        likes = clean(stats.get("likedCount"), 12) or "—"
        count = clean(stats.get("commentCount"), 12) or "—"
        notes.append(Note(ident, token, f"{title}\n    {name}  ·  赞 {likes}  ·  评论 {count}"))
        ids.add(ident)
        if len(notes) == MAX_NOTES:
            break
    return notes


def display_detail(data, selected, show_text):
    note = data.get("note") or {}
    if not note or (note.get("noteId") and note["noteId"] != selected.ident):
        raise Notice("无法确认笔记内容，请重新搜索或在小红书 App 查看。")
    lines = [clean(note.get("title"), 80) or selected.label.splitlines()[0]]
    if show_text:
        lines += [clean(note.get("desc"), 800) or "未取得文字正文，图片和视频请在小红书查看。"]
    items = (data.get("comments") or {}).get("list") or []
    excerpts = [clean(c.get("content"), 160) for c in items if isinstance(c, dict)]
    excerpts = [x for x in excerpts if x][:MAX_COMMENTS]
    if excerpts:
        lines += [f"当前可见的评论节选（{len(excerpts)} 条）"]
        lines += [f"{i}. {x}" for i, x in enumerate(excerpts, 1)]
    else:
        lines += ["本次没有读取到文字评论，实际评论数请以 App 为准。"]
    return "\n\n".join(lines)


class Bridge:
    def __init__(self, api, user, channel, clock=time.monotonic):
        self.api, self.user, self.channel, self.clock = api, user, channel, clock
        self.results, self.seen = {}, {}
        self.lock, self.busy = threading.Lock(), threading.Lock()

    def receive(self, event, event_id, bot_id):
        if (event.get("type") != "app_mention" or event.get("bot_id") or event.get("subtype")
                or event.get("user") != self.user or event.get("channel") != self.channel
                or not event.get("ts") or not bot_id):
            return None
        mention = f"<@{bot_id}>"
        message = event.get("text", "").strip()
        if not message.startswith(mention):
            return None
        # Slack adds an attribution mention to commands sent through a connector.
        message = re.sub(r"\s+\*Sent using\*\s+<@U[A-Z0-9]+>\Z", "", message)
        command = html.unescape(message[len(mention):].strip())
        thread = event.get("thread_ts") or event["ts"]
        key = (self.channel, self.user, thread)
        now = self.clock()
        with self.lock:
            self.seen = {k: v for k, v in self.seen.items() if v > now}
            uid = event_id or (self.channel, event["ts"])
            if uid in self.seen:
                return None
            self.seen[uid] = now + TTL
        if not self.busy.acquire(blocking=False):
            return thread, "上一条指令仍在执行，请等它结束后再发。"
        try:
            self.results = {k: v for k, v in self.results.items() if v[0] > now}
            return thread, self.execute(key, command)
        except Notice as e:
            return thread, str(e)
        except Exception as e:
            print("指令处理失败", type(e).__name__, flush=True)
            return thread, "未能解析返回内容，请检查接口版本。"
        finally:
            self.busy.release()

    def execute(self, key, cmd):
        if cmd == "状态":
            return "小红书已登录。" if self.api.status() else "小红书未登录，请在 Mac 上停止并重新启动，扫码确认。"
        search = re.fullmatch(r"(搜索|搜|最新)\s+(.+)", cmd)
        if search:
            query = search[2].strip()
            if len(query) > 80 or re.search(r"https?://|<[@#!]|xsec_token|xapp-|xox[baprs]-", query, re.I):
                return "请只输入 1 至 80 个字符的搜索词，勿粘贴链接、账号或令牌。"
            self.results.pop(key, None)
            notes = notes_from(self.api.search(query, search[1] == "最新"))
            if not notes:
                return "本次没有取得可读笔记。请检查关键词或用 @xhs 状态 确认登录。"
            self.results[key] = (self.clock() + TTL, notes)
            heading = "本次返回的笔记" if search[1] != "最新" else "按最新排序请求的笔记"
            lines = [heading] + [f"{i}. {n.label}" for i, n in enumerate(notes, 1)]
            lines.append("10 分钟内在此讨论串回复 @xhs 详情 1 或 @xhs 评论 1。")
            return "\n\n".join(lines)
        choice = re.fullmatch(r"(详情|评论)\s*([0-9]{1,3})", cmd)
        if choice:
            if key not in self.results:
                return "请在原搜索消息的讨论串内回复。超过 10 分钟或重启后需要重新搜索。"
            notes, i = self.results[key][1], int(choice[2])
            if not 1 <= i <= len(notes):
                return f"本次编号范围是 1 到 {len(notes)}。"
            note = notes[i-1]
            return display_detail(self.api.detail(note), note, choice[1] == "详情")
        return HELP


def make_app(config, api, *, preview=False):
    from slack_bolt import App
    app = App(token=config["bot_token"])
    bridge = Bridge(api, config["member"], config["channel"])

    @app.event("app_mention")
    def handle(body, event, context, client):
        result = bridge.receive(event, body.get("event_id"), context.bot_user_id)
        if result is None:
            return
        thread, text = result
        if preview:
            text = "【模拟数据 · 未连接小红书】\n" + text
        try:
            client.chat_postMessage(
                channel=config["channel"], thread_ts=thread,
                text=text, mrkdwn=False, parse="none", unfurl_links=False, unfurl_media=False,
                blocks=[{"type": "section", "text": {"type": "plain_text", "text": text, "emoji": False}}],
            )
        except Exception as e:
            code = getattr(e, "response", {}).get("error", "network_error")
            print("Slack 回复失败", code, flush=True)
    return app
