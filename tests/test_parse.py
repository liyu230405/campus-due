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


@pytest.mark.parametrize(
    ("text", "course", "title", "due"),
    [
        (
            "课程名称：高数\n作业名称：作业三\n截止时间：2027-01-01 13:00\n发布时间：2026-12-01 09:00",
            "高数",
            "作业三",
            "2027-01-01T13:00",
        ),
        (
            "【云班课】班课名称：英语\n活动名称：分组\n结束时间：2027-01-04 20:00",
            "英语",
            "分组",
            "2027-01-04T20:00",
        ),
        (
            "【雨课堂】《数学》试卷名称：半期测验\n截止时间：待定\n发布时间：2026-12-24 19:00",
            "数学",
            "半期测验",
            "",
        ),
        (
            "课程：数据库 作业：P5 题 1-3 截止 12月30日 22:00",
            "数据库",
            "P5 题 1-3",
            "2026-12-30T22:00",
        ),
        (
            "《信息安全》作业3\n作业时间：2027-01-02 09:00-11:00",
            "信息安全",
            "作业3",
            "2027-01-02T11:00",
        ),
        (
            "《电路》作业：题目二\n截止时间：2027-01-01 13:00\n已结束",
            "电路",
            "题目二",
            "2027-01-01T13:00",
        ),
        (
            "【学习通】《算法》作业：作业一\n发布于2026-12-31 09:00\n2027-01-03 21:30截止",
            "算法",
            "作业一",
            "2027-01-03T21:30",
        ),
        (
            "《分析》作业：第二次\n起止时间 2027-01-01 10:00 至 2027-01-03 16:00",
            "分析",
            "第二次",
            "2027-01-03T16:00",
        ),
    ],
)
def test_notice_variants(text, course, title, due):
    (row,) = preview(text, now=NOW)
    assert (row["course"], row["title"], row["due"]) == (course, title, due)
