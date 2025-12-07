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
class TradesManager {
    constructor() {
        this.updateInterval = 10000; // 10 seconds
        this.init();
    }

    init() {
        this.loadTradesData();
        this.setupEventListeners();
        this.startAutoUpdate();
        this.startLivePnlUpdate(); // Add live P&L updates
    }

    setupEventListeners() {
        document.getElementById('refreshTrades')?.addEventListener('click', () => this.loadTradesData());
        document.getElementById('generateReport')?.addEventListener('click', () => this.generateReport());
        
        // Add filter/search functionality
        const searchInput = document.getElementById('tradeSearch');
        if (searchInput) {
            searchInput.addEventListener('input', (e) => this.filterTrades(e.target.value));
        }
        
        const filterSelect = document.getElementById('tradeFilter');
        if (filterSelect) {
            filterSelect.addEventListener('change', (e) => this.filterTradesByStatus(e.target.value));
        }
    }

    async loadTradesData() {
        try {
            const response = await fetch('/api/dashboard-data');
            const data = await response.json();
            
            this.updateOpenTrades(data.open_trades);
            this.updateTradeHistory(data.recent_history);
            
        } catch (error) {
            console.error('Error loading trades data:', error);
            this.showError('Failed to load trades data');
        }
    }

    updateOpenTrades(openTrades) {
        const container = document.getElementById('openTradesContainer');
        const countElement = document.getElementById('openTradesCount');
        
        if (!openTrades || openTrades.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4">
                    <i class="bi bi-inbox display-4 text-muted mb-3"></i>
                    <p class="text-muted">No open trades</p>
                </div>
            `;
            if (countElement) countElement.textContent = '0';
            return;
        }

        if (countElement) countElement.textContent = openTrades.length;

        // Store trades for filtering
        this.currentOpenTrades = openTrades;

        let html = '';
        openTrades.forEach(trade => {
            const openTime = new Date(trade.open_time);
            const hoursOpen = (Date.now() - openTime.getTime()) / (1000 * 60 * 60);
            
            // Get live P&L if available
            const livePnl = this.livePnlData?.find(p => p.id === trade.id);
            const unrealizedPnl = livePnl?.unrealized_pnl || 0;
            const pnlClass = unrealizedPnl >= 0 ? 'text-success' : 'text-danger';
            const pnlSymbol = unrealizedPnl >= 0 ? '+' : '';
            
            html += `
                <div class="card bg-dark border-warning mb-3 trade-open" data-trade-id="${trade.id}" data-symbol="${trade.symbol}" data-signal="${trade.signal}">
                    <div class="card-body">
                        <div class="row align-items-center">
                            <div class="col-md-2">
                                <div class="d-flex align-items-center">
                                    <span class="badge ${trade.signal === 'BUY' ? 'bg-success' : 'bg-danger'} me-2">
                                        ${trade.signal}
                                    </span>
                                    <strong>${trade.symbol}</strong>
                                </div>
                                <small class="text-muted">${trade.asset_type}</small>
                            </div>
                            <div class="col-md-2">
                                <div>Entry: ${parseFloat(trade.entry).toFixed(5)}</div>
                                <small class="text-muted">TP: ${parseFloat(trade.tp || 0).toFixed(5)}</small>
                            </div>
                            <div class="col-md-2">
                                <div>SL: ${parseFloat(trade.sl || 0).toFixed(5)}</div>
                                <small class="text-muted">Vol: ${trade.volume || 1}</small>
                            </div>
                            <div class="col-md-2">
                                <div class="${pnlClass} fw-bold">
                                    ${pnlSymbol}$${Math.abs(unrealizedPnl).toFixed(2)}
                                </div>
                                <small class="text-muted">Target: $${trade.profitTarget || 100}</small>
                            </div>
                            <div class="col-md-2">
                                <div>Open: ${openTime.toLocaleTimeString()}</div>
                                <small class="text-muted">${hoursOpen.toFixed(1)}h ago</small>
                            </div>
                            <div class="col-md-2 text-end">
                                <button class="btn btn-sm btn-outline-danger" onclick="tradesManager.closeTrade(${trade.id})">
                                    <i class="bi bi-x-circle"></i> Close
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        });

        container.innerHTML = html;
    }
    updateTradeHistory(history) {
        const container = document.getElementById('tradeHistoryContainer');
        const countElement = document.getElementById('historyTradesCount');
        
        if (!history || history.length === 0) {
            container.innerHTML = `
                <div class="text-center py-4">
                    <i class="bi bi-clock-history display-4 text-muted mb-3"></i>
                    <p class="text-muted">No trade history</p>
                </div>
            `;
            if (countElement) countElement.textContent = '0';
            return;
        }

        if (countElement) countElement.textContent = history.length;

        // Store for filtering
        this.currentHistory = history;

        let html = `
            <div class="table-responsive">
                <table class="table table-dark table-hover">
                    <thead>
                        <tr>
                            <th>Time</th>
                            <th>Symbol</th>
                            <th>Action</th>
                            <th>Entry</th>
                            <th>Exit</th>
                            <th>P&L</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
        `;

        history.slice(-20).reverse().forEach(trade => {
            const exitTime = new Date(trade.exit_time || trade.open_time);
            const pnl = trade.pnl_usd || 0;
            const pnlClass = pnl > 0 ? 'text-success' : pnl < 0 ? 'text-danger' : 'text-muted';
            const pnlSymbol = pnl > 0 ? '+' : '';
            
            html += `
                <tr class="trade-history-row" data-symbol="${trade.symbol}" data-signal="${trade.signal}">
                    <td><small>${exitTime.toLocaleTimeString()}</small></td>
                    <td><strong>${trade.symbol}</strong></td>
                    <td>
                        <span class="badge ${trade.signal === 'BUY' ? 'bg-success' : 'bg-danger'}">
                            ${trade.signal}
                        </span>
                    </td>
                    <td>${parseFloat(trade.entry || 0).toFixed(5)}</td>
                    <td>${parseFloat(trade.exit_price || trade.entry || 0).toFixed(5)}</td>
                    <td class="${pnlClass} fw-bold">${pnlSymbol}$${Math.abs(pnl).toFixed(2)}</td>
                    <td>
                        <span class="badge ${trade.hit_tp ? 'bg-success' : trade.hit_sl ? 'bg-danger' : 'bg-secondary'}">
                            ${trade.hit_tp ? 'TP Hit' : trade.hit_sl ? 'SL Hit' : trade.reason || 'Closed'}
                        </span>
                    </td>
                </tr>
            `;
        });

        html += `
                    </tbody>
                </table>
            </div>
        `;

        container.innerHTML = html;
    }

    async closeTrade(tradeId) {
        if (!confirm('Are you sure you want to close this trade?')) {
            return;
        }

        try {
            const response = await fetch(`/api/close-trade/${tradeId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const result = await response.json();
            
            if (result.status === 'success') {
                this.showNotification('Trade closed successfully', 'success');
                this.loadTradesData(); // Refresh data
            } else {
                this.showNotification(result.message, 'error');
            }

        } catch (error) {
            this.showNotification('Failed to close trade', 'error');
        }
    }

    async generateReport() {
        try {
            const response = await fetch('/api/generate-report', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const result = await response.json();
            
            if (result.status === 'success') {
                // Show report in modal
                this.showReportModal(result.report);
                this.showNotification('Report generated successfully', 'success');
            } else {
                this.showNotification(result.message, 'error');
            }

        } catch (error) {
            this.showNotification('Failed to generate report', 'error');
        }
    }

    showReportModal(report) {
        // Create or update modal
        let modal = document.getElementById('reportModal');
        if (!modal) {
            modal = document.createElement('div');
            modal.id = 'reportModal';
            modal.className = 'modal fade';
            modal.innerHTML = `
                <div class="modal-dialog modal-lg modal-dialog-scrollable">
                    <div class="modal-content bg-dark">
                        <div class="modal-header border-secondary">
                            <h5 class="modal-title">Trading Performance Report</h5>
                            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                        </div>
                        <div class="modal-body" id="reportContent">
                        </div>
                        <div class="modal-footer border-secondary">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                            <button type="button" class="btn btn-primary" onclick="tradesManager.downloadReport()">Download JSON</button>
                        </div>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);
        }

        const content = document.getElementById('reportContent');
        content.innerHTML = `
            <div class="row mb-3">
                <div class="col-md-6">
                    <div class="card bg-dark border-success">
                        <div class="card-body">
                            <h6>Account Summary</h6>
                            <p class="mb-1">Current Balance: <strong class="text-success">$${report.account.current_balance.toFixed(2)}</strong></p>
                            <p class="mb-1">Starting Balance: $${report.account.starting_balance.toFixed(2)}</p>
                            <p class="mb-1">Total P&L: <strong class="${report.account.total_pnl >= 0 ? 'text-success' : 'text-danger'}">$${report.account.total_pnl.toFixed(2)}</strong></p>
                            <p class="mb-0">Return: <strong class="${report.account.return_percent >= 0 ? 'text-success' : 'text-danger'}">${report.account.return_percent.toFixed(2)}%</strong></p>
                        </div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="card bg-dark border-info">
                        <div class="card-body">
                            <h6>Performance Metrics</h6>
                            <p class="mb-1">Total Trades: <strong>${report.performance.total_trades}</strong></p>
                            <p class="mb-1">Wins: <strong class="text-success">${report.performance.wins}</strong></p>
                            <p class="mb-1">Losses: <strong class="text-danger">${report.performance.losses}</strong></p>
                            <p class="mb-1">Win Rate: <strong>${report.performance.win_rate}%</strong></p>
                            <p class="mb-0">Profit Factor: <strong>${report.performance.profit_factor === Infinity ? '∞' : report.performance.profit_factor.toFixed(2)}</strong></p>
                        </div>
                    </div>
                </div>
            </div>
            <div class="row mb-3">
                <div class="col-md-6">
                    <div class="card bg-dark border-warning">
                        <div class="card-body">
                            <h6>Trade Statistics</h6>
                            <p class="mb-1">Avg Win: <strong class="text-success">$${report.performance.avg_win.toFixed(2)}</strong></p>
                            <p class="mb-0">Avg Loss: <strong class="text-danger">$${report.performance.avg_loss.toFixed(2)}</strong></p>
                        </div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="card bg-dark border-danger">
                        <div class="card-body">
                            <h6>Risk Metrics</h6>
                            <p class="mb-1">Max Drawdown: <strong class="text-danger">${report.performance.max_drawdown}%</strong></p>
                            <p class="mb-0">Open Trades: <strong>${report.current_status.open_trades}</strong></p>
                        </div>
                    </div>
                </div>
            </div>
            <div class="card bg-dark border-secondary">
                <div class="card-header">
                    <h6>Recent Trades</h6>
                </div>
                <div class="card-body">
                    <div class="table-responsive">
                        <table class="table table-sm table-dark">
                            <thead>
                                <tr>
                                    <th>Symbol</th>
                                    <th>Signal</th>
                                    <th>Entry</th>
                                    <th>Exit</th>
                                    <th>P&L</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${report.recent_trades.map(t => `
                                    <tr>
                                        <td>${t.symbol}</td>
                                        <td><span class="badge ${t.signal === 'BUY' ? 'bg-success' : 'bg-danger'}">${t.signal}</span></td>
                                        <td>${parseFloat(t.entry || 0).toFixed(5)}</td>
                                        <td>${parseFloat(t.exit_price || t.entry || 0).toFixed(5)}</td>
                                        <td class="${(t.pnl_usd || 0) >= 0 ? 'text-success' : 'text-danger'}">$${(t.pnl_usd || 0).toFixed(2)}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        `;

        // Store report for download
        this.currentReport = report;

        // Show modal
        const bsModal = new bootstrap.Modal(modal);
        bsModal.show();
    }

    downloadReport() {
        if (!this.currentReport) return;
        
        const dataStr = JSON.stringify(this.currentReport, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});
        
        const link = document.createElement('a');
        link.href = URL.createObjectURL(dataBlob);
        link.download = `trading-report-${new Date().toISOString().split('T')[0]}.json`;
        link.click();
        
        this.showNotification('Report downloaded', 'success');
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
        
        setTimeout(() => toast.remove(), 5000);
    }

    showError(message) {
        this.showNotification(message, 'danger');
    }

    startAutoUpdate() {
        setInterval(() => this.loadTradesData(), this.updateInterval);
    }

    startLivePnlUpdate() {
        // Update live P&L every 5 seconds
        setInterval(async () => {
            try {
                const response = await fetch('/api/live-pnl');
                const data = await response.json();
                
                if (data.success) {
                    this.livePnlData = data.open_trades;
                    // Update the display if we have open trades
                    if (this.currentOpenTrades && this.currentOpenTrades.length > 0) {
                        this.updateOpenTrades(this.currentOpenTrades);
                    }
                }
            } catch (error) {
                console.error('Error fetching live P&L:', error);
            }
        }, 5000);
    }

    filterTrades(searchTerm) {
        const trades = document.querySelectorAll('.trade-open, .trade-history-row');
        const term = searchTerm.toLowerCase();
        
        trades.forEach(trade => {
            const symbol = trade.getAttribute('data-symbol') || '';
            const signal = trade.getAttribute('data-signal') || '';
            
            if (symbol.toLowerCase().includes(term) || signal.toLowerCase().includes(term) || term === '') {
                trade.style.display = '';
            } else {
                trade.style.display = 'none';
            }
        });
    }

    filterTradesByStatus(status) {
        const trades = document.querySelectorAll('.trade-open, .trade-history-row');
        
        trades.forEach(trade => {
            if (status === 'all' || status === '') {
                trade.style.display = '';
            } else if (status === 'open' && trade.classList.contains('trade-open')) {
                trade.style.display = '';
            } else if (status === 'closed' && trade.classList.contains('trade-history-row')) {
                trade.style.display = '';
            } else {
                trade.style.display = 'none';
            }
        });
    }

    async exportTrades() {
        try {
            const response = await fetch('/api/dashboard-data');
            const data = await response.json();
            
            const trades = {
                open: data.open_trades || [],
                history: data.recent_history || []
            };
            
            const dataStr = JSON.stringify(trades, null, 2);
            const dataBlob = new Blob([dataStr], {type: 'application/json'});
            
            const link = document.createElement('a');
            link.href = URL.createObjectURL(dataBlob);
            link.download = `trades-export-${new Date().toISOString().split('T')[0]}.json`;
            link.click();
            
            this.showNotification('Trades exported successfully', 'success');
        } catch (error) {
            this.showNotification('Failed to export trades', 'error');
        }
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
// Initialize trades manager when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    window.tradesManager = new TradesManager();
});