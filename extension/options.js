const DEFAULT_SETTINGS = {
    serverUrl: 'http://localhost:5500',
    intervalMinutes: 1
};

const urlInput = document.getElementById('server-url');
const intervalInput = document.getElementById('interval');
const statusLabel = document.getElementById('status');

function showStatus(text) {
    statusLabel.textContent = text;
    setTimeout(() => {
        if (statusLabel.textContent === text) statusLabel.textContent = '';
    }, 3000);
}

async function loadSettings() {
    const stored = await chrome.storage.local.get({
        serverUrl: DEFAULT_SETTINGS.serverUrl,
        intervalMinutes: DEFAULT_SETTINGS.intervalMinutes
    });
    urlInput.value = stored.serverUrl || '';
    intervalInput.value = stored.intervalMinutes || DEFAULT_SETTINGS.intervalMinutes;
}

async function saveSettings() {
    const serverUrl = urlInput.value.trim().replace(/\/+$/, '');
    const intervalMinutes = Number(intervalInput.value);

    if (!/^https?:\/\/.+/i.test(serverUrl)) {
        showStatus('Invalid URL (must start with http:// or https://)');
        return;
    }
    if (!Number.isFinite(intervalMinutes) || intervalMinutes < 1 || intervalMinutes > 1440) {
        showStatus('Interval must be between 1 and 1440 minutes');
        return;
    }

    await chrome.storage.local.set({
        serverUrl,
        intervalMinutes: Math.round(intervalMinutes)
    });
    await chrome.runtime.sendMessage({ type: 'settings_changed' });
    showStatus('Saved');
}

document.getElementById('save').addEventListener('click', saveSettings);

chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    if (changes.serverUrl || changes.intervalMinutes) loadSettings();
});

loadSettings();
