@echo off
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "ROOT=%%~fI"

if not exist "%ROOT%\bridge\proxy.py" (
  echo Cannot find %ROOT%\bridge\proxy.py
  exit /b 1
)
if not exist "%ROOT%\data" mkdir "%ROOT%\data"

set "OLLAMA_HOST=127.0.0.1:11434"
set "OLLAMA_KEEP_ALIVE=-1"
set "OLLAMA_NUM_PARALLEL=1"
set "OLLAMA_MAX_LOADED_MODELS=1"
if not defined TA_LOCAL_DATA set "TA_LOCAL_DATA=%ROOT%\data"
if not defined TA_LOCAL_MODEL set "TA_LOCAL_MODEL=qwen2.5:7b"
if not defined OLLAMA_EXE set "OLLAMA_EXE=ollama"
if not defined PYTHONW set "PYTHONW=pyw -3"

start "" /B "%OLLAMA_EXE%" serve >>"%TA_LOCAL_DATA%\ollama.log" 2>&1
start "" /B %PYTHONW% "%ROOT%\bridge\proxy.py"
start "" /B %PYTHONW% "%ROOT%\bridge\warmup.py"
if defined TYPEANYTHING_DIR if exist "%TYPEANYTHING_DIR%\WeaselServer.exe" start "" "%TYPEANYTHING_DIR%\WeaselServer.exe"
endlocal
