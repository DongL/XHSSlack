#!/usr/bin/env python3
"""Launcher for a single-user Slack app on macOS. Python 3.10+."""
import base64
import contextlib
import getpass
import http.client
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

from bridge import Bridge, Notice, XHS, make_app

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / "bin/python"
STATE = Path.home() / "Library/Application Support/XHSSlack"
CONFIG = STATE / "settings.json"
IMAGE = "xpzouying/xiaohongshu-mcp:v2.8.0"
CONTAINER = "xhs-slack-local-v1"
VOLUME = "xhs-slack-data-v1"
NATIVE = ROOT / "xiaohongshu-mcp-darwin-arm64"
PORT = 18060

def check_config(settings):
    patterns = {"bot_token": r"xoxb-[A-Za-z0-9_-]+", "app_token": r"xapp-[A-Za-z0-9_-]+",
                "member": r"[UW][A-Z0-9]{5,}", "channel": r"[CG][A-Z0-9]{5,}"}
    for name, pat in patterns.items():
        if not re.fullmatch(pat, settings.get(name, "")):
            raise Notice(f"{name} 格式不正确。请重新运行 python3 xhs.py setup，填写 ID 而非名称。")

def setup():
    if not sys.stdin.isatty():
        raise Notice("请在 Mac 交互式终端运行 setup。")
    if not PYTHON.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "-r", str(ROOT/"requirements.txt")], check=True)
    print("只在本机输入 Slack 凭据。配置以当前用户可读写的明文文件保存。")
    if CONFIG.exists() and input("要替换现有配置吗？输入 yes 继续  ").strip() != "yes":
        return
    settings = {
        "member": input("你的 Slack Member ID（U…）  ").strip().upper(),
        "channel": input("专用私密频道 ID（C… 或 G…）  ").strip().upper(),
        "bot_token": getpass.getpass("Bot User OAuth Token（xoxb-，输入隐藏）  ").strip(),
        "app_token": getpass.getpass("App-Level Token（xapp-，输入隐藏）  ").strip(),
    }
    check_config(settings)
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    STATE.chmod(0o700)
    with tempfile.NamedTemporaryFile("w", dir=STATE, delete=False) as f:
        json.dump(settings, f)
    os.replace(f.name, CONFIG)
    print("已保存。可先执行 python3 xhs.py preview 测试 Slack。")

def is_ready():
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=2)
    try:
        conn.request("GET", "/health")
        res = conn.getresponse()
        if res.status != 200:
            return False
        body = json.loads(res.read(65536))
        if (body.get("data") or {}).get("service") != "xiaohongshu-mcp":
            raise Notice("18060 端口上的服务与预期不符。")
        # A protected endpoint must reject a missing bearer token.
        conn.close()
        conn.request("GET", "/api/v1/login/status")
        if conn.getresponse().status != 401:
            raise Notice("服务未正确启用身份认证，已停止。")
        return True
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        conn.close()

def assert_local_docker():
    desktop_bin = Path("/Applications/Docker.app/Contents/Resources/bin")
    if not shutil.which("docker") and (desktop_bin / "docker").is_file():
        os.environ["PATH"] = str(desktop_bin) + os.pathsep + os.environ.get("PATH", os.defpath)
    if not shutil.which("docker"):
        raise Notice("请安装并打开 Docker Desktop。Apple Silicon 也可以使用 README 中的原生模式。")
    host = os.environ.get("DOCKER_HOST", "")
    if os.environ.get("DOCKER_CONTEXT") or not host:
        host = subprocess.check_output(["docker", "context", "inspect", "--format",
                                         "{{.Endpoints.docker.Host}}"], text=True).strip()
    if not host.startswith("unix://"):
        raise Notice("请切到本机 Docker Desktop 的 Unix socket 环境。")
    if os.environ.get("XHS_START_DOCKER_DESKTOP") == "1":
        # At macOS login the LaunchAgent can run before Docker Desktop.
        try:
            ready = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=15).returncode == 0
        except subprocess.TimeoutExpired:
            ready = False
        if not ready:
            subprocess.run(["docker", "desktop", "start", "--timeout", "120"], check=True)

@contextlib.contextmanager
def backend(native):
    if not native:
        assert_local_docker()
    with socket.socket() as check:
        check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            check.bind(("127.0.0.1", PORT))
        except OSError:
            raise Notice("本机 18060 端口不可用，请先检查是否已有实例。") from None
    secret = secrets.token_urlsafe(32)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SLACK_", "OPENAI_", "ANTHROPIC_"))}
    env["AUTH_TOKEN"] = secret
    if native:
        if not os.access(NATIVE, os.X_OK):
            raise Notice("未找到可执行的 macOS arm64 主程序，请按 README 的原生模式说明安装。")
        env["COOKIES_PATH"] = str(STATE/"cookies.json")
        print("启动本机程序。首次使用可能需下载其内置浏览器。", flush=True)
        proc = subprocess.Popen([str(NATIVE), "-port", f"127.0.0.1:{PORT}"], cwd=STATE,
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print("启动 Docker 容器。首次使用将下载镜像。", flush=True)
        args = ["docker", "run", "--rm", "-d", "--name", CONTAINER, "--platform", "linux/amd64",
                "--log-driver", "none", "--shm-size", "512m",
                "-e", "AUTH_TOKEN", "-e", "COOKIES_PATH=/app/data/cookies.json",
                "-v", f"{VOLUME}:/app/data", "-p", f"127.0.0.1:{PORT}:18060", IMAGE]
        cid = subprocess.check_output(args, env=env, text=True).strip()
    try:
        for _ in range(300 if native else 60):
            if native and proc.poll() is not None:
                raise Notice("原生服务已退出，请检查可执行文件、版本和浏览器下载网络。")
            if is_ready():
                break
            time.sleep(1)
        else:
            raise Notice("服务没有按时就绪。请检查 Docker Desktop 的 amd64 支持或使用原生模式。")
        yield XHS(secret, PORT)
    finally:
        if native:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        else:
            subprocess.run(["docker", "stop", "-t", "8", cid], stdout=subprocess.DEVNULL, check=False)

def qr_image(src):
    m = re.fullmatch(r"data:image/(png|jpe?g|webp);base64,(.+)", src or "", re.I)
    if not m or len(src) > 2_000_000:
        raise Notice("二维码格式不受支持。请检查手机 App 是否提示验证或限制。")
    try:
        buf = base64.b64decode(m[2], validate=True)
    except ValueError:
        raise Notice("登录二维码解析失败。") from None
    if not buf.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")):
        raise Notice("登录二维码文件格式异常。")
    return buf, "." + m[1].lower()

def login(api):
    if not sys.stdin.isatty():
        # A LaunchAgent has no terminal to confirm a new QR sign-in.
        if not api.status():
            raise Notice("小红书未登录。请在 Mac 终端前台运行启动命令，扫码登录后再启动后台服务。")
        return
    print("检查登录状态。如出现小红书登录二维码，请仅在本机扫码。", flush=True)
    data = api.request("login/qrcode")
    if data.get("is_logged_in") is True:
        return
    buf, ext = qr_image(data.get("img"))
    with tempfile.TemporaryDirectory(dir=STATE) as folder:
        path = Path(folder) / ("XHS-login" + ext)
        path.write_bytes(buf)
        subprocess.run(["open", "-a", "Preview", str(path)], check=True)
        input("请用小红书 App 扫码并在手机确认，等几秒再按回车。勿分享二维码。")
    if not api.status():
        raise Notice("未确认登录。请检查手机 App，若有风控提示请停止使用。")

def start(op):
    if not CONFIG.is_file():
        raise Notice("请先执行 python3 xhs.py setup。")
    if not PYTHON.exists():
        raise Notice("缺少项目虚拟环境，请先执行 python3 xhs.py setup。")
    if Path(sys.prefix).resolve() != VENV.resolve():
        os.execv(str(PYTHON), [str(PYTHON), str(ROOT/"xhs.py"), op])
    if CONFIG.stat().st_mode & 0o077:
        raise Notice("配置文件可被其他用户访问。请重新执行 setup。")
    config = json.loads(CONFIG.read_text())
    check_config(config)
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    # Keep third-party SDK diagnostics and message bodies out of the terminal.
    logging.disable(logging.CRITICAL)
    preview = op == "preview"
    if preview:
        from sample import FakeAPI
        print("Slack 试跑模式。将向指定频道回复模拟数据，不会访问小红书。按 Ctrl+C 停止。", flush=True)
        service = contextlib.nullcontext(FakeAPI())
    else:
        print("第三方自动化可能导致账号受到限制。按 Ctrl+C 停止。", flush=True)
        service = backend(op == "native")
    with service as api:
        if not preview:
            login(api)
            if op == "login":
                print("小红书登录已确认。", flush=True)
                return
        print("正在连接 Slack…", flush=True)
        handler = SocketModeHandler(make_app(config, api, preview=preview), config["app_token"])
        try:
            handler.connect()
            print("已连接。请在指定频道 @xhs 帮助。保持 Mac 唤醒并联网。", flush=True)
            while True:
                time.sleep(60)
        finally:
            handler.close()

def demo():
    from sample import FakeAPI, mention
    bridge = Bridge(FakeAPI(), "UDEMO01", "CDEMO01")
    print("离线演示 · 虚构内容 · 不连接任何账号")
    for i, cmd in enumerate(("搜索 大宁周末", "评论 1", "详情 1"), 1):
        print("\n> @xhs", cmd)
        print(bridge.receive(mention(cmd, i), str(i), "UBOT001")[1])

def main():
    os.umask(0o077)
    op = sys.argv[1] if len(sys.argv) == 2 else "help"
    if op == "demo":
        return demo()
    if op not in ("setup", "preview", "login", "start", "native"):
        print("python3 xhs.py demo | setup | preview | login | start | native")
        return
    if sys.version_info < (3, 10):
        raise Notice("请使用 Python 3.10 或更高版本。")
    if sys.platform != "darwin":
        raise Notice("登录及启动脚本面向 macOS，离线演示可跨平台运行。")
    if op == "setup":
        setup()
    else:
        # Let launchd's stop signal unwind the Socket Mode and backend contexts.
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        start(op)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已停止。")
    except Notice as exc:
        sys.exit(str(exc))
    except subprocess.CalledProcessError as exc:
        sys.exit(f"运行 {Path(exc.cmd[0]).name} 失败，请检查上方提示。")
    except Exception as exc:
        code = getattr(exc, "response", {}).get("error", "")
        sys.exit(f"启动失败 {type(exc).__name__} {code}。请检查配置、网络和 README 排错说明。")
