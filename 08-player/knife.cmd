@echo off
setlocal
pushd "%~dp0" || exit /b 1
"..\runtime\python.exe" -I -B -X utf8 -u "%~dp0preview.py" --preview allknife
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
