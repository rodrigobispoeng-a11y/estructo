"""D-2533 (VI.11b2b, 22/12/2026): hiperestático de protensão das RPUs nas lajes do pórtico em Modelo VI.

Caso: o do `test_modelo_vi_montagem` (quadrado 6 × 6 m, vigas de borda, laje L1, P3 nascendo na laje), com uma RPU em
x e o momento isostático dado (m1 constante, sem depender do traçado do cabo).

Oráculos independentes (conta à mão):
1. Corte da faixa: em qualquer seção transversal a soma dos P·e das barras cortadas é m1 × largura da RPU (a força do
   cabo é uma só), com ou sem viga de borda na faixa, qualquer que seja a repartição entre as linhas.
2. Repartição (D-1231, medida no TQS): cada linha leva a fração da inércia b·h³/12 dela na soma das linhas da faixa.
3. Autoequilíbrio (Lin e Burns, *Design of Prestressed Concrete Structures*, 3.ª ed., cap. 10): a protensão não é
   carga externa, então Σ reações = 0; e os momentos do pórtico não são nulos.
"""
import math

import numpy as np
import pytest

from estructo.analitico import cargas, portico, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl
from test_pilar_nasce_laje_ip2 import _caso

M1 = -10.0                    # kN·m/m


def _portico_vi(y, largura):
    proj, ed, piso, _cob, _p3 = _caso()
    ed.modelo_estrutural = "VI"
    piso.rpus.append(pl.RegiaoProtensaoUniforme(
        nome="RPU 1", pontos=[(0.0, y), (6.0, y)], largura=largura, hiperestatico_calculado=True,
        hiperestatico={"s": [0.0, 6.0], "m1": [M1, M1], "por_inercia": True}))
    snap = hp.portico_com_hiperestatico(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    return piso, transferencia.transferir_edificio(proj, ed, snap).portico


def _cortadas(snap, x):
    """{y da linha: (P·e da barra, tipo)} das barras com o «ENGAST» cortadas pela seção em x."""
    nos, barras = {n.id: n for n in snap.nos}, {b.id: b for b in snap.barras}
    saida = {}
    for e in snap.engastamentos:
        if e.caso != hp.CASO:
            continue
        b = barras[e.barra_id]
        i, j = nos[b.no_i], nos[b.no_j]
        if min(i.x, j.x) < x < max(i.x, j.x):
            saida[round(i.y, 3)] = (math.hypot(*e.momento), b)
    return saida


@pytest.mark.parametrize("y, largura", [(1.5, 1.6), (0.5, 1.2)])
def test_soma_do_corte_da_a_forca_da_faixa(y, largura):
    _piso, snap = _portico_vi(y, largura)
    for x in (0.8, 2.3, 5.0):
        cortadas = _cortadas(snap, x)
        assert len(cortadas) > 1
        assert sum(m for m, _b in cortadas.values()) == pytest.approx(abs(M1) * largura, rel=1e-6)


def test_viga_de_borda_e_lajes_repartem_pela_inercia():
    _piso, snap = _portico_vi(0.5, 1.2)
    cortadas = _cortadas(snap, 2.3)
    vigas = [(m, b) for m, b in cortadas.values() if b.tipo == "portico"]
    lajes = [(m, b) for m, b in cortadas.values() if b.tipo == "grelha_laje"]
    assert len(vigas) == 1 and lajes
    secoes = {s.id: s for s in snap.secoes}

    def inercia(b):
        d = dict(secoes[b.secao_id].dimensoes)
        return d.get("b", d.get("bw")) * d["h"] ** 3 / 12.0
    # a linha de laje inteira dentro da faixa (a de borda da faixa também entra inteira, D-2538)
    m_laje, b_laje = max(lajes, key=lambda t: t[0])
    m_viga, b_viga = vigas[0]
    assert m_viga / m_laje == pytest.approx(inercia(b_viga) / inercia(b_laje), rel=1e-6)


def test_autoequilibrado_e_com_momento():
    _piso, snap = _portico_vi(1.5, 1.6)
    r = ss.resolver_snapshot(snap, hp.CASO)
    assert np.sum([v[:3] for v in r.reacoes.values()], axis=0) == pytest.approx([0.0, 0.0, 0.0], abs=1e-6)
    vigas = [b.id for b in snap.barras if b.tipo == "portico" and b.id in r.esforcos]
    assert max(abs(r.esforcos[k][4]) for k in vigas) > 0.05
