"""ID.2 (10/12/2026, D-1291): a tarja «IMPOSSÍVEL DIMENSIONAR» na viga alavanca, na escada lisa, na piscina e na
cortina recusadas, e o nome da laje recusada na planta. O elemento sai com a geometria só (sem ferro nem tabela), a
faixa vermelha a 45° por cima, e o título e a escala na posição do detalhe armado. Recusa só por ELU: recalque e
distorção da alavanca, flecha da escada, fissuras da piscina e fissuras e deslocamento da cortina mantêm o detalhe
armado (D-1290).

Oráculos à mão (medidas dos modelos dos testes, em cm):
- alavanca VA1 do exemplo: A1 = 180; da divisa à face de fora da sapata do P2: x_P2 + B2/2 = 460 + 170/2 = 545;
- escada E1 do exemplo: 15 pisos de 28 = 420 em projeção, largura 120; corte: topo 15 × 18 = 270 e o fundo no pé a
  h/cos α abaixo, 17 × √(1 + (18/28)²) = 17 × 1,18881 = 20,21 → 270 + 20,2 = 290,2;
- piscina 4,00 × 2,00 com paredes de 20 e fundo de 25 (`test_piscina_ps3_modelo._edificio`): 400 + 2 × 20 = 440 por
  240, altura do fundo (25) mais a parede (120) = 145;
- cortina CE1 (`test_cortina_p6h2._caso`): viga 80 × 75, 11 estacas ø60 C/60 numa linha de 6,00: a viga de b/2 antes
  da 1ª estaca a b/2 depois da última = 600 + 80 = 680."""
import copy
import math
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, "tests")

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import tarja_igualado as tj


@pytest.fixture(scope="module")
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo()
    return p, p.edificios[0]


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]


def _ancora(doc, texto):
    """O texto mais alto com esse conteúdo (o do título, no alto do detalhe)."""
    an = max((o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == texto),
             key=lambda a: a.pontos[0][1])
    return tuple(map(float, an.pontos[0])), float(an.altura_texto)


def _so_geometria(doc):
    assert not any(o.ferro is not None or o.tabela is not None for o in doc.objetos)
    assert tj.impossivel(doc) and doc.aplicacao["tipo"] == "impossivel_dimensionar"
    faixa = next(o.primitiva for o in doc.objetos if o.nivel == tj.N_TARJA_IMPOSSIVEL and o.primitiva is not None)
    a, b = faixa.pontos[:2]
    assert math.atan2(b[1] - a[1], b[0] - a[0]) == pytest.approx(math.pi / 4)
    assert "IMPOSSÍVEL DIMENSIONAR" in _textos(doc)


# --- viga alavanca -------------------------------------------------------------------------------------------------
def test_alavanca_planta_so_concreto_e_titulo_do_detalhe_armado(exemplo):
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import alavanca_desenho as avd
    from estructo.aplicacoes import do_modelo as dm
    _p, e = exemplo
    fund = e.pavimentos[0]
    va = fund.vigas_alavanca[0]
    doc = imp.de_alavanca(e, fund, va, "Sapata de divisa: flexão: As > As,máx")
    _so_geometria(doc)
    assert dtl.chave(doc) == ("armadura_fundacao", "alavanca", fund.id, "VA1")
    assert {"180", "545", "(ESCALA 1:25)", "P1/P2", "VIGA ALAVANCA VA1 + SAPATA DE DIVISA"} <= set(_textos(doc))
    # as três peças de concreto (S1, viga, S2), os dois pilares e a divisa com a hachura
    assert sum(1 for o in doc.objetos if o.nivel == imp.N_CONTORNO and o.primitiva.fechada) == 3
    assert sum(1 for o in doc.objetos if o.nivel == imp.N_PILAR) == 2
    # oráculo: o detalhe armado da mesma alavanca (`alavanca_desenho.documento`): a escala, «P1/P2» e o título à
    # esquerda, um em cima do outro, com os mesmos espaços entre eles
    d0 = av.dados_iniciais()
    armado = avd.novo(*dm.dados_da_viga_alavanca(e, fund, va, d0, av.sapata2_inicial(d0)))
    for d in (doc, armado):
        (xe, ye), _ = _ancora(d, "(ESCALA 1:25)")
        (xp, yp), _ = _ancora(d, "P1/P2")
        (xt, yt), ht = _ancora(d, "VIGA ALAVANCA VA1 + SAPATA DE DIVISA")
        assert xe == pytest.approx(xp) == pytest.approx(xt) and ht == 4.0
        d.__dict__["_dy"] = (yp - ye, yt - yp)
    assert doc.__dict__["_dy"] == pytest.approx(armado.__dict__["_dy"])


def test_alavanca_crivo_elu_e_servico():
    """As verificações do SapataCalc com «(ELS)» no fim (recalque com interação, distorção angular) não recusam."""
    from estructo.fundacoes.sapatas import motor_alavanca as ma
    res = {"checks": [
        {"verificacao": "Distorção angular entre as sapatas (ELS)", "estado": "Não atende", "detalhe": "β = 1/300"},
        {"verificacao": "Recalque com interação: P1 (ELS)", "estado": "Não atende", "detalhe": "w = 3 cm"},
        {"verificacao": "Sapata de divisa: flexão", "estado": "Não atende", "detalhe": "As > As,máx"},
        {"verificacao": "Largura da viga", "estado": "Atende", "detalhe": ""}]}
    assert ma.falhas_elu(res) == ["Sapata de divisa: flexão: As > As,máx"]
    assert len(ma.falhas_servico(res)) == 2
    assert imp.recusa_alavanca(None) is None
    assert imp.recusa_alavanca(SimpleNamespace(recusa=None, erro="sem combinação")) is None
    assert imp.recusa_alavanca(SimpleNamespace(recusa="Sapata de divisa: flexão")) == "Sapata de divisa: flexão"


def test_alavanca_recusada_no_detalhar_sem_a_partida(exemplo):
    from estructo.fundacoes.sapatas.processamento import AlavancaProcessada, ProcessamentoSapatas
    proj, e = exemplo
    fund = e.pavimentos[0]
    va = fund.vigas_alavanca[0]
    item = AlavancaProcessada(va.id, va.nome, fund.id, erro="Viga alavanca: cortante",
                              recusa="Viga alavanca: cortante")
    docs, avisos = dtl._sapatas(proj, e, ProcessamentoSapatas({}, alavancas={va.id: item}))
    (doc,) = [d for d in docs if d.nome == "VA1"]
    _so_geometria(doc)
    assert any(a.startswith("VA1: impossível dimensionar (Viga alavanca: cortante") for a in avisos)
    # só serviço: sem item de recusa, o aviso e o detalhe de sempre (armado)
    item = AlavancaProcessada(va.id, va.nome, fund.id, erro="sem dados", avisos=["Distorção angular (ELS): x"])
    docs, avisos = dtl._sapatas(proj, e, ProcessamentoSapatas({}, alavancas={va.id: item}))
    (doc,) = [d for d in docs if d.nome == "VA1"]
    assert not tj.impossivel(doc) and any(o.ferro is not None for o in doc.objetos)
    assert any("não atende em serviço" in a for a in avisos)


# --- escada --------------------------------------------------------------------------------------------------------
def test_escada_planta_e_corte_com_a_tarja(exemplo):
    _p, e = exemplo
    tipo = next(x for x in e.pavimentos if x.nome == "Tipo")
    esc = tipo.escadas[0]
    doc = imp.de_escada(esc, "Md não cabe", tipo.id, tipo.repeticoes)
    _so_geometria(doc)
    assert dtl.chave(doc) == ("armadura_escada", "escada", tipo.id, "E1")
    t = _textos(doc)
    assert t.count("420") == 2 and {"120", "290,2", "Corte A-A", "PLANTA", "(ESCALA 1:25)", "E1", "6X"} <= set(t)
    # 14 divisas dos degraus na planta (15 pisos)
    assert sum(1 for o in doc.objetos if o.nivel == imp.N_CONTORNO and not o.primitiva.fechada) == 14
    # oráculo (`escada_desenho.documento`): «PLANTA», «(ESCALA 1:25)» e o nome de baixo para cima, pelo meio da
    # altura a 1,5·t, 4,5·t e 7·t (t = 2 mm a 1:25 = 0,05 m)
    mm = 0.025
    (xp, yp), hp = _ancora(doc, "PLANTA")
    (xe, ye), he = _ancora(doc, "(ESCALA 1:25)")
    (xn, yn), hn = _ancora(doc, "E1")
    assert xp == pytest.approx(xe) == pytest.approx(xn) and (hp, he, hn) == (3.0, 3.0, 4.0)
    assert (ye + he * mm / 2) - (yp + hp * mm / 2) == pytest.approx(3.0 * 2.0 * mm)
    assert (yn + hn * mm / 2) - (ye + he * mm / 2) == pytest.approx(2.5 * 2.0 * mm)
    # a planta em cima do corte (como no detalhe armado)
    ys_planta = [p[1] for o in doc.objetos if o.nivel == imp.N_CONTORNO and o.primitiva.fechada
                 and len(o.primitiva.pontos) == 4 for p in o.primitiva.pontos]
    ys_corte = [p[1] for o in doc.objetos if o.nivel == imp.N_CONTORNO and o.primitiva.fechada
                and len(o.primitiva.pontos) > 4 for p in o.primitiva.pontos]
    assert min(ys_planta) > max(ys_corte)


def test_escada_crivo():
    """Md que não cabe, armadura sem bitola ou cortante recusam; a flecha (ELS) não."""
    camada = lambda ok: SimpleNamespace(ok=ok, as_necessaria=5.0)          # noqa: E731
    r = SimpleNamespace(principal=camada(True), distribuicao=camada(True), negativos={}, cortante_ok=True, vd=10.0,
                        vrd1=20.0, flecha=SimpleNamespace(ok=False))
    assert imp.recusa_escada(SimpleNamespace(recusa=None, resultado=r)) is None
    r.cortante_ok, r.vd = False, 30.0
    assert imp.recusa_escada(SimpleNamespace(recusa=None, resultado=r)) == "cortante Vd = 30,0 > VRd1 = 20,0 kN/m"
    assert imp.recusa_escada(SimpleNamespace(recusa="Md = 90 não cabe", resultado=None)) == "Md = 90 não cabe"
    assert imp.recusa_escada(SimpleNamespace(recusa=None, resultado=None)) is None       # dado inválido: partida
    assert imp.recusa_escada(None) is None


def test_escada_fina_e_impossivel_no_detalhar(exemplo):
    """O lance do exemplo com h = 8 cm: Md = 30,49 kN·m/m (o motor); com d ≈ 8 − 2,5 − 0,5 = 5 cm e fcd = 25/1,4 =
    17,86 MPa, Md/(b·d²·fcd) = 30,49/(1 × 0,05² × 17 857) = 0,68, muito acima do limite da armadura simples (≈ 0,25
    com x/d ≤ 0,45): não cabe (o motor da escada levanta `NaoCabe`)."""
    from estructo.aplicacoes import escada_lisa as el
    _p, e = exemplo
    e = copy.deepcopy(e)
    tipo = next(x for x in e.pavimentos if x.nome == "Tipo")
    tipo.escadas[0].espessura = 0.08
    motivo = el.recusa_da_escada(e, tipo, tipo.escadas[0])
    assert motivo is not None and "não cabe" in motivo
    docs, avisos = el.documentos(e, tipo)
    (doc,) = docs
    _so_geometria(doc)
    assert any(a.startswith("E1: impossível dimensionar") for a in avisos)


# --- piscina -------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def piscina():
    from test_piscina_ps3_modelo import _edificio
    from estructo.piscinas import processamento as pp
    e, pav, pis = _edificio()
    return e, pav, pis, pp.calcular(None, e, pav, pis)


def test_piscina_crivo():
    from estructo.piscinas.processamento import Verificacao
    vs = [Verificacao("Abertura de fissuras (pior face)", "0,3 mm", "0,1 mm", False),
          Verificacao("Flutuação (vazia, NA máximo)", "FS = 0,90", "≥ 1,10", True)]
    calc = SimpleNamespace(verificacoes=lambda: vs)
    assert imp.recusa_piscina(calc) is None                    # só fissuras: o detalhe armado fica
    vs[1].atende = False
    assert imp.recusa_piscina(calc) == "Flutuação (vazia, NA máximo): FS = 0,90 (limite ≥ 1,10)"


def test_piscina_cortes_so_concreto(piscina):
    _e, pav, pis, calc = piscina
    doc = imp.de_piscina(calc, "Flutuação", pav.id, pis.id)
    _so_geometria(doc)
    assert dtl.chave(doc) == ("armadura_piscina", "piscina", pav.id, "PIS1")
    assert {"440", "240", "145", "CORTE A-A", "CORTE B-B", "(ESCALA 1:25)", "PISCINA PIS1"} <= set(_textos(doc))
    # cada corte é um contorno só (o fundo e as paredes unidos, sem as linhas dos encontros): U de 8 vértices
    cs = [o.primitiva for o in doc.objetos if o.nivel == imp.N_CONTORNO]
    assert len(cs) == 2 and all(len(c.pontos) == 8 for c in cs)
    assert ad.pasta_efetiva(doc) == "contencoes"


def test_piscina_recusada_no_detalhar_tira_as_plantas_do_fundo(piscina, monkeypatch):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    e, pav, _pis, _calc = piscina
    e = copy.deepcopy(e)
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    cm.aplicar(e, dtl.detalhar(p, e, tipos=("piscinas",)).diferenca)
    antes = sorted((d.tipo, d.nome) for d in e.documentos)
    assert ("armadura_laje", "PIS1 LF1 - Armadura positiva") in antes or any(t == "armadura_laje" for t, _ in antes)
    monkeypatch.setattr(imp, "recusa_piscina", lambda calc: "Flutuação (vazia, NA máximo): FS = 0,90")
    res = dtl.detalhar(p, e, tipos=("piscinas",))
    assert res.refeitos == ["PIS1"] and not res.sem_elemento
    cm.aplicar(e, res.diferenca)
    tipos = sorted(d.tipo for d in e.documentos)
    assert tipos == ["armadura_piscina", "forma_piscina"]
    assert tj.impossivel(next(d for d in e.documentos if d.tipo == "armadura_piscina"))


# --- cortina -------------------------------------------------------------------------------------------------------
def _trecho(nome, geo="Atende", elu="Atende", els="Atende", desl="Atende"):
    st = {"geotecnia": {"estado": geo}, "elu": {"estado": elu}, "els": {"estado": els},
          "deslocamento": {"estado": desl}}
    checks_g = [{"verificacao": "Ficha / passivo", "estado": geo, "origem": "ficha"},
                {"verificacao": "Deslocamento do topo", "estado": desl, "origem": "deslocamento"}]
    checks_e = [{"verificacao": "Flexão da estaca", "estado": elu, "origem": "flexao"},
                {"verificacao": "Fissuração", "estado": els, "origem": "fissuracao"}]
    return SimpleNamespace(nome=nome, analise={"resumo": {"status": st}, "geotecnia": {"checks": checks_g},
                                               "estrutura": {"checks": checks_e}})


def test_cortina_crivo():
    res = SimpleNamespace(erro=None, trechos=[_trecho("T1", els="Não atende", desl="Não atende")])
    assert imp.recusa_cortina(res) is None                     # serviço: o detalhe armado fica
    res.trechos.append(_trecho("T2", geo="Não atende", elu="Não atende"))
    assert imp.recusa_cortina(res) == "T2: Ficha / passivo, Flexão da estaca"
    assert imp.recusa_cortina(SimpleNamespace(erro="dado inválido", trechos=[])) is None


@pytest.fixture(scope="module")
def cortina():
    from test_cortina_p6h2 import _caso, _gama_na_ficha
    from estructo.fundacoes.cortinas import dimensionamento as dc
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    return proj, ed, c, dc.dimensionar_cortina(ed, c, proj)


def test_cortina_corte_tipico_e_viga_de_coroamento(cortina):
    from estructo.aplicacoes import cortina_desenho as cd
    _proj, ed, c, r = cortina
    pav = ed.pavimentos[0]
    docs = imp.de_cortina(c, r, 0.0, "T1: Ficha / passivo", pav.id)
    armados = cd.documentos_da_cortina(c, r, 0.0)
    for d in armados:
        d.pavimento_id = pav.id
    # os mesmos nomes e chaves do detalhe armado: um substitui o outro no «Detalhar elementos»
    assert [dtl.chave(d) for d in docs] == [dtl.chave(d) for d in armados]
    for d in docs:
        _so_geometria(d)
        assert ad.e_contencao(d)
    corte, viga = docs
    assert {"CE1 CORTE TÍPICO", "(ESCALA 1:50)", "JUSTAPOSTA - 11 ESTACAS ø60 C/60", "+0,00", "-6,00"} <= \
        set(_textos(corte))
    assert {"680", "75", "80", "CE1 VIGA DE COROAMENTO", "80/75"} <= set(_textos(viga))
    assert sum(1 for o in viga.objetos if o.nivel == imp.N_PILAR) == 11          # as estacas sob a viga


def test_cortina_recusada_no_detalhar_sem_os_tipicos(cortina, monkeypatch):
    proj, ed, c, r = cortina
    monkeypatch.setattr(imp, "recusa_cortina", lambda res: "CE1: Ficha / passivo")
    docs, avisos = dtl._cortinas(proj, ed, {c.id: r})
    assert [d.nome for d in docs] == ["CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert all(tj.impossivel(d) for d in docs)
    assert any(a.startswith("CE1: impossível dimensionar") for a in avisos)


# --- muro recusado na pasta Contenções, nome da laje recusada --------------------------------------------------------
def test_muro_impossivel_na_pasta_contencoes(exemplo):
    _p, e = exemplo
    fund = e.pavimentos[0]
    (doc,) = imp.de_muro(fund.muros[0], "MUR-01", fund.id)
    assert ad.pasta_efetiva(doc) == "contencoes"


def test_nome_da_laje_recusada_fora_da_faixa():
    """A laje 4,00 × 3,00 recusada: «L1» e «h=12» no quarto de cima à esquerda (x = 1,00 − meia largura do nome,
    y = 2,25), fora da faixa a 45°, nas duas plantas, uma vez só."""
    from shapely.geometry import Point, Polygon
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    laje = SimpleNamespace(id="l1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)], espessura=0.12)
    pav = SimpleNamespace(lajes=[laje])
    docs = [dd.DocumentoDesenho(tipo="armadura_laje", nome=n, escala=50) for n in ("positiva", "negativa")]
    ld._tarjar_recusadas(docs, pav, [SimpleNamespace(laje_id="l1", nome="L1")])
    ld._tarjar_recusadas(docs[:1], pav, [SimpleNamespace(laje_id="l1", nome="L1")])     # de novo: sem repetir
    for d in docs:
        nomes = [o for o in d.objetos if o.nivel == ld.N_NOME]
        assert [o.anotacao.texto for o in nomes] == ["L1", "h=12"][:len(nomes)] and len(nomes) >= 2
        (x, y), _h = _ancora(d, "L1")
        assert y == pytest.approx(2.25) and x < 1.0
        faixa = Polygon(next(o.primitiva.pontos for o in d.objetos if o.nivel == tj.N_TARJA_IMPOSSIVEL
                             and o.primitiva is not None))
        assert not faixa.contains(Point(x, y))
    assert len([o for o in docs[0].objetos if o.nivel == ld.N_NOME]) == 2
