Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = root
exe = root & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then
  MsgBox "Run INSTALL-ONE-CLICK.bat or Setup first.", 48, "Eufy Nest Bridge"
  WScript.Quit 1
End If
sh.Run Chr(34) & exe & Chr(34) & " " & Chr(34) & root & "\app.py" & Chr(34), 0, False
