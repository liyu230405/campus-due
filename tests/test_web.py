import pytest
from icalendar import Calendar

from campus_due.cli import main
from campus_due.web import create_app

HOST = "http://127.0.0.1:8765"
ROW = {
    "title": "单元测试",
    "source": "雨课堂",
    "course": "软件工程",
    "due": "2099-02-03T19:00",
}


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "data.db")
    app.config.update(TESTING=True, SERVER_NAME="127.0.0.1:8765")
    client = app.test_client()
    client.environ_base["HTTP_ORIGIN"] = HOST
    return client


def test_lifecycle(client, tmp_path):
    assert client.get("/").status_code == 200
    preview = client.post(
        "/api/preview",
        json=dict(text="【雨课堂】《软件工程》试卷：单元测试\n截止 2099-02-03 19:00"),
    ).json["items"]
    assert client.get("/api/tasks").json["tasks"] == []
    assert client.post("/api/tasks", json={"items": preview}).json["created"] == 1
    (row,) = client.get("/api/tasks").json["tasks"]
    assert ROW.items() <= row.items()
    assert client.get("/calendar.ics").mimetype == "text/calendar"
    out = tmp_path / "new.ics"
    main(["--db", str(tmp_path / "data.db"), "--export", str(out)])
    assert len(Calendar.from_ical(out.read_bytes()).walk("VEVENT")) == 1
    with pytest.raises(SystemExit):
        main(["--db", str(tmp_path / "data.db"), "--export", str(out)])
    url = "/api/tasks/" + row["id"]
    assert client.put(url, json=dict(row, done=True)).status_code == 200
    assert client.get("/calendar.ics").status_code == 400
    assert client.delete(url, json=row).status_code == 409
    assert client.delete(url, json={"revision": 1}).status_code == 200
    assert not client.get("/api/tasks").json["tasks"]


def test_host_and_origin(client):
    assert client.get("/", base_url="http://unrelated.example").status_code == 403
    assert (
        client.post(
            "/api/tasks",
            json={"items": [ROW]},
            headers={"Origin": "https://other.example"},
        ).status_code
        == 403
    )
    assert client.post("/api/tasks", data="[]").status_code == 403
    assert client.post("/api/tasks", json=[]).status_code == 400
    assert client.post("/capture", data=ROW).status_code == 403
    assert not client.get("/api/tasks").json["tasks"]


def test_extension_cannot_write_or_inject(client):
    headers = {"Origin": "chrome-extension://" + "a" * 32}
    data = dict(source="学习通", text="</textarea><script>bad()</script>")
    page = client.post("/capture", data=data, headers=headers)
    assert page.status_code == 200
    assert b"<script>bad()" not in page.data
    assert b"&lt;script&gt;" in page.data
    assert (
        client.post("/api/tasks", headers=headers, json={"items": [ROW]}).status_code
        == 403
    )
    assert not client.get("/api/tasks").json["tasks"]


def test_chromium_popup_navigation_is_preview_only(client):
    headers = {
        "Origin": "null",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-User": "?1",
    }
    data = dict(source="云班课", text="活动：练习")
    assert client.post("/capture", data=data, headers=headers).status_code == 200
    assert (
        client.post("/api/tasks", json={"items": [ROW]}, headers=headers).status_code
        == 403
    )
    headers.pop("Sec-Fetch-User")
    assert client.post("/capture", data=data, headers=headers).status_code == 403
    assert not client.get("/api/tasks").json["tasks"]


def test_preview_does_not_write(tmp_path, capsys):
    text = tmp_path / "notice.txt"
    db = tmp_path / "untouched.sqlite3"
    text.write_text(
        "【云班课】《工程》活动：小测\n截止时间：待定", encoding="utf-8-sig"
    )
    main(["--db", str(db), "--preview", str(text)])
    assert "云班课 | 工程 | 小测 | 待定" in capsys.readouterr().out
    assert not db.exists()
    text.write_bytes(b"\xff")
    with pytest.raises(SystemExit):
        main(["--preview", str(text)])
