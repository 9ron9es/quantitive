const MAX_RETRIES = 3;
const RETRY_DELAY = 1000;
const CACHE_DURATION = 30000; // 30 seconds

// Simple cache for API responses
const apiCache = new Map();

function getCacheKey(url) {
    return url;
}

function isCacheValid(timestamp) {
    return Date.now() - timestamp < CACHE_DURATION;
}

window.addEventListener('error', (event) => {
    if (event.message && event.message.includes('getElementById') && event.message.includes('null')) {
        event.preventDefault();
        return false;
    }
});

function safeGetElement(id) {
    const element = document.getElementById(id);
    if (!element) {
        console.warn(`Element with id '${id}' not found`);
        return null;
    }
    return element;
}

async function fetchWithRetry(url, opts = {}, retries = MAX_RETRIES) {
    const cacheKey = getCacheKey(url);
    const cached = apiCache.get(cacheKey);
    
    // Check cache for GET requests
    if (!opts.method || opts.method.toLowerCase() === 'get') {
        if (cached && isCacheValid(cached.timestamp)) {
            return new Response(JSON.stringify(cached.data), {
                status: 200,
                headers: { 'Content-Type': 'application/json' }
            });
        }
    }
    
    for (let attempt = 0; attempt < retries; attempt++) {
        try {
            const response = await fetch(url, opts);
            if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
            
            // Cache successful GET responses
            if (!opts.method || opts.method.toLowerCase() === 'get') {
                const data = await response.clone().json();
                apiCache.set(cacheKey, {
                    data: data,
                    timestamp: Date.now()
                });
            }
            
            return response;
        } catch (error) {
            if (attempt === retries - 1) throw error;
            await new Promise(resolve => setTimeout(resolve, RETRY_DELAY));
        }
    }
}

function getCachedData() {
    const cached = localStorage.getItem('dashboardCache');
    return cached ? JSON.parse(cached) : null;
}

// Debounced dashboard refresh to prevent excessive calls
let refreshTimeout;
function debouncedDashboardRefresh(callback, delay = 1000) {
    clearTimeout(refreshTimeout);
    refreshTimeout = setTimeout(callback, delay);
}

async function fetchDashboardData() {
    try {
        const response = await fetchWithRetry('/api/dashboard-data');
        const payload = await response.json();
        localStorage.setItem('dashboardCache', JSON.stringify(payload));
        return payload;
    } catch (error) {
        console.warn('Dashboard fetch failed, using cache', error);
        return getCachedData();
    }
}

// Clean old cache entries periodically
function cleanCache() {
    const now = Date.now();
    for (const [key, value] of apiCache.entries()) {
        if (!isCacheValid(value.timestamp)) {
            apiCache.delete(key);
        }
    }
}

function highlightActiveNav() {
    const path = window.location.pathname;
    const navLinks = document.querySelectorAll('.app-nav .nav-link');
    navLinks.forEach((link) => {
        if (link.getAttribute('href') === path) {
            link.classList.add('active');
        } else {
            link.classList.remove('active');
    }
    });
}

const COMMANDS = [
    { label: 'Go to Dashboard', tags: 'dashboard home', action: () => window.location.href = '/dashboard' },
    { label: 'Go to Scout', tags: 'scout ai signals', action: () => window.location.href = '/scout' },
    { label: 'Go to Trades', tags: 'trades positions', action: () => window.location.href = '/trades' },
    { label: 'Go to TJR Liquidity', tags: 'tjr liquidity analysis', action: () => window.location.href = '/tjr' },
    { label: 'Go to Data Streams', tags: 'streams data feeds', action: () => window.location.href = '/data-streams' },
    { label: 'Go to Risk', tags: 'risk limits controls', action: () => window.location.href = '/risk' },
    { label: 'Start Trading', tags: 'trading start play', action: () => document.getElementById('startTrading')?.click() },
    { label: 'Stop Trading', tags: 'trading stop pause', action: () => document.getElementById('stopTrading')?.click() },
    { label: 'Emergency Stop', tags: 'kill emergency halt', action: () => document.getElementById('emergencyStop')?.click() },
];

function renderCommandPalette() {
    const input = document.getElementById('commandSearch');
    const results = document.getElementById('commandResults');
    if (!input || !results) return;

    const render = (query = '') => {
        const filtered = COMMANDS.filter(cmd =>
            cmd.label.toLowerCase().includes(query.toLowerCase()) ||
            cmd.tags.includes(query.toLowerCase())
        );

        if (!filtered.length) {
            results.innerHTML = '<div class="text-muted text-center py-3 small">No matches</div>';
            return;
        }

        results.innerHTML = filtered.map((cmd, index) => `
            <button class="list-group-item list-group-item-action ${index === 0 ? 'active' : ''}" data-index="${index}">
                ${cmd.label}
            </button>
        `).join('');
    };

    const execute = (index = 0) => {
        const cmd = COMMANDS[index];
        if (cmd && typeof cmd.action === 'function') {
            cmd.action();
            const modalEl = document.getElementById('commandPalette');
            const modal = bootstrap.Modal.getInstance(modalEl);
            modal?.hide();
            input.value = '';
            render('');
    }
    };

    results.addEventListener('click', (event) => {
        const target = event.target.closest('[data-index]');
        if (target) {
            execute(Number(target.dataset.index));
        }
    });

    input.addEventListener('input', () => render(input.value));
    input.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            execute(0);
        }
    });

    render();
}

function registerToast() {
    const container = document.getElementById('globalToastContainer');
    if (!container) return;

    window.showGlobalToast = (message, variant = 'info') => {
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-bg-${variant}`;
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        container.appendChild(toast);
        new bootstrap.Toast(toast, { delay: 3500 }).show();
    };
}

document.addEventListener('DOMContentLoaded', () => {
    highlightActiveNav();
    renderCommandPalette();
    registerToast();
    
    // Clean cache every 30 seconds
    setInterval(cleanCache, 30000);
});