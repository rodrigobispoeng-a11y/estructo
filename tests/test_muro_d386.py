"""P.4e3c2: recomendações da D-386 adotadas no detalhe do muro (fora do modo do MuroCalc).

Oráculo à mão no exemplo `lint` do P.6c3 (H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70; c = 3 cm; aterro Ø16
c/12,5, face livre Ø8 c/20, U de baixo Ø16 c/15, de cima Ø12,5 c/10, distribuição Ø8 c/15, dente Ø10 c/15, 10 m).
Raios pelo eixo r = D/2 + Ø/2 (Tab. 9.1: 5Ø; Tab. 9.2 no estribo: 3Ø): Ø16 0,048; Ø12,5 0,0375; Ø8 0,024; Ø10 0,020.
a_h = máx(2 cm; Ø; 1,2·19 mm) = 0,0228 (NBR 6118:2023 18.3.2.2). Folga de 1 mm além da tangência com os arcos.
"""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.colisao import colocacao as co
from tests.test_colisao_muro import _acusados
from tests.test_muro_p6c3 import _dados


def _novo(**k):
    return _dados(compativel_murocalc=False, **k)


def _pos(d, L=10.0):
    return {p.papel: p for p in am.detalhar_trecho(d, L).posicoes}


def test_distribuicao_fora_das_dobras():
    p = _pos(_novo())
    # fuste: dobra do aterro y = 4,45 − 0,03 − 0,008 = 4,412, arco de 4,364 para cima; dobra da face livre (item 2) em
    # 4,412 − 0,012 − 0,0228 = 4,3772, arco de 4,3532; linha de cima em 4,3532 − 0,001 = 4,3522;
    # ⌊(4,3522 − 0,25)/0,15⌋ + 1 = 28 linhas
    ys = [y for _x, y in p["dist_fuste_livre"].linhas]
    assert ys[0] == pytest.approx(4.3522) and len(ys) == 28
    # base: depois das dobras dos U, máx(0,0625; 0,03 + 0,008 + 0,048; 0,03 + 0,016 + 0,00625 + 0,0375) + 0,001 =
    # 0,09075; ⌊(2,80 − 0,1815)/0,15⌋ + 1 = 18
    xs = [x for x, _y in p["dist_base_inferior"].linhas]
    assert xs[0] == pytest.approx(0.09075) and xs[17] == pytest.approx(0.09075 + 17 * 0.15)
    # ferro de amarração na quina (regra do Eng. Rodrigo de 16/11/2026): a 18.ª linha fica em 2,64075, antes da quina
    # simétrica em B − x0 = 2,80 − 0,09075 = 2,70925; entra mais uma linha ali, nas duas faces (19 por face)
    assert len(xs) == 19 and xs[-1] == pytest.approx(2.70925)
    assert [x for x, _y in p["dist_base_superior"].linhas] == pytest.approx(xs)
    # dente: acima das dobras do fundo do estribo, −0,40 + 0,03 + 0,005 + 0,015 + 0,005 + 0,001 = −0,344;
    # ⌊(−0,034 + 0,344)/0,15⌋ + 1 = 3 por face
    yd = sorted({y for _x, y in p["dist_dente"].linhas})
    assert yd[0] == pytest.approx(-0.344) and len(yd) == 3


def test_dobra_do_topo_da_face_livre_para_antes_da_do_aterro():
    n3 = _pos(_novo())["fuste_livre"]
    # ponta no início do arco da dobra do aterro: 0,912 − 0,048 = 0,864; a dobra a_h abaixo: 4,3772
    assert n3.perfil[0] == pytest.approx([0.864, 4.3772])
    assert n3.perfil[1] == pytest.approx([0.734, 4.3772])


def test_cobrimento_na_normal_da_face_inclinada():
    """Fuste trapezoidal (t topo 0,20): inclinação 0,05/4,20; recuo horizontal (c + Ø/2)·√(1 + i²)."""
    k = math.hypot(1.0, 0.05 / 4.20)
    n1 = _pos(_novo(espessura_topo=0.20))["fuste_terra_longa"]
    assert n1.perfil[-1] == pytest.approx([0.95 - 0.038 * k, 0.25])
    assert _pos(_dados(espessura_topo=0.20))["fuste_terra_longa"].perfil[-1] == pytest.approx([0.912, 0.25])


@pytest.mark.parametrize("papel,s2,n,presas,nome", [("fuste_terra_longa", 0.10, 99, 33, "face do aterro"),
                                                     ("fuste_livre", 0.20, 50, 16, "face livre")])
def test_verticais_no_meio_passo_do_u_de_cima(papel, s2, n, presas, nome):
    """D-387: U de cima c/10 a partir de 0,03625; verticais em 0,03625 + 0,05 = 0,08625 + k·s'. Aterro c/12,5 → s' =
    0,10·⌊1,25⌋ = 0,10, n = ⌊(10 − 0,038 − 0,08625)/0,10⌋ + 1 = 99; face livre c/20 → s' = 0,20, n = ⌊(9,966 −
    0,08625)/0,20⌋ + 1 = 50. Nenhuma no plano do U de cima (a 5 cm dele). U de baixo c/15 a partir de 0,038: zona
    √((22,8 + 16)² − 24²) + 16 = 46,49 mm (Ø16) e √((22,8 + 12)² − 20²) + 8 = 36,48 mm (Ø8); módulo 0,30 as verticais
    caem em 0,08625, 0,18625 e 0,28625 e o U em 0,038 e 0,188: só a de 0,18625 (a 1,75 mm) fica presa, uma em três:
    33 de 99 e 16 de 50."""
    det = am.detalhar_trecho(_novo(), 10.0)
    p = next(x for x in det.posicoes if x.papel == papel)
    assert (p.espacamento, p.quantidade) == (pytest.approx(s2), n)
    assert p.estacoes[0] == pytest.approx(0.08625) and all(abs((b - a) - s2) < 1e-9 for a, b in zip(p.estacoes, p.estacoes[1:]))
    sup = [0.03625 + 0.10 * k for k in range(100)]
    assert all(min(abs(t - o) for o in sup) >= 0.05 - 1e-9 for t in p.estacoes)
    assert any(f"fuste {nome}: {presas} estação" in a for a in det.avisos)


def test_no_3d_sobram_so_os_pes_paralelos_ao_u_de_baixo():
    """Com as regras adotadas, o detector só acusa o pé das esperas paralelo ao U de baixo nas estações avisadas (C2,
    folga livre menor que a_h); nenhuma interpenetração."""
    assert _acusados(co.do_documento(md.documento(_novo(), 0))) == {("C2", ("N2", "N5")), ("C2", ("N4", "N5"))}


def test_modo_murocalc_gravado_so_quando_ligado():
    assert "compativel_murocalc" not in am.para_dict(_novo())
    dd = am.para_dict(_dados())
    assert dd["compativel_murocalc"] is True and am.de_dict(dd).compativel_murocalc is True
    assert am.de_dict(am.para_dict(_novo())).compativel_murocalc is False
    assert replace(_dados(), compativel_murocalc=False) == _novo()


def _arranjo(d, **k):
    from estructo.modelo import muros as mu
    troca = {c: mu.BarrasMuro(phi, s) for c, (phi, s) in k.items()}
    return replace(d, arranjo=replace(d.arranjo, **troca))


def test_trecho_curto_nao_perde_barra():
    """L = 0,50, face livre c/20: c/s dá ⌊(0,50 − 0,068)/0,20⌋ + 1 = 3. Grade do U de cima com s' = 0,20 a partir de
    0,08625: ⌊(0,466 − 0,08625)/0,20⌋ + 1 = 2 < 3; o próximo candidato, s' = 0,10: ⌊0,37975/0,10⌋ + 1 = 4."""
    p = _pos(_novo(), 0.50)["fuste_livre"]
    assert (p.quantidade, p.espacamento) == (4, pytest.approx(0.10)) and p.estacoes[0] == pytest.approx(0.08625)


def test_quantidade_nunca_abaixo_da_do_c_s():
    """Varredura de L de 0,20 a 6,00 m (passo de 1 cm), face livre c/20 e aterro c/12,5 com U de cima c/10."""
    d = _novo()
    for cm in range(20, 601):
        L = cm / 100
        pos = _pos(d, L)
        for papel, phi, s in (("fuste_livre", 0.008, 0.20), ("fuste_terra_longa", 0.016, 0.125)):
            n0 = math.floor((L - 2 * (0.03 + phi / 2)) / s + 1e-9) + 1
            q = pos[papel].quantidade + (pos["fuste_terra_curta"].quantidade if "fuste_terra_curta" in pos
                                         and papel == "fuste_terra_longa" else 0)
            assert q >= n0, (L, papel)


def test_u_de_cima_mais_espacado_que_a_vertical():
    """s_U > s. (a) U c/15, face livre c/10: múltiplos não cabem; s_U/3 = 0,05 (m ímpar; ≥ s/2), t0 = 0,03625 + 0,075 −
    0,05 = 0,06125, ⌊(9,966 − 0,06125)/0,05⌋ + 1 = 199 ≥ 100; as estações a 0,025 + 0,05·j − 0,15·k (múltiplo ímpar de
    2,5 cm) do U, nunca no plano. (b) U c/20, aterro c/12,5: s_U/3 = 6,67 cm não sai no rótulo e s_U/5 = 4 cm passa do
    dobro do aço: fica o c/12,5 do dimensionamento, com aviso."""
    d = _arranjo(_novo(), base_superior=(12.5, 0.15), fuste_livre=(8.0, 0.10))
    det = am.detalhar_trecho(d, 10.0)
    p = next(x for x in det.posicoes if x.papel == "fuste_livre")
    assert (p.quantidade, p.espacamento) == (199, pytest.approx(0.05)) and p.estacoes[0] == pytest.approx(0.06125)
    sup = [0.03625 + 0.15 * k for k in range(67)]
    assert all(min(abs(t - o) for o in sup) >= 0.025 - 1e-9 for t in p.estacoes)
    assert p.rotulo.startswith("199 N") and "C/5 " in p.rotulo
    d = _arranjo(_novo(), base_superior=(12.5, 0.20))
    det = am.detalhar_trecho(d, 10.0)
    p = next(x for x in det.posicoes if x.papel == "fuste_terra_longa")
    assert (p.quantidade, p.espacamento, p.estacoes[0]) == (80, 0.125, pytest.approx(0.038))
    assert any(a.startswith("fuste face do aterro: sem espaçamento compatível") for a in det.avisos)
