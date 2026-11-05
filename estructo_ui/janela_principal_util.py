"""Peças pequenas de tela usadas pela janela principal e pelas janelas de entrada."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from estructo_ui.tema.qt import icone


def faixa_aviso(texto: str, tipo: str = "ambar", nome_icone: str = "aviso") -> QFrame:
    quadro = QFrame()
    quadro.setProperty("aviso", tipo)
    linha = QHBoxLayout(quadro)
    linha.setContentsMargins(8, 4, 8, 4)
    simbolo = QLabel()
    simbolo.setPixmap(icone(nome_icone).pixmap(16, 16))
    linha.addWidget(simbolo)
    linha.addWidget(QLabel(texto), 1)
    return quadro


def situacao_dos_dados(problemas) -> tuple[str, str]:
    """(ícone, texto) do estado dos dados a partir dos problemas da validação do domínio
    (`estructo.modelo.validar`). Só conta: erro = incompleto; aviso = completo, mas com aviso
    (D.3, C2: antes "completos" escondia os avisos). Estado nunca só por cor: ícone + texto."""
    from estructo.modelo import ERRO
    erros = sum(p.severidade == ERRO for p in problemas)
    avisos = len(problemas) - erros
    if erros:
        extra = f" e {avisos} aviso(s)" if avisos else ""
        return "aviso", f"Projeto incompleto • {erros} pendência(s){extra} em Ocorrências"
    if avisos:
        return "aviso", f"Dados do projeto completos, com {avisos} aviso(s) em Ocorrências"
    return "ok", "Dados do projeto completos"
