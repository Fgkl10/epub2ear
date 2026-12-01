@echo off
rem Starts the epub2ear server and opens its page (D-064). Options are passed on, such as: start.bat --port 8001
setlocal
cd /d "%~dp0" || goto :nofolder
if not exist ".venv\Scripts\python.exe" goto :notinstalled

".venv\Scripts\python.exe" -m desktop.server --open %*
set "CODE=%ERRORLEVEL%"
if "%CODE%"=="0" exit /b 0
echo.
echo The server stopped with an error (exit code %CODE%). The reason is above.
pause
exit /b %CODE%

:notinstalled
echo epub2ear isn't installed yet. Open a terminal in this folder and run:
echo   powershell -ExecutionPolicy Bypass -File install.ps1
pause
exit /b 1

:nofolder
echo Can't open the folder of start.bat. Copy epub2ear to a local drive.
pause
exit /b 1
