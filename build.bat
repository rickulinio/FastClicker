@echo off
setlocal
rem Uzycie:  build.bat 4.1.0
rem Wymaga: Python 3.10+, Inno Setup 6 (https://jrsoftware.org/isinfo.php),
rem         pip install nuitka ordered-set zstandard   i plik ikona.ico obok skryptu.
set VER=%~1
if "%VER%"=="" set VER=4.1.0
set PUBLISHER=rickulinio

where py >nul 2>&1 && (set PY=py) || (set PY=python)

echo === [1/3] Wersja %VER% ===
%PY% stamp_version.py %VER% || goto :err

echo === [2/3] Kompilacja (Nuitka -^> natywny kod, bez .py w paczce) ===
if exist build rmdir /s /q build
%PY% -m nuitka --version >nul 2>&1
if errorlevel 1 (
  echo Brak Nuitka. Instaluje wymagane pakiety...
  %PY% -m pip install nuitka ordered-set zstandard || goto :err
)
set ICON_ARG=
if exist ikona.ico set "ICON_ARG=--windows-icon-from-ico=ikona.ico"
%PY% -m nuitka --standalone --assume-yes-for-downloads ^
  --enable-plugin=tk-inter --windows-console-mode=disable %ICON_ARG% ^
  --output-dir=build ^
  --output-filename=FastClicker.exe ^
  --company-name="%PUBLISHER%" --product-name=FastClicker ^
  --file-description="FastClicker" --copyright="(c) 2026 %PUBLISHER%" ^
  --file-version=%VER%.0 --product-version=%VER%.0 ^
  FastClicker.py || goto :err

rem Opcjonalnie podpisz aplikacje, jesli skonfigurowano certyfikat PFX.
if defined CODE_SIGN_PFX if defined CODE_SIGN_PASSWORD if exist "%CODE_SIGN_PFX%" (
  set SIGNTIME=%WINDIR%\System32\signtool.exe
  if not exist "%SIGNTIME%" set "SIGNTIME=C:\Program Files (x86)\Windows Kits\10\bin"
  for /r "%SIGNTIME%" %%I in (signtool.exe) do if exist "%%I" set "SIGNTOOL=%%I"
  if defined SIGNTOOL (
    "%SIGNTOOL%" sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
      /f "%CODE_SIGN_PFX%" /p "%CODE_SIGN_PASSWORD%" ^
      /d "FastClicker" "build\FastClicker.dist\FastClicker.exe" || goto :err
  ) else (
    echo Ostrzezenie: Windows SDK/signtool.exe nie zostal znaleziony.
  )
)

echo === [3/3] Instalator (Inno Setup) ===
set ISCC=iscc
where iscc >nul 2>&1 || set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
where iscc >nul 2>&1 || if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
"%ISCC%" /DMyAppVersion=%VER% installer.iss || goto :err

rem Podpisz tez sam instalator, jesli certyfikat jest skonfigurowany.
if defined CODE_SIGN_PFX if defined CODE_SIGN_PASSWORD if defined SIGNTOOL (
  "%SIGNTOOL%" sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
    /f "%CODE_SIGN_PFX%" /p "%CODE_SIGN_PASSWORD%" ^
    /d "FastClicker %VER% Setup" "dist\FastClicker-Setup-%VER%.exe" || goto :err
)

echo.
echo GOTOWE: dist\FastClicker-Setup-%VER%.exe
if not defined CI pause
exit /b 0
:err
echo BLAD budowania.
if not defined CI pause
exit /b 1
