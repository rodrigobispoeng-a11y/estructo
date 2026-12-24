"""SE.3: fundação discretizada e condensada. Oráculos: viga sobre base elástica (Hetényi), estática e a barra toda montada aqui."""
import math

import numpy as np
import pytest

from estructo.fundacoes.interacao import discretizada as dz
from estructo.fundacoes.interacao.profundas import Fatores, Fuste, MolaNo

EA, EI = 3.0e6, 3.0e4


def fuste(comprimento=20.0, passo=0.1, k=10000.0, kz=2000.0, ponta=50000.0):
    """Molas horizontais de k (kN/m²) constante e verticais de kz (kN/m²), mais a da ponta."""
    n = round(comprimento / passo)
    zs = np.arange(n + 1) * passo
    a = np.full(n + 1, passo)
    a[[0, -1]] /= 2.0
    return Fuste(tuple(MolaNo(float(z), kz * ai + (ponta if i == n else 0.0), k * ai) for i, (z, ai) in enumerate(zip(zs, a))), EA, EI)


def uma(engastada=False, **k):
    return dz.Subestrutura([dz.Estaca(0.0, 0.0, fuste(**k), engastada)], (0.0, 0.0, 0.0), 0.0)


LAMBDA = (10000.0 / (4.0 * EI)) ** 0.25


def test_estaca_longa_de_cabeca_livre_hetenyi():
    """Viga semi-infinita com H = 100 kN na ponta (Hetényi, *Beams on Elastic Foundation*, 1946): u₀ = 2Hλ/k e
    |M|máx = 0,3224·H/λ em λz = π/4. Comprimento 20 m: λL = 10,7."""
    s = uma()
    [e] = s.esforcos([2.0 * 100.0 * LAMBDA / 10000.0, 0, 0, 0, 0, 0])
    assert s.reacoes([2.0 * 100.0 * LAMBDA / 10000.0, 0, 0, 0, 0, 0])[0][0] == pytest.approx(100.0, rel=2e-3)
    assert abs(e.mx[0]) < 1e-6
    i = int(np.argmax(np.abs(e.mx)))
    assert abs(e.mx[i]) == pytest.approx(0.3224 * 100.0 / LAMBDA, rel=3e-3)
    assert e.z[i] == pytest.approx(math.pi / 4.0 / LAMBDA, abs=0.1)
    assert e.vx[0] == pytest.approx(100.0 - 500.0 * e.ux[0], rel=2e-3)    # menos a mola do nó da cabeça (k·0,05 m)


def test_estaca_longa_de_cabeca_engastada_hetenyi():
    """Sem giro na cabeça: H = k·u/λ e momento de engastamento H/(2λ)."""
    s = uma(engastada=True)
    u = 0.001
    r = s.reacoes([u, 0, 0, 0, 0, 0])[0]
    assert r[0] == pytest.approx(10000.0 * u / LAMBDA, rel=2e-3)
    [e] = s.esforcos([u, 0, 0, 0, 0, 0])
    assert abs(e.mx[0]) == pytest.approx(r[0] / (2.0 * LAMBDA), rel=5e-3)
    assert abs(e.mx[0]) == pytest.approx(abs(r[1]))
    assert e.uy == pytest.approx(0.0) and e.recalque == pytest.approx(0.0)


def test_axial_igual_a_solucao_fechada():
    """EA·w″ = kz·w, com a mola K na ponta: rigidez da cabeça = m·EA·(K + m·EA·tanh mL)/(m·EA + K·tanh mL), m² = kz/EA."""
    m = math.sqrt(2000.0 / EA)
    t = math.tanh(m * 20.0)
    fechada = m * EA * (50000.0 + m * EA * t) / (m * EA + 50000.0 * t)
    s = uma()
    assert s.k[2, 2] == pytest.approx(fechada, rel=1e-4)
    [e] = s.esforcos([0, 0, -0.01, 0, 0, 0])
    assert e.recalque[0] == 0.01 and e.n[0] == pytest.approx(fechada * 0.01, rel=0.01)
    assert e.n[-1] == pytest.approx((50000.0 + 100.0) * e.recalque[-1])


def grupo(engastada=True, no=(0.3, -0.2, 0.8)):
    pos = [(-1.0, -0.6), (1.0, -0.6), (0.0, 1.2)]
    return dz.Subestrutura([dz.Estaca(x, y, fuste(12.0, 1.0, kz=1000.0 * (i + 1)), engastada) for i, (x, y) in enumerate(pos)], no, 0.0)


@pytest.mark.parametrize("engastada", [True, False])
def test_equilibrio_do_bloco_com_as_seis_acoes(engastada):
    """As forças das cabeças equilibram as seis ações aplicadas no nó, fora do centro das estacas e 0,8 m acima delas."""
    s = grupo(engastada)
    acoes = np.array([80.0, -50.0, -1500.0, 120.0, 90.0, 60.0])
    d = s.deslocamentos(acoes)
    forca, momento = np.zeros(3), np.zeros(3)
    for e, (fx, mxz, fy, myz, p) in zip(s.estacas, s.reacoes(d)):
        f, r = np.array([fx, fy, -p]), np.array([e.x - 0.3, e.y + 0.2, -0.8])
        forca += f
        momento += np.cross(r, f) + np.array([myz, -mxz, 0.0])
    assert np.concatenate((forca, momento)) == pytest.approx(acoes, abs=1e-6)
    if not engastada:
        assert all(abs(e.mx[0]) < 1e-6 and abs(e.my[0]) < 1e-6 for e in s.esforcos(d))


def test_o_solo_equilibra_cada_fuste():
    """Soma das forças das molas = força na cabeça, nas três direções; momento das molas = momento da cabeça."""
    s = grupo()
    d = s.deslocamentos([80.0, -50.0, -1500.0, 120.0, 90.0, 60.0])
    for e, r, estaca in zip(s.esforcos(d), s.reacoes(d), s.estacas):
        kh, kz = np.array([no.kh for no in estaca.fuste.nos]), np.array([no.kz for no in estaca.fuste.nos])
        assert kh @ e.ux == pytest.approx(r[0]) and kh @ e.uy == pytest.approx(r[2]) and kz @ e.recalque == pytest.approx(r[4])
        assert (kh * e.z) @ e.ux == pytest.approx(r[1]) and (kh * e.z) @ e.uy == pytest.approx(r[3])
        # o momento no nó 4 pelas forças do solo abaixo dele, com o sinal de EI·u″
        braco = np.where(e.z > e.z[4], e.z - e.z[4], 0.0)
        assert (kh * braco) @ e.ux == pytest.approx(-e.mx[4], abs=1e-6)
        assert (kh * braco) @ e.uy == pytest.approx(-e.my[4], abs=1e-6)


@pytest.mark.parametrize("plano", ["x", "y"])
def test_condensada_igual_ao_portico_com_as_barras(plano):
    """Pilar de 4 m engastado no bloco, com H no topo: resolvido com a matriz condensada e, à parte, com a barra da estaca inteira no
    mesmo sistema, a rigidez escrita aqui (12EI/h³, 6EI/h², 4EI/h, 2EI/h). O deslocamento do topo é o mesmo nos dois planos."""
    def barra(ei, h):
        a, b, c = 12 * ei / h ** 3, 6 * ei / h ** 2, 2 * ei / h
        return np.array([[a, b, -a, b], [b, 2 * c, -b, c], [-a, -b, a, -b], [b, c, -b, 2 * c]])
    f = fuste(12.0, 1.0)
    s = dz.Subestrutura([dz.Estaca(0.0, 0.0, f)], (0.0, 0.0, 0.0), 0.0)
    u, r, sinal = (0, 4, -1.0) if plano == "x" else (1, 3, 1.0)       # inclinação para baixo: −RY e +RX
    curta = barra(5.0e4, 4.0)
    curta[2:, 2:] += np.array([[s.k[u, u], sinal * s.k[u, r]], [sinal * s.k[u, r], s.k[r, r]]])
    longa = np.zeros((2 + 2 * len(f.nos),) * 2)
    longa[:4, :4] += barra(5.0e4, 4.0)
    for i, no in enumerate(f.nos):
        longa[2 + 2 * i, 2 + 2 * i] += no.kh
        if i < len(f.nos) - 1:
            longa[2 + 2 * i:6 + 2 * i, 2 + 2 * i:6 + 2 * i] += barra(EI, 1.0)
    topo = np.linalg.solve(longa, np.eye(len(longa))[0] * 100.0)[0]
    assert np.linalg.solve(curta, [100.0, 0, 0, 0])[0] == pytest.approx(topo, rel=1e-9)


@pytest.mark.parametrize("y3", [0.3, 0.1 + 0.2, 0.300001])
def test_estacas_alinhadas_articuladas_recusam(y3):
    """Articuladas e alinhadas não absorvem o giro em torno da linha, também com o alinhamento a menos do arredondamento."""
    f = fuste(12.0, 1.0)
    s = dz.Subestrutura([dz.Estaca(x, y, f, False) for x, y in ((-1.0, 0.3), (1.0, 0.3), (0.0, y3))], (0.0, 0.3, 0.0), 0.0)
    for mx in (0.0, 50.0):
        with pytest.raises(ValueError, match="travamentos"):
            s.deslocamentos([0, 0, -1000.0, mx, 0, 0])


def test_tubulao_fora_do_no():
    """A 0,5 m do nó: a torção em torno do próprio eixo não some, por menor que seja. Deslocado só pelo arredondamento: resolve."""
    f = fuste(12.0, 1.0)
    s = dz.Subestrutura([dz.Estaca(0.5, 0.0, f)], (0.0, 0.0, 0.0), 0.0)
    with pytest.raises(ValueError, match="travamentos"):
        s.deslocamentos([0, 0, -10000.0, 0, 0, 0.5])
    s = dz.Subestrutura([dz.Estaca(0.3, 0.0, f)], (0.1 + 0.2, 0.0, 0.0), 0.0)
    acoes = [0.0, 10.0, -500.0, 0.0, 0.0, 0.0]
    assert s.k @ s.deslocamentos(acoes) == pytest.approx(acoes, abs=1e-6)
    with pytest.raises(ValueError, match="sem mola"):
        dz.Subestrutura([dz.Estaca(0.0, 0.0, f.com_fatores(1.0, 0.0), False)], (0.0, 0.0, 0.0), 0.0)


def test_fundacao_hipostatica_e_modelos():
    with pytest.raises(ValueError, match="travamentos"):
        uma().deslocamentos([0, 0, -100.0, 0, 0, 0])
    so = uma(engastada=True)                                  # tubulão: firme, menos no giro em torno do próprio eixo
    assert so.k @ so.deslocamentos([10.0, 5.0, -100.0, 20.0, 30.0, 0.0]) == pytest.approx([10.0, 5.0, -100.0, 20.0, 30.0, 0.0], abs=1e-6)
    with pytest.raises(ValueError, match="travamentos"):
        so.deslocamentos([0, 0, 0, 0, 0, 5.0])
    with pytest.raises(ValueError, match="não tem estacas"):
        dz.Subestrutura([], (0, 0, 0), 0.0)
    estacas = grupo().estacas
    a, b = dz.modelos(estacas, (0.0, 0.0, 0.0), 0.0, Fatores(0.5, 2.0, 0.5, 2.0))
    carga = [50.0, 0.0, -900.0, 0.0, 0.0, 0.0]
    da, db = a.deslocamentos(carga), b.deslocamentos(carga)
    assert da[2] < db[2] < 0.0                                # as molas mínimas recalcam mais
    ea, eb = a.esforcos(da)[0], b.esforcos(db)[0]
    env = dz.envoltoria([ea, eb])
    assert env["mx"][0] == pytest.approx(np.minimum(ea.mx, eb.mx)) and env["n"][1] == pytest.approx(np.maximum(ea.n, eb.n))
