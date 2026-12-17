"""FastClicker setup front end. The Inno Setup engine is bundled as a resource."""
import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import urllib.request
import winreg
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_NAME = "FastClicker"
SETUP_VERSION = "4.1.7"
GITHUB_REPO = "rickulinio/FastClicker"
LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{GITHUB_REPO}/releases/download/"
ICON_URL = (
    f"https://raw.githubusercontent.com/{GITHUB_REPO}/"
    f"v{SETUP_VERSION}/assets/fastclicker.ico")
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
APPDATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                           APP_NAME)
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

BG = "#0b0d13"
CARD = "#141823"
FIELD = "#1c2230"
BORDER = "#292f3e"
TEXT = "#e8eaf2"
MUTED = "#8a91a6"
ACCENT = "#7c5cff"
ACCENT_HI = "#9279ff"
RED = "#ef4444"

LANGUAGES = {
    "en": {
        "name": "English", "title": "FastClicker Setup",
        "tagline": "A lightweight clicker, ready in seconds.",
        "welcome": "Welcome to FastClicker",
        "description": "Install, update, or remove FastClicker from one place.",
        "not_installed": "FastClicker is not installed yet.",
        "installed": "Installed version: {version}",
        "update_available": "Update available: version {version}",
        "up_to_date": "You have the latest version ({version}).",
        "checking": "Checking for updates...",
        "check_ok": "Update check complete.",
        "offline": "Could not check online ({error}). The bundled installer is available.",
        "location": "Install location",
        "browse": "Browse...",
        "desktop": "Create a desktop shortcut",
        "launch": "Launch FastClicker when setup finishes",
        "license": "License agreement",
        "accept": "I accept the license agreement",
        "install": "Install FastClicker",
        "update": "Update FastClicker",
        "open": "Open FastClicker",
        "uninstall": "Uninstall",
        "close": "Close",
        "check": "Check for updates",
        "select_folder": "Choose an installation folder",
        "installing": "Installing FastClicker...",
        "downloading": "Downloading the latest installer...",
        "removing": "Removing the previous version...",
        "install_done": "FastClicker has been installed successfully.",
        "uninstall_done": "FastClicker has been removed.",
        "uninstall_confirm": "Uninstall FastClicker?",
        "delete_settings": "Also delete saved settings, profiles, and macros?",
        "accept_first": "Please accept the license agreement to install.",
        "error": "Setup error",
        "missing_engine": "The bundled installation engine could not be found.",
        "invalid_digest": "The downloaded installer failed its SHA-256 check.",
        "missing_digest": "GitHub did not provide a SHA-256 digest for this installer.",
        "missing_release": "The latest GitHub release does not contain a FastClicker installer.",
        "size_error": "The installer download is larger than expected.",
        "license_unavailable": "The license file could not be loaded.",
        "unknown_uninstaller": "The installed version's uninstaller could not be located.",
        "uninstall_error": "Could not remove FastClicker: {error}",
        "install_error": "Could not install FastClicker: {error}",
        "launch_error": "Could not start FastClicker: {error}",
        "ready": "Ready",
        "working": "Working...",
    },
    "pl": {
        "name": "Polski", "title": "Instalator FastClicker",
        "tagline": "Lekki program do klikania — gotowy w kilka sekund.",
        "welcome": "Witamy w FastClicker",
        "description": "Zainstaluj, zaktualizuj lub odinstaluj FastClicker.",
        "not_installed": "FastClicker nie jest jeszcze zainstalowany.",
        "installed": "Zainstalowana wersja: {version}",
        "update_available": "Dostępna aktualizacja: wersja {version}",
        "up_to_date": "Masz najnowszą wersję ({version}).",
        "checking": "Sprawdzanie aktualizacji...",
        "check_ok": "Sprawdzanie aktualizacji zakończone.",
        "offline": "Nie można sprawdzić aktualizacji online ({error}). Dostępny jest instalator wbudowany.",
        "location": "Miejsce instalacji",
        "browse": "Przeglądaj...",
        "desktop": "Utwórz skrót na pulpicie",
        "launch": "Uruchom FastClicker po instalacji",
        "license": "Umowa licencyjna",
        "accept": "Akceptuję warunki licencji",
        "install": "Zainstaluj FastClicker",
        "update": "Zaktualizuj FastClicker",
        "open": "Uruchom FastClicker",
        "uninstall": "Odinstaluj",
        "close": "Zamknij",
        "check": "Sprawdź aktualizacje",
        "select_folder": "Wybierz folder instalacji",
        "installing": "Instalowanie FastClicker...",
        "downloading": "Pobieranie najnowszego instalatora...",
        "removing": "Usuwanie poprzedniej wersji...",
        "install_done": "FastClicker został pomyślnie zainstalowany.",
        "uninstall_done": "FastClicker został odinstalowany.",
        "uninstall_confirm": "Odinstalować FastClicker?",
        "delete_settings": "Usunąć także zapisane ustawienia, profile i makra?",
        "accept_first": "Zaakceptuj umowę licencyjną, aby zainstalować program.",
        "error": "Błąd instalatora",
        "missing_engine": "Nie znaleziono wbudowanego silnika instalacji.",
        "invalid_digest": "Kontrola SHA-256 pobranego instalatora nie powiodła się.",
        "missing_digest": "GitHub nie udostępnił sumy SHA-256 tego instalatora.",
        "missing_release": "Najnowsze wydanie GitHub nie zawiera instalatora FastClicker.",
        "size_error": "Pobrany instalator jest większy niż oczekiwano.",
        "license_unavailable": "Nie udało się odczytać pliku licencji.",
        "unknown_uninstaller": "Nie można znaleźć deinstalatora zainstalowanej wersji.",
        "uninstall_error": "Nie udało się odinstalować FastClicker: {error}",
        "install_error": "Nie udało się zainstalować FastClicker: {error}",
        "launch_error": "Nie udało się uruchomić FastClicker: {error}",
        "ready": "Gotowy",
        "working": "Praca w toku...",
    },
    "fr": {
        "name": "Français", "title": "Installation de FastClicker",
        "tagline": "Un clicker léger, prêt en quelques secondes.",
        "welcome": "Bienvenue dans FastClicker",
        "description": "Installez, mettez à jour ou désinstallez FastClicker.",
        "not_installed": "FastClicker n'est pas encore installé.",
        "installed": "Version installée : {version}",
        "update_available": "Mise à jour disponible : version {version}",
        "up_to_date": "Vous avez la dernière version ({version}).",
        "checking": "Recherche des mises à jour...",
        "check_ok": "Recherche des mises à jour terminée.",
        "offline": "Vérification en ligne impossible ({error}). L'installateur intégré reste disponible.",
        "location": "Emplacement d'installation",
        "browse": "Parcourir...",
        "desktop": "Créer un raccourci sur le bureau",
        "launch": "Lancer FastClicker à la fin de l'installation",
        "license": "Contrat de licence",
        "accept": "J'accepte le contrat de licence",
        "install": "Installer FastClicker",
        "update": "Mettre à jour FastClicker",
        "open": "Ouvrir FastClicker",
        "uninstall": "Désinstaller",
        "close": "Fermer",
        "check": "Rechercher les mises à jour",
        "select_folder": "Choisir un dossier d'installation",
        "installing": "Installation de FastClicker...",
        "downloading": "Téléchargement du dernier installateur...",
        "removing": "Suppression de la version précédente...",
        "install_done": "FastClicker a été installé avec succès.",
        "uninstall_done": "FastClicker a été désinstallé.",
        "uninstall_confirm": "Désinstaller FastClicker ?",
        "delete_settings": "Supprimer aussi les paramètres, profils et macros enregistrés ?",
        "accept_first": "Veuillez accepter le contrat de licence pour installer.",
        "error": "Erreur d'installation",
        "missing_engine": "Le moteur d'installation intégré est introuvable.",
        "invalid_digest": "La vérification SHA-256 de l'installateur a échoué.",
        "missing_digest": "GitHub n'a pas fourni le condensat SHA-256 de cet installateur.",
        "missing_release": "La dernière version GitHub ne contient pas d'installateur FastClicker.",
        "size_error": "Le téléchargement de l'installateur est trop volumineux.",
        "license_unavailable": "Le fichier de licence n'a pas pu être chargé.",
        "unknown_uninstaller": "Le programme de désinstallation est introuvable.",
        "uninstall_error": "Impossible de désinstaller FastClicker : {error}",
        "install_error": "Impossible d'installer FastClicker : {error}",
        "launch_error": "Impossible de démarrer FastClicker : {error}",
        "ready": "Prêt",
        "working": "En cours...",
    },
    "es": {
        "name": "Español", "title": "Instalación de FastClicker",
        "tagline": "Un autoclicker ligero, listo en segundos.",
        "welcome": "Te damos la bienvenida a FastClicker",
        "description": "Instala, actualiza o desinstala FastClicker.",
        "not_installed": "FastClicker aún no está instalado.",
        "installed": "Versión instalada: {version}",
        "update_available": "Actualización disponible: versión {version}",
        "up_to_date": "Tienes la versión más reciente ({version}).",
        "checking": "Buscando actualizaciones...",
        "check_ok": "Comprobación de actualizaciones completada.",
        "offline": "No se pudo comprobar en línea ({error}). El instalador incluido está disponible.",
        "location": "Ubicación de instalación",
        "browse": "Examinar...",
        "desktop": "Crear acceso directo en el escritorio",
        "launch": "Iniciar FastClicker al terminar la instalación",
        "license": "Acuerdo de licencia",
        "accept": "Acepto el acuerdo de licencia",
        "install": "Instalar FastClicker",
        "update": "Actualizar FastClicker",
        "open": "Abrir FastClicker",
        "uninstall": "Desinstalar",
        "close": "Cerrar",
        "check": "Buscar actualizaciones",
        "select_folder": "Elige una carpeta de instalación",
        "installing": "Instalando FastClicker...",
        "downloading": "Descargando el instalador más reciente...",
        "removing": "Eliminando la versión anterior...",
        "install_done": "FastClicker se ha instalado correctamente.",
        "uninstall_done": "FastClicker se ha desinstalado.",
        "uninstall_confirm": "¿Desinstalar FastClicker?",
        "delete_settings": "¿Eliminar también los ajustes, perfiles y macros guardados?",
        "accept_first": "Acepta el acuerdo de licencia para instalar.",
        "error": "Error del instalador",
        "missing_engine": "No se encontró el motor de instalación incluido.",
        "invalid_digest": "La comprobación SHA-256 del instalador ha fallado.",
        "missing_digest": "GitHub no proporcionó el hash SHA-256 de este instalador.",
        "missing_release": "La última versión de GitHub no contiene el instalador de FastClicker.",
        "size_error": "La descarga del instalador es demasiado grande.",
        "license_unavailable": "No se pudo cargar el archivo de licencia.",
        "unknown_uninstaller": "No se encontró el desinstalador de la versión instalada.",
        "uninstall_error": "No se pudo desinstalar FastClicker: {error}",
        "install_error": "No se pudo instalar FastClicker: {error}",
        "launch_error": "No se pudo iniciar FastClicker: {error}",
        "ready": "Listo",
        "working": "Procesando...",
    },
    "ru": {
        "name": "Русский", "title": "Установка FastClicker",
        "tagline": "Лёгкий автокликер, готовый за несколько секунд.",
        "welcome": "Добро пожаловать в FastClicker",
        "description": "Установите, обновите или удалите FastClicker.",
        "not_installed": "FastClicker ещё не установлен.",
        "installed": "Установленная версия: {version}",
        "update_available": "Доступно обновление: версия {version}",
        "up_to_date": "У вас последняя версия ({version}).",
        "checking": "Проверка обновлений...",
        "check_ok": "Проверка обновлений завершена.",
        "offline": "Не удалось проверить обновления онлайн ({error}). Доступен встроенный установщик.",
        "location": "Папка установки",
        "browse": "Обзор...",
        "desktop": "Создать ярлык на рабочем столе",
        "launch": "Запустить FastClicker после установки",
        "license": "Лицензионное соглашение",
        "accept": "Я принимаю условия лицензии",
        "install": "Установить FastClicker",
        "update": "Обновить FastClicker",
        "open": "Открыть FastClicker",
        "uninstall": "Удалить",
        "close": "Закрыть",
        "check": "Проверить обновления",
        "select_folder": "Выберите папку для установки",
        "installing": "Установка FastClicker...",
        "downloading": "Загрузка последнего установщика...",
        "removing": "Удаление предыдущей версии...",
        "install_done": "FastClicker успешно установлен.",
        "uninstall_done": "FastClicker удалён.",
        "uninstall_confirm": "Удалить FastClicker?",
        "delete_settings": "Также удалить сохранённые настройки, профили и макросы?",
        "accept_first": "Для установки примите лицензионное соглашение.",
        "error": "Ошибка установки",
        "missing_engine": "Встроенный установщик не найден.",
        "invalid_digest": "Проверка SHA-256 установщика не пройдена.",
        "missing_digest": "GitHub не предоставил SHA-256 для этого установщика.",
        "missing_release": "В последнем выпуске GitHub нет установщика FastClicker.",
        "size_error": "Размер загруженного установщика превышает ожидаемый.",
        "license_unavailable": "Не удалось загрузить файл лицензии.",
        "unknown_uninstaller": "Не удалось найти программу удаления установленной версии.",
        "uninstall_error": "Не удалось удалить FastClicker: {error}",
        "install_error": "Не удалось установить FastClicker: {error}",
        "launch_error": "Не удалось запустить FastClicker: {error}",
        "ready": "Готово",
        "working": "Выполняется...",
    },
}


def version_tuple(value):
    numbers = re.findall(r"\d+", str(value).split("-")[0])[:4]
    return tuple(int(number) for number in numbers)


def resource_path(name):
    compiled = globals().get("__compiled__")
    module_dir = os.path.dirname(os.path.abspath(__file__))
    containing_dir = (getattr(compiled, "containing_dir", None)
                      if compiled is not None else None)
    directories = ([module_dir, containing_dir] if
                   getattr(compiled, "onefile", False) else
                   [containing_dir, module_dir])
    for directory in directories:
        if directory:
            path = os.path.join(directory, name)
            if os.path.isfile(path):
                return path
    return os.path.join(module_dir, name)


def download_github_icon():
    cache_dir = os.path.join(tempfile.gettempdir(), "FastClickerSetup")
    target = os.path.join(cache_dir, f"fastclicker-{SETUP_VERSION}.ico")
    if os.path.isfile(target):
        try:
            with open(target, "rb") as cached:
                header = cached.read(4)
                cached.seek(0, os.SEEK_END)
                if header == b"\x00\x00\x01\x00" and cached.tell() <= 1_000_000:
                    return target
        except OSError:
            pass

    request = urllib.request.Request(
        ICON_URL, headers={"User-Agent": f"FastClicker-Setup/{SETUP_VERSION}"})
    with urllib.request.urlopen(request, timeout=8) as response:
        data = response.read(1_000_001)
    if len(data) > 1_000_000 or not data.startswith(b"\x00\x00\x01\x00"):
        raise ValueError("GitHub returned an invalid installer icon.")

    os.makedirs(cache_dir, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix="fastclicker-", suffix=".ico", dir=cache_dir)
    try:
        with os.fdopen(descriptor, "wb") as icon_file:
            icon_file.write(data)
        os.replace(temporary, target)
    except OSError:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise
    return target


def registry_value(key, name, default=""):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return default


def find_installation():
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            root = winreg.OpenKey(hive, UNINSTALL_KEY)
        except OSError:
            continue
        with root:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                try:
                    key = winreg.OpenKey(root, subkey_name)
                except OSError:
                    continue
                with key:
                    display_name = str(registry_value(key, "DisplayName"))
                    if not display_name.lower().startswith(APP_NAME.lower()):
                        continue
                    uninstall = str(registry_value(key, "UninstallString"))
                    quiet_uninstall = str(
                        registry_value(key, "QuietUninstallString") or
                        uninstall)
                    install_location = str(registry_value(
                        key, "InstallLocation"))
                    if not install_location:
                        match = re.match(r'\s*"([^"]+)"|(\S+)', uninstall)
                        executable = ((match.group(1) or match.group(2))
                                      if match else "")
                        install_location = os.path.dirname(executable)
                    return {
                        "version": str(registry_value(
                            key, "DisplayVersion", "0")),
                        "location": install_location,
                        "uninstall": quiet_uninstall,
                    }
    return None


def close_running_app(executable):
    if os.name != "nt":
        return

    processes = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {APP_NAME}.exe",
         "/FO", "CSV", "/NH"],
        capture_output=True, check=False, encoding="mbcs", errors="replace",
        creationflags=CREATE_NO_WINDOW)
    if processes.returncode:
        raise RuntimeError(processes.stderr.strip() or
                           "Could not enumerate running processes.")

    target_path = os.path.normcase(os.path.abspath(executable))
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    from ctypes import wintypes

    kernel32.OpenProcess.argtypes = [
        wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.PostMessageW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL

    handles = {}
    for row in csv.reader(io.StringIO(processes.stdout)):
        if len(row) < 2 or row[0].casefold() != f"{APP_NAME}.exe".casefold():
            continue
        try:
            pid = int(row[1])
        except ValueError:
            continue
        handle = kernel32.OpenProcess(0x1000 | 0x00100000, False, pid)
        if not handle:
            continue
        buffer = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(
                handle, 0, buffer, ctypes.byref(length)):
            kernel32.CloseHandle(handle)
            continue
        running_path = os.path.normcase(os.path.abspath(buffer.value))
        if running_path.startswith("\\\\?\\"):
            running_path = running_path[4:]
        if target_path.startswith("\\\\?\\"):
            target_path = target_path[4:]
        if running_path == target_path:
            handles[pid] = handle
        else:
            kernel32.CloseHandle(handle)

    if not handles:
        return

    enum_windows_proc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @enum_windows_proc
    def close_windows(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in handles:
            user32.PostMessageW(hwnd, 0x0010, 0, 0)
        return True

    user32.EnumWindows.argtypes = [enum_windows_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    try:
        if not user32.EnumWindows(close_windows, 0):
            error = ctypes.get_last_error()
            raise OSError(error, ctypes.FormatError(error))
        for pid, handle in handles.items():
            wait_result = kernel32.WaitForSingleObject(handle, 5000)
            if wait_result == 0x00000102:
                terminate_handle = kernel32.OpenProcess(
                    0x0001 | 0x00100000, False, pid)
                if not terminate_handle:
                    if kernel32.WaitForSingleObject(handle, 0) == 0:
                        continue
                    error = ctypes.get_last_error()
                    raise OSError(error, ctypes.FormatError(error))
                try:
                    if not kernel32.TerminateProcess(terminate_handle, 1):
                        if kernel32.WaitForSingleObject(handle, 0) == 0:
                            continue
                        error = ctypes.get_last_error()
                        raise OSError(error, ctypes.FormatError(error))
                finally:
                    kernel32.CloseHandle(terminate_handle)
                wait_result = kernel32.WaitForSingleObject(handle, 5000)
            if wait_result != 0:
                if wait_result == 0xFFFFFFFF:
                    error = ctypes.get_last_error()
                    raise OSError(error, ctypes.FormatError(error))
                raise TimeoutError(
                    f"{APP_NAME}.exe (PID {pid}) did not exit.")
    finally:
        for handle in handles.values():
            kernel32.CloseHandle(handle)


def latest_release():
    request = urllib.request.Request(
        LATEST_API,
        headers={"User-Agent": f"FastClicker-Setup/{SETUP_VERSION}",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=12) as response:
        release = json.loads(response.read(2_000_000).decode("utf-8"))
    if not isinstance(release, dict):
        raise RuntimeError(LANGUAGES["en"]["missing_release"])
    if release.get("draft") or release.get("prerelease"):
        raise RuntimeError(LANGUAGES["en"]["missing_release"])
    release_version = str(release.get("tag_name", "")).lstrip("vV")
    if not re.fullmatch(r"\d+\.\d+\.\d+", release_version):
        raise RuntimeError(LANGUAGES["en"]["missing_release"])
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise RuntimeError(LANGUAGES["en"]["missing_release"])
    asset = next((item for item in assets
                  if isinstance(item, dict)
                  if str(item.get("name", "")).lower().startswith(
                      "fastclicker-setup-")
                  and str(item.get("name", "")).lower().endswith(".exe")), None)
    if not asset:
        raise RuntimeError(LANGUAGES["en"]["missing_release"])
    url = str(asset.get("browser_download_url", ""))
    if not url.startswith(DOWNLOAD_PREFIX):
        raise RuntimeError("The release installer URL is outside the official repository.")
    return {
        "version": release_version,
        "url": url,
        "name": os.path.basename(str(asset.get("name", ""))),
        "digest": str(asset.get("digest", "")),
        "size": int(asset.get("size") or 0),
    }


class SetupWindow:
    def __init__(self, root, options):
        self.root = root
        self.language = options.language if options.language in LANGUAGES else "en"
        self.text = LANGUAGES[self.language]
        self.installation = find_installation()
        self.latest = None
        self.checking = False
        self.check_message = self.text["checking"]
        self.busy = False
        self.license_available = True
        self.events = queue.Queue()
        self.accept_var = tk.BooleanVar(value=options.accepted_license)
        self.desktop_var = tk.BooleanVar(value=options.desktop_icon)
        self.launch_var = tk.BooleanVar(value=not options.no_launch)
        default_dir = (
            self.installation["location"] if self.installation
            else os.path.join(os.environ.get("LOCALAPPDATA",
                                              os.path.expanduser("~")),
                              "Programs", APP_NAME))
        self.directory_var = tk.StringVar(
            value=options.directory or default_dir)
        self.status_var = tk.StringVar()
        self.detail_var = tk.StringVar(value=self.text["checking"])
        self.title_labels = []
        self.body_labels = []

        self.root.title(self.text["title"])
        self.root.configure(bg=BG)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(860, max(620, screen_width - 48))
        height = min(660, max(520, screen_height - 72))
        self.root.geometry(
            f"{width}x{height}+{(screen_width - width) // 2}+"
            f"{(screen_height - height) // 2}")
        self.root.minsize(min(720, width), min(560, height))
        self.root.resizable(True, True)
        self.root.protocol("WM_DELETE_WINDOW", self._request_close)

        self._build()
        self._set_language(self.language)
        self._refresh_state()
        self.root.after(100, self._poll_events)
        self._load_github_icon()
        if options.install:
            self.check_message = self.text["installing"]
            self.detail_var.set(self.check_message)
            self.root.after_idle(self._primary_action)
        else:
            self._check_updates()

    def _build(self):
        self.header = tk.Frame(self.root, bg=BG)
        self.header.pack(fill="x", padx=26, pady=(20, 16))

        self.logo_image = tk.PhotoImage(file=resource_path("fastclicker.png"))
        self.root.iconphoto(True, self.logo_image)
        tk.Label(self.header, image=self.logo_image, bg=BG).pack(
            side="left", padx=(0, 14))

        title_box = tk.Frame(self.header, bg=BG)
        title_box.pack(side="left", fill="y", expand=True)
        self.app_title = tk.Label(title_box, text=APP_NAME, bg=BG, fg=TEXT,
                                  font=("Segoe UI", 20, "bold"))
        self.app_title.pack(anchor="w")
        self.tagline = tk.Label(title_box, bg=BG, fg=MUTED,
                                font=("Segoe UI", 9))
        self.tagline.pack(anchor="w")

        self.version_badge = tk.Label(
            self.header, text=f"v{SETUP_VERSION}", bg="#211b35",
            fg="#c8baff", padx=11, pady=6,
            font=("Segoe UI", 9, "bold"))
        self.version_badge.pack(side="right", padx=(10, 0), pady=(2, 0))

        self.language_button = tk.Menubutton(
            self.header, text="", bg=CARD, fg=TEXT, activebackground=BORDER,
            activeforeground=TEXT, relief="flat", padx=12, pady=7,
            cursor="hand2", font=("Segoe UI", 9, "bold"))
        self.language_menu = tk.Menu(
            self.language_button, tearoff=0, bg=CARD, fg=TEXT,
            activebackground=ACCENT, activeforeground="#ffffff",
            bd=0, relief="flat", font=("Segoe UI", 9))
        for code, values in LANGUAGES.items():
            self.language_menu.add_command(
                label=values["name"],
                command=lambda selected=code: self._set_language(selected))
        self.language_button.configure(menu=self.language_menu)
        self.language_button.pack(side="right", anchor="n")

        self.main = tk.Frame(self.root, bg=BG)
        self.main.pack(fill="both", expand=True, padx=26, pady=(0, 20))

        hero = tk.Frame(self.main, bg=CARD, highlightthickness=1,
                        highlightbackground=BORDER)
        hero.pack(fill="x", pady=(0, 12))
        tk.Frame(hero, bg=ACCENT, width=4).pack(side="left", fill="y")
        hero_text = tk.Frame(hero, bg=CARD)
        hero_text.pack(fill="x", padx=18, pady=15)
        self.welcome_label = tk.Label(
            hero_text, bg=CARD, fg=TEXT, font=("Segoe UI", 16, "bold"))
        self.welcome_label.pack(anchor="w")
        self.description_label = tk.Label(
            hero_text, bg=CARD, fg=MUTED, font=("Segoe UI", 9),
            wraplength=680, justify="left")
        self.description_label.pack(anchor="w", pady=(4, 0))
        status_row = tk.Frame(hero_text, bg=CARD)
        status_row.pack(fill="x", pady=(13, 0))
        status_pill = tk.Frame(status_row, bg="#211b35", padx=11, pady=7)
        status_pill.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.status_dot = tk.Label(
            status_pill, text="●", bg="#211b35", fg=ACCENT_HI,
            font=("Segoe UI", 9))
        self.status_dot.pack(side="left", padx=(0, 8))
        self.status_label = tk.Label(
            status_pill, bg="#211b35", fg="#c4b5fd",
            font=("Segoe UI", 9, "bold"), wraplength=540, justify="left",
            anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True)
        self.check_button = self._button(
            status_row, "check", self._check_updates, secondary=True)
        self.check_button.pack(side="right")

        content = tk.Frame(self.main, bg=BG)
        content.pack(fill="both", expand=True, pady=(0, 12))

        install_card = tk.Frame(content, bg=CARD, highlightthickness=1,
                                highlightbackground=BORDER)
        install_card.pack(side="left", fill="both", expand=True,
                          padx=(0, 7))
        install_content = tk.Frame(install_card, bg=CARD)
        install_content.pack(fill="both", expand=True, padx=17, pady=17)
        self.path_label = tk.Label(
            install_content, bg=CARD, fg=TEXT,
            font=("Segoe UI", 10, "bold"))
        self.path_label.pack(anchor="w", pady=(0, 9))
        path_row = tk.Frame(install_content, bg=CARD)
        path_row.pack(fill="x")
        self.path_entry = tk.Entry(
            path_row, textvariable=self.directory_var, bg=FIELD, fg=TEXT,
            insertbackground=TEXT, relief="flat", bd=0, font=("Segoe UI", 10),
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT)
        self.path_entry.pack(side="left", fill="x", expand=True, ipady=9)
        self.browse_button = self._button(
            path_row, "browse", self._browse, secondary=True)
        self.browse_button.pack(side="left", padx=(8, 0))
        tk.Frame(install_content, bg=BORDER, height=1).pack(
            fill="x", pady=(18, 16))
        self.desktop_check = self._checkbutton(
            install_content, self.desktop_var, background=CARD)
        self.desktop_check.pack(anchor="w")
        self.launch_check = self._checkbutton(
            install_content, self.launch_var, background=CARD)
        self.launch_check.pack(anchor="w", pady=(8, 0))

        license_card = tk.Frame(content, bg=CARD, highlightthickness=1,
                                highlightbackground=BORDER)
        license_card.pack(side="left", fill="both", expand=True,
                          padx=(7, 0))
        license_body = tk.Frame(license_card, bg=CARD)
        license_body.pack(fill="both", expand=True, padx=17, pady=17)
        self.license_label = tk.Label(
            license_body, bg=CARD, fg=TEXT,
            font=("Segoe UI", 10, "bold"))
        self.license_label.pack(anchor="w", pady=(0, 9))
        license_frame = tk.Frame(license_body, bg=FIELD,
                                 highlightthickness=1,
                                 highlightbackground=BORDER)
        license_frame.pack(fill="both", expand=True)
        self.license_text = tk.Text(
            license_frame, wrap="word", height=7, bg=FIELD, fg=MUTED,
            insertbackground=TEXT, relief="flat", bd=0,
            font=("Segoe UI", 9), padx=10, pady=8, state="disabled")
        scrollbar = tk.Scrollbar(license_frame, command=self.license_text.yview,
                                 relief="flat", bd=0)
        self.license_text.configure(yscrollcommand=scrollbar.set)
        self.license_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.accept_check = self._checkbutton(
            license_body, self.accept_var, self._refresh_state,
            background=CARD)
        self.accept_check.pack(anchor="w", pady=(12, 0))

        progress_row = tk.Frame(self.main, bg=BG)
        progress_row.pack(fill="x", pady=(0, 8))
        self.detail_label = tk.Label(
            progress_row, textvariable=self.detail_var, bg=BG, fg=MUTED,
            font=("Segoe UI", 9))
        self.detail_label.pack(side="left")
        self.progress_style = ttk.Style(self.root)
        self.progress_style.theme_use("clam")
        self.progress_style.configure(
            "FastClicker.Horizontal.TProgressbar",
            troughcolor=FIELD, background=ACCENT, bordercolor=FIELD,
            lightcolor=ACCENT, darkcolor=ACCENT)
        self.progress = ttk.Progressbar(
            progress_row, mode="indeterminate", length=150,
            style="FastClicker.Horizontal.TProgressbar")
        self.progress.pack_forget()

        footer = tk.Frame(self.main, bg=BG)
        footer.pack(fill="x")
        self.uninstall_button = self._button(
            footer, "uninstall", self._uninstall, danger=True)
        if self.installation:
            self.uninstall_button.pack(side="left")
        self.close_button = self._button(
            footer, "close", self._request_close, secondary=True)
        self.close_button.pack(side="right")
        self.primary_button = self._button(
            footer, "install", self._primary_action, primary=True)
        self.primary_button.pack(side="right", padx=(0, 8))

        self.accept_var.trace_add("write", lambda *_: self._refresh_state())
        self.root.bind("<Escape>", lambda _event: self._request_close())

    def _button(self, parent, key, command, primary=False, secondary=False,
                danger=False):
        bg = ACCENT if primary else FIELD
        hover = ACCENT_HI if primary else BORDER
        fg = "#ffffff" if primary or danger else TEXT
        if danger:
            bg, hover = "#3a2027", "#512b35"
        button = tk.Button(
            parent, text="", command=command, bg=bg, fg=fg,
            activebackground=hover, activeforeground=fg,
            disabledforeground=MUTED, relief="flat", bd=0,
            padx=14 if not primary else 18, pady=8,
            cursor="hand2", font=("Segoe UI", 9, "bold"))
        button._text_key = key
        return button

    def _checkbutton(self, parent, variable, command=None, background=BG):
        return tk.Checkbutton(
            parent, text="", variable=variable, command=command,
            bg=background, fg=MUTED, activebackground=background,
            activeforeground=TEXT,
            selectcolor=FIELD, relief="flat", bd=0, highlightthickness=0,
            font=("Segoe UI", 9), cursor="hand2")

    def _set_language(self, code):
        previous_language = self.language
        self.language = code
        self.text = LANGUAGES[code]
        self.root.title(self.text["title"])
        self.language_button.configure(text=self.text["name"] + "  ▾")
        self.tagline.configure(text=self.text["tagline"])
        self.welcome_label.configure(text=self.text["welcome"])
        self.description_label.configure(text=self.text["description"])
        self.path_label.configure(text=self.text["location"])
        self.browse_button.configure(text=self.text["browse"])
        self.desktop_check.configure(text=self.text["desktop"])
        self.launch_check.configure(text=self.text["launch"])
        self.license_label.configure(text=self.text["license"])
        self.accept_check.configure(text=self.text["accept"])
        self._load_license()
        if previous_language != code:
            self.accept_var.set(False)
        self.check_button.configure(text=self.text["check"])
        self.uninstall_button.configure(text=self.text["uninstall"])
        self.close_button.configure(text=self.text["close"])
        self.detail_var.set(self.check_message)
        self._refresh_state()

    def _load_license(self):
        path = resource_path(os.path.join(
            "licenses", f"LICENSE.{self.language}.txt"))
        try:
            with open(path, encoding="utf-8-sig") as license_file:
                content = license_file.read()
        except OSError as error:
            self.license_available = False
            content = self.text["license_unavailable"]
            messagebox.showerror(
                self.text["error"], str(error), parent=self.root)
        else:
            self.license_available = True
        self.license_text.configure(state="normal")
        self.license_text.delete("1.0", "end")
        self.license_text.insert("1.0", content)
        self.license_text.configure(state="disabled")

    def _refresh_state(self):
        if self.installation:
            installed_version = self.installation["version"]
            available = SETUP_VERSION
            if (self.latest and
                    version_tuple(self.latest["version"])
                    > version_tuple(available)):
                available = self.latest["version"]
            if version_tuple(available) > version_tuple(installed_version):
                self.status_var.set(
                    self.text["update_available"].format(version=available))
                action = "update"
            else:
                self.status_var.set(
                    self.text["up_to_date"].format(version=installed_version)
                    if self.latest else
                    self.text["installed"].format(version=installed_version))
                action = "open"
        else:
            self.status_var.set(self.text["not_installed"])
            action = "install"
        status_color = ("#f0bd62" if action == "update" else
                        "#72d6a0" if action == "open" and self.latest else
                        "#b5a2ff")
        self.status_dot.configure(fg=status_color)
        self.status_label.configure(text=self.status_var.get())
        self.status_label.configure(fg=status_color)
        self.primary_button.configure(text=self.text[action])
        self.primary_button._action = action
        if self.installation:
            if not self.uninstall_button.winfo_manager():
                self.uninstall_button.pack(side="left")
            self.uninstall_button.configure(
                state="disabled" if self.busy else "normal")
        else:
            self.uninstall_button.pack_forget()
        can_install = action in ("install", "update")
        enabled = (
            not self.busy
            and not (self.checking and can_install)
            and (not can_install or
                 (self.accept_var.get() and self.license_available)))
        self.primary_button.configure(
            state="normal" if enabled else "disabled")
        self.check_button.configure(state="disabled" if self.checking or self.busy
                                    else "normal")
        self.language_button.configure(
            state="disabled" if self.busy else "normal")
        self.close_button.configure(
            state="disabled" if self.busy else "normal")
        self.browse_button.configure(state="disabled" if self.busy else "normal")
        self.path_entry.configure(state="disabled" if self.busy else "normal")
        self.desktop_check.configure(state="disabled" if self.busy else "normal")
        self.launch_check.configure(state="disabled" if self.busy else "normal")
        self.accept_check.configure(
            state="disabled" if self.busy or not self.license_available
            else "normal")

    def _set_busy(self, busy):
        self.busy = busy
        if busy:
            self.progress.pack(side="right", fill="x", expand=True,
                               padx=(12, 0))
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()
        self._refresh_state()

    def _request_close(self):
        if not self.busy:
            self.root.destroy()

    def _load_github_icon(self):
        def worker():
            try:
                icon_path = download_github_icon()
            except (OSError, ValueError, RuntimeError):
                return
            self.events.put(("github_icon", icon_path))
        threading.Thread(target=worker, daemon=True).start()

    def _refresh_status_detail(self):
        self.detail_var.set(self.check_message)

    def _browse(self):
        folder = filedialog.askdirectory(
            parent=self.root, title=self.text["select_folder"],
            initialdir=self.directory_var.get() or None)
        if folder:
            self.directory_var.set(folder)

    def _check_updates(self):
        if self.checking or self.busy:
            return
        self.checking = True
        self.check_message = self.text["checking"]
        self._refresh_status_detail()
        self._refresh_state()

        def worker():
            try:
                release = latest_release()
                self.events.put(("latest", release))
            except (OSError, ValueError, RuntimeError) as error:
                self.events.put(("latest_error", str(error)))
        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "latest":
                    self.latest = value
                    self.checking = False
                    self.check_message = self.text["check_ok"]
                    self._refresh_state()
                    self._refresh_status_detail()
                elif event == "latest_error":
                    self.latest = None
                    self.checking = False
                    self.check_message = self.text["offline"].format(
                        error=value)
                    self._refresh_state()
                    self._refresh_status_detail()
                elif event == "status":
                    self.detail_var.set(value)
                elif event == "github_icon":
                    try:
                        self.root.iconbitmap(value)
                    except tk.TclError:
                        self.root.iconphoto(True, self.logo_image)
                elif event == "busy":
                    self._set_busy(value)
                elif event == "installed":
                    self._set_busy(False)
                    self.installation = find_installation()
                    self.check_message = self.text["install_done"]
                    self.detail_var.set(self.check_message)
                    self._refresh_state()
                    if self.launch_var.get() and self.installation:
                        self._launch_app()
                elif event == "uninstalled":
                    self._set_busy(False)
                    self.installation = find_installation()
                    self.check_message = self.text["uninstall_done"]
                    self.detail_var.set(self.check_message)
                    self._refresh_state()
                elif event == "relaunch":
                    self.root.destroy()
                elif event == "error":
                    self._set_busy(False)
                    self.detail_var.set(value)
                    self._refresh_state()
                    messagebox.showerror(self.text["error"], value,
                                         parent=self.root)
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self._poll_events)

    def _primary_action(self):
        if self.busy or self.checking:
            return
        action = getattr(self.primary_button, "_action", "install")
        if action == "open":
            self._launch_app()
            return
        if not self.accept_var.get():
            messagebox.showwarning(
                self.text["error"], self.text["accept_first"],
                parent=self.root)
            return
        target = os.path.expandvars(self.directory_var.get().strip())
        if not target:
            messagebox.showwarning(
                self.text["error"], self.text["select_folder"],
                parent=self.root)
            return
        target = os.path.abspath(target)
        self._set_busy(True)
        self.detail_var.set(self.text["installing"])
        threading.Thread(
            target=self._install_worker,
            args=(target, self.language, self.desktop_var.get(),
                  self.launch_var.get()),
            daemon=True).start()

    def _install_worker(self, target, language, desktop_icon, launch_after):
        try:
            if self.latest and version_tuple(self.latest["version"]) > version_tuple(SETUP_VERSION):
                self.events.put(("status", self.text["downloading"]))
                latest_path = self._download_latest(self.latest)
                args = [latest_path, "--install", "--accepted-license",
                        "--language", language, "--directory", target]
                if desktop_icon:
                    args.append("--desktop-icon")
                if not launch_after:
                    args.append("--no-launch")
                subprocess.Popen(args, creationflags=CREATE_NO_WINDOW)
                self.events.put(("relaunch", None))
                return

            engine = resource_path(f"FastClicker-Engine.exe")
            if not os.path.isfile(engine):
                raise FileNotFoundError(self.text["missing_engine"])
            args = [
                engine, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                "/CLOSEAPPLICATIONS", f"/LANG={self._inno_language(language)}",
                f"/DIR={target}",
            ]
            if desktop_icon:
                args.append("/TASKS=desktopicon")
            self.events.put(("status", self.text["installing"]))
            subprocess.run(args, check=True, creationflags=CREATE_NO_WINDOW)
            self.events.put(("installed", None))
        except (OSError, subprocess.CalledProcessError, RuntimeError,
                ValueError) as error:
            self.events.put(("error", self.text["install_error"].format(
                error=error)))

    @staticmethod
    def _inno_language(language):
        return {"en": "english", "pl": "polish", "fr": "french",
                "es": "spanish", "ru": "russian"}[language]

    def _download_latest(self, release):
        digest = release["digest"].lower()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise RuntimeError(self.text["missing_digest"])
        target = os.path.join(
            tempfile.gettempdir(),
            f"FastClicker-Setup-{release['version']}.exe")
        if os.path.isfile(target):
            with open(target, "rb") as existing:
                if hashlib.sha256(existing.read()).hexdigest() == digest[7:]:
                    return target
            os.remove(target)

        request = urllib.request.Request(
            release["url"],
            headers={"User-Agent": f"FastClicker-Setup/{SETUP_VERSION}"})
        hasher = hashlib.sha256()
        downloaded = 0
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                total = int(response.headers.get("Content-Length")
                             or release["size"] or 0)
                if total > 300_000_000:
                    raise RuntimeError(self.text["size_error"])
                with open(target, "wb") as output:
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > 300_000_000:
                            raise RuntimeError(self.text["size_error"])
                        output.write(chunk)
                        hasher.update(chunk)
        except (OSError, RuntimeError):
            if os.path.exists(target):
                os.remove(target)
            raise
        if hasher.hexdigest() != digest[7:]:
            os.remove(target)
            raise RuntimeError(self.text["invalid_digest"])
        return target

    def _uninstall(self):
        if self.busy or not self.installation:
            return
        if not messagebox.askyesno(
                self.text["uninstall"], self.text["uninstall_confirm"],
                parent=self.root):
            return
        delete_settings = messagebox.askyesno(
            self.text["uninstall"], self.text["delete_settings"],
            parent=self.root)
        self._set_busy(True)
        self.detail_var.set(self.text["removing"])
        threading.Thread(
            target=self._uninstall_worker, args=(delete_settings,),
            daemon=True).start()

    def _uninstall_worker(self, delete_settings):
        try:
            command = self.installation["uninstall"]
            match = re.match(r'\s*"([^"]+)"|(\S+)', command)
            uninstaller = (match.group(1) or match.group(2)) if match else ""
            if not uninstaller or not os.path.isfile(uninstaller):
                raise FileNotFoundError(self.text["unknown_uninstaller"])
            app_executable = os.path.join(
                self.installation["location"], "FastClicker.exe")
            close_running_app(app_executable)
            self.events.put(("status", self.text["removing"]))
            subprocess.run(
                [uninstaller, "/VERYSILENT", "/SUPPRESSMSGBOXES",
                 "/NORESTART"],
                check=True, creationflags=CREATE_NO_WINDOW)
            if delete_settings and os.path.isdir(APPDATA_DIR):
                shutil.rmtree(APPDATA_DIR)
            self.events.put(("uninstalled", None))
        except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
            self.events.put(("error", self.text["uninstall_error"].format(
                error=error)))

    def _launch_app(self):
        installation = self.installation or find_installation()
        if not installation:
            return
        executable = os.path.join(installation["location"], "FastClicker.exe")
        try:
            subprocess.Popen([executable], cwd=installation["location"],
                             creationflags=CREATE_NO_WINDOW)
        except OSError as error:
            messagebox.showerror(
                self.text["error"],
                self.text["launch_error"].format(error=error),
                parent=self.root)


def parse_args():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--accepted-license", action="store_true")
    parser.add_argument("--language", default="en")
    parser.add_argument("--directory", default="")
    parser.add_argument("--desktop-icon", action="store_true")
    parser.add_argument("--no-launch", action="store_true")
    return parser.parse_args()


def main():
    options = parse_args()
    root = tk.Tk()
    SetupWindow(root, options)
    root.mainloop()


if __name__ == "__main__":
    main()
