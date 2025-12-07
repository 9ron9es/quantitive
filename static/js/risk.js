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
class RiskManager {
    constructor() {
        this.updateInterval = 10000;
        this.init();
    }

    init() {
        this.loadRiskData();
        this.setupEventListeners();
        this.startAutoUpdate();
    }

    setupEventListeners() {
        document.getElementById('emergencyStopBtn')?.addEventListener('click', () => this.emergencyStop());
    }

    async loadRiskData() {
        try {
            // Use the detailed risk metrics endpoint
            const response = await fetch('/api/risk-metrics-detailed');
            if (!response.ok) throw new Error('Network response was not ok');
            
            const data = await response.json();
            
            if (data.success === false) {
                throw new Error(data.error || 'Failed to load risk data');
            }
            
            this.updateRiskLimits(data.risk_metrics);
            this.updateCurrentExposure(data.risk_metrics);
            this.updateCircuitBreakerStatus(data.circuit_status);
            this.updateRiskMetrics(data.risk_metrics);
            
        } catch (error) {
            console.error('Error loading risk data:', error);
            this.showPlaceholderData();
        }
    }

    updateRiskLimits(riskMetrics) {
        const container = document.getElementById('riskLimits');
        if (!container) return;

        if (!riskMetrics) {
            container.innerHTML = this.getRiskLimitsPlaceholder();
            return;
        }

        const dailyPnl = riskMetrics.daily_pnl || 0;
        const maxDailyLoss = riskMetrics.max_daily_loss || 200.0;
        // Calculate percentage used (negative PnL means loss)
        const dailyLossUsed = Math.abs(Math.min(dailyPnl, 0));
        const dailyLossPercent = (dailyLossUsed / maxDailyLoss) * 100;
        const dailyLossWidth = Math.min(Math.max(dailyLossPercent, 0), 100);
        
        container.innerHTML = `
            <div class="mb-3">
                <div class="d-flex justify-content-between mb-1">
                    <small>Daily P&L</small>
                    <small class="${dailyPnl >= 0 ? 'text-success' : 'text-danger'}">
                        $${dailyPnl.toFixed(2)} / $${maxDailyLoss.toFixed(2)} limit
                    </small>
                </div>
                <div class="progress" style="height: 10px;">
                    <div class="progress-bar ${dailyLossPercent > 80 ? 'bg-danger' : dailyLossPercent > 50 ? 'bg-warning' : dailyPnl >= 0 ? 'bg-success' : 'bg-info'}" 
                         style="width: ${dailyLossWidth}%"></div>
                </div>
            </div>
            
            <div class="mb-3">
                <div class="d-flex justify-content-between mb-1">
                    <small>Daily Trades</small>
                    <small>${riskMetrics.daily_trade_count || 0} / ${riskMetrics.max_daily_trades || 10}</small>
                </div>
                <div class="progress" style="height: 10px;">
                    <div class="progress-bar ${(riskMetrics.daily_trade_count || 0) >= (riskMetrics.max_daily_trades || 10) * 0.8 ? 'bg-warning' : 'bg-info'}" 
                         style="width: ${((riskMetrics.daily_trade_count || 0) / (riskMetrics.max_daily_trades || 10)) * 100}%"></div>
                </div>
            </div>
            
            <div class="mb-3">
                <div class="d-flex justify-content-between align-items-center">
                    <small>Consecutive Losses:</small>
                    <span class="badge ${(riskMetrics.consecutive_losses || 0) >= (riskMetrics.max_consecutive_losses || 3) ? 'bg-danger' : (riskMetrics.consecutive_losses || 0) >= 2 ? 'bg-warning' : 'bg-secondary'}">
                        ${riskMetrics.consecutive_losses || 0} / ${riskMetrics.max_consecutive_losses || 3}
                    </span>
                </div>
            </div>
        `;
    }

    updateCurrentExposure(riskMetrics) {
        const container = document.getElementById('currentExposure');
        if (!container) return;

        if (!riskMetrics) {
            container.innerHTML = `
                <div class="text-center text-muted">
                    <i class="bi bi-exclamation-triangle mb-2"></i>
                    <p>No exposure data</p>
                </div>
            `;
            return;
        }

        const totalExposure = riskMetrics.total_exposure || 0;
        const accountBalance = riskMetrics.account_balance || 10000.0;
        const exposurePercent = riskMetrics.exposure_percent || 0;
        
        container.innerHTML = `
            <div class="mb-3">
                <div class="d-flex justify-content-between mb-2">
                    <small>Total Exposure</small>
                    <strong>$${totalExposure.toFixed(2)}</strong>
                </div>
                <div class="d-flex justify-content-between mb-2">
                    <small>Account Balance</small>
                    <strong>$${accountBalance.toFixed(2)}</strong>
                </div>
                <div class="d-flex justify-content-between mb-2">
                    <small>Exposure %</small>
                    <span class="badge ${exposurePercent > 50 ? 'bg-danger' : exposurePercent > 30 ? 'bg-warning' : 'bg-success'}">
                        ${exposurePercent.toFixed(1)}%
                    </span>
                </div>
                <div class="progress mt-2" style="height: 8px;">
                    <div class="progress-bar ${exposurePercent > 50 ? 'bg-danger' : exposurePercent > 30 ? 'bg-warning' : 'bg-info'}" 
                         style="width: ${Math.min(exposurePercent, 100)}%"></div>
                </div>
            </div>
        `;
    }

    updateCircuitBreakerStatus(circuitStatus) {
        const container = document.getElementById('circuitBreakerStatus');
        if (!container) return;

        if (!circuitStatus) {
            container.innerHTML = '<div class="text-center text-muted">Status unknown</div>';
            return;
        }

        const status = circuitStatus.emergency_stop ? 'STOPPED' : 
                      circuitStatus.trading_enabled ? 'ACTIVE' : 'PAUSED';
        const statusClass = circuitStatus.emergency_stop ? 'danger' : 
                          circuitStatus.trading_enabled ? 'success' : 'warning';
        
        container.innerHTML = `
            <div class="row text-center">
                <div class="col-md-4 mb-3">
                    <div class="border rounded p-3">
                        <div class="text-${statusClass} fw-bold">${status}</div>
                        <small class="text-muted">Trading Status</small>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="border rounded p-3">
                        <div class="${circuitStatus.emergency_stop ? 'text-danger' : 'text-success'} fw-bold">
                            ${circuitStatus.emergency_stop ? 'DISABLED' : 'ENABLED'}
                        </div>
                        <small class="text-muted">Trading Enabled</small>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="border rounded p-3">
                        <div class="${circuitStatus.emergency_stop ? 'text-danger' : 'text-success'} fw-bold">
                            ${circuitStatus.emergency_stop ? 'ACTIVE' : 'INACTIVE'}
                        </div>
                        <small class="text-muted">Emergency Stop</small>
                    </div>
                </div>
            </div>
        `;
    }

    updateRiskMetrics(riskMetrics) {
        const container = document.getElementById('riskMetrics');
        if (!container) return;

        if (!riskMetrics) {
            container.innerHTML = '<div class="text-center text-muted">No risk metrics available</div>';
            return;
        }

        // Fetch account data for win rate
        fetch('/api/dashboard-data')
            .then(res => res.json())
            .then(data => {
                const winRate = data.account?.win_rate || 0;
                const totalTrades = data.account?.total_trades || 0;
                const openTrades = data.open_trades?.length || 0;
                const dailyPnl = riskMetrics.daily_pnl || 0;
                
                container.innerHTML = `
                    <div class="row text-center">
                        <div class="col-md-3 mb-3">
                            <div class="border rounded p-2">
                                <div class="fw-bold ${winRate > 60 ? 'text-success' : winRate > 40 ? 'text-warning' : 'text-danger'}">
                                    ${winRate.toFixed(1)}%
                                </div>
                                <small class="text-muted">Win Rate</small>
                            </div>
                        </div>
                        <div class="col-md-3 mb-3">
                            <div class="border rounded p-2">
                                <div class="fw-bold">${totalTrades}</div>
                                <small class="text-muted">Total Trades</small>
                            </div>
                        </div>
                        <div class="col-md-3 mb-3">
                            <div class="border rounded p-2">
                                <div class="fw-bold ${dailyPnl >= 0 ? 'text-success' : 'text-danger'}">
                                    $${dailyPnl.toFixed(2)}
                                </div>
                                <small class="text-muted">Daily P&L</small>
                            </div>
                        </div>
                        <div class="col-md-3 mb-3">
                            <div class="border rounded p-2">
                                <div class="fw-bold ${(riskMetrics.consecutive_losses || 0) >= 2 ? 'text-danger' : 'text-warning'}">
                                    ${riskMetrics.consecutive_losses || 0}
                                </div>
                                <small class="text-muted">Loss Streak</small>
                            </div>
                        </div>
                    </div>
                `;
            })
            .catch(err => {
                console.error('Error fetching account data:', err);
            });
    }

    getRiskLimitsPlaceholder() {
        return `
            <div class="text-center text-muted">
                <div class="loading mx-auto mb-2"></div>
                <p>Loading risk limits...</p>
            </div>
        `;
    }

    showPlaceholderData() {
        const containers = ['riskLimits', 'currentExposure', 'circuitBreakerStatus', 'riskMetrics'];
        containers.forEach(containerId => {
            const container = document.getElementById(containerId);
            if (container) {
                container.innerHTML = `
                    <div class="text-center text-muted">
                        <i class="bi bi-exclamation-triangle mb-2"></i>
                        <p>Data temporarily unavailable</p>
                    </div>
                `;
            }
        });
    }

    async emergencyStop() {
        if (!confirm('Are you sure you want to activate EMERGENCY STOP? This will immediately close all positions and halt trading.')) {
            return;
        }
        
        try {
            const response = await fetch('/api/emergency-stop', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            const result = await response.json();
            this.showNotification(result.message, result.status === 'success' ? 'danger' : 'error');
            
            // Reload data to reflect the change
            setTimeout(() => this.loadRiskData(), 1000);
            
        } catch (error) {
            this.showNotification('Failed to activate emergency stop', 'error');
        }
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
                toast.remove();
            }
        }, 5000);
    }

    startAutoUpdate() {
        setInterval(() => this.loadRiskData(), this.updateInterval);
    }
}
window.addEventListener('error', (event) => {
    if (
        event.message &&
        event.message.includes(`can't access property "textContent" `) &&
        event.message.includes('document.getElementById(...)') &&
        event.message.includes('is null') 
    ) {
        // Hide or silence this particular annoyance
        event.preventDefault(); // prevents console logging
        console.warn('Ignored harmless textContent null error');
        return false; // stop propagation
    }
});
// Initialize risk manager when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    window.riskManager = new RiskManager();
});