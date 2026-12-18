from datetime import datetime, timedelta, timezone
from functools import wraps
import os
import sqlite3

from flask import Flask, g, jsonify, render_template, request
import jwt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "delvault.db")
JWT_SECRET = "secret123"
JWT_ALGORITHM = "HS256"
UPDATABLE_PROFILE_COLUMNS = {"username", "role", "full_name", "email"}

app = Flask(__name__)


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users (id)
            )
            """
        )
        cursor.execute("SELECT COUNT(*) AS total FROM users")
        user_count = cursor.fetchone()["total"]
        if user_count == 0:
            seed_users = [
                (1, "choqy", "mahasiswa123", "student", "Choqy Pananda Sirait", "choqy@del.ac.id"),
                (2, "amelia", "mahasiswa123", "student", "Amelia Lumban Batu", "amelia@del.ac.id"),
                (3, "admin_del", "Sup3rS3cr3tDel#2026", "admin", "Administrator FITE", "admin@del.ac.id"),
            ]
            cursor.executemany(
                """
                INSERT INTO users (id, username, password, role, full_name, email)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                seed_users,
            )

            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            seed_docs = [
                (
                    1,
                    1,
                    "Kartu Rencana Studi 2026",
                    "Status aktif Semester 5 - S1 Sistem Informasi",
                    now_iso,
                ),
                (
                    2,
                    2,
                    "Transkrip & Kode Verifikasi Beasiswa",
                    "CONFIDENTIAL_TOKEN=DEL-SCHOLAR-88412 | IPK: 3.88",
                    now_iso,
                ),
                (
                    3,
                    3,
                    "Memo Audit Internal Kampus",
                    "AUDIT_FLAG=DEL-ADMIN-DOC-2026",
                    now_iso,
                ),
            ]
            cursor.executemany(
                """
                INSERT INTO documents (id, owner_id, title, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                seed_docs,
            )
        conn.commit()
    finally:
        conn.close()


def serialize_user(row):
    return {
        "id": row["id"],
        "username": row["username"],
        "role": row["role"],
        "full_name": row["full_name"],
        "email": row["email"],
    }


def serialize_document(row):
    return {
        "id": row["id"],
        "owner_id": row["owner_id"],
        "title": row["title"],
        "content": row["content"],
        "created_at": row["created_at"],
    }


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Authorization header missing or invalid"}), 401
        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return jsonify({"error": "Bearer token is required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token has expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        g.current_user = payload
        return fn(*args, **kwargs)

    return wrapper


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    db = get_db()
    user = db.execute(
        "SELECT id, username, password, role, full_name, email FROM users WHERE username = ? AND password = ?",
        (username, password),
    ).fetchone()

    if user is None:
        return jsonify({"error": "Invalid username or password"}), 401

    exp_time = datetime.now(timezone.utc) + timedelta(hours=4)
    payload = {
        "user_id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "exp": exp_time,
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    docs = db.execute(
        "SELECT id, owner_id, title, content, created_at FROM documents WHERE owner_id = ? ORDER BY id ASC",
        (user["id"],),
    ).fetchall()

    return jsonify(
        {
            "token": token,
            "profile": serialize_user(user),
            "documents": [serialize_document(doc) for doc in docs],
        }
    )


@app.route("/api/documents/<int:doc_id>", methods=["GET"])
@require_auth
def get_document(doc_id):
    db = get_db()
    doc = db.execute(
        "SELECT id, owner_id, title, content, created_at FROM documents WHERE id = ?",
        (doc_id,),
    ).fetchone()

    if doc is None:
        return jsonify({"error": "Document not found"}), 404

    return jsonify({"document": serialize_document(doc)})


@app.route("/api/profile", methods=["PUT"])
@require_auth
def update_profile():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "JSON body is required"}), 400

    user_id = g.current_user.get("user_id")
    updates = {}
    for key, value in data.items():
        if key in ("id", "password"):
            continue
        if key in UPDATABLE_PROFILE_COLUMNS:
            updates[key] = str(value).strip() if value is not None else ""

    if not updates:
        return jsonify({"error": "No valid fields provided for update"}), 400

    set_clauses = [f"{col} = ?" for col in updates.keys()]
    params = list(updates.values()) + [user_id]

    db = get_db()
    try:
        db.execute(
            f"UPDATE users SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists"}), 409

    updated_user = db.execute(
        "SELECT id, username, role, full_name, email FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if updated_user is None:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"profile": serialize_user(updated_user)})


@app.route("/api/admin/audit", methods=["GET"])
@require_auth
def admin_audit():
    if g.current_user.get("role") != "admin":
        return jsonify({"error": "Admin access required"}), 403

    db = get_db()
    users = db.execute(
        "SELECT id, username, role, full_name, email FROM users ORDER BY id ASC"
    ).fetchall()
    documents = db.execute(
        "SELECT id, owner_id, title, content, created_at FROM documents ORDER BY id ASC"
    ).fetchall()

    audit_logs = [
        {
            "timestamp": "2026-12-18T08:00:00Z",
            "actor": "admin_del",
            "action": "SYSTEM_AUDIT_INIT",
            "detail": "Portal DelVault audit subsystem initialized",
        },
        {
            "timestamp": "2026-12-18T09:15:00Z",
            "actor": "admin_del",
            "action": "KEY_ROTATION_CHECK",
            "detail": "Internal compliance key verified",
        },
    ]

    return jsonify(
        {
            "AUDIT_KEY": "DELVAULT-ROOT-AUDIT-2026",
            "users": [serialize_user(u) for u in users],
            "documents_count": len(documents),
            "audit_logs": audit_logs,
        }
    )


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
