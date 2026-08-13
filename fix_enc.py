with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

import re
content = re.sub(r"if \(\['Reserved', 'Sold', '[^']+', '[^']+'\]\.includes\(nameEn\) \|\| \['Reserved', 'Sold', '[^']+', '[^']+'\]\.includes\(nameAr\)\)", "if (['Reserved', 'Sold', 'محجوز', 'مباع'].includes(nameEn) || ['Reserved', 'Sold', 'محجوز', 'مباع'].includes(nameAr))", content)

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("Fixed JS encoding")
