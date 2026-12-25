"""VI.10e6 (D-2919): a laje que fica sem armadura diz o motivo dela, e não o erro interno do processamento.

- patamar de escada em U que só os lances sustentam (caso do BOT.4, D-1428): fora da grelha, sem viga nem pilar;
- laje de nível auxiliar com apoio próprio (o pilar P5 do mesmo caso): está na grelha do nível dela, não na do pavimento;
- nervurada recortada (L de 6 × 5 m sem o canto de 2 × 2 m) com RPUs: protendida. Das três RPUs, a que corre em y = 4 de
  x = 4,5 a 6 passa só no canto que falta: contam duas.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import processamento as lpr
from estructo.modelo import protensao_lajes as pl
from tests.test_fatia_laje_nervurada import caso as caso_nervurada
from tests.test_patamar_solto_bot4 import _caso as caso_patamar


def _erro(proj, ed, pav, nome="L1"):
    return next(lp for lp in lpr.processar_pavimento(proj, ed, pav.id).lajes.values() if lp.nome == nome).erro


def test_patamar_sustentado_so_pelos_lances():
    erro = _erro(*caso_patamar())
    assert "patamar de escada sem viga, pilar nem laje que o apoie no nível auxiliar 1" in erro
    assert "não é calculada" in erro and "nenhuma barra" not in erro
    assert not ld.fora_do_escopo(erro)                    # falta apoio no lançamento, a tarja não muda


def test_laje_de_nivel_auxiliar_com_apoio_proprio():
    erro = _erro(*caso_patamar(pilar_no_patamar=True))
    assert "nível auxiliar 1, fora da grelha do nível do pavimento" in erro and "só os lances" not in erro
    assert not ld.fora_do_escopo(erro)                    # a tarja não muda


@pytest.mark.parametrize("rpus, trecho", [
    ([], None),
    ([[(0.2, 1.0), (5.8, 1.0)]], "ela é protendida (1 RPU):"),
    ([[(0.2, 1.0), (5.8, 1.0)], [(0.2, 4.0), (3.8, 4.0)], [(4.5, 4.0), (6.0, 4.0)]],
     "ela é protendida (2 RPUs):"),
])
def test_nervurada_recortada_com_e_sem_rpus(rpus, trecho):
    proj, ed, cob = caso_nervurada()
    proc = _grelha(proj, ed, cob)
    laje = cob.lajes[0]
    laje.contorno = [(0.0, 0.0), (6.0, 0.0), (6.0, 3.0), (4.0, 3.0), (4.0, 5.0), (0.0, 5.0)]
    cob.rpus.extend(pl.RegiaoProtensaoUniforme(pontos=p, largura=1.0) for p in rpus)
    lp = lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes[laje.id]
    assert "só a laje retangular alinhada aos eixos" in lp.erro and lp.armacao is None
    assert trecho in lp.erro if trecho else "protendida" not in lp.erro
    assert ld.fora_do_escopo(lp.erro)                     # tarja «NÃO DETALHADA», como antes


def test_nervurada_retangular_com_lado_em_parte_sobre_viga_guarda_o_motivo():
    proj, ed, cob = caso_nervurada()
    proc = _grelha(proj, ed, cob)
    cob.vigas[0].pontos = [(0.0, 0.0), (3.0, 0.0)]        # a V1 só na metade do lado y0
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.2, 1.0), (5.8, 1.0)], largura=1.0))
    lp = lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes[cob.lajes[0].id]
    assert "não está todo sobre uma viga" in lp.erro and "ela é protendida (1 RPU):" in lp.erro
    assert "só a laje retangular" not in lp.erro


def _grelha(proj, ed, pav):
    from estructo.vigas import processamento as vp
    return vp.resolver_grelha(proj, ed, pav.id)
