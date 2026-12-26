"""Q.5h4: CSFM em 3D (H8, fissuras rotacionais nas direções principais, barras no espaço; Kaufmann et al. 2020).

O livro traz só o 2D. A extensão ao 3D (D-711, hipótese desta fatia): a tração principal não resiste, cada compressão
principal segue a parábola-retângulo com o kc2 da maior tração principal (Fig. 3.1e), módulos secantes nas direções
principais girados para x, y, z. Sem efeito de Poisson (como o 2D do livro), um estado plano em 3D é o mesmo do 2D.

Oráculos: os do 2D, refeitos com o modelo 3D de um elemento na espessura (compressão da seção 4.3, 10 000 kN/m; tirante
As·ftd = 357,0 kN; viga-parede de Schlaich, 3 626 kN do livro a 5 %), e a faixa da análise limite para um bloco de 4
estacas (cálculo à mão no teste)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

from estructo.fundacoes.blocos import csfm as cs
from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo

sys.path.insert(0, str(Path(__file__).parent))
import test_blocos_csfm as t2  # noqa: E402
import test_blocos_csfm_schlaich as ts  # noqa: E402


def _extrudar(m2: cs.Modelo, desl2: dict | None = None):
    """O modelo 2D com um elemento na espessura t: nós em z = 0 e t, barras em z = t/2, apoios, cargas e
    deslocamentos impostos repetidos nas duas faces (cargas pela metade em cada), z preso em três nós da base e do
    topo (sem corpo rígido; o estado é plano)."""
    m = cs.Modelo3D(m2.xs, m2.ys, [0.0, m2.t], m2.concreto, m2.aco)
    m.ativo = m2.ativo[:, :, None].copy()
    m.material = m2.material[:, :, None].copy()
    zc = m2.t / 2
    m.barras = [cs.Barra((b.p0[0], b.p0[1], zc), (b.p1[0], b.p1[1], zc), b.As, b.phi, b.rho_ef) for b in m2.barras]
    ny = len(m2.ys)

    def mapa(g2):
        n2, d = divmod(g2, 2)
        i, j = divmod(n2, ny)
        return [3 * m.no(i, j, k) + d for k in (0, 1)]

    for g, v in m2.fixos.items():
        for g3 in mapa(g):
            m.fixos[g3] = v
    for g in np.nonzero(m2.cargas)[0]:
        for g3 in mapa(g):
            m.cargas[g3] = m2.cargas[g] / 2
    base = [g // 3 for g in m.fixos if g % 3 == 1]
    for n in (base[0], base[-1]):
        m.fixos[3 * n + 2] = 0.0
    desl = {}
    for g, v in (desl2 or {}).items():
        for g3 in mapa(g):
            desl[g3] = v
    if desl:
        m.fixos[3 * (next(iter(desl)) // 3) + 2] = 0.0
    else:
        m.fixos[3 * (int(np.nonzero(m.cargas)[0][0]) // 3) + 2] = 0.0
    return m, desl


def test_lei_3d_e_a_do_2d_no_plano():
    c = cs.Concreto(30.0)
    for e in ([-1e-3, 0.5e-3, 0.3e-3], [-2e-3, -1e-3, 0.4e-3], [1e-3, 0.2e-3, 0.1e-3], [-3e-3, 4e-3, -1e-3]):
        s2, D2, k2 = cs._concreto_vet(np.array([e]), c, c.E)
        s3, D3, k3 = cs._concreto_vet_3d(np.array([[e[0], e[1], 0, 0, 0, e[2]]]), c, c.E)
        i = [0, 1, 5]
        assert s3[0, i] == pytest.approx(s2[0], abs=1e-9)
        assert D3[0][np.ix_(i, i)] == pytest.approx(D2[0], rel=1e-9, abs=1e-6)
        assert k3 == pytest.approx(k2)


def test_lei_3d_invariante_a_rotacao():
    """Girar o estado de deformação gira o de tensão (as direções principais acompanham)."""
    c = cs.Concreto(30.0)
    E = np.array([[-2e-3, 0.3e-3, 0.1e-3], [0.3e-3, 1e-3, -0.2e-3], [0.1e-3, -0.2e-3, -0.5e-3]])
    ang = 0.7
    R = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])

    def voigt(M):
        return np.array([[M[0, 0], M[1, 1], M[2, 2], 2 * M[1, 2], 2 * M[0, 2], 2 * M[0, 1]]])

    def tensor(v):
        return np.array([[v[0], v[5], v[4]], [v[5], v[1], v[3]], [v[4], v[3], v[2]]])

    s, _, _ = cs._concreto_vet_3d(voigt(E), c, c.E)
    sr, _, _ = cs._concreto_vet_3d(voigt(R @ E @ R.T), c, c.E)
    assert tensor(sr[0]) == pytest.approx(R @ tensor(s[0]) @ R.T, abs=1e-9)


def test_compressao_uniaxial_secao_4_3_em_3d():
    m, _ = _extrudar(t2._parede_compressao())
    r = cs.calcular(m, passos=10, fator_max=13.0)
    assert r.fator * 1000.0 == pytest.approx(10000.0, rel=0.01)


def test_tirante_por_deslocamento_em_3d():
    c = cs.Concreto(30.0, gama_c=1.5, alfa_cc=1.0, Ec=t2.EC_41, fctm=t2.FCT_41)
    m2 = cs.Modelo(np.linspace(0, 0.4, 5), np.linspace(0, 2.0, 11), 0.2, c, cs.Aco(gama_s=1.15))
    m2.material[:, 0] = 1
    m2.material[:, -1] = 1
    a22 = math.pi * 0.011 ** 2
    for x in (0.1, 0.3):
        m2.barras.append(cs.Barra((x, 0.0), (x, 2.0), a22, 0.022, 0.0191))
    for n in m2.nos_na_reta(0, 0, 0.4, 0):
        m2.fixos[2 * n + 1] = 0.0
    m2.fixos[2 * m2.no(0, 0)] = 0.0
    m, desl = _extrudar(m2, {2 * n + 1: 0.002 for n in m2.nos_na_reta(0, 2.0, 0.4, 2.0)})
    r = cs.calcular(m, passos=40, fator_max=40.0, deslocamento=desl)
    assert r.reacao_max == pytest.approx(2 * a22 * 1000 * 540 / 1.15, rel=0.01)


def _schlaich_3d(h):
    m, desl = _extrudar(*ts._viga_schlaich(h))
    return cs.calcular(m, passos=40, fator_max=40.0, precisao=0.005, tol=2e-3, max_iter=80, deslocamento=desl)


@pytest.mark.lento
def test_schlaich_em_3d_igual_ao_2d():
    """Um elemento na espessura e sem Poisson: o 3D refaz o 2D (3 805 kN na malha de 0,20 m) a 1 % (≈ 20 s)."""
    r = _schlaich_3d(0.2)
    assert r.colapso()
    assert r.reacao_max == pytest.approx(ts._carga_ultima(0.2).reacao_max, rel=0.01)


@pytest.mark.lento
def test_schlaich_em_3d_contra_o_livro():
    """Malha de 0,10 m (≈ 3,5 min): a 5 % dos 3 626 kN do livro, como o 2D."""
    r = _schlaich_3d(0.1)
    assert r.colapso()
    assert r.reacao_max == pytest.approx(ts.CARGA_LIVRO, rel=0.05)


def _bloco4():
    a = 0.6
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    return Bloco("B4", ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)), 0.8, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), fck=25.0, cobrimento=0.05)


def test_tirantes_pelas_filas_de_estacas():
    t = cb.tirantes_3d(_bloco4())
    assert sorted((x.direcao, x.pos, x.fracao) for x in t) == [("x", -0.6, 0.5), ("x", 0.6, 0.5), ("y", -0.6, 0.5),
                                                              ("y", 0.6, 0.5)]


@pytest.mark.lento
def test_bloco_de_4_estacas_na_faixa_da_analise_limite():
    """Bloco 2,00 × 2,00 × 0,80 m, estacas Ø40 nos cantos de um quadrado de 1,20 m, pilar 40 × 40, C25, CA-50,
    d' = 0,0625 m (d = 0,7375 m), 8 cm² por direção (4 cm² em cada uma das duas filas).
    - Referência inferior (estimativa de Blévot, IBRACON v. 2, 14.4.5; não é limite rigoroso deste modelo, que não
      confere os nós nem usa 0,85·fcd): biela do nó do pilar (ap/4 do eixo em x e em y) ao centro da
      estaca; a componente horizontal em x de cada biela é R·(0,60 − 0,10)/z, equilibrada pelo tirante da fila:
      T = R·0,5/z ≤ 4·43,478 = 173,91 kN. Com z ≤ d: P = 4·R ≥ 4·173,91·z/0,5; z = d − x/2 com o banzo sob o pilar,
      x = 2·T/(0,40·15 179) = 0,0573 m (as duas filas empurram o mesmo banzo), z = 0,7375 − 0,0287 = 0,7088 m:
      P = 4·173,91·0,7088/0,5 = 986,2 kN.
    - Limite superior: corte em x = +0,20 (face do pilar); a metade de fora leva 2 estacas (P/2) com braço de pelo
      menos 0,60 − 0,17725 − 0,20 = 0,22275 m (lado da estaca quadrada equivalente 0,4·√π/2 = 0,35449 m) e o momento
      resistente é o das duas filas em x no máximo em ftd com braço d: P/2·0,22275 ≤ 2·4·46,957·0,7375,
      P ≤ 2 487,4 kN."""
    T = 4 * 50 / 1.15
    x = 2 * T / (0.40 * 0.85 * 25 / 1.4 * 1000)
    inferior = 4 * T * (0.7375 - x / 2) / 0.5
    lado = 0.4 * math.sqrt(math.pi) / 2
    superior = 2 * 2 * (4 * 54 / 1.15) * 0.7375 / (0.6 - lado / 2 - 0.2)
    assert inferior == pytest.approx(986.2, abs=0.5)
    assert superior == pytest.approx(2487.4, abs=0.5)
    r = cb.carga_ultima_3d(_bloco4(), 8e-4, 8e-4, 0.0625, 0.2)
    assert r.resultado.colapso()
    assert inferior < r.Pu < superior


def test_busca_da_as_com_funcao_conhecida():
    """`buscar_as` com uma carga última conhecida: pu = 2 500·As (kN, As em cm²) até o teto de 3 000 kN (o concreto).
    Nd = 1 000 → As = 0,4 cm² (a menor que passa, a 5 %); Nd = 4 000 → None (dobrar a As não sobe a carga)."""
    pu = lambda As: min(2500.0 * 1e4 * As, 3000.0)
    r = cb.buscar_as(pu, 1000.0, palpite=0.1e-4, tol=0.05)
    assert 0.4e-4 <= r.As <= 0.4e-4 * 1.05 and r.Pu >= 1000.0
    r = cb.buscar_as(pu, 1000.0, palpite=5e-4, tol=0.05)                  # palpite acima: desce
    assert 0.4e-4 <= r.As <= 0.4e-4 * 1.05
    r = cb.buscar_as(pu, 4000.0, palpite=0.1e-4)
    assert r.As is None and r.Pu == 3000.0


def _bloco3():
    e = 1.2
    r = e / math.sqrt(3)
    pos = ((0.0, r), (-e / 2, -r / 2), (e / 2, -r / 2))
    R = r + 2 * 0.35                                   # faces a 0,35 m dos lados do triângulo das estacas
    cont = tuple((R * math.cos(math.radians(90 + 120 * k)), R * math.sin(math.radians(90 + 120 * k))) for k in range(3))
    return Bloco("B3", cont, 0.8, tuple(Estaca(f"E{k}", x, y, 0.4) for k, (x, y) in enumerate(pos, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), fck=25.0, cobrimento=0.05)


def test_lados_do_triangulo_das_estacas():
    lados = cb.lados_3d(_bloco3())
    assert len(lados) == 3
    assert all(math.dist(a, b) == pytest.approx(1.2) for a, b in lados)


def test_bloco_de_3_estacas_com_tirante_nos_lados():
    """≈ 15 s. Bloco triangular, estacas Ø40 nos vértices de um triângulo equilátero de lado e = 1,20 m (r = e/√3 =
    0,69282 m do centro), pilar 40 × 40 centrado, h = 0,80 m, d' = 0,0625 m (d = 0,7375 m), C25, CA-50, 4 cm² sobre
    cada lado.
    - Estimativa de Blévot (IBRACON v. 2, 14.4.4; não é limite rigoroso deste modelo): componente radial de cada biela
      H = R·(r − 0,3·ap)/z, equilibrada por dois tirantes de lado a 30°: T = H/√3 ≤ 4·43,478 = 173,91 kN; com z = d,
      P = 3·√3·T·d/(r − 0,3·ap) = 5,19615·173,91·0,7375/0,57282 = 1 163,5 kN.
    - Limite superior: corte paralelo ao lado oposto à estaca do vértice, na face do pilar (y = 0,20 m); a parte de
      fora leva essa estaca (P/3) com braço de pelo menos r − l/2 − 0,20 = 0,69282 − 0,17725 − 0,20 = 0,31557 m (l =
      lado da estaca quadrada equivalente, 0,35449 m); cruzam o corte os dois tirantes dos lados do vértice, a 30° da
      normal, no máximo em ftd com braço d: P/3·0,31557 ≤ 2·(4·46,957)·cos 30°·0,7375, P ≤ 2 280,9 kN.
    Pela simetria, os três tirantes chegam ao colapso com a mesma tensão (5 %)."""
    T = 4 * 50 / 1.15
    r = 1.2 / math.sqrt(3)
    inferior = 3 * math.sqrt(3) * T * 0.7375 / (r - 0.3 * 0.4)
    lado = 0.4 * math.sqrt(math.pi) / 2
    superior = 3 * 2 * (4 * 54 / 1.15) * math.cos(math.radians(30)) * 0.7375 / (r - lado / 2 - 0.2)
    assert inferior == pytest.approx(1163.5, abs=0.5)
    assert superior == pytest.approx(2280.9, abs=0.5)
    r_ = cb.carga_ultima_3d(_bloco3(), 0.0, 0.0, 0.0625, 0.2, as_lado=4e-4)
    assert r_.resultado.colapso()
    assert inferior < r_.Pu < superior
    s = r_.resultado.sigma_barras
    assert min(s) == pytest.approx(max(s), rel=0.05)
    assert max(s) >= 500 / 1.15                                       # o tirante escoa


# ----------------------------------------------------------------------- Q.5h5: vários pilares, cargas proporcionais
def _bloco4_dois_pilares():
    b = _bloco4()
    from dataclasses import replace
    return replace(b, pilares=(PilarNoBloco("P1", -0.3, 0.0, retangulo(0.3, 0.3)),
                               PilarNoBloco("P2", 0.3, 0.0, retangulo(0.3, 0.3))))


def test_cargas_proporcionais_somam_as_normais_e_os_momentos():
    """Pilares de 200 e 100 kN (frações 2/3 e 1/3 de P = 1), o primeiro com My = 30 kN·m e Mx = −12 kN·m: na placa
    de cada pilar, Σf = Nk/ΣN e, em torno do ponto do pilar, Σf·(x − xp) = My/ΣN = 0,1 e Σf·(y − yp) = −Mx/ΣN = 0,04
    (forças para baixo positivas; convenção do contrato)."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    b = _bloco4_dois_pilares()
    esf = {"P1": Esforcos(N=200.0, My=30.0, Mx=-12.0), "P2": Esforcos(N=100.0)}
    m, f = cb.modelo_3d(b, 8e-4, 8e-4, 0.0625, 0.1, esforcos=esf)
    assert isinstance(f, np.ndarray) and -f.sum() == pytest.approx(1.0)
    for p, frac, my, mx in ((b.pilares[0], 2 / 3, 0.1, -0.04), (b.pilares[1], 1 / 3, 0.0, 0.0)):
        nos = cb.nos_do_topo_do_pilar(m, p.contorno())
        fz = np.array([-f[3 * n + 2] for n in nos])
        x = np.array([m.coord(n)[0] for n in nos])
        y = np.array([m.coord(n)[1] for n in nos])
        assert fz.sum() == pytest.approx(frac)
        assert (fz * (x - p.x)).sum() == pytest.approx(my, abs=1e-9)
        assert (fz * (y - p.y)).sum() == pytest.approx(-mx, abs=1e-9)


def test_pilar_tracionado_fica_fora_do_csfm_3d():
    from estructo.fundacoes.blocos.contrato import Esforcos
    with pytest.raises(cb.ForaDoDominioCSFM):
        cb.modelo_3d(_bloco4_dois_pilares(), 8e-4, 8e-4, 0.0625, 0.2,
                     esforcos={"P1": Esforcos(N=100.0), "P2": Esforcos(N=-10.0)})


@pytest.mark.lento
def test_bloco_de_4_estacas_com_dois_pilares_na_faixa_da_analise_limite():
    """O bloco de `_bloco4` com dois pilares 30 × 30 em x = ±0,30 (y = 0), cargas iguais, 8 cm² por direção.
    - Referência inferior (estimativa como a do teste de um pilar, não limite rigoroso): cada pilar descarrega nas duas
      estacas do seu lado (R = P/4); biela do nó do pilar (ap/4 = 0,075 m da face para dentro) à estaca (0,60;
      ±0,60): projeção em y 0,60 − 0,075 = 0,525 m, em x 0,60 − 0,30 − 0,075 = 0,225 m; o tirante em y da fila
      x = 0,60 (4 cm²) leva T = R·0,525/z ≤ 173,91 kN e governa (o de x leva 0,225/0,525 disso); com
      z = 0,7088 m (o do teste de um pilar): P = 4·173,91·0,7088/0,525 = 939,2 kN.
    - Limite superior: corte em y = +0,15 (face dos pilares); a metade de fora leva 2 estacas (P/2) com braço de pelo
      menos 0,60 − 0,17725 − 0,15 = 0,27275 m e o momento resistente é o das duas filas em y em ftd com braço d:
      P/2·0,27275 ≤ 2·4·46,957·0,7375, P ≤ 2 031,5 kN."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    T = 4 * 50 / 1.15
    inferior = 4 * T * 0.7088 / 0.525
    lado = 0.4 * math.sqrt(math.pi) / 2
    superior = 2 * 2 * (4 * 54 / 1.15) * 0.7375 / (0.6 - lado / 2 - 0.15)
    assert inferior == pytest.approx(939.2, abs=0.5)
    assert superior == pytest.approx(2031.5, abs=0.5)
    r = cb.carga_ultima_3d(_bloco4_dois_pilares(), 8e-4, 8e-4, 0.0625, 0.2,
                           esforcos={"P1": Esforcos(N=500.0), "P2": Esforcos(N=500.0)})
    assert r.resultado.colapso(0.97)                        # passou do pico (ramo descendente)
    assert inferior < r.Pu < superior


@pytest.mark.lento
def test_um_pilar_carga_generalizada_perto_do_deslocamento_imposto():
    """O bloco de `_bloco4` com um pilar: carga generalizada (placa do pilar como plano rígido que pode girar, P
    incógnita) e deslocamento uniforme imposto (o caminho conferido com os ensaios) dão cargas últimas próximas (a 5 %;
    1 473 × 1 516 kN na malha de 0,20 m: o ramo de amolecimento é mais suave com a carga generalizada)."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    a = cb.carga_ultima_3d(_bloco4(), 8e-4, 8e-4, 0.0625, 0.2).Pu
    b = cb.carga_ultima_3d(_bloco4(), 8e-4, 8e-4, 0.0625, 0.2, esforcos={"P1": Esforcos(N=1000.0)}).Pu
    assert b == pytest.approx(a, rel=0.05)
    assert b <= a


# ------------------------------------------------------------- D-711: critérios de parada do livro (3.6.7)
def test_deformacoes_principais_a_mao():
    """D-711: as deformações principais do critério de parada. Estado (εx, εy, γxy) = (1, −2, 2) ‰, à mão: centro
    −0,5 ‰, raio √(1,5² + 1²) = 1,80278 ‰ → −2,30278 e 1,30278 ‰; no 3D o mesmo estado com εz = 0 dá ainda o zero."""
    e2 = cs._principais(np.array([[1e-3, -2e-3, 2e-3]]))[0]
    assert e2 == pytest.approx([-2.30278e-3, 1.30278e-3], abs=1e-8)
    e3 = cs._principais(np.array([[1e-3, -2e-3, 0.0, 0.0, 0.0, 2e-3]]))[0]
    assert e3 == pytest.approx([-2.30278e-3, 0.0, 1.30278e-3], abs=1e-8)
    # γyz só: εy = εz = 0, γyz = 2 ‰ → ±1 ‰
    e3 = cs._principais(np.array([[0.0, 0.0, 0.0, 2e-3, 0.0, 0.0]]))[0]
    assert e3 == pytest.approx([-1e-3, 0.0, 1e-3], abs=1e-12)
    assert (cs.EPS_PARADA_COMPRESSAO, cs.EPS_PARADA_TRACAO) == (0.05, 0.07)   # padrão do livro, 3.6.7
