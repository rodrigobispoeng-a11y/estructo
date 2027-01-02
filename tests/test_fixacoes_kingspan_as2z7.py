"""AS.2z7: as figuras das fixações como nos manuais da Kingspan Isoeste, os detalhes na biblioteca e a borda do steel deck na ponta da mesa da viga. Oráculos: as
medidas impressas nas figuras dos manuais (telha TP-40, páginas 14 a 27; Isotelha Trapezoidal, 19 a 29; Painel Isofachada, 12 a 33) e contas à mão."""
import importlib.util
import math
from pathlib import Path

import pytest

from estructo.aplicacoes import metalica_figuras as mf
from estructo.aplicacoes import metalica_fixacoes_tipicas as ft
from estructo.aplicacoes import metalica_tipicos_da_biblioteca as tb
from estructo.aplicacoes.metalica_folha import _Folha
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import padrao_tipicos as pt
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import fechamentos as fc
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_metalicas_met20d import H, _galpao, _por


@pytest.fixture(scope="module")
def das_telhas():
    return {d.nome: d for d in tb.das_telhas()}


def _cotas(d) -> list[str]:
    return [a.texto or str(round(1000 * math.dist(*a.pontos[:2]))) for a in d.anotacoes if a.tipo == "Texto" or a.tipo.startswith("Cota")]


# --- as figuras -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome, medidas", [
    ("DET-TELHA-TP40-APOIO", ["980"]), ("DET-TELHA-TP40-COSTURA", ["500"]), ("DET-TELHA-TP40-TRANSPASSE", ["250"]),
    ("DET-TELHA-TP40-CUMEEIRA", ["250", "250", "50", "50", "135°", "135°"]), ("DET-TELHA-TP40-RUFO-LATERAL", ["270", "150", "20", "20", "500", "135°"]),
    ("DET-TELHA-TP40-RUFO-ALTO", ["280", "150", "50", "20", "500", "135°"]), ("DET-TELHA-TP40-TRANSPASSE-RUFOS", ["200", "100", "100"]),
    ("DET-ISOTELHA-ENCAIXE", ["500", "500", "30", "LARGURA ÚTIL 1000", "LARGURA TOTAL 1085"]), ("DET-ISOTELHA-TRANSPASSE", ["250", "20", "MÍN. 80"]),
    ("DET-ISOTELHA-CUMEEIRA", ["300", "300", "MÍN. 155°"]), ("DET-ISOTELHA-CUMEEIRA-INTERNO", ["65", "65", "300"]),
    ("DET-ISOTELHA-LATERAL-TIPO-A", ["75", "25", "130°", "60", "70", "90", "110", "140"]), ("DET-ISOTELHA-LATERAL-TIPO-B", ["45", "25", "100", "130°", "60", "70", "90", "110", "140"]),
    ("DET-ISOTELHA-BEIRAL", ["145", "215"]), ("DET-ISOFACHADA-PE-SUSPENSO", ["MÁX. 300", "MÍN. 70", "30", "50", "20", "170", "190", "220"]),
    ("DET-ISOFACHADA-TOPO", ["MÁX. 300", "50", "100", "20", "A = 70", "270", "290", "320"]), ("DET-ISOFACHADA-EMENDA", ["MÍN. 127", "35", "25", "30", "28"]),
    ("DET-TELHA-TP40-CUMEEIRA-TRAPEZOIDAL", ["300", "300"]), ("DET-TELHA-TP40-ESPIGAO", ["290", "290", "10", "10", "500"]), ("DET-TELHA-TP40-RUFO-CHAPEU", ["180", "150", "20", "20", "135°", "135°", "500"]),
    ("DET-TELHA-TP40-RUFO-LATERAL-PLATIBANDA", ["270", "150", "20", "135°", "500", "1000"]), ("DET-TELHA-TP40-RUFO-LATERAL-ALVENARIA", ["270", "160", "20", "20", "135°", "135°"]),
    ("DET-TELHA-TP40-RUFO-TOPO-PLATIBANDA", ["280", "150", "50", "135°", "1000"]), ("DET-TELHA-TP40-RUFO-TOPO-ALVENARIA", ["280", "160", "20", "20", "135°", "135°"]),
    ("DET-ISOFACHADA-PILAR-CONCRETO", ["50", "44", "20", "196", "216", "246"]), ("DET-ISOFACHADA-PILAR-TELHA", ["300", "44", "20", "PERFIL DA LATERAL, DESENV. 406 mm, 1:5"]),
    ("DET-ISOFACHADA-H-PE-SUSPENSO", ["75", "50", "10"]), ("DET-ISOFACHADA-H-MURETA", ["100", "100", "10"]), ("DET-ISOFACHADA-H-PE-SUSPENSO-CORTADO", ["LARGURA ÚTIL 1100"]),
    ("DET-ISOFACHADA-H-FIXACAO", ["MÍN. 70"]), ("DET-ISOFACHADA-H-EMENDA", ["MÍN. 127", "35", "25", "30", "25", "28"]), ("DET-ISOFACHADA-H-CANTO-EXTERNO", ["MÍN. 70", "MÁX. 300"]),
    ("DET-ISOFACHADA-H-TOPO-CORTADO-ALVENARIA", ["100", "100", "20", "20", "10", "10", "TRANSPASSE 200", "PEÇA DE 3000"]), ("DET-ISOFACHADA-H-PILAR", ["50", "50", "10", "10", "170", "190", "220"]),
    ("DET-ISOFACHADA-H-ESQUADRIA-EMBAIXO", ["20", "A", "100", "20", "20", "TRANSPASSE 200", "PEÇA DE 3000"]), ("DET-ISOFACHADA-H-PRUMO", ["250"]), ("DET-ISOFACHADA-H-PRUMO-EMENDA", ["35", "25", "30", "28"]),
])
def test_medidas_das_figuras_sao_as_do_manual(das_telhas, nome, medidas):
    escritas = _cotas(das_telhas[nome])
    for m in medidas:
        assert m in escritas, (m, escritas)
        if medidas.count(m) > 1:
            assert escritas.count(m) >= medidas.count(m)


def test_fila_de_figuras_nao_passa_da_folha():
    """A Isotelha tem dez figuras: continuam noutro desenho, e cada um cabe no A1, à esquerda do carimbo."""
    from estructo.aplicacoes import metalica_desenho as md
    from tests.test_fechamentos_as9a import _telhado
    from tests.test_fixacoes_kingspan_as2z6 import ISOTELHA
    p, e, *_ = _telhado(**ISOTELHA, espessura="PIR 30 mm", comprimento=4.0, recobrimento=0.25)
    nomes = frozenset(i.nome for i in md.inventario(md.montar(e, p.criterios)) if ft.NOME in i.nome)
    docs = md.documentos(e, p.criterios, md.Escolha(desenhos=nomes))[0]
    assert len(nomes) == 1 and len(docs) > 1
    assert all(d.aplicacao[md.ITEM] in nomes for d in docs)
    for d in docs:
        x0, y0, x1, y1 = dd.caixa(d)
        assert (x1 - x0) * 1000 / d.escala < 630 and (y1 - y0) * 1000 / d.escala < 510


# --- a biblioteca -------------------------------------------------------------------------------------------------------
def test_detalhes_da_biblioteca():
    spec = importlib.util.spec_from_file_location("tipicos_metalicos", Path(__file__).resolve().parents[1] / "tools" / "tipicos_metalicos.py")
    tm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tm)
    novos = tm.detalhes()
    nomes = [d.nome for d in novos]
    assert len(set(nomes)) == len(nomes) == 14 + 10 + 34 + 6 + 10
    textos = {a.texto for d in novos for a in d.anotacoes}
    assert not any(t.startswith("CORTE C - ") or "W 310" in t or "Ue 1" in t for t in textos)               # nada da obra
    for d in novos:
        assert dt.validar_detalhe(d) == [] and pt.e_padronizado(dd.de_detalhe(d))
        x0, y0, *_ = dd.caixa(dd.de_detalhe(d))
        assert min(x0, y0) > -0.02
    bib = dt.BibliotecaDetalhes()
    tm.incluir(bib, novos)
    ids = [d.id for d in bib.detalhes]
    tm.incluir(bib, tm.detalhes())                           # de novo: troca, com o mesmo id
    assert [d.id for d in bib.detalhes] == ids and {tb.TELHAS, tb.STEEL_DECK} <= set(bib.categorias)


# --- a abertura no Isofachada --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("e, pedida, tampa, do_contorno, da_pingadeira", [
    # encosto de 20 além do painel e 30 na longarina: a tampa não fica abaixo de e + 50; contorno = 20 + tampa + 50 + 20 + 15 + 10; pingadeira = 20 + tampa + 2 · 70 + 10
    (50.0, 150.0, 150.0, 265.0, 320.0), (100.0, 100.0, 150.0, 265.0, 320.0), (70.0, 100.0, 120.0, 235.0, 290.0),
])
def test_dobras_da_abertura(e, pedida, tampa, do_contorno, da_pingadeira):
    assert fx.tampa_da_abertura(e, pedida) == tampa
    assert fx.desenvolvimento(fx.perfil_da_abertura(e, tampa)) == pytest.approx(do_contorno)
    assert fx.desenvolvimento(fx.pingadeira_da_verga(e, tampa)) == pytest.approx(da_pingadeira)
    assert max(h for _u, h in fx.perfil_da_abertura(e, tampa)) == e + 20.0


@pytest.fixture(scope="module")
def oitao():
    """O portão de 4,00 × 4,20 m do oitão em Isofachada, entre dois W 200 × 35,9 e debaixo de uma longarina Ue 200 × 75, com a mesa de 75 no painel."""
    import sys
    sys.path.append(str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
    import capturar_as2z6
    return capturar_as2z6.galpao()


def _paredes(e):
    return {q.produto.nome: q for q in (fc.paginar(e, c) for c in e.conjuntos_metalicos if c.tipo == cj.REVESTIR)}


def test_painel_cobre_a_mesa_da_verga(oitao):
    """O eixo da longarina está a 4,20 m; o painel desce até a face de baixo dela, 4,20 − 0,075 / 2. Os W 200 não encostam no painel e a telha não muda."""
    p = _paredes(oitao[1])
    (vao,) = p["Isofachada 1100"].faces[0].vaos
    assert vao[:4] == pytest.approx((4.0, 8.0, 0.0, 4.20 - 0.0375))
    assert p["Trapezoidal 40/980"].faces[0].vaos[0][:4] == pytest.approx((6.5, 8.5, 1.6, 2.6))


def test_contorno_e_pingadeira_na_lista(oitao):
    """Duas ombreiras de 4,1625 m e a verga de 4 m; a pingadeira só na verga. 150 mm de rufo pedidos: 265 e 320 mm de desenvolvimento."""
    from estructo.modelo import arremates_fechamento as ar
    q = _paredes(oitao[1])["Isofachada 1100"]
    por = {x.tipo: x for x in q.pecas if x.vao}
    assert set(por) == {ar.CONTORNO, ar.DA_VERGA}
    assert por[ar.CONTORNO].comprimento == pytest.approx(2 * 4.1625 + 4.0) and por[ar.DA_VERGA].comprimento == pytest.approx(4.0)
    assert (por[ar.CONTORNO].desenvolvimento, por[ar.DA_VERGA].desenvolvimento) == pytest.approx((0.265, 0.320))
    assert q.arremates()[ar.NOMES[ar.DA_VERGA]] == pytest.approx(4.0)


def test_cortes_da_obra_no_padrao_do_manual(oitao):
    """A tesoura e o contraventamento não entram; a verga tem o parafuso que atravessa o painel, o perfil da abertura e a pingadeira."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_telhamento as tl
    p, e = oitao
    nomes = frozenset(i.nome for i in md.inventario(md.montar(e, p.criterios)) if tl.CORTES in i.nome and "TP2" in i.nome)
    textos = [x.anotacao.texto for d in md.documentos(e, p.criterios, md.Escolha(desenhos=nomes))[0] for x in d.objetos if x.anotacao is not None and x.anotacao.texto]
    tudo = " ".join(textos)
    for t in ("TOPO DA PAREDE", "VERGA", "PERFIL DA ABERTURA", "PINGADEIRA DA VERGA", fx.PASSANTE[0.050].texto, fx.REBITE, fx.MASSA):
        assert t in tudo, t
    assert not [t for t in textos if t.startswith(("TS", "CV", "CC"))]


def _parede_com_janela(rufo, sem=()):
    from tests.test_fechamentos_as9a import DA_LATERAL, JANELA, _com_tercas
    p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **DA_LATERAL)
    _por(e, cj.ABERTURA, **JANELA)
    _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], linha="Painel isotérmico", produto="Isofachada 1100", espessura="70 mm", beiral=False, rufo=rufo)
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if not (b.funcao == "Longarina" and any(abs(b.inicio[2] - z) < 0.02 for z in sem))]
    return p, e


def _textos(p, e, pedaco) -> list[str]:
    from estructo.aplicacoes import metalica_desenho as md
    nomes = frozenset(i.nome for i in md.inventario(md.montar(e, p.criterios)) if pedaco in i.nome)
    return [x.anotacao.texto for d in md.documentos(e, p.criterios, md.Escolha(desenhos=nomes))[0] for x in d.objetos if x.anotacao is not None and x.anotacao.texto]


def test_perfis_da_abertura_com_todas_as_dobras():
    """Painel de 70 e rufo pedido de 50: a tampa passa a 70 + 20 + 30 = 120. Abertura: 20 + 120 + 50 + 20 + 15 + 10 = 235; pingadeira: 20 + 120 + 2 · 70 + 10 = 290,
    com a dobra de 70 a 70 + 20 = 90 da ponta de fora."""
    textos = _textos(*_parede_com_janela(0.05), ft.NOME)
    assert textos.count("90") == 2                                                                       # esta e o A da tabela do perfil do topo, 70 + 20
    assert textos.count("TAMPA 120") == 2
    for t in ("PERFIL DA ABERTURA, DESENV. 235 mm", "PINGADEIRA DA VERGA, DESENV. 290 mm"):
        assert any(t in x for x in textos), t
    assert "VERIFICAR na obra a tampa do perfil da abertura (120 mm)" in " ".join(textos)


def test_peitoril_longe_da_longarina_avisa():
    """Janela de 1,60 a 2,60 m sem as longarinas dela: o painel de baixo passa 400 mm da longarina de 1,20 m, e o manual aceita 300."""
    from estructo.aplicacoes import metalica_telhamento as tl
    assert not any("no peitoril" in t for t in _textos(*_parede_com_janela(0.15), tl.CORTES))
    assert "no peitoril o painel passa 400 mm" in " ".join(_textos(*_parede_com_janela(0.15, sem=(1.60, 2.60)), tl.CORTES))


@pytest.mark.parametrize("topo", [True, False])
def test_linha_de_dobra_do_rufo_na_parede(monkeypatch, topo):
    """«Falta a linha de dobra no rufo», do Eng. Rodrigo: a dobra de 90° aparece na perspectiva, da ponta à ponta do rufo."""
    import numpy as np

    from estructo.aplicacoes import metalica_fixacoes_telhas_mais as tm
    from estructo.geometria import vista_de_solidos as vs
    vistas, original = [], vs.perspectiva

    def ver(corpos, direita, cima, *args, **k):
        vistas.append((original(corpos, direita, cima, *args, **k), np.array([direita, cima]), corpos))
        return vistas[-1][0]
    monkeypatch.setattr(vs, "perspectiva", ver)
    monkeypatch.setitem(tb.MAIS, "TELHA-TP40", {t: v for t, v in tm.FIGURAS.items() if v[0] == ("RUFO-TOPO-ALVENARIA" if topo else "RUFO-LATERAL-ALVENARIA")})
    monkeypatch.setattr(tb, "PRODUTOS", tb.PRODUTOS[:1])
    tb.das_telhas()
    linhas, leva, _corpos = next(v for v in vistas if any(c.tipo == "parede" and np.vstack(c.faces)[:, 2].max() == 430.0 for c in v[2]))
    h = 40.0 + 3.0                                           # a onda de 40 e 3 de folga
    for x in np.linspace(0.05, 0.95, 7) * tm.COMPR:
        q = leva @ np.array([x, 0.0, h])
        perto = []
        for v in linhas:
            a, d = np.asarray(v.a), np.subtract(v.b, v.a)
            t = min(1.0, max(0.0, float((q - a) @ d) / max(float(d @ d), 1e-9)))
            if abs(float(d @ (leva @ (1.0, 0.0, 0.0)))) > 0.9 * np.linalg.norm(d) * np.linalg.norm(leva @ (1.0, 0.0, 0.0)):
                perto.append(np.linalg.norm(q - a - t * d))
        assert min(perto) < 0.6


# --- a borda do steel deck ----------------------------------------------------------------------------------------------
def _piso(borda=cj.ATE_A_MESA, de=0.0, ate=12.0, duas=False):
    """Mezanino de 12 × 5 m: W 460 × 52,0 (mesa de 152 mm) em y = 0 e 5, W 310 × 28,3 (102 mm) a cada 3 m, todas no contorno."""
    _p, e = _galpao()
    c = e.pavimentos[-1]
    c.vigas.clear()
    for y in (0.0, 5.0, 10.0) if duas else (0.0, 5.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 460 × 52,0"))
    for y in (0.0, 5.0) if duas else (0.0,):
        for x in (0.0, 3.0, 6.0, 9.0, 12.0):
            c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(x, y), (x, y + 5.0)], perfil="W 310 × 28,3"))
    for y in (0.0, 5.0) if duas else (0.0,):
        _por(e, cj.AREA, [(de, y, H), (ate, y, H), (ate, y + 5.0, H), (de, y + 5.0, H)], normal=(0.0, 0.0, 1.0), sentido=cj.HORIZONTAL_DA_VISTA, borda=borda)
    return e, [fc.paginar(e, x).faces[0] for x in e.conjuntos_metalicos if x.tipo == cj.AREA]


def test_borda_vai_a_ponta_da_mesa():
    """Meia mesa a mais em cada lado: 12 + 2 · 0,102 / 2 por 5 + 2 · 0,152 / 2; o primeiro apoio fica a meia mesa da ponta das chapas."""
    assert (pf.perfil("W 460 × 52,0").b, pf.perfil("W 310 × 28,3").b) == (152.0, 102.0)
    e, (f,) = _piso()
    _x, _y, lt, ls = f.regiao.bounds
    assert (ls, lt) == pytest.approx((12.102, 5.152))
    assert sorted({round(a.s, 4) for a in f.donos}) == pytest.approx([0.051, 3.051, 6.051, 9.051, 12.051])
    assert f.no_espaco(0.0, 0.0, 0.0)[:2] == pytest.approx((-0.051, -0.076))
    assert sum(x.largura * (x.s1 - x.s0) for x in csd.faixas(f)) == pytest.approx(12.102 * 5.152)            # toda a laje leva carga às vigas


def test_borda_na_linha_marcada():
    _e, (f,) = _piso(cj.NA_MARCA)
    assert f.regiao.bounds[2:] == pytest.approx((5.0, 12.0))


def test_lado_que_ja_passa_da_mesa_ou_encosta_noutra_laje_fica():
    """Com balanço de 30 cm de um lado, só os outros três andam; entre duas lajes, a viga comum não muda nenhuma."""
    _e, (f,) = _piso(ate=12.3)
    assert f.regiao.bounds[2:] == pytest.approx((5.152, 12.351))
    _e, (a, b) = _piso(duas=True)
    assert [x.regiao.bounds[2] for x in (a, b)] == pytest.approx([5.076, 5.076])
    assert a.no_espaco(a.regiao.bounds[2], 0.0, 0.0)[1] == pytest.approx(5.0) and b.no_espaco(0.0, 0.0, 0.0)[1] == pytest.approx(5.0)


def test_viga_de_concreto_nao_puxa_a_borda():
    """A viga de y = 0 passa a ser de concreto: aquele lado fica na linha marcada, e os outros três vão à ponta da mesa."""
    e, _f = _piso()
    v = e.pavimentos[-1].vigas[0]
    v.perfil = ""
    (f,) = [fc.paginar(e, x).faces[0] for x in e.conjuntos_metalicos if x.tipo == cj.AREA]
    assert f.regiao.bounds[2:] == pytest.approx((5.076, 12.102))
    assert f.no_espaco(0.0, 0.0, 0.0)[1] == pytest.approx(0.0)


# --- as chamadas ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("texto,linhas", [
    ("REBITE POP 4,0x15 mm", ["REBITE POP 4,0x15 mm"]),
    ("01x A CADA 200 mm EM CADA ABA", ["01x A CADA 200 mm", "EM CADA ABA"]),
    ("TERÇA Ue 150 × 60 × 20 × 2,00", ["TERÇA", "Ue 150 × 60 × 20 × 2,00"]),
    ("01x A CADA 500 mm, NA ONDA ALTA", ["01x A CADA 500 mm,", "NA ONDA ALTA"]),
])
def test_texto_da_chamada_quebra_sem_separar_a_unidade(texto, linhas):
    """Pedido do Eng. Rodrigo de 02/01/2027, 10h14: chamadas curtas e texto quebrado, para o detalhe ficar compacto."""
    assert mf.quebrar([texto]) == linhas


def test_chamadas_curtas_fora_do_desenho_e_sem_se_cruzar():
    """Um quadrado de 100 mm com três chamadas à direita, uma com o alvo fundo nele, e uma cota do mesmo lado."""
    f = _Folha(5)
    f.em(0.0, 0.0)
    f.anel(1, [(0, 0), (100, 0), (100, 100), (0, 100)])
    f.medida((100, 0), (100, 30), (1.0, 0.0), 8.0)
    mf.em_coluna(f, (0, 0, 100, 100), [(["A CADA 200 mm"], (100, 90), 1.0), (["MASSA"], (95, 85), 1.0), (["PERFIL"], (100, 15), 1.0)])
    textos = {o.anotacao.texto: o.anotacao.pontos[0] for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    borda, mm = f.p((100, 0))[0], f.mm
    for t in ("A CADA 200 mm", "MASSA"):
        assert 3.0 * mm < textos[t][0] - borda < 12.0 * mm, t
    assert textos["PERFIL"][0] - borda > 11.0 * mm                                                       # além da cota, que fica a 8 mm
    assert textos["A CADA 200 mm"][1] - textos["MASSA"][1] > 2.5 * mm
