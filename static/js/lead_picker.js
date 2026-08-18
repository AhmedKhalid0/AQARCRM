/**
 * LeadPicker - Fast Asynchronous Typeahead Search for Leads/Clients in AQAR CRM
 * Usage:
 * new LeadPicker(containerElement, options)
 * or auto-initialize elements with class `.lead-picker-widget`
 */
class LeadPicker {
    constructor(container, options = {}) {
        this.container = typeof container === 'string' ? document.querySelector(container) : container;
        if (!this.container) return;

        this.apiUrl = options.apiUrl || this.container.dataset.apiUrl || '/leads/api/search/';
        this.fieldName = options.fieldName || this.container.dataset.fieldName || 'lead';
        this.fieldId = options.fieldId || this.container.dataset.fieldId || 'lead_id';
        this.placeholder = options.placeholder || this.container.dataset.placeholder || 'ابحث باسم العميل أو رقم الهاتف...';
        this.isRequired = options.required || this.container.dataset.required === 'true';
        this.onSelect = options.onSelect || null;
        this.onClear = options.onClear || null;

        // Preloaded / initial value
        this.selectedId = this.container.dataset.selectedId || options.selectedId || '';
        this.selectedName = this.container.dataset.selectedName || options.selectedName || '';
        this.selectedPhone = this.container.dataset.selectedPhone || options.selectedPhone || '';
        this.selectedStage = this.container.dataset.selectedStage || options.selectedStage || '';

        this.debounceTimeout = null;
        this.selectedIndex = -1;
        this.results = [];

        this.render();
        this.bindEvents();

        if (this.selectedId) {
            this.setSelection({
                id: this.selectedId,
                full_name: this.selectedName,
                phone: this.selectedPhone,
                stage: this.selectedStage
            }, false);
        }
    }

    render() {
        this.container.classList.add('lead-picker-wrapper', 'position-relative');
        this.container.innerHTML = `
            <input type="hidden" name="${this.fieldName}" id="${this.fieldId}" value="${this.selectedId}">
            
            <!-- Selected Client Card (Visible when client is chosen) -->
            <div class="lead-picker-selected d-none p-2 px-3 rounded-3 border bg-white d-flex justify-content-between align-items-center shadow-sm">
                <div class="d-flex align-items-center gap-2 overflow-hidden">
                    <div class="lead-avatar rounded-circle bg-primary bg-opacity-10 text-primary fw-bold d-flex align-items-center justify-content-center flex-shrink-0" style="width: 36px; height: 36px; font-size: 0.9rem;">
                        <i class="bi bi-person-fill"></i>
                    </div>
                    <div class="text-truncate">
                        <div class="fw-bold text-dark text-truncate lead-name"></div>
                        <div class="small text-muted d-flex gap-2 align-items-center">
                            <span class="lead-phone" dir="ltr"></span>
                            <span class="badge bg-secondary bg-opacity-25 text-dark rounded-pill px-2 py-0 lead-stage d-none"></span>
                        </div>
                    </div>
                </div>
                <button type="button" class="btn btn-sm btn-outline-danger border-0 rounded-circle lead-clear-btn" title="تغيير / إزالة العميل" style="width: 32px; height: 32px;">
                    <i class="bi bi-x-lg"></i>
                </button>
            </div>

            <!-- Search Input (Visible when no client is chosen) -->
            <div class="lead-picker-search position-relative">
                <div class="input-group">
                    <span class="input-group-text bg-white border-end-0 text-muted">
                        <i class="bi bi-search"></i>
                    </span>
                    <input type="text" class="form-control border-start-0 lead-search-input" 
                           placeholder="${this.placeholder}" 
                           autocomplete="off" 
                           aria-autocomplete="list">
                    <span class="input-group-text bg-white border-start-0 lead-spinner d-none">
                        <span class="spinner-border spinner-border-sm text-primary" role="status"></span>
                    </span>
                </div>

                <!-- Dropdown Results -->
                <div class="lead-picker-dropdown position-absolute w-100 shadow-lg rounded-3 bg-white border mt-1 d-none" 
                     style="z-index: 1050; max-height: 280px; overflow-y: auto;">
                    <ul class="list-group list-group-flush mb-0 lead-results-list"></ul>
                </div>
            </div>
        `;

        this.hiddenInput = this.container.querySelector(`input[name="${this.fieldName}"]`);
        this.selectedCard = this.container.querySelector('.lead-picker-selected');
        this.searchContainer = this.container.querySelector('.lead-picker-search');
        this.searchInput = this.container.querySelector('.lead-search-input');
        this.spinner = this.container.querySelector('.lead-spinner');
        this.dropdown = this.container.querySelector('.lead-picker-dropdown');
        this.resultsList = this.container.querySelector('.lead-results-list');
        this.clearBtn = this.container.querySelector('.lead-clear-btn');
    }

    bindEvents() {
        // Typing in search input
        this.searchInput.addEventListener('input', (e) => {
            clearTimeout(this.debounceTimeout);
            const query = e.target.value.trim();
            this.debounceTimeout = setTimeout(() => {
                this.performSearch(query);
            }, 250);
        });

        // Focus search input: show recent/search
        this.searchInput.addEventListener('focus', () => {
            if (this.results.length > 0) {
                this.showDropdown();
            } else {
                this.performSearch(this.searchInput.value.trim());
            }
        });

        // Clear Selection
        this.clearBtn.addEventListener('click', () => {
            this.clearSelection();
        });

        // Click Outside to Close Dropdown
        document.addEventListener('click', (e) => {
            if (!this.container.contains(e.target)) {
                this.hideDropdown();
            }
        });

        // Keyboard Navigation
        this.searchInput.addEventListener('keydown', (e) => {
            const items = this.resultsList.querySelectorAll('.lead-result-item');
            if (items.length === 0) return;

            if (e.key === 'ArrowDown') {
                e.preventDefault();
                this.selectedIndex = (this.selectedIndex + 1) % items.length;
                this.updateActiveItem(items);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                this.selectedIndex = (this.selectedIndex - 1 + items.length) % items.length;
                this.updateActiveItem(items);
            } else if (e.key === 'Enter') {
                e.preventDefault();
                if (this.selectedIndex >= 0 && items[this.selectedIndex]) {
                    items[this.selectedIndex].click();
                }
            } else if (e.key === 'Escape') {
                this.hideDropdown();
            }
        });
    }

    async performSearch(query) {
        this.spinner.classList.remove('d-none');
        try {
            const url = new URL(this.apiUrl, window.location.origin);
            if (query) url.searchParams.set('q', query);
            url.searchParams.set('limit', 15);

            const res = await fetch(url, {
                headers: { 'X-Requested-With': 'XMLHttpRequest' }
            });
            const data = await res.json();
            this.results = data.results || [];
            this.renderResults();
        } catch (err) {
            console.error('Lead search error:', err);
        } finally {
            this.spinner.classList.add('d-none');
        }
    }

    renderResults() {
        this.selectedIndex = -1;
        this.resultsList.innerHTML = '';

        if (this.results.length === 0) {
            this.resultsList.innerHTML = `
                <li class="list-group-item text-center text-muted py-3 small">
                    <i class="bi bi-person-x me-1"></i>لا توجد نتائج مطابقة
                </li>
            `;
            this.showDropdown();
            return;
        }

        this.results.forEach((lead, idx) => {
            const li = document.createElement('li');
            li.className = 'list-group-item list-group-item-action p-2 px-3 d-flex justify-content-between align-items-center lead-result-item';
            li.style.cursor = 'pointer';
            li.dataset.index = idx;
            
            li.innerHTML = `
                <div class="d-flex align-items-center gap-2 overflow-hidden">
                    <div class="rounded-circle bg-light text-dark fw-bold d-flex align-items-center justify-content-center flex-shrink-0" style="width: 32px; height: 32px; font-size: 0.8rem;">
                        ${(lead.full_name || 'ع').charAt(0)}
                    </div>
                    <div class="text-truncate">
                        <div class="fw-bold text-dark text-truncate small">${lead.full_name}</div>
                        <div class="text-muted" style="font-size: 0.75rem;" dir="ltr">${lead.phone || lead.email || 'بدون هاتف'}</div>
                    </div>
                </div>
                <div>
                    ${lead.stage ? `<span class="badge rounded-pill px-2" style="background-color: ${lead.stage_color || '#64748b'}; font-size: 0.7rem;">${lead.stage}</span>` : ''}
                </div>
            `;

            li.addEventListener('click', () => {
                this.setSelection(lead);
            });

            this.resultsList.appendChild(li);
        });

        this.showDropdown();
    }

    updateActiveItem(items) {
        items.forEach((item, idx) => {
            if (idx === this.selectedIndex) {
                item.classList.add('active', 'bg-primary', 'text-white');
                item.scrollIntoView({ block: 'nearest' });
            } else {
                item.classList.remove('active', 'bg-primary', 'text-white');
            }
        });
    }

    showDropdown() {
        this.dropdown.classList.remove('d-none');
    }

    hideDropdown() {
        this.dropdown.classList.add('d-none');
    }

    setSelection(lead, triggerCallback = true) {
        this.hiddenInput.value = lead.id || '';
        this.selectedCard.querySelector('.lead-name').textContent = lead.full_name || '';
        this.selectedCard.querySelector('.lead-phone').textContent = lead.phone || '';
        
        const stageEl = this.selectedCard.querySelector('.lead-stage');
        if (lead.stage) {
            stageEl.textContent = lead.stage;
            stageEl.classList.remove('d-none');
        } else {
            stageEl.classList.add('d-none');
        }

        this.selectedCard.classList.remove('d-none');
        this.searchContainer.classList.add('d-none');
        this.hideDropdown();

        if (triggerCallback && typeof this.onSelect === 'function') {
            this.onSelect(lead);
        }
    }

    clearSelection() {
        this.hiddenInput.value = '';
        this.selectedCard.classList.add('d-none');
        this.searchContainer.classList.remove('d-none');
        this.searchInput.value = '';
        this.searchInput.focus();

        if (typeof this.onClear === 'function') {
            this.onClear();
        }
    }
}

// Global initialization helper
function initAllLeadPickers() {
    // 1. Direct widget elements
    document.querySelectorAll('.lead-picker-widget').forEach(el => {
        if (!el.dataset.initialized) {
            el.dataset.initialized = 'true';
            new LeadPicker(el);
        }
    });

    // 2. Select elements marked for autocomplete upgrade
    document.querySelectorAll('select.lead-autocomplete-select').forEach(selectEl => {
        if (selectEl.dataset.initialized) return;
        selectEl.dataset.initialized = 'true';

        const selectedOption = selectEl.options[selectEl.selectedIndex];
        const selectedId = selectEl.value;
        const selectedText = selectedOption && selectedOption.value ? selectedOption.text : '';

        const wrapper = document.createElement('div');
        wrapper.className = 'lead-picker-widget';
        wrapper.dataset.fieldName = selectEl.name;
        wrapper.dataset.fieldId = selectEl.id || selectEl.name;
        wrapper.dataset.required = selectEl.required ? 'true' : 'false';
        if (selectedId) {
            wrapper.dataset.selectedId = selectedId;
            wrapper.dataset.selectedName = selectedText.split('(')[0].trim();
            const phoneMatch = selectedText.match(/\((.*?)\)/);
            if (phoneMatch) wrapper.dataset.selectedPhone = phoneMatch[1];
        }

        selectEl.parentNode.insertBefore(wrapper, selectEl);
        selectEl.remove();
        new LeadPicker(wrapper);
    });
}

window.LeadPicker = LeadPicker;
window.initAllLeadPickers = initAllLeadPickers;

document.addEventListener('DOMContentLoaded', initAllLeadPickers);
