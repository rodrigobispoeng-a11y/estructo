"""Os padrões de ligação do usuário e as favoritas (MET.38c) nas telas: onde ficam guardados e quem avisa as janelas abertas quando mudam."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl

VARIAVEL = "ESTRUCTO_PADROES_LIGACAO"                # outro arquivo; vazia, nenhum (os testes rodam sem os do usuário)
FAVORITAS = "vista_trabalho/ligacoes_favoritas"


class PadroesDeLigacao(QObject):
    """Os padrões ficam na pasta das bibliotecas, que o escritório pode dividir; as favoritas são de cada usuário."""
    mudou = Signal()

    def __init__(self, configuracoes=None, pasta=None, pai=None) -> None:
        """`pasta`: função que dá a pasta das bibliotecas, que muda nas Preferências. Sem os dois, nada fica guardado."""
        super().__init__(pai)
        self.configuracoes, self.pasta = configuracoes, pasta
        self._favoritas: list[str] = []
        self.problema = ""                           # por que o arquivo não se lê ou não se gravou

    @property
    def caminho(self) -> Path | None:
        if VARIAVEL in os.environ:
            return Path(os.environ[VARIAVEL]) if os.environ[VARIAVEL] else None
        return Path(self.pasta()) / pl.NOME_ARQUIVO if self.pasta is not None else None

    def ler(self) -> list[pl.Padrao]:
        self.problema = ""
        if self.caminho is None:
            return []
        try:
            return pl.abrir(self.caminho)
        except pl.PadraoInvalido as erro:
            self.problema = f"Sem os seus padrões de ligação: {erro}."
            return []

    def modelos(self) -> list[ct.Modelo]:
        return [m for p in self.ler() if (m := pl.como_modelo(p)) is not None]

    def por_id(self, ident: str) -> pl.Padrao | None:
        return next((p for p in self.ler() if p.na_biblioteca == ident), None)

    def modelo(self, ident: str) -> ct.Modelo | None:
        """O de fábrica ou o do usuário; None no padrão que foi apagado."""
        if ident in ct.POR_ID:
            return ct.POR_ID[ident]
        p = self.por_id(ident)
        return pl.como_modelo(p) if p is not None else None

    def guardar(self, p: pl.Padrao) -> bool:
        return self._mudar(lambda: pl.guardar(self.caminho, p))

    def apagar(self, p: pl.Padrao) -> bool:
        if not self._mudar(lambda: pl.apagar(self.caminho, p.id)):
            return False
        if p.na_biblioteca in self.favoritas():
            self.favoritar(p.na_biblioteca)
        return True

    def _mudar(self, fazer) -> bool:
        """O arquivo que não se entende nunca é gravado por cima."""
        self.problema = ""
        if self.caminho is None:
            self.problema = "Não foi gravado: não há pasta para os padrões."
            return False
        try:
            fazer()
        except (pl.PadraoInvalido, OSError) as erro:
            self.problema = f"Não foi gravado: {erro}."
            return False
        self.mudou.emit()
        return True

    # --- favoritas --------------------------------------------------------------------------------------------------------
    def favoritas(self) -> list[str]:
        """Na ordem em que se marcaram."""
        if self.configuracoes is not None:
            self._favoritas = [i for i in str(self.configuracoes.value(FAVORITAS, "") or "").split(" ") if i]
        return list(self._favoritas)

    def favoritar(self, ident: str) -> None:
        """Põe ou tira."""
        atuais = self.favoritas()
        self._favoritas = [i for i in atuais if i != ident] if ident in atuais else [*atuais, ident]
        if self.configuracoes is not None:
            self.configuracoes.setValue(FAVORITAS, " ".join(self._favoritas))
        self.mudou.emit()
