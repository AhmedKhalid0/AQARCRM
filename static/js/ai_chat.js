/**
 * AQAR CRM - ChatGPT Exact AI Assistant Workspace & Executive Analyst
 * ChatGPT Centered Home Form + Conversation Stream + CRM Deep-Links + Live Typewriter Streaming + Responsive Chart.js
 */

const aiChartInstances = new Map();

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Parses Markdown bolding, bullets, and converts CRM URLs into interactive action badges.
 */
function renderMarkdownContent(htmlContent) {
    if (!htmlContent) return '';

    let formatted = htmlContent;

    // 0. Remove any internal technical tags like [SUGGESTIONS: ...]
    formatted = formatted.replace(/\[SUGGESTIONS:\s*[^\]]+\]/gi, '');

    // 1. Convert Markdown Links [Title](/path/to/) to rich CRM Badges
    formatted = formatted.replace(/\[([^\]]+)\]\(([^)]+)\)/g, function(match, title, rawUrl) {
        const url = rawUrl ? rawUrl.trim() : '';
        
        // Strict integer ID regex validation for valid CRM endpoints
        const validLeadMatch = url.match(/^\/leads\/([1-9]\d*)\/?$/);
        const validContractMatch = url.match(/^\/contracts\/([1-9]\d*)\/?$/);
        const validProjectMatch = url.match(/^\/projects\/([1-9]\d*)\/?$/);
        const validUnitMatch = url.match(/^\/(?:projects\/units|units)\/([1-9]\d*)\/?$/);

        if (!validLeadMatch && !validContractMatch && !validProjectMatch && !validUnitMatch) {
            return `<strong class="fw-bold text-dark">${title}</strong>`;
        }

        let iconClass = 'bi-link-45deg';
        let badgeClass = 'bg-primary bg-opacity-10 text-primary border border-primary border-opacity-25';
        let cleanUrl = url;

        if (validContractMatch) {
            cleanUrl = `/contracts/${validContractMatch[1]}/`;
            iconClass = 'bi-file-earmark-text-fill text-success';
            badgeClass = 'bg-success bg-opacity-10 text-success border border-success border-opacity-25';
        } else if (validLeadMatch) {
            cleanUrl = `/leads/${validLeadMatch[1]}/`;
            iconClass = 'bi-person-fill text-primary';
            badgeClass = 'bg-primary bg-opacity-10 text-primary border border-primary border-opacity-25';
        } else if (validProjectMatch) {
            cleanUrl = `/projects/${validProjectMatch[1]}/`;
            iconClass = 'bi-buildings-fill text-info';
            badgeClass = 'bg-info bg-opacity-10 text-dark border border-info border-opacity-25';
        } else if (validUnitMatch) {
            cleanUrl = `/projects/units/${validUnitMatch[1]}/`;
            iconClass = 'bi-door-open-fill text-warning';
            badgeClass = 'bg-warning bg-opacity-10 text-dark border border-warning border-opacity-25';
        }

        return `<a href="${cleanUrl}" class="crm-badge-link badge ${badgeClass} text-decoration-none px-2 py-0.5 mx-1 rounded-2 d-inline-flex align-items-center gap-1 shadow-2xs hover-scale align-middle" target="_blank">
            <i class="bi ${iconClass}"></i> <span>${title}</span>
        </a>`;
    });

    // 2. Bold text **text**
    formatted = formatted.replace(/\*\*([^*]+)\*\*/g, '<strong class="fw-bold text-dark">$1</strong>');

    // 3. Automatically split inline numbered sequences (e.g. "كالتالي: 1. اسم 2. اسم") into distinct lines
    formatted = formatted.replace(/(?:[^\n]|\A)\s+(\d+)[\.\)]\s+/g, '\n\n$1. ');
    formatted = formatted.replace(/(?:[^\n]|\A)\s+([•\*])\s+/g, '\n\n$1 ');

    // 4. Highlight Recommendations Box
    if (formatted.includes('التوصيات') || formatted.includes('توصيات')) {
        formatted = formatted.replace(
            /(?:💡|\*💡|\*\*💡)?\s*(?:التوصيات|توصيات)\s*(?:والقرارات|التنفيذية|الاستراتيجية|المقترحة)?\s*[:\n]/g,
            '\n\n<div class="ai-recommendations-box p-3 my-3 rounded-3 border-start border-4 border-success bg-success bg-opacity-10 shadow-2xs"><div class="fw-bold text-success mb-2 d-flex align-items-center gap-1.5"><i class="bi bi-lightbulb-fill text-warning"></i> <span>التوصيات والقرارات الاستراتيجية المقترحة:</span></div>'
        );
    }

    // 5. Numbered lists (e.g. 1. text \n 2. text) into luxury clean cards matching the PDF
    formatted = formatted.replace(/^(\d+)[\.\)]\s+(.+)$/gm, '<div class="ai-list-card p-2.5 my-2 rounded-3 border bg-white shadow-2xs d-flex align-items-start gap-2"><span class="badge bg-primary rounded-pill px-2 py-1 fw-bold" style="font-size: 0.75rem; min-width: 22px; text-align: center;">$1</span><div class="flex-fill" style="line-height: 1.8;">$2</div></div>');

    // 6. Bullet points (• item, * item, - item at start of line)
    formatted = formatted.replace(/^[•\-\*]\s+(.+)$/gm, '<div class="ai-bullet-item my-1.5 d-flex align-items-start gap-2 ps-2"><i class="bi bi-check2-circle text-success mt-1"></i><div class="flex-fill" style="line-height: 1.7;">$1</div></div>');

    // 7. Paragraphs & Line Breaks
    formatted = formatted.replace(/\n\n/g, '<div class="my-2"></div>');
    formatted = formatted.replace(/\n/g, '<br>');

    return formatted;
}

/**
 * Initializes and styles markdown in already rendered message bubbles.
 */
function initMarkdownRendering(container = document) {
    const textEls = container.querySelectorAll('.ai-text-content:not([data-rendered="true"])');
    textEls.forEach((el) => {
        const raw = el.innerHTML;
        el.innerHTML = renderMarkdownContent(raw);
        el.setAttribute('data-rendered', 'true');
        el.style.opacity = '1';
        el.style.visibility = 'visible';
    });
}

/**
 * Live Typewriter Streaming Effect for AI responses (ChatGPT / Gemini / Claude Style)
 * Reveals text progressively from the TOP before gracefully fading in Charts and Tables.
 */
function streamAiResponseText(botMsgEl, onComplete) {
    if (!botMsgEl) {
        if (onComplete) onComplete();
        return;
    }

    const textEl = botMsgEl.querySelector('.ai-text-content');
    if (!textEl || textEl.dataset.streamed === 'true') {
        initAiCharts(botMsgEl);
        if (onComplete) onComplete();
        return;
    }

    botMsgEl.dataset.streamed = 'true';
    textEl.dataset.streamed = 'true';

    const fullHtml = renderMarkdownContent(textEl.innerHTML.trim());
    textEl.setAttribute('data-rendered', 'true');

    // Hide charts, tables, and footer during typewriter phase
    const chartEl = botMsgEl.querySelector('.ai-chart-container');
    const tableEl = botMsgEl.querySelector('.ai-data-table-wrapper');
    const footerEl = botMsgEl.querySelector('.chatgpt-response-card > div.border-top');

    if (chartEl) { chartEl.style.display = 'none'; chartEl.style.opacity = '0'; }
    if (tableEl) { tableEl.style.display = 'none'; tableEl.style.opacity = '0'; }
    if (footerEl) { footerEl.style.display = 'none'; footerEl.style.opacity = '0'; }

    textEl.innerHTML = '';
    const cursor = document.createElement('span');
    cursor.className = 'ai-typing-cursor';
    cursor.textContent = ' ▋';
    textEl.appendChild(cursor);

    // Tokenize HTML into tags and text characters
    const tokens = [];
    let i = 0;
    while (i < fullHtml.length) {
        if (fullHtml[i] === '<') {
            const endIdx = fullHtml.indexOf('>', i);
            if (endIdx !== -1) {
                tokens.push(fullHtml.substring(i, endIdx + 1));
                i = endIdx + 1;
                continue;
            }
        }
        tokens.push(fullHtml[i]);
        i++;
    }

    let tokenIdx = 0;
    let accumulatedHtml = '';
    // High-speed adaptive typing speed
    const tickSpeed = tokens.length > 600 ? 5 : (tokens.length > 250 ? 9 : 14);

    function typeNextBatch() {
        if (tokenIdx >= tokens.length) {
            cursor.remove();
            textEl.innerHTML = fullHtml;

            // Reveal charts, data tables, and footer smoothly
            if (chartEl) {
                chartEl.style.display = 'block';
                setTimeout(() => { chartEl.style.opacity = '1'; }, 30);
                initAiCharts(botMsgEl);
            }
            if (tableEl) {
                tableEl.style.display = 'block';
                setTimeout(() => { tableEl.style.opacity = '1'; }, 30);
            }
            if (footerEl) {
                footerEl.style.display = 'flex';
                setTimeout(() => { footerEl.style.opacity = '1'; }, 30);
            }

            if (onComplete) onComplete();
            return;
        }

        const batchSize = tokens[tokenIdx] && tokens[tokenIdx].startsWith('<') ? 1 : (tokens.length > 400 ? 3 : 2);
        for (let b = 0; b < batchSize && tokenIdx < tokens.length; b++) {
            accumulatedHtml += tokens[tokenIdx];
            tokenIdx++;
        }

        textEl.innerHTML = accumulatedHtml;
        textEl.appendChild(cursor);

        setTimeout(typeNextBatch, tickSpeed);
    }

    typeNextBatch();
}

/**
 * Copies message content to clipboard with instant user feedback.
 */
function copyAiMessage(btn, msgId) {
    const msgEl = document.getElementById(`msg-text-${msgId}`);
    if (!msgEl) return;

    const textToCopy = msgEl.innerText || msgEl.textContent;
    navigator.clipboard.writeText(textToCopy).then(() => {
        const origHtml = btn.innerHTML;
        btn.innerHTML = '<i class="bi bi-check2 text-success"></i> <span class="text-success" style="font-size: 0.65rem;">تم النسخ!</span>';
        btn.classList.add('text-success');

        setTimeout(() => {
            btn.innerHTML = origHtml;
            btn.classList.remove('text-success');
        }, 2000);
    }).catch(err => {
        console.error('Failed to copy text:', err);
    });
}

/**
 * Toggles Modal Fullscreen / Maximize Mode.
 */
function toggleAiModalFullscreen() {
    const modalDialog = document.getElementById('aiChatModalDialog');
    const toggleBtn = document.getElementById('aiFullscreenToggleBtn');
    const labelEl = document.getElementById('aiFullscreenLabel');
    if (!modalDialog) return;

    const isFullscreen = modalDialog.classList.contains('modal-fullscreen');
    if (isFullscreen) {
        modalDialog.classList.remove('modal-fullscreen');
        modalDialog.classList.add('modal-xl');
        if (toggleBtn) toggleBtn.innerHTML = '<i class="bi bi-arrows-fullscreen"></i>';
        if (labelEl) labelEl.textContent = 'تكبير';
    } else {
        modalDialog.classList.remove('modal-xl');
        modalDialog.classList.add('modal-fullscreen');
        if (toggleBtn) toggleBtn.innerHTML = '<i class="bi bi-fullscreen-exit"></i>';
        if (labelEl) labelEl.textContent = 'استعادة';
    }

    setTimeout(() => {
        initAiCharts(modalDialog);
    }, 250);
}

/**
 * Mobile Sidebar Drawer Toggle & Backdrop
 */
function toggleMobileSidebar() {
    const sidebar = document.getElementById('aiSidebarWrapper');
    const backdrop = document.getElementById('aiMobileSidebarBackdrop');
    if (!sidebar) return;

    const isOpen = sidebar.classList.contains('open');
    if (isOpen) {
        sidebar.classList.remove('open');
        if (backdrop) backdrop.classList.add('d-none');
    } else {
        sidebar.classList.add('open');
        if (backdrop) backdrop.classList.remove('d-none');
    }
}

function closeMobileSidebarIfOpen() {
    const sidebar = document.getElementById('aiSidebarWrapper');
    const backdrop = document.getElementById('aiMobileSidebarBackdrop');
    if (sidebar && sidebar.classList.contains('open')) {
        sidebar.classList.remove('open');
    }
    if (backdrop && !backdrop.classList.contains('d-none')) {
        backdrop.classList.add('d-none');
    }
}

/**
 * Auto-resize for input textarea up to max-height
 */
function autoResizeAiTextarea(textarea) {
    if (!textarea) return;
    textarea.style.height = 'auto';
    const newHeight = Math.min(textarea.scrollHeight, 120);
    textarea.style.height = (newHeight > 38 ? newHeight : 38) + 'px';
}

/**
 * Chart.js Lazy Initialization & Responsive Rendering
 */
function initAiCharts(container = document) {
    const canvases = container.querySelectorAll('.ai-chart-canvas:not([data-initialized="true"])');
    canvases.forEach((canvas) => {
        const rawConfig = canvas.dataset.chart;
        if (!rawConfig) return;

        try {
            let chartData;
            try {
                chartData = JSON.parse(rawConfig);
            } catch (jsonErr) {
                chartData = JSON.parse(rawConfig.replace(/'/g, '"'));
            }
            if (!chartData || !chartData.data) return;

            if (aiChartInstances.has(canvas)) {
                aiChartInstances.get(canvas).destroy();
            }

            const ctx = canvas.getContext('2d');
            const newChart = new Chart(ctx, {
                type: chartData.type || 'bar',
                data: chartData.data,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    animation: {
                        duration: 700,
                        easing: 'easeOutQuart'
                    },
                    plugins: {
                        legend: {
                            display: chartData.type === 'pie' || chartData.type === 'doughnut',
                            position: 'bottom',
                            labels: {
                                font: { family: 'Cairo, sans-serif', size: 11 },
                                boxWidth: 12
                            }
                        },
                        title: {
                            display: !!chartData.title,
                            text: chartData.title || '',
                            font: { family: 'Cairo, sans-serif', size: 13, weight: 'bold' },
                            color: '#1e293b'
                        }
                    },
                    scales: chartData.type === 'bar' || chartData.type === 'line' ? {
                        y: {
                            beginAtZero: true,
                            grid: { color: 'rgba(0, 0, 0, 0.05)' },
                            ticks: { font: { family: 'Cairo, sans-serif', size: 10 } }
                        },
                        x: {
                            grid: { display: false },
                            ticks: { font: { family: 'Cairo, sans-serif', size: 10 } }
                        }
                    } : {}
                }
            });

            aiChartInstances.set(canvas, newChart);
            canvas.dataset.initialized = 'true';
        } catch (e) {
            console.warn('[AI Chart] Failed to render chart:', e);
        }
    });
}

function clearAiCharts() {
    aiChartInstances.forEach((chart) => chart.destroy());
    aiChartInstances.clear();
}

/**
 * Smoothly scrolls the chat viewport to the START of the target message
 * ensuring the user question and the AI response header start right at the top.
 */
function scrollAiChatToMessage(targetEl) {
    const chatBody = document.getElementById('aiChatBody');
    if (!chatBody || !targetEl) return;

    requestAnimationFrame(() => {
        const bodyRect = chatBody.getBoundingClientRect();
        const targetRect = targetEl.getBoundingClientRect();
        const relativeTop = targetRect.top - bodyRect.top + chatBody.scrollTop - 20;

        chatBody.scrollTo({
            top: Math.max(0, relativeTop),
            behavior: 'smooth'
        });
    });
}

function scrollAiChatToBottom() {
    const chatBody = document.getElementById('aiChatBody');
    if (chatBody) {
        requestAnimationFrame(() => {
            chatBody.scrollTo({
                top: chatBody.scrollHeight,
                behavior: 'smooth'
            });
        });
    }
}

function triggerCenterPrompt(promptText) {
    const input = document.getElementById('aiQuestionInputCenter');
    const form = document.getElementById('aiChatFormCenter');
    if (input && form && promptText) {
        input.value = promptText;
        form.requestSubmit();
    }
}

function triggerShortcutPrompt(promptText) {
    const centerForm = document.getElementById('aiChatFormCenter');
    const centerInput = document.getElementById('aiQuestionInputCenter');
    if (centerForm && centerInput && centerForm.offsetParent !== null) {
        centerInput.value = promptText;
        centerForm.requestSubmit();
        return;
    }

    const input = document.getElementById('aiQuestionInput');
    const form = document.getElementById('aiChatForm');
    if (input && form && promptText) {
        input.value = promptText;
        autoResizeAiTextarea(input);
        form.requestSubmit();
    }
}

function updateEmptyStateUi() {
    const chatPane = document.getElementById('aiChatPane');
    const emptyState = document.getElementById('aiEmptyState');
    const chipsRow = document.getElementById('aiQuickChipsRow');
    const container = document.getElementById('aiChatMessagesContainer');

    const hasMessages = container && container.querySelectorAll('.message-bubble-wrapper, .chatgpt-response-card, .pending-exchange-wrapper, .chatgpt-message').length > 0;

    if (hasMessages) {
        if (chipsRow) chipsRow.style.display = 'none';
    } else {
        if (chipsRow) chipsRow.style.display = 'flex';
    }

    if (chatPane) {
        if (emptyState && emptyState.style.display !== 'none' && !hasMessages) {
            chatPane.classList.add('has-empty-state');
            const centerInput = document.getElementById('aiQuestionInputCenter');
            if (centerInput) setTimeout(() => centerInput.focus(), 80);
        } else {
            chatPane.classList.remove('has-empty-state');
            const bottomInput = document.getElementById('aiQuestionInput');
            if (bottomInput) setTimeout(() => bottomInput.focus(), 80);
        }
    }
}

/**
 * Handles Form Submission from Center Home Form
 */
function handleAiSubmitCenter(event) {
    const input = document.getElementById('aiQuestionInputCenter');
    const sendBtn = document.getElementById('aiSendBtnCenter');
    const container = document.getElementById('aiChatMessagesContainer');
    if (!input || !container) return;

    const questionText = input.value.trim();
    if (!questionText) return;

    // 1. Hide empty state and quick chips immediately
    const emptyState = document.getElementById('aiEmptyState');
    if (emptyState) {
        emptyState.style.display = 'none';
    }
    const chipsRow = document.getElementById('aiQuickChipsRow');
    if (chipsRow) {
        chipsRow.style.display = 'none';
    }
    updateEmptyStateUi();
    closeMobileSidebarIfOpen();

    // 2. Format current time
    const now = new Date();
    const timeStr = now.toLocaleTimeString('ar-EG', { hour: '2-digit', minute: '2-digit', hour12: true });

    // 3. Inject optimistic user bubble + bot typing indicator
    const optimisticHtml = `
        <div class="pending-exchange-wrapper w-100" id="currentPendingExchange">
            <!-- Optimistic User Message -->
            <div class="chatgpt-message user-turn mb-4 d-flex justify-content-end w-100">
                <div class="user-message-bubble p-3 rounded-4 shadow-2xs" style="max-width: 80%; background: #f1f5f9; color: #0f172a;">
                    <div class="small fw-medium text-break" style="white-space: pre-wrap; line-height: 1.6; font-size: 0.93rem;">${escapeHtml(questionText)}</div>
                    <div class="text-start mt-1 text-muted" style="font-size: 0.65rem; opacity: 0.7;">
                        ${timeStr}
                    </div>
                </div>
            </div>

            <!-- Live Animated Bot Typing Indicator -->
            <div class="chatgpt-message bot-turn mb-4 d-flex align-items-start gap-3 w-100" id="activeTypingBubble">
                <div class="chatgpt-avatar rounded-circle bg-dark text-white d-flex align-items-center justify-content-center flex-shrink-0 shadow-2xs" 
                     style="width: 32px; height: 32px; font-size: 0.95rem; margin-top: 2px;">
                    <i class="bi bi-robot"></i>
                </div>
                <div class="chatgpt-response-card flex-fill">
                    <div class="d-flex align-items-center gap-2 text-muted small py-2">
                        <div class="typing-bubble">
                            <span class="typing-dot"></span>
                            <span class="typing-dot"></span>
                            <span class="typing-dot"></span>
                        </div>
                        <span style="font-size: 0.85rem;">المساعد الذكي يحلل البيانات ويصيغ الرد...</span>
                    </div>
                </div>
            </div>
        </div>
    `;

    container.insertAdjacentHTML('beforeend', optimisticHtml);
    const pendingEl = document.getElementById('currentPendingExchange');
    if (pendingEl) {
        scrollAiChatToMessage(pendingEl);
    }

    if (sendBtn) {
        sendBtn.disabled = true;
        sendBtn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" style="width: 1rem; height: 1rem;"></span>';
    }
}

/**
 * Handles Form Submission from Bottom Dock Form
 */
function handleAiSubmit(event) {
    const input = document.getElementById('aiQuestionInput');
    const sendBtn = document.getElementById('aiSendBtn');
    const container = document.getElementById('aiChatMessagesContainer');
    if (!input || !container) return;

    const questionText = input.value.trim();
    if (!questionText) return;

    const emptyState = document.getElementById('aiEmptyState');
    if (emptyState) {
        emptyState.style.display = 'none';
    }
    const chipsRow = document.getElementById('aiQuickChipsRow');
    if (chipsRow) {
        chipsRow.style.display = 'none';
    }
    updateEmptyStateUi();
    closeMobileSidebarIfOpen();

    const now = new Date();
    const timeStr = now.toLocaleTimeString('ar-EG', { hour: '2-digit', minute: '2-digit', hour12: true });

    const optimisticHtml = `
        <div class="pending-exchange-wrapper w-100" id="currentPendingExchange">
            <!-- Optimistic User Message -->
            <div class="chatgpt-message user-turn mb-4 d-flex justify-content-end w-100">
                <div class="user-message-bubble p-3 rounded-4 shadow-2xs" style="max-width: 80%; background: #f1f5f9; color: #0f172a;">
                    <div class="small fw-medium text-break" style="white-space: pre-wrap; line-height: 1.6; font-size: 0.93rem;">${escapeHtml(questionText)}</div>
                    <div class="text-start mt-1 text-muted" style="font-size: 0.65rem; opacity: 0.7;">
                        ${timeStr}
                    </div>
                </div>
            </div>

            <!-- Live Animated Bot Typing Indicator -->
            <div class="chatgpt-message bot-turn mb-4 d-flex align-items-start gap-3 w-100" id="activeTypingBubble">
                <div class="chatgpt-avatar rounded-circle bg-dark text-white d-flex align-items-center justify-content-center flex-shrink-0 shadow-2xs" 
                     style="width: 32px; height: 32px; font-size: 0.95rem; margin-top: 2px;">
                    <i class="bi bi-robot"></i>
                </div>
                <div class="chatgpt-response-card flex-fill">
                    <div class="d-flex align-items-center gap-2 text-muted small py-2">
                        <div class="typing-bubble">
                            <span class="typing-dot"></span>
                            <span class="typing-dot"></span>
                            <span class="typing-dot"></span>
                        </div>
                        <span style="font-size: 0.85rem;">المساعد الذكي يحلل البيانات ويصيغ الرد...</span>
                    </div>
                </div>
            </div>
        </div>
    `;

    container.insertAdjacentHTML('beforeend', optimisticHtml);
    const pendingEl = document.getElementById('currentPendingExchange');
    if (pendingEl) {
        scrollAiChatToMessage(pendingEl);
    }

    if (sendBtn) {
        sendBtn.disabled = true;
        sendBtn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" style="width: 1rem; height: 1rem;"></span>';
    }

    setTimeout(() => {
        if (input) {
            input.value = '';
            input.style.height = 'auto';
        }
    }, 20);
}

// Expose functions globally
window.renderMarkdownContent = renderMarkdownContent;
window.initMarkdownRendering = initMarkdownRendering;
window.streamAiResponseText = streamAiResponseText;
window.copyAiMessage = copyAiMessage;
window.toggleAiModalFullscreen = toggleAiModalFullscreen;
window.toggleMobileSidebar = toggleMobileSidebar;
window.closeMobileSidebarIfOpen = closeMobileSidebarIfOpen;
window.autoResizeAiTextarea = autoResizeAiTextarea;
window.initAiCharts = initAiCharts;
window.clearAiCharts = clearAiCharts;
window.scrollAiChatToMessage = scrollAiChatToMessage;
window.scrollAiChatToBottom = scrollAiChatToBottom;
window.triggerCenterPrompt = triggerCenterPrompt;
window.triggerShortcutPrompt = triggerShortcutPrompt;
window.submitQuickAiPrompt = triggerShortcutPrompt;
window.handleAiSubmit = handleAiSubmit;
window.handleAiSubmitCenter = handleAiSubmitCenter;
window.updateEmptyStateUi = updateEmptyStateUi;

// Global Lifecycle & HTMX Hooks
document.addEventListener('DOMContentLoaded', function() {
    closeMobileSidebarIfOpen();
    initMarkdownRendering();
    initAiCharts();
    updateEmptyStateUi();

    const modalEl = document.getElementById('aiChatModal');
    if (modalEl) {
        modalEl.addEventListener('shown.bs.modal', function() {
            initMarkdownRendering(modalEl);
            initAiCharts(modalEl);
            updateEmptyStateUi();
            scrollAiChatToBottom();
        });
    }

    if (typeof htmx !== 'undefined') {
        // Clean up empty state and optimistic placeholders before swap
        document.body.addEventListener('htmx:beforeSwap', function(evt) {
            if (evt.detail.target && evt.detail.target.id === 'aiChatMessagesContainer') {
                const emptyState = document.getElementById('aiEmptyState');
                if (emptyState) {
                    emptyState.remove();
                }
                const pendingWrappers = evt.detail.target.querySelectorAll('.pending-exchange-wrapper');
                pendingWrappers.forEach(el => el.remove());
            }
        });

        // After swap: stream newest bot message, scroll to top of exchange
        document.body.addEventListener('htmx:afterSwap', function(evt) {
            if (evt.detail.target && evt.detail.target.id === 'aiChatMessagesContainer') {
                updateEmptyStateUi();

                // Find all bot messages
                const botMessages = evt.detail.target.querySelectorAll('.chatgpt-message.bot-turn');
                if (botMessages.length > 0) {
                    const latestBotMsg = botMessages[botMessages.length - 1];

                    // Find corresponding user turn (previous sibling)
                    const userTurn = latestBotMsg.previousElementSibling && latestBotMsg.previousElementSibling.classList.contains('user-turn')
                        ? latestBotMsg.previousElementSibling
                        : latestBotMsg;

                    // 1. Scroll smoothly to the START of the question / answer at the top!
                    scrollAiChatToMessage(userTurn);

                    // 2. Stream typewriter animation progressively
                    streamAiResponseText(latestBotMsg, () => {
                        // After streaming finishes
                    });
                } else {
                    initMarkdownRendering(evt.detail.target);
                    initAiCharts(evt.detail.target);
                }
            }
        });

        // Reset submit buttons and refocus
        document.body.addEventListener('htmx:afterRequest', function(evt) {
            const sendBtn = document.getElementById('aiSendBtn');
            const centerSendBtn = document.getElementById('aiSendBtnCenter');
            const input = document.getElementById('aiQuestionInput');
            const centerInput = document.getElementById('aiQuestionInputCenter');

            if (sendBtn) {
                sendBtn.disabled = false;
                sendBtn.innerHTML = '<i class="bi bi-arrow-up-short fs-4"></i>';
            }
            if (centerSendBtn) {
                centerSendBtn.disabled = false;
                centerSendBtn.innerHTML = '<i class="bi bi-arrow-up-short fs-4"></i>';
            }
            if (input && input.offsetParent !== null) {
                input.focus();
            } else if (centerInput && centerInput.offsetParent !== null) {
                centerInput.focus();
            }
        });
    }
});
