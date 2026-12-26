"""AQAR CRM - Executive AI PDF Report Generator
Converts AI analysis, strategic recommendations, charts, and data tables into pixel-perfect PDF reports.
"""
import html as html_lib
import io
import os
import re
import base64
import logging
import subprocess
import tempfile
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.timezone import now

logger = logging.getLogger(__name__)


def format_markdown_for_pdf(html_text: str) -> str:
    """Formats markdown into clean, HTML-escaped printable HTML for PDF generation."""
    if not html_text:
        return ""
    
    # Escape raw input first to prevent HTML/JS injection inside headless Chrome PDF rendering
    text = html_lib.escape(str(html_text))
    # Remove markdown link brackets [Text](/url/) -> Text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'<strong>\1</strong>', text)
    # Bold **text** -> <strong>text</strong>
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    # Numbered lists 1. Item
    text = re.sub(r'([^\n])\s+(\d+)[\.\)]\s+', r'\1\n\n\2. ', text)
    text = re.sub(r'^(\d+)[\.\)]\s+(.+)$', r'<div class="ai-list-item"><span style="color:#2563eb; font-weight:bold;">\1. </span>\2</div>', text, flags=re.MULTILINE)
    # Bullet points
    text = re.sub(r'^[•\-\*]\s+(.+)$', r'<div class="ai-list-item"><span style="color:#2563eb;">• </span>\1</div>', text, flags=re.MULTILINE)
    # Linebreaks
    text = text.replace('\n\n', '<div style="margin-top:6px;"></div>')
    text = text.replace('\n', '<br>')
    
    return text


def generate_ai_executive_pdf(message, user, request=None) -> bytes:
    """
    Renders executive_pdf_report.html and generates a pristine vector PDF.
    """
    session = message.session
    user_question = "استفسار تحليلي"
    
    # Find previous user question in the same session
    prev_user_msg = session.messages.filter(sender='user', created_at__lte=message.created_at).order_by('-created_at').first()
    if prev_user_msg:
        user_question = prev_user_msg.content

    # Extract recommendations if present in content
    full_content = message.content or ""
    summary_part = full_content
    recommendations_part = ""

    if "توصيات" in full_content or "التوصيات" in full_content:
        # Split summary from recommendations
        parts = re.split(r'(?:💡|\*\*💡|\*💡)?\s*(?:التوصيات|توصيات)\s*(?:التنفيذية|والقرارات|المقترحة)?\s*[:\n]', full_content, maxsplit=1)
        if len(parts) > 1:
            summary_part = parts[0]
            recommendations_part = parts[1]

    # System & Company Settings
    company_logo_b64 = None
    try:
        from apps.settings_app.models import SystemSettings
        sys_settings = SystemSettings.objects.first()
        if sys_settings and sys_settings.company_logo:
            logo_path = sys_settings.company_logo.path
            if os.path.exists(logo_path):
                with open(logo_path, 'rb') as img_file:
                    b64_data = base64.b64encode(img_file.read()).decode('utf-8')
                    ext = os.path.splitext(logo_path)[1].lower().replace('.', '')
                    mime = 'image/png' if ext == 'png' else ('image/jpeg' if ext in ('jpg', 'jpeg') else 'image/svg+xml')
                    company_logo_b64 = f"data:{mime};base64,{b64_data}"
    except Exception as e:
        logger.warning(f"Failed to encode company logo to base64: {e}")
        sys_settings = None

    context = {
        'message': message,
        'session': session,
        'user': user,
        'system_settings': sys_settings,
        'company_logo_b64': company_logo_b64,
        'now': now(),
        'user_question': user_question,
        'formatted_summary': format_markdown_for_pdf(summary_part),
        'recommendations': format_markdown_for_pdf(recommendations_part) if recommendations_part else "",
        'raw_data': message.raw_data_json if isinstance(message.raw_data_json, list) else [],
    }

    html = render_to_string('ai_assistant/executive_pdf_report.html', context, request=request)

    # 1. Primary: High-fidelity Headless Browser PDF generation
    browser_paths = [
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        '/usr/bin/google-chrome',
        '/usr/bin/chromium',
        '/usr/bin/chromium-browser',
    ]
    browser_exe = next((p for p in browser_paths if os.path.exists(p)), None)

    if browser_exe:
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_html = os.path.join(temp_dir, 'report.html')
                out_pdf = os.path.join(temp_dir, 'report.pdf')
                user_data = os.path.join(temp_dir, 'user_data')

                with open(temp_html, 'w', encoding='utf-8') as f:
                    f.write(html)

                cmd = [
                    browser_exe,
                    '--headless=new',
                    '--disable-gpu',
                    '--allow-file-access-from-files',
                    '--enable-local-file-accesses',
                    f'--user-data-dir={user_data}',
                    '--no-pdf-header-footer',
                    f'--print-to-pdf={out_pdf}',
                    temp_html
                ]
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
                if res.returncode == 0 and os.path.exists(out_pdf) and os.path.getsize(out_pdf) > 0:
                    with open(out_pdf, 'rb') as f:
                        return f.read()
        except Exception as e:
            print(f"[PDF Generator Error] Headless browser failed: {e}")

    # 2. Fallback: ReportLab / xhtml2pdf
    try:
        from xhtml2pdf import pisa
        result = io.BytesIO()
        pisa_status = pisa.CreatePDF(src=html, dest=result, encoding='utf-8')
        if not pisa_status.err:
            return result.getvalue()
    except Exception as e:
        print(f"[PDF Generator Fallback Error] xhtml2pdf failed: {e}")

    return None
