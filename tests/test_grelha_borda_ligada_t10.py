"""T.10 (achado da VI.10 na OBRA-1, 02-SUPERIOR, L102): sacada com uma cunha entre duas bordas livres, ligada ao resto
da laje só por um canto. No TQS (FOR0004M.GRE) a cunha se liga por barras sobre as bordas do contorno; no Estructo as
barras da cunha ficavam sem caminho até um apoio (K3-SEM-APOIO) e o cálculo parava.

Caso: o base do K.4a (laje 4,00 × 2,50, vigas 20 × 50, pilares nos cantos) mais a sacada L2 em C: faixa de 30 cm à
esquerda da V3 (x = 0) e, embaixo da V1, a cunha de (−0,30; −0,30) a (3,50; −0,30) e de volta a (0,10; −0,12), sem
tocar a face da V1 (y = −0,10) a não ser junto do canto."""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

SACADA = [(-0.3, -0.3), (3.5, -0.3), (0.1, -0.12), (0.0, 0.0), (0.0, 2.5), (-0.3, 2.5)]


def _snap(laje_no_pilar=0.0):
    proj, ed, tipo, _laje = _caso()
    # oráculo da D-91 (as bordas da cunha vão ao nó da viga no pilar do canto); com a regra do TQS (D-1937, padrão) a
    # ponta para na face do pilar, na mola G11, e a cunha fica presa só nela (teste abaixo)
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", laje_no_pilar, "edifício", ed.id))
    _pilares(ed)
    tipo.lajes.append(el.Laje("L2", contorno=list(SACADA), espessura=0.12))
    return grelha.gerar(proj, ed, tipo.id, 1)


def test_cunha_da_sacada_ligada_pelas_bordas():
    snap = _snap()
    codigos = {d.codigo for d in snap.diagnosticos}
    assert not codigos & {"K3-SEM-APOIO", "K6-DESCONEXO", "K6-BARRA-SEM-LIGACAO"}
    assert any(d.codigo == "K3-BORDA-LIGADA" and d.mensagem.startswith("L2:") for d in snap.diagnosticos)


def test_cunha_com_a_laje_no_pilar_fica_apoiada_na_mola_g11():
    """D-1937: com a regra do TQS (padrão) a borda y = 0 da faixa e a cunha param na face x = −0,10 / y = −0,10 do P1
    (20 × 20 no canto) e apoiam na mola G11 dali; nada fica sem apoio (os grupos soltos só dão o aviso K6-DESCONEXO)."""
    snap = _snap(1.0)
    codigos = {d.codigo for d in snap.diagnosticos}
    assert not codigos & {"K3-SEM-APOIO", "K6-BARRA-SEM-LIGACAO"}
    nos = {n.id: n for n in snap.nos}
    g11 = {(round(nos[v.no].x, 6), round(nos[v.no].y, 6)) for v in snap.vinculos
           if v.origem[0].motivo == "apoio_laje_grelha"}
    assert {(-0.1, 0.0), (0.0, -0.1)} <= g11


def test_laje_sem_trecho_solto_nao_ganha_barra_de_borda():
    """Contraprova: só o caso base (L1 apoiada nas quatro vigas): nenhuma barra de borda."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    snap = grelha.gerar(proj, ed, tipo.id, 1)
    assert not any(d.codigo == "K3-BORDA-LIGADA" for d in snap.diagnosticos)
