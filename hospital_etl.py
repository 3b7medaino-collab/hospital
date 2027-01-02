import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from PIL import Image
import io
import os

from core_system import (
    MONTH_ORDER,
    find_image_file, get_image_base64, safe_read_excel, safe_write_excel,
    get_hospital_settings, log_audit_event, render_theme_switcher,
    enforce_authentication, render_admin_control_panel, header_logos, render_developer_signature
)
from pdf_generator import build_monthly_custom_pdf

DATA_FILE = "data.xlsx"

# الأعمدة الـ 38 الأصلية للملف الشهري كما هي دون تغيير
ORIGINAL_MONTHLY_COLS = [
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

# 1. إعداد الصفحة
icon_path = find_image_file("hospital_icon")
page_icon_img = Image.open(icon_path) if icon_path else "🏥"

st.set_page_config(
    page_title="التقارير الخاصة بمستشفى الصالحية الجديدة",
    page_icon=page_icon_img,
    layout="wide",
    initial_sidebar_state="collapsed"
)

render_theme_switcher()

# 2. التحقق من الهوية والصلاحيات التفصيلية
APP_NAME = "اللوحة الشهرية والسنوية"
current_user = enforce_authentication(APP_NAME)
user_role = current_user["role"]
can_pdf = current_user["can_pdf"]
can_edit = current_user["can_edit"]
can_export = current_user["can_export"]

# 3. الترويسة المركزية للمستشفى
dir_name, hosp_name = get_hospital_settings()
logo_html = header_logos()

st.markdown(f"""
<div class="centered-header">
    {logo_html}
    <h4>{dir_name}</h4>
    <h1>{hosp_name}</h1>
</div>
""", unsafe_allow_html=True)

# 4. قراءة البيانات الشهرية بشكل فوري وآمن
df_raw, err_msg = safe_read_excel(DATA_FILE, ORIGINAL_MONTHLY_COLS)
if err_msg is not None:
    st.error(f"⚠️ {err_msg}")
    st.stop()

df_raw = df_raw[ORIGINAL_MONTHLY_COLS].copy()
df_raw["رقم_الشهر"] = df_raw["الشهر"].map(MONTH_ORDER).fillna(df_raw["رقم_الشهر"]).astype(int)
df_raw["نصف_السنة"] = np.where(df_raw["رقم_الشهر"] <= 6, "H1", "H2")
df_raw = df_raw.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)

# 5. القائمة الجانبية والفلاتر الزمنية
with st.sidebar:
    st.header("⚙️ لوحة التحكم والفلاتر")
    if st.button("🔄 تحديث البيانات الفوري", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    available_years = sorted(df_raw["السنة"].dropna().unique().astype(int).tolist())
    selected_years = st.multiselect("اختر السنوات للمقارنة:", options=available_years, default=available_years)
    if not selected_years:
        st.warning("يرجى اختيار سنة واحدة على الأقل.")
        st.stop()

    agg_mode = st.radio("نوع التجميع الزمني:", options=["شهري", "نصف سنوي (H1 / H2)", "سنوي"], index=0)

    st.divider()
    st.subheader("🛏️ إعدادات السعة السريرية")
    default_icu_beds = st.number_input("عدد أسرة العناية المركزة", min_value=1, value=7)
    default_nicu_beds = st.number_input("عدد حضانات المبتسرين", min_value=1, value=11)
    default_inpatient_beds = st.number_input("عدد أسرة القسم الداخلي", min_value=1, value=95)

df_filtered = df_raw[df_raw["السنة"].isin(selected_years)].copy()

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

def prepare_combined_pdf_row(df_subset):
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

df_agg = aggregate_by_period(df_filtered, agg_mode)

# 6. بناء التبويبات حسب الصلاحيات المخصصة
tab_names = [
    "👶 1. الولادات",
    "🩸 2. الغسيل الكلوي",
    "🔪 3. العمليات الجراحية",
    "🩺 4. العيادات الخارجية",
    "🔬 5. المعمل والأشعة",
    "🏥 6. العناية والحضانة والداخلي"
]
if can_edit:
    tab_names.append("🗄️ 7. إدارة قاعدة البيانات")
if user_role == "Admin":
    tab_names.append("👑 8. لوحة الأدمن والسجل")

if can_pdf:
    tab_names = tab_names + ["🖨️ الطباعة"]
tabs = st.tabs(tab_names)
t_idx = 0

# --- التبويب 1: الولادات ---
with tabs[t_idx]:
    st.subheader(f"مؤشرات الولادات والمواليد ({agg_mode})")
    nat = int(df_agg["ولادة_طبيعية"].sum())
    ces = int(df_agg["ولادة_قيصرية"].sum())
    tot_b = nat + ces
    ces_rate = (ces / tot_b * 100) if tot_b > 0 else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("إجمالي الولادات", f"{tot_b:,}")
    c2.metric("ولادة طبيعية", f"{nat:,}")
    c3.metric("ولادة قيصرية", f"{ces:,}")
    c4.metric("نسبة القيصرية", f"{ces_rate:.1f}%")
    c5.metric("المواليد الأحياء", f"{int(df_agg['مواليد_أحياء'].sum()):,}", f"{int(df_agg['مواليد_موتى'].sum())} وفاة", delta_color="inverse")

    fig_b = px.bar(df_agg, x="الفترة", y=["ولادة_طبيعية", "ولادة_قيصرية"], barmode="stack", text_auto=True,
                   color_discrete_map={"ولادة_طبيعية": "#10b981", "ولادة_قيصرية": "#f59e0b"}, title="مقارنة الولادات")
    st.plotly_chart(fig_b, use_container_width=True)
    st.dataframe(df_agg[["الفترة", "ولادة_طبيعية", "ولادة_قيصرية", "مواليد_أحياء", "مواليد_موتى"]], use_container_width=True, hide_index=True)
t_idx += 1

# --- التبويب 2: الغسيل الكلوي ---
with tabs[t_idx]:
    st.subheader(f"مؤشرات وحدة الغسيل الكلوي ({agg_mode})")
    d1, d2, d3 = st.columns(3)
    d1.metric("إجمالي الجلسات", f"{int(df_agg['الغسيل_إجمالى_جلسات'].sum()):,}")
    d2.metric("متوسط المرضى", f"{df_agg['الغسيل_إجمالى_مرضى'].mean():.0f}")
    d3.metric("الماكينات العاملة", f"{df_agg['الغسيل_إجمالى_ماكينات'].mean():.0f}")

    fig_d = px.line(df_agg, x="الفترة", y="الغسيل_إجمالى_جلسات", markers=True, title="اتجاه جلسات الغسيل الكلوي")
    st.plotly_chart(fig_d, use_container_width=True)
    st.dataframe(df_agg[["الفترة", "الغسيل_إجمالى_جلسات", "الغسيل_إجمالى_مرضى", "الغسيل_إجمالى_ماكينات"]], use_container_width=True, hide_index=True)
t_idx += 1

# --- التبويب 3: العمليات الجراحية ---
with tabs[t_idx]:
    st.subheader(f"مؤشرات العمليات الجراحية ({agg_mode})")
    o1, o2, o3, o4 = st.columns(4)
    o1.metric("إجمالي العمليات", f"{int(df_agg['جملة_العمليات_داخلى_وخارجى'].sum()):,}")
    o2.metric("عمليات الداخلي", f"{int(df_agg['العمليات_جملة_الداخلى'].sum()):,}")
    o3.metric("عمليات صغرى بالعيادات", f"{int(df_agg['عمليات_صغرى_بالعيادات'].sum()):,}")
    o4.metric("عمليات الطوارئ", f"{int(df_agg['عمليات_الطوارئ_والإستقبال'].sum()):,}")

    fig_o = px.bar(df_agg, x="الفترة", y=["العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال"],
                   barmode="group", text_auto=True, title="توزيع العمليات الجراحية")
    st.plotly_chart(fig_o, use_container_width=True)
    st.dataframe(df_agg[["الفترة", "العمليات_جملة_الداخلى", "عمليات_صغرى_بالعيادات", "عمليات_الطوارئ_والإستقبال", "جملة_العمليات_داخلى_وخارجى"]], use_container_width=True, hide_index=True)
t_idx += 1

# --- التبويب 4: العيادات الخارجية ---
with tabs[t_idx]:
    st.subheader(f"مؤشرات العيادات الخارجية ({agg_mode})")
    tot_cl = int(df_agg["العيادات_الإجمالى"].sum())
    free_cl = int(df_agg["العيادات_مجانى"].sum())
    econ_cl = int(df_agg["العيادات_إقتصادى"].sum())

    cl1, cl2, cl3 = st.columns(3)
    cl1.metric("إجمالي المترددين", f"{tot_cl:,}")
    cl2.metric("العيادات المجانية", f"{free_cl:,}", f"{(free_cl/tot_cl*100 if tot_cl>0 else 0):.1f}%")
    cl3.metric("العيادات الاقتصادية", f"{econ_cl:,}", f"{(econ_cl/tot_cl*100 if tot_cl>0 else 0):.1f}%")

    fig_cl = px.area(df_agg, x="الفترة", y=["العيادات_مجانى", "العيادات_إقتصادى"], title="تطور تردد العيادات")
    st.plotly_chart(fig_cl, use_container_width=True)
    st.dataframe(df_agg[["الفترة", "العيادات_مجانى", "العيادات_إقتصادى", "العيادات_الإجمالى"]], use_container_width=True, hide_index=True)
t_idx += 1

# --- التبويب 5: المعمل والأشعة (2 صفحة داخلية منفصلة) ---
with tabs[t_idx]:
    st.subheader(f"🔬 مؤشرات المعمل والأشعة ({agg_mode})")
    sub_lab, sub_rad = st.tabs(["🧪 قسم المعمل", "☢️ قسم الأشعة بأنواعها"])

    with sub_lab:
        tot_lab = int(df_agg["المعمل_حالات"].sum())
        avg_lab = df_agg["المعمل_حالات"].mean()
        max_lab = int(df_agg["المعمل_حالات"].max()) if not df_agg.empty else 0

        lc1, lc2, lc3 = st.columns(3)
        lc1.metric("إجمالي حالات المعمل", f"{tot_lab:,}")
        lc2.metric("متوسط الحالات في الفترة", f"{avg_lab:,.0f}")
        lc3.metric("أعلى تردد مسجل", f"{max_lab:,}")

        fig_lab = px.bar(
            df_agg, x="الفترة", y="المعمل_حالات", text_auto=True,
            color_discrete_sequence=["#0f4c81"], title="تطور حالات المعمل عبر الفترات"
        )
        st.plotly_chart(fig_lab, use_container_width=True)
        st.dataframe(df_agg[["الفترة", "المعمل_حالات"]], use_container_width=True, hide_index=True)

    with sub_rad:
        xr_tot = int(df_agg["الأشعة_العادية_حالات"].sum())
        us_tot = int(df_agg["موجات_صوتية_حالات"].sum())
        ct_tot = int(df_agg["أشعة_مقطعية_حالات"].sum())
        rad_tot = xr_tot + us_tot + ct_tot

        rc1, rc2, rc3, rc4 = st.columns(4)
        rc1.metric("إجمالي فحوصات الأشعة", f"{rad_tot:,}")
        rc2.metric("الأشعة العادية (X-Ray)", f"{xr_tot:,}")
        rc3.metric("الموجات الصوتية (سونار)", f"{us_tot:,}")
        rc4.metric("الأشعة المقطعية (CT)", f"{ct_tot:,}")

        fig_rad = px.bar(
            df_agg, x="الفترة",
            y=["الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات"],
            barmode="group", text_auto=True,
            title="مقارنة أنواع الأشعة (عادية / موجات صوتية / مقطعية)"
        )
        st.plotly_chart(fig_rad, use_container_width=True)
        st.dataframe(df_agg[["الفترة", "الأشعة_العادية_حالات", "موجات_صوتية_حالات", "أشعة_مقطعية_حالات"]], use_container_width=True, hide_index=True)
t_idx += 1

# --- التبويب 6: العناية والحضانة والداخلي (3 صفحات داخلية منفصلة) ---
with tabs[t_idx]:
    st.subheader(f"🏥 مؤشرات الأقسام الداخلية والرعايات ({agg_mode})")
    sub_icu, sub_nicu, sub_inp = st.tabs(["🚨 العناية المركزة", "🍼 الحضانة (المبتسرين)", "🛏️ القسم الداخلي"])

    with sub_icu:
        icu_alive = int(df_agg["العناية_خروج_أحياء"].sum())
        icu_dead = int(df_agg["العناية_خروج_وفاة"].sum())
        icu_days = int(df_agg["العناية_أيام_العلاج"].sum())
        icu_occ = df_agg["نسبة_إشغال_العناية"].mean() * 100
        icu_beds = df_agg["العناية_عدد_الأسرة"].mean()

        ic1, ic2, ic3, ic4, ic5 = st.columns(5)
        ic1.metric("عدد الأسرة", f"{icu_beds:.0f}")
        ic2.metric("خروج أحياء", f"{icu_alive:,}")
        ic3.metric("خروج وفاة", f"{icu_dead:,}")
        ic4.metric("أيام العلاج", f"{icu_days:,}")
        ic5.metric("متوسط نسبة الإشغال", f"{icu_occ:.1f}%")

        fig_icu = px.bar(
            df_agg, x="الفترة",
            y=["العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج"],
            barmode="group", text_auto=True, title="مؤشرات العناية المركزة (خروج أحياء / وفاة / أيام علاج)"
        )
        st.plotly_chart(fig_icu, use_container_width=True)
        st.dataframe(df_agg[["الفترة", "العناية_عدد_الأسرة", "العناية_خروج_أحياء", "العناية_خروج_وفاة", "العناية_أيام_العلاج", "نسبة_إشغال_العناية"]], use_container_width=True, hide_index=True)

    with sub_nicu:
        nicu_alive = int(df_agg["المبتسرين_خروج_أحياء"].sum())
        nicu_dead = int(df_agg["المبتسرين_خروج_وفاة"].sum())
        nicu_days = int(df_agg["المبتسرين_أيام_العلاج"].sum())
        nicu_occ = df_agg["نسبة_إشغال_المبتسرين"].mean() * 100
        nicu_beds = df_agg["المبتسرين_عدد_الحضانات"].mean()

        nc1, nc2, nc3, nc4, nc5 = st.columns(5)
        nc1.metric("عدد الحضانات", f"{nicu_beds:.0f}")
        nc2.metric("خروج أحياء", f"{nicu_alive:,}")
        nc3.metric("خروج وفاة", f"{nicu_dead:,}")
        nc4.metric("أيام العلاج", f"{nicu_days:,}")
        nc5.metric("متوسط نسبة الإشغال", f"{nicu_occ:.1f}%")

        fig_nicu = px.bar(
            df_agg, x="الفترة",
            y=["المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج"],
            barmode="group", text_auto=True, title="مؤشرات الحضانة والمبتسرين (خروج أحياء / وفاة / أيام علاج)"
        )
        st.plotly_chart(fig_nicu, use_container_width=True)
        st.dataframe(df_agg[["الفترة", "المبتسرين_عدد_الحضانات", "المبتسرين_خروج_أحياء", "المبتسرين_خروج_وفاة", "المبتسرين_أيام_العلاج", "نسبة_إشغال_المبتسرين"]], use_container_width=True, hide_index=True)

    with sub_inp:
        inp_out = int(df_agg["الداخلى_خروج"].sum())
        inp_dead = int(df_agg["الداخلى_وفيات"].sum())
        inp_days = int(df_agg["الداخلى_أيام_العلاج"].sum())
        inp_occ = df_agg["نسبة_شغل_الأسرة"].mean() * 100
        inp_los = df_agg["متوسط_مدة_الإقامة"].mean()
        inp_beds = df_agg["الأسرة_الإجمالى"].mean()

        pc1, pc2, pc3, pc4, pc5, pc6 = st.columns(6)
        pc1.metric("إجمالي الأسرة", f"{inp_beds:.0f}")
        pc2.metric("حالات الخروج", f"{inp_out:,}")
        pc3.metric("الوفيات", f"{inp_dead:,}")
        pc4.metric("أيام العلاج", f"{inp_days:,}")
        pc5.metric("نسبة شغل الأسرة", f"{inp_occ:.1f}%")
        pc6.metric("متوسط الإقامة", f"{inp_los:.1f} يوم")

        fig_inp = px.bar(
            df_agg, x="الفترة",
            y=["الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج"],
            barmode="group", text_auto=True, title="مؤشرات القسم الداخلي (خروج / وفيات / أيام علاج)"
        )
        st.plotly_chart(fig_inp, use_container_width=True)
        st.dataframe(df_agg[["الفترة", "الأسرة_الإجمالى", "الداخلى_خروج", "الداخلى_وفيات", "الداخلى_أيام_العلاج", "نسبة_شغل_الأسرة", "متوسط_مدة_الإقامة"]], use_container_width=True, hide_index=True)
t_idx += 1
# --- التبويب 7: إدارة قاعدة البيانات (يظهر لمن لديه صلاحية can_edit) ---
if can_edit:
    with tabs[t_idx]:
        st.subheader("🗄️ إدارة وتحديث قاعدة البيانات الشهرية والسنوية")

        with st.expander("📅 إنشاء سنة كاملة جديدة (12 شهر) بضغطة زر", expanded=False):
            y_col1, y_col2 = st.columns([1, 2])
            new_full_year = y_col1.number_input("أدخل رقم السنة الجديدة:", min_value=2020, max_value=2050, value=2027, step=1)
            if y_col2.button(f"✨ توليد الـ 12 شهراً لسنة {new_full_year}", use_container_width=True):
                if new_full_year in df_raw["السنة"].values:
                    st.warning(f"⚠️ سنة {new_full_year} موجودة بالفعل في قاعدة البيانات!")
                else:
                    months_list = [
                        ('يناير', 1, 'H1'), ('فبراير', 2, 'H1'), ('مارس', 3, 'H1'),
                        ('ابريل', 4, 'H1'), ('مايو', 5, 'H1'), ('يونيو', 6, 'H1'),
                        ('يوليو', 7, 'H2'), ('اغسطس', 8, 'H2'), ('سبتمبر', 9, 'H2'),
                        ('اكتوبر', 10, 'H2'), ('نوفمبر', 11, 'H2'), ('ديسمبر', 12, 'H2')
                    ]
                    new_year_rows = []
                    for m_name, m_num, h_yr in months_list:
                        row_dict = {col: 0 for col in ORIGINAL_MONTHLY_COLS}
                        row_dict.update({
                            "السنة": int(new_full_year), "الشهر": m_name, "رقم_الشهر": m_num, "نصف_السنة": h_yr,
                            "الغسيل_إجمالى_ماكينات": 21,
                            "العناية_عدد_الأسرة": default_icu_beds,
                            "المبتسرين_عدد_الحضانات": default_nicu_beds,
                            "الأسرة_الإجمالى": default_inpatient_beds,
                            "نسبة_إشغال_العناية": 0.0, "نسبة_إشغال_المبتسرين": 0.0,
                            "نسبة_شغل_الأسرة": 0.0, "متوسط_مدة_الإقامة": 0.0
                        })
                        new_year_rows.append(row_dict)

                    df_with_new_year = pd.concat([df_raw, pd.DataFrame(new_year_rows)], ignore_index=True)
                    df_with_new_year = df_with_new_year.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                    ok, msg = safe_write_excel(df_with_new_year, DATA_FILE)
                    if ok:
                        log_audit_event(APP_NAME, current_user["username"], current_user["email"], user_role, "توليد سنة كاملة", f"إنشاء 12 شهراً لسنة {new_full_year}")
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        st.markdown("#### ✏️ تعديل البيانات مباشرة داخل الجدول (إضافة / تعديل / حذف صفوف)")
        edited_df = st.data_editor(
            df_raw,
            num_rows="dynamic",
            use_container_width=True,
            key="monthly_admin_editor"
        )

        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            if st.button("💾 حفظ التعديلات فوراً على السيرفر", type="primary", use_container_width=True):
                edited_df["رقم_الشهر"] = edited_df["الشهر"].map(MONTH_ORDER).fillna(edited_df["رقم_الشهر"]).astype(int)
                edited_df["نصف_السنة"] = np.where(edited_df["رقم_الشهر"] <= 6, "H1", "H2")
                edited_df = edited_df.sort_values(by=["السنة", "رقم_الشهر"]).reset_index(drop=True)
                ok, msg = safe_write_excel(edited_df, DATA_FILE)
                if ok:
                    log_audit_event(APP_NAME, current_user["username"], current_user["email"], user_role, "تعديل بيانات شهرية", "حفظ تعديلات جدول البيانات الشهرية")
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        with btn_col2:
            if can_export:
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
    t_idx += 1

# --- التبويب 8: لوحة الأدمن وسجل المراقبة (للأدمن فقط) ---
if user_role == "Admin":
    with tabs[t_idx]:
        render_admin_control_panel(current_user, APP_NAME)

if can_pdf:
    with tabs[tab_names.index("🖨️ الطباعة")]:
        if True:
            st.divider()
            st.subheader("🖨️ تخصيص وطباعة تقرير PDF")
            period_options = df_agg["الفترة"].tolist()
            chosen_periods = st.multiselect(
                "اختر فترة أو أكثر للدمج والطباعة:",
                options=period_options,
                default=[period_options[0]] if period_options else []
            )
            all_sections = [
                "1. الولادات والمواليد", "2. الغسيل الكلوي", "3. العمليات الجراحية",
                "4. العيادات الخارجية", "5. المعمل والأشعة", "6. العناية المركزة",
                "7. الحضانة (المبتسرين)", "8. القسم الداخلي"
            ]
            chosen_sections = st.multiselect("حدد الأقسام المطلوبة في التقرير:", options=all_sections, default=all_sections)

            if chosen_sections and chosen_periods:
                if st.button("⚙️ تجهيز ملف PDF للتحميل", use_container_width=True):
                    subset_df = df_agg[df_agg["الفترة"].isin(chosen_periods)]
                    combined_row = prepare_combined_pdf_row(subset_df)
                    period_title = " + ".join(chosen_periods)
                    st.session_state["monthly_pdf_bytes"] = build_monthly_custom_pdf(
                        combined_row, period_title, chosen_sections, include_rad_2027=False
                    )
                    log_audit_event(APP_NAME, current_user["username"], current_user["email"], user_role, "تجهيز تقرير PDF", f"الفترات: {period_title}")

                if "monthly_pdf_bytes" in st.session_state:
                    st.download_button(
                        label=f"📥 تحميل التقرير ({len(chosen_periods)} فترة)",
                        data=st.session_state["monthly_pdf_bytes"],
                        file_name=f"Hospital_Report_{len(chosen_periods)}_Periods.pdf",
                        mime="application/pdf",
                        type="primary",
                        use_container_width=True
                    )

        if True:
            import print_center
            KEYS = {"الولادات والمواليد": ("ولادة", "مواليد"), "الغسيل الكلوي": ("الغسيل",), "العمليات الجراحية": ("عمليات", "العمليات"),
                    "العيادات الخارجية": ("العيادات_",), "المعمل والأشعة": ("المعمل", "الأشعة", "موجات", "مقطعية"),
                    "العناية المركزة": ("العناية",), "الحضانة (المبتسرين)": ("المبتسرين",), "القسم الداخلي": ("الأسرة_", "الداخلى_", "شغل", "الإقامة")}
            sections = {t: [c for c in ORIGINAL_MONTHLY_COLS if any(c.startswith(k) or (k in ("شغل", "الإقامة") and k in c) for k in keys)]
                        for t, keys in KEYS.items()}
            months = df_raw.assign(الفترة=df_raw["الشهر"].astype(str) + " " + df_raw["السنة"].astype(int).astype(str))
            print_center.render(months, sections, "الفترة", "annual_pc")



render_developer_signature()
