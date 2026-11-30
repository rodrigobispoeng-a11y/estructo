"""Q.5j1: B1 (Blévot) no quadro de armaduras, com a seção do pilar do critério (D-702).

Oráculos:
- IBRACON. *Estruturas de concreto armado*, v. 2. KIMURA et al. (ed.), 1. ed., IBRACON/ABECE, 2023, 14.4.7.1
  «Exemplo numérico A», p. 405–408: 2 estacas Ø 40 a 120 cm, pilar 40 × 40, d = 53,7 cm, fck 30, Fd = 1068,76 kN →
  θ = 47,04°, Zd = 497,56 kN, As = Zd/fyd = 11,4 cm² (fyd = 43,48 kN/cm²);
- 4 estacas e as variantes da seção do pilar: cálculo à mão pelas eq. 14.67, 14.88 e 14.91 do mesmo livro,
  escrito em cada teste.
"""
import math
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos.comparacao import armadura_blevot
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos import criterios as cb

FYD = 500.0 / 1.15 / 10.0          # kN/cm², NBR 6118:2023, 12.4.1


def _bloco(pos, bx=0.40, by=0.40, h=0.637, d=0.40, px=0.0, py=0.0):
    est = tuple(Estaca(f"E{i}", x, y, d, rigidez_axial=2.0e5) for i, (x, y) in enumerate(pos, 1))
    xs, ys = [p[0] for p in pos], [p[1] for p in pos]
    cont = ((min(xs) - 0.4, min(ys) - 0.4), (max(xs) + 0.4, min(ys) - 0.4), (max(xs) + 0.4, max(ys) + 0.4),
            (min(xs) - 0.4, max(ys) + 0.4))
    return Bloco("B", cont, h, est, (PilarNoBloco("P1", px, py, retangulo(bx, by)),), fck=30.0, fyk=500.0)


def _carga(N, **m):
    return Carregamento("ELU", {"P1": Esforcos(N=N, **m)}, com_peso_proprio=False)


def test_exemplo_a_do_ibracon_duas_estacas():
    fd = 1.4 * 1.1 * 694.0                                           # p. 407: 1068,76 kN
    b = _bloco(((-0.60, 0.0), (0.60, 0.0)))
    r = armadura_blevot(b, _carga(fd), d_linha=0.637 - 0.537, fator_2=1.0)   # p. 408 sem o 1,15 da eq. 14.67
    assert r.as_y is None and r.motivo == ""
    assert r.as_x == pytest.approx(497.56 / FYD, abs=0.001)          # Zd impresso / fyd
    assert round(r.as_x, 1) == 11.4                                  # As impresso
    assert any(n.startswith("θ = 47,0°") for n in r.notas)
    assert not any("NÃO ATENDE" in n for n in r.notas)


def test_quatro_estacas_dois_tirantes_por_direcao():
    # eq. 14.91: Zd = Fd/(8d)·(ℓ − ap/2) = 2000/6,4 × (1,2 − 0,2) = 312,5 kN por lado; 2 lados por direção
    b = _bloco(((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)), h=0.90)
    r = armadura_blevot(b, _carga(2000.0), d_linha=0.10)
    assert r.as_x == pytest.approx(2 * 312.5 / FYD)
    assert r.as_y == pytest.approx(2 * 312.5 / FYD)


def test_secao_do_pilar_retangular_quadrado_equivalente_e_nenhuma():
    # pilar 20 × 60 (x × y), 2 estacas em x a 1,20 m, d = 0,60, Fd = 1000 kN; tirante Nd·(2ℓ − ap)/(8d) (equilíbrio,
    # sem o 1,15 da eq. 14.67: fator_2 = 1,0; o 1,15 está em test_blocos_tqs_feq_blevot.py)
    b = _bloco(((-0.60, 0.0), (0.60, 0.0)), bx=0.20, by=0.60, h=0.70)
    zd = lambda ap: 1000.0 * (2 * 1.2 - ap) / (8 * 0.60)
    ret = armadura_blevot(b, _carga(1000.0), d_linha=0.10, secao="retangular", fator_2=1.0)
    qe = armadura_blevot(b, _carga(1000.0), d_linha=0.10, secao="quadrado equivalente", fator_2=1.0)
    nen = armadura_blevot(b, _carga(1000.0), d_linha=0.10, secao="nenhuma", fator_2=1.0)
    assert ret.as_x == pytest.approx(zd(0.20) / FYD)                 # dimensão do pilar na direção do tirante
    assert qe.as_x == pytest.approx(zd(math.sqrt(0.20 * 0.60)) / FYD)   # lado do quadrado de mesma área (0,3464)
    assert nen.as_x == pytest.approx(zd(0.0) / FYD)                  # carga pontual: 1000·2,4/4,8 = 500 kN
    assert nen.as_x > ret.as_x > qe.as_x


def test_momento_usa_a_estaca_mais_carregada():
    # 2 estacas em x a 1,20 m, N = 1000, My = 120 → R = 500 ± 120/1,2 = 600 e 400; Nd = 2·600 = 1200 kN
    b = _bloco(((-0.60, 0.0), (0.60, 0.0)), h=0.70)
    r = armadura_blevot(b, _carga(1000.0, My=120.0), d_linha=0.10, secao="nenhuma", fator_2=1.0)
    assert r.as_x == pytest.approx(1200.0 * 2.4 / (8 * 0.60) / FYD)
    assert any("Rmáx" in n for n in r.notas)


def test_theta_fora_da_faixa_marca_nao_atende():
    # d = 0,30: tg θ = 0,30/(0,60 − 0,10) = 0,6 → θ = 30,96° < 45°
    b = _bloco(((-0.60, 0.0), (0.60, 0.0)), h=0.40)
    r = armadura_blevot(b, _carga(1000.0), d_linha=0.10)
    assert any("fora de 45° a 55°" in n and "NÃO ATENDE" in n for n in r.notas)
    assert r.as_x is not None


def test_fora_do_dominio_tem_motivo():
    cinco = _bloco(((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6), (0.0, 0.0)), h=0.9)
    assert armadura_blevot(cinco, _carga(1000.0)).as_x is None
    assert "2, 3 ou 4" in armadura_blevot(cinco, _carga(1000.0)).motivo
    excentrico = _bloco(((-0.60, 0.0), (0.60, 0.0)), px=0.10)
    assert "centro" in armadura_blevot(excentrico, _carga(1000.0)).motivo
    with pytest.raises(ValueError):
        armadura_blevot(_bloco(((-0.6, 0.0), (0.6, 0.0))), _carga(1.0), secao="circular")


def test_tres_estacas_lado_em_x_e_os_outros_nas_notas():
    # triângulo equilátero de lado 1,20 com um lado paralelo a x; tirante por lado (eq. 14.79 na forma do código, D-701)
    h = 1.2 * math.sqrt(3) / 2
    pos = ((-0.6, -h / 3), (0.6, -h / 3), (0.0, 2 * h / 3))
    b = _bloco(pos, h=0.90)
    r = armadura_blevot(b, _carga(2000.0), d_linha=0.10)
    zd = 2000.0 / (9 * 0.80) * (1.2 - 0.3 * math.sqrt(3) * 0.40)
    assert r.as_x == pytest.approx(zd / FYD)
    assert r.as_y is None
    assert any("fora de x e de y" in n and "(2)" in n for n in r.notas)


def test_criterio_padrao_retangular_como_o_tqs():
    # Q.5k8 (D-702 respondida): o INB padrão do TQS V26 usa a seção «retangular»
    assert cb.parametros().secao_pilar_b1 == "retangular"


def test_retangular_em_pilar_nao_retangular_usa_o_quadrado_equivalente():
    """D-710: pilar em L de 0,60 × 0,60 com abas de 0,20 (A = 0,60·0,20 + 0,40·0,20 = 0,20 m²): o envolvente daria
    ap = 0,60; fica √0,20 = 0,4472 m, como o «quadrado equivalente»."""
    from estructo.fundacoes.blocos.comparacao import _lado_pilar
    b = _bloco(((-0.60, 0.0), (0.60, 0.0)))
    em_l = ((-0.3, -0.3), (0.3, -0.3), (0.3, -0.1), (-0.1, -0.1), (-0.1, 0.3), (-0.3, 0.3))
    b = replace(b, pilares=(PilarNoBloco("P1", 0.0, 0.0, em_l),))
    ax, ay, a = _lado_pilar(b, "retangular")
    assert a == pytest.approx(0.20)
    assert ax == pytest.approx(math.sqrt(0.20)) and ay == pytest.approx(math.sqrt(0.20))
    assert _lado_pilar(_bloco(((-0.60, 0.0), (0.60, 0.0)), bx=0.5, by=0.3), "retangular")[:2] == pytest.approx((0.5, 0.3))
