@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller pillow
py -3 -m PyInstaller --onefile --windowed --icon st.ico --name MinilumiaClient minilumia_launcher.py
echo Xong! File nam o: dist\MinilumiaClient.exe
pause
