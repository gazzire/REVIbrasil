"""Regras determinísticas. Cada apontamento tem posição exata, motivo e nível de certeza."""
import re
import unicodedata
from collections import Counter, defaultdict

from . import vicios

L = r"[A-Za-zÀ-ÖØ-öø-ÿ]"
PALAVRA = re.compile(rf"{L}+(?:-{L}+)*")

# (id, padrão, troca, grupo, família, certeza, título, explicação)
# troca: texto, função(match) ou None (só alerta). O grupo "x" do padrão, se houver, é o trecho marcado.
R = []


def r(ident, padrao, troca, familia, titulo, explicacao, certeza="objetivo", grupo="correcao", flags=re.I):
    R.append((ident, re.compile(padrao, flags), troca, grupo, familia, certeza, titulo, explicacao))


# Tipografia
r("espaco", r"(?<=\S)(?P<x> {2,})(?=\S)", " ", "Tipografia", "Espaço repetido", "Há mais de um espaço seguido.")
r("espaco_antes", r"(?<=\S)(?P<x>[ \u00a0]+[,.;:!?])(?!\.)", lambda m: m["x"].strip(), "Tipografia", "Espaço antes da pontuação", "O sinal fica junto da palavra anterior.")
r("espaco_depois", rf"(?P<x>[,;:!?])(?={L})", lambda m: m["x"] + " ", "Tipografia", "Falta espaço depois da pontuação", "Depois do sinal vem um espaço.")
r("virgula_dupla", r"(?P<x>,\s*,)", ",", "Pontuação", "Vírgula repetida", "Há duas vírgulas seguidas.")
r("reticencias", r"(?<!\.)(?P<x>\.{3})(?!\.)", "…", "Tipografia", "Reticências", "Em livro, usa-se o caractere de reticências.", "consistência")
r("ponto_duplo", r"(?<!\.)(?P<x>\.\.)(?!\.)", ".", "Pontuação", "Dois pontos finais", "Use um ponto ou reticências.")
r("travessao", r"^(?P<x>\s*[-–]\s*)(?=\S)", "— ", "Diálogo", "Travessão de diálogo", "A fala começa com travessão (—), não com hífen ou meia-risca.")
r("repetida", rf"(?<![\w-])(?P<x>(?P<p>{L}+) +(?P=p))(?![\w-])", lambda m: m["p"], "Cegueira tipográfica", "Palavra duplicada", "A mesma palavra aparece duas vezes seguidas.", "dúvida")

# Acordo Ortográfico
ACENTOS = {"idéia": "ideia", "idéias": "ideias", "assembléia": "assembleia", "platéia": "plateia", "européia": "europeia",
           "heróico": "heroico", "jibóia": "jiboia", "apóio": "apoio", "paranóia": "paranoia", "vôo": "voo", "vôos": "voos",
           "enjôo": "enjoo", "lêem": "leem", "vêem": "veem", "crêem": "creem", "dêem": "deem", "feiúra": "feiura",
           "tranqüilo": "tranquilo", "tranqüila": "tranquila", "freqüente": "frequente", "freqüência": "frequência",
           "lingüiça": "linguiça", "conseqüência": "consequência", "cinqüenta": "cinquenta", "agüentar": "aguentar"}
r("acordo", rf"(?<![\w-])(?P<x>{'|'.join(ACENTOS)})(?![\w-])", lambda m: _caixa(m["x"], ACENTOS[m["x"].lower()]), "Acordo Ortográfico", "Grafia anterior ao Acordo", "O Acordo Ortográfico tirou este acento ou o trema.")

FIXAS = [
    ("menas", "menos", "Ortografia", "“Menos” não varia"), ("seje", "seja", "Verbo", "A forma é “seja”"),
    ("esteje", "esteja", "Verbo", "A forma é “esteja”"), ("derrepente", "de repente", "Ortografia", "Escreve-se separado"),
    ("concerteza", "com certeza", "Ortografia", "Escreve-se separado"), ("apartir", "a partir", "Ortografia", "Escreve-se separado"),
    ("porisso", "por isso", "Ortografia", "Escreve-se separado"), ("previlégio", "privilégio", "Ortografia", "Grafia correta: privilégio"),
    ("excessão", "exceção", "Ortografia", "Grafia correta: exceção"), ("sosiedade", "sociedade", "Ortografia", "Grafia correta: sociedade"),
    ("atravez", "através", "Ortografia", "Grafia correta: através"), ("quizer", "quiser", "Verbo", "Formas de querer levam s"),
    ("puzer", "puser", "Verbo", "Formas de pôr levam s"), ("a nível de", "em nível de", "Regência", "Prefira “em nível de” ou corte a expressão"),
    ("à partir", "a partir", "Crase", "Não há crase antes de verbo"), ("à prazo", "a prazo", "Crase", "Não há crase antes de palavra masculina"),
    ("à pé", "a pé", "Crase", "Não há crase antes de palavra masculina"), ("à cavalo", "a cavalo", "Crase", "Não há crase antes de palavra masculina"),
    ("houveram muitos", "houve muitos", "Concordância", "“Haver” no sentido de existir fica no singular"),
    ("houveram muitas", "houve muitas", "Concordância", "“Haver” no sentido de existir fica no singular"),
    ("haviam muitos", "havia muitos", "Concordância", "“Haver” no sentido de existir fica no singular"),
    ("haviam muitas", "havia muitas", "Concordância", "“Haver” no sentido de existir fica no singular"),
    ("há muitos anos atrás", "há muitos anos", "Redundância", "“Há” já indica passado"),
]
for errado, certo, familia, motivo in FIXAS:
    r("fixa_" + errado, rf"(?<![\w-])(?P<x>{errado})(?![\w-])", (lambda c: lambda m: _caixa(m["x"], c))(certo), familia, motivo, motivo + ".")

r("ha_atras", r"(?<!\w)há [\w ]{1,20}?(?P<x> atrás)(?!\w)", "", "Redundância", "“Há… atrás”", "“Há” já indica passado; corte o “atrás”.")
r("fazem_tempo", r"(?<!\w)(?P<x>fazem|faziam)(?= (?:\d+|dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|muitos|muitas|alguns|vários) (?:anos?|meses|dias|semanas|horas|séculos))", lambda m: _caixa(m["x"], "faz" if m["x"].lower() == "fazem" else "fazia"), "Concordância", "“Fazer” indicando tempo", "Indicando tempo decorrido, “fazer” fica no singular.", "dúvida")
r("meia_adj", r"(?<!\w)(?P<x>meia)(?= (?:cansada|nervosa|triste|confusa|chateada|tonta|assustada)(?!\w))", "meio", "Concordância", "“Meio” como advérbio", "No sentido de “um pouco”, não varia.")
r("mal_mau", r"(?<!\w)(?P<x>mau)(?= (?:feito|feita|educado|educada|informado|informada)(?!\w))", "mal", "Parônimos", "Mal ou mau", "Antes de particípio usa-se “mal” (oposto de “bem”).")
r("mas_mais", r", (?P<x>mais)(?= (?:não|eu|ele|ela|nós|eles|elas|você) )", "mas", "Parônimos", "Mas ou mais", "Indicando oposição, a palavra é “mas”.", "dúvida")
r("a_tempo", r"(?<!\w)(?P<x>a)(?= (?:muito tempo|muitos anos|alguns dias|alguns anos)(?!\w)(?! (?:de|para)))", "há", "Parônimos", "A ou há", "Para tempo já passado, usa-se “há”.", "dúvida")
r("gerundismo", rf"(?<!\w)(?P<x>(?:vou|vai|vamos|vão|irei|irá|iremos|irão) estar {L}+ndo)(?!\w)", None, "Força", "Gerundismo", "Prefira o futuro simples: “vou enviar” em vez de “vou estar enviando”.", "alerta", "estilo")

CLICHES = ["cada vez mais", "nos dias de hoje", "nos dias atuais", "vale ressaltar", "vale destacar", "no cenário atual",
           "antes de mais nada", "ao fim e ao cabo", "fechar com chave de ouro", "via de regra", "em um mundo", "do mais alto nível"]
r("cliche", rf"(?<!\w)(?P<x>{'|'.join(CLICHES)})(?!\w)", None, "Originalidade", "Clichê ou frase feita", "Expressão gasta. Veja se a frase funciona sem ela.", "alerta", "estilo")
REDUNDANTES = {"subir para cima": "subir", "descer para baixo": "descer", "entrar para dentro": "entrar", "sair para fora": "sair",
               "elo de ligação": "elo", "encarar de frente": "encarar", "surpresa inesperada": "surpresa", "planos para o futuro": "planos",
               "certeza absoluta": "certeza", "conviver junto": "conviver", "repetir de novo": "repetir", "exatamente igual": "igual"}
r("redundancia", rf"(?<!\w)(?P<x>{'|'.join(REDUNDANTES)})(?!\w)", lambda m: _caixa(m["x"], REDUNDANTES[m["x"].lower()]), "Originalidade", "Redundância", "A ideia está dita duas vezes.", "alerta", "estilo")

# Concisão: (expressão, forma curta)
for longa, curta in (("com o objetivo de", "para"), ("com a finalidade de", "para"), ("a fim de poder", "para"),
                     ("devido ao fato de que", "porque"), ("pelo fato de que", "porque"), ("no momento atual", "agora"),
                     ("fazer uma análise de", "analisar"), ("a grande maioria", "a maioria")):
    r("curta_" + longa, rf"(?<!\w)(?P<x>{longa})(?!\w)", (lambda c: lambda m: _caixa(m["x"], c))(curta), "Concisão", "Dá para dizer com menos", f"“{curta}” diz o mesmo.", "alerta", "estilo")
r("enchimento", r"(?<!\w)(?P<x>na verdade|na realidade|basicamente|literalmente|de fato|por assim dizer)(?!\w)", None, "Concisão", "Palavra sobrando", "Veja se a frase diz o mesmo sem a expressão.", "alerta", "estilo")
r("vaga", r"(?<!\w)(?P<x>coisas?|de certa forma|de alguma forma|de certo modo|algo assim)(?!\w)", None, "Clareza", "Palavra vaga", "Se der, diga exatamente o quê.", "alerta", "estilo")
r("cadeia_de", rf"(?<![\w-])(?P<x>{L}+(?: (?:de|do|da|dos|das) {L}+){{3,}})", None, "Clareza", "Fileira de “de”", "Três ou mais “de” em sequência cansam a leitura. Reorganize.", "alerta", "estilo")
ESTRANGEIRAS = {"feedback": "retorno ou opinião", "deadline": "prazo", "budget": "orçamento", "meeting": "reunião",
                "insight": "ideia ou percepção", "mindset": "mentalidade", "performance": "desempenho", "target": "meta ou público"}
for palavra_, opcao in ESTRANGEIRAS.items():
    r("estr_" + palavra_, rf"(?<![\w-])(?P<x>{palavra_}s?)(?![\w-])", None, "Originalidade", "Palavra estrangeira", f"Em português: {opcao}.", "alerta", "estilo")
r("passiva", rf"(?<!\w)(?P<x>(?:foi|foram|é|são|era|eram|será|serão|sendo|sido) (?:{L}+[ai]d[oa]|(?:re)?(?:escrit|feit|vist|dit|post|abert|eleit|entregu|aceit)[oa])s? (?:pelo|pela|pelos|pelas|por))(?!\w)", None, "Força", "Voz passiva", "Veja se fica mais direto com quem fez a ação na frente.", "alerta", "estilo")
r("informal", r"(?<![\w-])(?P<x>pra|pro|pras|pros|tá|tô|né|a gente)(?![\w-])", None, "Formalidade", "Marca de fala na narração", "Na narração, veja se cabe a forma escrita.", "alerta", "estilo")

# Dúvidas: a decisão é do autor
r("traz_tras", r"(?<!\w)(?:por|para|de|atrás e) (?P<x>traz)(?!\w)", "trás", "Parônimos", "Traz ou trás", "“Trás” indica posição; “traz” é do verbo trazer.", "dúvida")
r("nada_demais", r"(?<!\w)(?:nada|algo|nenhum problema) (?P<x>demais)(?!\w)", "de mais", "Parônimos", "Demais ou de mais", "“De mais” é o contrário de “de menos”; “demais” quer dizer muito.", "dúvida")
r("por_verbo", r"(?<!\w)(?:vou|vai|vamos|para|pode|podem|deve|devem) (?P<x>por)(?= (?:a|o|as|os) (?:mesa|roupa|mão|mãos|livro|livros|prato|pratos|fim|pé|casaco)(?!\w))", "pôr", "Parônimos", "Por ou pôr", "O verbo “pôr” leva acento.", "dúvida")

# Gramática que o corretor deixa passar
r("interviu", r"(?<!\w)(?P<x>interviu)(?!\w)", lambda m: _caixa(m["x"], "interveio"), "Verbo", "Passado de intervir", "“Intervir” segue “vir”: ele interveio.")
r("gente_nos", r"(?<!\w)a gente (?P<x>fomos|vamos|somos|estamos|temos|fizemos)(?!\w)", lambda m: {"fomos": "foi", "vamos": "vai", "somos": "é", "estamos": "está", "temos": "tem", "fizemos": "fez"}[m["x"].lower()], "Concordância", "“A gente” pede singular", "O verbo concorda com “a gente” na terceira pessoa do singular.")
r("ela_mesmo", r"(?<!\w)ela (?P<x>mesmo|próprio)(?= (?:fez|faz|disse|foi|vai|quis|sabe|escreveu)(?!\w))", lambda m: m["x"][:-1] + "a", "Concordância", "Concordância de “mesmo”", "Refere-se a “ela”: fica no feminino.")
r("proibido_a", r"(?<!\w)(?:é|era) (?P<x>proibido|permitido|necessário)(?= a (?!partir|fim)\w)", lambda m: m["x"][:-1] + "a", "Concordância", "Com artigo, concorda", "Com o artigo “a”, o adjetivo vai para o feminino.", "dúvida")
r("haviam_num", r"(?<!\w)(?P<x>haviam|houveram)(?= (?:\d+|dois|duas|três|quatro|cinco|seis|vários|várias|algumas|alguns) )", lambda m: _caixa(m["x"], "havia" if m["x"].lower() == "haviam" else "houve"), "Concordância", "“Haver” no sentido de existir", "Fica no singular. Se for verbo auxiliar, recuse.", "dúvida")
r("quando_ver", r"(?<!\w)(?:quando|se|assim que) (?:eu|ele|ela|você) (?P<x>ver)(?!\w)", "vir", "Verbo", "Futuro do verbo ver", "No futuro do subjuntivo, “ver” fica “vir”.", "dúvida")
r("crase_lugar", r"(?<!\w)(?:fui|foi|vou|vai|fomos|vamos|foram|ir|chegou|cheguei) (?P<x>a)(?= (?:escola|igreja|praia|padaria|farmácia|feira|cidade|fazenda|missa|janela|porta)(?!\w))", "à", "Crase", "Falta a crase", "“A” preposição mais “a” artigo formam “à”.", "dúvida")
r("vi_ela", r"(?<!\w)(?P<x>(?:vi|vimos|viu|encontrei|chamei|deixei) (?:ela|ele|elas|eles))(?! (?:que|não|[a-zà-ú]+(?:ar|er|ir|ndo))(?!\w))(?!\w)", None, "Regência", "Pronome como objeto", "Na escrita formal: “a vi”, “o encontrei”.", "alerta", "estilo")

vicios.registrar(r, lambda o, n: _caixa(o, n))

# Regras que ficam caladas dentro de fala de personagem.
SO_NARRACAO = {"gerundismo", "cliche", "frase_longa", "eco", "mente", "redundancia", "enchimento", "vaga", "cadeia_de",
               "passiva", "informal", "gerundios", "vi_ela", "gente_nos"}
SO_NARRACAO |= {i for i, *_ in R if i.startswith(("curta_", "estr_", "vicio_"))}
NAO_GERUNDIO = {"quando", "lindo", "bando", "comando", "contrabando", "memorando", "fernando", "orlando", "tremendo",
                "estupendo", "horrendo", "dividendo", "adendo", "remendo", "vindo", "infindo"}


def _caixa(original, novo):
    if not novo:
        return novo
    if original.isupper() and len(original) > 1:
        return novo.upper()
    return novo[0].upper() + novo[1:] if original[0].isupper() else novo


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def _chave_nome(nome):
    return re.sub(r"(.)\1+", r"\1", _sem_acento(nome).replace("ph", "f").replace("th", "t").replace("y", "i"))


def frases(texto):
    for m in re.finditer(r"[^.!?…]+(?:[.!?…]+|$)", texto):
        if m.group().strip():
            yield m


def _ritmo(texto, i, add):
    """Cadência de máquina: frases do mesmo tamanho ou que começam sempre igual."""
    partes = [(f, PALAVRA.findall(f.group())) for f in frases(texto)]
    partes = [(f, p) for f, p in partes if p]

    def marcar(f, ident, titulo, explicacao):
        m = PALAVRA.search(texto, f.start())
        add(i, m.start(), m.end(), None, ident, "estilo", "Vício de escrita", "alerta", titulo, explicacao)

    tamanhos = [len(p) for _, p in partes]
    if len(tamanhos) >= 5:
        media = sum(tamanhos) / len(tamanhos)
        desvio = (sum((t - media) ** 2 for t in tamanhos) / len(tamanhos)) ** .5
        if media >= 6 and desvio / media < .15:
            marcar(partes[0][0], "ritmo", "Frases todas do mesmo tamanho", f"São {len(tamanhos)} frases de cerca de {round(media)} palavras. Alterne curtas e longas.")
    for k in range(2, len(partes)):
        inicios = {partes[j][1][0].lower() for j in (k - 2, k - 1, k)}
        if len(inicios) == 1:
            marcar(partes[k][0], "comecos", "Três frases começam igual", "Veja se a repetição é de propósito. Se não for, varie o começo.")
            break


def revisar(pars, dicionario=()):
    conhecidas = {d.lower() for d in dicionario}
    achados = []

    def add(i, ini, fim, depois, ident, grupo, familia, certeza, titulo, explicacao):
        antes = pars[i]["texto"][ini:fim]
        if antes.lower() in conhecidas:
            return
        achados.append(dict(par=i, ini=ini, fim=fim, antes=antes, depois=depois, regra=ident, grupo=grupo,
                            familia=familia, certeza=certeza, titulo=titulo, explicacao=explicacao))

    for i, p in enumerate(pars):
        texto = p["texto"]
        fala = texto.lstrip().startswith(("—", "–", "- "))
        for ident, padrao, troca, grupo, familia, certeza, titulo, explicacao in R:
            if fala and ident in SO_NARRACAO:
                continue
            for m in padrao.finditer(texto):
                ini, fim = m.span("x")
                depois = troca(m) if callable(troca) else troca
                if ident == "ha_atras" and "há muitos anos atrás" in m.group().lower():
                    continue
                add(i, ini, fim, depois, ident, grupo, familia, certeza, titulo, explicacao)

        for abre, fecha in (("“", "”"), ("(", ")"), ("«", "»")):
            if texto.count(abre) != texto.count(fecha):
                pos = max(texto.find(abre), texto.find(fecha))
                add(i, pos, pos + 1, None, "par_" + abre, "correcao", "Pontuação", "dúvida", "Sinal sem par", f"Confira {abre} {fecha} neste parágrafo.")

        limpo = texto.rstrip()
        if not p["titulo"] and len(limpo.split()) > 6 and limpo[-1] not in ".!?…:;,\"”’)»—–":
            m = list(PALAVRA.finditer(limpo))
            if m and m[-1].end() == len(limpo):
                add(i, m[-1].start(), m[-1].end(), m[-1].group() + ".", "sem_ponto", "correcao", "Pontuação", "dúvida", "Falta pontuação final", "O parágrafo termina sem ponto.")

        if not fala and not p["titulo"]:
            for f in frases(texto):
                n = len(PALAVRA.findall(f.group()))
                if n > 35:
                    ini = f.start() + len(f.group()) - len(f.group().lstrip())
                    add(i, ini, f.end(), None, "frase_longa", "estilo", "Clareza", "alerta", "Frase longa", f"São {n} palavras e {len(f.group().strip())} toques. Veja se vale dividir.")
                ger = [w for w in PALAVRA.finditer(texto, f.start(), f.end()) if re.search(r"(?:ando|endo|indo|ondo)$", w.group().lower())
                       and len(w.group()) > 4 and w.group().lower() not in NAO_GERUNDIO]
                for w in ger[2:]:
                    add(i, w.start(), w.end(), None, "gerundios", "estilo", "Força", "alerta", "Muito gerúndio", "Há três ou mais na mesma frase.")
            _ritmo(texto, i, add)
            vistas = {}
            mentes = []
            for k, m in enumerate(PALAVRA.finditer(texto)):
                w = m.group().lower()
                if w.endswith("mente") and len(w) > 8:
                    mentes.append(m)
                if len(w) >= 7 and m.group()[0].islower():
                    if w in vistas and k - vistas[w] <= 25:
                        add(i, m.start(), m.end(), None, "eco", "estilo", "Eco", "alerta", "Palavra repetida por perto", f"“{w}” já apareceu há poucas palavras.")
                    vistas[w] = k
            for m in mentes[2:]:
                add(i, m.start(), m.end(), None, "mente", "estilo", "Força", "alerta", "Muitos advérbios em -mente", "Há três ou mais no mesmo parágrafo.")

    achados += _nomes(pars, conhecidas)
    # Sem sobreposição dentro do mesmo grupo de correção: fica o primeiro.
    achados.sort(key=lambda a: (a["par"], a["ini"], a["grupo"] != "correcao"))
    return achados


def _nomes(pars, conhecidas):
    """Nome próprio escrito de formas diferentes no livro (Sofia / Sophia)."""
    contagem, lugares = Counter(), defaultdict(list)
    for i, p in enumerate(pars):
        for m in PALAVRA.finditer(p["texto"]):
            w = m.group()
            antes = p["texto"][:m.start()].rstrip(" \t“\"'(—–-")
            if len(w) > 2 and w[0].isupper() and not w.isupper() and antes and antes[-1] not in ".!?…:" and not p["titulo"]:
                contagem[w] += 1
    formas = defaultdict(list)
    for w in contagem:
        formas[_chave_nome(w)].append(w)
    erradas = {}
    for variantes in formas.values():
        if len(variantes) > 1:
            principal = max(variantes, key=lambda v: contagem[v])
            for v in variantes:
                if v != principal and v.lower() not in conhecidas:
                    erradas[v] = principal
    for i, p in enumerate(pars):
        for m in PALAVRA.finditer(p["texto"]):
            if m.group() in erradas:
                certo = erradas[m.group()]
                lugares[i].append(dict(par=i, ini=m.start(), fim=m.end(), antes=m.group(), depois=certo, regra="nome",
                                       grupo="consistencia", familia="Consistência", certeza="consistência",
                                       titulo="Nome com grafias diferentes",
                                       explicacao=f"No livro, “{certo}” aparece {contagem[certo]} vez(es) e “{m.group()}”, {contagem[m.group()]}."))
    return [a for lista in lugares.values() for a in lista]


def marcas_de_ia(pars, achados):
    """Quantos parágrafos têm vício de escrita em aberto. É um indício, não prova de autoria."""
    total = sum(1 for p in pars if not p["titulo"] and p["texto"].strip())
    com = len({a["par"] for a in achados if a["familia"] in ("Vício de escrita", "Originalidade", "Concisão")
               and a.get("status", "aberto") == "aberto" and not pars[a["par"]]["titulo"]})
    pct = round(com * 100 / total) if total else 0
    grau = "poucas" if pct < 10 else "algumas" if pct < 30 else "muitas"
    return f"{grau}: {com} de {total} parágrafos ({pct}%)"


def estatisticas(pars):
    texto = "\n".join(p["texto"] for p in pars)
    palavras = PALAVRA.findall(texto)
    n = len(palavras)
    nf = sum(1 for p in pars for _ in frases(p["texto"])) or 1
    silabas = sum(len(re.findall(r"[aeiouáéíóúâêôãõàü]+", w.lower())) or 1 for w in palavras)
    indice = 248.835 - 1.015 * (n / nf) - 84.6 * (silabas / max(n, 1)) if n else 0
    faixa = "muito fácil" if indice >= 75 else "fácil" if indice >= 50 else "difícil" if indice >= 25 else "muito difícil"
    tempo = lambda ppm: f"{int(n / ppm)} min {int(n / ppm * 60) % 60} s"
    return {"Caracteres": len(texto), "Palavras": n, "Frases": nf, "Parágrafos": sum(1 for p in pars if p["texto"].strip()),
            "Tempo de leitura": tempo(200), "Tempo de fala": tempo(130),
            "Letras por palavra": round(sum(map(len, palavras)) / max(n, 1), 2),
            "Palavras por frase": round(n / nf, 2), "Legibilidade (Flesch)": f"{round(indice, 1)} ({faixa})"}
