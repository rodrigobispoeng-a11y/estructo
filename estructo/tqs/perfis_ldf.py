"""MET.21d (D-3079): os perfis de aço no LDF do TQS (`SEC 'W 310 x 38,7'` e `MAT 'ASTM A572 50 345MPa'`). Sem Qt.

Na viga o LDF traz a seção `0.0/0.0` e só o nome do perfil; no pilar, o contorno já girado e o nome. Formato conferido no LDF de um
edifício de teste montado pela API (TQS V26.8.42, 25/12/2026).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

from estructo.modelo import perfis_metalicos as pf

_SEC = re.compile(r"(?<!\S)SEC\s+'([^']*)'")
_MAT = re.compile(r"(?<!\S)MAT\s+'([^']*)'")
TOL_CONTORNO = 0.001                   # m: vértice do contorno do TQS ao do catálogo


def secao_e_material(texto: str) -> tuple[str, str, str]:
    """(nome do perfil, material, texto sem os dois)."""
    sec, mat = _SEC.search(texto), _MAT.search(texto)
    return (sec.group(1).strip() if sec else "", mat.group(1).strip() if mat else "", _MAT.sub("", _SEC.sub("", texto)))


def _chave(nome: str) -> str:
    nome = re.sub(r"\s+", "", nome.lower().replace("×", "x").replace('"', "pol").replace(".", ","))
    return re.sub(r",(\d*?)0+(?=x|$)", lambda m: f",{m.group(1)}" if m.group(1) else "", nome)


@lru_cache(maxsize=1)
def _por_chave() -> dict[str, str]:
    return {_chave(n): n for n in pf.catalogo()}


pf.ao_mudar(_por_chave.cache_clear)


def do_catalogo(nome: str) -> str:
    """O nome do catálogo do Estructo para a designação do TQS («W 310 x 38,7» → «W 310 × 38,7»); "" se não houver."""
    return _por_chave().get(_chave(nome), "")


def no_ponto_do_pilar(nome: str, centro, angulo: float) -> tuple[float, float]:
    """O ponto do pilar do Estructo (m) para a caixa achada em `posicao`: no U, o eixo da alma, onde as vigas chegam no TQS (D-3361)."""
    p = pf.perfil(nome)
    if p.forma != "U":
        return centro
    d, a = (p.b - p.tw) / 2000, math.radians(angulo)
    return centro[0] - d * math.cos(a), centro[1] - d * math.sin(a)


def posicao(nome: str, poligono) -> tuple[tuple[float, float], float] | None:
    """(centro da caixa, ângulo em graus) do perfil no contorno do TQS (m), com a altura no y local; None se o contorno não for o do
    perfil. Na seção simétrica fica o menor ângulo."""
    alvo = pf.contorno_vivo(pf.perfil(nome))
    pts = [tuple(map(float, q)) for q in poligono]
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    direcoes = {round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90.0, 3) % 90.0 for a, b in zip(pts, pts[1:] + pts[:1])}
    for ang in sorted(d + 90.0 * k for d in direcoes for k in range(4)):
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        locais = [(x * c + y * s, -x * s + y * c) for x, y in pts]
        us, vs = [u for u, _ in locais], [v for _, v in locais]
        u0, v0 = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        if (all(any(math.dist((u - u0, v - v0), q) <= TOL_CONTORNO for q in alvo) for u, v in locais)
                and all(any(math.dist((u - u0, v - v0), q) <= TOL_CONTORNO for u, v in locais) for q in alvo)):
            return (u0 * c - v0 * s, u0 * s + v0 * c), ang
    return None
