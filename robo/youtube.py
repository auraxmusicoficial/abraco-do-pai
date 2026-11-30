"""Envio direto ao YouTube do Abraço do Pai (API oficial, grátis): sobe o vídeo agendado (privado + publishAt)."""
import json, os, urllib.parse, urllib.request


def token():
    d = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", d, timeout=60))["access_token"]


def enviar(arquivo, titulo, descricao, tags, publicar_em_iso, categoria="22"):
    tok = token()
    meta = {"snippet": {"title": titulo[:100], "description": descricao[:4900], "tags": tags[:15], "categoryId": categoria,
                        "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
            "status": {"privacyStatus": "private", "publishAt": publicar_em_iso, "selfDeclaredMadeForKids": False,
                       "embeddable": True, "containsSyntheticMedia": True}}   # imagens criadas por IA: marcado como conteúdo sintético
    dados = open(arquivo, "rb").read()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=true",
        json.dumps(meta).encode(), {"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8",
                                    "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(dados))})
    url = urllib.request.urlopen(req, timeout=60).headers["Location"]
    up = urllib.request.Request(url, dados, {"Content-Type": "video/mp4"}, method="PUT")
    vid = json.load(urllib.request.urlopen(up, timeout=600))["id"]
    return vid


def capa(vid, arquivo):
    """Envia a capa personalizada (precisa do canal verificado por telefone)."""
    tok = token()
    req = urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                                 open(arquivo, "rb").read(), {"Authorization": "Bearer " + tok, "Content-Type": "image/jpeg"})
    urllib.request.urlopen(req, timeout=120).read()


def ja_agendado(publicar_em_iso):
    """Trava contra duplicado: já existe no canal um vídeo agendado (ou publicado) para esse mesmo horário?"""
    from datetime import datetime
    tok = token(); H = {"Authorization": "Bearer " + tok}
    g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=60))
    up = g("https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = ",".join(i["contentDetails"]["videoId"] for i in g(
        f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=15&playlistId={up}")["items"])
    alvo = datetime.fromisoformat(publicar_em_iso.replace("Z", "+00:00"))
    for v in g(f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id={ids}")["items"]:
        st = v["status"]
        if st.get("publishAt") and datetime.fromisoformat(st["publishAt"].replace("Z", "+00:00")) == alvo:
            return v["snippet"]["title"]
        if st["privacyStatus"] == "public":
            pub = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
            if abs((pub - alvo).total_seconds()) < 40 * 60:
                return v["snippet"]["title"]
    return None
