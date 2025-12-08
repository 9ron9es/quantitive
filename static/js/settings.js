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
class SettingsManager {
    constructor() {
        this.init();
    }

async init() {
    await this.loadSettings();
    await this.loadCurrentBalance(); // ADD THIS LINE
    this.setupEventListeners();
    this.updateSystemInfo();
}

    setupEventListeners() {
        // Save settings
        document.getElementById('saveSettings').addEventListener('click', () => {
            this.saveSettings();
        });

        // Reset settings
        document.getElementById('resetSettings').addEventListener('click', () => {
            this.resetSettings();
        });

        // Export config
        document.getElementById('exportConfig').addEventListener('click', () => {
            this.exportConfig();
        });

        // Balance update - FIXED: Proper event listener
        this.setupBalanceUpdate();
    }

    setupBalanceUpdate() {
        const updateBalanceBtn = document.getElementById('updateBalanceBtn');
        const currentBalanceInput = document.getElementById('currentBalance');
        
        if (updateBalanceBtn) {
            // Remove any existing event listeners and add new one
            updateBalanceBtn.replaceWith(updateBalanceBtn.cloneNode(true));
            document.getElementById('updateBalanceBtn').addEventListener('click', () => {
                this.handleBalanceUpdate();
            });
        }
        
        if (currentBalanceInput) {
            // Allow Enter key to update balance
            currentBalanceInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.handleBalanceUpdate();
                }
            });
        }
    }

    handleBalanceUpdate() {
        const balanceInput = document.getElementById('currentBalance');
        if (!balanceInput) return;
        
        const newBalance = parseFloat(balanceInput.value);
        
        if (isNaN(newBalance) || newBalance < 0) {
            this.showNotification('Please enter a valid balance amount', 'danger');
            return;
        }
        
        this.updateAccountBalance(newBalance);
    }

    setupBalanceUpdate() {
        const updateBalanceBtn = document.getElementById('updateBalanceBtn');
        const currentBalanceInput = document.getElementById('currentBalance');
        
        if (updateBalanceBtn) {
            // Remove any existing event listeners and add new one
            updateBalanceBtn.replaceWith(updateBalanceBtn.cloneNode(true));
            document.getElementById('updateBalanceBtn').addEventListener('click', () => {
                this.handleBalanceUpdate();
            });
        }
        
        if (currentBalanceInput) {
            // Allow Enter key to update balance
            currentBalanceInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.handleBalanceUpdate();
                }
            });
        }
    }
    async loadCurrentBalance() {
        try {
            const response = await fetch('/api/account-balance');
            const data = await response.json();
            
            if (data.success && document.getElementById('currentBalance')) {
                document.getElementById('currentBalance').value = data.balance;
            }
        } catch (error) {
            console.error('Error loading current balance:', error);
        }
    }
    async loadSettings() {
        try {
            const response = await fetch('/api/load-settings');
            const data = await response.json();
            
            if (data.success) {
                this.populateSettingsForm(data.settings);
            } else {
                console.error('Failed to load settings:', data.error);
            }
        } catch (error) {
            console.error('Error loading settings:', error);
        }
    }

    populateSettingsForm(settings) {
        // Populate form fields
        document.getElementById('targetProfitPerTrade').value = settings.targetProfitPerTrade || 100;
        document.getElementById('dailyProfitTarget').value = settings.dailyProfitTarget || 500;
        document.getElementById('scoutSizeUsd').value = settings.scoutSizeUsd || 10;
        document.getElementById('scoutMinProfit').value = settings.scoutMinProfit || 5;
        document.getElementById('maxDailyLoss').value = settings.maxDailyLoss || 2;
        document.getElementById('maxConsecutiveLosses').value = settings.maxConsecutiveLosses || 3;
        
        // New settings
        document.getElementById('tradingMode').checked = settings.tradingMode !== false;
        document.getElementById('timeframe').value = settings.timeframe || '5m';
        document.getElementById('signalConfirmationProfit').value = settings.signalConfirmationProfit || 1;
        document.getElementById('scoutMonitoringTime').value = settings.scoutMonitoringTime || 30;
        document.getElementById('rewardRiskRatio').value = settings.rewardRiskRatio || 3.0;
        document.getElementById('atrMultiplier').value = settings.atrMultiplier || 1.5;
        document.getElementById('scoutTradeSizePercent').value = settings.scoutTradeSizePercent || 2;
        document.getElementById('scoutProfitThreshold').value = (settings.scoutProfitThreshold * 100) || 50;

        // Checkboxes
        document.getElementById('tradeCrypto').checked = settings.tradeCrypto !== false;
        document.getElementById('tradeStocks').checked = settings.tradeStocks !== false;
        document.getElementById('tradeForex').checked = settings.tradeForex !== false;
    }

    async saveSettings() {
        try {
            const settings = this.getSettingsFromForm();
            
            const response = await fetch('/api/save-settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(settings)
            });
            
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showNotification('Settings saved successfully!', 'success');
            } else {
                this.showNotification('Error saving settings: ' + result.message, 'danger');
            }
        } catch (error) {
            this.showNotification('Failed to save settings: ' + error.message, 'danger');
        }
    }

    getSettingsFromForm() {
        return {
            targetProfitPerTrade: parseInt(document.getElementById('targetProfitPerTrade').value) || 100,
            dailyProfitTarget: parseInt(document.getElementById('dailyProfitTarget').value) || 500,
            scoutSizeUsd: parseInt(document.getElementById('scoutSizeUsd').value) || 10,
            scoutMinProfit: parseInt(document.getElementById('scoutMinProfit').value) || 5,
            maxDailyLoss: parseFloat(document.getElementById('maxDailyLoss').value) || 2,
            maxConsecutiveLosses: parseInt(document.getElementById('maxConsecutiveLosses').value) || 3,
            tradingMode: document.getElementById('tradingMode').checked,
            timeframe: document.getElementById('timeframe').value,
            signalConfirmationProfit: parseFloat(document.getElementById('signalConfirmationProfit').value) || 1,
            scoutMonitoringTime: parseInt(document.getElementById('scoutMonitoringTime').value) || 30,
            rewardRiskRatio: parseFloat(document.getElementById('rewardRiskRatio').value) || 3.0,
            atrMultiplier: parseFloat(document.getElementById('atrMultiplier').value) || 1.5,
            scoutTradeSizePercent: parseFloat(document.getElementById('scoutTradeSizePercent').value) || 2,
            scoutProfitThreshold: parseFloat(document.getElementById('scoutProfitThreshold').value) / 100 || 0.5,
            tradeCrypto: document.getElementById('tradeCrypto').checked,
            tradeStocks: document.getElementById('tradeStocks').checked,
            tradeForex: document.getElementById('tradeForex').checked
        };
    }

    async updateAccountBalance(newBalance) {
        try {
            const response = await fetch('/api/update-balance', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ balance: newBalance })
            });
            
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showNotification(result.message, 'success');
                console.log('Balance updated to:', newBalance);
                
                // Force refresh dashboard data
                this.refreshDashboard();
            } else {
                this.showNotification('Error updating balance: ' + result.message, 'danger');
            }
        } catch (error) {
            this.showNotification('Failed to update balance: ' + error.message, 'danger');
        }
    }

    refreshDashboard() {
        // If we're on the dashboard page, refresh it
        if (window.tradingDashboard) {
            window.tradingDashboard.fetchDashboardData();
        }
        
        // If we're using the new dashboard updater
        if (window.dashboardUpdater) {
            window.dashboardUpdater.updateDashboard();
        }
    }

    resetSettings() {
        if (confirm('Are you sure you want to reset all settings to defaults?')) {
            // Reset form to defaults
            document.getElementById('targetProfitPerTrade').value = 100;
            document.getElementById('dailyProfitTarget').value = 500;
            document.getElementById('scoutSizeUsd').value = 10;
            document.getElementById('scoutMinProfit').value = 5;
            document.getElementById('maxDailyLoss').value = 2;
            document.getElementById('maxConsecutiveLosses').value = 3;
            document.getElementById('tradingMode').checked = true;
            document.getElementById('timeframe').value = '5m';
            document.getElementById('signalConfirmationProfit').value = 1;
            document.getElementById('scoutMonitoringTime').value = 30;
            document.getElementById('rewardRiskRatio').value = 3.0;
            document.getElementById('atrMultiplier').value = 1.5;
            document.getElementById('tradeCrypto').checked = true;
            document.getElementById('tradeStocks').checked = true;
            document.getElementById('tradeForex').checked = true;
            
            this.showNotification('Settings reset to defaults', 'info');
        }
    }

    exportConfig() {
        const settings = this.getSettingsFromForm();
        const dataStr = JSON.stringify(settings, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});
        
        const link = document.createElement('a');
        link.href = URL.createObjectURL(dataBlob);
        link.download = 'trading-config.json';
        link.click();
        
        this.showNotification('Configuration exported successfully', 'success');
    }

    updateSystemInfo() {
        document.getElementById('lastStartup').textContent = new Date().toLocaleString();
        
        // Simple uptime counter
        setInterval(() => {
            const uptimeElement = document.getElementById('systemUptime');
            if (uptimeElement) {
                const now = new Date();
                const uptime = Math.floor((now - window.startTime) / 1000);
                const hours = Math.floor(uptime / 3600);
                const minutes = Math.floor((uptime % 3600) / 60);
                const seconds = uptime % 60;
                uptimeElement.textContent = `${hours}h ${minutes}m ${seconds}s`;
            }
        }, 1000);
    }

    showNotification(message, type = 'info') {
        // Create Bootstrap toast
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-bg-${type} border-0`;
        toast.setAttribute('role', 'alert');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        const container = document.getElementById('toastContainer') || this.createToastContainer();
        container.appendChild(toast);
        
        // Initialize and show toast
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        // Remove from DOM after hide
        toast.addEventListener('hidden.bs.toast', () => {
            toast.remove();
        });
    }

    createToastContainer() {
        const container = document.createElement('div');
        container.id = 'toastContainer';
        container.className = 'toast-container position-fixed top-0 end-0 p-3';
        container.style.zIndex = '9999';
        document.body.appendChild(container);
        return container;
    }
}

// Store start time for uptime calculation
window.startTime = new Date();

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.settingsManager = new SettingsManager();
});


