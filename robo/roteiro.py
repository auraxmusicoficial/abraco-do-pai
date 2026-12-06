"""Roteiro da oração (IA grátis: Groq, com Gemini de reserva). Português do Brasil.
Formato que fazia o canal crescer: oração direcionada a quem assiste, gentil, pedindo o nome de alguém nos comentários."""
import json, random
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

SISTEMA = """Você escreve orações para o canal cristão "Abraço do Pai" (Shorts de ~1min45), em português do Brasil.
Quem fala é um NARRADOR que ora pela pessoa (NUNCA fale como se fosse Jesus ou Deus em primeira pessoa).
Tom: manso, acolhedor, reverente, nunca agressivo, nunca promessas absolutas de cura ou dinheiro, nada de medo ou culpa.
Estrutura:
1) GANCHO nos primeiros 3 segundos ligado a um MOMENTO DA ROTINA ou a uma DOR real de quem assiste, mudando a cada vídeo
   (ex.: "Antes de começar o seu dia, pare um minuto e faça esta oração comigo...", "Antes de dormir esta noite, entregue tudo a Deus...",
   "Se hoje você acordou com o coração apertado, esta oração é para você...", "Antes de sair de casa, cubra a sua família com esta oração...").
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


def escolher_tema(periodo):
    usados = ler(EST / "temas_usados.json", [])
    base = NOITE + [o for o in ORACOES if "Medo" in o[0] or "Ansiedade" in o[0] or "Consolo" in o[0]] if periodo == "noite" else ORACOES
    livres = [o for o in base if o[0] not in usados[-14:]] or base
    nome, tema = random.choice(livres)
    salvar(EST / "temas_usados.json", (usados + [nome])[-60:])
    return nome, tema


def criar(periodo="manha", tema=None, palavras=(240, 280)):
    nome, tema = (tema, tema) if isinstance(tema, str) else (tema or escolher_tema(periodo))
    quando, saudacao = PERIODO[periodo]
    aberturas = ler(EST / "aberturas.json", [])
    pedido = f"""Nome da oração: {nome}. Tema: {tema}. Horário: {quando}.
Escreva o texto FALADO com {palavras[0]} a {palavras[1]} palavras (o vídeo tem ~1min45 com voz lenta).
NÃO repita nenhuma destas aberturas recentes: {json.dumps(aberturas[-10:], ensure_ascii=False)}
Responda só em JSON:
{{"titulo": "título com promessa e emoção, de 5 a 9 palavras, que contenha o tipo da oração, no estilo: 'Antes de Dormir, Faça Esta Oração de Proteção', 'Esta Oração é Para Quem Precisa de Cura Hoje', 'Antes de Sair de Casa, Ore Pela Sua Família'",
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
        if len(txt.split()) < palavras[0] - 15:
            problemas.append(f"escreva PELO MENOS {palavras[0]} palavras")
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
