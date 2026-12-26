"""FR.2a: critérios de detalhamento de pilares do procedimento França 9300 (D-1060, D-1063, D-1069).

Oráculo: contas à mão no próprio teste (comprimentos de corte em cm, estribos por ⌈altura/s⌉), independentes do
código. Regras, com as nossas palavras (o material França não vem para o repositório):
- pilar que nasce em sapata: acréscimo (critério, padrão 0, D-1063) no comprimento das barras do 1º lance e no ℓe dele;
- pilar que morre no fundo do reservatório: as barras sobem o traspasse do critério acima do nível (padrão 1,00 m,
  D-1069) e a faixa de estribos termina no nível.
"""
from __future__ import annotations

import math

import pytest

from estructo.pilares import armacao as ar

PHI = 12.5


def _lances():
    # dois lances de 3,00 m, 20 × 40, 6 φ12,5, estribo φ5 c/15
    return [ar.LanceArmacao("Térreo", 0.0, 3.0, 0.20, 0.40, 6, PHI, 5.0, 0.15, arranjo=(2, 3)),
            ar.LanceArmacao("Cobertura", 3.0, 6.0, 0.20, 0.40, 6, PHI, 5.0, 0.15, arranjo=(2, 3))]


def _armar(**kw):
    base = {"fck": 30.0, "cobrimento": 0.03, "prolongamento_topo": 0.50, "fim_no_topo": True, "traspasse_escritorio": True,
                "estribos_traspasse": ar.TRASPASSE_CONSTANTE}
    base.update(kw)
    return ar.armar_pilar(_lances(), **base)


def _long(arm, nivel):
    return [p for p in arm.posicoes if p.tipo == "longitudinal" and nivel in p.lances]


def _estribos(arm, nivel):
    return sum(p.quantidades[p.lances.index(nivel)] for p in arm.posicoes if p.tipo == "estribo" and nivel in p.lances)


def test_reservatorio_barras_sobem_100_e_estribos_param_no_nivel():
    # à mão: último lance de 300 cm; sem a regra, a barra morre no nível menos o cobrimento: 300 − 3 = 297 cm.
    # Com a regra (fundo do reservatório), sobe 100 cm acima do nível: C = 300 + 100 = 400 cm.
    # Estribos do último lance, faixa constante: ⌈300 / 15⌉ = 20 nos dois casos (a faixa termina no nível).
    sem = _armar()
    com = _armar(topo_reservatorio_cm=100)
    assert [p.comprimento_cm for p in _long(sem, "Cobertura")] == [297]
    assert [p.comprimento_cm for p in _long(com, "Cobertura")] == [400]
    assert _estribos(sem, "Cobertura") == _estribos(com, "Cobertura") == math.ceil(300 / 15)
    assert com.topo_reservatorio_cm == 100
    # o 1º lance não muda: 300 + traspasse 40φ (50 cm) = 350 cm
    assert [p.comprimento_cm for p in _long(com, "Térreo")] == [p.comprimento_cm for p in _long(sem, "Térreo")]


def test_reservatorio_curto_vira_pendencia_de_ancoragem():
    # 30 cm < ℓb,nec do φ12,5 em C30 (bem mais de 30 cm): a ancoragem nas paredes do reservatório fica como pendência
    com = _armar(topo_reservatorio_cm=30)
    assert any("reservatório" in p and "ℓb,nec" in p for p in com.pendencias)
    assert not any("reservatório" in p for p in _armar(topo_reservatorio_cm=100).pendencias)


def test_sapata_acrescimo_no_primeiro_lance_arranque_separado():
    # arranque separado: as barras do 1º lance começam no nível; à mão: 300 + 50 (40φ) = 350 cm; com o acréscimo
    # de 50 cm, 400 cm. O arranque (gancho 20 + embutimento 60 + traspasse 50 = 130 cm) não muda.
    kw = {"embutimento_arranque": 0.60, "gancho_arranque_cm": 20, "arranque_junto": False}
    sem, com = _armar(**kw), _armar(acrescimo_sapata_cm=50, **kw)
    assert [p.comprimento_cm for p in _long(sem, "Térreo")] == [350]
    assert [p.comprimento_cm for p in _long(com, "Térreo")] == [400]
    arr = [p.comprimento_cm for p in com.posicoes if p.tipo == "arranque"]
    assert arr == [p.comprimento_cm for p in sem.posicoes if p.tipo == "arranque"] == [20 + 60 + 50]
    assert com.acrescimo_sapata_cm == 50


def test_sapata_acrescimo_no_arranque_junto():
    # junto: o arranque é a barra do 1º lance; à mão: 20 + 60 + 300 + 50 = 430 cm; com 50 cm a mais, 480 cm
    kw = {"embutimento_arranque": 0.60, "gancho_arranque_cm": 20, "arranque_junto": True}
    sem, com = _armar(**kw), _armar(acrescimo_sapata_cm=50, **kw)
    assert [p.comprimento_cm for p in sem.posicoes if p.tipo == "arranque"] == [430]
    assert [p.comprimento_cm for p in com.posicoes if p.tipo == "arranque"] == [480]


def test_acrescimos_negativos_recusados():
    with pytest.raises(ValueError):
        _armar(acrescimo_sapata_cm=-10)
    with pytest.raises(ValueError):
        _armar(topo_reservatorio_cm=-10)


# ------------------------------------------------------------------------------------------ no edifício-modelo
@pytest.fixture(scope="module")
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    pr = projeto_exemplo()
    return pr, pr.edificios[0]


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_modelo_pilar_do_nucleo_sobe_no_reservatorio(exemplo):
    from estructo.aplicacoes import pilares_do_modelo as pm
    _pr, e = exemplo
    p6, p1 = _pilar(e, "P6"), _pilar(e, "P1")
    assert pm.morre_no_reservatorio(e, p6) and not pm.morre_no_reservatorio(e, p1)
    lances, _arr, _nb, _cob, arm = pm.armar(e, p6)
    # à mão: o último lance (Cobertura → Reservatório) tem o pé-direito da Cobertura, 2,00 m = 200 cm; com o padrão
    # de 1,00 m acima do fundo do reservatório: C = 200 + 100 = 300 cm (antes: 200 − cobrimento)
    topo = lances[-1]
    assert round(topo.altura * 100) == 200
    assert [p.comprimento_cm for p in _long(arm, topo.nivel)] == [300]
    assert arm.topo_reservatorio_cm == 100
    assert pm.armar(e, p1)[4].topo_reservatorio_cm == 0
    # desligado pelo critério (0): volta ao fim no topo (D-309)
    sem = pm.armar(e, p6, arranque={"traspasse_reservatorio": 0.0})[4]
    assert sem.topo_reservatorio_cm == 0
    assert next(p.comprimento_cm for p in _long(sem, topo.nivel)) < 200


def test_modelo_acrescimo_so_no_pilar_sobre_sapata(exemplo):
    from estructo.aplicacoes import pilares_do_modelo as pm
    _pr, e = exemplo
    p1, p4 = _pilar(e, "P1"), _pilar(e, "P4")      # P1 sobre sapata, P4 sobre bloco de estacas
    assert pm.acrescimo_sapata_cm(e, p1, None) == 0                     # padrão desligado (D-1063)
    assert pm.acrescimo_sapata_cm(e, p1, {"acrescimo_sapata": 0.5}) == 50
    assert pm.acrescimo_sapata_cm(e, p4, {"acrescimo_sapata": 0.5}) == 0
    sem = pm.armar(e, p1)
    com = pm.armar(e, p1, arranque={"acrescimo_sapata": 0.5})
    n1 = sem[0][0].nivel
    # à mão: as barras do 1º lance (ou o arranque, se junto) ficam 50 cm mais compridas; o resto não muda
    c_sem = sorted(p.comprimento_cm for p in sem[4].posicoes if p.tipo in ("arranque", "longitudinal") and n1 in p.lances)
    c_com = sorted(p.comprimento_cm for p in com[4].posicoes if p.tipo in ("arranque", "longitudinal") and n1 in p.lances)
    assert any(b - a == 50 for a, b in zip(c_sem, c_com))


def test_modelo_le_do_primeiro_lance_sobre_sapata(exemplo):
    from estructo.modelo.elementos import trechos_do_pilar
    from estructo.pilares.dimensionamento import acrescimo_no_primeiro_lance
    _pr, e = exemplo
    p1, p4 = _pilar(e, "P1"), _pilar(e, "P4")
    t0, t1 = trechos_do_pilar(e, p1)[0].topo, trechos_do_pilar(e, p1)[1].topo
    assert acrescimo_no_primeiro_lance(e, p1, t0.pavimento_id, t0.indice, 0.5) == 0.5
    assert acrescimo_no_primeiro_lance(e, p1, t1.pavimento_id, t1.indice, 0.5) == 0.0
    assert acrescimo_no_primeiro_lance(e, p1, t0.pavimento_id, t0.indice, 0.0) == 0.0
    t4 = trechos_do_pilar(e, p4)[0].topo
    assert acrescimo_no_primeiro_lance(e, p4, t4.pavimento_id, t4.indice, 0.5) == 0.0


def test_dados_do_documento_guardam_as_regras():
    from estructo.aplicacoes.pilar_desenho import dados_da_aplicacao, de_dados
    lances = _lances()
    arm = _armar(topo_reservatorio_cm=100, acrescimo_sapata_cm=50, embutimento_arranque=0.6, arranque_junto=False)
    d = dados_da_aplicacao("P1", lances, arm, [(2, 3), (2, 3)], nivel_base="Fundação", cobrimento=0.03, aco="CA-50",
                           aco_estribo="CA-60", embutimento_arranque=0.6)
    volta = de_dados(d)["armacao"]
    assert (volta.acrescimo_sapata_cm, volta.topo_reservatorio_cm) == (50, 100)


def test_3d_estribos_param_no_fundo_do_reservatorio():
    # a colocação 3D: as barras do último lance chegam a 6,00 + 1,00 m; os estribos ficam abaixo do nível (6,00 m)
    from estructo.aplicacoes.pilar_desenho import dados_da_aplicacao, de_dados
    from estructo.colisao import colocacao as co
    lances = _lances()
    arm = _armar(topo_reservatorio_cm=100)
    d = dados_da_aplicacao("P1", lances, arm, [(2, 3), (2, 3)], nivel_base="Fundação", cobrimento=0.03, aco="CA-50",
                           aco_estribo="CA-60", embutimento_arranque=None)
    barras = co.barras_pilar(de_dados(d))[0]
    longs = [b for b in barras if b.papel == "longitudinal"]
    ests = [b for b in barras if b.papel == "estribo"]
    assert max(p[2] for b in longs for p in b.pontos) == pytest.approx(7.0, abs=1e-6)
    assert max(p[2] for b in ests for p in b.pontos) < 6.0
