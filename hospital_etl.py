import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from fpdf import FPDF
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image
import base64
import os
import io

# دالة مساعدة للبحث عن الصور بغض النظر عن الامتداد (png / jpg / jpeg)
def find_image_file(base_name):
    for ext in [".png", ".jpg", ".jpeg", ".webp"]:
        if os.path.exists(base_name + ext):
            return base_name + ext
    return None
@st.cache_data
def get_image_base64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

def get_image_base64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

# 1. إعداد الصفحة ووضع صورة المستشفى كأيقونة في التبويب وعند مشاركة الرابط
icon_path = find_image_file("hospital_icon")
page_icon_img = Image.open(icon_path) if icon_path else "🏥"

st.set_page_config(
    page_title="التقارير الخاصة بمستشفى الصالحية الجديدة",
    page_icon=page_icon_img,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# أداة اختيار المظهر (داكن / فاتح / مخصص) في أعلى الصفحة
with st.expander("🎨 تخصيص المظهر والألوان (نهاري / ليلي / مخصص)", expanded=False):
    th_c1, th_c2, th_c3, th_c4 = st.columns(4)
    theme_mode = th_c1.radio("اختر وضع العرض:", ["نهاري (Light)", "ليلي (Dark)", "مخصص (Custom)"], horizontal=True)
    if theme_mode == "مخصص (Custom)":
        bg_color = th_c2.color_picker("لون الخلفية", "#f8fafc")
        primary_color = th_c3.color_picker("اللون الأساسي", "#0f4c81")
        text_color = th_c4.color_picker("لون النصوص والأرقام", "#000000")
        card_bg = "#ffffff" if text_color.lower() in ["#000000", "#0f172a", "#111111"] else "#1e293b"
    elif theme_mode == "ليلي (Dark)":
        bg_color = "#0b0f19"       # خلفية ليلية داكنة جداً
        primary_color = "#3b82f6"  # أزرق ساطع للأزرار والتبويبات
        text_color = "#ffffff"     # نصوص وأرقام بيضاء ناصعة وواضحة
        card_bg = "#161e2e"        # بطاقات كحلية داكنة تبرز فوقها الأرقام البيضاء
    else:  # نهاري (Light)
        bg_color = "#f8fafc"       # خلفية نهارية فاتحة ومريحة
        primary_color = "#0f4c81"  # كحلي غامق للأزرار والتبويبات
        text_color = "#000000"     # نصوص وأرقام سوداء داكنة 100%
        card_bg = "#ffffff"        # بطاقات بيضاء نقية

scheme_type = "dark" if theme_mode == "ليلي (Dark)" else "light"

st.markdown(f"""
<style>
    @import url('https://googleapis.com');

    /* إجبار متصفح الموبايل على عدم عكس الألوان تلقائياً */
    :root, html, body, .stApp {{
        color-scheme: {scheme_type} !important;
        font-family: 'Cairo', sans-serif !important;
        background-color: {bg_color} !important;
        color: {text_color} !important;
    }}

    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"] {{
        background-color: {bg_color} !important;
    }}

    /* توجيه النصوص العربية لليمين داخل المحتوى الرئيسي والقائمة الجانبية */
    [data-testid="stAppViewContainer"] .main .block-container,
    section[data-testid="stSidebar"] > div {{
        direction: rtl;
        text-align: right;
    }}

    /* إخفاء القائمة الجانبية تماماً عند إغلاقها */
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

    /* زر فتح القائمة الجانبية */
    [data-testid="collapsedControl"],
    button[data-testid="stExpandSidebarButton"] {{
        background-color: {primary_color} !important;
        color: #ffffff !important;
        border-radius: 8px !important;
    }}

    /* الترويسة المركزية */
    .centered-header {{
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 10px 0 18px 0;
        margin-bottom: 15px;
        border-bottom: 2px solid {primary_color};
    }}
    .centered-header img {{
        width: 110px;
        height: auto;
        margin-bottom: 10px;
        border-radius: 12px;
        background-color: #ffffff;
        padding: 6px;
    }}
    .centered-header h4 {{
        margin: 0;
        color: {primary_color} !important;
        font-weight: 800;
    }}
    .centered-header h1 {{
        margin: 4px 0 0 0;
        color: {text_color} !important;
        font-weight: 800;
    }}

    /* شريط التبويبات */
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
    }}
    .stTabs [data-baseweb="tab"] * {{
        color: {text_color} !important;
        font-weight: 700 !important;
    }}
    .stTabs [aria-selected="true"] {{
        background-color: {primary_color} !important;
        border-color: {primary_color} !important;
    }}
    .stTabs [aria-selected="true"] * {{
        color: #ffffff !important;
    }}

    /* إجبار وضوح جميع النصوص والأرقام في البطاقات والقوائم */
    div[data-testid="metric-container"],
    div[data-testid="stMetric"],
    [data-testid="stExpander"] {{
        background-color: {card_bg} !important;
        border: 1px solid #94a3b8 !important;
        border-right: 5px solid {primary_color} !important;
        border-radius: 10px !important;
        padding: 12px 16px !important;
    }}

    /* قاعدة شاملة لإظهار كل النصوص والأرقام بلون واضح 100% */
    [data-testid="stMetricValue"] *,
    [data-testid="stMetricLabel"] *,
    .stMarkdown *,
    .stRadio *,
    .stSelectbox label,
    .stMultiSelect label,
    section[data-testid="stSidebar"] * {{
        color: {text_color} !important;
        -webkit-text-fill-color: {text_color} !important;
        opacity: 1 !important;
    }}

    /* استثناء الأزرار الملونة والتبويب النشط ليبقى نصها أبيض */
    .stTabs [aria-selected="true"] *,
    button[kind="primary"] *,
    [data-testid="stDownloadButton"] button * {{
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }}

    @media (max-width: 768px) {{
        .block-container {{
            padding-top: 2.5rem !important;
            padding-left: 0.7rem !important;
            padding-right: 0.7rem !important;
        }}
        .centered-header img {{ width: 85px; }}
        .centered-header h4 {{ font-size: 0.95rem; }}
        .centered-header h1 {{ font-size: 1.3rem; }}
    }}
</style>
""", unsafe_allow_html=True)


# 2. تعريف الأعمدة القياسية المعتمدة في ملف data.xlsx
DATA_FILE = "data.xlsx"

REQUIRED_COLUMNS = [
    "السنة", "الشهر", "رقم_الشهر", "نصف_السنة",
    "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى",
    "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى", "الغسيل_إجمالى_ماكينات",
    "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى",
    "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى",
    "المعمل_حالات", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات",
    "العناية_عدد_الأسرة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "نسبة_إشغال_العناية",
    "المبتسرين_عدد_الحضانات", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "نسبة_إشغال_المبتسرين",
    "الأسرة_الإجمالى", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"
]

MONTH_ORDER = {
    'يناير': 1, 'فبراير': 2, 'مارس': 3, 'ابريل': 4, 'أبريل': 4,
    'مايو': 5, 'يونيو': 6, 'يوليو': 7, 'اغسطس': 8, 'أغسطس': 8,
    'سبتمبر': 9, 'اكتوبر': 10, 'أكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12
}

# 3. دوال مساعدة للغة العربية وملفات PDF المخصصة
def ar(text):
    if text is None:
        return ""
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)

def fmt_int(val):
    return f"{int(val):,}" if pd.notna(val) else "0"

def fmt_flt(val, dec=1):
    return f"{float(val):,.{dec}f}" if pd.notna(val) else "0.0"

def prepare_combined_pdf_row(df_subset):
    """تجميع أكثر من فترة محددة (شهرين أو أكثر) مع التمييز الدقيق بين الجمع والمتوسط"""
    sum_cols = [
        "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى",
        "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى",
        "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى",
        "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى",
        "المعمل_حالات", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات",
        "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج",
        "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج",
        "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج"
    ]
    mean_cols = [
        "الغسيل_إجمالى_ماكينات",
        "العناية_عدد_الأسرة", "نسبة_إشغال_العناية",
        "المبتسرين_عدد_الحضانات", "نسبة_إشغال_المبتسرين",
        "الأسرة_الإجمالى", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"
    ]
    combined = {}
    for c in sum_cols:
        combined[c] = df_subset[c].sum() if c in df_subset.columns else 0
    for c in mean_cols:
        combined[c] = df_subset[c].mean() if c in df_subset.columns else 0
    return pd.Series(combined)

def generate_custom_pdf(df_period_row, period_label, selected_sections):
    """توليد تقرير PDF مخصص يطبع الفترة أو الفترات المختارة والأقسام المحددة فقط"""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.add_page()
    moh_pdf_logo = find_image_file("moh_logo")
    if moh_pdf_logo:
        pdf.image(moh_pdf_logo, x=92, y=8, w=26)
        pdf.ln(26)

    font_loaded = False
    for f_path in ["arial.ttf", "ARIAL.TTF", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(f_path):
            try:
                pdf.add_font("ArabicFont", "", f_path)
                pdf.set_font("ArabicFont", size=12)
                font_loaded = True
                break
            except Exception:
                continue

    if not font_loaded:
        pdf.set_font("Helvetica", size=12)


    pdf.set_fill_color(15, 76, 129)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 14, ar("تقرير مؤشرات الأداء - مستشفى الصالحية الجديدة المركزي"), ln=True, align="C", fill=True)
    pdf.ln(3)

    pdf.set_text_color(30, 41, 59)
    pdf.multi_cell(0, 8, ar(f"الفترات المجمعة في التقرير: {period_label}"), align="R")
    pdf.ln(3)

    r = df_period_row
    nat_v = r['ولادة_طبيعية'] if pd.notna(r['ولادة_طبيعية']) else 0
    ces_v = r['ولادة_قيصرية'] if pd.notna(r['ولادة_قيصرية']) else 0

    sections_data = {
        "1. الولادات والمواليد": [
            ("الولادة الطبيعية", fmt_int(nat_v)),
            ("الولادة القيصرية", fmt_int(ces_v)),
            ("إجمالي الولادات", fmt_int(nat_v + ces_v)),
            ("المواليد الأحياء", fmt_int(r['مواليد_أحياء'])),
            ("المواليد الموتى", fmt_int(r['مواليد_موتى']))
        ],
        "2. الغسيل الكلوي": [
            ("إجمالي جلسات الغسيل", fmt_int(r['الغسيل_إجمالى_جلسات'])),
            ("إجمالي / متوسط المرضى", fmt_flt(r['الغسيل_إجمالى_مرضى'], 0)),
            ("عدد الماكينات العاملة", fmt_flt(r['الغسيل_إجمالى_ماكينات'], 0))
        ],
        "3. العمليات الجراحية": [
            ("عمليات القسم الداخلي", fmt_int(r['العمليات_جملة_الداخلى'])),
            ("عمليات صغرى بالعيادات", fmt_int(r['عمليات_صغرى_بالعيادات'])),
            ("عمليات الطوارئ والاستقبال", fmt_int(r['عمليات_الطوارئ_والإستقبال'])),
            ("إجمالي العمليات (داخلي وخارجي)", fmt_int(r['جملة_العمليات_داخلى_وخارجى']))
        ],
        "4. العيادات الخارجية": [
            ("مترددي العيادات (مجاني)", fmt_int(r['العيادات_مجانى'])),
            ("مترددي العيادات (اقتصادي)", fmt_int(r['العيادات_إقتصادى'])),
            ("إجمالي مترددي العيادات", fmt_int(r['العيادات_الإجمالى']))
        ],
        "5. المعمل والأشعة": [
            ("حالات المعمل", fmt_int(r['المعمل_حالات'])),
            ("حالات الأشعة العادية", fmt_int(r['الأشعة_العادية_حالات'])),
            ("حالات الموجات فوق الصوتية", fmt_int(r['موجات_صوتية_حالات'])),
            ("حالات الأشعة المقطعية", fmt_int(r['أشعة_مقطعية_حالات']))
        ],
        "6. العناية المركزة": [
            ("عدد أسرة العناية", fmt_flt(r['العناية_عدد_الأسرة'], 0)),
            ("خروج أحياء (عناية)", fmt_int(r['العناية_خروج_أحياء'])),
            ("خروج وفاة (عناية)", fmt_int(r['العناية_خروج_وفاة'])),
            ("أيام العلاج (عناية)", fmt_int(r['العناية_أيام_العلاج'])),
            ("متوسط نسبة إشغال العناية", f"{fmt_flt(r['نسبة_إشغال_العناية'] * 100, 1)}%")
        ],
        "7. الحضانة (المبتسرين)": [
            ("عدد الحضانات", fmt_flt(r['المبتسرين_عدد_الحضانات'], 0)),
            ("خروج أحياء (حضانة)", fmt_int(r['المبتسرين_خروج_أحياء'])),
            ("خروج وفاة (حضانة)", fmt_int(r['المبتسرين_خروج_وفاة'])),
            ("أيام العلاج (حضانة)", fmt_int(r['المبتسرين_أيام_العلاج'])),
            ("متوسط نسبة إشغال الحضانة", f"{fmt_flt(r['نسبة_إشغال_المبتسرين'] * 100, 1)}%")
        ],
        "8. القسم الداخلي": [
            ("إجمالي الأسرة الفعالة", fmt_flt(r['الأسرة_الإجمالى'], 0)),
            ("حالات الخروج (داخلي)", fmt_int(r['الداخلى_خروج'])),
            ("الوفيات (داخلي)", fmt_int(r['الداخلى_وفيات'])),
            ("أيام العلاج (داخلي)", fmt_int(r['الداخلى_أيام_العلاج'])),
            ("متوسط نسبة شغل الأسرة", f"{fmt_flt(r['نسبة_شغل_الأسرة'] * 100, 1)}%"),
            ("متوسط مدة الإقامة", f"{fmt_flt(r['متوسط_مدة_الإقامة'], 1)} يوم")
        ]
    }

    for sec_name in selected_sections:
        if sec_name in sections_data:
            pdf.set_fill_color(226, 232, 240)
            pdf.set_text_color(15, 76, 129)
            pdf.cell(0, 9, ar(sec_name), border=1, ln=True, align="R", fill=True)
            
            pdf.set_text_color(30, 41, 59)
            for item_label, item_val in sections_data[sec_name]:
                pdf.cell(70, 8, ar(item_val), border=1, align="C")
                pdf.cell(120, 8, ar(item_label), border=1, align="R")
                pdf.ln()
            pdf.ln(3)

    return bytes(pdf.output())

#@st.cache_data
def load_and_validate_data(file_mtime):
    if not os.path.exists(DATA_FILE):
        return None, "ملف قاعدة البيانات (data.xlsx) غير موجود على السيرفر."
    try:
        df = pd.read_excel(DATA_FILE, engine="openpyxl")
    except Exception as e:
        return None, f"تعذر قراءة ملف data.xlsx: {e}"

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        return None, f"الملف يفتقد للأعمدة التالية: {', '.join(missing_cols)}"

    df["رقم_الشهر"] = df["الشهر"].map(MONTH_ORDER).fillna(df["رقم_الشهر"]).astype(int)
    df["نصف_السنة"] = np.where(df["رقم_الشهر"] <= 6, "H1", "H2")
    df = df.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
    return df, None

# استدعاء الدالة مع تمرير وقت آخر تعديل للملف ليتم التحديث تلقائياً
mtime = os.path.getmtime(DATA_FILE) if os.path.exists(DATA_FILE) else 0
df_raw, error_msg = load_and_validate_data(mtime)

# 5. التحقق من البيانات وعرض أداة الرفع عند الحاجة
# 5. عرض الترويسة المركزية بشعار وزارة الصحة والسكان في منتصف الشاشة
moh_logo_path = find_image_file("moh_logo")
logo_html = f'<img src="data:image/png;base64,{get_image_base64(moh_logo_path)}" alt="شعار وزارة الصحة">' if moh_logo_path else ""

st.markdown(f"""
<div class="centered-header">
    {logo_html}
    <h4>جمهورية مصر العربية - وزارة الصحة والسكان - مديرية الشؤون الصحية بالشرقية</h4>
    <h1>مستشفى الصالحية الجديدة المركزي</h1>
</div>
""", unsafe_allow_html=True)

mtime = os.path.getmtime(DATA_FILE) if os.path.exists(DATA_FILE) else 0
df_raw, error_msg = load_and_validate_data(mtime)

if error_msg is not None:
    st.error(f"⚠️ {error_msg}")
    st.info("يرجى رفع ملف قاعدة البيانات (data.xlsx) بالهيكل القياسي ليتم حفظه وتشغيل النظام فوراً:")
    uploaded_init = st.file_uploader("ارفع ملف data.xlsx هنا", type=["xlsx"])
    if uploaded_init is not None:
        with open(DATA_FILE, "wb") as f:
            f.write(uploaded_init.getbuffer())
        st.success("✅ تم حفظ ملف data.xlsx بنجاح! جاري إعادة تحميل اللوحة...")
        st.rerun()
    st.stop()

# 6. القائمة الجانبية (Sidebar) والفلاتر الذكية
with st.sidebar:
    st.header("⚙️ لوحة التحكم والفلاتر")
    
    available_years = sorted(df_raw["السنة"].dropna().unique().astype(int).tolist())
    selected_years = st.multiselect(
        "اختر السنوات للمقارنة:",
        options=available_years,
        default=available_years
    )
    if not selected_years:
        st.warning("يرجى اختيار سنة واحدة على الأقل.")
        st.stop()

    agg_mode = st.radio(
        "نوع التجميع الزمني:",
        options=["شهري", "نصف سنوي (H1 / H2)", "سنوي"],
        index=0
    )

    st.divider()
    st.subheader("🛏️ إعدادات السعة السريرية (اختياري)")
    st.caption("تُستخدم عند إضافة سنة جديدة أو حساب الإشغال:")
    default_icu_beds = st.number_input("عدد أسرة العناية المركزة", min_value=1, value=7)
    default_nicu_beds = st.number_input("عدد حضانات المبتسرين", min_value=1, value=11)
    default_inpatient_beds = st.number_input("عدد أسرة القسم الداخلي", min_value=1, value=95)

# تصفية البيانات حسب السنوات المختارة (يجب أن تأتي قبل التجميع والطباعة)
df_filtered = df_raw[df_raw["السنة"].isin(selected_years)].copy()

# 7. دالة تجميع البيانات حسب الفلتر الزمني المختار
def aggregate_by_period(df_in, mode):
    sum_cols = [
        "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى",
        "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى",
        "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى",
        "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى",
        "المعمل_حالات", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات",
        "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج",
        "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج",
        "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج"
    ]
    mean_cols = [
        "الغسيل_إجمالى_ماكينات",
        "العناية_عدد_الأسرة", "نسبة_إشغال_العناية",
        "المبتسرين_عدد_الحضانات", "نسبة_إشغال_المبتسرين",
        "الأسرة_الإجمالى", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"
    ]
    agg_dict = {c: "sum" for c in sum_cols if c in df_in.columns}
    agg_dict.update({c: "mean" for c in mean_cols if c in df_in.columns})

    if mode == "شهري":
        df_out = df_in.copy()
        df_out["الفترة"] = df_out["الشهر"] + " " + df_out["السنة"].astype(str)
        df_out["ترتيب"] = df_out["السنة"] * 100 + df_out["رقم_الشهر"]
        return df_out.sort_values("ترتيب")
    elif mode == "نصف سنوي (H1 / H2)":
        df_out = df_in.groupby(["السنة", "نصف_السنة"], as_index=False).agg(agg_dict)
        df_out["الفترة"] = df_out["السنة"].astype(str) + " - " + df_out["نصف_السنة"]
        df_out["ترتيب"] = df_out["السنة"] * 10 + np.where(df_out["نصف_السنة"] == "H1", 1, 2)
        return df_out.sort_values("ترتيب")
    else:
        df_out = df_in.groupby(["السنة"], as_index=False).agg(agg_dict)
        df_out["الفترة"] = "سنة " + df_out["السنة"].astype(str)
        return df_out.sort_values("السنة")

df_agg = aggregate_by_period(df_filtered, agg_mode)

# إضافة أداة تخصيص وطباعة تقرير PDF في القائمة الجانبية بعد تجهيز df_agg
with st.sidebar:
    st.divider()
    st.subheader("🖨️ تخصيص وطباعة تقرير PDF")

    period_options = df_agg["الفترة"].tolist()
    chosen_periods = st.multiselect(
        "اختر فترة أو أكثر للدمج والطباعة (شهرين أو أكثر / نصف سنة / سنة):",
        options=period_options,
        default=[period_options[0]] if period_options else []
    )

    all_sections = [
        "1. الولادات والمواليد",
        "2. الغسيل الكلوي",
        "3. العمليات الجراحية",
        "4. العيادات الخارجية",
        "5. المعمل والأشعة",
        "6. العناية المركزة",
        "7. الحضانة (المبتسرين)",
        "8. القسم الداخلي"
    ]
    chosen_sections = st.multiselect(
        "حدد الأقسام المطلوبة في التقرير:",
        options=all_sections,
        default=all_sections
    )

    if chosen_sections and chosen_periods:
        subset_df = df_agg[df_agg["الفترة"].isin(chosen_periods)]
        combined_row = prepare_combined_pdf_row(subset_df)
        period_title = " + ".join(chosen_periods)
        custom_pdf_bytes = generate_custom_pdf(combined_row, period_title, chosen_sections)
        st.download_button(
            label=f"📄 تحميل التقرير ({len(chosen_periods)} فترة)",
            data=custom_pdf_bytes,
            file_name=f"Hospital_Report_{len(chosen_periods)}_Periods.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    else:
        st.warning("اختر فترة واحدة وقسماً واحداً على الأقل لتفعيل الطباعة.")

# 8. إنشاء هيكل التبويبات السبعة الرئيسية
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "👶 1. الولادات",
    "🩸 2. الغسيل الكلوي",
    "🔪 3. العمليات الجراحية",
    "🩺 4. العيادات الخارجية",
    "🔬 5. المعمل والأشعة",
    "🏥 6. العناية والحضانة والداخلي",
    "🗄️ 7. إدارة قاعدة البيانات"
])
# ==========================================
# التبويب الأول: 1. الولادات
# ==========================================
with tab1:
    st.subheader("👶 تحليل نشاط الولادات والمواليد (الطبيعية مقابل القيصرية)")
    
    nat_total = int(df_filtered["ولادة_طبيعية"].sum())
    ces_total = int(df_filtered["ولادة_قيصرية"].sum())
    all_births = nat_total + ces_total
    live_total = int(df_filtered["مواليد_أحياء"].sum())
    still_total = int(df_filtered["مواليد_موتى"].sum())

    nat_pct = (nat_total / all_births * 100) if all_births > 0 else 0.0
    ces_pct = (ces_total / all_births * 100) if all_births > 0 else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("إجمالي حالات الولادة", f"{all_births:,}")
    c2.metric("الولادة الطبيعية", f"{nat_total:,}", f"{nat_pct:.1f}% من الإجمالي")
    c3.metric("الولادة القيصرية", f"{ces_total:,}", f"{ces_pct:.1f}% من الإجمالي")
    c4.metric("المواليد الأحياء / الموتى", f"{live_total:,} حي", f"{still_total:,} متوفى", delta_color="inverse")

    st.divider()
    col_chart1, col_chart2 = st.columns([2, 1])

    with col_chart1:
        fig_births = px.bar(
            df_agg,
            x="الفترة",
            y=["ولادة_طبيعية", "ولادة_قيصرية"],
            barmode="group",
            title=f"مقارنة الولادات الطبيعية والقيصرية ({agg_mode})",
            labels={"value": "عدد الحالات", "الفترة": "الفترة الزمنية", "variable": "نوع الولادة"},
            color_discrete_map={"ولادة_طبيعية": "#10b981", "ولادة_قيصرية": "#8b5cf6"},
            text_auto=True
        )
        fig_births.update_layout(legend_title_text="نوع الولادة")
        st.plotly_chart(fig_births, use_container_width=True)

    with col_chart2:
        fig_pie = px.pie(
            names=["ولادة طبيعية", "ولادة قيصرية"],
            values=[nat_total, ces_total],
            title="نسبة التوزيع العام للولادات",
            color_discrete_sequence=["#10b981", "#8b5cf6"],
            hole=0.45
        )
        fig_pie.update_traces(textinfo="percent+label")
        st.plotly_chart(fig_pie, use_container_width=True)

    st.markdown("#### 📊 جدول محوري (Pivot Table) للمقارنة الشهرية والسنوية")
    pivot_type = st.radio(
        "اختر المؤشر للعرض في الجدول المحوري:",
        ["ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء"],
        horizontal=True,
        key="pivot_birth_choice"
    )
    piv_birth = df_filtered.pivot_table(
        index=["رقم_الشهر", "الشهر"],
        columns="السنة",
        values=pivot_type,
        aggfunc="sum"
    ).reset_index().drop(columns=["رقم_الشهر"]).set_index("الشهر")
    
    piv_birth["الإجمالي"] = piv_birth.sum(axis=1)
    st.dataframe(piv_birth.style.format("{:,.0f}", na_rep="-"), use_container_width=True)

# ==========================================
# التبويب الثاني: 2. الغسيل الكلوي
# ==========================================
with tab2:
    st.subheader("🩸 تحليل نشاط وحدة الغسيل الكلوي")

    dial_sessions = int(df_filtered["الغسيل_إجمالى_جلسات"].sum())
    dial_patients_avg = df_filtered["الغسيل_إجمالى_مرضى"].mean()
    dial_machines_avg = df_filtered["الغسيل_إجمالى_ماكينات"].mean()

    d1, d2, d3 = st.columns(3)
    d1.metric("إجمالي جلسات الغسيل الكلوي", f"{dial_sessions:,}")
    d2.metric("متوسط عدد المرضى شهرياً", f"{dial_patients_avg:,.0f}" if pd.notna(dial_patients_avg) else "0")
    d3.metric("متوسط الماكينات العاملة", f"{dial_machines_avg:,.0f}" if pd.notna(dial_machines_avg) else "21")

    st.divider()
    fig_dial = px.bar(
        df_agg,
        x="الفترة",
        y="الغسيل_إجمالى_جلسات",
        title=f"تطور عدد جلسات الغسيل الكلوي ({agg_mode})",
        labels={"الغسيل_إجمالى_جلسات": "عدد الجلسات", "الفترة": "الفترة الزمنية"},
        color_discrete_sequence=["#0284c7"],
        text_auto=True
    )
    st.plotly_chart(fig_dial, use_container_width=True)

    st.markdown("#### 📊 مقارنة جلسات الغسيل الكلوي عبر السنوات")
    piv_dial = df_filtered.pivot_table(
        index=["رقم_الشهر", "الشهر"],
        columns="السنة",
        values="الغسيل_إجمالى_جلسات",
        aggfunc="sum"
    ).reset_index().drop(columns=["رقم_الشهر"]).set_index("الشهر")
    piv_dial["الإجمالي"] = piv_dial.sum(axis=1)
    st.dataframe(piv_dial.style.format("{:,.0f}", na_rep="-"), use_container_width=True)

# ==========================================
# التبويب الثالث: 3. العمليات الجراحية
# ==========================================
with tab3:
    st.subheader("🔪 تحليل نشاط العمليات الجراحية (داخلي / صغرى / طوارئ)")

    op_in = int(df_filtered["العمليات_جملة_الداخلى"].sum())
    op_out = int(df_filtered["عمليات_صغرى_بالعيادات"].sum())
    op_er = int(df_filtered["عمليات_الطوارئ_والإستقبال"].sum())
    op_all = int(df_filtered["جملة_العمليات_داخلى_وخارجى"].sum())

    o1, o2, o3, o4 = st.columns(4)
    o1.metric("إجمالي العمليات الكلي", f"{op_all:,}")
    o2.metric("عمليات القسم الداخلي", f"{op_in:,}")
    o3.metric("عمليات صغرى بالعيادات", f"{op_out:,}")
    o4.metric("عمليات الطوارئ والاستقبال", f"{op_er:,}")

    st.divider()
    fig_ops = px.bar(
        df_agg,
        x="الفترة",
        y=["العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال"],
        barmode="stack",
        title=f"توزيع العمليات الجراحية حسب النوع ({agg_mode})",
        labels={"value": "عدد العمليات", "الفترة": "الفترة الزمنية", "variable": "نوع العملية"},
        color_discrete_map={
            "العمليات_جملة_الداخلى": "#0f4c81",
            "عمليات_صغرى_بالعيادات": "#0ea5e9",
            "عمليات_الطوارئ_والإستقبال": "#f59e0b"
        },
        text_auto=True
    )
    st.plotly_chart(fig_ops, use_container_width=True)

    st.markdown("#### 📊 مقارنة إجمالي العمليات عبر السنوات")
    piv_ops = df_filtered.pivot_table(
        index=["رقم_الشهر", "الشهر"],
        columns="السنة",
        values="جملة_العمليات_داخلى_وخارجى",
        aggfunc="sum"
    ).reset_index().drop(columns=["رقم_الشهر"]).set_index("الشهر")
    piv_ops["الإجمالي"] = piv_ops.sum(axis=1)
    st.dataframe(piv_ops.style.format("{:,.0f}", na_rep="-"), use_container_width=True)

# ==========================================
# التبويب الرابع: 4. العيادات الخارجية
# ==========================================
with tab4:
    st.subheader("🩺 تحليل نشاط العيادات الخارجية (مجاني واقتصادي)")

    cl_free = int(df_filtered["العيادات_مجانى"].sum())
    cl_econ = int(df_filtered["العيادات_إقتصادى"].sum())
    cl_all = int(df_filtered["العيادات_الإجمالى"].sum())

    cl1, cl2, cl3 = st.columns(3)
    cl1.metric("إجمالي مترددي العيادات", f"{cl_all:,}")
    cl2.metric("العيادات (مجاني)", f"{cl_free:,}", f"{(cl_free/cl_all*100 if cl_all>0 else 0):.1f}%")
    cl3.metric("العيادات (اقتصادي)", f"{cl_econ:,}", f"{(cl_econ/cl_all*100 if cl_all>0 else 0):.1f}%")

    st.divider()
    fig_cl = px.bar(
        df_agg,
        x="الفترة",
        y=["العيادات_مجانى", "العيادات_إقتصادى"],
        barmode="group",
        title=f"مقارنة العيادات المجانية والاقتصادية ({agg_mode})",
        labels={"value": "عدد المترددين", "الفترة": "الفترة الزمنية", "variable": "نوع العيادة"},
        color_discrete_map={"العيادات_مجانى": "#10b981", "العيادات_إقتصادى": "#f97316"},
        text_auto=True
    )
    st.plotly_chart(fig_cl, use_container_width=True)

    st.markdown("#### 📊 مقارنة إجمالي مترددي العيادات عبر السنوات")
    piv_cl = df_filtered.pivot_table(
        index=["رقم_الشهر", "الشهر"],
        columns="السنة",
        values="العيادات_الإجمالى",
        aggfunc="sum"
    ).reset_index().drop(columns=["رقم_الشهر"]).set_index("الشهر")
    piv_cl["الإجمالي"] = piv_cl.sum(axis=1)
    st.dataframe(piv_cl.style.format("{:,.0f}", na_rep="-"), use_container_width=True)

# ==========================================
# التبويب الخامس: 5. المعمل والأشعة
# ==========================================
with tab5:
    st.subheader("🔬 تحليل نشاط المعمل والأشعة التشخيصية")

    lab_tot = int(df_filtered["المعمل_حالات"].sum())
    xr_tot = int(df_filtered["الأشعة_العادية_حالات"].sum())
    us_tot = int(df_filtered["موجات_صوتية_حالات"].sum())
    ct_tot = int(df_filtered["أشعة_مقطعية_حالات"].sum())

    lr1, lr2, lr3, lr4 = st.columns(4)
    lr1.metric("حالات المعمل", f"{lab_tot:,}")
    lr2.metric("الأشعة العادية", f"{xr_tot:,}")
    lr3.metric("الموجات فوق الصوتية", f"{us_tot:,}")
    lr4.metric("الأشعة المقطعية", f"{ct_tot:,}")

    st.divider()
    c_lab, c_rad = st.columns(2)
    with c_lab:
        fig_lab = px.line(
            df_agg,
            x="الفترة",
            y="المعمل_حالات",
            markers=True,
            title=f"تطور حالات المعمل ({agg_mode})",
            labels={"المعمل_حالات": "عدد الحالات", "الفترة": "الفترة الزمنية"}
        )
        fig_lab.update_traces(line_color="#6366f1", line_width=3)
        st.plotly_chart(fig_lab, use_container_width=True)

    with c_rad:
        fig_rad = px.bar(
            df_agg,
            x="الفترة",
            y=["الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات"],
            barmode="group",
            title=f"مقارنة أنواع الأشعة ({agg_mode})",
            labels={"value": "عدد الحالات", "الفترة": "الفترة الزمنية", "variable": "نوع الأشعة"},
            text_auto=True
        )
        st.plotly_chart(fig_rad, use_container_width=True)
# ==========================================
# التبويب السادس: 6. العناية والحضانة والداخلي
# ==========================================
with tab6:
    st.subheader("🏥 مؤشرات الإشغال للأقسام الداخلية (العناية المركزة / الحضانة / الداخلي)")

    df_occ = df_agg.copy()
    df_occ["إشغال_العناية_%"] = df_occ["نسبة_إشغال_العناية"] * 100
    df_occ["إشغال_المبتسرين_%"] = df_occ["نسبة_إشغال_المبتسرين"] * 100
    df_occ["إشغال_الداخلي_%"] = df_occ["نسبة_شغل_الأسرة"] * 100

    fig_occ = px.line(
        df_occ,
        x="الفترة",
        y=["إشغال_العناية_%", "إشغال_المبتسرين_%", "إشغال_الداخلي_%"],
        markers=True,
        title=f"مقارنة نسب الإشغال المئوية ({agg_mode})",
        labels={"value": "نسبة الإشغال (%)", "الفترة": "الفترة الزمنية", "variable": "القسم"},
        color_discrete_map={
            "إشغال_العناية_%": "#ef4444",
            "إشغال_المبتسرين_%": "#3b82f6",
            "إشغال_الداخلي_%": "#10b981"
        }
    )
    st.plotly_chart(fig_occ, use_container_width=True)

    st.divider()
    sub_t1, sub_t2, sub_t3 = st.tabs(["🚨 العناية المركزة", "🍼 الحضانة (المبتسرين)", "🛏️ القسم الداخلي"])

    with sub_t1:
        df_icu = df_occ.copy()
        st.dataframe(
            df_icu[["الفترة", "العناية_عدد_الأسرة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "إشغال_العناية_%"]].rename(columns={
                "العناية_عدد_الأسرة": "عدد الأسرة",
                "العناية_خروج_أحياء": "خروج أحياء",
                "العناية_خروج_وفاة": "خروج وفاة",
                "العناية_أيام_العلاج": "أيام العلاج",
                "إشغال_العناية_%": "نسبة الإشغال (%)"
            }).style.format({
                "عدد الأسرة": "{:,.0f}",
                "خروج أحياء": "{:,.0f}",
                "خروج وفاة": "{:,.0f}",
                "أيام العلاج": "{:,.0f}",
                "نسبة الإشغال (%)": "{:.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

    with sub_t2:
        df_nicu = df_occ.copy()
        st.dataframe(
            df_nicu[["الفترة", "المبتسرين_عدد_الحضانات", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "إشغال_المبتسرين_%"]].rename(columns={
                "المبتسرين_عدد_الحضانات": "عدد الحضانات",
                "المبتسرين_خروج_أحياء": "خروج أحياء",
                "المبتسرين_خروج_وفاة": "خروج وفاة",
                "المبتسرين_أيام_العلاج": "أيام العلاج",
                "إشغال_المبتسرين_%": "نسبة الإشغال (%)"
            }).style.format({
                "عدد الحضانات": "{:,.0f}",
                "خروج أحياء": "{:,.0f}",
                "خروج وفاة": "{:,.0f}",
                "أيام العلاج": "{:,.0f}",
                "نسبة الإشغال (%)": "{:.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

    with sub_t3:
        df_inp = df_occ.copy()
        st.dataframe(
            df_inp[["الفترة", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "إشغال_الداخلي_%", "متوسط_مدة_الإقامة"]].rename(columns={
                "الداخلى_خروج": "حالات الخروج",
                "الداخلى_وفيات": "الوفيات",
                "الداخلى_أيام_العلاج": "أيام العلاج",
                "إشغال_الداخلي_%": "نسبة شغل الأسرة (%)",
                "متوسط_مدة_الإقامة": "متوسط الإقامة (يوم)"
            }).style.format({
                "حالات الخروج": "{:,.0f}",
                "الوفيات": "{:,.0f}",
                "أيام العلاج": "{:,.0f}",
                "نسبة شغل الأسرة (%)": "{:.1f}%",
                "متوسط الإقامة (يوم)": "{:.1f}"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

# ==========================================
# التبويب السابع: 7. إدارة وتعديل قاعدة البيانات
# ==========================================
# ==========================================
# التبويب السابع: 7. إدارة وتعديل قاعدة البيانات (محمي بكلمة مرور)
# ==========================================
with tab7:
    st.subheader("🔒 إدارة وتحديث قاعدة بيانات المستشفى (مخصص للمسؤول فقط)")
    admin_pwd_monthly = st.text_input("أدخل كلمة المرور لفتح صلاحيات التعديل والإضافة:", type="password", key="monthly_admin_pwd")

    if admin_pwd_monthly == "alsalhiamonthly2026":  # 👈 يمكنك تغيير كلمة المرور هنا لأي كلمة تريدها
        st.success("✅ تم التحقق بنجاح! صلاحيات الإضافة والتعديل مفعّلة الآن.")

        with st.expander("📅 إنشاء سنة كاملة جديدة (12 شهر) بضغطة زر", expanded=False):
            y_col1, y_col2 = st.columns([1, 2])
            new_full_year = y_col1.number_input("أدخل رقم السنة الجديدة:", min_value=2020, max_value=2050, value=2027, step=1)
            if y_col2.button(f"✨ توليد الـ 12 شهراً لسنة {new_full_year}", use_container_width=True):
                if new_full_year in df_raw["السنة"].values:
                    st.warning(f"⚠️ سنة {new_full_year} موجودة بالفعل في قاعدة البيانات! يمكنك تعديل أشهرها من الجدول بالأسفل.")
                else:
                    months_list = [
                        ('يناير', 1, 'H1'), ('فبراير', 2, 'H1'), ('مارس', 3, 'H1'),
                        ('ابريل', 4, 'H1'), ('مايو', 5, 'H1'), ('يونيو', 6, 'H1'),
                        ('يوليو', 7, 'H2'), ('اغسطس', 8, 'H2'), ('سبتمبر', 9, 'H2'),
                        ('اكتوبر', 10, 'H2'), ('نوفمبر', 11, 'H2'), ('ديسمبر', 12, 'H2')
                    ]
                    new_year_rows = []
                    for m_name, m_num, h_yr in months_list:
                        row_dict = {col: 0 for col in REQUIRED_COLUMNS}
                        row_dict.update({
                            "السنة": int(new_full_year),
                            "الشهر": m_name,
                            "رقم_الشهر": m_num,
                            "نصف_السنة": h_yr,
                            "الغسيل_إجمالى_ماكينات": 21,
                            "العناية_عدد_الأسرة": default_icu_beds,
                            "المبتسرين_عدد_الحضانات": default_nicu_beds,
                            "الأسرة_الإجمالى": default_inpatient_beds,
                            "نسبة_إشغال_العناية": 0.0,
                            "نسبة_إشغال_المبتسرين": 0.0,
                            "نسبة_شغل_الأسرة": 0.0,
                            "متوسط_مدة_الإقامة": 0.0
                        })
                        new_year_rows.append(row_dict)
                    
                    df_with_new_year = pd.concat([df_raw, pd.DataFrame(new_year_rows)], ignore_index=True)
                    df_with_new_year = df_with_new_year.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                    df_with_new_year.to_excel(DATA_FILE, index=False, engine="openpyxl")
                    st.cache_data.clear()
                    st.success(f"✅ تم إنشاء الـ 12 شهراً لسنة {new_full_year} بنجاح!")
                    st.rerun()

        with st.expander("➕ إضافة بيانات شهر جديد (أو تحديث شهر موجود)", expanded=False):
            with st.form("add_month_form", clear_on_submit=True):
                st.markdown("##### 📅 البيانات الزمنية")
                f_col1, f_col2 = st.columns(2)
                in_year = f_col1.number_input("السنة", min_value=2020, max_value=2050, value=2026, step=1)
                in_month = f_col2.selectbox("الشهر", options=list(MONTH_ORDER.keys()))

                st.markdown("##### 👶 الولادات والمواليد")
                b_c1, b_c2, b_c3, b_c4 = st.columns(4)
                in_nat = b_c1.number_input("ولادة طبيعية", min_value=0, value=0)
                in_ces = b_c2.number_input("ولادة قيصرية", min_value=0, value=0)
                in_live = b_c3.number_input("مواليد أحياء", min_value=0, value=0)
                in_still = b_c4.number_input("مواليد موتى", min_value=0, value=0)

                st.markdown("##### 🩸 وحدة الغسيل الكلوي")
                d_c1, d_c2, d_c3 = st.columns(3)
                in_dial_sess = d_c1.number_input("إجمالي الجلسات", min_value=0, value=0)
                in_dial_pat = d_c2.number_input("إجمالي المرضى", min_value=0, value=0)
                in_dial_mach = d_c3.number_input("إجمالي الماكينات", min_value=0, value=21)

                st.markdown("##### 🔪 العمليات الجراحية")
                o_c1, o_c2, o_c3 = st.columns(3)
                in_op_in = o_c1.number_input("عمليات القسم الداخلي", min_value=0, value=0)
                in_op_out = o_c2.number_input("عمليات صغرى بالعيادات (خارجي)", min_value=0, value=0)
                in_op_er = o_c3.number_input("عمليات الطوارئ والاستقبال", min_value=0, value=0)

                st.markdown("##### 🩺 العيادات الخارجية")
                cl_c1, cl_c2 = st.columns(2)
                in_cl_free = cl_c1.number_input("عيادات مجاني", min_value=0, value=0)
                in_cl_econ = cl_c2.number_input("عيادات اقتصادي", min_value=0, value=0)

                st.markdown("##### 🔬 المعمل والأشعة")
                lr_c1, lr_c2, lr_c3, lr_c4 = st.columns(4)
                in_lab = lr_c1.number_input("حالات المعمل", min_value=0, value=0)
                in_xray = lr_c2.number_input("حالات الأشعة العادية", min_value=0, value=0)
                in_us = lr_c3.number_input("حالات الموجات فوق الصوتية", min_value=0, value=0)
                in_ct = lr_c4.number_input("حالات الأشعة المقطعية", min_value=0, value=0)

                st.markdown("##### 🚨 العناية المركزة")
                ic_c1, ic_c2, ic_c3, ic_c4, ic_c5 = st.columns(5)
                in_icu_beds = ic_c1.number_input("عدد أسرة العناية", min_value=1, value=7)
                in_icu_alive = ic_c2.number_input("عناية - خروج أحياء", min_value=0, value=0)
                in_icu_dead = ic_c3.number_input("عناية - خروج وفاة", min_value=0, value=0)
                in_icu_days = ic_c4.number_input("عناية - أيام العلاج", min_value=0, value=0)
                in_icu_occ = ic_c5.number_input("نسبة إشغال العناية (مثال 0.85)", min_value=0.0, max_value=2.0, value=0.0, step=0.01)

                st.markdown("##### 🍼 الحضانة (المبتسرين)")
                ni_c1, ni_c2, ni_c3, ni_c4, ni_c5 = st.columns(5)
                in_nicu_beds = ni_c1.number_input("عدد الحضانات", min_value=1, value=11)
                in_nicu_alive = ni_c2.number_input("حضانة - خروج أحياء", min_value=0, value=0)
                in_nicu_dead = ni_c3.number_input("حضانة - خروج وفاة", min_value=0, value=0)
                in_nicu_days = ni_c4.number_input("حضانة - أيام العلاج", min_value=0, value=0)
                in_nicu_occ = ni_c5.number_input("نسبة إشغال الحضانة (مثال 0.75)", min_value=0.0, max_value=2.0, value=0.0, step=0.01)

                st.markdown("##### 🛏️ القسم الداخلي")
                ip_c1, ip_c2, ip_c3, ip_c4, ip_c5, ip_c6 = st.columns(6)
                in_inp_beds = ip_c1.number_input("إجمالي الأسرة الفعالة", min_value=1, value=95)
                in_inp_out = ip_c2.number_input("داخلي - خروج", min_value=0, value=0)
                in_inp_dead = ip_c3.number_input("داخلي - وفيات", min_value=0, value=0)
                in_inp_days = ip_c4.number_input("داخلي - أيام العلاج", min_value=0, value=0)
                in_inp_occ = ip_c5.number_input("نسبة شغل الأسرة (مثال 0.25)", min_value=0.0, max_value=2.0, value=0.0, step=0.01)
                in_inp_los = ip_c6.number_input("متوسط مدة الإقامة (يوم)", min_value=0.0, max_value=60.0, value=0.0, step=0.1)

                submitted = st.form_submit_button("💾 إضافة / تحديث الشهر في قاعدة البيانات", use_container_width=True)
                if submitted:
                    m_num = MONTH_ORDER[in_month]
                    half_yr = "H1" if m_num <= 6 else "H2"
                    new_row = {
                        "السنة": int(in_year), "الشهر": in_month, "رقم_الشهر": m_num, "نصف_السنة": half_yr,
                        "ولادة_طبيعية": in_nat, "ولادة_قيصرية": in_ces, "مواليد_أحياء": in_live, "مواليد_موتى": in_still,
                        "الغسيل_إجمالى_جلسات": in_dial_sess, "الغسيل_إجمالى_مرضى": in_dial_pat, "الغسيل_إجمالى_ماكينات": in_dial_mach,
                        "العمليات_جملة_الداخلى": in_op_in, "عمليات_صغرى_بالعيادات": in_op_out,
                        "عمليات_الطوارئ_والإستقبال": in_op_er, "جملة_العمليات_داخلى_وخارجى": in_op_in + in_op_out + in_op_er,
                        "العيادات_مجانى": in_cl_free, "العيادات_إقتصادى": in_cl_econ, "العيادات_الإجمالى": in_cl_free + in_cl_econ,
                        "المعمل_حالات": in_lab, "الأشعة_العادية_حالات": in_xray, "موجات_صوتية_حالات": in_us, "أشعة_مقطعية_حالات": in_ct,
                        "العناية_عدد_الأسرة": in_icu_beds, "العناية_خروج_أحياء": in_icu_alive, "العناية_خروج_وفاة": in_icu_dead,
                        "العناية_أيام_العلاج": in_icu_days, "نسبة_إشغال_العناية": in_icu_occ,
                        "المبتسرين_عدد_الحضانات": in_nicu_beds, "المبتسرين_خروج_أحياء": in_nicu_alive, "المبتسرين_خروج_وفاة": in_nicu_dead,
                        "المبتسرين_أيام_العلاج": in_nicu_days, "نسبة_إشغال_المبتسرين": in_nicu_occ,
                        "الأسرة_الإجمالى": in_inp_beds, "الداخلى_خروج": in_inp_out, "الداخلى_وفيات": in_inp_dead,
                        "الداخلى_أيام_العلاج": in_inp_days, "نسبة_شغل_الأسرة": in_inp_occ, "متوسط_مدة_الإقامة": in_inp_los
                    }

                    df_updated = df_raw[~((df_raw["السنة"] == int(in_year)) & (df_raw["رقم_الشهر"] == m_num))].copy()
                    df_updated = pd.concat([df_updated, pd.DataFrame([new_row])], ignore_index=True)
                    df_updated = df_updated.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                    df_updated.to_excel(DATA_FILE, index=False, engine="openpyxl")
                    st.cache_data.clear()
                    st.success(f"✅ تم حفظ وتحديث بيانات شهر ({in_month} {in_year}) بنجاح!")
                    st.rerun()
        st.divider()
        st.markdown("#### ✏️ تعديل البيانات مباشرة داخل الجدول (إضافة / تعديل / حذف صفوف)")
        edited_df = st.data_editor(
            df_raw,
            num_rows="dynamic",
            use_container_width=True,
            key="main_data_editor"
        )

        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            if st.button("💾 حفظ التعديلات على السيرفر (data.xlsx)", type="primary", use_container_width=True):
                edited_df["رقم_الشهر"] = edited_df["الشهر"].map(MONTH_ORDER).fillna(edited_df["رقم_الشهر"]).astype(int)
                edited_df["نصف_السنة"] = np.where(edited_df["رقم_الشهر"] <= 6, "H1", "H2")
                edited_df = edited_df.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                edited_df.to_excel(DATA_FILE, index=False, engine="openpyxl")
                st.cache_data.clear()
                st.success("✅ تم حفظ التعديلات على السيرفر وتحديث جميع الرسوم البيانية بنجاح!")
                st.rerun()

        with btn_col2:
            excel_buffer = io.BytesIO()
            with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                edited_df.to_excel(writer, index=False, sheet_name="Hospital_Data")
            st.download_button(
                label="📥 تحميل نسخة Excel المحدثة",
                data=excel_buffer.getvalue(),
                file_name="data_updated.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

    elif admin_pwd_monthly != "":
        st.error("❌ كلمة المرور غير صحيحة! لا تملك صلاحية تعديل أو حذف البيانات.")
    else:
        st.info("ℹ️ هذا القسم محمي؛ تصفح المؤشرات وطباعة تقارير PDF متاحان للجميع، والتعديل يتطلب كلمة مرور المسؤول.")
