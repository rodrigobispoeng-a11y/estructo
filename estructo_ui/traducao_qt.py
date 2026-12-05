"""Textos próprios do Qt em português (pedido de 05/12/2026: a caixa de fechar com alterações mostrava «Save /
Discard / Cancel»). Instala a tradução `qtbase_pt_BR` que vem com o PySide6: os botões padrão das caixas de mensagem
(Salvar, Descartar, Cancelar, Sim, Não, Fechar, Aplicar), os diálogos de arquivo e os menus de contexto dos campos de
texto passam a sair em português em todo o programa."""
from __future__ import annotations

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

_instaladas: list[QTranslator] = []          # o Qt não guarda a referência: sem isto o coletor apaga a tradução


def instalar(app) -> bool:
    """Instala a tradução do Qt em português do Brasil; devolve False se o arquivo não estiver na instalação."""
    pasta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    tradutor = QTranslator(app)
    if not tradutor.load(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil), "qtbase", "_", pasta):
        return False
    app.installTranslator(tradutor)
    _instaladas.append(tradutor)
    return True
