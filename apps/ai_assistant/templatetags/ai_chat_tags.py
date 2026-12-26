import re
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe
from apps.ai_assistant.services.data_formatter import get_column_arabic_title, format_table_cell_value

register = template.Library()


@register.filter(name='col_title_ar')
def col_title_ar_filter(value):
    """Template filter to get friendly Arabic title for column name."""
    return get_column_arabic_title(value)


@register.filter(name='format_cell')
def format_cell_filter(val, col_key=''):
    """Template filter to format cell content nicely."""
    return format_table_cell_value(val, col_key)


@register.filter(name='get_dict_item')
def get_dict_item(dictionary, key):
    """Allows dictionary key lookup in Django templates."""
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return ''


@register.filter(name='format_ai_markdown')
def format_ai_markdown_filter(text):
    """Formats AI Assistant responses into luxurious, structured Arabic HTML with strict XSS escaping."""
    if not text:
        return ''
    
    formatted = str(text)
    
    # 0. Clean suggestions technical tags
    formatted = re.sub(r'\[SUGGESTIONS:\s*[^\]]+\]', '', formatted, flags=re.IGNORECASE)

    # 0b. Strictly HTML-escape all raw text BEFORE inserting trusted Markdown/Bootstrap HTML tags
    formatted = escape(formatted)
    
    # 1. Convert CRM Links [Title](/path/to/) to rich CRM Badges
    def replace_link(match):
        title = match.group(1)
        url = match.group(2).strip()
        
        valid_lead = re.match(r'^/leads/([1-9]\d*)/?$', url)
        valid_contract = re.match(r'^/contracts/([1-9]\d*)/?$', url)
        valid_project = re.match(r'^/projects/([1-9]\d*)/?$', url)
        valid_unit = re.match(r'^/(?:projects/units|units)/([1-9]\d*)/?$', url)
        
        if not (valid_lead or valid_contract or valid_project or valid_unit):
            return f'<strong class="fw-bold text-dark">{title}</strong>'
            
        if valid_contract:
            clean_url = f'/contracts/{valid_contract.group(1)}/'
            icon = 'bi-file-earmark-text-fill text-success'
            badge = 'bg-success bg-opacity-10 text-success border border-success border-opacity-25'
        elif valid_lead:
            clean_url = f'/leads/{valid_lead.group(1)}/'
            icon = 'bi-person-fill text-primary'
            badge = 'bg-primary bg-opacity-10 text-primary border border-primary border-opacity-25'
        elif valid_project:
            clean_url = f'/projects/{valid_project.group(1)}/'
            icon = 'bi-buildings-fill text-info'
            badge = 'bg-info bg-opacity-10 text-dark border border-info border-opacity-25'
        else:
            clean_url = f'/projects/units/{valid_unit.group(1)}/'
            icon = 'bi-door-open-fill text-warning'
            badge = 'bg-warning bg-opacity-10 text-dark border border-warning border-opacity-25'
            
        return f'<a href="{clean_url}" class="crm-badge-link badge {badge} text-decoration-none px-2 py-0.5 mx-1 rounded-2 d-inline-flex align-items-center gap-1 shadow-2xs hover-scale align-middle" target="_blank"><i class="bi {icon}"></i> <span>{title}</span></a>'
        
    formatted = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', replace_link, formatted)
    
    # 2. Bold **text**
    formatted = re.sub(r'\*\*([^*]+)\*\*', r'<strong class="fw-bold text-dark">\1</strong>', formatted)
    
    # 3. Split inline numbered items 1. , 2. , etc.
    formatted = re.sub(r'(?:[^\n]|\A)\s+(\d+)[\.\)]\s+', r'\n\n\1. ', formatted)
    formatted = re.sub(r'(?:[^\n]|\A)\s+([•\*])\s+', r'\n\n\1 ', formatted)
    
    # 4. Recommendations Box
    if 'التوصيات' in formatted or 'توصيات' in formatted:
        formatted = re.sub(
            r'(?:💡|\*💡|\*\*💡)?\s*(?:التوصيات|توصيات)\s*(?:والقرارات|التنفيذية|الاستراتيجية|المقترحة)?\s*[:\n]',
            r'\n\n<div class="ai-recommendations-box p-3 my-3 rounded-3 border-start border-4 border-success bg-success bg-opacity-10 shadow-2xs"><div class="fw-bold text-success mb-2 d-flex align-items-center gap-1.5"><i class="bi bi-lightbulb-fill text-warning"></i> <span>التوصيات والقرارات الاستراتيجية المقترحة:</span></div>',
            formatted
        )
    
    # 5. Numbered items into luxury cards
    formatted = re.sub(
        r'^(\d+)[\.\)]\s+(.+)$',
        r'<div class="ai-list-card p-2.5 my-2 rounded-3 border bg-white shadow-2xs d-flex align-items-start gap-2"><span class="badge bg-primary rounded-pill px-2 py-1 fw-bold" style="font-size:0.75rem; min-width: 22px; text-align: center;">\1</span><div class="flex-fill" style="line-height:1.8;">\2</div></div>',
        formatted,
        flags=re.MULTILINE
    )
    
    # 6. Bullet items
    formatted = re.sub(
        r'^[•\-\*]\s+(.+)$',
        r'<div class="ai-bullet-item my-1.5 d-flex align-items-start gap-2 ps-2"><i class="bi bi-check2-circle text-success mt-1"></i><div class="flex-fill" style="line-height:1.7;">\1</div></div>',
        formatted,
        flags=re.MULTILINE
    )
    
    # 7. Linebreaks
    formatted = formatted.replace('\n\n', '<div class="my-2"></div>')
    formatted = formatted.replace('\n', '<br>')
    
    return mark_safe(formatted)
