"""Roteiro da oração (IA grátis: Groq, com Gemini de reserva). Português do Brasil.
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

SISTEMA = """Você escreve orações para o canal cristão "Abraço do Pai" (Shorts de cerca de 1 minuto), em português do Brasil.
Quem fala é um NARRADOR que ora pela pessoa (NUNCA fale como se fosse Jesus ou Deus em primeira pessoa).
Tom: manso, acolhedor, reverente, nunca agressivo, nunca promessas absolutas de cura ou dinheiro, nada de medo ou culpa.
Estrutura:
1) GANCHO nos primeiros 3 segundos: no máximo 12 palavras, falando DIRETO com a dor ou a situação de quem assiste, no estilo pedido
   no gancho de cada vídeo (muda sempre).
   Diga o NOME DA ORAÇÃO na primeira ou segunda frase. NÃO comece com "Bom dia/Boa tarde/Boa noite" nem "posso orar por você";
   uma saudação do horário pode aparecer no meio, de forma natural, e só a do horário certo ({saudacao}).
2) convite curto para escrever nos comentários O SEU NOME e o nome de quem a pessoa quer abençoar;
3) a oração em si, falando com Deus ("Senhor...", "Pai..."), pessoal e realista (cansaço, preocupações, família, trabalho),
   citando com palavras próprias UM versículo (referência POR EXTENSO, ex.: "como diz o Salmo vinte e três");
4) "Amém";
5) logo depois do Amém: "Se você recebe esta oração, escreva nos comentários: '<FRASE>'" (a FRASE é curta, de 3 a 6 palavras,
   ligada ao tema, exatamente igual ao campo frase_comentario); depois peça para compartilhar com quem precisa e para SE INSCREVER
   no canal para receber uma oração todos os dias; a ÚLTIMA frase é de acolhimento (ex.: "e lembre-se: você não está caminhando sozinho").
   NUNCA termine com "tchau", "até a próxima" ou "obrigado por assistir".
Frases curtas, com pausas (use reticências ... ). Sem emojis no texto falado."""


GANCHOS = ["uma frase curta e direta para a dor (ex.: 'Você está cansado de lutar sozinho... eu sei.')",
           "uma cena pequena e concreta do dia a dia (ex.: 'A conta em cima da mesa... e o coração apertado.')",
           "uma pergunta curta que toca fundo (ex.: 'Quem cuida de você quando você cuida de todo mundo?')",
           "uma verdade de Deus dita com força e carinho (ex.: 'Deus não esqueceu do seu pedido.')",
           "falando como um amigo do lado (ex.: 'Ei... respira. Eu vou orar com você agora.')"]
ESTILO_TITULO = ("TÍTULO: direto, emocional e forte, que faça a pessoa pensar 'isso é para mim' na hora: fala COM ela (você, seu, sua, quem) "
                 "sobre uma dor ou situação concreta, nada genérico como 'transforma seu coração'; de 4 a 9 palavras; "
                 "sem promessas que não se cumprem (nada de 'garantido', 'em 24 horas', 'cura certa'). Exemplos do estilo (não copie): "
                 "'Oração Para Quem Não Aguenta Mais', 'Deus Viu Cada Lágrima Sua Esta Semana', 'Não Durma Sem Entregar Isso a Deus', "
                 "'Seu Filho Precisa Desta Oração Hoje', 'Quando a Ansiedade Apertar, Diga Isto', 'Deus Não Esqueceu do Seu Pedido', "
                 "'Você Não Chegou Até Aqui Para Desistir', 'Se a Conta Vence Amanhã, Ore Isto Hoje'. "
                 "PROIBIDO começar com 'Esta Manhã', 'Nesta Tarde', 'Nesta Manhã', 'Esta Oração', 'Antes de Dormir, Faça', 'Antes de'.")
TIT_RUIM = re.compile(r"^(esta manh|nesta tarde|nesta manh|esta noite|nesta noite|esta oraç|antes de)|garantid|24 ?h|cura cert", re.I)


def escolher_tema(periodo):
    usados = ler(EST / "temas_usados.json", [])
    base = NOITE + [o for o in ORACOES if "Medo" in o[0] or "Ansiedade" in o[0] or "Consolo" in o[0]] if periodo == "noite" else ORACOES
    livres = [o for o in base if o[0] not in usados[-14:]] or base
    nome, tema = random.choice(livres)
    salvar(EST / "temas_usados.json", (usados + [nome])[-60:])
    return nome, tema


def criar(periodo="manha", tema=None, palavras=(125, 155)):
    nome, tema = (tema, tema) if isinstance(tema, str) else (tema or escolher_tema(periodo))
    quando, saudacao = PERIODO[periodo]
    aberturas = ler(EST / "aberturas.json", [])
    recentes = [p.get("titulo", "").split(" 🙏")[0] for p in ler(EST / "publicacoes.json", [])[-30:]]
    gancho = random.choice(GANCHOS)
    pedido = f"""Nome da oração: {nome}. Tema: {tema}. Horário: {quando}.
Estilo do gancho da primeira frase: {gancho}.
{ESTILO_TITULO}
O título NÃO pode repetir nem se parecer com estes títulos recentes: {json.dumps(recentes, ensure_ascii=False)}
Escreva o texto FALADO com {palavras[0]} a {palavras[1]} palavras (o vídeo tem cerca de 1 minuto: curto, intenso, sem enrolação).
NÃO repita nenhuma destas aberturas recentes: {json.dumps(aberturas[-10:], ensure_ascii=False)}
Responda só em JSON:
{{"titulo": "título no estilo pedido acima",
 "frase_comentario": "frase curta de 3 a 6 palavras que a pessoa vai escrever nos comentários, ligada ao tema, ex.: 'Senhor, guia meus passos', 'Eu recebo a cura, amém'",
 "versiculo_ref": "SÓ com números, ex.: Salmos 23:1 ou Filipenses 4:7 (este aparece escrito na tela)",
 "frase_tela": "a ideia do versículo em até 12 palavras, com suas palavras",
 "texto": "texto falado",
 "descricao": "2 linhas para a descrição, com o nome da oração",
 "hashtags": ["#oração", "#deus", "#jesus", "... 5 a 7 no total, incluindo uma com o tipo da oração"]}}"""
    sistema = SISTEMA.replace("{saudacao}", saudacao)
    errado = [x for p, (q, sd) in PERIODO.items() if p != periodo for x in (q, sd)]
    usadas = {" ".join(a.lower().split()[:5]) for a in aberturas[-10:]}
    primeiras = {a.lower().split()[0] for a in aberturas[-2:] if a.split()}
    for tentativa in range(4):
        r = json.loads(gerar(pedido, sistema=sistema, json_saida=True))
        txt = r.get("texto", "").lower()
        inicio = " ".join(txt.split()[:5])
        problemas = []
        n = len(txt.split())
        if n < palavras[0] - 15 or n > palavras[1] + 20:
            problemas.append(f"o texto falado deve ter de {palavras[0]} a {palavras[1]} palavras (tem {n})")
        tit = (r.get("titulo") or "").strip()
        if TIT_RUIM.search(tit):
            problemas.append("o título usa um começo proibido ou promessa exagerada; escreva no estilo dos exemplos")
        if tit.lower() in {t.lower() for t in recentes} or any(" ".join(tit.lower().split()[:3]) == " ".join(t.lower().split()[:3]) for t in recentes):
            problemas.append("o título repete ou começa igual a um título recente; crie outro")
        if not re.search(r"\b(você|voce|seu|sua|seus|suas|te|teu|tua|quem)\b", tit, re.I):
            problemas.append("o título deve falar direto com a pessoa (você/seu/sua/quem) sobre uma dor concreta")
        if not problemas:   # conferência bíblica: a citação tem que bater com o versículo
            try:
                ck = json.loads(gerar(f"Bible check. Reference given: {r.get('versiculo_ref')}. Portuguese prayer text: \"{r.get('texto', '')}\". "
                                      "Does every Bible quote or paraphrase in the text match the book/chapter it is attributed to (any common "
                                      'translation)? Answer JSON: {"ok": true/false, "correto": "the right reference if wrong, else empty"}',
                                      sistema="You are a careful Bible scholar.", json_saida=True, max_tokens=200))
                if not ck.get("ok"):
                    problemas.append("a citação bíblica não corresponde à referência" + (f" (o certo é {ck['correto']}: corrija no texto e no versiculo_ref)" if ck.get("correto") else "; use um versículo de que tenha certeza"))
            except Exception as e:
                print("conferência bíblica indisponível:", str(e)[:80])
        if len(re.split(r"(?<=[.!?…])\s", r.get("texto", "").strip())[0].split()) > 14:
            problemas.append("a primeira frase (gancho) deve ter no máximo 12 palavras")
        if any(e in txt for e in errado):
            problemas.append("não use saudação de outro horário")
        if txt.startswith(("bom dia", "boa tarde", "boa noite")) or "posso orar por você" in txt[:80] or inicio in usadas:
            problemas.append("comece de um jeito NOVO, ligado ao tema, sem 'bom dia/posso orar por você'")
        if "nome" not in txt:
            problemas.append("peça o nome da pessoa e o de quem ela quer abençoar")
        if "inscrev" not in txt[-400:] and "siga" not in txt[-400:]:
            problemas.append("no final peça para seguir e se inscrever no canal")
        fc = (r.get("frase_comentario") or "").lower().strip(" '\"“”.")
        if not fc or fc[:12] not in txt[-600:]:
            problemas.append("faltou: depois do Amém, 'Se você recebe esta oração, escreva nos comentários:' com a frase_comentario")
        if not problemas:
            break
        pedido += "\nATENÇÃO, refaça: " + "; ".join(problemas) + "."
    salvar(EST / "aberturas.json", (aberturas + [" ".join(r.get("texto", "").split()[:12])])[-30:])
    r.update({"tema": tema, "nome_oracao": nome, "periodo": periodo})
    if r.get("frase_comentario"):
        r["fim_tela"] = "Escreva nos comentários:\\N“{}”".format(r["frase_comentario"].strip(" '\"“”."))
    return r


if __name__ == "__main__":
    import sys
    print(json.dumps(criar(sys.argv[1] if len(sys.argv) > 1 else "manha"), ensure_ascii=False, indent=1))
