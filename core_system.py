import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
import hashlib
import time
import os
import json
import urllib.request
from datetime import datetime
import pytz
from PIL import Image
import base64

# ==============================================================================
# 1. الثوابت وإعدادات الملفات وقواعد البيانات
# ==============================================================================
DB_FILE = "hospital_security_audit.db"
DAILY_EXCEL = "daily_data.xlsx"
MONTHLY_EXCEL = "monthly_data.xlsx"

CAIRO_TZ = pytz.timezone("Africa/Cairo")

MONTH_ORDER = {
    'يناير': 1, 'فبراير': 2, 'مارس': 3, 'ابريل': 4, 'أبريل': 4,
    'مايو': 5, 'يونيو': 6, 'يوليو': 7, 'اغسطس': 8, 'أغسطس': 8,
    'سبتمبر': 9, 'اكتوبر': 10, 'أكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12
}

# أعمدة البيانات اليومية المحدثة (تشمل تفريعات الأشعة الأربعة من 2027)
DAILY_COLUMNS = [
    "التاريخ", "السنة", "الشهر", "رقم_الشهر",
    # الاستقبال والطوارئ
    "مرضى_الاستقبال", "وفيات_الاستقبال", "كشك_النسا", "خروج_حسب_الطلب", "خروج_بدون_اذن", "التحويلات",
    "طوارئ_جراحة", "طوارئ_عظام",
    # المعمل
    "معمل_طوارئ_حالات", "معمل_طوارئ_فحوصات", "معمل_عيادات_حالات", "معمل_عيادات_فحوصات",
    "معمل_داخلي_حالات", "معمل_داخلي_فحوصات", "معمل_اجمالي_مترددين", "معمل_اجمالي_فحوصات",
    # العيادات الصباحية والخدمات
    "عيادة_عظام", "جبيرة", "خلع_اسنان", "غيار", "جلسات_علاج_طبيعي", "عيادات_مجمعة",
    "ولادة_طبيعية", "ولادة_قيصرية", "غسيل_كلوي",
    # العيادات المسائية
    "مسائي_باطنة", "مسائي_اطفال", "مسائي_اسنان", "مسائي_علاج_طبيعي", "مسائي_عظام",
    # قسم الأشعة التفصيلي 2027+ (داخلي / استقبال / عيادات / اقتصادي وتأمين صحي)
    "xray_داخلي", "xray_استقبال", "xray_عيادات", "xray_اقتصادي_تأمين",
    "ct_داخلي", "ct_استقبال", "ct_عيادات", "ct_اقتصادي_تأمين",
    "ايكو_داخلي", "ايكو_استقبال", "ايكو_عيادات", "ايكو_اقتصادي_تأمين",
    "دوبلر_داخلي", "دوبلر_استقبال", "دوبلر_عيادات", "دوبلر_اقتصادي_تأمين",
    "سونار_داخلي", "سونار_استقبال", "سونار_عيادات", "سونار_اقتصادي_تأمين",
    "c_arm_عمليات", "رسم_قلب_اقسام"
]

# أعمدة البيانات الشهرية المحدثة (تشمل تفريعات الأشعة من 2027)
MONTHLY_COLUMNS = [
    "السنة", "الشهر", "رقم_الشهر", "نصف_السنة",
    "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى",
    "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى", "الغسيل_إجمالى_ماكينات",
    "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى",
    "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى",
    "المعمل_حالات", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات",
    "ايكو_حالات", "دوبلر_حالات", "c_arm_حالات", "رسم_قلب_حالات",
    "العناية_عدد_الأسرة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "نسبة_إشغال_العناية",
    "المبتسرين_عدد_الحضانات", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "نسبة_إشغال_المبتسرين",
    "الأسرة_الإجمالى", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"
]

# ==============================================================================
# 2. دوال المساعدة للصور والملفات الآمنة (File Locking & Error Handling)
# ==============================================================================
def find_image_file(base_name):
    for ext in [".png", ".jpg", ".jpeg", ".webp"]:
        if os.path.exists(base_name + ext):
            return base_name + ext
    return None

def get_image_base64(path):
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

GOOGLE_SHEET_ID = "1dxuxd5DVsvOoEoG4Icq3dhB-0t5ann2ReF4xoDRd5bE"
def call_sheet_api(data: dict) -> dict:
    url = str(st.secrets.get("SCRIPT_URL", "")).strip()
    token = str(st.secrets.get("SHEET_TOKEN", "")).strip()
    if not url or not token:
        raise RuntimeError("أضف SCRIPT_URL و SHEET_TOKEN في Secrets")
    req = urllib.request.Request(url, data=json.dumps({**data, "token": token}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if res.get("status") != "success":
        raise RuntimeError(res.get("message", "رد غير معروف من السكريبت"))
    return res

@st.cache_data(ttl=60, show_spinner="⏳ جاري تحميل البيانات من Google Sheets...")
def read_all_sheets() -> dict:
    return call_sheet_api({"action": "read"})["sheets"]

def safe_read_excel(file_path, required_cols):
    """القراءة من Google Sheets فقط، حتى لا تُحفظ نسخة محلية قديمة فوق البيانات الجديدة"""
    is_daily = "daily" in file_path.lower()
    tab, key_col = ("Daily", "التاريخ") if is_daily else ("Monthly", "نصف_السنة")
    try:
        sheets = read_all_sheets()
    except Exception as e:
        return None, f"تعذرت قراءة Google Sheets: {e}"
    rows = sheets.get(tab) or next((r for r in sheets.values() if r and key_col in r[0]), None)
    if rows and len(rows) > 1:
        df = pd.DataFrame(rows[1:], columns=rows[0])
    elif os.path.exists(file_path):
        st.warning(f"ورقة {tab} غير موجودة في الشيت، والمعروض من الملف المرفق. اضغط حفظ في إدارة البيانات لإنشائها.")
        df = pd.read_excel(file_path, engine="openpyxl")
    else:
        return None, f"ورقة {tab} فارغة أو غير موجودة في الشيت."
    df = df[df[key_col].astype(str).str.strip() != ""].reset_index(drop=True)

    text_cols = {"التاريخ", "الشهر", "نصف_السنة"}
    for col in required_cols:
        if col not in df.columns:
            df[col] = 0
        if col not in text_cols:
            df[col] = df[col].astype(str).str.replace("%", "", regex=False).str.replace(",", "", regex=False).str.strip()
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df, None

def write_sheet(tab: str, df: pd.DataFrame):
    clean = df.astype(object).where(df.notna(), "")
    call_sheet_api({"action": "write", "sheet_name": tab,
                    "rows": [clean.columns.tolist()] + clean.astype(str).values.tolist()})
    read_all_sheets.clear()

def safe_write_excel(df, file_path):
    try:
        with st.spinner("⏳ جاري الحفظ..."):
            write_sheet("Daily" if "daily" in file_path.lower() else "Monthly", df)
        return True, "✅ تم الحفظ في Google Sheets."
    except Exception as e:
        return False, f"❌ لم يتم الحفظ: {e}"

# ==============================================================================
# 3. قاعدة بيانات الأمان والصلاحيات التفصيلية وسجل النشاطات (SQLite + SHA-256)
# ==============================================================================

def hash_password(password: str) -> str:
    salt = "Alsalhia_Hospital_2026_SecureSalt"
    return hashlib.sha256((salt + password.strip()).encode("utf-8")).hexdigest()

USER_COLS = ["username", "email", "password_hash", "full_name", "role", "can_pdf", "can_edit", "can_export", "is_active"]

@st.cache_resource(show_spinner=False)
def restore_users(tab: str) -> bool:
    rows = read_all_sheets().get(tab) or []
    if len(rows) > 1:
        conn = sqlite3.connect(DB_FILE)
        with conn:
            conn.execute("DELETE FROM users")
            for row in rows[1:]:
                r = dict(zip(rows[0], row))
                values = [str(r[c]) for c in USER_COLS[:5]] + [int(float(r[c] or 0)) for c in USER_COLS[5:]]
                conn.execute(f"INSERT INTO users ({','.join(USER_COLS)}) VALUES ({','.join('?' * len(USER_COLS))})", values)
        conn.close()
    return True

def users_tab() -> str:
    return st.session_state.get("users_tab", "Users_Daily")

def backup_users():
    try:
        restore_users(users_tab())  # لا نكتب فوق الشيت قبل قراءته
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql_query(f"SELECT {','.join(USER_COLS)} FROM users", conn)
        conn.close()
        write_sheet(users_tab(), df)
    except Exception as e:
        st.error(f"⚠️ لم يتم حفظ المستخدمين في الشيت: {e}")
        st.stop()

def init_security_db():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            plain_pass TEXT DEFAULT '---',
            full_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('Admin', 'Manager', 'Viewer')),
            can_pdf INTEGER DEFAULT 0,
            can_edit INTEGER DEFAULT 0,
            can_export INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1
        )
    """)

    existing_cols = [r[1] for r in cur.execute("PRAGMA table_info(users)").fetchall()]
    for col_name, col_def in [
        ("can_pdf", "INTEGER DEFAULT 0"),
        ("can_edit", "INTEGER DEFAULT 0"),
        ("can_export", "INTEGER DEFAULT 0"),
        ("plain_pass", "TEXT DEFAULT '---'")
    ]:
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_cairo TEXT NOT NULL,
            app_name TEXT NOT NULL,
            username TEXT NOT NULL,
            email TEXT NOT NULL,
            role TEXT NOT NULL,
            action_type TEXT NOT NULL,
            details TEXT,
            device_info TEXT
        )
    """)

    cur.execute("INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES (?, ?)",
                ("directorate_name", "مديرية الشؤون الصحية بالشرقية"))
    cur.execute("INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES (?, ?)",
                ("hospital_name", "مستشفى الصالحية الجديدة المركزي"))

    conn.commit()
    try:
        restore_users(users_tab())
    except Exception as e:
        st.sidebar.error(f"⚠️ تعذر تحميل المستخدمين من الشيت: {e}")

    admin_user = str(st.secrets.get("ADMIN_USERNAME", "admin")).strip()
    admin_pass = str(st.secrets.get("ADMIN_PASSWORD", "")).strip()
    admin_mail = str(st.secrets.get("ADMIN_EMAIL", "admin@gmail.com")).strip()
    if admin_pass:  # لا توجد كلمة مرور افتراضية في الكود
        cur.execute("""
            INSERT OR IGNORE INTO users (username, email, password_hash, full_name, role)
            VALUES (?, ?, ?, ?, 'Admin')
        """, (admin_user, admin_mail, hash_password(admin_pass), "مدير النظام (الأدمن)"))
        cur.execute("""
            UPDATE users SET password_hash = ?, is_active = 1, role = 'Admin', can_pdf = 1, can_edit = 1, can_export = 1
            WHERE LOWER(username) = LOWER(?)
        """, (hash_password(admin_pass), admin_user))
    cur.execute("UPDATE users SET plain_pass = '---'")

    conn.commit()
    conn.close()

def get_hospital_settings():
    init_security_db()
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute("SELECT setting_key, setting_value FROM app_settings")
    rows = dict(cur.fetchall())
    conn.close()
    return rows.get("directorate_name", "مديرية الشؤون الصحية بالشرقية"), rows.get("hospital_name", "مستشفى الصالحية الجديدة المركزي")

def update_hospital_settings(directorate: str, hospital: str):
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute("REPLACE INTO app_settings (setting_key, setting_value) VALUES (?, ?)", ("directorate_name", directorate.strip()))
    cur.execute("REPLACE INTO app_settings (setting_key, setting_value) VALUES (?, ?)", ("hospital_name", hospital.strip()))
    conn.commit()
    conn.close()

def log_audit_event(app_name: str, username: str, email: str, role: str, action_type: str, details: str = ""):
    try:
        now_cairo = datetime.now(CAIRO_TZ).strftime("%Y-%m-%d %I:%M:%S %p")
        try:
            ua = st.context.headers.get("User-Agent", "غير معروف")
            device = "هاتف محمول" if any(k in ua for k in ["Mobile", "Android", "iPhone"]) else "كمبيوتر"
        except Exception:
            device = "غير محدد"

        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO audit_log (timestamp_cairo, app_name, username, email, role, action_type, details, device_info)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (now_cairo, app_name, username, email, role, action_type, details, device))
        conn.commit()
        conn.close()
    except Exception:
        pass

@st.cache_data(ttl=3600)
def load_lottie_url(url: str):
    try:
        req = urllib.request.urlopen(url, timeout=4)
        return json.loads(req.read().decode("utf-8"))
    except Exception:
        return None

def apply_modern_ui_styles(primary_color="#0f4c81", bg_color="#f8fafc", card_bg="#ffffff", text_color="#0f172a", is_dark=False):
    scheme = "dark" if is_dark else "light"
    st.markdown(f"""
    <style>
        @import url('https://googleapis.com');

        @keyframes fadeSlideUp {{
            0% {{ opacity: 0; transform: translateY(16px); }}
            100% {{ opacity: 1; transform: translateY(0); }}
        }}

        :root, html, body, .stApp {{
            color-scheme: {scheme} !important;
            font-family: 'Cairo', sans-serif !important;
            background-color: {bg_color} !important;
            color: {text_color} !important;
        }}

        [data-testid="stAppViewContainer"] .main .block-container,
        section[data-testid="stSidebar"] > div {{
            direction: rtl;
            text-align: right;
        }}

        section[data-testid="stSidebar"][aria-expanded="false"] {{
            transform: translateX(-100%) !important;
            width: 0px !important;
            min-width: 0px !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }}
        section[data-testid="stSidebar"][aria-expanded="true"] {{
            width: 320px !important;
            max-width: 88vw !important;
            background-color: {card_bg} !important;
            z-index: 99999 !important;
        }}

        [data-testid="collapsedControl"],
        button[data-testid="stExpandSidebarButton"] {{
            background-color: {primary_color} !important;
            color: #ffffff !important;
            border-radius: 8px !important;
        }}

        .centered-header {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            padding: 12px 0 18px 0;
            margin-bottom: 16px;
            border-bottom: 2px solid {primary_color};
            animation: fadeSlideUp 0.6s ease-out;
        }}
        .centered-header img {{
            width: 110px;
            height: auto;
            margin-bottom: 8px;
            border-radius: 12px;
            background-color: #ffffff;
            padding: 6px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08);
        }}
        .logos-row {{ display: flex; gap: 22px; align-items: center; justify-content: center; flex-wrap: wrap; }}
        .centered-header img.logo-moh {{
            animation: logoIn 1s cubic-bezier(.2,1.4,.4,1) both, logoFloat 4s ease-in-out 1s infinite;
        }}
        .centered-header img.logo-hosp {{
            width: 170px; animation: photoIn 1.1s ease-out .25s both, logoGlow 4s ease-in-out 1.4s infinite;
        }}
        @keyframes logoIn {{ from {{ opacity: 0; transform: scale(.4) rotate(-25deg); }} to {{ opacity: 1; transform: none; }} }}
        @keyframes logoFloat {{ 50% {{ transform: translateY(-7px); }} }}
        @keyframes photoIn {{ from {{ opacity: 0; transform: translateX(-40px); }} to {{ opacity: 1; transform: none; }} }}
        @keyframes logoGlow {{ 50% {{ box-shadow: 0 6px 22px rgba(15,76,129,.40); transform: scale(1.03); }} }}
        @media (prefers-reduced-motion: reduce) {{ .centered-header img {{ animation: none !important; }} }}
        .centered-header h4 {{ margin: 0; color: {primary_color} !important; font-weight: 800; }}
        .centered-header h1 {{ margin: 4px 0 0 0; color: {text_color} !important; font-weight: 800; }}

        div[data-testid="metric-container"], div[data-testid="stMetric"] {{
            background-color: {card_bg} !important;
            border: 1px solid #cbd5e1 !important;
            border-right: 5px solid {primary_color} !important;
            border-radius: 12px !important;
            padding: 14px 16px !important;
            box-shadow: 0 3px 10px rgba(0,0,0,0.04) !important;
            transition: transform 0.25s ease, box-shadow 0.25s ease !important;
            animation: fadeSlideUp 0.5s ease-out both;
        }}
        div[data-testid="metric-container"]:hover, div[data-testid="stMetric"]:hover {{
            transform: translateY(-4px) !important;
            box-shadow: 0 8px 20px rgba(15, 76, 129, 0.14) !important;
        }}

        [data-testid="stMetricValue"] *, [data-testid="stMetricLabel"] *, .stMarkdown *,
        section[data-testid="stSidebar"] * {{
            color: {text_color} !important;
            -webkit-text-fill-color: {text_color} !important;
            opacity: 1 !important;
        }}

        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            flex-wrap: nowrap !important;
            overflow-x: auto !important;
            padding-bottom: 6px;
        }}
        .stTabs [data-baseweb="tab"] {{
            background-color: {card_bg} !important;
            border: 1px solid #94a3b8 !important;
            border-radius: 8px !important;
            padding: 8px 14px !important;
            white-space: nowrap !important;
            flex-shrink: 0 !important;
            transition: all 0.2s ease;
        }}
        .stTabs [data-baseweb="tab"] * {{ color: {text_color} !important; font-weight: 700 !important; }}
        .stTabs [aria-selected="true"] {{ background-color: {primary_color} !important; border-color: {primary_color} !important; }}
        .stTabs [aria-selected="true"] *, button[kind="primary"] *, [data-testid="stDownloadButton"] button * {{
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
        }}
    </style>
    """, unsafe_allow_html=True)

_light_styles = apply_modern_ui_styles

def apply_modern_ui_styles(*args, **kwargs):
    _light_styles(*args, **kwargs)
    st.markdown('<style>[role="tablist"] {flex-wrap:wrap !important;}</style>', unsafe_allow_html=True)
    if not (kwargs.get("is_dark") or (len(args) > 4 and args[4])):
        st.markdown("""<style>[data-testid="stDownloadButton"] button {background:#fff !important; border:1px solid #0f4c81 !important;}
        [data-testid="stDownloadButton"] button * {color:#090d16 !important;}</style>""", unsafe_allow_html=True)
    if kwargs.get("is_dark") or (len(args) > 4 and args[4]):
        st.markdown("""<style>
        .stApp, [data-testid="stSidebar"], [data-testid="stHeader"] {background:#0b1120 !important;}
        .stApp :is(h1,h2,h3,h4,h5,p,label,li,span,summary) {color:#f8fafc !important;}
        [data-testid="stMetric"], [data-testid="stForm"], [data-testid="stExpander"] details {background:#1e293b !important; border-color:#334155 !important;}
        [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, [data-baseweb="popover"] ul,
        .stApp input, .stApp textarea, .stApp button {background:#1e293b !important; color:#f8fafc !important; border-color:#475569 !important;}
        [data-baseweb="popover"] li {background:#1e293b !important; color:#f8fafc !important;}
        </style>""", unsafe_allow_html=True)

def render_developer_signature():
    sig_html = """
    <div style="text-align: center; padding: 10px 8px; margin-top: 14px;
        border-top: 1px solid rgba(148, 163, 184, 0.35); opacity: 0.72;
        font-family: 'Cairo', sans-serif; user-select: none;">
        <div style="font-size: 11px; color: #64748b; letter-spacing: 0.5px;">Developed & Architected by</div>
        <div style="font-size: 13px; font-weight: 800; color: #0f4c81; margin-top: 2px;">Mohamed Abdelhamid</div>
        <div style="font-size: 12px; font-weight: 700; color: #0284c7; letter-spacing: 1px;">3b7med</div>
    </div>
    """
    st.markdown(sig_html, unsafe_allow_html=True)

def header_logos() -> str:
    """شعار الوزارة وصورة المستشفى مع حركة هادئة"""
    html = ""
    for name, css, alt in (("moh_logo", "logo-moh", "شعار الوزارة"), ("hospital_icon", "logo-hosp", "المستشفى")):
        path = find_image_file(name)
        if path:
            kind = "png" if path.endswith(".png") else "jpeg"
            html += f'<img class="{css}" src="data:image/{kind};base64,{get_image_base64(path)}" alt="{alt}">'
    return f'<div class="logos-row">{html}</div>'

def render_theme_switcher():
    with st.expander("🎨 تخصيص المظهر والألوان (نهاري / ليلي / مخصص)", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        mode = c1.radio("وضع العرض:", ["نهاري (Light)", "ليلي (Dark)", "مخصص (Custom)"], horizontal=True)
        if mode == "مخصص (Custom)":
            bg = c2.color_picker("لون الخلفية", "#f8fafc")
            prim = c3.color_picker("اللون الأساسي", "#0f4c81")
            txt = c4.color_picker("لون النصوص", "#0f172a")
            card = "#ffffff" if txt.lower() in ["#000000", "#0f172a", "#111111"] else "#1e293b"
            apply_modern_ui_styles(prim, bg, card, txt, is_dark=(card == "#1e293b"))
        elif mode == "ليلي (Dark)":
            apply_modern_ui_styles("#3b82f6", "#0b0f19", "#161e2e", "#ffffff", is_dark=True)
        else:
            apply_modern_ui_styles("#0f4c81", "#f8fafc", "#ffffff", "#0f172a", is_dark=False)

def enforce_authentication(app_name: str):
    st.session_state["users_tab"] = "Users_Daily" if "اليومية" in app_name else "Users_Monthly"
    init_security_db()

    if "failed_attempts" not in st.session_state:
        st.session_state["failed_attempts"] = 0
    if "lockout_until" not in st.session_state:
        st.session_state["lockout_until"] = 0.0
    if "authenticated_user" not in st.session_state:
        st.session_state["authenticated_user"] = None

    if st.session_state["authenticated_user"] is not None:
        user = st.session_state["authenticated_user"]
        with st.sidebar:
            role_ar = {"Admin": "أدمن (كامل الصلاحيات)", "Manager": "مدير بصلاحيات مخصصة", "Viewer": "مستخدم اطلاع"}.get(user["role"], user["role"])
            st.success(f"👤 **{user['full_name']}**\n\n📧 {user['email']}\n\n🛡️ الفئة: **{role_ar}**")
            if st.button("🚪 تسجيل خروج آمن", use_container_width=True):
                log_audit_event(app_name, user["username"], user["email"], user["role"], "تسجيل خروج", "خروج يدوي من النظام")
                st.session_state["authenticated_user"] = None
                st.rerun()
            st.divider()
        return user

    dir_name, hosp_name = get_hospital_settings()
    logo_html = header_logos()

    st.markdown(f"""
    <div class="centered-header">
        {logo_html}
        <h4>{dir_name}</h4>
        <h1>{hosp_name}</h1>
    </div>
    """, unsafe_allow_html=True)

    col_anim, col_form = st.columns([1, 1.3])
    with col_anim:
        try:
            from streamlit_lottie import st_lottie
            lottie_medical = load_lottie_url("https://lottie.host")
            if lottie_medical:
                st_lottie(lottie_medical, height=230, key="login_lottie")
            else:
                st.info("🔒 نظام المؤشرات الإحصائية المؤمّن\n\nيرجى تسجيل الدخول بحسابك المعتمد من إدارة المستشفى.")
        except Exception:
            st.info("🔒 بوابة الدخول المؤمّنة للمستشفى")

    with col_form:
        now = time.time()
        if now < st.session_state["lockout_until"]:
            rem = int(st.session_state["lockout_until"] - now)
            st.error(f"⛔ تم قفل تسجيل الدخول مؤقتاً بسبب تكرار المحاولات الخاطئة. يرجى الانتظار {rem} ثانية.")
            st.stop()

        with st.form("secure_login_form"):
            st.subheader(f"🔐 تسجيل الدخول - {app_name}")
            in_user = st.text_input("اسم المستخدم (Username):", placeholder="مثال: salhia2026")
            in_email = st.text_input("البريد الإلكتروني الشخصي (Gmail):", placeholder="example@gmail.com")
            in_visitor_name = st.text_input("الاسم بالكامل والصفة (مطلوب للمستخدمين العاديين - اختياري للأدمن والمدير):")
            in_pass = st.text_input("كلمة المرور (Password):", type="password")
            submitted = st.form_submit_button("🔓 دخول إلى لوحة المؤشرات", type="primary", use_container_width=True)

            if submitted:
                u_clean = in_user.strip()
                e_clean = in_email.strip().lower()
                v_name_clean = in_visitor_name.strip()

                is_admin = u_clean.lower() == str(st.secrets.get("ADMIN_USERNAME", "admin")).strip().lower()
                if not u_clean or not in_pass or (not is_admin and (not e_clean or len(v_name_clean) < 3)):
                    st.warning("⚠️ يرجى ملء اسم المستخدم وكلمة المرور، ولغير الأدمن: Gmail والاسم الثلاثي.")
                elif e_clean and not e_clean.endswith("@gmail.com"):
                    st.error("❌ يجب إدخال بريد إلكتروني صحيح ينتهي بـ @gmail.com لتوثيق الهوية.")
                else:
                    try:
                        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
                        cur = conn.cursor()
                        cur.execute("""
                            SELECT username, email, password_hash, full_name, role, can_pdf, can_edit, can_export, is_active
                            FROM users WHERE LOWER(username) = LOWER(?)
                        """, (u_clean,))
                        row = cur.fetchone()
                        conn.close()

                        if row and int(row[8]) == 1 and row[2] == hash_password(in_pass):
                            user_role_db = row[4]
                            if user_role_db == "Viewer" and len(v_name_clean) < 3:
                                st.error("⚠️ بصفتك مستخدماً عادياً، يرجى كتابة اسمك بالكامل في خانة الاسم قبل الدخول.")
                            else:
                                st.session_state["failed_attempts"] = 0
                                is_adm = (user_role_db == "Admin")
                                final_display_name = v_name_clean if len(v_name_clean) >= 3 else row[3]

                                user_obj = {
                                    "username": row[0],
                                    "email": e_clean,
                                    "registered_email": row[1],
                                    "full_name": final_display_name,
                                    "role": user_role_db,
                                    "can_pdf": bool(row[5]) or is_adm,
                                    "can_edit": bool(row[6]) or is_adm,
                                    "can_export": bool(row[7]) or is_adm
                                }
                                st.session_state["authenticated_user"] = user_obj
                                log_audit_event(
                                    app_name, row[0], e_clean, user_role_db,
                                    "تسجيل دخول ناجح", f"الاسم المسجل: {final_display_name}"
                                )
                                st.rerun()
                        else:
                            st.session_state["failed_attempts"] += 1
                            log_audit_event(app_name, u_clean, e_clean, "غير معروف", "محاولة دخول فاشلة", f"محاولة رقم {st.session_state['failed_attempts']}")
                            if st.session_state["failed_attempts"] >= 5:
                                st.session_state["lockout_until"] = time.time() + 60
                                st.error("⛔ تجاوزت الحد المسموح للمحاولات (5 محاولات). تم إيقاف الدخول لمدة 60 ثانية.")
                            else:
                                st.error("❌ اسم المستخدم أو كلمة المرور غير صحيحة، أو الحساب غير مفعل.")
                    except Exception as auth_err:
                        st.error(f"⚠️ حدث خطأ مؤقت أثناء التحقق: {auth_err}")
    render_developer_signature()
    st.stop()

def render_admin_control_panel(current_user: dict, app_name: str):
    if current_user["role"] != "Admin":
        st.error("⛔ غير مصرح لك بالوصول إلى هذه الصفحة.")
        return

    st.subheader("👑 لوحة التحكم المركزية للأدمن (تعديل الأسماء وكلمات المرور والصلاحيات)")

    with st.expander("🏥 تعديل بيانات وترويسة المستشفى في النظام وتقارير PDF", expanded=False):
        cur_dir, cur_hosp = get_hospital_settings()
        with st.form("hosp_settings_form"):
            new_dir = st.text_input("السطر الأول (المديرية):", value=cur_dir)
            new_hosp = st.text_input("السطر الثاني (اسم المستشفى):", value=cur_hosp)
            if st.form_submit_button("💾 حفظ الترويسة", type="primary"):
                update_hospital_settings(new_dir, new_hosp)
                log_audit_event(app_name, current_user["username"], current_user["email"], "Admin", "تعديل إعدادات", f"تغيير الاسم إلى: {new_hosp}")
                st.success("✅ تم تحديث اسم المستشفى بنجاح!")
                st.rerun()

    st.divider()
    st.markdown("#### 📋 تعديل المستخدمين، الأسماء، كلمات المرور، والصلاحيات مباشرة من الجدول")

    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    df_users_edit = pd.read_sql_query("""
        SELECT id, username AS 'المستخدم', '' AS 'كلمة_المرور', full_name AS 'الاسم_والصفة', role AS 'الفئة',
               can_pdf AS 'طباعة_PDF', can_edit AS 'تعديل_البيانات', can_export AS 'تحميل_Excel', is_active AS 'نشط'
        FROM users
    """, conn)
    conn.close()

    for b_col in ["طباعة_PDF", "تعديل_البيانات", "تحميل_Excel", "نشط"]:
        df_users_edit[b_col] = df_users_edit[b_col].astype(bool)

    edited_perms = st.data_editor(
        df_users_edit,
        disabled=["id"],
        column_config={
            "المستخدم": st.column_config.TextColumn("اسم المستخدم (Login)", required=True),
            "كلمة_المرور": st.column_config.TextColumn("كلمة مرور جديدة (اتركها فارغة بدون تغيير)"),
            "الاسم_والصفة": st.column_config.TextColumn("الاسم والصفة"),
            "الفئة": st.column_config.SelectboxColumn("الفئة", options=["Viewer", "Manager", "Admin"], required=True),
            "طباعة_PDF": st.column_config.CheckboxColumn("طباعة PDF؟"),
            "تعديل_البيانات": st.column_config.CheckboxColumn("تعديل البيانات؟"),
            "تحميل_Excel": st.column_config.CheckboxColumn("تحميل Excel؟"),
            "نشط": st.column_config.CheckboxColumn("نشط؟")
        },
        use_container_width=True,
        hide_index=True,
        key="perms_matrix_editor"
    )

    btn_save_c, btn_del_c = st.columns([1.2, 1.5])
    with btn_save_c:
        if st.button("💾 حفظ كافة التعديلات (الأسماء والباسورد والصلاحيات)", type="primary", use_container_width=True):
            conn = sqlite3.connect(DB_FILE, check_same_thread=False)
            for _, r in edited_perms.iterrows():
                u_id = int(r["id"])
                new_uname = str(r["المستخدم"]).strip()
                new_pass = str(r["كلمة_المرور"]).strip()
                new_fname = str(r["الاسم_والصفة"]).strip()

                if not new_uname:
                    continue
                if new_pass in ("None", "nan"):
                    new_pass = ""
                if new_pass:
                    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new_pass), u_id))

                if new_uname.lower() == current_user["username"].lower():
                    conn.execute("UPDATE users SET full_name=? WHERE id=?", (new_fname, u_id))
                else:
                    conn.execute("""
                        UPDATE users SET username=?, full_name=?, role=?, can_pdf=?, can_edit=?, can_export=?, is_active=?
                        WHERE id=?
                    """, (new_uname, new_fname, r["الفئة"], int(r["طباعة_PDF"]), int(r["تعديل_البيانات"]),
                          int(r["تحميل_Excel"]), int(r["نشط"]), u_id))
            conn.commit()
            conn.close()
            backup_users()
            log_audit_event(app_name, current_user["username"], current_user["email"], "Admin", "تحديث شامل للمستخدمين", "تعديل الأسماء وكلمات المرور والصلاحيات")
            st.success("✅ تم حفظ كافة التعديلات وتحديث كلمات المرور بنجاح!")
            st.rerun()

    with btn_del_c:
        deletable_users = [u for u in df_users_edit["المستخدم"].tolist() if u.lower() != current_user["username"].lower()]
        if deletable_users:
            d1, d2 = st.columns([1.5, 1])
            user_to_del = d1.selectbox("اختر مستخدماً لحذفه:", deletable_users, label_visibility="collapsed")
            if d2.button("🗑️ حذف الحساب نهائياً", use_container_width=True):
                conn = sqlite3.connect(DB_FILE, check_same_thread=False)
                conn.execute("DELETE FROM users WHERE username = ?", (user_to_del,))
                conn.commit()
                conn.close()
                backup_users()
                log_audit_event(app_name, current_user["username"], current_user["email"], "Admin", "حذف مستخدم", f"حذف حساب: {user_to_del}")
                st.warning(f"🗑️ تم حذف الحساب ({user_to_del})!")
                st.rerun()

    st.divider()
    with st.expander("➕ إضافة مستخدم جديد بصلاحيات مخصصة", expanded=True):
        with st.form("create_custom_user_form", clear_on_submit=True):
            c_u1, c_u2, c_u3 = st.columns(3)
            u_name = c_u1.text_input("اسم المستخدم (Username - مطلوب):")
            u_pass = c_u2.text_input("كلمة المرور (Password - مطلوبة):")
            u_role = c_u3.selectbox("الفئة الوظيفية:", ["Viewer", "Manager", "Admin"],
                                    format_func=lambda r: {"Viewer": "مستخدم (Viewer)", "Manager": "مدير (Manager)", "Admin": "أدمن (Admin)"}[r])

            p1, p2, p3, p4 = st.columns([1, 1, 1, 1.2])
            p_pdf = p1.checkbox("🖨️ طباعة تقارير PDF", value=False)
            p_edit = p2.checkbox("✏️ تعديل البيانات", value=False)
            p_exp = p3.checkbox("📥 تحميل Excel", value=False)

            if p4.form_submit_button("➕ إضافة الحساب الآن", type="primary", use_container_width=True):
                if not u_name.strip() or not u_pass.strip():
                    st.warning("⚠️ يرجى كتابة اسم المستخدم وكلمة المرور.")
                else:
                    final_full = f"مستخدم ({u_name.strip()})"
                    try:
                        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
                        conn.execute("""
                            INSERT INTO users (username, email, password_hash, plain_pass, full_name, role, can_pdf, can_edit, can_export, is_active)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                        """, (u_name.strip(), "user_entry@gmail.com", hash_password(u_pass), "---", final_full, u_role, int(p_pdf), int(p_edit), int(p_exp)))
                        conn.commit()
                        conn.close()
                        backup_users()
                        log_audit_event(app_name, current_user["username"], current_user["email"], "Admin", "إضافة مستخدم", f"إضافة {u_name}")
                        st.success(f"✅ تم إضافة ({u_name}) بنجاح!")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("❌ اسم المستخدم موجود بالفعل.")

    st.divider()
    st.markdown("#### 🕵️ سجل النشاطات والمراقبة (Audit Log - خاص بالأدمن فقط)")
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    df_logs = pd.read_sql_query("""
        SELECT timestamp_cairo AS 'التاريخ_والوقت', app_name AS 'التطبيق', username AS 'المستخدم',
               email AS 'البريد_Gmail', role AS 'الفئة', action_type AS 'نوع_العملية',
               details AS 'التفاصيل', device_info AS 'الجهاز'
        FROM audit_log ORDER BY id DESC LIMIT 500
    """, conn)
    conn.close()
    st.dataframe(df_logs, use_container_width=True, hide_index=True)
    if not df_logs.empty:
        st.download_button("📥 تحميل سجل المراقبة (CSV)", data=df_logs.to_csv(index=False).encode("utf-8-sig"), file_name="hospital_audit_log.csv", mime="text/csv")

