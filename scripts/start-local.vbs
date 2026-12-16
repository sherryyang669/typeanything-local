Option Explicit

Dim sh, fso, scriptDir, root, pyw, ollamaExe, typeAnythingDir, dataDir, model
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
root = fso.GetParentFolderName(scriptDir)

Set env = sh.Environment("Process")
env("OLLAMA_HOST") = "127.0.0.1:11434"
env("OLLAMA_KEEP_ALIVE") = "-1"
env("OLLAMA_NUM_PARALLEL") = "1"
env("OLLAMA_MAX_LOADED_MODELS") = "1"

dataDir = env("TA_LOCAL_DATA")
If dataDir = "" Then dataDir = root & "\data"
env("TA_LOCAL_DATA") = dataDir

model = env("TA_LOCAL_MODEL")
If model = "" Then model = "qwen2.5:7b"
env("TA_LOCAL_MODEL") = model

ollamaExe = env("OLLAMA_EXE")
If ollamaExe = "" Then ollamaExe = "ollama"
pyw = env("PYTHONW")
If pyw = "" Then pyw = "pyw -3"
typeAnythingDir = env("TYPEANYTHING_DIR")

sh.Run """" & ollamaExe & """ serve", 0, False
sh.Run pyw & " """ & root & "\bridge\proxy.py""", 0, False
sh.Run pyw & " """ & root & "\bridge\warmup.py""", 0, False

If typeAnythingDir <> "" Then
  If fso.FileExists(typeAnythingDir & "\WeaselServer.exe") Then
    sh.Run """" & typeAnythingDir & "\WeaselServer.exe""", 0, False
  End If
End If
