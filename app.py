import os
import re
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# ==========================================
# 1. TƏTBİQ VƏ TƏHLÜKƏSİZLİK KONFİQURASİYASI
# ==========================================
app = Flask(__name__)

# Təhlükəsiz gizli açar (İstehsalatda mühit dəyişənindən götürülməlidir)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lingo_secure.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Kuki Təhlükəsizliyi (Session Hijacking & CSRF qoruması)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

db = SQLAlchemy(app)

# Brute-Force və DDoS qoruması (Rate Limiting)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "60 per hour"],
    storage_uri="memory://"
)

# ==========================================
# 2. HTTP TƏHLÜKƏSİZLİK BAŞLIQLARI (HEADERS)
# ==========================================
@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response

# ==========================================
# 3. VERİLƏNLƏR BAZASI MODELLƏRİ (SQLi Qorumalı)
# ==========================================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    xp = db.Column(db.Integer, default=0)
    streak = db.Column(db.Integer, default=1)
    hearts = db.Column(db.Integer, default=5)
    gems = db.Column(db.Integer, default=100)
    selected_lang = db.Column(db.String(10), default='en')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256:600000')

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# ==========================================
# 4. 50 DİL VƏ DƏRS BAZASI
# ==========================================
LANGUAGES_50 = [
    {"code": "en", "name": "İngilis dili", "flag": "🇬🇧", "hello": "Hello", "thanks": "Thank you", "water": "Water"},
    {"code": "tr", "name": "Türk dili", "flag": "🇹🇷", "hello": "Merhaba", "thanks": "Teşekkür ederim", "water": "Su"},
    {"code": "ru", "name": "Rus dili", "flag": "🇷🇺", "hello": "Привет", "thanks": "Спасибо", "water": "Вода"},
    {"code": "de", "name": "Alman dili", "flag": "🇩🇪", "hello": "Hallo", "thanks": "Danke", "water": "Wasser"},
    {"code": "fr", "name": "Fransız dili", "flag": "🇫🇷", "hello": "Bonjour", "thanks": "Merci", "water": "Eau"},
    {"code": "es", "name": "İspan dili", "flag": "🇪🇸", "hello": "Hola", "thanks": "Gracias", "water": "Agua"},
    {"code": "it", "name": "İtalyan dili", "flag": "🇮🇹", "hello": "Ciao", "thanks": "Grazie", "water": "Acqua"},
    {"code": "ar", "name": "Ərəb dili", "flag": "🇸🇦", "hello": "مرحبا", "thanks": "شكرا", "water": "ماء"},
    {"code": "ja", "name": "Yapon dili", "flag": "🇯🇵", "hello": "こんにちは", "thanks": "ありがとう", "water": "水"},
    {"code": "ko", "name": "Koreya dili", "flag": "🇰🇷", "hello": "안녕하세요", "thanks": "감사합니다", "water": "물"},
    {"code": "zh", "name": "Çin dili", "flag": "🇨🇳", "hello": "你好", "thanks": "谢谢", "water": "水"},
    {"code": "pt", "name": "Portuqal dili", "flag": "🇵🇹", "hello": "Olá", "thanks": "Obrigado", "water": "Água"},
    {"code": "hi", "name": "Hind dili", "flag": "🇮🇳", "hello": "नमस्ते", "thanks": "धन्यवाद", "water": "पानी"},
    {"code": "fa", "name": "Fars dili", "flag": "🇮🇷", "hello": "سلام", "thanks": "ممنون", "water": "آب"},
    {"code": "ka", "name": "Gürcü dili", "flag": "🇬🇪", "hello": "გამარჯობა", "thanks": "მადლობა", "water": "წყალი"},
    {"code": "uk", "name": "Ukrayna dili", "flag": "🇺🇦", "hello": "Привіт", "thanks": "Дякую", "water": "Вода"},
    {"code": "pl", "name": "Polyak dili", "flag": "🇵🇱", "hello": "Cześć", "thanks": "Dziękuję", "water": "Woda"},
    {"code": "nl", "name": "Holland dili", "flag": "🇳🇱", "hello": "Hallo", "thanks": "Dank je", "water": "Water"},
    {"code": "sv", "name": "İsveç dili", "flag": "🇸🇪", "hello": "Hej", "thanks": "Tack", "water": "Vatten"},
    {"code": "no", "name": "Norveç dili", "flag": "🇳🇴", "hello": "Hei", "thanks": "Takk", "water": "Vann"},
    {"code": "da", "name": "Danimarka dili", "flag": "🇩🇰", "hello": "Hej", "thanks": "Tak", "water": "Vand"},
    {"code": "fi", "name": "Fin dili", "flag": "🇫🇮", "hello": "Hei", "thanks": "Kiitos", "water": "Vesi"},
    {"code": "el", "name": "Yunan dili", "flag": "🇬🇷", "hello": "Γεια σου", "thanks": "Ευχαριστώ", "water": "Νερό"},
    {"code": "he", "name": "İvrit dili", "flag": "🇮🇱", "hello": "שלום", "thanks": "תודה", "water": "מים"},
    {"code": "cs", "name": "Çex dili", "flag": "🇨🇿", "hello": "Ahoj", "thanks": "Děkuji", "water": "Voda"},
    {"code": "hu", "name": "Macar dili", "flag": "🇭🇺", "hello": "Szia", "thanks": "Köszönöm", "water": "Víz"},
    {"code": "ro", "name": "Rumın dili", "flag": "🇷🇴", "hello": "Salut", "thanks": "Mulțumesc", "water": "Apă"},
    {"code": "bg", "name": "Bolqar dili", "flag": "🇧🇬", "hello": "Здравей", "thanks": "Благодаря", "water": "Вода"},
    {"code": "sr", "name": "Serb dili", "flag": "🇷🇸", "hello": "Здраво", "thanks": "Хвала", "water": "Вода"},
    {"code": "hr", "name": "Xorvat dili", "flag": "🇭🇷", "hello": "Bok", "thanks": "Hvala", "water": "Voda"},
    {"code": "sk", "name": "Slovak dili", "flag": "🇸🇰", "hello": "Ahoj", "thanks": "Ďakujem", "water": "Voda"},
    {"code": "sl", "name": "Sloven dili", "flag": "🇸🇮", "hello": "Živjo", "thanks": "Hvala", "water": "Voda"},
    {"code": "et", "name": "Eston dili", "flag": "🇪🇪", "hello": "Tere", "thanks": "Aitäh", "water": "Vesi"},
    {"code": "lv", "name": "Latış dili", "flag": "🇱🇻", "hello": "Sveiki", "thanks": "Paldies", "water": "Ūdens"},
    {"code": "lt", "name": "Litva dili", "flag": "🇱🇹", "hello": "Labas", "thanks": "Ačiū", "water": "Vanduo"},
    {"code": "kk", "name": "Qazax dili", "flag": "🇰🇿", "hello": "Сәлем", "thanks": "Рақмет", "water": "Су"},
    {"code": "uz", "name": "Özbək dili", "flag": "🇺🇿", "hello": "Salom", "thanks": "Rahmat", "water": "Suv"},
    {"code": "ky", "name": "Qırğız dili", "flag": "🇰🇬", "hello": "Салам", "thanks": "Рахмат", "water": "Суу"},
    {"code": "tk", "name": "Türkmən dili", "flag": "🇹🇲", "hello": "Salam", "thanks": "Sag bol", "water": "Suw"},
    {"code": "id", "name": "İndoneziya dili", "flag": "🇮🇩", "hello": "Halo", "thanks": "Terima kasih", "water": "Air"},
    {"code": "ms", "name": "Malay dili", "flag": "🇲🇾", "hello": "Hai", "thanks": "Terima kasih", "water": "Air"},
    {"code": "vi", "name": "Vyetnam dili", "flag": "🇻🇳", "hello": "Xin chào", "thanks": "Cảm ơn", "water": "Nước"},
    {"code": "th", "name": "Tay dili", "flag": "🇹🇭", "hello": "สวัสดี", "thanks": "ขอบคุณ", "water": "น้ำ"},
    {"code": "tl", "name": "Taqaloq dili", "flag": "🇵🇭", "hello": "Kumusta", "thanks": "Salamat", "water": "Tubig"},
    {"code": "bn", "name": "Benqal dili", "flag": "🇧🇩", "hello": "হ্যালো", "thanks": "ধন্যবাদ", "water": "জল"},
    {"code": "ur", "name": "Urdu dili", "flag": "🇵🇰", "hello": "سلام", "thanks": "شکریہ", "water": "پانی"},
    {"code": "sw", "name": "Suahili dili", "flag": "🇰🇪", "hello": "Jambo", "thanks": "Asante", "water": "Maji"},
    {"code": "af", "name": "Afrikaans dili", "flag": "🇿🇦", "hello": "Hallo", "thanks": "Dankie", "water": "Water"},
    {"code": "is", "name": "İsland dili", "flag": "🇮🇸", "hello": "Halló", "thanks": "Takk", "water": "Vatn"},
    {"code": "ga", "name": "İrland dili", "flag": "🇮🇪", "hello": "Dia duit", "thanks": "Go raibh maith agat", "water": "Uisce"}
]

LANG_DICT = {lang['code']: lang for lang in LANGUAGES_50}

# ==========================================
# 5. KÖMƏKÇİ FUNKSİYALAR VƏ VALİDASİYA
# ==========================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth_page'))
        return f(*args, **kwargs)
    return decorated_function

def is_strong_password(password):
    # Minimum 8 simvol, 1 böyük hərf, 1 kiçik hərf, 1 rəqəm
    if len(password) < 8:
        return False
    if not re.search(r"[A-Z]", password) or not re.search(r"[a-z]", password) or not re.search(r"[0-9]", password):
        return False
    return True

def sanitize_input(text):
    return re.sub(r'[<>"\']', '', text.strip())

# ==========================================
# 6. FRONTEND DİZAYN (DUOLINGO ÜSLUBUNDA)
# ==========================================
AUTH_HTML = """
<!DOCTYPE html>
<html lang="az">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Lingo - 50 Dildə Öyrən!</title>
    <link href="https://fonts.googleapis.com/css2?family=Nunito:wght@600;700;800;900&display=swap" rel="stylesheet">
    <style>
        :root {
            --green: #58cc02; --green-dark: #46a302;
            --blue: #1cb0f6; --blue-dark: #1899d6;
            --text: #3c3c3c; --border: #e5e5e5; --bg: #ffffff;
        }
        * { box-sizing: border-box; font-family: 'Nunito', sans-serif; margin: 0; padding: 0; }
        body { background: #f7f7f7; display: flex; justify-content: center; align-items: center; min-height: 100vh; color: var(--text); }
        .card { background: var(--bg); border: 2px solid var(--border); border-radius: 20px; padding: 40px; width: 100%; max-width: 420px; text-align: center; box-shadow: 0 8px 0 var(--border); }
        .logo { font-size: 42px; font-weight: 900; color: var(--green); margin-bottom: 10px; letter-spacing: -1px; }
        .subtitle { color: #777; font-weight: 700; margin-bottom: 25px; font-size: 15px; }
        input { width: 100%; padding: 14px 16px; margin-bottom: 14px; border: 2px solid var(--border); border-radius: 14px; font-size: 16px; font-weight: 700; background: #f7f7f7; outline: none; transition: 0.2s; }
        input:focus { border-color: var(--blue); background: #fff; }
        .btn { width: 100%; padding: 15px; border: none; border-radius: 16px; font-size: 16px; font-weight: 800; color: #fff; background: var(--green); box-shadow: 0 5px 0 var(--green-dark); cursor: pointer; text-transform: uppercase; letter-spacing: 1px; transition: 0.1s; }
        .btn:active { transform: translateY(4px); box-shadow: 0 1px 0 var(--green-dark); }
        .switch { margin-top: 20px; font-weight: 700; color: var(--blue); cursor: pointer; }
        .alert { background: #ffdfe0; color: #ea2b2b; padding: 12px; border-radius: 12px; font-weight: 700; margin-bottom: 15px; font-size: 14px; display: none; }
        .shield { margin-top: 20px; font-size: 12px; color: #afafaf; font-weight: 700; }
    </style>
</head>
<body>
    <div class="card">
        <div class="logo">🦉 Lingo</div>
        <div class="subtitle" id="form-title">50 dili pulsuz və təhlükəsiz öyrən!</div>
        <div class="alert" id="alert-box"></div>
        
        <form id="auth-form">
            <input type="text" id="username" placeholder="İstifadəçi adı" required>
            <input type="email" id="email" placeholder="E-poçt ünvanı" style="display:none;">
            <input type="password" id="password" placeholder="Şifrə (Min. 8 simvol, Böyük hərf, Rəqəm)" required>
            <button type="submit" class="btn" id="submit-btn">DAXİL OL</button>
        </form>
        
        <div class="switch" onclick="toggleMode()" id="switch-text">Hesabın yoxdur? Qeydiyyatdan keç</div>
        <div class="shield">🛡️ PBKDF2-SHA256 & Anti-BruteForce ilə qorunur</div>
    </div>

    <script>
        let isLogin = true;
        function toggleMode() {
            isLogin = !isLogin;
            document.getElementById('email').style.display = isLogin ? 'none' : 'block';
            document.getElementById('email').required = !isLogin;
            document.getElementById('submit-btn').innerText = isLogin ? 'DAXİL OL' : 'HESAB YARAT';
            document.getElementById('switch-text').innerText = isLogin ? 'Hesabın yoxdur? Qeydiyyatdan keç' : 'Artıq hesabın var? Daxil ol';
            document.getElementById('alert-box').style.display = 'none';
        }

        document.getElementById('auth-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const endpoint = isLogin ? '/api/login' : '/api/register';
            const payload = {
                username: document.getElementById('username').value,
                email: document.getElementById('email').value,
                password: document.getElementById('password').value
            };

            const res = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            if (data.success) {
                window.location.href = '/';
            } else {
                const alertBox = document.getElementById('alert-box');
                alertBox.innerText = data.message;
                alertBox.style.display = 'block';
            }
        });
    </script>
</body>
</html>
"""

APP_HTML = """
<!DOCTYPE html>
<html lang="az">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Lingo - Ana Səhifə</title>
    <link href="https://fonts.googleapis.com/css2?family=Nunito:wght@600;700;800;900&display=swap" rel="stylesheet">
    <style>
        :root {
            --green: #58cc02; --green-dark: #46a302;
            --blue: #1cb0f6; --blue-dark: #1899d6;
            --red: #ff4b4b; --orange: #ff9600;
            --border: #e5e5e5; --text: #3c3c3c;
        }
        * { box-sizing: border-box; font-family: 'Nunito', sans-serif; margin: 0; padding: 0; }
        body { background: #fff; color: var(--text); display: flex; min-height: 100vh; }
        
        /* Sol Menyu */
        .sidebar { width: 250px; border-right: 2px solid var(--border); padding: 25px 15px; display: flex; flex-direction: column; justify-content: space-between; position: fixed; height: 100vh; background: #fff; }
        .logo { font-size: 34px; font-weight: 900; color: var(--green); padding-left: 15px; margin-bottom: 30px; }
        .nav-item { display: flex; align-items: center; gap: 15px; padding: 14px 18px; border-radius: 14px; font-weight: 800; font-size: 16px; color: #777; cursor: pointer; margin-bottom: 8px; text-transform: uppercase; transition: 0.2s; }
        .nav-item:hover, .nav-item.active { background: #ddf4ff; color: var(--blue); border: 2px solid #84d8ff; }
        .logout-btn { color: var(--red); border: 2px solid transparent; }
        .logout-btn:hover { background: #ffdfe0; border-color: #ffb2b2; color: var(--red); }

        /* Əsas Sahə */
        .main { margin-left: 250px; flex: 1; padding: 25px 40px; max-width: 1100px; }
        
        /* Üst Statistika Paneli */
        .top-bar { display: flex; justify-content: space-between; align-items: center; padding-bottom: 20px; border-bottom: 2px solid var(--border); margin-bottom: 30px; flex-wrap: wrap; gap: 15px; }
        .lang-selector-btn { display: flex; align-items: center; gap: 10px; padding: 10px 18px; border: 2px solid var(--border); border-radius: 14px; font-weight: 800; cursor: pointer; background: #fff; box-shadow: 0 3px 0 var(--border); }
        .stats { display: flex; gap: 25px; font-weight: 900; font-size: 18px; }
        .stat-item { display: flex; align-items: center; gap: 6px; }

        /* Dərs Yolu (Learning Path) */
        .unit-banner { background: var(--green); color: #fff; padding: 22px 28px; border-radius: 18px; margin-bottom: 40px; box-shadow: 0 6px 0 var(--green-dark); display: flex; justify-content: space-between; align-items: center; }
        .path-container { display: flex; flex-direction: column; align-items: center; gap: 30px; padding: 20px 0; }
        .lesson-node { width: 80px; height: 80px; border-radius: 50%; background: var(--green); box-shadow: 0 7px 0 var(--green-dark); display: flex; justify-content: center; align-items: center; font-size: 34px; color: #fff; cursor: pointer; transition: 0.1s; position: relative; }
        .lesson-node:active { transform: translateY(5px); box-shadow: 0 2px 0 var(--green-dark); }
        .lesson-node:nth-child(2) { transform: translateX(-45px); }
        .lesson-node:nth-child(3) { transform: translateX(45px); }
        .lesson-node.locked { background: #e5e5e5; box-shadow: 0 7px 0 #afafaf; color: #afafaf; }

        /* 50 Dil Modalı */
        .modal { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.5); justify-content: center; align-items: center; z-index: 1000; padding: 20px; }
        .modal-content { background: #fff; border-radius: 20px; width: 100%; max-width: 750px; max-height: 85vh; overflow-y: auto; padding: 30px; }
        .lang-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 12px; margin-top: 20px; }
        .lang-card { border: 2px solid var(--border); border-radius: 14px; padding: 14px; text-align: center; cursor: pointer; font-weight: 800; transition: 0.15s; box-shadow: 0 3px 0 var(--border); }
        .lang-card:hover { border-color: var(--blue); background: #f0faff; }
        .lang-card.selected { border-color: var(--green); background: #e9ffdb; }

        /* İnteraktiv Dərs Ekranı */
        .quiz-box { text-align: center; padding: 20px; }
        .options-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin: 30px 0; }
        .opt-btn { padding: 18px; border: 2px solid var(--border); border-radius: 16px; background: #fff; font-size: 18px; font-weight: 800; cursor: pointer; box-shadow: 0 4px 0 var(--border); }
        .opt-btn:hover { background: #f7f7f7; }
        .opt-btn.selected { border-color: var(--blue); background: #ddf4ff; color: var(--blue); }
        .check-btn { width: 100%; padding: 16px; border: none; border-radius: 16px; background: var(--green); color: #fff; font-weight: 900; font-size: 18px; box-shadow: 0 5px 0 var(--green-dark); cursor: pointer; }

        @media (max-width: 768px) {
            .sidebar { width: 100%; height: auto; position: static; flex-direction: row; padding: 10px; border-right: none; border-bottom: 2px solid var(--border); }
            .logo { margin: 0; font-size: 24px; }
            .main { margin-left: 0; padding: 20px; }
            .options-grid { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>

    <!-- Sol Menyu -->
    <div class="sidebar">
        <div>
            <div class="logo">🦉 Lingo</div>
            <div class="nav-item active" onclick="closeAllModals()">🏠 Öyrən</div>
            <div class="nav-item" onclick="openLangModal()">🌍 50 Dil Seçimi</div>
            <div class="nav-item" onclick="alert('Təhlükəsizlik Statusu: Aktiv! Şifrəniz PBKDF2-SHA256 ilə qorunur.')">🛡️ Təhlükəsizlik</div>
        </div>
        <a href="/logout" style="text-decoration:none;">
            <div class="nav-item logout-btn">🚪 Çıxış ({{ user.username }})</div>
        </a>
    </div>

    <!-- Əsas Məzmun -->
    <div class="main">
        <div class="top-bar">
            <div class="lang-selector-btn" onclick="openLangModal()">
                <span style="font-size:24px;">{{ current_lang.flag }}</span>
                <span>{{ current_lang.name }} (Dəyiş)</span>
            </div>

            <div class="stats">
                <div class="stat-item" style="color: var(--orange);">🔥 <span id="streak-val">{{ user.streak }}</span></div>
                <div class="stat-item" style="color: var(--blue);">💎 <span id="gems-val">{{ user.gems }}</span></div>
                <div class="stat-item" style="color: var(--red);">❤️ <span id="hearts-val">{{ user.hearts }}</span></div>
                <div class="stat-item" style="color: var(--green);">⚡ <span id="xp-val">{{ user.xp }}</span> XP</div>
            </div>
        </div>

        <!-- Bölmə Başlığı -->
        <div class="unit-banner">
            <div>
                <div style="font-size:14px; opacity:0.9; font-weight:800;">BÖLMƏ 1</div>
                <h2 style="font-size:24px; font-weight:900;">{{ current_lang.name }}: Əsas İfadələr</h2>
            </div>
            <div style="font-size:40px;">🎯</div>
        </div>

        <!-- Dərs Dairələri -->
        <div class="path-container">
            <div class="lesson-node" onclick="startLesson(1)" title="Dərs 1: Salamlaşma">⭐</div>
            <div class="lesson-node" onclick="startLesson(2)" title="Dərs 2: Nəzakət sözləri">📖</div>
            <div class="lesson-node" onclick="startLesson(3)" title="Dərs 3: Gündəlik sözlər">🏆</div>
            <div class="lesson-node locked" onclick="alert('Bu dərsi açmaq üçün əvvəlki dərsləri tamamlayın!')">🔒</div>
        </div>
    </div>

    <!-- 50 Dil Seçimi Modalı -->
    <div class="modal" id="lang-modal">
        <div class="modal-content">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <h2>🌍 Öyrənmək İstədiyin Dili Seç (50 Dil)</h2>
                <button onclick="closeAllModals()" style="border:none; background:none; font-size:24px; cursor:pointer; font-weight:900;">✖</button>
            </div>
            <input type="text" id="lang-search" onkeyup="filterLangs()" placeholder="Dil axtar (məs: Yapon, Alman, Türk)..." style="width:100%; padding:12px; margin-top:15px; border:2px solid #e5e5e5; border-radius:12px; font-weight:700;">
            <div class="lang-grid" id="lang-grid">
                {% for lang in languages %}
                <div class="lang-card {% if lang.code == current_lang.code %}selected{% endif %}" onclick="selectLanguage('{{ lang.code }}')">
                    <div style="font-size:32px; margin-bottom:5px;">{{ lang.flag }}</div>
                    <div>{{ lang.name }}</div>
                </div>
                {% endfor %}
            </div>
        </div>
    </div>

    <!-- İnteraktiv Dərs Modalı -->
    <div class="modal" id="lesson-modal">
        <div class="modal-content quiz-box">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px;">
                <span style="font-weight:900; color:var(--green);">DƏRS TAPŞIRIĞI (+15 XP)</span>
                <button onclick="closeAllModals()" style="border:none; background:none; font-size:22px; cursor:pointer;">✖</button>
            </div>
            <h2 id="question-text" style="font-size:24px; margin-bottom:10px;"></h2>
            <p style="color:#777; font-weight:700;">Düzgün tərcüməni seçin:</p>
            <div class="options-grid" id="options-container"></div>
            <div id="feedback-msg" style="font-weight:900; font-size:18px; margin-bottom:15px;"></div>
            <button class="check-btn" onclick="checkAnswer()">YOXLAMAQ</button>
        </div>
    </div>

    <script>
        const currentLangData = {{ current_lang | tojson }};
        let selectedOption = null;
        let correctAnswer = "";

        function openLangModal() { document.getElementById('lang-modal').style.display = 'flex'; }
        function closeAllModals() {
            document.getElementById('lang-modal').style.display = 'none';
            document.getElementById('lesson-modal').style.display = 'none';
        }

        function filterLangs() {
            const q = document.getElementById('lang-search').value.toLowerCase();
            document.querySelectorAll('.lang-card').forEach(card => {
                card.style.display = card.innerText.toLowerCase().includes(q) ? 'block' : 'none';
            });
        }

        async function selectLanguage(code) {
            const res = await fetch('/api/select-language', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: code })
            });
            if (res.ok) window.location.reload();
        }

        function startLesson(level) {
            selectedOption = null;
            document.getElementById('feedback-msg').innerText = "";
            const questions = [
                { q: `"${currentLangData.hello}" sözünün mənası nədir?`, ans: "Salam", opts: ["Salam", "Sağ ol", "Su", "Kitab"] },
                { q: `"${currentLangData.thanks}" ifadəsi nə deməkdir?`, ans: "Təşəkkür edirəm", opts: ["Bəli", "Xeyr", "Təşəkkür edirəm", "Sabahınız xeyir"] },
                { q: `"${currentLangData.water}" sözü nəyi bildirir?`, ans: "Su", opts: ["Çörək", "Su", "Ev", "Dost"] }
            ];
            const item = questions[level - 1];
            correctAnswer = item.ans;
            document.getElementById('question-text').innerText = item.q;
            
            const container = document.getElementById('options-container');
            container.innerHTML = "";
            item.opts.sort(() => Math.random() - 0.5).forEach(opt => {
                const btn = document.createElement('button');
                btn.className = 'opt-btn';
                btn.innerText = opt;
                btn.onclick = () => {
                    document.querySelectorAll('.opt-btn').forEach(b => b.classList.remove('selected'));
                    btn.classList.add('selected');
                    selectedOption = opt;
                };
                container.appendChild(btn);
            });
            document.getElementById('lesson-modal').style.display = 'flex';
        }

        async function checkAnswer() {
            if (!selectedOption) return alert("Zəhmət olmasa bir variant seçin!");
            const isCorrect = selectedOption === correctAnswer;
            const res = await fetch('/api/complete-lesson', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ correct: isCorrect })
            });
            const data = await res.json();
            const fb = document.getElementById('feedback-msg');
            if (isCorrect) {
                fb.style.color = "var(--green)";
                fb.innerText = "🎉 Əla! +15 XP və +5 Almaz qazandın!";
                document.getElementById('xp-val').innerText = data.xp;
                document.getElementById('gems-val').innerText = data.gems;
                setTimeout(closeAllModals, 1400);
            } else {
                fb.style.color = "var(--red)";
                fb.innerText = `❌ Səhvdir! Düzgün cavab: ${correctAnswer} (-1 Ürək)`;
                document.getElementById('hearts-val').innerText = data.hearts;
            }
        }
    </script>
</body>
</html>
"""

# ==========================================
# 7. BACKEND API ROUTELARI
# ==========================================
@app.route('/')
@login_required
def index():
    user = db.session.get(User, session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('auth_page'))
    current_lang = LANG_DICT.get(user.selected_lang, LANGUAGES_50[0])
    return render_template_string(APP_HTML, user=user, languages=LANGUAGES_50, current_lang=current_lang)

@app.route('/auth')
def auth_page():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return render_template_string(AUTH_HTML)

@app.route('/api/register', methods=['POST'])
@limiter.limit("5 per minute")  # Spam qeydiyyatların qarşısını alır
def register():
    data = request.get_json()
    username = sanitize_input(data.get('username', ''))
    email = sanitize_input(data.get('email', ''))
    password = data.get('password', '')

    if len(username) < 3 or len(username) > 30:
        return jsonify({"success": False, "message": "İstifadəçi adı 3-30 simvol arası olmalıdır."}), 400
    if not is_strong_password(password):
        return jsonify({"success": False, "message": "Şifrə ən az 8 simvol, 1 böyük hərf, 1 kiçik hərf və 1 rəqəmdən ibarət olmalıdır!"}), 400
    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"success": False, "message": "Bu istifadəçi adı və ya e-poçt artıq mövcuddur."}), 400

    new_user = User(username=username, email=email)
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    session.permanent = True
    session['user_id'] = new_user.id
    return jsonify({"success": True})

@app.route('/api/login', methods=['POST'])
@limiter.limit("10 per minute")  # Brute-force şifrə qırma hücumlarına qarşı limit
def login():
    data = request.get_json()
    username = sanitize_input(data.get('username', ''))
    password = data.get('password', '')

    user = User.query.filter_by(username=username).first()
    if user and user.check_password(password):
        session.permanent = True
        session['user_id'] = user.id
        return jsonify({"success": True})
    
    return jsonify({"success": False, "message": "İstifadəçi adı və ya şifrə yanlışdır!"}), 401

@app.route('/api/select-language', methods=['POST'])
@login_required
def select_language():
    data = request.get_json()
    code = data.get('code')
    if code in LANG_DICT:
        user = db.session.get(User, session['user_id'])
        user.selected_lang = code
        db.session.commit()
        return jsonify({"success": True})
    return jsonify({"success": False}), 400

@app.route('/api/complete-lesson', methods=['POST'])
@login_required
def complete_lesson():
    data = request.get_json()
    user = db.session.get(User, session['user_id'])
    if data.get('correct'):
        user.xp += 15
        user.gems += 5
    else:
        if user.hearts > 0:
            user.hearts -= 1
    db.session.commit()
    return jsonify({"xp": user.xp, "gems": user.gems, "hearts": user.hearts})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth_page'))

# ==========================================
# 8. VERİLƏNLƏR BAZASININ YARADILMASI VƏ İŞƏ SALINMASI
# ==========================================
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # İstehsalat (Production) serverində debug=False olmalıdır!
    app.run(host='0.0.0.0', port=5000, debug=False)
🚀 GitHub və Local İşə Salma Təlimatı
Kompüterində Lingo adlı qovluq yarat və içinə app.py və requirements.txt fayllarını yerləşdir.

Terminalı aç və kitabxanaları yüklə:

Bash
pip install -r requirements.txt
