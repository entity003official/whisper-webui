@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

:: 获取当前脚本所在目录（不管用户把文件夹放哪都能用）
set "APP_DIR=%~dp0"
set "APP_DIR=%APP_DIR:~0,-1%"

cd /d "%APP_DIR%"

title Whisper WebUI - 正在检查环境...

echo ================================
echo  Whisper 语音转文字 - 一键启动
echo ================================
echo.

:: 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8~3.11
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: 检查并安装依赖
echo [1/3] 检查依赖包...
pip show openai-whisper >nul 2>&1
if %errorlevel% neq 0 (
    echo - 正在安装 openai-whisper...
    pip install -U openai-whisper -q
) else (
    echo - openai-whisper ✓
)

pip show flask >nul 2>&1
if %errorlevel% neq 0 (
    echo - 正在安装 flask...
    pip install flask -q
) else (
    echo - flask ✓
)

:: 检查 ffmpeg
echo.
echo [2/3] 检查 ffmpeg...
ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    echo [提示] 未检测到 ffmpeg
    echo 语音转文字需要 ffmpeg，请安装：
    echo   choco install ffmpeg
    echo   或 https://ffmpeg.org/download.html
    echo.
    pause
    exit /b 1
) else (
    echo - ffmpeg ✓
)

:: 创建 models 目录
if not exist "%APP_DIR%\models" mkdir "%APP_DIR%\models"

:: 设置模型缓存路径到本项目
set XDG_CACHE_HOME=%APP_DIR%

echo.
echo [3/3] 启动 Web UI...
echo.
echo 浏览器打开后，首次使用会自动下载模型（约 1~6GB）
echo 请耐心等待，后续使用无需再次下载。
echo.
echo 如果浏览器没有自动打开，请手动访问：
echo http://127.0.0.1:5000
echo.
start "" http://127.0.0.1:5000

python web-ui.py

pause
