"""D-1940 (VI.10b3h4): a linha de laje que chega à face do pilar junto do eixo de uma viga apoiada nele vai por barra
rígida ao nó do apoio G7 da viga, sem G11 próprio.

Medido no .GRE do TQS V26 (arquivos só na pasta privada, VI10b3h4), 06-TIPO da OBRA-8, nervurada com
malha de 0,61: no pilar-parede P9 (faces x = 26,918 e 27,148) a V507 (eixo y = 49,204) chega pelo oeste e se apoia no
nó 628 (mola G7, KZ 6,711E5 tf/m). A linha y = 49,179 da laje, 2,5 cm do eixo da V507, chega pelo leste à face
x = 27,148 no nó 629, que NÃO tem apoio: o RIGID 1151 o leva ao nó 628 da viga (134 kN de 170 kN do apoio). O mesmo no
P8 (nó 519 da face → RIGID 1140 → nó 536 da V507). As outras linhas da mesma face (y = 49,484, 49,789…) seguem com o
apoio elástico próprio da laje (nós 518, 497…, molas G11). O Estructo dava G11 próprio ao nó da face, e a carga da
ponta da parede ia metade para uma mola muito mais mole que a da viga (P8 e P9 abaixo do TQS).

Caso montado (a laje e as vigas de borda de tests/test_grelha_pavimento.py, malha de 35 cm com origem em (0, 0)):
- P5 0,20 × 0,80 com centro em (2,05; 1,20): faces x = 1,95 e 2,15, y = 0,80 e 1,60;
- V5 20 × 50 em y = 1,075, de (0; 1,075) a (2,05; 1,075): chega pelo oeste e se apoia no P5; o apoio G7 fica na
  projeção do centro do pilar no eixo, (2,05; 1,075).
Oráculos à mão (distância mínima ao contorno 5 cm, critério `grelha_distancia_contorno`):
- linha y = 1,05 (3 × 0,35), pelo leste até a face x = 2,15: |1,075 − 1,05| = 0,025 ≤ 0,05 e paralela à V5 → nó
  (2,15; 1,05) sem vínculo, um elo rígido dele ao nó G7 (2,05; 1,075);
- linha y = 1,40: |1,075 − 1,40| = 0,325 > 0,05 → não vai à viga. Ela atravessa o P5 (D-1931, vai ao centroide);
  com o critério da D-1931 desligado, G11 próprio nas faces (1,95; 1,40) e (2,15; 1,40);
- linhas x = 1,75 e 2,45 passam fora do pilar; x = 2,10 atravessa (D-1931, não muda).
Com o critério 0, o nó (2,15; 1,05) volta a ter o G11 próprio e não há elo ao nó da V5.
"""
from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar

CENTRO = (2.05, 1.20)
G7 = (2.05, 1.075)
FACE_JUNTO = (2.15, 1.05)
FACE_LONGE = (2.15, 1.40)


def _montar(*criterios):
    """D-2032: a laje do caso é maciça; a regra da D-1940 ficou só na nervurada por padrão, e estes oráculos (escritos
    para a regra, sem mudar) a ligam em todas as lajes (critério 2)."""
    if not any(chave == "grelha_laje_no_g7_da_viga" for chave, _v in criterios):
        criterios = (("grelha_laje_no_g7_da_viga", 2.0),) + criterios
    proj, ed, cob, laje = _caso(espacamento=0.35)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", *CENTRO, fund, fund, b=0.20, h=0.80)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(0.0, 1.075), (2.05, 1.075)]))
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob, laje, p5


def _unico(s, x, y):
    nos = _no_em(s, x, y)
    assert len(nos) == 1, f"({x}; {y}): {len(nos)} nós"
    return nos[0]


def _vinculo(s, no):
    return [v for v in s.vinculos if v.no == no.id]


def test_criterio_no_catalogo_com_padrao_ligado():
    d = cr.POR_CHAVE["grelha_laje_no_g7_da_viga"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 2.0)


def test_linha_junto_do_eixo_da_viga_vai_ao_g7():
    proj, ed, cob, laje, p5 = _montar(("grelha_linha_atravessa_pilar_no_centroide", 0.0))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    g7 = _unico(s, *G7)
    (vg7,) = _vinculo(s, g7)
    assert vg7.origem[0].motivo == "apoio_viga_grelha" and vg7.origem[0].elemento_id == p5.id
    junto = _unico(s, *FACE_JUNTO)
    assert _vinculo(s, junto) == []
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} == {junto.id, g7.id}]
    assert len(elos) == 1
    assert elos[0].origem[0].elemento_id == laje.id and elos[0].origem[0].motivo == "laje_no_g7_da_viga"
    # a laje chega ao nó da face (barra de laje), e só o elo o liga ao apoio
    assert any(b.tipo == "grelha_laje" and junto.id in (b.no_i, b.no_j) for b in s.barras)
    for x in (1.95, 2.15):
        (vl,) = _vinculo(s, _unico(s, x, FACE_LONGE[1]))
        assert vl.origem[0].motivo == "apoio_laje_grelha" and vl.mola_regra.regra.startswith("G11:")


def test_com_a_d1931_a_linha_que_atravessa_segue_ao_centroide():
    """Padrão da D-1931: a linha y = 1,40 vai ao centroide; a y = 1,05 continua no G7 da V5."""
    proj, ed, cob, _l, _p5 = _montar()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    junto, g7, centro = _unico(s, *FACE_JUNTO), _unico(s, *G7), _unico(s, *CENTRO)
    assert _vinculo(s, junto) == []
    assert [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} == {junto.id, g7.id}]
    assert _vinculo(s, _unico(s, *FACE_LONGE)) == []
    assert [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} == {_unico(s, *FACE_LONGE).id, centro.id}]


def test_criterio_desligado_volta_ao_g11_proprio():
    proj, ed, cob, _l, _p5 = _montar(("grelha_laje_no_g7_da_viga", 0.0))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    junto = _unico(s, *FACE_JUNTO)
    (v,) = _vinculo(s, junto)
    assert v.origem[0].motivo == "apoio_laje_grelha" and v.mola_regra.regra.startswith("G11:")
    assert not [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "laje_no_g7_da_viga"]


def test_g7_alem_do_pilar_ficticio_do_g11_nao_recebe_a_linha():
    """D-1941 (OBRA-8, 06-TIPO): o nó G7 só recebe a linha se fica, ao longo dela, a até d = 1,5·h da face (o
    comprimento do pilar fictício do G11). No .GRE a linha do centro da célula y = 51,314 chega à alma do P8 a 3 cm do
    eixo da V219, cujo G7 está na ponta da aba, 0,80 m adiante: ela tem mola própria (nó 439). Aqui, com o P5 de
    0,60 × 0,80 (faces x = 1,75 e 2,35), a linha y = 1,05 chega à face x = 2,35 a 2,5 cm do eixo da V5, mas o G7 dela
    (2,05; 1,075) fica a 0,30 > 1,5 · 0,12 = 0,18 da face: G11 próprio, sem elo."""
    proj, ed, cob, _laje = _caso(espacamento=0.35)
    fund = ed.pavimentos[0]
    _pilar(ed, "P5", *CENTRO, fund, fund, b=0.60, h=0.80)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(0.0, 1.075), (2.05, 1.075)]))
    proj.criterios += [Criterio("grelha_linha_atravessa_pilar_no_centroide", 0.0, "edifício", ed.id),
                       Criterio("grelha_laje_no_g7_da_viga", 2.0, "edifício", ed.id)]      # D-2032: maciça
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    face = _unico(s, 2.35, 1.05)
    (v,) = _vinculo(s, face)
    assert v.origem[0].motivo == "apoio_laje_grelha" and v.mola_regra.regra.startswith("G11:")
    assert not [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "laje_no_g7_da_viga"]
