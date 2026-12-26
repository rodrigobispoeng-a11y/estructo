"""07/11/2026: Novo edifício começa pela escolha (edifício ou template) e o Início sem projeto
mostra os edifícios recentes; duplo clique abre o projeto com o edifício selecionado."""
from datetime import datetime

from PySide6.QtCore import QSettings

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import template_edificio as tpl
from estructo.modelo.arquivo_provisorio import salvar
from estructo_ui import recentes as rec
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.edificio import JanelaEdificio
from estructo_ui.janelas.novo_edificio import NENHUM, DialogoNovoEdificio, templates_disponiveis


def _projeto(nome="Obra A") -> Projeto:
    p = Projeto(obra=Obra(nome, autores=["A"]))
    adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=5)]))
    adicionar_edificio(p, Edificio("Anexo", "Escritórios", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")]))
    return p


# --- recentes -----------------------------------------------------------------------------
def test_registrar_recentes_sem_repetir(tmp_path):
    cfg = QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat)
    p = _projeto()
    rec.registrar(cfg, p, "a.json", datetime(2026, 11, 7, 10, 0))
    rec.registrar(cfg, _projeto("Obra B"), "b.json", datetime(2026, 11, 7, 11, 0))
    lista = rec.registrar(cfg, p, "a.json", datetime(2026, 11, 7, 12, 0))
    assert [(r.caminho, r.edificio) for r in lista] == [
        ("a.json", "Torre"), ("a.json", "Anexo"), ("b.json", "Torre"), ("b.json", "Anexo")]
    assert lista[0].andares == 6 and lista[0].data_texto == "07/11/2026, 12:00"   # Térreo + 5 tipos
    rec.remover(cfg, "a.json")
    assert {r.caminho for r in rec.ler(cfg)} == {"b.json"}


def test_pagina_recentes_ordena_e_busca(qtbot):
    pagina = rec.PaginaRecentes()
    qtbot.addWidget(pagina)
    pagina.mostrar([rec.Recente("a", "1", "Torre", "Obra B", 4, "2026-11-07T10:00"),
                    rec.Recente("b", "2", "Anexo", "Obra A", 1, "2026-11-07T12:00")])
    assert [r.edificio for r in pagina.visiveis()] == ["Anexo", "Torre"]      # mais recente primeiro
    pagina.ordem.setCurrentIndex(1)
    assert [r.edificio for r in pagina.visiveis()] == ["Anexo", "Torre"]
    pagina.busca.setText("obra b")
    assert [r.edificio for r in pagina.visiveis()] == ["Torre"] and pagina.grade.count() == 1
    assert not pagina.vazio.isVisibleTo(pagina)


def test_inicio_mostra_recentes_e_duplo_clique_abre_o_edificio(qtbot, tmp_path):
    p = _projeto()
    arquivo = salvar(p, tmp_path / "obra.estructo.json")
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    assert janela.inicio.currentWidget() is janela.pagina_recentes and janela.pagina_recentes.grade.count() == 0
    assert janela.abrir_projeto(str(arquivo))
    janela.definir_projeto(None)                         # fecha: volta aos recentes
    assert janela.inicio.currentWidget() is janela.pagina_recentes
    assert [r.edificio for r in janela.pagina_recentes.visiveis()] == ["Torre", "Anexo"]
    anexo = janela.pagina_recentes.visiveis()[1]
    janela.pagina_recentes.recenteAberto.emit(anexo)
    assert janela.projeto is not None and janela.inicio.currentWidget() is janela.vista_principal
    item = janela.modelo_arvore.itemFromIndex(janela.arvore.currentIndex())
    assert item.data() == ("edificio", anexo.edificio_id)
    assert janela.abas_centrais.currentIndex() == 0


def test_recente_apagado_sai_da_lista(qtbot, tmp_path):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    rec.registrar(janela.configuracoes, _projeto(), str(tmp_path / "sumiu.json"))
    janela.atualizar_estado_do_projeto()
    r = janela.pagina_recentes.visiveis()[0]
    assert not janela.abrir_recente(r)
    assert janela.pagina_recentes.visiveis() == []


# --- Novo edifício ------------------------------------------------------------------------
def test_dialogo_lista_templates_da_pasta_e_recentes(qtbot, tmp_path):
    p = _projeto()
    a = tpl.salvar(tpl.do_projeto(p, p.edificios[0]), tmp_path / "residencial.estedf")
    fora = tmp_path / "outra"
    fora.mkdir()
    b = tpl.salvar(tpl.do_projeto(p, p.edificios[1]), fora / "escritorio.estedf")
    assert templates_disponiveis(str(tmp_path), [str(b), "inexistente.estedf"]) == [str(b), str(a)]
    d = DialogoNovoEdificio(str(tmp_path), [str(b)])
    qtbot.addWidget(d)
    assert d.template.itemText(0) == NENHUM and d.template_escolhido() is None and not d.criar_template()
    assert d.template.count() == 3
    d.procurar(str(a))
    assert d.template_escolhido() == str(a)


def test_novo_edificio_com_base_em_template(qtbot, monkeypatch, tmp_path):
    p = _projeto()
    p.edificios[0].fundacao = "Sapatas"
    arquivo = tpl.salvar(tpl.do_projeto(p, p.edificios[0]), tmp_path / "res.estedf")
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X")))
    ordem = []

    def escolha(self):
        ordem.append("escolha")
        self.procurar(str(arquivo))
        return 1

    def dados(self):
        ordem.append("dados")
        return 1
    monkeypatch.setattr(DialogoNovoEdificio, "exec", escolha)
    monkeypatch.setattr(JanelaEdificio, "exec", dados)
    janela.registro.executar("projeto.novo_edificio")
    assert ordem == ["escolha", "dados"]                 # só então abre os Dados do edifício
    novo = janela.projeto.edificios[-1]
    assert novo.fundacao == "Sapatas" and [x.nome for x in novo.pavimentos] == ["Fundação", "Térreo", "Tipo"]
    assert janela._templates_recentes() == [str(arquivo)]


def test_novo_template_de_edificio_nao_cria_edificio(qtbot, monkeypatch, tmp_path):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(_projeto())
    destino = tmp_path / "novo.estedf"

    def escolha(self):
        self.opcao_template.setChecked(True)
        return 1
    monkeypatch.setattr(DialogoNovoEdificio, "exec", escolha)
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: 1)
    monkeypatch.setattr(JanelaEdificio, "salvar_template",
                        lambda self, caminho=None, _f=JanelaEdificio.salvar_template: _f(self, str(destino)))
    antes = len(janela.projeto.edificios)
    janela.registro.executar("projeto.novo_edificio")
    assert len(janela.projeto.edificios) == antes and destino.is_file()
    assert tpl.ler(destino).edificio.nome.startswith("Edifício")


def test_cancelar_a_escolha_nao_abre_os_dados(qtbot, monkeypatch):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(_projeto())
    abertos = []
    monkeypatch.setattr(DialogoNovoEdificio, "exec", lambda self: 0)
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: abertos.append(1) or 1)
    janela.registro.executar("projeto.novo_edificio")
    assert abertos == [] and len(janela.projeto.edificios) == 2
