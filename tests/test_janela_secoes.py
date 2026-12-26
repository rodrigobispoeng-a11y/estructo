"""C.5: janela de seções (prévia, propriedades, overrides)."""
import pytest

from estructo.modelo import Obra, Projeto, Secao
from estructo_ui.janelas.secoes import JanelaSecoes


def _janela(qtbot, *secoes):
    j = JanelaSecoes(Projeto(obra=Obra("X"), secoes=list(secoes)))
    qtbot.addWidget(j)
    j.show()
    return j


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_mostra_propriedades_em_cm(qtbot):
    j = _janela(qtbot, Secao("V20x60", "retangular", {"b": 0.20, "h": 0.60}))
    # A = 1200 cm²; Iy = 0,0036 m⁴ = 360.000 cm⁴
    assert j.rotulos_calculados["area"].text() == "1.200,0 cm²"
    assert j.rotulos_calculados["iy"].text() == "360.000,0 cm⁴"
    assert j.campos_parametros["b"].editor.text() == "20,0"
    assert not j.campos_parametros["bf"].isVisible()
    assert not j.barra.botao_aplicar.isEnabled()


def test_trocar_para_t_mostra_parametros_da_forma(qtbot):
    j = _janela(qtbot, Secao("S1", "retangular", {"b": 0.20, "h": 0.60}))
    j.forma.setCurrentText("T")
    j.forma.activated.emit(j.forma.currentIndex())
    assert j.campos_parametros["bf"].isVisible() and not j.campos_parametros["b"].isVisible()
    assert j.secoes[0].parametros == {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10}
    assert j.rotulos_calculados["area"].text() == "1.800,0 cm²"
    assert "aproximado" in j.rotulos_origem["j"].text()
    assert j.barra.botao_aplicar.isEnabled()


def test_override_identificado(qtbot):
    j = _janela(qtbot, Secao("S1", "retangular", {"b": 0.20, "h": 0.60}))
    _digitar(j.campos_override["j"], "50000")
    assert j.secoes[0].overrides == {"j": pytest.approx(50000e-8)}
    assert j.rotulos_origem["j"].text().startswith("usuário")
    _digitar(j.campos_override["j"], "")
    assert j.secoes[0].overrides == {}


def test_parametro_invalido_bloqueia(qtbot):
    j = _janela(qtbot, Secao("S1", "T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10}))
    _digitar(j.campos_parametros["bf"], "10")
    assert "mais larga" in j.pendencias.text()
    assert "mais larga" in j.previa.erro
    assert not j.barra.botao_aplicar.isEnabled()


def test_adicionar_e_remover(qtbot):
    j = _janela(qtbot)
    j.adicionar()
    j.adicionar()
    assert [s.nome for s in j.secoes] == ["S1", "S2"]
    j.remover()
    assert [s.nome for s in j.secoes] == ["S1"]
    assert j.barra.botao_aplicar.isEnabled()


def test_janela_principal_aplica_secoes(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = Projeto(obra=Obra("X"))
    jp.definir_projeto(projeto)
    monkeypatch.setattr(JanelaSecoes, "exec", lambda self: (self.adicionar(), 1)[1])
    jp.editar_secoes()          # 22/11/2026: sem botão na ribbon; a janela do catálogo antigo segue pela árvore
    assert [s.nome for s in projeto.secoes] == ["S1"]
    assert jp.nos["Seções"].child(0).text() == "S1"


def _trocar_forma(j, forma):
    j.forma.setCurrentText(forma)
    j.forma.activated.emit(j.forma.currentIndex())


def test_trocar_forma_limpa_overrides_e_guarda_parametros(qtbot):
    # revisão C.5: override de J do retângulo não vale para o círculo; voltar ao retângulo mantém b
    j = _janela(qtbot, Secao("S1", "retangular", {"b": 0.25, "h": 0.60}))
    _digitar(j.campos_override["j"], "50000")
    _trocar_forma(j, "circular")
    assert j.secoes[0].overrides == {}
    assert j.rotulos_origem["j"].text() == "calculado (exato)"
    _trocar_forma(j, "retangular")
    assert j.secoes[0].parametros == {"b": 0.25, "h": 0.60}


def test_campo_invalido_mostra_motivo(qtbot):
    j = _janela(qtbot, Secao("S1", "retangular", {"b": 0.20, "h": 0.60}))
    _digitar(j.campos_parametros["b"], "abc")
    assert not j.barra.botao_aplicar.isEnabled()
    assert j.barra.motivo.text() == "Há campo inválido"
