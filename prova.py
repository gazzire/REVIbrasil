"""Prova: texto com erros plantados. Mostra achado, perdido e falso positivo."""
import sys

from revisora import ia, palavra, regras

# (parágrafo, trechos que DEVEM ser marcados)
CASOS = [
    ("# Capítulo 1", []),
    ("Houveram muitas reclamações na cidade.", ["Houveram muitas"]),
    ("Fazem dois anos que ela partiu.", ["Fazem"]),
    ("Há dez anos atrás tudo era diferente.", [" atrás"]),
    ("A idéia veio durante o vôo.", ["idéia", "vôo"]),
    ("Ele saiu  cedo , sem avisar ninguém.", ["  ", " ,"]),
    ("Ela ficou meia cansada depois do trabalho.", ["meia"]),
    ("O relatório foi mau feito pela equipe.", ["mau"]),
    ("À partir de amanhã não haverá aula.", ["À partir"]),
    ("Ele queria ir,mais não podia sair.", [","]),
    ("A casa casa da esquina foi vendida.", ["casa casa"]),
    ("- Vamos embora agora.", ["- "]),
    ("Vou estar enviando o documento amanhã.", ["Vou estar enviando"]),
    ("Nos dias de hoje ninguém escreve cartas.", ["Nos dias de hoje"]),
    ("Depois do jantar, Sofia abriu a janela e Sofia chamou o irmão.", []),
    ("Naquela noite, Sophia não conseguiu dormir.", ["Sophia"]),
    ("Ela estudou com o objetivo de passar.", ["com o objetivo de"]),
    ("Na verdade, o plano mudou.", ["Na verdade"]),
    ("O feedback chegou tarde.", ["feedback"]),
    ("A carta foi escrita pelo avô.", ["foi escrita pelo"]),
    ("A porta da casa do pai da noiva estava aberta.", ["porta da casa do pai da noiva"]),
    ("Saiu correndo, gritando e chorando pela rua.", ["chorando"]),
    ("Ele olhou para traz.", ["traz"]),
    ("É importante ressaltar que o prazo acabou.", ["É importante ressaltar que"]),
    ("Aquilo foi um divisor de águas.", ["divisor de águas"]),
    ("Ele usou o microondas.", ["microondas"]),
    ("Ao invés de sair, ficou.", ["Ao invés de"]),
    ("A obra é um testemunho da fé.", ["um testemunho da"]),
    ("Queremos alavancar as vendas.", ["alavancar as vendas"]),
    ("O time abriu a reunião bem cedo. O chefe leu a pauta em voz. A equipe ouviu tudo com muita calma. O grupo votou a proposta sem pressa. A sala ficou vazia antes do almoço.", ["O"]),
    ("Ela abriu a porta. Ela olhou a rua. Ela voltou correndo.", ["Ela"]),
    # Não marcar:
    ("Choveu. O menino correu até a varanda para ver a água descer pela calha velha. Riu. A mãe chamou da cozinha, sem pressa nenhuma. Ele fingiu não ouvir.", []),
    ("Ele tentou alavancar a pedra com um cabo.", []),
    ("A testemunha deu o seu testemunho no tribunal.", []),
    ("Quando o mundo está dormindo, ela fica lendo.", []),
    ("Ele traz o pão para a mesa.", []),
    ("— Na verdade, a gente tá indo pra casa.", []),
    ("Menu lateral com conta, novidades e regras desativadas.", []),
    ("— Nos dias de hoje, vou estar chegando tarde.", []),
    ("Há muitas pessoas que moram a dois quilômetros daqui.", []),
    ("Ela voltou à noite e foi a pé para casa.", []),
    ("O preço subiu 3,5% entre 10:30 e 11:00.", []),
    ("Ele é mau, mas não faz mal a ninguém.", []),
    ("Os itens foram revistos, e o trabalho ficou bem feito.", []),
]


def main():
    pars = palavra.ler(palavra.criar([c[0] for c in CASOS]))
    achados = regras.revisar(pars)
    total = achou = 0
    falsos = list(achados)
    for i, (_, esperados) in enumerate(CASOS):
        for trecho in esperados:
            total += 1
            hit = next((a for a in falsos if a["par"] == i and a["antes"] == trecho), None)
            if hit:
                achou += 1
                falsos.remove(hit)
            else:
                print("PERDIDO:", repr(trecho), "|", pars[i]["texto"])
    for a in falsos:
        print("FALSO POSITIVO:", repr(a["antes"]), a["regra"], "|", pars[a["par"]]["texto"])
    print(f"Achados {achou}/{total} · perdidos {total - achou} · falsos positivos {len(falsos)}")

    # O Word precisa voltar com todas as correções aplicadas, sem tocar no resto.
    dados = palavra.criar([c[0] for c in CASOS])
    trocas = [a for a in achados if a["depois"] is not None]
    saida, falhas = palavra.gravar(dados, trocas)
    print(f"Word: {len(trocas) - len(falhas)} trocas marcadas, {len(falhas)} não aplicadas (sobrepostas)")
    base = "Vale ressaltar que o guia está em www.exemplo.com.br e o contato é ana@exemplo.com."
    travas = [ia.confiavel(base, "O guia está em www.exemplo.com.br e o contato é ana@exemplo.com."),
              not ia.confiavel(base, "O guia está em www.exemplos.com.br e o contato é ana@exemplo.com."),
              not ia.confiavel(base, "O guia está no site e o contato é ana@exemplo.com.")]
    print(f"Reescrita preserva links e e-mails: {sum(travas)}/{len(travas)}")

    medida = regras.marcas_de_ia(pars[:4], [dict(par=1, familia="Vício de escrita")])
    travas.append(medida == "muitas: 1 de 3 parágrafos (33%)")
    print("Medidor:", medida)

    return 0 if achou == total and not falsos and all(travas) else 1


if __name__ == "__main__":
    sys.exit(main())
