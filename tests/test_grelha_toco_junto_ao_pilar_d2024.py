"""VI.10b4l (D-2024, hipótese): o trecho curto da malha que chega à face de um pilar atrás do qual a mesma linha segue
dentro da faixa de uma viga que sai do pilar não existe no .GRE do TQS V26.

Caso (geometria da Cobertura da OBRA-3 em volta do P109, só números de desenho): linha da malha x = 2,10; pilar P109 de
x 1,983 a 2,123 e y -9,674 a -9,414; viga V320 de 14 cm com eixo x = 2,0533 saindo do pilar (y -9,604) para cima até
y -5,879, faixa x 1,9833 a 2,1233. A linha x = 2,10 corre dentro da faixa (2,10 < 2,1233). Oráculo à mão:
- trecho de y -10,353 (faixa da viga de baixo) até -9,674 (face do pilar): 0,679 m < 1 m e, logo depois da outra face do
  pilar (y -9,414 + 1 mm), o ponto (2,10; -9,413) está dentro da faixa da V320, que corre ao longo da linha (3,725 m ao
  longo × 0,14 m de través) → o trecho SAI (no .GRE da Cobertura não há linha x = 2,10);
- o mesmo trecho com 1,80 m (Hall, L201: y -11,478 a -9,674) FICA (no .GRE do Hall a linha chega ao P109);
- sem viga atrás do pilar, ou com a viga atrás cruzando a linha (faixa mais larga de través que ao longo), FICA;
- se, depois do pilar, a linha já está fora da laje (o contorno passa dentro do pilar: obra B Superior L102 x = 0,70,
  que o TQS tem), FICA;
- se a linha volta a ter trecho logo depois do pilar, o pilar não é o fim dela: FICA;
- `grelha_toco_junto_ao_pilar` = 0 desliga a regra.
"""
from types import SimpleNamespace

from estructo.analitico.grelha import _Gerador

P109 = [(1.983, -9.674), (2.123, -9.674), (2.123, -9.414), (1.983, -9.414)]
V320 = [(1.9833, -9.604), (2.1233, -9.604), (2.1233, -5.879), (1.9833, -5.879)]
LAJE = [(1.27, -11.6), (4.49, -11.6), (4.49, -8.654), (2.053, -8.654), (2.053, -9.604), (1.27, -9.604)]  # contorno
CURTA = [(1.27, -11.6), (4.49, -11.6), (4.49, -9.55), (1.27, -9.55)]   # a laje acaba dentro do pilar
CRUZA = [(1.5, -9.40), (2.6, -9.40), (2.6, -9.26), (1.5, -9.26)]       # viga em x logo depois do pilar


def _ger(faixas, lim=1.0):
    return SimpleNamespace(p=lambda nome: {"grelha_toco_junto_ao_pilar": lim}[nome],
                           faixas=[(None, None, None, [f]) for f in faixas], pilares=[(None, P109, (2.053, -9.544))])


def _filtra(ger, trechos, contorno=LAJE):
    return _Gerador.sem_toco_junto_ao_pilar(ger, "y", 2.10, trechos, contorno)


def test_toco_ate_o_pilar_com_a_viga_atras_sai():
    assert _filtra(_ger([V320]), [(-10.353, -9.674)]) == []


def test_trecho_longo_fica():
    assert _filtra(_ger([V320]), [(-11.478, -9.674)]) == [(-11.478, -9.674)]


def test_sem_viga_atras_ou_com_viga_que_cruza_fica():
    assert _filtra(_ger([]), [(-10.353, -9.674)]) == [(-10.353, -9.674)]
    assert _filtra(_ger([CRUZA]), [(-10.353, -9.674)]) == [(-10.353, -9.674)]


def test_laje_que_acaba_no_pilar_fica():
    assert _filtra(_ger([V320]), [(-10.353, -9.674)], CURTA) == [(-10.353, -9.674)]


def test_linha_que_continua_depois_do_pilar_fica():
    trechos = [(-10.353, -9.674), (-9.414, -8.0)]
    assert _filtra(_ger([V320]), trechos) == trechos


def test_ponta_de_cima_tambem_e_toco():
    """Espelho: trecho acima do pilar (de -9,414 a -8,80) com a viga saindo para baixo (faixa de y -11 a -9,5)."""
    baixo = [(1.9833, -11.0), (2.1233, -11.0), (2.1233, -9.5), (1.9833, -9.5)]
    laje = [(1.27, -11.6), (4.49, -11.6), (4.49, -8.5), (1.27, -8.5)]
    assert _filtra(_ger([baixo]), [(-9.414, -8.80)], laje) == []


def test_criterio_zero_desliga():
    assert _filtra(_ger([V320], lim=0.0), [(-10.353, -9.674)]) == [(-10.353, -9.674)]
