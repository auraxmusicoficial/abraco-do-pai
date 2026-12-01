"""E-books do Abraço do Pai (01/12/2026) — divulgação suave: uma linha na legenda (link na bio), o link na descrição do
YouTube e uma menção falada só no fim da oração longa. Nunca no áudio dos Shorts."""
LINK = "https://entr.ai/abracodopaioficial"
GRATIS_DIFICEIS = "Orações para Momentos Difíceis"
GRATIS_DIA = "Orações para um Dia Abençoado"
CURA = "Oração Que Cura"
DEVOCIONAL = "Guia Devocional 21 Dias com Deus"

DIFICEIS = ("medo", "ansiedade", "consolo", "luto", "dor", "força", "esperança", "tristeza", "solidão", "desistir", "angústia")
CURA_T = ("cura", "saúde", "libertação", "liberta", "doença")
DEVOC_T = ("fé", "recomeço", "perdão", "sabedoria", "milagre", "amor de deus", "caminhos")


def escolher(r):
    """Devolve (e-book grátis para a legenda, e-book recomendado para a descrição do YouTube)."""
    t = f"{r.get('nome_oracao', '')} {r.get('tema', '')}".lower()
    gratis = GRATIS_DIFICEIS if any(k in t for k in DIFICEIS + CURA_T) else GRATIS_DIA
    if any(k in t for k in CURA_T):
        pago = CURA
    elif any(k in t for k in DEVOC_T):
        pago = DEVOCIONAL
    else:
        pago = None
    return gratis, pago


def linha_legenda(r):
    gratis, _ = escolher(r)
    return f"📖 Tem um e-book GRÁTIS \"{gratis}\" para você no link da bio."


def bloco_descricao(r):
    gratis, pago = escolher(r)
    txt = f"📖 E-book GRÁTIS \"{gratis}\": {LINK}"
    if pago:
        txt += f"\n✨ Para ir mais fundo: \"{pago}\" — também no link."
    return txt
