with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

# The content between <!-- ═══════════ TAB: ATTACHMENTS ═══════════ --> and <!-- Status Change Modal -->
import re
match = re.search(r'<!-- ═══════════ TAB: ATTACHMENTS ═══════════ -->(.*?)<!-- Status Change Modal -->', content, re.DOTALL)
if match:
    tabs_content = match.group(0).replace('<!-- Status Change Modal -->', '')
    
    # Remove it from the current position
    content = content.replace(tabs_content, '')
    
    # Insert it right before <!-- ═══ ADD FEATURE MODAL ═══ -->
    content = content.replace('<!-- ═══ ADD FEATURE MODAL ═══ -->', tabs_content + '\n<!-- ═══ ADD FEATURE MODAL ═══ -->')
    
    with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Moved tabs inside block content")
else:
    print("Match not found")
