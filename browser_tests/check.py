"""Real unpacked extension and local UI. All platform pages are synthetic fixtures."""

import json
from pathlib import Path
from threading import Thread
from time import monotonic

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from campus_due.web import create_app

ROOT = Path(__file__).resolve().parents[1]
LOCAL = "http://127.0.0.1:8765"


@pytest.fixture
def context(tmp_path):
    app = create_app(tmp_path / "test.sqlite3")
    server = make_server("127.0.0.1", 8765, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            extension = ROOT / "extension"
            # A fresh throwaway profile and Playwright's local debugging pipe only.
            ctx = p.chromium.launch_persistent_context(
                tmp_path / "profile",
                channel="chromium",
                headless=True,
                args=[
                    "--enable-unsafe-extension-debugging",
                    f"--disable-extensions-except={extension}",
                    f"--load-extension={extension}",
                ],
            )
            ctx.set_default_timeout(8000)
            try:
                yield ctx
            finally:
                ctx.close()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def submit_popup(ctx, page):
    """Use the browser's tab action so activeTab is granted by Chromium."""
    cdp = ctx.browser.new_browser_cdp_session()
    eid = next(
        e["id"]
        for e in cdp.send("Extensions.getExtensions")["extensions"]
        if e["name"] == "课期 · 作业采集"
    )
    tabs = cdp.send("Target.getTargets", {"filter": [{"type": "tab"}]})["targetInfos"]
    tid = next(t["targetId"] for t in tabs if t["url"] == page.url)
    cdp.send("Extensions.triggerAction", {"id": eid, "targetId": tid})
    deadline = monotonic() + 5
    while monotonic() < deadline:
        targets = cdp.send("Target.getTargets")["targetInfos"]
        popup = next(
            (t for t in targets if t["url"] == f"chrome-extension://{eid}/popup.html"),
            None,
        )
        if popup:
            break
        page.wait_for_timeout(50)
    else:
        pytest.fail("Extension popup did not open")
    session = cdp.send("Target.attachToTarget", {"targetId": popup["targetId"]})[
        "sessionId"
    ]
    # Extension action popups are separate CDP targets, not Playwright tabs.
    script = """(() => {
      const tick = setInterval(() => {
        const button = document.querySelector("button:enabled");
        if (!button) return;
        clearInterval(tick);
        document.forms[0].elements.course.value = "合成课程";
        button.click();
      }, 50);
    })()"""
    msg = dict(
        id=1,
        method="Runtime.evaluate",
        params={"expression": script, "userGesture": True},
    )
    with ctx.expect_page() as opened:
        cdp.send(
            "Target.sendMessageToTarget",
            {"sessionId": session, "message": json.dumps(msg)},
        )
    return opened.value


@pytest.mark.parametrize(
    ("host", "source", "card", "label", "pick"),
    [
        ("mooc1.chaoxing.com", "学习通", "work-item", "作业", False),
        ("www.yuketang.cn", "雨课堂", "exam-item", "试卷名称", False),
        ("www.mosoteach.cn", "云班课", "activity-item", "活动名称", False),
        ("www.mosoteach.cn", "云班课", "activity-item", "活动名称", True),
    ],
)
def test_popup_to_calendar(context, host, source, card, label, pick):
    page = context.pages[0]
    html = f"""
    <div class="{card}" id="example">{label}：第一次实验<br>截止时间：2098-02-03 10:00</div>
    <div class="{card}">{label}：第二次实验<br>截止时间：2098-02-04 20:00<br>已提交</div>
    <div hidden class="{card}">不可见<br>截止时间：2098-02-03 10:00</div>"""
    page.route(
        "**/*",
        lambda route: route.fulfill(content_type="text/html;charset=UTF-8", body=html),
    )
    page.goto(f"https://{host}/synthetic-test")
    if pick:
        page.evaluate(
            "window.getSelection().selectAllChildren(document.querySelector('#example'))"
        )
    dashboard = submit_popup(context, page)
    expect(dashboard.locator("#defaultSource")).to_have_value(source)
    dashboard.click("#parser .primary")
    expect(dashboard.locator(".card")).to_have_count(1 if pick else 2)
    expect(dashboard.locator(".card [name=title]").first).to_have_value("第一次实验")
    assert not context.request.get(LOCAL + "/api/tasks").json()["tasks"]
    dashboard.click("#review .primary")
    expect(dashboard.locator(".task")).to_have_count(1)
    expect(dashboard.locator(".task")).to_contain_text("合成课程")
    with dashboard.expect_download() as download:
        dashboard.click("#calendar")
    assert download.value.path().read_bytes().count(b"BEGIN:VALARM") == 2
    dashboard.locator(".task input").click()
    dashboard.click("[data-mode=done]")
    expect(dashboard.locator(".task")).to_have_count(1)
    assert context.request.get(LOCAL + "/calendar.ics").status == 400


def test_notification_windows_and_late_tasks(context):
    """Stub OS delivery, exercise time transitions and duplicate suppression."""
    page = context.pages[0]
    page.add_init_script("""
        window.delivered = [];
        window.Notification = class {
          static permission = 'granted';
          static async requestPermission() {return 'granted'}
          constructor(title, options) {window.delivered.push(options.body)}
        }
    """)
    clock = ["2027-01-01T08:00:00+08:00"]

    def respond(route):
        tasks = [
            {
                "id": str(i),
                "source": "云班课",
                "title": title,
                "course": "物理",
                "due": due,
                "done": done,
            }
            for i, (title, due, done) in enumerate(
                [
                    ("光学", "2027-01-02T07:30", 0),
                    ("声学", "2027-01-01T07:55", 0),
                    ("力学", "2027-01-01T09:00", 1),
                    ("电学", None, 0),
                ]
            )
        ]
        route.fulfill(json={"tasks": tasks, "now": clock[0]})

    page.route("**/api/tasks", respond)
    page.goto(LOCAL)
    expect(page.locator("#rows")).to_contain_text("已过期")
    assert page.evaluate("delivered") == []
    page.click("#notify")
    page.wait_for_function("delivered.length===1")
    assert "光学" in page.evaluate("delivered[0]")
    page.evaluate("refresh()")
    assert len(page.evaluate("delivered")) == 1
    clock[0] = "2027-01-02T06:00:00+08:00"
    page.evaluate("refresh()")
    assert len(page.evaluate("delivered")) == 2
    page.reload()
    expect(page.locator("#notify")).to_have_text("关闭页面通知")
    assert not page.evaluate("delivered")
    page.click("#notify")
    expect(page.locator("#notify")).to_have_text("开启页面通知")
