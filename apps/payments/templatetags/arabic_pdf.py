from django import template
import arabic_reshaper
from bidi.algorithm import get_display

register = template.Library()

@register.filter(name='ar_pdf')
def arabic_pdf_filter(text):
    """Reshape and reorder Arabic text for ReportLab/xhtml2pdf rendering."""
    if not text:
        return ''
    try:
        text_str = str(text)
        reshaped = arabic_reshaper.reshape(text_str)
        return get_display(reshaped)
    except Exception:
        return text
