' Starts the Smart Intake Admin FastAPI server hidden and keeps it running.
Option Explicit

Dim fso, sh, base, pythonExe, cmd, portOk
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")

base = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = base
pythonExe = base & "\.venv\Scripts\python.exe"
cmd = """" & pythonExe & """ -m uvicorn app:app --host 127.0.0.1 --port 8000"

' Avoid starting a second copy when port 8000 is already serving.
On Error Resume Next
Dim req
Set req = CreateObject("MSXML2.ServerXMLHTTP.6.0")
req.open "GET", "http://127.0.0.1:8000/api/health", False
req.send
portOk = (Err.Number = 0 And req.Status = 200)
On Error GoTo 0

If Not portOk Then
  sh.Run cmd, 0, False
End If
