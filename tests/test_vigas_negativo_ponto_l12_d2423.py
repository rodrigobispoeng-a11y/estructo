"""VI.11c2o (D-2423): com o negativo por lado (D-2313), cada lado do apoio fica com o maior negativo entre o eixo
efetivo e o ponto a L/12 dele (o 2º dos 13 pontos da VGESFS, L entre os eixos efetivos do vão), como o RELGER do TQS V26
no «Diagrama M[-] não usual» (geometria especial da obra-padrão, Piso 1, V1 vão 2 no P2: VGESFS ponto 0 = −1,349 tf·m,
ponto 1 = −3,137; RELGER M[-] à esquerda = 3,1 tf·m, As = 2,34 cm²; o Estructo dava a mínima 1,76 com o eixo efetivo).

Caso (oráculo à mão, kN·m e m): viga 20 × 50 de dois vãos; P1 de −0,10 a 0,10, P2 de 4,80 a 5,20, P3 de 9,90 a 10,10.
Eixos efetivos (14.6.2.4, a = mín(t/2; 0,3·h)): P1 lado dir. 0,10 − 0,10 = 0,00; P2 lado esq. 4,80 + 0,15 = 4,95, lado
dir. 5,20 − 0,15 = 5,05; P3 lado esq. 9,90 + 0,10 = 10,00.
Envoltória digitada M(x) (reta entre os pontos): 4,5 → −85; 5,0 → −40; 5,4625 → −70; 6,5 → −10.
- vão 2: L = 10,00 − 5,05 = 4,95, L/12 = 0,4125, ponto a 5,05 + 0,4125 = 5,4625: −70;
  eixo efetivo 5,05: −40 − 30·0,05/0,4625 = −43,2432; lado dir. = −70 (em 5,4625);
- vão 1: L = 4,95 − 0,00 = 4,95, ponto a 4,95 − 0,4125 = 4,5375: −85 + 45·0,0375/0,5 = −81,625;
  eixo efetivo 4,95: −85 + 45·0,45/0,5 = −44,5; lado esq. = −81,625 (em 4,5375);
- desligado: os eixos efetivos (−44,5 e −43,2432)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

XS = (0.0, 2.5, 4.5, 5.0, 5.4625, 6.5, 7.5, 10.0)
MS = (0.0, 50.0, -85.0, -40.0, -70.0, -10.0, 50.0, 0.0)


def _entrada():
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.8, 5.2), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.8, ap[0], ap[1]), VaoViga(2, 5.2, 9.9, ap[1], ap[2]))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 10.0, ap, vaos)


def _lados(ponto_l12):
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, XS, MS, tuple(0.0 for _ in XS)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True, negativo_ponto_l12=ponto_l12)
    return {s.rotulo: s for s in dm.dimensionar_viga(_entrada(), esf, par).flexao_lados}


def test_lado_fica_com_o_ponto_a_l12_quando_maior():
    lados = _lados(True)
    assert lados["Apoio P2 (dir.)"].s == pytest.approx(5.4625)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-70.0)
    assert lados["Apoio P2 (esq.)"].s == pytest.approx(4.5375)
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-81.625)


def test_desligado_so_o_eixo_efetivo():
    lados = _lados(False)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-43.2432, abs=1e-4)
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-44.5)


def test_diagrama_usual_nao_muda():
    """Diagrama usual (o negativo cresce até o apoio): o ponto a L/12 é menor e o lado segue o eixo efetivo, igual a
    D-2313 (−98,5 e −99,5 no caso dela)."""
    xs = (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0)
    ms = (0.0, 50.0, -85.0, -100.0, -95.0, 50.0, 0.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True, negativo_ponto_l12=True)
    lados = {s.rotulo: s for s in dm.dimensionar_viga(_entrada(), esf, par).flexao_lados}
    assert lados["Apoio P2 (esq.)"].md == pytest.approx(-98.5)
    assert lados["Apoio P2 (dir.)"].md == pytest.approx(-99.5)


@pytest.mark.parametrize("espelhada", [False, True])
def test_balanco_tambem_le_o_ponto_a_l12(espelhada):
    """D-4288: vão de 2,50 m e balanço além do P2 (2,50 a 2,90 m), 20 × 50. O pilar pega a viga antes da face do balanço, e o maior negativo fica
    fora do eixo efetivo dele. Eixos efetivos do P2: 2,50 + 0,15 = 2,65 e 2,90 − 0,15 = 2,75. Balanço de 2,75 a 4,85: L = 2,10, L/12 = 0,175, ponto a
    2,925. M(2,7) = −70, M(2,925) = −230 e M(4,85) = 0: no eixo efetivo −70 − 160·0,05/0,225 = −105,556; a L/12, −230."""
    p1, p2 = ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 2.5, 2.9)
    vaos = (VaoViga(1, 0.1, 2.5, p1, p2), VaoViga(2, 2.9, 4.85, p2, None))
    xs, ms = (0.0, 2.0, 2.7, 2.925, 4.85), (0.0, -20.0, -70.0, -230.0, 0.0)
    ap = (p1, p2)
    if espelhada:                                         # o balanço à esquerda do apoio
        vira = lambda a: ApoioViga(a.nome, PILAR, 4.85 - a.s1, 4.85 - a.s0)    # noqa: E731
        q1, q2 = vira(p1), vira(p2)
        ap, vaos = (q2, q1), (VaoViga(1, 0.0, 1.95, None, q2), VaoViga(2, 2.35, 4.75, q2, q1))
        xs, ms = tuple(4.85 - x for x in reversed(xs)), tuple(reversed(ms))
    ent = VigaEntrada("V1", "V1", 0.20, 0.50, 4.85, ap, vaos)
    assert [v.balanco for v in ent.vaos] == ([True, False] if espelhada else [False, True])
    env = dm.Envoltoria(xs, ms, ms, *[(0.0,) * 5] * 3)
    lado = "Apoio P2 (esq.)" if espelhada else "Apoio P2 (dir.)"
    md = {ligado: {r: m for r, _s, m in dm.negativos_por_lado(ent, env, ligado)["P2"]}[lado] for ligado in (True, False)}
    assert md[True] == pytest.approx(-230.0)
    assert md[False] == pytest.approx(-105.5556, abs=1e-3)
