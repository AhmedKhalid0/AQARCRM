/**
 * AQAR CRM - Core JavaScript
 */
document.addEventListener('DOMContentLoaded', function() {

    // Sidebar Toggle
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('sidebar');

    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener('click', () => {
            sidebar.classList.toggle('show');
        });

        // Close sidebar on outside click (mobile)
        document.addEventListener('click', (e) => {
            if (window.innerWidth < 992 &&
                sidebar.classList.contains('show') &&
                !sidebar.contains(e.target) &&
                !sidebarToggle.contains(e.target)) {
                sidebar.classList.remove('show');
            }
        });
    }

    if (sidebar) {
        // Restore sidebar scroll position
        const scrollPos = sessionStorage.getItem('sidebarScrollPos');
        if (scrollPos) {
            sidebar.scrollTop = parseInt(scrollPos, 10);
        }

        // Save sidebar scroll position before unload to handle navigation
        window.addEventListener('beforeunload', () => {
            sessionStorage.setItem('sidebarScrollPos', sidebar.scrollTop);
        });
    }

    // Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.message-toast');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            bsAlert.close();
        }, 5000);
    });

    // Search input debounce (for HTMX)
    const searchInputs = document.querySelectorAll('[data-search-debounce]');
    searchInputs.forEach(input => {
        let timeout;
        input.addEventListener('input', (e) => {
            clearTimeout(timeout);
            timeout = setTimeout(() => {
                if (typeof htmx !== 'undefined') {
                    htmx.trigger(e.target, 'search');
                }
            }, 300);
        });
    });

    // Number formatting for currency fields
    window.formatCurrency = function(num) {
        return new Intl.NumberFormat('ar-EG').format(num);
    };

    // HTMX Event Listeners
    if (typeof htmx !== 'undefined') {
        document.body.addEventListener('htmx:afterSwap', function(e) {
            // Reinitialize tooltips after HTMX swap
            const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
            tooltips.forEach(t => new bootstrap.Tooltip(t));
        });
    }

    // Initialize tooltips
    const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltips.forEach(t => new bootstrap.Tooltip(t));
});
