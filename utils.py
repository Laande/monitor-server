import psutil
import time
import os
import subprocess


_net_last = {'io': None, 'time': None}

def get_cpu_temperature():
    try:
        temps = psutil.sensors_temperatures()
        if not temps:
            return None
        
        for name, entries in temps.items():
            if entries and entries[0].current:
                return round(entries[0].current, 1)
    except:
        return None


def get_network_speeds():
    global _net_last
    
    net_io = psutil.net_io_counters()
    net_time = time.time()
    
    speeds = {
        'bytes_sent': net_io.bytes_sent,
        'bytes_recv': net_io.bytes_recv,
        'bytes_sent_per_sec': 0,
        'bytes_recv_per_sec': 0,
    }
    
    if _net_last['io'] and _net_last['time']:
        delta = net_time - _net_last['time']
        if delta > 0:
            speeds['bytes_sent_per_sec'] = (net_io.bytes_sent - _net_last['io'].bytes_sent) / delta
            speeds['bytes_recv_per_sec'] = (net_io.bytes_recv - _net_last['io'].bytes_recv) / delta
    
    _net_last['io'] = net_io
    _net_last['time'] = net_time
    
    return speeds


def get_stats() -> dict:
    cpu_percent = psutil.cpu_percent(interval=1)
    cpu_count = psutil.cpu_count()
    cpu_temp = get_cpu_temperature()

    memory = psutil.virtual_memory()
    network_info = get_network_speeds()
    
    boot_time = psutil.boot_time()
    uptime_seconds = time.time() - boot_time
    disks = get_disks()
    
    stats = {
        'cpu': {
            'percent': cpu_percent,
            'count': cpu_count,
            'temperature': cpu_temp
        },
        'memory': {
            'total': memory.total,
            'used': memory.used,
            'percent': memory.percent,
            'available': memory.available
        },
        'disks': disks,
        'network': network_info,
        'system': {
            'boot_time': boot_time,
            'uptime_seconds': uptime_seconds
        }
    }

    return stats
    
    
def get_disks():
    disks = []
    partitions = psutil.disk_partitions()
    allowed_filesystems = ['ext4', 'ext3', 'ext2', 'xfs', 'btrfs', 'ntfs', 'vfat', 'fat32', 'exfat', 'zfs', 'hfs', 'hfsplus', 'ufs', 'jfs', 'reiserfs']
    
    for partition in partitions:
        mountpoint = partition.mountpoint
        fstype = partition.fstype
        
        if fstype not in allowed_filesystems:
            continue
            
        # Skip system mounts
        excluded_mounts = ['/boot', '/sys', '/proc', '/dev', '/run', '/tmp', '/var']
        if mountpoint in excluded_mounts:
            continue
            
        usage = psutil.disk_usage(mountpoint)
        disks.append({
            'mountpoint': mountpoint,
            'total': usage.total,
            'used': usage.used,
            'free': usage.free,
            'percent': usage.percent
        })
    
    return disks


def get_systemd_logs(service_name: str, lines: int = 200) -> str:
    try:
        result = subprocess.run(
            ['journalctl', '-u', service_name, '-n', str(lines), '--no-pager'],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.stdout
    except Exception as e:
        return f"Unable to fetch logs: {str(e)}"


def restart_systemd_service(service_name: str, sudo_password: str) -> dict:
    try:
        command = f'echo {sudo_password} | sudo -S systemctl restart {service_name}'
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            return {
                'success': True,
                'message': f'Service {service_name} restarted successfully'
            }
        else:
            error_msg = result.stderr.strip()
            if 'password' in error_msg.lower() or 'sorry' in error_msg.lower():
                return {
                    'success': False,
                    'message': 'Invalid sudo password'
                }
            return {
                'success': False,
                'message': f'Failed to restart service: {error_msg}'
            }
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'message': 'Restart command timed out'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'Error restarting service: {str(e)}'
        }


def get_systemd_status(service_name: str) -> dict:
    try:
        result = subprocess.run(
            ['systemctl', 'is-active', service_name],
            capture_output=True,
            text=True,
            timeout=2
        )
        is_active = result.stdout.strip() == 'active'

        result = subprocess.run(
            ['systemctl', 'show', service_name, '--no-page'],
            capture_output=True,
            text=True,
            timeout=2
        )

        details = {}
        for line in result.stdout.split('\n'):
            if '=' in line:
                key, value = line.split('=', 1)
                details[key] = value

        date = details.get('ActiveEnterTimestamp', '0')
        uptime_formatted = " ".join(date.split()[1:3])
        
        working_dir = details.get('WorkingDirectory', '')
        git_status = None
        if working_dir and working_dir != '':
            git_status = check_git_status(working_dir)

        return {
            'name': service_name,
            'active': is_active,
            'status': details.get('ActiveState', 'unknown'),
            'uptime': uptime_formatted,
            'memory': details.get('MemoryCurrent', '0'),
            'description': details.get('Description', service_name),
            'working_directory': working_dir,
            'git_status': git_status
        }
    except Exception as e:
        return {
            'name': service_name,
            'active': False,
            'status': 'error',
            'error': str(e)
        }


def get_file_info(file_config: dict, previous_modified: float = None) -> dict:
    try:
        path = file_config['path']
        expand = file_config.get('expand', True)
        
        if not os.path.exists(path):
            return {
                'name': file_config['name'],
                'path': path,
                'exists': False,
                'expand': expand,
                'error': 'File not found'
            }

        stat = os.stat(path)
        size = stat.st_size
        modified = stat.st_mtime

        if previous_modified is not None and modified == previous_modified:
            return {
                'name': file_config['name'],
                'path': path,
                'exists': True,
                'size': size,
                'modified': modified,
                'content': None,
                'expand': expand,
                'unchanged': True
            }

        content = ''
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except:
            content = 'Unable to read file content'

        return {
            'name': file_config['name'],
            'path': path,
            'exists': True,
            'size': size,
            'modified': modified,
            'content': content,
            'expand': expand,
            'unchanged': False
        }
    except Exception as e:
        return {
            'name': file_config['name'],
            'path': file_config.get('path', 'unknown'),
            'exists': False,
            'expand': file_config.get('expand', True),
            'error': str(e)
        }


_file_cache = {}
_file_content_cache = {}

def get_projects_data(systemd_services: list, monitored_files: list, force_content: bool = False) -> dict:
    global _file_cache
    
    services = [get_systemd_status(svc) for svc in systemd_services]
    files = []
    
    for file_config in monitored_files:
        path = file_config['path']
        previous_modified = None if force_content else _file_cache.get(path)
        file_info = get_file_info(file_config, previous_modified)
        
        if file_info.get('exists'):
            _file_cache[path] = file_info['modified']
            if file_info.get('content') is not None:
                _file_content_cache[path] = file_info['content']
        else:
            _file_cache.pop(path, None)
            _file_content_cache.pop(path, None)
        
        files.append(file_info)

    return {
        'services': services,
        'files': files
    }


def attach_cached_contents(projects: dict) -> dict:
    """Return projects with cached content for unchanged files."""
    files = []
    for file_info in projects.get('files', []):
        if file_info.get('exists') and file_info.get('content') is None:
            file_info = dict(file_info)
            file_info['content'] = _file_content_cache.get(file_info.get('path'))
        files.append(file_info)

    return {
        'services': projects.get('services', []),
        'files': files
    }


_git_status_cache = {}
GIT_STATUS_TTL = 60


def clear_git_status_cache():
    _git_status_cache.clear()


def check_git_status(repo_path: str) -> dict:
    global _git_status_cache

    cached = _git_status_cache.get(repo_path)
    if cached and time.monotonic() - cached['time'] < GIT_STATUS_TTL:
        return cached['result']

    checked_at = time.monotonic()
    result = _check_git_status_uncached(repo_path)
    _git_status_cache[repo_path] = {'time': checked_at, 'result': result}
    return result


def _check_git_status_uncached(repo_path: str) -> dict:
    try:
        if not os.path.exists(repo_path):
            return {
                'has_repo': False,
                'error': 'Repository path does not exist'
            }
        
        git_dir = os.path.join(repo_path, '.git')
        if not os.path.exists(git_dir):
            return {
                'has_repo': False,
                'error': 'Not a git repository'
            }
        
        fetch_result = subprocess.run(
            ['git', 'fetch'],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if fetch_result.returncode != 0:
            return {
                'has_repo': True,
                'error': f'Failed to fetch: {fetch_result.stderr}'
            }
        
        status_result = subprocess.run(
            ['git', 'status', '-uno'],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=5
        )
        
        is_up_to_date = 'Your branch is up to date' in status_result.stdout
        has_updates = 'Your branch is behind' in status_result.stdout
        
        return {
            'has_repo': True,
            'up_to_date': is_up_to_date,
            'has_updates': has_updates,
            'status': status_result.stdout
        }
    except subprocess.TimeoutExpired:
        return {
            'has_repo': True,
            'error': 'Git command timed out'
        }
    except Exception as e:
        return {
            'has_repo': True,
            'error': str(e)
        }


def git_pull_repo(repo_path: str) -> dict:
    global _git_status_cache
    try:
        if not os.path.exists(repo_path):
            return {
                'success': False,
                'message': 'Repository path does not exist'
            }
        
        result = subprocess.run(
            ['git', 'pull'],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            _git_status_cache.pop(repo_path, None)
            return {
                'success': True,
                'message': 'Git pull successful',
                'output': result.stdout
            }
        else:
            return {
                'success': False,
                'message': f'Git pull failed: {result.stderr}'
            }
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'message': 'Git pull timed out'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'Error during git pull: {str(e)}'
        }
