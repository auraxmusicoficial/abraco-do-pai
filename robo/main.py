"""Produção diária do Abraço do Pai — 100% sem Claude (GitHub Actions + IA grátis).
python3 robo/main.py            -> faz os 3 Shorts do dia (manhã 7h, tarde 12h, noite 20h) e agenda no YouTube
python3 robo/main.py teste      -> faz 1 Short e NÃO publica (fica em saida/)"""
import subprocess
import glob, json, os, random, sys, traceback, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from comum import BRT, EST, RAIZ, dur, ler, salvar
import ebooks, render, roteiro, trilha, voz
from youtube import ja_agendado

HORARIOS = {"manha": "07:00", "tarde": "12:00", "noite": "20:00"}
FIXAS = "#oração #deus #jesus #fé"


def imagens(periodo, rnd):
    pint = sorted(glob.glob(str(RAIZ / "assets" / "pinturas" / "*.jpg")))
    pais = sorted(glob.glob(str(RAIZ / "assets" / "paisagens" / "*.jpg")))
    rnd.shuffle(pint); rnd.shuffle(pais)
    escolha = pint[:3] + pais[:3] if pais else pint[:5]
    rnd.shuffle(escolha)
    return escolha or pint


def avisar(msg):
    topico = os.environ.get("NTFY_TOPIC")
    if topico:
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topico}", msg.encode(),
                                                          {"Title": "Abraco do Pai"}), timeout=30)
        except Exception as e:
            print("ntfy falhou:", e)


CALMOS = {"manha": ["sunrise clouds", "morning light forest", "praying hands", "light rays clouds", "dove flying", "sunrise field"],
          "tarde": ["sunlight clouds", "praying hands", "wheat field sun", "light rays", "dove flying", "bible reading"],
          "noite": ["candle flame", "starry sky", "moon clouds night", "candle light", "night sky stars", "praying hands candle"]}


def videos_banco(periodo, pasta, rnd, n=2):
    """2 vídeos curtos do Pixabay, sem gente (céu, vela, mãos orando...), que ainda não usamos."""
    import longa
    pasta.mkdir(parents=True, exist_ok=True)
    usados = set(ler(EST / "pixabay_usados.json", [])); cands = []
    for q in rnd.sample(CALMOS[periodo], len(CALMOS[periodo])):
        for h in longa.pixabay("video", q, rnd.randint(1, 2))[:6]:
            v = h["videos"].get("large") or h["videos"].get("medium") or {}
            if h["id"] in usados or longa.PROIBIDO.search(h.get("tags", "")) or v.get("height", 0) < 1080 or h.get("duration", 0) < 5:
                continue
            if all(c["id"] != h["id"] for c in cands):
                cands.append({"id": h["id"], "url": v["url"], "thumb": h["videos"]["medium"].get("thumbnail") or v.get("thumbnail")})
        if len(cands) >= 8:
            break
    bons = longa.aprovar(cands[:8], pasta)   # o Gemini olha as miniaturas (sem quarto escuro, texto, coisa fora do tema)
    achados = []
    for c in bons[:n]:
        arq = pasta / f"banco{len(achados)}.mp4"
        longa.baixar(c["url"], arq); achados.append(str(arq)); usados.add(c["id"])
    salvar(EST / "pixabay_usados.json", list(usados)[-3000:])
    print("vídeos do banco:", len(achados))
    return achados


def um_short(periodo, data, publicar=True, youtube=True):
    saida = RAIZ / "saida" / f"{data}_{periodo}"; saida.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(f"{data}{periodo}-abraco")   # sorteio próprio de cada canal (nunca igual entre canais)
    estilo = "sentimento" if (youtube and datetime.now(BRT).toordinal() % 2) else "busca"   # alterna dia a dia (27/12/2026)
    r = roteiro.criar(periodo, estilo_titulo=estilo)
    r["data"] = data
    salvar(saida / "roteiro.json", r)
    voz.falar(r["texto"], saida / "voz.wav")
    trilha.gerar(saida / "trilha.wav", dur(saida / "voz.wav") + 6, semente=rnd.randint(0, 10 ** 6))
    originais = []
    import imagens as gerador
    if gerador.disponivel():
        originais = gerador.criar(r, saida / "imagens")
    if not originais:
        print("AVISO: sem imagens originais hoje (Cloudflare indisponível) — usando o acervo")
    elif os.environ.get("PIXABAY_KEY"):
        try:
            r["_videos_banco"] = videos_banco(periodo, saida / "banco", rnd)
        except Exception as e:
            print("AVISO vídeos do banco:", e)
    video = render.montar(r, originais or imagens(periodo, rnd), saida / "voz.wav", saida / "trilha.wav", saida / "short.mp4",
                          saida / "tmp", semente=rnd.randint(0, 10 ** 6), em_ordem=bool(originais))
    capa_img = render.capa(r, originais[0] if originais else imagens(periodo, rnd)[0], saida / "capa.jpg")
    print(f"ok {periodo}: {r['titulo']} ({dur(video):.1f}s)")
    if not publicar:
        return r, None
    hh, mm = map(int, HORARIOS[periodo].split(":"))
    quando = datetime.strptime(data, "%Y-%m-%d").replace(hour=hh, minute=mm, tzinfo=BRT)
    if quando < datetime.now(BRT) + timedelta(minutes=20):
        quando = datetime.now(BRT) + timedelta(minutes=25)
    tags_hash = " ".join(h if h.startswith("#") else "#" + h for h in r.get("hashtags", []))
    temas_h = [h for h in tags_hash.split() if h.lower() not in ("#oração", "#oracao", "#deus", "#jesus", "#fé", "#fe")][:2]
    titulo = f"{r['titulo']} 🙏 {' '.join(temas_h) or FIXAS}"[:100]   # hashtags do tema no título, não o bloco fixo (27/12/2026)
    desc = (f"{r.get('descricao', '')}\n\n🙏 Escreva nos comentários o seu nome e o nome de quem você quer abençoar.\n"
            f"👍 Curta e compartilhe com quem precisa desta oração.\n🔔 Siga e inscreva-se no canal para receber uma oração todos os dias.\n\n"
            f"📖 {r.get('versiculo_ref', '')}\n\n{ebooks.bloco_descricao(r)}\n\n{tags_hash} {FIXAS}")
    tags = ["oração", "oração do dia", "deus", "jesus", "fé", r["tema"], r.get("nome_oracao", "").lower(), {"manha": "oração da manhã", "tarde": "oração da tarde",
            "noite": "oração da noite"}[periodo], "abraço do pai"]
    from youtube import enviar, ja_agendado
    from datetime import timezone
    vid = None
    if youtube:
        vid = enviar(video, titulo, desc, tags, quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    if capa_img and vid:
        try:
            from youtube import capa
            capa(vid, capa_img)
        except Exception as e:
            print("AVISO capa não enviada:", e)
    try:
        import playlists
        if vid and playlists.adicionar(vid, periodo):
            salvar(EST / "playlist_feitos.json", sorted(set(ler(EST / "playlist_feitos.json", [])) | {vid}))
    except Exception as e:
        print("AVISO playlist falhou:", e)
    redes_ids = {}
    if os.environ.get("BUFFER_KEY"):
        try:
            import redes
            url = redes.hospedar(video, data, f"{periodo}.mp4")
            try:
                capa_url = redes.hospedar(Path(capa_img), data, f"capa_{periodo}.jpg") if capa_img else None
            except Exception:
                capa_url = None
            legenda = (f"{r['titulo']} 🙏\n\n{r.get('descricao', '')}\n\n🙏 Escreva nos comentários o seu nome e o de quem você quer "
                       f"abençoar.\n🔔 Siga o canal para receber uma oração todos os dias.\n📖 {r.get('versiculo_ref', '')}\n\n{ebooks.linha_legenda(r)}\n\n{tags_hash} {FIXAS}")
            redes_ids = redes.agendar(url, legenda, r["titulo"] + " 🙏", quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), capa_url)
        except Exception as e:
            print("AVISO Instagram/TikTok falhou (YouTube ok):", e)
    reg = ler(EST / "publicacoes.json", [])
    reg.append({"data": data, "periodo": periodo, "quando": quando.isoformat(), "video_id": vid, "titulo": titulo, "buffer": redes_ids,
                "tema": r["tema"], "versiculo": r.get("versiculo_ref"), "duracao": round(dur(video), 1)})
    salvar(EST / "publicacoes.json", reg)
    # salva no GitHub na hora (não só no fim), para outra rodada do robô ver que este horário já foi feito
    subprocess.run("git add estado && git -c user.name=robo -c user.email=robo@users.noreply.github.com commit -qm 'orações: registro' "
                   "&& for i in 1 2 3; do git -c user.name=robo -c user.email=robo@users.noreply.github.com pull -q --rebase && git push -q && break; sleep 5; done", shell=True, cwd=RAIZ)
    return r, vid


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "roteiro":   # só testa o texto (não gasta imagem, não publica)
        for per, est in (("manha", "busca"), ("noite", "sentimento")):
            r = roteiro.criar(per, estilo_titulo=est)
            print(f"\n=== {per} | {r['nome_oracao']}\nTÍTULO: {r['titulo']} | {r.get('hashtags')}\nPALAVRAS: {len(r['texto'].split())}\nTEXTO: {r['texto']}")
        return
    teste = len(sys.argv) > 1 and sys.argv[1] == "teste"
    data = datetime.now(BRT).strftime("%Y-%m-%d")
    feitos, erros = [], []
    # YouTube: 2 Shorts por dia (teste de 18/12/2026). Instagram/Facebook/TikTok: 3 por dia — o da tarde só nas redes (meta do
    # Facebook: 1 milhão de visualizações em 30 dias, 23/12/2026)
    for periodo in (["noite"] if teste else ["manha", "tarde", "noite"]):
        so_redes = periodo != "noite"   # 27/12/2026: YouTube só 1 Short por dia (20h); manhã e tarde só nas redes
        if so_redes and not os.environ.get("BUFFER_KEY"):
            continue
        ja = [p for p in ler(EST / "publicacoes.json", []) if p["data"] == data and p["periodo"] == periodo]
        if ja and not teste:
            print("já feito:", periodo); continue
        if not teste and not so_redes:   # trava 2: outra rodada do robô pode ter feito e ainda não salvo — confere direto no YouTube
            hh, mm = map(int, HORARIOS[periodo].split(":"))
            alvo = datetime.strptime(data, "%Y-%m-%d").replace(hour=hh, minute=mm, tzinfo=BRT).astimezone(timezone.utc)
            try:
                existe = ja_agendado(alvo.strftime("%Y-%m-%dT%H:%M:%SZ"))
            except Exception as e:
                existe = None; print("AVISO não consegui conferir o YouTube:", e)
            if existe:
                print("já existe no YouTube para", periodo, ":", existe); continue
        try:
            r, vid = um_short(periodo, data, publicar=not teste, youtube=not so_redes)
            feitos.append(f"{HORARIOS[periodo]} {r['titulo']}")
        except Exception:
            erros.append(periodo); traceback.print_exc()
    if not teste and os.environ.get("BUFFER_KEY"):
        try:
            import redes; redes.limpar_releases()
        except Exception as e:
            print("limpeza de releases falhou:", e)
    if not teste:
        msg = "Orações agendadas hoje (YouTube, Instagram e TikTok):\n" + "\n".join(feitos) if feitos else "Nenhuma oração agendada hoje."
        if erros:
            msg += f"\n⚠️ Falhou: {', '.join(erros)} (o robô tenta de novo na próxima rodada)"
        avisar(msg)
    if erros and not feitos:
        sys.exit(1)


if __name__ == "__main__":
    main()
