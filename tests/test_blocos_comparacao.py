"""Q.3f: quadro comparativo das reações e convergência de malha (`fundacoes.blocos.comparacao`).

Tolerâncias aprovadas pelo Eng. Rodrigo em 14/11/2026: 1 % na convergência; 5 % e 10 % nos avisos de diferença.
Oráculos: Richardson à mão em funções de erro conhecido; viga sobre três molas (Q.3c) que não depende da malha.
"""
from types import SimpleNamespace

import pytest

from estructo.fundacoes.blocos import calculo as cl
from estructo.fundacoes.blocos import central as ce
from estructo.fundacoes.blocos import comparacao as cmp
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

K = 2.0e5
QUATRO = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
QUADRADO = [(-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)]


def _bloco(estacas, contorno, h=0.80, pilar=(0.0, 0.0, 0.30, 0.30), k=K):
    x, y, b, hp = pilar
    return Bloco("B", tuple(contorno), h, tuple(Estaca(f"E{i}", ex, ey, 0.40, rigidez_axial=k)
                                               for i, (ex, ey) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", x, y, retangulo(b, hp)),), embutimento=0.05)


def _carga(**esf):
    return Carregamento("C", {"P1": Esforcos(**esf)}, com_peso_proprio=False)


def _falso(f):
    """Método com reação conhecida em função do passo: R(passo) = f(passo) numa estaca só."""
    return lambda bloco, carga, passo, **kw: SimpleNamespace(
        reacoes=SimpleNamespace(estacas=(SimpleNamespace(normal=f(passo)),)))


def test_richardson_de_segunda_ordem_converge():
    """R = 100 + 8·s², h = 0,80 → s = 0,4, 0,2, 0,1: 101,28; 100,32; 100,08. d₁ = 0,96, d₂ = 0,24, p = log₂ 4 = 2;
    R∞ = 100,08 + (100,08 − 100,32)/(2² − 1) = 100,08 − 0,08 = 100,00. Variação 0,24/101,28 = 0,24 % ≤ 1 %: convergiu."""
    b = _bloco(QUATRO, QUADRADO)
    c = cmp.convergencia(_falso(lambda s: 100 + 8 * s * s), "R3", b, _carga(N=1.0))
    assert c.passos == pytest.approx((0.4, 0.2, 0.1))
    assert c.ordem == pytest.approx(2.0) and c.extrapolada[0] == pytest.approx(100.0)
    assert c.variacao == pytest.approx(0.24 / 101.28) and c.convergiu


def test_richardson_de_primeira_ordem_sem_convergir():
    """R = 100 + 50·s: 120, 110, 105; p = log₂(10/5) = 1; R∞ = 105 + (105 − 110)/1 = 100; variação 5/120 = 4,2 % > 1 %."""
    c = cmp.convergencia(_falso(lambda s: 100 + 50 * s), "R4", _bloco(QUATRO, QUADRADO), _carga(N=1.0))
    assert c.ordem == pytest.approx(1.0) and c.extrapolada[0] == pytest.approx(100.0)
    assert c.variacao == pytest.approx(5 / 120) and not c.convergiu


def test_grelha_sem_variacao_com_a_malha():
    """Viga sobre três molas do Q.3c (R = 1000/3,186335 = 313,840 kN), pilar 0,10 × 0,10: com passos 0,4, 0,2 e 0,1
    nenhum nó novo cai na seção, a viga de Euler-Bernoulli com carga nodal é exata nas três malhas: sem ordem, sem
    extrapolação, convergida."""
    from estructo.fundacoes.blocos import grelha as gr
    b = _bloco([(-1.2, 0.0), (0.0, 0.0), (1.2, 0.0)], [(-1.6, -0.3), (1.6, -0.3), (1.6, 0.3), (-1.6, 0.3)],
               pilar=(0.0, 0.0, 0.10, 0.10))
    c = cmp.convergencia(gr.calcular, "R3", b, _carga(N=1000.0))
    assert c.ordem is None and c.convergiu and c.variacao < 1e-9
    assert c.extrapolada == pytest.approx((313.840, 372.320, 313.840), abs=2e-3)


def _cinco(k):
    return _bloco(QUATRO + [(0.0, 0.0)], QUADRADO, pilar=(0.0, 0.0, 0.50, 0.50), k=k)


def test_avisos_pela_faixa_de_diferenca_no_bloco_rigido():
    """Bloco de 5 estacas, h = 0,80 (rígido pela D-211: estaca do canto ao canto do pilar 0,50 × 0,50,
    c = √(0,35² + 0,35²) = 0,495 → 2c/3 = 0,33; (1,9 − 0,5)/3 = 0,467; arredondado 0,50 ≤ 0,80). Quanto mais rígidas as estacas, mais a estaca central puxa carga na grelha e na placa. A
    classificação do aviso segue as faixas aprovadas: ≤ 5 % nada, 5–10 % redistribuição, > 10 % flexível."""
    faixas = set()
    for k in (2e5, 1e6, 5e6):
        q = cmp.quadro(_cinco(k), _carga(N=2000.0))
        faixas |= {0 if d <= 0.05 else 1 if d <= 0.10 else 2 for d in q.diferencas.values()}
        assert q.rigido and set(q.diferencas) == {"R3", "R4"}
        assert all(c.convergiu for c in q.convergencia.values())
        for nome, d in q.diferencas.items():
            textos = [a for a in q.avisos if a.startswith(nome)]
            if d <= 0.05:
                assert textos == []
            elif d <= 0.10:
                assert len(textos) == 1 and "redistribuição" in textos[0]
            else:
                assert len(textos) == 1 and "flexível" in textos[0]
    assert faixas == {0, 1, 2}                                # as três faixas são exercitadas
    assert q.colunas["R1"] is not None and q.colunas["R2"] == pytest.approx(q.colunas["R1"], rel=1e-9)


def test_bloco_flexivel_nao_recebe_aviso_de_diferenca():
    """h = 0,40 no mesmo bloco: 0,40 < 0,50 (D-211), flexível. A diferença existe, mas não vira aviso: o R2 é que não
    vale (o quadro só compara)."""
    b = _bloco(QUATRO + [(0.0, 0.0)], QUADRADO, h=0.40, pilar=(0.0, 0.0, 0.50, 0.50), k=5e6)
    q = cmp.quadro(b, _carga(N=2000.0))
    assert not q.rigido and q.diferencas["R3"] > 0.10
    assert not any("difere" in a for a in q.avisos)


def test_sem_rigidez_das_estacas_as_colunas_ficam_vazias_com_o_motivo():
    q = cmp.quadro(_bloco(QUATRO, QUADRADO, k=None), _carga(N=1000.0))
    assert q.colunas["R3"] is None and "rigidez axial" in q.motivos["R3"]
    assert q.colunas["R4"] is None and q.colunas["R2"] is not None and q.avisos == ()


def test_central_blo_15():
    """No cálculo completo, o quadro entra por combinação ELU (só com a rigidez das estacas informada) e o pior caso
    vai à Central como aviso BLO-15, com vírgula decimal."""
    comb = [Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False), False)]
    r = cl.calcular_bloco(_cinco(5e6), comb)
    assert r.combinacoes[0].comparacao is not None
    a = [x for x in ce.avisos_de_bloco("B1 (Fundação)", "id", "pav", (0.0, 0.0), r) if x.codigo == "BLO-15"]
    assert len(a) == 1 and "flexível" in a[0].mensagem and "combinação U1" in a[0].mensagem
    assert "%" in a[0].mensagem and "." not in a[0].mensagem.split("em ")[1].split(" %")[0]
    assert cl.calcular_bloco(_bloco(QUATRO, QUADRADO, k=None), comb).combinacoes[0].comparacao is None
