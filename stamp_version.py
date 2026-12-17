"""Wpisuje numer wydania do aplikacji i instalatora."""
import re
import sys

ver = sys.argv[1].lstrip("vV")
assert re.fullmatch(r"\d+\.\d+\.\d+", ver), "wersja musi miec postac X.Y.Z"
for path, symbol in (("FastClicker.py", "APP_VERSION"),
                     ("SetupLauncher.py", "SETUP_VERSION")):
    with open(path, encoding="utf-8", newline="") as source:
        contents = source.read()
    contents, count = re.subn(
        rf'{symbol} = "[^"]*"', f'{symbol} = "{ver}"', contents, 1)
    assert count == 1, f"nie znaleziono {symbol} w {path}"
    with open(path, "w", encoding="utf-8", newline="") as target:
        target.write(contents)
    print(symbol, "=", ver)
