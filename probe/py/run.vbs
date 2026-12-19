Set s = CreateObject("WScript.Shell")
s.Run "cmd /c C:\skydive-lab\probe\py\.venv\Scripts\python.exe -I C:\skydive-lab\probe\py\uia_probe.py > C:\skydive-lab\probe\py\out.txt 2>&1", 0, True
