"""GR.8: contorno livre das lajes no nível 240 do desenho da grelha, como o TQS.

Oráculo: medida nos GRE####.DWG do TQS V26 contra o .LDF do mesmo pavimento (notebook, 16/12/2026, só leitura,
`tools/bench/niveis_balanco_gre.py ldf`): modelo-padrão (EST-MODPADRAO-GRELHA, Tipo), OBRA-9 (Pav Superior) e
E26016 (TIPO_01). Em todas, cada LINE do nível 240 («Nível de laje em balanço», cor 11 do PARGRE) é um lado do
contorno de uma laje, nas coordenadas dos nós do contorno, quando o lado é livre (marca LIV fora de uma viga) ou
está num pilar (marca P<n>); os lados sobre viga e os apoiados (APO) não saem. Vale para toda laje com borda livre
(balanço, lance inclinado de escada, patamar), um lado comum a duas lajes sai duas vezes, e a curva sai em cordas.
Aqui: a borda sobre a faixa de uma viga do mesmo nível, paralela a ela, não sai; o resto do contorno sai no 240.
Contas à mão nos casos abaixo (pilares 20 × 20 em (0,0), (4,0), (0,3), (4,3); V1 em y = 0 e V2 em y = 3, de x = 0 a
4, b = 0,20; VE1 em x = 0 no piso auxiliar 1, que não apoia a laje do piso do pavimento).
"""
import pytest

from estructo.analitico import desenho_grelha as dg
from estructo.modelo import elementos as el


def _lados(d, nivel=dg.N_BALANCO):
    return sorted(tuple(sorted((tuple(round(c, 6) for c in ln.a), tuple(round(c, 6) for c in ln.b))))
                  for ln in d.linhas if ln.nivel == nivel)


def _caso(*lajes):
    from test_nivel_auxiliar_k9a2 import _caso as base
    proj, ed, tipo = base()
    tipo.lajes.extend(lajes)
    return proj, ed, tipo


def test_nivel_240_como_o_pargre():
    assert dg.N_BALANCO == 240
    assert dg.cor_do_nivel(240) == 11
    assert dg.rgb_na_tela(240) == (0, 200, 0)          # cor 11 na paleta da tela (GR.6)


def test_laje_entre_duas_vigas_so_os_lados_sem_viga():
    # L1 0..4 × 0..3: lados y = 0 (V1) e y = 3 (V2) sobre viga; x = 4 e x = 0 livres (a VE1 é de outro piso)
    proj, ed, tipo = _caso(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                                   espessura=0.12))
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    assert _lados(d) == [((0.0, 0.0), (0.0, 3.0)), ((4.0, 0.0), (4.0, 3.0))]


def test_balanco_com_lado_comum_sai_nas_duas_lajes_e_o_lado_na_face_da_viga_nao():
    # L1 como acima; balanço LB 4..5,2 × 0,1..2,9: o lado y = 0,1 corre na face da V1 (b/2 = 0,10), y = 2,9 na da V2,
    # e os lados x = 4 (comum com a L1) e x = 5,2 são livres. A L1 desenha o x = 4 inteiro, a LB o trecho dela
    lb = el.Laje("LB", id="LB", contorno=[(4.0, 0.1), (5.2, 0.1), (5.2, 2.9), (4.0, 2.9)], espessura=0.12)
    proj, ed, tipo = _caso(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                                   espessura=0.12), lb)
    tipo.vigas[0].pontos = [(0.0, 0.0), (5.2, 0.0)]
    tipo.vigas[1].pontos = [(0.0, 3.0), (5.2, 3.0)]
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    assert _lados(d) == [((0.0, 0.0), (0.0, 3.0)), ((4.0, 0.0), (4.0, 3.0)),
                         ((4.0, 0.1), (4.0, 2.9)), ((5.2, 0.1), (5.2, 2.9))]


def test_lado_que_atravessa_a_viga_sai_inteiro_e_viga_curta_corta_so_o_trecho_dela():
    # LB 4..5,2 × −1..3 (passa da V1 até y = −1): o lado x = 5,2 cruza a V1 (perpendicular) e sai inteiro; o lado
    # y = 3 só tem viga até x = 4,6 (V2 encurtada): sai o trecho 4,6..5,2 (o trecho 4..4,6 está na V2)
    lb = el.Laje("LB", id="LB", contorno=[(4.0, -1.0), (5.2, -1.0), (5.2, 3.0), (4.0, 3.0)], espessura=0.12)
    proj, ed, tipo = _caso(lb)
    tipo.vigas[1].pontos = [(0.0, 3.0), (4.6, 3.0)]
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    lados = _lados(d)
    assert ((4.6, 3.0), (5.2, 3.0)) in lados
    assert ((5.2, -1.0), (5.2, 3.0)) in lados
    assert ((4.0, -1.0), (5.2, -1.0)) in lados
    assert ((4.0, -1.0), (4.0, 3.0)) in lados
    assert len(lados) == 4


def test_laje_do_piso_auxiliar_tambem_no_240_e_a_viga_do_piso_dela_tira_o_lado():
    # LX no piso auxiliar 1 (0..4 × 0..3): a VE1 (x = 0, piso 1) apoia o lado x = 0; V1 e V2 são do piso do pavimento
    proj, ed, tipo = _caso(el.Laje("LX", id="LX", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                                   espessura=0.12, nivel_auxiliar=1))
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    assert _lados(d) == [((0.0, 0.0), (4.0, 0.0)), ((0.0, 3.0), (4.0, 3.0)), ((4.0, 0.0), (4.0, 3.0))]


def test_dxf_com_o_nivel_240(tmp_path):
    import ezdxf
    proj, ed, tipo = _caso(el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                                   espessura=0.12))
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    dg.gravar_dxf(d, tmp_path / "g.dxf")
    doc = ezdxf.readfile(tmp_path / "g.dxf")
    assert doc.layers.get("240").color == 11
    assert len([e for e in doc.modelspace() if e.dxf.layer == "240"]) == 2
