@echo off
setlocal
rem Uzycie:  build.bat 4.1.0
rem Wymaga: Python 3.10+ i Inno Setup 6 (https://jrsoftware.org/isinfo.php).
rem         Nuitka instaluje sie automatycznie; ikona.ico jest opcjonalna.
set VER=%~1
if "%VER%"=="" set VER=4.1.0
set PUBLISHER=rickulinio

where py >nul 2>&1 && (set PY=py) || (set PY=python)

set ISCC=
where iscc >nul 2>&1
if not errorlevel 1 set "ISCC=iscc"
if defined ISCC goto :inno_found
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if defined ISCC goto :inno_found
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC goto :inno_found
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if defined ISCC goto :inno_found
echo.
echo BLAD: Nie znaleziono Inno Setup 6 (ISCC.exe).
echo Zainstaluj Inno Setup 6: https://jrsoftware.org/isdl.php
echo Jesli chcesz tylko zainstalowac program, pobierz gotowy plik .exe:
echo https://github.com/rickulinio/FastClicker/releases/latest
goto :err

:inno_found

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
