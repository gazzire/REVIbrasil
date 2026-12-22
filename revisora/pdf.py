"""PDF: entrada (com OCR do Windows para página escaneada) e saída."""
import collections
import html
import re
import tempfile
from pathlib import Path

import pymupdf

from .windows import aspas, powershell

OCR = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$gen=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Aguardar($op,$tipo){$t=$gen.MakeGenericMethod($tipo).Invoke($null,@($op));$t.Wait(-1)|Out-Null;$t.Result}
$motor=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('pt-BR'))
if(-not $motor){throw 'O Windows nao tem o OCR em portugues instalado (Configuracoes, Idioma, Portugues).'}
foreach($f in Get-ChildItem -LiteralPath PASTA -Filter *.png|Sort-Object Name){
 $arq=Aguardar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
 $fluxo=Aguardar ($arq.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
 $dec=Aguardar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($fluxo)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $bmp=Aguardar ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $res=Aguardar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
 '@@PAGINA ' + $f.BaseName
 foreach($l in $res.Lines){
  $w=$l.Words
  $x0=($w|%{$_.BoundingRect.X}|Measure-Object -Minimum).Minimum
  $y0=($w|%{$_.BoundingRect.Y}|Measure-Object -Minimum).Minimum
  $y1=($w|%{$_.BoundingRect.Y+$_.BoundingRect.Height}|Measure-Object -Maximum).Maximum
  "{0}|{1}|{2}|{3}" -f [int]$x0,[int]$y0,[int]$y1,$l.Text
 }
 $fluxo.Dispose()
}
"""
ESCALA = 3.0


def _ocr(doc, numeros):
    """{pagina: [linha]} para as páginas sem texto."""
    with tempfile.TemporaryDirectory() as tmp:
        for i in numeros:
            doc[i].get_pixmap(matrix=pymupdf.Matrix(ESCALA, ESCALA)).save(str(Path(tmp) / f"{i:05d}.png"))
        saida = powershell(OCR.replace("PASTA", aspas(tmp)), limite=60 + 20 * len(numeros))
    paginas, atual = collections.defaultdict(list), None
    for linha in saida.splitlines():
        if linha.startswith("@@PAGINA "):
            atual = int(linha.split()[1])
        elif atual is not None and linha.count("|") >= 3:
            x0, y0, y1, texto = linha.split("|", 3)
            x0, y0, y1 = (int(v) / ESCALA for v in (x0, y0, y1))
            paginas[atual].append(dict(texto=texto.strip(), x0=x0, y0=y0, y1=y1, tam=0, pagina=atual))
    return paginas


def ler(caminho):
    """[{texto, titulo, pagina, caixa, ocr}]"""
    try:
        # lido da memória: um PDF quebrado não deixa o arquivo preso
        aberto = pymupdf.open(stream=Path(caminho).read_bytes(), filetype="pdf")
    except Exception:
        raise ValueError("Não consegui abrir este PDF. Ele pode estar danificado.")
    with aberto as doc:
        if doc.needs_pass:
            raise ValueError("Este PDF está protegido por senha.")
        paginas, vazias = [], []
        for i, pg in enumerate(doc):
            linhas = []
            for b in pg.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    texto = "".join(s["text"] for s in l["spans"]).strip()
                    if texto:
                        x0, y0, x1, y1 = l["bbox"]
                        linhas.append(dict(texto=texto, x0=x0, y0=y0, y1=y1, tam=max(s["size"] for s in l["spans"]), pagina=i))
            if not linhas and pg.get_images():
                vazias.append(i)
            paginas.append(linhas)
        # capa em imagem de um livro que tem texto: a leitura de letras desenhadas só gera lixo
        if 0 in vazias and any(paginas):
            vazias.remove(0)
        lidas = _ocr(doc, vazias) if vazias else {}
        for i in vazias:
            paginas[i] = lidas.get(i, [])
        altura = [pg.rect.height for pg in doc]

    # cabeçalho, rodapé e número de página
    borda = lambda l: l["y0"] < altura[l["pagina"]] * .09 or l["y1"] > altura[l["pagina"]] * .91
    chave = lambda l: re.sub(r"\d+", "#", l["texto"])
    repetidas = collections.Counter(chave(l) for p in paginas for l in p if borda(l))
    limite = max(3, len(paginas) * .3)
    linhas = [l for p in paginas for l in p
              if not (borda(l) and (repetidas[chave(l)] >= limite or re.fullmatch(r"\d{1,4}", l["texto"])))]
    if not linhas:
        raise ValueError("Não encontrei texto neste PDF.")

    tamanhos = collections.Counter()
    for l in linhas:
        tamanhos[round(l["tam"], 1)] += len(l["texto"])
    corpo = tamanhos.most_common(1)[0][0]
    margem = collections.defaultdict(lambda: 1e9)
    for l in linhas:
        margem[l["pagina"]] = min(margem[l["pagina"]], l["x0"])

    pars, atual, anterior = [], None, None
    for l in linhas:
        titulo = l["tam"] > corpo + 1.2
        novo = atual is None or titulo != atual["titulo"]
        if not novo:
            recuo = l["x0"] - margem[l["pagina"]] > 8
            espaco = l["pagina"] == anterior["pagina"] and l["y0"] - anterior["y1"] > (l["y1"] - l["y0"]) * .7
            dialogo = l["texto"].startswith(("—", "–"))
            fim = atual["texto"].rstrip().endswith((".", "!", "?", "…", ":", '"', "”"))
            novo = espaco or dialogo or (recuo and fim)
        if novo:
            atual = dict(texto=l["texto"], titulo=titulo, pagina=l["pagina"], ocr=l["tam"] == 0,
                         caixas=[[l["pagina"], l["y0"], l["y1"]]])
            pars.append(atual)
        else:
            t = atual["texto"]
            if t.endswith(("\xad", "-")) and l["texto"][:1].islower():
                # hífen de fim de linha: só o suave é retirado; o outro pode ser do autor
                atual["texto"] = t[:-1] + l["texto"] if t.endswith("\xad") else t + l["texto"]
            else:
                atual["texto"] = t + " " + l["texto"]
            atual["caixas"].append([l["pagina"], l["y0"], l["y1"]])
        anterior = l
    return pars


def anotar(original, pars, achados, destino):
    """Cópia do PDF original com marcações e o motivo em cada uma. Devolve quantas não achou."""
    soltas = 0
    with pymupdf.open(original) as doc:
        for a in achados:
            trecho = a["antes"].strip()
            marcado = False
            for pagina, y0, y1 in pars[a["par"]].get("caixas", []):
                if not trecho:
                    break
                pg = doc[pagina]
                areas = pg.search_for(trecho, clip=pymupdf.Rect(0, y0 - 1, pg.rect.width, y1 + 1))
                if areas:
                    nota = pg.add_highlight_annot(areas[0])
                    troca = "" if a["depois"] is None else f'"{a["antes"]}" → "{a["depois"]}"\n'
                    nota.set_info(title="REVIbrasil", content=f'{a["titulo"]}\n{troca}{a["explicacao"]}')
                    nota.update()
                    marcado = True
                    break
            if not marcado:
                soltas += 1
        doc.save(destino, garbage=3, deflate=True)
    return soltas


def prova(pars, achados, destino):
    """PDF de prova de revisão: texto com o que saiu riscado e o que entrou em verde."""
    por_par = collections.defaultdict(list)
    for a in achados:
        por_par[a["par"]].append(a)
    partes = []
    for i, p in enumerate(pars):
        texto, pos, pedacos = p["texto"], 0, []
        for a in sorted(por_par[i], key=lambda a: a["ini"]):
            if a["ini"] < pos:
                continue
            pedacos.append(html.escape(texto[pos:a["ini"]]))
            pedacos.append(f'<s style="color:#c2412f">{html.escape(a["antes"])}</s><span style="color:#1f6f5c">{html.escape(a["depois"])}</span>')
            pos = a["fim"]
        pedacos.append(html.escape(texto[pos:]))
        tag = "h2" if p["titulo"] else "p"
        partes.append(f"<{tag}>{''.join(pedacos)}</{tag}>")
    story = pymupdf.Story("".join(partes), user_css="body{font-family:serif;font-size:11.5pt;line-height:1.5}")
    folha = pymupdf.paper_rect("a5")
    escritor = pymupdf.DocumentWriter(str(destino))
    mais = 1
    while mais:
        dev = escritor.begin_page(folha)
        mais, _ = story.place(folha + (45, 45, -45, -45))
        story.draw(dev)
        escritor.end_page()
    escritor.close()
