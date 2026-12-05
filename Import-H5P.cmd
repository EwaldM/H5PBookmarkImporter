@echo off
setlocal
if "%~1"=="" (
    echo Drag an MP4, WebM, .bookmarks.txt or H5P file onto this launcher.
    pause
    exit /b 2
)
py -3 "%~dp0h5p_bookmark_importer.py" %*
set "result=%errorlevel%"
echo.
pause
exit /b %result%
