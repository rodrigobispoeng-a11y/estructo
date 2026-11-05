"""C.2: assistente Novo projeto, salvar e abrir na janela, projeto incompleto identificado."""
import math

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from estructo.modelo import Obra, Projeto
from estructo.modelo import arquivo_provisorio
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.projeto import AssistenteNovoProjeto, atributos_do_projeto


def test_assistente_monta_o_projeto(qtbot):
    a = AssistenteNovoProjeto()
    qtbot.addWidget(a)
    a.obra.setText("Residencial Aurora")
    a.autores.setText("Eng. Rodrigo; Eng. Ana")
    a.cidade.setText("Manaus")
    a.uf.setText("am")
    a.norte.editor.setText("30")
    a.norte.editor.textEdited.emit("30")
    a.cota.editor.setText("42,5")
    a.cota.editor.textEdited.emit("42,5")
    a.perfil.setCurrentIndex(a.perfil.findData("SI"))
    p = a.projeto()
    assert p.obra.nome == "Residencial Aurora" and p.obra.autores == ["Eng. Rodrigo", "Eng. Ana"]
    assert p.obra.uf == "AM"
    assert p.norte == pytest.approx(math.radians(30))     # guardado em rad (ADR-0001)
    assert p.cota_referencia == pytest.approx(42.5)
    assert p.perfil_unidades == "SI"
    assert [e.nome for e in p.edificios] == ["Edifício"]


def test_assistente_em_branco_gera_projeto_incompleto_com_resumo(qtbot):
    a = AssistenteNovoProjeto()
    qtbot.addWidget(a)
    a.show()
    for _ in range(3):
        a.next()
    assert "incompleto" in a.resumo.text()
    textos = [a.pendencias.item(i).text() for i in range(a.pendencias.count())]
    assert "Nome da obra não informado." in textos
    assert a.projeto().incompleto()


def test_adaptador_autores(qtbot):
    p = Projeto(obra=Obra("X", autores=["A", "B"]))
    vista = atributos_do_projeto(p)
    assert vista.get("autores") == "A; B"
    vista["autores"] = "C;  D ; "
    assert p.obra.autores == ["C", "D"]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_novo_pelo_comando(janela, monkeypatch):
    def exec_falso(self):
        self.obra.setText("Obra Nova")
        return 1
    monkeypatch.setattr(AssistenteNovoProjeto, "exec", exec_falso)
    janela.registro.executar("projeto.novo")
    assert janela.projeto.obra.nome == "Obra Nova"
    assert janela.item_projeto.text() == "Obra Nova"
    assert "*" in janela.barra_topo.titulo.text()        # ainda não está em disco
    # Mudança de especificação (Eng. Rodrigo, 05/11/2026, ROADMAP C.9.3 (a) e C.9.4): o edifício
    # criado pelo assistente começa com o pavimento "Fundação" (pé-direito 0,00 m), então a antiga
    # pendência "edifício sem pavimentos" (C.3) não existe mais.
    assert [p.nome for p in janela.projeto.edificios[0].pavimentos] == ["Fundação"]
    assert janela.projeto.edificios[0].criado_em != ""
    assert "Dados do projeto completos" in janela.texto_estado.text()


def test_projeto_incompleto_aparece_em_ocorrencias(janela):
    janela.definir_projeto(Projeto())
    assert "Projeto incompleto" in janela.texto_estado.text()
    textos = [janela.lista_ocorrencias.item(i).text() for i in range(janela.lista_ocorrencias.count())]
    assert "Nome da obra não informado." in textos


def test_salvar_e_abrir(janela, tmp_path, monkeypatch):
    destino = str(tmp_path / "aurora")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (destino, "")))
    janela.definir_projeto(Projeto(obra=Obra("Aurora")))
    assert janela.registro.executar("projeto.salvar") is None
    salvo = destino + arquivo_provisorio.EXTENSAO
    assert janela.caminho_projeto == salvo
    assert janela.pilha_desfazer.isClean() and "*" not in janela.barra_topo.titulo.text()
    assert "incompleto" in janela.statusBar().currentMessage()   # sem pavimentos ainda

    outra = JanelaPrincipal()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (salvo, "")))
    outra.registro.executar("projeto.abrir")
    assert outra.projeto.obra.nome == "Aurora" and outra.projeto.id == janela.projeto.id
    outra.deleteLater()


def test_abrir_arquivo_invalido_avisa_e_mantem_estado(janela, tmp_path, monkeypatch):
    ruim = tmp_path / "ruim.estructo.json"
    ruim.write_text("{}", encoding="utf-8")
    avisos = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: avisos.append(a[2])))
    assert not janela.abrir_projeto(str(ruim))
    assert janela.projeto is None and "não é um arquivo" in avisos[0]


def test_alteracao_nao_salva_pergunta_antes_de_abrir(janela, monkeypatch):
    janela.definir_projeto(Projeto(obra=Obra("A")))
    vista = atributos_do_projeto(janela.projeto)
    janela.inspector.objetos = [vista]
    janela._aplicar_propriedades({"obra": "B"})
    perguntas = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda *a, **k: perguntas.append(1) or QMessageBox.StandardButton.Cancel))
    assert not janela.abrir_projeto("qualquer.json")
    assert perguntas == [1] and janela.projeto.obra.nome == "B"
