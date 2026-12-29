"""Vícios de escrita do português do Brasil. Listas adaptadas de skills abertas (ver CREDITOS.md).

Só avisam (quem decide é o autor) e só na narração. Troca automática apenas onde a frase não muda.
"""

# (nome do aviso, explicação, expressões em regex)
AVISOS = [
    ("Moldura que dá para cortar", "Corte o anúncio e afirme direto.", [
        r"(?:é importante|é fundamental|é válido|vale|cabe|cumpre) (?:a pena )?(?:ressaltar|destacar|frisar|salientar|lembrar|mencionar|notar|esclarecer)(?: que)?",
        r"quando se trata de", r"tenha em mente que", r"dito isso", r"sem mais delongas", r"vamos (?:explorar|mergulhar)\w*"]),
    ("Abertura genérica", "Comece pelo assunto.", [
        r"no mundo (?:atual|de hoje)", r"em um mundo cada vez mais", r"em um cenário cada vez mais", r"em meio à correria do dia a dia",
        r"vivemos em uma era"]),
    ("Frase inflada", "Diga o fato concreto.", [
        r"divisor de águas", r"virada de chave", r"um verdadeiro \w+", r"uma verdadeira \w+", r"faz(?:em)? toda a diferença",
        r"(?:desempenha|exerce)m? (?:um )?papel (?:fundamental|crucial|vital)", r"veio para ficar", r"de tirar o fôlego",
        r"(?:marca|representa)m? um marco", r"experiência (?:única|transformadora)", r"panorama em constante evolução"]),
    ("Suspense fabricado", "Se há motivo, diga o motivo.", [
        r"não é à toa que", r"não é por acaso que", r"a boa notícia\?", r"o que ninguém te conta", r"vou ser (?:sincero|sincera|franco|franca)",
        r"simples assim"]),
    ("Fonte vaga", "Quem disse? Cite ou corte.", [
        r"especialistas (?:apontam|afirmam|dizem)(?: que)?", r"estudos (?:mostram|indicam|apontam)(?: que)?", r"segundo analistas",
        r"muitos acreditam que"]),
    ("Contraste montado", "Afirme logo o segundo termo.", [
        r"não se trata (?:apenas |só )?de", r"não (?:apenas|só) [^.;!?]{3,60}?, mas (?:também|sim)", r"muito mais do que", r"vai muito além de"]),
    ("Conclusão anunciada", "Veja se o fecho só repete o parágrafo.", [
        r"(?:em suma|em resumo|resumindo|em última análise|diante do exposto|fica evidente que|torna-se claro que)"]),
    ("Quantidade inflada", "Diga quantos ou corte.", [r"uma série de", r"uma (?:ampla |vasta )?gama de", r"uma infinidade de", r"um leque de"]),
    ("Rodeio para “ser” ou “ter”", "“É” ou “tem” costuma bastar.", [
        r"conta(?:m)? com", r"configura(?:m)?-se como", r"se (?:apresenta|posiciona|destaca)(?:m)? como", r"desponta(?:m)? como"]),
    ("Resto de conversa com IA", "Isto não pertence ao livro.", [
        r"espero que (?:isso |isto )?(?:ajude|tenha ajudado)", r"espero ter ajudado", r"como uma (?:ia|inteligência artificial)",
        r"até (?:a )?minha última atualização", r"fico à disposição para (?:ajudar|esclarecer)"]),
    ("Tradução do inglês", "Soa traduzido. Prefira a forma corrente.", [
        r"no final do dia", r"aqui está o porquê", r"sinta-se à vontade para", r"certifique-se de que", r"mover a agulha",
        r"tomar ações", r"fazer sentido para o seu negócio", r"aplicar para (?:a |uma )?vaga", r"endereçar (?:o|um|esse|este) problema",
        r"é suposto que", r"ter um impacto (?:em|no|na)", r"entregar valor"]),
    ("Gerúndio de fecho", "Veja se o final só comenta a própria frase. Se disser algo, faça outra frase.", [
        r"(?<=, )(?:destacando|ressaltando|evidenciando|reforçando|consolidando|demonstrando|sublinhando|simbolizando|refletindo) (?:a|o|as|os|que|sua|seu)"]),
    ("Palavra de petição", "Fora de texto jurídico, soa empolado. Tente “além disso” ou “por isso”.", [
        r"ademais", r"destarte", r"nesse diapasão", r"mister se faz", r"no bojo de"]),
    ("Abertura de redação", "Comece pelo assunto.", [r"no cenário atual", r"na contemporaneidade", r"é inegável que"]),
    ("Tom de propaganda", "Mostre com um detalhe em vez de elogiar.", [
        r"no coração d[aeo]", r"cravad[oa] (?:em|no|na)", r"imperdível", r"deslumbrantes?", r"(?:rica|vasta) tapeçaria"]),
    ("Palavra da moda de IA", "Soa a texto de máquina. Diga o fato com palavra comum.", [
        r"um testemunho d[aeo]", r"jornada de (?:transformação|autoconhecimento|aprendizado)", r"potencializ(?:ar|a|am|ando)",
        r"alavanc(?:ar|a|am|ando) (?:(?:o|a|os|as|seu|sua|seus|suas) )?(?:vendas|resultados|negócios|carreira|crescimento)",
        r"em constante transformação", r"em conclusão"]),
    ("Preenchimento sem informação", "Se não se sabe, diga só isso ou corte.", [
        r"com base nas informações disponíveis", r"mantém um perfil (?:discreto|reservado)", r"longe dos holofotes"]),
]

# (expressão, troca, explicação): a troca não mexe na concordância
TROCAS = [
    ("com o intuito de", "para", "“Para” diz o mesmo."),
    ("ao invés de", "em vez de", "“Ao invés” é só para o contrário; “em vez” serve sempre."),
    ("antes de mais nada", "primeiro", "Mais direto."),
    ("no momento em que", "quando", "“Quando” diz o mesmo."),
    ("em virtude de", "por causa de", "Mais simples."),
    ("outrossim", "também", "Palavra empolada."),
]

ESTRANGEIRAS = {
    "stakeholders?": "partes interessadas", "approach": "abordagem", "framework": "modelo ou estrutura", "brainstorm": "troca de ideias",
    "benchmark": "referência", "roadmap": "plano", "game[- ]changer": "mudança decisiva", "gap": "lacuna", "awareness": "consciência",
    "deletar": "apagar", "startar": "começar", "customizar": "personalizar", "linkar": "ligar", "printar": "imprimir ou capturar a tela",
    "resetar": "reiniciar", "performar": "render",
    "expertise": "experiência ou domínio", "briefing": "resumo ou orientação",
}

# Grafias que pedem (ou perderam) o hífen
GRAFIAS = {
    "microondas": "micro-ondas", "microônibus": "micro-ônibus", "antiinflamatório": "anti-inflamatório", "auto-estrada": "autoestrada",
    "auto-escola": "autoescola", "infra-estrutura": "infraestrutura", "anti-social": "antissocial", "auto-suficiente": "autossuficiente",
    "ultra-som": "ultrassom", "contra-regra": "contrarregra", "semi-círculo": "semicírculo", "extra-oficial": "extraoficial",
    "super-homem": "super-homem", "vice presidente": "vice-presidente", "ex marido": "ex-marido", "ex mulher": "ex-mulher",
    "recém nascido": "recém-nascido", "bem vindo": "bem-vindo", "bem vinda": "bem-vinda",
}


def registrar(r, caixa):
    """Acrescenta as listas às regras (`r` é o registrador de regras.py)."""
    for titulo, explicacao, expressoes in AVISOS:
        r("vicio_" + titulo, rf"(?<![\w-])(?P<x>{'|'.join(expressoes)})(?![\w-])", None, "Vício de escrita", titulo, explicacao, "alerta", "estilo")
    for longa, curta, explicacao in TROCAS:
        r("curta_" + longa, rf"(?<![\w-])(?P<x>{longa})(?![\w-])", (lambda c: lambda m: caixa(m["x"], c))(curta), "Concisão", "Há forma mais simples", explicacao, "alerta", "estilo")
    for palavra, opcao in ESTRANGEIRAS.items():
        r("estr_" + palavra, rf"(?<![\w-])(?P<x>{palavra})(?![\w-])", None, "Originalidade", "Palavra estrangeira", f"Em português: {opcao}.", "alerta", "estilo")
    erradas = {e: c for e, c in GRAFIAS.items() if e != c}
    r("hifen", rf"(?<![\w-])(?P<x>{'|'.join(erradas)})(?![\w-])", lambda m: caixa(m["x"], erradas[m["x"].lower()]), "Acordo Ortográfico", "Hífen", "Pelo Acordo Ortográfico, a grafia é outra.")
