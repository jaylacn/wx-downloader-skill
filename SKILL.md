---
name: wx-downloader
description: 收到微信视频号分享链接后，用 wx-downloader 下载视频，再调用本机 local-video-transcribe 提取逐字稿，默认同时交付原视频（MP4）和 Markdown（.md）逐字稿。也支持按要求单独下载、批量下载和管理元宝登录。
---

# wx-downloader CLI

## 安装运行工具

仓库包含 `local-video-transcribe` 的源码，并将 `wx-downloader` 声明为安装依赖。完整流程需要 Apple 芯片 Mac、可用的 Metal GPU、uv 和 Chrome。在技能目录中执行以下命令，一次安装两个命令。

```sh
uv tool install --with-executables-from wx-downloader .
wx-downloader --version
local-video-transcribe --help
```

也可以直接用仓库地址安装运行工具。

```sh
uv tool install --with-executables-from wx-downloader git+https://github.com/jaylacn/wx-downloader-skill.git
```

首次转写会下载 Whisper 模型，随后在本机处理音频。已有本地 MLX 模型时，可通过 `--model` 指定目录。若找不到命令，可用 `uv tool update-shell` 更新 PATH 后重新打开终端。需要 Chromium 时，运行 `uv tool run --from wx-downloader playwright install chromium`，登录时传入 `--browser chromium`。

## 默认流程

用户单独发来 `https://weixin.qq.com/sph/...` 分享链接时，直接完成下载和本地转写。每条链接默认交付两个文件：下载的原视频（MP4）和带时间戳的 Markdown（.md）逐字稿。除非用户明确要求只交付其中一项，否则不要跳过下载或转写，也不要在转写后删除已保存的视频。

1. 在工作区的 `work/` 下创建本次任务专用的临时目录。用 `wx-downloader download '<分享链接>' --output '<临时目录>/video' --cache-dir '<临时目录>/cache' --no-login --json` 下载。根据 JSON 结果确认成功，并用该条目的 `path` 获取视频路径。缺少登录凭据或登录失效时，按下节打开元宝登录，用户完成登录后继续下载。下载成功后，将本次任务临时目录中的 MP4 移到指定交付目录；未指定时使用当前工作区。遇到同名文件时在文件名中加上分享 ID，仍有冲突时另取文件名，不覆盖已有文件。后续转写使用移动后的路径。
2. 运行 `local-video-transcribe '<视频路径>' --output-base '<临时目录>/transcript'`。中文使用默认语言设置，明确是其他语言时传入对应的 `--language`。本地工具会同时产生 TXT 和 SRT，均留在临时目录。如果沙箱无法访问 Metal GPU，使用环境提供的授权方式重试同一个本地转写命令。
3. 从生成的 UTF-8 TXT 写出 Markdown。使用视频标题作为一级标题，保留原始分享链接和按时间排列的逐字稿，每条时间戳对应一个段落。避免把逐字稿改写成摘要。在原视频所在的交付目录保存 `<视频标题>-逐字稿.md`。遇到同名文件时在文件名中加上分享 ID，仍有冲突时另取文件名，不覆盖已有稿件。
4. 确认交付目录内的 MP4 非空，且 Markdown 存在、正文非空，再清理本次任务临时目录中的缓存、TXT 和 SRT。不要删除已保存的 MP4。回复同时提供 MP4 和 Markdown 两个文件链接；如果某项失败，提供已经成功保存的文件，并说明缺失项及原因。用户明确指定其他输出时按其要求执行。

## 登录与状态

`wx-downloader status` 只显示本地凭据和目录状态，不能证明服务端会接受该凭据。首次登录或服务端凭据过期时运行 `wx-downloader login`，让用户在打开的元宝浏览器中扫码或完成手机号验证；可用 `--browser chrome|chromium|msedge|auto` 和 `--timeout` 设置登录等待秒数。不要读取、输出或提交 `auth.json` 中的 Cookie 和请求头。`wx-downloader logout` 会删除本地凭据，只在用户要求退出登录时使用。

## 下载

仅接受 `https://weixin.qq.com/sph/...` 格式的普通视频号分享链接。给 URL 加引号，避免 shell 解释其中的特殊字符。单条下载：

```sh
wx-downloader download 'https://weixin.qq.com/sph/VIDEO_ID' --json
```

多个链接可直接作为多个参数传入，或使用 JSON 文件：

```sh
wx-downloader download --input links.json --output ./videos --json
```

`links.json` 可以是字符串数组，或 `{"links":[{"url":"https://weixin.qq.com/sph/VIDEO_ID"}]}`。示例中的 `VIDEO_ID` 须替换为真实分享 ID。还支持对象中的 `share_url`、`shareUrl`、`sourceUrl`、`link`，以及 `urls`、`videos`、`items`、`data` 包装列表。JSON 文件支持 UTF-8 和 UTF-8 BOM。不要把每行一个链接的文本文件传给 `--input`，该选项读取 JSON。也可从标准输入读取：`wx-downloader download - --no-login --json`。

默认没有本地凭据时，`download` 会打开浏览器等待用户登录。无人值守时加 `--no-login`，让缺失凭据立即报错，再请用户完成登录。`--output`、`--cache-dir`、`--quality h264|h265` 仅覆盖本次任务；默认成品目录为 `~/Downloads/wx-channels`。已有记录且文件大小一致时会跳过，不覆盖已有文件。单项失败后批量任务继续处理。

需要机器可读结果时加 `--json`：标准输出为含 `summary` 和逐项 `results` 的 JSON，进度与错误写入标准错误。检查每项的 `status`、`path` 或 `error`，以及退出码：全部成功或跳过为 0，有失败为 1，用户取消为 130。

## 配置

`wx-downloader config show` 查看当前配置；`wx-downloader config set <key> <value>` 修改持久配置。可设置 `download_dir`、`cache_dir`、`quality`、`timeout`、`retries` 和 `browser`。临时目录与质量优先用下载命令参数，避免无意修改后续任务的默认值。配置和凭据默认位于 `~/.config/wx-channels/`；`WX_CHANNELS_HOME` 可更改配置目录。成品目录中的 `.wx-*.json` 是下载去重记录，应保留。
