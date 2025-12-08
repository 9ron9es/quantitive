/**
 * Unified Signals Manager
 * Handles display and interaction with unified signal generator
 */
class UnifiedSignalsManager {
    constructor() {
        this.updateInterval = 10000; // 10 seconds
        this.isUpdating = false;
        this.init();
    }

    init() {
        this.updateUnifiedSignals();
        setInterval(() => this.updateUnifiedSignals(), this.updateInterval);
        
        // Setup event listeners
        document.addEventListener('click', (e) => {
            if (e.target.matches('.generate-signal-btn')) {
                this.handleGenerateSignal(e.target);
            }
            if (e.target.matches('.view-scores-btn')) {
                this.handleViewScores(e.target);
            }
        });
    }

    async updateUnifiedSignals() {
        if (this.isUpdating) return;
        this.isUpdating = true;

        try {
            console.log('Updating unified signals...');
            
            // Get unified signals status
            const statusResponse = await fetch('/api/unified-signals/status');
            const statusData = await statusResponse.json();
            console.log('Status response:', statusData);

            if (statusData.success && statusData.available) {
                this.updateStatusDisplay(statusData);
                
                // Get scout data (includes unified signals)
                const scoutResponse = await fetch('/api/scout-data');
                const scoutData = await scoutResponse.json();
                console.log('Scout data response:', scoutData);
                
                if (scoutData.status === 'success' || scoutData.success) {
                    this.updateScoutDisplay(scoutData);
                    this.updateConfirmedSignals(scoutData.confirmed_signals || []);
                } else {
                    console.error('Scout data API returned error:', scoutData);
                }
            } else {
                console.log('Unified signals not available:', statusData);
                this.showUnifiedSignalsUnavailable();
            }
        } catch (error) {
            console.error('Error updating unified signals:', error);
            this.showUnifiedSignalsUnavailable();
        } finally {
            this.isUpdating = false;
        }
    }

    updateStatusDisplay(statusData) {
        const statusBadge = document.getElementById('unifiedSignalsStatus');
        if (statusBadge) {
            statusBadge.className = 'badge bg-success';
            statusBadge.textContent = 'Active';
        }

        const activeScoutsEl = document.getElementById('unifiedActiveScouts');
        if (activeScoutsEl) {
            activeScoutsEl.textContent = statusData.active_scouts || 0;
        }

        const confirmedEl = document.getElementById('unifiedConfirmed');
        if (confirmedEl) {
            confirmedEl.textContent = statusData.confirmed_signals || 0;
        }
    }

    updateScoutDisplay(scoutData) {
        const container = document.getElementById('unifiedScoutsContainer');
        if (!container) return;

        const activeScouts = scoutData.active_scouts || [];
        
        if (activeScouts.length === 0) {
            container.innerHTML = `
                <div class="text-center text-muted py-4">
                    <i class="bi bi-inbox fs-1 d-block mb-2"></i>
                    <p>No active scout trades</p>
                    <small>Signals will appear here when generated</small>
                </div>
            `;
            return;
        }

        let html = '<div class="row g-3">';
        
        activeScouts.forEach(scout => {
            const signalBadge = scout.signal === 'BUY' ? 'bg-success' : 'bg-danger';
            const score = scout.combined_score || 0;
            const scoreColor = score >= 0.75 ? 'text-success' : score >= 0.65 ? 'text-warning' : 'text-muted';
            
            html += `
                <div class="col-md-6 col-lg-4">
                    <div class="card bg-dark border-warning h-100">
                        <div class="card-body">
                            <div class="d-flex justify-content-between align-items-start mb-2">
                                <div>
                                    <span class="badge ${signalBadge} me-2">${scout.signal}</span>
                                    <strong>${scout.symbol}</strong>
                                </div>
                                <span class="badge bg-warning">Scout</span>
                            </div>
                            
                            <div class="mb-2">
                                <small class="text-muted">Combined Score:</small>
                                <div class="${scoreColor} fw-bold">${(score * 100).toFixed(1)}%</div>
                            </div>
                            
                            <div class="row small text-muted mb-2">
                                <div class="col-6">Entry: ${parseFloat(scout.entry || 0).toFixed(5)}</div>
                                <div class="col-6">Size: ${scout.volume || 1}</div>
                            </div>
                            
                            <div class="row small text-muted">
                                <div class="col-6">TP: ${parseFloat(scout.tp || 0).toFixed(5)}</div>
                                <div class="col-6">SL: ${parseFloat(scout.sl || 0).toFixed(5)}</div>
                            </div>
                            
                            <div class="mt-2">
                                <button class="btn btn-sm btn-outline-info view-scores-btn w-100" 
                                        data-asset="${scout.asset_type}" 
                                        data-symbol="${scout.symbol}">
                                    <i class="bi bi-graph-up"></i> View Scores
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    }

    updateConfirmedSignals(confirmedSignals) {
        const container = document.getElementById('unifiedConfirmedContainer');
        if (!container) return;

        if (confirmedSignals.length === 0) {
            container.innerHTML = `
                <div class="text-center text-muted py-3">
                    <small>No confirmed signals yet</small>
                </div>
            `;
            return;
        }

        let html = '<div class="list-group">';
        
        confirmedSignals.forEach(signal => {
            const profitPct = (signal.profit_ratio || 0) * 100;
            const profitClass = profitPct > 0 ? 'text-success' : 'text-danger';
            const signalBadge = signal.signal === 'BUY' ? 'bg-success' : 'bg-danger';
            
            html += `
                <div class="list-group-item bg-dark border-success">
                    <div class="d-flex justify-content-between align-items-start">
                        <div>
                            <span class="badge ${signalBadge} me-2">${signal.signal}</span>
                            <strong>${signal.symbol}</strong>
                            <small class="text-muted d-block">${signal.asset_type}</small>
                        </div>
                        <div class="text-end">
                            <div class="${profitClass} fw-bold">+${profitPct.toFixed(2)}%</div>
                            <small class="text-muted">Confirmed</small>
                        </div>
                    </div>
                    <div class="mt-2 small text-muted">
                        Entry: ${parseFloat(signal.entry || 0).toFixed(5)} | 
                        TP: ${parseFloat(signal.tp || 0).toFixed(5)} | 
                        SL: ${parseFloat(signal.sl || 0).toFixed(5)}
                    </div>
                    <div class="mt-1">
                        <small class="text-muted">Ready for full trade execution</small>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    }

    async handleViewScores(button) {
        const assetType = button.dataset.asset;
        const symbol = button.dataset.symbol;

        try {
            const response = await fetch(`/api/unified-signals/component-scores/${assetType}/${symbol}`);
            const data = await response.json();

            if (data.success) {
                this.showComponentScoresModal(data, symbol);
            }
        } catch (error) {
            console.error('Error fetching component scores:', error);
            alert('Error loading component scores');
        }
    }

    showComponentScoresModal(data, symbol) {
        const scores = data.component_scores || {};
        const context = data.context || {};
        
        const modalHtml = `
            <div class="modal fade" id="componentScoresModal" tabindex="-1">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content bg-dark">
                        <div class="modal-header border-secondary">
                            <h5 class="modal-title">Component Scores - ${symbol}</h5>
                            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
                        </div>
                        <div class="modal-body">
                            <div class="mb-3">
                                <h6>Signal: <span class="badge ${data.signal === 'BUY' ? 'bg-success' : 'bg-danger'}">${data.signal || 'NONE'}</span></h6>
                                <p>Combined Score: <strong class="text-warning">${((data.combined_score || 0) * 100).toFixed(1)}%</strong></p>
                            </div>
                            
                            <div class="row g-3">
                                <div class="col-md-6">
                                    <div class="card bg-secondary">
                                        <div class="card-body">
                                            <h6 class="card-title">CRT Score</h6>
                                            <div class="progress mb-2">
                                                <div class="progress-bar" style="width: ${(scores.crt || 0) * 100}%">${((scores.crt || 0) * 100).toFixed(1)}%</div>
                                            </div>
                                            <small class="text-muted">Context, Range, Trend analysis</small>
                                        </div>
                                    </div>
                                </div>
                                
                                <div class="col-md-6">
                                    <div class="card bg-secondary">
                                        <div class="card-body">
                                            <h6 class="card-title">Liquidity Score</h6>
                                            <div class="progress mb-2">
                                                <div class="progress-bar bg-info" style="width: ${(scores.liquidity || 0) * 100}%">${((scores.liquidity || 0) * 100).toFixed(1)}%</div>
                                            </div>
                                            <small class="text-muted">Liquidity pools & bias</small>
                                        </div>
                                    </div>
                                </div>
                                
                                <div class="col-md-6">
                                    <div class="card bg-secondary">
                                        <div class="card-body">
                                            <h6 class="card-title">Order Blocks</h6>
                                            <div class="progress mb-2">
                                                <div class="progress-bar bg-warning" style="width: ${(scores.order_blocks || 0) * 100}%">${((scores.order_blocks || 0) * 100).toFixed(1)}%</div>
                                            </div>
                                            <small class="text-muted">Institutional order zones</small>
                                        </div>
                                    </div>
                                </div>
                                
                                <div class="col-md-6">
                                    <div class="card bg-secondary">
                                        <div class="card-body">
                                            <h6 class="card-title">ML Score</h6>
                                            <div class="progress mb-2">
                                                <div class="progress-bar bg-success" style="width: ${(scores.ml || 0) * 100}%">${((scores.ml || 0) * 100).toFixed(1)}%</div>
                                            </div>
                                            <small class="text-muted">Machine learning prediction</small>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            
                            ${data.is_confirmed ? '<div class="alert alert-success mt-3"><i class="bi bi-check-circle"></i> Signal Confirmed - Ready for full trade</div>' : ''}
                        </div>
                        <div class="modal-footer border-secondary">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Remove existing modal if any
        const existingModal = document.getElementById('componentScoresModal');
        if (existingModal) {
            existingModal.remove();
        }

        // Add modal to body
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        // Show modal
        const modal = new bootstrap.Modal(document.getElementById('componentScoresModal'));
        modal.show();
    }

    showUnifiedSignalsUnavailable() {
        const statusBadge = document.getElementById('unifiedSignalsStatus');
        if (statusBadge) {
            statusBadge.className = 'badge bg-secondary';
            statusBadge.textContent = 'Unavailable';
        }
    }
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        window.unifiedSignalsManager = new UnifiedSignalsManager();
    });
} else {
    window.unifiedSignalsManager = new UnifiedSignalsManager();
}

