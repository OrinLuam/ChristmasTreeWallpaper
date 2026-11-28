@echo off
call "%~dp0Run.cmd" --preview %*
exit /b %errorlevel%
