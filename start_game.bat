@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动 3D 陀螺对战本地资源服务 (支持 Blender GLB 精模加载)...
node serve_game.js
pause
