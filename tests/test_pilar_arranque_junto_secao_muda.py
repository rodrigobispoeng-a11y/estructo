"""Arranque junto com o 1º lance (D-317, D-421) quando as barras dele não seguem todas para o 2º lance: as que morrem,
as que dobram e os chumbadores saem como no arranque separado (D-424 e regra do Eng. Rodrigo de 19/11/2026: a barra sem
outra no mesmo alinhamento acima morre). Comprimentos à mão: gancho 20 + embutimento 50 + o que a barra tem no lance."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar

COB = 0.03
PE = 20 + 50                    # gancho e embutimento do arranque (cm)


def _la(nivel, z0, z1, b, h, arranjo, origem=(0.0, 0.0)):
    n = 2 * arranjo[0] + 2 * (arranjo[1] - 2)
    return ar.LanceArmacao(nivel, z0, z1, b, h, n, 12.5, 5.0, 0.12, arranjo=arranjo, origem=origem)


def _rotacao():
    return [_la("TER", 0.0, 1.80, 0.20, 0.60, (2, 4)), _la("SUP", 1.80, 4.80, 0.60, 0.20, (4, 2), (-0.20, 0.20))]


def _reducao():                 # 20 × 80 → 20 × 40 com a face de baixo comum: 4 das 10 cabem no estribo de cima
    return [_la("TER", 0.0, 1.80, 0.20, 0.80, (2, 5)), _la("SUP", 1.80, 4.80, 0.20, 0.40, (2, 3))]


def _menos_barras():
    return [_la("TER", 0.0, 1.80, 0.20, 0.40, (2, 4)), _la("SUP", 1.80, 4.80, 0.20, 0.40, (2, 3))]


def _engarrafa():               # recua 5 cm na face de baixo: a fiada dela dobra (1:5 → 25 cm de altura)
    return [_la("TER", 0.0, 1.80, 0.45, 0.20, (4, 2)), _la("SUP", 1.80, 4.80, 0.45, 0.15, (4, 2), (0.0, 0.05))]


def _armar(lances, opcao=ar.VARIACAO_CHUMBADORES, junto=True, **kw):
    return ar.armar_pilar(lances, fck=30.0, cobrimento=COB, prolongamento_topo=0.35, embutimento_arranque=0.5,
                          arranque_junto=junto, traspasse_escritorio=True, fim_no_topo=True,
                          estribos_traspasse=ar.TRASPASSE_CONSTANTE, variacao_secao=opcao, **kw)


def _grupos(arm, tipo):
    return [(p.comprimento_cm, p.quantidade, p.morre, p.engarrafa) for p in arm.posicoes
            if p.tipo == tipo and "TER" in p.lances]


def test_rotacao_todas_morrem_e_nascem_chumbadores():
    arm = _armar(_rotacao())
    assert _grupos(arm, "arranque") == [(PE + 180 - 3, 8, True, False)]
    assert _grupos(arm, "chumbador") == [(50 + 50, 8, False, False)]      # 40φ para cada lado, um por barra de cima


def test_reducao_seguem_as_que_cabem():
    arm = _armar(_reducao())
    assert _grupos(arm, "arranque") == [(PE + 180 + 50, 4, False, False), (PE + 180 - 3, 6, True, False)]
    assert _grupos(arm, "chumbador") == [(100, 6 - 4, False, False)]


def test_lance_de_cima_com_menos_barras():
    arm = _armar(_menos_barras())
    assert _grupos(arm, "arranque") == [(PE + 180 + 50, 6, False, False), (PE + 180 - 3, 2, True, False)]


def test_engarrafa_so_a_fiada_que_recua():
    arm = _armar(_engarrafa(), ar.VARIACAO_SEGUEM)
    # √(25² + 5²) − 25 = 0,5 → 1 cm a mais na dobrada
    assert _grupos(arm, "arranque") == [(PE + 180 + 50, 4, False, False), (PE + 180 + 1 + 50, 4, False, True)]


@pytest.mark.parametrize("lances", [_rotacao(), _reducao(), _menos_barras(), _engarrafa()])
@pytest.mark.parametrize("opcao", ar.VARIACOES)
def test_junto_e_separado_dao_as_mesmas_barras_acima_do_nivel(lances, opcao):
    junto, sep = _armar(lances, opcao), _armar(lances, opcao, junto=False)
    assert [(c - PE, *r) for c, *r in _grupos(junto, "arranque")] == _grupos(sep, "longitudinal")
    assert _grupos(junto, "chumbador") == _grupos(sep, "chumbador")


def test_fundacao_alta_com_barras_que_morrem_vai_toda_ate_o_fundo():
    arm = ar.armar_pilar(_menos_barras(), fck=30.0, cobrimento=COB, prolongamento_topo=0.35, embutimento_arranque=2.45,
                         arranque_junto=True, traspasse_escritorio=True, fim_no_topo=True, arranque_curto_cm=50)
    assert not any(p.curto for p in arm.posicoes) and any("D-1162" in p for p in arm.pendencias)


def _engarrafa_alto():          # lance de 3 m: no de 1,80 m a chamada da dobrada encosta no círculo do DET. A
    return [_la("TER", 0.0, 3.0, 0.45, 0.20, (4, 2)), _la("SUP", 3.0, 6.0, 0.45, 0.15, (4, 2), (0.0, 0.05))]


@pytest.mark.parametrize("lances", [_rotacao(), _reducao(), _menos_barras(), _engarrafa_alto()])
def test_detalhe_mostra_as_que_morrem_sem_sobreposicao(lances):
    arm = _armar(lances, ar.VARIACAO_SEGUEM)
    docs = [d for m in (pdt.MODELO_LANCE, pdt.MODELO_PRUMADA)
            for d in pdt.documentos("P1", lances, arm, nivel_base="FUND", cobrimento=COB, embutimento_arranque=0.5,
                                    modelo=m)]
    assert all(pdt.sobreposicoes(d) == [] for d in docs)
    saida, _esp = pdt._barras_do_lance(arm, lances, 0, 50, 0.5)
    simbolos = [b.simbolo for b in saida if b.pos.tipo == "arranque"]
    assert simbolos == ["cheia" if p.morre else "engarrafa" if p.engarrafa else "aberta"
                        for p in arm.posicoes if p.tipo == "arranque"]
