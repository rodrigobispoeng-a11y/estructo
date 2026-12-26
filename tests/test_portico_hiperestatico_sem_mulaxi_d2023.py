"""D-2023 (VI.10b4k, C5, OBRA-3 R02): o hiperestático de protensão no pórtico sem o MULAXI, como o TQS.

Leitura do TQS (só a regra; os números da obra ficam na pasta privada): no CASSIM.DAT do TQSW (lista dos casos do
pórtico) o caso «HIPER — Hiperestático de protensão» é «(0) não afetada por MULAXI» e «não afetada por VT», ao contrário
de TODAS, PP, PERM, ACID e FORALI («(1) afetada por MULAXI»). No FOR0001.RSX da OBRA-3 o caso 5 encurta o lance do P8
com a rigidez axial EA/L × 1, e os casos 1–4 com × 10. Com o MULAXI o pilar virava apoio quase rígido e prendia o P·e
das vigas protendidas: no topo do P8, 1,47 tf no Estructo × 0,53 no TQS; sem ele, 0,51.

Oráculo independente (conta à mão no próprio teste): num lance de pilar sem carga ao longo dele, o encurtamento entre
os nós vale N·L/(E·A·fA), com E = Ecs da NBR 6118:2023, 8.2.8 (αi·αE·5600·√fck, granito αE = 1,0), A = b·h da seção e
fA o multiplicador da área. O hiperestático tem de sair com fA = 1; o peso próprio, com fA = MULAXI.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import vtn as vt
from estructo.lajes import hiperestatico as hp
from estructo.modelo import Criterio
from estructo.modelo import protensao_lajes as pl


def _projeto(sem_mulaxi: float | None = None):
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    (x0, y0), (x1, y1) = viga.pontos
    pav.protendido = True
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=[(x0, y0), (x1, y1)], largura=viga.b,
                                               cordoalhas_por_cabo=2, numero_cabos=4))
    if sem_mulaxi is not None:
        proj.criterios.append(Criterio(vt.CRITERIO_HIPERESTATICO, sem_mulaxi, "edifício", ed.id))
    return proj, ed


@pytest.fixture(scope="module")
def com_criterio():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _projeto()
    return pm.portico_resolvido(proj, ed, "teste")


@pytest.fixture(scope="module")
def sem_criterio():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _projeto(0.0)
    return pm.portico_resolvido(proj, ed, "teste")


def _ecs_a_mao(fck: float) -> float:
    """Ecs em kN/m², NBR 6118:2023, 8.2.8: Eci = αE·5600·√fck (MPa, granito αE = 1,0), αi = 0,8 + 0,2·fck/80 ≤ 1."""
    eci = 1.0 * 5600.0 * math.sqrt(fck)
    ai = min(1.0, 0.8 + 0.2 * fck / 80.0)
    return ai * eci * 1000.0


def _fatores_da_area(portico, caso: str) -> list[float]:
    """fA medido em cada barra de lance de pilar vertical, sem trecho rígido e com |N| > 0,5 kN: N_médio·L/(E·A·Δ)."""
    snap, res = portico[0], portico[1]
    nos = {n.id: n for n in snap.nos}
    secoes = {s.id: s for s in snap.secoes}
    mats = {m.id: m for m in snap.materiais}
    r = res[caso]
    # só barras sem carga concentrada e sem carga distribuída parcial: N linear ao longo do lance, e o encurtamento é
    # L·N_médio/(E·A·fA) (integral de N/(E·A·fA) com N linear)
    carregadas = {c.barra_id for c in snap.cargas_concentradas if c.caso == caso}
    carregadas |= {c.barra_id for c in snap.cargas if c.caso == caso and c.trecho is not None}
    saida = []
    for b in snap.barras:
        if b.id in carregadas:                        # só o trecho sem carga: N constante
            continue
        if not (b.origem and b.origem[0].motivo == "lance_pilar") or b.offset_i or b.offset_j or b.mola_i or b.mola_j:
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        if math.hypot(a.x - c.x, a.y - c.y) > 1e-6:
            continue
        f = r.esforcos[b.id]                          # forças locais nas pontas: f[0] na ponta i, f[6] na j
        n = (f[0] - f[6]) / 2.0                       # normal média do trecho (N linear)
        if abs(n) < 0.5:
            continue
        s = secoes[b.secao_id]
        if dict(s.dimensoes).keys() != {"b", "h"}:
            continue
        area = dict(s.dimensoes)["b"] * dict(s.dimensoes)["h"]          # à mão, não a área da seção do pórtico
        m = mats[b.material_id]
        e = m.fator_e * _ecs_a_mao(m.fck)
        comprimento = abs(c.z - a.z)
        encurtamento = (r.deslocamentos[b.no_j][2] - r.deslocamentos[b.no_i][2]) * (1 if c.z > a.z else -1)
        if abs(encurtamento) < 1e-12:
            continue
        saida.append(-n * comprimento / (e * area * encurtamento))
    return saida


def test_hiperestatico_encurta_o_pilar_com_a_area_sem_o_mulaxi(com_criterio):
    snap = com_criterio[0]
    assert any(c.id == hp.CASO for c in snap.casos)
    mulaxi = vt._par(snap, "portico_mulaxi", 1.0)
    assert mulaxi > 1.0                                   # o exemplo tem o MULAXI ligado (senão o teste não prova nada)
    fa_hip = _fatores_da_area(com_criterio, hp.CASO)
    fa_pp = _fatores_da_area(com_criterio, "PP")
    assert fa_hip and fa_pp
    assert all(f == pytest.approx(1.0, rel=1e-3) for f in fa_hip)
    principal = max(mulaxi, vt._par(snap, "portico_transicao_multiplicador", 1.0)) \
        if vt._par(snap, "portico_vtn", 0.0) >= 0.5 else mulaxi
    assert all(f == pytest.approx(principal, rel=1e-3) for f in fa_pp)   # o PP continua com o MULAXI (CASSIM: «1»)


def test_criterio_desligado_volta_ao_mulaxi(sem_criterio):
    snap = sem_criterio[0]
    mulaxi = vt._par(snap, "portico_mulaxi", 1.0)
    principal = max(mulaxi, vt._par(snap, "portico_transicao_multiplicador", 1.0)) \
        if vt._par(snap, "portico_vtn", 0.0) >= 0.5 else mulaxi
    fa_hip = _fatores_da_area(sem_criterio, hp.CASO)
    assert fa_hip and all(f == pytest.approx(principal, rel=1e-3) for f in fa_hip)


def test_o_hiperestatico_se_superpoe_com_os_outros_casos(com_criterio):
    """O caso resolvido no snapshot sem o MULAXI leva o hash do snapshot do pórtico: as combinações somam."""
    from estructo.analitico import combinacoes as cm
    snap, res, combs, _av = com_criterio
    assert res[hp.CASO].hash_snapshot == snap.hash
    assert res[hp.CASO].conjunto == "ELU_vertical"
    comb = next(c for c in combs if any(caso == hp.CASO for caso, _f in c.parcelas))
    cm.combinar(res, comb)                               # não recusa a superposição


def test_vtn_e_enrijecido_usam_o_mesmo_hiperestatico(com_criterio):
    """O TQS tem um só caso 5, somado às combinações principais e às do VTN (D-1840, D-1848, D-2023)."""
    res = com_criterio[1]
    for extra in (com_criterio.vtn, com_criterio.enrijecido):
        if extra is None:
            continue
        s2, r2 = extra
        assert r2[hp.CASO].hash_snapshot == s2.hash
        assert r2[hp.CASO].esforcos == res[hp.CASO].esforcos
    assert com_criterio.vtn is not None                  # o exemplo tem pilar que nasce em viga (D-1054)


def test_sem_mulaxi_nada_muda():
    """Com o MULAXI 1 (sem VTN) o snapshot do hiperestático é o próprio pórtico."""
    from estructo.analitico import portico, cargas
    proj, ed = _projeto()
    proj.criterios.append(Criterio("portico_mulaxi", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_vtn", 0.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert vt.portico_sem_mulaxi(snap) is None
