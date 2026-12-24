"""D-2745 (e o apoio extremo da D-2703): o negativo escalonado (D-1735) ancorado no apoio extremo.

Achado do NLFG.1 (24/12/2026): a barra grossa ficava só onde a decalada passa do MRd das finas; no apoio extremo isso
começa na própria seção do apoio, e ela saía reta dali, sem gancho. O TQS leva ao apoio extremo, com gancho, toda a As
do RELGER.LST (231 de 236 pontas de duas obras; as outras 5 com 1,57 cm² para 1,62 a 1,83 cm²).

Caso: vão de 6 m engastado nas duas pontas (momentos dados), 20/50, fck 25, CA-50, c = 2,5 cm, φt = 5 mm, pilares de
20 cm, q = 24 kN/m, bitolas de flexão 10/12,5/16/20. Oráculo à mão:
- M nas pontas = −qL²/12 = −24·36/12 = −72 kN·m; MRd de 2 ø16 = 75,73 kN·m (conta em `test_negativo_escalonado_d1735`):
  2 ø16 = 4,02 cm² bastam; 2 ø10 (1,57 cm²; 29,6 kN·m) e 2 ø12,5 (2,45 cm²) não.
- ℓb do ø16 em má aderência (9.4.2.4): fbd = 2,25·0,7·1,2825 = 2,020 MPa; ℓb = 16/4·434,8/2,020 = 861 mm. O eixo do P1
  (s = 0) dista 0,075 m da ponta das barras (0,10 − 0,025): reta, a barra desenvolveria nada ali (ℓb,mín = 0,3ℓb =
  25,8 cm), então ela tem que ir até a ponta, com gancho.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import PASSO, _viga

BITOLAS = (10.0, 12.5, 16.0, 20.0)
LB16 = 16 / 4 * (500 / 1.15) / (2.25 * 0.7 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4) / 1000.0        # m
PAR = am.ParametrosArmacao(bitolas_flexao=BITOLAS, negativo_escalonado=True)


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _vao(q: float, m_esq: float, m_dir: float, L: float = 6.0):
    """Vão único de L com os momentos das pontas dados (kN·m, negativos em cima)."""
    xs = [i * PASSO for i in range(int(round(L / PASSO)) + 1)]
    ra = q * L / 2 + (m_dir - m_esq) / L
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(m_esq + ra * x - q * x * x / 2 for x in xs),
                        tuple(ra - q * x for x in xs))
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=16.0)
    return dm.dimensionar_viga(_viga([0.0, L]), EsforcoViga("V1", DIGITADO, (diag,)), par)


def _cima(arm):
    return [b for b in arm.barras if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL]


def test_lb_do_oraculo():
    assert LB16 == pytest.approx(0.861, abs=0.001)


def test_grossa_do_apoio_extremo_vai_ate_a_ponta_com_gancho():
    arm = am.armar_viga(_vao(24.0, -72.0, -72.0), PAR)
    ini, fim = -0.10 + 0.025, 6.10 - 0.025
    esq = [b for b in _cima(arm) if b.s0 <= ini + 1e-6]
    dir_ = [b for b in _cima(arm) if b.s1 >= fim - 1e-6]
    assert [(b.qtd, b.phi) for b in esq] == [(2, 16.0)] and esq[0].gancho_e > 0.0
    assert [(b.qtd, b.phi) for b in dir_] == [(2, 16.0)] and dir_[0].gancho_d > 0.0
    # nenhuma outra barra de cima começa reta a menos de ℓb do eixo do apoio
    assert not [b for b in _cima(arm) if ini + 1e-6 < b.s0 < LB16]
    # a ancoragem conferida é a da barra que chega lá
    assert {a.phi for a in arm.ancoragens if "(superior)" in a.rotulo} == {16.0}
    assert not [d for d in am.descobertos(arm.barras, _vao(24.0, -72.0, -72.0), PAR) if d[0] == am.SUPERIOR]


def _barra(phi, s0, s1, ge, gd=0.0):
    return am.BarraViga(am.SUPERIOR, 2, phi, s0, s1, ge, gd, "negativo de P1 (longo)", 10.0, am.PRINCIPAL)


def test_cobertura_acusa_a_barra_reta_no_apoio_extremo():
    """O detalhe de antes: 2 ø16 retos a partir do eixo do P1 e 2 ø10 com gancho. A 0,3·ℓb do começo o ø16 ainda não
    desenvolve nada e os 2 ø10 (29,6 kN·m) não cobrem 72 kN·m. Com o gancho na ponta, a mesma barra cobre."""
    res = _vao(24.0, -72.0, -72.0)
    direita = _barra(16.0, 4.0, 6.075, 0.0, 30.0)
    antes = [_barra(16.0, 0.0, 2.0, 0.0), _barra(10.0, -0.075, 1.10, 12.0), direita]
    faltas = [d for d in am.descobertos(antes, res, PAR) if d[0] == am.SUPERIOR]
    assert faltas and faltas[0][1] == pytest.approx(0.0, abs=PASSO)
    assert faltas[0][5] == pytest.approx(29.57, abs=0.05)
    agora = [_barra(16.0, -0.075, 2.0, 30.0), direita]
    assert not [d for d in am.descobertos(agora, res, PAR) if d[0] == am.SUPERIOR]


@pytest.mark.parametrize("dist, fracao", [(0.10, 0.0), (0.2580, 0.0), (0.2590, 0.2590 / 0.861), (0.4305, 0.5),
                                          (0.861, 1.0), (1.20, 1.0)])
def test_fracao_ancorada_da_ponta_reta(dist, fracao):
    """9.4.2.5: a tensão cresce com a distância à ponta, dist/ℓb, e nada antes de ℓb,mín = 0,3·ℓb = 25,8 cm."""
    b = _barra(16.0, 1.0, 5.0, 0.0)
    assert am._fracao_principal(b, 1.0 + dist, lambda phi, face: LB16) == pytest.approx(fracao, abs=0.002)
    com_gancho = _barra(16.0, 1.0, 5.0, 20.0, 20.0)
    assert am._fracao_principal(com_gancho, 1.0 + dist, lambda phi, face: LB16) == 1.0


def test_as_minima_no_apoio_extremo_com_a_ponta_fina():
    """D-2703: P1 com −72 kN·m e P2 com −6 kN·m num vão de 4 m, a zona de cima inteira com Md < 0. A As de cálculo do
    P2 é ~0,3 cm² e 2 ø8 (1,01 cm²) cobrem o momento, mas a As,mín é 0,15 %·20·50 = 1,50 cm² (Tabela 17.3, C25): a
    ponta fina passa a 2 ø10 (1,57 cm²), com gancho."""
    par = am.ParametrosArmacao(bitolas=(8.0,) + BITOLAS, bitolas_flexao=(8.0,) + BITOLAS, negativo_escalonado=True)
    res = _vao(10.0, -72.0, -6.0, 4.0)
    arm = am.armar_viga(res, par)
    assert [(b.qtd, b.phi) for b in _cima(arm) if b.s1 >= 4.10 - 0.025 - 1e-6 and b.gancho_d > 0] == [(2, 10.0)]
    assert 2 * math.pi * 0.8 ** 2 / 4 < 1.50 < 2 * math.pi * 1.0 ** 2 / 4
    assert not [d for d in am.descobertos(arm.barras, res, par) if d[0] == am.SUPERIOR]
