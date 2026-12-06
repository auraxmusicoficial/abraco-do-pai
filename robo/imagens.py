"""Imagens ORIGINAIS de cada oração (29/11/2026): a IA lê a oração e descreve as cenas; o Flux (Cloudflare Workers AI,
cota grátis diária) pinta cada cena em 9:16 com o MESMO Jesus (descrição fixa do personagem);
o Gemini confere os defeitos (mãos, rostos, texto) e as ruins são refeitas. Nenhuma imagem se repete entre vídeos.
Precisa de CF_ACCOUNT_ID e CF_API_TOKEN (sem eles, o robô volta às pinturas do acervo)."""
import base64, json, os, subprocess, time, urllib.error, urllib.request
from pathlib import Path
from comum import RAIZ
from ia import gerar

MODELO = "@cf/black-forest-labs/flux-2-klein-4b"
REF = RAIZ / "assets" / "referencia_jesus.jpg"
JESUS = ("Jesus Christ (kind serene face, warm brown eyes, shoulder-length wavy brown hair, short neat beard, "
         "simple white linen robe with a beige mantle)")
# identidade do Abraço do Pai (06/12/2026): "Jesus perto de você" — FOTO realista, Jesus junto de pessoas comuns, tom dourado
ESTILO = ("photorealistic photograph, real people, natural skin texture, shot on a 35mm full-frame camera, shallow depth of field, "
          "soft warm golden natural light, cinematic color grading, emotional and hopeful, correct hands and faces, vertical 9:16 "
          "composition, no text, no letters, no watermark, not a painting, not a drawing, not an illustration, no halo ring")
LUZ = {"manha": "early morning golden sunrise light", "tarde": "warm afternoon sunlight",
       "noite": "night, warm lamp or candle light, soft shadows"}
GUIA = """- Exactly {n_j} scenes show JESUS (write the word JESUS in them) close to ordinary people of today in real places: holding the hand
  of someone in a hospital bed, embracing a tired father in a simple kitchen, sitting beside a worried mother on a sofa, walking with a
  worker at dawn, blessing children at home — matching what the prayer says.
- 2 scenes WITHOUT Jesus: real everyday moments matching the theme (a person praying by a window, hands on an open Bible, a family at a
  table, a sunrise over a neighborhood).
- Scene 1 is a close, welcoming, realistic portrait of Jesus looking at the viewer (it becomes the thumbnail)."""


def disponivel():
    return bool(os.environ.get("CF_ACCOUNT_ID") and os.environ.get("CF_API_TOKEN"))


def cenas(r, n=7):
    """Pede à IA as cenas que combinam com a oração (em inglês, para o Flux)."""
    pedido = f"""This is a Christian prayer video (Portuguese). Theme: {r['tema']}. Time of day: {r['periodo']}.
Prayer text: {r['texto'][:1800]}
Describe {n} DIFFERENT realistic photo scenes that follow the prayer from start to end. Rules:
{GUIA.format(n_j=n - 2)}
- Reverent and hopeful. No crucifixion, no blood, no sadness exaggerated, no crowds bigger than 6 people.
- Each scene: one sentence in English, concrete (who, where, action, light).
- For each scene, "inicio" = the first 3 to 5 words (copied EXACTLY, in Portuguese) of the prayer sentence where this scene
  should start showing. Scene 1 starts at the beginning of the text. Spread them through the whole prayer, in order.
Return JSON: {{"cenas": [{{"cena": "...", "inicio": "..."}}]}}"""
    lista = json.loads(gerar(pedido, json_saida=True, max_tokens=2000)).get("cenas", [])
    out = []
    for c in lista:
        if isinstance(c, str) and c.strip():
            out.append({"cena": c, "inicio": ""})
        elif isinstance(c, dict) and c.get("cena"):
            out.append({"cena": c["cena"], "inicio": c.get("inicio", "")})
    return out[:n]


def pintar(desc, periodo, saida, semente=None):
    tem_jesus = "jesus" in desc.lower()
    prompt = f"{desc.replace('JESUS', JESUS).replace('Jesus', JESUS) if tem_jesus else desc}. {LUZ[periodo]}. {ESTILO}"
    campos = ["-F", f"prompt={prompt[:2000]}", "-F", "width=768", "-F", "height=1344"]
    if semente is not None:
        campos += ["-F", f"seed={semente}"]
    # sem imagem de referência: com ela o Flux copiava a mesma pose em todas as cenas; a descrição fixa já mantém o mesmo Jesus
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODELO}"
    ultimo = ""
    for tent in range(3):
        out = subprocess.run(["curl", "-sS", "--max-time", "120", url, "-H", f"Authorization: Bearer {os.environ['CF_API_TOKEN']}",
                              *campos], capture_output=True, text=True).stdout
        try:
            d = json.loads(out)
            img = (d.get("result") or {}).get("image")
            if img:
                Path(saida).write_bytes(base64.b64decode(img)); return True
            ultimo = str(d.get("errors"))[:200]
        except Exception as e:
            ultimo = f"{e}: {out[:150]}"
        if "4006" in ultimo or "daily free allocation" in ultimo.lower():   # cota grátis do dia acabou
            break
        time.sleep(8)
    print("AVISO imagem falhou:", ultimo)
    return False


def conferir(arquivos):
    """Gemini olha as imagens e aponta as com defeito. Devolve os índices ruins (se o Gemini falhar, aceita todas)."""
    k = os.environ.get("GEMINI_KEY")
    if not k or not arquivos:
        return []
    partes = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(Path(a).read_bytes()).decode()}} for a in arquivos]
    partes.append({"text": f"You are checking {len(arquivos)} images (in order, index 0..{len(arquivos) - 1}) for a Christian prayer video. "
                           "List ONLY the indexes of images with SEVERE, obvious problems a viewer would notice at once: a clearly deformed face, "
                           "extra arms or heads, a badly mangled hand in the foreground, readable text or letters, or frightening/inappropriate content. "
                           "Small imperfections are fine — most images should pass. "
                           'Return JSON only: {"ruins": [indexes]}'})
    corpo = {"contents": [{"role": "user", "parts": partes}],
             "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "mediaResolution": "MEDIA_RESOLUTION_LOW"}}
    for m in ("gemini-flash-latest", "gemini-3-flash-preview", "gemini-flash-lite-latest"):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                json.dumps(corpo).encode(), {"Content-Type": "application/json"}), timeout=120))
            txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
            return [int(i) for i in json.loads(txt).get("ruins", []) if 0 <= int(i) < len(arquivos)]
        except Exception as e:
            print("conferência", m, "falhou:", str(e)[:120])
    return []


def criar(r, pasta, n=7):
    """Gera as imagens do vídeo. Devolve a lista de arquivos (a 1ª é o retrato para a capa) ou [] se não deu."""
    pasta = Path(pasta); pasta.mkdir(parents=True, exist_ok=True)
    try:
        lista = cenas(r, n)
    except Exception as e:
        print("AVISO cenas falharam:", e); return []
    arqs, descs, inis = [], [], []
    for i, c in enumerate(lista):
        a = pasta / f"cena{i}.jpg"
        if pintar(c["cena"], r["periodo"], a):
            arqs.append(a); descs.append(c["cena"]); inis.append(c["inicio"])
    if len(arqs) < 3:
        return []
    for ruim in sorted(conferir(arqs), reverse=True)[:3]:   # refaz 1x as com defeito; se continuar ruim, tira
        novo = pasta / f"cena{ruim}_b.jpg"
        if pintar(descs[ruim], r["periodo"], novo, semente=int(time.time()) % 100000) and not conferir([novo]):
            arqs[ruim] = novo
        else:
            arqs.pop(ruim); descs.pop(ruim); inis.pop(ruim)
    r["_inicios"] = inis   # o render usa para trocar a imagem quando a frase dela é falada
    print(f"imagens originais: {len(arqs)}")
    return [str(a) for a in arqs] if len(arqs) >= 3 else []
