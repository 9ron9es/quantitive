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
class DataStreamManager {
    constructor() {
        this.refreshInterval = null;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.startStatusUpdates();
    }

    setupEventListeners() {
        // Bulk controls
        const startAllBtn = document.getElementById('startAllStreams');
        const stopAllBtn = document.getElementById('stopAllStreams');
        
        if (startAllBtn) {
            startAllBtn.addEventListener('click', () => {
                this.startAllStreams();
            });
        }

        if (stopAllBtn) {
            stopAllBtn.addEventListener('click', () => {
                this.stopAllStreams();
            });
        }
    }

    async startStatusUpdates() {
        // Update status every 5 seconds
        this.refreshInterval = setInterval(() => {
            this.updateStreamStatus();
            this.updateDataPreviews();
        }, 5000);

        // Initial update
        this.updateStreamStatus();
        this.updateDataPreviews();
    }

    async updateStreamStatus() {
        try {
            const response = await fetch('/api/stream-status');
            const status = await response.json();

            for (const [streamName, streamStatus] of Object.entries(status)) {
                const statusElement = document.getElementById(`${streamName}Status`);
                if (statusElement) {
                    if (streamStatus.running) {
                        statusElement.textContent = 'RUNNING';
                        statusElement.className = 'badge bg-success';
                    } else {
                        statusElement.textContent = 'STOPPED';
                        statusElement.className = 'badge bg-danger';
                    }
                }
            }
        } catch (error) {
            console.error('Error updating stream status:', error);
        }
    }

    async updateDataPreviews() {
        // Update crypto data
        try {
            const cryptoResponse = await fetch('/api/latest-data/crypto');
            const cryptoData = await cryptoResponse.json();
            this.updateCryptoPreview(cryptoData);
            this.updateElementText('binanceUpdated', `Last updated: ${new Date().toLocaleTimeString()}`);
        } catch (error) {
            console.error('Error updating crypto data:', error);
        }

        // Update forex data
        try {
            const forexResponse = await fetch('/api/latest-data/forex');
            const forexData = await forexResponse.json();
            this.updateForexPreview(forexData);
            this.updateElementText('forexUpdated', `Last updated: ${new Date().toLocaleTimeString()}`);
        } catch (error) {
            console.error('Error updating forex data:', error);
        }

        // Update stocks data
        try {
            const stocksResponse = await fetch('/api/latest-data/stocks');
            const stocksData = await stocksResponse.json();
            this.updateStocksPreview(stocksData);
            this.updateElementText('stocksUpdated', `Last updated: ${new Date().toLocaleTimeString()}`);
        } catch (error) {
            console.error('Error updating stocks data:', error);
        }

        // Update sentiment data
        try {
            const sentimentResponse = await fetch('/api/latest-data/sentiment');
            const sentimentData = await sentimentResponse.json();
            this.updateSentimentPreview(sentimentData);
            this.updateElementText('sentimentUpdated', `Last updated: ${new Date().toLocaleTimeString()}`);
        } catch (error) {
            console.error('Error updating sentiment data:', error);
        }
    }

    updateElementText(elementId, text) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = text;
        }
    }

    updateCryptoPreview(data) {
        const container = document.getElementById('binanceData');
        if (!container) return;
        
        if (!data || data.length === 0) {
            container.innerHTML = '<div class="text-muted">No data available</div>';
            return;
        }

        container.innerHTML = data.slice(0, 5).map(item => `
            <div class="mb-1">
                <strong>${item.symbol}</strong>: $${parseFloat(item.close).toFixed(2)} 
                <span class="text-success">▲</span>
            </div>
        `).join('');
    }

    updateForexPreview(data) {
        const container = document.getElementById('forexData');
        if (!container) return;
        
        if (!data || data.length === 0) {
            container.innerHTML = '<div class="text-muted">No data available</div>';
            return;
        }

        container.innerHTML = data.slice(0, 5).map(item => `
            <div class="mb-1">
                <strong>${item.pair}</strong>: ${parseFloat(item.rate).toFixed(4)}
            </div>
        `).join('');
    }

    updateStocksPreview(data) {
        const container = document.getElementById('stocksData');
        if (!container) return;
        
        if (!data || data.length === 0) {
            container.innerHTML = '<div class="text-muted">No data available</div>';
            return;
        }

        container.innerHTML = data.slice(0, 5).map(item => `
            <div class="mb-1">
                <strong>${item.ticker}</strong>: $${parseFloat(item.close).toFixed(2)} 
                <small class="text-muted">Vol: ${this.formatVolume(item.volume)}</small>
            </div>
        `).join('');
    }

    updateSentimentPreview(data) {
        const container = document.getElementById('sentimentData');
        if (!container) return;
        
        if (!data || data.length === 0) {
            container.innerHTML = '<div class="text-muted">No data available</div>';
            return;
        }

        container.innerHTML = data.slice(0, 5).map(item => {
            const sentimentClass = this.getSentimentClass(item.sentiment_score);
            return `
                <div class="mb-2 p-2 border border-secondary rounded">
                    <div><strong>${item.asset}</strong></div>
                    <div>Score: <span class="${sentimentClass}">${parseFloat(item.sentiment_score).toFixed(3)}</span></div>
                    <div class="small text-muted">${item.title?.substring(0, 50)}...</div>
                </div>
            `;
        }).join('');
    }

    formatVolume(volume) {
        if (!volume) return '0';
        if (volume >= 1000000) {
            return (volume / 1000000).toFixed(1) + 'M';
        } else if (volume >= 1000) {
            return (volume / 1000).toFixed(1) + 'K';
        }
        return volume.toString();
    }

    getSentimentClass(score) {
        if (score > 0.1) return 'text-success';
        if (score < -0.1) return 'text-danger';
        return 'text-warning';
    }

    async startStream(streamName) {
        try {
            const response = await fetch(`/api/start-stream/${streamName}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showToast(`${streamName} stream started`, 'success');
                this.updateStreamStatus();
            } else {
                this.showToast(`Error: ${result.message}`, 'danger');
            }
        } catch (error) {
            this.showToast('Failed to start stream', 'danger');
            console.error('Start stream error:', error);
        }
    }

    async stopStream(streamName) {
        try {
            const response = await fetch(`/api/stop-stream/${streamName}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showToast(`${streamName} stream stopped`, 'info');
                this.updateStreamStatus();
            } else {
                this.showToast(`Error: ${result.message}`, 'danger');
            }
        } catch (error) {
            this.showToast('Failed to stop stream', 'danger');
            console.error('Stop stream error:', error);
        }
    }

    async startAllStreams() {
        const streams = ['binance', 'forex', 'stocks', 'sentiment'];
        for (const stream of streams) {
            await this.startStream(stream);
            // Small delay between starting streams
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
        this.showToast('All streams starting...', 'success');
    }

    async stopAllStreams() {
        try {
            const response = await fetch('/api/stop-all-streams', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showToast('All streams stopped', 'info');
                this.updateStreamStatus();
            } else {
                this.showToast(`Error: ${result.message}`, 'danger');
            }
        } catch (error) {
            this.showToast('Failed to stop all streams', 'danger');
            console.error('Stop all streams error:', error);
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

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

// Global functions for button clicks
function startStream(streamName) {
    if (window.dataStreamManager) {
        window.dataStreamManager.startStream(streamName);
    }
}

function stopStream(streamName) {
    if (window.dataStreamManager) {
        window.dataStreamManager.stopStream(streamName);
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    // Only initialize on data-streams page
    if (document.getElementById('binanceData')) {
        window.dataStreamManager = new DataStreamManager();
    }
});

// Cleanup when leaving page
window.addEventListener('beforeunload', () => {
    if (window.dataStreamManager) {
        window.dataStreamManager.destroy();
    }
});