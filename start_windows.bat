@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ================================================================
echo   中美 300 种人生算法社会模拟器 - Windows 一键启动
echo ================================================================

set "SYS_PY="
where py >nul 2>nul && set "SYS_PY=py -3"
if "%SYS_PY%"=="" (
  where python >nul 2>nul && set "SYS_PY=python"
)

if "%SYS_PY%"=="" (
  echo [错误] 未检测到 Python 3。
  echo 请先前往 https://www.python.org/downloads/ 安装 Python 3.10+（安装时请勾选 Add Python to PATH）。
  pause
  exit /b 1
)

%SYS_PY% -c "import numpy, pandas, matplotlib" >nul 2>nul
if %errorlevel%==0 (
  set "PY_BIN=%SYS_PY%"
) else (
  if not exist ".venv\Scripts\python.exe" (
    echo [首次运行] 正在创建本地独立虚拟环境 (.venv)...
    %SYS_PY% -m venv .venv
  )
  set "PY_BIN=.venv\Scripts\python.exe"
  ".venv\Scripts\python.exe" -c "import numpy, pandas, matplotlib" >nul 2>nul
  if errorlevel 1 (
    echo [首次运行] 正在安装依赖库 (numpy, pandas, matplotlib)...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
  )
)

echo [启动中] 浏览器将自动打开本地模拟器界面...
%PY_BIN% app.py
if errorlevel 1 (
  echo.
  echo 程序异常退出，请查看上方报错信息。
  pause
)
endlocal
