# REVIbrasil

Revisor de livros em português do Brasil. Aplicativo para Windows que funciona sem internet.

- Entrada: Word (.doc, .docx), PDF (com OCR do Windows para página escaneada), InDesign (.indd, .idml) ou texto colado.
- Saída à escolha: Doc (padrão), Word, PDF e, para InDesign, novo .indd.
- `.doc` precisa do Word instalado; InDesign precisa do InDesign instalado.
- Apontamentos com explicação: aceitar, editar, recusar, ignorar no livro, adiar, dúvida do autor.
- Consistência de nomes, dicionário e regras por livro.
- Alterações marcadas no Doc/Word, com relatório.
- Os livros ficam em `Documentos\REVIbrasil`. O original nunca é alterado.

## Limites atuais
Ainda não há dicionário ortográfico completo; a gramática cobre poucos casos; as funções com IA não existem ainda.

## Gerar o programa
Requer Python, `pywebview`, `pymupdf`, `pyinstaller` e o WebView2 do Windows.

```
python prova.py
python gerar_exe.py
```

O programa sai em `dist/REVIbrasil.exe`.

Atenção antes de vender: o `pymupdf` usa licença AGPL (ou comercial paga).
