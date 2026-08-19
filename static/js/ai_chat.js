/**
 * AQAR CRM - AI Executive Assistant & Chart Renderer
 */

const aiChartInstances = new Map();

function initAiCharts(container = document) {
    if (typeof Chart === 'undefined') return;

    const canvases = container.querySelectorAll('.ai-chart-canvas');
    canvases.forEach((canvas) => {
        if (canvas.dataset.initialized === 'true') return;

        const rawConfig = canvas.getAttribute('data-chart');
        if (!rawConfig) return;

        try {
            const chartData = JSON.parse(rawConfig);
            if (!chartData || !chartData.data) return;

            // Destroy existing instance if any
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

function scrollAiChatToBottom() {
    const chatBody = document.getElementById('aiChatBody');
    if (chatBody) {
        setTimeout(() => {
            chatBody.scrollTop = chatBody.scrollHeight;
        }, 100);
    }
}

function sendQuickPrompt(button) {
    const promptText = button.getAttribute('data-prompt');
    const input = document.getElementById('aiQuestionInput');
    const form = document.getElementById('aiChatForm');
    
    if (input && form && promptText) {
        input.value = promptText;
        form.requestSubmit();
    }
}

function handleAiSubmit(event) {
    const input = document.getElementById('aiQuestionInput');
    const emptyState = document.getElementById('aiEmptyState');
    if (emptyState) {
        emptyState.remove();
    }

    scrollAiChatToBottom();

    // Clear input
    setTimeout(() => {
        if (input) input.value = '';
    }, 50);
}

// HTMX Listener to reinitialize charts and auto-scroll after message swap
document.addEventListener('DOMContentLoaded', function() {
    initAiCharts();

    const drawerEl = document.getElementById('aiChatDrawer');
    if (drawerEl) {
        drawerEl.addEventListener('shown.bs.offcanvas', function() {
            scrollAiChatToBottom();
            initAiCharts(drawerEl);
        });
    }

    if (typeof htmx !== 'undefined') {
        document.body.addEventListener('htmx:afterSwap', function(evt) {
            if (evt.detail.target && evt.detail.target.id === 'aiChatMessagesContainer') {
                initAiCharts(evt.detail.target);
                scrollAiChatToBottom();
            }
        });
    }
});
