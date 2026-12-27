# 课期 · CampusDue

[![CI](https://github.com/liyu230405/campus-due/actions/workflows/ci.yml/badge.svg)](https://github.com/liyu230405/campus-due/actions/workflows/ci.yml) · [下载发布包](https://github.com/liyu230405/campus-due/releases) · [移动端布局](docs/mobile.png)

学习通有实验报告，雨课堂有测验，云班课还有小组互评。课期把这些作业排进同一张七日周历。点日期看当天待交项，点平台筛选来源，交完可以勾掉。没有截止日期的通知也能先记下来。

**数据保存在本机。** 可以粘贴通知、手动录入，或用配套的 Chrome 扩展读取当前网页中可见的作业。需要本人打开课程页面、检查内容并确认导入。没有后台登录、跨课程自动同步或代交功能。

![课期的七日看板，使用合成示例](docs/dashboard.png)

## 三分钟试跑

需要 Python 3.11 以上和 [uv](https://docs.astral.sh/uv/)。建议 Python 3.13、uv 0.13.15。首次安装需要联网。下面的命令在 macOS 或 Linux 终端中执行，Windows 用户可在 PowerShell 中运行相同的 uv 命令。

```bash
git clone https://github.com/liyu230405/campus-due.git
cd campus-due
uv sync --locked
uv run campus-due --preview examples/notices.txt
uv run campus-due
```

预览命令只读 UTF-8 文本，不写数据库。[示例通知](examples/notices.txt) 中有四份作业，输出应为：

```text
学习通 | 数据结构 | 最短路径实验 | 2027-01-08 22:00 | 请核对
雨课堂 | 大学物理 | 光学单元练习 | 2027-01-09 18:30 | 请核对
  根据最后一个时间推断，请核对
云班课 | 英语写作 | 小组互评 | 2027-01-10 20:00 | 请核对
云班课 | 英语写作 | 修改初稿 | 待定 | 请核对
  未识别截止时间，留空将存为待定
```

最后一条命令会打开 [本机看板](http://127.0.0.1:8765/)。在运行期间保留终端窗口，按 Ctrl+C 停止服务。端口冲突可用 `--port 8766`，扩展固定使用 8765。服务器只监听 IPv4 回环地址。移动端截图用于展示窄屏布局，手机无法通过电脑的回环地址连接。

1. 选择 **导入通知 → 使用示例 → 识别并预览**。示例使用“明天”和“后天”，可随时体验周历。每份通知之间保留一个空行。
2. 核对三行课程、标题与截止时间，确认导入。预期看到三份待交，其中一份时间待定。再次导入同一批，数量不变。
3. 选择 **下载提醒日历**，得到含两个未来事件的 `campus-due.ics`。勾选最短路径实验后，它移到“已交”，重新下载只剩一个未来事件。误勾可以在“已交”页取消。
4. 试用结束后，可在“编辑”里删除示例。也可先用 `uv run campus-due --db demo.sqlite3` 将示例和日常使用隔离。

## 从课程平台带入通知

1. 保持本机看板运行。在 Chrome 打开 `chrome://extensions`，启用开发者模式，选择“加载已解压的扩展程序”，指定仓库的 [extension](extension/) 文件夹，或解压发布包中的扩展 ZIP 后选择包含 manifest.json 的目录。
2. 在自己登录的课程平台打开作业列表，点击“课期 · 作业采集”。如果只需要一份通知，先用鼠标选中相关文字。选区优先于自动匹配。
3. 在弹窗里填写课程名，删除无关内容，必要时分隔作业，点“送到本机预览”。核对后再保存。插件只使用 activeTab 与 scripting，不读取 Cookie 或登录密码，表单只传平台、课程和待核对文字。请不要选中验证码、个人资料或敏感信息。

| 来源 | 可尝试的网页 | 识别线索 |
| --- | --- | --- |
| 学习通 | chaoxing.com 及子域 | 作业名称、提交截止、未交 |
| 雨课堂 | yuketang.cn 及子域 | 试卷名称、练习、答题时间段 |
| 云班课 | mosoteach.cn 及子域 | 班课、活动名称、小组任务、结束时间 |
| 其他 | 手动添加或粘贴 | 课程名、任务标题和时间 |

网页适配属于启发式识别。测试使用三类合成页面，尚未在真实学生账号上逐个平台验收。站点换版、跨域 iframe、分页、仅在 App 内显示的任务或尚未加载的内容可能漏掉。此时可把手机通知或网页文字粘贴到看板，或手动添加。扩展不会修改平台的任何提交状态。

## 提醒与改期

- **页面通知**需要点击开启并允许浏览器通知。看板打开时每分钟刷新本机数据，进入 24 小时和 2 小时窗口分别提醒一次。浏览器休眠、节电或系统免打扰可能延迟或阻止提示。短时间内新录入的作业会命中当前窗口。已逾期作业留在清单，待定、已交与已逾期作业都不再提醒。
- **日历提醒**适合关掉网页后使用。下载并导入一个单独的日历。每个未来截止点是一条透明事件，优先安排提前 24 小时和 2 小时的有效提醒。如果两次都已错过，取剩余时间的一半与 10 分钟中的较小值。不同日历软件对 VALARM 支持不同，导入后请核对提醒设置。文件是快照，作业改期、已交或删除后应移除旧快照，再导入新文件。也可运行 `uv run campus-due --export upcoming.ics`，不会覆盖同名文件。
- **北京时间**用于录入和显示，导出的事件使用 UTC。省略年份时会推断最近的日期，只有日期没有时刻则保持待定。相对日期以导入当天为基准，粘贴旧通知时务必核对。
- **重复导入**按平台、课程、标题合并，保留已交状态。非空的新时间会更新截止日期，留空不会抹掉已知时间。如需清空，可用“编辑”。两次同名任务请在标题中标注周次或序号。批次内部有重复项时整批回滚。
- **本机数据**默认位于 `~/.campus-due/tasks.sqlite3`，可用 `--db` 改位置。数据库没有额外加密，仅在自己的电脑上运行。停止服务后复制该文件即可备份。浏览器本地存储只记录通知开关和已提醒标记。看板不会定时访问课程平台。

## 开发、测试与交付

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest -q --cov=campus_due --cov-branch --cov-report=term-missing
uv build
```

常规测试覆盖解析、无效日期、事务回滚、并发编辑冲突、完成状态、日历回读及本地接口。额外的浏览器测试会在临时用户配置中运行真实扩展，并拦截模拟平台页面请求。先停止占用 8765 的看板，再执行：

```bash
uv run --locked --group browser playwright install --no-shell chromium
uv run --locked --group browser pytest -q browser_tests/check.py
```

浏览器测试依赖 Playwright 固定版本配套的 Chromium。Linux 可能还需要安装浏览器系统依赖，具体命令见 [CI](.github/workflows/ci.yml)。通知测试用替身接收调用，不向操作系统发送真实通知。

### 用 Wheel 独立运行

在项目根目录执行 `uv build` 之后，或者将发布的 Wheel 放到 dist 目录，运行以下命令。无需激活项目的开发环境。

```bash
uv tool run --from ./dist/campus_due-0.1.0-py3-none-any.whl campus-due --help
uv tool run --from ./dist/campus_due-0.1.0-py3-none-any.whl campus-due
```

核心代码位于 [src/campus_due](src/campus_due/)。parse 只提出候选字段，tasks 校验并事务写入 SQLite，calendar 生成 iCalendar 文件，web 提供 Flask 接口，cli 用 Waitress 启动服务。网页使用原生 JavaScript，无需前端构建工具。Python 包自带网页和图形，浏览器扩展单独安装。

## 许可证

[MIT](LICENSE)。课程平台名称仅用于标识来源，本项目没有获得平台官方认证。
