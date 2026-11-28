"""BIM › Importar IFC e BCF na ribbon (28/11/2026): o botão Importar IFC abre o 3D da compatibilização e carrega o
arquivo; o BCF exporta os itens e lê de volta numa alteração com desfazer. Oráculo do IFC: a mesma parede do
test_ifc_disciplinas (caixa de 9 a 11 m em x); do BCF: o item gravado volta com o mesmo título e o mesmo GUID."""
from __future__ import annotations

import zipfile

import pytest

from tests.test_ifc_disciplinas import IFC_PAREDE_MM
from tests.test_bcf import BCF_DE_FORA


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


def test_botoes_implementados_com_dica_e_icone(jp):
    from estructo_ui.dicas_botoes import DICAS_BOTOES as DICAS
    from estructo_ui.tema import caminho_icone
    for id_ in ("bim.importar_ifc", "bim.bcf"):
        assert jp.registro.implementado(id_) and DICAS[id_]
    menu = jp.menu_bcf()
    acoes = {a.objectName(): a for a in menu.actions()}
    assert set(acoes) == {"bcf_exportar", "bcf_importar"} and all(a.toolTip() for a in acoes.values())
    assert caminho_icone("importar_bcf").exists() and not acoes["bcf_importar"].icon().isNull()


def test_importar_ifc_abre_a_compatibilizacao_e_carrega(jp, tmp_path, monkeypatch):
    from estructo_ui.vista3d.janela import JanelaVista3D
    caminho = tmp_path / "Obra-ARQ-R01.ifc"
    caminho.write_text(IFC_PAREDE_MM, encoding="ascii")
    monkeypatch.setattr(JanelaVista3D, "escolher_arquivo_ifc", lambda self: str(caminho))
    monkeypatch.setattr(JanelaVista3D, "escolher_disciplina_ifc", lambda self, c: "EST × ARQ")
    janela = jp.importar_ifc()
    assert janela is not None and "Compatibilização" in janela.windowTitle()
    assert [m.disciplina for m in janela.modelos_ifc] == ["EST × ARQ"]


def test_exportar_e_importar_pela_janela_com_desfazer(jp, tmp_path):
    from estructo.modelo.anotacoes import Anotacao
    from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
    e = jp.projeto.edificios[0]
    item = Anotacao("Prumada AF-1 na viga V3", disciplina="EST × HID", status="Pendente", autor="Rodrigo",
                    data="28/11/2026", camera={"foco": (0.0, 0.0, 0.0), "posicao": (10.0, 0.0, 0.0),
                                               "cima": (0.0, 0.0, 1.0), "ortogonal": False, "campo": 30.0})
    jp._configurar(SubstituirAnotacoes(jp.projeto, e, list(e.anotacoes) + [item]))
    saida = tmp_path / "hid.bcfzip"
    assert jp.exportar_bcf(e, str(saida), "EST × HID") == str(saida)
    with zipfile.ZipFile(saida) as z:
        assert f"{item.id}/markup.bcf" in z.namelist()
    # BCF de outro programa: um tópico novo entra numa alteração
    fora = tmp_path / "eletrica.bcfzip"
    with zipfile.ZipFile(fora, "w") as z:
        for nome, texto in BCF_DE_FORA.items():
            z.writestr(nome, texto.encode("utf-8"))
    antes = len(e.anotacoes)
    assert jp.importar_bcf(e, str(fora), "EST × ARQ") == (1, 0)
    novo = jp.projeto.edificios[0].anotacoes[-1]
    assert len(jp.projeto.edificios[0].anotacoes) == antes + 1
    assert (novo.id, novo.titulo, novo.disciplina) == ("3f2504e0-4f89-11d3-9a0c-0305e82c3301",
                                                       "Eletroduto no fundo da viga V12", "EST × ELE")
    # o próprio BCF exportado volta sem duplicar
    assert jp.importar_bcf(jp.projeto.edificios[0], str(saida), "EST × HID") == (0, 0)
    jp.pilha_configuracoes.undo()
    assert len(jp.projeto.edificios[0].anotacoes) == antes


def test_bcf_ruim_nao_altera(jp, tmp_path):
    ruim = tmp_path / "ruim.bcfzip"
    ruim.write_text("não é zip")
    antes = list(jp.projeto.edificios[0].anotacoes)
    assert jp.importar_bcf(jp.projeto.edificios[0], str(ruim), "EST × ARQ") is None
    assert jp.projeto.edificios[0].anotacoes == antes
    assert jp.exportar_bcf(jp.projeto.edificios[0], str(tmp_path / "x.bcfzip"), "EST × ELE") is None
