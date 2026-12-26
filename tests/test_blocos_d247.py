"""D-247 (recomendações a e b do `docs/blocos/ESTUDO-D-247.md`, aprovadas pelo Eng. Rodrigo em 13/11/2026 com padrões
provisórios até a rodada de testes): estaca sob o pilar com carga direta e altura automática pelo ângulo das bielas.

Oráculos: cálculo à mão em cada teste (Nökkentved, simetria, geometria das bielas).
"""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.modelo import blocos as bl

CANTOS = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
CONTORNO = ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95))


def _bloco(h, estacas, b=0.30, hp=0.30):
    return Bloco("B", CONTORNO, h, tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(b, hp)),), embutimento=0.05)


def _calc(bloco, **esf):
    return bt.calcular(bloco, Carregamento("ELU", {"P1": Esforcos(**esf)}, com_peso_proprio=False))


def _chegam(res, estaca):
    """Barras que chegam ao nó da estaca e a componente vertical de cada uma (kN, compressão > 0)."""
    m = res.modelo
    j = next(k for k, n in enumerate(m.nos) if n.id == estaca)
    out = []
    for r in res.barras:
        if j not in (r.barra.i, r.barra.j):
            continue
        a, b = m.nos[r.barra.i].xyz, m.nos[r.barra.j].xyz
        out.append((r, -r.forca * abs(a[2] - b[2]) / r.comprimento))
    return out


# ------------------------------------------------------------------------------- (a) estaca sob o pilar (C2)
def test_estaca_sob_o_pilar_recebe_a_carga_direta_dos_quatro_quartos():
    """5 estacas iguais (4 nos cantos e 1 no centro, sob o pilar 30 × 30), só N = 1000 kN.
    À mão: Nökkentved com Σx = Σy = 0 → cada estaca leva 1000/5 = 200 kN; pela simetria dupla, os quatro quartos do
    pilar entregam partes iguais à estaca central: 200/4 = 50 kN cada, todas comprimidas."""
    res = _calc(_bloco(0.80, CANTOS + [(0.0, 0.0)]), N=1000.0)
    assert res.residuo == pytest.approx(0.0, abs=1e-6)
    diretas = [(r, v) for r, v in _chegam(res, "E5") if r.barra.tipo == "biela"]
    assert len(diretas) == 4
    assert all(r.forca < 0 for r, _ in diretas)
    assert sorted(v for _, v in diretas) == pytest.approx([50.0] * 4, abs=0.05)
    assert any("E5 sob o pilar P1: carga direta de 4 nó(s)" in a for a in res.modelo.avisos)


@pytest.mark.parametrize("h", [0.75, 0.80, 1.00])
def test_bloco_de_5_estacas_com_momento_agora_fecha(h):
    """Caso que falhava em toda altura (D-247): My = 50 kN·m. À mão, a estaca central (x = 0) não recebe parcela do
    momento: R5 = 1000/5 + 50·0/Σx² = 200 kN, e tudo o que chega a ela é a carga direta do pilar. Alturas a partir da
    proposta pelo ângulo das bielas (0,75 m, teste abaixo); com 0,60 m o bloco ainda cai no caso do bloco baixo (as
    bielas cruzadas até as estacas de canto saem da faixa) e continua recusado, como manda a recomendação (c)."""
    res = _calc(_bloco(h, CANTOS + [(0.0, 0.0)]), N=1000.0, My=50.0)
    assert res.residuo == pytest.approx(0.0, abs=1e-6)
    chegam = _chegam(res, "E5")
    # os tirantes inferiores até a estaca são horizontais (componente vertical nula); a carga vertical vem só das bielas
    assert all(r.forca <= 1e-6 for r, _ in chegam if r.barra.tipo == "biela")
    assert all(v == pytest.approx(0.0, abs=1e-9) for r, v in chegam if r.barra.tipo != "biela")
    assert sum(v for _, v in chegam) == pytest.approx(200.0, abs=0.05)


def test_estaca_sem_pilar_em_cima_continua_pela_regra_antiga():
    """Bloco de 4 estacas sem estaca sob o pilar: nenhuma carga direta (a mudança só vale com tg θ > 2)."""
    res = _calc(_bloco(0.80, CANTOS), N=1000.0)
    assert not any("carga direta" in a for a in res.modelo.avisos)


# ------------------------------------------------------------------------------- (b) altura pelo ângulo (A3)
def test_altura_pelas_bielas_a_mao():
    """4 estacas a ±0,60, pilar 30 × 30, d' = 0,0625, β = 0,85.
    Nós nos centroides dos quartos (±0,075; ±0,075); D_max = (0,60 + 0,075)·√2 = 0,954594.
    tg 0,57: h = 0,0625 + 0,57·0,954594/0,85 = 0,0625 + 0,640140 = 0,702640.
    tg 1 (45°): h = 0,0625 + 0,954594/0,85 = 0,0625 + 1,123052 = 1,185552."""
    est = [Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(CANTOS, 1)]
    sec = [retangulo(0.30, 0.30)]
    assert 0.675 * math.sqrt(2) == pytest.approx(0.954594, abs=1e-6)
    assert bl.altura_bielas(est, sec, 0.0625, 0.85, 0.57) == pytest.approx(0.702640, abs=1e-6)
    assert bl.altura_bielas(est, sec, 0.0625, 0.85, 1.0) == pytest.approx(1.185552, abs=1e-6)
    # proposta: máx(D-211 = 0,55 [(1,90 − 0,30)/3 = 0,533 → 0,55]; 0,7026) → 0,75 m; com 45° → 1,20 m
    assert bl.altura_automatica(est, sec, list(CONTORNO), 0.0625, 0.85, 0.57) == pytest.approx(0.75)
    assert bl.altura_automatica(est, sec, list(CONTORNO), 0.0625, 0.85, 1.0) == pytest.approx(1.20)


def test_altura_pelas_bielas_ignora_a_estaca_sob_o_pilar():
    """A estaca central (eixo dentro da seção) recebe a carga direta e não entra em D_max: o mesmo 0,702640."""
    est = [Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(CANTOS + [(0.0, 0.0)], 1)]
    assert bl.altura_bielas(est, [retangulo(0.30, 0.30)], 0.0625, 0.85, 0.57) == pytest.approx(0.702640, abs=1e-6)


def test_bloco_baixo_da_d247_fecha_na_altura_proposta():
    """Pilar 20 × 80 (y) com Mx = 50 kN·m: recusado com h = 0,60 (D-247). À mão, nós em (±0,05; ±0,20);
    D_max = √(0,65² + 0,80²) = 1,030776; h = 0,0625 + 0,57·1,030776/0,85 = 0,753726 → 0,80 m, e aí a treliça fecha."""
    with pytest.raises(ForaDoDominio):
        _calc(_bloco(0.60, CANTOS, 0.20, 0.80), N=1000.0, Mx=50.0)
    est = [Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(CANTOS, 1)]
    sec = [retangulo(0.20, 0.80)]
    assert bl.altura_bielas(est, sec, 0.0625, 0.85, 0.57) == pytest.approx(0.753726, abs=1e-6)
    h = bl.altura_automatica(est, sec, list(CONTORNO), 0.0625, 0.85, 0.57)
    assert h == pytest.approx(0.80)
    assert _calc(_bloco(h, CANTOS, 0.20, 0.80), N=1000.0, Mx=50.0).residuo == pytest.approx(0.0, abs=1e-6)


def test_dois_pilares_cada_um_alcanca_as_estacas_do_seu_lado():
    """Hipótese provisória (A4 do estudo): dois pilares 30 × 30 em x = ±0,90 e 6 estacas (x = −1,8; 0; 1,8 e
    y = ±0,6). Cada pilar só precisa alcançar as estacas mais perto dele; as do meio (x = 0) ficam à mesma distância e
    contam para os dois. À mão, pilar da direita, nós em (0,825 ou 0,975; ±0,075): o par mais longe é de (0,975; −0,075)
    até (0; 0,6) ou de (0,825; −0,075) até (1,8; 0,6), ambos √(0,975² + 0,675²) = 1,185854 (o da esquerda é o espelho).
    h = 0,0625 + 0,57·1,185854/0,85 = 0,857720. Pela A3 pura (todas as estacas), o nó (0,825; −0,075) até (−1,8; 0,6)
    daria √(2,625² + 0,675²) = 2,710 e h ≈ 1,88 m."""
    est = [Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(
        [(-1.8, -0.6), (0.0, -0.6), (1.8, -0.6), (-1.8, 0.6), (0.0, 0.6), (1.8, 0.6)], 1)]
    sec = [[(x - 0.9, y) for x, y in retangulo(0.30, 0.30)], [(x + 0.9, y) for x, y in retangulo(0.30, 0.30)]]
    assert math.hypot(0.975, 0.675) == pytest.approx(1.185854, abs=1e-6)
    assert bl.altura_bielas(est, sec, 0.0625, 0.85, 0.57) == pytest.approx(0.857720, abs=1e-6)


def test_secao_sem_direcao_principal_usa_os_eixos_do_bloco():
    """Quadrado no centro ou deslocado, e polígono regular de 8 lados: ixx = iyy e ixy = 0, eixo 0° (antes o
    arredondamento dava 45° para o quadrado 30 × 30 na origem e 0° para o mesmo quadrado deslocado). Retângulo 20 × 80
    em y: eixo maior em y, 90°."""
    from estructo.fundacoes.blocos.geometria import eixos_principais
    assert eixos_principais(retangulo(0.30, 0.30))[1] == 0.0
    assert eixos_principais([(x + 0.9, y - 0.3) for x, y in retangulo(0.30, 0.30)])[1] == 0.0
    octo = [(0.2 * math.cos(k * math.pi / 4), 0.2 * math.sin(k * math.pi / 4)) for k in range(8)]
    assert eixos_principais(octo)[1] == 0.0
    assert abs(eixos_principais(retangulo(0.20, 0.80))[1]) == pytest.approx(math.pi / 2)


def test_alvo_da_altura_nunca_abaixo_do_tg_minimo_da_trelica():
    """Com tg θ mínimo 0,8 nos critérios e alvo 0,57, a altura proposta usa 0,8. À mão (pilar 30 × 30, estacas a
    ±0,60 m, d' = 0,0625): h = 0,0625 + 0,8·0,954594/0,85 = 0,960936 → 1,00 m."""
    from dataclasses import replace

    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.fundacoes.blocos.criterios import parametros
    from tests.test_bloco_q2b2 import _caso
    proj, ed, fund = _caso([(5.0, 2.0)], 0.30, 0.30)
    crit = replace(parametros(), tg_min=0.8, espacamento_min_d=3.0)
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.40, criterios=crit)
    assert sorted({abs(e.x) for e in b.estacas}) == pytest.approx([0.60])
    assert b.altura == pytest.approx(1.00)
