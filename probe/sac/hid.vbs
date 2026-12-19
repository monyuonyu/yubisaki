Set s = CreateObject("WScript.Shell")
s.Run "cmd /c C:\skydive-lab\probe\sac\bin\Release\net10.0-windows\sac.exe > C:\skydive-lab\probe\sac\out.txt 2>&1", 0, True
