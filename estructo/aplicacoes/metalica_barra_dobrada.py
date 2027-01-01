"""O desenho da barra redonda dobrada (AS.2y): corrente, contraventamento de barra com as pontas viradas. Sem Qt.

Em escala, uma barra de 1/4" com 3 m é uma linha que ocupa a folha inteira e não diz como dobrar. Aqui sai o esquema dela, com o trecho do meio
deitado: o comprimento de cada trecho pelo eixo, o ângulo de cada dobra e o comprimento de corte.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes.metalica_folha import (
    CONJUNTOS,
    N_COTA,
    N_PERFIL,
    N_QUADRO,
    _documento,
    _Folha,
    _mm,
)

ESCALA = 10                      # a do documento; o esquema é em mm de papel
MAIOR_MM, MENOR_MM = 130.0, 16.0                             # no papel: o trecho mais comprido e o mais curto
GROSSURA_MM = 1.6
FORA_DO_PLANO = 3.0              # graus


def dobrada(d) -> np.ndarray | None:
    """O eixo da peça que é uma barra redonda só, com dobra."""
    if len(d.corpos) != 1 or not getattr(d.corpos[0].dados, "nome", "").startswith("Ø"):
        return None
    e = px.linha_do_eixo(d.corpos[0].faces)
    return e if e is not None and len(e) > 2 else None


def documento(o, marca: fb.Marca, linha: np.ndarray, ordem: int, cabecalho, **dados):
    peca = marca.peca
    f = _Folha(ESCALA)
    f.em(0.0, 0.0)
    mm = f.mm
    passos = np.diff(linha, axis=0)
    comprimentos = np.linalg.norm(passos, axis=1)
    m = int(comprimentos.argmax())
    x = passos[m] / comprimentos[m]
    outro = passos[m - 1 if m else m + 1]
    y = outro - float(outro @ x) * x
    y /= np.linalg.norm(y)
    y = y if float(y @ (linha[-1] - linha[0])) >= 0 else -y
    # cada trecho com a direção que tem e o comprimento encurtado
    no_papel = np.interp(comprimentos, (min(comprimentos), max(comprimentos)), (MENOR_MM, MAIOR_MM)) * mm
    fora, pontos = 0.0, [np.zeros(2)]
    for p, n, w in zip(passos, comprimentos, no_papel):
        r = np.array([p @ x, p @ y]) / n
        fora = max(fora, math.degrees(math.asin(min(1.0, abs(float(p @ np.cross(x, y)) / n)))))
        pontos.append(pontos[-1] + r / (np.linalg.norm(r) or 1.0) * w)
    pontos = np.array(pontos)
    meia = GROSSURA_MM / 2 * mm
    for lado in (1.0, -1.0):
        f.prim(N_PERFIL, "Polilinha", [tuple(p) for p in _ao_lado(pontos, lado * meia)])
    for p, q in ((pontos[0], pontos[1]), (pontos[-1], pontos[-2])):
        g = (q - p) / np.linalg.norm(q - p) * meia
        f.prim(N_PERFIL, "Linha", [(p[0] - g[1], p[1] + g[0]), (p[0] + g[1], p[1] - g[0])])
    meio = pontos.mean(0)
    for a, b, n in zip(pontos, pontos[1:], comprimentos):
        r = (b - a) / np.linalg.norm(b - a)
        g = np.array([-r[1], r[0]])
        g = g if float(g @ ((a + b) / 2 - meio)) > 1e-9 or abs(float(g @ ((a + b) / 2 - meio))) <= 1e-9 and g[1] > 0 else -g
        _cota(f, a, b, g, _mm(round(n)), 10.0 if n == max(comprimentos) else 5.0)
    for a, b, c in zip(pontos, pontos[1:], pontos[2:]):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        bissetriz = (u + v) / (np.linalg.norm(u + v) or 1.0)
        interno = math.degrees(math.acos(float(np.clip(u @ v, -1, 1))))
        f.texto(N_COTA, f"{interno:.0f}°", tuple(b + bissetriz * 7.0 * mm))
    x0, y0, _x1, y1 = f.caixa()
    cabecalho(f, marca, peca.perfil, f"Aço {peca.aco} / Sem escala / {peca.peso:.2f} kg/pç".replace(".", ","), x0, y1 + 13.0 * mm)
    notas = [f"COMPRIMENTO DE CORTE: {_mm(round(float(comprimentos.sum())))} mm, PELO EIXO",
             *([f"PONTAS FORA DO MESMO PLANO: {fora:.0f}°"] if fora > FORA_DO_PLANO else [])]
    for k, nota in enumerate(notas):
        f.texto(N_QUADRO, nota, (x0, y0 - (4.0 + 3.6 * k) * mm), alinhar="esquerda")
    return _documento(f, marca.marca, CONJUNTOS, 1000 + ordem, marca=marca.marca, elemento_id=peca.elemento_id, pecas=[x.nome for x in marca.pecas],
                      quantidade=marca.quantidade, peso=round(peca.peso, 3), sem_escala=True, **dados)


def _ao_lado(p: np.ndarray, d: float) -> list[np.ndarray]:
    """A linha paralela a `d`, com os cantos fechados."""
    r = np.diff(p, axis=0)
    r /= np.linalg.norm(r, axis=1)[:, None]
    g = np.column_stack([-r[:, 1], r[:, 0]])
    saida = [p[0] + g[0] * d]
    for i in range(1, len(p) - 1):
        m = g[i - 1] + g[i]
        saida.append(p[i] + m * d / float(m @ g[i]))
    return [*saida, p[-1] + g[-1] * d]


def _cota(f: _Folha, a, b, g, texto: str, fora: float) -> None:
    """A cota paralela ao trecho, do lado `g` dele, com a medida de verdade."""
    mm = f.mm
    p, q = a + g * fora * mm, b + g * fora * mm
    r = (b - a) / np.linalg.norm(b - a)
    f.prim(N_COTA, "Linha", [tuple(p - r * mm), tuple(q + r * mm)])
    for v, w in ((a, p), (b, q)):
        f.prim(N_COTA, "Linha", [tuple(v + g * 1.5 * mm), tuple(w + g * mm)])
        t = (r + g) / math.sqrt(2) * 0.9 * mm
        f.prim(N_COTA, "Linha", [tuple(w - t), tuple(w + t)])
    ang = math.atan2(r[1], r[0])
    ang = ang - math.pi if ang > math.pi / 2 + 1e-6 else ang + math.pi if ang <= -math.pi / 2 + 1e-6 else ang
    f.texto(N_COTA, texto, tuple((p + q) / 2 + g * 1.9 * mm), angulo=ang)


__all__ = ["dobrada", "documento"]
