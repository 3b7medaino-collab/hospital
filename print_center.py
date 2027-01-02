"""مركز طباعة PDF المتدرج: تحديد الكل أو أقسام وبنود وفترات محددة"""
import pandas as pd
import streamlit as st
from pdf_generator import HospitalPDF, ar

AVERAGE_WORDS = ("نسبة", "متوسط", "عدد_الأسرة", "عدد_الحضانات", "ماكينات", "إجمالى_مرضى")

class CenterPDF(HospitalPDF):
    signature = True

    def footer(self):
        if self.signature:
            self.set_y(-10)
            self.set_font("Helvetica", size=7)
            self.set_text_color(148, 163, 184)
            self.cell(0, 5, "Developed by Mohamed Abdelhamid & 3b7med", align="C")

def pick(label, options, key):
    if st.checkbox(f"✅ تحديد الكل — {label}", value=True, key=f"{key}_all"):
        return list(options)
    return st.multiselect(label, options, key=f"{key}_some", format_func=lambda v: str(v).replace("_", " "))

def build(df, groups, period, signature, new_page):
    pdf = CenterPDF(report_title=f"تقرير المؤشرات - {period}")
    pdf.signature = signature
    pdf.add_page()
    for n, (title, cols) in enumerate(groups.items()):
        if (new_page and n) or pdf.get_y() > 250:
            pdf.add_page()
        pdf._set_ar_font(12)
        pdf.set_text_color(15, 76, 129)
        pdf.cell(0, 9, ar(title), align="R", new_x="LMARGIN", new_y="NEXT")
        pdf._set_ar_font(10)
        pdf.set_text_color(15, 23, 42)
        for col in cols:
            values = pd.to_numeric(df[col], errors="coerce").fillna(0)
            average = any(w in col for w in AVERAGE_WORDS)
            number = f"{values.mean():,.2f}" if average else f"{values.sum():,.0f}"
            label = col.replace("_", " ") + (" (متوسط)" if average else "")
            pdf.cell(60, 7, number, border=1, align="C")
            pdf.cell(130, 7, ar(label), border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    return bytes(pdf.output())

def render(df, sections, period_col, key):
    """period_col: عمود الفترة (اليوم أو الشهر)"""
    with st.expander("🖨️ مركز طباعة تقارير PDF الموحد", expanded=True):
        periods = pick("الفترات / الأيام", df[period_col].drop_duplicates().tolist(), f"{key}_period")
        groups = {}
        for title in pick("الأقسام", list(sections), f"{key}_sec"):
            cols = pick(f"بنود {title}", [c for c in sections[title] if c in df.columns], f"{key}_{title}")
            if cols:
                groups[title] = cols
        signature = st.checkbox("إظهار توقيع الحقوق", value=True, key=f"{key}_sig")
        new_page = st.checkbox("كل قسم في صفحة", key=f"{key}_page")
        if not periods or not groups:
            st.info("اختر فترة وبنداً واحداً على الأقل.")
        elif st.button("⚙️ تجهيز التقرير", key=f"{key}_go", type="primary"):
            label = str(periods[0]) if len(periods) == 1 else f"{periods[0]} : {periods[-1]} ({len(periods)})"
            with st.spinner("⏳ جاري تجهيز ملف PDF..."):
                data = build(df[df[period_col].isin(periods)], groups, label, signature, new_page)
            st.download_button("📥 تحميل PDF", data, "Hospital_Report.pdf", "application/pdf", key=f"{key}_dl")
