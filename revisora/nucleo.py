"""Biblioteca de livros, decisões e exportação. Sem rede."""
import csv
import functools
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from . import ia, indesign, motor, nuvem, palavra, pdf, prova_autor, regras
from .windows import converter_word

FORMATOS = (".doc", ".docx", ".pdf", ".indd", ".idml")

VAZIO = {"decisoes": {}, "ignorados": [], "dicionario": [], "desativadas": [], "instrucoes": ""}
SEM_APRENDIZADO = {"frase_longa", "sem_ponto", "nome", "humanizar", "nuvem", "ritmo", "comecos"}
FAMILIAS_VICIO = {"Vício de escrita", "Originalidade", "Concisão"}


def raiz_dados():
    return Path(os.environ.get("REVIBRASIL_DADOS") or Path.home() / "Documents" / "REVIbrasil")


def _ler_json(caminho, padrao):
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else json.loads(json.dumps(padrao))


def _salvar(caminho, dado):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dado, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(caminho)


def pasta(ident):
    p = raiz_dados() / "livros" / str(ident)
    if not re.fullmatch(r"[0-9a-f]{16}", str(ident)) or not p.is_dir():
        raise ValueError("Livro não encontrado.")
    return p


def _extrair(caminho):
    ext = caminho.suffix.lower()
    if ext == ".docx":
        return palavra.ler(caminho.read_bytes())
    return pdf.ler(caminho) if ext == ".pdf" else indesign.ler(caminho)


def importar(nome, dados, ext=".docx"):
    ext = ext.lower()
    if ext not in FORMATOS:
        raise ValueError("Use um arquivo Word (.doc, .docx), PDF ou InDesign (.indd, .idml).")
    ident = hashlib.sha256(dados).hexdigest()[:16]
    if ext == ".doc" and not (raiz_dados() / "livros" / ident / "info.json").exists():
        with tempfile.TemporaryDirectory() as tmp:
            antigo, novo = Path(tmp) / "entrada.doc", Path(tmp) / "entrada.docx"
            antigo.write_bytes(dados)
            converter_word(antigo, novo)
            dados = novo.read_bytes()
    if ext == ".doc":
        ext = ".docx"
    destino = raiz_dados() / "livros" / ident
    if not (destino / "info.json").exists():
        destino.mkdir(parents=True, exist_ok=True)
        original = destino / ("original" + ext)
        original.write_bytes(dados)
        try:
            _salvar(destino / "paragrafos.json", _extrair(original))
        except Exception:
            shutil.rmtree(destino, ignore_errors=True)
            raise
        _salvar(destino / "info.json", {"nome": nome, "formato": ext, "criado": datetime.now().isoformat(timespec="seconds"), "total": 0, "resolvidos": 0})
    return ident


def _original(d):
    return d / ("original" + _ler_json(d / "info.json", {}).get("formato", ".docx"))


def _paragrafos(d):
    cache = d / "paragrafos.json"
    if not cache.exists():
        _salvar(cache, _extrair(_original(d)))
    return _ler_json(cache, [])


def listar():
    livros = [{"id": p.parent.name, **_ler_json(p, {})} for p in (raiz_dados() / "livros").glob("*/info.json")]
    return sorted(livros, key=lambda x: x["criado"], reverse=True)


def _do_motor(d, pars):
    """O corretor roda uma vez por livro; o resultado fica guardado."""
    cache = d / "motor.json"
    if cache.exists():
        return [{**a, "titulo": motor.NOMES.get(a["titulo"], a["titulo"]), "familia": motor.NOMES.get(a["familia"], a["familia"])}
                for a in _ler_json(cache, [])]
    if not motor.disponivel():
        return []
    try:
        achados = motor.revisar(pars)
    except (OSError, RuntimeError):
        return []
    _salvar(cache, achados)
    return achados


def _juntar(meus, outros, dicionario):
    """As regras próprias têm a preferência: o que o corretor apontar por cima é descartado."""
    conhecidas = {t.lower() for t in dicionario}
    ocupado = {}
    for a in meus:
        ocupado.setdefault(a["par"], []).append((a["ini"], a["fim"]))
    for a in outros:
        if a["antes"].lower() in conhecidas or any(a["ini"] < f and i < a["fim"] for i, f in ocupado.get(a["par"], ())):
            continue
        ocupado.setdefault(a["par"], []).append((a["ini"], a["fim"]))
        meus.append(a)
    return sorted(meus, key=lambda a: (a["par"], a["ini"]))


def _identificar(achados, pars):
    for a in achados:
        local = f'{a["regra"]}|{a["antes"]}|{a["ini"]}|{a["par"]}|{pars[a["par"]]["texto"]}'
        a["id"] = hashlib.sha1(local.encode()).hexdigest()[:16]


def revisar_ia(ident, par):
    """Passa um parágrafo pela IA local e guarda o que ela sugerir."""
    d = pasta(ident)
    pars = _paragrafos(d)
    feitos = _ler_json(d / "ia.json", {})
    if str(par) not in feitos and pars[par]["texto"].strip():
        feitos[str(par)] = [{**a, "par": par} for a in ia.revisar(pars[par]["texto"])]
        _salvar(d / "ia.json", feitos)


def a_humanizar(ident):
    """Parágrafos com vício de escrita em aberto que ainda não têm reescrita pedida."""
    feitos = _ler_json(pasta(ident) / "humano.json", {})
    return sorted({a["par"] for a in analisar(ident)["achados"]
                   if a["familia"] in FAMILIAS_VICIO and a["status"] == "aberto" and str(a["par"]) not in feitos})


def humanizar(ident, par):
    """Pede à IA local uma reescrita do parágrafo. Devolve se saiu sugestão confiável."""
    d = pasta(ident)
    texto = _paragrafos(d)[par]["texto"]
    vicios = sorted({f'{a["titulo"]}: “{a["antes"]}”' for a in analisar(ident)["achados"]
                     if a["par"] == par and a["familia"] in FAMILIAS_VICIO})
    novo = ia.humanizar(texto, vicios)
    feitos = _ler_json(d / "humano.json", {})
    feitos[str(par)] = novo
    _salvar(d / "humano.json", feitos)
    return bool(novo)


def conta():
    return nuvem.Conta(raiz_dados() / "ia_paga.json")


def previa_nuvem(ident, par):
    return conta().previa(_paragrafos(pasta(ident))[par]["texto"])


def revisar_nuvem(ident, par):
    """Envia um parágrafo à IA paga. Devolve se veio sugestão confiável."""
    d = pasta(ident)
    novo = conta().revisar(_paragrafos(d)[par]["texto"])
    feitos = _ler_json(d / "nuvem.json", {})
    feitos[str(par)] = novo
    _salvar(d / "nuvem.json", feitos)
    return bool(novo)


def _humanizados(d, pars):
    """Reescritas de parágrafo inteiro: a da IA deste computador e a da IA paga."""
    achados = []
    for arquivo, regra, titulo, origem in (("humano.json", "humanizar", "Texto mais natural", "deste computador"),
                                           ("nuvem.json", "nuvem", "Sugestão da IA paga", "paga, pela internet")):
        achados += [dict(par=int(k), ini=0, fim=len(pars[int(k)]["texto"]), antes=pars[int(k)]["texto"], depois=v, regra=regra, inteiro=True,
                         grupo="estilo", familia="Reescrita", certeza="dúvida", titulo=titulo,
                         explicacao=f"Reescrita sugerida pela IA {origem}. Leia inteira antes de aceitar: ela pode mudar o sentido.")
                    for k, v in _ler_json(d / arquivo, {}).items() if v]
    _identificar(achados, pars)
    return achados


@functools.lru_cache(maxsize=2)
def _revisao(d, dicionario):
    """A parte demorada: só muda com o dicionário. Decisões não passam por aqui."""
    pars = _paragrafos(d)
    achados = regras.revisar(pars, dicionario)
    achados = _juntar(achados, _do_motor(d, pars), dicionario)
    _identificar(achados, pars)
    return pars, achados, regras.estatisticas(pars)


def _chave(a):
    return f'{a["regra"]}|{a["antes"].lower()}'


def _aprendido():
    """O que o revisor costuma recusar. Fica só neste computador."""
    return _ler_json(raiz_dados() / "aprendizado.json", {})


def analisar(ident):
    d = pasta(ident)
    estado = {**VAZIO, **_ler_json(d / "estado.json", VAZIO)}
    achados, tipos = [], {}
    aprendido = _aprendido()
    pars, brutos, stats = _revisao(d, tuple(estado["dicionario"]))
    feitos = _ler_json(d / "ia.json", {})
    extras = [dict(a) for lista in feitos.values() for a in lista]
    _identificar(extras, pars)
    # as reescritas entram por cima; se uma for aceita, os demais avisos do parágrafo saem
    humanos = _humanizados(d, pars)
    reescritos = {a["par"] for a in humanos if estado["decisoes"].get(a["id"], {}).get("status") == "aceito"}
    todos = [a for a in _juntar(list(map(dict, brutos)), extras, estado["dicionario"]) if a["par"] not in reescritos] + humanos
    for a in sorted(todos, key=lambda a: (a["par"], a["ini"], not a.get("inteiro"))):
        tipo = tipos.setdefault(a["regra"], {"regra": a["regra"], "titulo": a["titulo"], "familia": a["familia"], "n": 0})
        tipo["n"] += 1
        if a["regra"] in estado["desativadas"]:
            continue
        dec = estado["decisoes"].get(a["id"])
        ignorado = f'{a["regra"]}|{a["antes"].lower()}' in estado["ignorados"]
        vezes = aprendido.get(_chave(a), {})
        a["aprendido"] = not dec and not ignorado and a["regra"] not in SEM_APRENDIZADO and vezes.get("nao", 0) >= 2 and not vezes.get("sim")
        a["status"] = dec["status"] if dec else ("ignorado" if ignorado or a["aprendido"] else "aberto")
        if dec and dec.get("depois") is not None:
            a["depois"] = dec["depois"]
        achados.append(a)
    abertos = [a for a in achados if a["status"] == "aberto"]
    peso = sum(2 if a["grupo"] == "correcao" else 1 for a in abertos)
    info = _ler_json(d / "info.json", {})
    info.update(total=len(achados), resolvidos=len(achados) - len(abertos))
    _salvar(d / "info.json", info)
    for t in tipos.values():
        t["ligada"] = t["regra"] not in estado["desativadas"]
    return {"id": ident, "formato": info.get("formato", ".docx"), "nome": info["nome"], "paragrafos": pars, "achados": achados, "estatisticas": {**stats, "Marcas de texto artificial": regras.marcas_de_ia(pars, achados)},
            "nota": max(0, 100 - round(peso * 100 / max(stats["Palavras"], 100))), "motor": (d / "motor.json").exists(), "ia_feitos": list(map(int, feitos)),
            "dicionario": estado["dicionario"], "instrucoes": estado["instrucoes"], "regras": sorted(tipos.values(), key=lambda t: (t["familia"], t["titulo"]))}


def _mudar(ident, funcao):
    d = pasta(ident)
    estado = {**VAZIO, **_ler_json(d / "estado.json", VAZIO)}
    funcao(estado)
    _salvar(d / "estado.json", estado)
    return analisar(ident)


VERSAO_TERMOS = "1.1"


def aceitou_termos():
    return _ler_json(raiz_dados() / "aceite.json", {}).get("versao") == VERSAO_TERMOS


def aceitar_termos():
    _salvar(raiz_dados() / "aceite.json", {"versao": VERSAO_TERMOS, "data": datetime.now().isoformat(timespec="seconds")})


def excluir(ident):
    """Apaga o livro guardado pelo programa. O arquivo original do usuário e os exportados ficam."""
    shutil.rmtree(pasta(ident))
    _revisao.cache_clear()


def aprendizado():
    return [{"chave": k, "trecho": k.split("|", 1)[1], **v} for k, v in sorted(_aprendido().items())]


def esquecer(chave=None):
    """Apaga um item aprendido, ou todos."""
    itens = _aprendido()
    if chave is None:
        itens = {}
    else:
        itens.pop(chave, None)
    _salvar(raiz_dados() / "aprendizado.json", itens)
    return aprendizado()


def decidir(ident, ids, status, depois=None):
    antes = {a["id"]: a for a in analisar(ident)["achados"]}
    aprendido = _aprendido()

    def mudar(e):
        for i in ids:
            a = antes.get(i)
            if not a:
                continue
            chave = _chave(a)
            conta = {"sim": 0, "nao": 0} if a["regra"] in SEM_APRENDIZADO else aprendido.setdefault(chave, {"sim": 0, "nao": 0})
            if status == "aberto":
                e["ignorados"] = [c for c in e["ignorados"] if c != chave]
                e["decisoes"].pop(i, None)
                # desfazer também desfaz o que foi aprendido
                if a["status"] in ("recusado", "ignorado"):
                    conta["nao"] = 0
                elif a["status"] == "aceito":
                    conta["sim"] = max(0, conta["sim"] - 1)
                continue
            if status != a["status"]:
                if status in ("recusado", "ignorado"):
                    conta["nao"] += 1
                elif status == "aceito":
                    conta["sim"] += 1
            if status == "ignorado":
                e["ignorados"].append(chave)
            else:
                e["decisoes"][i] = {"status": status, "depois": depois}
        _salvar(raiz_dados() / "aprendizado.json", {k: v for k, v in aprendido.items() if v["sim"] or v["nao"]})

    return _mudar(ident, mudar)


def instrucoes(ident, texto):
    return _mudar(ident, lambda e: e.update(instrucoes=texto.strip()))


def dicionario(ident, termo, incluir):
    def mudar(e):
        e["dicionario"] = [t for t in e["dicionario"] if t.lower() != termo.lower()] + ([termo] if incluir else [])

    return _mudar(ident, mudar)


def regra(ident, nome, ligada):
    def mudar(e):
        e["desativadas"] = [r for r in e["desativadas"] if r != nome] + ([] if ligada else [nome])

    return _mudar(ident, mudar)


def _livre(pasta_saida, base, sufixo):
    """Nome que ainda não existe: nada é sobrescrito."""
    alvo, n = pasta_saida / (base + sufixo), 2
    while alvo.exists():
        alvo, n = pasta_saida / f"{base} ({n}){sufixo}", n + 1
    return alvo


def exportar(ident, pasta_saida, formatos=("doc",)):
    """Grava os formatos pedidos (doc, docx, pdf, indd) e o relatório. Nunca sobrescreve."""
    d = pasta(ident)
    pasta_saida = Path(pasta_saida)
    if pasta_saida.resolve().is_relative_to((raiz_dados() / "livros").resolve()):
        raise ValueError("Escolha outra pasta: esta guarda os originais.")
    r = analisar(ident)
    original, pars = _original(d), r["paragrafos"]
    ext = original.suffix.lower()
    diagramado = ext in (".indd", ".idml")
    formatos = [f for f in ("doc", "docx", "pdf", "indd", "autor") if f in formatos and (f != "indd" or diagramado)]
    if not formatos:
        raise ValueError("Escolha pelo menos um formato.")
    base = "".join(c for c in r["nome"] if c not in '\\/:*?"<>|').strip() or "livro"
    aceitos = [a for a in r["achados"] if a["status"] == "aceito" and a["depois"] is not None]
    arquivos, falhas = [], []
    if "indd" in formatos or (diagramado and "pdf" in formatos):
        with tempfile.TemporaryDirectory() as tmp:
            indd, folha = Path(tmp) / "r.indd", Path(tmp) / "r.pdf"
            falhas = indesign.aplicar(original, pars, aceitos, indd, folha)
            for fmt, origem in (("indd", indd), ("pdf", folha)):
                if fmt in formatos:
                    alvo = _livre(pasta_saida, base, " - revisado." + fmt)
                    shutil.copyfile(origem, alvo)
                    arquivos.append(alvo)
    if "doc" in formatos or "docx" in formatos or ("pdf" in formatos and not diagramado):
        if ext == ".docx":
            docx = original.read_bytes()
        else:
            docx = palavra.criar([("# " if p["titulo"] else "") + p["texto"] for p in pars])
        dados, fora = palavra.gravar(docx, aceitos)
        falhas = falhas or fora
        if "docx" in formatos:
            alvo = _livre(pasta_saida, base, " - revisado.docx")
            alvo.write_bytes(dados)
            arquivos.append(alvo)
        if "doc" in formatos:
            alvo = _livre(pasta_saida, base, " - revisado.doc")
            with tempfile.TemporaryDirectory() as tmp:
                meio = Path(tmp) / "r.docx"
                meio.write_bytes(dados)
                converter_word(meio, alvo)
            arquivos.append(alvo)
        if "pdf" in formatos and not diagramado:
            alvo = _livre(pasta_saida, base, " - prova.pdf")
            if ext == ".pdf":
                pdf.anotar(original, pars, [a for a in r["achados"] if a["status"] in ("aceito", "duvida", "adiado", "aberto")], alvo)
            else:
                pdf.prova(pars, [a for a in aceitos if a not in fora], alvo)
            arquivos.append(alvo)
    if "autor" in formatos:
        alvo = _livre(pasta_saida, base, " - prova para o autor.pdf")
        prova_autor.gerar(r["nome"], pars, [a for a in r["achados"] if a["status"] in ("aceito", "duvida", "adiado", "aberto")],
                          r["instrucoes"], alvo)
        arquivos.append(alvo)
    falhou = {a["id"] for a in falhas}
    saida = io.StringIO()
    tabela = csv.writer(saida, delimiter=";", lineterminator="\n")
    tabela.writerow(["Parágrafo", "Família", "Apontamento", "Antes", "Depois", "Decisão"])
    # apóstrofo impede que a planilha execute texto do livro como fórmula
    limpa = lambda s: "'" + s if s[:1] in ("=", "+", "-", "@") else s
    for a in r["achados"]:
        status = "aceito, NÃO aplicado (conferir à mão)" if a["id"] in falhou else a["status"]
        tabela.writerow([a["par"] + 1, a["familia"], a["titulo"], limpa(a["antes"]), limpa(a["depois"] or ""), status])
    relatorio = _livre(pasta_saida, base, " - relatorio.csv")
    relatorio.write_text(saida.getvalue(), encoding="utf-8-sig")
    arquivos.append(relatorio)
    return {"arquivos": [str(a) for a in arquivos], "aplicadas": len(aceitos) - len(falhas), "falhas": len(falhas)}
