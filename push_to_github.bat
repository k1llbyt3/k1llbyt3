@echo off
cd /d "%~dp0"
python scripts\build_profile_animations.py
python verify_package.py
if errorlevel 1 (
    echo Verification failed.
    pause
    exit /b 1
)
git status
git add -A
git commit -m "Update profile animations, toolbox, achievements, and layout"
git push origin main
pause
