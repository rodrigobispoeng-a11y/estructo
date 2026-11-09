"""Medidas comuns aos dois candidatos do ensaio (I.2, PLANEJAMENTO 14.4)."""
from __future__ import annotations

import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import time

import numpy as np

T_PROCESSO = time.perf_counter()      # início do processo do ensaio (este módulo é importado primeiro)
# Sem escala de tela: os dois candidatos desenham os mesmos 1600 × 900 pixels físicos (Windows a 125 % ou 150 %)
AMBIENTE_SEM_ESCALA = {"QT_ENABLE_HIGHDPI_SCALING": "0", "QT_SCALE_FACTOR": "1"}
for _k, _v in AMBIENTE_SEM_ESCALA.items():
    os.environ.setdefault(_k, _v)

LARGURA, ALTURA = 1600, 900          # janela do ensaio (cabe na tela de 1920 × 1080 do Predator)
CAMPO_VISAO = 45.0                   # graus, vertical
QUADROS = 360                        # percurso: órbita de 360°, 1° por quadro, elevação 25°
ELEVACAO = 25.0
REPETICOES_EDICAO = 10
REPETICOES_PAVIMENTO = 5
REPETICOES_SELECAO = 10
DISTANCIA_SELECAO = 8.0              # m da barra alvo: 12,5 mm ≈ 1,7 px a 45° em 900 px


def agora() -> float:
    return time.perf_counter()


def desde_o_inicio_ms() -> float:
    return round((time.perf_counter() - T_PROCESSO) * 1000, 1)


def estatisticas(tempos_s: list[float]) -> dict:
    ms = sorted(t * 1000 for t in tempos_s)
    if not ms:
        return {}
    def pct(p):
        return ms[min(len(ms) - 1, max(0, math.ceil(p / 100 * len(ms)) - 1))]
    mediana = statistics.median(ms)
    return {"n": len(ms), "mediana_ms": round(mediana, 3), "p95_ms": round(pct(95), 3), "p99_ms": round(pct(99), 3),
            "max_ms": round(ms[-1], 3), "fps_mediano": round(1000 / mediana, 1) if mediana > 0 else None}


def memoria(com_filhos: bool = False) -> dict:
    """RSS do processo (e dos filhos: o QWebEngine desenha em processos próprios do Chromium)."""
    try:
        import psutil
    except ImportError:
        return {}
    eu = psutil.Process()
    procs = [eu] + (eu.children(recursive=True) if com_filhos else [])
    rss = pico = 0
    for p in procs:
        try:
            info = p.memory_info()
        except psutil.Error:
            continue
        rss += info.rss
        pico += getattr(info, "peak_wset", 0)
    saida = {"rss_mb": round(rss / 2**20, 1), "processos": len(procs)}
    if pico:
        saida["pico_mb"] = round(pico / 2**20, 1)
    return saida


def vram_usada_mb() -> float | None:
    """Memória de vídeo em uso na placa NVIDIA (o sistema todo; a diferença antes/depois é a do ensaio)."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout.split()
        return float(out[0]) if out else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def enquadramento(posicoes: np.ndarray) -> tuple[np.ndarray, float]:
    lo, hi = posicoes.min(axis=0).astype(float), posicoes.max(axis=0).astype(float)
    return (lo + hi) / 2, float(np.linalg.norm(hi - lo))


def posicao_orbita(centro: np.ndarray, diagonal: float, grau: float) -> tuple[float, float, float]:
    d = 1.5 * diagonal
    az, el = math.radians(grau), math.radians(ELEVACAO)
    return (float(centro[0] + d * math.cos(el) * math.cos(az - math.pi / 2)),
            float(centro[1] + d * math.cos(el) * math.sin(az - math.pi / 2)),
            float(centro[2] + d * math.sin(el)))


def camera_selecao(malha) -> tuple[tuple, tuple, tuple]:
    """Câmera de frente para o elemento alvo, a 8 m da face da frente, olhando +y. Na barra alvo o ponto fica a
    3/4 do comprimento (lado mantido pelo corte); nos outros alvos, no centro."""
    a, b = malha.inicio[malha.alvo], malha.inicio[malha.alvo + 1]
    v = malha.posicoes[a:b].astype(float)
    lo, hi = v.min(axis=0), v.max(axis=0)
    fx = 0.75 if malha.finos else 0.5
    ponto = (lo[0] + fx * (hi[0] - lo[0]), (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
    olho = (ponto[0], lo[1] - DISTANCIA_SELECAO, ponto[2])
    return olho, ponto, (0.0, 0.0, 1.0)


def plano_corte(malha) -> tuple[tuple, tuple]:
    """Mantém x ≥ x_corte (a barra alvo vai de 10 a 13 m; o corte em 11 m deixa o ponto de seleção)."""
    return (11.0, 0.0, 0.0), (1.0, 0.0, 0.0)


def elementos_pavimento(malha) -> np.ndarray:
    """10 % dos elementos, contíguos (a "replicação de um pavimento" do ensaio)."""
    n = malha.n_elementos
    k = max(1, n // 10)
    return np.arange(n // 2, n // 2 + k)


def ambiente() -> dict:
    return {"sistema": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
            "processador": platform.processor()}


def gravar(caminho: str, resultado: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
