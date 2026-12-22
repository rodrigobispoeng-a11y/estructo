"""VI.11s (D-2313, escolha do Eng. Rodrigo em 15/12/2026): o negativo de cada LADO do apoio é o momento do eixo efetivo
daquele lado (14.6.2.4: a = mín(t/2; 0,3·h) da face), como o M[-] do RELGER do TQS V26 (obra-padrão, Piso 2, V7:
M[-] à esquerda do vão 1 = 3,4 tf·m = ponto 0 da VGESFS, −3,37; à direita 6,7 = ponto 12, −6,697). O apoio fica com o
maior dos dois lados (a barra sobre o apoio é uma só).

Caso (oráculo à mão, kN·m e m): viga 20 × 50 de dois vãos, P2 de 4,80 a 5,20 (t = 0,40, a = mín(0,20; 0,15) = 0,15).
Envoltória digitada M(x): 4,5 → −85; 5,0 → −100; 5,5 → −95 (reta entre os pontos).
- lado esquerdo (vão 1), eixo efetivo 4,80 + 0,15 = 4,95: −85 − 15·0,45/0,5 = −98,5;
- lado direito (vão 2), eixo efetivo 5,20 − 0,15 = 5,05: −100 + 5·0,05/0,5 = −99,5;
- apoio = o maior: −99,5 (antes, o maior entre as faces: −100 no centro)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

XS = (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0)
MS = (0.0, 50.0, -85.0, -100.0, -95.0, 50.0, 0.0)


def _entrada():
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.8, 5.2), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.8, ap[0], ap[1]), VaoViga(2, 5.2, 9.9, ap[1], ap[2]))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 10.0, ap, vaos)


def _res(por_lado):
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, XS, MS, tuple(0.0 for _ in XS)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=por_lado)
    return dm.dimensionar_viga(_entrada(), esf, par)


def test_cada_lado_no_seu_eixo_efetivo():
    lados = {s.rotulo: s for s in _res(True).flexao_lados}
    assert lados["Apoio P2 (esq.)"].s == pytest.approx(4.95)
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-98.5)
    assert lados["Apoio P2 (dir.)"].s == pytest.approx(5.05)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-99.5)
    assert lados["Apoio P2 (dir.)"].resultado.as_calc > lados["Apoio P2 (esq.)"].resultado.as_calc


def test_apoio_fica_com_o_maior_lado():
    sec = {s.rotulo: s for s in _res(True).flexao}
    assert sec["Apoio P2"].md == pytest.approx(-99.5)


def test_desligado_maior_entre_as_faces():
    r = _res(False)
    assert {s.rotulo: s for s in r.flexao}["Apoio P2"].md == pytest.approx(-100.0)
    assert r.flexao_lados == ()


def test_trecho_rigido_usa_as_pontas():
    """Com o trecho rígido da viga no pilar o diagrama não tem estação no centro do apoio; as pontas (4,90 e 5,10) já são
    os eixos efetivos, como o DEPEV do TQS (Piso 2, V4 no P10: −89,4 e −114,8 kN·m de ELU nas pontas, 1,4 × os pontos
    12 e 0 da VGESFS, −64,1 e −81,7 kN·m)."""
    xs = (0.0, 2.5, 4.5, 4.9, 5.1, 5.5, 7.5, 10.0)
    ms = (0.0, 50.0, -85.0, -89.0, -99.0, -95.0, 50.0, 0.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True)
    lados = {s.rotulo: s for s in dm.dimensionar_viga(_entrada(), esf, par).flexao_lados}
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-89.0)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-99.0)


def test_salto_no_centro_cada_lado_com_o_seu_valor():
    """VI.11v (D-2316): pilar de 30 cm numa viga de h = 0,50 (a = mín(0,15; 0,15) = 0,15): os dois eixos efetivos caem
    no centro do apoio, onde o diagrama do pórtico tem o salto do momento do pilar (dois pontos com o mesmo x). Cada
    lado lê o seu limite: o esquerdo o valor da barra da esquerda, o direito o da barra da direita, como o TQS (obra-
    padrão, Piso 2, V5 no P7: VGESFS ponto 12 do vão 1 = −3,655 tf·m e ponto 0 do vão 2 = −5,384 tf·m; o pórtico do
    Estructo dá −48,8 e −72,3 kN·m de ELU, 1,4 × −34,9 e −51,6). Antes os dois lados tomavam o primeiro valor do salto.

    Oráculo à mão: P2 de 4,85 a 5,15, salto em 5,0 de −80 (esquerda) para −120 (direita)."""
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.85, 5.15), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.85, ap[0], ap[1]), VaoViga(2, 5.15, 9.9, ap[1], ap[2]))
    ent = VigaEntrada("V1", "V1", 0.20, 0.50, 10.0, ap, vaos)
    xs = (0.0, 2.5, 4.5, 5.0, 5.0, 5.5, 7.5, 10.0)
    ms = (0.0, 50.0, -60.0, -80.0, -120.0, -90.0, 50.0, 0.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True)
    r = dm.dimensionar_viga(ent, esf, par)
    lados = {s.rotulo: s for s in r.flexao_lados}
    assert lados["Apoio P2 (esq.)"].s == pytest.approx(5.0)
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-80.0)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-120.0)
    assert {s.rotulo: s for s in r.flexao}["Apoio P2"].md == pytest.approx(-120.0)
