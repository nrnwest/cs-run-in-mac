"""Зіставити події останнього запуску CS 1.6 з журналом клієнта Steam."""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path


def entries(path):
    with path.open(encoding='utf-8', errors='replace') as source:
        for line in source:
            if not line.startswith('[') or line[20:21] != ']':
                continue
            try:
                stamp = datetime.strptime(line[1:20], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                continue
            yield stamp, line[22:].strip()


def console_events(path):
    events = []
    if not path.is_file():
        return events
    markers = [
        (r'WARNING: UDP_OpenSocket:.*bind: WSAEADDRINUSE', 'port_busy'),
        (r'Reason:\s*WSAENOTSOCK', 'invalid_socket'),
        (r'Connection accepted by ', 'accepted'),
        (r'(?:Reason:\s*)?Unable to connect to Steam\b', 'steam_unavailable'),
        (r'Connection to server timed out', 'timeout'),
        (r'Error: server failed to transmit file ', 'missing_resource'),
    ]
    with path.open(encoding='utf-8', errors='replace') as source:
        for line in source:
            if line.startswith('Server module initialized.'):
                events.clear()
            for pattern, kind in markers:
                if re.match(pattern, line, re.I):
                    events.append(kind)
                    break
    return events


def report(steam, now):
    logs = steam / 'logs'
    start = joined = pid = code = None
    console_enabled = False
    end = now
    durations = []
    for stamp, message in entries(logs / 'gameprocess_log.txt'):
        launch = re.match(r'AppID 10 adding PID (\d+) .*hl\.exe\b', message, re.I)
        if launch:
            start, pid = stamp, launch[1]
            console_enabled = '-condebug' in message.rstrip('"').split()
            joined, code, end = None, None, now
            durations.clear()
            continue
        if start is None or code is not None:
            continue
        if message.startswith('SSGL: game server initiate [10]') and joined is None:
            joined = stamp
        stop = re.match(rf'AppID 10 no longer tracking PID {pid}, exit code (-?\d+)', message)
        if stop:
            code, end = int(stop[1]), stamp
        if joined and (stop or message.startswith('SSGL: game server connection term')):
            durations.append(int((stamp - joined).total_seconds()))
            joined = None
    if start is None:
        raise ValueError('У журналі немає запуску CS 1.6')
    if joined:
        durations.append(int((now - joined).total_seconds()))
    events = []
    connection = logs / 'connection_log.txt'
    if connection.is_file():
        for stamp, message in entries(connection):
            if not start <= stamp <= end:
                continue
            for marker, label in [('AsyncDisconnect(', 'disconnect'), ('LogOff()', 'logoff'),
                                  ('ConnectionDisconnected(', 'disconnect'),
                                  ('ConnectionCompleted()', 'connect'),
                                  ('RecvMsgClientLogOnResponse() : processing complete', 'login')]:
                if marker in message:
                    events.append(f'{stamp:%H:%M:%S} {label}')
                    break
    stats_errors = []
    stats = logs / 'stats_log.txt'
    if stats.is_file():
        for stamp, message in entries(stats):
            if start <= stamp <= end and message.startswith('[AppID 10] CAPIJobRequestUserStats - received error'):
                stats_errors.append(f'{stamp:%H:%M:%S}')
    console = steam / 'steamapps/common/Half-Life/qconsole.log'
    diagnostics = []
    if console_enabled and console.is_file() and console.stat().st_mtime >= start.timestamp():
        diagnostics = console_events(console)
    return dict(console_events=diagnostics, start=start.isoformat(), connected=joined is not None, exit_code=code,
                exit_hex=None if code is None else f'0x{code & 0xffffffff:08x}',
                connection_seconds=durations, steam_events=events, stats_errors=stats_errors,
                steam_log_available=connection.is_file())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('steam', type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.steam, datetime.now()), indent=2))
