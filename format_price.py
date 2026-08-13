import re
with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('{{ unit.price|floatformat:0|intcomma }}', '{{ price_formatted }}')
content = content.replace('{{ unit.price|intcomma }}', '{{ price_formatted }}')

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)

with open('d:\\AQARCRM\\apps\\projects\\views.py', 'r', encoding='utf-8') as f:
    views_content = f.read()

views_content = views_content.replace("'audit_logs': audit_logs,", "'audit_logs': audit_logs,\n        'price_formatted': '{:,.0f}'.format(unit.price),")

with open('d:\\AQARCRM\\apps\\projects\\views.py', 'w', encoding='utf-8') as f:
    f.write(views_content)

print("Formatted price explicitly in backend")
