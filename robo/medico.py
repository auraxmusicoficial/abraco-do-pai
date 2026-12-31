"""ROBÔ MÉDICO — passa no canal a cada 2 horas, confere a saúde e resolve sozinho o que tem remédio conhecido.
Nunca mexe no código. Para problema novo, escreve um diagnóstico em português e avisa por e-mail: a rodada do médico fica vermelha
("rodada falhou") com o diagnóstico na página da rodada; se as Issues do repositório estiverem ligadas, abre também um aviso lá. O boletim do dia fica em estado/medico.md.

O que ele confere e o que faz:
 1. Rodadas que falharam (produção, vídeos longos, comunidade):
    - falha passageira (internet, instalação, servidor fora, conflito ao salvar, tempo esgotado) -> roda de novo;
    - autorização do YouTube vencida ou chave de API inválida -> aviso com o passo a passo (isso só uma pessoa resolve);
    - cota do YouTube acabou -> só anota (volta sozinha no dia seguinte);
    - erro desconhecido: na 1ª vez roda de novo (pode ser passageiro); se repetir, diagnóstico + aviso.
 2. Agenda: o vídeo que deveria estar agendado nas próximas horas está no YouTube? Se não, manda produzir.
    Se continuar faltando, avisa.
 3. Registro: vídeo no YouTube que o robô esqueceu de anotar (falha ao salvar) -> repara o registro (Valcárcel).
 4. Arquivos de estado corrompidos -> restaura a última versão boa do histórico.
 5. Robô desligado pelo GitHub por inatividade -> religa.
 6. Revisor reprovando sempre pelo mesmo motivo -> aviso com diagnóstico.
Limites de segurança: no máximo 3 novas rodadas por tipo por dia; nunca dispara se já houver uma rodando ou na fila;
nunca publica nem apaga vídeo; avisos sem duplicar (um por problema) e fechados sozinhos quando o problema some."""
import glob, json, os, re, subprocess, sys, time, traceback, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EST = RAIZ / "estado"
BRT = timezone(timedelta(hours=-3))
REPO = os.environ.get("GITHUB_REPOSITORY", "")
NOME = REPO.split("/")[-1]
GH = {"Authorization": f"Bearer {os.environ.get('GH_TOKEN', '')}", "Accept": "application/vnd.github+json"}
agora = lambda: datetime.now(timezone.utc)


# ------------------------------------------------------------------ agenda de cada canal
def _dias(n=3):
    hoje = agora().astimezone(BRT).date()
    return [hoje + timedelta(days=k) for k in range(-1, n)]


def _em(dia, hh, mm):
    return datetime(dia.year, dia.month, dia.day, hh, mm, tzinfo=BRT)


def agenda():
    """Lista de (quando, tipo, workflow, antecedência): o vídeo de `quando` já deveria estar agendado `antecedência` antes."""
    out = []
    if NOME == "archivos-valcarcel":
        ritmo = _em(datetime(2026, 12, 14).date(), 0, 0)
        for d in _dias(4):
            t = _em(d, 21, 0)
            if t >= ritmo and t.weekday() in (0, 2, 4, 6):
                out.append((t, "vídeo longo", "producao.yml", timedelta(hours=40)))
            for hh in ((12, 19) if _em(d, 0, 0) >= ritmo else (19,)):
                out.append((_em(d, hh, 0), "Short", "producao.yml", timedelta(hours=6)))
        for t in (_em(datetime(2026, 12, 11).date(), 21, 0), _em(datetime(2026, 12, 13).date(), 21, 0)):
            out.append((t, "vídeo longo", "producao.yml", timedelta(hours=40)))
    else:
        cfg = {"oracion-espanol": ([(23, 0)], (22, 0)), "daily-prayer": ([(9, 0), (22, 0)], (21, 0)),
               "abraco-do-pai": ([(20, 0)], (18, 30))}.get(NOME)   # 23/12/2026: menos postagens (Abraço: o das 12h é só nas redes)
        if cfg:
            shorts, longo = cfg
            for d in _dias(2):
                pronto_shorts = _em(d, 6, 30)     # a produção do dia roda de madrugada
                for hh, mm in shorts:
                    t = _em(d, hh, mm); out.append((t, "Short", "producao.yml", max(t - pronto_shorts, timedelta(minutes=40))))
                if NOME == "abraco-do-pai" and d.weekday() in (1, 3, 6) and d.strftime("%Y-%m-%d") < "2027-02-01":
                    continue   # terça, quinta e domingo a oração longa vira a live das 21h (não sobe como vídeo às 18h30)
                if NOME == "oracion-espanol" and d.weekday() not in (0, 2, 4):
                    continue   # 23/12/2026: oração longa só segunda, quarta e sexta
                t = _em(d, *longo); out.append((t, "vídeo longo", "longa.yml", max(t - _em(d, 12, 30), timedelta(minutes=40))))
    return out


WORKFLOWS = {"archivos-valcarcel": ["producao.yml", "comunidade.yml"],
             "oracion-espanol": ["producao.yml", "longa.yml", "comentarios.yml"],
             "daily-prayer": ["producao.yml", "longa.yml", "comentarios.yml"],
             "abraco-do-pai": ["producao.yml", "longa.yml", "comentarios.yml", "live.yml"]}.get(NOME, ["producao.yml"])

# ------------------------------------------------------------------ classificação de erros
PASSAGEIRO = re.compile(r"apt-get|Unable to fetch|Could not resolve host|Temporary failure in name resolution|Connection (reset|refused|timed out)|"
                        r"Read timed out|timed out|RemoteDisconnected|IncompleteRead|HTTP Error 5\d\d|\b50[0234]\b|Service Unavailable|"
                        r"Bad Gateway|overloaded|UNAVAILABLE|rate limit|Too Many Requests|HTTP Error 429|"
                        r"fetch first|failed to push|cannot lock ref|empty ident|RPC failed|early EOF|"
                        r"runner has received a shutdown|lost communication|The operation was canceled|exceeded the maximum execution time", re.I)
AUTH_YT = re.compile(r"invalid_grant|Token has been expired or revoked|unauthorized_client", re.I)
CHAVE = re.compile(r"API key not valid|invalid[_ ]api[_ ]key|Invalid API Key|authentication_error|HTTP Error 401|PERMISSION_DENIED|"
                   r"API_KEY_INVALID|Unauthorized", re.I)
COTA_YT = re.compile(r"quotaExceeded|exceeded your quota|uploadLimitExceeded", re.I)
REVISOR = re.compile(r"REVISOR[^\n]*(reprovou|não vou subir|refaço)", re.I)
SERVICOS = {"groq": "Groq (texto/legendas)", "generativelanguage": "Gemini (voz/visão)", "cloudflare": "Cloudflare (imagens)",
            "pixabay": "Pixabay (vídeos de banco)", "freesound": "Freesound (efeitos)", "oauth2.googleapis": "YouTube (autorização)",
            "youtube": "YouTube"}


def gh(metodo, caminho, dados=None, bruto=False):
    url = caminho if caminho.startswith("http") else f"https://api.github.com/repos/{REPO}{caminho}"
    req = urllib.request.Request(url, data=json.dumps(dados).encode() if dados is not None else None, headers=GH, method=metodo)
    with urllib.request.urlopen(req, timeout=60) as r:
        corpo = r.read()
    if bruto:
        return corpo.decode("utf-8", "ignore")
    return json.loads(corpo) if corpo else {}


def log_do_job(run_id):
    jobs = gh("GET", f"/actions/runs/{run_id}/jobs")["jobs"]
    falho = next((j for j in jobs if j.get("conclusion") in ("failure", "timed_out", "cancelled")), jobs[0] if jobs else None)
    if not falho:
        return "", ""
    out = subprocess.run(["curl", "-sSL", "--max-time", "60", "-H", GH["Authorization"],
                          f"https://api.github.com/repos/{REPO}/actions/jobs/{falho['id']}/logs"], capture_output=True, text=True).stdout
    passo = next((s["name"] for s in falho.get("steps", []) if s.get("conclusion") == "failure"), "?")
    return out[-60000:], passo


def linhas_de_erro(log):
    linhas = [re.sub(r"^\S+Z\s", "", l) for l in log.splitlines()]
    return [l for l in linhas if re.search(r"(Error|Exception|error:|fatal:|REVISOR|Traceback|E: |failed|refused|timed out)", l)
            and "DeprecationWarning" not in l]


def assinatura(log):
    linhas = [re.sub(r"^\S+Z\s", "", l) for l in log.splitlines()]
    erros = linhas_de_erro(log)
    ult = erros[-1] if erros else (linhas[-1] if linhas else "")
    return re.sub(r"\d+", "N", ult.strip())[:160]


def censurar(txt):
    """Nada de chave/token em aviso público."""
    txt = re.sub(r"(gsk_|sk-|AIza|ya29\.|ghp_|ghs_|github_pat_)[A-Za-z0-9_\-\.]{8,}", "[chave oculta]", txt)
    return re.sub(r"\b[A-Za-z0-9_\-]{32,}\b", "[oculto]", txt)


def diagnostico(log, passo, contexto):
    trecho = censurar("\n".join(re.sub(r"^\S+Z\s", "", l) for l in log.splitlines()[-70:]))
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from ia import gerar
        p = (f"Você é o técnico que cuida de um robô que produz vídeos para o canal do YouTube '{NOME}' no GitHub Actions. "
             f"O dono, Felipe, não é programador e lê pelo celular. A etapa '{passo}' falhou. Contexto: {contexto}\n"
             "Explique em português do Brasil, simples e curto: 1) O que aconteceu; 2) A causa mais provável; "
             "3) Se isso se resolve sozinho ou se precisa de alguém (e o quê, passo a passo, se Felipe puder fazer pelo celular; "
             "se precisar mexer no código, diga 'precisa de ajuste no código: leve este aviso ao Claude'). Sem jargão.\n\nLOG:\n" + trecho)
        return gerar(p, max_tokens=700).strip()
    except Exception as e:
        return f"(diagnóstico automático indisponível: {e})\n\nÚltimas linhas do erro:\n```\n{trecho[-2500:]}\n```"


# ------------------------------------------------------------------ estado do médico
def ler(f, padrao):
    try:
        return json.loads(Path(f).read_text())
    except Exception:
        return padrao


ESTADO = EST / "medico.json"
M = ler(ESTADO, {})
hoje = agora().astimezone(BRT).strftime("%Y-%m-%d")
if M.get("dia") != hoje:
    M.update({"dia": hoje, "despachos": {}})
M.setdefault("tratados", []); M.setdefault("faltando", {}); M.setdefault("assinaturas", {})
ACOES, PROBLEMAS, NOTAS = [], {}, []   # PROBLEMAS: chave -> (título, corpo)


def rodando(wf):
    r = gh("GET", f"/actions/workflows/{wf}/runs?per_page=5")["workflow_runs"]
    return any(x["status"] in ("queued", "in_progress", "pending", "waiting", "requested") for x in r)


def despachar(wf, motivo, inputs=None):
    n = M["despachos"].get(wf, 0)
    if n >= 3:
        NOTAS.append(f"queria rodar {wf} de novo ({motivo}), mas já usei as 3 tentativas de hoje"); return False
    if rodando(wf):
        NOTAS.append(f"{wf} já está rodando ou na fila; não disparei de novo ({motivo})"); return False
    corpo = {"ref": "main"}
    if inputs:
        corpo["inputs"] = inputs
    gh("POST", f"/actions/workflows/{wf}/dispatches", corpo)
    M["despachos"][wf] = n + 1
    ACOES.append(f"rodei {wf} de novo — {motivo}")
    return True


# ------------------------------------------------------------------ 1) rodadas que falharam
def conferir_rodadas():
    for wf in WORKFLOWS:
        try:
            runs = gh("GET", f"/actions/workflows/{wf}/runs?per_page=6&status=completed")["workflow_runs"]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        if not runs:
            continue
        ult = runs[0]
        if ult["conclusion"] in ("success", "skipped") or ult["conclusion"] == "cancelled" and _duracao(ult) < 280:
            continue   # deu certo (ou foi cancelado de propósito, ex.: substituído na fila)
        if agora() - _dt(ult["updated_at"]) > timedelta(hours=30):
            continue
        rid = ult["id"]
        log, passo = log_do_job(rid)
        sig = assinatura(log)
        chave = f"falha:{wf}"
        if rid in M["tratados"]:
            # já tratei esta rodada; se continua sendo a última e virou aviso, mantém o aviso aberto
            if M["assinaturas"].get(chave, {}).get("aviso"):
                PROBLEMAS[chave] = M["assinaturas"][chave]["aviso"]
            continue
        M["tratados"] = (M["tratados"] + [rid])[-200:]
        anterior = M["assinaturas"].get(chave, {})
        repetiu = anterior.get("sig") == sig
        M["assinaturas"][chave] = {"sig": sig, "vezes": anterior.get("vezes", 0) + 1 if repetiu else 1}
        servico = next((v for k, v in SERVICOS.items() if re.search(k, log[-8000:], re.I)), "um serviço externo")
        if AUTH_YT.search(log):
            aviso = ("🔴 Autorização do YouTube vencida",
                     "O YouTube recusou a autorização do robô (refresh token vencido ou revogado). Enquanto isso, nada é publicado.\n\n"
                     "**Causa mais comum:** o app do Google Cloud está em modo *Teste*, e nesse modo a autorização vence a cada 7 dias.\n\n"
                     "**Como resolver:** 1) Google Cloud Console → *APIs e serviços* → *Tela de consentimento OAuth* → *Publicar app* "
                     "(deixar *Em produção*). 2) Gerar uma nova autorização (refresh token) e trocar no segredo do GitHub — "
                     "leve este aviso ao Claude, que faz o passo a passo com você.")
        elif CHAVE.search(log) and not PASSAGEIRO.search(sig):
            aviso = (f"🔴 Chave recusada: {servico}",
                     f"O serviço **{servico}** recusou a chave do robô (pode ter vencido, sido trocada ou atingido um bloqueio).\n\n"
                     + diagnostico(log, passo, f"parece chave inválida em {servico}"))
        elif COTA_YT.search(log):
            NOTAS.append(f"{wf}: a cota diária do YouTube acabou — volta sozinha amanhã (não precisa fazer nada)")
            if M["assinaturas"][chave]["vezes"] >= 3:
                aviso = ("🟠 Cota do YouTube acabando todo dia", "Três rodadas seguidas pararam porque a cota diária do YouTube acabou.\n\n"
                         + diagnostico(log, passo, "cota diária da API do YouTube estourando repetidamente"))
            else:
                continue
        elif REVISOR.search(log):
            NOTAS.append(f"{wf}: o revisor barrou um vídeo com defeito; o robô refaz sozinho na próxima rodada")
            if M["assinaturas"][chave]["vezes"] >= 3:
                aviso = ("🟠 Revisor barrando o mesmo vídeo várias vezes",
                         "O revisor reprovou o mesmo vídeo 3 vezes seguidas pelo mesmo motivo, então ele não vai ao ar até ser consertado.\n\n"
                         + diagnostico(log, passo, "o controle de qualidade reprovou o vídeo repetidamente"))
            else:
                continue
        elif PASSAGEIRO.search(sig) or PASSAGEIRO.search("\n".join(linhas_de_erro(log)[-15:])) or ult["conclusion"] in ("timed_out", "cancelled"):
            despachar(wf, "a rodada anterior falhou por um problema passageiro")
            if M["assinaturas"][chave]["vezes"] >= 4:
                aviso = ("🟠 Falha passageira que não passa", f"A etapa **{passo}** de `{wf}` falhou 4 vezes seguidas com o mesmo erro.\n\n"
                         + diagnostico(log, passo, "erro que parecia passageiro mas se repete"))
            else:
                continue
        else:
            if not repetiu:
                despachar(wf, "erro novo; tento mais uma vez antes de avisar")
                continue
            aviso = ("🟠 Erro novo no robô", f"A etapa **{passo}** de `{wf}` falhou duas vezes seguidas com o mesmo erro.\n\n"
                     + diagnostico(log, passo, "erro desconhecido que se repetiu"))
        aviso = (aviso[0], aviso[1] + f"\n\n— Rodada: https://github.com/{REPO}/actions/runs/{rid}")
        M["assinaturas"][chave]["aviso"] = aviso
        PROBLEMAS[chave] = aviso


def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _duracao(run):
    try:
        return (_dt(run["updated_at"]) - _dt(run["run_started_at"])).total_seconds() / 60
    except Exception:
        return 0


# ------------------------------------------------------------------ 2) agenda e 3) registro
def videos_do_canal():
    sys.path.insert(0, str(Path(__file__).parent))
    from youtube import token
    h = {"Authorization": "Bearer " + token()}
    g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60))
    up = g("https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in
           g(f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50&playlistId={up}").get("items", [])]
    vids = []
    for k in range(0, len(ids), 50):
        vids += g("https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id=" + ",".join(ids[k:k + 50])).get("items", [])
    for v in vids:
        v["_quando"] = _dt(v["status"].get("publishAt") or v["snippet"]["publishedAt"])
    return vids


def conferir_agenda(vids):
    tempos = [v["_quando"] for v in vids]
    vistos = set()
    for quando, tipo, wf, antecedencia in agenda():
        q = quando.astimezone(timezone.utc)
        if not (agora() + timedelta(minutes=20) < q and agora() >= q - antecedencia):
            continue   # já passou, ou ainda é cedo para cobrar
        if any(abs((t - q).total_seconds()) <= 25 * 60 for t in tempos):
            continue
        chave = f"falta:{tipo}:{q.isoformat()}"
        vistos.add(chave)
        quando_txt = quando.astimezone(BRT).strftime("%d/%m às %H:%M")
        primeira = chave not in M["faltando"]
        M["faltando"].setdefault(chave, agora().isoformat())
        if primeira or not rodando(wf):
            despachar(wf, f"falta o {tipo} de {quando_txt} na agenda do YouTube")
        perto = q - agora() < timedelta(hours=3)
        if not primeira and (perto or agora() - _dt(M["faltando"][chave]) > timedelta(hours=5)):
            PROBLEMAS[chave] = (f"🟠 Falta o {tipo} de {quando_txt}",
                                f"O {tipo} de **{quando_txt}** (horário de Brasília) ainda não está agendado no YouTube, mesmo depois de eu mandar "
                                f"o robô produzir. Veja o boletim em `estado/medico.md` e as rodadas recentes: https://github.com/{REPO}/actions")
    for k in list(M["faltando"]):
        if k not in vistos:
            M["faltando"].pop(k)


def conferir_registro(vids):
    if NOME != "archivos-valcarcel":
        return   # os canais de oração conferem o YouTube antes de subir (trava contra duplicado)
    conhecidos = {x.get("video_id") for x in ler(EST / "publicados.json", [])}
    soltos = [v for v in vids if v["id"] not in conhecidos and v["snippet"]["title"].startswith("Archivo Nº")
              and v["status"].get("privacyStatus") != "deleted"]
    if soltos:
        NOTAS.append("vídeo(s) no YouTube sem registro: " + ", ".join(v["snippet"]["title"][:60] for v in soltos))
        despachar("producao.yml", "reparar o registro de vídeos já agendados (evita duplicado)", {"so": "reparar"})


# ------------------------------------------------------------------ 4) estado corrompido e 5) robô desligado
def conferir_arquivos():
    for f in glob.glob(str(EST / "**" / "*.json"), recursive=True):
        try:
            json.loads(Path(f).read_text())
            continue
        except Exception:
            pass
        rel = os.path.relpath(f, RAIZ)
        hs = subprocess.run(["git", "log", "--format=%H", "-n", "20", "--", rel], cwd=RAIZ, capture_output=True, text=True).stdout.split()
        for h in hs:
            r = subprocess.run(["git", "show", f"{h}:{rel}"], cwd=RAIZ, capture_output=True, text=True)
            try:
                json.loads(r.stdout); Path(f).write_text(r.stdout)
                ACOES.append(f"o arquivo {rel} estava corrompido; restaurei a versão boa de {h[:7]}"); break
            except Exception:
                continue
        else:
            PROBLEMAS[f"arquivo:{rel}"] = ("🟠 Arquivo de estado corrompido", f"O arquivo `{rel}` está corrompido e não achei versão boa no histórico.")


def conferir_ligados():
    for w in gh("GET", "/actions/workflows")["workflows"]:
        if w["state"] == "disabled_inactivity":
            gh("PUT", f"/actions/workflows/{w['id']}/enable")
            ACOES.append(f"o GitHub tinha desligado '{w['name']}' por inatividade; religuei")


# ------------------------------------------------------------------ avisos (Issues)
def avisos():
    try:
        abertos = [i for i in gh("GET", "/issues?state=open&per_page=50") if i["title"].startswith("🩺")]
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):   # Issues desligadas no repositório: o aviso vai pelo e-mail de rodada falhada
            return
        raise
    por_chave = {}
    for i in abertos:
        m = re.search(r"\[(.+?)\]$", i["title"])
        if m:
            por_chave[m.group(1)] = i
    for chave, (titulo, corpo) in PROBLEMAS.items():
        if chave in por_chave:
            continue
        try:
            gh("POST", "/issues", {"title": f"🩺 {titulo} [{chave}]"[:250],
                                   "body": censurar(corpo) + "\n\n_Aviso automático do robô médico. Ele fecha este aviso sozinho quando o problema sumir._"})
            ACOES.append(f"abri aviso: {titulo}")
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):   # Issues desligadas: o aviso vai pelo e-mail de rodada falhada
                return
            raise
    for chave, i in por_chave.items():
        if chave not in PROBLEMAS:
            gh("POST", f"/issues/{i['number']}/comments", {"body": "✅ Resolvido: o problema não aparece mais. Fechando o aviso."})
            gh("PATCH", f"/issues/{i['number']}", {"state": "closed"})
            ACOES.append(f"fechei aviso resolvido: {i['title'][:60]}")
            for k, v in M["assinaturas"].items():
                if k == chave:
                    v.pop("aviso", None)


# ------------------------------------------------------------------ boletim
def boletim(vids, erros):
    q = lambda v: v["_quando"].astimezone(BRT).strftime("%d/%m %H:%M")
    prox = sorted([v for v in vids if v["_quando"] > agora()], key=lambda v: v["_quando"])[:8] if vids else []
    linhas = [f"# Boletim do robô médico — {NOME}", f"Atualizado em {agora().astimezone(BRT).strftime('%d/%m/%Y %H:%M')} (Brasília)", ""]
    linhas += ["## Próximos vídeos agendados no YouTube"] + ([f"- {q(v)} — {v['snippet']['title'][:80]}" for v in prox] or ["- (nenhum encontrado)"])
    linhas += ["", "## O que eu fiz agora"] + ([f"- {a}" for a in ACOES] or ["- nada: estava tudo certo"])
    linhas += ["", "## Observações"] + ([f"- {n}" for n in NOTAS] or ["- nenhuma"])
    linhas += ["", "## Avisos abertos"] + ([f"- {t}" for t, _ in PROBLEMAS.values()] or ["- nenhum"])
    if erros:
        linhas += ["", "## Conferências que não consegui fazer"] + [f"- {e}" for e in erros]
    (EST / "medico.md").write_text("\n".join(linhas) + "\n")


def main():
    erros, vids = [], []
    for nome, f in (("rodadas", conferir_rodadas), ("arquivos", conferir_arquivos), ("robôs ligados", conferir_ligados)):
        try:
            f()
        except Exception as e:
            erros.append(f"{nome}: {str(e)[:200]}"); traceback.print_exc()
    try:
        vids = videos_do_canal()
        conferir_agenda(vids); conferir_registro(vids)
    except Exception as e:
        msg = str(e)
        erros.append(f"agenda/YouTube: {msg[:200]}"); traceback.print_exc()
        if AUTH_YT.search(msg) or "400" in msg and "oauth2" in traceback.format_exc():
            PROBLEMAS["auth:youtube"] = ("🔴 Autorização do YouTube vencida",
                                         "Não consegui entrar no YouTube com a autorização do robô. Nada será publicado até renovar. "
                                         "Leve este aviso ao Claude (ou veja no Google Cloud se o app está *Em produção*).")
    if os.environ.get("MEDICO_TESTE") == "1":   # testa se o aviso chega por e-mail (fecha sozinho na rodada seguinte)
        PROBLEMAS["teste"] = ("✅ Teste do robô médico", "Este é só um teste: se você recebeu este e-mail, os avisos do robô médico estão chegando. "
                              "Não precisa fazer nada; na próxima rodada (até 2 horas) ele volta ao normal sozinho.")
    try:
        avisos()
    except Exception as e:
        erros.append(f"avisos: {str(e)[:200]}"); traceback.print_exc()
    # aviso por e-mail: a rodada fica vermelha e o GitHub manda "rodada falhou" ao dono da conta.
    # Problema novo avisa na hora; problema que continua, no máximo 1 vez por dia.
    al = M.setdefault("alertados", {})
    for k in list(al):
        if k not in PROBLEMAS:
            al.pop(k)
    novos = [k for k in PROBLEMAS if al.get(k, "") < (agora() - timedelta(hours=24)).isoformat()]
    for k in novos:
        al[k] = agora().isoformat()
    if PROBLEMAS and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(f"# 🩺 Robô médico — {NOME}\n\n" + "\n\n".join(f"## {t}\n{censurar(c)}" for t, c in PROBLEMAS.values())
                    + "\n\nBoletim completo: `estado/medico.md`\n")
    for t, c in PROBLEMAS.values():
        print(f"::error title={t}::" + censurar(c).replace("\n", " ")[:900])
    boletim(vids, erros)
    ESTADO.write_text(json.dumps(M, ensure_ascii=False, indent=1))
    if novos:
        print("Há problema novo: deixo esta rodada vermelha para o GitHub avisar por e-mail.")
        sys.exit(1)
    print("\n".join(["AÇÕES:"] + ACOES + ["NOTAS:"] + NOTAS + ["PROBLEMAS:"] + [t for t, _ in PROBLEMAS.values()] + ["ERROS:"] + erros))


if __name__ == "__main__":
    main()
