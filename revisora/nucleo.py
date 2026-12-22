"""Biblioteca de livros, decisões e exportação. Sem rede."""
import csv
import hashlib
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path

from . import palavra, regras

VAZIO = {"decisoes": {}, "ignorados": [], "dicionario": [], "desativadas": []}


def raiz_dados():
    return Path(os.environ.get("REVIBOOK_DADOS") or Path.home() / "Documents" / "REVIbook")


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


def importar(nome, dados):
    palavra.ler(dados)  # recusa arquivo inválido antes de criar a pasta
    ident = hashlib.sha256(dados).hexdigest()[:16]
    destino = raiz_dados() / "livros" / ident
    destino.mkdir(parents=True, exist_ok=True)
    if not (destino / "original.docx").exists():
        (destino / "original.docx").write_bytes(dados)
        _salvar(destino / "info.json", {"nome": nome, "criado": datetime.now().isoformat(timespec="seconds"), "total": 0, "resolvidos": 0})
    return ident


def listar():
    livros = [{"id": p.parent.name, **_ler_json(p, {})} for p in (raiz_dados() / "livros").glob("*/info.json")]
    return sorted(livros, key=lambda x: x["criado"], reverse=True)


def analisar(ident):
    d = pasta(ident)
    pars = palavra.ler((d / "original.docx").read_bytes())
    estado = {**VAZIO, **_ler_json(d / "estado.json", VAZIO)}
    achados, tipos = [], {}
    for a in regras.revisar(pars, estado["dicionario"]):
        tipo = tipos.setdefault(a["regra"], {"regra": a["regra"], "titulo": a["titulo"], "familia": a["familia"], "n": 0})
        tipo["n"] += 1
        if a["regra"] in estado["desativadas"]:
            continue
        local = f'{a["regra"]}|{a["antes"]}|{a["ini"]}|{a["par"]}|{pars[a["par"]]["texto"]}'
        a["id"] = hashlib.sha1(local.encode()).hexdigest()[:16]
        dec = estado["decisoes"].get(a["id"])
        ignorado = f'{a["regra"]}|{a["antes"].lower()}' in estado["ignorados"]
        a["status"] = dec["status"] if dec else ("ignorado" if ignorado else "aberto")
        if dec and dec.get("depois") is not None:
            a["depois"] = dec["depois"]
        achados.append(a)
    abertos = [a for a in achados if a["status"] == "aberto"]
    stats = regras.estatisticas(pars)
    peso = sum(2 if a["grupo"] == "correcao" else 1 for a in abertos)
    info = _ler_json(d / "info.json", {})
    info.update(total=len(achados), resolvidos=len(achados) - len(abertos))
    _salvar(d / "info.json", info)
    for t in tipos.values():
        t["ligada"] = t["regra"] not in estado["desativadas"]
    return {"id": ident, "nome": info["nome"], "paragrafos": pars, "achados": achados, "estatisticas": stats,
            "nota": max(0, 100 - round(peso * 100 / max(stats["Palavras"], 100))),
            "dicionario": estado["dicionario"], "regras": sorted(tipos.values(), key=lambda t: (t["familia"], t["titulo"]))}


def _mudar(ident, funcao):
    d = pasta(ident)
    estado = {**VAZIO, **_ler_json(d / "estado.json", VAZIO)}
    funcao(estado)
    _salvar(d / "estado.json", estado)
    return analisar(ident)


def decidir(ident, ids, status, depois=None):
    atual = {a["id"]: a for a in analisar(ident)["achados"]}

    def mudar(e):
        for i in ids:
            a = atual.get(i)
            if not a:
                continue
            chave = f'{a["regra"]}|{a["antes"].lower()}'
            if status == "ignorado":
                e["ignorados"].append(chave)
            elif status == "aberto":
                e["decisoes"].pop(i, None)
                e["ignorados"] = [c for c in e["ignorados"] if c != chave]
            else:
                e["decisoes"][i] = {"status": status, "depois": depois}

    return _mudar(ident, mudar)


def dicionario(ident, termo, incluir):
    def mudar(e):
        e["dicionario"] = [t for t in e["dicionario"] if t.lower() != termo.lower()] + ([termo] if incluir else [])

    return _mudar(ident, mudar)


def regra(ident, nome, ligada):
    def mudar(e):
        e["desativadas"] = [r for r in e["desativadas"] if r != nome] + ([] if ligada else [nome])

    return _mudar(ident, mudar)


def exportar(ident, destino):
    """Grava o Word revisado em `destino` e o relatório ao lado."""
    d = pasta(ident)
    destino = Path(destino).with_suffix(".docx")
    if destino.resolve().is_relative_to((raiz_dados() / "livros").resolve()):
        raise ValueError("Escolha outra pasta: esta guarda os originais.")
    r = analisar(ident)
    aceitos = [a for a in r["achados"] if a["status"] == "aceito" and a["depois"] is not None]
    dados, falhas = palavra.gravar((d / "original.docx").read_bytes(), aceitos)
    falhou = {a["id"] for a in falhas}
    saida = io.StringIO()
    tabela = csv.writer(saida, delimiter=";", lineterminator="\n")
    tabela.writerow(["Parágrafo", "Família", "Apontamento", "Antes", "Depois", "Decisão"])
    # apóstrofo impede que a planilha execute texto do livro como fórmula
    limpa = lambda s: "'" + s if s[:1] in ("=", "+", "-", "@") else s
    for a in r["achados"]:
        status = "aceito, NÃO aplicado (conferir à mão)" if a["id"] in falhou else a["status"]
        tabela.writerow([a["par"] + 1, a["familia"], a["titulo"], limpa(a["antes"]), limpa(a["depois"] or ""), status])
    relatorio = destino.with_name(destino.stem + " - relatorio.csv")
    destino.write_bytes(dados)
    relatorio.write_text(saida.getvalue(), encoding="utf-8-sig")
    return {"word": str(destino), "relatorio": str(relatorio), "aplicadas": len(aceitos) - len(falhas), "falhas": len(falhas)}
