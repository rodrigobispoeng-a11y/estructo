"""K.3d2: laje apoiada em pilar sem viga com o apoio G11 desligado; plastificação G13 e barras rígidas G14 dentro do
pilar (docs/validacao/parametros-calibracao.md, G11, G13 e G14; hipótese D-94).

Caso: o da grelha do pavimento (tests/test_grelha_pavimento.py), laje maciça 4,00 × 2,50 m, malha de 35 cm, com o P5
20 × 20 em (1,2; 1,2), dentro da laje e sem viga. O gerador põe as linhas x = 1,2 e y = 1,2 pelo centroide; elas param
nas faces do P5 em (1,2; 1,1), (1,2; 1,3), (1,1; 1,2) e (1,3; 1,2). Oráculos à mão em cada teste.
"""
import pytest

from estructo import criterios as cr
from estructo.analitico import grelha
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


def test_g11_por_face_sem_a_regra_do_pilar_no_meio_da_laje():
    """G11 = 1 com `grelha_pilar_sem_viga_no_centroide` = 0 (o padrão antes da D-1070): nenhum nó no centroide; S.3c-1
    (D-186, .GRE do TQS): cada linha que atravessa o P5 tem um apoio por face; CT-D1-0 (D-186): o pilar de 0,20 passa
    de 1,5 × 0,12 = 0,18, então cada face tem a sua mola, sem elo (valores em test_mola_g11_s3c): 4 apoios, nenhum
    elo."""
    proj, ed, cob, _l, p5 = _p5(("grelha_pilar_sem_viga_no_centroide", 0.0),
                                ("grelha_linha_atravessa_pilar_no_centroide", 0.0))    # D-1931 também desligada
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    do_p5 = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert len(do_p5) == 4 and all("G11" in v.mola_regra.regra and v.mola_regra.coeficientes for v in do_p5)
    assert _no_em(s, 1.2, 1.2) == []
    assert len([b for b in s.barras if b.tipo == "elo_rigido"]) == 0


@pytest.mark.usefixtures("elo_rigido_antes_d2419")   # D-2419: oráculo com o elo de corpo rígido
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


# --- D-1070 (R4 da ponte, 30/11/2026): pilar sem viga no meio da laje, como o .GRE do TQS V26 ---------------------------
# .GRE do Piso 1 do EST-TESTE-VALIDACAO (laje lisa de 20 cm, P7–P9 30 × 30 sem viga; G11 = 1 no LAJEPLAN, conferido pela
# ponte): um nó no centroide de cada pilar, «E E R» com 1208 tf·m/rad = 4·E·I·Σ/4; as linhas que atravessam o pilar
# chegam às faces e vão ao centroide por barras rígidas; na face, uma barra de 0,01 m com I/40. Com a cópia do edifício
# de G11 = 0, o .GRE saiu igual byte a byte. Só na pasta privada (tqs-rodadas).


def test_padrao_pilar_sem_viga_no_meio_da_laje_apoia_no_centroide():
    """Padrão (D-1070): o P5 está no meio da laje, sem viga: o mesmo modelo do G11 desligado. Um apoio só, no
    centroide (1,2; 1,2), Z preso e os giros do pilar inteiro: conta à mão (D-183), I = 0,20⁴/12 = 1,3333e-4 m⁴,
    lance de baixo de 3,00 m e nenhum acima, Σ = 1/3: k/E = 4 · 1,3333e-4 · (1/3) / 4 = 4,4444e-5 m³. As 4 faces sem
    vínculo, cada uma com um elo rígido até o centroide."""
    proj, ed, cob, _laje, p5 = _p5()
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    (centro,) = _no_em(s, 1.2, 1.2)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert v.no == centro.id and v.restricoes == (False, False, True, False, False, False)
    k = 4.0 * (0.20 ** 4 / 12.0) * (1.0 / 3.0) / 4.0
    assert {(a, b): x for a, b, x in v.mola_regra.coeficientes} == {("RX", "RX"): pytest.approx(k, rel=1e-9),
                                                                           ("RY", "RY"): pytest.approx(k, rel=1e-9)}
    for x, y in FACES:
        (no,) = _no_em(s, x, y)
        assert not any(w.no == no.id for w in s.vinculos)
    assert {b.tipo for b in _dentro_do_pilar(s, centro)} == {"elo_rigido"} and len(_dentro_do_pilar(s, centro)) == 4


def test_ponta_plastificada_de_1_cm_na_face_do_pilar_sem_viga():
    """K.3d5b (D-1071, substitui a inércia equivalente da D-1070 pela barra própria, como o .GRE do TQS V26): com
    `grelha_comprimento_plastificado_pilar` = 0,01 m (o padrão), a linha x = 1,2 ganha um nó 1 cm antes da face, em
    (1,2; 1,09), e a barra de 1 cm até a face (1,2; 1,10) tem a flexão dividida por 40 (G13): fatores (1; 1/40; 1/40)
    e a torção do G1 (1/6). O cruzamento com a linha y = 1,05 fica a 5 cm da face e não cria nó (D-1071): a barra
    anterior vai de y = 0,70 a 1,09, inteira (fatores 1)."""
    proj, ed, cob, _laje, _p = _p5()
    s = _gerar(proj, ed, cob)
    (face,) = _no_em(s, 1.2, 1.1)
    (ponta,) = _no_em(s, 1.2, 1.09)
    (antes,) = _no_em(s, 1.2, 0.70)
    assert not _no_em(s, 1.2, 1.05)
    (b,) = [b for b in s.barras if {b.no_i, b.no_j} == {face.id, ponta.id}]
    assert b.modificadores[0][1] == pytest.approx((1.0, 1 / 40, 1 / 40, 1 / 6))
    (b,) = [b for b in s.barras if {b.no_i, b.no_j} == {ponta.id, antes.id}]
    assert b.modificadores[0][1] == pytest.approx((1.0, 1.0, 1.0, 1 / 6))
    # sem ponta (critério 0): a barra de 0,70 à face fica inteira, sem nó em 1,09
    proj, ed, cob, _laje, _p = _p5(("grelha_comprimento_plastificado_pilar", 0.0))
    s = _gerar(proj, ed, cob)
    (face,) = _no_em(s, 1.2, 1.1)
    assert not _no_em(s, 1.2, 1.09)
    (antes,) = _no_em(s, 1.2, 0.70)
    (b,) = [b for b in s.barras if {b.no_i, b.no_j} == {face.id, antes.id}]
    assert b.modificadores[0][1] == pytest.approx((1.0, 1.0, 1.0, 1 / 6))


def test_pilar_sem_viga_na_borda_da_laje_continua_com_g11():
    """D-1070 só vale no meio da laje: os pilares dos cantos da laje lisa (test_laje_lisa_apoia_nos_pilares_g11, sem
    vigas) têm laje de um lado só e as linhas terminam neles; ficam com o apoio G11 por barra (8 apoios)."""
    from tests.test_grelha_pavimento import _caso as caso
    proj, ed, cob, _laje = caso(espacamento=0.5, vigas=())
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    assert len(s.vinculos) == 8 and all("G11" in v.mola_regra.regra for v in s.vinculos)


def test_momento_levado_ao_pilar_e_o_da_mola_do_centroide():
    """D-1070, causa do momento 4 a 6 vezes o do TQS nos P7–P9 da R4: com um apoio G11 por face, a reação de uma
    linha que passa fora do eixo do pilar ia ao pórtico com o momento de transporte F·e. Com o nó no centroide, o
    momento que a transferência leva ao pilar é só o da mola de giro: estática do corpo rígido (Beer e Johnston,
    *Estática*, 9.ª ed., 3.16), M = −k·θ no nó do centroide, com k = 4·E·I·Σ/4 da conta à mão (E do material do
    resultado, I = 0,20⁴/12, Σ = 1/3) e θ do solver; a força é a reação em Z."""
    from estructo.analitico import cargas, portico, transferencia as tr
    from estructo.analitico.solver import snapshot as ss
    proj, ed, cob, _laje, p5 = _p5()
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r = ss.resolver_snapshot(g, "PP")
    (centro,) = _no_em(g, 1.2, 1.2)
    e = r.modulos["C30"][0]
    k = 4.0 * e * (0.20 ** 4 / 12.0) * (1.0 / 3.0) / 4.0
    _ux, _uy, _uz, rx, ry, _rz = r.deslocamentos[centro.id]
    t = tr.transferir(cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)), [g])
    assert t.diagnosticos == ()
    barras = {b.id: b for b in t.portico.barras}
    f, m = [0.0] * 3, [0.0] * 3
    for c in t.portico.cargas_concentradas:
        b = barras[c.barra_id]
        if c.caso == "PP" and b.origem and b.origem[0].elemento_id == p5.id:
            f = [a + x for a, x in zip(f, c.forca)]
            m = [a + x for a, x in zip(m, c.momento)]
    assert f[2] == pytest.approx(-r.reacoes[centro.id][2], rel=1e-6)
    assert abs(ry) > 1e-6                                  # o P5 fora do meio da laje gira: o teste não é trivial
    assert m[0] == pytest.approx(k * rx, rel=1e-5, abs=1e-6)
    assert m[1] == pytest.approx(k * ry, rel=1e-5, abs=1e-6)


@pytest.mark.usefixtures("bordo_livre_antes_d2739")    # a linha extra na outra direção (não existe no TQS)
def test_linha_sobre_a_face_do_pilar_sem_viga_para_no_pilar_como_o_tqs():
    """K.3d5b (D-1070; .GRE do Piso 1 do EST-TESTE-VALIDACAO no TQS V26, P8 30 × 30 em (10; 5) com a linha x = 10,15
    sobre a face): a linha da malha que corre sobre a face do pilar sem viga no meio da laje conta como linha que o
    atravessa. Ela para nos cantos do pilar e chega ao centroide por barras rígidas, e o gerador não põe a linha extra
    pelo centroide nessa direção. Caso à mão: P5 20 × 20 em (1,5; 1,2), malha de 35 cm (linhas x = 1,40 e 1,75; y =
    1,05 e 1,40). Em x, a linha 1,40 corre sobre a face esquerda (x de 1,40 a 1,60): não há linha x = 1,5, e a linha
    x = 1,40 vai até (1,40; 1,10) e recomeça em (1,40; 1,30). Em y nenhuma linha passa pelo pilar (y de 1,10 a 1,30):
    a linha y = 1,2 pelo centroide continua, com faces em (1,40; 1,2) e (1,60; 1,2). Quatro elos rígidos ao centroide."""
    proj, ed, cob, _laje = _caso(espacamento=None)
    _pilar(ed, "P5", 1.5, 1.2, ed.pavimentos[0], ed.pavimentos[0])
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    (centro,) = _no_em(s, 1.5, 1.2)
    assert not [n for n in s.nos if abs(n.x - 1.5) < 1e-6 and n.id != centro.id]
    elos = _dentro_do_pilar(s, centro)
    assert {b.tipo for b in elos} == {"elo_rigido"}
    outros = {(round(s.no(n).x, 6), round(s.no(n).y, 6)) for b in elos for n in (b.no_i, b.no_j) if n != centro.id}
    assert outros == {(1.4, 1.1), (1.4, 1.3), (1.4, 1.2), (1.6, 1.2)}
    (a,), (b,) = _no_em(s, 1.4, 1.1), _no_em(s, 1.4, 1.3)
    assert not [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]
    assert not _no_em(s, 1.4, 1.2)[0].id in {w.no for w in s.vinculos}
    # sem a regra (critério 0, G11 por face): a linha x = 1,5 pelo centroide volta e a x = 1,40 corre inteira na face
    proj, ed, cob, _laje = _caso(espacamento=None)
    _pilar(ed, "P5", 1.5, 1.2, ed.pavimentos[0], ed.pavimentos[0])
    proj.criterios.append(Criterio("grelha_pilar_sem_viga_no_centroide", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _no_em(s, 1.5, 1.1) and _no_em(s, 1.5, 1.3)
    assert not _no_em(s, 1.4, 1.1)


def test_vizinha_do_pilar_sem_viga_tem_a_largura_da_malha_e_nao_cruza_junto_da_face():
    """K.3d5b (D-1071; .GRE do Piso 1 do EST-TESTE-VALIDACAO no TQS V26: todas as barras da laje lisa têm a largura
    da malha, 35 cm, e a linha y = 4,90 não tem nó no cruzamento com x = 9,80, 5 cm antes da face do P8). No caso do
    P5 (1,2; 1,2), 20 × 20: a linha x = 1,05 passa 5 cm à esquerda da face x = 1,10. A barra dela de y = 1,05 a 1,40
    (meio em 1,225, ao lado do pilar) tem a largura da malha, a mesma seção da barra de 0,35 a 0,70, longe do pilar
    (antes, 0,175 + 0,05 = 0,225 m). O cruzamento dela com a linha y = 1,2, que entra no pilar pela face x = 1,10, fica
    a 5 cm da face: sem nó em (1,05; 1,2), e a linha y = 1,2 vai de x = 0,70 a 1,09 e à ponta."""
    proj, ed, cob, _laje, _p = _p5()
    s = _gerar(proj, ed, cob)
    _sem_achado(s)
    assert not _no_em(s, 1.05, 1.2)
    (a,), (b,) = _no_em(s, 1.05, 1.05), _no_em(s, 1.05, 1.40)
    (junto,) = [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]
    (a,), (b,) = _no_em(s, 1.05, 0.35), _no_em(s, 1.05, 0.70)
    (longe,) = [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]
    assert junto.secao_id == longe.secao_id
    (a,), (b,) = _no_em(s, 0.70, 1.2), _no_em(s, 1.09, 1.2)
    assert [x for x in s.barras if {x.no_i, x.no_j} == {a.id, b.id}]


def test_g11_da_barra_com_a_outra_ponta_num_no_a_menos_da_precisao(monkeypatch):
    """D-2934 (P11 da OBRA-7, planta 07-TIPO-01): a outra ponta da barra que chega ao pilar cai num nó 0,9 mm fora da linha dela, menos
    que a precisão que junta os nós (2 mm). A direção é a da linha: as molas são as da barra reta. Antes ficava «sem fórmula» e a grelha
    não resolvia."""
    desligados = ("grelha_pilar_sem_viga_no_centroide", 0.0), ("grelha_linha_atravessa_pilar_no_centroide", 0.0)
    proj, ed, cob, _l, p5 = _p5(*desligados)

    def molas(s):
        return {v.no: v.mola_regra.coeficientes for v in s.vinculos if v.origem[0].elemento_id == p5.id}
    retas = molas(_gerar(proj, ed, cob))
    assert len(retas) == 4 and all(retas.values())
    original = grelha._Gerador.molas_g11

    def com_o_no_fora_da_linha(self):
        for b in self.barras:
            if b.tipo == "grelha_laje" and (b.no_i in self._g11_pilar) != (b.no_j in self._g11_pilar):
                no, outro = (b.no_i, b.no_j) if b.no_i in self._g11_pilar else (b.no_j, b.no_i)
                (xa, ya, _), (x, y, z) = self.nos[no]["xyz"], self.nos[outro]["xyz"]
                self.nos[outro]["xyz"] = (x + 0.0009, y, z) if abs(x - xa) < 1e-9 else (x, y + 0.0009, z) if abs(y - ya) < 1e-9 else (x, y, z)
        original(self)
    monkeypatch.setattr(grelha._Gerador, "molas_g11", com_o_no_fora_da_linha)
    tortas = molas(_gerar(proj, ed, cob))
    assert tortas == retas
