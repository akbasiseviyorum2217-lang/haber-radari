' Paneli ve otomatik taramayi pencere acmadan arka planda baslatir (Windows acilisina eklemek icin).
Set kabuk = CreateObject("WScript.Shell")
Set dosya = CreateObject("Scripting.FileSystemObject")
kabuk.CurrentDirectory = dosya.GetParentFolderName(WScript.ScriptFullName)
kabuk.Run "cmd /c call venv\Scripts\activate.bat && python worker.py", 0, False
kabuk.Run "cmd /c call venv\Scripts\activate.bat && streamlit run app.py --server.headless true", 0, False
