import re

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix calcPrice value
content = content.replace('<input type="number" id="calcPrice" class="form-control" dir="ltr" step="1" value="{{ price_formatted }}">', 
                          '<input type="number" id="calcPrice" class="form-control" dir="ltr" step="1" value="{{ unit.price|floatformat:0 }}">')

# Move modals inside block content
# Find everything from <!-- Status Change Modal --> to just before {% block extra_js %}
match = re.search(r'<!-- Status Change Modal -->.*?</div>\s*(?=<!-- Status Change Modal -->|{% block extra_js %})', content, re.DOTALL)
if match:
    modals_html = match.group(0)
    # Remove from current location
    content = content.replace(modals_html, '')
    
    # Insert right before {% endblock %} of content block
    # We know the lightbox ends right before {% endblock %}
    content = content.replace('{% endblock %}\n\n{% block extra_js %}', modals_html + '\n{% endblock %}\n\n{% block extra_js %}')
    
    with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Fixed modals and calcPrice")
else:
    print("Modals not found")
