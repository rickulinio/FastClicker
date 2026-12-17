"""Wpisuje numer wersji do FastClicker.py:  py stamp_version.py 4.1.0"""
import re
import sys

ver = sys.argv[1].lstrip("vV")
assert re.fullmatch(r"\d+\.\d+\.\d+", ver), "wersja musi miec postac X.Y.Z"
path = "FastClicker.py"
src = open(path, encoding="utf-8", newline="").read()
src, n = re.subn(r'APP_VERSION = "[^"]*"', f'APP_VERSION = "{ver}"', src, 1)
assert n == 1, "nie znaleziono APP_VERSION"
open(path, "w", encoding="utf-8", newline="").write(src)
print("APP_VERSION =", ver)
