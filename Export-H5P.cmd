@echo off
setlocal
if "%~1"=="" (
    echo Drag an H5P file onto this launcher.
    pause
    exit /b 2
)
py -3 "%~dp0h5p_bookmark_importer.py" export %*
set "result=%errorlevel%"
echo.
pause
exit /b %result%
