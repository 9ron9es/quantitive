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
class DashboardUpdater {
    constructor() {
        this.errorCount = 0;
        this.maxErrors = 5;
        this.retryDelay = 5000;
        this.autoRetry = true;
        this.tjrSnapshots = {};
        this.availableStreams = ['binance', 'forex', 'stocks', 'sentiment'];
        this.init();
    }

    init() {
        console.log("Dashboard updater initialized");
        this.setupEventListeners();
        if (window.__INITIAL_DASHBOARD__ && window.__INITIAL_DASHBOARD__.success) {
            this.updateAllSections(window.__INITIAL_DASHBOARD__);
        }
        this.startAutoRefresh();
        this.refreshData(); // Initial load
    }

    setupEventListeners() {
        // Trading controls
        document.getElementById('startTrading')?.addEventListener('click', () => {
            this.startTrading();
        });

        document.getElementById('stopTrading')?.addEventListener('click', () => {
            this.stopTrading();
        });

        document.getElementById('emergencyStop')?.addEventListener('click', () => {
            this.emergencyStop();
        });

        document.getElementById('tjrAssetSelector')?.addEventListener('change', (event) => {
            const assetType = event.target.value;
            this.renderTjrContext(assetType);
        });

        document.querySelectorAll('.stream-control').forEach((button) => {
            button.addEventListener('click', () => {
                const stream = button.dataset.stream;
                const action = button.dataset.action;
                this.controlStream(stream, action);
            });
        });

        document.addEventListener('click', (event) => {
            const target = event.target.closest('.stream-action');
            if (target) {
                this.controlStream(target.dataset.stream, target.dataset.action);
            }
        });
    }

    async refreshData() {
        try {
            const response = await fetch('/api/dashboard-data');
            const data = await response.json();
            
            console.log('Dashboard data received:', data);
            
            if (data.success) {
                this.updateAllSections(data);
                this.errorCount = 0;
            } else {
                this.handleError(data.error);
            }
        } catch (error) {
            this.handleError(error.message);
        }
    }

    updateAllSections(data) {
        try {
            this.updateSystemStatus(data);
            this.updateKeyMetrics(data);
            this.updateMarketPrices(data);
            this.updateScoutSystem(data);
            this.updateRecentActivity(data);
            this.updateLiquidityInsights(data.tjr || {});
            this.updateRiskMatrix(data.risk_metrics || {});
            this.updateAlphaFeed(data.tjr || {});
            this.updateCommandCenter(data);
            this.updateTimestamp(data.timestamp);
        } catch (error) {
            console.error('Error updating dashboard sections:', error);
            this.handleError('Error displaying dashboard data');
        }
    }

    updateSystemStatus(data) {
        const statusIndicator = document.getElementById('systemStatus');
        const statusText = document.getElementById('statusText');
        const statusSubtext = document.getElementById('statusSubtext');
        const modeBadge = document.getElementById('modeBadge');
        const modeText = document.getElementById('modeText');
        
        // Update trading mode
        if (data.system_info && data.system_info.main_scout_available) {
            modeBadge.className = 'badge bg-success';
            modeBadge.textContent = 'LIVE TRADING';
            modeText.textContent = 'main_scout.py Active';
            modeText.className = 'text-success d-block mt-1';
        } else {
            modeBadge.className = 'badge bg-secondary';
            modeBadge.textContent = 'DEMO MODE';
            modeText.textContent = 'Testing Interface';
            modeText.className = 'text-muted d-block mt-1';
        }

        // Update system status
        if (data.circuit_status && data.circuit_status.trading_enabled && !data.circuit_status.emergency_stop) {
            statusIndicator.className = 'status-indicator me-3 active';
            statusText.textContent = 'Trading Active';
            statusSubtext.textContent = 'All systems operational';
        } else if (data.circuit_status && data.circuit_status.emergency_stop) {
            statusIndicator.className = 'status-indicator me-3 stopped';
            statusText.textContent = 'EMERGENCY STOP';
            statusSubtext.textContent = 'Trading halted';
        } else {
            statusIndicator.className = 'status-indicator me-3 paused';
            statusText.textContent = 'Trading Paused';
            statusSubtext.textContent = 'Ready to start';
        }
    }

    updateKeyMetrics(data) {
        try {
            // Account Balance - FIXED: Use correct field names
            const balance = data.account?.balance || 0;
            const totalPnl = data.account?.total_pnl || 0;
            
            const balanceElement = document.getElementById('accountBalance');
            const pnlElement = document.getElementById('totalPnl');
            
            if (balanceElement) {
                balanceElement.textContent = `$${parseFloat(balance).toLocaleString('en-US', {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2
                })}`;
            }
            
            if (pnlElement) {
                pnlElement.textContent = `Total P&L: $${parseFloat(totalPnl).toLocaleString('en-US', {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2
                })}`;
                pnlElement.className = totalPnl >= 0 ? 'text-success opacity-75' : 'text-danger opacity-75';
            }

            // Win Rate - FIXED: Use correct field names
            const winRate = data.account?.win_rate || 0;
            const totalTrades = data.account?.total_trades || 0;
            
            document.getElementById('winRate').textContent = `${winRate}%`;
            document.getElementById('tradeCount').textContent = `Total Trades: ${totalTrades}`;

            // Open Trades - FIXED: Use correct field names
            const openTrades = data.account?.open_count || 0;
            const dailyTrades = data.risk_metrics?.daily_trade_count || 0;
            
            document.getElementById('openTrades').textContent = openTrades;
            document.getElementById('dailyTrades').textContent = `Today: ${dailyTrades} trades`;

            // Market Sentiment - FIXED: Use correct field names
            const sentimentScore = data.sentiment?.overall_sentiment || 0;
            const sentimentLabel = data.sentiment?.sentiment_trend || 'Neutral';
            
            document.getElementById('sentimentScore').textContent = parseFloat(sentimentScore).toFixed(3);
            document.getElementById('sentimentLabel').textContent = sentimentLabel;
            
        } catch (error) {
            console.error('Error updating key metrics:', error);
        }
    }

    updateMarketPrices(data) {
        const pricesBody = document.getElementById('pricesBody');
        if (!pricesBody) return;

        let pricesHtml = '';
        let symbolCount = 0;

        // Process crypto prices
        if (data.prices?.crypto && data.prices.crypto.length > 0) {
            data.prices.crypto.forEach(item => {
                const price = item.close || item.price || 0;
                const volume = item.volume_base || item.volume || 0;
                const change = this.calculateChange(item);
                pricesHtml += this.createPriceRow(item.symbol, price, volume, item.event_time, false, change);
                symbolCount += 1;
            });
        }

        // Process forex prices
        if (data.prices?.forex && data.prices.forex.length > 0) {
            data.prices.forex.forEach(item => {
                const price = item.rate || item.price || 0;
                const change = this.calculateChange(item);
                pricesHtml += this.createPriceRow(item.pair, price, null, item.timestamp, true, change);
                symbolCount += 1;
            });
        }

        // Process stock prices
        if (data.prices?.stocks && data.prices.stocks.length > 0) {
            data.prices.stocks.forEach(item => {
                const price = item.close || item.price || 0;
                const volume = item.volume || 0;
                const change = this.calculateChange(item);
                pricesHtml += this.createPriceRow(item.ticker, price, volume, item.timestamp, false, change);
                symbolCount += 1;
            });
        }

        if (!pricesHtml) {
            pricesHtml = `
                <tr>
                    <td colspan="5" class="text-center text-muted">
                        No market data available
                    </td>
                </tr>
            `;
        }

        pricesBody.innerHTML = pricesHtml;
        const priceCount = document.getElementById('priceCount');
        if (priceCount) {
            priceCount.textContent = `${symbolCount} assets`;
        }
    }

    createPriceRow(symbol, price, volume, timestamp, isForex = false, change = 0) {
        const priceFormatted = isForex ? parseFloat(price).toFixed(5) : parseFloat(price).toFixed(2);
        const volumeFormatted = volume ? this.formatVolume(volume) : 'N/A';
        const timeFormatted = this.formatTime(timestamp);
        const changeClass = change > 0 ? 'text-success' : change < 0 ? 'text-danger' : 'text-muted';
        const changeSymbol = change > 0 ? '+' : '';
        
        return `
            <tr>
                <td><strong>${symbol}</strong></td>
                <td>${isForex ? '' : '$'}${priceFormatted}</td>
                <td class="${changeClass}">${changeSymbol}${change.toFixed(2)}%</td>
                <td>${volumeFormatted}</td>
                <td><small class="text-muted">${timeFormatted}</small></td>
            </tr>
        `;
    }

    updateScoutSystem(data) {
        const activeScoutsCount = data.active_scouts && Array.isArray(data.active_scouts) ? data.active_scouts.length : 0;
        const confirmedSignalsCount = data.confirmed_signals && typeof data.confirmed_signals === 'object' ? Object.keys(data.confirmed_signals).length : 0;

        document.getElementById('activeScouts').textContent = activeScoutsCount;
        document.getElementById('confirmedSignals').textContent = confirmedSignalsCount;

        const scoutSignals = document.getElementById('scoutSignals');
        if (!scoutSignals) return;

        let signalsHtml = '';

        if (activeScoutsCount > 0 && Array.isArray(data.active_scouts)) {
            data.active_scouts.forEach(scout => {
                signalsHtml += `
                    <div class="alert alert-warning alert-sm mb-2">
                        <small>
                            <strong>${scout.symbol || 'Unknown'}</strong><br>
                            Monitoring for entry...
                        </small>
                    </div>
                `;
            });
        } else {
            signalsHtml = `
                <div class="text-center text-muted">
                    <small>No active scouts</small>
                </div>
            `;
        }

        scoutSignals.innerHTML = signalsHtml;
    }

    updateRecentActivity(data) {
        const activityBody = document.getElementById('activityBody');
        if (!activityBody) return;

        let activityHtml = '';

        // Show recent trades from history - FIXED: Use correct data structure
        if (data.recent_history && data.recent_history.length > 0) {
            data.recent_history.forEach(trade => {
                const pnl = trade.pnl_usd || trade.pnl || 0;
                const pnlClass = pnl >= 0 ? 'text-success' : 'text-danger';
                const statusClass = trade.status === 'closed' ? 'text-success' : 'text-warning';
                const timestamp = trade.exit_time || trade.timestamp || trade.open_time;
                
                activityHtml += `
                    <tr>
                        <td class="text-muted">${this.formatTime(timestamp)}</td>
                        <td><strong>${trade.symbol}</strong></td>
                        <td>${trade.signal || 'trade'}</td>
                        <td>$${parseFloat(trade.entry || trade.price || 0).toFixed(2)}</td>
                        <td class="${pnlClass}">$${parseFloat(pnl).toFixed(2)}</td>
                        <td class="${statusClass}">${trade.status || 'closed'}</td>
                    </tr>
                `;
            });
        }

        // Show open trades - FIXED: Use correct data structure
        if (data.open_trades && data.open_trades.length > 0) {
            data.open_trades.forEach(trade => {
                const timestamp = trade.open_time || trade.timestamp;
                activityHtml += `
                    <tr>
                        <td class="text-muted">${this.formatTime(timestamp)}</td>
                        <td><strong>${trade.symbol}</strong></td>
                        <td>${trade.signal} (OPEN)</td>
                        <td>$${parseFloat(trade.entry).toFixed(2)}</td>
                        <td class="text-warning">-</td>
                        <td class="text-warning">open</td>
                    </tr>
                `;
            });
        }

        if (activityHtml === '') {
            activityHtml = `
                <tr>
                    <td colspan="6" class="text-center text-muted">
                        No recent activity. Start trading to see activity here.
                    </td>
                </tr>
            `;
        }

        activityBody.innerHTML = activityHtml;
    }

    updateLiquidityInsights(tjrData) {
        const selector = document.getElementById('tjrAssetSelector');
        this.tjrSnapshots = tjrData || {};

        if (!selector) {
            return;
        }

        const keys = Object.keys(this.tjrSnapshots);
        if (!keys.length) {
            this.populateTjrCard(null);
            this.renderSessionPanel([]);
            return;
        }

        if (!this.tjrSnapshots[selector.value]) {
            selector.value = keys[0];
        }

        this.renderTjrContext(selector.value);
        this.renderSessionPanel(keys.map((key) => this.tjrSnapshots[key]));
    }

    renderTjrContext(assetType) {
        const keys = Object.keys(this.tjrSnapshots || {});
        if (!keys.length) {
            this.populateTjrCard(null);
            return;
        }
        const context = this.tjrSnapshots[assetType] || this.tjrSnapshots[keys[0]];
        this.populateTjrCard(context);
    }

    populateTjrCard(context) {
        const biasEl = document.getElementById('tjrBias');
        if (!biasEl) return;

        if (!context) {
            biasEl.textContent = 'Neutral';
            document.getElementById('tjrPressure').textContent = 'Pressure: -';
            document.getElementById('tjrConfidence').textContent = '0%';
            document.getElementById('tjrSession').textContent = 'Session: -';
            document.getElementById('tjrAction').textContent = 'No trade';
            document.getElementById('tjrSymbol').textContent = '-';
            document.getElementById('tjrNarrative').textContent = 'Liquidity engine waiting for fresh data.';
            document.getElementById('tjrLevels').innerHTML = '<li class="text-muted">No structure data</li>';
            document.getElementById('tjrOrderBlocks').innerHTML = '<small class="text-muted">No blocks detected</small>';
            document.getElementById('tjrPools').innerHTML = '<span class="badge bg-secondary-subtle text-secondary">No pools</span>';
            return;
        }

        biasEl.textContent = (context.bias || 'neutral').toUpperCase();
        document.getElementById('tjrPressure').textContent = `Pressure: ${context.liquidity_pressure || '-'}`;
        document.getElementById('tjrConfidence').textContent = `${Math.round((context.confidence || 0) * 100)}%`;
        document.getElementById('tjrSession').textContent = `Session: ${context.session || '-'}`;
        document.getElementById('tjrAction').textContent = context.recommended_action ? context.recommended_action.toUpperCase() : 'No trade';
        document.getElementById('tjrSymbol').textContent = context.symbol || context.asset_type || '-';
        document.getElementById('tjrNarrative').textContent = context.narrative || 'Monitoring liquidity...';

        document.getElementById('tjrLevels').innerHTML = this.renderStructureLevels(context.structure);
        document.getElementById('tjrOrderBlocks').innerHTML = this.renderOrderBlocks(context.order_blocks);
        document.getElementById('tjrPools').innerHTML = this.renderLiquidityPools(context.liquidity_pools);
    }

    renderStructureLevels(structure) {
        if (!structure || !structure.range_high) {
            return '<li class="text-muted">No structure data</li>';
        }

        return `
            <li>Range High: <strong>${this.formatPrice(structure.range_high)}</strong></li>
            <li>Range Low: <strong>${this.formatPrice(structure.range_low)}</strong></li>
            <li>Midpoint: <strong>${this.formatPrice(structure.mid)}</strong></li>
            <li>Discount Zone: <strong>${this.formatPrice(structure.discount)}</strong></li>
            <li>Premium Zone: <strong>${this.formatPrice(structure.premium)}</strong></li>
        `;
    }

    renderOrderBlocks(blocks) {
        if (!Array.isArray(blocks) || !blocks.length) {
            return '<small class="text-muted">No order blocks nearby.</small>';
        }

        return blocks.map((block) => {
            const biasClass = block.block_type === 'bullish' ? 'order-block-pill bull' : 'order-block-pill bear';
            return `
                <div class="${biasClass}">
                    <div class="small text-uppercase">${block.block_type} block</div>
                    <div>${this.formatPrice(block.lower)} → ${this.formatPrice(block.upper)}</div>
                </div>
            `;
        }).join('');
    }

    renderLiquidityPools(pools) {
        if (!Array.isArray(pools) || !pools.length) {
            return '<span class="badge bg-secondary-subtle text-secondary">No pools</span>';
        }

        return pools.map((pool) => {
            const tone = pool.pool_type === 'sell-side' ? 'badge bg-danger-subtle text-danger-emphasis' : 'badge bg-success-subtle text-success-emphasis';
            return `<span class="${tone}">${pool.pool_type} @ ${this.formatPrice(pool.level)} (${pool.touches} taps)</span>`;
        }).join(' ');
    }

    renderSessionPanel(entries) {
        const container = document.getElementById('tjrSessions');
        if (!container) return;

        if (!Array.isArray(entries) || !entries.length) {
            container.innerHTML = `
                <div class="text-muted text-center">
                    <small>No session context yet</small>
                </div>
            `;
            return;
        }

        container.innerHTML = entries.map((ctx) => {
            const badgeClass = this.biasBadgeClass(ctx.bias);
            return `
                <div class="session-row">
                    <div class="d-flex justify-content-between align-items-center">
                        <strong>${(ctx.symbol || ctx.asset_type || '').toUpperCase()}</strong>
                        <span class="badge ${badgeClass}">${ctx.bias || 'neutral'}</span>
                    </div>
                    <small class="text-muted d-block">${ctx.session || 'Session'} · ${ctx.liquidity_pressure || 'balanced'} flow</small>
                </div>
            `;
        }).join('');
    }

    updateCommandCenter(data) {
        const badge = document.getElementById('globalStatusBadge');
        const pulse = document.getElementById('systemPulse');
        const circuit = data.circuit_status || {};
        const streams = data.stream_status || {};
        if (badge) {
            let label = 'PAUSE';
            let badgeClass = 'text-warning';
            if (circuit.emergency_stop) {
                label = 'HALT';
                badgeClass = 'text-danger';
            } else if (circuit.trading_enabled) {
                label = 'LIVE';
                badgeClass = 'text-success';
            }
            badge.textContent = label;
            badge.className = `text-uppercase fw-bold ${badgeClass}`;
        }

        if (pulse) {
            const active = Object.values(streams).filter((s) => s.running).length;
            const total = Object.keys(streams).length;
            pulse.textContent = `${active}/${total || 0} data feeds online`;
        }

        const grid = document.getElementById('streamStatusGrid');
        if (!grid) return;

        const cards = Object.entries(streams).map(([key, status]) => this.renderStreamCard(key, status));
        grid.innerHTML = cards.length ? cards.join('') : `
            <div class="text-muted text-center py-3">
                <small>No stream telemetry yet.</small>
            </div>
        `;
    }

    renderStreamCard(key, status) {
        const healthy = status.running;
        const pillClass = healthy ? 'stream-pill live' : 'stream-pill standby';
        const stateLabel = healthy ? 'Online' : 'Standby';
        return `
            <div class="stream-card">
                <div class="stream-header">
                    <div>
                        <strong>${status.name || key}</strong>
                        <div class="small text-muted text-uppercase">Stream</div>
                    </div>
                    <span class="${pillClass}">${stateLabel}</span>
                </div>
                <div class="d-flex gap-2 flex-wrap">
                    <button class="btn btn-sm btn-outline-success stream-action" data-stream="${key}" data-action="start">
                        <i class="bi bi-play-fill"></i> Start
                    </button>
                    <button class="btn btn-sm btn-outline-secondary stream-action" data-stream="${key}" data-action="stop">
                        <i class="bi bi-stop-fill"></i> Stop
                    </button>
                </div>
            </div>
        `;
    }

    async controlStream(stream, action) {
        try {
            const targets = stream === 'all' ? this.availableStreams : [stream];
            const endpoint = action === 'start' ? 'start' : 'stop';
            for (const name of targets) {
                await fetch(`/api/${endpoint}-stream/${name}`, { method: 'POST' });
            }
            const message = stream === 'all'
                ? `Requested ${action} for all streams.`
                : `Requested ${action} for ${stream} stream.`;
            this.showToast(message, action === 'start' ? 'success' : 'warning');
            this.refreshData();
        } catch (error) {
            console.error('Stream control error', error);
            this.showToast('Stream control failed', 'danger');
        }
    }

    updateRiskMatrix(metrics) {
        const container = document.getElementById('riskMatrix');
        if (!container) return;

        if (!metrics || Object.keys(metrics).length === 0) {
            container.innerHTML = '<p class="text-muted small mb-0">Risk telemetry offline.</p>';
            return;
        }

        const cards = [
            {
                label: 'Daily P&L',
                value: `$${Number(metrics.daily_pnl || 0).toFixed(2)}`,
                tone: metrics.daily_pnl >= 0 ? 'text-success' : 'text-danger'
            },
            {
                label: 'Trades Today',
                value: `${metrics.daily_trade_count || 0}/${metrics.max_daily_trades || 0}`,
                tone: 'text-info'
            },
            {
                label: 'Consecutive Losses',
                value: `${metrics.consecutive_losses || 0}/${metrics.max_consecutive_losses || 0}`,
                tone: (metrics.consecutive_losses || 0) > 0 ? 'text-warning' : 'text-success'
            },
            {
                label: 'Max Daily Loss',
                value: `$${Number(metrics.max_daily_loss || 0).toFixed(2)}`,
                tone: 'text-muted'
            }
        ];

        container.innerHTML = cards.map(card => `
            <div class="risk-cell">
                <div class="label">${card.label}</div>
                <div class="value ${card.tone}">${card.value}</div>
            </div>
        `).join('');
    }

    updateAlphaFeed(tjrData) {
        const container = document.getElementById('alphaFeedList');
        if (!container) return;

        const entries = Object.values(tjrData || {});
        if (!entries.length) {
            container.innerHTML = '<li class="text-muted text-center"><small>No narratives available.</small></li>';
            return;
        }

        container.innerHTML = entries.map(ctx => `
            <li class="alpha-feed-item">
                <div class="d-flex justify-content-between align-items-center">
                    <strong>${(ctx.symbol || ctx.asset_type || '').toUpperCase()}</strong>
                    <span class="status-chip ${this.biasBadgeClass(ctx.bias)}">${ctx.bias || 'neutral'}</span>
                </div>
                <small class="text-muted">${ctx.session || 'Session'} · ${ctx.liquidity_pressure || 'balanced'} flow</small>
                <p class="mb-0 small">${ctx.narrative || 'No narrative available.'}</p>
            </li>
        `).join('');
    }

    updateTimestamp(timestamp) {
        if (!timestamp) return;
        const target = document.getElementById('updateTime');
        if (target) {
            target.textContent = this.formatTime(timestamp);
        }
    }

    calculateChange(entry) {
        if (!entry) return 0;
        if (entry.change || entry.change_pct) {
            return Number(entry.change_pct || entry.change) || 0;
        }
        const open = parseFloat(entry.open ?? entry.open_price ?? entry.price_open ?? 0);
        const close = parseFloat(entry.close ?? entry.price ?? entry.rate ?? 0);
        if (!open || !close) return 0;
        return ((close - open) / open) * 100;
    }

    biasBadgeClass(bias) {
        switch ((bias || '').toLowerCase()) {
            case 'bullish':
                return 'bg-success';
            case 'bearish':
                return 'bg-danger';
            default:
                return 'bg-secondary';
        }
    }

    formatPrice(value) {
        if (value === null || value === undefined || Number.isNaN(value)) {
            return '-';
        }
        const num = Number(value);
        if (Math.abs(num) >= 1000) {
            return num.toFixed(0);
        }
        if (Math.abs(num) >= 10) {
            return num.toFixed(2);
        }
        return num.toFixed(4);
    }

    formatVolume(volume) {
        if (!volume) return '-';
        if (volume >= 1000000) {
            return (volume / 1000000).toFixed(1) + 'M';
        } else if (volume >= 1000) {
            return (volume / 1000).toFixed(1) + 'K';
        }
        return volume.toString();
    }

    formatTime(timestamp) {
        if (!timestamp) return 'Just now';
        
        try {
            const date = new Date(timestamp);
            const now = new Date();
            const diffMs = now - date;
            const diffMins = Math.floor(diffMs / 60000);
            
            if (diffMins < 1) return 'Just now';
            if (diffMins < 60) return `${diffMins}m ago`;
            
            const diffHours = Math.floor(diffMins / 60);
            if (diffHours < 24) return `${diffHours}h ago`;
            
            return date.toLocaleTimeString();
        } catch (e) {
            return 'Recent';
        }
    }

    async startTrading() {
        const progressSection = document.getElementById('progressSection');
        const progressBar = document.getElementById('progressBar');
        const progressPercentage = document.getElementById('progressPercentage');
        const progressTitle = document.getElementById('progressTitle');
        
        // Show progress section
        if (progressSection) {
            progressSection.style.display = 'block';
            this.updateProgress(0, 'Initializing Trading System...');
        }

        try {
            // Stage 1: Initializing (0-25%)
            this.updateProgressStage(1);
            await this.simulateProgress(0, 25, 1000, 'Initializing Trading System...');
            
            // Send start request
            const response = await fetch('/api/start-trading', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            // Stage 2: Starting Streams (25-50%)
            this.updateProgressStage(2);
            await this.simulateProgress(25, 50, 2000, 'Starting Data Streams...');
            
            const result = await response.json();
            
            if (result.status === 'success') {
                // Stage 3: Loading Scouts (50-75%)
                this.updateProgressStage(3);
                await this.simulateProgress(50, 75, 2000, 'Loading Scout System...');
                
                this.showToast(result.message, 'success');
                
                // Start polling for scout status
                this.pollScoutStatus();
            } else {
                this.showToast('Error: ' + result.message, 'danger');
                if (progressSection) {
                    progressSection.style.display = 'none';
                }
            }
        } catch (error) {
            this.showToast('Failed to start trading', 'danger');
            console.error('Start trading error:', error);
            if (progressSection) {
                progressSection.style.display = 'none';
            }
        }
    }

    updateProgress(percentage, title) {
        const progressBar = document.getElementById('progressBar');
        const progressPercentage = document.getElementById('progressPercentage');
        const progressTitle = document.getElementById('progressTitle');
        
        if (progressBar) {
            progressBar.style.width = percentage + '%';
            progressBar.setAttribute('aria-valuenow', percentage);
        }
        
        if (progressPercentage) {
            progressPercentage.textContent = percentage + '%';
        }
        
        if (progressTitle) {
            progressTitle.textContent = title;
        }
    }

    updateProgressStage(stageNumber) {
        // Reset all stages
        for (let i = 1; i <= 4; i++) {
            const stage = document.getElementById(`stage${i}`);
            if (stage) {
                stage.className = 'text-muted';
            }
        }
        
        // Mark previous stages as completed
        for (let i = 1; i < stageNumber; i++) {
            const stage = document.getElementById(`stage${i}`);
            if (stage) {
                stage.className = 'text-success';
            }
        }
        
        // Mark current stage as active
        const currentStage = document.getElementById(`stage${stageNumber}`);
        if (currentStage) {
            currentStage.className = 'text-primary fw-bold';
        }
    }

    async simulateProgress(startProgress, endProgress, duration, title) {
        return new Promise((resolve) => {
            const steps = 20;
            const stepDuration = duration / steps;
            const progressIncrement = (endProgress - startProgress) / steps;
            let currentStep = 0;
            
            const interval = setInterval(() => {
                currentStep++;
                const currentProgress = startProgress + (progressIncrement * currentStep);
                
                this.updateProgress(
                    Math.round(currentProgress),
                    title
                );
                
                if (currentStep >= steps) {
                    clearInterval(interval);
                    resolve();
                }
            }, stepDuration);
        });
    }

    
    
    pollScoutStatus() {
        const progressSection = document.getElementById('progressSection');
        const pollInterval = setInterval(async () => {
            try {
                const response = await fetch('/api/scout-status');
                const data = await response.json();
                if (data.status === 'running') {
                    clearInterval(pollInterval);
                    
                    // Stage 4: Activating Trading (75-100%)
                    this.updateProgressStage(4);
                    await this.simulateProgress(75, 100, 1500, 'Activating Trading...');
                    
                    // Complete all stages
                    setTimeout(() => {
                        for (let i = 1; i <= 4; i++) {
                            const stage = document.getElementById(`stage${i}`);
                            if (stage) {
                                stage.className = 'text-success';
                            }
                        }
                        
                        if (progressSection) {
                            progressSection.style.display = 'none';
                        }
                        
                        this.showToast('Trading system is fully operational.', 'success');
                        this.refreshData();
                    }, 500);
                }
            } catch (error) {
                console.error('Error polling scout status:', error);
            }
        }, 2000); // Poll every 2 seconds
    }

    async stopTrading() {
        try {
            const response = await fetch('/api/stop-trading', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showToast('Trading stopped', 'warning');
                this.refreshData();
            }
        } catch (error) {
            this.showToast('Failed to stop trading', 'danger');
            console.error('Stop trading error:', error);
        }
    }

    async emergencyStop() {
        if (!confirm('Are you sure you want to emergency stop all trading?')) {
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
            
            if (result.status === 'success') {
                this.showToast('EMERGENCY STOP ACTIVATED', 'danger');
                this.refreshData();
            }
        } catch (error) {
            this.showToast('Emergency stop failed', 'danger');
            console.error('Emergency stop error:', error);
        }
    }

    showToast(message, type = 'info') {
        // Create Bootstrap toast
        let toastContainer = document.getElementById('toastContainer');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.id = 'toastContainer';
            toastContainer.className = 'toast-container position-fixed top-0 end-0 p-3';
            toastContainer.style.zIndex = '9999';
            document.body.appendChild(toastContainer);
        }
        
        const toastId = 'toast-' + Date.now();
        
        const toastHTML = `
            <div id="${toastId}" class="toast align-items-center text-bg-${type} border-0" role="alert">
                <div class="d-flex">
                    <div class="toast-body">
                        ${message}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
                </div>
            </div>
        `;
        
        toastContainer.insertAdjacentHTML('beforeend', toastHTML);
        const toastElement = document.getElementById(toastId);
        const toast = new bootstrap.Toast(toastElement);
        toast.show();
        
        // Remove toast from DOM after it hides
        toastElement.addEventListener('hidden.bs.toast', () => {
            toastElement.remove();
        });
    }

    handleError(error) {
        this.errorCount++;
        console.error(`Dashboard update error:`, error, `. Error count: ${this.errorCount}`);
        
        if (this.errorCount >= this.maxErrors) {
            this.stopAutoRefresh();
            if (this.autoRetry) {
                console.log(`Attempting to reconnect in ${this.retryDelay/1000} seconds...`);
                setTimeout(() => {
                    console.log('Attempting to reconnect...');
                    this.errorCount = 0;
                    this.startAutoRefresh();
                }, this.retryDelay);
            }
        }
    }

    startAutoRefresh() {
        this.errorCount = 0;
        // Reduced frequency from 5 seconds to 15 seconds
        this.refreshInterval = setInterval(() => {
            this.refreshData();
        }, 15000);
        
        // Also update live P&L every 5 seconds instead of 3
        this.livePnlInterval = setInterval(async () => {
            try {
                const response = await fetch('/api/live-pnl');
                const data = await response.json();
                
                if (data.success && data.total_unrealized_pnl !== undefined) {
                    // Update total unrealized P&L if element exists
                    const unrealizedPnlElement = document.getElementById('unrealizedPnl');
                    if (unrealizedPnlElement) {
                        const pnl = data.total_unrealized_pnl;
                        unrealizedPnlElement.textContent = `Unrealized P&L: ${pnl >= 0 ? '+' : ''}$${pnl.toFixed(2)}`;
                        unrealizedPnlElement.className = pnl >= 0 ? 'text-success' : 'text-danger';
                    }
                }
            } catch (error) {
                // Silently fail for live P&L updates
                console.debug('Live P&L update failed:', error);
            }
        }, 5000);
    }

    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
        if (this.livePnlInterval) {
            clearInterval(this.livePnlInterval);
            this.livePnlInterval = null;
        }
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    // Only initialize on dashboard page
    if (document.getElementById('systemStatus')) {
        window.dashboardUpdater = new DashboardUpdater();
    }
});