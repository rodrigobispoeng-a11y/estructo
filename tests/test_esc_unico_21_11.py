"""Pedidos do Eng. Rodrigo de 21/11/2026: um único Esc cancela tudo e volta ao Selecionar; Esc fecha a caixa de
diálogo sem salvar; DIST/Shift+F9 medem; Shift+F10 liga e desliga o Ortogonal, também no meio de um comando."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLineEdit, QVBoxLayout

from estructo_ui.comandos import ABREVIATURAS, ATALHOS_PADRAO
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def test_um_esc_com_ponto_base_e_aux_volta_ao_selecionar(janela_planta, qtbot):
    janela, planta, _ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((50.0, 40.0))
    planta.ponto_escolhido((55.0, 40.0))
    assert planta.comando == "viga"
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Escape)
    assert planta.comando is None and planta.lancamento is None and planta.base is None
    assert planta.pontos_viga == [] and not janela.barra_opcoes.ativo


def test_esc_pela_janela_com_barra_de_opcoes_sai_de_tudo(janela_planta):
    janela, planta, _ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((50.0, 40.0))
    janela.barra_opcoes.cancelar()                  # o atalho Esc da janela chama este
    assert planta.comando is None and planta.base is None and planta.pontos_viga == []


def test_medir_um_esc_sai(janela_planta):
    _janela, planta, _ed, _tipo = janela_planta
    planta.botao_medir.setChecked(True)
    planta.ponto_escolhido((1.0, 1.0))
    planta.cancelar()
    assert planta.comando is None and not planta.botao_medir.isChecked()


def test_esc_na_caixa_de_dialogo_fecha_sem_salvar(qtbot):
    salvo = []
    dialogo = QDialog()
    qtbot.addWidget(dialogo)
    campo = QLineEdit("a")
    botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    botoes.accepted.connect(lambda: (salvo.append(campo.text()), dialogo.accept()))
    botoes.rejected.connect(dialogo.reject)
    lay = QVBoxLayout(dialogo)
    lay.addWidget(campo)
    lay.addWidget(botoes)
    dialogo.show()
    campo.setText("b")
    qtbot.keyClick(campo, Qt.Key.Key_Escape)
    assert dialogo.result() == QDialog.DialogCode.Rejected and not dialogo.isVisible() and salvo == []


def test_dist_e_shift_f9_medem():
    assert ABREVIATURAS["DIST"] == "ferramentas.medir" and ABREVIATURAS["D"] == "ferramentas.medir"
    assert ATALHOS_PADRAO["ferramentas.medir"] == "Shift+F9"


def test_dist_na_linha_de_comando_liga_o_medir(janela_planta):
    janela, planta, _ed, _tipo = janela_planta
    janela.executar_linha("dist")
    assert planta.comando == "medir"


def test_shift_f10_alterna_ortogonal_no_meio_do_comando(janela_planta, qtbot):
    janela, planta, _ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((50.0, 40.0))
    antes = "Ortogonal" in planta.snaps_ligados
    janela.atalho_ortogonal.activated.emit()
    assert ("Ortogonal" in planta.snaps_ligados) != antes
    assert planta.comando == "viga" and planta.base is not None     # o comando segue
    assert janela.atalho_ortogonal.key().toString() == "Shift+F10"
