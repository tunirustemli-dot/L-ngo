import os
import json
import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row
from flask import (
    Flask, request, redirect, url_for, session,
    render_template_string, flash
)
from werkzeug.security import generate_password_hash, check_password_hash


# Neon Console-dan götürdüyün bağlantı ünvanını DATABASE_URL kimi əlavə et.
DATABASE_URL = os.environ.get("DATABASE_URL")
SECRET_KEY = os.environ.get("FLASK_SECRET_KEY")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL mühit dəyişəni təyin edilməyib.")
if not SECRET_KEY:
    raise RuntimeError("FLASK_SECRET_KEY mühit dəyişəni təyin edilməyib.")

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # HTTPS hostinqdə Secure cookie aktivləşdir:
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)

BAKU = ZoneInfo("Asia/Baku")
LANGUAGES = [
    "Azərbaycan", "Rus", "Çin", "İngilis",
    "Yapon", "Fransız", "İspan", "İtalyan"
]

# Bu başlanğıc versiyanın dərs lüğəti İngilis dili üçündür.
# Hər mövzuda 10 söz var. 10 mövzu 10 dəfə təkrarlanır = 100 mərhələ.
BANKS = {
    "Salamlaşma": [
        ("Salam", "Hello", "👋"),
        ("Sabahınız xeyir", "Good morning", "🌅"),
        ("Axşamınız xeyir", "Good evening", "🌆"),
        ("Necəsən?", "How are you?", "🙂"),
        ("Yaxşıyam", "I am fine", "😊"),
        ("Sağ ol", "Thank you", "🙏"),
        ("Zəhmət olmasa", "Please", "🤲"),
        ("Bəli", "Yes", "👍"),
        ("Xeyr", "No", "👎"),
        ("Əlvida", "Goodbye", "👋"),
    ],
    "Səyahət və aeroport": [
        ("Hava limanı", "Airport", "🛫"),
        ("Bilet", "Ticket", "🎫"),
        ("Pasport", "Passport", "📘"),
        ("Çamadan", "Suitcase", "🧳"),
        ("Təyyarə", "Airplane", "✈️"),
        ("Uçuş", "Flight", "🛫"),
        ("Qapı", "Gate", "🚪"),
        ("Minik kartı", "Boarding pass", "🎟️"),
        ("Gediş", "Departure", "➡️"),
        ("Gəliş", "Arrival", "⬅️"),
    ],
    "Yemək": [
        ("Alma", "Apple", "🍎"),
        ("Banan", "Banana", "🍌"),
        ("Çörək", "Bread", "🍞"),
        ("Su", "Water", "💧"),
        ("Süd", "Milk", "🥛"),
        ("Düyü", "Rice", "🍚"),
        ("Şorba", "Soup", "🍲"),
        ("Yumurta", "Egg", "🥚"),
        ("Pendir", "Cheese", "🧀"),
        ("Portağal", "Orange", "🍊"),
    ],
    "Ailə": [
        ("Ana", "Mother", "👩"),
        ("Ata", "Father", "👨"),
        ("Bacı", "Sister", "👧"),
        ("Qardaş", "Brother", "👦"),
        ("Nənə", "Grandmother", "👵"),
        ("Baba", "Grandfather", "👴"),
        ("Xala", "Aunt", "👩‍🦰"),
        ("Əmi", "Uncle", "👨‍🦱"),
        ("Əmiuşağı", "Cousin", "🧒"),
        ("Körpə", "Baby", "👶"),
    ],
    "Məktəb": [
        ("Kitab", "Book", "📚"),
        ("Qələm", "Pencil", "✏️"),
        ("Çanta", "Bag", "🎒"),
        ("Sinif", "Classroom", "🏫"),
        ("Müəllim", "Teacher", "🧑‍🏫"),
        ("Masa", "Desk", "🪑"),
        ("Şagird", "Student", "🧑‍🎓"),
        ("Dəftər", "Notebook", "📒"),
        ("Silgi", "Eraser", "🧽"),
        ("Dərs", "Lesson", "📖"),
    ],
    "Rənglər": [
        ("Qırmızı", "Red", "🟥"),
        ("Mavi", "Blue", "🟦"),
        ("Sarı", "Yellow", "🟨"),
        ("Yaşıl", "Green", "🟩"),
        ("Narıncı", "Orange", "🟧"),
        ("Bənövşəyi", "Purple", "🟪"),
        ("Çəhrayı", "Pink", "🩷"),
        ("Qara", "Black", "⬛"),
        ("Ağ", "White", "⬜"),
        ("Qəhvəyi", "Brown", "🟫"),
    ],
    "Rəqəmlər": [
        ("1", "One", "1️⃣"),
        ("2", "Two", "2️⃣"),
        ("3", "Three", "3️⃣"),
        ("4", "Four", "4️⃣"),
        ("5", "Five", "5️⃣"),
        ("12", "Twelve", "🔢"),
        ("100", "One hundred", "💯"),
        ("1 000", "One thousand", "🔢"),
        ("12 345", "Twelve thousand three hundred forty-five", "🔢"),
        ("54 321", "Fifty-four thousand three hundred twenty-one", "🔢"),
    ],
    "Heyvanlar": [
        ("Pişik", "Cat", "🐈"),
        ("İt", "Dog", "🐕"),
        ("Quş", "Bird", "🐦"),
        ("At", "Horse", "🐎"),
        ("Dovşan", "Rabbit", "🐇"),
        ("Balıq", "Fish", "🐟"),
        ("Tısbağa", "Turtle", "🐢"),
        ("Şir", "Lion", "🦁"),
        ("Fil", "Elephant", "🐘"),
        ("Meymun", "Monkey", "🐒"),
    ],
    "Bədən": [
        ("Baş", "Head", "🙂"),
        ("Burun", "Nose", "👃"),
        ("Qulaq", "Ear", "👂"),
        ("Əl", "Hand", "✋"),
        ("Ayaq", "Foot", "🦶"),
        ("Ağız", "Mouth", "👄"),
        ("Göz", "Eye", "👀"),
        ("Barmaq", "Finger", "☝️"),
        ("Saç", "Hair", "💇"),
        ("Diş", "Tooth", "🦷"),
    ],
    "Ev": [
        ("Ev", "House", "🏠"),
        ("Qapı", "Door", "🚪"),
        ("Pəncərə", "Window", "🪟"),
        ("Yataq", "Bed", "🛏️"),
        ("Stul", "Chair", "🪑"),
        ("Masa", "Table", "🪵"),
        ("Mətbəx", "Kitchen", "🍽️"),
        ("Otaq", "Room", "🛋️"),
        ("İşıq", "Light", "💡"),
        ("Açar", "Key", "🔑"),
    ],
}
TOPICS = list(BANKS.keys())
STAGES = [
    {"number": n, "topic": TOPICS[(n - 1) % len(TOPICS)],
     "unit": (n - 1) // len(TOPICS) + 1}
    for n in range(1, 101)
]


def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                nickname VARCHAR(24) NOT NULL,
                age INTEGER NOT NULL CHECK (age BETWEEN 6 AND 120),
                code_hash TEXT NOT NULL,
                language VARCHAR(30) NOT NULL DEFAULT 'İngilis',
                unlocked_stage INTEGER NOT NULL DEFAULT 1,
                score INTEGER NOT NULL DEFAULT 0,
                streak INTEGER NOT NULL DEFAULT 0,
                last_practice DATE,
                reminder_time TIME,
                reminder_minutes INTEGER NOT NULL DEFAULT 15,
                reminder_days JSONB NOT NULL DEFAULT '[1,2,3,4,5,6,0]'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS users_nickname_lower
            ON users (LOWER(nickname))
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS friendships (
                requester_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                target_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                status VARCHAR(12) NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','accepted')),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                PRIMARY KEY (requester_id, target_id),
                CHECK (requester_id <> target_id)
            )
        """)


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    with db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE id=%s", (user_id,)
        ).fetchone()


def page(title, body, user=None, extra_script=""):
    return render_template_string("""
    <!doctype html>
    <html lang="az"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{{ title }} · Lingo</title>
    <style>
      *{box-sizing:border-box}body{margin:0;font:16px system-ui;background:
      linear-gradient(145deg,#e6ddff,#dce9ff 55%,#eef1ff);color:#27354a}
      header{position:sticky;top:0;background:#ffffffed;padding:14px 5%;
      display:flex;justify-content:space-between;align-items:center}
      main{width:min(94%,760px);margin:28px auto 60px;background:#ffffffed;
      border:1px solid white;border-radius:22px;padding:24px}
      h1{margin-top:0}a{color:#514889}button,.btn{border:0;border-radius:12px;
      padding:12px 16px;background:#244f43;color:#fff;font-weight:700;
      cursor:pointer;text-decoration:none;display:inline-block}
      button:disabled{opacity:.5}input,select{font:inherit;padding:11px;
      border:1px solid #dce2ee;border-radius:10px;width:100%;margin:6px 0 14px}
      label{font-weight:650}.muted{color:#69778b}.card{padding:15px;
      background:#f7f5ff;border-radius:14px;margin:10px 0}
      .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
      .stage{background:white;color:#34435c;border:1px solid #e3e5f0}
      .locked{opacity:.45}.good{color:#22754e}.bad{color:#a63737}
      .row{display:flex;justify-content:space-between;gap:12px;padding:12px;
      background:#fff;border-radius:12px;margin:8px 0}
      .word{font-size:24px;font-weight:800;text-align:center;padding:22px}
      .flash{padding:12px;background:#fff4d9;border-radius:10px}
    </style>
    <header><strong>🐦 Lingo</strong>
      {% if user %}
      <nav>⭐ {{ user.score }} · 🔥 {{ user.streak }}
        &nbsp; <a href="{{ url_for('dashboard') }}">Lobbi</a>
        &nbsp; <a href="{{ url_for('leaderboard') }}">Reytinq</a>
        &nbsp; <a href="{{ url_for('profile') }}">{{ user.nickname }}</a>
        &nbsp; <a href="{{ url_for('logout') }}">Çıx</a>
      </nav>
      {% endif %}
    </header>
    <main><h1>{{ title }}</h1>
      {% for msg in get_flashed_messages() %}<p class="flash">{{ msg }}</p>{% endfor %}
      {{ body|safe }}
    </main>{{ extra_script|safe }}
    </html>
    """, title=title, body=body, user=user, extra_script=extra_script)


def require_user():
    user = current_user()
    if not user:
        flash("Davam etmək üçün hesabına daxil ol.")
        return None
    return user


def local_today():
    return datetime.now(BAKU).date()


def reset_streak_if_missed(user):
    if not user or not user["last_practice"]:
        return user
    if user["last_practice"] < local_today() - timedelta(days=1):
        with db() as conn:
            conn.execute("UPDATE users SET streak=0 WHERE id=%s", (user["id"],))
        user["streak"] = 0
    return user


@app.route("/", methods=["GET", "POST"])
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    body = """
    <p class="muted">Öyrənmə irəliləyişin Neon bazasında saxlanacaq.</p>
    <div class="grid">
      <section class="card"><h2>Hesab yarat</h2>
        <form method="post" action="/register">
          <label>Ləqəb</label><input name="nickname" maxlength="24" required>
          <label>Yaş (6+)</label><input name="age" type="number" min="6" max="120" required>
          <label>8 rəqəmli şəxsi kod</label>
          <input name="code" type="password" inputmode="numeric"
                 pattern="[0-9]{8}" minlength="8" maxlength="8" required>
          <button>Hesab yarat</button>
        </form>
      </section>
      <section class="card"><h2>Daxil ol</h2>
        <form method="post" action="/login">
          <label>Ləqəb</label><input name="nickname" maxlength="24" required>
          <label>Yaş</label><input name="age" type="number" min="6" max="120" required>
          <label>8 rəqəmli kod</label>
          <input name="code" type="password" inputmode="numeric"
                 pattern="[0-9]{8}" minlength="8" maxlength="8" required>
          <button>Daxil ol</button>
        </form>
      </section>
    </div>"""
    return page("Salam! Başlayaq?", body)


@app.post("/register")
def register():
    nickname = request.form.get("nickname", "").strip()
    code = request.form.get("code", "")
    try:
        age = int(request.form.get("age", "0"))
    except ValueError:
        age = 0
    if not nickname or age < 6 or age > 120 or not code.isdigit() or len(code) != 8:
        flash("Ləqəb, 6+ yaş və 8 rəqəmli kod daxil et.")
        return redirect(url_for("home"))
    try:
        with db() as conn:
            row = conn.execute("""
                INSERT INTO users(nickname,age,code_hash)
                VALUES (%s,%s,%s) RETURNING id
            """, (nickname, age, generate_password_hash(code))).fetchone()
    except psycopg.errors.UniqueViolation:
        flash("Bu ləqəb artıq götürülüb. Başqa ləqəb seç.")
        return redirect(url_for("home"))
    session.clear()
    session["user_id"] = row["id"]
    return redirect(url_for("dashboard"))


@app.post("/login")
def login():
    nickname = request.form.get("nickname", "").strip()
    code = request.form.get("code", "")
    try:
        age = int(request.form.get("age", "0"))
    except ValueError:
        age = 0
    with db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE LOWER(nickname)=LOWER(%s) AND age=%s",
            (nickname, age)
        ).fetchone()
    if not user or not check_password_hash(user["code_hash"], code):
        flash("Ləqəb, yaş və ya kod uyğun gəlmədi.")
        return redirect(url_for("home"))
    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("dashboard"))


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.get("/dashboard")
def dashboard():
    user = reset_streak_if_missed(require_user())
    if not user:
        return redirect(url_for("home"))
    body = f"""
    <p>Salam, {user['nickname']}! Dərslərə davam et.</p>
    <div class="grid">
      <div class="card">⭐ Xal: <b>{user['score']}</b></div>
      <div class="card">🔥 Gündəlik seriya: <b>{user['streak']} gün</b></div>
      <div class="card">Açıq mərhələ: <b>{user['unlocked_stage']} / 100</b></div>
    </div>
    <p><a class="btn" href="/schedule">Dərs vaxtını seç ⏰</a></p>
    <div class="grid">
    """
    for stage in STAGES:
        unlocked = stage["number"] <= user["unlocked_stage"]
        cls = "stage" if unlocked else "stage locked"
        label = f"{stage['number']}. {stage['topic']} · səviyyə {stage['unit']}"
        if unlocked:
            body += f'<a class="{cls}" href="/stage/{stage["number"]}">{label}</a>'
        else:
            body += f'<span class="{cls}">{label} 🔒</span>'
    body += "</div>"
    return page("Öyrənmə yolun", body, user)


@app.get("/stage/<int:number>")
def stage(number):
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if not 1 <= number <= 100 or number > user["unlocked_stage"]:
        flash("Bu mərhələ hələ bağlıdır.")
        return redirect(url_for("dashboard"))
    topic = STAGES[number - 1]["topic"]
    words = BANKS[topic]
    # Testdə çıxacaq 10 sözü öncө öyrənmə kartlarında göstərir.
    body = f'<p class="muted">{topic} · Mərhələ {number} · əvvəl sözləri öyrən</p>'
    body += '<div class="grid">'
    for az, en, icon in words:
        body += (
            f'<article class="card"><div class="word">{icon}</div>'
            f'<h2>{az}</h2><p><b>{en}</b></p></article>'
        )
    body += "</div><p>Bu 10 söz testdə çıxacaq.</p>"
    body += f'<a class="btn" href="/quiz/{number}/0">Testə başla</a>'
    body += f' <a href="/dashboard">Lobbiyə dön</a>'
    return page("Əvvəl öyrən", body, user)


@app.get("/quiz/<int:number>/<int:q>")
def quiz(number, q):
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if not 1 <= number <= 100 or number > user["unlocked_stage"] or not 0 <= q < 10:
        return redirect(url_for("dashboard"))
    topic = STAGES[number - 1]["topic"]
    words = BANKS[topic]
    az, answer, icon = words[q]
    choices = [answer, words[(q + 1) % 10][1], words[(q + 2) % 10][1]]
    body = f"""
    <p class="muted">Mərhələ {number} · Sual {q+1} / 10</p>
    <div class="word"> {icon} </div>
    <h2>“{az}” ingilis dilində necə deyilir?</h2>
    <form method="post" action="/answer/{number}/{q}">
      {"".join(f'<button class="stage" name="answer" value="{c}">{c}</button>' for c in choices)}
    </form>
    <p class="muted">Cavabı seçəndən sonra növbəti sual açılır.</p>
    """
    return page("Test", body, user)


@app.post("/answer/<int:number>/<int:q>")
def answer(number, q):
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if not 1 <= number <= 100 or number > user["unlocked_stage"] or not 0 <= q < 10:
        return redirect(url_for("dashboard"))
    topic = STAGES[number - 1]["topic"]
    words = BANKS[topic]
    az, correct, _ = words[q]
    selected = request.form.get("answer", "")
    result_key = f"quiz_{number}"
    results = session.get(result_key, [])
    is_correct = selected == correct
    results.append({
        "az": az, "chosen": selected,
        "correct_answer": correct, "ok": is_correct
    })
    session[result_key] = results
    if is_correct:
        with db() as conn:
            conn.execute("UPDATE users SET score=score+10 WHERE id=%s", (user["id"],))
    if q < 9:
        return redirect(url_for("quiz", number=number, q=q + 1))
    correct_count = sum(1 for item in results if item["ok"])
    passed = correct_count >= 7
    with db() as conn:
        if passed:
            today = datetime.now(BAKU).date()
            row = conn.execute(
                "SELECT streak,last_practice FROM users WHERE id=%s",
                (user["id"],)
            ).fetchone()
            if row["last_practice"] == today:
                new_streak = row["streak"]
            elif row["last_practice"] == today - timedelta(days=1):
                new_streak = row["streak"] + 1
            else:
                new_streak = 1
            conn.execute("""
                UPDATE users
                SET unlocked_stage=GREATEST(unlocked_stage,%s),
                    streak=%s,last_practice=%s
                WHERE id=%s
            """, (min(number + 1, 100), new_streak, today, user["id"]))
    session[f"result_{number}"] = results
    session.pop(result_key, None)
    return redirect(url_for("result", number=number))


@app.get("/result/<int:number>")
def result(number):
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    results = session.get(f"result_{number}", [])
    correct_count = sum(1 for item in results if item["ok"])
    body = f"""
    <h2>{correct_count} / 10 düzgün cavab</h2>
    <p>{"Mərhələ keçildi! Növbəti mərhələ açıldı." if correct_count >= 7 else "7 düzgün cavab lazımdır. Təkrar yoxla."}</p>
    """
    for i, item in enumerate(results, 1):
        cls = "good" if item["ok"] else "bad"
        body += (
            f'<div class="card {cls}">{i}. {item["az"]} — '
            f'sənin cavabın: {item["chosen"]}'
        )
        if not item["ok"]:
            body += f' · düzgün cavab: {item["correct_answer"]}'
        body += "</div>"
    body += f'<a class="btn" href="/stage/{number}">Təkrar et</a> '
    if correct_count >= 7 and number < 100:
        body += f'<a class="btn" href="/stage/{number+1}">Növbəti mərhələ</a> '
    body += '<a href="/dashboard">Lobbiyə dön</a>'
    return page("Mərhələ nəticəsi", body, user)


@app.get("/leaderboard")
def leaderboard():
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    with db() as conn:
        rows = conn.execute("""
            SELECT nickname, score, unlocked_stage
            FROM users ORDER BY score DESC, nickname ASC LIMIT 100
        """).fetchall()
    body = "<p>İstifadəçilər xallarına görə sıralanıb.</p>"
    for place, row in enumerate(rows, 1):
        body += (
            f'<div class="row"><span>{place}. {row["nickname"]}</span>'
            f'<span>{row["unlocked_stage"]-1}/100 mərhələ · '
            f'⭐ {row["score"]}</span></div>'
        )
    return page("Reytinq", body, user)


@app.route("/profile", methods=["GET", "POST"])
def profile():
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if request.method == "POST":
        nickname = request.form.get("nickname", "").strip()
        try:
            age = int(request.form.get("age", "0"))
        except ValueError:
            age = 0
        if not nickname or not 6 <= age <= 120:
            flash("Ləqəb və 6+ yaş daxil et.")
            return redirect(url_for("profile"))
        try:
            with db() as conn:
                conn.execute(
                    "UPDATE users SET nickname=%s,age=%s WHERE id=%s",
                    (nickname, age, user["id"])
                )
            flash("Profil yadda saxlandı.")
        except psycopg.errors.UniqueViolation:
            flash("Bu ləqəb artıq istifadə olunur.")
        return redirect(url_for("profile"))
    body = f"""
    <form method="post">
      <label>Ləqəb</label><input name="nickname" value="{user['nickname']}" maxlength="24" required>
      <label>Yaş</label><input name="age" type="number" min="6" max="120" value="{user['age']}" required>
      <button>Yadda saxla</button>
    </form>
    <h2>Hesabı sil</h2>
    <p>Hesab, xallar və mərhələ irəliləyişi Neon bazasından silinəcək.</p>
    <form method="post" action="/delete">
      <label>Təsdiq üçün 8 rəqəmli kodu yaz</label>
      <input name="code" type="password" inputmode="numeric" maxlength="8" required>
      <button>Hesabı sil</button>
    </form>
    <p><a href="/friends">Dostlar</a></p>
    """
    return page("Profil", body, user)


@app.post("/delete")
def delete_account():
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    code = request.form.get("code", "")
    with db() as conn:
        saved = conn.execute(
            "SELECT code_hash FROM users WHERE id=%s", (user["id"],)
        ).fetchone()
        if not saved or not check_password_hash(saved["code_hash"], code):
            flash("Kod uyğun gəlmədi; hesab silinmədi.")
            return redirect(url_for("profile"))
        conn.execute("DELETE FROM users WHERE id=%s", (user["id"],))
    session.clear()
    flash("Hesab silindi.")
    return redirect(url_for("home"))


@app.route("/friends", methods=["GET", "POST"])
def friends():
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if request.method == "POST":
        nickname = request.form.get("nickname", "").strip()
        with db() as conn:
            target = conn.execute(
                "SELECT id FROM users WHERE LOWER(nickname)=LOWER(%s)",
                (nickname,)
            ).fetchone()
            if not target or target["id"] == user["id"]:
                flash("Belə istifadəçi tapılmadı.")
            else:
                conn.execute("""
                    INSERT INTO friendships(requester_id,target_id,status)
                    VALUES (%s,%s,'pending')
                    ON CONFLICT (requester_id,target_id) DO NOTHING
                """, (user["id"], target["id"]))
                flash("Dostluq sorğusu göndərildi.")
        return redirect(url_for("friends"))
    with db() as conn:
        incoming = conn.execute("""
            SELECT f.requester_id,u.nickname
            FROM friendships f JOIN users u ON u.id=f.requester_id
            WHERE f.target_id=%s AND f.status='pending'
        """, (user["id"],)).fetchall()
        accepted = conn.execute("""
            SELECT u.nickname FROM friendships f
            JOIN users u ON u.id=CASE
              WHEN f.requester_id=%s THEN f.target_id ELSE f.requester_id END
            WHERE (f.requester_id=%s OR f.target_id=%s) AND f.status='accepted'
        """, (user["id"], user["id"], user["id"])).fetchall()
    body = """
    <form method="post">
      <label>Dostunun ləqəbi</label><input name="nickname" maxlength="24" required>
      <button>Sorğu göndər</button>
    </form><h2>Dostların</h2>
    """
    body += "".join(f'<div class="row">{r["nickname"]}</div>' for r in accepted)
    body += "<h2>Gələn sorğular</h2>"
    for r in incoming:
        body += f"""
        <form class="row" method="post" action="/friends/accept/{r['requester_id']}">
          <span>{r['nickname']}</span><button>Qəbul et</button>
        </form>"""
    return page("Dostlar", body, user)


@app.post("/friends/accept/<int:requester_id>")
def accept_friend(requester_id):
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    with db() as conn:
        conn.execute("""
            UPDATE friendships SET status='accepted'
            WHERE requester_id=%s AND target_id=%s AND status='pending'
        """, (requester_id, user["id"]))
    return redirect(url_for("friends"))


@app.route("/schedule", methods=["GET", "POST"])
def schedule():
    user = require_user()
    if not user:
        return redirect(url_for("home"))
    if request.method == "POST":
        time_value = request.form.get("time", "18:00")
        minutes = int(request.form.get("minutes", "15"))
        days = [int(x) for x in request.form.getlist("days") if x.isdigit()]
        with db() as conn:
            conn.execute("""
                UPDATE users
                SET reminder_time=%s, reminder_minutes=%s, reminder_days=%s::jsonb
                WHERE id=%s
            """, (time_value, minutes, json.dumps(days), user["id"]))
        return redirect(url_for("schedule"))
    days = user["reminder_days"] or [1, 2, 3, 4, 5, 6, 0]
    labels = [("B.e.",1),("Ç.a.",2),("Ç.",3),("C.a.",4),("C.",5),("Ş.",6),("B.",0)]
    options = "".join(
        f'<label><input style="width:auto" type="checkbox" name="days" value="{n}" '
        f'{"checked" if n in days else ""}>{label}</label> &nbsp;'
        for label, n in labels
    )
    body = f"""
    <form method="post" id="schedule">
      <label>Saat</label><input type="time" name="time"
        value="{user['reminder_time'] or '18:00'}" required>
      <label>Gündəlik dərs müddəti</label>
      <select name="minutes">
        {''.join(f'<option value="{n}" {"selected" if user["reminder_minutes"]==n else ""}>{n} dəqiqə</option>' for n in [10,15,20,30,45,60])}
      </select><p>Günlər:</p>{options}<p><button>Yadda saxla</button>
      <button type="button" onclick="notifyOn()">Bildirişə icazə ver</button></p>
    </form>
    <p class="muted">Xatırlatma bu brauzer açıq olduqda işləyir. Brauzer bağlıkən və başqa cihazda bildiriş üçün ayrıca push xidməti qurmaq lazımdır.</p>
    """
    reminder = {
        "time": str(user["reminder_time"] or "18:00")[:5],
        "days": days,
        "minutes": user["reminder_minutes"],
    }
    script = f"""
    <script>
      const reminder={json.dumps(reminder)};
      async function notifyOn(){{
        if(!("Notification" in window)){{alert("Bu brauzer bildirişləri dəstəkləmir.");return}}
        const p=await Notification.requestPermission();
        alert(p==="granted"?"Bildiriş aktivdir.":"Bildiriş icazəsi verilmədi.");
      }}
      setInterval(()=>{{
        const d=new Date(),day=d.getDay(),t=d.toTimeString().slice(0,5);
        const key="lingo-notified-"+d.toISOString().slice(0,10);
        if(reminder.days.includes(day)&&t===reminder.time&&
           Notification.permission==="granted"&&!localStorage.getItem(key)){{
          new Notification("Lingo vaxtıdır!",{{body:`${{reminder.minutes}} dəqiqəlik dərsinə başla.`}});
          localStorage.setItem(key,"1");
        }}
      }},30000);
    </script>
    """
    return page("Gündəlik dərs planı", body, user, script)


if __name__ == "__main__":
    init_db()
    # Hostinqdə PORT mühit dəyişənindən götürülür.
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
