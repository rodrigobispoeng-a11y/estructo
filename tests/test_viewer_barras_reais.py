"""G14V.14 (10/12/2026): as barras do viewer com a geometria real da vista 3D.

Oráculo: o eixo que a vista 3D varre (`colisao.cena.eixo_de_exibicao`, sobre `barra3d.curva`: dobras em arco de raio
r = D/2 + ø/2, NBR 6118 9.4.2.3 / 9.4.6.1). O `eixoReal` do viewer.html roda no Node com os cantos e o r que o Python
grava no viewer, e tem de dar os mesmos pontos (± 1 µm). Sem Node na máquina, o teste do JS é pulado (o do Python não).
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from estructo.bim.exportar_ifc import BarraIFC, barras_da_colocacao
from estructo.bim.viewer import _eixo_e_raio
from estructo.colisao import barra3d as b3
from estructo.colisao.cena import PASSO_ARCO, eixo_de_exibicao

VIEWER = Path(__file__).resolve().parents[1] / "estructo" / "bim" / "viewer" / "viewer.html"

# estribo 20 × 40 cm fechado (ø5, pino 3ø), barra com dois ganchos a 90° (ø16), gancho de 135° de estribo aberto (ø6,3)
ESTRIBO = b3.Barra3D("e", ((0, 0, 0), (0.2, 0, 0), (0.2, 0, 0.4), (0, 0, 0.4)), 5.0, "60A", "estribo", True)
GANCHOS = b3.Barra3D("l", ((0, 0, 0.3), (0, 0, 0), (3.0, 0, 0), (3.0, 0, 0.3)), 16.0)
GANCHO_135 = b3.Barra3D("g", ((0.05, 0, 0.35), (0, 0, 0.4), (0, 0, 0), (0.2, 0, 0), (0.2, 0, 0.4), (0.01, 0, 0.4),
                              (0.06, 0, 0.35)), 6.3, "50A", "estribo")
CASOS = (ESTRIBO, GANCHOS, GANCHO_135)


def _ifc(b: b3.Barra3D) -> BarraIFC:
    return barras_da_colocacao([b], "pav")[0]


def test_barra_ifc_leva_fechada_uso_e_pino():
    bi = _ifc(ESTRIBO)
    assert bi.fechada and bi.uso == "estribo" and bi.pino is None
    assert bi.pontos[0] == bi.pontos[-1]            # o IFC continua com o ponto de fechamento


def test_raio_e_cantos_que_vao_ao_viewer():
    cantos, fecha, r = _eixo_e_raio(_ifc(ESTRIBO))
    assert fecha and len(cantos) == 4                # sem o ponto repetido do fechamento
    # r no eixo = D/2 + ø/2; estribo ø5 CA-60: D = 3ø (NBR 6118 9.4.6.1) → r = 7,5 + 2,5 = 10 mm
    assert r == pytest.approx(0.010)
    _c, fecha, r = _eixo_e_raio(_ifc(GANCHOS))
    # ø16 CA-50 longitudinal: D = 5ø (9.4.2.3, ø < 20) → r = 40 + 8 = 48 mm
    assert not fecha and r == pytest.approx(0.048)


def test_trecho_curto_vai_pela_poligonal():
    curta = b3.Barra3D("c", ((0, 0, 0.01), (0, 0, 0), (1, 0, 0)), 16.0)   # 1 cm < recuo da dobra
    assert _eixo_e_raio(_ifc(curta))[2] == 0.0


def _js_eixo_real() -> str:
    texto = VIEWER.read_text(encoding="utf-8")
    m = re.search(r"// <eixoReal>\n(.*?)// </eixoReal>", texto, re.S)
    assert m, "viewer.html sem o bloco eixoReal"
    return m.group(1)


@pytest.mark.skipif(shutil.which("node") is None, reason="sem Node para rodar o JS do viewer")
def test_eixo_do_viewer_igual_ao_da_vista_3d():
    entradas = [list(_eixo_e_raio(_ifc(b))) for b in CASOS]
    prog = _js_eixo_real() + f"\nconst E={json.dumps(entradas)};\n" \
        f"console.log(JSON.stringify(E.map(([c,f,r])=>eixoReal(c,f,r,{PASSO_ARCO!r}))));"
    saida = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)
    for b, (pts_js, fecha_js) in zip(CASOS, saida):
        pts_py, fecha_py = eixo_de_exibicao(b)
        assert fecha_js == fecha_py, b.id
        assert len(pts_js) == len(pts_py), b.id
        for p, q in zip(pts_js, pts_py):
            assert math.dist(p, q) < 1e-6, b.id
    # o gancho de 135° sai em arco (pontos a cada 7,5° no máximo), não em quina
    assert len(saida[2][0]) > 7 + 135 / 7.5
