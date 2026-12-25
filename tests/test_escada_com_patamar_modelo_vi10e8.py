"""VI.10e8: os lances e o patamar solto achados no modelo do edifício e armados num detalhe só.

Edifício à mão (medidas no próprio modelo, conferidas em cada teste):
- em U: Térreo (cota 0) e Tipo (cota 3,06, 5 repetições de 3,06 m). E1 sobe em +y de (1; 2) a (1; 4,24), 9 espelhos de 17 cm e 8 pisos
  de 28; o patamar LP, 1,20 × 2,40 m, h 15, vai de y = 4,24 a 5,44 com x de 0,40 a 2,80; E2 volta de (2,2; 4,24) a (2,2; 2). Quem sobe
  vira à direita (de +y para −y passando por +x). As pontas de fora encostam na borda y = 2 da laje do piso, h 12, sem apoio lançado;
- em L: E3 sobe em +x até o patamar LQ no pavimento de baixo e E4 sai dele em +y no pavimento de cima até a viga VT.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import escada_com_patamar as ecp
from estructo.modelo import Edificio, NivelAuxiliar, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el

def _cargas(q=3.0):
    return [el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", q, "uso")]


def em_u(espelho=0.17, h_patamar=0.15, q=3.0, contorno=None):
    H = 18 * espelho
    ed = Edificio("U", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, H, "Térreo"), Pavimento("Tipo", H, H, "Tipo", repeticoes=5)])
    ter, tipo = ed.pavimentos
    piso = [(-2.0, -1.0), (5.0, -1.0), (5.0, 2.0), (-2.0, 2.0)]
    ter.lajes.append(el.Laje("L1", id="ter1", contorno=piso, espessura=0.12))
    tipo.niveis_auxiliares = [NivelAuxiliar(1, H / 2, "Patamar")]
    tipo.lajes += [el.Laje("L1", id="tipo1", contorno=piso, espessura=0.12),
                   el.Laje("LP", id="LP", contorno=contorno or [(0.4, 4.24), (2.8, 4.24), (2.8, 5.44), (0.4, 5.44)], espessura=h_patamar,
                           nivel_auxiliar=1, cargas=_cargas(q))]
    comuns = dict(largura=1.20, espessura=0.12, espelho=espelho, piso=0.28, cargas=_cargas(q))
    tipo.escadas += [el.Escada("E1", id="E1", pontos=[(1.0, 2.0), (1.0, 4.24)], desnivel_inicio=H, desnivel_fim=H / 2, **comuns),
                     el.Escada("E2", id="E2", pontos=[(2.2, 4.24), (2.2, 2.0)], desnivel_inicio=H / 2, desnivel_fim=0.0, **comuns)]
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]), ed


def em_l():
    """E3 no pavimento de baixo (8 espelhos de 17 cm, 7 pisos de 28 = 1,96 m) e E4 no de cima (10 espelhos, 9 pisos = 2,52 m)."""
    ed = Edificio("L", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 1.0, "Tipo"), Pavimento("Médio", 1.0, 2.06, "Tipo"),
                                                  Pavimento("Térreo", 3.06, 3.0, "Tipo")])
    sub, med, ter = ed.pavimentos
    sub.vigas.append(el.Viga("VP", id="VP", b=0.20, h=0.50, pontos=[(-0.10, -2.0), (-0.10, 2.0)]))
    ter.vigas.append(el.Viga("VT", id="VT", b=0.20, h=0.40, pontos=[(0.0, 3.22), (5.0, 3.22)]))
    med.niveis_auxiliares = [NivelAuxiliar(1, -0.36, "Patamar")]               # cota 1,36 = 8 · 0,17
    med.lajes.append(el.Laje("LQ", id="LQ", contorno=[(1.96, -0.6), (3.46, -0.6), (3.46, 0.6), (1.96, 0.6)], espessura=0.15, nivel_auxiliar=1,
                             cargas=_cargas()))
    comuns = dict(espessura=0.14, espelho=0.17, piso=0.28, cargas=_cargas())
    med.escadas.append(el.Escada("E3", id="E3", pontos=[(0.0, 0.0), (1.96, 0.0)], largura=1.20, desnivel_inicio=1.0, desnivel_fim=-0.36, **comuns))
    ter.escadas.append(el.Escada("E4", id="E4", pontos=[(2.71, 0.6), (2.71, 3.12)], largura=1.50, desnivel_inicio=1.70, desnivel_fim=0.0, **comuns))
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]), ed


# ------------------------------------------------------------------------------------------------------------ o conjunto
def test_u_achado_no_modelo():
    _p, ed = em_u()
    (c,), sem = ecp.conjuntos(ed)
    assert not sem and c.nome == "E1/E2 E PATAMAR LP" and c.direita
    e = c.escada
    assert (e.tipo, e.degraus, e.degraus_2) == ("Em U", 9, 9)
    assert (e.largura, e.b2, e.patamar, e.vao_central) == pytest.approx((1.2, 1.2, 1.2, 0.0))
    assert (e.planta_1, e.espessura, e.espessura_patamar, e.espelho) == pytest.approx((2.24, 0.12, 0.15, 0.17))
    assert (*c.pe, *c.chegada) == pytest.approx((1.0, 2.0, 2.2, 2.0))


def test_apoios_do_u_sao_as_lajes_do_piso():
    """Sem apoio lançado: a laje L1 (h 12) de y = −1 a 2, até 1,50 m dela; no topo, mais o último piso, que já é a chegada."""
    _p, ed = em_u()
    (c,), _sem = ecp.conjuntos(ed)
    e, _par, avisos = ecp.dados(ed, c)
    assert not avisos and (e.revestimento, e.acidental, e.apoio_pe, e.apoio_topo) == (1.0, 3.0, "Apoiado", "Apoiado")
    pe, topo, avisos = ecp.apoios(ed, c, e)
    assert not avisos
    assert (pe.laje, pe.nome, pe.altura, pe.largura, pe.dentro) == (True, "L1", 0.12, pytest.approx(1.5), 0.0)
    assert (topo.laje, topo.altura, topo.largura, topo.dentro) == (True, 0.12, pytest.approx(1.78), pytest.approx(0.28))


def test_l_em_dois_pavimentos_com_larguras_diferentes():
    _p, ed = em_l()
    (c,), sem = ecp.conjuntos(ed)
    assert not sem and c.pavimento.nome == "Médio" and not c.direita                 # de +x para +y: à esquerda
    e = c.escada
    assert (e.tipo, e.degraus, e.degraus_2, e.vao_central) == ("Em L", 8, 10, 0.0)
    assert (e.largura, e.b2, e.patamar_x, e.patamar_y) == pytest.approx((1.2, 1.5, 1.5, 1.2))
    assert (*c.pe, *c.chegada) == pytest.approx((0.0, 0.0, 2.71, 3.12))
    pe, topo, avisos = ecp.apoios(ed, c, ecp.dados(ed, c)[0])
    assert not avisos
    # a viga VP, 20 cm, encosta no pé; a VT, de y = 3,12 a 3,32, começa no último espelho, 28 cm antes do fim dos 10 pisos
    assert (pe.nome, pe.largura, pe.dentro) == ("VP", pytest.approx(0.20), pytest.approx(0.0))
    assert (topo.nome, topo.largura, topo.dentro, topo.altura) == ("VT", pytest.approx(0.20), pytest.approx(0.28), 0.40)


def test_patamar_importado_pela_metade_vale_o_retangulo():
    _p, ed = em_u(contorno=[(0.4, 4.24), (2.8, 4.24), (2.8, 5.44)])
    (c,), _sem = ecp.conjuntos(ed)
    assert (c.escada.patamar, c.escada.patamar_y) == pytest.approx((1.2, 2.4))


def _espessura(ed):
    ed.pavimentos[1].escadas[1].espessura = 0.14


def _mais_largo(ed):
    ed.pavimentos[1].lajes[1].contorno = [(0.4, 4.24), (3.6, 4.24), (3.6, 5.44), (0.4, 5.44)]


def _recortado(ed):
    ed.pavimentos[1].lajes[1].contorno = [(0.4, 4.24), (2.8, 4.24), (2.8, 5.44), (1.6, 5.44), (1.6, 5.0), (0.4, 5.0)]


def _um_lance(ed):
    del ed.pavimentos[1].escadas[1]


@pytest.mark.parametrize("mexe, motivo", [(_espessura, "espessuras diferentes"), (_mais_largo, "passa da largura dos lances"),
                                          (_recortado, "não é um retângulo"), (_um_lance, "1 lances chegam nele")])
def test_o_que_o_motor_nao_calcula_fica_com_os_detalhes_de_antes_e_aviso(mexe, motivo):
    proj, ed = em_u()
    mexe(ed)
    feitos, ((pav, laje, porque),) = ecp.conjuntos(ed)
    assert not feitos and laje.nome == "LP" and motivo in porque
    docs, avisos = dtl.gerar(proj, ed, ("escadas",))
    assert {d.nome.split(" ")[0] for d in docs} == {e.nome for e in ed.pavimentos[1].escadas}
    assert any("LP: patamar sustentado só pelos lances, sem armadura" in a for a in avisos)


# ------------------------------------------------------------------------------------------------------------- o detalhe
@pytest.fixture(scope="module")
def u_gerado():
    proj, ed = em_u()
    resumos = {}
    docs, avisos = dtl._escadas(proj, ed, resumos)
    return proj, ed, docs, avisos, resumos


def test_um_detalhe_so_para_os_tres(u_gerado):
    from estructo.desenho import colisao_textos as ct
    _proj, ed, docs, avisos, resumos = u_gerado
    (doc,) = docs
    tipo = ed.pavimentos[1]
    assert (doc.nome, doc.multiplicador, doc.pavimento_id) == ("E1/E2 E PATAMAR LP", 5, tipo.id)
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None]
    assert next(a for a in textos if a.texto == doc.nome).altura_texto == 4.0
    assert {"E1", "E2", "LP", "5X"} <= {a.texto for a in textos}
    assert not ct.colisoes(doc)
    assert {p["vista"] for p in doc.aplicacao["pecas"]} == {"Lance 1", "Lance 2", "Patamar"}
    assert doc.aplicacao["conjunto"] == {"lances": ["E1", "E2"], "patamar": "LP"}
    assert any("tf na horizontal" in a for a in avisos)
    (r,) = resumos.values()
    assert (r.escada_id, r.nome, r.ok) == ("E1", doc.nome, True)


def test_empuxo_pelo_equilibrio(u_gerado):
    """As duas pontas ficam na mesma linha da planta (x = 0 do motor), uma 2·h1 = 3,06 m acima da outra, e são rotuladas: a soma dos
    momentos em torno da linha do pé só tem as cargas e o empuxo do topo, H · 2·h1 = 2·(lance · 1,12 + meio patamar · 2,84). Lance:
    1,2 × 2,24 m, 25·0,12/cos β + 25·0,17/2 + 4,0 kN/m², com a laje na corda do pé à borda do patamar (tg β = 1,53/2,24, D-3000); meio
    patamar: 1,2 × 1,2 m, 25·0,15 + 4,0 kN/m²."""
    from estructo.escadas_especiais import analise as an
    _proj, ed, *_ = u_gerado
    (c,), _sem = ecp.conjuntos(ed)
    e, _par, _av = ecp.dados(ed, c)
    incl = math.hypot(1.53, 2.24) / 2.24
    lance = 1.2 * 2.24 * (25 * 0.12 * incl + 25 * 0.17 / 2 + 4.0)
    meio = 1.2 * 1.2 * (25 * 0.15 + 4.0)
    h = (lance * 1.12 + meio * 2.84) / 1.53
    _m, casos = an.analisar(e, tamanho=0.20)
    hx, hy = (sum(casos[k].reacoes["topo"][0][i] for k in ("G", "Q")) for i in (0, 1))
    assert abs(hx) == pytest.approx(h, rel=1e-3)
    assert ecp.empuxo(e) == pytest.approx(math.hypot(h, hy), rel=0.01)


def test_liga_com_o_modelo(u_gerado):
    """Posição do 3D (o pé do 1º lance, a −H da cota do pavimento, girado de 90°), o detalhe conferido contra a fôrma e a folha
    marcada quando muda o segundo lance ou o patamar."""
    from types import SimpleNamespace

    from estructo.bim import posicao_detalhe as pd
    from estructo.conferencia import forma_armacao as fa
    from estructo.modelo import invalidacao as iv
    _proj, ed, (doc,), *_ = u_gerado
    (p,) = pd.posicao_analitica(ed, doc)["elementos"]
    assert (p["id"], p["x"], p["y"], p["z"], p["angulo"]) == ("E1", *(pytest.approx(v) for v in (1.0, 2.0, -3.06, math.pi / 2)))
    assert set(fa._referencias(doc)) == {("escada", "E1"), ("escada", "E2"), ("laje", "LP")}
    for ident, tipo in (("E2", "Escada"), ("LP", "Laje")):
        assert iv._detalha(doc, SimpleNamespace(id=ident, tipo=tipo, pavimento_id="outro"), "")
    assert not iv._detalha(doc, SimpleNamespace(id="tipo1", tipo="Laje", pavimento_id="outro"), "")


def test_3d_dentro_do_concreto_e_sem_choque(u_gerado):
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    _proj, _ed, (doc,), *_ = u_gerado
    c = co.do_documento(doc)
    assert len({b.marca for b in c.barras}) == len(doc.aplicacao["pecas"])
    ys = [q[1] for b in c.barras for q in b.pontos]
    assert min(ys) > -1.8 and max(ys) < 0.6                                        # vira à direita: o 2º lance em y negativo
    assert oc.verificar(c.barras, c.hospedeiros, c.contatos) == []


def test_3d_do_l_so_com_encontros_das_duas_direcoes():
    """No L os encontros que sobram são de barras das duas direções no patamar, como nas escadas em L lançadas inteiras (D-2803)."""
    import numpy as np

    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    _p, ed = em_l()
    (c,), _sem = ecp.conjuntos(ed)
    doc, _avisos = ecp.documento(ed, c)
    k = co.do_documento(doc)
    achados = oc.verificar(k.barras, k.hospedeiros, k.contatos)
    direcao = {b.id: np.subtract(*np.array(b.pontos)[[-1, 0], :2]) for b in k.barras if b.uso != "estribo"}
    assert len(achados) <= 2
    for o in achados:
        a, b = (direcao[i] / np.linalg.norm(direcao[i]) for i in o.ids)
        assert abs(a @ b) < 1e-6


def test_memoria_diz_a_espessura_do_patamar(u_gerado):
    from estructo.aplicacoes import memorias
    _proj, _ed, (doc,), *_ = u_gerado
    texto = str(memorias.memoria_escada_especial(doc).secoes[0])
    assert "12 cm; patamar, 15 cm" in texto


def test_impossivel_dimensionar_o_conjunto():
    proj, ed = em_u(q=30.0)
    (doc,), avisos = dtl.gerar(proj, ed, ("escadas",))
    assert doc.nome == "E1/E2 E PATAMAR LP" and any("impossível dimensionar" in a for a in avisos)
    assert any(o.anotacao is not None and "IMPOSSÍVEL" in o.anotacao.texto for o in doc.objetos)


def test_patamar_do_ldf_com_tres_vertices():
    """OBRA-7: o patamar vem do LDF com três nós; o TQS calcula o retângulo."""
    from estructo.tqs.importar_ldf import _patamares_pela_metade
    _p, ed = em_u(contorno=[(0.4, 4.24), (2.8, 4.24), (2.8, 5.44)])
    tipo, avisos = ed.pavimentos[1], []
    _patamares_pela_metade(tipo, "Tipo", avisos)
    assert sorted((round(x, 6), round(y, 6)) for x, y in tipo.lajes[1].contorno) == [p for p in ((0.4, 4.24), (0.4, 5.44), (2.8, 4.24), (2.8, 5.44))]
    assert len(avisos) == 1
    # sem lance na cota dele, o triângulo fica como veio
    _p, ed = em_u(contorno=[(0.4, 4.24), (2.8, 4.24), (2.8, 5.44)])
    ed.pavimentos[1].escadas.clear()
    _patamares_pela_metade(ed.pavimentos[1], "Tipo", avisos)
    assert len(ed.pavimentos[1].lajes[1].contorno) == 3


# ------------------------------------------------------------------------------------------- achados da revisão independente
def test_barra_de_cima_curta_cobre_o_corte_do_calculo(u_gerado):
    """O corte do cálculo é fração do lance analisado, 8 pisos de 28 = 2,24 m, e não dos 9 do desenho. No topo do 1º lance e no topo e no pé do
    2º, a barra curta passa do corte pelo menos aℓ + ℓb, medidos na rampa: a horizontal deles é (aℓ + ℓb) · cos β."""
    from estructo.aplicacoes import escada_especial_armacao as ea
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.escadas_especiais import dimensionamento as di
    _proj, ed, *_ = u_gerado
    (c,), _sem = ecp.conjuntos(ed)
    e, par, _av = ecp.dados(ed, c)
    r = em.dimensionar(e, par)
    _r, arm, _motivo = em.armar(r, *ecp.apoios(ed, c, e)[:2])
    cos, vistas = 0.28 / math.hypot(0.28, 0.17), 0
    for p in arm.barras:
        if p.vista not in ("Lance 1", "Lance 2") or not p.familia.startswith("superior") or not p.familia.endswith((" pé", " topo")):
            continue
        x, vistas = arm.resultado.malha(p.vista, 1, "superior"), vistas + 1
        alem = di.comprimento_alem_do_corte(e, par, p.bitola, arm.resultado.malha(p.vista, 2, "inferior").bitola) * cos
        if p.familia.endswith("topo"):
            assert min(s for s, _z in p.pontos) == pytest.approx(x.corte[1] * 2.24 - alem, abs=1e-6)
        else:
            assert max(s for s, _z in p.pontos) == pytest.approx(x.corte[0] * 2.24 + alem, abs=1e-6)
    assert vistas and ea.lances(e)[0].L == pytest.approx(2.52)


def _lance_largo(ed):
    ed.pavimentos[1].escadas[1].largura = 1.60


def _lance_estreito(ed):
    for e, x in zip(ed.pavimentos[1].escadas, (1.02, 2.18)):
        e.largura, e.pontos = 1.16, [(x, y) for _x, y in e.pontos]


def _parede(ed):
    ed.pavimentos[1].lajes[1].cargas_lineares = [el.CargaLinearLaje(natureza="Permanente", valor=10.0, pontos=[(0.4, 5.4), (2.8, 5.4)])]


def _pontual(ed):
    ed.pavimentos[1].cargas_pontuais = [el.CargaPontual(pontos=[(1.6, 5.0)], permanente=[0.0, 0.0, 10.0, 0.0, 0.0])]


@pytest.mark.parametrize("mexe, motivo", [(_lance_largo, "cm do patamar para chegar"), (_lance_estreito, "mais estreito que os 120 cm"),
                                          (_parede, "carga linear ou concentrada"),
                                          (_pontual, "carga linear ou concentrada")])
def test_carga_ou_largura_fora_do_calculo_nao_passa_calada(mexe, motivo):
    _proj, ed = em_u()
    mexe(ed)
    feitos, ((_pav, laje, porque),) = ecp.conjuntos(ed)
    assert not feitos and laje.nome == "LP" and motivo in porque


def test_lance_do_l_mais_estreito_que_o_patamar_recusado():
    """Armado na largura do patamar, o aço do lance de 1,10 m passaria do concreto."""
    _proj, ed = em_l()
    ed.pavimentos[1].escadas[0].largura = 1.10
    feitos, ((_pav, _laje, porque),) = ecp.conjuntos(ed)
    assert not feitos and "E3, com 110 cm, é mais estreito que os 120 cm" in porque


def test_lance_torto_com_a_carga_da_largura_toda():
    """E1 com 1,28 m, 8 cm fora do patamar: o cálculo é com 1,20 m e a carga vezes 1,28/1,20, com o peso próprio da faixa que passa
    (25·0,12/cos β + 25·0,17/2, tg β = 1,53/2,24)."""
    _proj, ed = em_u()
    lance = ed.pavimentos[1].escadas[0]
    lance.largura, lance.pontos = 1.28, [(0.96, 2.0), (0.96, 4.24)]
    (c,), _sem = ecp.conjuntos(ed)
    e, _par, avisos = ecp.dados(ed, c)
    k, peso = 1.28 / 1.20, 3.0 * math.hypot(1.53, 2.24) / 2.24 + 2.125
    assert e.largura == pytest.approx(1.20)
    assert (e.revestimento, e.acidental) == pytest.approx((k * 1.0 + (k - 1) * peso, k * 3.0))
    assert (e.revestimento_patamar, e.acidental_patamar) == (1.0, 3.0) and any("carga da largura toda" in a for a in avisos)


def test_lance_que_vai_a_outro_patamar_solto_recusado():
    """E3 sai do patamar LR, na outra ponta de E2, com outra espessura: LR não é armado, e LP também não, porque o topo de E2 só tem LR."""
    _proj, ed = em_u()
    tipo = ed.pavimentos[1]
    H = tipo.pe_direito
    tipo.lajes[0].contorno = [(-2.0, -1.0), (1.6, -1.0), (1.6, 2.0), (-2.0, 2.0)]
    tipo.niveis_auxiliares.append(NivelAuxiliar(2, 0.0, "Patamar de cima"))
    tipo.lajes.append(el.Laje("LR", id="LR", contorno=[(1.65, 0.8), (4.0, 0.8), (4.0, 2.0), (1.65, 2.0)], espessura=0.15, nivel_auxiliar=2,
                              cargas=_cargas()))
    tipo.escadas.append(el.Escada("E3", id="E3", pontos=[(3.4, 2.0), (3.4, 4.24)], desnivel_inicio=0.0, desnivel_fim=-H / 2, largura=1.20,
                                  espessura=0.14, espelho=0.17, piso=0.28, cargas=_cargas()))
    feitos, sem = ecp.conjuntos(ed)
    assert not feitos
    motivos = {laje.nome: m for _p, laje, m in sem}
    assert "espessuras diferentes" in motivos["LR"] and "outro patamar sem apoio" in motivos["LP"]


def test_conjunto_que_o_calculo_nao_fecha_fica_com_os_detalhes_dos_lances():
    """Lances de 55 cm com h 12: menos de 5h, fora do cálculo de laje (NBR 6118:2023, 14.4.2.4)."""
    proj, ed = em_u()
    tipo = ed.pavimentos[1]
    tipo.lajes[1].contorno = [(0.4, 4.24), (1.5, 4.24), (1.5, 5.44), (0.4, 5.44)]
    for e, x in zip(tipo.escadas, (0.675, 1.225)):
        e.largura, e.pontos = 0.55, [(x, y) for _x, y in e.pontos]
    assert len(ecp.conjuntos(ed)[0]) == 1
    resumos = {}
    docs, avisos = dtl._escadas(proj, ed, resumos)
    assert {d.nome.split(" ")[0] for d in docs} == {"E1", "E2"} == {r.nome for r in resumos.values()}
    assert any("LP: patamar sustentado só pelos lances, sem armadura" in a for a in avisos)


def test_detalhes_de_antes_dos_lances_saem_quando_entra_o_do_conjunto():
    """Projeto detalhado antes: E1 e E2 tinham cada um o seu. O novo tem o aço dos dois: os gerados saem e o verificado fica, com aviso. E o
    contrário: o conjunto que deixa de existir sai quando os lances voltam a ter detalhe próprio."""
    from estructo.desenho import verificacao as vf
    proj, ed = em_u()
    patamar = ed.pavimentos[1].lajes.pop(1)
    soltos, _avisos = dtl.gerar(proj, ed, ("escadas",))
    ed.pavimentos[1].lajes.append(patamar)
    assert len(soltos) == 2
    ed.documentos += soltos
    r = dtl.detalhar(proj, ed, ("escadas",))
    assert r.novos == ["E1/E2 E PATAMAR LP"] and sorted(r.divididos) == sorted(d.nome for d in soltos) and not r.sem_elemento
    assert {x.id for x in r.diferenca.apagados} == {d.id for d in soltos}
    soltos[0].verificacao = vf.VERIFICADA
    r = dtl.detalhar(proj, ed, ("escadas",))
    assert r.divididos == [soltos[1].nome] and r.desatualizados == [soltos[0].nome] and not r.sem_elemento
    assert any("apague-o para não contar o aço duas vezes" in a for a in r.avisos)
    ed.documentos[:] = [d for d in dtl.gerar(proj, ed, ("escadas",))[0]]
    ed.pavimentos[1].lajes.remove(patamar)
    r = dtl.detalhar(proj, ed, ("escadas",))
    assert len(r.novos) == 2 and r.divididos == ["E1/E2 E PATAMAR LP"] and not r.sem_elemento


def test_sobra_do_lance_sem_apoio_embaixo_recusada():
    """Lances lançados com 2,38 m, 14 cm a mais que os 8 pisos, e a laje do piso só até a ponta lançada: o vão calculado, de 2,24 m, começaria
    fora do apoio. Com a laje até os pisos, a sobra está sobre ela e o conjunto vale."""
    proj, ed = em_u()
    tipo = ed.pavimentos[1]
    tipo.escadas[0].pontos[0], tipo.escadas[1].pontos[1] = (1.0, 1.86), (2.2, 1.86)
    assert [d.nome for d in dtl.gerar(proj, ed, ("escadas",))[0]] == ["E1/E2 E PATAMAR LP"]
    for pav in ed.pavimentos:
        pav.lajes[0].contorno = [(-2.0, -1.0), (5.0, -1.0), (5.0, 1.86), (-2.0, 1.86)]
    docs, avisos = dtl.gerar(proj, ed, ("escadas",))
    assert not any("PATAMAR" in d.nome for d in docs)
    assert any("14 cm" in a and "fora do apoio" in a for a in avisos)
