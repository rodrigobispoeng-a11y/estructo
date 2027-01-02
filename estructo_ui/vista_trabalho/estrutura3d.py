"""Lançar a estrutura metálica por nós e barras, na vista 3D da janela de trabalho (MET.20g, pedido do Eng. Rodrigo de 25/12/2026: «como no CYPE»).

`Modo3D` é a parte da `JanelaVistaTrabalho` que só vale no 3D: as ferramentas Nó, Mover nó e Copiar, o painel do nó (lugar, vínculo e cargas) e
o das barras escolhidas (copiar os pórticos já ligados). O modelo só muda pelos comandos de `modelo.nos_metalicos`.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from estructo.aplicacoes import cores_aco as ca
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import face_no_3d as fc
from estructo.aplicacoes import tesoura_por_pontos as tp
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import layers_modelo as lm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import nos_metalicos as nm
from estructo.modelo.elementos import NATUREZAS_CARGA
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.legenda_mapa import LegendaMapa
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import ajuste as aj
from estructo_ui.vista_trabalho import ligar as lgr
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.fita import acao_da_fita
from estructo_ui.vista_trabalho.quadro3d import DE_CARGA, MOVER, NO, Quadro3D

EM_3D = "3d"                                    # o que o item «Estrutura 3D» da árvore guarda
SO_3D = (NO, MOVER, qd.PLANO_FACE)
MACROS = (cj.TESOURA,)                          # MET.44: as que também se marcam no 3D, com o painel depois dos pontos
INSTRUCAO = {qd.SELECIONAR: "Clique num nó ou numa barra, ou arraste uma janela. Ctrl soma, Delete apaga. O botão direito gira.",
             qd.BARRA: "Marque os nós em sequência. O traço prende em X, Y e Z; Shift só anda neles. Esc ou o botão direito larga.",
             NO: "Marque o lugar do nó, ou digite x;y;z.",
             qd.PARAFUSOS: "Aponte a face da chapa ou do perfil.",
             qd.PLANO_2: "Plano vertical: marque dois pontos. Ele abre em 2D.",
             qd.PLANO_3: "Plano por três pontos, em qualquer inclinação. Ele abre em 2D.",
             qd.PLANO_FACE: "Clique na face da chapa ou do perfil. O plano dela abre em 2D.",
             cj.TESOURA: "Marque os dois apoios da tesoura em qualquer lugar do espaço, ou digite x;y;z. Depois do segundo abrem os valores dela.",
             MOVER: "Clique no nó e depois no lugar novo. As barras ligadas vão junto."}
DICA_COORDENADA = "Em metros: x;y;z, ou x;y no nível escolhido; @dx;dy;dz a partir do último ponto; ou só o comprimento, na direção do cursor."
NA_FACE = "x;y ou @dx;dy na face", "Em metros: x;y a partir do canto da face apontada, onde estão os eixos, ou @dx;dy a partir do último ponto."      # AS.7e
ROTULOS = {"fx": "Fx", "fy": "Fy", "fz": "Fz ↓", "mx": "Mx", "my": "My", "mz": "Mz"}


def _titulo(texto: str) -> QLabel:
    r = QLabel(texto)
    r.setStyleSheet("font-weight: 600; margin-top: 6px")
    return r


class _Carga(QFrame):
    """Uma linha de carga do nó: o caso e as seis componentes."""
    mudou = Signal()
    sair = Signal(object)

    def __init__(self, casos, carga) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        grade = QGridLayout(self)
        grade.setContentsMargins(6, 6, 6, 6)
        self.caso = CampoEscolha(casos, f"{carga.natureza}|{carga.caso}")          # texto: o Qt devolve tupla como lista
        self.caso.escolhaAlterada.connect(lambda _v: self.mudou.emit())
        self.tirar = QToolButton(icon=icone("apagar"), toolTip="Tira esta carga")
        self.tirar.clicked.connect(lambda: self.sair.emit(self))
        grade.setColumnStretch(1, 1)
        grade.setColumnStretch(3, 1)
        grade.addWidget(self.caso, 0, 0, 1, 3)
        grade.addWidget(self.tirar, 0, 3)
        self.campos = {}
        for k, c in enumerate(nm.COMPONENTES):
            campo = CampoNumerico("forca" if c[0] == "f" else "momento", getattr(carga, c), casas=2)
            campo.setToolTip("Positiva para baixo" if c == "fz" else "No sentido do eixo do edifício")
            campo.valorAlterado.connect(lambda _v: self.mudou.emit())
            coluna, linha = 2 * (k // 3), 1 + k % 3
            grade.addWidget(QLabel(ROTULOS[c]), linha, coluna)
            grade.addWidget(campo, linha, coluna + 1)
            self.campos[c] = campo

    def sem_lixeira(self) -> None:
        self.tirar.hide()

    def carga(self) -> nm.CargaNoNo:
        natureza, _barra, caso = self.caso.valor().partition("|")
        return nm.CargaNoNo(natureza, caso, **{c: campo.valor() for c, campo in self.campos.items()})

    def valida(self) -> bool:
        return all(c.valido() for c in self.campos.values())


class PainelNos(QFrame):
    """O nó escolhido (ou vários) e as barras escolhidas. Não toca no modelo: avisa a janela."""
    aplicarNo = Signal()
    mover = Signal(object)
    copiar = Signal()
    copiaMudou = Signal()
    criarLigacao = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(380)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        self.resumo = QLabel(wordWrap=True)
        coluna.addWidget(self.titulo)
        coluna.addWidget(self.resumo)
        coluna.addWidget(self._parte_do_no(), 1)
        coluna.addWidget(self._parte_das_barras())
        coluna.addStretch(0)
        self.casos, self.pontos, self._calado = [], [], False
        self.mostrar([], [], [], None)

    def _parte_do_no(self) -> QWidget:
        self.do_no = QWidget()
        coluna = QVBoxLayout(self.do_no)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.lugar = QWidget()
        grade = QGridLayout(self.lugar)
        grade.setContentsMargins(0, 0, 0, 0)
        self.xyz = [CampoNumerico("comprimento", 0.0, casas=3) for _ in range(3)]
        grade.addWidget(_titulo("Lugar"), 0, 0, 1, 2)
        for k, campo in enumerate(self.xyz):
            grade.addWidget(QLabel("XYZ"[k]), k + 1, 0)
            grade.addWidget(campo, k + 1, 1)
            campo.editor.returnPressed.connect(self._mover)
        grade.setColumnStretch(1, 1)
        self.botao_mover = QPushButton("Mover o nó", toolTip="Leva as barras ligadas a ele (Enter)")
        self.botao_mover.clicked.connect(self._mover)
        grade.addWidget(self.botao_mover, 4, 1)
        coluna.addWidget(self.lugar)
        coluna.addWidget(_titulo("Vínculo externo"))
        self.vinculo = CampoEscolha([(v, v) for v in nm.VINCULOS], nm.AUTOMATICO)
        self.vinculo.setToolTip("Automático: o pé de pilar ou de barra no nível mais baixo é engastado, e os outros nós ficam livres.")
        self.vinculo.escolhaAlterada.connect(lambda _v: self._ao_mudar())
        coluna.addWidget(self.vinculo)
        self.graus = QWidget()
        g = QGridLayout(self.graus)
        g.setContentsMargins(0, 0, 0, 0)
        self.presos = []
        for k, nome in enumerate(nm.GRAUS):
            marca = QCheckBox(f"{nome} preso")
            marca.toggled.connect(lambda _v: self._ao_mudar())
            g.addWidget(marca, k % 3, k // 3)
            self.presos.append(marca)
        coluna.addWidget(self.graus)
        cabecalho = QHBoxLayout()
        cabecalho.addWidget(_titulo("Cargas no nó"), 1)
        mais = QToolButton(text="+ Carga", toolTip="Mais uma carga, noutro caso")
        mais.clicked.connect(lambda: self._por_carga(nm.CargaNoNo(NATUREZAS_CARGA[1] if self.linhas else NATUREZAS_CARGA[0])))
        cabecalho.addWidget(mais)
        coluna.addLayout(cabecalho)
        corpo = QWidget()
        self.lista = QVBoxLayout(corpo)
        self.lista.setContentsMargins(0, 0, 4, 0)
        self.lista.addStretch(1)
        self.linhas: list[_Carga] = []
        rolagem = QScrollArea(widgetResizable=True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        coluna.addWidget(rolagem, 1)
        self.botao_aplicar = QPushButton("Aplicar", default=True, enabled=False)
        self.botao_aplicar.clicked.connect(self.aplicarNo)
        coluna.addWidget(self.botao_aplicar)
        coluna.addWidget(_titulo("Ligação"))              # MET.29
        self.botao_ligacao = QPushButton("Criar ligação", toolTip="Abre a calculadora com os perfis e os esforços deste nó")
        self.botao_ligacao.clicked.connect(self.criarLigacao)
        coluna.addWidget(self.botao_ligacao)
        return self.do_no

    def _parte_das_barras(self) -> QWidget:
        self.das_barras = QWidget()
        grade = QGridLayout(self.das_barras)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setColumnStretch(1, 1)
        grade.addWidget(_titulo("Copiar"), 0, 0, 1, 2)
        self.vetor = [CampoNumerico("comprimento", v, casas=3) for v in (6.0, 0.0, 0.0)]
        self.vezes = QSpinBox(minimum=1, maximum=100, value=1)
        self.ligar = QCheckBox("Ligar os nós com o perfil escolhido acima", checked=True,
                               toolTip="Cada nó se liga à cópia dele, como as longarinas entre os pórticos. As bases não se ligam.")
        for k, (texto, campo) in enumerate((*zip(("Distância X", "Distância Y", "Distância Z"), self.vetor), ("Cópias", self.vezes)), 1):
            grade.addWidget(QLabel(texto), k, 0)
            grade.addWidget(campo, k, 1)
        grade.addWidget(self.ligar, 5, 0, 1, 2)
        for campo in self.vetor:
            campo.valorAlterado.connect(lambda _v: self.copiaMudou.emit())
        self.vezes.valueChanged.connect(lambda _v: self.copiaMudou.emit())
        self.botao_copiar = QPushButton("Copiar")
        self.botao_copiar.clicked.connect(self.copiar)
        grade.addWidget(self.botao_copiar, 6, 0, 1, 2)
        return self.das_barras

    # --- conteúdo -----------------------------------------------------------------------------------------------------
    def mostrar(self, nos, pecas, casos, base: float | None) -> None:
        """`nos`: os `NoVisto` escolhidos. `pecas`: as peças escolhidas."""
        self._calado, self.casos, self.pontos = True, casos, [n.ponto for n in nos]
        self.do_no.setVisible(bool(nos))
        self.das_barras.setVisible(bool(pecas) and not nos)
        if nos:
            self.titulo.setText(f"Nó {nos[0].nome}" if len(nos) == 1 else f"{len(nos)} nós")
            guardado = next((n.guardado for n in nos if n.guardado is not None), None)
            iguais = len({repr((n.guardado.vinculo, n.guardado.restricoes, n.guardado.cargas)) if n.guardado else "" for n in nos}) == 1
            ligadas = len(nos[0].pecas)
            self.resumo.setText(("1 peça ligada." if ligadas == 1 else f"{ligadas} peças ligadas.") if len(nos) == 1 else "O vínculo e as cargas valem para todos os escolhidos."
                                + ("" if iguais else " Hoje eles são diferentes: aplicar os deixa iguais."))
            self.lugar.setVisible(len(nos) == 1)
            for campo, v in zip(self.xyz, nos[0].ponto):
                campo.definir_valor(v)
            mostrado = guardado or nm.NoMetalico()
            self.vinculo.definir_valor(mostrado.vinculo)
            for marca, v in zip(self.presos, mostrado.presos or (False,) * 6):
                marca.setChecked(v)
            self._limpar_cargas()
            for c in mostrado.cargas:
                self._por_carga(c)
        elif pecas:
            total = sum(math.dist(p.a, p.b) for p in pecas)
            quantas = len({p.id for p in pecas})
            self.titulo.setText(pecas[0].nome if quantas == 1 else f"{quantas} peças")
            self.resumo.setText((f"{pecas[0].perfil or 'Concreto'}, " if quantas == 1 else "") + f"{formatar_numero(total, 2)} m")
        else:
            self.titulo.setText("Nós e barras")
            self.resumo.setText("Lance os perfis de nó a nó. Clique num nó para dar o vínculo externo e as cargas, ou arraste uma janela sobre um "
                                "pórtico para copiá-lo.")
        self._calado = False
        self._mostrar_graus()
        self.botao_aplicar.setEnabled(False)

    def _limpar_cargas(self) -> None:
        for linha in self.linhas:
            self.lista.removeWidget(linha)
            linha.hide()
            linha.deleteLater()
        self.linhas = []

    def _por_carga(self, carga) -> None:
        linha = _Carga(self.casos, carga)
        linha.mudou.connect(self._ao_mudar)
        linha.sair.connect(self._tirar_carga)
        self.linhas.append(linha)
        self.lista.insertWidget(len(self.linhas) - 1, linha)
        self._ao_mudar()

    def _tirar_carga(self, linha) -> None:
        self.linhas.remove(linha)
        self.lista.removeWidget(linha)
        linha.hide()
        linha.deleteLater()
        self._ao_mudar()

    def _mostrar_graus(self) -> None:
        self.graus.setVisible(self.vinculo.valor() == nm.OUTRO)

    def _ao_mudar(self) -> None:
        self._mostrar_graus()
        if not self._calado:
            self.botao_aplicar.setEnabled(all(x.valida() for x in self.linhas))

    def _mover(self) -> None:
        if len(self.pontos) == 1 and all(c.valido() for c in self.xyz):
            self.mover.emit(tuple(c.valor() for c in self.xyz))

    def valores(self) -> dict:
        vinculo = self.vinculo.valor()
        return {"vinculo": vinculo, "restricoes": tuple(m.isChecked() for m in self.presos) if vinculo == nm.OUTRO else (False,) * 6,
                "cargas": [x.carga() for x in self.linhas]}

    def copia(self) -> tuple[tuple, int] | None:
        return (tuple(c.valor() for c in self.vetor), self.vezes.value()) if all(c.valido() for c in self.vetor) else None


class LinhaQueQuebra(QWidget):
    """Dois grupos lado a lado; onde a largura não dá, o segundo desce, para a janela caber na tela de um notebook."""

    def __init__(self) -> None:
        super().__init__()
        self.grupos = [QWidget(), QWidget()]
        for g in self.grupos:
            QHBoxLayout(g).setContentsMargins(0, 0, 0, 0)
        self.grade = QGridLayout(self)
        self.grade.setContentsMargins(8, 4, 8, 4)
        self.grade.setColumnStretch(2, 1)
        self.grade.addWidget(self.grupos[0], 0, 0, Qt.AlignmentFlag.AlignLeft)
        self.grade.addWidget(self.grupos[1], 0, 1, Qt.AlignmentFlag.AlignLeft)
        self.quebrada = False

    def _larguras(self) -> list[int]:
        return [g.sizeHint().width() for g in self.grupos]

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(max(self._larguras()) + 16, super().minimumSizeHint().height())

    def _arrumar(self) -> None:
        quebra = sum(self._larguras()) + 16 + self.grade.horizontalSpacing() > self.width()
        if quebra != self.quebrada:
            self.quebrada = quebra
            self.grade.removeWidget(self.grupos[1])
            self.grade.addWidget(self.grupos[1], *((1, 0) if quebra else (0, 1)), Qt.AlignmentFlag.AlignLeft)

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        self._arrumar()

    def event(self, ev) -> bool:
        if ev.type() == QEvent.Type.LayoutRequest:           # o texto do filtro mudou de largura
            self._arrumar()
        return super().event(ev)


class Modo3D:
    """A parte 3D da janela. Usa dela: edificio, projeto, executor, campos, selecao, quadro_plano, vista e os avisos."""

    def _montar_3d(self, grupo) -> None:
        """As ferramentas, o quadro e o painel."""
        self.em_3d = False
        self._lida: e3.Estrutura | None = None              # com todos os layers, enquanto o modelo não muda
        self.quadro_3d = Quadro3D()
        self.quadro_3d.pontosMarcados.connect(self._pontos_marcados_3d)
        self.quadro_3d.pecaClicada.connect(self._peca_clicada_3d)
        self.quadro_3d.menuPedido.connect(self.menuPedido)
        self.quadro_3d.nosEscolhidos.connect(self._nos_escolhidos)
        self.quadro_3d.janelaEscolheu.connect(self._janela_escolheu)
        self.quadro_3d.cursorMudou.connect(lambda t: self.rotulo_cursor.setText(t))
        self.quadro_3d.rotulo_do_traco = self._rotulo_do_traco
        self.apoios: tuple = ()                             # MET.44: os dois da tesoura que o painel mostra, ainda não criada
        self._antes_dos_apoios: tuple = ()                  # (valores do usuário, os que os apoios deram, o que ele mudou à mão)
        self.quadro_3d.previa_do_traco = lambda a, b: tp.previa(self.edificio, a, b, self._valores_do_usuario()[0])
        for nome, texto, desenho in ((NO, "Nó", "no_metalico"), (MOVER, "Mover nó", "mover")):
            self.acoes[nome] = acao_da_fita(self, texto, desenho, INSTRUCAO[nome], lambda n=nome: self.usar(n), grupo)
            self.acoes[nome].setVisible(False)
        self.acoes["tabela_nos"] = acao_da_fita(self, "Tabela de nós", "tabela_cargas",
                                                "Todos os nós com as coordenadas e o vínculo. Aceita colar de uma planilha.", self.abrir_tabela)
        self.acoes["tabela_nos"].setVisible(False)
        self.painel_nos = PainelNos()
        self.painel_nos.aplicarNo.connect(self.aplicar_no)
        self.painel_nos.mover.connect(lambda destino: self.mover_no(self.painel_nos.pontos[0], destino))
        self.painel_nos.copiar.connect(self.copiar_escolhidas)
        self.painel_nos.copiaMudou.connect(self._previa_da_copia)
        self.painel_nos.criarLigacao.connect(self.ligar_nos)
        self.painel_nos.hide()

    def _olhares(self) -> QWidget:
        """Os botões de vista e as opções do ponto livre, que só valem no 3D."""
        self.opcoes_3d = LinhaQueQuebra()
        linha, fim = (g.layout() for g in self.opcoes_3d.grupos)
        for desenho, dica, giro, altura in (("vista_iso", "Vista isométrica", 60.0, 22.0), ("vista_frente", "De frente (plano XZ)", 90.0, 0.0),
                                            ("vista_lado", "De lado (plano YZ)", 180.0, 0.0), ("vista_topo", "De cima (plano XY)", 90.0, 90.0)):
            botao = QToolButton(icon=icone(desenho), toolTip=dica)
            botao.clicked.connect(lambda _=False, g=giro, a=altura: self.quadro_3d.olhar(g, a))
            linha.addWidget(botao)
        self.nivel = CampoEscolha([], None)
        self.nivel.setToolTip("A cota do ponto livre e da malha")
        self.nivel.escolhaAlterada.connect(self._mudar_nivel)
        self.plano = CampoEscolha([(p, p) for p in e3.PLANOS], e3.HORIZONTAL)
        self.plano.setToolTip("Onde cai o ponto que não prende em nó, barra ou eixo: no nível escolhido e, depois do primeiro ponto, no plano dele")
        self.plano.escolhaAlterada.connect(self._mudar_plano)
        self.caixa_nomes = QCheckBox("Nomes dos nós", checked=True)
        self.caixa_nomes.toggled.connect(self._mostrar_nomes)
        self.cor_por = ""                                  # AS.8b: o campo que dá a cor; vazio, o layer
        self.cores_desligadas: dict[str, frozenset] = {}
        self.escolha_das_cores = CampoEscolha([("Layers", ""), *((nome, c) for c, nome in ca.NOMES.items())], "")
        self.escolha_das_cores.setToolTip("A cor das peças de aço: a do layer, a do lote ou a da fase de montagem")
        self.escolha_das_cores.escolhaAlterada.connect(self.colorir_por)
        self.legenda_mapa = LegendaMapa(self.quadro_3d, self.quadro_3d)
        self.legenda_mapa.criterioEscolhido.connect(self.colorir_por)
        self.legenda_mapa.classeLigada.connect(self._ligar_classe)
        self.legenda_mapa.fecharPedido.connect(lambda: self.colorir_por(""))
        for w in (QLabel(" Nível"), self.nivel, QLabel("Plano livre"), self.plano, self.caixa_nomes):
            linha.addWidget(w)
        for w in (QLabel("Cores"), self.escolha_das_cores, self.filtro_de_casos):
            fim.addWidget(w)
        return self.opcoes_3d

    @property
    def quadro(self):
        return self.quadro_3d if self.em_3d else self.quadro_plano

    # --- trocar de vista ----------------------------------------------------------------------------------------------
    def abrir_3d(self) -> None:
        if not self.em_3d:
            self._trocar_quadro(True)
        self._mostrar(enquadrar=True)

    def colorir_por(self, campo: str) -> None:
        """AS.8b: as peças do 3D na cor do lote ou da fase; "" volta à do layer."""
        self.cor_por = campo
        if campo and not self.em_3d:
            self.abrir_3d()
        self._pintar()

    def _ligar_classe(self, chave: str, ligada: bool) -> None:
        atuais = self.cores_desligadas.get(self.cor_por, frozenset())
        self.cores_desligadas[self.cor_por] = atuais - {chave} if ligada else atuais | {chave}
        self._pintar()

    def _pintar(self) -> None:
        """A cor de cada peça de aço, pelo modelo de agora: no plano, a do layer; no 3D, a escolhida, com a legenda."""
        self.escolha_das_cores.definir_valor(self.cor_por)
        self.quadro_plano.cores = self.quadro_3d.cores = {i: lm.POR_CHAVE[c].cor for i, c in lm.do_aco(self.edificio).items()}
        if self.cor_por:
            pintura = ca.pintura(self.edificio, self.cor_por, self.quadro_3d.conteudo.solidos, self.projeto.criterios)
            classes, desligadas = ca.classes(self.edificio, self.cor_por, pintura.por_solido), self.cores_desligadas.get(self.cor_por, frozenset())
            cores = ca.cores(pintura.por_solido, classes, desligadas)
            self.quadro_3d.cores = self.quadro_plano.cores | {i: cores.get(i, CORES.borda_forte) for i in pintura.valores}
            partes = {i: tuple((t.caixa, cores.get(t.solido, CORES.borda_forte)) for t in ts) for i, ts in pintura.trechos.items()}
            self.legenda_mapa.oferecer(tuple(ca.NOMES.items()))
            self.legenda_mapa.mostrar(self.cor_por, classes, pintura.contar(), desligadas, False)
        else:
            partes = {}
            self.legenda_mapa.hide()
        self.quadro_3d.definir_partes(partes)

    def _trocar_quadro(self, em_3d: bool) -> None:
        self.em_3d = em_3d
        self.pilha.setCurrentWidget(self.quadro)
        for w in (self.posicao, *self.botoes.values(), self.caixa_fora, self.caixa_no_plano):
            w.setVisible(not em_3d)
        for nome in (NO, MOVER):
            self.acoes[nome].setVisible(em_3d)
        self.acoes["tabela_nos"].setVisible(em_3d)
        self.opcoes_3d.setVisible(em_3d)
        self.painel_nos.setVisible(em_3d)
        self._mostrar_ou_nao_propriedades()
        ferramenta = next((n for n, a in self.acoes.items() if a.isChecked()), qd.BARRA)
        if em_3d and self.painel.isVisible():
            self.macro, self.tipo_da_macro = None, ""
            self.painel.hide()
        if em_3d and ferramenta not in (qd.SELECIONAR, qd.BARRA, qd.TIRANTE, qd.PARAFUSOS, qd.PLANO_2, qd.PLANO_3, *SO_3D, *MACROS, *DE_CARGA, lgr.LIGAR, *lgm.TIPOS, *aj.FERRAMENTAS):
            ferramenta = qd.BARRA
        if not em_3d and ferramenta in (*SO_3D, *DE_CARGA):
            ferramenta = qd.SELECIONAR
        # MET.38; o enrijecedor da biblioteca é só do 3D, e a escada e o guarda-corpo, só das vistas planas
        if self.modelo is not None and not self.modelo.da_estrutura and (em_3d or self.modelo.tipo != lgm.ENRIJECEDORES):
            ferramenta = self.modelo.id
        self.usar(ferramenta)

    def _dica_da_coordenada(self, ferramenta: str) -> None:
        texto, dica = self._dica_plana if not self.em_3d else NA_FACE if ferramenta == qd.PARAFUSOS else ("", INSTRUCAO[ferramenta]) if ferramenta == qd.PLANO_FACE else ("x;y;z ou @dx;dy;dz ou L", DICA_COORDENADA)
        self.coordenada.setPlaceholderText(texto)
        self.coordenada.setToolTip(dica)

    def _mostrar_3d(self, enquadrar: bool) -> None:
        if self._lida is None:
            self._lida = e3.estrutura(self.edificio, solidos=self._solidos.ler(self.edificio))
        e = e3.so_o_que_aparece(self._lida, self._mostra())
        self.quadro_3d.mostrar_nos, self.quadro_3d.mostrar_cargas = (self.layers is None or self.layers.desenhado(c) or c == "nos" and self.layers.ligado(c) for c in ("nos", "cargas"))
        niveis = [(f"{n.nome} ({formatar_numero(n.cota + 0.0, 2)})", n.cota) for n in e.niveis]
        atual = self.quadro_3d.cota if any(abs(c - self.quadro_3d.cota) < 1e-6 for _n, c in niveis) else e.base
        self.nivel.trocar_opcoes(niveis, next((c for _n, c in niveis if abs(c - atual) < 1e-6), None))
        self.quadro_3d.cota, self.quadro_3d.divisoes = atual, self.divisoes.value()
        self.quadro_3d.definir_conteudo(e, enquadrar)
        self.quadro_3d.faces = fc.Faces(self.edificio, {x.peca.id for x in (*e.pecas, *e.detalhes)})          # AS.7e: só se lê com a ferramenta em uso
        if self.quadro_3d.face is not None and not self.quadro_3d.faces.ainda_tem(self.quadro_3d.face):
            self.quadro_3d.face, self.quadro_3d.marcados = None, []
        self._pintar()                                          # com os sólidos que acabaram de ser montados
        self.arvore.setCurrentItem(self.item_3d)
        existem = [n.ponto for n in e.nos]
        self.quadro_3d.nos_escolhidos = [p for p in self.quadro_3d.nos_escolhidos if any(math.dist(p, q) <= nm.MESMO_NO for q in existem)]
        self.definir_selecao(self.selecao)
        self._reler_carga()                              # MET.35

    def _mudar_nivel(self, cota) -> None:
        self.quadro_3d.cota = float(cota)
        self.quadro_3d.update()

    def _mudar_plano(self, plano) -> None:
        self.quadro_3d.plano = plano
        self.quadro_3d.update()

    def _mostrar_nomes(self, ligado: bool) -> None:
        self.quadro_3d.mostrar_nomes = ligado
        self.quadro_3d.update()

    # --- escolher -----------------------------------------------------------------------------------------------------
    def _peca_clicada_3d(self, ident: str, somando: bool) -> None:
        if not somando:
            self.quadro_3d.nos_escolhidos = []
        self._peca_clicada(ident, somando)

    def _nos_escolhidos(self, pontos, somando: bool) -> None:
        atuais = list(self.quadro_3d.nos_escolhidos) if somando else []
        for p in pontos:
            ja = next((q for q in atuais if math.dist(p, q) <= nm.MESMO_NO), None)
            atuais.remove(ja) if ja is not None else atuais.append(p)
        self.quadro_3d.nos_escolhidos = atuais
        self._largar_solda()                                # MET.36b
        self._fechar_a_tesoura()
        self.definir_selecao(())
        self.elementoClicado.emit("", False)

    def _janela_escolheu(self, ids, pontos, somando: bool) -> None:
        """A janela escolhe as peças; só os nós, quando não há peça nela."""
        self.vai_ao_grupo = ""
        if self.soldando:                                          # MET.41
            self._pecas_da_solda(set(ids))
            return
        if self.tipo_da_ligacao:
            self._pecas_da_ligacao(ids, True)
            return
        if self.ajuste:
            self._pecas_do_ajuste(sorted(ids), janela=True)
            return
        if not ids:
            self._nos_escolhidos(pontos, somando)
            return
        self.quadro_3d.nos_escolhidos = []
        self._largar_solda()
        self._fechar_a_tesoura()
        self.definir_selecao(self.selecao | set(ids) if somando else ids)
        self.elementoClicado.emit("", False)

    def _painel_pela_selecao(self) -> None:
        if not self.em_3d:
            return
        pontos = self.quadro_3d.nos_escolhidos
        nos = [n for n in self.quadro_3d.conteudo.nos if any(math.dist(n.ponto, p) <= nm.MESMO_NO for p in pontos)]
        pecas = [x.peca for x in self.quadro_3d.conteudo.pecas if x.peca.id in self.selecao]
        casos = [(n, f"{n}|") for n in NATUREZAS_CARGA] + [(c.nome, f"{c.natureza}|{c.id}") for c in self.edificio.casos_carga]
        self.painel_nos.mostrar(nos, pecas, casos, self.quadro_3d.conteudo.base)
        self._previa_da_copia()
        self._mostrar_ou_nao_propriedades()

    # --- lançar e mudar -----------------------------------------------------------------------------------------------
    def _pontos_marcados_3d(self, ferramenta: str, pontos) -> None:
        if ferramenta == qd.BARRA:
            if not self.lancar(*pontos):
                self.quadro_3d.marcados = [pontos[0]]
                self.quadro_3d.update()
        elif self.ajuste:
            self._pontos_do_ajuste(pontos)
        elif ferramenta == qd.MACRO:
            self._apoios_marcados(*pontos)
        elif ferramenta in qd.DE_PLANO:
            self._criar_plano(ferramenta, pontos)
        elif ferramenta == qd.PARAFUSOS:
            vista = self.quadro_3d.face.vista
            self.lancar_peca(ferramenta, [vista.no_plano(p)[:2] for p in pontos], vista)
        elif ferramenta == NO:
            self._fazer(lambda: nm.criar_no(self.edificio, pontos[0]), "Nó criado.")
        elif ferramenta == MOVER:
            self.mover_no(*pontos)

    # --- tesoura por dois pontos (MET.44) -----------------------------------------------------------------------------
    def _valores_do_usuario(self) -> tuple[dict, frozenset]:
        """Os do painel sem o que o programa pôs por causa dos apoios de antes, e os que foram mudados à mão depois disso."""
        agora = self.painel.valores()
        if not self._antes_dos_apoios:
            return agora, frozenset()
        dele, dados, escolhidos = self._antes_dos_apoios
        mudou = {k for k, x in agora.items() if x != dados.get(k)}
        return {k: x if k in mudou else dele.get(k, x) for k, x in agora.items()}, escolhidos | mudou

    def _apoios_marcados(self, a, b) -> None:
        """Os dois apoios estão dados: abre o painel com a prévia. Outros dois trocam os apoios e deixam os valores."""
        if tp.vao(a, b) < tp.VAO_MINIMO:
            self.avisar(f"Os apoios da tesoura ficam a pelo menos {formatar_numero(100 * tp.VAO_MINIMO, 0)} cm em planta. Marque outro segundo apoio.")
            self.quadro_3d.marcados = [a]
            return
        self.apoios = (a, b)
        dele, escolhidos = self._valores_do_usuario()
        self.painel.levar(tp.pelos_apoios(self.edificio, a, b, dele, escolhidos))
        self._antes_dos_apoios = dele, self.painel.valores(), escolhidos
        self.painel.como.setText(tp.texto(a, b) + " Mude os valores e crie. Para trocar os apoios, marque outros dois pontos.")
        self.painel.show()
        self._mostrar_ou_nao_propriedades()
        self._atualizar_previa()

    def _largar_apoios(self) -> bool:
        """Fecha o painel da tesoura ainda não criada; a ferramenta continua na mão."""
        havia, self.apoios = bool(self.apoios), ()
        if havia:
            self.painel.hide()
            self._mostrar_ou_nao_propriedades()
            self.quadro_3d.previa = []
            self.quadro_3d.update()
        return havia

    def _fechar_a_tesoura(self) -> None:
        """A escolhida no 3D deixa o painel quando a escolha passa a ser outra."""
        if self.macro is not None:
            self._mostrar_macro(None)
            self._previa_da_copia()

    def _fazer(self, comando, pronto: str) -> bool:
        try:
            dif = comando()
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.avisar(pronto)
        return True

    def aplicar_no(self) -> bool:
        pontos = list(self.painel_nos.pontos)
        return self._fazer(lambda: nm.definir(self.edificio, pontos, **self.painel_nos.valores()),
                           "Nó atualizado." if len(pontos) == 1 else f"{len(pontos)} nós atualizados.")

    def abrir_tabela(self):
        from estructo_ui.vista_trabalho.tabela_nos import DialogoTabelaNos
        self.tabela_nos = DialogoTabelaNos(self.edificio, self.executor, self.recusa, self)
        self.tabela_nos.open()
        return self.tabela_nos

    def ligar_nos(self) -> None:
        """MET.29: a ligação dos nós escolhidos, na calculadora."""
        escolhidos = [n for n in self.quadro_3d.conteudo.nos if any(math.dist(n.ponto, p) <= nm.MESMO_NO for p in self.painel_nos.pontos)]
        self.ligacoes_do_projeto.do_no(escolhidos, self.painel_nos.botao_ligacao)

    def mover_no(self, ponto, destino) -> bool:
        if not self._fazer(lambda: nm.mover_no(self.edificio, ponto, destino), "Nó movido."):
            return False
        self.quadro_3d.nos_escolhidos = [destino if math.dist(p, ponto) <= nm.MESMO_NO else p for p in self.quadro_3d.nos_escolhidos]
        return True

    def copiar_escolhidas(self) -> bool:
        copia = self.painel_nos.copia()
        if copia is None:
            return False
        vetor, vezes = copia
        perfil = self.campos["perfil"].valor() if self.painel_nos.ligar.isChecked() else ""
        return self._fazer(lambda: nm.copiar(self.edificio, sorted(self.selecao), vetor, vezes, perfil, self.projeto.padroes_titulo,
                                             self.campos["modo"].valor()), "1 cópia feita." if vezes == 1 else f"{vezes} cópias feitas.")

    def _previa_da_copia(self) -> None:
        if self.ajuste or self.tipo_da_ligacao or self.ligacao is not None or not self.painel.isHidden():            # a prévia é da ferramenta em uso
            return
        copia = self.painel_nos.copia() if self.em_3d and self.painel_cargas.isHidden() and \
            self.painel_nos.das_barras.isVisibleTo(self.painel_nos) else None
        self.quadro_3d.previa = []
        if copia is not None and math.hypot(*copia[0]) > bm.COMPRIMENTO_MINIMO:
            vetor, vezes = copia
            self.quadro_3d.previa = [tuple(tuple(c + k * d for c, d in zip(p, vetor)) for p in (x.peca.a, x.peca.b))
                                     for x in self.quadro_3d.conteudo.pecas if x.peca.id in self.selecao for k in range(1, vezes + 1)]
        self.quadro_3d.update()

    def _ponto_digitado_3d(self) -> None:
        if self.quadro_3d.ferramenta == qd.PLANO_FACE:       # AS.9z
            self.coordenada.clear()
            self.avisar("O plano pela face se escolhe clicando nela. Para digitar os pontos, use o plano por 2 ou 3 pontos.")
            return
        if self.quadro_3d.ferramenta == qd.SELECIONAR and self.quadro_3d.alca is None:
            self.usar(qd.BARRA)
        face = self.quadro_3d.face if self.quadro_3d.ferramenta == qd.PARAFUSOS else None
        if self.quadro_3d.ferramenta == qd.PARAFUSOS and face is None:
            self.avisar("Aponte antes a face da chapa ou do perfil: a coordenada se conta do canto dela.")
            return
        try:
            if face is not None:                             # AS.7e
                ultimo = self.quadro_3d.ultimo_ponto
                p = av.ponto_digitado(self.coordenada.text(), face.vista, face.vista.no_plano(ultimo)[:2] if ultimo else None, self.quadro_3d.cursor_na_face)
                self.coordenada.clear()
                self.quadro_3d.marcar(face.vista.no_espaco(*p))
                return
            p = e3.ponto_digitado(self.coordenada.text(), self.quadro_3d.ultimo_ponto, self.quadro_3d.cursor_no_espaco, self.quadro_3d.cota)
        except ValueError as erro:
            self.avisar(str(erro).capitalize() + ".")
            return
        self.coordenada.clear()
        p = tuple(round(c, 6) + 0.0 for c in p)
        self.quadro_3d.soltar_alca(p) if self.quadro_3d.alca is not None else self.quadro_3d.marcar(p)

    def _funcao_no_3d(self, a, b, valores: dict) -> None:
        if self.em_3d and av.tipo_do_traco(self.edificio, a, b, valores["modo"], valores["perfil"]) == "Barra":
            valores["funcao"] = e3.funcao_do_traco(self.edificio, a, b, valores["funcao"])
