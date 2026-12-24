"""PRE.16c (24/12/2026, D-2821): a prancha de armadura da viga pré-moldada por peça.

Contas à mão com a viga 20 × 70 da obra de referência (5,55 m com dentes de 25 × 35) e cobrimento de 2,5 cm:
- barra de cima, na peça inteira: 555 − 5 = 550 cm, mais duas dobras de 12 cm em ø 10 = 574;
- barra de baixo e de pele, só no corpo: 555 − 2 × 25 − 5 = 500 cm; ø 16 com dobras de 19 = 538;
- estribo da alma: 2 × (15 + 65) + 15 = 175 cm em ø 5 (o da prancha de referência); no dente,
  2 × (15 + 30) + 15 = 105 cm, e 176 cm em ø 6,3.
"""
import pytest
from test_peca_pre_moldada_pre4 import portico
from test_viga_peca_unica_pre16c import _dados

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import relacao_prancha as rp
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.vigas import peca_unica as pv

DENTES = dict(dente_inicio_c=0.25, dente_fim_c=0.25, dente_inicio_h=0.35, dente_fim_h=0.35)


def _edificio(xs=(0.0, 5.99), b=0.20, h=0.70, **campos):
    p, e = portico(pontos=((xs[0], 0.0), (xs[-1], 0.0)), xs=xs, b=b, h=h)
    viga = e.pavimentos[1].vigas[0]
    for campo, valor in {**DENTES, **campos}.items():
        setattr(viga, campo, valor)
    return p, e


def _pecas(e):
    return [x for x in pc.pecas(e) if x.elemento == "viga"]


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.quantidade]


def _sem_forma(p):
    next(c for c in p.criterios if c.chave == "pre_moldados_forma_com_armadura").valor = False


@pytest.fixture(scope="module")
def processado():
    p, e = _edificio()
    grelhas = {}
    docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    return p, e, grelhas, docs, avisos


def test_barras_estribos_e_pontas_da_peca_de_referencia():
    _p, e = _edificio()
    peca = _pecas(e)[0]
    assert peca.comprimento == pytest.approx(5.55) and peca.no_eixo == pytest.approx((0.22, 0.0, 5.99))
    doc = vpd.documento(e, [va.PecaArmada(peca, pv.armar(_dados()))])
    por_marca = {}
    for f in _ferros(doc):
        por_marca.setdefault(f.marca, []).append((f.bitola, f.quantidade, f.comprimento_cm))
    assert por_marca[1] == [(10.0, 2, 574)] and por_marca[2] == [(6.3, 10, 500)] and por_marca[3] == [(16.0, 3, 538)]
    assert por_marca[4] == [(5.0, 39, 175)]
    # as duas pontas iguais repetem os números: dente c/5 e suspensão
    assert por_marca[8] == [(5.0, 5, 105)] * 2 and por_marca[9] == [(6.3, 5, 176)] * 2
    textos = _textos(doc)
    assert {"DETALHE INICIAL", "DETALHE FINAL", "N4 23 C/12.5", "(283)", "(Costela)"} <= set(textos)
    assert textos.count("VP1") == 2 and doc.escala == 50


@pytest.mark.parametrize("forma,b,h", [("Retangular", 0.30, 0.60), ("I", 0.40, 0.80), ("T", 0.60, 0.60),
                                       ("T invertido", 0.60, 0.60), ("L invertido", 0.50, 0.60)])
def test_secoes_do_modelo_sem_sobreposicao(forma, b, h):
    dentes = {k: 0.0 for k in DENTES} if forma == "T" else {}
    p, e = _edificio((0.0, 8.0), b, h, secao_peca=forma, **dentes)
    _sem_forma(p)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert [d.aplicacao["tipo"] for d in docs] == ["viga_peca"], avisos
    assert pdt.sobreposicoes(docs[0]) == []
    assert docs[0].aplicacao["flexao"]["mrd"] >= docs[0].aplicacao["flexao"]["msd"]


def test_do_modelo_sai_por_peca_sem_a_tarja(processado):
    _p, e, _g, docs, avisos = processado
    assert [(d.nome, d.aplicacao["marca"], d.pavimento_id) for d in docs] == [("V1", "VP1", "")]
    assert not any("NÃO CALCULADA" in t for t in _textos(docs[0]))
    assert not any("As,min" in a for a in avisos)               # os da seção b × h não valem para a peça
    assert docs[0].aplicacao["vigas"] == [e.pavimentos[1].vigas[0].id]


def test_folha_nao_repete_a_forma(processado):
    _p, e, _g, docs, _av = processado
    guardados, e.documentos = e.documentos, docs + pd.documentos(e)
    try:
        livres = [d.nome for x in gf._livres(e, gf.PRE_MOLDADOS, None).values() for d in x]
        assert sorted(livres) == ["P1", "V1"]        # a fôrma dos pilares, sem a armadura deles aqui, e só a armadura da viga
        assert rp._marca(docs[0]) == "VP1"
    finally:
        e.documentos = guardados


def test_refazer_pelo_calculo_com_a_grelha_guardada(processado):
    p, e, grelhas, docs, _av = processado
    from estructo.modelo import comandos as cm
    guardados, e.documentos = e.documentos, list(docs)
    try:
        dif = detalhar.refazer_pelo_calculo(p, e, docs[0].id, grelhas=grelhas)
        assert isinstance(dif, cm.Diferenca)
    finally:
        e.documentos = guardados


def test_vaos_iguais_no_mesmo_desenho_e_diferentes_em_outro():
    p, e = _edificio((0.0, 6.0, 12.0))
    docs, _av = detalhar.gerar(p, e, ("vigas",))
    assert [(d.nome, d.multiplicador) for d in docs] == [("V1-1=V1-2", 2)] and "2X" in _textos(docs[0])
    p, e = _edificio((0.0, 6.0, 13.0))
    docs, _av = detalhar.gerar(p, e, ("vigas",))
    assert [(d.nome, d.aplicacao["marca"]) for d in docs] == [("V1-1", "VP1"), ("V1-2", "VP2")]


def test_aviso_de_momento_na_ligacao():
    """A viga solta sai articulada do pórtico (PRE.6a) e não há o que avisar; a engastada na montagem leva momento no pilar do
    meio, e a peça continua armada como biapoiada, com o aviso."""
    p, e = _edificio((0.0, 6.0, 12.0))
    _docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert not any("biapoiadas" in a for a in avisos)
    p, e = _edificio((0.0, 6.0, 12.0), capa_ligacao=el.NA_MONTAGEM)
    next(c for c in p.criterios if c.chave == "pre_moldados_engaste_vigas").valor = 1.0
    _docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert any("biapoiadas" in a and "V1-1, V1-2" in a for a in avisos)


def test_peca_fora_do_calculo_fica_no_detalhe_por_viga():
    p, e = _edificio((0.0, 8.0), 0.50, 0.60, secao_peca="Calha", **{k: 0.0 for k in DENTES})
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert [d.aplicacao["tipo"] for d in docs] == ["viga"]
    assert any("sem a armadura por peça" in a and "calha" in a for a in avisos)
    assert any("NÃO CALCULADA" in t for t in _textos(docs[0]))


def test_peca_que_nao_atende_nunca_sai_armada():
    """2.000 kN/m em 5,55 m: a biela do dente de 20 × 35 não resiste."""
    p, e = _edificio()
    e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada(valor=2000.0))
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert [d.aplicacao["tipo"] for d in docs] == ["impossivel_dimensionar"] and not _ferros(docs[0])
    assert any("impossível dimensionar (" in a for a in avisos)


def test_moldado_no_local_nao_muda():
    p, e = portico(tipo=pm.MOLDADA_NO_LOCAL)
    docs, _av = detalhar.gerar(p, e, ("vigas",))
    assert [d.aplicacao["tipo"] for d in docs] == ["viga"]


def test_barra_de_mais_de_12_m_sai_emendada():
    """14,96 m de peça: as barras saem em dois pedaços, metade com o comprido de cada lado."""
    p, e = _edificio((0.0, 15.4), 0.30, 1.10)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert [d.aplicacao["tipo"] for d in docs] == ["viga_peca"], avisos
    assert max(f.comprimento_cm for f in _ferros(docs[0])) <= 1200
    assert any("emendadas" in a for a in avisos)
    a = docs[0].aplicacao
    de_baixo = [f for f in _ferros(docs[0]) if f.tipo == "reto" and f.pontos[-1][1] > f.pontos[-2][1] + 0.01]
    assert de_baixo and a["flexao"]["mrd"] >= a["flexao"]["msd"]
    _sem_forma(p)
    assert pdt.sobreposicoes(detalhar.gerar(p, e, ("vigas",))[0][0]) == []


@pytest.mark.parametrize("forma,b,h", [("Retangular", 0.20, 0.70), ("I", 0.40, 0.80), ("L invertido", 0.50, 0.60)])
@pytest.mark.parametrize("vao", [12.2, 12.6, 13.0])
def test_emenda_em_vao_pouco_maior_que_a_barra(forma, b, h, vao):
    p, e = _edificio((0.0, vao), b, h, secao_peca=forma, **{k: 0.0 for k in DENTES})
    _sem_forma(p)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert docs[0].aplicacao["tipo"] == "viga_peca", avisos
    assert max(f.comprimento_cm for f in _ferros(docs[0])) <= 1200
    assert pdt.sobreposicoes(docs[0]) == []


def test_estribo_do_trecho_engrossado_na_prancha():
    p, e = _edificio((0.0, 8.0), 0.40, 0.80, secao_peca="I", peca_macico=1.5)
    _sem_forma(p)
    doc, = detalhar.gerar(p, e, ("vigas",))[0]
    estribos = {f.comprimento_cm for f in _ferros(doc) if f.tipo == "estribo"}
    assert {180, 236} <= estribos      # ø 6,3: 2 × (7 + 75) + 16,3 na alma de 12 e 2 × (35 + 75) + 16,3 no trecho de 40
    assert pdt.sobreposicoes(doc) == []


@pytest.mark.parametrize("com_dente", [True, False])
@pytest.mark.parametrize("macico", [0.45, 0.50, 0.60, 0.70, 0.80])
def test_faixa_curta_de_estribos_leva_chamada(com_dente, macico):
    p, e = _edificio((0.0, 8.0), 0.40, 0.80, secao_peca="I", peca_macico=macico, **({} if com_dente else {k: 0.0 for k in DENTES}))
    _sem_forma(p)
    doc, = detalhar.gerar(p, e, ("vigas",))[0]
    assert doc.aplicacao["tipo"] == "viga_peca" and pdt.sobreposicoes(doc) == []


@pytest.mark.parametrize("vao, forma, b, h", [(5.99, "Retangular", 0.20, 0.70), (8.0, "I", 0.40, 0.80), (13.0, "Retangular", 0.30, 0.90)])
def test_negativas_acima_da_peca_e_as_outras_abaixo(vao, forma, b, h):
    """Eng. Rodrigo, 24/12/2026: a armadura negativa sai acima do gabarito, como nas vigas em concreto armado. Na peça de 13 m as
    barras emendadas seguem a mesma regra. O fundo da peça fica em y = 0 e o topo, na altura dela."""
    p, e = _edificio((0.0, vao), b, h, secao_peca=forma)
    _sem_forma(p)
    doc = detalhar.gerar(p, e, ("vigas",))[0][0]
    peca = _pecas(e)[0]
    retas = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"]
    acima = [f for f in retas if min(y for _x, y in f.pontos) > peca.trechos[0].v1]
    abaixo = [f for f in retas if max(y for _x, y in f.pontos) < 0.0]
    assert acima and abaixo and len(acima) + len(abaixo) == len(retas)
    assert 1 in {f.marca for f in acima} and 1 not in {f.marca for f in abaixo}
    dobras_para_baixo = [f for f in acima if len(f.pontos) > 2]
    assert dobras_para_baixo and all(f.pontos[0][1] <= max(y for _x, y in f.pontos) for f in dobras_para_baixo)
    faixa = next(o.anotacao for o in doc.objetos if o.anotacao is not None and "C/" in o.anotacao.texto
                 and o.anotacao.texto.startswith("N") and o.anotacao.pontos[0][1] > 0.0)
    assert faixa.pontos[0][1] < min(y for f in acima for _x, y in f.pontos)      # os estribos entre a peça e as negativas
    assert pdt.sobreposicoes(doc) == []
