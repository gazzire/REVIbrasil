"""IA paga, pela internet, com a chave da própria pessoa. Opcional: só envia o trecho que ela mandar.

A chave fica no Gerenciador de Credenciais do Windows, nunca em arquivo do programa ou do livro.
"""
import ctypes
import json
import re
import urllib.error
import urllib.request
from ctypes import wintypes
from datetime import date

from . import ia

SERVICOS = {
    "claude": {"nome": "Claude (Anthropic)", "destino": "api.anthropic.com", "preferido": "claude-opus-5-6"},
    "openai": {"nome": "ChatGPT (OpenAI)", "destino": "api.openai.com", "preferido": ""},
    "gemini": {"nome": "Gemini (Google)", "destino": "generativelanguage.googleapis.com", "preferido": ""},
    "grok": {"nome": "Grok (xAI)", "destino": "api.x.ai", "preferido": ""},
}
# dólares por milhão de tokens (entrada, saída), só onde o preço é conhecido
PRECOS = {"claude-opus-5-6": (4, 20), "claude-sonnet-5-6": (2, 10), "claude-haiku-5-5": (.1, .5)}
COM_RESERVA = ("claude-opus-5-6", "claude-sonnet-5-6")  # outro modelo responde se este recusar
BASES = {s: "https://" + v["destino"] for s, v in SERVICOS.items()}
LIMITE_PADRAO = 50000  # caracteres por dia

PEDIDO = (
    "Você é um revisor e editor de português do Brasil. Receberá um parágrafo de um livro. "
    "Corrija os erros e melhore só o que estiver claramente ruim, mantendo a voz do autor. "
    "Não acrescente nem retire informação, não mude nomes, números, negações, certeza ou dúvida. "
    "Não mexa em fala de personagem nem em citação. Marcas como ⟦1⟧ são dados escondidos: repita-as iguais. "
    "Responda só com JSON: {\"texto\": \"...\"}"
)


# ---- chave no cofre do Windows ----
class _Credencial(ctypes.Structure):
    _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]


def _cofre():
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    a.CredWriteW.argtypes = [ctypes.POINTER(_Credencial), wintypes.DWORD]
    a.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_Credencial))]
    a.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    a.CredFree.argtypes = [ctypes.c_void_p]
    return a


def guardar_chave(servico, chave, alvo="REVIbrasil"):
    dados = chave.encode("utf-8")
    bloco = (ctypes.c_ubyte * len(dados)).from_buffer_copy(dados)
    c = _Credencial(Type=1, TargetName=f"{alvo}/{servico}", CredentialBlobSize=len(dados), CredentialBlob=bloco, Persist=2, UserName=servico)
    if not _cofre().CredWriteW(ctypes.byref(c), 0):
        raise OSError("Não consegui guardar a chave no cofre do Windows.")


def ler_chave(servico, alvo="REVIbrasil"):
    a, p = _cofre(), ctypes.POINTER(_Credencial)()
    if not a.CredReadW(f"{alvo}/{servico}", 1, 0, ctypes.byref(p)):
        return None
    try:
        return ctypes.string_at(p.contents.CredentialBlob, p.contents.CredentialBlobSize).decode("utf-8")
    finally:
        a.CredFree(p)


def apagar_chave(servico, alvo="REVIbrasil"):
    _cofre().CredDeleteW(f"{alvo}/{servico}", 1, 0)


# ---- o que não sai da máquina ----
SENSIVEL = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"                      # e-mail
    r"|\b\d{3}\.?\d{3}\.?\d{3}-\d{2}\b"                  # CPF
    r"|\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-\d{2}\b"           # CNPJ
    r"|(?:\+55\s?)?(?:\(\d{2}\)\s?|\b\d{2}\s)?\b9?\d{4}-\d{4}\b"  # telefone
    r"|\b(?:\d[ -]?){12,18}\d\b")                        # cartão, conta e números longos


def mascarar(texto):
    escondidos = []

    def trocar(m):
        escondidos.append(m.group())
        return f"⟦{len(escondidos)}⟧"

    return SENSIVEL.sub(trocar, texto), escondidos


def revelar(texto, escondidos):
    for i, original in enumerate(escondidos, 1):
        if texto.count(f"⟦{i}⟧") != 1:
            return None
        texto = texto.replace(f"⟦{i}⟧", original)
    return texto


# ---- conversa com cada serviço ----
def _http(url, cabecalhos, corpo=None):
    pedido = urllib.request.Request(url, json.dumps(corpo).encode() if corpo else None, {"Content-Type": "application/json", **cabecalhos})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(_motivo(e.code))
    except urllib.error.URLError:
        raise RuntimeError("Sem ligação com o serviço. Confira a internet.")


def _motivo(codigo):
    return {401: "A chave foi recusada. Confira se copiou inteira.", 403: "A chave não tem permissão para isso.",
            404: "O modelo escolhido não está disponível para esta chave.", 429: "Limite do serviço atingido. Espere e tente de novo, ou confira seus créditos."
            }.get(codigo, f"O serviço respondeu com erro {codigo}. Tente mais tarde.")


def _claude(chave, funcao):
    import anthropic  # só quem usa a IA paga carrega a biblioteca
    try:
        return funcao(anthropic.Anthropic(api_key=chave, base_url=BASES["claude"], timeout=120))
    except anthropic.APIStatusError as e:
        raise RuntimeError(_motivo(e.status_code))
    except anthropic.APIConnectionError:
        raise RuntimeError("Sem ligação com o serviço. Confira a internet.")


def modelos(servico, chave):
    """Modelos que a chave pode usar. Serve também para testar a chave, sem enviar texto."""
    if servico == "claude":
        return _claude(chave, lambda c: [m.id for m in c.models.list()])
    if servico == "grok":
        dados = _http(BASES[servico] + "/v1/models", {"Authorization": "Bearer " + chave})["data"]
        return sorted(m["id"] for m in dados if m["id"].startswith("grok") and not re.search(r"image|video|voice", m["id"]))
    if servico == "openai":
        dados = _http(BASES[servico] + "/v1/models", {"Authorization": "Bearer " + chave})["data"]
        return sorted(m["id"] for m in dados if m["id"].startswith(("gpt", "o")) and not re.search(r"audio|image|realtime|tts|transcribe|search|omni-mod", m["id"]))
    dados = _http(BASES[servico] + "/v1beta/models?pageSize=200", {"x-goog-api-key": chave})["models"]
    return [m["name"].removeprefix("models/") for m in dados if "generateContent" in m.get("supportedGenerationMethods", [])]


def _perguntar(servico, chave, modelo, texto):
    if servico == "claude":
        def falar(c):
            corpo = dict(model=modelo, max_tokens=16000, system=PEDIDO, messages=[{"role": "user", "content": texto}])
            if modelo in COM_RESERVA:
                r = c.beta.messages.create(**corpo, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            else:
                r = c.messages.create(**corpo)
            if r.stop_reason == "refusal":
                raise RuntimeError("O serviço se recusou a revisar este trecho.")
            return "".join(b.text for b in r.content if b.type == "text")
        return _claude(chave, falar)
    if servico in ("openai", "grok"):  # o Grok usa o mesmo formato
        r = _http(BASES[servico] + "/v1/chat/completions", {"Authorization": "Bearer " + chave},
                  {"model": modelo, "messages": [{"role": "system", "content": PEDIDO}, {"role": "user", "content": texto}]})
        return r["choices"][0]["message"]["content"] or ""
    r = _http(f"{BASES[servico]}/v1beta/models/{modelo}:generateContent", {"x-goog-api-key": chave},
              {"systemInstruction": {"parts": [{"text": PEDIDO}]}, "contents": [{"role": "user", "parts": [{"text": texto}]}]})
    try:
        return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError):
        raise RuntimeError("O serviço não devolveu texto para este trecho.")


# ---- configuração e limite (sem a chave) ----
class Conta:
    def __init__(self, arquivo, alvo="REVIbrasil"):
        self.arquivo, self.alvo = arquivo, alvo

    def ler(self):
        try:
            c = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            c = {}
        c = {"servico": "claude", "modelo": "", "modelos": [], "limite": LIMITE_PADRAO, "dia": "", "usado": 0, **c}
        if c["dia"] != date.today().isoformat():
            c.update(dia=date.today().isoformat(), usado=0)
        return c

    def gravar(self, c):
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        self.arquivo.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")

    def situacao(self):
        c = self.ler()
        return {**c, "tem_chave": bool(ler_chave(c["servico"], self.alvo)), "servicos": SERVICOS}

    def configurar(self, servico, chave, modelo, limite):
        """Guarda a escolha. Chave em branco mantém a que já está guardada."""
        if servico not in SERVICOS:
            raise ValueError("Serviço desconhecido.")
        c, chave = self.ler(), (chave or "").strip()
        usar = chave or ler_chave(servico, self.alvo)
        if not usar:
            raise ValueError("Cole a chave de acesso (API key) do serviço escolhido.")
        lista = modelos(servico, usar)  # recusa a chave errada antes de guardar
        if chave:
            guardar_chave(servico, chave, self.alvo)
        preferido = SERVICOS[servico]["preferido"]
        if modelo not in lista:
            modelo = preferido if preferido in lista else (lista[0] if lista and servico == "claude" else "")
        c.update(servico=servico, modelos=lista, modelo=modelo, limite=max(1000, int(limite or LIMITE_PADRAO)))
        self.gravar(c)
        return self.situacao()

    def remover(self):
        c = self.ler()
        apagar_chave(c["servico"], self.alvo)
        c.update(modelo="", modelos=[])
        self.gravar(c)
        return self.situacao()

    def previa(self, texto):
        """O que sairia da máquina, para a pessoa ver antes de enviar."""
        c = self.ler()
        if not ler_chave(c["servico"], self.alvo) or not c["modelo"]:
            return {"pronta": False}
        enviado, escondidos = mascarar(texto)
        preco = PRECOS.get(c["modelo"])
        tokens = (len(PEDIDO) + len(enviado)) // 3, len(enviado) // 3  # estimativa por alto
        custo = preco and (tokens[0] * preco[0] + tokens[1] * preco[1]) / 1e6
        return {"pronta": True, "texto": enviado, "escondidos": len(escondidos), "servico": SERVICOS[c["servico"]]["nome"],
                "destino": SERVICOS[c["servico"]]["destino"], "modelo": c["modelo"], "custo": custo, "usado": c["usado"], "limite": c["limite"]}

    def revisar(self, texto):
        """Envia um parágrafo. Devolve a reescrita ou None se não der para confiar nela."""
        c = self.ler()
        chave = ler_chave(c["servico"], self.alvo)
        if not chave or not c["modelo"]:
            raise RuntimeError("Configure primeiro a chave e o modelo em “IA paga”.")
        enviado, escondidos = mascarar(texto)
        if c["usado"] + len(enviado) > c["limite"]:
            raise RuntimeError("Limite diário de envio atingido. Aumente em “IA paga” se quiser.")
        c["usado"] += len(enviado)  # conta antes: o serviço pode cobrar mesmo se a resposta falhar
        self.gravar(c)
        resposta = _perguntar(c["servico"], chave, c["modelo"], enviado)
        try:
            novo = revelar(json.loads(re.search(r"\{.*\}", resposta, re.S).group())["texto"].strip(), escondidos)
        except (AttributeError, ValueError, KeyError, TypeError):
            return None
        return novo if novo and ia.confiavel(texto, novo) else None
