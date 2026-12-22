# REVIbook

Revisor de livros em português do Brasil. Aplicativo para Windows que funciona sem internet.

- Abre Word (.docx) ou texto colado.
- Apontamentos com explicação: aceitar, editar, recusar, ignorar no livro, adiar, dúvida do autor.
- Consistência de nomes, dicionário e regras por livro.
- Exporta Word com as alterações marcadas e um relatório.
- Os livros ficam em `Documentos\REVIbook`. O original nunca é alterado.

## Limites atuais
Ainda não há dicionário ortográfico completo; a gramática cobre poucos casos; as funções com IA não existem ainda.

## Gerar o programa
Requer Python, `pywebview`, `pyinstaller` e o WebView2 do Windows.

```
python prova.py
python gerar_exe.py
```

O programa sai em `dist/REVIbook.exe`.
