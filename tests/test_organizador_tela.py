"""Painel «Organizador» da janela 3D (28/11/2026). Oráculo: contagem das peças do edifício-exemplo pela própria cena
(prismas por tipo e por pavimento), independente do código do organizador."""
from __future__ import annotations

import pytest

from estructo.cena3d import peca_de


@pytest.fixture
def jp(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    yield j
    for janela in list(j.janelas_3d):
        janela.close()


def test_trilho_painel_e_icones(jp):
    from estructo_ui.tema import caminho_icone
    j = jp.abrir_vista3d_em_janela(jp.projeto.edificios[0])
    assert j.acoes_trilho["organizador"].toolTip().startswith("Organizador")
    assert set(j.organizador.acoes) == {"da_selecao", "por_regra", "por_tipo", "cor", "renomear", "excluir"}
    assert all(a.toolTip() and not a.icon().isNull() for a in j.organizador.acoes.values())
    for nome in ("organizador", "grupo_selecao", "grupo_regra", "grupo_tipos"):
        assert caminho_icone(nome).exists()
    assert j.organizador.vazio.isVisibleTo(j.organizador)


def test_grupos_por_tipo_pintam_e_escondem_com_desfazer(jp):
    e = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(e)
    cena = j.vista.cena
    pilares = {peca_de(p) for p in cena.prismas() if p.tipo == "Pilar"}
    novos = j.grupos_por_tipo()
    assert [g.nome for g in novos] == ["Pilares", "Vigas", "Lajes"] and len(e.grupos_3d) == 3
    assert j.membros_grupo(novos[0].id) == pilares
    assert all(cena.cores_efetivas()[k] == novos[0].cor for k in pilares)
    assert j.grupos_por_tipo() == []                                    # de novo: não repete
    assert "Pilares" in j.organizador.lista.item(0).text() and f"{len(pilares)} peças" in j.organizador.lista.item(0).text()
    lajes = novos[2]
    j.organizador.lista.item(2).setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CheckState.Unchecked)
    assert not any(p.tipo == "Laje" for p in cena.mostrados()) and not e.grupos_3d[2].visivel
    jp.pilha_configuracoes.undo()
    assert e.grupos_3d[2].visivel and j.grupos_3d[2].visivel and any(p.tipo == "Laje" for p in cena.mostrados())
    assert lajes.id == e.grupos_3d[2].id


def test_regra_manual_selecao_editar_e_excluir(jp):
    e = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(e)
    cena = j.vista.cena
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    esperado = {peca_de(p) for p in cena.prismas() if p.tipo == "Viga" and p.pavimento_id == tipo.id}
    g = j.novo_grupo_por_regra("Vigas do tipo", ["Viga"], [tipo.id])
    assert j.membros_grupo(g.id) == esperado
    assert j.novo_grupo_por_regra("vazio") is None                       # regra vazia não cria grupo
    assert j.selecionar_grupo(g.id) == esperado and jp._chaves_3d == esperado
    assert j.editar_grupo(g.id, "Vigas e pilares do tipo", tipos=["Viga", "Pilar"])
    assert j.membros_grupo(g.id) > esperado and e.grupos_3d[0].nome == "Vigas e pilares do tipo"
    j.vista.selecionar(sorted(esperado)[:2])
    m = j.novo_grupo_da_selecao(cor=(0.1, 0.2, 0.3))
    assert m.nome == "Grupo 1" and set(m.chaves) == set(sorted(esperado)[:2]) and not m.por_regra
    assert not j.editar_grupo(m.id, "vigas E PILARES do tipo")         # nome já usado
    j.definir_cor_grupo(m.id, None)
    assert e.grupos_3d[1].cor is None
    assert j.excluir_grupo(g.id) and [x.nome for x in e.grupos_3d] == ["Grupo 1"]


def test_grupo_por_regra_acompanha_o_modelo(jp):
    e = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(e)
    g = j.novo_grupo_por_regra("Pilares", ["Pilar"], cor=(1.0, 0.0, 0.0))
    antes = j.membros_grupo(g.id)
    j.vista.carregar(e)                                                  # recarregar refaz a cena
    assert j.membros_grupo(g.id) == antes and all(j.vista.cena.cores_efetivas()[k] == (1.0, 0.0, 0.0) for k in antes)
