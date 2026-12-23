"""RS.1: reservatórios enterrados, semienterrados, apoiados e suspensos (pedido do Eng. Rodrigo, 23/12/2026).

Reservatório de prova (o das duas células desiguais): células internas 3,00 e 4,40 × 3,60 m, paredes 0,20, fundo 0,20,
tampa 0,10 com 0,05 de borda saliente, altura total 2,50, folga 0,15. Externo: 0,20 + 3,00 + 0,20 + 4,40 + 0,20 = 8,00 ×
4,00 m. Lâmina = 2,50 − 0,05 − 0,10 − 0,20 − 0,15 = 2,00 m. Volumes: 3,00·3,60·2,00 = 21,60 m³ e 4,40·3,60·2,00 =
31,68 m³.

Contas à mão nas superfícies médias (fundo em z = 0,10; tampa em z = 2,40, medidas da face inferior do fundo):
- PP: fundo 25·0,20·8,00·4,00 = 160,00; tampa 25·0,10·8,00·4,00 = 80,00; paredes externas até o topo, h = 2,50 − 0,10
  = 2,40, perímetro pelos eixos 2·(7,80 + 3,80) = 23,20: 25·0,20·2,40·23,20 = 278,40; divisória até a superfície média
  da tampa, h = 2,30, L = 3,80: 25·0,20·2,30·3,80 = 43,70. Total 562,10 kN.
- Água: 10·21,60 = 216,0 kN e 10·31,68 = 316,8 kN; soma 532,8 kN.
- SC: tampa 5·32,00 = 160,0; fundo 10·(10,80 + 15,84) = 266,4; total 426,4 kN.
"""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import modelos_reservatorio as mr
from estructo.modelo.piscinas import situacao
from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp
from estructo.piscinas import modelo as pm
from estructo.piscinas import processamento as pp
from estructo.piscinas import viga_parede as vp


def lancar(d, cota=0.0):
    pav = Pavimento(nome="Térreo", cota=cota)
    e = Edificio(pavimentos=[pav])
    el = mr.gerar(d, pav)
    pav.paredes.extend(el.paredes)
    pav.lajes.append(el.laje)
    pav.piscinas.append(el.piscina)
    return e, pav, el.piscina


def tampa_10(nome):
    """O modelo pronto com a tampa de 10 cm das contas à mão deste arquivo (o do catálogo tem 12)."""
    return replace(mr.modelo(nome), tampa=0.10)


@pytest.fixture(scope="module")
def duas():
    e, pav, pis = lancar(tampa_10("Apoiado, 2 células desiguais"))
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.40)
    return ent, an.analisar(ent)


def test_volumes_e_medidas_a_mao():
    d = tampa_10("Apoiado, 2 células desiguais")
    assert d.lamina == pytest.approx(2.0)
    assert d.volumes == pytest.approx([21.60, 31.68])
    assert (d.comprimento, d.largura) == pytest.approx((8.0, 4.0))


def test_niveis_tampa_e_celulas_a_mao(duas):
    ent, _r = duas
    fundo = ent.lajes[0].z_fundo
    assert ent.nivel_agua - fundo == pytest.approx(0.20 + 2.00)
    t = ent.tampas[0]
    assert (t.z_topo - fundo, t.z_media - fundo) == pytest.approx((2.45, 2.40))
    assert an.area_poligono(t.contorno) == pytest.approx(32.0, rel=1e-6)
    assert ent.n_celulas == 2
    areas = [sum(an.area_poligono(ent.regioes_agua[i]) for i in c) for c in ent.celulas]
    assert areas == pytest.approx([10.80, 15.84], rel=1e-6)


def test_cargas_fecham_a_mao(duas):
    _ent, r = duas
    z = {c: -r.casos[c].resultante[2] for c in r.casos}
    assert z["PP"] == pytest.approx(562.10, rel=1e-6)
    assert (z["AGUA_1"], z["AGUA_2"], z["AGUA"]) == pytest.approx((216.0, 316.8, 532.8), rel=1e-6)
    assert z["SC"] == pytest.approx(426.4, rel=1e-6)
    for c in ("AGUA_1", "AGUA_2", "AGUA"):                     # água em equilíbrio na horizontal
        assert np.allclose(r.casos[c].resultante[:2], 0.0, atol=1e-6)


def test_agua_e_a_soma_das_celulas(duas):
    _ent, r = duas
    soma = r.casos["AGUA_1"].elementos + r.casos["AGUA_2"].elementos
    assert np.allclose(soma, r.casos["AGUA"].elementos, atol=1e-6 * np.abs(soma).max())


def test_divisoria_equilibrada_com_as_duas_cheias(duas):
    """Com as duas cheias, a pressão nas duas faces da divisória se anula; com uma só, o momento na base dela aparece."""
    _ent, r = duas
    sup = next(s for s in r.malha.superficies if s.nome == "PAR.4")
    m1 = np.abs(r.casos["AGUA_1"].elementos[sup.elementos, 1]).max()
    juntas = np.abs(r.casos["AGUA"].elementos[sup.elementos, 1]).max()
    assert m1 > 2.0 and juntas < 0.25 * m1


def test_empuxo_da_agua_nas_paredes_paralelas_a_mao():
    """Uma célula 3,00 × 3,00 suspensa e cheia: o corte vertical no meio do vão equilibra o empuxo da água na parede
    transversal, F = γw·Bi·h²/2, com h da lâmina até a superfície média do fundo (a pressão do modelo vai até ali,
    D-814): lâmina 2,20 − 0,05 − 0,10 − 0,20 − 0,15 = 1,70, h = 1,80 m. Na largura entre eixos da malha, a pressão atua
    em toda a parede (3,20 m entre eixos): F = 10·3,20·1,80²/2 = 51,84 kN."""
    e, pav, pis = lancar(tampa_10("Suspenso, 1 célula"))
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.20)
    assert len(ent.apoios) == 4 and {a.tipo for a in ent.apoios} == {"canto"}
    r = an.analisar(ent)
    m, el = r.malha, r.casos["AGUA"].elementos
    nos = np.array(m.nos)
    centros = np.array([nos[list(q)].mean(axis=0) for q in m.cascas])
    x = min(centros[:, 0], key=lambda v: abs(v - 1.7))
    F = 0.0
    for k, q in enumerate(m.cascas):
        if abs(centros[k, 0] - x) > 1e-6:
            continue
        sup = m.superficies[m.superficie[k]]
        p = nos[list(q)]
        if sup.tipo == "parede":
            F += el[k, 3] * (p[:, 2].max() - p[:, 2].min()) if abs(sup.direcao_a[0]) > 0.5 else 0.0
        else:
            F += el[k, 3] * (p[:, 1].max() - p[:, 1].min())
    assert F == pytest.approx(51.84, rel=0.01)


def test_suspenso_reage_so_na_vertical():
    """A soma das reações é a carga; na horizontal, zero (apoio só vertical, D-2683). PP + água da célula 3,00 × 3,00
    × 1,70: água 10·9,00·1,70 = 153,0 kN."""
    e, pav, pis = lancar(tampa_10("Suspenso, 1 célula"))
    r = an.analisar(pm.entrada_da_piscina(e, pav, pis, malha=0.40))
    re = r.casos["AGUA"].reacoes
    assert re[:, 2].sum() == pytest.approx(153.0, rel=1e-4)
    assert re[:, 2] == pytest.approx([153.0 / 4] * 4, rel=1e-3)
    assert np.abs(re[:, :2]).max() < 1e-3


def test_solo_sobre_a_tampa_a_mao():
    """Terreno 0,50 m acima da tampa: 20·0,50 = 10 kPa para baixo; sobrecarga do terreno 8 kPa com 5 kPa já contados
    na tampa: Q = 3 kPa; NA 0,20 m acima da tampa, γsat = 20: σ' = 20·0,30 + 10·0,20 = 8 kPa e u = 2 kPa."""
    t = an.TampaCalc("Tampa", ((0, 0), (1, 0), (1, 1), (0, 1)), 0.0, 0.15, 5.0)
    s = an.SoloCalc(0.5, 1e4, gama=20.0, gama_sat=20.0, sobrecarga=8.0, nivel_agua=0.2)
    ent = an.EntradaPiscina((), (), (), -0.5, s, reservatorio=True, tampas=(t,))
    v = {c: an._pressao_na_tampa(ent, t, c) for c in ("SOLO", "SOLO_NA", "AGUA_EXT", "Q", "SC", "AGUA")}
    assert v == pytest.approx({"SOLO": -10.0, "SOLO_NA": -8.0, "AGUA_EXT": -2.0, "Q": -3.0, "SC": -5.0, "AGUA": 0.0})


def test_combinacoes_cruzam_as_celulas_com_o_solo():
    """Duas células, sem lençol: 4 estados (as duas, a 1, a 2, nenhuma) × 3 meios (sem reaterro, solo, solo +
    sobrecarga) = 12 ELU; com lençol, × 4 + a vazia de peso favorável = 17."""
    e, pav, pis = lancar(mr.modelo("Enterrado, 2 células"))
    ent = pm.entrada_da_piscina(e, pav, pis)
    elu = [c for c in an.combinacoes(ent) if c.tipo == "ELU"]
    assert len(elu) == 12
    c1 = next(c for c in elu if c.nome == "Célula 1 cheia com solo")
    assert c1.fatores == {"PP": 1.4, "SC": 1.4, "AGUA_1": 1.4, "SOLO": 1.4}
    pis.nivel_agua_externo = -1.0
    assert sum(c.tipo == "ELU" for c in an.combinacoes(pm.entrada_da_piscina(e, pav, pis))) == 17


def test_divisoria_no_meio_nao_esconde_a_agua():
    """Células iguais: a divisória chega bem no meio da parede longa. A pressão da água tem de aparecer nela: resultante
    de AGUA_1 na parede PAR.2 = γw·h²/2·(3,00 + faixa sob as paredes)."""
    e, pav, pis = lancar(mr.modelo("Apoiado, 2 células"))
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.40)
    m = an.montar_malha(ent)
    assert next(s for s in m.superficies if s.nome == "PAR.2").face_mais == "interna"
    k = m.superficies.index(next(s for s in m.superficies if s.nome == "PAR.2"))
    F = {}
    for caso in ("AGUA_1", "AGUA_2", "AGUA"):
        cs = [c for i, c in enumerate(an._cascas_do_caso(ent, m, caso)) if m.superficie[i] == k]
        F[caso] = sum(abs(np.mean(c.pressao)) * math.dist(m.nos[c.nos[0]], m.nos[c.nos[1]])
                      * math.dist(m.nos[c.nos[1]], m.nos[c.nos[2]]) for c in cs)
    assert F["AGUA_1"] == pytest.approx(F["AGUA_2"], rel=1e-6)
    assert F["AGUA"] == pytest.approx(10 * 6.4 * 2.1 ** 2 / 2, rel=0.03)         # eixo a eixo: 3,20·2; h = 2,00 + 0,10


def test_separar_membrana_a_mao():
    """Parede de h = 2,00 em 10 elementos com na(z) = 30 − 40·(z − 1,00): N/H = 30 kN/m; M = −∫na·(z − 1)dz =
    40·2,00³/12 = 26,667 kN·m, menos o que cada elemento constante deixa de contar, 40·2,00·0,20²/12 = 0,267."""
    nos, cascas = [], []
    for j in range(11):
        nos += [(0.0, 0.0, 0.2 * j), (0.5, 0.0, 0.2 * j)]
    for j in range(10):
        cascas.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
    sup = an.Superficie("P", "parede", (1.0, 0, 0), (0, 0, 1.0), (0, 1.0, 0), "interna", 0.2, list(range(10)))
    m = an.Malha(nos, cascas, [0] * 10, [sup], [], [], [])
    el = np.zeros((10, 8))
    el[:, 3] = [30 - 40 * (0.2 * j + 0.1 - 1.0) for j in range(10)]
    novo, mom = vp.separar_membrana(m, sup, np.arange(10), el)
    assert novo[:, 3] == pytest.approx([30.0] * 10)
    assert mom == pytest.approx([26.667 - 0.267], rel=1e-3)


def test_viga_parede_minima_como_a_da_viga():
    """Altura de eixo a eixo (D-2688): 2,45 (fundo da laje ao topo da tampa) − 0,20/2 − 0,12/2 = 2,29. b = 0,20, C30:
    As,mín = 0,15 %·20·229 = 6,87 cm² → 3 camadas de 2 ø12,5 (6·1,227 = 7,36 cm²; 2 camadas de 2 ø16 dariam 8,04).
    Braço: l = 4,60 (eixo a eixo), l/h = 2,009 ≥ 2, limite de 0,8·h = 1,832; 0,15·(4,60 + 3·2,29) = 1,7205 governa."""
    e, pav, pis = lancar(mr.modelo("Apoiado, 2 células desiguais"))
    c = pp.calcular(None, e, pav, pis)
    v = next(v for v in c.dimensionamento.vigas_parede if v.superficie == "PAR.2")
    assert (v.vao, v.altura, v.braco) == pytest.approx((4.60, 2.29, 1.7205))
    assert v.as_min == pytest.approx(6.87)
    assert (v.diametro, v.camadas_base) == (12.5, 3)
    assert v.texto(3) == "3x2 ø12,5 c/5"


def test_vao_da_viga_parede_nas_divisorias_que_se_cruzam():
    """4 células (2 × 2) de 3,00 com paredes de 0,20: os vãos entre eixos valem 3,20, e não 6,40 da parede inteira."""
    e, pav, pis = lancar(mr.modelo(next(n for n in mr.MODELOS if n.startswith("Enterrado") and "2 × 2" in n)))
    ent = pm.entrada_da_piscina(e, pav, pis)
    assert len(ent.paredes) == 6
    assert [vp.vao_da_parede(ent, p) for p in ent.paredes] == pytest.approx([3.20] * 6)


def test_titulo_do_fundo_no_meio_da_primeira_celula():
    """2 células de 3,00 × 3,60 com paredes de 0,20: o fundo tem o centro em 3,30; o meio da 1.ª célula é 0,20 + 1,50."""
    _e, pav, _pis = lancar(mr.modelo("Enterrado, 2 células"))
    assert pav.lajes[0].deslocamento_titulo == pytest.approx((1.70 - 3.30, 0.0))
    _e, pav, _pis = lancar(mr.modelo("Enterrado, 1 célula"))
    assert pav.lajes[0].deslocamento_titulo is None


def test_reservatorio_no_solo_com_andar_embaixo_avisa():
    from estructo.modelo.elementos import Laje
    from estructo.piscinas.cargas_edificio import no_solo_sobre_andar
    e, pav, pis = lancar(mr.modelo("Apoiado, 1 célula"))
    assert no_solo_sobre_andar(e, pav) == []
    baixo = Pavimento(nome="Garagem", cota=pav.cota - 3.0)
    fundo = next(lj for lj in pav.lajes if lj.id in pis.lajes)
    baixo.lajes.append(Laje(nome="L1", contorno=[[x + 50.0, y] for x, y in fundo.contorno]))
    e.pavimentos.append(baixo)
    assert no_solo_sobre_andar(e, pav) == []                         # ao lado não conta
    baixo.lajes[0].contorno = [list(q) for q in fundo.contorno]
    assert "Garagem" in no_solo_sobre_andar(e, pav)[0]


@pytest.mark.parametrize("nome", [n if "4" not in n and "3" not in n else pytest.param(n, marks=pytest.mark.lento)
                                  for n in mr.MODELOS])
def test_modelos_prontos_calculam_e_voltam(nome):
    d = mr.modelo(nome)
    e, pav, pis = lancar(d)
    assert situacao(pis, pav) == d.situacao
    c = pp.calcular(None, e, pav, pis)
    assert c.atende, [(v.item, v.valor, v.limite) for v in c.verificacoes() if not v.atende] + c.avisos
    volta = mr.dados_do_modelo(e, pav, pis)
    assert (volta.vaos_x, volta.vaos_y) == (pytest.approx(d.vaos_x), pytest.approx(d.vaos_y))
    assert volta.volume == pytest.approx(d.volume)


def test_barra_adotada_e_conferida():
    e, pav, pis = lancar(mr.modelo("Apoiado, 1 célula"))
    pis.barras_adotadas = {"PAR.1|b|interna": [12.5, 0.10], "PAR.2|b|interna": [6.3, 0.20]}
    c = pp.calcular(None, e, pav, pis)
    a = {(x.superficie, x.direcao, x.rotulo): x for x in c.dimensionamento.armaduras}
    boa, fraca = a[("PAR.1", "b", "interna")], a[("PAR.2", "b", "interna")]
    assert (str(boa.barra), boa.adotada, boa.atende) == ("ø12.5 c/10", True, True)
    assert (str(fraca.barra), fraca.atende) == ("ø6.3 c/20", False)          # 1,56 cm²/m < 3,0 (mínimo)
    assert not c.dimensionamento.atende and any("não atende" in t for t in c.avisos)


def test_tampa_fina_sem_binario_entre_as_malhas():
    """h = 0,10, d = 0,043 < h/2: N/2 em cada malha sem momento; com ele, o equilíbrio em
    torno da barra: As = As(M + N·(h/2 − d)) + N/fyd, com M + N·e = 3 + 20·0,007 = 3,14 kN·m/m."""
    fyd = 500 / 1.15 * 1000
    assert dp.as_flexo_tracao(0.0, 20.0, 1.0, 0.10, 0.043, 30, 500, 1.4, 1.15) == pytest.approx(10.0 / fyd)
    a0 = dp.as_flexo_tracao(3.14, 0.0, 1.0, 0.10, 0.043, 30, 500, 1.4, 1.15)
    assert dp.as_flexo_tracao(3.0, 20.0, 1.0, 0.10, 0.043, 30, 500, 1.4, 1.15) == pytest.approx(a0 + 20.0 / fyd)
