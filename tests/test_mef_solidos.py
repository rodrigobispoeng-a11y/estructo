"""MF.9e: elementos sólidos da calculadora de elementos finitos. Oráculos: teste do remendo, viga de MacNeal e Harder (*A proposed
standard set of problems to test finite element accuracy*, 1985: 0,1081 no plano, 0,4321 fora dele), elasticidade elementar (prisma
comprimido, coluna sob o próprio peso), um hexaedro do SAP2000 v24 (`tools/bench/sap2000_mf10.py`), estática (empuxo da água, apoio elástico rígido), carga de Euler e frequência de viga."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from estructo.mef import analise as an
from estructo.mef import malha as mm
from estructo.mef import malha_solidos as ms
from estructo.mef import modal as md
from estructo.mef import modelo as mo
from estructo.mef import solidos_lote as sl

UZ = (False, False, True)
SAP = np.load(Path(__file__).parent / "dados" / "sap2000_hexaedro.npz")


def _modelo(e=30000.0, nu_=0.2, gama=25.0, h=0.5) -> mo.Modelo:
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.Material("M", e, nu_, gama)], secoes=[mo.SecaoBarra("S", "M")],
                  espessuras=[mo.Espessura("T", "M", 0.2)], casos=[mo.Caso("Q")])
    m.malha.tamanho = h
    return m


def _ret(x0, y0, x1, y1, z=0.0):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def _equilibrado(r) -> None:
    assert np.abs(r.equilibrio).max() <= 1e-6 * max(1.0, np.abs(r.carga_total).max())


@pytest.mark.parametrize("k", range(len(SAP["nu"])), ids=[f"{f}-{v}" for f, v in zip(SAP["forma"], SAP["nu"])])
def test_hexaedro_igual_ao_do_sap2000(k):
    """Um sólido do SAP2000 v24 com apoio isostático (nó 0 em X, Y e Z; nó 1 em Y e Z; nó 3 em Z) e uma força unitária em cada um dos outros
    18 graus de liberdade: os mesmos deslocamentos e as mesmas tensões nos nós, também no elemento torto."""
    lote = sl.LoteSolidos(SAP["xyz"][k][None], np.array([1e4]), SAP["nu"][k][None])
    il = np.setdiff1d(np.arange(24), [0, 1, 2, 4, 5, 11])
    u, s = SAP["u"][k], SAP["s"][k]
    assert np.abs(np.linalg.inv(lote.rigidez()[0][np.ix_(il, il)]) - u[il]).max() <= 1e-9 * np.abs(u).max()
    meu = np.einsum("ng,gic->nic", sl.EXTRAPOLAR, lote.tensoes(u[None])[0])
    assert np.abs(meu - s).max() <= 1e-9 * np.abs(s).max()


def test_remendo():
    """Sete hexaedros tortos dentro de um cubo (MacNeal e Harder): deslocamento linear dá tensão constante, sem força nos nós
    internos."""
    ext = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], float)
    inn = np.array([(.249, .342, .192), (.826, .288, .288), (.850, .649, .263), (.273, .750, .230), (.320, .186, .643), (.677, .305, .683),
                    (.788, .693, .644), (.165, .745, .702)])
    p = np.concatenate([ext, inn])
    h = np.array([[8, 9, 10, 11, 12, 13, 14, 15], [0, 1, 2, 3, 8, 9, 10, 11], [12, 13, 14, 15, 4, 5, 6, 7], [0, 1, 9, 8, 4, 5, 13, 12],
                  [1, 2, 10, 9, 5, 6, 14, 13], [2, 3, 11, 10, 6, 7, 15, 14], [3, 0, 8, 11, 7, 4, 12, 15]])
    um = np.ones(7)
    lote = sl.LoteSolidos(p[h], um * 1e6, um * 0.25)
    assert lote.det.min() > 0
    a = 1e-3 * np.array([[1, .5, .5], [.5, 1, .5], [.5, .5, 1]])
    u = p @ a
    eps = 1e-3 * np.array([1, 1, 1, 1, 1, 1])
    t = lote.tensoes(u[h].reshape(7, 24, 1))[..., 0]
    assert t == pytest.approx(np.broadcast_to([2000, 2000, 2000, 400, 400, 400], t.shape), rel=1e-9)       # os do artigo
    assert (lote.d[0] @ eps) == pytest.approx([2000, 2000, 2000, 400, 400, 400])
    f = np.zeros((16, 3))
    np.add.at(f, h, (lote.rigidez() @ u[h].reshape(7, 24, 1)).reshape(7, 8, 3))
    assert np.abs(f[8:]).max() < 1e-9 * np.abs(f).max()
    k = np.linalg.eigvalsh(lote.rigidez()[0])
    assert (np.abs(k) < 1e-9 * k.max()).sum() == 6                       # só os seis movimentos de corpo rígido
    assert lote.pesos().sum() == pytest.approx(1.0)


@pytest.mark.parametrize("direcao,livro", ((2, 0.1081), (1, 0.4321)))
def test_viga_de_macneal_e_harder(direcao, livro):
    """Balanço de 6 × 0,2 × 0,1 com um elemento na altura e dois na largura: E = 1e7, ν = 0,3, P = 1 na ponta."""
    m = _modelo(1e4, 0.3, 0.0, 0.2)
    s = m.novo_solido(_ret(0, 0, 6, 0.1), 0.2)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.LADO + 3, (True, True, True))]
    q = [0.0, 0.0, 0.0]
    q[direcao] = 1 / 0.02
    m.cargas_face = [mo.CargaFace("Q", s.id, mo.LADO + 1, tuple(q))]
    r = an.calcular(m)
    assert len(r.malha.hexas) == 60
    k = np.flatnonzero(r.malha.nos[:, 0] > 6 - 1e-9)
    assert r.u[k, direcao, 0].mean() == pytest.approx(livro, rel=0.02)
    # tensão de flexão a 1 m do engaste: M·c/I
    c, i = (0.1, 0.1 * 0.2 ** 3 / 12) if direcao == 2 else (0.05, 0.2 * 0.1 ** 3 / 12)
    no = int(np.abs(r.malha.nos - (1.0, 0.0, 0.0)).max(axis=1).argmin())
    assert abs(r.campo("sx", "Q")[r.no == no][0]) == pytest.approx(5 * c / i, rel=0.03)
    _equilibrado(r)


def test_prisma_e_peso_proprio():
    """σz = −q e encurtamento q·h/E; no peso próprio, σz = −γ·(h − z) e γ·h²/(2·E) no topo."""
    m = _modelo(nu_=0.0)
    m.casos.append(mo.Caso("PP", peso_proprio=1.0))
    s = m.novo_solido(_ret(0, 0, 1, 0.8), 3.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, UZ)]
    m.ponto(1).vinculo, m.ponto(2).vinculo = mo.ENGASTE, (False, True, True, False, False, False)
    m.cargas_face = [mo.CargaFace("Q", s.id, mo.TOPO, (0, 0, -500.0))]
    r = an.calcular(m)
    assert r.campo("sz", "Q") == pytest.approx(-500 * np.ones(len(r.no)))
    topo = r.malha.nos[:, 2] > 3 - 1e-9
    assert r.u[topo, 2, 0] == pytest.approx(-500 * 3 / 3e7 * np.ones(topo.sum()))
    assert r.u[topo, 2, 1] == pytest.approx(-25 * 9 / 2 / 3e7 * np.ones(topo.sum()), rel=1e-6)
    z = r.malha.nos[r.no, 2]
    dentro = (z > 0.4) & (z < 2.6)
    assert r.campo("sz", "PP")[dentro] == pytest.approx(-25 * (3 - z[dentro]), rel=1e-6)
    assert r.carga_total[2] == pytest.approx([-400, -25 * 2.4])
    assert r.campo("smin", "Q").min() == pytest.approx(-500) and r.campo("vm", "Q").max() == pytest.approx(500)
    _equilibrado(r)


def test_muro_de_gravidade_com_agua():
    """Muro trapezoidal extrudado de 4 m, com água até 2,3 dos 3 m na face a prumo: γ·h²/2·b, a h/3 da base. Na inclinada, também o
    peso da água sobre ela."""
    m = _modelo(h=0.4)
    s = m.novo_solido([(0, 0, 0), (1.8, 0, 0), (0.5, 0, 3), (0, 0, 3)], 4.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.LADO, (True, True, True))]
    m.casos.append(mo.Caso("Inclinada"))
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.3, solido=s.id, face=mo.LADO + 3), mo.Hidrostatica("Inclinada", 2.3, solido=s.id, face=mo.LADO + 1)]
    r = an.calcular(m)
    F = 10 * 2.3 ** 2 / 2 * 4
    assert r.carga_total[[0, 2, 4], 0] == pytest.approx([F, 0, F * 2.3 / 3], rel=1e-6, abs=1e-9)
    assert r.carga_total[[0, 2], 1] == pytest.approx([-F, -F * 1.3 / 3], rel=1e-6)
    _equilibrado(r)


def test_agua_em_tanque_extrudado_na_vertical():
    """Paredes de um tanque: o nível é um nível da malha e o empuxo sai exato; nas quatro paredes de dentro, a resultante é nula."""
    m = _modelo(h=0.5)
    s = m.novo_solido(_ret(0, 0, 3, 2), 2.5, furos=[_ret(.3, .3, 2.7, 1.7)])
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, True))]
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, solido=s.id, face=mo.LADO + 4)]
    r = an.calcular(m)
    assert np.abs(r.carga_total[:3, 0]) == pytest.approx([0, 10 * 2.1 ** 2 / 2 * 2.4, 0], abs=1e-9)
    assert abs(r.carga_total[1, 0]) == -r.carga_total[1, 0]                     # a parede de Y = 0,3 vai para fora, −Y
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, solido=s.id, face=mo.LADO + k) for k in range(4, 8)]
    r = an.calcular(m)
    assert np.abs(r.carga_total).max() < 1e-9
    _equilibrado(r)


def test_bloco_rigido_sobre_apoio_elastico():
    """Bloco de 2 × 1,5 com carga centrada: recalque P/(kv·A) e pressão P/A (peça rígida)."""
    m = _modelo(e=3e7, h=0.5)
    s = m.novo_solido(_ret(0, 0, 2, 1.5), 1.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, False), 20000.0)]
    m.cargas_face = [mo.CargaFace("Q", s.id, mo.TOPO, (0, 0, -300.0))]
    r = an.calcular(m)
    base = r.malha.nos[r.no, 2] < 1e-9
    assert r.campo("solo", "Q")[base] == pytest.approx(300 * np.ones(base.sum()), rel=1e-3)
    assert r.u[r.no[base], 2, 0] == pytest.approx(-300 / 20000 * np.ones(base.sum()), rel=1e-3)
    _equilibrado(r)


def _bloco(h=0.25) -> mo.Modelo:
    """Bloco sobre duas estacas redondas (12 lados) com o pilar."""
    m = _modelo(h=h)
    m.casos = [mo.Caso("PP", mo.PERMANENTE, 1.0), mo.Caso("Q", mo.VARIAVEL)]
    m.novo_solido(_ret(0, 0, 2.4, 0.9), 0.8)
    pilar = m.novo_solido(_ret(.9, .3, 1.5, .6, .8), 0.6)
    for x in (.45, 1.95):
        c = [(x + .2 * math.cos(t), .45 + .2 * math.sin(t), 0) for t in np.arange(12) * math.pi / 6]
        e = m.novo_solido(c, -1.0)
        m.vinculos_face.append(mo.VinculoFace(e.id, mo.TOPO, (True, True, True)))
    m.cargas_face = [mo.CargaFace("Q", pilar.id, mo.TOPO, (0, 0, -1000 / .18))]
    return m


def test_solidos_que_se_encostam_formam_uma_malha_so():
    m = _bloco()
    r = an.calcular(m)
    g = r.malha
    x = g.nos[g.hexas]
    vol = sl.LoteSolidos(x, np.ones(len(x)), np.zeros(len(x))).det
    area12 = 12 / 2 * .04 * math.sin(math.pi / 6)
    assert vol.min() > 0 and vol.sum() == pytest.approx(2.4 * .9 * .8 + .18 * .6 + 2 * area12)
    assert r.carga_total[2] == pytest.approx([-25 * vol.sum(), -1000])
    _equilibrado(r)
    # simetria: metade em cada estaca
    pe = g.nos[:, 2] < -1 + 1e-9
    esq = pe & (g.nos[:, 0] < 1.2)
    assert r.reacoes[esq, 2, 1].sum() == pytest.approx(500, rel=1e-3)
    # a base do pilar está encostada no bloco: não tem parte à vista; o topo do bloco perde a área dele
    assert not len(ms.quads_da_face(m, g, 2, mo.BASE))
    topo = g.nos[ms.quads_da_face(m, g, 1, mo.TOPO)]
    area = np.linalg.norm(np.cross(topo[:, 2] - topo[:, 0], topo[:, 3] - topo[:, 1]), axis=1).sum() / 2
    assert area == pytest.approx(2.4 * .9 - .18)
    assert [ms.nome_da_face(m, 1, k) for k in ms.faces(m, 1)] == ["Base", "Topo", "Lado 1", "Lado 2", "Lado 3", "Lado 4"]


def test_corte_mostra_o_miolo():
    r = an.calcular(_bloco())
    c = r.solidos.corte(r, r.malha.nos[r.malha.hexas].mean(axis=1)[:, 1] < 0.45)
    assert len(c.malha.hexas) < len(r.malha.hexas)
    p = c.malha.nos[c.malha.pele_quads]
    assert np.array_equal(c.no[c.quads], c.malha.pele_quads)
    assert (np.abs(p[:, :, 1] - p[:, :1, 1]).max(axis=1) < 1e-9).sum() > 10                # a face do corte apareceu
    assert len(c.campo("sz", "Q")) == len(r.campo("sz", "Q"))
    assert len(c.principais("Q")[0]) == len(c.quads)


def test_flambagem_e_vibracao_de_pilar_solido():
    """Balanço de 0,2 × 0,25 × 4 m: Euler, π²·EI/(4·L²), e a primeira frequência, 1,8751²·√(EI/(m·L⁴))/(2π), nas duas direções."""
    L, b, h = 4.0, 0.2, 0.25
    m = _modelo(nu_=0.0, h=0.125)
    s = m.novo_solido(_ret(0, 0, b, h), L)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, True))]
    m.combinacoes = [mo.Combinacao("C", mo.ELU, {"Q": 1.0})]
    m.p_delta = True
    I = h * b ** 3 / 12                                                                     # noqa: E741
    for f in (0.98, 1.02):
        m.cargas_face = [mo.CargaFace("Q", s.id, mo.TOPO, (0, 0, -f * math.pi ** 2 * 3e7 * I / 4 / L ** 2 / (b * h)))]
        if f < 1:
            an.calcular(m)
        else:
            with pytest.raises(mo.ModeloInvalido, match="carga crítica"):
                an.calcular(m)
    m.casos = [mo.Caso("Q"), mo.Caso("PP", peso_proprio=1.0)]
    m.massa = {"PP": 1.0}
    r = md.calcular(m, 2)
    livro = [1.875104 ** 2 * math.sqrt(3e7 * i / (25 / 9.80665 * b * h * L ** 4)) / 2 / math.pi for i in (I, b * h ** 3 / 12)]
    assert r.frequencias == pytest.approx(livro, rel=0.01)


def test_barra_ligada_ao_solido():
    """Pilar em barra sobre um bloco rígido: engastado quando entra 1 m nele; terminando na face, gira um pouco mais e a análise avisa.
    O momento de torção também passa, em equilíbrio."""
    flecha = {}
    for z0 in (0, 1):
        m = _modelo(h=0.25)
        s = m.novo_solido(_ret(-1, -1, 1, 1), 1.0)
        m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, True))]
        m.nova_barra((0, 0, z0), (0, 0, 4))
        topo = m.ponto_em((0, 0, 4))
        m.cargas_ponto = [mo.CargaPonto("Q", topo, (10, 0, 0, 0, 0, 7.0))]
        r = an.calcular(m)
        flecha[z0] = r.u[r.malha.no_do_ponto[topo], 0, 0]
        assert r.reacoes[:, :3, 0].sum(axis=0) == pytest.approx([-10, 0, 0], abs=1e-6)
        _equilibrado(r)
        assert any("prolongue" in a for a in r.avisos) == (z0 == 1)
    engaste = 10 * 3 ** 3 / 3 / (3e7 * .2 * .5 ** 3 / 12)
    assert engaste < flecha[0] < 1.15 * engaste
    assert flecha[0] < flecha[1] < 1.5 * engaste


def test_extrudar_area_com_abertura():
    m = _modelo()
    a = m.nova_area(_ret(0, 0, 3, 2))
    m.nova_area(_ret(1, .5, 2, 1.5), abertura=True)
    s, = m.extrudar([a.id], 0.5)
    assert not m.areas and s.material == "M" and len(s.furos) == 1 and len(m.pontos) == 16
    m.vinculos_face = [mo.VinculoFace(s.id, mo.BASE, (True, True, True))]
    m.cargas_face = [mo.CargaFace("Q", s.id, mo.TOPO, (0, 0, -10.0))]
    m.hidrostaticas = [mo.Hidrostatica("Q", 0.4, solido=s.id, face=mo.LADO + 4)]
    assert an.calcular(m).carga_total[2, 0] == pytest.approx(-50)
    assert mo.Modelo.de_texto(m.para_texto()) == m
    m.replicar([], [], (0, 0, 0.5), solidos=[s.id])
    m.vinculos_face = m.vinculos_face[:1]
    assert len(m.solidos) == 2 and len(m.cargas_face) == 2 and len(m.pontos) == 24
    m.cargas_face, m.hidrostaticas = m.cargas_face[1:], []
    assert an.calcular(m).carga_total[2, 0] == pytest.approx(-50)
    m.apagar(solidos=[1])
    assert [x.solido for x in m.cargas_face] == [2] and not m.vinculos_face and len(m.pontos) == 16


def test_recusas():
    m = _modelo()
    m.novo_solido(_ret(0, 0, 1, 1), 1.0)
    m.vinculos_face = [mo.VinculoFace(1, mo.BASE, (True, True, True))]
    m.novo_solido(_ret(.5, .5, 2, 2, .5), 1.0)
    with pytest.raises(mo.ModeloInvalido, match="ocupam o mesmo espaço"):
        an.calcular(m)
    m.solidos.pop()
    m.novo_solido([(2, 0, 0), (2, 1, 0), (2, 1, 1), (2, 0, 1)], 1.0)
    with pytest.raises(mo.ModeloInvalido, match="mesma direção"):
        an.calcular(m)
    m.solidos.pop()
    m.nova_area(_ret(4, 0, 5, 1))
    with pytest.raises(mo.ModeloInvalido, match="áreas e sólidos"):
        an.calcular(m)
    m.areas.clear()
    m.malha.tamanho = 0.01
    with pytest.raises(mo.ModeloInvalido, match="aumente o tamanho"):
        mm.gerar(m)
    m.malha.tamanho, m.vinculos_face = 0.5, []
    with pytest.raises(mo.ModeloInvalido, match="apoio"):
        an.calcular(m)


def test_dois_materiais_a_face_entre_eles_nao_esta_a_vista():
    """Bloco e pilar de materiais diferentes: cada face de resultado é a mesma face da malha, inteira ou cortada, e σz no topo é a carga."""
    m = _modelo(nu_=0.0, h=0.25)
    m.materiais.append(mo.Material("N", 40000.0, 0.0, 25.0))
    m.novo_solido(_ret(0, 0, 1, 1), 0.5)
    p = m.novo_solido(_ret(.25, .25, .75, .75, .5), 0.5, "N")
    m.vinculos_face = [mo.VinculoFace(1, mo.BASE, (True, True, True))]
    m.cargas_face = [mo.CargaFace("Q", p.id, mo.TOPO, (0, 0, -1000.0))]
    r = an.calcular(m)
    c = r.solidos.corte(r, r.malha.nos[r.malha.hexas].mean(axis=1)[:, 1] < 0.5)
    for x in (r, c):
        assert (x.no[x.quads] == x.malha.pele_quads).all()
    topo = r.quads[(r.malha.nos[r.malha.pele_quads][:, :, 2] > 1 - 1e-9).all(axis=1)]
    assert r.campo("sz", "Q")[topo].mean() == pytest.approx(-1000, rel=0.03)


def test_momento_em_no_so_de_solido_e_recusado():
    m = _modelo()
    m.novo_solido(_ret(0, 0, 1, 1), 1.0)
    m.vinculos_face = [mo.VinculoFace(1, mo.BASE, (True, True, True))]
    k = m.ponto_em((0, 0, 1))
    m.cargas_ponto = [mo.CargaPonto("Q", k, (0, 0, -1.0, 50.0, 0, 0))]
    with pytest.raises(mo.ModeloInvalido, match="momento no ponto"):
        an.calcular(m)
    m.cargas_ponto = []
    m.ponto(k).molas = (0, 0, 0, 0, 100.0, 0)
    with pytest.raises(mo.ModeloInvalido, match="mola de giro"):
        an.calcular(m)


@pytest.mark.parametrize("tipo", (mo.PLANO, mo.PLACA))
def test_solido_fora_do_3d_e_recusado(tipo):
    m = _modelo()
    m.novo_solido(_ret(0, 0, 1, 1), 1.0)
    m.tipo = tipo
    with pytest.raises(mo.ModeloInvalido, match="3D"):
        an.calcular(m)


def test_mover_ponto_da_base_leva_o_topo():
    m = _modelo()
    m.novo_solido(_ret(0, 0, 1, 1), 1.0)
    m.novo_solido(_ret(0, 0, 1, 1, 1.0), 0.5)                      # em cima do primeiro
    k = m.ponto_em((1, 1, 0))
    n = len(m.pontos)
    m.mover_ponto(k, (1.4, 1.2, 0))
    assert len(m.pontos) == n and {p.xyz[:2] for p in m.pontos if p.x > 1} == {(1.4, 1.2)}
    assert sorted(p.z for p in m.pontos if p.x > 1) == [0, 1, 1.5]
    antes = m.para_texto()
    for i, xyz in ((k, (1.4, 1.2, 0.1)), (m.ponto_em((1.4, 1.2, 1)), (2, 2, 1))):       # fora do plano; ponto do topo
        with pytest.raises(mo.ModeloInvalido):
            m.mover_ponto(i, xyz)
        assert m.para_texto() == antes
    with pytest.raises(mo.ModeloInvalido, match="em cima"):
        m.mover_ponto(k, (1, 0, 0))
    m.ponto(k).z = 0.1
    m.mover_ponto(k, (1.4, 1.2, 0))                                  # conserta a base que veio torta
    assert m.para_texto() == antes
    m.ponto(k).z = 0.1                                               # arquivo com a base torta: ainda se apaga
    m.apagar(solidos=[1, 2])
    assert not m.solidos


@pytest.mark.parametrize("nivel", (0.3, 1.1))
def test_lamina_rasa_em_solido_extrudado_na_horizontal(nivel):
    """Malha de 0,5 m e água rasa: γ·h²/2·b e o momento γ·h³/6·b, exatos porque o nível é linha da malha."""
    m = _modelo(h=0.5)
    s = m.novo_solido([(0, 0, 0), (1, 0, 0), (1, 0, 3), (0, 0, 3)], 2.0)
    m.vinculos_face = [mo.VinculoFace(s.id, mo.LADO, (True, True, True))]
    m.hidrostaticas = [mo.Hidrostatica("Q", nivel, solido=s.id, face=mo.LADO + 3)]
    r = an.calcular(m)
    assert r.carga_total[[0, 4], 0] == pytest.approx([10 * nivel ** 2, 10 * nivel ** 3 / 3], rel=1e-6)
