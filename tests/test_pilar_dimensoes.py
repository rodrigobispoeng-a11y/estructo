"""U.10d — dimensões mínimas e γn (13.2.3, Tabela 13.1) e λ ≤ 200 (15.8.1 com a Emenda 1:2026).

Oráculos à mão: γn = 1,95 − 0,05·b (b em cm) entre 14 e 19 cm (Tabela 13.1: 18 → 1,05; 17 → 1,10; 14 → 1,25),
1 a partir de 19 cm; área mínima 360 cm². λ = ℓe·√12/h; 0,10·fcd·Ac = 0,10·21 428,6·0,10 = 214,3 kN.
"""
import pytest

from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.dimensoes import DimensaoInsuficiente, gama_n, verificar_dimensoes
from estructo.pilares.secoes_lance import EsbeltezExcessiva


def test_gama_n_da_tabela_13_1():
    for b_cm, g in ((19, 1.0), (25, 1.0), (18, 1.05), (17, 1.10), (16, 1.15), (15, 1.20), (14, 1.25), (15.5, 1.175)):
        assert gama_n(b_cm / 100) == pytest.approx(g, abs=1e-12)
    with pytest.raises(DimensaoInsuficiente, match="13.2.3"):
        gama_n(0.139)
    with pytest.raises(DimensaoInsuficiente, match="360"):
        verificar_dimensoes(0.14, 0.14 * 0.25)                    # 350 cm²
    d = verificar_dimensoes(0.15, 0.15 * 0.24)                    # 360 cm²: aceita, γn = 1,20
    assert d.gama_n == pytest.approx(1.20) and "1,200" in d.porque


def test_calculadora_majora_os_esforcos_finais_por_gama_n():
    """15 × 40 (600 cm²): γn = 1,20. Seções do lance com N = 1,20·600 = 720 kN e as cortantes 1,20·Vy."""
    base = {"b": 0.15, "h": 0.40, "comprimento": 3.0, "le_x": 2.0, "le_y": 2.0, "n": 600.0, "mx_topo": -5.0,
            "my_topo": 5.0, "mx_base": 5.0, "my_base": 5.0, "vx": 10.0, "vy": 50.0}
    r = calcular(DadosPilar(**base))
    assert r.dimensoes.gama_n == pytest.approx(1.20)
    assert {round(v.secao.n, 9) for v in r.escolha.resultado.verificadas} == {720.0}
    assert r.cortante_y.vsd == pytest.approx(60.0) and r.cortante_x.vsd == pytest.approx(12.0)
    assert r.transversal.combinacoes[0].cortante_y.vsd == pytest.approx(60.0)
    # momentos finais majorados: o topo (a) tem Md = 1,20 × o do lance sem γn (curvatura, λ baixo: 1ª ordem ou mínimo)
    assert any("γn" in v.secao.porque for v in r.escolha.resultado.verificadas)
    with pytest.raises(DimensaoInsuficiente):
        calcular(DadosPilar(**{**base, "b": 0.13}))


def test_esbeltez_acima_de_200_recusada():
    """20 × 50 com ℓe,y = 12 m: λy = 12·√12/0,20 = 207,8 > 200 e Nd = 600 ≥ 214,3 kN: recusado (15.8.1)."""
    with pytest.raises(EsbeltezExcessiva, match="15.8.1"):
        calcular(DadosPilar(b=0.20, h=0.50, comprimento=12.0, le_x=2.0, le_y=12.0, n=600.0))


def test_gama_n_envoltoria_das_duas_leituras():
    """D-300: com γn as seções verificadas trazem (a) as do lance sem γn com N e Md,tot × γn e (b) as do lance
    calculado com a entrada × γn. No N-M-1/r a (b) governa, e o arranjo escolhido passa nas duas."""
    from dataclasses import replace

    from estructo.pilares.arranjos import menor_arranjo
    from estructo.pilares.calculadora import lance_e_esforcos
    from estructo.pilares.obliqua import METODO_NM1R
    from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao

    d = DadosPilar(b=0.15, h=0.40, comprimento=3.0, le_x=3.0, le_y=3.0, n=600.0, my_topo=10.0, my_base=10.0)
    lance, esf = lance_e_esforcos(d)
    esc = menor_arranjo(lance, esf, 0.0, metodo=METODO_NM1R, gama_n=1.2)
    la = replace(lance, secao=esc.secao)
    ver = [(round(v.secao.n, 6), round(v.secao.mx, 6), round(v.secao.my, 6)) for v in esc.resultado.verificadas]
    sa, _ = analisar_lance_pilar_padrao(la, esf, 0.0, metodo=METODO_NM1R, verificar=False)
    for s in sa:                                                  # (a): finais × 1,2
        assert (round(1.2 * s.n, 6), round(1.2 * s.mx, 6), round(1.2 * s.my, 6)) in ver
    entrada = [replace(e, N=1.2 * e.N, Mx=1.2 * e.Mx, My=1.2 * e.My) for e in esf]
    sb, _ = analisar_lance_pilar_padrao(la, entrada, 0.0, metodo=METODO_NM1R, verificar=False)
    for s in sb:                                                  # (b): entrada × 1,2
        assert (round(s.n, 6), round(s.mx, 6), round(s.my, 6)) in ver
    assert esc.resultado.governante().aproveitamento <= 1.0 + 1e-9
    assert max(abs(s.my) for s in sb) > 1.2 * max(abs(s.my) for s in sa)   # aqui a (b) governa


def test_nm1r_sem_typeerror_quando_a_curva_comeca_fora():
    """Defeito anterior achado pelo revisor (acoplado_nm1r com G(0) fora da curva): agora dá resultado ou recusa."""
    from estructo.pilares.arranjos import SemArranjo

    try:
        calcular(DadosPilar(b=0.15, h=0.40, comprimento=3.0, le_x=3.0, le_y=3.0, n=900.0, my_topo=30.0,
                            my_base=30.0, metodo="nm1r"))
    except SemArranjo:
        pass
