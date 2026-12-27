from datetime import datetime
from pathlib import Path

import pytest

from campus_due.parse import preview
from campus_due.tasks import ZONE

NOW = datetime(2026, 12, 31, 13, tzinfo=ZONE)


def test_mixed_notices():
    data = (Path(__file__).parents[1] / "examples/notices.txt").read_text(
        encoding="utf-8"
    )
    rows = preview(data, now=NOW)
    assert [(r["source"], r["course"], r["title"], r["due"]) for r in rows] == [
        ("学习通", "数据结构", "最短路径实验", "2027-01-08T22:00"),
        ("雨课堂", "大学物理", "光学单元练习", "2027-01-09T18:30"),
        ("云班课", "英语写作", "小组互评", "2027-01-10T20:00"),
        ("云班课", "英语写作", "修改初稿", ""),
    ]


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("截止时间：01-02 9:00", "2027-01-02T09:00"),
        ("截至明天 08：30", "2027-01-01T08:30"),
        ("2026/12/31 18:00 截止", "2026-12-31T18:00"),
        ("答题时间：2026年12月31日 18:00 至 2027年1月1日 9:00", "2027-01-01T09:00"),
        ("截止时间：2027-02-29 09:00", ""),
        ("截止：2027-02-03", ""),
        ("截止 明天 25:00", ""),
        ("发布时间 2026-12-30 23:00", ""),
        ("开始时间 2026-12-30 23:00 截止时间：待定", ""),
    ],
)
def test_dates(phrase, expected):
    (row,) = preview("实验报告\n" + phrase, "学习通", "计算机", now=NOW)
    assert row["due"] == expected
    assert row["title"] == "实验报告"
    if not expected:
        assert row["warning"]


def test_completed_and_platform_aliases():
    rows = preview(
        "【蓝墨云班课】活动：阅读\n已参与\n\n【超星学习通】作业：习题\n未提交",
        "其他",
        "英语",
    )
    assert [(r["source"], r["title"], r["completed"]) for r in rows] == [
        ("云班课", "阅读", True),
        ("学习通", "习题", False),
    ]


@pytest.mark.parametrize("text", ["", "a" * 30001, "a\n\n" * 101, None])
def test_invalid_preview(text):
    with pytest.raises(ValueError):
        preview(text)
