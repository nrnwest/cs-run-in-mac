import os
import signal
import subprocess
import sys

NAMES = {
    'wine', 'wine64', 'wine-preloader', 'wine64-preloader', 'wineserver',
    'wineserver64', 'steam.exe', 'steamwebhelper.exe', 'steamservice.exe',
    'hl.exe', 'cs2.exe', 'csmac', 'steamwine',
}


def matches(path):
    name = path.replace('\\', '/').rsplit('/', 1)[-1].lower()
    if name in NAMES:
        return True
    return path.lower() in {
        r'c:\windows\system32\explorer.exe',
        r'c:\windows\system32\winedevice.exe',
        r'c:\windows\system32\services.exe',
        r'c:\windows\system32\plugplay.exe',
        r'c:\windows\system32\svchost.exe',
        r'c:\windows\system32\rpcss.exe',
    }


def main(action):
    sig = {'status': None, 'stop': signal.SIGTERM, 'kill': signal.SIGKILL}[action]
    uid = os.getuid()
    if sig and (uid == 0 or uid != os.geteuid()):
        raise SystemExit('Запустіть команду без sudo.')
    rows = subprocess.check_output(['/bin/ps', '-axww', '-o', 'uid=,pid=,comm='], text=True, errors='replace')
    found = False
    for row in rows.splitlines():
        fields = row.split(None, 2)
        if len(fields) != 3 or fields[0] != str(uid):
            continue
        pid = int(fields[1])
        name = fields[2].replace('\\', '/').rsplit('/', 1)[-1]
        if pid <= 1 or not matches(fields[2]):
            continue
        found = True
        print(pid, name)
        if sig:
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                continue
    if not found:
        print('Активних процесів не знайдено.')


if __name__ == '__main__':
    main(sys.argv[1])
