"""Planos de corte do viewer (pedido do Eng. Rodrigo, 22/12/2026): criados pela face, acesos pela tesoura.

Oráculos por conta manual no próprio teste; as funções puras do JavaScript (`16a-planos-de-corte.js`, entre as marcas
`<planos>`) rodam no node, como em `test_viewer_nervuras`. O uso com mouse e toque foi conferido no Chromium.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

FONTE = Path(__file__).resolve().parents[1] / "estructo" / "bim" / "viewer" / "fonte"


def _node(expr: str):
    if not shutil.which("node"):
        pytest.skip("node não instalado")
    js = (FONTE / "16a-planos-de-corte.js").read_text(encoding="utf-8")
    puro = js.split("// <planos>")[1].split("// </planos>")[0]
    r = subprocess.run(["node", "-e", f"{puro}\nconsole.log(JSON.stringify({expr}))"], capture_output=True, text=True,
                       check=True, timeout=60)
    return json.loads(r.stdout)


def test_normal_perto_de_um_eixo_vai_para_o_eixo_e_a_inclinada_fica():
    """9° de Z: vai a Z. 11° de Z (acima dos 10°) e o plano a 45° ficam com a normal da face, unitária."""
    s, c = math.sin(math.radians(9)), math.cos(math.radians(9))
    assert _node(f"alinhar([{2 * s},0,{2 * c}],10)") == [0, 0, 1]
    assert _node(f"alinhar([0,{-c},{s}],10)") == [0, -1, 0]
    s, c = math.sin(math.radians(11)), math.cos(math.radians(11))
    assert _node(f"alinhar([{s},0,{c}],10)") == pytest.approx([s, 0, c])
    assert _node("alinhar([3,3,0],10)") == pytest.approx([math.sqrt(0.5), math.sqrt(0.5), 0])


def test_arrasto_anda_pela_normal():
    """Eixo X pela origem; raio de (3; −5; 0) na direção +Y cruza o eixo em x = 3; de (3; −5; 7) também passa mais
    perto em x = 3 (as retas não se cruzam). Raio na própria direção da normal: sem resposta na tela (null)."""
    assert _node("aoLongo([0,0,0],[1,0,0],[3,-5,0],[0,1,0])") == pytest.approx(3)
    assert _node("aoLongo([0,0,0],[1,0,0],[3,-5,7],[0,1,0])") == pytest.approx(3)
    r = math.sqrt(0.5)                                     # raio a 45°: de (0; −4; 0) chega ao eixo em x = 4
    assert _node(f"aoLongo([1,0,0],[1,0,0],[0,-4,0],[{r},{r},0])") == pytest.approx(3)      # a partir de P = 1
    assert _node("aoLongo([0,0,0],[1,0,0],[-9,0.1,0],[1,0,0])") is None


def _area(q):
    n = [0.0, 0.0, 0.0]
    for a, b in zip(q, q[1:] + q[:1]):
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            n[k] += (a[i] * b[j] - a[j] * b[i]) / 2
    return math.sqrt(sum(c * c for c in n))


def test_contorno_do_plano_na_caixa():
    """Caixa 4 × 3 × 2: o plano X = 1 dá o retângulo 3 × 2 (área 6). No cubo unitário, o plano pelo centro com normal
    (1; 1; 1) dá o hexágono regular de lado √2/2, área 3√3/4. A área só sai certa com os vértices em ordem."""
    q = _node("poligonoNaCaixa([1,0,0],[1,0,0],[0,0,0],[4,3,2])")
    assert len(q) == 4 and all(p[0] == pytest.approx(1) for p in q) and _area(q) == pytest.approx(6)
    r = 1 / math.sqrt(3)
    h = _node(f"poligonoNaCaixa([.5,.5,.5],[{r},{r},{r}],[0,0,0],[1,1,1])")
    assert len(h) == 6 and _area(h) == pytest.approx(3 * math.sqrt(3) / 4)
    assert _node("poligonoNaCaixa([9,0,0],[1,0,0],[0,0,0],[4,3,2])") == []


def test_sem_reguas_e_com_a_barra_do_plano():
    corpo = (FONTE / "02-corpo.html").read_text(encoding="utf-8")
    assert 'id="eixos"' not in corpo
    for i in ("barraplano", "pl-inv", "pl-apagar", "pl-ok", "cortepav", "semcorte"):
        assert f'id="{i}"' in corpo
