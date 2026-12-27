"""Store confirmed assignments. Dates in the database are Beijing wall times."""

import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Shanghai")
SOURCES = ("学习通", "雨课堂", "云班课", "其他")


class Conflict(ValueError):
    """A saved row is newer than the form or a title is already in use."""


def field(value: object, label: str, limit: int = 120) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"请填写{label}")
    value = " ".join(value.split())
    if len(value) > limit:
        raise ValueError(f"{label}最多 {limit} 个字符")
    return value


def validate(data: dict) -> tuple:
    if not isinstance(data, dict) or data.get("source") not in SOURCES:
        raise ValueError("请选择来源平台")
    due = data.get("due")
    if due is not None and due != "":
        if not isinstance(due, str) or not re.fullmatch(
            r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", due
        ):
            raise ValueError("截止时间应为 2000 至 2099 年之间的北京时间，精确到分钟")
        try:
            datetime.fromisoformat(due)
        except ValueError as exc:
            raise ValueError("请检查截止日期和时间") from exc
    return (
        data["source"],
        field(data.get("course"), "课程名", 60),
        field(data.get("title"), "作业名"),
        due or None,
    )


class Planner:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, source TEXT, course TEXT, title TEXT,
                    due TEXT, done INTEGER DEFAULT 0, revision INTEGER DEFAULT 0,
                    UNIQUE(source, course, title)
                )""")

            columns = {r["name"] for r in db.execute("PRAGMA table_info(tasks)")}
            if "review" not in columns:
                db.execute(
                    "ALTER TABLE tasks ADD COLUMN review INTEGER NOT NULL DEFAULT 0"
                )

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def all(self) -> list[dict]:
        with closing(self.connect()) as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM tasks ORDER BY done, due IS NULL, due, course, title"
                )
            ]

    def add(self, items: list[dict]) -> dict:
        """Merge a batch atomically, preserving completion and known deadlines."""
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValueError("请一次导入 1 至 100 条作业")
        counts = {"created": 0, "changed": 0, "unchanged": 0}
        seen = set()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for item in items:
                source, course, title, due = validate(item)
                review = bool(item.get("review"))
                key = source, course, title
                if key in seen:
                    raise Conflict(f"列表中「{title}」重复，请核对或区分标题")
                seen.add(key)
                old = db.execute(
                    "SELECT * FROM tasks WHERE source=? AND course=? AND title=?", key
                ).fetchone()
                if old is None:
                    db.execute(
                        "INSERT INTO tasks(id,source,course,title,due,review) VALUES(?,?,?,?,?,?)",
                        (uuid4().hex, *key, due, review),
                    )
                    counts["created"] += 1
                elif (
                    due
                    and (not review or not old["due"] or old["review"])
                    and (due != old["due"] or review != bool(old["review"]))
                ):
                    db.execute(
                        "UPDATE tasks SET due=?, review=?, revision=revision+1 WHERE id=?",
                        (due, review, old["id"]),
                    )
                    counts["changed"] += 1
                else:
                    counts["unchanged"] += 1
        return counts

    def change(self, uid: str, revision: int, item: dict | None) -> None:
        """Edit an exact revision. A missing item means confirmed deletion."""
        if type(revision) is not int or not 0 <= revision < 2**63:
            raise ValueError("请刷新页面再操作")
        with closing(self.connect()) as db, db:
            if item is None:
                result = db.execute(
                    "DELETE FROM tasks WHERE id=? AND revision=?", (uid, revision)
                )
            else:
                values = validate(item)
                if type(item.get("done")) is not bool:
                    raise ValueError("请选择提交状态")
                try:
                    result = db.execute(
                        """UPDATE tasks SET source=?,course=?,title=?,due=?,done=?,review=?,
                           revision=revision+1 WHERE id=? AND revision=?""",
                        (
                            *values,
                            item["done"],
                            bool(item.get("review")),
                            uid,
                            revision,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise Conflict("该课程已有同名作业，请区分标题") from exc
            if result.rowcount != 1:
                raise Conflict("这份作业已被修改或移除，请刷新页面")
