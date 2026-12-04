import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.config.update(
    DATABASE=os.environ.get("BLOG_DB_PATH", "blog.db"),
    SECRET_KEY=os.environ.get("BLOG_SECRET_KEY"),
    ADMIN_PASSWORD_HASH=os.environ.get("BLOG_ADMIN_PASSWORD_HASH"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("BLOG_COOKIE_SECURE", "1") != "0",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    SESSION_REFRESH_EACH_REQUEST=False,
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


with app.app_context():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                date_posted TEXT NOT NULL
            )
        """)


def author_enabled():
    return bool(app.secret_key and app.config["ADMIN_PASSWORD_HASH"])


def is_author():
    return author_enabled() and session.get("author") is True


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe()
    return session["csrf_token"]


def check_csrf():
    expected = session.get("csrf_token")
    supplied = request.form.get("csrf_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        abort(400)


@app.context_processor
def author_context():
    return {
        "author_enabled": author_enabled(),
        "is_author": is_author(),
        "csrf_token": csrf_token,
    }


def author_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        if not author_enabled():
            abort(404)
        if not is_author():
            if request.method == "POST":
                abort(403)
            return redirect(url_for("login"))
        if request.method == "POST":
            check_csrf()
        return view(*args, **kwargs)

    return protected_view


def post_fields():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "")
    errors = {}
    if not title:
        errors["title"] = "Введите заголовок статьи."
    if not content.strip():
        errors["content"] = "Введите текст статьи."
    return title, content, errors


@app.get("/")
def home():
    posts = get_db().execute("SELECT * FROM posts ORDER BY id DESC").fetchall()
    return render_template("index.html", posts=posts)


@app.route("/login", methods=["GET", "POST"])
def login():
    if not author_enabled():
        abort(404)
    if is_author():
        return redirect(url_for("home"))
    if request.method == "POST":
        check_csrf()
        password = request.form.get("password", "")
        if not check_password_hash(app.config["ADMIN_PASSWORD_HASH"], password):
            return render_template("login.html", error="Неверный пароль."), 401
        session.clear()
        session.permanent = True
        session["author"] = True
        return redirect(url_for("home"))
    return render_template("login.html")


@app.post("/logout")
@author_required
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/create", methods=["GET", "POST"])
@author_required
def create():
    if request.method == "POST":
        title, content, errors = post_fields()
        if errors:
            return render_template(
                "editor.html", title=title, content=content, errors=errors,
            ), 422
        with get_db() as db:
            db.execute(
                "INSERT INTO posts (title, content, date_posted) VALUES (?, ?, ?)",
                (title, content, datetime.now().strftime("%d.%m.%Y %H:%M")),
            )
        flash("Статья опубликована.")
        return redirect(url_for("home"))
    return render_template("editor.html", title="", content="", errors={})


@app.route("/edit/<int:id>", methods=["GET", "POST"])
@author_required
def edit_post(id):
    db = get_db()
    post = db.execute("SELECT * FROM posts WHERE id = ?", (id,)).fetchone()
    if post is None:
        abort(404)
    if request.method == "POST":
        title, content, errors = post_fields()
        if errors:
            return render_template(
                "editor.html", post=post, title=title, content=content, errors=errors,
            ), 422
        with db:
            updated = db.execute(
                "UPDATE posts SET title = ?, content = ? WHERE id = ?",
                (title, content, id),
            )
            if not updated.rowcount:
                abort(404)
        flash("Изменения сохранены.")
        return redirect(url_for("home"))
    return render_template(
        "editor.html", post=post, title=post["title"], content=post["content"], errors={},
    )


@app.post("/delete/<int:id>")
@author_required
def delete_post(id):
    with get_db() as db:
        deleted = db.execute("DELETE FROM posts WHERE id = ?", (id,))
        if not deleted.rowcount:
            abort(404)
    flash("Статья удалена.")
    return redirect(url_for("home"))


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def request_error(error):
    return render_template("error.html", code=error.code), error.code


if __name__ == "__main__":
    app.run()
