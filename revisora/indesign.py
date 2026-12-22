"""INDD e IDML pelo InDesign deste computador. Trabalha sempre numa cópia; o original nunca muda."""
import json
import tempfile
from pathlib import Path
from urllib.parse import unquote

from .windows import aspas, powershell

COMUM = r"""
var antes = app.scriptPreferences.userInteractionLevel;
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var d = null;
function naMestra(st) {
  try {
    var o = st.textContainers[0];
    while (o && o.constructor.name != "Document") {
      if (o.constructor.name == "MasterSpread") return true;
      if (o.constructor.name == "Spread") return false;
      o = o.parent;
    }
  } catch (e) {}
  return false;
}
function gravar(caminho, texto) {
  var f = new File(caminho); f.encoding = "UTF-8"; f.open("w"); f.write(texto); f.close();
}
function semFim(t) { return String(t).replace(/\r$/, ""); }
"""

LER = r"""
try {
  d = app.open(File(DADOS.origem), false);
  var saida = [];
  for (var i = 0; i < d.stories.length; i++) {
    var st = d.stories[i];
    if (naMestra(st)) continue;
    var textos = st.paragraphs.everyItem();
    for (var j = 0; j < st.paragraphs.length; j++) {
      var p = st.paragraphs[j];
      saida.push(i + "\t" + j + "\t" + encodeURIComponent(p.appliedParagraphStyle.name) + "\t" + encodeURIComponent(semFim(p.contents)));
    }
  }
  gravar(DADOS.saida, saida.join("\n"));
} finally {
  if (d !== null) d.close(SaveOptions.NO);
  app.scriptPreferences.userInteractionLevel = antes;
}
"""

APLICAR = r"""
try {
  d = app.open(File(DADOS.origem), false);
  var falhas = [];
  for (var k = 0; k < DADOS.trocas.length; k++) {
    var t = DADOS.trocas[k];
    var p = d.stories[t.s].paragraphs[t.p];
    if (semFim(p.contents).substring(t.ini, t.fim) !== t.antes) { falhas.push(k); continue; }
    p.characters.itemByRange(t.ini, t.fim - 1).contents = t.depois;
  }
  d.save(File(DADOS.indd));
  d.exportFile(ExportFormat.PDF_TYPE, File(DADOS.pdf), false);
  gravar(DADOS.saida, falhas.join(","));
} finally {
  if (d !== null) d.close(SaveOptions.NO);
  app.scriptPreferences.userInteractionLevel = antes;
}
"""


def _rodar(corpo, dados):
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / "saida.txt"
        script = Path(tmp) / "revibrasil.jsx"
        dados = {**dados, "saida": saida.as_posix()}
        script.write_text(f"var DADOS = {json.dumps(dados)};\n{COMUM}{corpo}", encoding="utf-8-sig")
        powershell("$app=New-Object -ComObject InDesign.Application;"
                   "[void]$app.GetType().InvokeMember('DoScript',[Reflection.BindingFlags]::InvokeMethod,$null,$app,"
                   f"@({aspas(script)},[int]1246973031))")
        if not saida.exists():
            raise RuntimeError("O InDesign não respondeu. Abra o InDesign, feche avisos e tente de novo.")
        return saida.read_text(encoding="utf-8-sig")


def ler(caminho):
    pars = []
    for linha in _rodar(LER, {"origem": Path(caminho).as_posix()}).split("\n"):
        campos = linha.strip("\r").split("\t")
        if len(campos) != 4:
            continue
        estilo = unquote(campos[2]).lower()
        titulo = any(k in estilo for k in ("título", "titulo", "capítulo", "capitulo", "heading", "title"))
        pars.append({"texto": unquote(campos[3]), "titulo": titulo, "historia": int(campos[0]), "indice": int(campos[1])})
    if not any(p["texto"].strip() for p in pars):
        raise ValueError("Não encontrei texto neste arquivo do InDesign.")
    return pars


def aplicar(original, pars, achados, indd, pdf):
    """Grava um INDD novo e o PDF dele. Devolve os apontamentos que não puderam ser aplicados."""
    ordenados, limite = [], {}
    for a in sorted(achados, key=lambda a: (a["par"], -a["ini"])):
        if a["fim"] <= limite.get(a["par"], 10 ** 9):
            ordenados.append(a)
            limite[a["par"]] = a["ini"]
    fora = [a for a in achados if a not in ordenados]
    trocas = [dict(s=pars[a["par"]]["historia"], p=pars[a["par"]]["indice"], ini=a["ini"], fim=a["fim"],
                   antes=a["antes"], depois=a["depois"]) for a in ordenados]
    resposta = _rodar(APLICAR, {"origem": Path(original).as_posix(), "trocas": trocas,
                                "indd": Path(indd).as_posix(), "pdf": Path(pdf).as_posix()}).strip()
    return fora + [ordenados[int(k)] for k in resposta.split(",") if k]
