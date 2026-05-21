@echo off
cd /d "%~dp0"
echo Building FLAC2MP3 portable package...
python build.py --clean
if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)
echo.
echo Done. Output:
echo   dist\FLAC2MP3\
echo   dist\FLAC2MP3-Portable-win64.zip
pause
