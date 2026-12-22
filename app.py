"""REVIbrasil: aplicativo de janela. Sem servidor e sem internet."""
import os
import subprocess
import sys
from pathlib import Path

import webview

from revisora import maquina, nucleo, palavra

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))


def seguro(funcao):
    def envelope(*args):
        try:
            return funcao(*args)
        except Exception as e:  # o motivo aparece na tela
            return {"erro": str(e) or type(e).__name__}

    envelope.__name__ = funcao.__name__
    return envelope


class Api:
    def __init__(self):
        self._janela = None
        self._exportado = None

    @seguro
    def livros(self):
        return nucleo.listar()

    @seguro
    def abrir_arquivo(self):
        escolha = self._janela.create_file_dialog(webview.FileDialog.OPEN, file_types=("Livros (*.doc;*.docx;*.pdf;*.indd;*.idml)", "Todos os arquivos (*.*)"))
        if not escolha:
            return None
        arq = Path(escolha[0])
        return nucleo.analisar(nucleo.importar(arq.stem, arq.read_bytes(), arq.suffix))

    @seguro
    def colar(self, titulo, texto):
        if not texto.strip():
            raise ValueError("Cole algum texto primeiro.")
        return nucleo.analisar(nucleo.importar(titulo.strip() or "Texto colado", palavra.criar(texto.splitlines())))

    @seguro
    def livro(self, ident):
        return nucleo.analisar(ident)

    @seguro
    def decidir(self, ident, ids, status, depois=None):
        return nucleo.decidir(ident, ids, status, depois)

    @seguro
    def dicionario(self, ident, termo, incluir):
        return nucleo.dicionario(ident, termo, incluir)

    @seguro
    def regra(self, ident, nome, ligada):
        return nucleo.regra(ident, nome, ligada)

    @seguro
    def termos(self):
        textos = [(BASE / n).read_text(encoding="utf-8") for n in ("TERMOS-DE-USO.md", "PRIVACIDADE.md")]
        return {"aceito": nucleo.aceitou_termos(), "texto": "\n\n".join(textos).replace("**", "").replace("#", "")}

    @seguro
    def aceitar_termos(self):
        nucleo.aceitar_termos()
        return True

    @seguro
    def sair(self):
        self._janela.destroy()

    @seguro
    def excluir(self, ident):
        nucleo.excluir(ident)
        return True

    @seguro
    def aprendizado(self):
        return nucleo.aprendizado()

    @seguro
    def esquecer(self, chave):
        return nucleo.esquecer(chave)

    @seguro
    def instrucoes(self, ident, texto):
        return nucleo.instrucoes(ident, texto)

    @seguro
    def ia_situacao(self):
        return maquina.situacao()

    @seguro
    def ia_instalar(self):
        maquina.instalar()
        return True

    @seguro
    def ia_andamento(self):
        return maquina.andamento

    @seguro
    def ia_paragrafo(self, ident, par):
        nucleo.revisar_ia(ident, int(par))
        return True

    @seguro
    def a_humanizar(self, ident):
        return nucleo.a_humanizar(ident)

    @seguro
    def humanizar(self, ident, par):
        return nucleo.humanizar(ident, int(par))

    @seguro
    def paga_situacao(self):
        return nucleo.conta().situacao()

    @seguro
    def paga_salvar(self, servico, chave, modelo, limite):
        return nucleo.conta().configurar(servico, chave, modelo, limite)

    @seguro
    def paga_remover(self):
        return nucleo.conta().remover()

    @seguro
    def paga_previa(self, ident, par):
        return nucleo.previa_nuvem(ident, int(par))

    @seguro
    def paga_enviar(self, ident, par):
        return nucleo.revisar_nuvem(ident, int(par))

    @seguro
    def exportar(self, ident, formatos):
        escolha = self._janela.create_file_dialog(webview.FileDialog.FOLDER)
        if not escolha:
            return None
        self._exportado = nucleo.exportar(ident, escolha if isinstance(escolha, str) else escolha[0], formatos)
        return self._exportado

    @seguro
    def mostrar_exportado(self):
        if self._exportado:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self._exportado["arquivos"][0])])


def autoteste(janela, saida):
    """Abre escondido, revisa um texto e confere a tela. Usado para testar o .exe."""
    import time

    try:
        janela.events.loaded.wait(30)
        js = "typeof livro!=='undefined' && window.pywebview && !!pywebview.api.colar"
        for _ in range(100):
            if janela.evaluate_js(js):
                break
            time.sleep(0.2)
        janela.evaluate_js("pywebview.api.colar('Teste','A idéia do do autor.').then(mostrar)")
        for _ in range(600):  # o corretor demora a ligar na primeira vez
            n = janela.evaluate_js("document.querySelectorAll('#lista .linha').length")
            if n:
                break
            time.sleep(0.2)
        corretor = janela.evaluate_js("!!(livro && livro.motor)")
        time.sleep(5)  # espera a tela de entrada sair
        termos = janela.evaluate_js("document.querySelector('#dlgTermos').open && document.querySelector('#textoTermos').textContent.length > 1000")
        import anthropic  # confere que a biblioteca foi junto no programa
        sdk = bool(anthropic.Anthropic(api_key="teste"))
        Path(saida).write_text(f"cartoes={n} corretor={corretor} termos={termos} sdk={sdk}", encoding="utf-8")
    except Exception as e:
        Path(saida).write_text(f"erro={e}", encoding="utf-8")
    finally:
        janela.destroy()


def main():
    teste = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--autoteste" else None
    api = Api()
    janela = webview.create_window("REVIbrasil", html=(BASE / "tela.html").read_text(encoding="utf-8"), js_api=api,
                                   width=1360, height=840, min_size=(1000, 640), maximized=not teste, hidden=bool(teste))
    api._janela = janela
    if teste:
        webview.start(autoteste, (janela, teste))
    else:
        webview.start()


if __name__ == "__main__":
    main()
