import re

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'r', encoding='utf-8') as f:
    content = f.read()

attachments_tab = '''
<!-- ═══════════ TAB: ATTACHMENTS ═══════════ -->
<div class="tab-pane" id="tab-attachments">
    <div class="d-flex justify-content-between align-items-center mb-4">
        <h5 class="fw-bold mb-0">المرفقات والمستندات</h5>
        <button class="btn btn-primary-custom btn-sm" data-bs-toggle="modal" data-bs-target="#uploadAttachmentModal">
            <i class="bi bi-upload me-1"></i>رفع ملف
        </button>
    </div>
    <div class="row g-3">
        {% for att in attachments %}
        <div class="col-md-4 col-sm-6">
            <div class="card border-0 shadow-sm h-100" style="border-radius:var(--radius-md);">
                <div class="card-body d-flex align-items-center gap-3">
                    <div style="width:48px;height:48px;border-radius:var(--radius-sm);background:var(--primary-50);color:var(--primary-600);display:flex;align-items:center;justify-content:center;font-size:1.5rem;">
                        {% if att.is_pdf %}<i class="bi bi-file-earmark-pdf"></i>
                        {% elif att.is_image %}<i class="bi bi-file-earmark-image"></i>
                        {% else %}<i class="bi bi-file-earmark-text"></i>{% endif %}
                    </div>
                    <div style="flex:1;min-width:0;">
                        <h6 class="mb-1 text-truncate" style="font-size:var(--fs-sm);font-weight:600;">{{ att.title }}</h6>
                        <div class="text-muted" style="font-size:0.7rem;">{{ att.created_at|date:"Y/m/d" }}</div>
                    </div>
                    <a href="{{ att.file.url }}" target="_blank" class="btn btn-sm btn-outline-secondary rounded-circle" style="width:32px;height:32px;padding:0;display:flex;align-items:center;justify-content:center;"><i class="bi bi-download"></i></a>
                </div>
            </div>
        </div>
        {% empty %}
        <div class="col-12 text-center text-muted py-5">
            <i class="bi bi-folder-x" style="font-size:2rem;opacity:0.5;"></i>
            <p class="mt-2 mb-0">لا توجد مرفقات حتى الآن.</p>
        </div>
        {% endfor %}
    </div>
</div>
'''

logs_tab = '''
<!-- ═══════════ TAB: AUDIT LOGS ═══════════ -->
<div class="tab-pane" id="tab-logs">
    <div class="card border-0 shadow-sm" style="border-radius:var(--radius-md);">
        <div class="card-body p-0">
            <div class="table-responsive">
                <table class="table table-hover align-middle mb-0" style="font-size:var(--fs-sm);">
                    <thead style="background:var(--neutral-50);">
                        <tr>
                            <th class="border-0 px-4 py-3">التاريخ والوقت</th>
                            <th class="border-0 px-4 py-3">المستخدم</th>
                            <th class="border-0 px-4 py-3">نوع الإجراء</th>
                            <th class="border-0 px-4 py-3">التفاصيل</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for log in audit_logs %}
                        <tr>
                            <td class="px-4 py-3 text-muted">{{ log.timestamp|date:"Y/m/d H:i" }}</td>
                            <td class="px-4 py-3 fw-bold">{{ log.actor.get_full_name|default:log.actor.username|default:"نظام" }}</td>
                            <td class="px-4 py-3">
                                {% if log.action == 0 %}<span class="badge bg-success">إنشاء</span>
                                {% elif log.action == 1 %}<span class="badge bg-warning text-dark">تعديل</span>
                                {% elif log.action == 2 %}<span class="badge bg-danger">حذف</span>
                                {% else %}<span class="badge bg-secondary">غير معروف</span>{% endif %}
                            </td>
                            <td class="px-4 py-3">
                                <ul class="mb-0 ps-3" style="font-size:0.8rem;color:var(--neutral-600);">
                                    {% for key, values in log.changes_dict.items %}
                                        <li><strong>{{ key }}:</strong> <span class="text-danger text-decoration-line-through">{{ values.0 }}</span> <i class="bi bi-arrow-left mx-1"></i> <span class="text-success">{{ values.1 }}</span></li>
                                    {% empty %}
                                        <li class="text-muted">بدون تفاصيل</li>
                                    {% endfor %}
                                </ul>
                            </td>
                        </tr>
                        {% empty %}
                        <tr><td colspan="4" class="text-center py-4 text-muted">لا توجد سجلات.</td></tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
</div>
'''

modals_html = '''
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

js_html = '''
<script>
function openStatusModal(id, nameEn, nameAr) {
    document.getElementById('statusModalId').value = id;
    document.getElementById('statusModalName').innerText = nameAr;
    
    var clientDiv = document.getElementById('clientSelectDiv');
    var clientSelect = document.getElementById('clientSelect');
    
    // Show client dropdown if status is Reserved or Sold
    if (['Reserved', 'Sold', 'محجوز', 'مباع'].includes(nameEn) || ['Reserved', 'Sold', 'محجوز', 'مباع'].includes(nameAr)) {
        clientDiv.classList.remove('d-none');
        clientSelect.required = true;
    } else {
        clientDiv.classList.add('d-none');
        clientSelect.required = false;
        clientSelect.value = '';
    }
    
    var modal = new bootstrap.Modal(document.getElementById('statusModal'));
    modal.show();
}
</script>
'''

# Insert tabs content just before the modals (or at the end of tabs list)
if 'id="tab-attachments"' not in content:
    content = content.replace('{% block extra_js %}', attachments_tab + logs_tab + '\n{% block extra_js %}')

if 'id="statusModal"' not in content:
    content = content.replace('<!-- Add Feature Modal -->', modals_html + '\n<!-- Add Feature Modal -->')

if 'function openStatusModal' not in content:
    content = content.replace('</script>\n{% endblock %}', js_html + '</script>\n{% endblock %}')

with open('d:\\AQARCRM\\templates\\projects\\unit_detail.html', 'w', encoding='utf-8') as f:
    f.write(content)
print("Done tabs edits")
