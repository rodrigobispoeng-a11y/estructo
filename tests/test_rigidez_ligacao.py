"""MET.15: rigidez à rotação e flambagem das chapas (D-3230 e D-3231). Oráculos: contas à mão, a teoria de vigas e a placa apoiada de Timoshenko e
Gere (*Theory of Elastic Stability*, 2.ª ed., 1961, 9.2 e 9.7). A comparação com o programa de referência está em test_ligacao_mef.py."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import rigidez_ligacao as rl
from estructo.aco import secoes as se
from estructo.mef import malha as mm
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl

E = 200000.0
ACO = lm.Aco("aço", 345.0, 450.0)
XYZ = np.eye(3)


def _paredes_i(d, b, tw, tf, partida: bool):
    """No plano yz: mesas inteiras ou, como na malha, em duas metades que se encontram na alma."""
    h = (d - tf) / 2
    v = lambda y, z: np.array([0.0, y, z])  # noqa: E731
    mesas = [(v(0, s * h), v(k * b / 2, s * h), tf) for s in (-1, 1) for k in (-1, 1)] if partida else [(v(-b / 2, s * h), v(b / 2, s * h), tf) for s in (-1, 1)]
    return [*mesas, (v(0, -h), v(0, h), tw)]


@pytest.mark.parametrize("partida", [True, False])
def test_secao_do_corte_e_a_de_tres_retangulos(partida):
    d, b, tw, tf = 0.300, 0.150, 0.0071, 0.0107
    s = rl.secao_do_corte(_paredes_i(d, b, tw, tf, partida), np.array([0, 0, 0.0]), XYZ)
    a, iy = 2 * b * tf + (d - 2 * tf) * tw, (b * d ** 3 - (b - tw) * (d - 2 * tf) ** 3) / 12
    assert (s.a, s.iy, s.iz) == pytest.approx((a, iy, (2 * tf * b ** 3 + (d - 2 * tf) * tw ** 3) / 12), rel=1e-9)
    assert s.iy * 1e8 == pytest.approx(7999, abs=1)                         # cm⁴, a que o programa de referência usa


def test_giro_das_barras_e_o_da_teoria_de_vigas():
    """Viga em balanço a partir do nó, com V e M na ponta; nó no meio de um pilar biengastado: θ = M·L/EI + V·L²/2EI + (M + V·L)·H/16EI."""
    grande, e, L, H, Iv, Ip = 1e6, 2e8, 0.4, 0.9, 8e-5, 5e-5
    viga = rl.Secao(grande, Iv, 1.0, 1.0, grande, grande, 1.0, 1.0)
    pilar = rl.Secao(grande, Ip, 1.0, 1.0, grande, grande, 1.0, 1.0)
    X, Y, Z = XYZ
    cima, baixo = np.array([Z, Y, -X]), np.array([-Z, Y, X])
    portantes = [(pilar, cima, H / 2 * Z), (pilar, baixo, -H / 2 * Z)]
    V, M = -30.0, 50.0                                                      # kN para baixo e kN·m que traciona em cima
    # My gira a ponta para +My; a força para baixo na ponta também, com braço L
    esperado = M * L / (e * Iv) - V * L ** 2 / (2 * e * Iv) + (M - V * L) * H / (16 * e * Ip)
    giro = rl.giro_das_barras(viga, XYZ, np.zeros(3), L * X, np.array([0, 0, V, 0, M, 0.0]), portantes, e)
    assert giro == pytest.approx([0, esperado, 0], rel=1e-3, abs=1e-9)
    so_viga = rl.giro_das_barras(viga, XYZ, np.zeros(3), L * X, np.array([0, 0, V, 0, M, 0.0]), [], e)
    assert so_viga[1] == pytest.approx(M * L / (e * Iv) - V * L ** 2 / (2 * e * Iv), rel=1e-6)


def test_giro_do_corte_e_o_do_plano():
    nos = np.array([(1.0, y, z) for y in (-0.1, 0, 0.1) for z in (-0.2, 0.2)])
    w = np.array([0.0, 2e-3, -3e-3])
    u = np.zeros((len(nos), 6))
    u[:, :3] = [0.001, 0, 0] + np.cross(w, nos - [1.0, 0, 0])
    assert rl.giro_do_corte(nos, u, np.array([1.0, 0, 0]), XYZ) == pytest.approx(w, abs=1e-12)


@pytest.mark.parametrize("ini,classe", [(24.9, rl.SEMIRRIGIDA), (25.0, rl.RIGIDA), (0.51, rl.SEMIRRIGIDA), (0.5, rl.ROTULADA)])
def test_classe_nos_limites_da_norma(ini, classe):
    assert rl.Rigidez("V", rl.XZ, 5.0, 1, 1, ini, ini, 25.0, 0.5).classe == classe


def test_rigida_pede_tambem_a_rigidez_do_caso_e_a_nao_medida_nao_tem_classe():
    assert rl.Rigidez("V", rl.XZ, 5.0, 1, 1, 24.0, 26.0, 25.0, 0.5).classe == rl.SEMIRRIGIDA
    assert rl.Rigidez("V", rl.XZ, 5.0, 1, 1, math.inf, math.inf, 25.0, 0.5, medida=False).classe == rl.NAO_MEDIDA


VIGA = lt.Barra("Viga", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), ACO)
PILAR = lt.Barra("Pilar", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), ACO)


def _rigidez(tipo, viga, vao=5.0, **casos):
    p = lt.sugerir(tipo, viga, PILAR)
    p.casos, p.elemento = casos, 50
    g = lt.montar(p)
    g.flambagem, g.vao = 0, vao
    return {c.caso: {q.plano: q for q in c.rigidez} for c in lm.calcular(g).casos}


def test_cortante_que_gira_a_chapa_simples_nao_vira_rigida():
    """O cortante de 60 kN com 2 kN·m girava ao contrário do momento e dava «rígida»."""
    q = _rigidez(lt.CHAPA_SIMPLES, VIGA, a=(0, 0, -60, 0, 2, 0))["a"][rl.XZ]
    assert q.medida and q.classe == rl.ROTULADA


def test_rigidez_da_chapa_de_topo_nao_depende_do_cortante():
    """Com o cortante no giro, Vz = −120 kN levava esta ligação de 67 para 113 MN·m/rad, acima do limite de rígida (84)."""
    r = _rigidez(lt.TOPO, VIGA, sem=(0, 0, 0, 0, 40, 0), com=(0, 0, -120, 0, 40, 0))
    a = r["sem"][rl.XZ]
    assert a.classe == rl.SEMIRRIGIDA
    assert (r["com"][rl.XZ].sj, r["com"][rl.XZ].sj_ini) == pytest.approx((a.sj, a.sj_ini), rel=1e-6)


def test_momento_lateral_nao_desconta_a_torcao_do_pilar():
    """Mz torce o pilar. Descontar a torção livre dele (19 mrad com 3 kN·m) dava giro contrário e «rígida»; o giro da ligação fica com ela."""
    q = _rigidez(lt.TOPO, VIGA, a=(0, 0, 0, 0, 0, 3))["a"][rl.XY]
    assert q.medida and 0 < q.giro < 2e-3 and q.classe == rl.SEMIRRIGIDA


def test_base_com_flexao_nas_duas_direcoes():
    """Cada plano com o seu momento: 30·EI/L de cada eixo, e a mesma curva de quando o sinal dos dois se inverte."""
    r = _rigidez(lt.BASE, None, 3.0, a=(-300, 0, 0, 0, 30, 10), b=(-300, 0, 0, 0, -30, -10))
    a, b = r["a"], r["b"]
    d, bf, tw, tf = 0.250, 0.254, 0.0086, 0.0142
    iy, iz = (bf * d ** 3 - (bf - tw) * (d - 2 * tf) ** 3) / 12, (2 * tf * bf ** 3 + (d - 2 * tf) * tw ** 3) / 12
    assert (a[rl.XZ].rigida, a[rl.XY].rigida) == pytest.approx((30 * 2e8 * iy / 3, 30 * 2e8 * iz / 3), rel=1e-6)
    for k in (rl.XZ, rl.XY):
        assert a[k].medida and a[k].sj == pytest.approx(b[k].sj, rel=0.02) and a[k].sj > 0


def _barra_continua(esforcos) -> lm.Resultado:
    """Um perfil I só, sem ligação nenhuma: engastado numa ponta e carregado na outra, 0,9 m adiante."""
    d, b, tw, tf, L = 0.300, 0.150, 0.0071, 0.0107, 0.9
    h = (d - tf) / 2
    v = np.array
    pecas = [lm.Peca(f"mesa {s}", [[v([x, y, s * h]) for x, y in ((0, 0), (L, 0), (L, k * b / 2), (0, k * b / 2))] for k in (-1, 1)], tf, ACO, lm.PERFIL, "V")
             for s in (-1, 1)]
    pecas.append(lm.Peca("alma", [[v([x, 0, z]) for x, z in ((0, -h), (L, -h), (L, h), (0, h))]], tw, ACO, lm.PERFIL, "V"))
    preso = lm.Extremo("V", v([0.0, 0, 0]), np.array([-XYZ[0], -XYZ[1], XYZ[2]]), True)
    solto = lm.Extremo("V", v([L, 0, 0]), XYZ, False, v([L / 2, 0, 0]), {"A": esforcos})
    return lm.calcular(lm.Ligacao(pecas=pecas, extremos=[preso, solto], casos=["A"], elemento=0.05))


@pytest.mark.parametrize("esforcos,plano", [((0, 0, -20, 0, 30, 0), rl.XZ), ((0, 0, 0, 0, 0, 5), rl.XY)])
def test_barra_sem_ligacao_e_rigida(esforcos, plano):
    """O que sobra depois de descontar as barras tem de ser quase nada: sem ligação, o giro que se atribui a ela fica abaixo de 3 % do total."""
    r = _barra_continua(esforcos).casos[0].rigidez
    assert [x.plano for x in r] == [plano] and r[0].classe == rl.RIGIDA
    total = 30 * 0.9 / (E * 1000 * 7999e-8) if plano == rl.XZ else 5 * 0.9 / (E * 1000 * 602.7e-8)
    assert abs(r[0].giro) < 0.03 * total


@pytest.mark.parametrize("razao", [1.0, 2.0])
def test_placa_apoiada_flamba_na_tensao_de_bryan(razao):
    """Quatro lados apoiados, compressão uniforme: σcr = 4·π²·E/(12·(1 − ν²))·(t/b)² para a/b inteiro, com a/b meias ondas."""
    b, t = 0.4, 0.004
    a = razao * b
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco()], espessuras=[mo.Espessura("T", "Aço", t)], secoes=[],
                  casos=[mo.Caso("Q")], malha=mo.Malha(0.025))
    m.nova_area([(0, 0, 0), (a, 0, 0), (a, b, 0), (0, b, 0)])
    m.vinculos_linha = [mo.VinculoLinha(k + 1, (k + 1) % 4 + 1, (False, False, True, False, False, False)) for k in range(4)]
    m.pontos[0].vinculo, m.pontos[1].vinculo = (True, True, True, False, False, False), (False, True, True, False, False, False)
    g = mm.gerar(m)
    f = np.zeros((len(g.nos), 6))
    for x, sinal in ((0.0, 1), (a, -1)):
        borda = np.flatnonzero(np.abs(g.nos[:, 0] - x) < 1e-9)
        larg = np.full(len(borda), b / (len(borda) - 1)) * np.where(np.isin(g.nos[borda, 1].round(9), (0, b)), 0.5, 1)
        f[borda, 0] = sinal * larg * t * 1e3                                # 1 MPa
    m.materiais[0].gama = 0.0
    r = nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(345.0, 200.0)}, malha=g, forcas=f.ravel(), flambar=np.array([], int))
    exata = 4 * math.pi ** 2 * E / (12 * (1 - 0.3 ** 2)) * (t / b) ** 2                     # 72,3 MPa
    assert r.flambagem[0][0] == pytest.approx(exata, rel=0.02)
    forma = r.flambagem[0][1][:, 2]
    assert np.abs(forma).max() == pytest.approx(1.0) and int(forma.max() > 0.9) + int(forma.min() < -0.9) == razao


def test_viga_comprimida_flamba_antes_da_tracionada():
    """Viga soldada no pilar com ±50 kN no eixo: tracionada, o que ainda flamba é chapa em compressão longe da carga."""
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), ACO)
    p = lt.Parametros(tipo=lt.SOLDADA, viga=v, pilar=lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), ACO), solda_mesa=5, solda_alma=4,
                      casos={"tração": (50, 0, 0, 0, 0, 0), "compressão": (-50, 0, 0, 0, 0, 0)}, elemento=50)
    tra, com = lm.calcular(lt.montar(p)).casos
    assert com.flambagem[0].fator < tra.flambagem[0].fator


def test_fator_critico_baixo_reprova():
    v = lm._conferencia_da_flambagem(2.9), lm._conferencia_da_flambagem(3.0)
    assert [c.ok for c in v] == [False, True] and v[0].aproveitamento == pytest.approx(3 / 2.9)
