"""Olha o computador, sugere o modelo de IA e instala com um clique."""
import ctypes
import json
import shutil
import subprocess
import threading
from pathlib import Path

from . import ia

# nome: (tamanho do download em GB, licença)
MODELOS = {
    "gemma3:1b": (0.8, "Termos de uso do Gemma (Google)"),
    "gemma3:4b": (3.4, "Termos de uso do Gemma (Google)"),
    "qwen3:8b": (5.2, "Apache 2.0"),
}
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
andamento = {"ocupado": False, "texto": "", "erro": ""}


class _Memoria(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_ulong), ("carga", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                ("total", "livre", "pagina", "pagina_livre", "virtual", "virtual_livre", "extra")]


def _memoria_gb():
    m = _Memoria(tamanho=ctypes.sizeof(_Memoria))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.total / 2 ** 30)


def _video_gb():
    """Memória da placa NVIDIA; 0 se não houver."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True,
                           timeout=15, stdin=subprocess.DEVNULL, creationflags=_SEM_JANELA)
        return round(max(int(v) for v in r.stdout.split()) / 1024)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0


def sugerir(ram, video):
    # o de 8 bilhões só em máquina forte: num i7 com 16 GB e placa de 4 GB ele passou de 15 s por frase
    if video >= 8:
        return "qwen3:8b"
    return "gemma3:4b" if ram >= 12 else "gemma3:1b"


def situacao():
    ram, video = _memoria_gb(), _video_gb()
    nome = sugerir(ram, video)
    tem = ia.instalados()
    gb, licenca = MODELOS[nome]
    return {"ram": ram, "video": video, "modelo": nome, "gb": gb, "licenca": licenca, "ollama": ia.programa() is not None,
            "pronta": any(m in tem for m in MODELOS), "tem_sugerido": nome in tem, **andamento}


def _instalar(nome):
    try:
        if not ia.programa():
            winget = shutil.which("winget")
            if not winget:
                raise RuntimeError("Este Windows não tem o instalador automático. Instale o Ollama por ollama.com/download.")
            andamento["texto"] = "Instalando o Ollama… pode demorar vários minutos."
            subprocess.run([winget, "install", "-e", "--id", "Ollama.Ollama", "--silent", "--accept-package-agreements",
                            "--accept-source-agreements"], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=1800, creationflags=_SEM_JANELA)
            if not ia.programa():
                raise RuntimeError("O Ollama não foi instalado. Instale por ollama.com/download e tente de novo.")
        if shutil.disk_usage(Path.home()).free < (MODELOS[nome][0] + 2) * 2 ** 30:
            raise RuntimeError("Falta espaço no disco para o modelo.")
        andamento["texto"] = "Preparando o download do modelo…"
        ia.ligar()
        for linha in ia.abrir("/api/pull", {"model": nome}, 3600):
            d = json.loads(linha)
            if d.get("error"):
                raise RuntimeError("Não consegui baixar o modelo. Confira a internet e tente de novo.")
            if d.get("total"):
                andamento["texto"] = f"Baixando {nome}: {d.get('completed', 0) * 100 // d['total']}%"
        ia.esquecer()
        andamento["texto"] = "Pronto. A IA está instalada neste computador."
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as erro:
        andamento["erro"] = str(erro)
    finally:
        andamento["ocupado"] = False


def instalar():
    """Começa a instalação do modelo sugerido, sem travar a tela."""
    if andamento["ocupado"]:
        return
    andamento.update(ocupado=True, texto="Começando…", erro="")
    threading.Thread(target=_instalar, args=(sugerir(_memoria_gb(), _video_gb()),), daemon=True).start()
