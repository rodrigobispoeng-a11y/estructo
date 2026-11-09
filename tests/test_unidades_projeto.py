"""D.2G: unidades do projeto por categoria (tf ou SI) e casas decimais."""
import pytest

import estructo.unidades as u
from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo.arquivo_provisorio import abrir, salvar


def _projeto(**k) -> Projeto:
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[Edificio("T", pavimentos=[Pavimento("Térreo")])], **k)


def test_categorias_cobrem_todas_as_grandezas():
    assert set(u.CASAS_PADRAO) == set(u.GRANDEZAS)


def test_tabela_mistura_perfil_e_escolhas_do_projeto():
    t = u.tabela_de_unidades("SI", {"momento": "tf·m", "forca": "unidade-invalida"})
    assert t["forca"] == "kN" and t["momento"] == "tf·m" and t["pressao"] == "kN/m²"


def test_apresentacao_ativa_e_casas():
    assert u.unidade_de_apresentacao("forca") == "tf"         # TQS sem projeto
    u.definir_apresentacao(u.tabela_de_unidades("SI"), {"forca": 3})
    assert u.unidade_de_apresentacao("forca") == "kN"
    assert u.unidade_de_apresentacao("forca", "TQS") == "tf"  # perfil explícito não muda
    assert u.casas_de_apresentacao("forca", 2) == 3 and u.casas_de_apresentacao("momento", 2) == 2


def test_campo_mostra_na_unidade_e_casas_do_projeto(qtbot):
    from estructo_ui.entrada import CampoNumerico
    u.definir_apresentacao(u.tabela_de_unidades("SI"), {"forca": 1})
    campo = CampoNumerico("forca", 9.80665)                   # 1 tf em kN (unidade interna)
    qtbot.addWidget(campo)
    assert campo.unidade == "kN" and campo.editor.text() == "9,8"


def test_validacao_e_arquivo(tmp_path):
    p = _projeto(unidades={"forca": "kN"}, casas_decimais={"comprimento": 2})
    assert not [x for x in validar(p) if x.severidade == ERRO and x.caminho.startswith(("unidades", "casas"))]
    lido = abrir(salvar(p, tmp_path / "p.estructo.json"))
    assert lido.unidades == {"forca": "kN"} and lido.casas_decimais == {"comprimento": 2}
    p.unidades["forca"] = "m"
    p.casas_decimais["momento"] = 9
    caminhos = {x.caminho for x in validar(p) if x.severidade == ERRO}
    assert {"unidades.forca", "casas_decimais.momento"} <= caminhos


def test_janela_unidades(qtbot):
    from estructo_ui.janelas.unidades import JanelaUnidades, SubstituirUnidades
    p = _projeto()
    j = JanelaUnidades(p)
    qtbot.addWidget(j)
    assert [j.categorias.item(i).text() for i in range(j.categorias.count())] == \
        ["Todas"] + [c for c, _ in u.CATEGORIAS_UNIDADES]
    assert j.tabela.rowCount() == len(u.GRANDEZAS) and not j.barra.botao_aplicar.isEnabled()
    j.categorias.setCurrentRow(3)                          # Força
    assert [g for _, g, _ in j.linhas()] == ["forca", "momento"]
    j.perfil.setCurrentIndex(j.perfil.findData("SI"))
    j.aplicar_base()
    assert j.combos["forca"].currentText() == "kN"
    j.definir_unidade("momento", "tf·m")                   # mistura permitida
    j.definir_casas("forca", 3)
    j.tabela.setCurrentCell(0, 0)
    j.exemplo.setText("1,234567")
    assert j.resultado_exemplo.text() == "→ 1,235 kN"
    assert j.barra.botao_aplicar.isEnabled()
    perfil, unidades, casas = j.resultado()
    assert (perfil, unidades, casas) == ("SI", {"momento": "tf·m"}, {"forca": 3})
    cmd = SubstituirUnidades(p, perfil, unidades, casas)
    cmd.redo()
    assert (p.perfil_unidades, p.unidades, p.casas_decimais) == ("SI", {"momento": "tf·m"}, {"forca": 3})
    cmd.undo()
    assert (p.perfil_unidades, p.unidades, p.casas_decimais) == ("TQS", {}, {})


def test_comando_unidades_muda_a_barra_de_estado(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.unidades import JanelaUnidades
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(_projeto())
    assert janela.unidades.text().startswith("Unidades: tf")

    def exec_falso(self):
        self.perfil.setCurrentIndex(self.perfil.findData("SI"))
        self.aplicar_base()
        return 1
    monkeypatch.setattr(JanelaUnidades, "exec", exec_falso)
    janela.registro.executar("projeto.unidades")
    assert janela.projeto.perfil_unidades == "SI" and janela.unidades.text().startswith("Unidades: kN")
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert janela.unidades.text().startswith("Unidades: tf")
