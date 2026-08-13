import re
with open('d:\\AQARCRM\\config\\settings\\base.py', 'r', encoding='utf-8') as f:
    content = f.read()

if 'USE_THOUSAND_SEPARATOR' not in content:
    content = content.replace('USE_L10N = True', 'USE_L10N = True\nUSE_THOUSAND_SEPARATOR = True')
    with open('d:\\AQARCRM\\config\\settings\\base.py', 'w', encoding='utf-8') as f:
        f.write(content)
print("Updated settings")
