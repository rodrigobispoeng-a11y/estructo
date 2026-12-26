"""D-1931 (VI.10b3j): a linha de laje que ATRAVESSA o pilar vai ao nó do centroide também no pilar com viga.

Medido no .GRE do TQS V26 (arquivos só na pasta privada, VI10/C3): na OBRA-2 (Cobertura, FOR0004M.GRE) o P29 40 × 50
tem a VPROT101 passando dentro dele; a linha x = 14,35 da malha entra na face sul e sai na face norte, e os dois nós
de face (1667 e 1694) vão por barras rígidas ao nó 1693 do centroide, «E E R» (Z preso, giros do pilar). A linha
y = 11,55, que dentro do pilar bate na viga, tem o apoio G11 próprio (nó 1668, «E E E» com a mola de Z). O mesmo no
P7 35 × 80 da OBRA-11 (Superior, VPROT102). O Estructo dava G11 por face às duas pontas da linha que atravessa.

Caso montado (a laje e as vigas de borda de tests/test_grelha_pavimento.py, malha de 35 cm com origem em (0, 0)):
- P5 0,50 × 0,50 com centro em (2,05; 1,20): faces x = 1,80 e 2,30, y = 0,95 e 1,45;
- V5 20 × 50 em x = 2,25, de (2,25; 0) a (2,25; 2,5), passando dentro do P5; faixa da viga + folga (0,02 m):
  2,13 ≤ x ≤ 2,37.
Linhas da malha que tocam o P5 (oráculos à mão):
- x = 2,10 (3 cm fora da faixa da V5): entra pela face sul em (2,10; 0,95) e sai pela norte em (2,10; 1,45), com laje
  dos dois lados → atravessa: os dois nós de face, sem vínculo, ligados por elo rígido ao centroide (2,05; 1,20), que é
  o único apoio da laje no P5, Z preso e os giros do pilar inteiro (a mola do G11 desligado, D-183);
- y = 1,05 e y = 1,40: entram pela face oeste (x = 1,80) e, dentro do pilar, batem na faixa da V5 (x = 2,13) → não
  atravessam: G11 próprio em (1,80; 1,05) e (1,80; 1,40);
- x = 1,75 e 2,45 passam fora do pilar (1,75 < 1,80; 2,45 > 2,30).
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar

CENTRO = (2.05, 1.20)
FACES_ATRAVESSA = ((2.10, 0.95), (2.10, 1.45))
FACES_G11 = ((1.80, 1.05), (1.80, 1.40))


def _montar(*criterios):
    proj, ed, cob, laje = _caso(espacamento=None)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", *CENTRO, fund, fund, b=0.50, h=0.50)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(2.25, 0.0), (2.25, 2.5)]))
    # oráculos da D-91 do lado leste (as linhas y = 1,05 e 1,40 que chegam pela face x = 2,30 vão ao nó da V5): com a
    # laje no pilar antes da viga (D-1937, padrão 1) elas param na face leste com G11 próprio (2 apoios a mais)
    if not any(chave == "grelha_laje_no_pilar_antes_da_viga" for chave, _v in criterios):
        criterios += (("grelha_laje_no_pilar_antes_da_viga", 0.0),)
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob, laje, p5


def _apoios_da_laje(s, pilar):
    return [v for v in s.vinculos if v.origem[0].elemento_id == pilar.id and v.origem[0].motivo == "apoio_laje_grelha"]


def _unico(s, x, y):
    nos = _no_em(s, x, y)
    assert len(nos) == 1, f"({x}; {y}): {len(nos)} nós"
    return nos[0]


def test_criterio_no_catalogo_com_padrao_ligado():
    d = cr.POR_CHAVE["grelha_linha_atravessa_pilar_no_centroide"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_linha_que_atravessa_o_pilar_com_viga_vai_ao_centroide():
    """Padrão (critério 1): a linha x = 2,10 para nas faces sul e norte do P5; os dois nós de face, sem vínculo, vão
    por elo rígido ao nó do centroide, apoio com Z preso; as linhas y = 1,05 e 1,40, cortadas pela V5 dentro do P5,
    ficam com o G11 na face oeste. Apoios da laje no P5: 1 (centroide) + 2 (G11) = 3."""
    proj, ed, cob, laje, p5 = _montar()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    centro = _unico(s, *CENTRO)
    apoios = _apoios_da_laje(s, p5)
    assert len(apoios) == 3
    (vc,) = [v for v in apoios if v.no == centro.id]
    assert vc.restricoes == (False, False, True, False, False, False)
    assert "G11 desligado" in vc.mola_regra.regra
    assert {(a, b) for a, b, _k in vc.mola_regra.coeficientes} == {("RX", "RX"), ("RY", "RY")}
    faces = set()
    for x, y in FACES_ATRAVESSA:
        no = _unico(s, x, y)
        assert not any(v.no == no.id for v in s.vinculos)
        faces.add(no.id)
    elos = [b for b in s.barras if centro.id in (b.no_i, b.no_j)]
    assert {b.tipo for b in elos} == {"elo_rigido"}
    assert {(b.no_i if b.no_j == centro.id else b.no_j) for b in elos} == faces
    assert {o.elemento_id for b in elos for o in b.origem} == {laje.id}
    for x, y in FACES_G11:
        no = _unico(s, x, y)
        (v,) = [v for v in apoios if v.no == no.id]
        assert v.mola_regra.regra.startswith("G11:")


def test_criterio_desligado_volta_ao_g11_por_face():
    """Critério 0: a linha x = 2,10 tem um apoio G11 em cada face e não há nó no centroide; 4 apoios G11."""
    proj, ed, cob, _l, p5 = _montar(("grelha_linha_atravessa_pilar_no_centroide", 0.0))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _no_em(s, *CENTRO) == []
    apoios = _apoios_da_laje(s, p5)
    assert len(apoios) == 4 and all(v.mola_regra.regra.startswith("G11:") for v in apoios)
    assert {(round(s.no(v.no).x, 6), round(s.no(v.no).y, 6)) for v in apoios} == set(FACES_ATRAVESSA) | set(FACES_G11)
    assert not [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo.endswith("_pilar")]


@pytest.mark.parametrize("vinculo", ["Articulado independente", "Elástico independente"])
def test_so_no_vinculo_conforme_criterios(vinculo):
    """Pilar com vínculo próprio (não «Conforme critérios»): a regra não age, como a D-1070."""
    proj, ed, cob, _l, p5 = _montar()
    p5.vinculo = vinculo
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo.endswith("_pilar")]
