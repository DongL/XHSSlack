"""Offline tests, including an in-process Slack Bolt dispatcher and loopback HTTP server."""
import base64
import contextlib
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch
from pathlib import Path

from bridge import Bridge, Note, XHS, Notice, make_app, notes_from, display_detail
from sample import FakeAPI, mention
import xhs

CFG = {"member": "UDEMO01", "channel": "CDEMO01",
       "bot_token": "xoxb-offline", "app_token": "xapp-offline"}

class TestBot(unittest.TestCase):
    def setUp(self):
        self.t = 10
        self.bot = Bridge(FakeAPI(), CFG["member"], CFG["channel"], lambda: self.t)

    def send(self, cmd, number=1, **changes):
        e = {**mention(cmd, number), **changes}
        return self.bot.receive(e, str(number), "UBOT001")

    def test_search_then_read(self):
        thread, text = self.send("搜索 大宁")
        self.assertEqual(thread, "1.000001")
        self.assertIn("书店", text)
        self.assertNotIn("LOCAL_ONLY", text)
        self.assertIn("大约半小时", self.send("评论 1", 2)[1])
        self.assertIn("地铁站", self.send("详情 2", 3)[1])

    def test_chinese_search_requests(self):
        cases = [
            ("看下crwv的最新动态", "CRWV", True),
            ("帮我看看 NVDA 最近有什么消息？", "NVDA", True),
            ("请帮我查一下特斯拉的最新消息", "特斯拉", True),
            ("CRWV最近怎么样", "CRWV", True),
            ("我想看看 $crwv 的最新动态，谢谢！", "CRWV", True),
            ("最近关于小米 SU7 的消息", "小米 SU7", True),
            ("能源最近有啥新动态", "能源", True),
            ("你能帮我查一下CRWV最近有什么新闻吗？", "CRWV", True),
            ("帮我在小红书上搜 CRWV", "CRWV", False),
            ("帮我搜一下大宁周末市集", "大宁周末市集", False),
            ("看下crwv的最新动态\n*Sent using* <@UAPP001>", "CRWV", True),
            ("搜索 特斯拉的最新消息", "特斯拉的最新消息", False),
            ("搜 大宁周末", "大宁周末", False),
            ("最新 crwv", "crwv", True),
        ]
        for i, (cmd, keyword, latest) in enumerate(cases, 1):
            with (self.subTest(cmd=cmd),
                  patch.object(self.bot.api, "search", wraps=self.bot.api.search) as search):
                _, reply = self.send(cmd, i)
                search.assert_called_once_with(keyword, latest)
                self.assertIn(f"「{keyword}」", reply)
                self.assertIn("最新排序" if latest else "综合排序", reply)
                self.assertIn("书店", reply)

    def test_chinese_thread_followups(self):
        self.send("看下crwv的最新动态")
        with patch.object(self.bot.api, "detail", wraps=self.bot.api.detail) as detail:
            self.assertIn("原搜索", self.send("看看第一篇的评论", 2, thread_ts="other")[1])
            detail.assert_not_called()
            _, comments = self.send("看看第一篇的评论", 3)
            self.assertIn("大约半小时", comments)
            self.assertNotIn("地铁站", comments)
            self.assertIn("地铁站", self.send("第二篇的详情", 4)[1])
            self.assertIn("大约半小时", self.send("看下第1条笔记的评论", 5)[1])
            self.assertEqual([c.args[0].ident for c in detail.call_args_list],
                             ["sample-1", "sample-2", "sample-1"])

    def test_chinese_requests_do_not_forward_unsafe_or_unrelated_text(self):
        self.bot.api = Mock(wraps=FakeAPI())
        cases = ["看下https://example.com的最新动态", "帮我搜一下<@UOTHER1>",
                 "帮我看看xapp-secret的最新消息", "帮我查一下" + "字" * 81,
                 "看下xsecToken=secret的最新动态", "看看<mailto:test@example.org|test>",
                 "帮我查一下<tel:123456|电话>", "帮我发布CRWV的最新消息",
                 "不要搜 CRWV 的最新消息", "别再看crwv的最新动态", "最近我不想看这些了",
                 "最近我不想看CRWV最新动态", "看看有没有新消息", "帮我看看评论",
                 "看看最新消息", "帮我发一篇笔记", "你好，谢谢！"]
        for i, cmd in enumerate(cases, 1):
            with self.subTest(cmd=cmd):
                self.bot.api.reset_mock()
                self.assertTrue(self.send(cmd, i)[1])
                self.assertEqual(self.bot.api.mock_calls, [])

    def test_acl(self):
        for changes in [{"user": "OTHER"}, {"channel": "OTHER"}, {"bot_id": "B"},
                        {"type": "message"}, {"text": "<@OTHER> 搜索 大宁"}, {"subtype": "edited"}]:
            self.assertIsNone(self.send("搜索 大宁", **changes))
        self.assertFalse(self.bot.results)

    def test_duplicate(self):
        self.assertIsNotNone(self.send("状态"))
        self.assertIsNone(self.send("状态"))

    def test_connector_attribution(self):
        footer = "*Sent using* <@UAPP001>"
        with patch.object(self.bot.api, "search", wraps=self.bot.api.search) as search:
            self.assertIn("书店", self.send("搜索 大宁 " + footer)[1])
            self.assertIn("半小时", self.send("评论 1\n" + footer, 2)[1])
            self.assertIn("勿粘贴", self.send("搜索 <@UOTHER1> " + footer, 3)[1])
            self.assertIn("勿粘贴", self.send("搜索 大宁 " + footer + " extra", 4)[1])
            search.assert_called_once_with("大宁", False)

    def test_different_thread(self):
        self.send("搜索 大宁")
        self.assertIn("原搜索", self.send("详情 1", 2, thread_ts="other")[1])

    def test_expiry(self):
        self.send("搜索 大宁")
        self.t += 601
        self.assertIn("重新搜索", self.send("评论 1", 2)[1])

    def test_edges(self):
        self.send("搜索 大宁")
        self.assertIn("范围", self.send("详情 0", 2)[1])
        self.assertIn("范围", self.send("评论 6", 3)[1])
        self.assertIn("勿粘贴", self.send("搜索 https://test.example", 4)[1])

    def test_write_command_is_not_routed(self):
        self.assertIn("搜索", self.send("发帖 test")[1])
        with self.assertRaises(ValueError):
            XHS("test").request("publish", {})

    def test_busy(self):
        with self.bot.busy:
            self.assertIn("执行", self.send("搜索 大宁")[1])

    def test_filter(self):
        items = FakeAPI().search("x", False)
        items += [{"modelType": "live_v2"}, {}, items[0], {"id": "test", "noteCard": {}}]
        self.assertEqual(len(notes_from(items)), 2)
        self.assertEqual(len(notes_from([{**items[0], "id": str(i)} for i in range(8)])), 5)

    def test_empty_comments_and_mismatch(self):
        note = Note("1", "secret", "title")
        self.assertIn("没有读取", display_detail({"note": {"title": "A"}}, note, True))
        with self.assertRaises(Notice):
            display_detail({"note": {"noteId": "2"}}, note, False)

    def test_qr_only_local(self):
        raw = b"\x89PNG\r\n\x1a\nexample"
        self.assertEqual(xhs.qr_image("data:image/png;base64," + base64.b64encode(raw).decode())[0], raw)
        with self.assertRaises(Notice):
            xhs.qr_image("https://example.org/login")

    @patch("xhs.sys.stdin.isatty", return_value=False)
    def test_background_login_never_requests_qr(self, _isatty):
        api = Mock()
        api.status.return_value = True
        xhs.login(api)
        api.status.assert_called_once_with()
        api.status.return_value = False
        with self.assertRaisesRegex(Notice, "未登录"):
            xhs.login(api)
        api.request.assert_not_called()

    @patch.dict(os.environ, {"XHS_START_DOCKER_DESKTOP": "1", "DOCKER_CONTEXT": "",
                             "DOCKER_HOST": "unix:///test/docker.sock"})
    @patch("xhs.shutil.which", return_value="/test/docker")
    @patch("xhs.subprocess.run")
    def test_background_docker_startup(self, run, _which):
        run.return_value.returncode = 0
        xhs.assert_local_docker()
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][:2], ["docker", "info"])
        run.reset_mock()
        run.return_value.returncode = 1
        xhs.assert_local_docker()
        self.assertEqual(run.call_count, 2)
        run.assert_called_with(["docker", "desktop", "start", "--timeout", "120"], check=True)
        run.reset_mock()
        os.environ["DOCKER_HOST"] = "tcp://example.org"
        with self.assertRaises(Notice):
            xhs.assert_local_docker()
        run.assert_not_called()

    def test_login_only_never_connects_slack(self):
        config = Mock()
        config.stat.return_value.st_mode = 0o600
        config.read_text.return_value = json.dumps(CFG)
        api = Mock()
        with (patch.object(xhs, "CONFIG", config),
              patch.object(xhs, "VENV", Path(xhs.sys.prefix)),
              patch.object(xhs, "PYTHON", Path(xhs.sys.executable)),
              patch.object(xhs, "backend", return_value=contextlib.nullcontext(api)),
              patch.object(xhs, "login") as login,
              patch.object(xhs, "make_app") as make,
              patch("xhs.logging.disable"), patch("builtins.print")):
            xhs.start("login")
        login.assert_called_once_with(api)
        make.assert_not_called()

    def test_settings_and_manifest(self):
        xhs.check_config(CFG)
        with self.assertRaises(Notice):
            xhs.check_config({**CFG, "channel": "#invalid"})
        m = json.loads(Path(__file__).with_name("manifest.json").read_text())
        self.assertTrue(m["settings"]["socket_mode_enabled"])
        self.assertEqual(m["settings"]["event_subscriptions"]["bot_events"], ["app_mention"])
        self.assertEqual(set(m["oauth_config"]["scopes"]["bot"]), {"app_mentions:read", "chat:write"})

    def test_sdk_dispatch(self):
        self.dispatch_pair(preview=False)

    def test_preview(self):
        self.dispatch_pair(preview=True)

    def dispatch_pair(self, preview):
        from slack_bolt import BoltRequest
        from slack_sdk.web import WebClient, SlackResponse
        captured, done = [], threading.Event()
        def offline(method, **kwargs):
            if method == "auth.test":
                data = {"ok": True, "team_id": "TDEMO01", "user_id": "UBOT001", "bot_id": "BDEMO01"}
            elif method == "chat.postMessage":
                captured.append(kwargs["json"])
                done.set()
                data = {"ok": True}
            else:
                raise AssertionError(method)
            return SlackResponse(client=None, http_verb="POST", api_url="mock",
                                  req_args={}, data=data, headers={}, status_code=200)
        with patch.object(WebClient, "api_call", side_effect=offline):
            app = make_app(CFG, FakeAPI(), preview=preview)
            commands = ["搜索 大宁", "评论 1"] if preview else ["看下crwv的最新动态", "看看第一篇的评论"]
            for num, command in enumerate(commands, 1):
                event = mention(command, num)
                if num == 1:
                    event.pop("thread_ts")
                payload = {"type": "event_callback", "event": event, "event_id": f"Ev{num}",
                           "team_id": "TDEMO01", "api_app_id": "ADEMO01"}
                done.clear()
                resp = app.dispatch(BoltRequest(mode="socket_mode", body=payload))
                self.assertEqual(resp.status, 200)
                self.assertTrue(done.wait(3))
        self.assertIn("大宁" if preview else "「CRWV」的搜索结果（最新排序）", captured[0]["text"])
        self.assertIn("大约半小时", captured[-1]["text"])
        for out in captured:
            self.assertEqual("模拟数据" in out["text"], preview)
            self.assertEqual(out["thread_ts"], "1.000001")
            self.assertEqual(out["channel"], "CDEMO01")
            self.assertEqual(out["blocks"][0]["text"]["type"], "plain_text")
            self.assertNotIn("LOCAL_ONLY", str(out))

    def test_local_http_contract(self):
        seen = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                if self.path == "/health":
                    return self.send_json({"service": "xiaohongshu-mcp"})
                if self.headers.get("Authorization") != "Bearer local":
                    self.send_error(401)
                    return
                if self.path == "/api/v1/login/status":
                    return self.send_json({"is_logged_in": True})
                arg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.command, self.path, arg))
                if self.path.endswith("/search"):
                    self.send_json({"feeds": FakeAPI().search("", True)})
                else:
                    self.send_json({"data": {"note": {"title": "x"}, "comments": {"list": []}}})
            do_POST = do_GET
            def send_json(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"success": True, "data": data}).encode())
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(xhs, "PORT", srv.server_port):
                    self.assertTrue(xhs.is_ready())
                with self.assertRaises(Notice):
                    XHS("wrong", srv.server_port).status()
                api = XHS("local", srv.server_port)
                self.assertTrue(api.status())
                note = notes_from(api.search("大宁", True))[0]
                self.assertEqual(api.detail(note)["note"]["title"], "x")
                self.assertEqual(seen, [("POST", "/api/v1/feeds/search",
                    {"keyword": "大宁", "filters": {"sort_by": "最新"}}),
                    ("POST", "/api/v1/feeds/detail",
                    {"feed_id": "sample-1", "xsec_token": "LOCAL_ONLY_1", "load_all_comments": False})])
            finally:
                srv.shutdown()
                thread.join()

if __name__ == "__main__":
    unittest.main()
