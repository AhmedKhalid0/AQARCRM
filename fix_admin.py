import re
with open('d:\\AQARCRM\\apps\\projects\\admin.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('UnitFeature,', 'UnitFeature, UnitAttachment,')
if 'UnitAttachment,' not in content:
    content = content.replace('from .models import', 'from .models import UnitAttachment,')

with open('d:\\AQARCRM\\apps\\projects\\admin.py', 'w', encoding='utf-8') as f:
    f.write(content)
