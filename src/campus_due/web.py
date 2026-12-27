"""Loopback HTTP interface. Only the local page can commit changes."""

import re
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request

from .calendar import export
from .parse import preview
from .tasks import SOURCES, ZONE, Conflict, Planner


def create_app(database: Path, port: int = 8765) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 400_000
    plan = Planner(database)
    host = f"127.0.0.1:{port}"

    @app.before_request
    def local_only():
        if request.host != host:
            abort(403)
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("Origin", "")
            if request.endpoint == "capture":
                # Extension forms only seed the review dialog, never the database.
                # Chromium uses an opaque origin on popup form navigation.
                # Never treat this as authentication: only prefill escaped text.
                navigation = (
                    origin == "null"
                    and request.headers.get("Sec-Fetch-Mode") == "navigate"
                    and request.headers.get("Sec-Fetch-Dest") == "document"
                    and request.headers.get("Sec-Fetch-User") == "?1"
                    and request.mimetype == "application/x-www-form-urlencoded"
                )
                if not navigation and not re.fullmatch(
                    r"chrome-extension://[a-p]{32}", origin
                ):
                    abort(403)
            elif origin != "http://" + host or not request.is_json:
                abort(403)

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        return response

    @app.errorhandler(ValueError)
    def invalid(error):
        return jsonify(error=str(error)), 409 if isinstance(error, Conflict) else 400

    def payload():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("请检查输入内容")
        return data

    @app.get("/")
    def home():
        return render_template(
            "index.html", sources=SOURCES, source="其他", text="", course=""
        )

    @app.post("/capture")
    def capture():
        source = request.form.get("source")
        text = request.form.get("text", "")
        course = request.form.get("course", "")
        if source not in SOURCES or not 0 < len(text) <= 30000 or len(course) > 60:
            raise ValueError("请检查来源、课程名或选中文字的长度")
        return render_template(
            "index.html", sources=SOURCES, source=source, text=text, course=course
        )

    @app.get("/api/tasks")
    def listing():
        return jsonify(
            tasks=plan.all(), now=datetime.now(ZONE).isoformat(timespec="seconds")
        )

    @app.post("/api/preview")
    def parse():
        body = payload()
        return jsonify(
            items=preview(
                body.get("text"), body.get("source", "其他"), body.get("course", "")
            )
        )

    @app.post("/api/tasks")
    def add():
        return jsonify(plan.add(payload().get("items")))

    @app.route("/api/tasks/<uid>", methods=["PUT", "DELETE"])
    def update(uid):
        body = payload()
        plan.change(
            uid, body.get("revision"), body if request.method == "PUT" else None
        )
        return jsonify(ok=True)

    @app.get("/calendar.ics")
    def calendar():
        data = export(plan.all(), datetime.now(ZONE))
        return Response(
            data,
            mimetype="text/calendar",
            headers={"Content-Disposition": 'attachment; filename="campus-due.ics"'},
        )

    return app
