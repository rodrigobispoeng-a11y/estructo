"""LP.8 no viewer G14V (07/12/2026): os cabos das lajes protendidas no viewer, como na «Vista espacial» e no IFC.

Oráculos à mão: as contagens do cabo de 2 cordoalhas (2 cordoalhas, 1 ponta de 90 cm na ativa, 2 placas em cada
ponta), o comprimento da ponta (0,90 m) e o resumo da ficha num caso de retas 3-4-5; a transformação da placa por
instância (a mesma fórmula do shader do viewer: P = o + (a·A + b·B + u·U)/100, A vertical, B = U × A) conferida contra o
bloco posicionado pela vista 3D (`cabos_3d.malhas_da_ancoragem`)."""
from __future__ import annotations

import base64
import json
import math
import re
import struct
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.bim.viewer import exportar_viewer
from estructo.bim.viewer import informacoes as inf
from estructo.lajes import cabos_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl


def _projeto_com_cabo():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    y = round((min(ys) + max(ys)) / 2, 3)
    c = pl.CaboLaje(nome="Cabo 5", numero=5, indice=1, rpu_id="r5", pontos=[(min(xs) + 0.5, y), (max(xs) - 0.5, y)],
                    cordoalhas=2, bitola=12.7, forca_p0=300.0, ancoragem_inicio="Ativa", ancoragem_fim="Passiva",
                    alturas=[(0.0, 5.0), (0.5, 4.0), (1.0, 5.0)])
    cm.aplicar(ed, cm.criar(ed, c, pav.id))
    return proj, ed, pav, la


def _dados(destino):
    return json.loads(re.search(r"const D=(\{.*?\});\n", destino.read_text(encoding="utf-8"), re.S).group(1))


def _floats(s):
    b = base64.b64decode(s)
    return struct.unpack(f"<{len(b) // 4}f", b)


def test_cabos_no_viewer_com_cordoalhas_ponta_e_placas(tmp_path):
    """Um cabo de 2 cordoalhas, ativa no início e passiva no fim: 2 tubos de cordoalha (tipo 1, capa de 15 mm) e
    2 pontas para o macaco (tipo 2) de 0,90 m; 4 placas (2 «A» e 2 «P»), todas da laje L1 do pavimento."""
    proj, ed, pav, la = _projeto_com_cabo()
    d = _dados(exportar_viewer(ed, tmp_path / "v.html", projeto=proj, armaduras=True))
    c = d["cabos"]
    assert c is not None and c["chaves"] == [f"{la.id}|{pav.id}"]
    assert sorted(c["t"]) == [1, 1, 2, 2]
    assert len(c["k"]) == len(c["pos"]) == len(c["d"]) == len(c["n"]) == 4
    assert c["capa"] == pytest.approx(15.0)
    pts = _floats(c["p"])
    assert len(pts) == 3 * sum(c["n"])
    o = 0
    for t, n in zip(c["t"], c["n"]):
        seg = [pts[o + 3 * i:o + 3 * i + 3] for i in range(n)]
        o += 3 * n
        if t == 2:
            assert n == 2 and math.dist(*seg) == pytest.approx(0.90, abs=1e-5)
    assert set(c["chaves"]) <= set(d["fichas"])
    assert sorted(c["anc"]["tipo"]) == ["A", "A", "P", "P"]
    assert len(_floats(c["anc"]["o"])) == 5 * 4
    assert set(c["modelos"]) == {"A", "P"} and "pocket" in c["modelos"]["A"] and "pocket" not in c["modelos"]["P"]
    assert c["op"]["pocket"] == pytest.approx(0.55)
    ficha = d["fichas"][c["chaves"][0]]
    grupo = next(g for g in ficha["grupos"] if g[0] == "Protensão")
    assert grupo[1][-1][0] == "F5" and grupo[1][-1][1].startswith("1 cabo, 2 cordoalhas Ø 12,7 mm")


def test_sem_armaduras_ou_sem_cabos_nao_ha_cabos(tmp_path):
    proj, ed, _pav, _la = _projeto_com_cabo()
    assert _dados(exportar_viewer(ed, tmp_path / "a.html", projeto=proj))["cabos"] is None
    from tools.exemplo_3d import projeto_exemplo
    p2 = projeto_exemplo()
    assert _dados(exportar_viewer(p2.edificios[0], tmp_path / "b.html", projeto=p2, armaduras=True))["cabos"] is None


@pytest.mark.parametrize("tipo, direcao", [("A", (1.0, 0.0)), ("P", (-0.6, 0.8))])
def test_placa_por_instancia_igual_a_da_vista_3d(tipo, direcao):
    """O viewer manda o modelo em cm locais (a, b, u) uma vez e, por placa, a origem e a direção; o shader faz
    P = o + (a·A + b·B + u·U)/100 com A = (0, 0, 1), U = (dx, dy, 0) normalizado e B = U × A. Tem de dar os mesmos
    vértices que a vista 3D (`malhas_da_ancoragem`, base `base_em_pe`)."""
    from estructo.protensao import ancoragem_3d as a3
    an = c3.Ancoragem3D("x", "c", 1, "inicio", tipo, (3.0, 4.0, 2.5), direcao, "p", 1)
    U = np.array([*direcao, 0.0]) / math.hypot(*direcao)
    A = np.array([0.0, 0.0, 1.0])
    B = np.cross(U, A)
    for (mat, v, _t), (mat2, g, _t2) in zip(a3.pecas_locais(tipo), c3.malhas_da_ancoragem(an)):
        assert mat == mat2
        P = np.asarray(an.origem) + (v[:, :1] * A + v[:, 1:2] * B + v[:, 2:3] * U) / 100.0
        assert np.allclose(P, g, atol=1e-9)


def test_resumo_da_ficha_por_feixe():
    """Duas cordoalhas do cabo C1 (ocorrência 1) e uma do C2, todas do F5: retas 3-4-5 de 5,0 m cada = 15,0 m; uma do
    F12 de 2,0 m. Ordem natural F5 antes de F12."""
    def cord(cabo, feixe, pts):
        return SimpleNamespace(laje_id="l1", pavimento_id="p", feixe=feixe, cabo_id=cabo, ocorrencia=1, bitola=12.7,
                               pontos=pts)
    r = inf.resumo_cabos([cord("c1", "F5", ((0, 0, 0), (3, 4, 0))), cord("c1", "F5", ((0, 0, 0), (0, 3, 4))),
                          cord("c2", "F5", ((1, 1, 1), (4, 5, 1))), cord("c9", "F12", ((0, 0, 0), (2, 0, 0)))])
    assert r == {"l1|p": [("F5", "2 cabos, 3 cordoalhas Ø 12,7 mm, 15,0 m"),
                          ("F12", "1 cabo, 1 cordoalha Ø 12,7 mm, 2,0 m")]}
