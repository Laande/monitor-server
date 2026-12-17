const DEFAULT_SETTINGS = {
    serverUrl: 'http://localhost:5500',
    intervalMinutes: 1
};
const ALARM_NAME = 'poll';
const FETCH_TIMEOUT_MS = 10000;

let polling = false;

async function getSettings() {
    const stored = await chrome.storage.local.get({
        serverUrl: DEFAULT_SETTINGS.serverUrl,
        intervalMinutes: DEFAULT_SETTINGS.intervalMinutes
    });
    const interval = Number(stored.intervalMinutes);
    return {
        serverUrl: String(stored.serverUrl || '').trim().replace(/\/+$/, ''),
        intervalMinutes: Number.isFinite(interval) && interval >= 1 ? interval : DEFAULT_SETTINGS.intervalMinutes
    };
}

async function ensureAlarm() {
    const { intervalMinutes } = await getSettings();
    const existing = await chrome.alarms.get(ALARM_NAME);
    if (existing && existing.periodInMinutes === intervalMinutes) return;
    await chrome.alarms.clear(ALARM_NAME);
    await chrome.alarms.create(ALARM_NAME, {
        delayInMinutes: intervalMinutes,
        periodInMinutes: intervalMinutes
    });
}

async function poll() {
    if (polling) return;
    polling = true;
    try {
        const { serverUrl } = await getSettings();
        if (!serverUrl) return;

        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
        let response;
        try {
            response = await fetch(`${serverUrl}/api/projects`, {
                cache: 'no-store',
                signal: controller.signal
            });
        } finally {
            clearTimeout(timeout);
        }
        if (!response.ok) return;

        const data = await response.json();
        if (!data || !Array.isArray(data.services)) return;

        const failed = data.services
            .filter((service) => service && service.name && service.status === 'failed')
            .map((service) => service.name);

        const stored = await chrome.storage.local.get({ failedServices: null });
        const previous = Array.isArray(stored.failedServices) ? stored.failedServices : null;

        if (previous === null) {
            await chrome.storage.local.set({ failedServices: failed });
            return;
        }

        const newlyFailed = failed.filter((name) => !previous.includes(name));
        await chrome.storage.local.set({ failedServices: failed });

        newlyFailed.forEach((name) => {
            chrome.notifications.create(`service-failure:${name}`, {
                type: 'basic',
                iconUrl: 'icon.png',
                title: 'Service failure',
                message: `${name} crashed or failed to start. Check its logs.`,
                priority: 2
            });
        });
    } catch (error) {
        // Server unreachable or bad response: keep the previous state.
    } finally {
        polling = false;
    }
}

chrome.runtime.onInstalled.addListener(() => {
    ensureAlarm();
    poll();
});

chrome.runtime.onStartup.addListener(() => {
    ensureAlarm();
    poll();
});

chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === ALARM_NAME) poll();
});

chrome.runtime.onMessage.addListener((message) => {
    if (message && message.type === 'settings_changed') {
        ensureAlarm().then(poll);
    }
});

chrome.notifications.onClicked.addListener(async (notificationId) => {
    if (!notificationId.startsWith('service-failure:')) return;
    chrome.notifications.clear(notificationId);
    const { serverUrl } = await getSettings();
    if (serverUrl) chrome.tabs.create({ url: `${serverUrl}/projects` });
});

chrome.action.onClicked.addListener(() => {
    chrome.runtime.openOptionsPage();
});
