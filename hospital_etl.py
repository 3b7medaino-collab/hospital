import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from fpdf import FPDF
import arabic_reshaper
from bidi.algorithm import get_display
import os
import io

# 1. إعداد الصفحة وتنسيق RTL
st.set_page_config(
    page_title="لوحة مؤشرات مستشفى الصالحية الجديدة المركزي",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    @import url('https://googleapis.com');
    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif;
        direction: rtl;
        text-align: right;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        flex-wrap: wrap;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #f1f5f9;
        border-radius: 8px 8px 0 0;
        padding: 8px 16px;
        font-weight: 700;
    }
    .stTabs [aria-selected="true"] {
        background-color: #0f4c81 !important;
        color: white !important;
    }
    div[data-testid="metric-container"] {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-right: 5px solid #0f4c81;
        padding: 12px 16px;
        border-radius: 10px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.04);
    }
</style>
""", unsafe_allow_html=True)

# 2. تعريف الأعمدة القياسية المعتمدة في ملف data.xlsx
DATA_FILE = "data.xlsx"

REQUIRED_COLUMNS = [
    "السنة", "الشهر", "رقم_الشهر", "نصف_السنة",
    # الولادات
    "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى",
    # الغسيل الكلوي
    "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى", "الغسيل_إجمالى_ماكينات",
    # العمليات
    "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى",
    # العيادات الخارجية
    "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى",
    # المعمل والأشعة
    "المعمل_حالات", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات",
    # العناية والحضانة والداخلي
    "العناية_عدد_الأسرة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "نسبة_إشغال_العناية",
    "المبتسرين_عدد_الحضانات", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "نسبة_إشغال_المبتسرين",
    "الأسرة_الإجمالى", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"
]

MONTH_ORDER = {
    'يناير': 1, 'فبراير': 2, 'مارس': 3, 'ابريل': 4, 'أبريل': 4,
    'مايو': 5, 'يونيو': 6, 'يوليو': 7, 'اغسطس': 8, 'أغسطس': 8,
    'سبتمبر': 9, 'اكتوبر': 10, 'أكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12
}

# 3. دوال مساعدة للغة العربية وملفات PDF
def ar(text):
    """تهيئة النص العربي للعرض الصحيح في fpdf2"""
    if text is None:
        return ""
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)

def generate_summary_pdf(df_filtered, years_selected, period_type):
    """توليد تقرير PDF شامل يلخص جميع الأقسام الطبية"""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.add_page()
    
    # محاولة تحميل خط يدعم العربية من النظام (Windows/Linux) أو استخدام الخط الافتراضي
    font_loaded = False
    possible_fonts = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "arial.ttf"
    ]
    for f_path in possible_fonts:
        if os.path.exists(f_path):
            pdf.add_font("ArabicFont", "", f_path, uni=True)
            pdf.set_font("ArabicFont", size=12)
            font_loaded = True
            break
    if not font_loaded:
        pdf.set_font("Helvetica", size=12)

    # ترويسة التقرير
    pdf.set_fill_color(15, 76, 129)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 14, ar("تقرير مؤشرات الأداء - مستشفى الصالحية الجديدة المركزي"), ln=True, align="C", fill=True)
    pdf.ln(4)

    pdf.set_text_color(30, 41, 59)
    yrs_txt = ", ".join(map(str, years_selected))
    pdf.cell(0, 8, ar(f"السنوات المحددة: {yrs_txt} | نمط التجميع: {period_type}"), ln=True, align="R")
    pdf.ln(4)

    # جدول المؤشرات المجمعة
    metrics_summary = [
        ("إجمالي مترددي العيادات الخارجية", f"{int(df_filtered['العيادات_الإجمالى'].sum()):,}"),
        ("إجمالي العمليات الجراحية (داخلي وخارجي)", f"{int(df_filtered['جملة_العمليات_داخلى_وخارجى'].sum()):,}"),
        ("إجمالي جلسات الغسيل الكلوي", f"{int(df_filtered['الغسيل_إجمالى_جلسات'].sum()):,}"),
        ("الولادات الطبيعية / القيصرية", f"{int(df_filtered['ولادة_طبيعية'].sum()):,} طبيعي | {int(df_filtered['ولادة_قيصرية'].sum()):,} قيصري"),
        ("إجمالي المواليد الأحياء", f"{int(df_filtered['مواليد_أحياء'].sum()):,}"),
        ("حالات المعمل / الأشعة العادية والمقطعية", f"{int(df_filtered['المعمل_حالات'].sum()):,} معمل | {int(df_filtered['الأشعة_العادية_حالات'].sum() + df_filtered['أشعة_مقطعية_حالات'].sum()):,} أشعة"),
        ("متوسط نسبة إشغال العناية المركزة", f"{df_filtered['نسبة_إشغال_العناية'].mean() * 100:.1f}%"),
        ("متوسط نسبة إشغال المبتسرين", f"{df_filtered['نسبة_إشغال_المبتسرين'].mean() * 100:.1f}%"),
        ("متوسط نسبة شغل الأسرة (الداخلي)", f"{df_filtered['نسبة_شغل_الأسرة'].mean() * 100:.1f}%"),
        ("متوسط مدة الإقامة بالداخلي", f"{df_filtered['متوسط_مدة_الإقامة'].mean():.1f} يوم")
    ]

    pdf.set_fill_color(241, 245, 249)
    pdf.cell(70, 10, ar("القيمة الإجمالية / المتوسط"), border=1, align="C", fill=True)
    pdf.cell(120, 10, ar("المؤشر الطبي"), border=1, align="R", fill=True)
    pdf.ln()

    for title, val in metrics_summary:
        pdf.cell(70, 9, ar(val), border=1, align="C")
        pdf.cell(120, 9, ar(title), border=1, align="R")
        pdf.ln()

    return bytes(pdf.output())

# 4. دالة التحقق من وجود ملف data.xlsx وقراءته (ممنوع البيانات الوهمية)
def load_and_validate_data():
    if not os.path.exists(DATA_FILE):
        return None, "ملف قاعدة البيانات (data.xlsx) غير موجود على السيرفر."
    try:
        df = pd.read_excel(DATA_FILE, engine="openpyxl")
    except Exception as e:
        return None, f"تعذر قراءة ملف data.xlsx: {e}"

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        return None, f"الملف يفتقد للأعمدة التالية: {', '.join(missing_cols)}"

    # ضمان ترتيب الأشهر وتحديد نصف السنة تلقائياً
    df["رقم_الشهر"] = df["الشهر"].map(MONTH_ORDER).fillna(df["رقم_الشهر"]).astype(int)
    df["نصف_السنة"] = np.where(df["رقم_الشهر"] <= 6, "H1", "H2")
    df = df.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
    return df, None

# 5. التحقق من البيانات وعرض أداة الرفع عند الحاجة
st.title("🏥 لوحة التحكم الطبية المتكاملة - مستشفى الصالحية الجديدة المركزي")

df_raw, error_msg = load_and_validate_data()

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
    st.caption("تُستخدم لحساب نسبة الإشغال إذا كانت خانة الأسرة فارغة في الشيت:")
    default_icu_beds = st.number_input("عدد أسرة العناية المركزة", min_value=1, value=7)
    default_nicu_beds = st.number_input("عدد حضانات المبتسرين", min_value=1, value=11)
    default_inpatient_beds = st.number_input("عدد أسرة القسم الداخلي", min_value=1, value=95)

    st.divider()
    # تصفية البيانات حسب السنوات المختارة
    df_filtered = df_raw[df_raw["السنة"].isin(selected_years)].copy()

    # زر تصدير التقرير PDF
    pdf_bytes = generate_summary_pdf(df_filtered, selected_years, agg_mode)
    st.download_button(
        label="📄 تصدير التقرير الشامل (PDF)",
        data=pdf_bytes,
        file_name=f"Hospital_Report_{'_'.join(map(str, selected_years))}.pdf",
        mime="application/pdf",
        use_container_width=True
    )

# 7. دالة مساعدة لتجميع البيانات حسب الفلتر الزمني المختار (مع التمييز بين الجمع والمتوسط)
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
    else:  # سنوي
        df_out = df_in.groupby(["السنة"], as_index=False).agg(agg_dict)
        df_out["الفترة"] = "سنة " + df_out["السنة"].astype(str)
        return df_out.sort_values("السنة")

df_agg = aggregate_by_period(df_filtered, agg_mode)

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
    d1.metric("إجمالي جلسات الغسيل الكلوي", f"{dial_sessions:,} جلسة")
    d2.metric("متوسط عدد المرضى الشهري", f"{dial_patients_avg:,.1f} مريض")
    d3.metric("متوسط عدد الماكينات العاملة", f"{dial_machines_avg:,.1f} ماكينة")

    st.divider()

    # حساب التغير بين الفترات (Month-over-Month / Period-over-Period Change)
    df_dial = df_agg[["الفترة", "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى"]].copy()
    df_dial["الفرق_عن_الفترة_السابقة"] = df_dial["الغسيل_إجمالى_جلسات"].diff()
    df_dial["نسبة_التغير_%"] = df_dial["الغسيل_إجمالى_جلسات"].pct_change() * 100

    fig_dial = go.Figure()
    fig_dial.add_trace(go.Bar(
        x=df_dial["الفترة"],
        y=df_dial["الغسيل_إجمالى_جلسات"],
        name="عدد الجلسات",
        marker_color="#0f4c81",
        text=df_dial["الغسيل_إجمالى_جلسات"].apply(lambda x: f"{int(x):,}" if pd.notna(x) else ""),
        textposition="outside"
    ))
    fig_dial.add_trace(go.Scatter(
        x=df_dial["الفترة"],
        y=df_dial["الغسيل_إجمالى_جلسات"],
        mode="lines+markers",
        name="خط الاتجاه",
        line=dict(color="#f39c12", width=3)
    ))
    fig_dial.update_layout(
        title=f"التدرج الزمني لجلسات الغسيل الكلوي ({agg_mode})",
        xaxis_title="الفترة",
        yaxis_title="عدد الجلسات"
    )
    st.plotly_chart(fig_dial, use_container_width=True)

    st.markdown("#### 📈 جدول مقارنة الجلسات والتغير الشهري/الدوري (Month-over-Month)")
    df_dial_display = df_dial.rename(columns={
        "الفترة": "الفترة الزمنية",
        "الغسيل_إجمالى_جلسات": "إجمالي الجلسات",
        "الغسيل_إجمالى_مرضى": "عدد المرضى",
        "الفرق_عن_الفترة_السابقة": "الفرق (بالجلسات)",
        "نسبة_التغير_%": "نسبة التغير (%)"
    })
    st.dataframe(
        df_dial_display.style.format({
            "إجمالي الجلسات": "{:,.0f}",
            "عدد المرضى": "{:,.0f}",
            "الفرق (بالجلسات)": "{:+,.0f}",
            "نسبة التغير (%)": "{:+.1f}%"
        }, na_rep="-"),
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# التبويب الثالث: 3. العمليات الجراحية
# ==========================================
with tab3:
    st.subheader("🔪 تحليل العمليات الجراحية (داخلي، خارجي، وطوارئ)")

    op_in = int(df_filtered["العمليات_جملة_الداخلى"].sum())
    op_out = int(df_filtered["عمليات_صغرى_بالعيادات"].sum())
    op_er = int(df_filtered["عمليات_الطوارئ_والإستقبال"].sum())
    op_all = int(df_filtered["جملة_العمليات_داخلى_وخارجى"].sum())

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("جملة العمليات (الكل)", f"{op_all:,}")
    s2.metric("عمليات القسم الداخلي", f"{op_in:,}", f"{(op_in/op_all*100 if op_all else 0):.1f}%")
    s3.metric("عمليات الطوارئ والاستقبال", f"{op_er:,}", f"{(op_er/op_all*100 if op_all else 0):.1f}%")
    s4.metric("عمليات صغرى بالعيادات (خارجي)", f"{op_out:,}", f"{(op_out/op_all*100 if op_all else 0):.1f}%")

    st.divider()

    col_op1, col_op2 = st.columns([2, 1])

    with col_op1:
        fig_ops = px.bar(
            df_agg,
            x="الفترة",
            y=["العمليات_جملة_الداخلى", "عمليات_الطوارئ_والإستقبال", "عمليات_صغرى_بالعيادات"],
            barmode="stack",
            title=f"التدرج الزمني لأنواع العمليات الجراحية ({agg_mode})",
            labels={"value": "عدد العمليات", "الفترة": "الفترة الزمنية", "variable": "نوع العمليات"},
            color_discrete_map={
                "العمليات_جملة_الداخلى": "#0f4c81",
                "عمليات_الطوارئ_والإستقبال": "#e74c3c",
                "عمليات_صغرى_بالعيادات": "#00a896"
            },
            text_auto=True
        )
        fig_ops.update_layout(legend_title_text="تصنيف العمليات")
        st.plotly_chart(fig_ops, use_container_width=True)

    with col_op2:
        fig_ops_line = px.line(
            df_agg,
            x="الفترة",
            y=["العمليات_جملة_الداخلى", "عمليات_الطوارئ_والإستقبال", "عمليات_صغرى_بالعيادات"],
            markers=True,
            title="مقارنة مسار النمو لكل نوع",
            labels={"value": "عدد العمليات", "الفترة": "الفترة", "variable": "النوع"},
            color_discrete_map={
                "العمليات_جملة_الداخلى": "#0f4c81",
                "عمليات_الطوارئ_والإستقبال": "#e74c3c",
                "عمليات_صغرى_بالعيادات": "#00a896"
            }
        )
        st.plotly_chart(fig_ops_line, use_container_width=True)

    st.markdown("#### 📋 جدول مقارنة العمليات عبر الفترات الزمنية")
    df_ops_table = df_agg[[
        "الفترة", "العمليات_جملة_الداخلى", "عمليات_الطوارئ_والإستقبال",
        "عمليات_صغرى_بالعيادات", "جملة_العمليات_داخلى_وخارجى"
    ]].copy()
    df_ops_table["التغير_عن_السابق"] = df_ops_table["جملة_العمليات_داخلى_وخارجى"].diff()
    
    df_ops_table = df_ops_table.rename(columns={
        "الفترة": "الفترة",
        "العمليات_جملة_الداخلى": "عمليات الداخلي",
        "عمليات_الطوارئ_والإستقبال": "عمليات الطوارئ",
        "عمليات_صغرى_بالعيادات": "عمليات العيادات (خارجي)",
        "جملة_العمليات_داخلى_وخارجى": "الإجمالي الكلي",
        "التغير_عن_السابق": "الفرق عن الفترة السابقة"
    })
    st.dataframe(
        df_ops_table.style.format({
            "عمليات الداخلي": "{:,.0f}",
            "عمليات الطوارئ": "{:,.0f}",
            "عمليات العيادات (خارجي)": "{:,.0f}",
            "الإجمالي الكلي": "{:,.0f}",
            "الفرق عن الفترة السابقة": "{:+,.0f}"
        }, na_rep="-"),
        use_container_width=True,
        hide_index=True
    )

# ==========================================
# التبويب الرابع: 4. العيادات الخارجية
# ==========================================
with tab4:
    st.subheader("🩺 تحليل نشاط العيادات الخارجية (مجاني واقتصادي)")

    clinic_free = int(df_filtered["العيادات_مجانى"].sum())
    clinic_econ = int(df_filtered["العيادات_إقتصادى"].sum())
    clinic_total = int(df_filtered["العيادات_الإجمالى"].sum())

    cl1, cl2, cl3 = st.columns(3)
    cl1.metric("إجمالي مترددي العيادات", f"{clinic_total:,} مريض")
    cl2.metric("العيادات المجانية", f"{clinic_free:,}", f"{(clinic_free/clinic_total*100 if clinic_total else 0):.1f}%")
    cl3.metric("العيادات الاقتصادية", f"{clinic_econ:,}", f"{(clinic_econ/clinic_total*100 if clinic_total else 0):.1f}%")

    st.divider()

    fig_clinics = px.bar(
        df_agg,
        x="الفترة",
        y=["العيادات_مجانى", "العيادات_إقتصادى"],
        barmode="group",
        title=f"تطور أعداد المترددين على العيادات الخارجية ({agg_mode})",
        labels={"value": "عدد المترددين", "الفترة": "الفترة الزمنية", "variable": "نوع التذكرة"},
        color_discrete_map={"العيادات_مجانى": "#0f4c81", "العيادات_إقتصادى": "#00a896"},
        text_auto=True
    )
    fig_clinics.update_layout(legend_title_text="نوع التردد")
    st.plotly_chart(fig_clinics, use_container_width=True)

    df_clinic_tbl = df_agg[["الفترة", "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى"]].copy()
    df_clinic_tbl["الفرق"] = df_clinic_tbl["العيادات_الإجمالى"].diff()
    df_clinic_tbl["التغير_%"] = df_clinic_tbl["العيادات_الإجمالى"].pct_change() * 100
    df_clinic_tbl = df_clinic_tbl.rename(columns={
        "الفترة": "الفترة",
        "العيادات_مجانى": "عيادات مجاني",
        "العيادات_إقتصادى": "عيادات اقتصادي",
        "العيادات_الإجمالى": "الإجمالي",
        "الفرق": "الفرق عن الفترة السابقة",
        "التغير_%": "نسبة التغير (%)"
    })
    st.dataframe(
        df_clinic_tbl.style.format({
            "عيادات مجاني": "{:,.0f}",
            "عيادات اقتصادي": "{:,.0f}",
            "الإجمالي": "{:,.0f}",
            "الفرق عن الفترة السابقة": "{:+,.0f}",
            "نسبة التغير (%)": "{:+.1f}%"
        }, na_rep="-"),
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# التبويب الخامس: 5. المعمل والأشعة (كل قسم منفصل تماماً)
# ==========================================
with tab5:
    st.subheader("🔬 تحليل خدمات التشخيص (المعمل والأشعة)")
    sub_lab, sub_rad = st.tabs(["🧪 قسم المعمل", "🩻 قسم الأشعة"])

    with sub_lab:
        lab_total = int(df_filtered["المعمل_حالات"].sum())
        lab_avg = df_filtered["المعمل_حالات"].mean()
        l1, l2 = st.columns(2)
        l1.metric("إجمالي حالات المعمل", f"{lab_total:,} حالة")
        l2.metric("متوسط الحالات الشهري", f"{lab_avg:,.1f} حالة")

        df_lab = df_agg[["الفترة", "المعمل_حالات"]].copy()
        df_lab["الفرق"] = df_lab["المعمل_حالات"].diff()
        df_lab["نسبة_التغير_%"] = df_lab["المعمل_حالات"].pct_change() * 100

        fig_lab = px.area(
            df_lab,
            x="الفترة",
            y="المعمل_حالات",
            markers=True,
            title=f"التدرج الزمني لحالات المعمل ({agg_mode})",
            labels={"المعمل_حالات": "عدد الحالات", "الفترة": "الفترة الزمنية"},
            color_discrete_sequence=["#00a896"]
        )
        st.plotly_chart(fig_lab, use_container_width=True)

        st.dataframe(
            df_lab.rename(columns={
                "الفترة": "الفترة",
                "المعمل_حالات": "حالات المعمل",
                "الفرق": "الفرق عن الفترة السابقة",
                "نسبة_التغير_%": "نسبة التغير (%)"
            }).style.format({
                "حالات المعمل": "{:,.0f}",
                "الفرق عن الفترة السابقة": "{:+,.0f}",
                "نسبة التغير (%)": "{:+.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

    with sub_rad:
        xray_sum = int(df_filtered["الأشعة_العادية_حالات"].sum())
        us_sum = int(df_filtered["موجات_صوتية_حالات"].sum())
        ct_sum = int(df_filtered["أشعة_مقطعية_حالات"].sum())
        rad_all = xray_sum + us_sum + ct_sum

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("إجمالي فحوصات الأشعة", f"{rad_all:,}")
        r2.metric("الأشعة العادية", f"{xray_sum:,}")
        r3.metric("الموجات فوق الصوتية", f"{us_sum:,}")
        r4.metric("الأشعة المقطعية", f"{ct_sum:,}")

        df_rad = df_agg[["الفترة", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات"]].copy()
        df_rad["إجمالي_الأشعة"] = df_rad["الأشعة_العادية_حالات"] + df_rad["موجات_صوتية_حالات"] + df_rad["أشعة_مقطعية_حالات"]
        df_rad["الفرق"] = df_rad["إجمالي_الأشعة"].diff()
        df_rad["نسبة_التغير_%"] = df_rad["إجمالي_الأشعة"].pct_change() * 100

        fig_rad = px.bar(
            df_rad,
            x="الفترة",
            y=["الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات"],
            barmode="group",
            title=f"التدرج الزمني لأنواع الأشعة ({agg_mode})",
            labels={"value": "عدد الحالات", "الفترة": "الفترة", "variable": "نوع الأشعة"},
            color_discrete_map={
                "الأشعة_العادية_حالات": "#0f4c81",
                "موجات_صوتية_حالات": "#00a896",
                "أشعة_مقطعية_حالات": "#f39c12"
            },
            text_auto=True
        )
        st.plotly_chart(fig_rad, use_container_width=True)

        st.dataframe(
            df_rad.rename(columns={
                "الفترة": "الفترة",
                "الأشعة_العادية_حالات": "أشعة عادية",
                "موجات_صوتية_حالات": "موجات صوتية",
                "أشعة_مقطعية_حالات": "أشعة مقطعية",
                "إجمالي_الأشعة": "الإجمالي",
                "الفرق": "الفرق عن الفترة السابقة",
                "نسبة_التغير_%": "نسبة التغير (%)"
            }).style.format({
                "أشعة عادية": "{:,.0f}",
                "موجات صوتية": "{:,.0f}",
                "أشعة مقطعية": "{:,.0f}",
                "الإجمالي": "{:,.0f}",
                "الفرق عن الفترة السابقة": "{:+,.0f}",
                "نسبة التغير (%)": "{:+.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )
# ==========================================
# التبويب السادس: 6. العناية المركزة، الحضانة، والداخلي
# ==========================================
with tab6:
    st.subheader("🏥 مؤشرات الأقسام الداخلية ونسب الإشغال")
    sub_icu, sub_nicu, sub_inp = st.tabs([
        "🚨 قسم العناية المركزة",
        "🍼 قسم الحضانة (المبتسرين)",
        "🛏️ القسم الداخلي"
    ])

    with sub_icu:
        df_icu = df_agg.copy()
        icu_beds = df_icu["العناية_عدد_الأسرة"].fillna(default_icu_beds)
        df_icu["نسبة_الإشغال_%"] = np.where(
            df_icu["نسبة_إشغال_العناية"].notna(),
            df_icu["نسبة_إشغال_العناية"] * 100,
            (df_icu["العناية_أيام_العلاج"] / (icu_beds * 30)) * 100
        )

        i1, i2, i3, i4 = st.columns(4)
        i1.metric("متوسط نسبة الإشغال", f"{df_icu['نسبة_الإشغال_%'].mean():.1f}%")
        i2.metric("إجمالي أيام العلاج", f"{int(df_filtered['العناية_أيام_العلاج'].sum()):,} يوم")
        i3.metric("خروج أحياء", f"{int(df_filtered['العناية_خروج_أحياء'].sum()):,}")
        i4.metric("خروج وفاة", f"{int(df_filtered['العناية_خروج_وفاة'].sum()):,}")

        fig_icu = go.Figure()
        fig_icu.add_trace(go.Bar(x=df_icu["الفترة"], y=df_icu["العناية_أيام_العلاج"], name="أيام العلاج", marker_color="#3b82f6"))
        fig_icu.add_trace(go.Scatter(x=df_icu["الفترة"], y=df_icu["نسبة_الإشغال_%"], name="نسبة الإشغال (%)", yaxis="y2", line=dict(color="#e74c3c", width=3)))
        fig_icu.update_layout(
            title=f"التدرج الزمني لأيام العلاج ونسبة إشغال العناية المركزة ({agg_mode})",
            yaxis=dict(title="أيام العلاج"),
            yaxis2=dict(title="نسبة الإشغال (%)", overlaying="y", side="right", range=[0, 120])
        )
        st.plotly_chart(fig_icu, use_container_width=True)

        st.dataframe(
            df_icu[["الفترة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "نسبة_الإشغال_%"]].rename(columns={
                "الفترة": "الفترة",
                "العناية_خروج_أحياء": "خروج أحياء",
                "العناية_خروج_وفاة": "خروج وفاة",
                "العناية_أيام_العلاج": "أيام العلاج",
                "نسبة_الإشغال_%": "نسبة الإشغال (%)"
            }).style.format({
                "خروج أحياء": "{:,.0f}",
                "خروج وفاة": "{:,.0f}",
                "أيام العلاج": "{:,.0f}",
                "نسبة الإشغال (%)": "{:.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

    with sub_nicu:
        df_nicu = df_agg.copy()
        nicu_beds = df_nicu["المبتسرين_عدد_الحضانات"].fillna(default_nicu_beds)
        df_nicu["نسبة_الإشغال_%"] = np.where(
            df_nicu["نسبة_إشغال_المبتسرين"].notna(),
            df_nicu["نسبة_إشغال_المبتسرين"] * 100,
            (df_nicu["المبتسرين_أيام_العلاج"] / (nicu_beds * 30)) * 100
        )

        n1, n2, n3, n4 = st.columns(4)
        n1.metric("متوسط نسبة الإشغال", f"{df_nicu['نسبة_الإشغال_%'].mean():.1f}%")
        n2.metric("إجمالي أيام العلاج", f"{int(df_filtered['المبتسرين_أيام_العلاج'].sum()):,} يوم")
        n3.metric("خروج أحياء", f"{int(df_filtered['المبتسرين_خروج_أحياء'].sum()):,}")
        n4.metric("خروج وفاة", f"{int(df_filtered['المبتسرين_خروج_وفاة'].sum()):,}")

        fig_nicu = go.Figure()
        fig_nicu.add_trace(go.Bar(x=df_nicu["الفترة"], y=df_nicu["المبتسرين_أيام_العلاج"], name="أيام العلاج", marker_color="#00a896"))
        fig_nicu.add_trace(go.Scatter(x=df_nicu["الفترة"], y=df_nicu["نسبة_الإشغال_%"], name="نسبة الإشغال (%)", yaxis="y2", line=dict(color="#f39c12", width=3)))
        fig_nicu.update_layout(
            title=f"التدرج الزمني لأيام العلاج ونسبة إشغال الحضانة ({agg_mode})",
            yaxis=dict(title="أيام العلاج"),
            yaxis2=dict(title="نسبة الإشغال (%)", overlaying="y", side="right", range=[0, 120])
        )
        st.plotly_chart(fig_nicu, use_container_width=True)

        st.dataframe(
            df_nicu[["الفترة", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "نسبة_الإشغال_%"]].rename(columns={
                "الفترة": "الفترة",
                "المبتسرين_خروج_أحياء": "خروج أحياء",
                "المبتسرين_خروج_وفاة": "خروج وفاة",
                "المبتسرين_أيام_العلاج": "أيام العلاج",
                "نسبة_الإشغال_%": "نسبة الإشغال (%)"
            }).style.format({
                "خروج أحياء": "{:,.0f}",
                "خروج وفاة": "{:,.0f}",
                "أيام العلاج": "{:,.0f}",
                "نسبة الإشغال (%)": "{:.1f}%"
            }, na_rep="-"),
            use_container_width=True,
            hide_index=True
        )

    with sub_inp:
        df_inp = df_agg.copy()
        inp_beds = df_inp["الأسرة_الإجمالى"].fillna(default_inpatient_beds)
        df_inp["نسبة_الإشغال_%"] = np.where(
            df_inp["نسبة_شغل_الأسرة"].notna(),
            df_inp["نسبة_شغل_الأسرة"] * 100,
            (df_inp["الداخلى_أيام_العلاج"] / (inp_beds * 30)) * 100
        )

        p1, p2, p3, p4 = st.columns(4)
        p1.metric("متوسط شغل الأسرة", f"{df_inp['نسبة_الإشغال_%'].mean():.1f}%")
        p2.metric("إجمالي أيام العلاج", f"{int(df_filtered['الداخلى_أيام_العلاج'].sum()):,} يوم")
        p3.metric("إجمالي حالات الخروج", f"{int(df_filtered['الداخلى_خروج'].sum()):,}")
        p4.metric("متوسط مدة الإقامة", f"{df_filtered['متوسط_مدة_الإقامة'].mean():.1f} يوم")

        fig_inp = go.Figure()
        fig_inp.add_trace(go.Bar(x=df_inp["الفترة"], y=df_inp["الداخلى_أيام_العلاج"], name="أيام العلاج", marker_color="#0f4c81"))
        fig_inp.add_trace(go.Scatter(x=df_inp["الفترة"], y=df_inp["نسبة_الإشغال_%"], name="نسبة شغل الأسرة (%)", yaxis="y2", line=dict(color="#8b5cf6", width=3)))
        fig_inp.update_layout(
            title=f"التدرج الزمني للقسم الداخلي ونسبة شغل الأسرة ({agg_mode})",
            yaxis=dict(title="أيام العلاج"),
            yaxis2=dict(title="نسبة شغل الأسرة (%)", overlaying="y", side="right", range=[0, 120])
        )
        st.plotly_chart(fig_inp, use_container_width=True)

        st.dataframe(
            df_inp[["الفترة", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "نسبة_الإشغال_%", "متوسط_مدة_الإقامة"]].rename(columns={
                "الفترة": "الفترة",
                "الداخلى_خروج": "حالات الخروج",
                "الداخلى_وفيات": "الوفيات",
                "الداخلى_أيام_العلاج": "أيام العلاج",
                "نسبة_الإشغال_%": "نسبة شغل الأسرة (%)",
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
with tab7:
    st.subheader("🗄️ إدارة وتحديث قاعدة بيانات المستشفى (data.xlsx)")

    # --- القسم الأول: نموذج إضافة أو تحديث شهر جديد ---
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
                    "السنة": int(in_year),
                    "الشهر": in_month,
                    "رقم_الشهر": m_num,
                    "نصف_السنة": half_yr,
                    "ولادة_طبيعية": in_nat,
                    "ولادة_قيصرية": in_ces,
                    "مواليد_أحياء": in_live,
                    "مواليد_موتى": in_still,
                    "الغسيل_إجمالى_جلسات": in_dial_sess,
                    "الغسيل_إجمالى_مرضى": in_dial_pat,
                    "الغسيل_إجمالى_ماكينات": in_dial_mach,
                    "العمليات_جملة_الداخلى": in_op_in,
                    "عمليات_صغرى_بالعيادات": in_op_out,
                    "عمليات_الطوارئ_والإستقبال": in_op_er,
                    "جملة_العمليات_داخلى_وخارجى": in_op_in + in_op_out + in_op_er,
                    "العيادات_مجانى": in_cl_free,
                    "العيادات_إقتصادى": in_cl_econ,
                    "العيادات_الإجمالى": in_cl_free + in_cl_econ,
                    "المعمل_حالات": in_lab,
                    "الأشعة_العادية_حالات": in_xray,
                    "موجات_صوتية_حالات": in_us,
                    "أشعة_مقطعية_حالات": in_ct,
                    "العناية_عدد_الأسرة": in_icu_beds,
                    "العناية_خروج_أحياء": in_icu_alive,
                    "العناية_خروج_وفاة": in_icu_dead,
                    "العناية_أيام_العلاج": in_icu_days,
                    "نسبة_إشغال_العناية": in_icu_occ,
                    "المبتسرين_عدد_الحضانات": in_nicu_beds,
                    "المبتسرين_خروج_أحياء": in_nicu_alive,
                    "المبتسرين_خروج_وفاة": in_nicu_dead,
                    "المبتسرين_أيام_العلاج": in_nicu_days,
                    "نسبة_إشغال_المبتسرين": in_nicu_occ,
                    "الأسرة_الإجمالى": in_inp_beds,
                    "الداخلى_خروج": in_inp_out,
                    "الداخلى_وفيات": in_inp_dead,
                    "الداخلى_أيام_العلاج": in_inp_days,
                    "نسبة_شغل_الأسرة": in_inp_occ,
                    "متوسط_مدة_الإقامة": in_inp_los
                }

                # استبدال الشهر إذا كان موجوداً مسبقاً أو إضافته كصف جديد
                df_updated = df_raw[~((df_raw["السنة"] == int(in_year)) & (df_raw["رقم_الشهر"] == m_num))].copy()
                df_updated = pd.concat([df_updated, pd.DataFrame([new_row])], ignore_index=True)
                df_updated = df_updated.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                df_updated.to_excel(DATA_FILE, index=False, engine="openpyxl")
                st.success(f"✅ تم حفظ وتحديث بيانات شهر ({in_month} {in_year}) بنجاح!")
                st.rerun()

    st.divider()

    # --- القسم الثاني: محرر البيانات المباشر (st.data_editor) والحفظ المزدوج ---
    st.markdown("#### ✏️ تعديل البيانات مباشرة داخل الجدول (إضافة / تعديل / حذف صفوف)")
    st.caption("يمكنك تعديل أي خلية مباشرة، أو إضافة صف جديد أسفل الجدول، أو تحديد صف وحذفه، ثم الضغط على زر الحفظ.")

    edited_df = st.data_editor(
        df_raw,
        num_rows="dynamic",
        use_container_width=True,
        key="main_data_editor"
    )

    btn_col1, btn_col2 = st.columns(2)

    with btn_col1:
        if st.button("💾 حفظ التعديلات على السيرفر (data.xlsx)", type="primary", use_container_width=True):
            # إعادة حساب رقم الشهر ونصف السنة والعمليات الإجمالية تلقائياً قبل الحفظ
            edited_df["رقم_الشهر"] = edited_df["الشهر"].map(MONTH_ORDER).fillna(edited_df["رقم_الشهر"]).astype(int)
            edited_df["نصف_السنة"] = np.where(edited_df["رقم_الشهر"] <= 6, "H1", "H2")
            edited_df = edited_df.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
            edited_df.to_excel(DATA_FILE, index=False, engine="openpyxl")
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
import pandas as pd

data = [
    {"اسم العيادة": "عيادة السمعيات", "عدد الحالات": 99},
    {"اسم العيادة": "عيادة التشخيص عن بعد (التليمدسين)", "عدد الحالات": 14},
    {"اسم العيادة": "الإجمالي", "عدد الحالات": 113}
]

df = pd.DataFrame(data)
with pd.ExcelWriter("clinics.xlsx", engine="openpyxl") as writer:
    df.to_excel(writer, index=False, startrow=2, sheet_name="العيادات")
    ws = writer.sheets["العيادات"]
    ws["A1"] = "مديرية الشؤون الصحية بالشرقية"
    ws["B1"] = "مستشفى الصالحية الجديدة المركزي"

print("✅ تم إنشاء ملف clinics.xlsx بنجاح!")
