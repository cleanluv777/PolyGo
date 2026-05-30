@echo off
setlocal
pushd "%~dp0\.."
where py >nul 2>nul && (py -3 scripts\stop.py %*) || python scripts\stop.py %*
set EXIT_CODE=%ERRORLEVEL%
popd
exit /b %EXIT_CODE%
