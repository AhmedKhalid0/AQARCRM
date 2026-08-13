import re

with open('d:\\AQARCRM\\apps\\projects\\admin.py', 'r', encoding='utf-8') as f:
    content = f.read()

if 'UnitAttachmentInline' not in content:
    inline = '''class UnitAttachmentInline(admin.TabularInline):
    model = UnitAttachment
    extra = 1
    fields = ('title', 'file')

'''
    content = content.replace('class UnitFeatureInline', inline + 'class UnitFeatureInline')
    content = content.replace('inlines = [UnitImageInline, UnitFeatureInline, UnitPricingInline]', 'inlines = [UnitImageInline, UnitAttachmentInline, UnitFeatureInline, UnitPricingInline]')
    content = content.replace('UnitFeature,', 'UnitFeature, UnitAttachment,')
    
    with open('d:\\AQARCRM\\apps\\projects\\admin.py', 'w', encoding='utf-8') as f:
        f.write(content)
print("Admin updated")
