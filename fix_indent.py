with open('d:\\AQARCRM\\apps\\projects\\views.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.startswith('        audit_logs = LogEntry.objects.filter'):
        lines[i] = line.replace('        audit_logs =', '    audit_logs =')
        break

with open('d:\\AQARCRM\\apps\\projects\\views.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)
print("Fixed indentation")
