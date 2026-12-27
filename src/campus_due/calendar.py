"""Convert upcoming deadlines to interoperable iCalendar events."""

from datetime import UTC, datetime, timedelta

from icalendar import Alarm, Calendar, Event

from .tasks import ZONE


def export(tasks: list[dict], now: datetime) -> bytes:
    calendar = Calendar()
    calendar.add("prodid", "-//CampusDue//Deadlines//ZH")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", "课期 · 作业截止")
    for task in tasks:
        if task["done"] or not task["due"]:
            continue
        due = datetime.fromisoformat(task["due"]).replace(tzinfo=ZONE).astimezone(UTC)
        if due <= now:
            continue
        event = Event()
        event.add("uid", task["id"] + "@campus-due.local")
        event.add("sequence", task["revision"])
        event.add("dtstamp", now.astimezone(UTC))
        event.add("dtstart", due)
        event.add("transp", "TRANSPARENT")
        label = f"{task['course']} · {task['title']}"
        review = task.get("review")
        prefix = "核对作业（非截止时间）" if review else "作业截止"
        event.add("summary", f"{prefix}｜{label}")
        event.add("description", f"请在{task['source']}核对提交状态")
        for hours in (24, 2):
            lead = timedelta(hours=hours)
            if due - lead > now:
                alarm = Alarm()
                alarm.add("action", "DISPLAY")
                alarm.add(
                    "description",
                    f"请核对 {label} 的截止与提交状态"
                    if review
                    else f"{label} 还有 {hours} 小时截止",
                )
                alarm.add("trigger", -lead)
                event.add_component(alarm)
        if not event.subcomponents:
            alarm = Alarm()
            alarm.add("action", "DISPLAY")
            alarm.add(
                "description", f"请核对 {label}" if review else f"{label} 即将截止"
            )
            # For last-minute imports, avoid scheduling an alarm in the past.
            alarm.add("trigger", -min(timedelta(minutes=10), (due - now) // 2))
            event.add_component(alarm)
        calendar.add_component(event)
    if not calendar.subcomponents:
        raise ValueError("暂无未来到期的待交作业")
    return calendar.to_ical()
