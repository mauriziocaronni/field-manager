/* Field Manager — Main JavaScript */
'use strict';

// ── Sidebar toggle ────────────────────────────────────────────
(function () {
    const sidebar = document.querySelector('.sidebar');
    const mainContent = document.querySelector('.main-content');
    const toggleBtn = document.getElementById('sidebarToggle');

    function applyCollapsed(collapsed) {
        if (!sidebar) return;
        sidebar.classList.toggle('collapsed', collapsed);
        if (mainContent) mainContent.classList.toggle('expanded', collapsed);
    }

    const savedState = localStorage.getItem('fm_sidebar_collapsed');
    if (savedState !== null) applyCollapsed(savedState === 'true');

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            const collapsed = !sidebar.classList.contains('collapsed');
            applyCollapsed(collapsed);
            localStorage.setItem('fm_sidebar_collapsed', collapsed);
        });
    }

    // Mobile overlay
    const overlay = document.getElementById('sidebarOverlay');
    if (overlay) {
        overlay.addEventListener('click', function () {
            sidebar.classList.remove('mobile-open');
            overlay.classList.remove('active');
        });
    }
    const mobileBtn = document.getElementById('mobileSidebarToggle');
    if (mobileBtn) {
        mobileBtn.addEventListener('click', function () {
            sidebar.classList.toggle('mobile-open');
            if (overlay) overlay.classList.toggle('active');
        });
    }
})();

// ── Dropdowns ─────────────────────────────────────────────────
document.addEventListener('click', function (e) {
    // Close all open dropdowns when clicking outside
    document.querySelectorAll('[data-dropdown-menu].open').forEach(function (menu) {
        const container = menu.closest('[data-dropdown]');
        if (!container || !container.contains(e.target)) {
            menu.classList.remove('open');
        }
    });

    // Toggle clicked dropdown
    const trigger = e.target.closest('[data-dropdown-trigger]');
    if (trigger) {
        e.stopPropagation();
        const menu = trigger.closest('[data-dropdown]').querySelector('[data-dropdown-menu]');
        if (menu) menu.classList.toggle('open');
    }
});

// ── Auto-dismiss alerts ───────────────────────────────────────
document.querySelectorAll('.alert').forEach(function (alert) {
    const closeBtn = alert.querySelector('.alert-close');
    if (closeBtn) {
        closeBtn.addEventListener('click', function () {
            alert.style.opacity = '0';
            setTimeout(function () { alert.remove(); }, 300);
        });
    }
    // Auto-dismiss success after 5s
    if (alert.classList.contains('alert-success')) {
        setTimeout(function () {
            alert.style.opacity = '0';
            setTimeout(function () { alert.remove(); }, 300);
        }, 5000);
    }
});

// ── Active nav link ───────────────────────────────────────────
(function () {
    const path = window.location.pathname;
    document.querySelectorAll('.nav-link[href]').forEach(function (link) {
        const href = link.getAttribute('href');
        if (href && href !== '/' && path.startsWith(href)) {
            link.classList.add('active');
        } else if (href === '/' && path === '/') {
            link.classList.add('active');
        }
    });
})();

// ── AJAX toggle helpers ───────────────────────────────────────
function csrfToken() {
    const cookie = document.cookie.split(';').find(c => c.trim().startsWith('csrftoken='));
    return cookie ? cookie.trim().split('=')[1] : '';
}

function ajaxPost(url, data, onSuccess, onError) {
    const body = new URLSearchParams(data);
    body.append('csrfmiddlewaretoken', csrfToken());
    fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'X-Requested-With': 'XMLHttpRequest' },
        body: body.toString(),
    })
        .then(function (r) { return r.json(); })
        .then(function (data) { if (data.success) { onSuccess(data); } else { if (onError) onError(data); } })
        .catch(function (err) { console.error('AJAX error:', err); if (onError) onError({ message: 'Network error.' }); });
}

// ── Toggle user active ────────────────────────────────────────
document.querySelectorAll('[data-toggle-user]').forEach(function (btn) {
    btn.addEventListener('click', function () {
        const userId = this.dataset.toggleUser;
        const url = `/auth/users/${userId}/toggle-active/`;
        ajaxPost(url, {}, function (data) {
            const badge = document.querySelector(`[data-user-active="${userId}"]`);
            if (badge) {
                badge.textContent = data.is_active ? 'Active' : 'Disabled';
                badge.className = `badge badge-${data.is_active ? 'success' : 'secondary'}`;
            }
            showToast(data.message, 'success');
        });
    });
});

// ── Toggle customer active ────────────────────────────────────
document.querySelectorAll('[data-toggle-customer]').forEach(function (btn) {
    btn.addEventListener('click', function () {
        const customerId = this.dataset.toggleCustomer;
        const url = `/customers/${customerId}/toggle-active/`;
        ajaxPost(url, {}, function (data) {
            const badge = document.querySelector(`[data-customer-active="${customerId}"]`);
            if (badge) {
                badge.textContent = data.is_active ? 'Active' : 'Inactive';
                badge.className = `badge badge-${data.is_active ? 'success' : 'secondary'}`;
            }
            showToast('Customer status updated.', 'success');
        });
    });
});

// ── Case status update ────────────────────────────────────────
document.querySelectorAll('[data-case-status-btn]').forEach(function (btn) {
    btn.addEventListener('click', function () {
        const caseId = this.dataset.caseStatusBtn;
        const newStatus = this.dataset.newStatus;
        const url = `/cases/${caseId}/status/`;
        ajaxPost(url, { status: newStatus }, function (data) {
            const badge = document.getElementById('caseStatusBadge');
            if (badge) badge.textContent = data.status_display;
            showToast('Case status updated to ' + data.status_display, 'success');
            setTimeout(function () { window.location.reload(); }, 800);
        });
    });
});

// ── Confirm dialog ────────────────────────────────────────────
document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
        if (!confirm(this.dataset.confirm || 'Are you sure?')) {
            e.preventDefault();
            e.stopPropagation();
        }
    });
});

// ── Toast notifications ───────────────────────────────────────
function showToast(message, type) {
    type = type || 'info';
    const icons = { success: 'fa-check-circle', danger: 'fa-exclamation-circle', info: 'fa-info-circle', warning: 'fa-exclamation-triangle' };
    const toast = document.createElement('div');
    toast.className = `alert alert-${type}`;
    toast.style.cssText = 'position:fixed;bottom:1.5rem;right:1.5rem;z-index:9999;min-width:260px;max-width:360px;animation:fadeIn .3s ease;';
    toast.innerHTML = `<i class="fas ${icons[type] || icons.info}"></i><span>${message}</span>`;
    document.body.appendChild(toast);
    setTimeout(function () {
        toast.style.opacity = '0';
        toast.style.transition = 'opacity .3s';
        setTimeout(function () { toast.remove(); }, 300);
    }, 4000);
}

// ── KPI bar animation ─────────────────────────────────────────
document.querySelectorAll('.kpi-bar-fill[data-width]').forEach(function (bar) {
    setTimeout(function () {
        bar.style.width = bar.dataset.width + '%';
    }, 200);
});

// ── Password toggle ───────────────────────────────────────────
document.querySelectorAll('[data-password-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function () {
        const input = document.getElementById(this.dataset.passwordToggle);
        if (input) {
            input.type = input.type === 'password' ? 'text' : 'password';
            const icon = this.querySelector('i');
            if (icon) icon.className = input.type === 'password' ? 'fas fa-eye' : 'fas fa-eye-slash';
        }
    });
});

