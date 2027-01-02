"""AS.2z6: as fixações típicas das telhas e dos painéis e as bordas do steel deck. Oráculos: os números impressos nos manuais de instalação da Kingspan
Isoeste (telha TP-40; Isotelha Trapezoidal, v09; Painel Isofachada; Isofachada RB) e as medidas lidas nos modelos de steel deck do escritório (D-4587 e D-4588)."""
import dataclasses
import json
import math

import pytest

from estructo.aco import biblioteca as bb
from estructo.aco import biblioteca_dados as bd
from estructo.aplicacoes import metalica_deck_detalhes as dt
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_fixacoes_tipicas as ft
from estructo.aplicacoes import metalica_telha_detalhes as td
from estructo.aplicacoes import metalica_telhamento as mt
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp
from tests.test_fechamentos_as9a import OITAO, _parede, _telhado

ISOTELHA = dict(linha=pr.TERMICA, produto="Isotelha trapezoidal 1000")
ISOFACHADA = dict(linha=pr.ISOTERMICO, produto="Isofachada 1100")


def _produto(nome):
    return pr.produtos()[nome]


def _variante(p, nome):
    return next(v for v in p.variantes if v.nome == nome)


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _docs(p, e, pedaco: str) -> dict:
    nomes = frozenset(i.nome for i in md.inventario(md.montar(e, p.criterios)) if pedaco in i.nome)
    return {d.nome: _textos(d) for d in md.documentos(e, p.criterios, md.Escolha(desenhos=nomes))[0]}


def _tipicas(p, e) -> list[str]:
    """Os textos dos desenhos de fixações, que continuam noutro quando não cabem num só (AS.2z7)."""
    return [t for textos in _docs(p, e, ft.NOME).values() for t in textos]


# --- os números dos manuais ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nucleo, texto, mm", [(20, '3.1/4"', 82.55), (30, '4"', 101.6), (50, '5"', 127.0)])
def test_parafuso_da_isotelha_pela_espessura(nucleo, texto, mm):
    """O manual dá 3.1/4", 4" e 5" para 20, 30 e 50 mm, no alto do trapézio; o parafuso passa a crista de 40 mm e o isolante e sobra para a terça."""
    p = _produto("Isotelha trapezoidal 1000")
    x = fx.no_apoio(p, _variante(p, f"PIR {nucleo} mm"))
    assert x.texto.endswith(texto) and x.compr == pytest.approx(mm, abs=1.0)
    assert x.compr > nucleo + 40.0
    assert fx.onde(p) == fx.ONDA_ALTA


def test_isotelha_tem_dois_trapezios_por_telha():
    """Manual v09: trapézios a cada 500 mm em 1000 de largura útil, e dois parafusos por telha em cada terça."""
    p = _produto("Isotelha trapezoidal 1000")
    assert round(p.util / p.passo) == 2
    assert pr.nas_ondas(round(p.util / p.passo)) == [0, 1]
    assert td.largura_total(p) == 1085.0


def test_trapezoidal_40_prende_na_onda_baixa():
    p = _produto("Trapezoidal 40/980")
    x = fx.no_apoio(p, p.variantes[0])
    assert (x.texto, fx.onde(p)) == ('PFS 12-14x3/4"', fx.ONDA_BAIXA)
    assert (fx.maior_balanco(p), fx.costura_no_transpasse(p), fx.CADA_COSTURA, fx.DO_TRANSPASSE) == (200.0, 3, 500.0, 250.0)


@pytest.mark.parametrize("e, pe, alto", [(50.0, 170.0, 270.0), (70.0, 190.0, 290.0), (100.0, 220.0, 320.0)])
def test_desenvolvimento_dos_perfis_do_isofachada(e, pe, alto):
    """Pé (manual): 170, 190 e 220 mm. À mão: 30 + e + 20 + 50 de volta (a pingadeira é dobrada sobre si) + duas bainhas de 10 = e + 120.
    Topo: 50 + (e + 20) + 100 + 20 + 20 + uma bainha de 10 = e + 220; o manual imprime 310 para 100 mm, e a soma das medidas dele dá 320 (D-4587)."""
    assert fx.desenvolvimento(fx.perfil_do_pe(e), 2) == pytest.approx(pe)
    assert fx.desenvolvimento(fx.perfil_do_alto(e), 1) == pytest.approx(alto)


def test_rb_prende_pelo_encaixe_sem_clipe():
    base = _produto("Isofachada 1100")
    p = dataclasses.replace(base, nome="Isofachada RB 1040")
    assert fx.rb(p) and not fx.rb(base)
    textos = [fx.do_painel(fx.NO_ENCAIXE_RB, dataclasses.replace(base.variantes[0], nucleo=n)).texto for n in (0.05, 0.07, 0.10)]
    assert [t.split("x")[1] for t in textos] == ['2"', '3.1/4"', '5"']


# --- os arremates -----------------------------------------------------------------------------------------------------
def test_rufo_lateral_com_pingadeira_e_bainhas():
    """Abas de 200: 200 + 200 + 20 da pingadeira + 2 · 10 das bainhas = 440 mm; a área é a do desenvolvimento, e a pingadeira sai a 135° da aba."""
    _p, e, _tercas, telha = _telhado()
    rufos = [x for x in fc.paginar(e, telha).pecas if x.tipo == ar.LATERAIS]
    assert rufos
    for x in rufos:
        assert x.desenvolvimento == pytest.approx(2 * x.aba + 0.04)
        assert x.area == pytest.approx(x.desenvolvimento * x.comprimento, rel=1e-6)
        _deitada, de_pe, pingo = x.abas[:3]           # as do primeiro trecho entre terças
        desce = [b - a for a, b in zip(de_pe[1], de_pe[2])]
        vai = [b - a for a, b in zip(pingo[1], pingo[2])]
        assert math.hypot(*vai) == pytest.approx(0.020)
        cos = sum(a * b for a, b in zip(desce, vai)) / math.hypot(*desce) / 0.020
        assert math.degrees(math.acos(cos)) == pytest.approx(45.0)           # o desvio de 45° é o canto de 135°


def test_rufo_encosta_na_onda_alta_da_isotelha():
    """O trapézio da Isotelha fica na borda dela (manual v09), e o rufo é costurado nele: a borda da seção está no alto, a 40 mm do isolante."""
    produto = _produto("Isotelha trapezoidal 1000")
    v = _variante(produto, "PIR 30 mm")
    altos = [(round(x, 3), round(c, 3)) for x, _b, c in produto.secao(v)]
    assert altos == [(0.0, 0.07), (0.015, 0.07), (0.035, 0.03), (0.465, 0.03), (0.485, 0.07), (0.515, 0.07), (0.535, 0.03), (0.965, 0.03), (0.985, 0.07), (1.0, 0.07)]
    assert mt.dobras_da_onda(produto, 10) == [0.015, 0.035, 0.465, 0.485, 0.515, 0.535, 0.965, 0.985]
    p, e, *_ = _telhado(**ISOTELHA, espessura="PIR 30 mm")
    corte = [x for n, t in _docs(p, e, "Detalhes do telhamento").items() for x in t]
    assert corte[corte.index("CORTE C - LATERAL") - 40:].count("01x A CADA 500 mm") >= 1


@pytest.mark.parametrize("nome, limite, texto", [("Trapezoidal 40/980", 200, "o manual aceita até 200"), ("Trapezoidal 25/1020", 200, "o manual aceita até 200"),
                                                 ("Ondulada 17/995", 300, "o usual é até 300"), ("Isotelha trapezoidal 1000", 300, "o manual aceita até 300")])
def test_limite_do_beiral_e_de_quem_ele_e(nome, limite, texto):
    """TP-40: 200 mm; Isotelha: 300 mm; sem manual, os 300 usuais (D-3587). Com 450 mm além da terça, todas avisam."""
    produto = _produto(nome)
    p, e, *_ = _telhado(linha=produto.linha, produto=nome, espessura=produto.variantes[-1].nome, inferior=0.45)
    assert fx.maior_balanco(produto) == limite
    assert any(texto in x for x in td.notas(md.montar(e, p.criterios).telhas[0]))


def test_mesa_do_apoio_e_a_mais_estreita_das_tercas_da_telha():
    p, e, tercas, _telha = _telhado()
    d = md.montar(e, p.criterios)
    assert not any("VERIFICAR: a mesa" in x for x in ft.notas(d.o, d.telhas))
    estreita = next(b for b in e.barras_metalicas if b.id in tercas.barras.values())
    estreita.perfil = "Ue 75 × 40 × 15 × 1,50"
    from estructo.modelo import perfis_metalicos as pf
    mesa = pf.perfil(estreita.perfil).b
    assert ft.do_apoio(d.o, *d.telhas).b == mesa == min(pf.perfil(b.perfil).b for b in e.barras_metalicas if b.id in tercas.barras.values())


def test_painel_fino_nao_ganha_o_detalhe(monkeypatch):
    """Um «Isofachada» próprio com a espessura da chapa, e não do painel: o encaixe com o clipe não cabe em menos de 30 mm."""
    base = _produto("Isofachada 1100")
    fino = dataclasses.replace(base, nome="Isofachada fina", variantes=(dataclasses.replace(base.variantes[0], nome="0,43 mm", e=0.00043, nucleo=0.0),))
    monkeypatch.setitem(pr.PRODUTOS, fino.nome, fino)
    p, e, *_ = _parede(OITAO, produto=dict(linha=pr.ISOTERMICO, produto=fino.nome, espessura="0,43 mm"))
    assert _docs(p, e, ft.NOME) == {}
    assert any("pelo fabricante" in x for t in _docs(p, e, "Detalhes do telhamento").values() for x in t)


# --- as folhas ---------------------------------------------------------------------------------------------------------
def test_folha_da_trapezoidal():
    p, e, *_ = _telhado()
    t = _tipicas(p, e)
    for titulo in (ft.NO_APOIO, ft.RUFO, ft.UM_NO_OUTRO):
        assert titulo in t
    assert 'PFS 12-14x3/4"' in t and "NA ONDA BAIXA" in t and "01x A CADA 100 mm" in t
    assert any("O manual usa 03 parafusos" in x for x in t)


def test_isotelha_prende_pela_crista_na_secao_e_nos_cortes():
    p, e, *_ = _telhado(**ISOTELHA, espessura="PIR 30 mm", comprimento=4.0, recobrimento=0.15)
    t = _tipicas(p, e)
    assert "NO ALTO DO TRAPÉZIO" in t and "02x POR TELHA EM CADA TERÇA" in t
    (_n, d), = _docs(p, e, "Detalhes do telhamento").items()
    assert any(x.startswith('PFS 12-14x4"') for x in d)
    assert "04x POR TELHA EM CADA ABA" in d and "04x POR TELHA NA ONDA ALTA" in d
    junto = " ".join(d)
    assert "VERIFICAR: o recobrimento na emenda é de 150 mm" in junto and "pede 250 mm" in junto


def test_isotelha_com_pouca_inclinacao_avisa():
    p, e, *_ = _telhado(**ISOTELHA, espessura="PIR 30 mm")
    d = md.montar(e, p.criterios).telhas[0]
    assert not any("inclinação" in x for x in td.notas(d))                      # 10 %
    for f in d.p.faces:
        f.inclinacao = 0.05
    assert any("inclinação de 6 %" in x for x in td.notas(d))


def test_folha_do_isofachada_no_piso_e_suspenso():
    p, e, *_ = _parede(OITAO, produto=dict(**ISOFACHADA, espessura="50 mm"))
    t = _tipicas(p, e)
    assert ft.PAINEL in t and ft.TOPO in t
    assert (ft.U_DO_PISO in t) != (ft.SUSPENSO in t)
    assert "CLIPE PAINEL 50 mm" in t and 'PFS 12-14x1.1/2"' in t


def test_caixa_e_folha_das_fixacoes():
    """O desenho segue a caixa do tipo dele no «Gerar detalhamento» e vai à folha dos detalhes do telhamento."""
    p, e, *_ = _telhado()
    itens = [i for i in md.inventario(md.montar(e, p.criterios)) if i.nome.startswith(ft.NOME)]
    assert [i.tipo for i in itens] == [md._DA_MACRO[cj.COBRIR]]
    from estructo.desenho import folhas_metalicas as fm
    (d,) = md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset([itens[0].nome])))[0]
    assert fm.assunto(d) == fm.DETALHES_DAS_TELHAS


# --- steel deck -------------------------------------------------------------------------------------------------------
def test_pe_da_cinta():
    """Laje de 150 com fôrma de 75: a 45°, o pé começa a 75 da borda. Com a onda alta de 78 a 196, começa em 78; com ela de 300 a 420, em 300; sem onda
    alta em que caiba, fica nos 45°."""
    assert dt.pe_da_cinta([], 150.0, 75.0) == 75.0
    assert dt.pe_da_cinta([[(-196.0, 75.0), (-78.0, 75.0), (-60.0, 0.0)]], 150.0, 75.0) == 78.0
    assert dt.pe_da_cinta([[(-420.0, 75.0), (-300.0, 75.0)]], 150.0, 75.0) == 300.0
    assert dt.pe_da_cinta([[(-60.0, 75.0), (-20.0, 75.0)]], 150.0, 75.0) == 75.0


def test_contencao_como_nos_modelos():
    """Chapa de 227 do modelo: 50 da aba + 150 da altura + 27 do lábio na linha média; por fora, 29. A cinta tem 50 de largura e 50 de pé."""
    assert (dt.ABA, dt.CINTA, dt.PE_DA_CINTA, dt.TAMPA, dt.CAPA) == (50.0, 50.0, 50.0, 25.0, 50.0)
    assert dt.ABA + 150.0 + dt.LABIO == pytest.approx(227.0, abs=2.0)


def test_copia_da_isotelha_guarda_a_borda_na_onda_alta():
    """Arquivo do escritório, projeto e dados para a IA: a cópia volta com as cristas em 0, 500 e 1000 mm."""
    x = pp.de_fabrica("Isotelha trapezoidal 1000", "Cópia")
    pelo_arquivo, = bb.ler_produtos(json.loads(json.dumps([dataclasses.asdict(x)])))
    pela_ia = bd.de_json(bd.PRODUTOS, json.loads(json.dumps(bd.para_json(x))))
    for y in (pelo_arquivo, pela_ia):
        assert y == x
        altos = [a for a, _b, c in y.secao(y.variantes[0]) if c == pytest.approx(0.040 + 0.020)]
        assert altos == pytest.approx([0.0, 0.015, 0.485, 0.515, 0.985, 1.0])


def test_arquivo_antigo_abre_com_a_borda_na_onda_baixa():
    bruto = dataclasses.asdict(pp.de_fabrica("Trapezoidal 40/980", "Cópia"))
    del bruto["borda_na_crista"]
    assert not bb.ler_produtos([bruto])[0].borda_na_crista


def test_borda_na_crista_so_com_crista():
    x = pp.de_fabrica("Isotelha trapezoidal 1000", "Cópia")
    assert pp.problemas(dataclasses.replace(x, borda_na_crista="sim"))
    assert not pp.completo(dataclasses.replace(x, crista=0.0, rampa=0.0)).borda_na_crista
