"""AS.3: a biblioteca de ligações do escritório no painel da ligação da vista de trabalho.

Ao criar, o detalhe guardado para os perfis escolhidos entra sozinho, como na biblioteca do Advance Steel; mudar um valor passa a mandar o painel. Na
ligação que já existe, escolher um detalhe põe os valores no painel, e o «Aplicar» os leva ao 3D.
"""
from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QPushButton, QSizePolicy, QWidget

from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista_trabalho import quadro as qd

DO_PAINEL = "Sem biblioteca: valores do painel"
ESCOLHA = "Escolha um detalhe"
NENHUM = "Sem detalhe para estes perfis"
GUARDAR = "Guarda este detalhe para outras obras, com o tipo e os perfis da ligação"


class FaixaBiblioteca(QWidget):
    escolhida = Signal(str)                                  # o id do detalhe; vazio: os valores do painel
    guardar = Signal()

    def __init__(self) -> None:
        super().__init__()
        grade = QGridLayout(self)
        grade.setContentsMargins(0, 2, 0, 2)
        grade.setColumnStretch(1, 1)
        self.lista = QComboBox()
        self.lista.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)          # nome comprido não alarga o painel
        self.lista.activated.connect(lambda k: self.escolhida.emit(self.lista.itemData(k) or ""))
        self.botao = QPushButton("Guardar…")
        self.botao.clicked.connect(lambda *_: self.guardar.emit())
        grade.addWidget(QLabel("Biblioteca"), 0, 0)
        grade.addWidget(self.lista, 0, 1)
        grade.addWidget(self.botao, 0, 2)
        self.hide()

    def mostrar(self, detalhes, escolhido: str, criando: bool, travada: bool) -> None:
        with QSignalBlocker(self.lista):
            self.lista.clear()
            self.lista.addItem((DO_PAINEL if criando else ESCOLHA) if detalhes else NENHUM, "")
            for d in detalhes:
                self.lista.addItem(d.nome, d.id)
            self.lista.setCurrentIndex(max(0, self.lista.findData(escolhido)))
        self.lista.setEnabled(bool(detalhes) and not travada)
        self.lista.setToolTip(self.lista.currentText())
        self.botao.setVisible(not criando)
        self.show()

    def pode_guardar(self, pode: bool) -> None:
        self.botao.setEnabled(pode)
        self.botao.setToolTip(GUARDAR if pode else "Aplique as mudanças antes de guardar")


class UsoDaBiblioteca:
    """A parte de `ModoLigacoes` que fala com a biblioteca."""

    def _montar_faixa_da_biblioteca(self) -> None:
        self.detalhe, self.detalhe_sozinho, self._base, self._da_biblioteca, self._servindo = "", False, {}, 0, {}
        faixa = self.painel_ligacao.biblioteca
        faixa.escolhida.connect(self._escolher_detalhe)
        faixa.guardar.connect(self._guardar_na_biblioteca)

    def _biblioteca(self):
        """A de agora; None quando a vista está sem a janela principal ou se copia uma ligação, que já tem o detalhe dela."""
        controle = self.ligacoes_do_projeto
        return controle.biblioteca.ler() if controle is not None and controle.biblioteca.caminho is not None and self.copia is None else None

    def _comecar_na_biblioteca(self) -> None:
        """O painel acabou de abrir, com os últimos valores usados ou com os da ligação."""
        self.detalhe, self.detalhe_sozinho, self._base = "", self.ligacao is None, self.painel_ligacao.valores()

    def _valores_proprios(self) -> dict:
        """Os do usuário, para a próxima ligação: os da biblioteca servem só aos perfis dela."""
        return self._base if self.detalhe else self.painel_ligacao.valores()

    def _painel_mudou(self) -> None:
        """O usuário mexeu num campo: daqui em diante valem os valores do painel."""
        self.detalhe, self.detalhe_sozinho, self._base = "", False, self.painel_ligacao.valores()
        self._atualizar_ligacao()

    def _por_no_painel(self, d) -> None:
        from estructo.aplicacoes.ligacoes_da_biblioteca import na_macro
        painel = self.painel_ligacao
        self.detalhe = d.id if d is not None else ""
        valores = na_macro(d, self._base) if d is not None else self._base
        if valores != painel.valores():
            painel.escrever(valores)

    def _escolher_detalhe(self, ident: str) -> None:
        b = self._biblioteca()
        if b is None or self.ligacao is None and not self.tipo_da_ligacao:
            return
        self.detalhe_sozinho = False
        try:
            self._por_no_painel(self._servindo.get(ident) or b.por_id(ident))
        except lgm.LigacaoInvalida as erro:                  # valor de outra versão do programa
            self.detalhe = ""
            self.avisar(f"Este detalhe não serve mais: {erro}.")
        self._atualizar_ligacao()

    def usar_detalhe(self, d) -> None:
        """Pela janela da biblioteca: a ferramenta do tipo dele, com os valores dele em quaisquer peças."""
        self.usar(d.tipo)
        self._escolher_detalhe(d.id)

    def _servem(self, b, x) -> list:
        """Os detalhes para o lugar da macro `x`, já sem os que não se leem mais."""
        from estructo.aplicacoes.ligacoes_da_biblioteca import na_macro, para_a_macro
        saida = []
        for d in para_a_macro(self.edificio, b, x):
            try:
                na_macro(d, {})
                saida.append(d)
            except lgm.LigacaoInvalida:
                pass
        return saida

    def _seguir_a_biblioteca(self) -> None:
        """A lista do painel e, ao criar, o detalhe que entra sozinho pelos perfis da primeira ligação."""
        from estructo.aplicacoes.ligacoes_da_biblioteca import pelo_perfil
        from estructo.aplicacoes.ligar_pecas import candidatas
        b, faixa, criando = self._biblioteca(), self.painel_ligacao.biblioteca, self.ligacao is None
        self._servindo = {}
        if b is None or criando and not any(d.tipo == self.tipo_da_ligacao for d in b.detalhes):
            faixa.hide()
            return
        x = self.ligacao
        montada = criando and self.tipo_da_ligacao == lgm.MONTADA
        if criando and not montada:
            self._por_na_ordem()
            x = next(iter(candidatas(self.edificio, self.tipo_da_ligacao, self.ordem, self._base)), None)
        if montada:                                          # AS.3b
            from estructo.aplicacoes.ligacoes_da_biblioteca import montadas
            servem = montadas(self.edificio, b, sorted(self.selecao))
        else:
            servem = self._servem(b, x) if x is not None else []
        self._servindo = {d.id: d for d in servem}
        if self.detalhe_sozinho:
            self._por_no_painel(servem[0] if servem else None)
        elif self.detalhe and (d := b.por_id(self.detalhe)) is not None:
            if d.id not in self._servindo:                   # escolhido pela janela, para outros perfis
                servem.append(d)
            if d.dois_lados and x is not None:               # o painel mostra o lado da primeira viga
                self._por_no_painel(self._servindo.get(d.id) or pelo_perfil(self.edificio, d, x))
        if not criando and not self.detalhe:                 # diz qual é o que ela já tem
            from estructo.aplicacoes.ligacoes_da_biblioteca import na_macro
            agora = lgm.conferir(x.tipo, self.painel_ligacao.valores()) if self.painel_ligacao.valido() else None
            igual = next((d.id for d in servem if na_macro(d, agora or {}) == agora), "")
        else:
            igual = self.detalhe
        faixa.mostrar(servem, igual, criando, self.painel_ligacao.so_do_lugar)

    def _com_a_biblioteca(self, novas: list) -> list:
        """Várias de uma vez: cada uma com o detalhe dos perfis dela, e as sem detalhe com os valores do usuário."""
        b = self._biblioteca() if self.detalhe_sozinho or self.detalhe else None
        par = b.por_id(self.detalhe) if b is not None and not self.detalhe_sozinho else None
        if not self.detalhe_sozinho and (par is None or not par.dois_lados):
            b = None                                         # o escolhido vale para todas, como está no painel
        self._da_biblioteca = 0
        if self.tipo_da_ligacao == lgm.MONTADA:              # o modelo do painel é um só, e já é o da biblioteca
            return novas
        if b is not None and any(d.tipo == self.tipo_da_ligacao for d in b.detalhes):
            from estructo.aplicacoes.ligacoes_da_biblioteca import na_macro, pelo_perfil
            from estructo.geometria.ligacoes_metalicas import muitas
            with muitas(self.edificio, len(novas)):
                for x in novas:
                    servem = self._servem(b, x)
                    if par is not None:
                        servem = [d for d in servem if d.id == par.id] or [pelo_perfil(self.edificio, par, x)]
                    x.parametros = na_macro(servem[0], self._base) if servem else dict(self._base)
                    self._da_biblioteca += bool(servem)
        return novas

    def _quantas_da_biblioteca(self, todas: int) -> str:
        n = self._da_biblioteca if self.detalhe_sozinho and self.ligacao is None else 0
        if todas < 2 or not n:
            return ""
        return " Todas com o detalhe da biblioteca para os perfis delas." if n == todas else f" {n} com o detalhe da biblioteca, as outras com os valores do painel."

    def _guardar_na_biblioteca(self) -> None:
        self._guardando(lambda bib: bib.guardar_macro(self.ligacao, self))
        self._atualizar_ligacao()

    def _guardando(self, guardar) -> bool:
        textos: list[str] = []
        self.ligacoes_do_projeto.avisou.connect(textos.append)
        try:
            return guardar(self.ligacoes_do_projeto.biblioteca)
        finally:
            self.ligacoes_do_projeto.avisou.disconnect(textos.append)
            if textos:
                self.avisar(textos[-1])

    def guardar_montada(self) -> bool:
        """AS.3b: a ligação das chapas escolhidas, com os parafusos, as soldas e os perfis dela."""
        from estructo.aplicacoes.ligacoes_da_biblioteca import macro_escolhida
        if self.ligacoes_do_projeto is None or self.ligacoes_do_projeto.biblioteca.caminho is None:
            self.avisar("Sem a biblioteca de ligações nesta janela.")
            return False
        ids = set(self.selecao)
        if self.tipo_da_ligacao or not ids.intersection(o.id for o in (*self.edificio.chapas_metalicas, *self.edificio.parafusos_metalicos)):
            self.usar(qd.SELECIONAR)
            self.avisar("Escolha uma chapa da ligação e clique em Guardar ligação. O que está preso nela por parafuso vem junto; com Ctrl se somam outras.")
            return False
        x = macro_escolhida(self.edificio, ids)
        return self._guardando(lambda bib: bib.guardar_macro(x, self) if x is not None else bib.guardar_montada(ids, self))
