"""Prova para o autor: texto com sinais de revisão na própria página e a emenda na margem.

São sinais de uso corrente na revisão. Antes de usar como prova normalizada, confira com a ABNT NBR 6025.
Para trocar um sinal, mude aqui.
"""
import os
import re

import pymupdf

SUPRIMIR = "∂"  # sinal de supressão
DUVIDA = "?"
LARGURA, ALTURA = pymupdf.paper_size("a4")
ESQ, COLUNA, MARGEM_X, MARGEM_L = 50, 325, 395, 165
TOPO, BASE = 60, ALTURA - 60
CORPO, ENTRE, NOTA, ENTRE_NOTA = 11.5, 22, 8.5, 10.5
VERMELHO, PRETO, CINZA = (.75, .15, .1), (0, 0, 0), (.45, .45, .45)
AZUL = (.1, .3, .65)  # edição: sugestão, não é erro


def _fonte():
    """Times do Windows (tem travessão e aspas curvas)."""
    arquivo = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "times.ttf")
    return pymupdf.Font(fontfile=arquivo) if os.path.exists(arquivo) else pymupdf.Font("tiro")


def _quebrar(fonte, texto, tamanho, largura):
    """Linhas como (início, fim) no texto."""
    linhas, ini, fim = [], 0, 0
    for m in re.finditer(r"\S+", texto):
        if fim > ini and fonte.text_length(texto[ini:m.end()], tamanho) > largura:
            linhas.append((ini, fim))
            ini = m.start()
        fim = m.end()
    linhas.append((ini, fim))
    return linhas


class _Folhas:
    def __init__(self, fonte):
        self.doc, self.fonte = pymupdf.open(), fonte
        self.nova()

    def nova(self):
        self.pg = self.doc.new_page(width=LARGURA, height=ALTURA)
        self.y = self.y_margem = TOPO

    def escrever(self, x, y, texto, tamanho, cor=PRETO):
        t = pymupdf.TextWriter(self.pg.rect, color=cor)
        t.append((x, y), texto, font=self.fonte, fontsize=tamanho)
        t.write_text(self.pg)

    def bloco(self, texto, tamanho=CORPO, cor=PRETO, largura=COLUNA + MARGEM_L):
        for paragrafo in texto.split("\n"):
            for ini, fim in _quebrar(self.fonte, paragrafo, tamanho, largura):
                if self.y > BASE:
                    self.nova()
                self.escrever(ESQ, self.y, paragrafo[ini:fim], tamanho, cor)
                self.y += tamanho * 1.4

    def risco(self, x0, y0, x1, y1, cor=VERMELHO):
        self.pg.draw_line((x0, y0), (x1, y1), color=cor, width=.9)


def _emenda(a, texto):
    """(tipo, texto da margem) conforme o que muda."""
    if a["depois"] is None:
        return "duvida", f"{DUVIDA}  {a['titulo']}: {a['explicacao']}"
    antes, depois = a["antes"], a["depois"]
    if not depois.strip():
        return "suprimir", f"{SUPRIMIR}  (suprimir)  {a['titulo']}"
    if depois.startswith(antes):
        return "incluir", f"∧  incluir “{depois[len(antes):]}”  {a['titulo']}"
    return "trocar", f"{depois.strip()} /  {a['titulo']}"


def gerar(nome, pars, achados, instrucoes, destino):
    fonte = _fonte()
    f = _Folhas(fonte)
    f.bloco(f"{nome}\nProva de revisão para o autor", 15)
    f.y += 10
    if instrucoes.strip():
        f.bloco("Instruções do revisor:", 11)
        f.bloco(instrucoes.strip(), 11)
        f.y += 10
    f.bloco(f"VERMELHO = correção (está errado). AZUL = edição (sugestão; o autor decide).\n"
            f"Como ler: traço sobre o trecho = trocar pelo que está na margem, antes da barra ( / ); "
            f"{SUPRIMIR} = suprimir; ∧ = incluir; {DUVIDA} = dúvida ou sugestão, sem troca.\n"
            "Em cada número da margem, marque S (aceito) ou N (não aceito). Sinais de uso corrente; conferir com a ABNT NBR 6025.", 10, CINZA)
    f.y += 18
    f.y_margem = f.y

    por_par = {}
    for a in achados:
        por_par.setdefault(a["par"], []).append(a)
    numero = 0
    for i, p in enumerate(pars):
        texto = p["texto"].replace("\n", " ").replace("\t", " ")
        if not texto.strip():
            continue
        tamanho = 14 if p["titulo"] else CORPO
        marcas = sorted(por_par.get(i, []), key=lambda a: a["ini"])
        for ini, fim in _quebrar(fonte, texto, tamanho, COLUNA):
            daqui = [a for a in marcas if ini <= a["ini"] <= fim]
            notas = []
            for a in daqui:
                tipo, dito = _emenda(a, texto)
                linhas = _quebrar(fonte, dito, NOTA, MARGEM_L - 22)
                notas.append((a, tipo, [dito[x:y] for x, y in linhas]))
            altura = sum(len(n[2]) * ENTRE_NOTA + 14 for n in notas)
            if f.y > BASE or max(f.y, f.y_margem) + altura > BASE + ENTRE:
                f.nova()
            f.escrever(ESQ, f.y, texto[ini:fim], tamanho)
            x_de = lambda pos: ESQ + fonte.text_length(texto[ini:max(ini, min(pos, fim))], tamanho)
            y_nota = max(f.y, f.y_margem)
            for a, tipo, linhas in notas:
                numero += 1
                cor = VERMELHO if a["grupo"] == "correcao" else AZUL
                x0, x1 = x_de(a["ini"]), max(x_de(a["fim"]), x_de(a["ini"]) + 3)
                meio = f.y - tamanho * .3
                if tipo in ("trocar", "suprimir"):
                    f.risco(x0, meio, x1, meio, cor)
                elif tipo == "incluir":
                    f.risco(x1 - 3, f.y + 6, x1, f.y + 1, cor)
                    f.risco(x1, f.y + 1, x1 + 3, f.y + 6, cor)
                else:
                    f.pg.draw_line((x0, f.y + 3), (x1, f.y + 3), color=cor, width=.7, dashes="[2 2] 0")
                f.escrever(x1 + .5, f.y - tamanho * .8, str(numero), 6.5, cor)
                f.escrever(MARGEM_X, y_nota, str(numero), NOTA, cor)
                for linha in linhas:
                    f.escrever(MARGEM_X + 18, y_nota, linha, NOTA, cor)
                    y_nota += ENTRE_NOTA
                f.escrever(MARGEM_X + 18, y_nota, "S [   ]    N [   ]", NOTA, CINZA)
                y_nota += 14
            f.y_margem = y_nota if notas else f.y_margem
            f.y += ENTRE
        f.y += 6
    for n, pg in enumerate(f.doc, 1):
        t = pymupdf.TextWriter(pg.rect, color=CINZA)
        t.append((LARGURA / 2 - 10, ALTURA - 30), str(n), font=fonte, fontsize=9)
        t.write_text(pg)
    f.doc.subset_fonts()
    f.doc.save(destino, garbage=3, deflate=True)
    f.doc.close()
    return numero
