"""C.2: assistente Novo projeto, salvar e abrir na janela, projeto incompleto identificado."""
import json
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
    a.perfil.setCurrentIndex(a.perfil.findData("SI"))
    p = a.projeto()
    assert p.obra.nome == "Residencial Aurora" and p.obra.autores == ["Eng. Rodrigo", "Eng. Ana"]
    assert p.obra.uf == "AM"
    assert p.norte == pytest.approx(math.radians(30))     # guardado em rad (ADR-0001)
    assert p.perfil_unidades == "SI"
    assert [e.nome for e in p.edificios] == ["Edifício"]


def test_assistente_sem_cota_de_referencia(qtbot):
    # Decisão do Eng. Rodrigo (05/11/2026, DUVIDAS D-08, ROADMAP C.9.6): o projeto não tem "cota de
    # referência"; o Z global é só a cota absoluta N.O definida no editor do edifício. O assistente
    # informa isso no lugar do antigo campo "Cota do nível 0,00" e mantém o referencial altimétrico.
    from estructo_ui.janelas.projeto import DESCRICAO_PROJETO, MAPA_PROJETO, TEXTO_COTAS_ABSOLUTAS
    from PySide6.QtWidgets import QLabel
    a = AssistenteNovoProjeto()
    qtbot.addWidget(a)
    assert not hasattr(a, "cota")
    textos = [r.text() for r in a.aviso_cotas.findChildren(QLabel)]
    assert TEXTO_COTAS_ABSOLUTAS in textos
    assert "N.O" in TEXTO_COTAS_ABSOLUTAS and "Dados do edifício" in TEXTO_COTAS_ABSOLUTAS
    a.referencial.setText("RN da prefeitura")
    assert a.projeto().referencial_altimetrico == "RN da prefeitura"
    chaves = [p.chave for p in DESCRICAO_PROJETO.propriedades]
    assert "cota_referencia" not in chaves and "cota_referencia" not in MAPA_PROJETO
    assert "referencial_altimetrico" in chaves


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


def _arquivo_antigo_com_cota_referencia(tmp_path, valor):
    # Arquivo provisório anterior ao C.9.6: o projeto ainda trazia "cota_referencia".
    caminho = tmp_path / "antigo.estructo.json"
    arquivo_provisorio.salvar(Projeto(obra=Obra("Antigo")), caminho)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["projeto"]["cota_referencia"] = valor
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    return str(caminho)


def test_abrir_arquivo_antigo_com_cota_referencia_avisa(janela, tmp_path, monkeypatch):
    # Decisão do Eng. Rodrigo (05/11/2026, DUVIDAS D-08, ROADMAP C.9.6): a cota de referência saiu do
    # projeto; arquivo antigo com valor diferente de zero abre e a tela mostra o aviso do domínio.
    caminho = _arquivo_antigo_com_cota_referencia(tmp_path, 812.40)
    avisos = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: avisos.append(a[2])))
    assert janela.abrir_projeto(caminho)
    assert janela.projeto.obra.nome == "Antigo" and not hasattr(janela.projeto, "cota_referencia")
    assert len(avisos) == 1 and "812,400 m" in avisos[0] and "descartada" in avisos[0]
    assert "aviso" in janela.statusBar().currentMessage()
    textos = [janela.lista_ocorrencias.item(i).text() for i in range(janela.lista_ocorrencias.count())]
    assert any("812,400 m" in t for t in textos)            # também em Ocorrências
    janela.definir_projeto(Projeto(obra=Obra("Outro")))        # trocar de projeto limpa o aviso
    textos = [janela.lista_ocorrencias.item(i).text() for i in range(janela.lista_ocorrencias.count())]
    assert not any("812,400 m" in t for t in textos)


def test_abrir_arquivo_antigo_com_cota_referencia_zero_nao_avisa(janela, tmp_path, monkeypatch):
    caminho = _arquivo_antigo_com_cota_referencia(tmp_path, 0.0)
    avisos = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: avisos.append(a[2])))
    assert janela.abrir_projeto(caminho)
    assert avisos == [] and janela.avisos_de_leitura == []
