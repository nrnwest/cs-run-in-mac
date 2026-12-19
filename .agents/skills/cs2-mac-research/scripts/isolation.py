import argparse
import json
from pathlib import Path
import plistlib


def existing(value):
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("Вкажіть абсолютний шлях")
    return Path(value).resolve(strict=True)


def inside(child, root):
    return any(item.samefile(root) for item in (child, *child.parents))


def profile(data, test=False):
    paths = {k: existing(data[k]) for k in ("launcher", "prefix", "profile", "dxmt", "metal")}
    if not all(p.is_dir() for p in paths.values()):
        raise ValueError("Очікуються каталоги профілю")
    if not isinstance(data["settings"], list) or not data["settings"]:
        raise ValueError("Додайте шляхи до файлів налаштувань")
    files = [existing(path) for path in data["settings"]]
    if not all(path.is_file() for path in files):
        raise ValueError("Очікуються файли налаштувань")
    if test:
        info = (paths["launcher"] / "Contents/Info.plist").resolve(strict=True)
        if not inside(info, paths["launcher"]) or info.stat().st_nlink != 1:
            raise ValueError("Спільний Info.plist")
        with info.open("rb") as stream:
            prefix = existing(plistlib.load(stream)["SteamWinePrefix"])
        if not prefix.samefile(paths["prefix"]):
            raise ValueError("Ярлик вказує на інший prefix")
        if not inside(paths["profile"], prefix):
            raise ValueError("Профіль Steam поза тестовим prefix")
        if any(f.stat().st_nlink != 1 or not inside(f, prefix) for f in files):
            raise ValueError("Спільні або зовнішні параметри гри")
    return [*paths.values(), *files]


def check_cache(root):
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            if path.is_symlink():
                raise ValueError("Посилання в тестовому кеші")
            if path.is_dir():
                pending.append(path)
            elif not path.is_file() or path.stat().st_nlink != 1:
                raise ValueError("Спільний або нестандартний файл кешу")


def check(data):
    work = profile(data["work"])
    test = profile(data["test"], test=True)
    if not existing(data["observed_dxmt"]).samefile(data["test"]["dxmt"]):
        raise ValueError("Фактичний шлях DXMT відрізняється від тестового")
    if not existing(data["observed_metal"]).samefile(data["test"]["metal"]):
        raise ValueError("Фактичний шлях Metal відрізняється від тестового")
    if any(inside(a, b) or inside(b, a) for a in test for b in work):
        raise ValueError("Робочі та тестові шляхи перетинаються")
    for key in ("dxmt", "metal"):
        check_cache(existing(data["test"][key]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Перевірка шляхів тестової копії Steam Wine")
    parser.add_argument("manifest", type=Path)
    try:
        check(json.loads(parser.parse_args().manifest.read_text()))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, plistlib.InvalidFileException) as error:
        parser.error(str(error))
    print("Вказані шляхи розділено. Перевірте прив’язки дисків і фактичне оточення запуску.")
