from datetime import datetime

from icalendar import Calendar

from campus_due.calendar import export
from campus_due.parse import preview
from campus_due.tasks import ZONE, Planner

NOW = datetime(2026, 5, 8, 15, 25, tzinfo=ZONE)
CARD = "进行中\n第一周作业\n2026-05-01 10:00:00\n未指定\n5 经验值\n3 人参与"


def test_countdown_is_not_a_deadline(tmp_path):
    plan = Planner(tmp_path / "test.db")
    (item,) = preview(CARD + "\n剩余 2 天 4 小时", "云班课", "测试班", now=NOW)
    assert item["title"] == "第一周作业" and item["review"]
    assert item["due"] == "2026-05-10T18:00"
    plan.add([item])
    (event,) = Calendar.from_ical(export(plan.all(), NOW)).walk("VEVENT")
    assert "非截止时间" in str(event["summary"])
    plan.add([dict(item, review=False, due="2026-05-10T20:30")])
    plan.add([item])
    (row,) = plan.all()
    assert not row["review"] and row["due"] == "2026-05-10T20:30"


def test_no_deadline_is_not_publication_time():
    (item,) = preview(CARD, "云班课", "示例", now=NOW)
    assert not item["due"] and item["review"]
    (item,) = preview(CARD + "\n截止时间：2026-05-12 14:00", "云班课", "示例", now=NOW)
    assert item["due"] == "2026-05-12T14:00" and not item["review"]
