"""Start the local UI or export the upcoming calendar from a saved database."""

import argparse
import webbrowser
from datetime import datetime
from pathlib import Path

from waitress import create_server

from .calendar import export
from .parse import preview
from .tasks import ZONE, Planner
from .web import create_app


def main(argv=None):
    parser = argparse.ArgumentParser(description="课期 · 本地作业清单与日历提醒")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path.home() / ".campus-due" / "tasks.sqlite3",
        help="数据库文件位置",
    )
    parser.add_argument(
        "--port", type=int, default=8765, help="本机端口，浏览器扩展使用 8765"
    )
    parser.add_argument("--no-browser", action="store_true", help="启动时不打开浏览器")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--preview", type=Path, metavar="FILE.txt", help="预览 UTF-8 通知，不写入数据库"
    )
    action.add_argument(
        "--export", type=Path, metavar="FILE.ics", help="导出新日历文件并退出"
    )
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("端口应在 1 到 65535 之间")
    if args.preview:
        try:
            with args.preview.open(encoding="utf-8-sig") as stream:
                rows = preview(stream.read(30001))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        for item in rows:
            due = item["due"].replace("T", " ") or "待定"
            course = item["course"] or "课程待补"
            title = item["title"] or "标题待补"
            status = "疑似已交" if item["completed"] else "请核对"
            print(f"{item['source']} | {course} | {title} | {due} | {status}")
            if item["warning"]:
                print(f"  {item['warning']}")
        return
    if args.export:
        if not args.db.is_file():
            parser.error("尚无作业数据库，请先运行看板添加作业")
        try:
            data = export(Planner(args.db).all(), datetime.now(ZONE))
            with args.export.open("xb") as file:
                file.write(data)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print(f"已导出 {args.export}")
        return
    url = f"http://127.0.0.1:{args.port}/"
    try:
        server = create_server(
            create_app(args.db, args.port),
            host="127.0.0.1",
            port=args.port,
            max_request_body_size=400_000,
        )
    except OSError as exc:
        parser.error(f"启动失败，检查端口是否已占用。{exc}")
    print(f"课期 · {url}  按 Ctrl+C 停止服务", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    server.run()


if __name__ == "__main__":
    main()
