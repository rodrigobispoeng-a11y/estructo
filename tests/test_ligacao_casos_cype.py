"""Ligações rodadas no CYPE Connect v2026.a em 25/12/2026 (D-3234, D-3235, D-3237): força nos parafusos e pressão de contato no furo.

Os números da coluna do CYPE foram lidos na tela do programa, com aço S275, parafusos M16 8.8 e chapa de 10 mm."""
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("scipy")
from estructo.aco import ligacao_mef as lm  # noqa: E402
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
    p.cantos_vivos = not chanfro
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


def test_enrijecedor_de_cantos_vivos_nao_se_calcula():
    """D-3697: com cantos vivos a solda na alma sai até 45 % abaixo da do CYPE. No HE 200 B vale o chanfro de 25 mm; numa mesa de 80 mm com alma de 6 cabem
    (80 − 6)/2 − 20 = 17 mm, e servem 15."""
    viga = lt.Barra("V1", IPE300, S275)
    p = lt.sugerir(lt.TOPO, viga, lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275))
    p.casos = {"LC1": (0, 0, -10, 0, 20, 0)}
    for chanfro in (0.0, 20.0):
        p.chanfro = chanfro
        with pytest.raises(lm.LigacaoInvalida, match="25 mm"):
            lt.montar(p)
    p.chanfro = 0.0
    assert lt.montar(replace(p, cantos_vivos=True)).pecas
    p.enrijecedores = 0.0                                   # sem a chapa, o chanfro não importa
    assert lt.montar(p).pecas
    estreito = replace(p, tipo=lt.SOLDADA, enrijecedores=8.0, chanfro=0.0, pilar=lt.Barra("P2", se.secao_i(0.300, 0.080, 0.006, 0.010, 0.0), S275))
    with pytest.raises(lm.LigacaoInvalida, match="15 mm"):
        lt.montar(estreito)
    assert lt.montar(replace(estreito, chanfro=15.0)).pecas
    with pytest.raises(lm.LigacaoInvalida, match="no máximo 17 mm"):
        lt.montar(replace(estreito, chanfro=25.0))
    assert lt.sugerir(lt.SOLDADA, viga, estreito.pilar).chanfro == 15.0
    fino = lt.Barra("P3", se.secao_i(0.100, 0.055, 0.0041, 0.0057, 0.007), S275)           # cabem 5 mm, e o raio pede 7
    for chanfro in (0.0, 5.0, 10.0, 25.0):
        with pytest.raises(lm.LigacaoInvalida, match="tire o enrijecedor"):
            lt.montar(replace(estreito, pilar=fino, chanfro=chanfro))


@pytest.mark.parametrize("larga,estreita", [("viga", "pilar"), ("pilar", "viga")])
def test_na_chapa_deitada_o_chanfro_e_o_da_viga(larga, estreita):
    """O enrijecedor fica na viga: numa mesa de 200 mm vão 25 mm e numa de 80 vão 15, seja qual for o pilar."""
    b = {larga: 0.200, estreita: 0.080}
    p = po.sugerir(lt.JOELHO, lt.Barra("V1", se.secao_i(0.300, b["viga"], 0.006, 0.0095, 0.0), S275), lt.Barra("P1", se.secao_i(0.300, b["pilar"], 0.006, 0.0095, 0.0), S275),
                   po.Portico(angulo=5.0, chapa=po.HORIZONTAL, misula=po.NENHUMA, parafusada=False))
    p.enrijecedores, p.casos, p.chanfro = 8.0, {"LC1": (0, 0, -10, 0, 20, 0)}, 25.0 if larga == "viga" else 15.0
    assert any(q.nome.startswith("Enrijecedor") for q in lt.montar(p).pecas)
    p.chanfro -= 5
    with pytest.raises(lm.LigacaoInvalida, match="ao menos"):
        lt.montar(p)


@pytest.mark.parametrize("tipo", [lt.JOELHO, lt.CUMEEIRA])
def test_o_enrijecedor_da_viga_nao_pede_chanfro(tipo):
    pilar = lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275) if tipo == lt.JOELHO else None
    p = po.sugerir(tipo, lt.Barra("V1", IPE300, S275), pilar, po.Portico(angulo=8.0, misula=po.SOLDADA, enrijecedor_viga=8.0) if pilar else
                   po.Portico(angulo=-8.0, chapa=po.DIAGONAL, misula=po.SOLDADA, enrijecedor_viga=8.0))
    p.enrijecedores, p.chanfro, p.casos = 0.0, 0.0, {"LC1": (0, 0, -10, 0, 20, 0)}
    assert any("Enrijecedor da viga" in q.nome for q in lt.montar(p).pecas)


def test_so_a_viga_com_enrijecedor_conta_no_chanfro():
    p = lt.sugerir(lt.TOPO, lt.Barra("V1", IPE300, S275), lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275))
    p.casos = {"LC1": (0, 0, -10, 0, 20, 0)}
    p = lt.sugerir_outra(p)
    p.outra.enrijecedores, p.outra.chanfro = 0.0, 0.0
    assert lt.montar(p).pecas
    p.chanfro, p.outra.chanfro = 0.0, 25.0
    with pytest.raises(lm.LigacaoInvalida, match="cantos"):
        lt.montar(p)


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
