"""VP.6 (06/12/2026): detalhe dos cabos da calculadora protendida igual ao do FNSvigas (o mesmo caminho da viga
protendida do modelo, `protensao.cabos`).

Oráculo à mão: V1 avulsa (vão 1000 cm, pilares 30 cm, cabo padrão do V-PRO (5;25) (55;25) (515;8) (975;25) (1025;25)):
perfil de face a face (0 a 1030 cm) com z = 25 cm nas pontas (trecho reto até a face) e 8 cm no meio; nós nos eixos
x = 15 e 1015 cm; eixos numerados do detalhe a cada 100 cm a partir da face (D50 do VigaCalc), ordenada no eixo
x = 515 (meio) = 8,0 cm.
"""
from __future__ import annotations

import pytest

from estructo.protensao import vpro
from estructo.protensao.vigacalc import protensao_tqs as ptqs


def _v1():
    return vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 100.0, 20.0)


def test_cabo_para_o_detalhe_de_face_a_face():
    v = _v1()
    d = vpro.cabo_para_detalhe(v, v.cabos[0])
    assert d["perfil"][0] == (0.0, 25.0) and d["perfil"][-1] == (1030.0, 25.0)
    assert dict(d["perfil"])[515.0] == pytest.approx(8.0)
    assert d["nos"] == [15.0, 1015.0] and d["apoios"] == [("P1", 30.0), ("P2", 30.0)]
    assert d["n"] == 4 and d["ativa"] == "ini" and d["livres"] == [False, False]
    cabo, viga = ptqs.cabo_calculado(d)
    assert cabo.cordoalhas == 4 and viga.apoios == [(0.0, 30.0), (1000.0, 30.0)]


def test_documento_dos_cabos_com_elevacao_e_cortes():
    v = _v1()
    doc = vpro.documento_cabos(vpro.calcular(v))
    nomes = {n.nome for n in doc.niveis}
    assert "Protensão: armadura ativa (cordoalhas)" in nomes and "Protensão: cotas dos cabos" in nomes
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and hasattr(o.anotacao, "texto")]
    assert any("ELEVAÇÃO DOS CABOS" in t for t in textos)


def test_dois_cabos_um_abaixo_do_outro_com_o_nome_no_titulo():
    v = _v1()
    v.cabos.append(vpro.copiar_cabo(v.cabos[0], "C2"))
    doc = vpro.documento_cabos(vpro.calcular(v))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and hasattr(o.anotacao, "texto")]
    assert any("C1" in t and "ELEVAÇÃO" in t for t in textos) and any("C2" in t and "ELEVAÇÃO" in t for t in textos)
