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

// ── Watsonx floating chat shell (drag + persist position/size) ─────────────
window.initWxoFloatingShell = function initWxoFloatingShell(opts) {
    if (!opts) return;

    const shell = document.getElementById(opts.shellId);
    const handle = document.getElementById(opts.handleId);
    const resetBtn = document.getElementById(opts.resetId);
    const minBtn = document.getElementById(opts.minId);
    const maxBtn = document.getElementById(opts.maxId);
    const snapLeftBtn = document.getElementById(opts.snapLeftId);
    const snapRightBtn = document.getElementById(opts.snapRightId);
    if (!shell || !handle) return;

    const storageKey = opts.storageKey || 'fm_wxo_chat_shell_state';
    const isMobile = function () { return window.innerWidth <= 768; };
    const isTablet = function () { return window.innerWidth > 768 && window.innerWidth <= 1200; };

    function clamp(num, min, max) {
        return Math.min(Math.max(num, min), max);
    }

    function getDefaults() {
        const desktopWidth = Number(opts.desktopWidth || opts.defaultWidth || 460);
        const desktopHeight = Number(opts.desktopHeight || opts.defaultHeight || 640);
        const tabletWidth = Number(opts.tabletWidth || Math.min(desktopWidth, 640));
        const tabletHeight = Number(opts.tabletHeight || Math.min(desktopHeight, 700));

        return {
            width: isTablet() ? tabletWidth : desktopWidth,
            height: isTablet() ? tabletHeight : desktopHeight,
            right: Number(opts.defaultRight || 24),
            bottom: Number(opts.defaultBottom || 24),
        };
    }

    function fullRect() {
        const margin = 8;
        return {
            left: margin,
            top: margin,
            width: Math.max(340, window.innerWidth - (margin * 2)),
            height: Math.max(420, window.innerHeight - (margin * 2)),
        };
    }

    function applyRect(rect) {
        const vw = window.innerWidth;
        const vh = window.innerHeight;
        const width = clamp(rect.width, 340, Math.max(340, vw - 16));
        const height = clamp(rect.height, 420, Math.max(420, vh - 16));
        const maxLeft = Math.max(0, vw - width);
        const maxTop = Math.max(0, vh - height);
        const left = clamp(rect.left, 0, maxLeft);
        const top = clamp(rect.top, 0, maxTop);

        shell.style.width = width + 'px';
        shell.style.height = height + 'px';
        shell.style.left = left + 'px';
        shell.style.top = top + 'px';
        shell.style.right = 'auto';
        shell.style.bottom = 'auto';
    }

    function currentRect() {
        const b = shell.getBoundingClientRect();
        return { left: b.left, top: b.top, width: b.width, height: b.height };
    }

    function normalizeState(raw) {
        if (!raw) return null;
        if (typeof raw.left === 'number') {
            return { rect: raw, minimized: false, maximized: false, snapped: null };
        }
        return {
            rect: raw.rect || null,
            minimized: Boolean(raw.minimized),
            maximized: Boolean(raw.maximized),
            snapped: raw.snapped || null,
        };
    }

    function readState() {
        if (isMobile()) return null;
        const saved = localStorage.getItem(storageKey);
        if (!saved) return null;
        try {
            return normalizeState(JSON.parse(saved));
        } catch (_e) {
            return null;
        }
    }

    function persist(extra) {
        if (isMobile()) return;
        const state = {
            rect: currentRect(),
            minimized: shell.classList.contains('minimized'),
            maximized: shell.classList.contains('maximized'),
            snapped: shell.dataset.snap || null,
        };
        if (extra && typeof extra === 'object') {
            Object.assign(state, extra);
        }
        localStorage.setItem(storageKey, JSON.stringify(state));
    }

    function applyDefault() {
        const d = getDefaults();
        applyRect({
            left: window.innerWidth - d.width - d.right,
            top: window.innerHeight - d.height - d.bottom,
            width: d.width,
            height: d.height,
        });
        shell.classList.remove('minimized', 'maximized');
        shell.style.resize = 'both';
        shell.dataset.snap = '';
        persist({ minimized: false, maximized: false, snapped: null });
    }

    function setMinimized(flag) {
        if (isMobile()) return;
        if (flag) {
            if (!shell.classList.contains('minimized')) {
                shell.dataset.preMinRect = JSON.stringify(currentRect());
            }
            shell.classList.add('minimized');
            shell.classList.remove('maximized');
            shell.style.resize = 'none';
        } else {
            shell.classList.remove('minimized');
            if (!shell.classList.contains('maximized')) {
                shell.style.resize = 'both';
            }
            const pre = shell.dataset.preMinRect;
            if (pre) {
                try { applyRect(JSON.parse(pre)); } catch (_e) {}
            }
        }
        persist();
    }

    function setMaximized(flag) {
        if (isMobile()) return;
        if (flag) {
            if (!shell.classList.contains('maximized')) {
                shell.dataset.preMaxRect = JSON.stringify(currentRect());
            }
            shell.classList.remove('minimized');
            shell.classList.add('maximized');
            shell.style.resize = 'none';
            applyRect(fullRect());
        } else {
            shell.classList.remove('maximized');
            shell.style.resize = 'both';
            const pre = shell.dataset.preMaxRect;
            if (pre) {
                try { applyRect(JSON.parse(pre)); } catch (_e) { applyDefault(); }
            } else {
                applyDefault();
            }
        }
        persist();
    }

    function snap(side) {
        if (isMobile()) return;
        const margin = 8;
        const gutter = 8;
        const width = Math.max(340, Math.floor((window.innerWidth - margin * 2 - gutter) / 2));
        const height = Math.max(420, window.innerHeight - margin * 2);
        const left = side === 'left' ? margin : (window.innerWidth - margin - width);
        applyRect({ left: left, top: margin, width: width, height: height });
        shell.classList.remove('minimized', 'maximized');
        shell.style.resize = 'both';
        shell.dataset.snap = side;
        persist({ snapped: side, minimized: false, maximized: false });
    }

    const savedState = readState();
    if (!isMobile()) {
        if (savedState && savedState.rect) {
            applyRect(savedState.rect);
            if (savedState.maximized) {
                setMaximized(true);
            } else if (savedState.minimized) {
                setMinimized(true);
            }
        } else {
            applyDefault();
        }
    }

    let dragging = false;
    let dragOffsetX = 0;
    let dragOffsetY = 0;

    handle.addEventListener('pointerdown', function (e) {
        if (isMobile() || shell.classList.contains('maximized')) return;
        if (e.target.closest('button')) return;
        dragging = true;
        const rect = shell.getBoundingClientRect();
        dragOffsetX = e.clientX - rect.left;
        dragOffsetY = e.clientY - rect.top;
        shell.setPointerCapture(e.pointerId);
    });

    handle.addEventListener('pointermove', function (e) {
        if (!dragging || isMobile()) return;
        const w = shell.offsetWidth;
        const h = shell.offsetHeight;
        const nextLeft = clamp(e.clientX - dragOffsetX, 0, Math.max(0, window.innerWidth - w));
        const nextTop = clamp(e.clientY - dragOffsetY, 0, Math.max(0, window.innerHeight - h));
        shell.style.left = nextLeft + 'px';
        shell.style.top = nextTop + 'px';
        shell.style.right = 'auto';
        shell.style.bottom = 'auto';
        shell.dataset.snap = '';
    });

    function stopDrag(e) {
        if (!dragging) return;
        dragging = false;
        try { shell.releasePointerCapture(e.pointerId); } catch (_err) {}

        const rect = currentRect();
        const snapThreshold = 24;
        const leftGap = rect.left;
        const rightGap = window.innerWidth - (rect.left + rect.width);
        if (leftGap <= snapThreshold) {
            snap('left');
            return;
        }
        if (rightGap <= snapThreshold) {
            snap('right');
            return;
        }
        persist({ snapped: null });
    }

    handle.addEventListener('pointerup', stopDrag);
    handle.addEventListener('pointercancel', stopDrag);

    if (resetBtn) {
        resetBtn.addEventListener('click', function () {
            if (isMobile()) return;
            applyDefault();
        });
    }

    if (minBtn) {
        minBtn.addEventListener('click', function () {
            if (isMobile()) return;
            setMinimized(!shell.classList.contains('minimized'));
        });
    }

    if (maxBtn) {
        maxBtn.addEventListener('click', function () {
            if (isMobile()) return;
            setMaximized(!shell.classList.contains('maximized'));
        });
    }

    if (snapLeftBtn) {
        snapLeftBtn.addEventListener('click', function () { snap('left'); });
    }
    if (snapRightBtn) {
        snapRightBtn.addEventListener('click', function () { snap('right'); });
    }

    const resizeObserver = new ResizeObserver(function () {
        if (isMobile()) return;
        if (!shell.classList.contains('minimized') && !shell.classList.contains('maximized')) {
            persist();
        }
    });
    resizeObserver.observe(shell);

    window.addEventListener('resize', function () {
        if (isMobile()) return;
        if (shell.classList.contains('maximized')) {
            applyRect(fullRect());
        } else {
            applyRect(currentRect());
        }
        persist();
    });
};
