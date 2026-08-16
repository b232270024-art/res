"""
Velo Foods (velofoods.com) — Рестораны зах зээлийн судалгааны дотоод веб апп.

Компанийн дотоод сүлжээнд (LAN) ажиллуулах зориулалттай жижиг Flask сервер.
Өгөгдлийг SQLite файлд хадгална (restaurants.db) — бүх багийн гишүүд ижил
серверт холбогдож, ижил өгөгдлийг бодит цагт хардаг (нэг хүн checkbox
дарахад бусад хүмүүс "Шинэчлэх" эсвэл автомат сэргээлтээр шинэ утгыг харна).

Ажиллуулах:
    pip install -r requirements.txt
    python app.py

Дараа нь тухайн компьютерийн локал IP хаягаар (жишээ нь http://192.168.1.20:5000)
компанийн бусад компьютерүүдээс нэвтэрч болно. Дэлгэрэнгүйг README.md-c үзнэ үү.
"""

import os
import sqlite3
import datetime
from flask import Flask, jsonify, request, g, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "restaurants.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="")

ALLOWED_UPDATE_FIELDS = [
    "name", "category", "address", "phone", "website", "facebook", "instagram",
    "called", "agreed", "declined", "notes",
    "price_tier", "quality_rating", "menu_notes", "research_notes", "assigned_to",
]


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT DEFAULT '',
            address TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            website TEXT DEFAULT '',
            facebook TEXT DEFAULT '',
            instagram TEXT DEFAULT '',
            called INTEGER DEFAULT 0,
            agreed INTEGER DEFAULT 0,
            declined INTEGER DEFAULT 0,
            notes TEXT DEFAULT '',
            price_tier TEXT DEFAULT '',
            quality_rating TEXT DEFAULT '',
            menu_notes TEXT DEFAULT '',
            research_notes TEXT DEFAULT '',
            assigned_to TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )"""
    )
    db.commit()

    count = db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
    if count == 0:
        from seed_data import RESTAURANTS
        for r in RESTAURANTS:
            db.execute(
                """INSERT INTO restaurants
                   (name, category, address, phone, website, facebook, instagram)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    r["name"], r["category"], r["address"], r["phone"],
                    r["website"], r["facebook"], r["instagram"],
                ),
            )
        db.commit()
        print(f"[init_db] Seeded {len(RESTAURANTS)} restaurants into {DB_PATH}")
    db.close()


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/api/restaurants", methods=["GET"])
def list_restaurants():
    db = get_db()
    rows = db.execute("SELECT * FROM restaurants ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/restaurants", methods=["POST"])
def add_restaurant():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name шаардлагатай"}), 400

    db = get_db()
    cur = db.execute(
        """INSERT INTO restaurants
           (name, category, address, phone, website, facebook, instagram, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            name,
            data.get("category", ""),
            data.get("address", ""),
            data.get("phone", ""),
            data.get("website", ""),
            data.get("facebook", ""),
            data.get("instagram", ""),
            datetime.datetime.utcnow().isoformat(),
        ),
    )
    db.commit()
    row = db.execute("SELECT * FROM restaurants WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201


@app.route("/api/restaurants/<int:rid>", methods=["PATCH"])
def update_restaurant(rid):
    data = request.get_json(force=True) or {}
    fields, values = [], []
    for key in ALLOWED_UPDATE_FIELDS:
        if key in data:
            fields.append(f"{key}=?")
            val = data[key]
            if key in ("called", "agreed", "declined"):
                val = 1 if val else 0
            values.append(val)

    if not fields:
        return jsonify({"error": "шинэчлэх талбар алга"}), 400

    fields.append("updated_at=?")
    values.append(datetime.datetime.utcnow().isoformat())
    values.append(rid)

    db = get_db()
    db.execute(f"UPDATE restaurants SET {', '.join(fields)} WHERE id=?", values)
    db.commit()
    row = db.execute("SELECT * FROM restaurants WHERE id=?", (rid,)).fetchone()
    if row is None:
        return jsonify({"error": "олдсонгүй"}), 404
    return jsonify(dict(row))


@app.route("/api/restaurants/<int:rid>", methods=["DELETE"])
def delete_restaurant(rid):
    db = get_db()
    db.execute("DELETE FROM restaurants WHERE id=?", (rid,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/stats", methods=["GET"])
def stats():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
    called = db.execute("SELECT COUNT(*) FROM restaurants WHERE called=1").fetchone()[0]
    agreed = db.execute("SELECT COUNT(*) FROM restaurants WHERE agreed=1").fetchone()[0]
    declined = db.execute("SELECT COUNT(*) FROM restaurants WHERE declined=1").fetchone()[0]
    return jsonify({"total": total, "called": called, "agreed": agreed, "declined": declined})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    print(f"\nVelo Foods Restaurant Research App ажиллаж эхэллээ.")
    print(f"Локал компьютер дээрээ:  http://127.0.0.1:{port}")
    print(f"Компанийн сүлжээний бусад компьютероос: http://<энэ компьютерийн IP>:{port}")
    print("(IP хаягаа мэдэхийн тулд Windows дээр 'ipconfig', Mac/Linux дээр 'ifconfig' эсвэл 'ip a' коммандыг ашиглана уу)\n")
    app.run(host="0.0.0.0", port=port, debug=False)
