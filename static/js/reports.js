/**
 * AQAR CRM - Reports Module JavaScript
 * Chart.js factory functions, color palette, and utilities.
 */

const ReportCharts = {
    // Consistent color palette for all charts
    colors: {
        primary: '#6366f1',
        primaryLight: '#818cf8',
        success: '#22c55e',
        successLight: '#86efac',
        warning: '#f59e0b',
        warningLight: '#fcd34d',
        danger: '#ef4444',
        dangerLight: '#fca5a5',
        info: '#06b6d4',
        infoLight: '#67e8f9',
        neutral: '#64748b',
        neutralLight: '#94a3b8',
    },

    // Extended palette for multi-series charts
    palette: [
        '#6366f1', '#06b6d4', '#22c55e', '#f59e0b', '#ef4444',
        '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#84cc16',
    ],

    // Shared defaults
    defaults: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                rtl: true,
                labels: {
                    font: { family: "'Cairo', sans-serif", size: 12 },
                    padding: 16,
                    usePointStyle: true,
                    pointStyleWidth: 10,
                },
            },
            tooltip: {
                rtl: true,
                titleFont: { family: "'Cairo', sans-serif" },
                bodyFont: { family: "'Cairo', sans-serif" },
                backgroundColor: '#1e293b',
                cornerRadius: 8,
                padding: 10,
            },
        },
    },

    /**
     * Create a donut/pie chart
     */
    createDonut(canvasId, labels, data, colors) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) return null;
        return new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: data,
                    backgroundColor: colors || this.palette.slice(0, data.length),
                    borderWidth: 2,
                    borderColor: '#fff',
                    hoverOffset: 6,
                }],
            },
            options: {
                ...this.defaults,
                cutout: '65%',
                plugins: {
                    ...this.defaults.plugins,
                    legend: { ...this.defaults.plugins.legend, position: 'bottom' },
                },
            },
        });
    },

    /**
     * Create a bar chart (vertical or horizontal)
     */
    createBar(canvasId, labels, datasets, { horizontal = false, stacked = false } = {}) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) return null;
        return new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: datasets.map((ds, i) => ({
                    label: ds.label,
                    data: ds.data,
                    backgroundColor: ds.color || this.palette[i],
                    borderRadius: 6,
                    borderSkipped: false,
                    maxBarThickness: 48,
                    ...ds,
                })),
            },
            options: {
                ...this.defaults,
                indexAxis: horizontal ? 'y' : 'x',
                scales: {
                    x: {
                        stacked: stacked,
                        grid: { display: false },
                        ticks: { font: { family: "'Cairo', sans-serif", size: 11 } },
                    },
                    y: {
                        stacked: stacked,
                        grid: { color: '#f1f5f9' },
                        ticks: { font: { family: "'Cairo', sans-serif", size: 11 } },
                        beginAtZero: true,
                    },
                },
            },
        });
    },

    /**
     * Create a line chart
     */
    createLine(canvasId, labels, datasets) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) return null;
        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: datasets.map((ds, i) => ({
                    label: ds.label,
                    data: ds.data,
                    borderColor: ds.color || this.palette[i],
                    backgroundColor: (ds.color || this.palette[i]) + '15',
                    fill: true,
                    tension: 0.4,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    borderWidth: 2,
                    ...ds,
                })),
            },
            options: {
                ...this.defaults,
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { font: { family: "'Cairo', sans-serif", size: 11 } },
                    },
                    y: {
                        grid: { color: '#f1f5f9' },
                        ticks: { font: { family: "'Cairo', sans-serif", size: 11 } },
                        beginAtZero: true,
                    },
                },
            },
        });
    },

    /**
     * Print the current page as a report
     */
    printReport() {
        window.print();
    },
};
