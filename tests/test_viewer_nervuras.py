"""P.4e3d3d (10/12/2026): nervuras das barras no viewer, só de perto, como na vista 3D (`colisao.nervuras`, D-1640).

Oráculos:
- o raio da superfície do JS (`raioNervurado`) é o do Python (`colisao.nervuras.raio_nervurado`) em toda a grade
  (± 1 nm), para CA-50 (ø16) e CA-60 entalhada (ø5);
- casca de um trecho reto de 25 cm de ø10 com tampa na ponta: raio de cada vértice da parede entre 1,004 R − 0 e
  (1,004 + 0,15) R, isto é, R·1,004 ≤ r ≤ R·1,004 + 0,075 ø (altura da nervura transversal); normais unitárias e
  para fora (produto com o raio > 0 na parede);
- alcance (à mão): ø10, passo 7 mm; tela de 1000 px de altura, campo de 45° (tg 22,5° = 0,41421). A 1 m do olho a
  altura vista é 2·1·0,41421 = 0,82843 m → 7 mm valem 0,007·1000/0,82843 = 8,45 px ≥ 3 (entra); a 3 m, 2,82 px (sai).
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from estructo.colisao import nervuras as nv

VIEWER = Path(__file__).resolve().parents[1] / "estructo" / "bim" / "viewer" / "viewer.html"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="sem Node para rodar o JS do viewer")


def _js() -> str:
    texto = VIEWER.read_text(encoding="utf-8")
    m = re.search(r"// <nervuras>\n(.*?)// </nervuras>", texto, re.S)
    assert m, "viewer.html sem o bloco das nervuras"
    return m.group(1)


def _node(corpo: str):
    prog = "const barrasNerv=[];\n" + _js() + "\n" + corpo
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def test_constantes_do_viewer_iguais_as_da_vista_3d():
    c = _node("console.log(JSON.stringify(NERV));")
    assert (c["passo"], c["altT"], c["altL"], c["topo"], c["flanco"], c["incl"], c["meiaL"], c["entalhe"],
            c["phiEnt"], c["folga"], c["trecho"], c["px"]) == (
        nv.PASSO, nv.ALTURA_TRANSVERSAL, nv.ALTURA_LONGITUDINAL, nv.TOPO_TRANSVERSAL, nv.FLANCO_TRANSVERSAL,
        nv.INCLINACAO_GRAUS, nv.MEIA_LARGURA_LONGITUDINAL, nv.PROFUNDIDADE_ENTALHE, nv.PHI_ENTALHADA,
        nv.FOLGA_NUCLEO, nv.COMPRIMENTO_TRECHO, nv.LIMITE_PX)


@pytest.mark.parametrize("phi", [16.0, 5.0])
def test_raio_do_viewer_igual_ao_da_vista_3d(phi):
    s = np.linspace(0.0, 0.05, 37)
    a = np.linspace(0.0, 2 * math.pi, 41, endpoint=False)
    js = np.array(_node(f"const S={json.dumps(s.tolist())},A={json.dumps(a.tolist())};"
                        f"console.log(JSON.stringify(S.map(s=>A.map(a=>raioNervurado({phi},s,a)))));"))
    py = nv.raio_nervurado(phi, s, a)
    assert np.max(np.abs(js - py)) < 1e-9


def test_casca_de_um_trecho_reto():
    out = _node("const e=eixoNervurado([[0,0,0],[1,0,0]],false,10);const m=malhaNerv(e,0,.25);"
                "console.log(JSON.stringify({p:[...m.pos],n:[...m.nor],t:m.ind.length/3,v:m.pos.length/3,"
                "tr:trechosNerv(e).length,lados:NERV.lados}));")
    p = np.array(out["p"]).reshape(-1, 3)
    n = np.array(out["n"]).reshape(-1, 3)
    lados = out["lados"]
    parede = p[:-(lados + 1)]                       # sem a tampa da ponta s = 0
    raio = np.hypot(parede[:, 1], parede[:, 2])
    R = 0.005
    assert raio.min() >= R * nv.FOLGA_NUCLEO - 1e-9
    assert raio.max() <= R * nv.FOLGA_NUCLEO + nv.ALTURA_TRANSVERSAL * 0.010 + 1e-9
    assert raio.max() > R * nv.FOLGA_NUCLEO + 0.9 * nv.ALTURA_TRANSVERSAL * 0.010   # as cristas aparecem
    assert np.allclose(np.linalg.norm(n, axis=1), 1.0, atol=1e-5)
    radial = parede.copy()
    radial[:, 0] = 0.0
    assert np.all(np.sum(n[:len(parede)] * radial, axis=1) > 0)                   # normais para fora
    assert p[:, 0].min() == pytest.approx(0.0) and p[:, 0].max() == pytest.approx(0.25)
    assert out["tr"] == 4                                                         # 1 m em trechos de 25 cm
    # o núcleo (1,004 R) cobre o tubo liso: a corda entre dois lados da casca fica fora do raio R
    assert nv.FOLGA_NUCLEO * math.cos(math.pi / lados) > 1.0


def test_so_de_perto():
    V = "const V={E:[0,0,0],f:[1,0,0],s:[0,1,0],u:[0,0,1],tg:Math.tan(22.5*Math.PI/180),asp:1.5,h:1000};"
    z = _node(V + "console.log(JSON.stringify([noAlcance(V,[1,0,0],0,10),noAlcance(V,[3,0,0],0,10),"
                  "noAlcance(V,[-1,0,0],0,10),noAlcance(V,[1,2,0],0,10)]));")
    # 8,45 px a 1 m (entra, profundidade 1); 2,82 px a 3 m (sai); atrás do olho e fora do campo, nunca
    assert z == [1, None, None, None]


def test_aneis_pelo_tamanho_na_tela():
    """Rodrigo (10/12): barras perto ficavam lisas porque o orçamento acabava em ~25 trechos (ø12,5 a 10 anéis por
    passo: 0,25 / (8,75 mm / 10) = 286 anéis × 80 = 22,9 mil triângulos). Com 4 anéis por passo até 10 px na tela, o
    trecho custa 2·40·(0,25/(8,75/4 mm) + 1) = 9 223 triângulos: o mesmo orçamento cobre ~2,5× mais trechos."""
    r = _node("console.log(JSON.stringify([aneisNerv(5),aneisNerv(15),aneisNerv(30),custoNerv(12.5,.25,4)]));")
    assert r[:3] == [4, 6, 10]
    assert r[3] == pytest.approx(2 * 40 * (0.25 / (0.00875 / 4) + 1))
