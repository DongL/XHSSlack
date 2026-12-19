# XHSSlack

[English](#english) · [简体中文](#简体中文)

## English

Search Xiaohongshu (小红书) from Slack, then open a note or read its comments in the same thread. XHSSlack runs on your Mac and responds to one member in one channel. Slack Socket Mode lets it work without a public URL.

**The bot uses Chinese commands and replies.** You can search for English keywords, including stock symbols. The examples below pair each request with its meaning in English.

[Commands](#slack-commands) · [Offline demo](#offline-demo) · [Slack setup](#connect-slack) · [Live search](#live-search) · [Troubleshooting](#troubleshooting)

### Slack commands

Start each message with a real `@xhs` mention selected from Slack’s autocomplete menu. For a follow-up, **reply in the original search thread** and mention the bot again.

| What you want | Ask in Chinese | Short command |
| --- | --- | --- |
| Latest posts about CRWV | `@xhs 看下crwv的最新动态` | `@xhs 最新 CRWV` |
| Weekend markets in Daning | `@xhs 帮我搜一下大宁周末市集` | `@xhs 搜索 大宁周末市集` |
| Text and comments from result 2 | `@xhs 看看第二篇` | `@xhs 详情 2` |
| Comments on result 1 | `@xhs 看看第一篇的评论` | `@xhs 评论 1` |
| Xiaohongshu sign-in status | `@xhs 看下登录状态` | `@xhs 状态` |
| Usage examples | `@xhs 怎么用` | `@xhs 帮助` |

The first line of a search reply shows the keyword and sort order. Each search returns up to **5 notes** with titles, authors, and available engagement counts. Result numbers last **10 minutes** in that thread. A new search in the same thread replaces them. A restart clears them.

Details include up to 800 characters of note text and 5 comment excerpts of up to 160 characters each. The bot reads the first batch of text comments it receives. It doesn’t expand nested replies, extract text from images, or transcribe videos. A note may have comments even if none appear in Slack.

### How Chinese requests work

The `normalize_command` function in [bridge.py](bridge.py) uses regular expressions on your Mac. For `看下crwv的最新动态`, it removes the request phrase `看下`, recognizes `的最新动态` as a request for recent posts, and uppercases the short symbol `crwv`. The result is `最新 CRWV`. The bot sends `CRWV` as the search term and requests `最新` sorting. Xiaohongshu determines the final order.

The same rules turn `看看第一篇的评论` into `评论 1`. The bot looks up the first result saved for the current thread. It uses no language model or AI API key and returns notes and comments without generating analysis.

For precise wording, use `搜索`, `搜`, or `最新` followed by a space and the exact search term. For example, `@xhs 搜索 特斯拉的最新消息` keeps the whole phrase as the keyword. Use 1–80 characters and leave out links, mentions, and credentials.

### Offline demo

Use Python 3.10 or newer. The demo runs offline with fictional notes and needs no accounts, Docker, or Slack packages. The Slack and live modes run on macOS.

```bash
git clone https://github.com/DongL/XHSSlack.git
cd XHSSlack
python3 --version
python3 xhs.py demo
```

If you downloaded a ZIP, open the extracted folder in Terminal and run the last two commands. Use the folder containing `xhs.py` for the rest of this guide.

### Connect Slack

1. Create a private Slack channel for yourself, such as `#my-xhs-test`. Copy the channel ID from channel details and your member ID from **Profile → More**.
2. Run `pbcopy < manifest.json`. In [Slack Apps](https://api.slack.com/apps), choose **Create New App → From a manifest**, select your workspace, and paste the [JSON manifest](manifest.json). Review it and create a separate app.
3. Under **Basic Information → App-Level Tokens → Generate Token and Scopes**, create an app-level token named `socket` with only `connections:write`. Save the `xapp-` token. You can reuse one with that scope from the same app.
4. Under **OAuth & Permissions → Install to Workspace**, authorize the app and copy the **Bot User OAuth Token** starting with `xoxb-`. Your workspace may require admin approval.
5. In the private channel, use `/invite @xhs` and select the bot, or use **Integrations → Add apps** in channel details.
6. Run setup in Terminal. When prompted, enter your **member ID**, **channel ID**, **bot token** (`xoxb-`), and **app-level token** (`xapp-`), in that order. The token prompts hide your input. Keep both tokens out of chat.

```bash
python3 xhs.py setup
python3 xhs.py preview
```

Setup creates `.venv` and installs Slack Bolt and the Slack SDK from [requirements.txt](requirements.txt). If prompted to replace an existing configuration, type `yes` only if you intend to overwrite it. If the virtual environment stops working after moving the project, move the old `.venv` aside and rerun setup.

**Preview uses real Slack and sample notes.** Wait for `已连接` (connected), send `@xhs 搜索 大宁周末`, then reply in that thread with `@xhs 评论 1`. Both replies should say `模拟数据` (sample data). Preview needs no Docker or Xiaohongshu account.

Press **Ctrl+C** to stop preview before starting live search. Run one Slack listener per app so searches and follow-ups reach the same process.

### Live search

> **Account risk** — Live search uses the third-party browser automation project `xiaohongshu-mcp`. Users have [reported warnings, restrictions, and bans](https://github.com/xpzouying/xiaohongshu-mcp/issues/877). The cause of each report is uncertain. Even read-only use can carry risk. Follow platform rules and stop if you see a warning, verification challenge, or account restriction. You can stay in preview mode.

Choose one backend. Each stores its own session, so switching may require a new sign-in.

#### Docker Desktop

Start [Docker Desktop](https://www.docker.com/products/docker-desktop/) on your Mac. Once its engine is ready, run the following command.

```bash
python3 xhs.py start
```

The first run pulls `xpzouying/xiaohongshu-mcp:v2.8.0` from Docker Hub for `linux/amd64`. Apple Silicon requires amd64 emulation in Docker Desktop. If you encounter architecture or browser startup errors, try the native option below.

To sign in to Xiaohongshu before starting live search, run `python3 xhs.py login` after setup. Stop any live backend first. Slack preview can stay running. The command saves the session in the Docker volume and exits without changing the Slack mode.

#### Native on Apple Silicon

On an M-series Mac, download the macOS ARM64 binary from the [upstream v2.8.0 release](https://github.com/xpzouying/xiaohongshu-mcp/releases/tag/v2.8.0). Verify its source, extract it if necessary, and place `xiaohongshu-mcp-darwin-arm64` beside `xhs.py`. The first launch may download a browser. If macOS blocks the binary, use Docker.

```bash
chmod u+x ./xiaohongshu-mcp-darwin-arm64
python3 xhs.py native
```

#### Sign in and run

If a QR code opens in the macOS Preview app, scan it with Xiaohongshu on your phone and confirm there. Wait a few seconds, then press **Return** in Terminal. Keep the QR code private. An existing session usually skips this step.

Once you see `已连接`, try `@xhs 看下crwv的最新动态` in your configured channel. Keep Terminal open and the Mac awake and online. Your personal Chrome and ChatGPT windows can stay closed. **Ctrl+C** stops the foreground bot and its backend, preserving the login session.

### Existing macOS background service

This section applies only if you already have `~/Library/LaunchAgents/local.xhsslack.bot.plist`. Setup does not install a LaunchAgent. The configured service can start at macOS login without an open terminal. Its argument selects `preview` for sample data or `start` for live Docker search.

```bash
launchctl print "gui/$(id -u)/local.xhsslack.bot"
tail -n 10 "$HOME/Library/Application Support/XHSSlack/service.log"
```

Before running another Slack listener in Terminal, stop the background job with `launchctl bootout "gui/$(id -u)/local.xhsslack.bot"`. After exiting the foreground process, restore the configured mode with `launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.xhsslack.bot.plist"`.

The live background job checks the session once and exits if sign-in is needed. Sign in from Terminal before restarting the job. With `XHS_START_DOCKER_DESKTOP=1`, the launcher checks the engine and starts Docker Desktop if needed.

### Privacy and permissions

- The Slack app subscribes only to `app_mention` over Socket Mode and requests `app_mentions:read` and `chat:write`. It filters by member and channel ID and ignores direct messages. Other members of the configured channel can still see replies.
- Live searches send keywords to Xiaohongshu. Slack retains requests and replies under your workspace’s retention policy. Avoid sensitive searches. The bot keeps login QR codes, cookies, and note access tokens out of Slack.
- Setup stores Slack credentials in plaintext at `~/Library/Application Support/XHSSlack/settings.json`. The directory uses mode `700` and the file uses `600`. Keep this folder private. To retire the bot, uninstall the Slack app, revoke the app-level token, and remove the local configuration.
- Docker stores login data in the `xhs-slack-data-v1` volume. Docker administrators can read the container configuration and volume. Native mode uses `cookies.json` in the settings directory. To sign out, manage devices in Xiaohongshu and clear the corresponding local login data as needed.
- The backend listens on `127.0.0.1:18060` with a temporary bearer token. Keep it off public and shared networks. The bot allows only sign-in checks, QR retrieval, searches, and note details. It cannot publish, comment, or like posts on Xiaohongshu. It runs no scheduled searches.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| No reply | Try `preview`. Check for `已连接`, the member and channel IDs, the bot’s channel membership, and a real `@xhs` mention at the start. Verify Socket Mode and `app_mention`. Rerun `setup` to correct settings. |
| `invalid_auth` or `not_allowed_token_type` | Use the same app’s installed bot token and app-level token with `connections:write`. |
| `not_in_channel` or `channel_not_found` | Invite the app to the configured private channel. |
| Missing result number | Mention `@xhs` in the search thread within 10 minutes. Check for a restart or a second listener. Search again if needed. |
| Docker name conflict | Inspect `docker ps -a --filter name=xhs-slack-local-v1`. Only run `docker stop xhs-slack-local-v1` after confirming it is a leftover instance of this project. |
| Port busy | Run `lsof -nP -iTCP:18060 -sTCP:LISTEN`. The launcher leaves existing services alone. |
| Sign-in failure or restricted search | Stop the bot and check the mobile app for account notices. Avoid repeated retries. |

### Development

[xhs.py](xhs.py) handles setup, the backend, QR login, and Slack connectivity. In [bridge.py](bridge.py), `Bridge` checks permissions, deduplicates events, and tracks thread results. `XHS` calls the local HTTP API and `make_app` registers the Slack listener. [sample.py](sample.py) provides offline data.

After setup, run the [tests](test_bridge.py) with simulated Slack events and a local HTTP server.

```bash
.venv/bin/python -m unittest -v
```

[Slack Socket Mode](https://docs.slack.dev/tools/bolt-python/concepts/socket-mode/) · [App mentions](https://docs.slack.dev/reference/events/app_mention/) · [Upstream REST API](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docs/API.md) · [Docker setup](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docker/README.md)

---

## 简体中文

在 Slack 里搜索小红书笔记，再在同一讨论串里查看正文和评论。XHSSlack 运行在你的 Mac 上，只响应指定成员在指定频道发出的请求。它通过 Slack Socket Mode 连接，无需公网地址。

**机器人使用中文指令和中文回复。** 搜索词可以是中文，也可以是英文或股票代码。

[常用指令](#常用指令) · [离线演示](#离线演示) · [连接 Slack](#连接-slack) · [启用真实查询](#启用真实查询) · [常见问题](#常见问题) · [English](#english)

### 常用指令

每条消息都要以 `@xhs` 开头，请从 Slack 的自动补全菜单里选中机器人。要查看某篇笔记或评论，请**在原搜索消息的讨论串里回复**，并再次提及 `@xhs`。

| 想做什么 | 自然说法 | 简短指令 |
| --- | --- | --- |
| 看 CRWV 的最新动态 | `@xhs 看下crwv的最新动态` | `@xhs 最新 CRWV` |
| 搜索大宁周末市集 | `@xhs 帮我搜一下大宁周末市集` | `@xhs 搜索 大宁周末市集` |
| 看第 2 篇的正文和评论 | `@xhs 看看第二篇` | `@xhs 详情 2` |
| 看第 1 篇的评论 | `@xhs 看看第一篇的评论` | `@xhs 评论 1` |
| 检查小红书登录状态 | `@xhs 看下登录状态` | `@xhs 状态` |
| 查看用法 | `@xhs 怎么用` | `@xhs 帮助` |

搜索回复的第一行会显示搜索词和排序方式。每次最多列出 **5 篇笔记**，包括标题、作者和能读到的互动数据。编号在当前讨论串里 **10 分钟内有效**。同一讨论串里的新搜索会替换旧编号，重启也会清空编号。

详情最多显示 800 字正文和 5 条评论节选，每条最多 160 字。机器人只读取接口首次返回的文字评论，不展开楼中楼，也不提取图片文字或视频声音。没有读到评论，不代表原笔记没有评论。

### 机器人如何理解中文

[bridge.py](bridge.py) 里的 `normalize_command` 函数在 Mac 上用正则表达式识别常见说法。以 `看下crwv的最新动态` 为例，机器人先去掉「看下」，再根据「的最新动态」选择最新排序，并把简短的代码 `crwv` 转成大写。整句话就变成了 `最新 CRWV`。查询时，机器人会把 `CRWV` 作为搜索词，请求按「最新」排序，最终顺序以小红书返回的结果为准。

同样，`看看第一篇的评论` 会变成 `评论 1`。机器人根据当前讨论串里保存的编号找到第 1 篇笔记。整个过程无需大语言模型或 AI API 密钥，回复直接展示笔记和评论，不生成分析或总结。

如果想精确指定搜索词，可在 `搜索`、`搜` 或 `最新` 后加空格，再输入完整关键词。例如，`@xhs 搜索 特斯拉的最新消息` 会保留「特斯拉的最新消息」作为搜索词。搜索词限 1 至 80 个字符，请勿粘贴链接、账号或令牌。

### 离线演示

需要 Python 3.10 或更高版本。离线演示使用虚构笔记，无需账号、Docker 或 Slack 依赖包。连接 Slack 和运行真实查询需要 macOS。

```bash
git clone https://github.com/DongL/XHSSlack.git
cd XHSSlack
python3 --version
python3 xhs.py demo
```

如果下载的是 ZIP 压缩包，请解压后在终端进入项目目录，运行最后两条命令。后续命令都在包含 `xhs.py` 的目录里执行。

### 连接 Slack

1. 在自己的 Slack 工作区新建一个只有自己加入的私密频道，例如 `#my-xhs-test`。在频道详情里复制频道 ID，在个人资料的「更多」菜单里复制成员 ID。
2. 在终端运行 `pbcopy < manifest.json`。打开 [Slack Apps](https://api.slack.com/apps)，选择 **Create New App → From a manifest**，选好工作区后粘贴 [JSON 清单](manifest.json)。检查内容，创建一个独立应用。
3. 在 **Basic Information → App-Level Tokens → Generate Token and Scopes** 创建名为 `socket` 的应用级令牌，只勾选 `connections:write`。保存以 `xapp-` 开头的令牌。如果同一个应用已有该权限的令牌，可以复用。
4. 在 **OAuth & Permissions → Install to Workspace** 安装并授权，复制以 `xoxb-` 开头的 **Bot User OAuth Token**。部分工作区需要管理员审批。
5. 在刚建好的频道里输入 `/invite @xhs`，从补全菜单选中机器人。也可以在频道详情里选择 **Integrations → Add apps**。
6. 在终端运行下面的设置命令，按提示依次输入**成员 ID**、**频道 ID**、**机器人令牌**（`xoxb-`）和**应用级令牌**（`xapp-`）。输入令牌时屏幕不会显示内容。请只在本机输入，不要发到聊天里。

```bash
python3 xhs.py setup
python3 xhs.py preview
```

`setup` 会创建 `.venv`，再根据 [requirements.txt](requirements.txt) 安装 Slack Bolt 和 Slack SDK。如果提示是否替换现有配置，确认需要覆盖时再输入 `yes`。移动项目后若虚拟环境失效，请移走旧的 `.venv`，重新运行 `setup`。

**试跑模式连接真实的 Slack，使用模拟笔记。** 看到「已连接」后，发送 `@xhs 搜索 大宁周末`，再在这条消息的讨论串里回复 `@xhs 评论 1`。两条回复都应标有「模拟数据」。试跑无需 Docker 或小红书账号。

按 **Ctrl+C** 结束试跑，再启动真实查询。同一个 Slack 应用只运行一个监听进程，确保搜索和后续回复由同一进程处理。

### 启用真实查询

> **账号风险** — 真实查询使用第三方浏览器自动化项目 `xiaohongshu-mcp`。有用户[反馈过账号预警、功能限制及封禁](https://github.com/xpzouying/xiaohongshu-mcp/issues/877)，具体原因尚不明确。仅浏览也有风险。请遵守平台规则，遇到警告、验证要求或账号限制时立即停止。也可以只使用试跑模式。

下面两种方式任选其一。它们分别保存登录状态，切换方式后可能需要重新扫码。

#### 使用 Docker Desktop

打开本机的 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，等 Docker 引擎就绪后运行以下命令。

```bash
python3 xhs.py start
```

首次运行会从 Docker Hub 下载 `linux/amd64` 架构的 `xpzouying/xiaohongshu-mcp:v2.8.0` 镜像。Apple Silicon 需要 Docker Desktop 支持 amd64 模拟。如果遇到架构或浏览器启动问题，可以尝试下面的原生模式。

完成设置后，若只想为 Docker 模式登录小红书，可运行 `python3 xhs.py login`。Slack 试跑期间也可以执行。登录完成后容器自动退出，登录状态保存在 Docker 数据卷里，Slack 运行模式保持不变。如果已有真实查询服务在运行，请先停止该服务。

#### 使用 Apple Silicon 原生模式

在 M 系列 Mac 上，从[上游 v2.8.0 发布页](https://github.com/xpzouying/xiaohongshu-mcp/releases/tag/v2.8.0)下载 macOS ARM64 版本。核实来源，按需解压，把 `xiaohongshu-mcp-darwin-arm64` 放在 `xhs.py` 旁边。首次启动可能需要下载浏览器。若 macOS 阻止运行该程序，请改用 Docker。

```bash
chmod u+x ./xiaohongshu-mcp-darwin-arm64
python3 xhs.py native
```

#### 扫码登录与日常使用

如果 Mac 的「预览」应用打开了二维码，请用手机上的小红书 App 扫码并确认。等几秒，再回到终端按**回车键**。不要分享二维码。登录状态仍有效时通常会跳过这一步。

看到「已连接」后，在指定频道尝试 `@xhs 看下crwv的最新动态`。前台运行时，请保持终端开启、Mac 唤醒并联网。个人 Chrome 和 ChatGPT 窗口可以关闭。按 **Ctrl+C** 会停止前台机器人和随它启动的后端，保留登录状态。

### 已安装的 macOS 后台服务

本节只适用于已有 `~/Library/LaunchAgents/local.xhsslack.bot.plist` 的 Mac。`setup` 不会安装 LaunchAgent。如果已配置登录启动，后台服务可以在登录 macOS 时自动运行，无需打开终端。启动参数 `preview` 表示试跑，`start` 表示通过 Docker 进行真实查询。

```bash
launchctl print "gui/$(id -u)/local.xhsslack.bot"
tail -n 10 "$HOME/Library/Application Support/XHSSlack/service.log"
```

要在前台启动另一个 Slack 监听进程，请先用 `launchctl bootout "gui/$(id -u)/local.xhsslack.bot"` 停止后台服务。退出前台进程后，运行 `launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.xhsslack.bot.plist"` 恢复原有模式。

后台真实查询服务只检查一次登录状态。若需要重新登录，服务会退出。请先在终端登录，再启动后台服务。若设置了 `XHS_START_DOCKER_DESKTOP=1`，启动器会检查 Docker 引擎，并在需要时启动 Docker Desktop。

### 数据与权限

- Slack 应用通过 Socket Mode 只订阅 `app_mention`，只申请 `app_mentions:read` 和 `chat:write` 权限。机器人按成员和频道 ID 筛选消息，不响应私信。指定频道里的其他成员仍能看到回复。
- 真实查询会将关键词发给小红书。Slack 按工作区的留存规则保存请求和回复。请避免查询敏感信息。机器人不会把登录二维码、Cookie 或笔记访问令牌发到 Slack。
- Slack 凭据以明文保存在 `~/Library/Application Support/XHSSlack/settings.json`，目录权限为 `700`，文件权限为 `600`。请勿分享该目录。如果不再使用，请卸载 Slack 应用、撤销应用级令牌，再移除本地配置。
- Docker 把登录数据保存在 `xhs-slack-data-v1` 数据卷中。Docker 管理员可以读取容器配置和数据卷。原生模式使用配置目录中的 `cookies.json`。若需退出登录，请在小红书里管理登录设备，并按需清除对应的本地登录数据。
- 后端仅监听 `127.0.0.1:18060`，每次启动使用临时 Bearer 令牌。请勿将它暴露在公网或共享网络上。机器人只允许检查登录、获取二维码、搜索和读取笔记详情，不会在小红书发布、跟帖、点赞或定时抓取。

### 常见问题

| 遇到的情况 | 排查方法 |
| --- | --- |
| 机器人没有回复 | 先用 `preview`。确认终端显示「已连接」，核对成员和频道 ID，确保机器人已加入频道、消息以真正的 `@xhs` 提及开头、Socket Mode 已启用且订阅了 `app_mention`。可重新运行 `setup` 修改配置。 |
| `invalid_auth` 或 `not_allowed_token_type` | 确认两个令牌属于同一应用。机器人令牌来自安装页，应用级令牌需要 `connections:write` 权限。 |
| `not_in_channel` 或 `channel_not_found` | 确认已把应用邀请进指定的私密频道。 |
| 找不到结果编号 | 在原搜索消息的讨论串里，10 分钟内再次提及 `@xhs`。检查服务是否重启或同时运行了两个监听进程，必要时重新搜索。 |
| Docker 提示名称冲突 | 用 `docker ps -a --filter name=xhs-slack-local-v1` 检查。只有确认是本项目遗留且不再使用的实例后，才执行 `docker stop xhs-slack-local-v1`。 |
| 端口被占用 | 用 `lsof -nP -iTCP:18060 -sTCP:LISTEN` 排查。启动器不会接管已有服务。 |
| 登录失败或搜索受限 | 停止运行，到手机小红书 App 里查看账号提示。请勿循环重试。 |

### 开发与测试

[xhs.py](xhs.py) 负责本机配置、后端、扫码登录和 Slack 连接。[bridge.py](bridge.py) 中的 `Bridge` 负责权限检查、事件去重和讨论串编号，`XHS` 负责调用本地 HTTP 接口，`make_app` 注册 Slack 监听器。[sample.py](sample.py) 提供离线示例数据。

完成设置后，运行以下[测试](test_bridge.py)。测试使用模拟 Slack 消息和本机 HTTP 测试服务器。

```bash
.venv/bin/python -m unittest -v
```

[Slack Socket Mode](https://docs.slack.dev/tools/bolt-python/concepts/socket-mode/) · [提及应用事件](https://docs.slack.dev/reference/events/app_mention/) · [上游 REST API](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docs/API.md) · [Docker 部署说明](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docker/README.md)

[English](#english) · [简体中文](#简体中文)
