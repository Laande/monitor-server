# System Monitoring Dashboard

A real-time system monitoring dashboard built with Flask and Socket.IO. Monitor CPU, RAM, disk usage, network activity, systemd services, and custom files.

## Features

- **Real-time System Metrics**: CPU, RAM, disk, and network monitoring with live updates
- **Systemd Service Monitoring**: Track status, uptime, memory usage, and logs of systemd services
- **File Monitoring**: Monitor custom files with automatic content updates when files change
- **WebSocket Updates**: Real-time data updates every 2.5 seconds
- **Caching**: Client-side caching for seamless navigation between pages

## Installation

1. Clone the repository:
```bash
git clone https://github.com/Laande/monitor-server.git
cd monitor-server
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure your services and files in `config.py`:
```python
SYSTEMD_SERVICES = [
    "your-service.service",
]

MONITORED_FILES = [
    {'name': 'Log File', 'path': '/path/to/file.log', 'expand': False},
]
```

## Configuration

### `config.py`

- **SYSTEMD_SERVICES**: List of systemd service names to monitor
- **MONITORED_FILES**: List of files to monitor with options:
  - `name`: Display name for the file
  - `path`: Absolute path to the file
  - `expand`: (optional) Set to `False` to collapse content by default

## Usage

Run the application:
```bash
python app.py
```

Access the dashboard at `http://localhost:5500`


## Browser extension (notifications)

The `extension/` folder contains a Chrome extension that shows Windows notifications when a service fails. It polls `http://<server>:5500` (default every 1 minute) and works without HTTPS and without an open dashboard tab.

1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select the `extension/` folder.
3. Click the extension icon to open the settings popup, then set the dashboard URL (for example `http://192.168.1.100:5500`) and the check interval (minimum 1 minute).

Chrome must stay open. A notification is sent once when a service enters the `failed` state. Clicking a notification opens the projects page.

## Preview

![Preview](preview.gif)