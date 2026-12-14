@echo off
cd /d "%~dp0"
start "" http://127.0.0.1:4173/
"C:\Users\jooyy\AppData\Local\Programs\Python\Python312\python.exe" server.py 4173
