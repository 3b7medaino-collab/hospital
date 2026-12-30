import os
import pandas as pd
from fpdf import FPDF
import arabic_reshaper
from bidi.algorithm import get_display
from core_system import find_image_file, get_hospital_settings

def ar(text):
    if text is None:
        return ""
    reshaped = arabic_reshaper.reshape(str(text))
    return get_display(reshaped)

def fmt_int(val):
    return f"{int(val):,}" if pd.notna(val) else "0"

def fmt_flt(val, dec=1):
    return f"{float(val):,.{dec}f}" if pd.notna(val) else "0.0"

class HospitalPDF(FPDF):
    def __init__(self, report_title="تقرير مؤشرات الأداء"):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.report_title = report_title
        self.directorate_name, self.hospital_name = get_hospital_settings()
        self._load_arabic_font()

    def _load_arabic_font(self):
        self.font_loaded = False
        for f_path in ["arial.ttf", "ARIAL.TTF", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
            if os.path.exists(f_path):
                try:
                    self.add_font("ArabicFont", "", f_path)
                    self.set_font("ArabicFont", size=11)
                    self.font_loaded = True
                    break
                except Exception:
                    continue
        if not self.font_loaded:
            self.set_font("Helvetica", size=11)

    def _set_ar_font(self, size=11):
        if self.font_loaded:
            self.set_font("ArabicFont", size=size)
        else:
            self.set_font("Helvetica", size=size)

    def header(self):
        moh_logo = find_image_file("moh_logo")
        hosp_icon = find_image_file("hospital_icon")

        if moh_logo:
            self.image(moh_logo, x=175, y=8, w=22)
        if hosp_icon:
            self.image(hosp_icon, x=12, y=8, w=22)

        self._set_ar_font(12)
        self.set_text_color(15, 76, 129)
        self.set_xy(40, 10)
        self.cell(130, 7, ar(self.directorate_name), ln=True, align="C")

        self._set_ar_font(14)
        self.set_text_color(15, 23, 42)
        self.set_x(40)
        self.cell(130, 8, ar(self.hospital_name), ln=True, align="C")

        self.ln(5)
        self.set_fill_color(15, 76, 129)
        self.set_text_color(255, 255, 255)
        self._set_ar_font(12)
        self.cell(0, 10, ar(self.report_title), ln=True, align="C", fill=True)
        self.ln(4)

    def add_signature_footer(self):
        if self.get_y() > 245:
            self.add_page()
        self.ln(10)
        self._set_ar_font(12)
        self.set_text_color(15, 23, 42)
        self.cell(65, 8, ar("يُعتمد ،،"), ln=True, align="C")
        self.cell(65, 8, ar("مدير المستشفى"), ln=True, align="C")
        self.ln(6)
        self.cell(65, 6, ar("........................................"), ln=True, align="C")

def build_daily_custom_pdf(df_sub: pd.DataFrame, period_label: str, selected_sections: list, include_rad_2027: bool = False) -> bytes:
    pdf = HospitalPDF(report_title=f"تقرير المتابعة اليومية - {period_label}")
    pdf.add_page()

    pdf._set_ar_font(11)
    pdf.set_text_color(51, 65, 85)
    pdf.cell(0, 8, ar(f"إجمالي الأيام المشمولة في التقرير: {len(df_sub)} يوم"), ln=True, align="R")
    pdf.ln(2)

    s = df_sub.sum(numeric_only=True)

    sections_dict = {
        "1. الاستقبال والطوارئ": [
            ("إجمالي مرضى الاستقبال", fmt_int(s.get("مرضى_الاستقبال", 0))),
            ("طوارئ جراحة", fmt_int(s.get("طوارئ_جراحة", 0))),
            ("طوارئ عظام", fmt_int(s.get("طوارئ_عظام", 0))),
            ("حالات كشك النسا", fmt_int(s.get("كشك_النسا", 0))),
            ("خروج حسب الطلب", fmt_int(s.get("خروج_حسب_الطلب", 0))),
            ("خروج بدون إذن", fmt_int(s.get("خروج_بدون_اذن", 0))),
            ("التحويلات الخارجية", fmt_int(s.get("التحويلات", 0))),
            ("وفيات الاستقبال", fmt_int(s.get("وفيات_الاستقبال", 0)))
        ],
        "2. نشاط المعمل اليومي": [
            ("مترددي المعمل (طوارئ / عيادات / داخلي)", f"{fmt_int(s.get('معمل_طوارئ_حالات', 0))} | {fmt_int(s.get('معمل_عيادات_حالات', 0))} | {fmt_int(s.get('معمل_داخلي_حالات', 0))}"),
            ("فحوصات المعمل (طوارئ / عيادات / داخلي)", f"{fmt_int(s.get('معمل_طوارئ_فحوصات', 0))} | {fmt_int(s.get('معمل_عيادات_فحوصات', 0))} | {fmt_int(s.get('معمل_داخلي_فحوصات', 0))}"),
            ("إجمالي المترددين على المعمل", fmt_int(s.get("معمل_اجمالي_مترددين", 0))),
            ("إجمالي الفحوصات المعملية", fmt_int(s.get("معمل_اجمالي_فحوصات", 0)))
        ],
        "3. العيادات الصباحية والخدمات": [
            ("إجمالي العيادات المجمعة", fmt_int(s.get("عيادات_مجمعة", 0))),
            ("عيادة العظام", fmt_int(s.get("عيادة_عظام", 0))),
            ("حالات الجبيرة", fmt_int(s.get("جبيرة", 0))),
            ("خلع الأسنان", fmt_int(s.get("خلع_اسنان", 0))),
            ("حالات الغيار", fmt_int(s.get("غيار", 0))),
            ("جلسات العلاج الطبيعي", fmt_int(s.get("جلسات_علاج_طبيعي", 0)))
        ],
        "4. الولادات والغسيل الكلوي": [
            ("الولادات الطبيعية", fmt_int(s.get("ولادة_طبيعية", 0))),
            ("الولادات القيصرية", fmt_int(s.get("ولادة_قيصرية", 0))),
            ("إجمالي الولادات", fmt_int(s.get("ولادة_طبيعية", 0) + s.get("ولادة_قيصرية", 0))),
            ("جلسات الغسيل الكلوي", fmt_int(s.get("غسيل_كلوي", 0)))
        ],
        "5. العيادات المسائية": [
            ("عيادة الباطنة (مسائي)", fmt_int(s.get("مسائي_باطنة", 0))),
            ("عيادة الأطفال (مسائي)", fmt_int(s.get("مسائي_اطفال", 0))),
            ("عيادة الأسنان (مسائي)", fmt_int(s.get("مسائي_اسنان", 0))),
            ("العلاج الطبيعي (مسائي)", fmt_int(s.get("مسائي_علاج_طبيعي", 0))),
            ("عيادة العظام (مسائي)", fmt_int(s.get("مسائي_عظام", 0)))
        ]
    }

    if include_rad_2027:
        sections_dict["6. قسم الأشعة التفصيلي (2027+)"] = [
            ("X-Ray (داخلي | استقبال | عيادات | اقتصادي وتأمين)", f"{fmt_int(s.get('xray_داخلي', 0))} | {fmt_int(s.get('xray_استقبال', 0))} | {fmt_int(s.get('xray_عيادات', 0))} | {fmt_int(s.get('xray_اقتصادي_تأمين', 0))}"),
            ("CT مقطعية (داخلي | استقبال | عيادات | اقتصادي وتأمين)", f"{fmt_int(s.get('ct_داخلي', 0))} | {fmt_int(s.get('ct_استقبال', 0))} | {fmt_int(s.get('ct_عيادات', 0))} | {fmt_int(s.get('ct_اقتصادي_تأمين', 0))}"),
            ("إيكو Echo (داخلي | استقبال | عيادات | اقتصادي وتأمين)", f"{fmt_int(s.get('ايكو_داخلي', 0))} | {fmt_int(s.get('ايكو_استقبال', 0))} | {fmt_int(s.get('ايكو_عيادات', 0))} | {fmt_int(s.get('ايكو_اقتصادي_تأمين', 0))}"),
            ("دوبلر Doppler (داخلي | استقبال | عيادات | اقتصادي وتأمين)", f"{fmt_int(s.get('دوبلر_داخلي', 0))} | {fmt_int(s.get('دوبلر_استقبال', 0))} | {fmt_int(s.get('دوبلر_عيادات', 0))} | {fmt_int(s.get('دوبلر_اقتصادي_تأمين', 0))}"),
            ("سونار Sonar (داخلي | استقبال | عيادات | اقتصادي وتأمين)", f"{fmt_int(s.get('سونار_داخلي', 0))} | {fmt_int(s.get('سونار_استقبال', 0))} | {fmt_int(s.get('سونار_عيادات', 0))} | {fmt_int(s.get('سونار_اقتصادي_تأمين', 0))}"),
            ("أشعة C-Arm (عمليات)", fmt_int(s.get("c_arm_عمليات", 0))),
            ("رسم القلب (أقسام)", fmt_int(s.get("رسم_قلب_اقسام", 0)))
        ]

    for sec in selected_sections:
        if sec in sections_dict:
            if pdf.get_y() > 250:
                pdf.add_page()
            pdf.set_fill_color(226, 232, 240)
            pdf.set_text_color(15, 76, 129)
            pdf._set_ar_font(11)
            pdf.cell(0, 8, ar(sec), border=1, ln=True, align="R", fill=True)

            pdf.set_text_color(15, 23, 42)
            pdf._set_ar_font(9.5)
            for label, val in sections_dict[sec]:
                pdf.cell(85, 7.5, ar(val), border=1, align="C")
                pdf.cell(105, 7.5, ar(label), border=1, align="R")
                pdf.ln()
            pdf.ln(3)

    pdf.add_signature_footer()
    return bytes(pdf.output())
def build_monthly_custom_pdf(row_series: pd.Series, period_label: str, selected_sections: list, include_rad_2027: bool = False) -> bytes:
    pdf = HospitalPDF(report_title=f"تقرير مؤشرات الأداء المجمعة - {period_label}")
    pdf.add_page()

    r = row_series
    nat_v = r.get("ولادة_طبيعية", 0) if pd.notna(r.get("ولادة_طبيعية", 0)) else 0
    ces_v = r.get("ولادة_قيصرية", 0) if pd.notna(r.get("ولادة_قيصرية", 0)) else 0

    rad_items = [
        ("حالات المعمل", fmt_int(r.get("المعمل_حالات", 0))),
        ("الأشعة العادية (X-Ray)", fmt_int(r.get("الأشعة_العادية_حالات", 0))),
        ("الموجات فوق الصوتية (سونار)", fmt_int(r.get("موجات_صوتية_حالات", 0))),
        ("الأشعة المقطعية (CT)", fmt_int(r.get("أشعة_مقطعية_حالات", 0)))
    ]
    if include_rad_2027:
        rad_items.extend([
            ("حالات الإيكو (Echo)", fmt_int(r.get("ايكو_حالات", 0))),
            ("حالات الدوبلر (Doppler)", fmt_int(r.get("دوبلر_حالات", 0))),
            ("حالات C-Arm (عمليات)", fmt_int(r.get("c_arm_حالات", 0))),
            ("حالات رسم القلب (ECG)", fmt_int(r.get("رسم_قلب_حالات", 0)))
        ])

    sections_dict = {
        "1. الولادات والمواليد": [
            ("الولادة الطبيعية", fmt_int(nat_v)),
            ("الولادة القيصرية", fmt_int(ces_v)),
            ("إجمالي الولادات", fmt_int(nat_v + ces_v)),
            ("المواليد الأحياء", fmt_int(r.get("مواليد_أحياء", 0))),
            ("المواليد الموتى", fmt_int(r.get("مواليد_موتى", 0)))
        ],
        "2. الغسيل الكلوي": [
            ("إجمالي جلسات الغسيل", fmt_int(r.get("الغسيل_إجمالى_جلسات", 0))),
            ("إجمالي / متوسط المرضى", fmt_flt(r.get("الغسيل_إجمالى_مرضى", 0), 0)),
            ("عدد الماكينات العاملة", fmt_flt(r.get("الغسيل_إجمالى_ماكينات", 0), 0))
        ],
        "3. العمليات الجراحية": [
            ("عمليات القسم الداخلي", fmt_int(r.get("العمليات_جملة_الداخلى", 0))),
            ("عمليات صغرى بالعيادات", fmt_int(r.get("عمليات_صغرى_بالعيادات", 0))),
            ("عمليات الطوارئ والاستقبال", fmt_int(r.get("عمليات_الطوارئ_والإستقبال", 0))),
            ("إجمالي العمليات (داخلي وخارجي)", fmt_int(r.get("جملة_العمليات_داخلى_وخارجى", 0)))
        ],
        "4. العيادات الخارجية": [
            ("مترددي العيادات (مجاني)", fmt_int(r.get("العيادات_مجانى", 0))),
            ("مترددي العيادات (اقتصادي)", fmt_int(r.get("العيادات_إقتصادى", 0))),
            ("إجمالي مترددي العيادات", fmt_int(r.get("العيادات_الإجمالى", 0)))
        ],
        "5. المعمل والأشعة": rad_items,
        "6. العناية المركزة": [
            ("عدد أسرة العناية", fmt_flt(r.get("العناية_عدد_الأسرة", 0), 0)),
            ("خروج أحياء (عناية)", fmt_int(r.get("العناية_خروج_أحياء", 0))),
            ("خروج وفاة (عناية)", fmt_int(r.get("العناية_خروج_وفاة", 0))),
            ("أيام العلاج (عناية)", fmt_int(r.get("العناية_أيام_العلاج", 0))),
            ("نسبة إشغال العناية", f"{fmt_flt(r.get('نسبة_إشغال_العناية', 0) * 100, 1)}%")
        ],
        "7. الحضانة (المبتسرين)": [
            ("عدد الحضانات", fmt_flt(r.get("المبتسرين_عدد_الحضانات", 0), 0)),
            ("خروج أحياء (حضانة)", fmt_int(r.get("المبتسرين_خروج_أحياء", 0))),
            ("خروج وفاة (حضانة)", fmt_int(r.get("المبتسرين_خروج_وفاة", 0))),
            ("أيام العلاج (حضانة)", fmt_int(r.get("المبتسرين_أيام_العلاج", 0))),
            ("نسبة إشغال الحضانة", f"{fmt_flt(r.get('نسبة_إشغال_المبتسرين', 0) * 100, 1)}%")
        ],
        "8. القسم الداخلي": [
            ("إجمالي الأسرة الفعالة", fmt_flt(r.get("الأسرة_الإجمالى", 0), 0)),
            ("حالات الخروج (داخلي)", fmt_int(r.get("الداخلى_خروج", 0))),
            ("الوفيات (داخلي)", fmt_int(r.get("الداخلى_وفيات", 0))),
            ("أيام العلاج (داخلي)", fmt_int(r.get("الداخلى_أيام_العلاج", 0))),
            ("متوسط نسبة شغل الأسرة", f"{fmt_flt(r.get('نسبة_شغل_الأسرة', 0) * 100, 1)}%"),
            ("متوسط مدة الإقامة", f"{fmt_flt(r.get('متوسط_مدة_الإقامة', 0), 1)} يوم")
        ]
    }

    for sec in selected_sections:
        if sec in sections_dict:
            if pdf.get_y() > 250:
                pdf.add_page()
            pdf.set_fill_color(226, 232, 240)
            pdf.set_text_color(15, 76, 129)
            pdf._set_ar_font(11)
            pdf.cell(0, 8, ar(sec), border=1, ln=True, align="R", fill=True)

            pdf.set_text_color(15, 23, 42)
            pdf._set_ar_font(10)
            for label, val in sections_dict[sec]:
                pdf.cell(75, 7.5, ar(val), border=1, align="C")
                pdf.cell(115, 7.5, ar(label), border=1, align="R")
                pdf.ln()
            pdf.ln(3)

    pdf.add_signature_footer()
    return bytes(pdf.output())
