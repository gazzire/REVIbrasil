"""Gera dist/REVIbrasil.exe e usa a pasta motor/ ao lado (precisa de pywebview e pyinstaller)."""
import struct
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent


def icone(destino, n=64):
    """Desenha um livro aberto num quadrado verde e grava como .ico."""
    linhas = []
    for y in range(n - 1, -1, -1):  # BMP grava de baixo para cima
        for x in range(n):
            u, v = x / n, y / n
            curva = abs(abs(u - .5) - .14) * .2
            livro = .2 <= u <= .8 and .3 + curva <= v <= .7 + curva and abs(u - .5) > .018
            canto = min(u, 1 - u) < .2 and min(v, 1 - v) < .2 and (min(u, 1 - u) - .2) ** 2 + (min(v, 1 - v) - .2) ** 2 > .04
            r, g, b, a = (255, 255, 255, 255) if livro else (31, 111, 92, 0 if canto else 255)
            linhas.append(bytes((b, g, r, a)))
    bmp = struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, 0, 0, 0, 0, 0) + b"".join(linhas) + bytes(((n + 31) // 32) * 4 * n)
    destino.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, n, n, 0, 0, 1, 32, len(bmp), 22) + bmp)


if __name__ == "__main__":
    ico = AQUI / "revibrasil.ico"
    icone(ico)
    sys.exit(subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
                             "--name", "REVIbrasil", *[x for m in ("pymupdf.layout", "pymupdf4llm", "onnxruntime", "numpy", "networkx") for x in ("--exclude-module", m)], "--icon", str(ico), "--add-data", f"{AQUI / 'tela.html'};.", "--add-data", f"{AQUI / 'TERMOS-DE-USO.md'};.",
                             "--add-data", f"{AQUI / 'PRIVACIDADE.md'};.",
                             str(AQUI / "app.py")], cwd=AQUI).returncode)
