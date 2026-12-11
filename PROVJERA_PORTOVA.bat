@echo off
echo Programi koji slusaju na portovima 5000-5010:
netstat -ano | findstr LISTENING | findstr ":500"
echo.
echo (Posljednji broj u redu je PID. Naziv programa: tasklist /FI "PID eq BROJ")
pause
