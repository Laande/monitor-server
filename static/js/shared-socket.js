function connectSharedSocket(onMessage) {
    if (!window.sharedSocketClient) {
        window.sharedSocketClient = {
            listeners: new Set(),
            port: null,
            socket: null,
            worker: null,
            ready: false,
            fallback: false,
            init() {
                if (!window.SharedWorker) {
                    this.initFallback();
                    return;
                }
                try {
                    this.worker = new SharedWorker('/static/js/socket-worker.js');
                    this.port = this.worker.port;
                    this.port.onmessage = (event) => {
                        const message = event.data;
                        if (message && message.type === 'worker_error') {
                            console.warn('SharedWorker error, falling back to direct socket:', message.error);
                            this.initFallback();
                            return;
                        }
                        if (message && message.type === 'worker_ready') {
                            if (!this.fallback) this.ready = true;
                            return;
                        }
                        this.listeners.forEach((listener) => listener(message));
                    };
                    this.worker.onerror = (event) => {
                        console.warn('SharedWorker failed, falling back to direct socket:', event.message || event);
                        this.initFallback();
                    };
                    this.port.start();
                    this.port.postMessage({ type: 'init' });
                    setTimeout(() => {
                        if (!this.ready && !this.fallback) {
                            console.warn('SharedWorker did not become ready, falling back to direct socket.');
                            this.initFallback();
                        }
                    }, 2500);
                } catch (error) {
                    console.warn('SharedWorker init failed, falling back to direct socket:', error);
                    this.initFallback();
                }
            },
            initFallback() {
                if (this.fallback) return;
                this.fallback = true;
                this.ready = false;
                if (this.port) {
                    try {
                        this.port.close();
                    } catch (error) {
                        console.warn('Unable to close shared worker port:', error);
                    }
                    this.port = null;
                }
                if (typeof io === 'undefined') {
                    console.error('socket.io client is not available for fallback connection.');
                    return;
                }
                this.socket = io();
                this.socket.on('connect', () => this.broadcast({ type: 'connected' }));
                this.socket.on('disconnect', () => this.broadcast({ type: 'disconnected' }));
                this.socket.on('stats_update', (data) => this.broadcast({ type: 'stats_update', data }));
                this.socket.on('projects_update', (data) => this.broadcast({ type: 'projects_update', data }));
                this.socket.on('connect_error', (error) => this.broadcast({ type: 'error', error: error?.message || String(error) }));
            },
            broadcast(message) {
                this.listeners.forEach((listener) => listener(message));
            }
        };
        window.sharedSocketClient.init();
    }

    window.sharedSocketClient.listeners.add(onMessage);
    return () => window.sharedSocketClient.listeners.delete(onMessage);
}
