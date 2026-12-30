![REVIbrasil — revisão de texto em português brasileiro, com prova](docs/capa.webp)

# REVIbrasil

Revisor de livros em português do Brasil. Aplicativo para Windows que funciona sem internet.

## Baixar

[Baixar o instalador para Windows](https://github.com/gazzire/REVIbrasil/releases/latest/download/REVIbrasil-instalar.exe) (todas as versões em [Releases](https://github.com/gazzire/REVIbrasil/releases)).

- Entrada: Word (.doc, .docx), PDF (com OCR do Windows para página escaneada), InDesign (.indd, .idml) ou texto colado.
- Saída à escolha: Doc (padrão), Word, PDF e, para InDesign, novo .indd.
- `.doc` precisa do Word instalado; InDesign precisa do InDesign instalado.
- Apontamentos com explicação: aceitar, editar, recusar, ignorar no livro, adiar, dúvida do autor.
- Consistência de nomes, dicionário e regras por livro.
- IA paga opcional (Claude, ChatGPT, Gemini, Grok) com a sua chave: um trecho por vez, com aviso antes do envio.
- Separa correção (erro) de edição (sugestão), na tela e na prova para o autor.
- Alterações marcadas no Doc/Word, com relatório.
- Prova para o autor em PDF, com sinais de revisão e emendas na margem, e campo de instruções do revisor.
- Aprende neste computador o que o revisor recusa.
- Botão “Humanizar”: sugere um texto mais natural onde há vício de escrita; só troca se você aceitar.
- Os livros ficam em `Documentos\REVIbrasil`. O original nunca é alterado.

## Corretor de gramática
Usa o LanguageTool (LGPL), que roda no próprio computador. Coloque a pasta `LanguageTool-x.y` dentro de `motor/`, ao lado do programa, e tenha o Java 17 instalado.

## Limites atuais
As regras ainda não passaram por revisor de português. As funções com IA são opcionais, só sugerem e podem errar.

## IA local (opcional)
Botão “IA deste computador”: analisa a máquina, indica o modelo e instala com um clique. “Revisar com IA” usa o Ollama neste computador. É lenta, só sugere e pode errar.

## Robô para uma pasta inteira
```
python robo.py "C:\\pasta\\com\\livros" doc
```
Salva em `revisados`. Só as correções certas entram no texto, como alterações marcadas; o resto vai no relatório.

## Gerar o programa
Requer Python, `pywebview`, `pymupdf`, `pyinstaller` e o WebView2 do Windows.

```
python prova.py
python gerar_exe.py
```

O programa sai em `dist/REVIbrasil.exe`.

O `pymupdf` usa licença AGPL (ou comercial paga), por isso o REVIbrasil é distribuído sob a AGPL 3.0.

## Autor e licença

© 2026 André Gazire (André Luiz Gazire Maia) · @andre.gazire
Desenvolvo o seu app: gazzire@gmail.com

Código aberto sob a licença [GNU AGPL 3.0](LICENSE). Quem usar, copiar ou modificar precisa manter a autoria e publicar o código das modificações nas mesmas condições.
