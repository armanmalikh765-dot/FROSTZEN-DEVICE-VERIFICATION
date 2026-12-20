
import os
import sqlite3
import json
import hmac
import hashlib
import time
import secrets

from urllib.parse import parse_qsl
from flask import Flask, request, jsonify, render_template, session, redirect, flash
from functools import wraps

BASE = os.path.dirname(__file__)
DB = os.getenv("DB_PATH", "/tmp/frostzen.db")
TOKEN = os.getenv("BOT_TOKEN", "")
PASS = os.getenv("ADMIN_PASSWORD", "")

app = Flask(__name__)
app.secret_key = os.getenv("SESSION_SECRET", secrets.token_hex(32))


def con():
    c = sqlite3.connect(DB, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def initialize_database():
    folder = os.path.dirname(DB)
    if folder:
        os.makedirs(folder, exist_ok=True)

    with con() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                uid INTEGER PRIMARY KEY,
                username TEXT,
                name TEXT,
                did TEXT UNIQUE,
                label TEXT,
                first_seen INTEGER,
                last_seen INTEGER
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                uid INTEGER,
                did TEXT,
                event TEXT,
                details TEXT,
                ts INTEGER
            )
        """)


initialize_database()


def log(c, uid, did, event, details):
    c.execute(
        "INSERT INTO events(uid,did,event,details,ts) VALUES(?,?,?,?,?)",
        (uid, did, event, details, int(time.time()))
    )


def telegram_user(raw):
    if not TOKEN:
        raise ValueError("Server setup missing BOT_TOKEN.")

    p = dict(parse_qsl(raw or "", keep_blank_values=True))
    got = p.pop("hash", None)

    if not got:
        raise ValueError("Open this page from the Telegram bot.")

    age = int(p.get("auth_date", "0"))

    if not age or time.time() - age > 86400 or age > time.time() + 60:
        raise ValueError("Telegram session expired. Reopen the Web App.")

    check = "\n".join(f"{k}={v}" for k, v in sorted(p.items()))

    key = hmac.new(
        b"WebAppData",
        TOKEN.encode(),
        hashlib.sha256
    ).digest()

    calculated = hmac.new(
        key,
        check.encode(),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated, got):
        raise ValueError("Telegram signature invalid.")

    u = json.loads(p.get("user", "{}"))

    if not u.get("id"):
        raise ValueError("Telegram user ID unavailable.")

    return u


@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "SAMEORIGIN"
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/verify")
def verify():
    try:
        d = request.get_json(force=True)
        u = telegram_user(d.get("initData", ""))

        uid = int(u["id"])
        did = str(d.get("deviceId", ""))

        if len(did) < 24 or len(did) > 128:
            return jsonify(
                ok=False,
                message="Browser ID missing. Reload."
            ), 400

        now = int(time.time())
        label = str(d.get("deviceLabel", "Unknown"))[:100]

        with con() as c:
            c.execute("BEGIN IMMEDIATE")

            a = c.execute(
                "SELECT * FROM users WHERE uid=?",
                (uid,)
            ).fetchone()

            b = c.execute(
                "SELECT * FROM users WHERE did=?",
                (did,)
            ).fetchone()

            if a and a["did"] != did:
                log(
                    c, uid, did,
                    "BLOCKED_NEW_BROWSER",
                    "Account bound to another browser"
                )
                c.commit()

                return jsonify(
                    ok=False,
                    message="This Telegram account is already registered on another browser. Contact admin."
                ), 403

            if b and b["uid"] != uid:
                log(
                    c, uid, did,
                    "BLOCKED_SECOND_ACCOUNT",
                    "Browser already linked to another Telegram account"
                )
                c.commit()

                return jsonify(
                    ok=False,
                    message="Another Telegram account is already registered on this browser. Access blocked."
                ), 403

            if not a:
                c.execute(
                    "INSERT INTO users VALUES(?,?,?,?,?,?,?)",
                    (
                        uid,
                        u.get("username", ""),
                        u.get("first_name", ""),
                        did,
                        label,
                        now,
                        now
                    )
                )

                log(
                    c, uid, did,
                    "FIRST_VERIFIED",
                    "First browser binding"
                )

            else:
                c.execute(
                    """
                    UPDATE users
                    SET username=?, name=?, label=?, last_seen=?
                    WHERE uid=?
                    """,
                    (
                        u.get("username", ""),
                        u.get("first_name", ""),
                        label,
                        now,
                        uid
                    )
                )

                log(
                    c, uid, did,
                    "VERIFIED_AGAIN",
                    "Existing binding matched"
                )

            c.commit()

        return jsonify(
            ok=True,
            message="Browser/device verified. Return to the bot."
        )

    except ValueError as e:
        return jsonify(ok=False, message=str(e)), 400

    except Exception:
        app.logger.exception("verify error")
        return jsonify(
            ok=False,
            message="Verification service error."
        ), 500


def admin(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"):
            return redirect("/admin/login")
        return f(*a, **k)

    return w


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if PASS and hmac.compare_digest(
            request.form.get("password", ""),
            PASS
        ):
            session["admin"] = True
            return redirect("/admin")

        flash("Wrong password or ADMIN_PASSWORD missing.")

    return render_template("login.html")


@app.get("/admin/logout")
def logout():
    session.clear()
    return redirect("/admin/login")


@app.get("/admin")
@admin
def dashboard():
    with con() as c:
        users = c.execute(
            "SELECT * FROM users ORDER BY last_seen DESC"
        ).fetchall()

        events = c.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT 100"
        ).fetchall()

    return render_template(
        "admin.html",
        users=users,
        events=events
    )


@app.post("/admin/reset/<int:uid>")
@admin
def reset(uid):
    with con() as c:
        x = c.execute(
            "SELECT did FROM users WHERE uid=?",
            (uid,)
        ).fetchone()

        if x:
            log(
                c, uid, x["did"],
                "ADMIN_RESET",
                "Admin cleared binding"
            )

            c.execute(
                "DELETE FROM users WHERE uid=?",
                (uid,)
            )

    flash("Binding reset.")
    return redirect("/admin")


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        bot_token_configured=bool(TOKEN)
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8080"))
    )
