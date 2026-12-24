"""D-1768: o estribo de 4 ramos do TQS com o lado de cima sobreposto (1 em 0x11C e em 0x114) são duas posições, um
externo fechado (N) e um interno comum (N + 1).

Oráculo: as tabelas de ferros das pranchas do TQS da OBRA-15 (Superior, 18/12/2026), contas à mão:
- VPROT204, 50/30, cobrimento 2, ø6,3: N7 104 C=206 e N8 104 C=98, com «46», «26» e «15» no croqui. Externo 50 − 4 = 46 e
  30 − 4 = 26; interno ⌊(46 − 0,63)/3 + 0,63⌋ = ⌊15,75⌋ = 15. TQS: 2·(46 + 26) + 46 + 16 = 206 e 2·(15 + 26) + 16 = 98.
  Pontas do Estructo (D-524): 5 + 2,5·0,63 = 6,575 → ⌈190 + 13,15⌉ = 204 e ⌈82 + 13,15⌉ = 96, com a ressalva da D-1010.
- VPROT201, 125/35, ø8: N11 35 C=443 e N12 35 C=160. Externo 121 × 31 (2·152 + 121 + 18 = 443); interno
  ⌊(121 − 0,8)/3 + 0,8⌋ = ⌊40,87⌋ = 40 (2·71 + 18 = 160).
- VPROT207, 50/30, ø8: N9 C=100 = 2·(w + 26) + 18 → w = 15 = ⌊(46 − 0,8)/3 + 0,8⌋ = ⌊15,87⌋.
- VPROT202 N10 (1 em 0x11C, 0 em 0x114): 286 = 2 × 143 peças iguais C=130, como já era (D-1011).
"""
from __future__ import annotations

import pytest
from test_fatia_viga_grelha import caso
from test_tqs_armadura_vigas import DADOS, _f

from estructo.aplicacoes import viga_desenho as vd
from estructo.colisao import viga_3d as v3
from estructo.tqs.tabela_ferros import c_do_estribo_aceito
from estructo.vigas import armacao as am
from estructo.vigas import processamento as pr


def _viga(fechado: bool, extra=()):
    proj, edf, ter, v = caso(q=20.0)
    ferros = [f for f in DADOS["ferros"] if f["tipo"] != "estribo"]
    ferros.append(_f(7, "estribo", 20, 6.3, b=50.0, h=30.0, cobrimento=2.0, fechado=fechado, ramos=4,
                     faixas=[[10.0, 130.0, 12.0], [130.0, 280.0, 15.0]]))
    v.armadura_tqs = {**DADOS, "ferros": ferros + list(extra)}
    vp = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return vp


def test_externo_fechado_e_interno_como_na_tabela_do_tqs():
    arm = _viga(True).armacao
    assert [(e.papel, e.b, e.h, e.ramos, e.fechado, arm.marca(e), e.qtd) for e in arm.estribos] == [
        ("externo", 46.0, 26.0, 4, True, 7, 10), ("interno", 15, 26.0, 4, False, 8, 10),
        ("externo", 46.0, 26.0, 4, True, 7, 10), ("interno", 15, 26.0, 4, False, 8, 10)]
    pos = {p.marca: p for p in arm.posicoes()}
    assert (pos[7].quantidade, pos[7].comprimento_cm) == (20, 204) and c_do_estribo_aceito(6.3, 204, 206)
    assert (pos[8].quantidade, pos[8].comprimento_cm) == (20, 96) and c_do_estribo_aceito(6.3, 96, 98)
    assert all(e.posicoes == 10 for e in arm.estribos)


@pytest.mark.parametrize("b_ext, phi, w", [(46.0, 6.3, 15), (46.0, 8.0, 15), (121.0, 8.0, 40)])
def test_largura_do_interno(b_ext, phi, w):
    assert am.largura_estribo_interno(b_ext, 4, phi) == w


def test_sem_o_fechado_continuam_dois_iguais():
    arm = _viga(False).armacao
    assert {(e.papel, e.ramos, e.b, e.fechado) for e in arm.estribos} == {("", 4, 31, False)}
    assert {p.marca: p for p in arm.posicoes()}[7].quantidade == 40


def test_numero_do_interno_ocupado_vira_aviso():
    arm = _viga(True, [_f(8, "estribo", 4, 6.3, b=19.0, h=30.0, cobrimento=2.0, faixas=[[290.0, 350.0, 15.0]])]).armacao
    (n,) = {arm.marca(e) for e in arm.estribos if e.papel == "interno"}
    assert n not in (7, 8) and any("D-1768" in a for a in arm.avisos)


def test_detalhe_e_3d_com_o_externo_e_o_interno():
    vp = _viga(True)
    arm = vp.armacao
    doc = vd.documento(vp.dimensionamento, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "N7/N8" in textos and "(4R)" in textos and {"C=204", "C=96", "46", "15"} <= set(textos)
    croquis = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca in (7, 8)]
    assert sorted({f.marca for f in croquis}) == [7, 8]
    # 3D: por posição, um estribo nos ramos 1 e 4 e outro nos ramos 2 e 3, igualmente espaçados (sem barras bastantes)
    ext, inn = arm.estribos[:2]
    t, ya, yb = 0.63, 2.0 + 0.315, 50.0 - 2.0 - 0.315
    assert v3._ramos(ext, 2.0, t, 50.0) == [(pytest.approx(ya), pytest.approx(yb))]
    p = (yb - ya) / 3
    assert v3._ramos(inn, 2.0, t, 50.0) == [(pytest.approx(ya + p), pytest.approx(ya + 2 * p))]


def test_viga_com_dois_tipos_de_estribo_mostra_os_dois_croquis():
    """VPROT202: N10 (dois iguais) num trecho e N11/N12 (externo e interno) no outro; o TQS desenha os dois croquis. Com
    outra bitola do mesmo conjunto (VPROT207: N6/N7 ø6,3 e N8/N9 ø8), só as chamadas a mais."""
    comum = _f(1, "estribo", 5, 6.3, b=50.0, h=30.0, cobrimento=2.0, ramos=4, faixas=[[290.0, 365.0, 15.0]])
    outra = _f(9, "estribo", 5, 8.0, b=50.0, h=30.0, cobrimento=2.0, fechado=True, ramos=4,
               faixas=[[370.0, 445.0, 15.0]])
    comum["n"] = 20
    vp = _viga(True, [comum, outra])
    arm = vp.armacao
    doc = vd.documento(vp.dimensionamento, arm, "V1")
    croquis = {o.ferro.marca for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"
               and o.ferro.forma_desenhada}
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert 20 in croquis and ({7, 8} <= croquis or {9, 10} <= croquis)
    for n in ("N7", "N8", "N9", "N10", "N20"):         # todas as posições chamadas embaixo de um croqui
        assert n in textos
    assert textos.count("46") == 1                      # o conjunto uma vez só
