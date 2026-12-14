"""Перевірити останній запуск WebHelper без виведення даних сесії."""
import re
import sys
from pathlib import Path


def check(log):
    launch = log.rsplit('Startup - webhelper launched', 1)
    if len(launch) != 2:
        raise ValueError('Немає запису запуску WebHelper')
    main, *lines = launch[1].splitlines()
    flag = '--in-process-gpu'
    if main.split().count(flag) != 1:
        raise ValueError('Основний WebHelper не отримав рівно один --in-process-gpu')
    children = [line for line in lines if 'launching child process with:' in line]
    if not any('--type=renderer' in line for line in children):
        raise ValueError('Не знайдено процес відображення сторінки')
    if any(re.search(r'--type=gpu-process\b', line) for line in children):
        raise ValueError('WebHelper запустив окремий процес GPU')
    if not any('DesktopLoginWindow' in line and 'WasHidden 0' in line for line in lines):
        raise ValueError('Немає видимого вікна входу')


if __name__ == '__main__':
    try:
        check(Path(sys.argv[1]).read_text(errors='replace'))
    except ValueError as error:
        sys.exit(str(error))
    print('WebHelper працює без окремого процесу GPU. Перевірте зображення.')
