"""A marca de cada peça enviada ao Tekla (TK.2): a geometria e a seção como foram, em dois textos curtos gravados na própria peça.
Comparada com a peça lida, diz se ela mudou no Tekla; com a peça de agora, se mudou no Estructo. Sem Qt.
"""
from __future__ import annotations

import math
import re

import numpy as np

from estructo.tekla.perfis import eh_concreto

LIMITE = 79               # caracteres de uma propriedade do usuário no Tekla
TOL = 1.5                 # mm e centésimos da direção da altura
TOL_AREA = 0.002
JUNTOS = 0.5              # mm: dois pontos seguidos do contorno mais perto que isto são um só
GIROS = ((0.82, 0.31, 0.48), (-0.27, 0.71, 0.65))      # duas direções fora dos eixos do modelo
ARCO = 4                  # lados de cada canto arredondado


def marca(d: dict) -> list[str]:
    """[geometria, seção] da peça, a enviada (`enviar`) ou a lida (`PonteTekla ler`)."""
    secao = f"{d.get('perfil', '')}|{d.get('material', '')}"[:LIMITE]
    if d.get("classe") == "ContourPlate":
        contorno = [q["p"] if isinstance(q, dict) else q for q in d.get("contorno", ())]
        n = _normal(contorno)
        if chapa_de_aco(d):
            return [_da_chapa(d), secao]
        if abs(n[2]) < 0.9999:                                           # placa em pé ou inclinada
            area, *c = _area_no_espaco(contorno, n)
            z = d.get("meia_altura", 0.0)
            furos = sum(q.get("classe") == "ContourPlate" for q in d.get("cortes", ()))
            return [f"Q {area / 1e4:.0f} {c[0]:.0f} {c[1]:.0f} {c[2] + z:.0f} {100 * n[0]:.0f} {100 * n[1]:.0f} {100 * n[2]:.0f} {furos}", secao]
        area, x, y = _area(contorno)
        furos = [_area([q["p"] if isinstance(q, dict) else q for q in c.get("contorno", ())]) for c in d.get("cortes", ())
                 if c.get("classe") == "ContourPlate"]
        a = sum(f[0] for f in furos)
        fx, fy = ((sum(f[0] * f[k] for f in furos) / a for k in (1, 2)) if a else (0.0, 0.0))
        z = sum(q[2] for q in contorno) / max(len(contorno), 1) + d.get("meia_altura", 0.0)
        return [f"P {area / 1e4:.0f} {x:.0f} {y:.0f} {z:.0f} {len(furos)} {a / 1e4:.0f} {fx:.0f} {fy:.0f}", secao]
    if d.get("arco"):                                                    # AS.4m: o perfil curvo, pelos três pontos e o quarto de volta da seção
        return [" ".join(["C", *(f"{v:.0f}" for r in d["arco"] for v in r), str(10 * d["quarto"])]), secao]
    if d.get("classe") == "PolyBeam":                                    # o chumbador com gancho
        pontas = [q["p"] if isinstance(q, dict) else q for q in (d["contorno"][0], d["contorno"][-1])]
    else:
        pontas = [d["inicio"], d["fim"]]
    p, q = ([*r[:2], r[2] + d.get("meia_altura", 0.0)] for r in pontas)
    c = math.dist(p, q) or 1.0
    x = [(s - r) / c for r, s in zip(p, q)]
    h = d.get("altura") or d.get("eixo_y") or [0.0, 0.0, 0.0]
    m = sum(r * s for r, s in zip(x, h))
    h = [s - m * r for r, s in zip(x, h)]
    n = math.hypot(*h) or 1.0
    return [" ".join(["B", *(f"{v:.0f}" for v in (*p, *q)), *(f"{round(100 * v / n)}" for v in h)]), secao]


def chapa_de_aco(d: dict) -> bool:
    """Pelo tipo do material, que a peça lida traz: no Tekla a chapa pode ser PL, CH, FL... A do envio é sempre PL."""
    return d.get("classe") == "ContourPlate" and (not eh_concreto(d) if d.get("tipo_material") else str(d.get("perfil", "")).startswith("PL"))


def _da_chapa(d: dict) -> str:
    """TK.5: a chapa de ligação é pequena. Área em cm², já com os cantos; centro e normal; raios de giração em duas direções fixas, que mudam quando
    ela gira ou alonga; e dos furos, quantos, a soma dos diâmetros, o centro (a partir do da chapa) e os afastamentos nas duas direções."""
    p = cantos(d.get("contorno", ()))
    n = np.array(_normal(p))
    area, *c = _area_no_espaco(p, n)
    v = np.array(p) - c
    w = np.roll(v, -1, axis=0)
    fatias = np.cross(v, w) @ n                                           # os triângulos a partir do centro
    giros = [math.sqrt(max(float(fatias @ (i * i + i * j + j * j) / fatias.sum() / 6), 0.0)) for i, j in ((v @ e, w @ e) for e in GIROS)]
    furos, soma = [], 0.0
    for q in d.get("cortes", ()):
        pontos = [r["p"] if isinstance(r, dict) else r for r in q["contorno"]] if q.get("contorno") else [q[k] for k in ("inicio", "fim") if k in q]
        if pontos:
            f = np.mean(np.array(pontos, float), axis=0)
            furos.append(f - c - ((f - c) @ n) * n)
            soma += _diametro(q, pontos)
    saida = ["S", f"{area / 100:.0f}", *(f"{k:.0f}" for k in (*c, *(100 * n), *(2 * g for g in giros))), str(len(furos))]
    if furos:
        t = np.array(furos) @ np.array(GIROS).T
        saida += [f"{k:.0f}" for k in (soma, *t.mean(axis=0), *t.std(axis=0))]
    return " ".join(saida)


def _diametro(corte: dict, pontos) -> float:
    """O do corte redondo; o do círculo de mesma área, nos outros."""
    if corte.get("contorno"):
        return 2 * math.sqrt(_area_no_espaco(pontos, _normal(pontos))[0] / math.pi)
    texto = re.search(r"\d+(\.\d+)?", str(corte.get("perfil") or ""))
    return float(corte.get("height") or corte.get("width") or (texto[0] if texto else 0.0))


def espessura_da_chapa(d: dict) -> float:
    """mm. No Tekla a altura da chapa de aço pode ser o lado dela, e não a espessura: vale a medida que mais se aproxima do volume pela área."""
    medidas = [float(d.get(k) or 0.0) for k in ("plate_thickness", "height", "width")]
    texto = re.search(r"\d+(\.\d+)?", str(d.get("perfil") or ""))
    medidas = [m for m in (float(texto[0]) if texto else 0.0, *medidas) if m > 0]
    p = cantos(d.get("contorno", ()))
    area = _area_no_espaco(p, _normal(p))[0] if len(p) > 2 else 0.0
    if not medidas or not area or not d.get("volume"):
        return medidas[0] if medidas else 0.0
    return min(medidas, key=lambda m: abs(m - float(d["volume"]) / area))


def cantos(contorno) -> list[np.ndarray]:
    """Os vértices (mm), com os cantos chanfrados ou arredondados desenhados."""
    p = [np.array(q["p"] if isinstance(q, dict) else q, float) for q in contorno]
    ficam = [k for k in range(len(p)) if np.linalg.norm(p[k] - p[k - 1]) >= JUNTOS]
    contorno, p = [contorno[k] for k in ficam], [p[k] for k in ficam]
    saida = []
    for k, q in enumerate(contorno):
        q = q if isinstance(q, dict) else {}
        antes, depois = p[k - 1] - p[k], p[(k + 1) % len(p)] - p[k]
        a, b = (float(np.linalg.norm(w)) for w in (antes, depois))
        x, y, tipo = float(q.get("x") or 0.0), float(q.get("y") or 0.0), str(q.get("chanfro") or "")
        if tipo == "CHAMFER_LINE" and x > 0:
            saida += [p[k] + antes / a * min(x, a), p[k] + depois / b * min(y or x, b)]
        elif tipo == "CHAMFER_ROUNDING" and x > 0:
            meio = math.acos(max(-1.0, min(1.0, float(antes @ depois) / a / b))) / 2
            recuo = min(x / math.tan(meio), a, b)
            raio = recuo * math.tan(meio)
            bissetriz = antes / a + depois / b
            c = p[k] + bissetriz / np.linalg.norm(bissetriz) * raio / math.sin(meio)
            i, j = p[k] + antes / a * recuo - c, p[k] + depois / b * recuo - c
            abre = math.pi - 2 * meio
            saida += [c + (math.sin((1 - s) * abre) * i + math.sin(s * abre) * j) / math.sin(abre) for s in np.linspace(0.0, 1.0, ARCO + 1)]
        else:
            saida.append(p[k])
    return saida


def _area(contorno) -> tuple[float, float, float]:
    """Área e centro de um contorno, em mm."""
    if len(contorno) < 3:
        return 0.0, 0.0, 0.0
    x0, y0 = contorno[0][:2]
    a = cx = cy = 0.0
    for p, q in zip(contorno, (*contorno[1:], contorno[0])):
        px, py, qx, qy = p[0] - x0, p[1] - y0, q[0] - x0, q[1] - y0
        v = px * qy - qx * py
        a, cx, cy = a + v, cx + (px + qx) * v, cy + (py + qy) * v
    if abs(a) < 1e-6:
        return 0.0, x0, y0
    return abs(a) / 2, x0 + cx / (3 * a), y0 + cy / (3 * a)


def _normal(contorno) -> list[float]:
    """A normal do contorno, com o sentido fixo (o Tekla pode devolver os pontos no outro)."""
    n = [0.0, 0.0, 0.0]
    for p, q in zip(contorno, (*contorno[1:], *contorno[:1])):
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            n[k] += (p[i] - contorno[0][i]) * (q[j] - contorno[0][j]) - (p[j] - contorno[0][j]) * (q[i] - contorno[0][i])
    c = math.hypot(*n)
    if c < 1e-6:
        return [0.0, 0.0, 1.0]
    n = [v / c for v in n]
    sinal = next((1.0 if v > 0 else -1.0 for v in reversed(n) if abs(v) > 0.001), 1.0)
    return [sinal * v for v in n]


def _area_no_espaco(contorno, n) -> tuple[float, float, float, float]:
    x = [-n[1], n[0], 0.0] if abs(n[2]) < 0.99999 else [1.0, 0.0, 0.0]
    c = math.hypot(*x)
    x = [v / c for v in x]
    y = [n[1] * x[2] - n[2] * x[1], n[2] * x[0] - n[0] * x[2], n[0] * x[1] - n[1] * x[0]]
    o = contorno[0]
    d = [[p - q for p, q in zip(r, o)] for r in contorno]
    area, u, v = _area([(sum(p * q for p, q in zip(r, x)), sum(p * q for p, q in zip(r, y))) for r in d])
    return (area, *(o[k] + u * x[k] + v * y[k] for k in range(3)))


def iguais(a, b) -> bool:
    if a[1] != b[1]:
        return False
    p, q = a[0].split(), b[0].split()
    if len(p) != len(q) or p[:1] != q[:1]:
        return False
    if p[0] == "B" and (p[7:] == ["0"] * 3 or q[7:] == ["0"] * 3):     # seção redonda: o envio não diz a altura
        p, q = p[:7], q[:7]
    areas = (1, 6) if p[0] == "P" else (1,) if p[0] in ("Q", "S") else ()
    return all(abs(float(u) - float(v)) <= (max(1.5, TOL_AREA * abs(float(u))) if k in areas else TOL)
               for k, (u, v) in enumerate(zip(p, q)) if k)
