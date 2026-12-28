"""AS.4k: o joelho com viga dos dois lados do pilar na mesma conta (D-3697). Oráculos à mão nas docstrings: simetria, retas das mesas, equilíbrio e o cortante
no painel da alma."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = "W 360 × 44,6", "W 360 × 64,0"
CASO = (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)
OUTRO = lt.OUTRO


def barra(nome: str, perfil: str, ponta: int = 0, comprimento: float = 0.0) -> lt.Barra:
    return lt.barra_do_perfil(nome, perfil, ACO, ponta, comprimento)


def dois(angulo: float = 5.71, outro: float = 5.71, viga=VIGA, outra=None, pilar=PILAR, desnivel: float = 0.0, casos=(CASO, CASO), **k) -> lt.Parametros:
    b = lambda nome, x: x if isinstance(x, lt.Barra) else barra(nome, x)  # noqa: E731
    p = po.sugerir(lt.JOELHO, b("Viga", viga), b("Pilar", pilar), po.Portico(angulo=angulo, **{"misula": po.NENHUMA, **k}))
    p.casos = {"A": casos[0]}
    p = po.sugerir_outra(p, b("Viga", outra or viga), desnivel, outro)
    p.outra.casos = {"A": casos[1]}
    return p


def pontos(g, nome: str) -> np.ndarray:
    return np.concatenate(g.peca(nome).poligonos)


def mesa_de_fora(g, nome: str) -> tuple[np.ndarray, np.ndarray]:
    """As duas pontas do meio da mesa de cima da viga, da ligação para longe."""
    q = pontos(g, nome)
    return q[np.argmin(np.abs(q[:, 0]))], q[np.argmax(np.abs(q[:, 0]))]


# --- a geometria --------------------------------------------------------------------------------------------------------
def test_vigas_iguais_sao_um_espelho():
    """As duas sobem 10 %: tudo o que é da outra viga é o desta com x trocado de sinal, e os enrijecedores, na mesma altura, são os mesmos quatro."""
    g = lt.montar(dois())
    for nome in ("Viga mesa superior", "Viga mesa inferior", "Viga alma", "Chapa de topo"):
        daqui, dela = pontos(g, nome), pontos(g, nome.replace("Viga", f"Viga{OUTRO}") if "Viga" in nome else nome + OUTRO)
        assert np.unique(np.round(dela * [-1, 1, 1], 6), axis=0) == pytest.approx(np.unique(np.round(daqui, 6), axis=0))
    assert len([q for q in g.pecas if q.nome.startswith("Enrijecedor")]) == 4
    assert len([q for q in g.pecas if q.barra == "Pilar"]) == 3 and len([q for q in g.pecas if q.nome == "Chapa de fechamento"]) == 1
    a, b = ([x for x in g.parafusos if (OUTRO in x.pecas[0]) is de_la] for de_la in (False, True))
    assert len(a) == len(b) and {x.pecas for x in b} == {("Chapa de topo" + OUTRO, "Pilar mesa de trás")}
    assert sorted((round(-x.centro[0], 6), round(x.centro[2], 6)) for x in b) == sorted((round(x.centro[0], 6), round(x.centro[2], 6)) for x in a)


def test_agua_que_segue_pelo_pilar():
    """Telhado de uma água só a 10 %: a viga desta sobe e a outra desce. A face de cima da outra está na mesma reta, 0,10 · 347 = 34,7 mm abaixo na face dela do pilar. Os dois
    enrijecedores de cima ficariam a menos de 50 mm: um só, a 10 % também, de uma mesa à outra."""
    a = math.degrees(math.atan(0.10))
    g = lt.montar(dois(a, -a, desnivel=34.7))
    (p0, p1), (q0, q1) = mesa_de_fora(g, "Viga mesa superior"), mesa_de_fora(g, f"Viga{OUTRO} mesa superior")
    assert (p1 - p0)[2] / (p1 - p0)[0] == pytest.approx(0.10, abs=1e-4)
    assert (p0 - q1)[2] / (p0 - q1)[0] == pytest.approx(0.10, abs=1e-4) and (p0 - q0)[2] / (p0 - q0)[0] == pytest.approx(0.10, abs=2e-4)
    enr = [q for q in g.pecas if q.nome.startswith("Enrijecedor")]
    assert len(enr) == 4
    # a mesa encontra a face de fora da chapa: 0,10 · (h + 2 t da chapa) de desnível entre os dois encontros, vencidos entre as mesas do pilar, em h − 2 tf
    t = dois(a, -a, desnivel=34.7).t_chapa
    esperada = 0.10 * (347 + 2 * t) / (347 - 2 * 13.5)
    for q in enr:
        v = q.poligonos[0]
        assert np.ptp(v[:, 2]) / np.ptp(v[:, 0]) == pytest.approx(esperada, abs=1e-4)
    lm.malhar(g)


def test_alturas_afastadas_levam_enrijecedores_separados():
    """A outra viga 80 mm mais baixa: dois pares de cima e dois de baixo, os dela a 80 mm dos desta e no esquadro do pilar."""
    g = lt.montar(dois(desnivel=80.0))
    z = {q.nome: q.poligonos[0][:, 2] for q in g.pecas if q.nome.startswith("Enrijecedor")}
    assert len(z) == 8 and all(np.ptp(v) < 1e-9 for v in z.values())
    for onde in ("superior", "inferior"):
        assert z[f"Enrijecedor {onde} direito"][0] - z[f"Enrijecedor {onde} direito{OUTRO}"][0] == pytest.approx(0.080, abs=1e-6)


def test_o_pilar_acaba_acima_das_duas_chapas():
    """A outra viga 80 mm mais alta: o pilar reto passa `sobra_pilar` da chapa mais alta e tem uma chapa de fechamento só."""
    p = dois(desnivel=-80.0)
    g = lt.montar(p)
    topo = pontos(g, "Chapa de topo" + OUTRO)[:, 2].max()
    assert topo - pontos(g, "Chapa de topo")[:, 2].max() == pytest.approx(0.080, abs=1e-6)
    assert pontos(g, "Pilar mesa ligada")[:, 2].max() == pytest.approx(topo + p.portico.sobra_pilar / 1000, abs=1e-6)
    baixo = min(pontos(g, n)[:, 2].min() for n in ("Chapa de topo", "Chapa de topo" + OUTRO))
    assert pontos(g, "Pilar mesa ligada")[:, 2].min() < baixo - 0.30


def test_pilar_de_altura_variavel():
    """Pilar de 600 mm no nó que perde 60 mm por metro para baixo. A mesa de trás, que recebe a outra viga, é a reta e fica a prumo; a ligada se inclina atan 0,06. A chapa da
    outra viga fica a prumo e a desta, na inclinação da mesa. A largura do pilar entre as faces, a uma altura z, muda 0,06 por metro. As duas vigas sobem 10 %."""
    pilar = barra("Pilar", "IV 600/300 × 200 × 8 × 12,5", 0, 5.0)
    a = math.degrees(math.atan(0.10))
    g = lt.montar(dois(a, a, viga="W 410 × 60,0", pilar=pilar))
    tras, ligada = pontos(g, "Pilar mesa de trás"), pontos(g, "Pilar mesa ligada")
    assert np.ptp(tras[:, 0]) < 1e-9
    em = lambda z: np.interp(z, *zip(*sorted((float(v[2]), float(v[0])) for v in ligada)))  # noqa: E731
    assert em(0.2) - em(-0.6) == pytest.approx(0.8 * 0.06, abs=1e-6)
    daqui, dela = pontos(g, "Chapa de topo"), pontos(g, "Chapa de topo" + OUTRO)
    assert np.ptp(dela[:, 0]) < 1e-9 and np.ptp(daqui[:, 0]) / np.ptp(daqui[:, 2]) == pytest.approx(0.06, abs=1e-6)
    t = g.peca("Chapa de topo").t / 2
    assert tras[0, 0] - g.peca("Pilar mesa de trás").t / 2 - dela[0, 0] == pytest.approx(t, abs=1e-6)
    for nome, sinal in (("Viga mesa superior", 1), (f"Viga{OUTRO} mesa superior", -1)):
        p0, p1 = mesa_de_fora(g, nome)
        assert (p1 - p0)[2] / (p1 - p0)[0] == pytest.approx(0.10 * sinal, abs=1e-6)
    # os topos na mesma altura, cada um na face da mesa em que chega
    topo = lambda n, x: (lambda p0, p1: p0[2] + (x - p0[0]) * (p1 - p0)[2] / (p1 - p0)[0])(*mesa_de_fora(g, n))  # noqa: E731
    zq = topo(f"Viga{OUTRO} mesa superior", tras[0, 0] - g.peca("Pilar mesa de trás").t / 2)
    x = em(zq) + g.peca("Pilar mesa ligada").t / 2
    assert topo("Viga mesa superior", x) == pytest.approx(zq, abs=1e-4)
    lm.malhar(g)


def test_diagonal_entre_os_dois_enrijecedores():
    """Com parafusos nas duas mesas, a diagonal vai do enrijecedor de baixo ao de cima, a 45 mm da face de dentro de cada mesa."""
    p = dois(diagonal=9.5)
    g = lt.montar(p)
    d = pontos(g, "Diagonal do painel direito")
    livre = p.pilar.secao.h / 2 - p.pilar.secao.tf - po.DEPOIS_DAS_PORCAS
    assert (d[:, 0].min(), d[:, 0].max()) == pytest.approx((-livre, livre), abs=1e-6)
    assert {s.na for s in g.soldas if s.de == "Diagonal do painel direito"} == {"Pilar alma", "Enrijecedor inferior direito", "Enrijecedor superior direito"}
    lm.malhar(g)
    for b in g.parafusos:
        lm.pontas_do_parafuso(g, b)


@pytest.mark.parametrize("k", [{}, {"misula": po.CORTADA}, {"misula": po.SOLDADA, "enrijecedor_viga": 8.0}, {"parafusada": False}, {"fim": po.CONTINUA}, {"nervura": 8.0}])
@pytest.mark.parametrize("viga, outra", [(VIGA, None), ("W 530 × 66,0", "W 360 × 44,6")])
def test_medidas_sugeridas_montam_e_fecham(k, viga, outra):
    g = lt.montar(dois(viga=viga, outra=outra, pilar="W 460 × 74,0", **k))
    lm.malhar(g)
    for b in g.parafusos:
        lm.pontas_do_parafuso(g, b)


def test_a_outra_viga_nao_muda_as_pecas_desta():
    p = dois()
    um, dois_ = lt.montar(replace(p, outra=None)), lt.montar(p)
    for q in um.pecas:
        assert all(np.allclose(a, b) for a, b in zip(q.poligonos, dois_.peca(q.nome).poligonos)), q.nome


# --- a análise ----------------------------------------------------------------------------------------------------------
def test_momentos_no_painel_da_alma():
    """Vigas soldadas horizontais, M = 60 kN·m em cada: iguais (os dois tracionam em cima), o painel não corta e o topo do pilar não reage na horizontal; contrários,
    ΣM = 120 e a reação do topo é o dobro da de uma viga só. Em cada um, as reações somam as cargas."""
    m, topo = lambda v: (0.0, 0.0, -30.0, 0.0, v, 0.0), {}  # noqa: E731
    for outro in (60.0, 0.0, -60.0):
        p = dois(0.0, 0.0, casos=(m(60.0), m(outro)), parafusada=False, fim=po.CONTINUA)
        r = lm.calcular(lt.montar(p))
        c = r.casos[0]
        assert c.fator == 1.0
        f = c.reacoes.reshape(-1, 6)
        assert f[:, :3].sum(axis=0) == pytest.approx([0.0, 0.0, 60.0], abs=0.05)
        topo[outro] = float(f[r.nos[:, 2] > r.nos[:, 2].max() - 1e-6, 0].sum())
    # as cortantes iguais não carregam o topo: com M só daqui, a excentricidade delas também se equilibra
    assert topo[60.0] == pytest.approx(0.0, abs=0.1)
    assert topo[-60.0] == pytest.approx(2 * topo[0.0], rel=0.01) and abs(topo[-60.0]) > 50.0


# --- o que não se monta -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mexe, motivo", [
    (lambda p: setattr(p.portico, "chapa", po.HORIZONTAL), "em pé"), (lambda p: setattr(p.outra.portico, "chapa", po.DIAGONAL), "em pé"),
    (lambda p: setattr(p.portico, "fim", po.INCLINADO), "termine-a reta"), (lambda p: setattr(p.portico, "sobra_pilar", -5.0), "chapa de fechamento"),
    (lambda p: setattr(p.outra, "portico", None), "faltam as medidas"),
    (lambda p: setattr(p.outra, "desnivel", 330.0), "enrijecedores")])
def test_recusas(mexe, motivo):
    p = dois()
    mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(p)


def test_vai_e_volta_do_arquivo():
    p = dois(5.0, -3.0, outra="W 310 × 38,7", desnivel=60.0)
    d = gd.guardar(p)
    q = gd.ler(d)
    assert q.outra.portico.angulo == -3.0 and q.outra.viga.secao.nome == "W 310 × 38,7" and gd.guardar(q) == d
