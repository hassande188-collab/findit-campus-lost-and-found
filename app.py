import os
import re
import secrets
import smtplib
import sqlite3
import time
from email.message import EmailMessage
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
# Largest upload: 5 MB
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
# A new key on each start: users log in again after a restart
app.secret_key = secrets.token_hex(16)
DATABASE = "findit_v3.db"
# Put your university domain here to allow only those emails, e.g. ["uni-example.de"]
ALLOWED_DOMAINS = []
CATEGORIES = ["Keys", "Electronics", "Clothing", "Documents", "Bags", "Other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS pending (
    email TEXT PRIMARY KEY, name TEXT, password TEXT,
    code TEXT, expires REAL, tries INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, type TEXT, item TEXT,
    category TEXT, location TEXT, description TEXT, returned INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, report_id INTEGER, sender_id INTEGER,
    receiver_id INTEGER, body TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
        # Add the photo column to a database made before photos existed
        columns = [c["name"] for c in g.db.execute("PRAGMA table_info(reports)")]
        if "photo" not in columns:
            g.db.execute("ALTER TABLE reports ADD COLUMN photo TEXT")
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.before_request
def check_form_token():
    session.setdefault("token", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("token") != session["token"]:
        abort(400)


def need_login():
    flash("Please log in first.")
    return redirect(url_for("login"))


@app.route("/")
def home():
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    location = request.args.get("location", "")
    reports = get_db().execute(
        "SELECT * FROM reports WHERE item LIKE ? AND category LIKE ? AND location LIKE ? "
        "ORDER BY returned, id DESC",
        (f"%{q}%", category or "%", f"%{location}%")).fetchall()
    return render_template("home.html", reports=reports, categories=CATEGORIES)


def email_allowed(email):
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email):
        return False
    return not ALLOWED_DOMAINS or email.split("@")[1] in ALLOWED_DOMAINS


def send_code(email, code):
    host = os.environ.get("SMTP_HOST")
    if not host:
        # Demo mode: no mail server is set up, so show the code in the terminal
        print(f"\n*** Verification code for {email}: {code} ***\n", flush=True)
        return
    msg = EmailMessage()
    msg["Subject"] = "Your FindIt code"
    msg["From"] = os.environ["SMTP_USER"]
    msg["To"] = email
    msg.set_content(f"Your FindIt code is {code}. It expires in 10 minutes.")
    with smtplib.SMTP(host, 587, timeout=15) as server:
        server.starttls()
        server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(msg)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        db = get_db()
        if not name or len(password) < 8:
            flash("Enter your name and a password of at least 8 characters.")
        elif not email_allowed(email):
            flash("This email address is not allowed.")
        elif db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            flash("That email is already registered.")
        else:
            code = f"{secrets.randbelow(1000000):06d}"
            db.execute(
                "INSERT OR REPLACE INTO pending (email, name, password, code, expires) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, name, generate_password_hash(password, method="pbkdf2:sha256"),
                 code, time.time() + 600))
            db.commit()
            try:
                send_code(email, code)
            except (OSError, smtplib.SMTPException, KeyError):
                flash("The email could not be sent. Try again later.")
            else:
                session["pending_email"] = email
                return redirect(url_for("verify"))
    return render_template("account.html", mode="register")


@app.route("/verify", methods=["GET", "POST"])
def verify():
    email = session.get("pending_email")
    if not email:
        return redirect(url_for("register"))
    if request.method == "POST":
        db = get_db()
        row = db.execute("SELECT * FROM pending WHERE email = ?", (email,)).fetchone()
        if row is None or row["expires"] < time.time() or row["tries"] >= 5:
            flash("The code is no longer valid. Register again.")
            return redirect(url_for("register"))
        if request.form["code"].strip() == row["code"]:
            db.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                       (row["name"], email, row["password"]))
            db.execute("DELETE FROM pending WHERE email = ?", (email,))
            db.commit()
            session.pop("pending_email")
            flash("Email confirmed. Now log in.")
            return redirect(url_for("login"))
        db.execute("UPDATE pending SET tries = tries + 1 WHERE email = ?", (email,))
        db.commit()
        flash("Wrong code.")
    return render_template("verify.html", email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = get_db().execute("SELECT * FROM users WHERE email = ?",
                                (request.form["email"].strip().lower(),)).fetchone()
        if user and check_password_hash(user["password"], request.form["password"]):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect(url_for("home"))
        flash("Wrong email or password.")
    return render_template("account.html", mode="login")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


def photo_type(data):
    # Check the file's first bytes, not just its name
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


@app.errorhandler(413)
def too_large(error):
    flash("The photo is too large. The limit is 5 MB.")
    return redirect(url_for("report"))


@app.route("/report", methods=["GET", "POST"])
def report():
    if "user_id" not in session:
        return need_login()
    if request.method == "POST":
        f = request.form
        photo = None
        upload = request.files.get("photo")
        if upload and upload.filename:
            data = upload.read()
            kind = photo_type(data)
            if kind is None:
                flash("Use a JPG, PNG, GIF or WEBP photo.")
                return redirect(url_for("report"))
            folder = os.path.join(app.static_folder, "uploads")
            os.makedirs(folder, exist_ok=True)
            photo = f"{secrets.token_hex(16)}.{kind}"
            with open(os.path.join(folder, photo), "wb") as out:
                out.write(data)
        db = get_db()
        db.execute(
            "INSERT INTO reports (user_id, type, item, category, location, description, photo) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session["user_id"], f["type"], f["item"].strip(), f["category"],
             f["location"].strip(), f["description"].strip(), photo))
        db.commit()
        flash("Report saved.")
        return redirect(url_for("home"))
    return render_template("report.html", categories=CATEGORIES)


@app.route("/item/<int:report_id>")
def item(report_id):
    found = get_db().execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if found is None:
        abort(404)
    return render_template("item.html", r=found)


@app.route("/item/<int:report_id>/message", methods=["POST"])
def send_message(report_id):
    if "user_id" not in session:
        return need_login()
    db = get_db()
    found = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if found is None:
        abort(404)
    me = session["user_id"]
    receiver = found["user_id"]
    if receiver == me:
        # The owner of the report is replying to someone who wrote first
        receiver = request.form.get("to", type=int)
        wrote = db.execute(
            "SELECT 1 FROM messages WHERE report_id = ? AND sender_id = ? AND receiver_id = ?",
            (report_id, receiver, me)).fetchone()
        if not wrote:
            abort(403)
    body = request.form["body"].strip()
    if body:
        db.execute("INSERT INTO messages (report_id, sender_id, receiver_id, body) VALUES (?, ?, ?, ?)",
                   (report_id, me, receiver, body))
        db.commit()
        flash("Message sent.")
    return redirect(url_for("messages"))


@app.route("/messages")
def messages():
    if "user_id" not in session:
        return need_login()
    me = session["user_id"]
    rows = get_db().execute(
        "SELECT m.*, u.name AS sender, r.item, r.user_id AS owner FROM messages m "
        "JOIN users u ON u.id = m.sender_id JOIN reports r ON r.id = m.report_id "
        "WHERE m.sender_id = ? OR m.receiver_id = ? ORDER BY m.id DESC", (me, me)).fetchall()
    return render_template("messages.html", messages=rows)


@app.route("/item/<int:report_id>/returned", methods=["POST"])
def mark_returned(report_id):
    if "user_id" not in session:
        return need_login()
    db = get_db()
    done = db.execute("UPDATE reports SET returned = 1 WHERE id = ? AND user_id = ?",
                      (report_id, session["user_id"]))
    db.commit()
    if done.rowcount == 0:
        abort(403)
    flash("Marked as returned.")
    return redirect(url_for("item", report_id=report_id))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
