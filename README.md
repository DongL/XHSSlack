# XHS · Mac 上的个人 Slack 搜索机器人

从 Slack 里搜索小红书笔记，在原讨论串选一篇查看正文和评论。这个独立 Slack App 只处理指定成员在指定频道发出的 @ 提及。无需给 Mac 配公网地址，不用 LLM 或 OpenAI API Key。

**先评估账号风险。** xiaohongshu-mcp 是第三方浏览器自动化项目。项目用户[反馈过账号预警、功能限制及封禁](https://github.com/xpzouying/xiaohongshu-mcp/issues/877)，具体原因未必能确定。仅浏览也有风险。请遵守平台规则，遇到验证、警告或账号异常时立即停止。若不能接受风险，停在下面的试跑阶段。默认无定时任务。

## 1　先在本机体验

需要 Python 3.10+。在 Mac 的 Terminal 中进入解压出来的 XHSSlack 文件夹。如果文件在下载目录，可运行以下命令。

```bash
cd ~/Downloads/XHSSlack
python3 --version
python3 xhs.py demo
```

这一步使用虚构笔记，无需联网、Slack 凭据、Docker 或小红书账号。若系统 Python 较旧，可以用 Homebrew 安装 Python 后使用新版解释器。搬动文件夹后如果虚拟环境失效，移走该目录下的 .venv 并重新运行 setup。

## 2　新建一个独立 Slack App

1. 在自己的 Slack 工作区新建一个仅自己加入的私密频道，例如 `#my-xhs-test`。在频道详情中复制频道 ID（通常以 C 开头）。在自己的个人资料中点「更多」并复制成员 ID（通常以 U 开头）。
2. 在终端运行 `pbcopy < manifest.json`。打开 [Slack Apps](https://api.slack.com/apps)，依次选择 **Create New App → From a manifest** 和工作区，选择 JSON，粘贴清单，检查后创建。不要覆盖已有应用。
3. 在 **Basic Information → App-Level Tokens → Generate Token and Scopes** 生成一个名为 socket 的应用令牌，仅勾选 `connections:write`。复制生成的 `xapp-` 开头的值。若创建过程中已生成具备该权限的令牌，可以直接使用。
4. 在 **OAuth & Permissions → Install to Workspace** 安装并授权。复制 **Bot User OAuth Token**（以 `xoxb-` 开头）。某些工作区需管理员审批。
5. 在刚建好的频道中运行 `/invite @xhs`，从 Slack 的补全菜单中选中该机器人。也可以用频道详情的 Integrations → Add apps。
6. 回到本机终端运行设置。按提示依次填写成员 ID、频道 ID、xoxb 令牌、xapp 令牌。令牌输入时不回显，按回车提交。只在本机输入，勿发到聊天里。

```bash
python3 xhs.py setup
python3 xhs.py preview
```

setup 创建独立的 .venv，并从 PyPI 安装 requirements.txt 里的 Slack Bolt 和 Slack SDK。preview 连接真实 Slack，只回复明确标注的模拟数据，无需小红书账号或 Docker。发送 `@xhs 搜索 大宁周末`，然后**点击该消息的「回复到讨论串」**，发送 `@xhs 评论 1`。两条都有模拟回复，说明 Slack 侧已通。

**按 Ctrl+C 结束试跑，再启动真实查询。** 同一个 Slack App 请只运行一个实例，以免两个进程分到不同的事件。

### 已安装后台服务的 Mac

如果本机已有 `~/Library/LaunchAgents/local.xhsslack.bot.plist`，登录 macOS 后会自动启动配置的服务。启动参数中的 `preview` 表示模拟数据，`start` 表示 Docker 真实查询。无需保持终端打开，Mac 需要保持唤醒和联网。用以下命令检查运行状态和最近的连接记录。

```bash
launchctl print "gui/$(id -u)/local.xhsslack.bot"
tail -n 10 "$HOME/Library/Application Support/XHSSlack/service.log"
```

前台启动第二个 Slack 实例前，先运行 `launchctl bootout "gui/$(id -u)/local.xhsslack.bot"` 停止本次登录的后台服务。若要恢复，先退出前台程序，再运行 `launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.xhsslack.bot.plist"`。这两个命令不会改变模式。

## 3　启用小红书查询

### 方式 A　Docker Desktop

打开本机 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，确认 Docker 引擎就绪，再运行以下命令。

```bash
python3 xhs.py start
```

如果后台试跑仍在运行，可以用 `.venv/bin/python xhs.py login` 单独完成 Docker 扫码登录。这个命令不会连接 Slack，也不会切换模式。登录完成后容器自动退出，登录状态保存在专用数据卷里。遇到账号异常、风控提示或验证码时停止操作，先在手机小红书 App 里处理。

后台真实查询服务只检查一次登录状态。登录过期时会退出，需在终端重新登录。若 LaunchAgent 设置了 `XHS_START_DOCKER_DESKTOP=1`，启动时会检查 Docker 引擎，并在需要时启动 Docker Desktop。

首次下载上游的 `xpzouying/xiaohongshu-mcp:v2.8.0`，使用 linux/amd64。Apple Silicon 上依赖 Docker Desktop 的 amd64 模拟支持。首次下载需能连接 Docker Hub。若出现架构或浏览器启动问题，可改用方式 B。

### 方式 B　Apple Silicon 原生模式

仅适用于 M 系列 Mac。前往 [上游 v2.8.0 发布页](https://github.com/xpzouying/xiaohongshu-mcp/releases/tag/v2.8.0)，获取 macOS Apple Silicon 版本，按需解压。核实来源后，把主程序 `xiaohongshu-mcp-darwin-arm64` 放到与 xhs.py 同一文件夹。首次启动需要下载上游配套浏览器。若系统拒绝运行不受信任的程序，请改用 Docker 方式。

```bash
chmod u+x ./xiaohongshu-mcp-darwin-arm64
python3 xhs.py native
```

### 登录与日常使用

两种方式都会通过本机接口检查登录。首次登录时在 Mac 的「预览」中显示二维码，用手机小红书 App 扫码并确认，等几秒后回终端按回车。不要分享二维码。已登录时通常跳过这一步。登录状态保存在各自独立的位置，切换方式或登录过期后可能要重新扫码。

看到「已连接」后去指定频道试用。命令开头的 @xhs 要从 Slack 成员菜单中选中，发送普通纯文本即可。私信及其他频道均不响应。

| 在 Slack 中输入 | 结果 |
| --- | --- |
| `@xhs 帮助` | 查看语法，不访问小红书 |
| `@xhs 状态` | 检查当前小红书登录状态 |
| `@xhs 帮我搜一下大宁周末市集` 或 `@xhs 搜索 大宁周末市集` | 综合搜索，显示最多 5 篇的标题、作者及可用互动数 |
| `@xhs 看下crwv的最新动态` 或 `@xhs 最新 CRWV` | 搜索 CRWV，请求按最新排序，显示顺序以平台返回为准 |
| `@xhs 看看第二篇` 或 `@xhs 详情 2` | 在原讨论串选第 2 篇，读最多 800 字正文及最多 5 条评论节选 |
| `@xhs 看看第一篇的评论` 或 `@xhs 评论 1` | 在原讨论串只看第 1 篇的标题及最多 5 条评论节选 |

机器人在 Mac 上用本地规则识别常见中文问法，无需额外的 API 密钥。比如 `@xhs CRWV最近怎么样？` 会列出最新笔记，不会生成分析或总结。回复首行会显示搜索词和排序方式。如果理解有误，可用 `@xhs 搜索 关键词` 或 `@xhs 最新 关键词` 指定完整搜索词。

同一讨论串中新搜索会替换旧编号。编号 10 分钟后失效，重启后也会失效。仅处理接口首次返回的文字评论，每条最多 160 个字符，不展开全部楼中楼，不提取图片中的文字或视频声音。没有读到评论不代表原文没有评论。使用期间保持终端运行，Mac 唤醒、联网。无需保持个人 Chrome 或 ChatGPT 打开。用 Ctrl+C 停止，正常退出时关闭随程序启动的后端，保留登录状态。

## 数据与权限

- Slack 清单启用 Socket Mode，仅订阅 app_mention，机器人只申请 app_mentions:read 和 chat:write。应用不读取整个频道历史。机器人按用户和频道 ID 过滤，无法保证频道永远私密，其他频道成员仍可阅读已发出的回复。
- 关键词会发送给小红书，指令和查询结果会留在 Slack，遵循该工作区的留存规则。请避免查询或分享敏感内容。程序不把登录二维码、Cookie 或搜索结果中的笔记令牌字段发到 Slack。
- Slack 凭据以明文保存在 `~/Library/Application Support/XHSSlack/settings.json`，目录权限 700，文件权限 600。不要分享该目录。如果不再使用，先到 Slack 卸载该 App、撤销应用令牌，再移除本地配置。
- Docker 使用专用数据卷 `xhs-slack-data-v1` 存储登录信息。原生模式使用上述配置目录中的 cookies.json。需要退出登录时请在小红书内管理登录设备，并按需清除对应本地登录数据。Docker 管理员能够读取容器配置和数据卷。
- 服务仅绑定 127.0.0.1:18060，每次启动使用临时 Bearer 令牌。上游服务还提供写入接口，机器人只允许登录检查、取登录二维码、搜索、读取详情四个路径。不要把上游服务暴露在公网或共享网络。
- 该包不含第三方可执行文件、账号、令牌或二维码。机器人只读，不会自动发布、跟帖、点赞或定时抓取。

## 排错与开发

| 遇到的情况 | 先检查 |
| --- | --- |
| @xhs 没有回复 | 先用 preview。核实终端已连接、成员及频道 ID、Bot 已加入频道、从补全中选中 @xhs、Socket Mode 已开启且订阅 app_mention。重新配置可再跑 setup。 |
| invalid_auth 或 not_allowed_token_type | 两个令牌应属于同一个新建 App，xoxb 来自安装页，xapp 需有 connections:write。 |
| not_in_channel 或 channel_not_found | 确认已把该 App 邀请进指定的私密频道。 |
| 提示编号不存在 | 在原搜索消息下面回复，并且再次 @xhs。检查编号有效期及是否开了两个实例。 |
| Docker 报名称冲突 | 用 `docker ps -a --filter name=xhs-slack-local-v1` 检查。只在确认是本项目遗留实例且不再需要运行时执行 `docker stop xhs-slack-local-v1`。 |
| 端口占用 | 用 `lsof -nP -iTCP:18060 -sTCP:LISTEN` 查看。启动器不会接管已有服务。 |
| 登录失败、账号异常、搜索受限 | 停止运行，先到小红书 App 查看并处理平台提示。不要循环重试。 |

xhs.py 负责本机配置、后端、扫码和 Slack 连接。bridge.py 中的 Bridge 负责授权、去重和讨论串编号，XHS 封装本地 HTTP 请求，make_app 注册 Slack 监听器。sample.py 为离线样例。setup 后可运行以下测试，全程使用模拟消息和本机 HTTP 测试服务器。

```bash
.venv/bin/python -m unittest -v
```

开发参考包括 [Slack Socket Mode](https://docs.slack.dev/tools/bolt-python/concepts/socket-mode/)、[app_mention 事件](https://docs.slack.dev/reference/events/app_mention/)、[上游 REST API](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docs/API.md) 和 [Docker 部署说明](https://github.com/xpzouying/xiaohongshu-mcp/blob/v2.8.0/docker/README.md)。
