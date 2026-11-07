"""B.1: tokens visuais, ícones e folha de estilo."""
import re

import pytest
from PySide6.QtSvg import QSvgRenderer

from estructo_ui.tema import CORES, caminho_icone, folha_de_estilo, icones_disponiveis, tokens

HEX = re.compile(r"^#[0-9A-F]{6}$")


def _luminancia(hexa: str) -> float:
    # WCAG 2.1, definição de luminância relativa
    canais = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contraste(a: str, b: str) -> float:
    claro, escuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def test_oraculo_contraste_preto_branco():
    # oráculo: preto sobre branco = 21:1 por definição da WCAG
    assert _contraste("#000000", "#FFFFFF") == pytest.approx(21.0)


def test_tokens_sao_hex_validos():
    for nome, valor in tokens().items():
        assert HEX.match(valor), nome


@pytest.mark.parametrize("texto,fundo", [
    (CORES.texto, CORES.fundo_janela), (CORES.texto, CORES.fundo_painel), (CORES.texto, CORES.ribbon_abas),
    (CORES.texto, CORES.ambar_fundo), (CORES.texto, CORES.vermelho_fundo), (CORES.texto, CORES.cabecalho_painel),
    (CORES.selecao_lista_texto, CORES.selecao_lista), (CORES.texto_secundario, CORES.fundo_painel),
    ("#FFFFFF", CORES.petroleo), (CORES.marinho_texto, CORES.marinho),
])
def test_contraste_de_texto_aa(texto, fundo):
    assert _contraste(texto, fundo) >= 4.5


def test_todos_os_icones_sao_svg_validos(qtbot):
    nomes = icones_disponiveis()
    assert len(nomes) >= 30
    for nome in nomes:
        assert QSvgRenderer(str(caminho_icone(nome))).isValid(), nome


def test_icone_inexistente_falha_alto():
    with pytest.raises(KeyError):
        caminho_icone("nao_existe")


def test_folha_de_estilo_usa_so_tokens():
    qss = folha_de_estilo()
    cores_usadas = set(re.findall(r"#[0-9A-Fa-f]{6}", qss))
    permitidas = set(tokens().values()) | {"#FFFFFF", "#C9D3E0", "#F3F5F9", "#EEF6F5", "#F6F8FA", "#9CC9C5"}
    assert cores_usadas <= permitidas, cores_usadas - permitidas


def test_amostra_abre_com_tema(qtbot, qapp):
    from estructo_ui.amostra_tema import AmostraTema
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(qapp)
    tela = AmostraTema()
    qtbot.addWidget(tela)
    tela.show()
    assert tela.isVisible()


_E = __import__("estructo_ui.tema", fromlist=["TEMAS"]).TEMAS["escuro"]


@pytest.mark.parametrize("texto,fundo", [
    (_E.texto, _E.fundo_janela), (_E.texto, _E.fundo_painel), (_E.texto, _E.ribbon_abas), (_E.texto, _E.fundo_campo),
    (_E.texto, _E.ambar_fundo), (_E.texto, _E.vermelho_fundo), (_E.texto, _E.cabecalho_painel),
    (_E.selecao_lista_texto, _E.selecao_lista), (_E.texto_secundario, _E.fundo_painel),
    (_E.principal_texto, _E.petroleo), (_E.marinho_texto, _E.marinho), (_E.texto, _E.hover_botao),
])
def test_contraste_aa_no_tema_escuro(texto, fundo):
    """VIS-02: o tema escuro também cumpre WCAG AA (4,5:1) nos pares de texto."""
    assert _contraste(texto, fundo) >= 4.5


def test_folha_de_estilo_escura_usa_so_tokens():
    from estructo_ui.tema import definir_tema
    definir_tema("escuro")
    try:
        cores = set(re.findall(r"#[0-9A-Fa-f]{6}", folha_de_estilo()))
    finally:
        definir_tema("claro")
    assert cores <= set(vars(_E).values()) | {"#FFFFFF"}, cores - set(vars(_E).values())
