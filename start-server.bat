@echo off
echo ==============================
echo  Start Local Server
echo ==============================
echo.
echo Visit: http://localhost:8080
echo Press Ctrl+C to stop
echo.

python -m http.server 8080

if %errorlevel% neq 0 (
    echo Try Node.js...
    npx http-server -p 8080
)

if %errorlevel% neq 0 (
    echo Please install Python or Node.js
    pause
)
