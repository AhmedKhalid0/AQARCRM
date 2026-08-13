import re

with open('d:\\AQARCRM\\apps\\projects\\views.py', 'r', encoding='utf-8') as f:
    views_content = f.read()

# I need to insert the human-readable logs parsing right after audit_logs is queried
query_str = "audit_logs = LogEntry.objects.filter(content_type=unit_ct, object_pk=str(unit.pk)).order_by('-timestamp')"

parse_logic = """    audit_logs = LogEntry.objects.filter(content_type=unit_ct, object_pk=str(unit.pk)).order_by('-timestamp')

    FIELD_TRANSLATIONS = {
        'status': 'حالة الوحدة',
        'is_public': 'الظهور العام',
        'price': 'السعر',
        'client': 'العميل',
        'area': 'المساحة',
        'bedrooms': 'غرف النوم',
        'bathrooms': 'الحمامات',
    }
    from .models import UnitStatus
    status_map = {str(s.id): s.name_ar for s in UnitStatus.objects.all()}

    for log in audit_logs:
        log.human_changes = []
        actor_name = 'نظام'
        if log.actor:
            actor_name = log.actor.get_full_name() or log.actor.username
            
        if log.action == 0:
            log.human_changes.append(f"قام {actor_name} بإنشاء الوحدة")
        elif log.changes_dict:
            for k, v in log.changes_dict.items():
                if k in ['id', 'updated_at', 'created_at', 'project', 'unit_type', 'unit_number']:
                    continue
                    
                field_name = FIELD_TRANSLATIONS.get(k, k)
                old_val = str(v[0])
                new_val = str(v[1])
                
                if k == 'status':
                    new_val = status_map.get(new_val, new_val) if new_val != 'None' else 'بدون حالة'
                elif k == 'is_public':
                    new_val = 'عام' if new_val == 'True' else 'خاص'
                    
                if new_val == 'None':
                    new_val = 'فارغ'
                    
                log.human_changes.append(f"قام {actor_name} بتغيير {field_name} إلى {new_val}")
"""

if "log.human_changes = []" not in views_content:
    views_content = views_content.replace(query_str, parse_logic)
    with open('d:\\AQARCRM\\apps\\projects\\views.py', 'w', encoding='utf-8') as f:
        f.write(views_content)
    print("Injected human readable logic into views.py")
else:
    print("Logic already exists")

