"""P.6c3 (D-158, opção A): posições do muro em L pelas regras do MuroCalc a partir da geometria e do arranjo.

Oráculo: o exemplo `lint` do MuroCalc (Domingues, 1997, item 4.1: H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70;
dente 0,25 × 0,40 em x = 2,55; fck 20, CA-50, cobrimentos 3 cm; Ø16 c/12,5 no aterro, Ø8 c/20 na face livre, Ø16 c/15
na base inferior, Ø12,5 c/10 na superior, Ø8 c/15 de distribuição, Ø10 c/15 no dente), trecho de 10 m, contas à mão
abaixo. Comprimento pelo eixo: cada reto (entre as tangentes T = r·tan(θ/2)) para cima em cm, mais os arcos r·θ, o total
para cima em cm; r = D/2 + Ø/2, D = 5Ø (Tab. 9.1, CA-50, Ø < 20) e 3Ø no estribo (Tab. 9.2, Ø ≤ 10).

Aderência (NBR 6118:2023, 9.3.2.1 e 9.4.2.4), fck 20: fctm = 0,3·20^(2/3) = 2,2104; fctd = 0,7·2,2104/1,4 = 1,1052;
fbd = 2,25·1,1052 = 2,4867 MPa; fyd = 434,78 MPa; ℓb(Ø16) = 4·434,78/2,4867 = 699,4 mm; ℓb(Ø8) = 349,7 mm; ℓb(Ø10) =
437,1 mm. Sem esforços, As,calc/As,ef = 1; traspasse ℓ0t = 2,0·ℓb (α0t da Tab. 9.4, todas emendadas): Ø16 1,3988 m;
Ø8 0,6994 m.

N1 vertical do aterro, longa (arranque): de y = h = 0,25 ao topo y = H − c − Ø/2 = 4,412, dobra a 90° até x = a + c +
Ø/2 = 0,738; a barra em x = a + t − c − Ø/2 = 0,912; r = 0,040 + 0,008 = 0,048: horizontal 0,174 − 0,048 = 0,126 → 13;
vertical 4,162 − 0,048 = 4,114 → 412; arco 0,0754 → 433. n = ⌊(10 − 2·0,038)/0,125⌋ + 1 = 80.
N2 arranque do aterro: de h + ℓ0t = 1,6488 ao pé em y = c + Ø_dist + Ø_base + Ø/2 = 0,062; ℓv = 0,25 − 0,062 − 0,048 =
0,140; α = 1 (cobrimento 3 cm < 3Ø = 4,8 cm); ℓb,nec = 0,6994 > ℓv → pé = 0,6994 − 0,140 = 0,5594; vertical 1,5868 −
0,048 = 1,5388 → 154; pé 0,5594 → 56; arco 0,0754 → 218.
N3 face livre: de h a y = H − c − Ø16 − Ø8/2 = 4,400, dobra até x = a + t − c − Ø/2 = 0,916, a barra em x = a + c + Ø/2
= 0,734; r = 0,024: 0,182 − 0,024 = 0,158 → 16; 4,150 − 0,024 = 4,126 → 413; arco 0,0377 → 433; n = ⌊(10 − 0,068)/0,20⌋
+ 1 = 50.
N4 arranque da face livre: pé em y = 0,058 para a ponta; ℓv = 0,25 − 0,058 − 0,024 = 0,168; α = 0,7 (3 cm ≥ 2,4 cm):
0,7·0,3497 = 0,2448 > ℓv → pé com α = 1: 0,3497 − 0,168 = 0,1817; vertical 0,25 + 0,6994 − 0,058 − 0,024 = 0,8674 → 87;
pé → 19; arco 0,0377 → 110.
N5 U de baixo: y = x = c + Ø/2 = 0,038, ramos até 0,25 − 0,038 = 0,212; r = 0,048: 2,724 − 0,096 = 2,628 → 263;
ramos 0,174 − 0,048 = 0,126 → 13; arcos 0,1508 → 305; n = ⌊(10 − 0,076)/0,15⌋ + 1 = 67.
N6 U de cima: y = 0,25 − 0,03 − 0,00625 = 0,21375; x = 0,03 + 0,016 + 0,00625 = 0,05225; ramo até 0,03 + 0,008 + 0,048
= 0,086; r = 0,0375: 2,6955 − 0,075 = 2,6205 → 263; ramos 0,09025 → 10; arcos 0,1178 → 295; n = 100.
N7 estribo do dente: x de 2,585 a 2,7365, y de −0,365 a 0,1945; r = 0,015 + 0,005 = 0,020. Forma do estribo padrão de
vigas (pedido do Eng. Rodrigo, 23/11/2026; antes: fecho com 2 ganchos a 90° de 0,10 no meio do lado de cima, retos 8, 5,
52, 12, 52, 5, 8 → 161): dois ganchos a 135° no canto de cima à esquerda, ponta reta máx(5Ø; 5 cm) = 0,05 (9.4.6.1);
tangentes T90 = 0,020 e T135 = 0,020·tan 67,5° = 0,048284. Retos: gancho 0,05 → 5; esquerdo 0,5595 − 0,048284 − 0,020
= 0,491216 → 50; fundo 0,1515 − 0,040 = 0,1115 → 12; direito 0,5595 − 0,040 = 0,5195 → 52; topo 0,1515 − 0,020 −
0,048284 = 0,083216 → 9; gancho → 5 (133); arcos 3·0,020·π/2 + 2·0,020·3π/4 = 0,188496 → 152; estações a meio passo do
U de baixo: 67 menos a última (10,01 > 9,965) = 66.
N8 distribuição (corrida, de c a L − c): 9,94 → 994; fuste ⌊(4,392 − 0,25)/0,15⌋ + 1 = 28 por face; base x0 = 0,0625,
⌊(2,80 − 0,125)/0,15⌋ + 1 = 18 por face; dente 3 por face.
"""
import pytest

from estructo.aplicacoes import muro as am
from estructo.modelo import muros as mu

from test_muro_p6c1 import _lint


def _dados(**k) -> am.MuroDados:
    arranjo = mu.ArranjoMuro(fuste_aterro=mu.BarrasMuro(16.0, 0.125), fuste_livre=mu.BarrasMuro(8.0, 0.20),
                             distribuicao=mu.BarrasMuro(8.0, 0.15), base_superior=mu.BarrasMuro(12.5, 0.10),
                             base_inferior=mu.BarrasMuro(16.0, 0.15), dente=mu.BarrasMuro(10.0, 0.15),
                             emenda=k.pop("emenda", "Arranque"), altura_corte=k.pop("altura_corte", None))
    compat = k.pop("compativel_murocalc", True)       # P.4e3c2: o oráculo é o detalhe do MuroCalc como ele é
    return am.MuroDados(_lint(**k), arranjo=arranjo, fck=20.0, cobrimento_solo=0.03, cobrimento_livre=0.03,
                        compativel_murocalc=compat)


def _por_papel(det):
    return {p.papel: p for p in det.posicoes}


def test_aderencia_e_traspasse_a_mao():
    ctx = am._Ctx(_dados())
    assert ctx.lb(16.0) == pytest.approx(0.6994, abs=1e-4)
    assert ctx.lb(8.0) == pytest.approx(0.3497, abs=1e-4)
    assert am.traspasse_tracao(ctx.lb(16.0), ctx.lb(16.0), 16.0) == pytest.approx(1.3988, abs=2e-4)


def test_posicoes_do_exemplo_lint():
    det = am.detalhar_trecho(_dados(), 10.0)
    esperado = [  # papel, N, quantidade, Ø, C (cm), retos (cm), forma
        ("fuste_terra_longa", "N1", 80, 16.0, 433, [13, 412], "L"),
        ("fuste_terra_arranque", "N2", 80, 16.0, 218, [154, 56], "L"),
        ("fuste_livre", "N3", 50, 8.0, 433, [16, 413], "L"),
        ("fuste_livre_arranque", "N4", 50, 8.0, 110, [87, 19], "L"),
        ("base_inferior", "N5", 67, 16.0, 305, [13, 263, 13], "U"),
        ("base_superior", "N6", 100, 12.5, 295, [10, 263, 10], "U"),
        ("dente", "N7", 66, 10.0, 152, [5, 50, 12, 52, 9, 5], "estribo"),
        ("dist_fuste_terra", "N8", 28, 8.0, 994, [994], "reta"),
        ("dist_fuste_livre", "N8", 28, 8.0, 994, [994], "reta"),
        ("dist_base_inferior", "N8", 18, 8.0, 994, [994], "reta"),
        ("dist_base_superior", "N8", 18, 8.0, 994, [994], "reta"),
        ("dist_dente", "N8", 6, 8.0, 994, [994], "reta"),
    ]
    obtido = [(p.papel, p.N, p.quantidade, p.phi, p.comprimento_cm, p.dimensoes_cm, p.forma) for p in det.posicoes]
    assert obtido == esperado
    pos = _por_papel(det)
    assert pos["fuste_terra_longa"].rotulo == "80 N1 Ø16 C/12,5 C=433"
    assert pos["base_superior"].rotulo == "100 N6 Ø12,5 C/10 C=295"
    assert pos["fuste_terra_arranque"].traspasse == pytest.approx(1.3988, abs=2e-4)
    assert pos["dist_base_inferior"].corrida and pos["dist_base_inferior"].pecas_por_linha == 1


def test_continua_corte_e_trecho_longo():
    # contínua: a longa desce até o pé (y = 0,062) com a dobra do topo: 13 + (4,412 − 0,062 − 2·0,048 = 4,254 → 426)
    # + 56 + 2 arcos de 0,0754 → 511
    det = am.detalhar_trecho(_dados(emenda="Contínua"), 10.0)
    n1 = _por_papel(det)["fuste_terra_longa"]
    assert (n1.dimensoes_cm, n1.comprimento_cm, n1.quantidade) == ([13, 426, 56], 511, 80)
    assert "fuste_terra_arranque" not in _por_papel(det)
    # corte a 1,20 m com arranque: a curta não fica abaixo do traspasse (1,3988 → 140), longas e curtas alternadas
    pos = _por_papel(am.detalhar_trecho(_dados(altura_corte=1.20), 10.0))
    assert (pos["fuste_terra_longa"].quantidade, pos["fuste_terra_curta"].quantidade) == (40, 40)
    assert pos["fuste_terra_curta"].comprimento_cm == 140 and pos["fuste_terra_curta"].forma == "reta"
    # distribuição de 20 m: 19,94 m > 12 m → 2 peças com ℓ0t(Ø8, má aderência: ℓb = 349,7/0,7 = 499,6 mm) = 0,9992 m:
    # (19,94 + 0,9992)/2 = 10,4696 → 1047
    dist = _por_papel(am.detalhar_trecho(_dados(), 20.0))["dist_fuste_livre"]
    assert (dist.pecas_por_linha, dist.comprimento_cm, dist.quantidade) == (2, 1047, 56)


def test_divisa_e_trapezoidal():
    # L-EXT (a + t = B: a = 2,55): o pé da vertical do aterro vai para a ponta (−x)
    d = _dados(tipologia="L-EXT", ponta=2.55, dente=False)
    n2 = _por_papel(am.detalhar_trecho(d, 10.0))["fuste_terra_arranque"]
    assert n2.perfil[-1][0] < n2.perfil[-2][0]
    # trapezoidal (t topo 0,20): a vertical do aterro segue a face inclinada e dobra para a vertical no topo da base
    pos = _por_papel(am.detalhar_trecho(_dados(espessura_topo=0.20), 10.0))
    n1 = pos["fuste_terra_longa"]
    # na dobra do topo (y = 4,412) a face do aterro está em 0,95 − 0,05·(4,412 − 0,25)/4,20 = 0,900452; a barra a
    # c + Ø/2 = 0,038 dela
    assert n1.perfil[1] == pytest.approx([0.950 - 0.05 * 4.162 / 4.20 - 0.038, 4.412])
    assert n1.perfil[-1] == pytest.approx([0.912, 0.25])


def test_muro_com_dois_trechos_e_dados_invalidos():
    d = _dados(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)])
    dets = am.detalhar_muro(d)
    assert [(x.nome, x.comprimento) for x in dets] == [("M1-T1", 10.0), ("M1-T2", 6.0)]
    assert all(any("pontas livres" in a for a in x.avisos) for x in dets)
    with pytest.raises(ValueError, match="cobrimentos"):
        am.detalhar_trecho(am.MuroDados(d.muro, arranjo=d.arranjo, fck=20.0, cobrimento_solo=0.13, cobrimento_livre=0.13), 10.0)
