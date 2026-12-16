let socket = null;
let lastStats = null;
let lastProjects = null;
const clients = [];
let socketIoAvailable = true;

try {
    importScripts('/static/js/socket.io.min.js');
} catch (error) {
    socketIoAvailable = false;
    console.error('Socket worker could not load socket.io:', error);
}

function broadcast(message) {
    clients.forEach(port => {
        try {
            port.postMessage(message);
        } catch (error) {
            console.error('SocketWorker broadcast error:', error);
        }
    });
}

function createSocket() {
    if (socket || !socketIoAvailable) {
        return;
    }

    try {
        socket = io();
    } catch (error) {
        socketIoAvailable = false;
        broadcast({ type: 'worker_error', error: `Socket worker init failed: ${error.message}` });
        return;
    }

    socket.on('connect', () => {
        broadcast({ type: 'connected' });
    });

    socket.on('disconnect', () => {
        broadcast({ type: 'disconnected' });
    });

    socket.on('stats_update', (data) => {
        lastStats = data;
        broadcast({ type: 'stats_update', data });
    });

    socket.on('projects_update', (data) => {
        lastProjects = data;
        broadcast({ type: 'projects_update', data });
    });

    socket.on('connect_error', (error) => {
        broadcast({ type: 'error', error: error?.message || String(error) });
    });
}

onconnect = function(event) {
    const port = event.ports[0];
    clients.push(port);

    port.onmessage = function(messageEvent) {
        const message = messageEvent.data;
        if (message && message.type === 'init') {
            createSocket();
            if (socket && socket.connected) {
                port.postMessage({ type: 'connected' });
            }
            if (lastStats) {
                port.postMessage({ type: 'stats_update', data: lastStats });
            }
            if (lastProjects) {
                port.postMessage({ type: 'projects_update', data: lastProjects });
            }
        }
    };

    port.start();
    createSocket();
    if (socketIoAvailable && socket) {
        port.postMessage({ type: 'worker_ready' });
    } else {
        port.postMessage({ type: 'worker_error', error: 'socket.io client could not be loaded in the worker' });
    }
};
