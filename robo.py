"""Robô: revisa todos os livros de uma pasta e salva o resultado em `revisados`.

Uso: python robo.py "C:\\pasta\\com\\os\\livros" [doc docx pdf indd]
Aplica sozinho só as correções de certeza objetiva, como alterações marcadas (dá para recusar no Word).
Todo o resto vai listado no relatório, sem mexer no texto.
"""
import sys
from pathlib import Path

from revisora import nucleo


def revisar_pasta(pasta, formatos=("doc",)):
    pasta = Path(pasta)
    saida = pasta / "revisados"
    saida.mkdir(exist_ok=True)
    livros = sorted(a for a in pasta.iterdir() if a.suffix.lower() in nucleo.FORMATOS and not a.name.startswith("~$"))
    falharam = 0
    for arq in livros:
        try:
            ident = nucleo.importar(arq.stem, arq.read_bytes(), arq.suffix)
            r = nucleo.analisar(ident)
            certas = [a["id"] for a in r["achados"]
                      if a["status"] == "aberto" and a["certeza"] == "objetivo" and a["grupo"] == "correcao" and a["depois"] is not None]
            if certas:
                nucleo.decidir(ident, certas, "aceito")
            e = nucleo.exportar(ident, saida, formatos)
            print(f"{arq.name}: {len(r['achados'])} apontamentos, {e['aplicadas']} correções marcadas, {e['falhas']} não aplicadas")
        except Exception as erro:  # um arquivo com problema não para os outros
            falharam += 1
            print(f"{arq.name}: não revisado ({erro})")
    print(f"{len(livros) - falharam} de {len(livros)} revisados. Resultados em {saida}")
    return 1 if falharam else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(revisar_pasta(sys.argv[1], sys.argv[2:] or ("doc",)))
