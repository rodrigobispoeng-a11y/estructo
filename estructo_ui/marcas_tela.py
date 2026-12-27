"""AS.2n: a marca de fábrica da peça de aço escolhida, no alto do painel Propriedades e em cima da peça no 3D.

As marcas da obra são lidas noutra linha, uma vez por estado do modelo, e só com uma peça de aço escolhida; daí em diante o clique só procura no índice."""
from __future__ import annotations

import logging

import shiboken6
from PySide6.QtCore import QObject, QSize, QTimer, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QToolButton, QWidget

from estructo import prioridade
from estructo.aplicacoes.marca_da_peca import Escolha, ler
from estructo.aplicacoes.metalica_3d import Rotulo
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

ESPERA_MS, OLHAR_MS = 150, 40
NO_3D = 60                                           # com mais peças que isto, as marcas cobririam a estrutura
LENDO, FALHOU = "lendo…", "não foi possível ler"
_LOG = logging.getLogger(__name__)


class FaixaDaMarca(QWidget):
    mudou = Signal()
    numerarPedido = Signal()
    iguaisPedidas = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("faixaDaMarca")
        grade = QGridLayout(self)
        grade.setContentsMargins(8, 0, 8, 4)
        grade.setHorizontalSpacing(6)
        grade.setVerticalSpacing(0)
        self.marca, self.detalhe = QLabel(objectName="marcaDaPeca", wordWrap=True), QLabel(objectName="detalheDaMarca", wordWrap=True)
        pintar(self.marca, lambda: f"color:{CORES.texto};font-weight:600;")
        grade.addWidget(QLabel("Marca"), 0, 0)
        grade.addWidget(self.marca, 0, 1)
        grade.addWidget(self.detalhe, 1, 0, 1, 4)
        grade.setColumnStretch(1, 1)
        self.botao_iguais = self._botao("selecionar_conjunto", "Escolher as peças iguais", "Escolhe na obra todas as peças com esta marca", self.iguaisPedidas)
        self.botao_numerar = self._botao("numerar_pecas", "Numerar peças", "Abre a lista das marcas nesta peça, para numerar, trocar ou comparar", self.numerarPedido)
        grade.addWidget(self.botao_iguais, 0, 2)
        grade.addWidget(self.botao_numerar, 0, 3)
        self._mostrado: tuple | None = None
        self.hide()

    @staticmethod
    def _botao(desenho: str, nome: str, dica: str, sinal) -> QToolButton:
        b = QToolButton(autoRaise=True, toolTip=f"{nome}\n{dica}", accessibleName=nome)
        b.setIcon(icone(desenho))
        b.setIconSize(QSize(18, 18))
        b.clicked.connect(lambda: sinal.emit())
        return b

    def mostrar(self, titulo: str, detalhe: str = "", a_rever: bool = False, botoes: bool = False) -> None:
        novo = (titulo, detalhe, a_rever, botoes)
        if novo != self._mostrado:
            self._mostrado = novo
            self.marca.setText(titulo)
            self.detalhe.setText(detalhe)
            self.detalhe.setVisible(bool(detalhe))
            cor = "ambar" if a_rever else "texto_secundario"
            pintar(self.detalhe, lambda: f"color:{getattr(CORES, cor)};")
            self.botao_iguais.setVisible(botoes)
            self.botao_numerar.setVisible(botoes)
        self.show()
        self.mudou.emit()

    def esconder(self) -> None:
        if self._mostrado is not None:
            self._mostrado = None
            self.hide()
            self.mudou.emit()

    def repetir(self, outra: FaixaDaMarca) -> None:
        if outra._mostrado is None:
            self.esconder()
        else:
            self.mostrar(*outra._mostrado)


class ControleMarcas(QObject):
    _linha = None

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j, self.faixa = janela, janela.inspector.marca
        self.edificio, self.ids, self.escolha = None, frozenset(), Escolha()
        self._pronta = None                                # (edifício, versão, MarcasDaObra ou None se a conta falhou)
        self._conta = None                                 # (futuro, edifício, versão)
        self._espera = QTimer(self, singleShot=True, interval=ESPERA_MS)
        self._espera.timeout.connect(self._comecar)
        self._olhar = QTimer(self, interval=OLHAR_MS)
        self._olhar.timeout.connect(self._colher)
        janela.pecas_exatas.modeloMudou.connect(self._modelo_mudou)
        janela.pecas_exatas.marcasPedidas.connect(lambda _ligar: self._no_3d())
        self.ligar(self.faixa)

    def ligar(self, faixa: FaixaDaMarca) -> None:
        faixa.numerarPedido.connect(lambda: self.j.abrir_pecas_e_conjuntos(True, self.edificio))
        faixa.iguaisPedidas.connect(self.escolher_iguais)

    @property
    def _versao(self) -> int:
        return self.j.pecas_exatas.versao

    def escolheu(self, edificio, ids) -> None:
        """As peças de aço da seleção; vazio esconde a faixa."""
        self.edificio, self.ids = edificio, frozenset(ids)
        if self._pronta is not None and not any(self._pronta[0] is x for x in (self.j.projeto.edificios if self.j.projeto is not None else ())):
            self._pronta = None                              # do projeto que fechou
        self._mostrar()

    def _modelo_mudou(self) -> None:
        if self.ids:
            self._mostrar()

    def _em_dia(self) -> bool:
        return self._pronta is not None and self._pronta[0] is self.edificio and self._pronta[1] == self._versao

    def _mostrar(self) -> None:
        self.escolha = Escolha()
        if not self.ids or self.edificio is None:
            self._espera.stop()
            self.faixa.esconder()
        elif not self._em_dia():
            self.faixa.mostrar(LENDO)
            self._espera.start()
        elif self._pronta[2] is None:
            self.faixa.mostrar(FALHOU)
        else:
            self.escolha = x = self._pronta[2].das(self.ids)
            self.faixa.mostrar(x.titulo, x.detalhe, x.a_rever, bool(x.marcas))
        if self._folha_na_frente():
            self.faixa.esconder()                          # o painel é o da folha; a marca no 3D continua
        self._no_3d()

    def _folha_na_frente(self) -> bool:
        from estructo_ui.folha.vista_folha import AbaFolha
        return isinstance(self.j.abas_centrais.currentWidget(), AbaFolha)

    def fora_do_painel(self) -> bool:
        """Há peça de aço escolhida e a folha tomou o painel."""
        return self.j.projeto is not None and bool(self.ids) and self.faixa.isHidden()

    def _no_3d(self) -> None:
        """As marcas da escolha em todas as vistas 3D, também a que acabou de abrir."""
        rotulos = self._rotulos() if self.j.pecas_exatas.marca and len(self.escolha.pecas) <= NO_3D else []
        for v in self.j._vistas_3d_do_mapa():  # noqa: SLF001
            if shiboken6.isValid(v):
                v.definir_marcas(rotulos if v.cena.edificio is self.edificio else ())

    def _rotulos(self) -> list[Rotulo]:
        """Uma marca por peça, no centro dela; a do arquivo sem centro fica de fora."""
        return [Rotulo(p.marca, p.centro, tuple(i for i in p.ids if i in self.ids) or p.ids) for p in self.escolha.pecas if p.centro is not None]

    def escolher_iguais(self) -> None:
        if not self.escolha.marcas or not self._em_dia() or self._pronta[2] is None:
            return
        layers = self.j.layers.atual()
        ids = frozenset(i for i in self._pronta[2].iguais_a(self.escolha.pecas) if layers is None or layers.escolhivel(i))
        self.j._chaves_3d = None  # noqa: SLF001 — o elemento inteiro, não a peça de um pavimento
        self.j._selecionar_do_3d(ids)  # noqa: SLF001

    # --- a leitura, noutra linha -----------------------------------------------------------------------------------------
    @classmethod
    def _executor(cls):
        if cls._linha is None:
            from concurrent.futures import ThreadPoolExecutor
            cls._linha = ThreadPoolExecutor(max_workers=1, thread_name_prefix="marcas", initializer=prioridade.baixa_prioridade)
        return cls._linha

    def _comecar(self) -> None:
        if not self.ids or self._em_dia() or self._conta is not None or not self.j.isVisible():
            return
        e = self.edificio
        prioridade.pedir_a_vez(id(self))                   # o preparo das folhas espera
        self._conta = (self._executor().submit(ler, e, getattr(self.j.projeto, "criterios", ())), e, self._versao)
        self._olhar.start()

    def _colher(self, esperar: bool = False) -> None:
        if self._conta is None:
            self._olhar.stop()
            return
        futuro, e, versao = self._conta
        if not esperar and not futuro.done():
            return
        self._olhar.stop()
        self._conta = None
        prioridade.largar_a_vez(id(self))
        try:
            lidas = futuro.result()
        except Exception:                                  # noqa: BLE001 (o modelo pode ter mudado no meio da leitura)
            lidas = None
            if versao == self._versao:
                _LOG.exception("marcas das peças de aço")
        if versao == self._versao:                         # editado durante a leitura: a que vale é a próxima, que `_mostrar` pede
            self._pronta = (e, versao, lidas)
        self._mostrar()
