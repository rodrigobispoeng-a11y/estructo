"""D-2624 e D-2625 (VI.11d2s8): ponta da viga que termina em outra viga lida no eixo da que recebe, e a carga distribuída fora
da soma da reação.

Caso (oráculo à mão, kN·m e m): viga 20 × 60 de V1 (60 cm de largura, eixo em 0) a P2 (20 cm, eixo em 6,0).
0,3·h = 0,18; t/2 da V1 = 0,30 > 0,18: eixo efetivo a 0,30 − 0,18 = 0,12 do eixo da V1. P2: t/2 = 0,10 < 0,18: no eixo.
Envoltória digitada: M(0) = −130; M(0,5) = −70 (reta): no eixo efetivo −130 + 120·0,12 = −115,6; no eixo −130.
Leituras do TQS V26 (EST-OP-TRANS-16, Transição): VGESFS da V8, ponto 0 do vão 1, −9,542 tf·m = −93,6 kN·m; o pórtico do
Estructo dá −93,5 no eixo da V1 e −83,3 a 12 cm dele. RELGER: As 5,93 cm² (Estructo 5,92 no eixo, 5,23 antes)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga, reacao_dentro_do_apoio

XS = (0.0, 0.5, 1.5, 3.0, 5.0, 6.0)
MS = (-130.0, -70.0, 20.0, 60.0, -40.0, -100.0)


def _entrada(tipo=VIGA, largura=0.60):
    ap = (ApoioViga("V1", tipo, -largura / 2, largura / 2), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V8", "V8", 0.20, 0.60, 6.0, ap, (VaoViga(1, largura / 2, 5.9, ap[0], ap[1]),))


def _lado(entrada, no_eixo, xs=XS, ms=MS):
    esf = EsforcoViga("V8", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True, cortante_vao_efetivo=True, extremo_em_viga_no_eixo=no_eixo)
    r = dm.dimensionar_viga(entrada, esf, par)
    return {s.rotulo: s for s in r.flexao_lados}


@pytest.mark.norma("NBR 6118", "14.6.2.4")
def test_negativo_no_eixo_da_viga_que_recebe():
    antes = _lado(_entrada(), False)["Apoio V1 (dir.)"]
    assert antes.s == pytest.approx(0.12) and antes.md == pytest.approx(-115.6)
    s = _lado(_entrada(), True)["Apoio V1 (dir.)"]
    assert s.s == pytest.approx(0.0) and s.md == pytest.approx(-130.0)
    assert s.resultado.as_calc > antes.resultado.as_calc


def test_pilar_e_viga_estreita_nao_mudam():
    """No pilar vale o eixo efetivo (o trecho rígido do pórtico); na viga de 30 cm t/2 = 0,15 < 0,18, já no eixo."""
    assert _lado(_entrada(PILAR), True)["Apoio V1 (dir.)"].md == pytest.approx(-115.6)
    for no_eixo in (False, True):
        assert _lado(_entrada(largura=0.30), no_eixo)["Apoio V1 (dir.)"].md == pytest.approx(-130.0)


def test_apoio_interno_em_viga_larga_segue_no_eixo_efetivo():
    """Só o apoio extremo foi lido no TQS: o interno fica como estava."""
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("V2", VIGA, 5.7, 6.3), ApoioViga("P3", PILAR, 11.9, 12.1))
    e = VigaEntrada("V9", "V9", 0.20, 0.60, 12.0, ap, (VaoViga(1, 0.1, 5.7, ap[0], ap[1]), VaoViga(2, 6.3, 11.9, ap[1], ap[2])))
    novo = dm.com_extremos_no_eixo(e)
    assert novo is e and not any(a.no_eixo for a in e.apoios)


def test_pontos_de_leitura_e_vaos_com_o_mesmo_apoio():
    e = dm.com_extremos_no_eixo(_entrada())
    assert e.apoios[0].no_eixo and not e.apoios[1].no_eixo
    assert e.vaos[0].apoio_esq is e.apoios[0] and e.vaos[0].apoio_dir is e.apoios[1]
    assert dm.pontas_de_leitura(e.vaos[0], 0.60) == pytest.approx((0.0, 6.0))
    assert dm.pontas_de_leitura(_entrada().vaos[0], 0.60) == pytest.approx((0.12, 6.0))


def test_criterio_ligado_no_edificio():
    from estructo import criterios as cr
    assert bool(cr.valor_efetivo("vigas_extremo_em_viga_no_eixo", (), "NBR 6118:2023", edificio="e").valor) is True


def test_reacao_quase_nula_sem_a_carga_do_trecho_d2625():
    """V4 do Tipo 1 no P15 (ELU5 do VTN): cortante reto de +0,30 (11,80) a −0,60 (11,95) kN, com 6 kN/m; a ponta da viga fica em
    11,95. A reação é o salto na ponta, 0 − (−0,60) = +0,60 (TQS: +0,71). Somando os trechos de 0,24 kN (40 % do salto) daria
    0,60 − 0,90 = −0,30."""
    xs = (11.60, 11.80, 11.84, 11.88, 11.92, 11.95)
    vs = tuple(0.30 - 6.0 * (x - 11.80) for x in xs)
    assert vs[-1] == pytest.approx(-0.60)
    assert reacao_dentro_do_apoio(xs, vs, 11.8, 12.2) == pytest.approx(0.60)


def test_salto_entre_estacoes_diferentes_continua_na_soma_d2625():
    """O salto entre as pontas do trecho rígido (−40 em 4,95 a +50 em 5,05) não tem a inclinação dos vizinhos: R = 90."""
    xs, vs = (4.0, 4.9, 4.95, 5.05, 5.1, 6.0), (-30.5, -39.5, -40.0, 50.0, 49.5, 40.5)
    assert reacao_dentro_do_apoio(xs, vs, 4.8, 5.2) == pytest.approx(90.0)


def test_dois_saltos_iguais_seguidos_contam_d2625():
    """Dois trechos rígidos vizinhos com o mesmo salto (−40 → 0 → +40 em 10 cm cada): R = 80, não carga distribuída."""
    assert reacao_dentro_do_apoio((4.0, 4.9, 5.0, 5.1, 6.0), (-31.0, -40.0, 0.0, 40.0, 31.0), 4.8, 5.2) == pytest.approx(80.0)
