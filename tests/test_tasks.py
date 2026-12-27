from datetime import UTC, datetime, timedelta

import pytest
from icalendar import Calendar

from campus_due.calendar import export
from campus_due.tasks import Conflict, Planner

A = dict(source="学习通", course="数据库", title="实验一", due="2027-01-03T08:00")
NOW = datetime(2027, 1, 1, tzinfo=UTC)


@pytest.fixture
def planner(tmp_path):
    return Planner(tmp_path / "work.db")


def test_merge_retains_done_and_deadline(planner):
    assert planner.add([A])["created"] == 1
    (row,) = planner.all()
    planner.change(row["id"], 0, dict(row, done=True))
    assert planner.add([dict(A, due="")])["unchanged"] == 1
    assert planner.all()[0]["due"] == A["due"]
    assert planner.add([dict(A, due="2027-01-04T10:00")])["changed"] == 1
    (updated,) = Planner(planner.path).all()
    assert updated["done"] and updated["revision"] == 2
    assert updated["due"] == "2027-01-04T10:00"
    with pytest.raises(Conflict):
        planner.change(row["id"], 1, None)
    planner.change(row["id"], 2, None)
    assert planner.all() == []


@pytest.mark.parametrize(
    "bad",
    [
        {"source": "other"},
        {"course": " "},
        {"title": " "},
        {"due": "2027-02-29T12:00"},
        {"due": "2027-01-01"},
        {"due": 1},
        {"title": "a" * 121},
        {},
    ],
)
def test_invalid_batch_rolls_back(planner, bad):
    with pytest.raises(ValueError):
        planner.add([A, dict(A, **bad)])
    assert not planner.all()


def test_same_name_different_sources_and_edit_collision(planner):
    planner.add([A, dict(A, source="其他", due=None)])
    first, second = planner.all()
    assert second["due"] is None
    with pytest.raises(Conflict):
        planner.change(first["id"], 0, dict(second, done=False))
    assert len(planner.all()) == 2


def test_calendar_filters_and_round_trips(planner):
    planner.add(
        [
            A,
            dict(A, title="待定", due=None),
            dict(A, title="过去", due="2026-12-22T01:00"),
            dict(A, title="已交", due="2027-01-02T12:00"),
        ]
    )
    done = next(t for t in planner.all() if t["title"] == "已交")
    planner.change(done["id"], 0, dict(done, done=True))
    (event,) = Calendar.from_ical(export(planner.all(), NOW)).walk("VEVENT")
    assert event.decoded("dtstart") == NOW + timedelta(days=2)
    assert [a.decoded("trigger") for a in event.walk("VALARM")] == [
        timedelta(hours=-24),
        timedelta(hours=-2),
    ]
    assert "实验一" in str(event["summary"])
    with pytest.raises(ValueError, match="暂无"):
        export(planner.all(), NOW + timedelta(days=2))


@pytest.mark.parametrize(
    ("time", "minutes"), [("08:04", 2), ("09:00", 10), ("12:00", 120)]
)
def test_soon_alarm_is_in_future(planner, time, minutes):
    planner.add([dict(A, due="2027-01-01T" + time)])
    (alarm,) = Calendar.from_ical(export(planner.all(), NOW)).walk("VALARM")
    assert alarm.decoded("trigger") == timedelta(minutes=-minutes)
