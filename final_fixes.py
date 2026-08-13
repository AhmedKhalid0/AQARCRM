import re
with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix price formatting
content = re.sub(r'<span class="price-card__amount">([^<]+)</span>', 
                 r'<span class="price-card__amount">{{ unit.price|intcomma }}</span>', 
                 content)

# Add modals_html if not present
if 'id="statusModal"' not in content:
    modals = '''
<!-- Status Change Modal -->
<div class="modal fade" id="statusModal" tabindex="-1">
    <div class="modal-dialog modal-sm modal-dialog-centered">
        <div class="modal-content" style="border-radius:var(--radius-lg); border:none;">
            <div class="modal-header border-0 pb-0">
                <h6 class="modal-title fw-bold">تغيير حالة الوحدة</h6>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <form action="{% url 'unit_status_change' pk=unit.pk %}" method="post">
                    {% csrf_token %}
                    <input type="hidden" name="status" id="statusModalId">
                    <p class="mb-3 text-muted" style="font-size:var(--fs-sm);">هل أنت متأكد من تغيير حالة الوحدة إلى <strong id="statusModalName" class="text-dark"></strong>؟</p>
                    
                    <div class="mb-3 d-none" id="clientSelectDiv">
                        <label class="form-label" style="font-size:var(--fs-sm);font-weight:600;">العميل المرتبط <span class="text-danger">*</span></label>
                        <select name="client" id="clientSelect" class="form-select form-select-sm">
                            <option value="">اختر العميل...</option>
                            {% for lead in leads %}
                            <option value="{{ lead.id }}" {% if unit.client_id == lead.id %}selected{% endif %}>{{ lead.name }} - {{ lead.phone }}</option>
                            {% endfor %}
                        </select>
                        <div class="form-text" style="font-size:0.7rem;">اختر العميل الذي تم حجز/بيع الوحدة له.</div>
                    </div>
                    
                    <button type="submit" class="btn btn-primary-custom w-100">تأكيد التغيير</button>
                </form>
            </div>
        </div>
    </div>
</div>

<!-- Upload Attachment Modal -->
<div class="modal fade" id="uploadAttachmentModal" tabindex="-1">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content" style="border-radius:var(--radius-lg); border:none;">
            <div class="modal-header border-0 pb-0">
                <h6 class="modal-title fw-bold">رفع مرفقات (PDF, صور)</h6>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <form action="{% url 'unit_attachment_upload' pk=unit.pk %}" method="post" enctype="multipart/form-data">
                    {% csrf_token %}
                    <div class="mb-3">
                        <label class="form-label" style="font-size:var(--fs-sm);font-weight:600;">الملفات</label>
                        <input type="file" name="attachments" class="form-control" multiple required>
                    </div>
                    <div class="mb-4">
                        <label class="form-label" style="font-size:var(--fs-sm);font-weight:600;">عنوان اختياري</label>
                        <input type="text" name="title" class="form-control" placeholder="مثال: مخطط الوحدة">
                    </div>
                    <button type="submit" class="btn btn-primary-custom w-100">رفع المرفقات</button>
                </form>
            </div>
        </div>
    </div>
</div>
'''
    content = content.replace('{% block extra_js %}', modals + '\n{% block extra_js %}')

# Clean up any stray </script> tags (we can remove a double </script> if it exists)
content = content.replace('</script>\n</script>', '</script>')
content = content.replace('<script>\n<script>', '<script>')

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("Applied final fixes to unit_detail.html")
