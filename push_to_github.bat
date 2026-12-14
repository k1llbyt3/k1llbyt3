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
git commit -m "Update profile animations, typography, toolbox, and achievements"
git push origin main
echo.
echo Pushed! Open https://github.com/k1llbyt3/k1llbyt3/actions and click "Update profile" -^> "Run workflow" to pull live GitHub stats, achievements, and activity data.
pause
