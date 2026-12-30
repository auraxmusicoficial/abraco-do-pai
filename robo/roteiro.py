"""Roteiro da oração (fórmula de 2 a 5/12/2026, que dava 100 a 1.100 visualizações por Short — restaurada em 18/12/2026).
 (IA grátis: Groq, com Gemini de reserva). Português do Brasil.
Formato que fazia o canal crescer: oração direcionada a quem assiste, gentil, pedindo o nome de alguém nos comentários."""
import json, random, re
from comum import EST, ler, salvar
from ia import gerar

# (nome da oração — vira o título e é o que as pessoas buscam, tema para a IA)
ORACOES = [("Oração de Cura", "cura e saúde do corpo"), ("Oração de Libertação", "libertação de tudo o que prende e oprime"),
           ("Oração para Abrir os Caminhos", "portas e caminhos abertos"), ("Oração pela Família", "proteção e união da família"),
           ("Oração de Proteção", "proteção de Deus no dia e na estrada"), ("Oração contra a Ansiedade", "ansiedade e paz no coração"),
           ("Oração pela Vida Financeira", "provisão, dívidas e milagre financeiro"), ("Oração de Gratidão", "gratidão a Deus"),
           ("Oração pelos Filhos", "filhos e netos"), ("Oração pelo Casamento", "casamento e lar"),
           ("Oração do Perdão", "perdão e recomeço"), ("Oração de Consolo", "luto, dor e consolo"),
           ("Oração da Fé", "fé que move montanhas"), ("Oração pelo Emprego", "trabalho e emprego"),
           ("Oração de Força", "força para não desistir"), ("Oração da Sabedoria", "sabedoria nas decisões"),
           ("Oração da Esperança", "esperança em dias difíceis"), ("Oração contra o Medo", "libertação do medo"),
           ("Oração do Amor de Deus", "amor de Deus que acolhe"), ("Oração por um Milagre", "milagre na vida")]
NOITE = [("Oração para Dormir em Paz", "sono tranquilo e descanso"), ("Oração da Noite", "entregar o dia a Deus e descansar"),
         ("Oração para Acalmar a Mente", "paz na mente antes de dormir"), ("Oração de Proteção da Noite", "proteção durante a noite")]
PERIODO = {"manha": ("nesta manhã", "bom dia"), "tarde": ("nesta tarde", "boa tarde"), "noite": ("nesta noite", "boa noite")}

SISTEMA = """Você escreve orações curtas para o canal cristão "Abraço do Pai" (Shorts/Reels/TikTok), em português do Brasil.
Quem fala é um NARRADOR que ora pela pessoa (NUNCA fale como se fosse Jesus ou Deus em primeira pessoa).
Tom: manso, acolhedor, reverente, nunca agressivo, nunca promessas absolutas de cura ou dinheiro, nada de medo ou culpa.
Estrutura:
1) ABERTURA DIFERENTE A CADA VÍDEO: a PRIMEIRA FRASE (até 12 palavras, dita nos 3 primeiros segundos) tem que PRENDER na hora,
   direta e forte, ANTES de qualquer oração (ex.: "Se você chegou até aqui hoje, é porque Deus quer falar com você.",
   "Não passe este vídeo: alguém orou por você hoje."). Depois, ligada ao tema, fale direto com quem precisa (ex.: "Se você está cansado de lutar sozinho,
   esta oração de libertação é para você...", "Tem alguém na sua casa precisando de cura? Então fica comigo..."). Diga o NOME DA
   ORAÇÃO na primeira ou segunda frase. Varie o FORMATO da abertura: pergunta, frase de impacto, um versículo curto,
   um convite ("Para tudo o que você está fazendo..."), uma palavra de ânimo — não use sempre "Se você...". NÃO comece com "Bom dia/Boa tarde/Boa noite, posso orar por você" (está repetitivo);
   uma saudação do horário pode aparecer no meio, de forma natural, e só a do horário certo ({saudacao}).
2) convite para escrever nos comentários O SEU NOME e o nome de quem mais a pessoa quer abençoar;
3) a oração em si, falando com Deus ("Senhor...", "Pai..."), citando com palavras próprias UM versículo (referência POR EXTENSO
   para a voz ler bem, ex.: "como diz o Salmo vinte e três", "Filipenses, capítulo quatro, versículo sete");
4) agradecimento e "Amém";
5) final: peça para compartilhar com quem precisa e para SEGUIR e SE INSCREVER NO CANAL para receber uma oração todos os dias
   (não diga o nome da rede social — o vídeo sai em várias).
Frases curtas, com pausas (use reticências ... ). Sem emojis no texto falado."""


def escolher_tema(periodo):
    if especial():
        return especial()
    usados = ler(EST / "temas_usados.json", [])
    base = NOITE + [o for o in ORACOES if "Medo" in o[0] or "Ansiedade" in o[0] or "Consolo" in o[0]] if periodo == "noite" else ORACOES
    livres = [o for o in base if o[0] not in usados[-14:]] or base
    nome, tema = random.choice(livres)
    salvar(EST / "temas_usados.json", (usados + [nome])[-60:])
    return nome, tema


TITULO_BUSCA = "começa com o nome da oração e pode ter um complemento curto (máx. 6 palavras no total), ex.: '{nome}', '{nome} Hoje', '{nome} Poderosa'"
TITULO_SENTIMENTO = ("frase curta (máx. 7 palavras) que fala com o SENTIMENTO de quem assiste, SEM começar com 'Oração', ex.: "
                     "'Para quem está sem forças hoje', 'Ouça isso antes de dormir', 'Deus viu cada lágrima sua'")


def criar(periodo="manha", tema=None, palavras=(165, 185), estilo_titulo="busca"):
    """estilo_titulo: 'busca' (como as pessoas pesquisam) ou 'sentimento' — alternados dia a dia no YouTube (27/12/2026)."""
    nome, tema = (tema, tema) if isinstance(tema, str) else (tema or escolher_tema(periodo))
    quando, saudacao = PERIODO[periodo]
    aberturas = ler(EST / "aberturas.json", [])
    pedido = f"""Nome da oração: {nome}. Tema: {tema}. Horário: {quando}.
Escreva o texto FALADO com {palavras[0]} a {palavras[1]} palavras (o vídeo tem ~65 s com voz lenta).
NÃO repita nenhuma destas aberturas recentes: {json.dumps(aberturas[-10:], ensure_ascii=False)}
Responda só em JSON:
{{"titulo": "{(TITULO_SENTIMENTO if estilo_titulo == "sentimento" else TITULO_BUSCA.format(nome=nome))}",
 "versiculo_ref": "SÓ com números, ex.: Salmos 23:1 ou Filipenses 4:7 (este aparece escrito na tela)",
 "frase_tela": "a ideia do versículo em até 12 palavras, com suas palavras",
 "texto": "texto falado",
 "descricao": "2 linhas para a descrição, com o nome da oração",
 "hashtags": ["5 a 7 hashtags ESPECÍFICAS deste tema e sentimento, as mais importantes primeiro (ex.: #ansiedade #paz #sono #oraçãodanoite), variando; pode incluir #oração no fim"]}}"""
    sistema = SISTEMA.replace("{saudacao}", saudacao)
    errado = [x for p, (q, sd) in PERIODO.items() if p != periodo for x in (q, sd)]
    usadas = {" ".join(a.lower().split()[:5]) for a in aberturas[-10:]}
    primeiras = {a.lower().split()[0] for a in aberturas[-2:] if a.split()}
    for tentativa in range(4):
        r = json.loads(gerar(pedido, sistema=sistema, json_saida=True))
        txt = r.get("texto", "").lower()
        inicio = " ".join(txt.split()[:5])
        problemas = []
        if len(txt.split()) < palavras[0] - 15:
            problemas.append(f"escreva PELO MENOS {palavras[0]} palavras")
        if not problemas:   # conferência bíblica (mantida de 14/12): a citação tem que bater com o versículo
            try:
                ck = json.loads(gerar(f"Bible check. Reference given: {r.get('versiculo_ref')}. Portuguese prayer text: \"{r.get('texto', '')}\". "
                                      "Does every Bible quote or paraphrase in the text match the book/chapter it is attributed to (any common "
                                      'translation)? Answer JSON: {"ok": true/false, "correto": "the right reference if wrong, else empty"}',
                                      sistema="You are a careful Bible scholar.", json_saida=True, max_tokens=200))
                if not ck.get("ok"):
                    problemas.append("a citação bíblica não corresponde à referência" + (f" (o certo é {ck['correto']}: corrija no texto e no versiculo_ref)" if ck.get("correto") else "; use um versículo de que tenha certeza"))
            except Exception as e:
                print("conferência bíblica indisponível:", str(e)[:80])
        if any(e in txt for e in errado):
            problemas.append("não use saudação de outro horário")
        if txt.startswith(("bom dia", "boa tarde", "boa noite")) or "posso orar por você" in txt[:80] or inicio in usadas or (txt.split() or [""])[0] in primeiras:
            problemas.append("comece de um jeito NOVO, ligado ao tema, sem 'bom dia/posso orar por você'")
        if "nome" not in txt:
            problemas.append("peça o nome da pessoa e o de quem ela quer abençoar")
        if "inscrev" not in txt[-400:] and "siga" not in txt[-400:]:
            problemas.append("no final peça para seguir e se inscrever no canal")
        if not problemas:
            break
        pedido += "\nATENÇÃO, refaça: " + "; ".join(problemas) + "."
    salvar(EST / "aberturas.json", (aberturas + [" ".join(r.get("texto", "").split()[:12])])[-30:])
    r.update({"tema": tema, "nome_oracao": nome, "periodo": periodo})
    return r


if __name__ == "__main__":
    import sys
    print(json.dumps(criar(sys.argv[1] if len(sys.argv) > 1 else "manha"), ensure_ascii=False, indent=1))


# 30/12/2026: datas especiais (só nesses dias; depois volta ao normal sozinho)
ESPECIAIS = {"12-31": ("Oração de Fim de Ano", "agradecer a Deus por tudo o que viveu neste ano, entregar a Ele as dores e as perdas, e se despedir do ano em paz"),
             "01-01": ("Oração para Começar o Ano Novo", "começar o ano novo com fé, paz, amor, alegria, saúde, realizações e a luz de Deus em cada dia")}


def especial():
    from datetime import datetime
    from comum import BRT
    return ESPECIAIS.get(datetime.now(BRT).strftime("%m-%d"))
