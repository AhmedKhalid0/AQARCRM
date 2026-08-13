import re

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add humanize
if '{% load humanize %}' not in content:
    content = content.replace('{% load i18n %}', '{% load i18n %}\n{% load humanize %}')

# 2. Add tabs
if 'data-tab="logs"' not in content:
    tabs_html = '''    <button class="unit-tabs__btn" data-tab="attachments"><i class="bi bi-paperclip me-1"></i>المرفقات ({{ unit.attachments.count }})</button>
    <button class="unit-tabs__btn" data-tab="logs"><i class="bi bi-clock-history me-1"></i>سجل التغييرات</button>
    {% if invoices %}<button class="unit-tabs__btn" data-tab="invoices"><i class="bi bi-receipt me-1"></i>الفواتير ({{ invoices|length }})</button>{% endif %}'''
    content = re.sub(r'{%\s*if\s*invoices\s*%}<button class="unit-tabs__btn" data-tab="invoices".*?{%\s*endif\s*%}', tabs_html, content, flags=re.DOTALL)

# 3. Status Dropdown
status_html = '''            <div class="dropdown d-inline-block">
                <button class="status-pill border-0 dropdown-toggle" type="button" data-bs-toggle="dropdown" aria-expanded="false" style="background:{{ unit.status.color|default:'#6b7280' }};">
                    <i class="bi bi-circle-fill" style="font-size:0.5em;"></i>{{ unit.status.name_ar }}
                </button>
                <ul class="dropdown-menu shadow-sm" style="border:none; border-radius:var(--radius-md); font-size:var(--fs-sm);">
                    {% for s in statuses %}
                    <li><a class="dropdown-item" href="#" onclick="openStatusModal('{{ s.id }}', '{{ s.name }}', '{{ s.name_ar }}')"><i class="bi bi-circle-fill me-2" style="color:{{ s.color|default:'#ccc' }}; font-size:0.6em;"></i>{{ s.name_ar }}</a></li>
                    {% endfor %}
                </ul>
            </div>'''
content = re.sub(r'<span class="status-pill".*?</span>', status_html, content, flags=re.DOTALL)

# 4. Public link
public_link = '''<a href="{% url 'unit_toggle_public' pk=unit.pk %}" class="btn btn-sm {% if unit.is_public %}btn-success{% else %}btn-outline-secondary{% endif %}"><i class="bi bi-globe me-1"></i>{% if unit.is_public %}عام{% else %}خاص{% endif %}</a>
            {% if unit.is_public %}
            <a href="{% url 'public_unit_detail' pk=unit.pk %}" target="_blank" class="btn btn-sm btn-outline-primary"><i class="bi bi-box-arrow-up-right me-1"></i>فتح الرابط</a>
            {% endif %}'''
content = re.sub(r'<a href="{% url \'unit_toggle_public\'.*?</a>', public_link, content, flags=re.DOTALL)

# 5. Prices format (find all {{ unit.price and add |intcomma if not there)
content = re.sub(r'{{ unit.price }}', '{{ unit.price|intcomma }}', content)
content = re.sub(r'{{ unit.price\|floatformat:0 }}', '{{ unit.price|floatformat:0|intcomma }}', content)

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("Done base edits")
