"""P.12e1a: a janela da calculadora de consolo. Oráculos: as medidas digitadas (cotas do 3D), o caso C3 da referência
(`test_consolo_p12e1.py`) e os comprimentos das barras contados à mão."""
import math
from dataclasses import replace

import ezdxf
import pytest
from shapely.geometry import Polygon

from estructo import unidades as un
from estructo.aplicacoes import consolo_desenho as cd
from estructo.concreto import consolo as cs
from estructo.desenho import dxf_documento as dx
from estructo.desenho.fonte_romans import largura_do_texto
from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo
from estructo_ui.janelas.esquema_3d import Esquema3D, Linha3D


def _janela(qtbot) -> CalculadoraConsolo:
    j = CalculadoraConsolo()
    qtbot.addWidget(j)
    return j


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    itens = {it.id: it for e in ETAPAS for a in e.abas for g in a.grupos for it in g.itens}
    assert itens["calculadora.consolo"].icone == "consolo"
    assert j.registro.implementado("calculadora.consolo")
    j.registro.executar("calculadora.consolo")
    qtbot.waitUntil(lambda: j._calculadora_consolo.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_consolo)
    assert j._calculadora_consolo.resultado.ok


def test_tela_converte_as_unidades_e_calcula_o_caso_c3(qtbot):
    j = _janela(qtbot)
    for campo, kn in ((j.fg, 200.0), (j.fq, 0.0), (j.hg, 0.0), (j.hq, 30.0)):
        campo.setValue(un.de_interna(kn, "forca", j.u_forca))
    assert j.estado.estado == "desatualizado" and j.croqui.resultado is None
    assert j.calcular()
    r = j.resultado
    assert (r.n, r.phi) == (2, 20.0) and r.as_tir == pytest.approx(6.34, abs=0.01)
    assert j.ind_tirante.valor.text() == "2 ø20"
    assert j.tabela.rowCount() == len(r.verificacoes) and j.tabela_almofada.rowCount() == 11
    j.usar_almofada.setChecked(False)
    assert not j.pa.isEnabled() and j.dados().almofada is None
    assert j.calcular() and j.tabela_almofada.rowCount() == 0 and not j.abas.isTabEnabled(1)


def test_balanco_e_recusado_com_o_motivo(qtbot):
    j = _janela(qtbot)
    j.comprimento.setValue(70)
    j.a.setValue(50)
    assert not j.calcular()
    assert "balanço" in j.erro.text() and j.tabela.rowCount() == 0 and j.documentos_do_detalhe() == []


def test_almofada_fretada_na_janela(qtbot):
    j = _janela(qtbot)
    assert not j.camadas.isEnabled() and j.dados().almofada == cs.DadosAlmofada()
    j.fretada.definir_valor(True)
    assert j.camadas.isEnabled() and j.chapa.isEnabled()
    for campo, valor in ((j.pa, 25), (j.pb, 30), (j.ph, 8), (j.a, 22)):
        campo.setValue(valor)
    p = j.dados().almofada
    assert p.fretada and (p.camadas, p.altura) == (3, pytest.approx(0.041))
    assert j.calcular() and j.tabela_almofada.rowCount() == 12
    textos = _textos(j.documentos_do_detalhe()[0])
    assert {"1xElastômero fretado", "25.0x30.0 (cm)", "Espessura: 4.1 (cm)", "Camadas: 3x8 (mm)", "Chapas: 4x3 (mm)"} <= set(textos)
    j.usar_almofada.setChecked(False)
    assert not j.camadas.isEnabled() and not j.fretada.isEnabled()


def test_esquema_3d_cota_as_medidas_digitadas(qtbot):
    j = _janela(qtbot)
    for campo, valor in ((j.b, 45), (j.comprimento, 50), (j.h_ponta, 30), (j.h_misula, 25), (j.a, 22), (j.pilar, 60)):
        campo.setValue(valor)
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull()
    cena = q.montar()
    medidas = {c.texto: math.dist(c.a, c.b) for c in cena.cotas}
    assert medidas == {"b 45": pytest.approx(45), "50": pytest.approx(50), "30": pytest.approx(30),
                       "h 55": pytest.approx(55), "a 22": pytest.approx(22), "pilar 60": pytest.approx(60)}
    assert not [p for p in cena.pecas if isinstance(p, Linha3D)]            # sem cálculo em dia, sem barras
    assert j.calcular()
    barras = [p for p in q.montar().pecas if isinstance(p, Linha3D)]
    assert len(barras) == j.resultado.n + 2 * j.resultado.camadas_cost
    j.h_misula.setValue(0)
    assert {c.texto for c in q.montar().cotas} == {"b 45", "50", "h 30", "a 22", "pilar 60"}


def test_costura_e_estribos_dentro_do_consolo():
    """Costura do tirante à base; nenhum laço ou estribo sai pela mísula."""
    r = cs.calcular(cs.DadosConsolo())
    d = r.dados
    assert all(0 < y < r.d for y in r.y_costura)
    for y in r.y_costura:
        x = r.fim_costura(y)
        assert 0 < x <= d.comprimento - d.cobrimento + 1e-9
        assert y - d.h_misula * x / d.comprimento >= d.cobrimento - 1e-9
    assert all(0 < x < d.comprimento for x in r.x_estribos)


# Exemplos publicados no manual do programa de referência (docs.tqs.com.br, «Consolos», figuras de 2013 e 2021):
# (b, pilar, comprimento, ponta, mísula, cobrimento), (n, φ) do tirante, φ do estribo | reto do N1, C do N2, laço inteiro,
# C dos estribos, ponta da construtiva
PUBLICADOS = {
    "2021 C1": ((40, 40, 40, 20, 30, 2.5), (4, 16.0), 8.0, 74, 35, 278, [162, 142, 122], 16),
    "2013 C1": ((40, 40, 40, 40, 20, 3.0), (4, 12.5), 6.3, 73, 34, 273, [180, 168, 154], 35)}


@pytest.mark.parametrize("caso", PUBLICADOS)
def test_comprimentos_dos_exemplos_publicados(caso):
    (b, p, comp, hp, hm, c), (n, phi), phi_t, reto, solda, laco, estribos, ponta = PUBLICADOS[caso]
    d = cs.DadosConsolo("C1", b / 100, comp / 100, hp / 100, hm / 100, 0.20, p / 100, c / 100)
    r = replace(cs.calcular(d), n=n, phi=phi, phi_cost=10.0, n_transv=3, phi_transv=phi_t)
    por = {}
    for i in cd.itens(r):
        por.setdefault(i.peca, []).append(i)
    assert por["tirante"][0].medidas[0] == reto and por["tirante"][0].n == n
    assert por["solda"][0].comprimento == solda
    assert por["costura"][0].comprimento == laco
    assert [i.comprimento for i in por["estribo"]] == estribos
    assert por["construtiva"][0].medidas[1] == ponta and por["construtiva"][0].n == 2


def test_consolo_gerado_pela_versao_atual_da_referencia():
    """Consolo C1 de 40/50 com mísula de 30 (C50, c = 2,5) gerado na V26 em 23/12/2026: posições lidas do desenho. A conta à
    mão: tirante com 80 − 5 − 1,6 = 73,4 → 74 e dobra lb = 1,6/4 · 434,8/4,581 = 37,97 → 38;
    laços de 278, 278, 262, 240 e 218 a cada (46,07 − 3,8)/5 = 8,454 cm; construtiva 50 + 0,7 · 14,95 = 60,5 → 60."""
    d = cs.DadosConsolo("C1", 0.40, 0.40, 0.20, 0.30, 0.20, 0.40, 0.025, fck=50.0)
    r = cs.calcular(d)
    r = replace(r, n=4, phi=16.0, phi_cost=10.0, camadas_cost=5, n_transv=5, phi_transv=6.3, d=0.4607, s_cost=0.08454)
    assert [(i.n, i.phi, i.comprimento) for i in cd.itens(r)] == [
        (4, 16.0, 112), (1, 16.0, 35), (2, 10.0, 278), (1, 10.0, 262), (1, 10.0, 240), (1, 10.0, 218), (1, 6.3, 164),
        (1, 6.3, 152), (1, 6.3, 140), (1, 6.3, 128), (1, 6.3, 116), (2, 6.3, 76)]
    assert cd.itens(r)[0].medidas == (74, 38) and cd.itens(r)[-1].medidas == (60, 16)
    assert [100 * y for y in r.y_costura] == pytest.approx([42.27, 33.816, 25.362, 16.908, 8.454], abs=1e-3)
    assert [100 * r.fim_costura(y) for y in r.y_costura[2:]] == pytest.approx([29.649, 18.377, 7.105], abs=1e-3)
    # vértices da construtiva no desenho: 10,815 cm para dentro do pilar, 37,185 cm da face
    assert [(100 * x, 100 * y) for x, y in cd.construtiva(r)] == [
        pytest.approx(q, abs=0.01) for q in ((-10.815, -4.592), (37.185, 31.408), (37.185, 47.5))]


def test_costura_dividida_ate_a_base():
    """d da V26 = h − c − estribo − φ/2; o 1º laço fica c + (φ + φ da costura)/2 abaixo do tirante."""
    r = cs.calcular(cs.DadosConsolo())
    d = r.dados
    primeiro = r.d - d.cobrimento - (r.phi + r.phi_cost) / 2000.0
    assert r.y_costura[0] == pytest.approx(primeiro)
    assert r.y_costura[-1] == pytest.approx(primeiro / r.camadas_cost) and r.s_cost == pytest.approx(r.y_costura[-1])


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def test_detalhe_em_dxf(tmp_path):
    """Sem mísula, tudo igual: laço 2 × 74 + 3 × 34 + 23 = 273; estribo 2 × (32 + 34) + 18 = 150."""
    r = cs.calcular(cs.DadosConsolo(h_ponta=0.40, h_misula=0.0))
    itens = cd.itens(r)
    assert [(i.peca, i.n) for i in itens] == [("tirante", r.n), ("solda", 1), ("costura", r.camadas_cost),
                                              ("estribo", r.n_transv), ("construtiva", 2)]
    assert (itens[2].comprimento, itens[3].comprimento) == (273, 150)
    doc = cd.documento(r)
    textos = _textos(doc)
    assert {"CS1", "Corte A-A", "Corte B-B", "N1", "N2", "N3", "N4", "N5", "C=273", "C=150", "E7018"} <= set(textos)
    assert "VAR" not in textos
    dx.exportar(doc, str(tmp_path / "d.dxf"))
    assert len(ezdxf.readfile(tmp_path / "d.dxf").modelspace()) > 0


def test_tabela_soma_o_que_o_desenho_chama():
    r = cs.calcular(cs.DadosConsolo())
    textos = _textos(cd.documento(r))
    assert textos.count("VAR") == 2                          # costura e estribo variam com a mísula
    for n, i in enumerate(cd.itens(r), 1):
        assert f"N{n}" in textos and f"C={i.comprimento}" in textos
        assert str(i.n * i.comprimento) in textos            # coluna TOTAL
    sem = _textos(cd.documento(cs.calcular(cs.DadosConsolo(almofada=None))))
    assert "Corte B-B" not in sem and "Corte A-A" in sem


@pytest.mark.parametrize("dados", (
    {}, {"b": 0.25, "a": 0.15}, {"b": 0.60, "fg": 400.0, "fq": 100.0, "h_ponta": 0.40, "h_misula": 0.40},
    {"h_misula": 0.0, "h_ponta": 0.45}, {"pilar": 0.80, "comprimento": 0.55, "h_ponta": 0.30, "h_misula": 0.30}))
def test_textos_do_detalhe_nao_se_sobrepoem(dados):
    if dados.get("b") == 0.25:
        dados = {**dados, "almofada": cs.DadosAlmofada(0.15, 0.15)}
    doc = cd.documento(cs.calcular(cs.DadosConsolo(**dados)))
    caixas = []
    for o in doc.objetos:
        t = o.anotacao
        if t is None or t.tipo != "Texto":
            continue
        (x, y), = t.pontos
        w, h = largura_do_texto(t.texto, t.altura_texto) * 0.025, t.altura_texto * 0.025
        c, s = math.cos(t.angulo), math.sin(t.angulo)
        q = [(x + c * u - s * v, y + s * u + c * v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]
        caixas.append((t.texto, Polygon(q)))
    ruins = [(a, b) for k, (a, p) in enumerate(caixas) for b, q in caixas[k + 1:] if p.intersection(q).area > 1e-6]
    assert not ruins


def test_ver_tensoes_abre_o_consolo_no_mef(qtbot):
    """MF.8: o botão calcula o que faltar e abre o MEF na carga última, com a armadura do detalhe."""
    from estructo_ui.ferramenta_isolada import ATUALIZADO
    from estructo_ui.mef import janela as jn
    w = _janela(qtbot)
    w.fq.setValue(w.fq.value() * 1.1)                           # desatualiza: o botão recalcula antes
    j = w.ver_tensoes()
    assert w.estado.estado == ATUALIZADO and j.modelo.casos[1].nome == "Variável"
    assert j.faixa.currentIndex() == jn.ULTIMA and j.armado.fator >= 1.0 and j.resultado is not None
    j.pg_ultima.escolher("Permanente")
    assert w.ver_tensoes() is j and j.armado.combinacao == "ELU do consolo"
    j._salvo = b""
    j.hide()
    j.close()
    j.deleteLater()
