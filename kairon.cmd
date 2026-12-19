@echo off
setlocal
set "PYTHONPATH=%~dp0"
"%~dp0.runtime\venv\Scripts\python.exe" -m kairon.cli %*
