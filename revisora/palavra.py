"""Lê e grava .docx sem mexer no que não foi aceito. Só biblioteca padrão."""
import io
import zipfile
from datetime import datetime, timezone
from xml.dom import minidom
from xml.sax.saxutils import escape

DOC = "word/document.xml"
LIMITE_XML = 80 * 1024 * 1024


def _abrir(dados):
    z = zipfile.ZipFile(io.BytesIO(dados))
    if z.getinfo(DOC).file_size > LIMITE_XML:
        raise ValueError("Documento grande demais.")
    xml = z.read(DOC)
    if b"<!DOCTYPE" in xml:
        raise ValueError("Documento Word inválido.")
    return z, minidom.parseString(xml)


def _segmentos(p):
    """[(no, inicio, fim, texto)] do parágrafo, sem entrar em parágrafos internos."""
    achados, pos = [], 0

    def andar(no):
        nonlocal pos
        for f in no.childNodes:
            if f.nodeType != f.ELEMENT_NODE or f.tagName in ("w:p", "w:del", "w:pPr", "w:rPr"):
                continue
            texto = None
            if f.tagName == "w:t":
                texto = "".join(c.data for c in f.childNodes if c.nodeType in (c.TEXT_NODE, c.CDATA_SECTION_NODE))
            elif f.parentNode.tagName == "w:r" and f.tagName == "w:tab":
                texto = "\t"
            elif f.parentNode.tagName == "w:r" and f.tagName in ("w:br", "w:cr"):
                texto = "\n"
            if texto is None:
                andar(f)
            else:
                achados.append((f, pos, pos + len(texto), texto))
                pos += len(texto)

    andar(p)
    return achados


def _texto(p):
    return "".join(s[3] for s in _segmentos(p))


def _estilo(p):
    for e in p.getElementsByTagName("w:pStyle"):
        if e.parentNode.parentNode is p:
            return e.getAttribute("w:val")
    return ""


def ler(dados):
    _, dom = _abrir(dados)
    saida = []
    for p in dom.getElementsByTagName("w:p"):
        estilo = _estilo(p).lower()
        titulo = estilo.startswith(("heading", "ttulo", "título", "titulo", "title"))
        saida.append({"texto": _texto(p), "titulo": titulo})
    return saida


def _definir(dom, no, texto):
    while no.firstChild:
        no.removeChild(no.firstChild)
    no.appendChild(dom.createTextNode(texto))
    no.setAttribute("xml:space", "preserve")


def _novo_run(dom, modelo):
    run = dom.createElement("w:r")
    for f in modelo.childNodes:
        if f.nodeType == f.ELEMENT_NODE and f.tagName == "w:rPr":
            run.appendChild(f.cloneNode(True))
    return run


def _cortar(dom, p, pos):
    """Divide o run para existir uma fronteira exatamente em pos."""
    for no, ini, fim, texto in _segmentos(p):
        if ini <= pos < fim:
            run = no.parentNode
            anteriores = [f for f in run.childNodes if f.nodeType == f.ELEMENT_NODE and f.tagName != "w:rPr"]
            if pos == ini and anteriores[0] is no:
                return
            novo = _novo_run(dom, run)
            if pos > ini:
                resto = dom.createElement("w:t")
                _definir(dom, resto, texto[pos - ini:])
                _definir(dom, no, texto[:pos - ini])
                novo.appendChild(resto)
                mover = no.nextSibling
            else:
                mover = no
            while mover:
                prox = mover.nextSibling
                novo.appendChild(mover)
                mover = prox
            run.parentNode.insertBefore(novo, run.nextSibling)
            return


def _trocar(dom, p, ini, fim, novo_texto, ident, data):
    _cortar(dom, p, ini)
    _cortar(dom, p, fim)
    runs = []
    for no, a, b, _ in _segmentos(p):
        if a >= ini and b <= fim:
            if no.tagName != "w:t" or no.parentNode.tagName != "w:r":
                return False
            if no.parentNode not in runs:
                runs.append(no.parentNode)
    if not runs:
        return False

    def marca(nome, n):
        e = dom.createElement(nome)
        e.setAttribute("w:id", str(n))
        e.setAttribute("w:author", "REVIbrasil")
        e.setAttribute("w:date", data)
        return e

    insercao = marca("w:ins", ident + 1)
    run = _novo_run(dom, runs[0])
    t = dom.createElement("w:t")
    _definir(dom, t, novo_texto)
    run.appendChild(t)
    insercao.appendChild(run)
    runs[-1].parentNode.insertBefore(insercao, runs[-1].nextSibling)

    for i, r in enumerate(runs):
        apagado = marca("w:del", ident + 2 + i)
        r.parentNode.insertBefore(apagado, r)
        apagado.appendChild(r)
        for t in list(r.getElementsByTagName("w:t")):
            d = dom.createElement("w:delText")
            d.setAttribute("xml:space", "preserve")
            while t.firstChild:
                d.appendChild(t.firstChild)
            r.replaceChild(d, t)
    return True


def gravar(dados, trocas):
    """trocas: [{par, ini, fim, depois}]. Devolve (bytes, nao_aplicadas)."""
    z, dom = _abrir(dados)
    pars = list(dom.getElementsByTagName("w:p"))
    originais = [_texto(p) for p in pars]
    data = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    falhas, ident = [], 900000
    esperado = list(originais)
    limite = {}
    for tr in sorted(trocas, key=lambda x: (x["par"], -x["ini"])):
        i, ini, fim = tr["par"], tr["ini"], tr["fim"]
        if fim > limite.get(i, 10 ** 9) or not _trocar(dom, pars[i], ini, fim, tr["depois"], ident, data):
            falhas.append(tr)
            continue
        limite[i] = ini
        ident += 1000
        esperado[i] = esperado[i][:ini] + tr["depois"] + esperado[i][fim:]
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as novo:
        for info in z.infolist():
            novo.writestr(info, dom.toxml(encoding="UTF-8") if info.filename == DOC else z.read(info))
    resultado = saida.getvalue()
    # Conferência: o arquivo gerado tem que ter exatamente o texto esperado.
    if [p["texto"] for p in ler(resultado)] != esperado:
        raise ValueError("A conferência do Word falhou. Nada foi exportado.")
    return resultado, falhas


def criar(paragrafos):
    """Cria um .docx simples (texto colado e texto de prova). Linhas com '# ' viram título."""
    corpo = ""
    for p in paragrafos:
        estilo = ""
        if p.startswith("# "):
            p, estilo = p[2:], '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
        corpo += f'<w:p>{estilo}<w:r><w:t xml:space="preserve">{escape(p)}</w:t></w:r></w:p>'
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    partes = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        DOC: f'<w:document xmlns:w="{w}"><w:body>{corpo}</w:body></w:document>',
    }
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, xml in partes.items():
            z.writestr(nome, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + xml)
    return saida.getvalue()
