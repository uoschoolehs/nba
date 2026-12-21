
@echo off
setlocal
cd /d "C:\Users\Jasper\Documents\nba" || exit /b 1

echo ======================================== >> update_log.txt
echo Starting: %date% %time% >> update_log.txt

REM Synchronize with GitHub first
git pull --rebase origin main >> update_log.txt 2>&1
if errorlevel 1 (
    echo ERROR: Git pull failed. >> update_log.txt
    exit /b 1
)

REM Generate StreamFree playlist
echo Updating StreamFree... >> update_log.txt
py -3 update_playlist.py >> update_log.txt 2>&1
if errorlevel 1 (
    echo ERROR: StreamFree updater failed. >> update_log.txt
    exit /b 1
)

REM Generate Sportsurge playlist
echo Updating Sportsurge... >> update_log.txt
py -3 sportsurge_scraper.py >> update_log.txt 2>&1
if errorlevel 1 (
    echo ERROR: Sportsurge scraper failed. >> update_log.txt
    exit /b 1
)

REM Verify both playlists exist
if not exist "streamfree.m3u" (
    echo ERROR: streamfree.m3u missing. >> update_log.txt
    exit /b 1
)

if not exist "sportsurge.m3u" (
    echo ERROR: sportsurge.m3u missing. >> update_log.txt
    exit /b 1
)

REM Record successful update time
echo Last successful update: %date% %time% > last_updated.txt

REM Stage both playlists and timestamp
git add -- streamfree.m3u sportsurge.m3u last_updated.txt
if errorlevel 1 exit /b 1

REM Commit changes
git commit -m "Update sports playlists" >> update_log.txt 2>&1
if errorlevel 1 (
    echo ERROR: Commit failed. >> update_log.txt
    exit /b 1
)

REM Push to GitHub
git push origin main >> update_log.txt 2>&1
if errorlevel 1 (
    echo ERROR: Push failed. >> update_log.txt
    exit /b 1
)

echo SUCCESS: %date% %time% >> update_log.txt
