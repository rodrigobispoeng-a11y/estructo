"""D-2121 e D-2122 (VI.10b3h6): na nervurada com as células sem fôrma na malha (D-1941, critério `grelha_nervurada_celulas_tqs`),
a linha do centro da célula que cai DENTRO da largura de uma viga paralela corre por dentro da viga, como no .GRE do
TQS V26.

Medido no FOR0006M.GRE do 04-TIPO_02 da OBRA-8 (só na pasta privada da obra): a V325 (eixo x = 25,2178, b = 0,19,
faces 25,1228 e 25,3128) tem a coluna de células x = 25,1355 1,3 cm dentro da face; a linha do centro (seção 28,
0,47 × 0,20) vai de y = 51,344 a 55,489 por dentro da viga até a face do P3, e cada linha que cruza a viga tem nó nela
(barra 1835: 2994 (25,1355) → 3056 (25,2178), 8 cm). Sem a regra o Estructo cortava a linha inteira pela faixa da viga.

Caso montado à mão (o da D-1941, em L): laje 0 ≤ x ≤ 3,90 para y ≤ 1,30 e 0 ≤ x ≤ 1,70 para y ≥ 1,30; vigas 20 × 50
no contorno; a V5 (x = 1,70, de y = 1,30 a 2,60) tem faces em 1,60 e 1,80. Fôrma C65 (intereixo 0,65, centros das
células em 0,325 + 0,65k). Fôrmas em (0,975; 0,975), (1,625; 0,975), (2,925; 0,975), (0,975; 1,625): a célula
(1,625; 1,625) fica sem fôrma e o centro x = 1,625 cai 7,5 cm dentro da face da V5.
Oráculos à mão:
- a linha x = 1,625 existe com o critério por dentro da V5, de face a face dos pilares das pontas dela (P4 e P5,
  20 × 20 centrados em (1,70; 1,30) e (1,70; 2,60): y = 1,40 a 2,50), como a do TQS para na face do P3; sem o critério
  não tem barra nenhuma ali (está toda na faixa da V5);
- as linhas que chegam à V5 vindas do oeste (a do centro da célula y = 1,625 e a da faixa de borda de cima,
  y = 2,2125) têm nó em x = 1,625 no trecho da face ao eixo: barras (1,60 → 1,625) e (1,625 → 1,70); sem o critério
  nenhuma linha tem nó em x = 1,625;
- carga total igual (a malha só redistribui).

D-2122: no mesmo .GRE essa linha ATRAVESSA o P3 (pilar-parede de 1,00 m ao longo da V325): para nas duas faces (nós
3117, y = 55,489, e 3171, y = 56,489) e vai por RIGID (2691/2692) a um nó só no centroide do pilar (3170,
(25,1878; 55,9894), «EEREEE»: Z preso), como a linha da maciça da D-1931; reações do caso 1: V325 no P3 −37,8 tf e o nó
do centroide +56,0 tf. A D-1931 só olhava a maciça e recusava a linha cuja saída cai na faixa de uma viga.
Caso: o mesmo, com o P7 (20 × 20) no meio da V5, em (1,70; 1,95). Oráculo: a linha x = 1,625 para nas faces
y = 1,85 e 2,05 e as duas pontas vão por elo rígido ao nó (1,70; 1,95), que tem o vínculo da laje no pilar; sem o
critério, não há esse nó.
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from estructo.vigas import processamento as vp
from tests.test_grelha_nervurada_celulas_tqs_d1941 import _barras, _extensao
from tests.test_grelha_pavimento import _gerar, _pilar

VAZIOS = ((0.975, 0.975), (1.625, 0.975), (2.925, 0.975), (0.975, 1.625))
# D-2333: oráculos da faixa de borda medida até a base do vazio (y = 2,2125)
pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo", "faixa_nervurada_na_base_modulo_antes_d2333")  # D-2414: sem as células

CONTORNO = [(0.0, 0.0), (3.9, 0.0), (3.9, 1.3), (1.7, 1.3), (1.7, 2.6), (0.0, 2.6)]


def _caso(ligado=True, p7=False):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.9, 0.0), (3.9, 1.3), (1.7, 1.3), (1.7, 2.6), (0.0, 2.6)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    if p7:
        _pilar(ed, "P7", 1.7, 1.95, fund, fund)
    for i, (a, b) in enumerate(zip(CONTORNO, CONTORNO[1:] + CONTORNO[:1]), start=1):
        cob.vigas.append(el.Viga(f"V{i}", b=0.20, h=0.50, pontos=[a, b]))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    laje = el.Laje("L1", tipo="Nervurada", contorno=list(CONTORNO),
                   espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0, [el.VazioLaje(c) for c in VAZIOS]))
    cob.lajes.append(laje)
    # D-2995: oráculos com a faixa de borda numa barra só (y = 2,2125)
    proj.criterios.append(Criterio("grelha_nervurada_faixa_larga_tqs", False, "edifício", ed.id))
    if ligado:
        proj.criterios.append(Criterio("grelha_nervurada_celulas_tqs", 1.0, "edifício", ed.id))
    return proj, ed, cob


@pytest.fixture(scope="module")
def grelhas():
    return {ligado: _gerar(*_caso(ligado)) for ligado in (False, True)}


def test_linha_da_celula_corre_dentro_da_viga(grelhas):
    s = grelhas[True]
    assert s.erros == []
    x = _barras(s, "y", 1.625)
    assert x and _extensao([b for b in x if b[0] > 1.0]) == (1.40, 2.50)
    assert all(b[3] == "Retangular" and b[2] == pytest.approx(0.58) for b in x)
    assert [b for b in _barras(grelhas[False], "y", 1.625) if b[0] > 1.0] == []


def test_linha_que_cruza_a_viga_tem_no_na_linha_da_celula(grelhas):
    for y in (1.625, 2.2125):
        trechos = [(round(b[0], 3), round(b[1], 3)) for b in _barras(grelhas[True], "x", y)]
        assert (1.6, 1.625) in trechos and (1.625, 1.7) in trechos
    assert not any(abs(b[1] - 1.625) < 1e-6 for y in (1.625, 2.2125, 1.95)
                   for b in _barras(grelhas[False], "x", y))


def test_carga_total_nao_muda():
    totais = []
    for ligado in (False, True):
        proj, ed, cob = _caso(ligado)
        r = vp.resolver_grelha(proj, ed, cob.id)
        totais.append(sum(v[2] for v in r.resultados["PP"].reacoes.values()))
    assert totais[1] == pytest.approx(totais[0], rel=1e-9)


@pytest.fixture(scope="module")
def com_p7(malha_no_pilar_antes_d2367_modulo):
    return {ligado: _gerar(*_caso(ligado, p7=True)) for ligado in (False, True)}


def _no_em(s, x, y):
    return next((n.id for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6), None)



def test_linha_dentro_da_viga_atravessa_o_pilar_ate_o_centroide(com_p7):
    s = com_p7[True]
    assert s.erros == []
    ns = {n.id: n for n in s.nos}
    centro = next((v.no for v in s.vinculos if v.origem[0].motivo == "apoio_laje_grelha"
                   and abs(ns[v.no].x - 1.70) < 1e-6 and abs(ns[v.no].y - 1.95) < 1e-6), None)
    assert centro is not None                                     # vínculo da laje no pilar, no centroide
    faces = {_no_em(s, 1.625, 1.85), _no_em(s, 1.625, 2.05)}
    assert None not in faces
    elos = {frozenset((b.no_i, b.no_j)) for b in s.barras if b.tipo == "elo_rigido"}
    assert all(frozenset((f, centro)) in elos for f in faces)
    assert not any(v.no in faces for v in s.vinculos)           # sem G11 nas faces
    ns0 = {n.id: n for n in com_p7[False].nos}
    assert not any(v.origem[0].motivo == "apoio_laje_grelha" and abs(ns0[v.no].x - 1.70) < 1e-6 and
                   abs(ns0[v.no].y - 1.95) < 1e-6 for v in com_p7[False].vinculos)


def test_no_modelo_vi_a_viga_de_borda_fica_sozinha(grelhas):
    """D-2937 (OBRA-7, Modelo VI): a V5 não tem laje do outro lado (x > 1,80), então a linha x = 1,625 não corre dentro dela; as que chegam
    vão da face (1,60) direto ao eixo (1,70), sem nó no meio. Com uma laje encostada do outro lado a linha volta; laje de nível
    auxiliar não conta."""
    def gerar(vizinha, nivel=0):
        proj, ed, cob = _caso()
        ed.modelo_estrutural = "VI"
        if vizinha:
            cob.lajes.append(el.Laje("L2", contorno=[(1.7, 1.3), (3.9, 1.3), (3.9, 2.6), (1.7, 2.6)], espessura=0.12, nivel_auxiliar=nivel))
        return _gerar(proj, ed, cob)
    s = gerar(False)
    assert s.erros == []
    assert [b for b in _barras(s, "y", 1.625) if b[0] > 1.0] == []
    assert _extensao([b for b in _barras(s, "y", 1.625) if b[0] < 1.0]) == \
        _extensao([b for b in _barras(grelhas[True], "y", 1.625) if b[0] < 1.0])
    trechos = [(round(b[0], 3), round(b[1], 3)) for b in _barras(s, "x", 1.625)]
    assert (1.6, 1.7) in trechos
    assert _extensao([b for b in _barras(gerar(True), "y", 1.625) if b[0] > 1.0]) == (1.40, 2.50)
    assert [b for b in _barras(gerar(True, 1), "y", 1.625) if b[0] > 1.0] == []


@pytest.mark.parametrize("modelo, valor, trecho", [("IV", 1.0, (1.40, 2.50)), ("VI", 1.0, None), ("IV", 0.0, None), ("VI", 2.0, (1.40, 2.50))])
def test_na_malha_com_furo_a_viga_do_vazio_segue_o_modelo(modelo, valor, trecho):
    """D-2937 na partição da D-2934: com um furo fora do caso da moldura longe dali, a linha x = 1,625 corre dentro da V5, de face a face dos
    pilares, no Modelo IV (V325 da OBRA-8) e não corre no VI (V605 da OBRA-7). O critério em 0 tira a linha nos dois; em 2 a põe nos dois."""
    proj, ed, cob = _caso()
    ed.modelo_estrutural = modelo
    proj.criterios.append(Criterio("grelha_nervurada_linha_na_viga_de_borda", valor, "edifício", ed.id))
    cob.lajes[0].furos = [[(2.10, 0.60), (2.40, 0.60), (2.40, 0.90), (2.10, 0.90)]]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    linha = [b for b in _barras(s, "y", 1.625) if b[0] > 1.35]
    assert (_extensao(linha) if linha else None) == trecho
