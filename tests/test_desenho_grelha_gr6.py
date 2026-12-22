"""GR.6 (D-2340): cores da tela do desenho da grelha na paleta do editor gráfico de grelhas do TQS.

Oráculo: os pixels da tela do editor do TQS V26 (EAG, entrada gráfica de grelhas) com o GRE0003.DWG do modelo-padrão
(Tipo, 30/11/2026), aberto numa cópia só para leitura no notebook em 16/12/2026 e capturado pela própria janela
(PrintWindow, sem perdas). Os arquivos do TQS não entram no repositório; os valores medidos estão escritos aqui.
Método: cada entidade do DWG desenhada na escala da captura (x_px = 911 + (x + 7,59)·83,85; y_px = 923 − y·83,85,
ajustada pelas bordas dos pilares); em cada nível, os pixels que só ele ocupa e a cor predominante neles:

nível  cor da tabela  RGB na tela       pixels
1      1              (255, 0, 0)       318
207    1              (255, 0, 0)       394
4      5              (0, 128, 255)     385
5      3              (0, 255, 0)       1511
84     3              (0, 255, 0)       1380
6      41             (255, 224, 128)   1281
12     12             (50, 50, 255)     2195   (GR.5: o mesmo RGB, medido no clique da entidade)
51     60             (192, 255, 0)     1408
52     70             (128, 255, 0)     787
233    4              (0, 255, 255)     23073
234    2              (255, 255, 0)     85     (GR.5)
236    9              (255, 128, 64)    21
240    11             (0, 200, 0)       1206
237    2              (255, 255, 0)     nas 12 das 16 barras rígidas das lajes que não estão sob outro desenho, os
                                               pontos do lado da laje saem (255, 255, 0) (os do lado do apoio, sob o $ELA
                                               laranja)
A regra que sai da medida: a cor da tela é função só da cor da tabela (níveis diferentes com a mesma cor saem iguais).
"""
from estructo.analitico import desenho_grelha as dg

MEDIDO = {1: (255, 0, 0), 207: (255, 0, 0), 4: (0, 128, 255), 5: (0, 255, 0), 6: (255, 224, 128),
          12: (50, 50, 255), 233: (0, 255, 255), 234: (255, 255, 0), 236: (255, 128, 64), 237: (255, 255, 0)}


def test_cores_da_tela_iguais_as_medidas_no_editor_do_tqs():
    for nivel, rgb in MEDIDO.items():
        assert dg.rgb_na_tela(nivel) == rgb, nivel


def test_cor_da_tela_e_funcao_da_cor_da_tabela():
    """Os níveis da tabela de outros grupos medidos no mesmo arquivo (84 com a cor 3, 51 com a 60, 52 com a 70, 240
    com a 11) saem na paleta pela cor, como os do Estructo."""
    assert dg.PALETA_TQS[3] == (0, 255, 0) and dg.PALETA_TQS[60] == (192, 255, 0)
    assert dg.PALETA_TQS[70] == (128, 255, 0) and dg.PALETA_TQS[11] == (0, 200, 0)
    for nivel in dg.NIVEIS:
        assert dg.rgb_na_tela(nivel) == dg.PALETA_TQS.get(dg.cor_do_nivel(nivel), dg.rgb_na_tela(nivel))


def test_nivel_fora_da_tabela_sai_branco_e_o_dxf_mantem_a_cor_do_nivel():
    assert dg.rgb_na_tela(999) == (255, 255, 255)
    assert dg.cor_na_tela(dg.N_ELA) == dg.cor_do_nivel(dg.N_ELA) == 9
    assert dg.cor_na_tela(dg.N_RIGIDA_LAJE) == 2
