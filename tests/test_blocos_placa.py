"""Q.3d: R4, placa sobre molas (`fundacoes.blocos.placa`, elemento ACM portado do SapataCalc).

Oráculos: cálculo à mão em cada teste. Energia do elemento em curvatura e torção constantes (teste da placa), faixa em
flexão cilíndrica com ν = 0 igual à viga sobre três molas, limite rígido = Nokkentved, estática do bloco e bloco
determinado depois de desligar a estaca tracionada.
"""
import numpy as np
import pytest

from estructo.fundacoes.blocos import placa as pl
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

K = 2.0e5
E_RIGIDO = 1.0e12


def _bloco(estacas, contorno, h=0.80, pilar=(0.0, 0.0, 0.30, 0.30), k=K, **kw):
    x, y, b, hp = pilar
    return Bloco("B", tuple(contorno), h, tuple(Estaca(f"E{i}", ex, ey, 0.40, rigidez_axial=k, **kw)
                                               for i, (ex, ey) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", x, y, retangulo(b, hp)),), embutimento=0.05)


def _carga(pp=False, **esf):
    return Carregamento("C", {"P1": Esforcos(**esf)}, com_peso_proprio=pp)


def _r(res):
    return [e.normal for e in res.estacas]


LINHA = [(-1.2, 0.0), (0.0, 0.0), (1.2, 0.0)]
FAIXA = [(-1.6, -0.3), (1.6, -0.3), (1.6, 0.3), (-1.6, 0.3)]
QUATRO = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
QUADRADO = [(-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)]


def test_elemento_curvatura_e_torcao_constantes():
    """Elemento 0,5 × 0,3, E = 1000, h = 0,2, ν = 0,3: D = 1000·0,008/(12·0,91) = 0,732601.
    w = x²/2 (κx = 1): energia ½·D·A, uᵀKu = D·A = 0,109890. w = x·y (2·w,xy = 2): uᵀKu = D·(1 − ν)/2·4·A =
    2·D·0,7·A = 0,153846 (Timoshenko e Woinowsky-Krieger, *Theory of Plates and Shells*, 2.ª ed., cap. 1)."""
    a, b = 0.5, 0.3
    k = pl.rigidez_elemento(a, b, 1000.0, 0.2, 0.3)
    D = 1000.0 * 0.2 ** 3 / (12 * (1 - 0.09))
    nos = ((0, 0), (a, 0), (a, b), (0, b))
    u1 = np.array([v for x, _y in nos for v in (x * x / 2, x, 0.0)])
    u2 = np.array([v for x, y in nos for v in (x * y, y, x)])
    assert D == pytest.approx(0.732601, abs=1e-6)
    assert u1 @ k @ u1 == pytest.approx(D * a * b, rel=1e-12)
    assert u2 @ k @ u2 == pytest.approx(2 * D * 0.7 * a * b, rel=1e-12)
    assert np.allclose(k @ np.array([1.0, 0, 0] * 4), 0.0, atol=1e-9)            # corpo rígido sem esforço


def test_faixa_em_flexao_cilindrica_e_viga_sobre_tres_molas():
    """Faixa 2,40 × 0,60 (h = 0,80), pares de estacas nas bordas y = ±0,30 em x = −1,2, 0 e 1,2; pilar 0,30 × 0,60
    em toda a largura, P = 1000; ν = 0 e passo 1,2 (um elemento entre estacas): flexão cilíndrica, igual à viga.
    Cargas nodais: os pontos da pressão uniforme sob o pilar vão por peso bilinear dx/1,2 aos nós x = ±1,2; cada lado
    recebe δ = (P/2)·(0,30/4)/1,2 = 31,25 kN direto sobre as estacas das pontas e o meio, P − 2δ.
    Viga sobre 3 molas de 2k com cargas F1 = F3 = δ e F2 = P − 2δ: compatibilidade
    (R2 − R)/2k = (R − δ)·a³/(3·EI) → R = (P + δ·β)/(3 + β), β = 2k·a³/(3·EI).
    EI = 24 150 000·0,6·0,8³/12 = 618 240 kN·m²; β = 4·10⁵·1,728/1 854 720 = 0,372671;
    R = (1000 + 11,6460)/3,372671 = 299,9540 kN por linha → 149,9770 kN por estaca; meio 1000 − 2·299,9540 = 400,0921
    → 200,0460."""
    est = [(x, y) for x in (-1.2, 0.0, 1.2) for y in (-0.3, 0.3)]
    b = _bloco(est, [(-1.2, -0.3), (1.2, -0.3), (1.2, 0.3), (-1.2, 0.3)], pilar=(0.0, 0.0, 0.30, 0.60))
    r = pl.calcular(b, _carga(N=1000.0), passo=1.2, modulo=2.415e7, nu=0.0).reacoes
    assert _r(r) == pytest.approx([149.9770, 149.9770, 200.0460, 200.0460, 149.9770, 149.9770], abs=2e-4)


def test_limite_rigido_e_nokkentved_com_forca_horizontal():
    """Mesmo oráculo do R3: My nas cabeças = 120 + 0,75·50 = 157,5; 250 ± 65,625; Vx não absorvida."""
    b = _bloco(QUATRO, QUADRADO)
    r = pl.calcular(b, _carga(N=1000.0, My=120.0, Vx=50.0), modulo=E_RIGIDO).reacoes
    assert _r(r) == pytest.approx([184.375, 315.625, 315.625, 184.375], rel=1e-6)
    assert r.nao_absorvido_forca == pytest.approx((50.0, 0.0, 0.0))
    assert _r(r) == pytest.approx(_r(rc.nokkentved(b, _carga(N=1000.0, My=120.0, Vx=50.0))), rel=1e-6)


def test_peso_proprio_com_contorno_assimetrico():
    """W = 25·2,5·1,9·0,8 = 95 kN em x = 0,30: (1000 + 95)/4 ± 95·0,30/2,4 = 273,75 ± 11,875."""
    cont = [(-0.95, -0.95), (1.55, -0.95), (1.55, 0.95), (-0.95, 0.95)]
    r = pl.calcular(_bloco(QUATRO, cont), _carga(pp=True, N=1000.0), modulo=E_RIGIDO).reacoes
    assert _r(r) == pytest.approx([261.875, 285.625, 285.625, 261.875], rel=1e-6)


def test_equilibrio_bloco_triangular_com_peso_proprio():
    """ΣR = N + W (W = 25·2,30·2,00/2·0,80 = 46 kN), Σx·R = M_Oy e Σy·R = −M_Ox; contorno cortado: aviso."""
    est = [(-0.6, -0.35), (0.6, -0.35), (0.0, 0.69)]
    b = _bloco(est, [(-1.15, -0.70), (1.15, -0.70), (0.0, 1.30)], pilar=(0.1, 0.0, 0.25, 0.40))
    r = pl.placa_sobre_molas(b, _carga(pp=True, N=900.0, Mx=40.0, My=-25.0))
    assert sum(_r(r)) == pytest.approx(946.0, rel=1e-9)
    O = r.origem
    assert sum(e.normal * (x - O[0]) for e, (x, _y) in zip(r.estacas, est)) == pytest.approx(r.momento[1], abs=1e-6)
    assert sum(e.normal * (y - O[1]) for e, (_x, y) in zip(r.estacas, est)) == pytest.approx(-r.momento[0], abs=1e-6)
    assert any("fração de área" in a for a in r.avisos)


def test_cinco_estacas_simetria():
    r = pl.placa_sobre_molas(_bloco(QUATRO + [(0.0, 0.0)], QUADRADO, pilar=(0.0, 0.0, 0.80, 0.80)), _carga(N=2000.0))
    assert sum(_r(r)) == pytest.approx(2000.0, rel=1e-9)
    assert _r(r)[:4] == pytest.approx([_r(r)[0]] * 4, rel=1e-9) and _r(r)[4] > _r(r)[0]


def test_estacas_alinhadas_e_sem_tracao():
    """Estacas em linha: Mx = 30 inteiro ao travamento (D-210). Sem tração (P = 300, My = 300 sobre a do meio):
    sem a de −x, isostático, R3 = 300/1,2 = 250 e R2 = 50 kN."""
    r = pl.placa_sobre_molas(_bloco(LINHA, FAIXA), _carga(N=1000.0, Mx=30.0))
    assert r.nao_absorvido_momento == pytest.approx((30.0, 0.0, 0.0), abs=1e-6)
    assert sum(_r(r)) == pytest.approx(1000.0, rel=1e-9)
    c = _carga(N=300.0, My=300.0)
    assert _r(pl.placa_sobre_molas(_bloco(LINHA, FAIXA), c))[0] < 0
    r = pl.placa_sobre_molas(_bloco(LINHA, FAIXA), c, sem_tracao={"E1", "E2", "E3"})
    assert _r(r) == pytest.approx([0.0, 50.0, 250.0], abs=1e-6) and "sem tração" in r.metodo


def test_estacas_alinhadas_em_y():
    """Linha em y: My = 30 inteiro ao travamento."""
    linha = [(y, x) for x, y in LINHA]
    faixa = [(y, x) for x, y in FAIXA]
    r = pl.placa_sobre_molas(_bloco(linha, faixa), _carga(N=1000.0, My=30.0))
    assert r.nao_absorvido_momento == pytest.approx((0.0, 30.0, 0.0), abs=1e-6)


def test_fora_do_dominio_e_rigidez_que_falta():
    with pytest.raises(rc.ForaDoDominio, match="inclinada"):
        pl.placa_sobre_molas(_bloco(QUATRO, QUADRADO, inclinacao=10.0), _carga(N=100.0))
    with pytest.raises(rc.ForaDoDominio, match="uma estaca"):
        pl.placa_sobre_molas(_bloco([(0.0, 0.0)], QUADRADO), _carga(N=100.0))
    with pytest.raises(rc.ForaDoDominio, match="alinhadas"):
        pl.placa_sobre_molas(_bloco([(-0.5, -0.5), (0.5, 0.5)], QUADRADO), _carga(N=100.0))
    with pytest.raises(ValueError, match="rigidez axial"):
        pl.placa_sobre_molas(_bloco(QUATRO, QUADRADO, k=None), _carga(N=100.0))


def test_criterio_escolhe_a_placa():
    from dataclasses import replace

    from estructo.fundacoes.blocos.criterios import parametros
    crit = replace(parametros(), metodo_reacoes="Placa sobre molas (R4)")
    assert crit.reacoes() is pl.placa_sobre_molas
    r = replace(crit, estacas_sem_tracao=True).reacoes()(_bloco(LINHA, FAIXA), _carga(N=300.0, My=300.0))
    assert _r(r) == pytest.approx([0.0, 50.0, 250.0], abs=1e-6)
