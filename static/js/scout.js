// Add this to ALL your JavaScript files at the top
window.addEventListener('error', (event) => {
    if (event.message && event.message.includes('getElementById') && event.message.includes('null')) {
        event.preventDefault();
        return false;
    }
});

// Safe element getter function
function safeGetElement(id) {
    const element = document.getElementById(id);
    if (!element) {
        console.warn(`Element with id '${id}' not found`);
        return null;
    }
    return element;
}

class ScoutManager {
    constructor() {
        this.updateInterval = 5000; // Reduced to 5 seconds for faster updates
        this.init();
    }

    init() {
        this.loadScoutData();
        this.setupEventListeners();
        this.startAutoUpdate();
    }

    setupEventListeners() {
        // Manual refresh button if you add one
        document.addEventListener('click', (e) => {
            if (e.target.id === 'refreshScouts') {
                this.loadScoutData();
            }
            if (e.target.classList.contains('close-scout-btn')) {
                const scoutId = e.target.dataset.scoutId;
                this.closeScoutTrade(scoutId);
            }
            if (e.target.classList.contains('delete-scout-btn')) {
                const scoutId = e.target.dataset.scoutId;
                this.deleteScoutTrade(scoutId);
            }
            if (e.target.classList.contains('close-confirmed-trade-btn')) {
                const scoutId = e.target.dataset.scoutId;
                this.closeConfirmedTrade(scoutId);
            }
        });
    }

    async deleteScoutTrade(scoutId) {
        if (!confirm(`Are you sure you want to delete scout trade ${scoutId}? This action cannot be undone.`)) return;

        try {
            const response = await fetch(`/api/scout_trades/${scoutId}`, {
                method: 'DELETE'
            });
            const result = await response.json();

            if (result.status === 'success') {
                this.showNotification(result.message, 'success');
                this.loadScoutData();
            } else {
                this.showError(result.message);
            }
        } catch (error) {
            this.showError('Failed to delete scout trade.');
        }
    }

    async closeScoutTrade(scoutId) {
        if (!confirm(`Are you sure you want to close scout trade ${scoutId}?`)) return;

        try {
            const response = await fetch(`/api/close-scout-trade/${scoutId}`, {
                method: 'POST'
            });
            const result = await response.json();

            if (result.status === 'success') {
                this.showNotification(result.message, 'success');
                this.loadScoutData();
            } else {
                this.showError(result.message);
            }
        } catch (error) {
            this.showError('Failed to close scout trade.');
        }
    }

    async closeConfirmedTrade(tradeId) {
        if (!confirm(`Are you sure you want to close trade ${tradeId}?`)) return;

        try {
            const response = await fetch(`/api/close-trade/${tradeId}`, {
                method: 'POST'
            });
            const result = await response.json();

            if (result.status === 'success') {
                this.showNotification(result.message, 'success');
                this.loadScoutData();
            } else {
                this.showError(result.message);
            }
        } catch (error) {
            this.showError('Failed to close trade.');
        }
    }

    async loadScoutData() {
        try {
            console.log('Loading scout data...');
            const response = await fetch('/api/scout-data');
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            
            console.log('Scout data received:', data);
            this.updateScoutOverview(data);
            this.updateActiveScouts(data.active_scouts);
            this.updateConfirmedSignals(data.confirmed_signals);
            
        } catch (error) {
            console.error('Error loading scout data:', error);
            this.showError('Failed to load scout system data');
        }
    }

    updateScoutOverview(data) {
        const activeScouts = data.active_scouts?.length || 0;
        const confirmedSignals = data.confirmed_signals?.length || 0;
        
        const activeScoutsEl = document.getElementById('activeScoutsCount');
        const confirmedSignalsEl = document.getElementById('confirmedSignalsCount');
        
        if (activeScoutsEl) activeScoutsEl.textContent = activeScouts;
        if (confirmedSignalsEl) confirmedSignalsEl.textContent = confirmedSignals;
        
        // Update metrics
        this.updateScoutMetrics(data);
    }

    updateScoutMetrics(data) {
        const container = document.getElementById('scoutMetrics');
        if (!container) return;
        
        // Calculate real metrics from data
        const totalScouts = data.total_scouts || 0;
        const successfulScouts = data.successful_scouts || 0;
        const successRate = totalScouts > 0 ? Math.round((successfulScouts / totalScouts) * 100) : 0;
        const avgProfit = data.avg_profit || '0%';
        const avgDuration = data.avg_duration || '0min';
        const activeCount = data.active_scouts?.length || 0;
        
        container.innerHTML = `
            <div class="row text-center">
                <div class="col-6 mb-3">
                    <div class="border rounded p-2">
                        <div class="text-success fw-bold">${successRate}%</div>
                        <small class="text-muted">Success Rate</small>
                    </div>
                </div>
                <div class="col-6 mb-3">
                    <div class="border rounded p-2">
                        <div class="text-warning fw-bold">${avgProfit}</div>
                        <small class="text-muted">Avg Profit</small>
                    </div>
                </div>
                <div class="col-6">
                    <div class="border rounded p-2">
                        <div class="text-info fw-bold">${avgDuration}</div>
                        <small class="text-muted">Avg Duration</small>
                    </div>
                </div>
                <div class="col-6">
                    <div class="border rounded p-2">
                        <div class="text-primary fw-bold">${activeCount}</div>
                        <small class="text-muted">Active</small>
                    </div>
                </div>
            </div>
            <div class="mt-2 text-center">
                <button id="refreshScouts" class="btn btn-sm btn-outline-warning">
                    <i class="bi bi-arrow-clockwise"></i> Refresh
                </button>
            </div>
        `;
    }

    updateActiveScouts(activeScouts) {
        const container = document.getElementById('activeScoutsContainer');
        if (!container) return;
        
        if (!activeScouts || activeScouts.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4">
                    <i class="bi bi-binoculars display-4 text-muted mb-3"></i>
                    <p class="text-muted">No active scout trades</p>
                    <small class="text-muted">Scout trades will appear here when testing signals</small>
                </div>
            `;
            return;
        }

        let html = '<div class="row">';
        
        activeScouts.forEach((scout, index) => {
            // Handle different timestamp formats safely
            let startTime;
            if (scout.start_time) {
                // Check if it's already a timestamp in milliseconds or needs conversion
                startTime = scout.start_time > 1000000000000 ? 
                    new Date(scout.start_time) : 
                    new Date(scout.start_time * 1000);
            } else if (scout.open_time) {
                startTime = scout.open_time > 1000000000000 ? 
                    new Date(scout.open_time) : 
                    new Date(scout.open_time * 1000);
            } else {
                startTime = new Date();
            }
            
            const elapsedMinutes = Math.floor((Date.now() - startTime.getTime()) / (1000 * 60));
            const timeRemaining = Math.max(0, 30 - elapsedMinutes);
            const progressPercent = Math.min((elapsedMinutes / 30) * 100, 100);
            
            // Calculate current profit if possible
            const currentPrice = scout.current_price || scout.entry_price || scout.entry || 0;
            const entryPrice = scout.entry_price || scout.entry || 0;
            let profitPercent = 0;
            
            if (entryPrice > 0 && currentPrice > 0) {
                profitPercent = ((currentPrice - entryPrice) / entryPrice * 100 * (scout.signal === 'BUY' ? 1 : -1)).toFixed(2);
            }
            
            html += `
                <div class="col-md-6 col-lg-4 mb-3">
                    <div class="card bg-dark border-warning h-100">
                        <div class="card-body">
                            <div class="d-flex justify-content-between align-items-start mb-2">
                                <div>
                                    <span class="badge ${scout.signal === 'BUY' ? 'bg-success' : 'bg-danger'} me-2">
                                        ${scout.signal}
                                    </span>
                                    <strong>${scout.symbol}</strong>
                                </div>
                                <span class="badge bg-warning">Scout</span>
                            </div>
                            
                            <div class="row small text-muted mb-2">
                                <div class="col-6">Entry: ${parseFloat(entryPrice).toFixed(5)}</div>
                                <div class="col-6">Size: ${scout.volume || scout.size || 1}</div>
                            </div>
                            
                            <div class="row small text-muted mb-2">
                                <div class="col-6">Current: ${parseFloat(currentPrice).toFixed(5)}</div>
                                <div class="col-6 ${profitPercent >= 0 ? 'text-success' : 'text-danger'}">
                                    ${profitPercent >= 0 ? '+' : ''}${profitPercent}%
                                </div>
                            </div>
                            
                            <div class="progress mb-2" style="height: 6px;">
                                <div class="progress-bar bg-warning" 
                                    style="width: ${progressPercent}%"
                                    role="progressbar"
                                    aria-valuenow="${progressPercent}"
                                    aria-valuemin="0"
                                    aria-valuemax="100">
                                </div>
                            </div>
                            
                            <div class="d-flex justify-content-between small text-muted">
                                <span>Elapsed: ${elapsedMinutes}m</span>
                                <span>Left: ${timeRemaining}m</span>
                            </div>
                            
                            <div class="mt-2">
                                <button class="btn btn-outline-danger btn-sm close-scout-btn" data-scout-id="${scout.scout_id || scout.id}">Close Scout</button>
                            </div>

                            ${scout.reason ? `<div class="mt-2 small text-info"><i class="bi bi-info-circle"></i> ${scout.reason}</div>` : ''}
                        </div>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    }

    updateConfirmedSignals(confirmedSignals) {
        const container = document.getElementById('confirmedSignalsContainer');
        if (!container) return;
        
        if (!confirmedSignals || confirmedSignals.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4">
                    <i class="bi bi-check-circle display-4 text-muted mb-3"></i>
                    <p class="text-muted">No confirmed signals</p>
                    <small class="text-muted">Confirmed signals will appear here after successful scout trades</small>
                </div>
            `;
            return;
        }

        let html = '<div class="row">';
        
        confirmedSignals.forEach((signal, index) => {
            const profitPercent = (signal.profit_ratio * 100).toFixed(1);
            const confirmedTime = signal.confirmed_at || signal.timestamp || 'Recently';
            
            html += `
                <div class="col-md-6 col-lg-4 mb-3">
                    <div class="card bg-dark border-success h-100">
                        <div class="card-body">
                            <div class="d-flex justify-content-between align-items-start mb-2">
                                <div>
                                    <span class="badge ${signal.signal === 'BUY' ? 'bg-success' : 'bg-danger'} me-2">
                                        ${signal.signal}
                                    </span>
                                    <strong>${signal.symbol}</strong>
                                </div>
                                <span class="badge bg-success">Confirmed</span>
                            </div>
                            
                            <div class="row small text-muted mb-2">
                                <div class="col-6">Profit: <span class="text-success">+${profitPercent}%</span></div>
                                <div class="col-6">Type: ${signal.asset_type || 'crypto'}</div>
                            </div>
                            
                            <div class="row small text-muted mb-2">
                                <div class="col-6">Entry: ${parseFloat(signal.entry || 0).toFixed(5)}</div>
                                <div class="col-6">Target: ${parseFloat(signal.tp || 0).toFixed(5)}</div>
                            </div>
                            
                            <div class="row small text-muted">
                                <div class="col-12">
                                    <i class="bi bi-clock me-1"></i>
                                    Confirmed: ${confirmedTime}
                                </div>
                            </div>
                            
                            <div class="mt-3">
                                <small class="text-success">
                                    <i class="bi bi-check-circle me-1"></i>
                                    Ready for full position execution
                                </small>
                            </div>
                            
                            ${signal.scout_id ? `
                                <div class="mt-2">
                                    <small class="text-info">
                                        <i class="bi bi-link me-1"></i>
                                        Scout ID: ${signal.scout_id}
                                    </small>
                                </div>
                            ` : ''}

                            <div class="mt-2">
                                <button class="btn btn-outline-secondary btn-sm close-confirmed-trade-btn" data-scout-id="${signal.scout_id}">Close Trade</button>
                                <button class="btn btn-outline-danger btn-sm delete-scout-btn" data-scout-id="${signal.scout_id}">Delete</button>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    }

    showNotification(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-bg-${type} border-0 show`;
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        let container = document.getElementById('toastContainer');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toastContainer';
            container.className = 'toast-container position-fixed top-0 end-0 p-3';
            document.body.appendChild(container);
        }
        
        container.appendChild(toast);
        
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 5000);
    }

    showError(message) {
        this.showNotification(message, 'danger');
    }

    startAutoUpdate() {
        setInterval(() => this.loadScoutData(), this.updateInterval);
    }
}

// Initialize scout manager when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('Initializing Scout Manager...');
    window.scoutManager = new ScoutManager();
});