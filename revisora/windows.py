"""Chama recursos do Windows (InDesign e OCR) por PowerShell, sem janela."""
import subprocess


def aspas(texto):
    """Texto entre aspas simples do PowerShell."""
    return "'" + str(texto).replace("'", "''").replace("\u2019", "\u2019\u2019").replace("\u2018", "\u2018\u2018") + "'"


def powershell(comando, limite=900):
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        "$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + comando],
                       capture_output=True, timeout=limite, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        erro = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(erro[0] if erro else "O Windows não concluiu a tarefa.")
    return r.stdout.decode("utf-8", "replace")


def converter_word(origem, destino):
    """Converte entre .doc e .docx pelo Word deste computador, sem executar macros."""
    formato = 0 if str(destino).lower().endswith(".doc") else 16
    powershell("$w=New-Object -ComObject Word.Application;$nao=0;"
               "try{$w.Visible=$false;$w.DisplayAlerts=0;$w.AutomationSecurity=3;"
               f"$d=$w.Documents.Open({aspas(origem)},$false,$true,$false);"
               f"$saida=[string]{aspas(destino)};$formato={formato};"
               "$d.SaveAs([ref]$saida,[ref]$formato);$d.Close([ref]$nao)}"
               "finally{$w.Quit([ref]$nao)}", limite=300)
