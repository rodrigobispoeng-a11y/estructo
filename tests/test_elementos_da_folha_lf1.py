"""LF.1 (Eng. Rodrigo, 25/12/2026): cada folha da lista de emissão e da janela Emitir tem um submenu recolhido com os
elementos que fazem parte dela."""
import copy

import pytest

from estructo.desenho.documento import DocumentoDesenho
from estructo.desenho.elementos_da_folha import OUTROS_DESENHOS, SEM_DESENHOS, SO_MEMORIAL, ElementosDasFolhas
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo.documentos_sob_demanda import ListaDocumentos
from estructo.modelo.elementos import Laje, Pilar, Viga
from estructo.modelo.emissao import CONTEUDO_MEMORIAL, Folha, VistaFolha
from estructo.modelo.protensao_lajes import CaboLaje, RegiaoProtensaoUniforme


def _edificio():
    terreo, tipo = Pavimento("Térreo"), Pavimento("Tipo")
    tipo.vigas = [Viga(nome="V10"), Viga(nome="V2")]
    tipo.lajes = [Laje(nome="L1"), Laje(nome="L2")]
    rpu = RegiaoProtensaoUniforme(nome="RPU 3")
    tipo.rpus = [rpu]
    tipo.cabos_laje = [CaboLaje(nome="Cabo 1", rpu_id=rpu.id), CaboLaje(nome="Cabo 2", rpu_id=rpu.id)]
    e = Edificio("Edifício A")
    e.pavimentos = [terreo, tipo]
    e.pilares = [Pilar(nome="P1", nasce_pavimento_id=terreo.id, morre_pavimento_id=tipo.id),
                 Pilar(nome="P9", nasce_pavimento_id=terreo.id, morre_pavimento_id=terreo.id)]
    return e


def _por(e, titulo, *docs, **campos):
    folha = Folha(titulo, **campos)
    e.folhas.append(folha)
    for d in docs:
        e.documentos.append(d)
        e.vistas_folha.append(VistaFolha(folha.id, d.id))
    return folha


def _doc(tipo, nome, pavimento_id="", /, **aplicacao):
    return DocumentoDesenho(tipo=tipo, nome=nome, pavimento_id=pavimento_id, aplicacao=aplicacao)


def _lidos(e, folha):
    return {g.rotulo: (g.quantidade, g.nomes) for g in ElementosDasFolhas(e).da_folha(folha)}


def test_armaduras_pelo_nome_do_detalhe_em_ordem_natural():
    e = _edificio()
    vigas = _por(e, "Vigas", _doc("armadura_viga", "V10", tipo="viga"), _doc("armadura_viga", "V2=V3", tipo="viga"))
    pilares = _por(e, "Pilares", _doc("armadura_pilar", "P1=P4 Lances 1 - 6", tipo="pilar"),
                   _doc("armadura_pilar", "P1=P4 Lances 7 - 8", tipo="pilar"))
    assert _lidos(e, vigas) == {"Vigas": (3, ("V2=V3", "V10"))}
    assert _lidos(e, pilares) == {"Pilares": (2, ("P1=P4 Lances 1 - 6", "P1=P4 Lances 7 - 8"))}


def test_fundacoes_separadas_pelo_tipo_e_a_recusada_no_grupo_dela():
    e = _edificio()
    f = _por(e, "Fundações", _doc("armadura_fundacao", "S1", tipo="sapata"),
             _doc("armadura_fundacao", "B1=B2", tipo="bloco"),
             _doc("armadura_fundacao", "S2", tipo="impossivel_dimensionar", elemento="sapata"),
             _doc("armadura_fundacao", "Estacas Ø40", tipo="estaca"),
             _doc("armadura_fundacao", "Estacas Ø30", tipo="estaca"))
    assert _lidos(e, f) == {"Sapatas": (2, ("S1", "S2")), "Blocos": (2, ("B1=B2",)),
                            "Estacas": (2, ("Estacas Ø30", "Estacas Ø40"))}


def test_lajes_cabos_e_pecas_gravados_na_aplicacao():
    e = _edificio()
    tipo = e.pavimentos[1]
    lajes = _por(e, "Lajes e viga", _doc("armadura_laje", "Tipo - Armadura positiva", tipo.id, tipo="laje",
                                         lajes=[x.id for x in reversed(tipo.lajes)]),
                 _doc("armadura_viga", "V2", tipo="viga"))
    cabos = _por(e, "Cabos", _doc("armadura_laje", "Tipo - Cabos", tipo.id, tipo="cabos_laje",
                                  cabos=[c.id for c in tipo.cabos_laje]),
                 _doc("armadura_laje", "RPU 3", tipo.id, tipo="elevacao_cabos_laje"))
    pecas = _por(e, "Peças", _doc("forma_pre_moldado", "VP1 (2x)", tipo="peca", pecas=["V101", "V102"]))
    assert _lidos(e, lajes) == {"Lajes": (2, ("L1", "L2")), "Vigas": (1, ("V2",))}
    assert _lidos(e, cabos) == {"Cabos de protensão": (1, ("RPU 3",))}
    assert _lidos(e, pecas) == {"Peças pré-moldadas": (2, ("V101", "V102"))}


def test_contencao_piscina_rigidez_e_tipico_fora_das_vigas_e_lajes():
    """Revisão do LF.1: o grupo vem da aplicação, não só do tipo do documento."""
    e = _edificio()
    f = _por(e, "Mista", _doc("armadura_viga", "CE1 VIGA DE COROAMENTO", tipo="cortina"),
             _doc("armadura_laje", "PIS1 LF1 - Armadura positiva", tipo="piscina"),
             _doc("armadura_fundacao", "S1 VIGAS DE RIGIDEZ", tipo="viga_rigidez"),
             _doc("armadura_laje", "Tipo - Detalhe de parede sobre laje", tipo="laje", formato="tipico", lajes=[]),
             _doc("armadura_viga", "V1", tipo="viga"), _doc("armadura_viga", "V1 (capa)", tipo="viga_capa"))
    lidos = _lidos(e, f)
    assert set(lidos) == {"Cortinas", "Piscinas", "Vigas de rigidez", "Detalhes típicos", "Vigas"}
    assert lidos["Vigas"] == (1, ("V1", "V1 (capa)"))


def test_duas_plantas_na_folha_separam_os_pavimentos():
    e = _edificio()
    terreo, tipo = e.pavimentos
    terreo.lajes = [Laje(nome="L1")]
    f = _por(e, "Fôrmas", _doc("planta_formas", "Tipo", tipo.id), _doc("planta_formas", "Térreo", terreo.id),
             _doc("armadura_viga", "V2", tipo="viga"))
    lidos = _lidos(e, f)
    assert lidos["Lajes — Tipo"] == (2, ("L1", "L2")) and lidos["Lajes — Térreo"] == (1, ("L1",))


def test_folha_so_com_plantas_nao_indica_os_elementos_pelo_nome():
    """Eng. Rodrigo, 25/12/2026: «Nas pranchas com plantas apenas, não indique os elementos nominalmente»."""
    e = _edificio()
    tipo = e.pavimentos[1]
    formas = _por(e, "Fôrmas", _doc("corte_esquematico", "Corte esquemático — Tipo", tipo.id),
                  _doc("planta_formas", "Planta de fôrmas — Tipo", tipo.id), _doc("notas_formas", "Notas", tipo.id))
    lajes = _por(e, "Lajes", *(_doc("armadura_laje", f"Tipo - Armadura {x}", tipo.id, tipo="laje",
                                    lajes=[la.id for la in tipo.lajes]) for x in ("positiva", "negativa")),
                 _doc("armadura_laje", "Parede sobre laje", tipo.id, tipo="laje", formato="tipico", lajes=[]))
    cabos = _por(e, "Cabos", _doc("armadura_laje", "Tipo - Cabos", tipo.id, tipo="cabos_laje",
                                  cabos=[c.id for c in tipo.cabos_laje]))
    lidos = _lidos(e, formas)
    assert lidos == {"Plantas": (1, ("Planta de fôrmas — Tipo",)), OUTROS_DESENHOS: (1, ("Corte esquemático",))}
    assert list(lidos) == ["Plantas", OUTROS_DESENHOS]
    assert {r: n for r, (_, n) in _lidos(e, lajes).items()} == {
        "Plantas": ("Tipo - Armadura negativa", "Tipo - Armadura positiva"), "Detalhes típicos": ("Parede sobre laje",)}
    assert {r: n for r, (_, n) in _lidos(e, cabos).items()} == {"Plantas": ("Tipo - Cabos",)}


def test_folha_que_sai_como_planta_do_pavimento_traz_o_nome_dela():
    """P.7l1: a folha de fôrmas sem desenhos próprios emite a planta do pavimento; não é «sem desenhos»."""
    e = _edificio()
    f = _por(e, "Planta de fôrmas", conteudo="Formas", pavimento_id=e.pavimentos[1].id)
    assert _lidos(e, f) == {"Plantas": (1, ("Planta de fôrmas — Tipo",))}


def test_planta_de_formas_com_detalhe_ao_lado_traz_os_elementos_do_pavimento():
    e = _edificio()
    tipo = e.pavimentos[1]
    f = _por(e, "Fôrmas", _doc("corte_esquematico", "Corte esquemático — Tipo", tipo.id),
             _doc("planta_formas", "Planta de fôrmas — Tipo", tipo.id), _doc("notas_formas", "Notas", tipo.id),
             _doc("armadura_viga", "V2", tipo="viga"))
    lidos = _lidos(e, f)
    assert lidos == {"Pilares": (1, ("P1",)), "Vigas": (2, ("V2", "V10")), "Lajes": (2, ("L1", "L2")),
                     OUTROS_DESENHOS: (1, ("Corte esquemático",))}
    assert list(lidos)[-1] == OUTROS_DESENHOS


def test_listar_nao_monta_os_documentos_da_obra():
    """M10: os documentos lidos do arquivo continuam por montar (a obra grande tem centenas)."""
    from dataclasses import asdict
    e = _edificio()
    f = _por(e, "Vigas", _doc("armadura_viga", "V2", tipo="viga"))
    e.documentos = ListaDocumentos.lidos([asdict(d) for d in e.documentos], "documentos")
    assert _lidos(e, f) == {"Vigas": (1, ("V2",))}
    assert e.documentos.pendentes() == 1


# --- telas --------------------------------------------------------------------------------------------------------
@pytest.fixture
def projeto():
    e = _edificio()
    _por(e, "Vigas", _doc("armadura_viga", "V2=V3", tipo="viga"), conteudo="Armação de vigas")
    _por(e, "Pilares", _doc("armadura_pilar", "P1", tipo="pilar"), conteudo="Armação de pilares")
    _por(e, "Vazia")
    _por(e, "Memorial", conteudo=CONTEUDO_MEMORIAL)
    p = Projeto("Obra")
    p.edificios = [e]
    return p


def _texto(tabela, linha):
    return tabela.cellWidget(linha, 0).text()


def _clicar_na_seta(qtbot, tabela, linha):
    from PySide6.QtCore import Qt
    indice = tabela.model().index(linha, tabela.coluna_seta)
    qtbot.mouseClick(tabela.viewport(), Qt.MouseButton.LeftButton, pos=tabela._retangulo_da_seta(indice).center())


def test_lista_nasce_recolhida_e_a_seta_abre_e_recolhe(qtbot, projeto):
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    j = JanelaListaEmissao(projeto, projeto.edificios[0])
    qtbot.addWidget(j)
    j.show()
    assert j.tabela.rowCount() == 4 and not j.tabela.abertas
    _clicar_na_seta(qtbot, j.tabela, 0)
    assert j.tabela.rowCount() == 5 and "Vigas (2):" in _texto(j.tabela, 1) and "V2=V3" in _texto(j.tabela, 1)
    assert not j.escolhidas()                                 # a seta não escolhe a folha
    _clicar_na_seta(qtbot, j.tabela, 0)
    assert j.tabela.rowCount() == 4 and not j.alterado()


def test_escolha_e_comandos_da_lista_com_folhas_abertas(qtbot, projeto):
    from PySide6.QtCore import Qt
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    j = JanelaListaEmissao(projeto, projeto.edificios[0])
    qtbot.addWidget(j)
    j.tabela.botao_todas.click()
    assert j.tabela.rowCount() == 8 and j.tabela.botao_todas.text() == "Recolher todas"
    assert _texto(j.tabela, 5) == SEM_DESENHOS and _texto(j.tabela, 7) == SO_MEMORIAL
    j.tabela.selectAll()
    assert [f.titulo for f in j.escolhidas()] == ["Vigas", "Pilares", "Vazia", "Memorial"]
    j.tabela.clearSelection()
    j.tabela.selectRow(2)                                     # a folha Pilares, abaixo dos elementos da Vigas
    assert [f.titulo for f in j.escolhidas()] == ["Pilares"]
    j.trocar_status("Aguardando emissão")                     # lista de novo: continuam abertas e escolhida
    assert [f.titulo for f in j.escolhidas()] == ["Pilares"] and j.tabela.rowCount() == 8
    assert j.tabela.currentRow() == 2                         # o teclado continua na folha
    j.classificar(2)                                          # por título: os elementos seguem a folha deles
    linha = j.tabela.linha_da_folha(projeto.edificios[0].folhas[0].id)
    assert "V2=V3" in _texto(j.tabela, linha + 1)
    j.tabela.setCurrentCell(linha, 2)
    qtbot.keyClick(j.tabela, Qt.Key.Key_Left)
    assert j.tabela.rowCount() == 7
    qtbot.keyClick(j.tabela, Qt.Key.Key_Right)
    assert j.tabela.rowCount() == 8
    j.filtro.setCurrentText("Aguardando emissão")
    assert j.tabela.rowCount() == 2 and "P1" in _texto(j.tabela, 1)
    j.tabela.selectRow(0)
    j.abrir_escolhida()
    assert j.folha_para_abrir == projeto.edificios[0].folhas[1].id


def test_emitir_com_folhas_abertas_mantem_as_marcas(qtbot, projeto):
    from estructo_ui.janelas.emitir import JanelaEmitir
    e = projeto.edificios[0]
    j = JanelaEmitir(projeto, e, "/tmp")
    qtbot.addWidget(j)
    j.show()
    antes = copy.deepcopy(j.escolhidas())
    _clicar_na_seta(qtbot, j.tabela, 0)
    assert j.tabela.rowCount() == 5 and j.escolhidas() == antes == [f.id for f in e.folhas]
    j._marcar(lambda f: f.titulo == "Pilares")
    assert j.escolhidas() == [e.folhas[1].id]
