"""Efeito 3D com profundidade (29/11/2026): transforma cada imagem num clipe que parece filmado.
1. Depth Anything V2 Small (ONNX, roda na CPU do GitHub) estima o que está perto e o que está longe;
2. a "câmera" se move devagar (aproxima, desliza, sobe) e as camadas da frente se mexem mais que o fundo (paralaxe);
3. por cima: raios de luz que respiram, poeira dourada flutuando e brilho suave (estrelas piscando à noite).
Tudo grátis, sem GPU. Uso: clipe(imagem, saida, segundos, periodo, semente)"""
import math, os, subprocess, urllib.request
from pathlib import Path
import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
MODELO_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"
MODELO = Path(os.environ.get("DEPTH_MODELO", Path.home() / ".cache" / "depth-anything-v2-small.onnx"))
_sessao = None


def sessao():
    global _sessao
    if _sessao is None:
        import onnxruntime as ort
        if not MODELO.exists():
            MODELO.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(MODELO_URL, MODELO)
        _sessao = ort.InferenceSession(str(MODELO), providers=["CPUExecutionProvider"])
    return _sessao


def mapa_profundidade(img):
    """0 = longe, 1 = perto (suavizado para não rasgar as bordas)."""
    s = sessao()
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (518, 518)).astype(np.float32) / 255.0
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    d = s.run(None, {s.get_inputs()[0].name: x})[0][0]
    d = cv2.resize(d, (img.shape[1], img.shape[0]))
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)
    d = cv2.GaussianBlur(d, (0, 0), 9)
    return d.astype(np.float32)


def preparar(caminho, W=W, H=H):
    img = cv2.imread(str(caminho))
    esc = max(W * 1.18 / img.shape[1], H * 1.18 / img.shape[0])   # margem para a câmera andar
    img = cv2.resize(img, (int(img.shape[1] * esc), int(img.shape[0] * esc)), interpolation=cv2.INTER_LANCZOS4)
    return img


def particulas(rnd, n, w, h):
    return {"x": rnd.uniform(0, w, n), "y": rnd.uniform(0, h, n), "r": rnd.uniform(1.2, 4.0, n),
            "vx": rnd.uniform(-6, 6, n), "vy": rnd.uniform(-22, -6, n), "f": rnd.uniform(0, 6.28, n)}


VISUAL = "pintura"   # Shorts: visual de 2 a 5/12 (luz e poeira dourada); a oração longa usa "foto"


def clipe(caminho, saida, segundos, periodo="manha", semente=0, W=W, H=H):
    rnd = np.random.default_rng(semente)
    img = preparar(caminho, W, H); ih, iw = img.shape[:2]
    prof = mapa_profundidade(img)
    # movimento da câmera: escolhe um dos 4 estilos (varia entre as cenas)
    estilo = semente % 4
    n = int(segundos * FPS)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    # luz: raios diagonais vindos do alto
    ang = math.radians(rnd.uniform(-25, 25))
    proj = (xx - W * rnd.uniform(0.2, 0.8)) * math.cos(ang) + yy * math.sin(ang)
    raios_base = (0.5 + 0.5 * np.sin(proj / rnd.uniform(38, 70))) ** 6
    queda = np.clip(1.2 - yy / (H * 0.85), 0, 1) ** 1.5
    cor_luz = np.array({"manha": (120, 200, 255), "tarde": (110, 210, 255), "noite": (255, 220, 170)}[periodo], np.float32)
    p = particulas(rnd, 12 if VISUAL == "foto" else (70 if periodo != "noite" else 55), W, H)
    estrelas = None
    if VISUAL != "foto" and periodo == "noite":
        estrelas = (rnd.uniform(0, W, 90), rnd.uniform(0, H * 0.45, 90), rnd.uniform(0, 6.28, 90))
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(saida)],
                            stdin=subprocess.PIPE)
    for k in range(n):
        t = k / max(1, n - 1); e = 0.5 - 0.5 * math.cos(math.pi * t)   # suave no começo e no fim
        if estilo == 0:   # aproxima
            zoom, dx, dy = 1.0 + 0.10 * e, 0, 0
        elif estilo == 1:  # afasta
            zoom, dx, dy = 1.10 - 0.10 * e, 0, 0
        elif estilo == 2:  # desliza para o lado
            zoom, dx, dy = 1.05, (e - 0.5) * 70, 0
        else:              # sobe devagar
            zoom, dx, dy = 1.04 + 0.04 * e, 0, (0.5 - e) * 60
        par = 26.0   # força da paralaxe: o que está perto anda mais
        ox = (iw - W) / 2 + dx; oy = (ih - H) / 2 + dy
        d = cv2.resize(prof, (iw, ih))[int(oy):int(oy) + H, int(ox):int(ox) + W] if k == 0 else d
        mx = cx + (xx - cx) / (zoom + 0.06 * d * e) + ox - (dx * 0.6) * d + par * d * (e - 0.5) * (1 if estilo != 3 else 0.3)
        my = cy + (yy - cy) / (zoom + 0.06 * d * e) + oy - (dy * 0.6) * d
        quadro = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        # raios de luz que respiram
        resp = 0.55 + 0.45 * math.sin(2 * math.pi * (k / FPS) / 7.0 + semente)
        luz = (raios_base * queda * ((0.05 if VISUAL == "foto" else 0.16) * resp))[..., None] * cor_luz[None, None, :] / 255.0   # luz bem sutil (visual realista, 06/12)
        quadro = quadro + luz * 255 * 0.9
        # poeira dourada / brilho
        camada = np.zeros((H, W), np.float32)
        tt = k / FPS
        px = (p["x"] + p["vx"] * tt + 18 * np.sin(p["f"] + tt * 0.7)) % W
        py = (p["y"] + p["vy"] * tt) % H
        for x, y, r, f in zip(px, py, p["r"], p["f"]):
            cv2.circle(camada, (int(x), int(y)), int(r), 0.55 + 0.45 * math.sin(f + tt * 2.2), -1, cv2.LINE_AA)
        if estrelas is not None:
            for x, y, f in zip(*estrelas):
                camada[int(y), int(x)] = max(camada[int(y), int(x)], 0.5 + 0.5 * math.sin(f + tt * 3.0))
        camada = cv2.GaussianBlur(camada, (0, 0), 2.2)
        quadro = quadro + camada[..., None] * np.array((150, 215, 255), np.float32)[None, None, :] * (0.30 if VISUAL == "foto" else 0.85)
        proc.stdin.write(np.clip(quadro, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close(); proc.wait()
    return saida
