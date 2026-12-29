"""O canto da treliça rodado no CYPE Connect v2026.a em 26/12/2026 (AS.4t, D-4065): forças nos parafusos e nas soldas.

HE 160 B, IPE 200 a 28°, L 80 × 80 × 8 a 30° para baixo, S275, parafusos M16 8.8, chapa de topo de 12 e de nó de 10 mm, filetes de perna 5.
Os números foram lidos na tela. O relatório de lá dá, de cada parafuso e de cada cordão, só o caso de carga que governa."""
import pytest

pytest.importorskip("scipy")
from estructo.aco import ligacao_canto as ct  # noqa: E402
from estructo.aco import ligacao_mef as lm  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo.aco import secoes as se  # noqa: E402
from estructo.aco.materiais import Aco  # noqa: E402

S275 = Aco("S275", 275.0, 430.0)
SUP, INF, POR_DENTRO = "mesa superior", "mesa inferior", (", por dentro, esquerda", ", por dentro, direita")


@pytest.fixture(scope="module")
def casos():
    banzo, apoio, diagonal = (lt.Barra(n, s, S275) for n, s in (("B1", se.secao_i(0.200, 0.100, 0.0056, 0.0085, 0.012)),
                                                               ("P1", se.secao_i(0.160, 0.160, 0.008, 0.013, 0.015)), ("D1", se.secao_l(0.080, 0.080, 0.008))))
    p = ct.sugerir(banzo, apoio, [lt.Diagonal(diagonal, -30.0, n=2, pecas=1, vira=True)], 28.0)
    p.aco_chapa, p.fw, p.t_chapa, p.t_tala = S275, 427.62, 12.0, 10.0
    p.furos = lt.Furacao(16, "8.8", 2, [(y, z) for z in (-55.0, 50.0, 160.0) for y in (-42.5, 42.5)])
    p.furos_mesa = lt.Furacao(16, "8.8", 1, [])
    p.entre_furos, p.ponta, p.folga, p.altura_chapa = 50.0, 35.0, 15.0, 100.0
    p.sobra_sup, p.sobra_inf, p.sobra_lat = 75.0, 15.0, 15.0
    p.solda_mesa = p.solda_alma = 5 / 2 ** 0.5
    p.casos = {"LC1": (-60.0, 0, -5.0, 0, 3.0, 0, 40.0), "LC2": (60.0, 0, 5.0, 0, -3.0, 0, -40.0),
               "LC3": (-20.0, 0, -15.0, 0, -12.0, 0, 40.0), "LC4": (-20.0, 0, -15.0, 0, 12.0, 0, 40.0)}
    r = lm.calcular(lt.montar(p), rigidez=False)
    return {c.caso: c for c in r.casos} | {"uso": {(v.caso, v.elemento): 100 * v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete"}}


def test_parafusos_da_chapa_de_topo(casos):
    def forca(caso, nome):
        return [getattr(casos[caso].parafusos[f"P{i}"], nome) for i in range(1, 7)]
    assert forca("LC4", "tracao")[2:] == pytest.approx([17.46, 17.66, 16.52, 17.52], rel=0.07)
    assert forca("LC3", "tracao")[:2] == pytest.approx([8.99, 8.53], abs=1.8)
    assert forca("LC3", "corte") == pytest.approx([3.54, 3.50, 4.37, 4.35, 3.76, 3.77], abs=0.7)      # 0,7 kN é 1,5 % da resistência


def test_parafusos_da_diagonal(casos):
    """O CYPE acompanha a deformação: 25,9 kN com a barra tracionada e 28,2 com ela comprimida. Aqui a conta é a mesma nos dois sentidos."""
    for caso, cype in (("LC1", (25.82, 25.95)), ("LC2", (28.03, 28.37))):
        assert [casos[caso].parafusos[f"D1-{i}"].corte for i in (1, 2)] == pytest.approx(cype, rel=0.07)


def test_soldas(casos):
    def solda(caso, nome):
        return casos[caso].soldas[nome]
    for lado in ("esquerda", "direita"):
        for caso, nome, forca, angulo in (("LC3", f"Chapa de nó, no apoio, {lado}", 31.16, 71.9), ("LC4", f"Chapa de nó, no banzo, {lado}", 19.06, 6.4),
                                          ("LC3", f"alma, {lado}", 10.30, 21.3)):
            f = solda(caso, nome)
            assert f.trecho == pytest.approx(60.0)
            assert f.forca == pytest.approx(forca, rel=0.04)
            assert f.teta == pytest.approx(angulo, abs=6.0)
    # o CYPE mantém a garganta de 3,5 mm no lado obtuso; aqui ela cai com o ângulo (D-3350), e a força concentra-se mais por fora: compara-se a soma, e o uso fica acima
    assert sum(solda("LC3", SUP + x).forca for x in (", por fora", *POR_DENTRO)) == pytest.approx(29.99 + 12.23 + 14.83, rel=0.03)
    for mesa, cype in ((SUP, 49.60), (INF, 48.55)):
        assert cype <= casos["uso"]["LC3", mesa + ", por fora"] <= cype + 20


def test_flambagem_longe_do_limite(casos):
    for caso, cype in (("LC1", 53.011), ("LC3", 39.567)):
        assert casos[caso].flambagem[0].fator == pytest.approx(cype, rel=0.10)
    assert min(c.flambagem[0].fator for k, c in casos.items() if k != "uso") > 15.0
