@echo off
setlocal
rem Uzycie:  build.bat 4.1.0
rem Wymaga: Python 3.10+, Inno Setup 6 (https://jrsoftware.org/isinfo.php),
rem         pip install nuitka ordered-set zstandard   i plik ikona.ico obok skryptu.
set VER=%~1
if "%VER%"=="" set VER=4.1.0
set PUBLISHER=TWOJE IMIE LUB NICK

where py >nul 2>&1 && (set PY=py) || (set PY=python)

echo === [1/4] Wersja %VER% ===
%PY% stamp_version.py %VER% || goto :err

echo === [2/4] Kompilacja (Nuitka -^> natywny kod, bez .py w paczce) ===
if exist build rmdir /s /q build
%PY% -m nuitka --standalone --assume-yes-for-downloads ^
  --enable-plugin=tk-inter --windows-console-mode=disable ^
  --windows-icon-from-ico=ikona.ico --output-dir=build ^
  --output-filename=FastClicker.exe ^
  --company-name="%PUBLISHER%" --product-name=FastClicker ^
  --file-description="FastClicker" --copyright="(c) 2026 %PUBLISHER%" ^
  --file-version=%VER%.0 --product-version=%VER%.0 ^
  FastClicker.py || goto :err

echo === [3/4] Instalator (Inno Setup) ===
set ISCC=iscc
where iscc >nul 2>&1 || set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
where iscc >nul 2>&1 || if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
"%ISCC%" /DMyAppVersion=%VER% installer.iss || goto :err

echo === [4/4] Suma SHA-256 ===
powershell -NoProfile -Command "$f='dist\FastClicker-Setup-%VER%.exe'; ((Get-FileHash $f -Algorithm SHA256).Hash.ToLower() + '  ' + (Split-Path $f -Leaf)) | Set-Content ($f + '.sha256') -Encoding ascii" || goto :err

echo.
echo GOTOWE: dist\FastClicker-Setup-%VER%.exe
if not defined CI pause
exit /b 0
:err
echo BLAD budowania.
if not defined CI pause
exit /b 1
