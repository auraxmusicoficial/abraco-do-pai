"""ORAÇÃO LONGA DIÁRIA (10–15 min, horizontal 16:9) — para somar horas assistidas no YouTube (Shorts não contam).
Visual: vídeos e imagens do Pixabay (grátis, uso comercial) com filtro de tema + conferência do Gemini, sem repetir
(estado/pixabay_usados.json); imagens ganham o efeito 3D. Voz Algieba em partes, música original, legendas embaixo,
capa 1280x720 e capítulos na descrição. Uso: python3 longa.py [teste]"""
import base64, json, os, random, re, subprocess, sys, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from comum import BRT, EST, FONTES, RAIZ, dur, ler, run, salvar
from ia import gerar
import ebooks

W, H, FPS = 1920, 1080, 30
HORA = "18:30"
PROIBIDO = re.compile(r"christmas|xmas|nativity|santa|ornament|halloween|easter egg|bunny|blood|zombie|skull|horror|statue of "
                      r"liberty|toy|figurine|lego|cartoon|anime|money|bitcoin|politic|flag|text|quote|typography|card|banner", re.I)
# (as imagens escuras/assustadoras e as com cidade/prédios saem pela conferência do Gemini)
BUSCAS_VID = ["jesus", "jesus christ", "jesus walking", "praying hands", "pray", "cross sunrise", "heaven light", "god light clouds",
              "worship", "bible", "candle light", "sunrise clouds", "dove flying", "peaceful nature light", "church light"]
BUSCAS_IMG = ["jesus", "jesus christ", "jesus praying", "jesus light", "jesus shepherd", "jesus heaven", "praying hands light",
              "cross sunset", "bible light", "heaven clouds light"]
SECOES = [("Abertura", "acolhimento, apresentar a oração, pedir o nome nos comentários"),
          ("Pela sua vida", "entregar a vida, o coração e as preocupações a Deus"),
          ("Pela família", "proteção e união da família, filhos, casa"),
          ("Pela saúde", "cura do corpo, da mente e das emoções"),
          ("Pelo trabalho e provisão", "trabalho, contas, portas abertas"),
          ("Pela paz", "ansiedade, medo, paz que excede o entendimento"),
          ("Gratidão e bênção final", "agradecer, abençoar, Amém, pedir para compartilhar e seguir o canal")]


def pixabay(tipo, q, pagina=1):
    k = os.environ["PIXABAY_KEY"]
    base = "https://pixabay.com/api/videos/" if tipo == "video" else "https://pixabay.com/api/"
    extra = "" if tipo == "video" else "&orientation=horizontal&min_width=1920&image_type=photo"
    url = f"{base}?key={k}&q={urllib.parse.quote(q)}&per_page=60&page={pagina}&safesearch=true{extra}"
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60)).get("hits", [])


def baixar(url, saida):
    subprocess.run(["curl", "-sL", "-A", "Mozilla/5.0", "--max-time", "180", "-o", str(saida), url], check=True)
    return saida


def candidatos(rnd, n_vid, n_img):
    usados = set(ler(EST / "pixabay_usados.json", []))
    vids, imgs = [], []
    for q in rnd.sample(BUSCAS_VID, len(BUSCAS_VID)):
        for h in pixabay("video", q, rnd.randint(1, 3)):
            v = h["videos"].get("large") or {}
            if h["id"] in usados or PROIBIDO.search(h.get("tags", "")) or v.get("width", 0) < 1920 or h.get("duration", 0) < 6:
                continue
            if all(h["id"] != x["id"] for x in vids):
                vids.append({"id": h["id"], "url": v["url"], "thumb": h["videos"]["medium"].get("thumbnail") or v.get("thumbnail"),
                             "tags": h.get("tags", ""), "dur": h["duration"]})
        if len(vids) >= n_vid * 2:
            break
    for q in rnd.sample(BUSCAS_IMG, len(BUSCAS_IMG)):
        for h in pixabay("imagem", q, rnd.randint(1, 4)):
            if h["id"] in usados or PROIBIDO.search(h.get("tags", "")) or any(h["id"] == x["id"] for x in imgs):
                continue
            imgs.append({"id": h["id"], "url": h["largeImageURL"], "thumb": h["webformatURL"], "tags": h.get("tags", "")})
        if len(imgs) >= n_img * 2:
            break
    rnd.shuffle(vids); rnd.shuffle(imgs)
    return vids[: n_vid * 2], imgs[: n_img * 2]


def aprovar(itens, pasta):
    """Gemini olha as miniaturas e diz quais servem para um vídeo de oração cristã (bonitas, sem texto, no tema)."""
    k = os.environ.get("GEMINI_KEY")
    if not k or not itens:
        return itens
    partes = []
    for i, it in enumerate(itens):
        f = Path(pasta) / f"mini_{i}.jpg"
        try:
            baixar(it["thumb"], f); partes.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(f.read_bytes()).decode()}})
        except Exception:
            partes.append({"text": f"[{i}: sem miniatura]"})
    partes.append({"text": f"These {len(itens)} thumbnails (index 0..{len(itens) - 1}, in order) are candidates for a calm Christian prayer "
                           "video. Approve only beautiful, reverent images that fit (Jesus, prayer, light, cross, heaven, peaceful nature, Bible, "
                           "candles). Reject: dark or sad/scary faces, crown of thorns close-ups, city buildings, drawings, paintings, cartoons or 3D renders, double exposures, written text/watermarks, Christmas/nativity toys, scary or bloody, low quality, unrelated. "
                           'Return JSON only: {"ok": [indexes]}'})
    corpo = {"contents": [{"role": "user", "parts": partes}],
             "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "mediaResolution": "MEDIA_RESOLUTION_LOW"}}
    for m in ("gemini-flash-latest", "gemini-3-flash-preview", "gemini-flash-lite-latest"):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                json.dumps(corpo).encode(), {"Content-Type": "application/json"}), timeout=180))
            ok = json.loads("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])).get("ok", [])
            return [itens[i] for i in ok if 0 <= int(i) < len(itens)]
        except Exception as e:
            print("conferência", m, "falhou:", str(e)[:120])
    return itens


def roteiro(rnd):
    """Escreve seção por seção (pedir tudo de uma vez sai curto demais)."""
    import roteiro as rt
    nome, tema = rt.especial() or rnd.choice(rt.ORACOES)
    base = (f'Oração longa do canal cristão "Abraço do Pai" (YouTube, ~12 minutos), português do Brasil. Nome da oração: "{nome}" '
            f"(foco principal: {tema}). Quem fala é um NARRADOR que ora pela pessoa (NUNCA em primeira pessoa como Jesus ou Deus). "
            "Tom manso, acolhedor, reverente; sem promessas absolutas; frases curtas com pausas (use reticências ...). Sem emojis.")
    import roteiro as _rt
    recentes = [x.get("titulo", "") for x in ler(EST / "longas.json", [])[-20:]]
    meta = json.loads(gerar(base + "\nTÍTULO: emocional e direto, que crie conexão com quem está sofrendo, E com as palavras que as pessoas "
                                   "buscam no YouTube (ex.: 'oração para dormir', 'oração da madrugada', 'oração pela família'); até 12 palavras; "
                                   "sem promessas que não se cumprem. Exemplos do estilo (não copie): 'Oração Para Dormir em Paz | Entregue Tudo a "
                                   "Deus Esta Noite', 'Oração Para Quem Está Passando Pela Pior Fase da Vida', 'Oração da Madrugada Para Quem Não "
                                   "Consegue Dormir', 'Oração Para Quando a Ansiedade Não Deixa Respirar'. NÃO use o modelo '— 12 Minutos de...'. "
                                   f"Não repita estes títulos recentes: {json.dumps(recentes, ensure_ascii=False)}\n"
                                   f'Responda só em JSON: {{"titulo": "...", "descricao": "3 linhas", "hashtags": ["#oração", "... 6 no total"]}}',
                            json_saida=True))
    if isinstance(meta, list):
        meta = meta[0] if meta and isinstance(meta[0], dict) else {}
    secoes, anterior = [], ""
    for i, (sec, foco) in enumerate(SECOES):
        extra = ""
        if i == 0:
            extra = "Diga o nome da oração logo no começo e peça para escrever nos comentários o nome da pessoa e de quem ela quer abençoar. "
        if i == len(SECOES) - 1:
            extra = ("Termine com Amém. Depois do Amém, numa frase curta e carinhosa (sem tom de venda), diga que deixou no link da descrição "
                     "um e-book gratuito com mais orações. Peça para compartilhar e se inscrever. A ÚLTIMA frase deve convidar a pessoa a "
                     "continuar orando agora na próxima oração do canal, que aparece na tela (ex.: 'e não vá embora ainda... a próxima "
                     "oração já está aqui na tela, para continuarmos orando juntos'). NUNCA termine com 'tchau', 'até a próxima', 'até amanhã' "
                     "nem 'obrigado por assistir'. ")
        pedido = (base + f"\nEscreva AGORA só a parte \"{sec}\" ({foco}). {extra}Continue naturalmente de onde parou "
                  f"(final da parte anterior: \"{anterior[-300:]}\"). Cite UM versículo com palavras próprias e referência POR EXTENSO "
                  "(ex.: 'como diz o Salmo noventa e um'), diferente das partes anteriores. ESCREVA ENTRE 230 E 270 PALAVRAS. "
                  "Responda só o texto falado, sem título.")
        texto = ""
        for t in range(3):
            texto = gerar(pedido, max_tokens=2500).strip().strip('"')
            if len(texto.split()) >= 200:
                break
            pedido += " ATENÇÃO: ficou curto, escreva pelo menos 230 palavras."
        secoes.append({"nome": sec, "texto": texto}); anterior = texto
    return {"titulo": meta.get("titulo") or f"{nome} Poderosa", "descricao": meta.get("descricao") or nome,
            "hashtags": meta.get("hashtags") or ["#oração", "#deus", "#jesus"], "secoes": secoes, "nome_oracao": nome, "tema": tema}


def legendas(secoes_t, saida):
    """Legenda embaixo, frase por frase (horizontal)."""
    def ts(s):
        return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"
    linhas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
              "Style: L,Lora,62,&H00FFFFFF,&H00301808,&H64000000,1,0,1,3,1,2,160,160,70", "", "[Events]",
              "Format: Layer, Start, End, Style, Text"]
    for ini, d, texto in secoes_t:
        fs = [f.strip() for f in re.split(r"(?<=[.!?…])\s+", texto.replace("...", "…")) if f.strip()]
        pesos = [len(f) + 8 for f in fs]; soma = sum(pesos) or 1; t = ini
        for f, p in zip(fs, pesos):
            dd = d * p / soma
            partes, atual = [], ""   # quebra por palavras, no máx. ~70 letras por legenda
            for pal in f.split():
                if len(atual) + len(pal) > 70 and atual:
                    partes.append(atual); atual = pal
                else:
                    atual = (atual + " " + pal).strip()
            partes.append(atual)
            for k, pt in enumerate(partes):
                a = t + dd * k / len(partes); b = t + dd * (k + 1) / len(partes)
                linhas.append(f"Dialogue: 0,{ts(a)},{ts(b)},L,{{\\fad(200,200)}}{pt.replace(chr(10), ' ')}")
            t += dd
    Path(saida).write_text("\n".join(linhas), encoding="utf-8")


# Capas VARIADAS (combinado com Felipe em 16/12/2026): de 9/12 em diante todas as capas eram o mesmo rosto de Jesus de frente e as
# visualizações caíram. Agora cada tema ganha uma cena diferente e o robô evita repetir a cena (e a "cara") das últimas capas.
CENAS = {
    "maos": "close-up of weathered hands clasped in prayer over an old open Bible on a wooden table, warm window light, dust in the air",
    "familia": "a family of four embracing on a hill at golden sunset, seen from behind, long warm shadows, wheat field",
    "porta": "warm golden light pouring through a half-open old wooden door into a dark stone room, rays of light on the floor",
    "caminho": "a narrow path through a golden wheat field at sunrise leading to a distant light, soft mist",
    "ovelha": "Jesus Christ carrying a small white lamb on his shoulders, seen from the side, green hills at dawn, white linen robe",
    "ceu": "majestic sunbeams breaking through dark clouds over mountains at sunrise, dramatic sky, small figure praying on a rock",
    "vela": "a single candle flame glowing beside an open Bible in a dark quiet room at night, warm cozy light",
    "mar": "Jesus Christ walking on a calm sea at dawn, seen from a distance, golden reflection on the water, mist",
    "oracao": "a woman kneeling in prayer in a sunlit old chapel, side view, eyes closed, light through stained windows",
    "cruz": "a simple wooden cross on a green hill at golden sunrise, sky full of light, peaceful",
    "getsemani": "Jesus Christ praying in the garden of olive trees at night, side profile, kneeling by a rock, soft lantern light",
    "crianca": "a child sleeping peacefully in a cozy bed, soft moonlight through the window, a small cross on the wall",
    "pomba": "a white dove flying through golden light rays in a blue sky, soft clouds",
    "mao_estendida": "the hand of Jesus Christ reaching out toward the viewer, white linen sleeve, warm golden light, face softly out of focus",
}
TEMA_CENAS = [("filh", ["crianca", "familia"]), ("famíl", ["familia", "crianca"]), ("casament", ["familia", "maos"]),
              ("consol", ["maos", "vela"]), (r"dor\b", ["maos", "vela"]), ("libert", ["porta", "cruz"]), ("prote", ["ovelha", "ceu"]),
              ("paz", ["mar", "vela"]), ("dorm", ["vela", "crianca"]), ("noite", ["vela", "getsemani"]), ("madrugada", ["vela", "getsemani"]),
              ("milagre", ["ceu", "mao_estendida"]), ("cura", ["mao_estendida", "maos"]), ("medo", ["mar", "caminho"]),
              ("ansied", ["mar", "caminho"]), ("perdão", ["cruz", "maos"]), ("esperan", ["caminho", "pomba"]),
              ("sabedor", ["vela", "getsemani"]), ("amor", ["mao_estendida", "familia"]), ("gratid", ["ceu", "oracao"]),
              ("prosper", ["caminho", "porta"]), ("emprego", ["porta", "caminho"]), ("fé", ["oracao", "ceu"])]


def _cena(nome, recentes, tentativa=0):
    n = (nome or "").lower(); pref = []
    for k, cs in TEMA_CENAS:
        if re.search(r"\b" + k, n):
            pref += [c for c in cs if c not in pref]
    livres = [c for c in pref if c not in recentes] + [c for c in CENAS if c not in recentes and c not in pref]
    return (livres or list(CENAS))[min(tentativa, len(livres or CENAS) - 1)]


def _assinatura(arquivo):
    """'Impressão digital' pequena da imagem para saber se ficou parecida com capas recentes."""
    from PIL import Image
    im = Image.open(arquivo).convert("L").resize((9, 8))
    px = list(im.getdata())
    return "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))


def fundo_capa(saida, nome=""):
    """Fundo da capa criado pela IA (Cloudflare do canal), com uma cena diferente para cada tema e sem repetir as últimas capas."""
    import base64
    if not (os.environ.get("CF_ACCOUNT_ID") and os.environ.get("CF_API_TOKEN")):
        return None
    hist = ler(EST / "capas.json", [])
    recentes = [h["cena"] for h in hist[-5:]]
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
    for tent in range(3):
        cena = _cena(nome, recentes, tent)
        prompt = ("photorealistic cinematic photograph, ultra realistic, emotional and reverent Christian image: " + CENAS[cena] +
                  ". Main subject in the upper two thirds, calm darker space at the bottom for text, soft warm golden tones, shot on an 85mm lens, "
                  "no text, no letters, not a painting, no halo ring. If Jesus appears he is dignified, fully clothed, gentle, no blood, no wounds")
        out = subprocess.run(["curl", "-sS", "--max-time", "150", url, "-H", f"Authorization: Bearer {os.environ['CF_API_TOKEN']}",
                              "-F", f"prompt={prompt}", "-F", "width=1344", "-F", "height=768", "-F", f"seed={random.randint(1, 99999)}"],
                             capture_output=True, text=True).stdout
        try:
            img = (json.loads(out).get("result") or {}).get("image")
            if not img:
                continue
            Path(saida).write_bytes(base64.b64decode(img))
            ass = _assinatura(saida)
            if any(sum(a != b for a, b in zip(ass, h.get("ass", ""))) < 14 for h in hist[-8:] if h.get("ass")):
                print("capa parecida demais com uma recente: faço outra"); recentes.append(cena); continue
            salvar(EST / "capas.json", (hist + [{"nome": nome, "cena": cena, "ass": ass}])[-40:])
            print("capa: cena", cena)
            return saida
        except Exception as e:
            print("AVISO fundo da capa:", e)
    return None


def capa(r, imagem, saida):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    imagem = fundo_capa(Path(saida).with_name("fundo_capa.jpg"), r.get("nome_oracao", "")) or imagem   # foto realista criada pela IA; o banco só se ela falhar
    im = Image.open(imagem).convert("RGB"); CW, CH = 1280, 720
    esc = max(CW / im.width, CH / im.height); im = im.resize((int(im.width * esc) + 1, int(im.height * esc) + 1))
    im = im.crop(((im.width - CW) // 2, (im.height - CH) // 2, (im.width - CW) // 2 + CW, (im.height - CH) // 2 + CH))
    sombra = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); ImageDraw.Draw(sombra).rectangle((0, CH - 330, CW, CH), fill=(0, 0, 0, 170))
    im = Image.alpha_composite(im.convert("RGBA"), sombra.filter(ImageFilter.GaussianBlur(50))).convert("RGB")
    d = ImageDraw.Draw(im); fonte = str(Path(FONTES) / "Lora-Variable.ttf")
    f = ImageFont.truetype(fonte, 92)
    try:
        f.set_variation_by_axes([700])
    except Exception:
        pass
    txt = r["nome_oracao"].upper(); palavras = txt.split(); linhas, atual = [], ""
    for p in palavras:
        if d.textlength((atual + " " + p).strip(), font=f) > CW - 100 and atual:
            linhas.append(atual); atual = p
        else:
            atual = (atual + " " + p).strip()
    linhas.append(atual); y = CH - 130 - len(linhas) * 104
    for l in linhas:
        d.text(((CW - d.textlength(l, font=f)) / 2, y), l, font=f, fill=(255, 225, 140), stroke_width=5, stroke_fill=(30, 15, 0)); y += 104
    from render import data_extenso
    f2 = ImageFont.truetype(fonte, 46); dt = data_extenso(r.get("data")) + "  •  Abraço do Pai"
    d.text(((CW - d.textlength(dt, font=f2)) / 2, y + 12), dt, font=f2, fill=(255, 255, 255), stroke_width=3, stroke_fill=(30, 15, 0))
    im.save(saida, quality=90)


def segmento_video(v, saida, seg):
    bruto = Path(saida).with_suffix(".src.mp4"); baixar(v["url"], bruto)
    ini = max(0.0, min(v["dur"] - seg - 0.5, 1.0))
    run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-ss", f"{ini:.2f}", "-i", bruto, "-t", f"{seg:.2f}", "-an",
         "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,eq=saturation=0.95:gamma=1.04",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", saida])
    bruto.unlink(missing_ok=True)


def main():
    teste = "teste" in sys.argv
    data = datetime.now(BRT).strftime("%Y-%m-%d")
    reg = ler(EST / "longas.json", [])
    if not teste and any(x["data"] == data for x in reg):
        print("oração longa de hoje já feita"); return
    rnd = random.Random(f"{data}-abraco-longa")   # sorteio próprio de cada canal (tema e vídeos diferentes dos outros canais)
    pasta = RAIZ / "saida" / f"longa_{data}"; tmp = pasta / "tmp"; tmp.mkdir(parents=True, exist_ok=True)
    r = roteiro(rnd); r["data"] = data; print("roteiro:", r["titulo"], sum(len(s["texto"].split()) for s in r["secoes"]), "palavras")
    import voz, trilha, profundidade
    profundidade.VISUAL = "foto"   # a oração longa mantém o visual realista
    partes, secoes_t, t = [], [], 0.0
    for i, s in enumerate(r["secoes"]):
        a = tmp / f"voz{i}.wav"; voz.falar(s["texto"], a)
        import time; time.sleep(22)   # limite por minuto da voz grátis
        d = dur(a); secoes_t.append((t + 0.6, d, s["texto"])); t += d + 1.6; partes.append(a)
    total = t + 4
    # junta as partes da voz com 1,6 s de silêncio entre elas
    lista = tmp / "voz.txt"; sil = tmp / "sil.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1.6", sil])
    lista.write_text("".join(f"file '{p}'\nfile '{sil}'\n" for p in partes))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista, "-ar", "44100", "-ac", "1", tmp / "voz.wav"])
    trilha.gerar(tmp / "trilha.wav", total + 2, semente=rnd.randint(0, 10 ** 6))
    # visual: ~60% vídeos, ~40% imagens 3D, 9–12 s cada, sem repetir
    nseg = int(total // 10) + 1; n_vid = int(nseg * 0.6) + 2; n_img = nseg - n_vid + 4
    vids, imgs = candidatos(rnd, n_vid, n_img)
    vids = aprovar(vids[:40], tmp); imgs = aprovar(imgs[:40], tmp)
    print(f"aprovados: {len(vids)} vídeos, {len(imgs)} imagens (precisa de ~{nseg})")
    fila = []
    for k in range(nseg):
        if (k % 5 in (1, 3) and imgs) or not vids:
            fila.append(("img", imgs.pop(0))) if imgs else None
        else:
            fila.append(("vid", vids.pop(0)))
    fila = [f for f in fila if f]
    if len(fila) < 12:
        raise RuntimeError("poucas imagens/vídeos aprovados para a oração longa")
    seg = total / len(fila); xf = 1.0; clipes, usados, capa_img = [], [], None
    for i, (tipo, it) in enumerate(fila):
        c = tmp / f"c{i:03d}.mp4"
        try:
            if tipo == "vid":
                segmento_video(it, c, seg + xf)
            else:
                f = tmp / f"img{i}.jpg"; baixar(it["url"], f)
                capa_img = capa_img or f
                profundidade.clipe(f, c, seg + xf, "noite" if i % 4 == 0 else "manha", semente=i, W=W, H=H)
            if dur(c) < seg + xf - 0.15:   # trecho curto desalinha as emendas: completa congelando o último quadro
                c2 = c.with_suffix(".pad.mp4")
                run(["ffmpeg", "-y", "-v", "error", "-i", c, "-vf", f"tpad=stop_mode=clone:stop_duration={seg + xf:.2f}",
                     "-t", f"{seg + xf:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", c2])
                c2.replace(c)
            clipes.append(c); usados.append(it["id"])
        except Exception as e:
            print("trecho falhou, repito o anterior:", e)
            if clipes:
                import shutil; shutil.copy(clipes[-1], c); clipes.append(c)
    if len(clipes) < len(fila) * 0.8:
        raise RuntimeError("muitos trechos falharam na oração longa")
    # emenda com fade em lotes de 8 trechos (um ffmpeg com 70 entradas estoura a memória), depois junta os lotes
    lotes, LOTE = [], 8
    for b in range(0, len(clipes), LOTE):
        grupo = clipes[b:b + LOTE]; ent, fc, ant = [], "", "0:v"
        for c in grupo:
            ent += ["-i", str(c)]
        for i in range(1, len(grupo)):
            fc += f"[{ant}][{i}:v]xfade=transition=fade:duration={xf}:offset={seg * i:.2f}[x{i}];"; ant = f"x{i}"
        saida_lote = tmp / f"lote{b // LOTE:02d}.mp4"
        dur_lote = seg * len(grupo)
        fc += f"[{ant}]trim=0:{dur_lote:.2f},setpts=PTS-STARTPTS[v]"
        run(["ffmpeg", "-y", "-v", "error", *ent, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), saida_lote])
        lotes.append(saida_lote)
    lista_v = tmp / "lotes.txt"; lista_v.write_text("".join(f"file '{l}'\n" for l in lotes))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista_v, "-c", "copy", tmp / "visual.mp4"])
    ass = tmp / "leg.ass"; legendas(secoes_t, ass)
    ent = ["-i", str(tmp / "visual.mp4"), "-i", str(tmp / "voz.wav"), "-i", str(tmp / "trilha.wav")]
    fc = (f"[0:v]trim=0:{total:.2f},ass='{ass}':fontsdir={FONTES}[v];[1:a]adelay=600|600,apad[vz];"
          f"[2:a]volume=0.18,afade=t=out:st={total - 4:.2f}:d=4[mu];[vz][mu]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total:.2f}[a]")
    video = pasta / "longa.mp4"
    run(["ffmpeg", "-y", "-v", "error", *ent, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-g", "60", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", video])
    capa(r, capa_img or (tmp / "img1.jpg"), pasta / "capa.jpg")
    print(f"ok longa: {r['titulo']} ({dur(video) / 60:.1f} min)")
    if teste:
        return
    salvar(EST / "pixabay_usados.json", (ler(EST / "pixabay_usados.json", []) + usados)[-3000:])
    capitulos = "\n".join(f"{int(a // 60)}:{int(a % 60):02d} {s['nome']}" for (a, _, _), s in zip([(0, 0, 0)] + secoes_t[1:], r["secoes"]))
    tags_hash = " ".join(h if h.startswith("#") else "#" + h for h in r.get("hashtags", []))
    desc = (f"{r.get('descricao', '')}\n\n🙏 Escreva nos comentários o seu nome e o nome de quem você quer abençoar.\n"
            f"👍 Compartilhe com quem precisa.\n🔔 Inscreva-se para receber uma oração todos os dias.\n\n{capitulos}\n\n"
            f"{ebooks.bloco_descricao(r)}\n\nImagens e vídeos: Pixabay (licença livre).\n\n{tags_hash}")
    import live
    if live.dia_de_live(data):   # terça, quinta e domingo: a oração longa vira a live das 21h (não sobe como vídeo comum)
        import redes
        url = redes.hospedar(video, data, "longa.mp4")
        r["_ebook"] = ebooks.bloco_descricao(r)
        bid = live.preparar(data, r, url, round(dur(video) / 60 + 0.2, 1), pasta / "capa.jpg")
        reg.append({"data": data, "live_id": bid, "titulo": r["titulo"], "min": round(dur(video) / 60, 1)})
        salvar(EST / "longas.json", reg)
        subprocess.run("git add estado && git -c user.name=robo -c user.email=robo@users.noreply.github.com commit -qm 'orações: live agendada' "
                       "&& for i in 1 2 3; do git -c user.name=robo -c user.email=robo@users.noreply.github.com pull -q --rebase && git push -q && break; sleep 5; done", shell=True, cwd=RAIZ)
        try:
            from main import avisar
            avisar(f"Live de hoje agendada para 21h: {r['nome_oracao']} ({dur(video) / 60:.0f} min)")
        except Exception:
            pass
        return
    hh, mm = map(int, HORA.split(":"))
    quando = datetime.strptime(data, "%Y-%m-%d").replace(hour=hh, minute=mm, tzinfo=BRT)
    if quando < datetime.now(BRT) + timedelta(minutes=30):
        quando = datetime.now(BRT) + timedelta(minutes=40)
    from youtube import enviar, capa as enviar_capa
    vid = enviar(video, r["titulo"][:100], desc, ["oração", "oração poderosa", r["nome_oracao"].lower(), "oração longa", "deus", "jesus", "fé"],
                 quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    if os.environ.get("BUFFER_KEY"):   # também na página do Facebook (meta de 1 milhão em 30 dias, 23/12/2026)
        try:
            import redes
            fb = redes.agendar_facebook(redes.hospedar(video, data, "longa.mp4"),
                                        f"{r['titulo']} 🙏\n\n{r.get('descricao', '')}\n\n🙏 Escreva nos comentários o seu nome e o de quem você quer "
                                        f"abençoar.\n👍 Compartilhe com quem precisa.\n\n{tags_hash}",
                                        quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
            r["_facebook"] = fb
        except Exception as e:
            print("AVISO Facebook (oração longa) falhou:", e)
    try:
        enviar_capa(vid, pasta / "capa.jpg")
    except Exception as e:
        print("AVISO capa:", e)
    reg.append({"data": data, "video_id": vid, "titulo": r["titulo"], "min": round(dur(video) / 60, 1)})
    salvar(EST / "longas.json", reg)
    subprocess.run("git add estado && git -c user.name=robo -c user.email=robo@users.noreply.github.com commit -qm 'orações: longa' "
                   "&& for i in 1 2 3; do git -c user.name=robo -c user.email=robo@users.noreply.github.com pull -q --rebase && git push -q && break; sleep 5; done", shell=True, cwd=RAIZ)
    try:
        from main import avisar
        avisar(f"Oração longa agendada para {HORA}: {r['titulo']} ({dur(video) / 60:.0f} min)")
    except Exception:
        pass


if __name__ == "__main__":
    main()
