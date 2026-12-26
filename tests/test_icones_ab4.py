"""AB.4a (06/12/2026, thread «APARENCIA E BOTÕES»): ícones com selo de ação colorido.

Pedido do Eng. Rodrigo (06/12/2026 00h53 Cuiabá): «botões com ícones maiores e relacionados à função do botão».
Os ícones de elemento com um selo (dados, dimensionar, editar, inserir, importar...) tinham o selo branco com um
símbolo de 4 px: em 20 px não se lia e, no tema escuro, virava uma bola branca sem símbolo. Agora o selo tem a cor
da ação e o símbolo em branco.
"""
from __future__ import annotations

import re

import pytest

from estructo_ui.tema import caminho_icone, icones_disponiveis

SELO = re.compile(r'<circle cx="19" cy="18" r="5\.3" fill="(#[0-9A-F]{6})" stroke="none"/>')
COR_DA_ACAO = {"dimensionar_": "#1E7F78", "dados_": "#1971C2", "editar_": "#D98E04"}


def _svg(nome: str) -> str:
    return caminho_icone(nome).read_text(encoding="utf-8")


# desenhados só para fundo petróleo/marinho (via `icone_claro`), onde o selo branco é o contraste certo:
# AB.7, botão «Processar» da barra superior
SO_EM_FUNDO_ESCURO = {"processar_global_topo"}


def test_nenhum_selo_branco():
    """O selo branco some no tema escuro (o símbolo sai na cor do texto, claro sobre branco)."""
    brancos = [n for n in icones_disponiveis() if n not in SO_EM_FUNDO_ESCURO
               and 'fill="#FFFFFF" stroke="none"/>' in _svg(n)
               and re.search(r'<circle[^>]*fill="#FFFFFF"', _svg(n))]
    assert not brancos


@pytest.mark.parametrize("prefixo,cor", sorted(COR_DA_ACAO.items()))
def test_selo_com_a_cor_da_acao(prefixo, cor):
    nomes = [n for n in icones_disponiveis() if n.startswith(prefixo) and SELO.search(_svg(n))]
    assert nomes, prefixo
    erradas = {n: SELO.search(_svg(n)).group(1) for n in nomes if SELO.search(_svg(n)).group(1) != cor}
    assert not erradas


def test_simbolo_do_selo_em_branco_nos_dois_temas():
    """O símbolo do selo não pode usar o traço padrão (que o tema escuro troca pela cor do texto)."""
    for n in icones_disponiveis():
        texto = _svg(n)
        m = SELO.search(texto)
        if m is None:
            continue
        simbolo = texto[m.end():texto.rfind("</svg>")]
        assert "#1E2633" not in simbolo, n
        assert "#FFFFFF" in simbolo, n


def test_materiais_nao_e_o_cubo_da_vista_3d():
    assert _svg("materiais") != _svg("vista3d")
    assert _svg("materiais") != _svg("vista_iso")


def test_icones_distintos_dentro_da_etapa(qapp):
    """Na mesma etapa, ícones de nomes diferentes não podem sair iguais na tela (24 px, com cor)."""
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    from estructo_ui.ribbon import ETAPAS

    def imagem(nome: str) -> bytes:
        img = QImage(24, 24, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        QSvgRenderer(QByteArray(_svg(nome).encode("utf-8"))).render(p)
        p.end()
        return bytes(img.constBits())

    iguais = []
    for etapa in ETAPAS:
        vistos: dict[bytes, str] = {}
        nomes = {it.icone for aba in etapa.abas for g in aba.grupos for it in g.itens}
        for nome in sorted(nomes):
            chave = imagem(nome)
            if chave in vistos:
                iguais.append(f"etapa {etapa.numero}: {vistos[chave]} = {nome}")
            vistos.setdefault(chave, nome)
    assert not iguais, "\n".join(iguais)
