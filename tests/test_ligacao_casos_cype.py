"""Ligações rodadas no CYPE Connect v2026.a em 25/12/2026 (D-3234, D-3235, D-3237): força nos parafusos e pressão de contato no furo.

Os números da coluna do CYPE foram lidos na tela do programa, com aço S275, parafusos M16 8.8 e chapa de 10 mm."""
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("scipy")
from estructo.aco import ligacao_mef as lm  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo.aco import secoes as se  # noqa: E402
from estructo.aco.materiais import Aco  # noqa: E402

S275 = Aco("S275", 275.0, 430.0)
IPE300, IPE400 = se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015), se.secao_i(0.400, 0.180, 0.0086, 0.0135, 0.021)
VIGA = dict(tipo=lt.CHAPA_SIMPLES, viga=lt.Barra("V1", IPE300, S275), aco_chapa=S275, t_chapa=10, altura_chapa=200, largura_chapa=90, folga=10,
            solda_alma=5 / 2 ** 0.5, fw=427.62, casos={"LC1": (0, 0, -60, 0, 0, 0)})


def _furos():
    return lt.Furacao(16, "8.8", 2, [(50, z) for z in (-60, 0, 60)])


def _aproveitamentos(r, titulo):
    return [100 * v.conferencia.aproveitamento for v in r.verificacoes if titulo in v.conferencia.titulo]


def test_viga_em_viga_com_recorte():
    r = lm.calcular(lt.montar(lt.Parametros(apoio=lt.VIGA, pilar=lt.Barra("P1", IPE400, S275), recorte_cima=25, recorte_comprimento=100, furos=_furos(), **VIGA)))
    assert sorted(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx([41.99, 66.17, 66.38], rel=0.02)
    assert sorted(_aproveitamentos(r, "Pressão de contato")) == pytest.approx([23.79, 37.49, 37.61], rel=0.02)


def test_vigas_dos_dois_lados():
    """IPE 300 com chapa de topo nos dois lados de um HE 200 B, 25 e 15 kN·m; o parafuso mais tracionado, 77,08 %."""
    p = lt.Parametros(tipo=lt.TOPO, viga=lt.Barra("V1", IPE300, S275), pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275,
                      t_chapa=12, sobra_sup=12, solda_mesa=4.5, solda_alma=4, fw=427.62, casos={"LC1": (0, 0, -10, 0, 25, 0)},
                      furos=lt.Furacao(16, "6.8", 2, [(y, z) for z in (-100, 0, 100) for y in (-50, 50)]))
    p.outra = replace(p, viga=lt.Barra("B1", IPE300, S275), casos={"LC1": (0, 0, -10, 0, 15, 0)})
    assert max(_aproveitamentos(lm.calcular(lt.montar(p)), "Tração no parafuso")) == pytest.approx(77.08, rel=0.02)


def test_enrijecedor_comum_leva_o_maior_chanfro():
    p = lt.sugerir(lt.SOLDADA, lt.Barra("V1", IPE300, S275), lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275))
    p.casos = {"LC1": (0, 0, -10, 0, 20, 0)}
    p = lt.sugerir_outra(p)
    for deste, dela in ((25.0, 40.0), (0.0, 40.0), (40.0, 25.0)):
        p.chanfro, p.outra.chanfro = deste, dela
        g = lt.montar(p)
        areas = [lm._regiao(q)[0].area for q in g.pecas if q.nome.startswith("Enrijecedor")]
        assert areas == pytest.approx([0.170 * 0.0955 - 0.040 ** 2] * 4, rel=1e-4)


def test_viga_na_alma_do_pilar():
    r = lm.calcular(lt.montar(lt.Parametros(apoio=lt.ALMA, dentro=True, pilar=lt.Barra("P1", se.secao_i(0.240, 0.240, 0.010, 0.017, 0.021), S275),
                                            furos=_furos(), **VIGA)))
    assert max(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx(67.04, rel=0.02)
    assert max(_aproveitamentos(r, "Pressão de contato")) == pytest.approx(37.98, rel=0.02)


def test_uma_cantoneira_so():
    """A borda da aba, a 28,5 mm do furo, governa a pressão de contato: 19,5 mm livres, medidos da quina."""
    L = se.secao_l(0.063, 0.063, 0.006)
    g = lt.montar(lt.Parametros(
        tipo=lt.TRELICA, pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), diagonais=[lt.Diagonal(lt.Barra("V1", L, S275), 0.0, 2, 28.5, 1)],
        aco_chapa=S275, t_chapa=10, altura_chapa=160, folga=15, solda_alma=5 / 2 ** 0.5, fw=427.62, entre_furos=60, ponta=30, no_x=100,
        furos=lt.Furacao(16, "8.8", 2, []), casos={"LC1": (60,)}))
    g.peca(lt.CHAPA_DE_NO).poligonos = [np.array([[0.1, 0, -0.08], [0.1, 0, 0.08], [0.235, 0, 0.08], [0.235, 0, -0.08]])]          # retangular, como no caso
    r = lm.calcular(g)
    assert max(_aproveitamentos(r, "Solda de filete")) == pytest.approx(32.10, rel=0.03)
    corte = sorted(float(np.linalg.norm(b.corte)) if np.ndim(b.corte) else float(b.corte) for b in r.casos[0].parafusos.values())
    assert corte == pytest.approx([31.26, 31.79], rel=0.02)
    assert _aproveitamentos(r, "Pressão de contato") == pytest.approx([71.10, 69.89], rel=0.02)


def test_cantos_do_enrijecedor_e_do_recorte():
    """Os do CYPE Connect: chanfro de 25 × 25 mm no enrijecedor e raio de até 20 mm no recorte. HE 200 B, alma de 9 e mesas de 15: a chapa tem 170 × 95,5
    e perde dois triângulos; os cordões ficam com 170 − 50 = 120 mm na alma e 95,5 − 25 = 70,5 nas mesas."""
    pilar, viga = lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), lt.Barra("V1", IPE300, S275)
    p = lt.sugerir(lt.TOPO, viga, pilar)
    p.casos = {"LC1": (0, 0, -10, 0, 20, 0)}
    g = lt.montar(p)
    nome = next(q.nome for q in g.pecas if q.nome.startswith("Enrijecedor"))
    assert lm._regiao(g.peca(nome))[0].area == pytest.approx(0.170 * 0.0955 - 0.025 ** 2, rel=1e-4)
    assert sorted({round(1000 * float(np.linalg.norm(s.b - s.a)), 1) for s in g.soldas if s.de == nome}) == [70.5, 120.0]
    p.chanfro = 10.0                                        # menor que o raio de concordância, 18
    with pytest.raises(lm.LigacaoInvalida, match="concordância"):
        lt.montar(p)
    p.chanfro = 80.0
    with pytest.raises(lm.LigacaoInvalida, match="chanfro"):
        lt.montar(p)
    v = lt.Parametros(apoio=lt.VIGA, pilar=lt.Barra("P1", IPE400, S275), recorte_cima=35, recorte_comprimento=100, recorte_raio=20, furos=_furos(), **VIGA)
    com = lm._regiao(lt.montar(v).peca("V1 alma"))[0].area
    v.recorte_raio = 0
    assert com - lm._regiao(lt.montar(v).peca("V1 alma"))[0].area == pytest.approx((1 - 3 * np.sin(np.pi / 12)) * 0.020 ** 2, rel=1e-3)        # arco em seis cordas
    v.recorte_raio = 30                                     # 35 menos a mesa de 10,7
    with pytest.raises(lm.LigacaoInvalida, match="raio"):
        lt.montar(v)


# --- viga em viga, lidos em 26/12/2026 (D-3422, D-3670): IPE 300 com recorte na alma de uma IPE 400, topos iguais, S275, M16 8.8, V = 100 kN --------------
def _na_viga(tipo, **mais):
    return lm.calcular(lt.montar(lt.Parametros(
        tipo=tipo, viga=lt.Barra("V1", IPE300, S275), pilar=lt.Barra("A1", IPE400, S275), apoio=lt.VIGA, aco_chapa=S275, recorte_cima=25, recorte_comprimento=100,
        recorte_raio=0, fw=427.62, solda_alma=5 / 2 ** 0.5, casos={"LC1": (0, 0, -100, 0, 0, 0)}, **mais)), rigidez=False)


def _soldas(r, trecho):
    return sorted(100 * v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete" and trecho in v.elemento)


def test_chapa_de_topo_em_viga_com_viga():
    r = _na_viga(lt.TOPO, t_chapa=10, sobra_sup=-35, sobra_inf=15, sobra_lat=0, solda_mesa=5 / 2 ** 0.5,
                 furos=lt.Furacao(16, "8.8", 2, [(y, z) for z in (-50, 20, 90) for y in (-45, 45)]))
    assert sorted(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx([34.39, 34.39, 34.98, 34.98, 35.53, 35.53], rel=0.01)
    assert sorted(_aproveitamentos(r, "Pressão de contato")) == pytest.approx([20.77, 20.77, 21.10, 21.10, 26.80, 26.80], rel=0.01)
    assert max(_soldas(r, "")) == pytest.approx(32.69, rel=0.03)


@pytest.mark.parametrize("no_apoio, na_viga_cype", [(False, (23.48, 31.35, 36.21)), (True, (23.40, 30.46, 36.16))])
def test_cantoneiras_soldadas_em_viga_com_viga(no_apoio, na_viga_cype):
    """2 L 80 × 8 com 180 mm. Os três cordões de cada cantoneira, do menor para o maior: na ponta, em cima e embaixo. O encosto da aba na alma, que a referência não
    conta na peça soldada, punha 21,8 e 46,6 % em cima e embaixo."""
    r = _na_viga(lt.CANTONEIRAS, t_chapa=8, largura_chapa=80, altura_chapa=180, folga=10, solda_na_viga=True, solda_no_apoio=no_apoio, furos=lt.Furacao(),
                 furos_mesa=lt.Furacao(16, "8.8", 2, [(y, z) for z in (-60, 0, 60) for y in (-55, 55)]))
    assert _soldas(r, "na viga, esq.") == pytest.approx(na_viga_cype, rel=0.09)
    if no_apoio:
        assert max(_soldas(r, "na viga de apoio")) == pytest.approx(44.56, rel=0.07)
    else:
        assert sorted(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx([34.72, 34.74, 34.90, 34.91, 35.29, 35.29], rel=0.01)
        assert max(_aproveitamentos(r, "Pressão de contato")) == pytest.approx(28.13, rel=0.01)
