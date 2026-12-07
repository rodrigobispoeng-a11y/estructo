"""Emissão de ponta a ponta (thread «EMISSÃO», pedidos do Eng. Rodrigo de 07/12/2026 12h16–12h24 Cuiabá).

- Sequência das folhas: 1 perspectivas; 2 locação; 3 fundações (sapatas, blocos, estacas, muros); 4 pilares; 5 cada
  pavimento de baixo para cima (fôrmas, vigas, lajes, lajes protendidas); 6 cortes; o memorial no fim.
- Número, nome e código claros: «Nº» e «Código» na lista de emissão, na aba da folha e na marca d'água da tela.
- Lista de emissão: filtro pelo tipo e classificação por clique no título da coluna (só a vista; a numeração não muda).
- Corte esquemático em qualquer lugar da folha (fora da reserva dele não fica vermelho) e mais fino, com os mesmos
  textos e alturas.

Oráculos (cálculo manual):
- Pavimentos Fundação (−1), Térreo (0), Tipo (3), Cobertura (6). Folhas fora de ordem → Perspectivas, Formas da
  Fundação (= locação), Fundações, Pilares, Formas Térreo, Vigas Térreo, Formas Tipo, Vigas Tipo, Lajes Tipo,
  Protendidas Tipo, Formas Cobertura, Cortes, Memorial.
- `comprimir_x` com fator 0,8: B_ESQ = 450 fica; B_DIR = 2250 → 450 + 1800 × 0,8 = 1890; X_MAX = 2960 → 2960 − 360 =
  2600. O prédio (de 450 a 2250) tem 1800 × 0,8 = 1440 unidades.
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas


class _Pav:
    def __init__(self, id_, cota, tipo):
        self.id, self.cota, self.tipo, self.nome = id_, cota, tipo, id_


PAVS = [_Pav("COB", 6.0, "Cobertura"), _Pav("TIPO", 3.0, "Tipo"), _Pav("TER", 0.0, "Térreo"),
        _Pav("FUN", -1.0, "Fundação")]


def _f(titulo, conteudo, pav=""):
    return em.Folha(titulo, conteudo, "A1", pav)


def test_sequencia_padrao_das_folhas():
    folhas = [_f("Cortes", "Cortes"), _f("Vigas Tipo", "Armação de vigas", "TIPO"), _f("Pilares", "Armação de pilares"),
              _f("Formas Cob", "Formas", "COB"), _f("Memorial", em.CONTEUDO_MEMORIAL),
              _f("Prot Tipo", em.CONTEUDO_PROTENDIDAS, "TIPO"), _f("Lajes Tipo", "Armação de lajes", "TIPO"),
              _f("Formas Tipo", "Formas", "TIPO"), _f("Fund", "Armação de fundações"),
              _f("Vigas Ter", "Armação de vigas", "TER"), _f("Formas Ter", "Formas", "TER"),
              _f("Locação", "Formas", "FUN"), _f("Persp", "Perspectivas")]
    ordem = [f.titulo for f in em.ordenar_pela_sequencia(folhas, PAVS)]
    assert ordem == ["Persp", "Locação", "Fund", "Pilares", "Formas Ter", "Vigas Ter", "Formas Tipo", "Vigas Tipo",
                     "Lajes Tipo", "Prot Tipo", "Formas Cob", "Cortes", "Memorial"]


def test_continuacao_fica_junto_e_emitida_nao_muda_de_numero():
    a, a2 = _f("Pilares", "Armação de pilares"), _f("Pilares 2", "Armação de pilares")
    p = _f("Persp", "Perspectivas")
    assert [f.titulo for f in em.ordenar_pela_sequencia([a, a2, p], PAVS)] == ["Persp", "Pilares", "Pilares 2"]
    # nenhuma emitida: a lista inteira na sequência
    assert [f.titulo for f in em.lista_com_novas([a, a2], [p], PAVS)] == ["Persp", "Pilares", "Pilares 2"]
    a.revisao = 0                                   # emitida: as novas vão no fim, a numeração emitida fica
    assert [f.titulo for f in em.lista_com_novas([a, a2], [p], PAVS)] == ["Pilares", "Pilares 2", "Persp"]


def test_cabos_das_lajes_protendidas_vao_para_folha_propria():
    class _Doc:
        def __init__(self, tipo):
            self.aplicacao = {"tipo": tipo}
    assert gf.conteudo_do_documento(_Doc("cabos_laje"), "lajes") == em.CONTEUDO_PROTENDIDAS
    assert gf.conteudo_do_documento(_Doc("elevacao_cabos_laje"), "lajes") == em.CONTEUDO_PROTENDIDAS
    assert gf.conteudo_do_documento(_Doc("laje"), "lajes") == "Armação de lajes"
    assert gf.conteudo_do_documento(_Doc("viga"), "vigas") == "Armação de vigas"
    assert fl.e_armadura(em.CONTEUDO_PROTENDIDAS)
    assert em.CONTEUDO_PROTENDIDAS in em.CONTEUDOS_FOLHA and em.CONTEUDO_CORTES in em.CONTEUDOS_FOLHA


def test_comprimir_x_so_estreita_o_predio():
    from estructo_ui.corte_esquematico import B_DIR, B_ESQ, X_MAX, X_NOMES, comprimir_x
    assert comprimir_x(B_ESQ, 0.8) == B_ESQ and comprimir_x(X_NOMES, 0.8) == X_NOMES
    assert comprimir_x(B_DIR, 0.8) == pytest.approx(1890.0)
    assert comprimir_x(X_MAX, 0.8) == pytest.approx(2600.0)
    assert comprimir_x(1000.0, 1.0) == 1000.0


# --- com o edifício de teste das folhas de fôrmas ---------------------------------------------------------------------
def _gerar_formas(corte_mm=(10000, 20000)):
    from tests.test_corte_escala_livre_04_12 import _gerar
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, pav, hist = _edificio()
    r, _pedidos, corte = _gerar(ed, pav, hist, CriteriosPranchas(), corte_mm)
    return ed, pav, hist, r.novas[0], corte


def test_corte_fora_da_reserva_nao_e_conflito():
    from tests.test_escala_texto_planta_corte_27_11 import _vistas
    ed, _pav, hist, folha, _ = _gerar_formas()
    c = CriteriosPranchas()
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    p = fl.papel_da_folha(folha, c)
    reserva = p.reservas["corte"]
    caixa = fl.caixa_no_papel(vc, docs[vc.documento_id])
    w = caixa[2] - caixa[0]
    # metade dentro da reserva, metade fora (à esquerda, sobre a reserva dos detalhes típicos ou o papel livre)
    dx = (reserva[0] - w / 2) - caixa[0]
    pos = (vc.posicao[0] + dx, vc.posicao[1])
    conflitos = fl.conflitos_da_posicao(ed, folha, vc.id, pos, c)
    assert not [x for x in conflitos if "corte" in x or "típicos" in x]
    # sobre as notas continua travado
    notas = p.reservas["notas"]
    pos = (vc.posicao[0] + (notas[0] + 5) - caixa[0], vc.posicao[1] + (notas[1] + 5) - caixa[1])
    assert any("notas" in x for x in fl.conflitos_da_posicao(ed, folha, vc.id, pos, c))


def test_largura_do_corte_pelo_botao_direito(qtbot):
    from tests.test_corte_escala_livre_04_12 import fl_ponto
    from tests.test_escala_texto_planta_corte_27_11 import _desenho, _vistas
    from estructo_ui.folha.vista_folha import AbaFolha
    ed, _pav, hist, folha, _ = _gerar_formas()
    aba = AbaFolha(hist.projeto, ed, folha.id, hist.executar)
    qtbot.addWidget(aba)
    pedidos = []

    def refazer(doc, n, fator=None):
        f = plf.fator_largura(doc) if fator is None else fator
        pedidos.append((n, f))
        return _desenho(10000 * f, 20000, 2.0 * n, "CORTE")
    aba.refazer_corte = refazer
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    largura_antes = plf._caixa_mm(plf.dxf_do_documento(docs[vc.documento_id]))
    aba.vista.perguntar_largura = lambda atual: 70
    menu = aba.vista.menu_da_vista(fl_ponto(fl.caixa_no_papel(vc, docs[vc.documento_id])))
    next(a for a in menu.actions() if a.text() == "Largura do corte…").trigger()
    docs, vistas = _vistas(ed, folha)
    doc = docs[vistas["corte_esquematico"].documento_id]
    assert pedidos == [(vc.escala, 0.7)] and plf.fator_largura(doc) == pytest.approx(0.7)
    c = plf._caixa_mm(plf.dxf_do_documento(doc))
    assert (c[2] - c[0]) == pytest.approx(0.7 * (largura_antes[2] - largura_antes[0]))
    assert vistas["corte_esquematico"].escala == vc.escala                     # a escala e o texto ficam
    # a troca de escala depois mantém a largura escolhida
    aba.vista.perguntar_escala = lambda atual: 300
    menu = aba.vista.menu_da_vista(fl_ponto(fl.caixa_no_papel(vistas["corte_esquematico"], doc)))
    next(a for a in menu.actions() if a.text() == "Escala…").trigger()
    docs, vistas = _vistas(ed, folha)
    assert pedidos[-1] == (300, pytest.approx(0.7))
    assert plf.fator_largura(docs[vistas["corte_esquematico"].documento_id]) == pytest.approx(0.7)
    hist.desfazer()
    hist.desfazer()
    docs, vistas = _vistas(ed, folha)
    assert plf.fator_largura(docs[vistas["corte_esquematico"].documento_id]) == 1.0


def test_corte_exportado_mais_fino_com_o_mesmo_texto(qtbot):
    from estructo_ui.corte_esquematico import exportar_dxf
    from tests.test_escala_texto_planta_corte_27_11 import _edificio
    ed, pav, _ = _edificio()
    cheio = plf.em_mm(exportar_dxf(ed, None, pavimento_em_edicao=pav.id, escala=200, texto_mm=2.0), 1000.0)
    fino = plf.em_mm(exportar_dxf(ed, None, pavimento_em_edicao=pav.id, escala=200, texto_mm=2.0,
                                  fator_largura=0.7), 1000.0)
    a, b = plf._caixa_mm(cheio), plf._caixa_mm(fino)
    assert (b[2] - b[0]) < (a[2] - a[0])
    assert (b[3] - b[1]) == pytest.approx(a[3] - a[1], rel=0.02)            # a altura não muda
    assert plf.menor_texto_mm(fino) == pytest.approx(plf.menor_texto_mm(cheio))


def test_marca_dagua_e_aba_com_numero_e_codigo(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    ed, _pav, hist, folha, _ = _gerar_formas()
    aba = AbaFolha(hist.projeto, ed, folha.id, hist.executar)
    qtbot.addWidget(aba)
    linha1, linha2 = aba.vista.textos_da_marca_dagua(folha)
    from estructo.desenho.carimbo import codigo_da_folha
    codigo = codigo_da_folha(ed, folha, hist.projeto.criterios_pranchas, projeto=hist.projeto)
    assert linha1.startswith("FOLHA 1 / 1") and codigo in linha1 and "não emitida" in linha1
    assert linha2 == " — ".join(x for x in codigo_esperado_titulo(hist.projeto, ed, folha) if x)
    from PySide6.QtCore import Qt
    assert len(aba.vista.marca_dagua) == 2
    assert all(i.acceptedMouseButtons() == Qt.MouseButton.NoButton for i in aba.vista.marca_dagua)
    assert all(i.zValue() < 0 for i in aba.vista.marca_dagua)


def test_lista_de_emissao_numero_codigo_tipo_e_classificacao(qtbot):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo_ui.janelas.emissao import COLUNAS, TODOS_TIPOS, JanelaListaEmissao
    from tests.test_elementos_fisicos import _edificio as ed_base
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, ed_base())
    pav = sorted(ed.pavimentos, key=lambda p: p.cota)[-1]
    ed.folhas = [_f("Vigas B", "Armação de vigas", pav.id), _f("Pilares", "Armação de pilares"),
                 _f("Planta", "Formas", pav.id), _f("Vigas A", "Armação de vigas", pav.id)]
    j = JanelaListaEmissao(projeto, ed)
    qtbot.addWidget(j)
    col_folha, col_n = COLUNAS.index("Folha"), COLUNAS.index("Nº")

    def titulos():
        return [j.tabela.item(r, col_folha).text() for r in range(j.tabela.rowCount())]
    assert titulos() == ["Vigas B", "Pilares", "Planta", "Vigas A"]                 # pela numeração
    assert [j.tabela.item(r, col_n).text() for r in range(4)] == ["01/04", "02/04", "03/04", "04/04"]
    assert j.tabela.item(0, COLUNAS.index("Código")).text() == codigo_esperado(projeto, ed, ed.folhas[0])
    j.classificar(col_folha)                                                         # alfanumérica
    assert titulos() == ["Pilares", "Planta", "Vigas A", "Vigas B"]
    j.classificar(col_folha)                                                         # de novo: inverte
    assert titulos() == ["Vigas B", "Vigas A", "Planta", "Pilares"]
    j.classificar(COLUNAS.index("Tipo"))                                             # pela sequência dos tipos
    assert titulos() == ["Pilares", "Planta", "Vigas B", "Vigas A"]
    assert not j.alterado()                                                          # classificar não renumera
    j.filtro_tipo.setCurrentText("Armadura de vigas")
    assert sorted(titulos()) == ["Vigas A", "Vigas B"]
    j.filtro_tipo.setCurrentText(TODOS_TIPOS)
    j.numerar_pela_sequencia()                                                       # renumera
    assert [f.titulo for f in j.folhas] == ["Pilares", "Planta", "Vigas B", "Vigas A"] and j.alterado()
    assert titulos() == ["Pilares", "Planta", "Vigas B", "Vigas A"]


def codigo_esperado(projeto, ed, folha):
    from estructo.desenho.carimbo import dados_do_carimbo
    return dados_do_carimbo(projeto, ed, folha)["codigo"]


def codigo_esperado_titulo(projeto, ed, folha):
    from estructo.desenho.carimbo import dados_do_carimbo
    return dados_do_carimbo(projeto, ed, folha)["titulo"]
