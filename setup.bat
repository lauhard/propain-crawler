@echo off
echo ============================================
echo  Propain Crawler - Einmaliges Setup
echo ============================================
echo.

echo [1/3] Installiere Python...
winget install Python.Python.3.13 --silent --accept-package-agreements --accept-source-agreements
echo.

echo [2/3] Installiere Playwright...
pip install playwright
echo.

echo [3/3] Installiere Chromium Browser...
playwright install chromium
echo.

echo ============================================
echo  Setup abgeschlossen!
echo  Du kannst dieses Script jetzt loeschen.
echo  Starte crawler.exe um den Crawler zu starten.
echo ============================================
echo.
pause
