"""D.4.1: revisão de textos e layout da janela Dados do edifício (aplicação-modelo do guia
`docs/interface/guia-de-textos.md`). Só texto e layout: o comportamento é coberto pelos testes do C.3 a C.13."""
from __future__ import annotations

import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QFormLayout, QGroupBox, QLabel  # noqa: E402

from estructo.modelo import Edificio, Obra, Pavimento, Projeto  # noqa: E402
from estructo.normas.consequencia_6118 import RESUMO_CASOS_TIPICOS  # noqa: E402
from estructo_ui.janelas.edificio import ABAS_EDIFICIO, DialogoDefinirCota, JanelaEdificio  # noqa: E402
from estructo_ui.widgets.ajuda import BotaoAjuda, JanelaAjuda  # noqa: E402


def _janela(qtbot) -> JanelaEdificio:
    e = Edificio("Torre", "residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=4)])
    j = JanelaEdificio(e, projeto=Projeto(obra=Obra("X"), edificios=[e]))
    qtbot.addWidget(j)
    j.show()
    qtbot.waitExposed(j)
    return j


def _textos_na_tela(j: JanelaEdificio) -> list[str]:
    """Textos de rótulos e títulos de grupo desta janela, fora das janelas de ajuda. Ficam de fora os
    editores embutidos (materiais, durabilidade: revisão no D.4.2) e o painel do corte (em revisão
    própria, desenho-modelo do Eng. Rodrigo)."""
    fora = (j.materiais, j.durabilidade, j.painel_corte)

    def proprio(w) -> bool:
        return not isinstance(w.window(), JanelaAjuda) and not any(f.isAncestorOf(w) or f is w for f in fora)
    textos = [l.text() for l in j.findChildren(QLabel) if proprio(l)]
    textos += [g.title() for g in j.findChildren(QGroupBox) if proprio(g)]
    return textos


def test_cada_aba_tem_ajuda_e_os_titulos_dos_ajudas_conferem(qtbot):
    j = _janela(qtbot)
    titulos = {b.titulo() for b in j.findChildren(BotaoAjuda)}
    for esperado in ("Título", "Projeto (todos os edifícios)", "Norma", "ATP e vida útil", "Classe de consequência",
                     "Dispensa da ATP", "Vida útil de projeto", "Modelo estrutural", "Corpos e juntas", "Pavimentos",
                     "Ocorrências", "Dado do projeto", "Vento (NBR 6123)", "Redução de sobrecarga (NBR 6120)",
                     "Critérios", "Controle do projeto"):
        assert esperado in titulos, esperado
    for b in j.findChildren(BotaoAjuda):
        assert b.texto().strip() and b.accessibleName() == f"Ajuda: {b.titulo()}"


def test_sem_jargao_interno_na_tela(qtbot):
    """Guia, regra 7: id de dúvida, item do ROADMAP e "DUVIDAS" ficam no ⓘ, não na tela."""
    j = _janela(qtbot)
    for nome in ABAS_EDIFICIO:
        j.mostrar_aba(nome)
        for texto in _textos_na_tela(j):
            assert not re.search(r"\bD-\d{2}\b|DUVIDAS|\b[A-E]\.\d+(\.\d+)?\b", texto), texto
    assert any("D-05" in b.texto() for b in j.findChildren(BotaoAjuda))     # a hipótese continua acessível


def test_faixas_de_uma_frase(qtbot):
    """Guia, regra 3: faixa curta (o quê + ação); o detalhe vai para o ⓘ da faixa."""
    j = _janela(qtbot)
    for faixa in (j.aviso_modelo, j.aviso_norma, j.faixa_atp_2014, j.aviso_justificativa, j.aviso_dispensa):
        assert len(faixa.texto.text()) <= 100, faixa.texto.text()


def test_ajuda_da_classe_acompanha_a_classe(qtbot):
    j = _janela(qtbot)
    for k in range(j.classe.count()):
        j.classe.setCurrentIndex(k)
        j.classe.activated.emit(k)
        assert j.ajuda_classe.texto().startswith(RESUMO_CASOS_TIPICOS[j.classe_escolhida()])


def test_esc_na_ajuda_nao_fecha_a_janela_do_edificio(qtbot):
    j = _janela(qtbot)
    botao = j.rotulo_norma.botao_ajuda
    botao.setFocus()
    qtbot.keyClick(botao, Qt.Key.Key_Space)
    assert botao.aberta()
    qtbot.keyClick(botao, Qt.Key.Key_Escape)
    assert not botao.aberta() and j.isVisible() and j.result() == 0


def test_formularios_com_rotulos_alinhados_a_esquerda(qtbot):
    j = _janela(qtbot)
    for nome in ("grupoEdificio", "grupoProjeto"):
        formulario = j.findChild(QGroupBox, nome).layout()
        assert isinstance(formulario, QFormLayout)
        assert formulario.labelAlignment() & Qt.AlignmentFlag.AlignLeft
    # ATP: um formulário só (antes, três), rótulos na mesma coluna
    assert isinstance(j.campos_atp.layout(), QFormLayout)


def test_dialogo_definir_cota_nota_no_ajuda(qtbot):
    d = DialogoDefinirCota("Tipo 3", 8.76)
    qtbot.addWidget(d)
    ajuda = d.rotulo_campo.botao_ajuda
    assert "deslocam do mesmo valor" in ajuda.texto() and "OK" in ajuda.texto()
