"""K.3d2: laje apoiada em pilar sem viga com o apoio G11 desligado; plastificação G13 e barras rígidas G14 dentro do
pilar (docs/validacao/parametros-calibracao.md, G11, G13 e G14; hipótese D-94).

Caso: o da grelha do pavimento (tests/test_grelha_pavimento.py), laje maciça 4,00 × 2,50 m, malha de 35 cm, com o P5
20 × 20 em (1,2; 1,2), dentro da laje e sem viga. O gerador põe as linhas x = 1,2 e y = 1,2 pelo centroide; elas param
nas faces do P5 em (1,2; 1,1), (1,2; 1,3), (1,1; 1,2) e (1,3; 1,2). Oráculos à mão em cada teste.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _de_tipo, _gerar, _no_em, _pilar

FACES = ((1.2, 1.1), (1.2, 1.3), (1.1, 1.2), (1.3, 1.2))


def _p5(*criterios):
    proj, ed, cob, laje = _caso(espacamento=None)
    p5 = _pilar(ed, "P5", 1.2, 1.2, ed.pavimentos[0], ed.pavimentos[0])
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob, laje, p5


def _dentro_do_pilar(s, centro):
    return [b for b in s.barras if centro.id in (b.no_i, b.no_j)]


def _sem_achado(s):
    assert s.erros == []
    assert not [d.codigo for d in s.diagnosticos if d.codigo.startswith("K6-")]


def test_padrao_g11_continua_com_apoio_por_barra():
    """Padrão do TQS V22 (G11 = 1): nenhum nó no centroide; S.3c-1 (D-186, .GRE do TQS): cada linha que atravessa o
    P5 tem um apoio por face; CT-D1-0 (D-186): o pilar de 0,20 passa de 1,5 × 0,12 = 0,18, então cada face tem a sua
    mola, sem elo (valores em test_mola_g11_s3c): 4 apoios, nenhum elo."""
    proj, ed, cob, _l, p5 = _p5()
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    do_p5 = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert len(do_p5) == 4 and all("G11" in v.mola_regra.regra and v.mola_regra.coeficientes for v in do_p5)
    assert _no_em(s, 1.2, 1.2) == []
    assert len([b for b in s.barras if b.tipo == "elo_rigido"]) == 0


def test_g11_desligado_com_barras_rigidas_g14():
    """G11 = 0, G14 = 1 (padrão): as 4 barras da laje terminam num nó comum de cada face (sem vínculo); de cada face
    ao centroide (1,2; 1,2), um elo rígido de 0,10 m; um só apoio, no centroide, preso em Z e com os giros do pilar
    inteiro (S.2b2b-4, "E E R" do .GRE do TQS; valores em test_mola_g7_s2b2b4)."""
    proj, ed, cob, laje, p5 = _p5(("grelha_apoio_laje_pilar_independente", 0.0))
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    (centro,) = _no_em(s, 1.2, 1.2)
    do_p5 = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert len(do_p5) == 1
    (v,) = do_p5
    assert v.no == centro.id and v.origem[0].motivo == "apoio_laje_grelha"
    assert {(a, b) for a, b, _k in v.mola_regra.coeficientes} == {("RX", "RX"), ("RY", "RY")}
    assert v.restricoes == (False, False, True, False, False, False)
    faces = []
    for x, y in FACES:
        (no,) = _no_em(s, x, y)
        assert not any(w.no == no.id for w in s.vinculos)
        faces.append(no.id)
    elos = _dentro_do_pilar(s, centro)
    assert len(elos) == 4 and {b.tipo for b in elos} == {"elo_rigido"}
    assert {(b.no_i if b.no_j == centro.id else b.no_j) for b in elos} == set(faces)
    assert all(b.secao_id == "" and b.material_id == "" for b in elos)
    assert {o.elemento_id for b in elos for o in b.origem} == {laje.id}
    # cada face: a barra da laje que chega + o elo
    for f in faces:
        assert sum(1 for b in s.barras if f in (b.no_i, b.no_j)) == 2


def test_g11_desligado_sem_g14_plastifica_g13():
    """G11 = 0, G14 = 0, G13 = 1: de cada face ao centroide, barra de laje com as inércias à flexão divididas pelo
    divisor de plastificação (40 no padrão: fator 1/40 = 0,025) e torção pelo G1 (1/6). Largura: a da última barra da
    linha antes da face. Na linha x = 1,2 a barra de y = 1,05 a 1,10 tem meio na y = 1,075, fora do pilar; vizinhas
    x = 1,05 e 1,40: 0,15/2 + 0,20/2 = 0,175. Seção 0,175 × 0,12."""
    proj, ed, cob, _l, _p = _p5(("grelha_apoio_laje_pilar_independente", 0.0), ("grelha_barras_rigidas_pilar", 0.0))
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    (centro,) = _no_em(s, 1.2, 1.2)
    dentro = _dentro_do_pilar(s, centro)
    assert len(dentro) == 4 and {b.tipo for b in dentro} == {"grelha_laje"}
    for b in dentro:
        ((_c, fatores),) = b.modificadores
        assert fatores == pytest.approx((1.0, 1 / 40, 1 / 40, 1 / 6))
        assert b.origem[0].motivo.endswith("_pilar")
    linha_x = [b for b in dentro if abs(s.no(b.no_i).x - 1.2) < 1e-9 and abs(s.no(b.no_j).x - 1.2) < 1e-9]
    assert len(linha_x) == 2 and all(b.largura_tributaria == pytest.approx(0.175) for b in linha_x)
    secao = next(x for x in s.secoes if x.id == linha_x[0].secao_id)
    assert dict(secao.dimensoes) == {"b": pytest.approx(0.175), "h": pytest.approx(0.12)}


def test_g11_desligado_sem_g13_nem_g14_barra_integral():
    """G11 = 0, G13 = 0, G14 = 0: o trecho dentro do pilar é barra de laje integral (fator 1 na flexão)."""
    proj, ed, cob, _l, _p = _p5(("grelha_apoio_laje_pilar_independente", 0.0), ("grelha_barras_rigidas_pilar", 0.0),
                                ("grelha_plastifica_lajes_pilar", 0.0))
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    (centro,) = _no_em(s, 1.2, 1.2)
    dentro = _dentro_do_pilar(s, centro)
    assert len(dentro) == 4
    assert all(b.modificadores[0][1][:3] == pytest.approx((1.0, 1.0, 1.0)) for b in dentro)


def test_g13_respeita_o_divisor_do_criterio():
    proj, ed, cob, _l, _p = _p5(("grelha_apoio_laje_pilar_independente", 0.0), ("grelha_barras_rigidas_pilar", 0.0),
                                ("grelha_divisor_plastificacao", 20.0))
    s = _gerar(proj, ed, cob)
    (centro,) = _no_em(s, 1.2, 1.2)
    assert all(b.modificadores[0][1][1] == pytest.approx(0.05) for b in _dentro_do_pilar(s, centro))


def test_laje_lisa_g11_desligado_um_apoio_por_pilar():
    """Sem vigas, malha de 0,50 m, 4 pilares nos cantos (caso de test_laje_lisa_apoia_nos_pilares_g11, que tem 8
    apoios G11). Com G11 = 0: em cada pilar chegam 2 linhas (as do contorno); um apoio por pilar, no centroide (o
    canto da laje), e 2 elos rígidos por pilar: 4 apoios e 8 elos."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=())
    proj.criterios.append(Criterio("grelha_apoio_laje_pilar_independente", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    assert len(s.vinculos) == 4 and all(v.mola_regra.coeficientes for v in s.vinculos)   # giros do pilar (S.2b2b-4)
    assert {(round(s.no(v.no).x, 6), round(s.no(v.no).y, 6)) for v in s.vinculos} == \
        {(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)}
    assert len(_de_tipo(s, "elo_rigido")) == 8


def test_parametros_registrados_e_criterios_no_catalogo():
    proj, ed, cob, _l, _p = _p5(("grelha_apoio_laje_pilar_independente", 0.0))
    s = _gerar(proj, ed, cob)
    par = {p.chave: p.valor for p in s.parametros}
    assert par["grelha_apoio_laje_pilar_independente"] == 0.0
    assert par["grelha_plastifica_lajes_pilar"] == 1.0 and par["grelha_barras_rigidas_pilar"] == 1.0
    for chave, padrao in (("grelha_apoio_laje_pilar_independente", 1.0), ("grelha_plastifica_lajes_pilar", 1.0),
                          ("grelha_barras_rigidas_pilar", 1.0)):
        d = cr.POR_CHAVE[chave]
        assert d.padrao == padrao and d.grupo == "Modelo de grelha" and "Análise" in d.elementos
