# FastClicker

Darmowy autoclicker dla Windows. Instalator, automatyczne (wymuszone) aktualizacje z GitHub Releases i płynna zmiana motywu.

## Pobranie instalatora
Otwórz [Najnowsze wydanie](https://github.com/rickulinio/FastClicker/releases/latest), rozwiń sekcję **Assets** i pobierz `FastClicker-Setup-...exe`.
Nie klikaj **Code → Download ZIP** ani plików **Source code** — to kod projektu, nie instalator. GitHub zawsze dodaje te archiwa źródeł automatycznie; właściwym plikiem do instalacji jest `.exe` z sekcji Assets.

## Jednorazowa konfiguracja
1. Utwórz **publiczne** repozytorium na GitHub i wgraj tu wszystkie pliki (opcjonalnie dodaj `ikona.ico`).
2. Podmień `TWOJ_LOGIN/FastClicker` w: `FastClicker.py` (`GITHUB_REPO`), `installer.iss` (`MyURL`), `LICENSE.txt`.
   *Dopóki to zostawisz, aktualizacje są wyłączone – program działa normalnie.*
3. Wpisz swoje imię/nick (`[IMIĘ…]`, `TWOJE IMIE LUB NICK`) w `LICENSE.txt`, `build.bat`, `installer.iss` oraz e-mail i datę w `LICENSE.txt` i `PRIVACY.md`.
4. Uzupełnij `THIRD_PARTY_NOTICES.txt` pełnymi tekstami licencji Pythona i Tcl/Tk.

## Wydanie nowej wersji
```
git tag v4.1.6
git push origin v4.1.6
```
GitHub Actions (`.github/workflows/release.yml`) zbuduje instalator i opublikuje go jako jedyny załącznik wydania. GitHub udostępnia jego SHA-256. Przy następnym uruchomieniu **każda starsza wersja** pokaże okno „Wymagana aktualizacja”: pobierze instalator, sprawdzi sumę kontrolną, zainstaluje po cichu i sama się uruchomi.

Instalator ma własne okno w stylu FastClicker, automatycznie sprawdza aktualizacje i pokazuje opcję odinstalowania, jeśli program jest już obecny. Obsługuje angielski, polski, francuski, hiszpański oraz rosyjski; domyślnym językiem jest angielski.
Ikona okna instalatora jest pobierana z pliku ICO w GitHub dla danej wersji; przy braku połączenia pozostaje wbudowana ikona PNG.

Lokalne budowanie wymaga Python 3.10+ i Inno Setup 6. Nuitka doinstaluje się automatycznie.
Jeśli potrzebujesz tylko zainstalować aplikację, pobierz plik `.exe` z sekcji Assets wydania — nie uruchamiaj `build.bat`.

Lokalnie: `build.bat 4.1.6` → `dist\FastClicker-Setup-4.1.6.exe`. Skrót „Odinstaluj FastClicker” jest dostępny w menu Start, a także w ustawieniach Windows w sekcji aplikacji.

## Jak to działa
- Program pyta `api.github.com/repos/<repo>/releases/latest`, porównuje numer z `APP_VERSION`.
- Instalator jest pobierany **tylko** z adresu `github.com/<repo>/releases/download/…` i musi zgadzać się z SHA-256 podanym przez GitHub dla załącznika wydania.
- Brak internetu = program działa dalej (wymuszenie działa, gdy da się sprawdzić wersję).
- Test okna aktualizacji bez publikowania: ustaw `APP_VERSION = "0.0.1"` w kopii programu i opublikuj dowolne wydanie.
- Wyłączenie sprawdzania podczas developmentu: zmienna `FASTCLICKER_NO_UPDATE=1`.

## Podpis instalatora

Ostrzeżenie „Nieznany wydawca” i SmartScreen nie zostaną usunięte samym ustawieniem Inno Setup.
Wymagany jest podpisany certyfikat Code Signing (EV wywołuje najmniejszą liczbę ostrzeżeń).

- Lokalnie ustaw zmienne `CODE_SIGN_PFX` i `CODE_SIGN_PASSWORD`, a następnie uruchom `build.bat`.
- W GitHub Actions dodaj sekrety `CODE_SIGN_PFX_BASE64` (plik PFX zakodowany Base64) i `CODE_SIGN_PASSWORD`.

## „Zakodowane”
`build.bat` kompiluje program Nuitką do natywnego kodu (`.exe` + `.dll`) – w paczce nie ma plików `.py`, a odzyskanie źródeł jest znacznie trudniejsze niż z PyInstallera. To utrudnienie, nie szyfrowanie: zdeterminowana osoba nadal może program analizować.

## Legalność – lista kontrolna
- [ ] Licencja: wpisane dane Autora (`LICENSE.txt`), pokazuje się w instalatorze.
- [ ] Polityka prywatności: `PRIVACY.md` zgodna z tym, co robi program (zmieniasz kod → zaktualizuj).
- [ ] Ikona, grafiki i nazwa: wyłącznie Twoje lub na wolnej licencji. Sprawdź, czy nazwa „FastClicker” nie jest cudzym znakiem towarowym (EUIPO, UPRP, Google).
- [ ] Licencje składników (Python, Tcl/Tk) w `THIRD_PARTY_NOTICES.txt`.
- [ ] W opisie wydania zaznacz: „Używasz na własną odpowiedzialność; wiele gier zabrania autoclickerów”.
- [ ] Podpis kodu (zalecany): bez niego SmartScreen ostrzega, a antywirusy częściej oznaczają program fałszywie. Darmowa opcja dla projektów open source: SignPath Foundation; płatna: certyfikat OV/EV. Po podpisaniu odkomentuj `SignTool` w `installer.iss`.
- [ ] Fałszywe alarmy AV: zgłoś plik jako false positive (Microsoft Defender: https://www.microsoft.com/wdsi/filesubmission).
