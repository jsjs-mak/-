@echo off
chcp 65001 >nul
title 大学招生信息系统

echo ========================================
echo   大学招生信息系统 启动中...
echo ========================================

:: 第一步：启动 Flask
echo [1/2] 启动Flask服务器...
start "FlaskServer" /MIN python -c "import os; os.environ['ADMIN_PASSWORD']='FYPfyp2005'; from app import app; from database import init_db; init_db(); app.run(host='127.0.0.1', port=5000, debug=False)"
timeout /t 3 /nobreak >nul

:: 第二步：启动 Serveo 隧道
echo [2/2] 启动公网隧道...
start "ServeoTunnel" ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=60 -R 80:localhost:5000 serveo.net

echo.
echo ========================================
echo   启动完成！
echo ========================================
echo.
echo   公网地址会显示在弹出窗口中
echo   复制那个 https://...serveousercontent.com 链接
echo   发给朋友就能访问（只读模式）
echo.
echo   你自己管理数据时在网址后面加:
echo   ?key=FYPfyp2005
echo.
echo   电脑不要关机，关闭此窗口不影响运行
echo ========================================
echo.
pause
