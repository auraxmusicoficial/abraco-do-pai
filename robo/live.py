"""LIVE "ORAÇÃO DA NOITE" (03/12/2026) — terça, quinta e domingo às 21h, ~15 min, com o chat aberto.
O vídeo é a oração longa do dia (já pronta, gravada); nesses dias ela vai ao ar como live em vez de vídeo comum.
- preparar(): de manhã, cria a transmissão agendada no YouTube (pública, 21h) ligada a um stream fixo e guarda o
  link do vídeo em estado/live.json (sem segredo nenhum: a chave de transmissão é lida da API só na hora).
- transmitir(): à noite (workflow live.yml), pega a chave pela API, passa vídeo + chave ao transmissor no SnapDeploy
  (100 h/mês grátis), liga, espera terminar e desliga. O YouTube começa e termina a live sozinho (auto start/stop).
Transmissor exclusivo do canal: container "abraco-live" no SnapDeploy (código em /Dockerfile + /transmissor.py)."""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from comum import BRT, EST, ler, salvar
from youtube import token

DIAS = (1, 3, 6)          # terça, quinta, domingo (segunda = 0)
HORA = (21, 0)
SNAP = "https://snapdeploy.dev/api/mobile/containers"
CONTAINER = os.environ.get("SNAP_CONTAINER", "35706c10-86be-4156-8b43-408f53c0c113")
SNAP_URL = "https://abraco-live.containers.snapdeploy.app/"


FIM_LIVES = "2027-02-01"   # 31/12/2026: o plano grátis do SnapDeploy acaba em 01/02/2027 → a partir daí, sem lives;
                           # nesses dias sai a oração longa comum (18h30), como nos outros dias. Para voltar, é só mudar esta data.


def dia_de_live(data):
    return data < FIM_LIVES and datetime.strptime(data, "%Y-%m-%d").weekday() in DIAS


def yt(metodo, caminho, dados=None):
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/" + caminho, json.dumps(dados).encode() if dados is not None else None,
                                 {"Authorization": "Bearer " + token(), "Content-Type": "application/json"}, method=metodo)
    return json.load(urllib.request.urlopen(req, timeout=60))


def stream_fixo():
    """Um stream reutilizável do canal (criado uma vez)."""
    est = ler(EST / "live.json", {})
    sid = est.get("stream_id")
    if sid:
        r = yt("GET", f"liveStreams?part=cdn&id={sid}")
        if r.get("items"):
            return sid
    s = yt("POST", "liveStreams?part=snippet,cdn,contentDetails",
           {"snippet": {"title": "Oração da Noite (transmissor)"},
            "cdn": {"frameRate": "30fps", "resolution": "1080p", "ingestionType": "rtmp"},
            "contentDetails": {"isReusable": True}})
    est["stream_id"] = s["id"]; salvar(EST / "live.json", est)
    return s["id"]


def preparar(data, r, video_url, minutos, capa=None):
    inicio = datetime.strptime(data, "%Y-%m-%d").replace(hour=HORA[0], minute=HORA[1], tzinfo=BRT)
    titulo = f"Oração da Noite 🙏 {r['nome_oracao']} | Ore com a gente"[:100]
    desc = (f"🙏 Oração da Noite do Abraço do Pai — {r['nome_oracao']}.\n"
            "Vamos orar juntos neste horário.\n\n"
            "✍️ Escreva no chat o seu nome e o nome de quem você quer abençoar.\n"
            "🔔 Inscreva-se para receber uma oração todos os dias.\n\n" + r.get("_ebook", ""))
    b = yt("POST", "liveBroadcasts?part=snippet,status,contentDetails",
           {"snippet": {"title": titulo, "description": desc, "scheduledStartTime": inicio.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            "contentDetails": {"enableAutoStart": True, "enableAutoStop": True, "enableDvr": True, "recordFromStart": True,
                               "latencyPreference": "normal", "monitorStream": {"enableMonitorStream": False}}})
    sid = stream_fixo()
    yt("POST", f"liveBroadcasts/bind?id={b['id']}&streamId={sid}&part=id,contentDetails")
    if capa:
        try:
            req = urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={b['id']}",
                                         open(capa, "rb").read(), {"Authorization": "Bearer " + token(), "Content-Type": "image/jpeg"})
            urllib.request.urlopen(req, timeout=120).read()
        except Exception as e:
            print("AVISO capa da live:", e)
    est = ler(EST / "live.json", {})
    est.update({"data": data, "broadcast_id": b["id"], "video_url": video_url, "minutos": minutos, "status": "agendada", "titulo": titulo})
    salvar(EST / "live.json", est)
    print("live agendada:", titulo, b["id"])
    return b["id"]


def snap(metodo, caminho, dados=None):
    req = urllib.request.Request(f"{SNAP}/{CONTAINER}{caminho}", json.dumps(dados).encode() if dados is not None else None,
                                 {"X-API-Key": os.environ["SNAP_KEY"], "Content-Type": "application/json", "User-Agent": "curl/8.5.0"}, method=metodo)
    try:
        return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        corpo = e.read()[:300]
        print("SnapDeploy", metodo, caminho, e.code, corpo)
        if e.code == 402:
            raise RuntimeError("acabaram as horas grátis do SnapDeploy neste mês")
        return {"erro": e.code}


def avisar(msg):
    topico = os.environ.get("NTFY_TOPIC")
    if topico:
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topico}", msg.encode(), {"Title": "Abraco do Pai - live"}), timeout=30)
        except Exception:
            pass


def transmitir():
    hoje = datetime.now(BRT).strftime("%Y-%m-%d")
    est = ler(EST / "live.json", {})
    if est.get("data") != hoje or est.get("status") != "agendada":
        print("sem live agendada para hoje (ou já transmitida)"); return
    inicio = datetime.strptime(hoje, "%Y-%m-%d").replace(hour=HORA[0], minute=HORA[1], tzinfo=BRT)
    espera = (inicio - timedelta(minutes=2) - datetime.now(BRT)).total_seconds()
    if espera > 0:
        print(f"esperando {espera / 60:.0f} min até 20h58"); time.sleep(espera)
    s = yt("GET", f"liveStreams?part=cdn&id={est['stream_id']}")["items"][0]["cdn"]["ingestionInfo"]
    chave = s["streamName"]
    est["status"] = "transmitindo"; salvar(EST / "live.json", est)
    env = {"STREAM_KEY": chave, "VIDEO_URL": est["video_url"], "DURACAO_MIN": str(est["minutos"]), "SELF_URL": SNAP_URL}
    ao_vivo = False
    for tentativa in range(3):
        snap("POST", "/start")
        time.sleep(60)
        snap("PUT", "/env", {"environmentVariables": env})   # com o container ligado, aplica na hora (reinício sem rebuild)
        for _ in range(16):
            time.sleep(15)
            try:
                st = yt("GET", f"liveStreams?part=status&id={est['stream_id']}")["items"][0]["status"]["streamStatus"]
            except Exception:
                st = "?"
            print("stream:", st)
            if st == "active":
                ao_vivo = True; break
        if ao_vivo:
            break
        snap("POST", "/restart")
    if not ao_vivo:
        avisar("⚠️ A live das 21h não conseguiu começar.")
    time.sleep(float(est["minutos"]) * 60 + 180)
    snap("POST", "/stop")
    est["status"] = "transmitida" if ao_vivo else "falhou"; salvar(EST / "live.json", est)
    print("fim da live:", est["status"])


if __name__ == "__main__":
    if "transmitir" in sys.argv:
        transmitir()
