"""D-2032 (VI.10b3o5): a regra da D-1940 (linha de laje junto do eixo da viga vai ao nó G7 dela) vale só na nervurada.

Medido no .GRE do TQS V26 (arquivos só na pasta privada, VI10/C3/b3o5), lajes MACIÇAS:
- Cobertura da OBRA-2 (FOR0004M.GRE), P42 19 × 40 com centro em (23,829; 6,447): a viga chega pelo oeste com eixo em
  y = 6,3168 e se apoia no nó 2057 (G7); a linha y = 6,300 da L122 (1,7 cm do eixo) chega pelo leste à face
  x = 23,924 no nó 2089, que vai pelo RIGID 3006 ao nó 2125 (23,834; 6,300), RESTRITO (mola própria KZ 1,084E4), e
  não ao 2057. O mesmo nos outros 6 casos da planta com nó na face (nós 3232 → 3261, 3365 → 3376, 1110 → 1143,
  1341 → 1350, 1344 → 1351, 574 → 598);
- Superior e Cobertura da OBRA-1 (FOR0004M/FOR0005M.GRE): nós 1129 → 1132, 1073 → 1084, 1165 → 1184, todos com mola
  própria.
Na nervurada bidirecional da OBRA-8 (D-1940) a linha vai ao G7 da viga; ali segue igual.

Casos montados:
- maciça: a laje, as vigas e o P5 20 × 80 da D-1940 (tests/test_grelha_laje_no_g7_da_viga_d1940.py), critério no
  padrão (1): o nó (2,15; 1,05) da face, a 2,5 cm do eixo da V5, tem o G11 próprio e nenhum elo ao G7 (2,05; 1,075);
- nervurada: a laje de tests/test_grelha_nervurada.py (intereixo 0,65, linhas x = 0,65, 1,30, 1,95 e y = 0,65,
  1,30, só o vazio de centro (0,975; 0,975)), P5 20 × 40 com centro em (1,75; 0,65) (faces x = 1,65 e 1,85) e a
  V5 20 × 50 de (1,75; 0,675) a (2,6; 0,675), chegando pelo leste. A linha y = 0,65 chega pelo oeste à face x = 1,65
  a |0,675 − 0,65| = 0,025 ≤ 0,05 do eixo da V5: nó (1,65; 0,65) sem vínculo, elo rígido ao G7 (1,75; 0,675).
"""
from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_laje_no_g7_da_viga_d1940 import FACE_JUNTO, G7, _unico, _vinculo
from tests.test_grelha_nervurada import _caso as _caso_nervurada
from tests.test_grelha_pavimento import _caso, _gerar, _pilar

CENTRO = (2.05, 1.20)


def _elos_g7(s):
    return [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "laje_no_g7_da_viga"]


def test_padrao_continua_1_e_aceita_2():
    d = cr.POR_CHAVE["grelha_laje_no_g7_da_viga"]
    assert d.padrao == 1.0 and d.maximo == 2.0


def test_macica_no_padrao_fica_com_o_g11_proprio():
    proj, ed, cob, _laje = _caso(espacamento=0.35)
    fund = ed.pavimentos[0]
    _pilar(ed, "P5", *CENTRO, fund, fund, b=0.20, h=0.80)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(0.0, 1.075), (2.05, 1.075)]))
    proj.criterios += [Criterio("grelha_linha_atravessa_pilar_no_centroide", 0.0, "edifício", ed.id)]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    junto = _unico(s, *FACE_JUNTO)
    (v,) = _vinculo(s, junto)
    assert v.origem[0].motivo == "apoio_laje_grelha" and v.mola_regra.regra.startswith("G11:")
    assert _elos_g7(s) == []
    assert len(_unico(s, *G7).id) > 0                     # o G7 da viga continua lá, só não recebe a linha


def _nervurada(*criterios):
    proj, ed, cob, _laje = _caso_nervurada(vazios=((0.975, 0.975),))
    fund = ed.pavimentos[0]
    _pilar(ed, "P5", 1.75, 0.65, fund, fund, b=0.20, h=0.40)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(1.75, 0.675), (2.6, 0.675)]))
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in
                       (("grelha_linha_atravessa_pilar_no_centroide", 0.0), ("grelha_nervurada_faixa_borda", 0.0),
                        *criterios)]
    return _gerar(proj, ed, cob)


def test_nervurada_no_padrao_vai_ao_g7():
    s = _nervurada()
    assert s.erros == []
    face = _unico(s, 1.65, 0.65)
    g7 = _unico(s, 1.75, 0.675)
    assert _vinculo(s, face) == []
    assert [{b.no_i, b.no_j} for b in _elos_g7(s)] == [{face.id, g7.id}]


def test_nervurada_com_criterio_0_volta_ao_g11():
    s = _nervurada(("grelha_laje_no_g7_da_viga", 0.0))
    (v,) = _vinculo(s, _unico(s, 1.65, 0.65))
    assert v.origem[0].motivo == "apoio_laje_grelha" and _elos_g7(s) == []
