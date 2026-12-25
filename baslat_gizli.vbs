' Firsat Radari: pencere acmadan baslatir (Gorev Zamanlayici)
' Cikti: data/server.log
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = dir
sh.Run "cmd /c chcp 65001 >nul & """ & dir & "\venv\Scripts\python.exe"" -u app.py >> data\server.log 2>&1", 0, False
