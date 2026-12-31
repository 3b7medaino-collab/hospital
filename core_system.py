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
def safe_read_excel(file_path, required_cols):
    """قراءة مباشرة وفورية من Google Sheets مع تنظيف وتحويل الأعمدة الرقمية تلقائياً"""
    is_daily_app = "daily" in file_path.lower()
    sheet_tab = "Daily" if is_daily_app else "Monthly"
    nocache = int(time.time())
    base = "https://" + "docs.google.com" + "/spreadsheets/d/"
    xlsx_url = f"{base}{GOOGLE_SHEET_ID}/export?format=xlsx&t={nocache}"

    try:
        excel_data = pd.ExcelFile(xlsx_url, engine="openpyxl")
        if sheet_tab in excel_data.sheet_names:
            df = excel_data.parse(sheet_tab)
        else:
            target_col = "التاريخ" if is_daily_app else "نصف_السنة"
            df = None
            for s_name in excel_data.sheet_names:
                temp_df = excel_data.parse(s_name)
                if target_col in temp_df.columns:
                    df = temp_df
                    break
            if df is None:
                raise ValueError(f"لم يتم العثور على ورقة {sheet_tab} في Google Sheets!")
    except Exception as e:
        st.sidebar.error(f"⚠️ تنبيه Google Sheets: {e}")
        if not os.path.exists(file_path):
            return None, f"الملف المحلي {file_path} غير موجود."
        df = pd.read_excel(file_path, engine="openpyxl")

    # إضافة أي عمود ناقص وتنظيف جميع الأعمدة الرقمية من النصوص أو علامة %
    text_cols = {"التاريخ", "الشهر", "نصف_السنة"}
    for col in required_cols:
        if col not in df.columns:
            df[col] = 0
        if col not in text_cols:
            df[col] = df[col].astype(str).str.replace("%", "", regex=False).str.replace(",", "", regex=False).str.strip()
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    return df, None


def safe_write_excel(df, file_path):
    """حفظ مزدوج وفوري: يكتب في السيرفر + يحدّث Google Sheets في نفس اللحظة"""
    # 1. الحفظ المحلي الآمن
    temp_file = f"{file_path}.tmp.xlsx"
    local_ok = False
    for attempt in range(4):
        try:
            with pd.ExcelWriter(temp_file, engine="openpyxl") as writer:
                df.to_excel(writer, index=False)
            os.replace(temp_file, file_path)
            local_ok = True
            break
        except PermissionError:
            time.sleep(0.5)
        except Exception:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass
            break

    # 2. الإرسال الفوري إلى Google Sheets
    try:
        sheet_tab = "Daily" if "daily" in file_path.lower() else "Monthly"
        df_clean = df.fillna("")
        rows_data = [df_clean.columns.tolist()] + df_clean.astype(str).values.tolist()
        payload = json.dumps({"sheet_name": sheet_tab, "rows": rows_data}).encode("utf-8")
        req = urllib.request.Request(
            GOOGLE_WEBHOOK_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            res_body = json.loads(resp.read().decode("utf-8"))
            if res_body.get("status") == "success":
                return True, "✅ تم الحفظ في السيرفر ومزامنة التعديل تلقائياً مع Google Sheets!"
            else:
                return True, f"⚠️ تم الحفظ محلياً، لكن تعذرت المزامنة مع Google Sheets: {res_body.get('message')}"
    except Exception as e:
        return True, f"⚠️ تم الحفظ محلياً، لكن تعذر الوصول لـ Google Sheets: {e}"

# ==============================================================================
# 3. قاعدة بيانات الأمان والصلاحيات التفصيلية وسجل النشاطات (SQLite + SHA-256)
# ==============================================================================

def hash_password(password: str) -> str:
    salt = "Alsalhia_Hospital_2026_SecureSalt"
    return hashlib.sha256((salt + password.strip()).encode("utf-8")).hexdigest()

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

    try:
        admin_user = st.secrets.get("ADMIN_USERNAME", "admin")
        admin_pass = st.secrets.get("ADMIN_PASSWORD", "Admin@2026")
        admin_mail = st.secrets.get("ADMIN_EMAIL", "admin@gmail.com")
    except Exception:
        admin_user, admin_pass, admin_mail = "admin", "Admin@2026", "admin@gmail.com"

    cur.execute("SELECT COUNT(*) FROM users WHERE role = 'Admin'")
    if cur.fetchone()[0] == 0:
        cur.execute("""
            INSERT INTO users (username, email, password_hash, plain_pass, full_name, role, can_pdf, can_edit, can_export, is_active)
            VALUES (?, ?, ?, ?, ?, 'Admin', 1, 1, 1, 1)
        """, (admin_user, admin_mail, hash_password(admin_pass), admin_pass, "مدير النظام (الأدمن)"))

        cur.execute("""
            INSERT OR IGNORE INTO users (username, email, password_hash, plain_pass, full_name, role, can_pdf, can_edit, can_export, is_active)
            VALUES (?, ?, ?, ?, ?, 'Manager', 1, 0, 0, 1)
        """, ("manager_pdf", "manager1@gmail.com", hash_password("Manager@2026"), "Manager@2026", "مدير طباعة التقارير"))

        cur.execute("""
            INSERT OR IGNORE INTO users (username, email, password_hash, plain_pass, full_name, role, can_pdf, can_edit, can_export, is_active)
            VALUES (?, ?, ?, ?, ?, 'Manager', 0, 1, 0, 1)
        """, ("manager_data", "manager2@gmail.com", hash_password("Data@2026"), "Data@2026", "مسؤول إدخال وتعديل البيانات"))

        cur.execute("""
            INSERT OR IGNORE INTO users (username, email, password_hash, plain_pass, full_name, role, can_pdf, can_edit, can_export, is_active)
            VALUES (?, ?, ?, ?, ?, 'Viewer', 0, 0, 0, 1)
        """, ("viewer", "viewer@gmail.com", hash_password("Viewer@2026"), "Viewer@2026", "مستخدم اطلاع فقط"))

    cur.execute("""
        UPDATE users SET password_hash = ?, plain_pass = ?, is_active = 1, role = 'Admin', can_pdf = 1, can_edit = 1, can_export = 1
        WHERE LOWER(username) = LOWER(?)
    """, (hash_password(admin_pass), admin_pass, admin_user))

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
    moh_path = find_image_file("moh_logo")
    logo_html = f'<img src="data:image/png;base64,{get_image_base64(moh_path)}" alt="شعار الوزارة">' if moh_path else ""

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

                if not u_clean or not e_clean or not in_pass:
                    st.warning("⚠️ يرجى ملء الحقول الأساسية (اسم المستخدم، البريد الإلكتروني، وكلمة المرور).")
                elif not e_clean.endswith("@gmail.com"):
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
        SELECT id, username AS 'المستخدم', plain_pass AS 'كلمة_المرور', full_name AS 'الاسم_والصفة', role AS 'الفئة',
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
            "كلمة_المرور": st.column_config.TextColumn("كلمة المرور (Password)", required=True),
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

                if not new_uname or not new_pass or new_pass == "---":
                    continue

                if new_uname.lower() == current_user["username"].lower():
                    conn.execute("""
                        UPDATE users SET full_name=?, password_hash=?, plain_pass=? WHERE id=?
                    """, (new_fname, hash_password(new_pass), new_pass, u_id))
                else:
                    conn.execute("""
                        UPDATE users SET username=?, password_hash=?, plain_pass=?, full_name=?, role=?,
                                         can_pdf=?, can_edit=?, can_export=?, is_active=?
                        WHERE id=?
                    """, (new_uname, hash_password(new_pass), new_pass, new_fname, r["الفئة"],
                          int(r["طباعة_PDF"]), int(r["تعديل_البيانات"]), int(r["تحميل_Excel"]), int(r["نشط"]), u_id))
            conn.commit()
            conn.close()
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
                        """, (u_name.strip(), "user_entry@gmail.com", hash_password(u_pass), u_pass.strip(), final_full, u_role, int(p_pdf), int(p_edit), int(p_exp)))
                        conn.commit()
                        conn.close()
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

