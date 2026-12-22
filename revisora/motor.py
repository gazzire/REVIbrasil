"""LanguageTool rodando neste computador (só responde a 127.0.0.1). Sem ele, o resto continua funcionando."""
import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

_servidor = None
_porta = None
_LOTE = 15000
_ORTOGRAFIA = {"TYPOS"}
_ESTILO = {"STYLE", "REDUNDANCY", "REPETITIONS", "PLAIN_ENGLISH", "COLLOQUIALISMS", "FORMAL_SPEECH", "WIKIPEDIA"}
_FAMILIAS = {"TYPOS": "Ortografia", "GRAMMAR": "Gramática", "PUNCTUATION": "Pontuação", "CASING": "Maiúsculas", "TYPOGRAPHY": "Tipografia", "STYLE": "Estilo", "REDUNDANCY": "Redundância", "REPETITIONS": "Repetição", "PLAIN_ENGLISH": "Clareza", "COLLOQUIALISMS": "Fala informal", "FORMAL_SPEECH": "Formalidade", "SEMANTICS": "Sentido", "CONFUSED_WORDS": "Palavras confundidas", "COMPOUNDING": "Hífen", "MISC": "Outros"}
NOMES = {"Style": "Estilo", "Redundant Phrases": "Redundância", "Repetitions (Style)": "Repetição", "Plain English": "Clareza", "Colloquialisms": "Fala informal", "Formal Speech": "Formalidade", "Semantics": "Sentido", "Commonly Confused Words": "Palavras confundidas", "Compounding": "Hífen", "Miscellaneous": "Outros"}
_SEM_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def pasta():
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent.parent
    for raiz in (base, base.parent):
        achadas = sorted(raiz.glob("motor/LanguageTool-*/languagetool-server.jar"))
        if achadas:
            return achadas[-1].parent
    return None


def java():
    """O Java que o instalador leva junto tem a preferência."""
    p = pasta()
    junto = p.parent / "java" / "bin" / "java.exe" if p else None
    return str(junto) if junto and junto.exists() else shutil.which("java")


def disponivel():
    return pasta() is not None and java() is not None


def _ligar():
    global _servidor, _porta
    if _servidor and _servidor.poll() is None:
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        _porta = s.getsockname()[1]
    _servidor = subprocess.Popen(
        [java(), "-Xmx1g", "-cp", "languagetool-server.jar", "org.languagetool.server.HTTPServer", "--port", str(_porta)],
        cwd=pasta(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(240):
        try:
            socket.create_connection(("127.0.0.1", _porta), 1).close()
            return
        except OSError:
            if _servidor.poll() is not None:
                break
            time.sleep(.25)
    desligar()
    raise RuntimeError("O corretor não iniciou.")


@atexit.register
def desligar():
    if _servidor and _servidor.poll() is None:
        _servidor.kill()


def _consultar(texto):
    corpo = urllib.parse.urlencode({"language": "pt-BR", "text": texto}).encode()
    with _SEM_PROXY.open(f"http://127.0.0.1:{_porta}/v2/check", corpo, timeout=600) as r:
        return json.load(r)["matches"]


def _lotes(pars):
    lote, tamanho = [], 0
    for i, p in enumerate(pars):
        lote.append(i)
        tamanho += len(p["texto"])
        if tamanho >= _LOTE:
            yield lote
            lote, tamanho = [], 0
    if lote:
        yield lote


def revisar(pars):
    """Apontamentos no mesmo formato das regras próprias."""
    _ligar()
    achados = []
    for lote in _lotes(pars):
        textos = [pars[i]["texto"].replace("\n", " ") for i in lote]
        junto = "\n\n".join(textos)
        # o Java conta em UTF-16: um emoji vale 2
        u16 = junto.encode("utf-16-le")
        inicios, pos = [], 0
        for i, t in zip(lote, textos):
            inicios.append((pos, pos + len(t), i))
            pos += len(t) + 2
        for m in _consultar(junto):
            ini = len(u16[:m["offset"] * 2].decode("utf-16-le"))
            fim = len(u16[:(m["offset"] + m["length"]) * 2].decode("utf-16-le"))
            dono = next((d for d in inicios if d[0] <= ini and fim <= d[1]), None)
            if not dono or fim <= ini:
                continue
            cat = m["rule"]["category"]["id"]
            opcoes = [r["value"] for r in m["replacements"][:4]]
            achados.append(dict(
                par=dono[2], ini=ini - dono[0], fim=fim - dono[0], antes=junto[ini:fim],
                depois=opcoes[0] if opcoes else None, opcoes=opcoes[1:], regra="lt_" + m["rule"]["id"],
                grupo="estilo" if cat in _ESTILO else "correcao",
                familia=_FAMILIAS.get(cat, m["rule"]["category"]["name"]),
                certeza="alerta" if cat in _ESTILO else "dúvida" if len(opcoes) != 1 and cat not in _ORTOGRAFIA else "sugestão",
                titulo=m.get("shortMessage") or m["rule"]["category"]["name"], explicacao=m["message"]))
    return achados
