"""Suggest editable fields from visible course notices. Parsing never saves data."""

import re
from datetime import datetime, timedelta

from .tasks import SOURCES, ZONE

PLATFORM = re.compile(r"学习通|超星|雨课堂|云班课|蓝墨")
COURSE = re.compile(
    r"(?:课程(?:名称|名)?|班课(?:名称|名)?|班级)\s*[:：]\s*([^\n|｜，,；;]+)"
)
BOOK = re.compile(r"《([^》\n]+)》")
LABELS = {
    "学习通": r"作业标题|作业名称|作业|任务名称",
    "雨课堂": r"试卷名称|试卷|考试名称|考试|练习名称|练习|作业名称|作业",
    "云班课": r"活动名称|活动标题|活动|作业\/小组任务|小组任务|作业",
    "其他": r"作业名称|作业|活动名称|活动|练习|任务",
}
DEADLINE = re.compile(
    r"(?<!已)(?:最晚提交|提交截止|截至|截止|结束|关闭)(?:时间|日期|于)?\s*[:：]?\s*"
)
DATE = re.compile(
    r"(?<!\d)(?:(?P<year>20[0-9]{2})[-年/.])?(?P<month>\d{1,2})[-月/.](?P<day>\d{1,2})日?"
    r"(?!\d)(?:[ \tT]*(?:[（(]周.[）)])?[ \t]*(?P<hour>\d{1,2})[:：](?P<minute>\d{2})(?::\d{2})?)?"
)
RELATIVE = re.compile(r"(今天|明天|后天)\s*(\d{1,2})[:：](\d{2})")
STATUS = re.compile(r"已提交|已完成|已批阅|已交卷|已交(?!互)|已参与")
SKIP = re.compile(
    r"^(?:未交|未提交|待提交|待完成|进行中|已结束|去完成|未完成|已完成|已交|已提交|去作答)$"
)
START = re.compile(r"发布|开始|创建|开放|布置")


def _due(text: str, now: datetime) -> tuple[str, str]:
    # A notice can list its publication date after the deadline.
    text = re.sub(
        r"(?:发布|创建|布置)(?:时间|日期|于)?[ ：:]*" + DATE.pattern, "", text
    )
    markers = list(DEADLINE.finditer(text))
    part = text[markers[-1].end() :] if markers else text
    if markers and not (DATE.search(part) or RELATIVE.search(part)):
        # A date may be followed by “截止” instead of following it.
        if not part.strip(" ，。！!\n") and not START.search(text.splitlines()[-1]):
            part = text[: markers[-1].start()]
        else:
            return "", "未识别截止时间，留空将存为待定"
    relative = RELATIVE.search(part)
    if relative:
        day = now + timedelta(days=("今天", "明天", "后天").index(relative[1]))
        try:
            due = day.replace(hour=int(relative[2]), minute=int(relative[3]))
        except ValueError:
            return "", "时间无效，请修正"
        return due.strftime("%Y-%m-%dT%H:%M"), "相对日期按导入日换算，请核对"
    matches = list(DATE.finditer(part))
    if not matches or (
        not markers and len(matches) == 1 and START.search(part[: matches[0].start()])
    ):
        return "", "未识别截止时间，留空将存为待定"
    match = matches[-1]
    if match["hour"] is None:
        return "", "缺少具体时刻，请补充"
    warning = "" if markers else "根据最后一个时间推断，请核对"
    if not match["year"]:
        warning = "年份按最近日期推断，请核对"
    hour, minute = int(match["hour"]), int(match["minute"])
    end = re.match(
        r"\s*(?:至|到|~|～|-|—)\s*(\d{1,2})[:：](\d{2})", part[match.end() :]
    )
    if end:
        if (int(end[1]), int(end[2])) <= (hour, minute):
            return "", "时间可能跨天，请手动核对结束日期"
        hour, minute = int(end[1]), int(end[2])
    years = (
        [int(match["year"])]
        if match["year"]
        else [now.year - 1, now.year, now.year + 1]
    )
    dates = []
    for year in years:
        try:
            dates.append(
                datetime(
                    year,
                    int(match["month"]),
                    int(match["day"]),
                    hour,
                    minute,
                    tzinfo=ZONE,
                )
            )
        except ValueError:
            continue
    if not dates:
        return "", "日期或时间无效，请修正"
    nearest = min(dates, key=lambda d: abs(d - now))
    return nearest.strftime("%Y-%m-%dT%H:%M"), warning


def _guess(block: str, source: str, course: str, now: datetime) -> dict:
    platform = PLATFORM.search(block)
    if platform:
        source = {"超星": "学习通", "蓝墨": "云班课"}.get(platform[0], platform[0])
    clean = re.sub(
        r"^[【\[]?(?:超星学习通|蓝墨云班课|学习通|超星|雨课堂|云班课|蓝墨)[】\]]?\s*",
        "",
        block,
    )
    label = re.compile(rf"(?:{LABELS[source]}|标题|(?<!课程)(?<!班课)名称)\s*[:：]\s*")
    found = COURSE.search(clean) or BOOK.search(clean)
    if found:
        course = label.split(found[1])[0].strip()
    body = (
        COURSE.sub("", clean, count=1)
        if COURSE.search(clean)
        else BOOK.sub("", clean, count=1)
    )
    explicit = label.search(clean)
    if explicit:
        body = clean[explicit.end() :]
    title = ""
    for line in body.splitlines():
        line = line.strip(" 【】｜|,，;；")
        if not line or SKIP.fullmatch(line) or START.match(line):
            continue
        line = re.split(
            r"(?:开始|发布|答题|作业|活动)时间|状态[:：]|未提交|已提交|未交$|已完成$",
            line,
        )[0]
        line = DEADLINE.split(line)[0]
        # Keep exercise ranges such as "题 1-3" in the assignment title.
        date = next(
            (m for m in DATE.finditer(line) if m["hour"] or m["year"] or "月" in m[0]),
            None,
        )
        if date:
            line = line[: date.start()]
        line = RELATIVE.split(line)[0]
        title = line.strip(" ，,；;｜|-：:")
        if title:
            break
    # Activity cards show their creation timestamp, not necessarily a deadline.
    review = source == "云班课" and "进行中" in clean and not DEADLINE.search(clean)
    if review:
        due = ""
        warning = "未核实提交状态，页面未提供明确截止时间"
        countdown = re.search(
            r"剩余\s*(?:(\d{1,3})\s*天\s*)?(?:(\d{1,2})\s*小时\s*)?(?:(\d{1,2})\s*分钟)?",
            clean,
        )
        if countdown and any(countdown.groups()):
            days, hours, minutes = [int(part or 0) for part in countdown.groups()]
            duration = timedelta(days=days, hours=hours, minutes=minutes)
            # Round down to the hour so the suggested check is early.
            if duration >= timedelta(hours=2):
                check = (now + duration).replace(
                    minute=0, second=0, microsecond=0
                ) - timedelta(hours=1)
            else:
                check = now + duration / 2
            due = check.strftime("%Y-%m-%dT%H:%M")
            warning = "根据剩余时间提前安排核对，非官方截止时间"
    else:
        due, warning = _due(clean, now)
    return dict(
        source=source,
        course=course,
        title=title,
        due=due,
        warning=warning,
        completed=bool(STATUS.search(clean)),
        review=review,
        raw=block,
    )


def preview(
    text: str, source: str = "其他", course: str = "", *, now: datetime | None = None
) -> list[dict]:
    """Blank lines separate cards. An explicit platform in a card overrides the default."""
    if source not in SOURCES or not isinstance(course, str):
        raise ValueError("请检查默认平台和课程")
    if not isinstance(text, str) or not text.strip() or len(text) > 30000:
        raise ValueError("请粘贴 1 至 30000 个字符的作业通知")
    now = now.astimezone(ZONE) if now else datetime.now(ZONE)
    blocks = re.split(
        r"\n[ \t]*\n+|\n(?=【(?:学习通|雨课堂|云班课)】)",
        text.strip().replace("\r", ""),
    )
    blocks = [b.strip() for b in blocks if b.strip()]
    if not 1 <= len(blocks) <= 100:
        raise ValueError("请一次预览 1 至 100 条作业")
    return [_guess(block, source, course.strip(), now) for block in blocks]
