"""IA local pelo Ollama (só 127.0.0.1). Desligada até o usuário clicar; só sugere."""
import difflib
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
import urllib.request

ENDERECO = "http://127.0.0.1:11434"
PREFERIDOS = ("gemma3:4b", "qwen3:8b", "qwen3:1.7b", "gemma3:1b")
_SEM_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_modelo = None

# Resumo das skills de revisão instaladas, curto o bastante para um modelo pequeno.
SISTEMA = (
    "Você é um revisor de português do Brasil. Receberá um parágrafo de um livro. "
    "Corrija SOMENTE erros de ortografia, acentuação, concordância verbal e nominal, regência, crase, conjugação, pronomes e pontuação. "
    "Mude o mínimo possível. Não reescreva, não resuma, não troque palavra certa por sinônimo, não apague palavras, "
    "não mude nomes, números nem negações. Fala de personagem pode ser informal: deixe como está. "
    "Se não houver erro, repita o parágrafo idêntico. Responda só com JSON: {\"texto\": \"...\"}"
)


def _pedir(rota, corpo=None, limite=600):
    pedido = urllib.request.Request(ENDERECO + rota, json.dumps(corpo).encode() if corpo else None, {"Content-Type": "application/json"})
    with _SEM_PROXY.open(pedido, timeout=limite) as r:
        return json.load(r)


def programa():
    """Caminho do Ollama; logo depois de instalado ele ainda não está no PATH."""
    achado = shutil.which("ollama")
    if achado:
        return achado
    local = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
    return local if os.path.exists(local) else None


def abrir(rota, corpo, limite):
    pedido = urllib.request.Request(ENDERECO + rota, json.dumps(corpo).encode(), {"Content-Type": "application/json"})
    return _SEM_PROXY.open(pedido, timeout=limite)


def ligar():
    """Liga o Ollama se preciso e devolve os modelos que há nele."""
    try:
        lista = _pedir("/api/tags", limite=5)
    except OSError:
        if not programa():
            raise RuntimeError("Instale a IA pelo botão “IA deste computador”.")
        subprocess.Popen([programa(), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        time.sleep(6)
        lista = _pedir("/api/tags", limite=30)
    return [m["name"] for m in lista.get("models", [])]


def instalados():
    try:
        return ligar()
    except (OSError, RuntimeError):
        return []


def esquecer():
    global _modelo
    _modelo = None


def modelo():
    """Nome do modelo a usar."""
    global _modelo
    if not _modelo:
        tem = ligar()
        _modelo = next((m for m in PREFERIDOS if m in tem), None)
        if not _modelo:
            raise RuntimeError("Instale a IA pelo botão “IA deste computador”.")
    return _modelo


def _nu(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def _fatos(s):
    """Números, links, e-mails e negações: a correção não pode mexer neles."""
    return re.findall(r"\d+", s), re.findall(r"(?:https?://|www\.)[^\s)\]”]+|[\w.+-]+@[\w-]+(?:\.\w+)+", s), len(re.findall(r"\b(?:nao|nunca|nem|jamais|nenhum|nenhuma|ninguem|nada)\b", _nu(s)))


def comparar(antigo, novo):
    """Trocas entre os dois textos, por palavra e sinal. Lista vazia se a resposta não for confiável."""
    if not novo or novo == antigo or _fatos(antigo) != _fatos(novo):
        return []
    pedacos = lambda s: [(m.group(), m.start(), m.end()) for m in re.finditer(r"\w+(?:-\w+)*|[^\w\s]|\s+", s)]
    a, b = pedacos(antigo), pedacos(novo)
    comparacao = difflib.SequenceMatcher(None, [p[0] for p in a], [p[0] for p in b], autojunk=False)
    if comparacao.ratio() < .7:  # reescreveu em vez de corrigir
        return []
    trocas = []
    for tipo, i1, i2, j1, j2 in comparacao.get_opcodes():
        if tipo == "equal":
            continue
        # inclusão ou retirada leva a palavra vizinha, para haver o que marcar no texto
        while (i1 == i2 or j1 == j2 or not "".join(p[0] for p in a[i1:i2]).strip()) and i1 > 0 and j1 > 0:
            i1, j1 = i1 - 1, j1 - 1
            if a[i1][0].strip():
                break
        if i1 == i2:
            continue
        ini, fim = a[i1][1], a[i2 - 1][2]
        depois = "".join(p[0] for p in b[j1:j2])
        if trocas and ini < trocas[-1][1]:
            return []
        trocas.append((ini, fim, depois))
    return trocas


HUMANIZAR = (
    "Você é um editor de português do Brasil. Receberá um parágrafo de um livro que soa artificial e a lista dos vícios apontados. "
    "Reescreva só o que for preciso para soar natural e direto, mantendo a voz do autor. "
    "Não acrescente nem retire informação, não invente exemplo, não mude nomes, números, negações, certeza ou dúvida. "
    "Não mexa em fala de personagem nem em citação. Responda só com JSON: {\"texto\": \"...\"}"
)


def _nomes(s):
    """Palavras com maiúscula no meio da frase: nomes que têm de continuar no texto."""
    return set(re.findall(r"(?<=[\w,;] )[A-ZÀ-Ý][\wà-ÿ-]+", s))


def confiavel(antigo, novo):
    """A reescrita não pode mexer em número, negação, nome ou fala, nem encolher ou inchar o parágrafo."""
    return bool(novo and novo != antigo and _fatos(antigo) == _fatos(novo)
                and all(n in novo for n in _nomes(antigo))
                and all(antigo.count(s) == novo.count(s) for s in "—“”\"")
                and .5 <= len(novo) / len(antigo) <= 1.3)


def humanizar(texto, vicios):
    """Reescrita mais natural do parágrafo, ou None se não der para confiar."""
    resposta = _pedir("/api/chat", {
        "model": modelo(), "stream": False, "format": "json", "think": False, "keep_alive": "10m",
        "options": {"temperature": .3, "num_predict": 300 + len(texto)},
        "messages": [{"role": "system", "content": HUMANIZAR},
                     {"role": "user", "content": f"Vícios: {'; '.join(vicios)}\n\nParágrafo: {texto}"}]})
    try:
        novo = json.loads(resposta["message"]["content"])["texto"].strip()
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return novo if confiavel(texto, novo) else None


def revisar(texto):
    resposta = _pedir("/api/chat", {
        "model": modelo(), "stream": False, "format": "json", "think": False, "keep_alive": "10m",
        "options": {"temperature": 0, "num_predict": 200 + len(texto)},
        "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": texto}]})
    try:
        novo = json.loads(resposta["message"]["content"])["texto"]
    except (ValueError, KeyError, TypeError):
        return []
    return [dict(ini=i, fim=f, antes=texto[i:f], depois=d, regra="ia", grupo="correcao", familia="IA local", certeza="dúvida",
                 titulo="Sugestão da IA", explicacao="Sugerida pela IA deste computador. Confira antes de aceitar: ela pode errar.")
            for i, f, d in comparar(texto, novo)]
