with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('<script>\nfunction openStatusModal', 'function openStatusModal')
content = content.replace('</script>\n</script>\n{% endblock %}', '</script>\n{% endblock %}')

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("Fixed JS syntax error")
