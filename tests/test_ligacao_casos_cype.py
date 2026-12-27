"""Ligações rodadas no CYPE Connect v2026.a em 25 e 26/12/2026 (D-3234, D-3235, D-3237, D-3350, D-3352): força nos parafusos e pressão de contato no furo.

Os números da coluna do CYPE foram lidos na tela do programa, com aço S275, parafusos M16 8.8 e chapa de 10 mm."""
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("scipy")
from estructo.aco import ligacao_mef as lm  # noqa: E402
from estructo.aco import ligacao_mesas as ms  # noqa: E402
from estructo.aco import ligacao_portico as po  # noqa: E402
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


@pytest.mark.lento
def test_viga_inclinada():
    """IPE 300 subindo 10 graus num HE 200 B contínuo, com a chapa em pé (D-3350): tração e corte nos parafusos."""
    p = lt.Parametros(tipo=lt.JOELHO, portico=po.Portico(angulo=10.0, fim=po.CONTINUA, misula=po.NENHUMA, tampa=0), viga=lt.Barra("V1", IPE300, S275),
                      pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275, t_chapa=12, sobra_sup=12, sobra_inf=10, solda_mesa=4.5, solda_alma=4,
                      fw=427.62, casos={"LC1": (0, 0, -10, 0, 25, 0)}, furos=lt.Furacao(16, "6.8", 2, [(y, z + 2) for z in (-100, 0, 100) for y in (-50, 50)]))
    r = lm.calcular(lt.montar(p))
    assert max(_aproveitamentos(r, "Tração no parafuso")) == pytest.approx(77.24, rel=0.02)
    assert max(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx(5.50, rel=0.02)


def _joelho_dos_dois_lados(m1, m2, classe="6.8", chanfro=0.0):
    """IPE 300 subindo 10° de um lado do HE 200 B e descendo 10° do outro, com um par de enrijecedores inclinados (D-3697).

    O CYPE centra os parafusos na ponta da viga, a 12 mm da mesa do pilar: 12·tan 10° = 2,1 mm acima do eixo na face na que sobe, e abaixo na que desce."""
    def furos(sobe):
        return lt.Furacao(16, classe, 2, [(y, z + sobe * 12 * np.tan(np.radians(10))) for z in (-100, 0, 100) for y in (-50, 50)])

    def portico(angulo):
        return po.Portico(angulo=angulo, misula=po.NENHUMA, fim=po.CONTINUA, tampa=0.0)

    p = lt.Parametros(tipo=lt.JOELHO, viga=lt.Barra("V1", IPE300, S275), pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275,
                      t_chapa=12, sobra_sup=12, sobra_inf=10, solda_mesa=4.5, solda_alma=4, fw=427.62, enrijecedores=10, chanfro=chanfro,
                      casos={"LC1": (0, 0, -10, 0, m1, 0)}, furos=furos(1), portico=portico(10.0))
    p.outra = replace(p, viga=lt.Barra("B1", IPE300, S275), casos={"LC1": (0, 0, -10, 0, m2, 0)}, furos=furos(-1), portico=portico(-10.0),
                      desnivel=200 * np.tan(np.radians(10)))
    return lt.montar(p)


def _filetes(r):
    return {v.elemento: 100 * v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete"}


@pytest.mark.lento
@pytest.mark.parametrize("m2,v1,b1,mesa_v1,mesa_b1", [(15.0, 73.79, 43.59, 54.60, 29.65), (-15.0, 74.11, 43.27, 66.66, 43.27)])
def test_joelho_dos_dois_lados(m2, v1, b1, mesa_v1, mesa_b1):
    r = lm.calcular(_joelho_dos_dois_lados(25, m2), rigidez=False)
    tracao = _aproveitamentos(r, "Tração no parafuso")
    assert (max(tracao[:6]), max(tracao[6:])) == pytest.approx((v1, b1), rel=0.03)
    solda = _filetes(r)
    comprimida = "Outro lado: mesa inferior, por fora" if m2 > 0 else "Outro lado: mesa superior, por fora"
    assert (solda["mesa inferior, por fora"], solda[comprimida]) == pytest.approx((mesa_v1, mesa_b1), rel=0.10)


@pytest.mark.lento
@pytest.mark.parametrize("m1,m2,classe,perna,parafuso,na_alma", [(25, -15, "6.8", 4 * 2 ** 0.5, 74.00, 14.48), (35, -35, "8.8", 3.0, 76.44, 48.71)])
def test_solda_do_enrijecedor_na_alma_do_pilar(m1, m2, classe, perna, parafuso, na_alma):
    """Com os cantos chanfrados em 25 mm, a solda que leva a diferença dos momentos ao painel fica 9 % e 16 % acima da maior do CYPE: do lado seguro, e a menos de 20 %."""
    g = _joelho_dos_dois_lados(m1, m2, classe, chanfro=25.0)
    g.e = 210000.0                                          # o módulo do aço do CYPE
    for s in g.soldas:
        if "na alma" in s.nome:
            s.garganta = perna / 2 ** 0.5
    r = lm.calcular(g, rigidez=False)
    assert max(_aproveitamentos(r, "Tração no parafuso")) == pytest.approx(parafuso, rel=0.03)
    assert 1.0 <= max(v for n, v in _filetes(r).items() if "na alma" in n) / na_alma <= 1.20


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


@pytest.mark.parametrize("no_apoio, na_viga_cype, folga", [(False, (23.48, 31.35, 36.21), 0.06), (True, (23.40, 30.46, 36.16), 0.13)])
def test_cantoneiras_soldadas_em_viga_com_viga(no_apoio, na_viga_cype, folga):
    """2 L 80 × 8 com 180 mm. Os três cordões de cada cantoneira, do menor para o maior: na ponta, em cima e embaixo. O encosto da aba na alma, que a referência não
    conta na peça soldada, punha 21,8 e 46,6 % em cima e embaixo. A maior diferença é no de baixo, a favor da segurança."""
    r = _na_viga(lt.CANTONEIRAS, t_chapa=8, largura_chapa=80, altura_chapa=180, folga=10, solda_na_viga=True, solda_no_apoio=no_apoio, furos=lt.Furacao(),
                 furos_mesa=lt.Furacao(16, "8.8", 2, [(y, z) for z in (-60, 0, 60) for y in (-55, 55)]))
    assert _soldas(r, "na viga, esq.") == pytest.approx(na_viga_cype, rel=folga)
    if no_apoio:
        assert max(_soldas(r, "na viga de apoio")) == pytest.approx(44.56, rel=0.07)
    else:
        assert sorted(_aproveitamentos(r, "Cisalhamento no parafuso")) == pytest.approx([34.72, 34.74, 34.90, 34.91, 35.29, 35.29], rel=0.01)
        assert max(_aproveitamentos(r, "Pressão de contato")) == pytest.approx(28.13, rel=0.01)


def _chapas_de_mesa(mesas, casos=None):
    """IPE 300 num HE 200 B com enrijecedores, 40 kN e 40 kN·m na face do pilar se nada for dito, chapas de mesa de 12 mm (D-3352)."""
    p = lt.Parametros(**{**VIGA, "tipo": lt.CHAPAS_DE_MESA, "solda_alma": 4, "casos": casos or {"LC1": (0, 0, -40, 0, 40, 0)}}, solda_mesa=5, enrijecedores=10, t_tala=12,
                      pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), furos=_furos(),
                      furos_mesa=lt.Furacao(16, "8.8", 2, [(x, y) for x in (45, 95, 145) for y in (-40, 40)]))
    p.mesas = mesas
    return lm.calcular(lt.montar(p))


@pytest.mark.lento
def test_chapas_de_mesa_parafusadas():
    """O cortante se reparte como no CYPE: cada parafuso da alma com cerca de 3,4 kN na vertical, 10 dos 40 kN nos três; o resto vai pelas chapas de mesa."""
    r = _chapas_de_mesa(ms.Mesas("parafusadas", 150, 150))
    corte = sorted(_aproveitamentos(r, "Cisalhamento no parafuso"))
    assert corte[:3] == pytest.approx([7.20, 14.80, 15.69], rel=0.03)
    assert corte[3:] == pytest.approx([41.30, 41.37, 41.40, 41.44, 41.53, 41.54, 41.62, 41.66, 41.66, 41.68, 41.85, 41.88], rel=0.03)


def _cordoes(r):
    solda = {v.elemento: 100 * v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete"}
    lados = lambda k: np.mean([solda[f"Chapa de mesa {k}, na viga, {x}"] for x in ("esquerda", "direita")])  # noqa: E731
    return solda["Chapa de mesa superior, no pilar, por fora"], lados("superior"), solda["Chapa de mesa superior, na viga, na ponta"], lados("inferior")


@pytest.mark.parametrize("sup, comprimento, v, m, cype", [(120, 200, 40, 40, (37.23, 52.86, 28.77, 46.08)), (100, 250, 60, 30, (33.44, 58.25, 13.88, 34.74))])
def test_chapas_de_mesa_soldadas(sup, comprimento, v, m, cype):
    """Cordão da chapa de cima no pilar; na viga, a média dos dois lados e a ponta; e os lados da de baixo. O CYPE não conta o apoio da chapa na mesa: com ele, os
    lados de cima do segundo caso dariam 44 % (D-3352)."""
    r = _chapas_de_mesa(ms.Mesas("soldadas", sup, 180, comprimento, 4.0), {"LC1": (0, 0, -v, 0, m, 0)})
    pilar, lados, ponta, baixo = _cordoes(r)
    assert (pilar, lados, baixo) == (pytest.approx(cype[0], rel=0.03), pytest.approx(cype[1], rel=0.08), pytest.approx(cype[3], rel=0.05))
    assert ponta == pytest.approx(cype[2], abs=1.5)
