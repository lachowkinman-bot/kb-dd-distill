@echo off
setlocal
python "%~dp0kbdd.py" %*
exit /b %ERRORLEVEL%
