"""AS.3: a biblioteca de ligações do escritório nas telas: onde está o arquivo, guardar, usar e abrir a lista. As regras estão em
`modelo.biblioteca_ligacoes` e `aplicacoes.ligacoes_da_biblioteca`."""
from __future__ import annotations

import os
from pathlib import Path

import shiboken6
from PySide6.QtCore import QObject, Signal

from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo.arquivo_provisorio import ArquivoInvalido

VARIAVEL = "ESTRUCTO_BIBLIOTECA_LIGACOES"            # outro arquivo; vazia, nenhum (os testes rodam sem a do escritório)


class ControleBiblioteca(QObject):
    mudou = Signal()

    def __init__(self, controle) -> None:
        super().__init__(controle)
        self.controle = controle                     # `ligacoes_tela.ControleLigacoes`
        self.janela = None
        self._avisado = ""

    @property
    def caminho(self) -> Path | None:
        """Na pasta das bibliotecas (Configurações); sem ela, na de recuperação do usuário, como os detalhes típicos."""
        if VARIAVEL in os.environ:
            return Path(os.environ[VARIAVEL]) if os.environ[VARIAVEL] else None
        p = self.controle.j.preferencias
        return Path(p.pasta_bibliotecas or p.pasta_recuperacao_efetiva()) / bl.NOME_ARQUIVO

    def ler(self) -> bl.Biblioteca:
        """A do arquivo como está agora; vazia, com um aviso só, quando ele não se lê."""
        if self.caminho is None:
            return bl.Biblioteca()
        try:
            b = bl.abrir(self.caminho)
            self._avisado = ""
            return b
        except ArquivoInvalido as erro:
            if str(erro) != self._avisado:
                self._avisado = str(erro)
                self.controle.avisar(f"Sem a biblioteca de ligações: {erro}.")
            return bl.Biblioteca()

    @property
    def problema(self) -> str:
        """Por que o arquivo não se lê; vazio quando está bom."""
        self.ler()
        return self._avisado

    def mudar(self, funcao, feito: str = "") -> bool:
        """`funcao` muda a biblioteca; o arquivo que não se entende nunca é gravado por cima."""
        if self.caminho is None:
            return False
        try:
            bl.mudar(self.caminho, funcao)
        except (ArquivoInvalido, OSError) as erro:
            self.controle.avisar(f"A biblioteca não foi gravada: {erro}.")
            return False
        self.mudou.emit()
        if feito:
            self.controle.avisar(feito)
        return True

    # --- guardar ----------------------------------------------------------------------------------------------------------
    def perguntar(self, d: bl.DetalheGuardado, pai=None) -> bl.DetalheGuardado | None:
        """O nome, a observação e para que perfis vale; None quando se desiste."""
        from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
        dialogo = DialogoDetalhe(self.ler(), d, pai or self.controle.j)
        return dialogo.resultado() if dialogo.exec() else None

    def guardar(self, d: bl.DetalheGuardado, pai=None) -> bool:
        d = self.perguntar(d, pai)
        return d is not None and self.mudar(lambda b: bl.guardar(b, d), f"«{d.nome}» guardado na biblioteca do escritório.")

    def guardar_macro(self, x, pai=None) -> bool:
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        return self._guardar(lambda e, obra: lb.da_macro(e, x, obra), pai)

    def guardar_ligacao(self, x, pai=None) -> bool:
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        return self._guardar(lambda e, obra: lb.da_ligacao(e, x, obra), pai)

    def guardar_montada(self, ids, pai=None) -> bool:
        """AS.3b: `ids`: chapas ou parafusos da ligação montada à mão."""
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        return self._guardar(lambda e, obra: lb.da_montada(e, ids, obra), pai)

    def _guardar(self, montar, pai) -> bool:
        try:
            d = montar(self.controle.edificio, self.controle.j.projeto.obra.nome)
        except LigacaoInvalida as erro:
            self.controle.avisar(f"Não guardado: {erro}.")
            return False
        return self.guardar(d, pai)

    # --- usar -------------------------------------------------------------------------------------------------------------
    def nas_novas(self, ligacoes) -> tuple[list, str]:
        """(as ligações do projeto recém-criadas, com o detalhe da biblioteca quando há; o que dizer disso)."""
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        b, saida, nomes = self.ler(), [], []
        for x in ligacoes:
            y, nome = lb.pela_biblioteca(b, x)
            saida.append(y)
            if nome:
                nomes.append(f"{y.nome} com «{nome}»")
        return saida, f" Da biblioteca: {'; '.join(nomes[:4])}{f' e mais {len(nomes) - 4}' if len(nomes) > 4 else ''}." if nomes else ""

    def usar_na_ligacao(self, ident: str, detalhe: str) -> bool:
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        x, d = self.controle.ligacao(ident), self.ler().por_id(detalhe)
        if x is None or d is None:
            return False
        try:
            y = lb.com_detalhe(x, d)
        except LigacaoInvalida as erro:
            self.controle.avisar(f"Não feito: {erro}.")
            return False
        if y.entrada == x.entrada:
            self.controle.avisar(f"{x.nome} já tem este detalhe.")
            return False
        feito = self.controle.guardar(y, f"Usar «{d.nome}» em {x.nome}")
        if feito:
            self.controle.avisar(f"{x.nome} com o detalhe «{d.nome}», a dimensionar com os esforços desta obra.")
        return feito

    def usar_no_3d(self, detalhe: str) -> bool:
        """A ferramenta da macro na vista de trabalho, já com este detalhe."""
        d = self.ler().por_id(detalhe)
        vista = self.controle.j.abrir_macro_metalica(d.tipo) if d is not None and d.parametros else None
        if vista is None:
            return False
        vista.usar_detalhe(d)
        return True

    # --- a lista ----------------------------------------------------------------------------------------------------------
    def abrir(self):
        from estructo_ui.janelas.biblioteca_ligacoes import JanelaBibliotecaLigacoes
        if self.janela is None or not shiboken6.isValid(self.janela):
            self.janela = JanelaBibliotecaLigacoes(self, self.controle.j)
            self.janela.destroyed.connect(lambda *_: setattr(self, "janela", None))
        self.janela.show()
        self.janela.raise_()
        self.janela.activateWindow()
        return self.janela
