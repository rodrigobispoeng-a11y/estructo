"""P.12e1: consolo de concreto (NBR 9062:2017, 7.3) e almofada de elastômero simples (7.2.1).

Oráculos independentes:
- casos C1 a C8, X, N1 e N2, rodados na referência comercial do projeto em 13/12/2026 (1 tf = 10 kN);
- ABPE, CBPE 2025, trabalho ID_035 (abpe.org.br/trabalhoscbpe2025/trabalhos/ID_035.pdf): b 40, h 65, d 60, a 45 cm,
  Hd = 0,16·Vd, CA-50. Vd = 300 kN: As,v 5,87 e tirante 6,97 cm²; Vd = 900 kN: 20,91 cm²;
- R. L. Silva, TCC, UFPE (repositorio.ufpe.br/bitstream/123456789/44801): consolo 20 × 20, d 17, a/d 0,59, fck 40,
  Vd 48,57 kN: τwd 1,4 e τwu 4,8 MPa; almofada 9 × 16 × 1 cm, σ 2,68 MPa: afundamento 0,14 cm."""
from dataclasses import replace

import pytest

from estructo.concreto import consolo as cs

BASE = cs.DadosConsolo(almofada=None)


def _caso(a, fk, hk, **outros):
    """cm e tf, como nos casos da referência."""
    return cs.calcular(replace(BASE, a=a / 100, fg=fk * 10, fq=0.0, hg=0.0, hq=hk * 10, **outros))


C8 = dict(b=0.30, comprimento=0.30, h_ponta=0.25, h_misula=0.15, cobrimento=0.025, fck=30.0)
# a, Fk, Hk, outros | tipo, τwd, τwu, As,tir, As,mín, tirante, costura, transversal
CASOS = {
    "C1": ((20, 5, 1, {}), ("curto", 0.58, 3.05, 2.91, 2.91, (3, 12.5), 0.51, 2.40, (3, 8.0))),
    "C2": ((20, 30, 6, {}), ("curto", 3.50, 3.04, 9.92, 2.88, (4, 20.0), 3.12, 2.40, (3, 8.0))),
    "C3": ((20, 20, 3, {}), ("curto", 2.33, 3.04, 6.34, 2.88, (2, 20.0), 2.08, 2.40, (3, 8.0))),
    "C4": ((10, 20, 3, {}), ("muito curto", 2.32, 4.34, 5.69, 2.90, (3, 16.0), 2.26, 2.40, (3, 8.0))),
    "C6": ((35, 20, 3, {"comprimento": 0.70}), ("curto", 2.35, 2.42, 9.61, 2.86, (2, 25.0), 3.45, 2.40, (5, 6.3))),
    "C7": ((20, 20, 2, {"fck": 40.0}), ("curto", 2.33, 4.86, 6.34, 4.61, (2, 20.0), 2.08, 2.40, (3, 8.0))),
    "C8": ((15, 15, 2.5, C8), ("muito curto", 2.28, 4.74, 4.28, 2.65, (4, 12.5), 1.68, 1.80, (2, 8.0)))}


@pytest.mark.parametrize("caso", CASOS)
def test_casos_da_referencia(caso):
    (a, fk, hk, outros), (tipo, wd, wu, tir, minimo, barras, cost, transv, estribos) = CASOS[caso]
    r = _caso(a, fk, hk, **outros)
    assert r.tipo == tipo
    assert (r.tau_wd, r.tau_wu) == (pytest.approx(wd, abs=0.0051), pytest.approx(wu, abs=0.0101))
    assert (r.as_tir, r.as_min) == (pytest.approx(tir, abs=0.0051), pytest.approx(minimo, abs=0.0101))
    assert (r.n, r.phi) == barras
    # a costura mínima (0,15 % em 2/3·d) só governa no C1; a calculada é a da referência
    assert r.as_cost == pytest.approx(max(cost, 0.0015 * r.dados.b * 2 / 3 * r.d * 1e4), abs=0.0101)
    assert (2 * r.camadas_cost, r.phi_cost) == (6, 10.0)
    assert r.as_transv == pytest.approx(transv, abs=0.0051)
    assert (r.n_transv, r.phi_transv) == estribos
    assert r.verificacoes[0].ok == (caso != "C2")          # só a biela do C2 não passa


def test_horizontal_minima():
    assert _caso(20, 5, 1).dados.hk == pytest.approx(10.0)
    r = _caso(20, 20, 3)
    assert r.dados.hk == pytest.approx(33.0) and any("33" in a for a in r.avisos)


def test_viga_em_balanco_e_tirante_que_nao_cabe():
    with pytest.raises(ValueError, match="balanço"):
        _caso(50, 20, 3, comprimento=0.70)
    with pytest.raises(ValueError, match="não cabe"):
        _caso(20, 530, 16)                                  # caso X: 168,84 cm² sem alojamento


@pytest.mark.parametrize(("vd", "tirante"), ((300.0, 6.97), (900.0, 20.91)))
def test_tirante_do_cbpe_2025(vd, tirante):
    """d = 60 cm: h 65 com cobrimento 5 − φ/2 (φ = 20 mm)."""
    d = replace(BASE, h_ponta=0.35, h_misula=0.30, comprimento=0.60, a=0.45, cobrimento=0.04, fck=30.0, fg=vd, fq=0.0, hq=0.0,
                hk_min=0.16, gama_f=1.0, gama_n=1.0)
    tipo, util, as_v, as_h, _minimo = cs._tirante(d, 20.0, 500 / 1.15)
    assert (tipo, util) == ("curto", pytest.approx(0.60))
    assert as_v + as_h == pytest.approx(tirante, abs=0.011)
    if vd == 300.0:
        assert as_v == pytest.approx(5.87, abs=0.01)


def test_biela_do_tcc_da_ufpe():
    d = replace(BASE, b=0.20, h_ponta=0.10, h_misula=0.10, comprimento=0.20, a=0.59 * 0.17, cobrimento=0.02375, fck=40.0,
                fg=48.57, fq=0.0, hg=0.0, hq=7.84, gama_f=1.0, gama_n=1.0)
    r = cs.calcular(d)
    assert r.phi == 12.5 and r.d == pytest.approx(0.17)
    assert (r.tau_wd, r.tau_wu) == (pytest.approx(1.4, abs=0.05), pytest.approx(4.8, abs=0.05))


def _valores(r):
    return {v.nome: v for v in r.verificacoes}


N1 = cs.DadosAlmofada(0.25, 0.30, 0.010, 60, 0.0005, 0.0005, 0.003, 0.002, sigma_adm=8.0)


def test_almofada_n1_desliza_e_levanta():
    r = cs.calcular_almofada(N1, 120, 60, 0, 6)
    v = _valores(r)
    assert (r.sigma_g, r.sigma) == (pytest.approx(1.60, abs=0.0051), pytest.approx(2.41, abs=0.0051))
    q = v["Tensão mínima permanente (não deslizar)"]
    assert q.limite == pytest.approx(1.83, abs=0.0051) and not q.ok
    q = v["Rotação sem levantar a borda"]
    assert (q.solicitante, q.limite) == (pytest.approx(6.0), pytest.approx(1.797, abs=0.00051)) and not q.ok
    assert v["Cisalhamento permanente"].solicitante == pytest.approx(1.29, abs=0.0051)
    assert v["Cisalhamento total"].solicitante == pytest.approx(2.53, abs=0.0051)
    assert not r.ok


def test_almofada_n2_passa():
    r = cs.calcular_almofada(replace(N1, theta_g=0.001, theta_q=0.0005), 250, 100, 0, 6)
    v = _valores(r)
    assert (r.sigma_g, r.sigma) == (pytest.approx(3.34, abs=0.0051), pytest.approx(4.69, abs=0.0051))
    q = v["Rotação sem levantar a borda"]
    assert (q.solicitante, q.limite) == (pytest.approx(1.75), pytest.approx(3.569, abs=0.00051))
    assert v["Deslizamento com a carga permanente"].limite == pytest.approx(70.0, abs=0.05)
    assert v["Deslizamento com a carga total"].limite == pytest.approx(80.0, abs=0.05)
    assert v["Cisalhamento permanente"].solicitante == pytest.approx(1.05, abs=0.0051)
    assert v["Cisalhamento total"].solicitante == pytest.approx(1.76, abs=0.0051)
    assert r.ok


def test_afundamento_do_tcc_da_ufpe():
    n = 2.68 * 1000 * 0.09 * 0.16
    r = cs.calcular_almofada(cs.DadosAlmofada(0.09, 0.16, 0.010, 60, 0, 0, 0, 0), n, 0, 0, 0)
    q = _valores(r)["Afundamento"]
    assert (q.solicitante, q.limite) == (pytest.approx(1.4, abs=0.05), pytest.approx(1.5))


def test_almofada_tem_de_caber_no_consolo():
    r = cs.calcular(cs.DadosConsolo())
    assert r.ok and r.almofada is not None
    largo = cs.calcular(cs.DadosConsolo(almofada=cs.DadosAlmofada(b=0.36)))
    assert not _valores(largo)["Almofada: largura"].ok and not largo.ok
    ponta = cs.calcular(cs.DadosConsolo(a=0.28))
    assert not _valores(ponta)["Almofada: até a ponta"].ok


def test_carga_indireta_reduz_a_biela_e_avisa():
    direta, indireta = _caso(20, 20, 3), _caso(20, 20, 3, direta=False)
    assert indireta.tau_wu == pytest.approx(0.85 * direta.tau_wu) and any("suspensão" in a for a in indireta.avisos)


@pytest.mark.parametrize(("campo", "valor", "msg"), (
    ("b", 0.0, "dimensões"), ("a", 0.45, "cair no consolo"), ("fg", -1.0, "reação"), ("concretagem", "X", "concretagem"),
    ("cobrimento", 0.39, "cobrimento"), ("gama_n", 0.9, "γn")))
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        cs.calcular(replace(cs.DadosConsolo(), **{campo: valor}))
