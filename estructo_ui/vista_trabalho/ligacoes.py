"""Macros de ligação metálica na vista de trabalho (MET.28, pedido do Eng. Rodrigo de 25/12/2026): escolher as peças, ver a chapa no painel e criar.

Como no Advance Steel, a ligação segue as peças que une e se muda pelo painel depois. Campo vazio é automático e mostra o valor adotado.
A ligação pronta se copia para outras peças, solta ou como escrava da que foi copiada (MET.29e, `modelo.ligacoes_iguais`).
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QCheckBox, QGridLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QSpinBox, QWidget

from estructo.aplicacoes import importar_ligacoes as il
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import alcas as al
from estructo_ui.vista_trabalho import ligar as lgr
from estructo_ui.vista_trabalho import macros as mc
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.biblioteca import FaixaBiblioteca, UsoDaBiblioteca
from estructo_ui.vista_trabalho.fita import acao_da_fita

# na barra, para caberem todos em 1.700 px; a dica traz o nome inteiro
CURTOS = {lgm.SIMPLES: "Chapa simples", lgm.CANTONEIRAS: "Cantoneiras", lgm.VIGA_SOLDADA: "Soldada", lgm.MESAS: "Chapas nas mesas", lgm.ASSENTO: "Assento", lgm.SOBRE: "Sobre o apoio",
          lgm.JOELHO: "Joelho", lgm.TALAS: "Talas", lgm.EMENDA_TOPO: "Emenda de topo", lgm.EM_VOLTA: "Em volta do pilar", lgm.REFORCO: "Reforço da alma", lgm.DUAS: "Duas vigas", lgm.TAMPA: "Tampa", lgm.TRAVEJAMENTO: "Travejamento"}
DESENHOS = {lgm.BASE: "ligacao_base", lgm.TOPO: "ligacao_topo", lgm.SIMPLES: "ligacao_simples", lgm.TALAS: "ligacao_talas",
            lgm.EMENDA_TOPO: "ligacao_emenda_topo", lgm.VIGA_SOLDADA: "ligacao_soldada", lgm.ASSENTO: "ligacao_assento", lgm.SOBRE: "ligacao_sobre",
            lgm.CANTONEIRAS: "ligacao_cantoneiras", lgm.CANTONEIRA: "ligacao_cantoneira", lgm.MESAS: "ligacao_mesas", lgm.CRUZAMENTO: "ligacao_cruzamento", lgm.EM_VOLTA: "ligacao_em_volta",
            lgm.JOELHO: "ligacao_joelho", lgm.CUMEEIRA: "ligacao_cumeeira", lgm.NO: "ligacao_no", lgm.ENRIJECEDORES: "ligacao_enrijecedores",
            lgm.TAMPA: "ligacao_tampa", lgm.TRAVEJAMENTO: "ligacao_travejamento", lgm.DUAS: "ligacao_duas_vigas",
            lgm.SUPORTE: "ligacao_suporte_terca", lgm.SUPORTE_DA_LONGARINA: "ligacao_suporte_longarina",
            lgm.ENCONTRO: "recorte_encontro", lgm.NA_PONTA: "recorte_ponta", lgm.ABERTURA: "abertura_alma", lgm.REFORCO: "ligacao_reforco", lgm.MONTADA: "ligacao_montada"}
_JUNTAS = "Escolha a viga e o pilar ou a viga que a apoia. Uma janela no 3D pega várias de uma vez."
_EMENDA = "Escolha uma peça, para emendar no meio dela, ou duas alinhadas."
COMO = {lgm.BASE: "Escolha um ou mais pilares.", lgm.TOPO: _JUNTAS, lgm.SIMPLES: _JUNTAS, lgm.TALAS: _EMENDA, lgm.EMENDA_TOPO: _EMENDA, lgm.VIGA_SOLDADA: _JUNTAS,
        lgm.CANTONEIRAS: _JUNTAS, lgm.MESAS: _JUNTAS,
        lgm.CRUZAMENTO: "Escolha as duas barras que se cruzam. A primeira passa inteira, e a outra é interrompida na chapa.",
        lgm.EM_VOLTA: "Escolha o pilar, as duas vigas em esquadro que chegam nele e a barra horizontal entre elas.",
        lgm.ASSENTO: "Escolha a viga e o pilar. A viga pode chegar de nível ou, no console e na chapa grossa, inclinada.",
        lgm.SOBRE: "Escolha a viga e o que está embaixo dela: o pilar, que passa a acabar numa tampa, ou outra viga. Duas vigas que se encontram no apoio entram juntas. "
                   "Na terça de perfil I, basta escolher as terças: a macro acha as vigas.",
        lgm.JOELHO: "Escolha a viga inclinada e o pilar, com as almas no mesmo plano. Uma janela no 3D pega os dois lados do pórtico de uma vez.",
        lgm.CUMEEIRA: "Escolha as duas vigas que se encontram na cumeeira.",
        lgm.NO: "Escolha o pilar, a viga ou o banzo e as barras que chegam nele.",
        lgm.ENRIJECEDORES: "Escolha uma ou mais peças.",
        lgm.TAMPA: "Escolha um ou mais perfis. O clique no 3D fecha a ponta mais perto dele.",
        lgm.TRAVEJAMENTO: "Escolha as barras de perfil duplo, ou dois perfis paralelos lançados à parte. As chapas ou as cantoneiras dobradas se repetem ao longo deles.",
        lgm.DUAS: "Escolha o pilar ou a viga de apoio e as duas vigas que chegam a ele, uma de cada lado.",
        lgm.CANTONEIRA: "Escolha o barrote ou a terça que termina e o perfil dobrado em que chega. Uma janela no 3D pega o contorno do vão de uma vez.",
        lgm.REFORCO: "Escolha os pilares: entram as vigas que chegam às mesas deles, com duas chapas em cada nó. Com vigas escolhidas, só elas.",
        lgm.ENCONTRO: "Escolha o perfil a cortar e o que ele encontra. Uma janela no 3D pega vários encontros de uma vez.",
        lgm.NA_PONTA: "Clique no perfil, perto da ponta. Encurta, inclina o corte e tira o dente das mesas, sem depender de outra peça.",
        lgm.ABERTURA: "Clique na viga ou na barra, no ponto da abertura. Redonda ou retangular, uma ou várias num espaçamento; o clique numa que já existe a abre para mudar.",
        lgm.SUPORTE: "Escolha as terças. A macro acha as vigas e os banzos, ou usa só os que você também escolher. A terça de perfil I vai em «Sobre o apoio».",
        lgm.SUPORTE_DA_LONGARINA: "Escolha as longarinas. A macro acha os pilares e montantes, ou usa só os que você também escolher.",
        lgm.MONTADA: "Repete uma ligação guardada na biblioteca com «Guardar ligação». Escolha os perfis: o detalhe cabe onde eles se encontram do mesmo jeito."}
SEM_CHANFRO = {"chanfro_x": None, "chanfro_y": None, "canto": 0.0}
NA_PREVIA = 20                    # ligações desenhadas antes de criar; as outras só entram na conta
INSTRUCAO = "Clique nas peças para pôr e tirar da ligação, e em Criar. Esc sai."
COPIAR, COPIAR_VARIAS = "copiar_ligacao", "copiar_varias"          # MET.29e
COPIAS = {COPIAR: ("Copiar ligação", "A cópia tem o detalhe da ligação escolhida e se muda à parte."),
          COPIAR_VARIAS: ("Copiar com vínculo", "As cópias são escravas da ligação escolhida, a mestre: o que muda nela vale em todas. "
                                                "O comando continua até o Esc.")}

DO_GRUPO = {**COPIAS,
            "mestre": ("Ir para a mestre", "Mostra a ligação que esta segue, para mudar todas."),
            "escolher": ("Escolher o grupo", "Escolhe as chapas da mestre e das escravas."),
            "tornar": ("Tornar mestre", "Esta passa a mandar, e as outras do grupo a segui-la."),
            "soltar": ("Soltar da mestre", "Esta fica como está e deixa de seguir a mestre."),
            "por": ("Pôr no grupo", "Clique depois na ligação que esta passa a seguir, ou em outra do grupo dela.")}


def comandos_do_grupo(ligacao, grupo, dona) -> list[str]:
    """Os de `DO_GRUPO` que valem para a ligação, no painel e no botão direito. `grupo`: o dela, se há; `dona`: a ligação do projeto de que ela é o
    detalhe calculado."""
    mestre = grupo is None or grupo.mestre.id == ligacao.id
    vale = {"mestre": not mestre, "escolher": grupo is not None, "tornar": not mestre and dona is None, "soltar": not mestre and dona is None,
            "por": dona is None}
    return [n for n in DO_GRUPO if vale.get(n, True)]


class DesenhoDaChapa(QWidget):
    """A chapa principal de frente, em escala, com os furos e o perfil atrás."""

    def __init__(self) -> None:
        super().__init__()
        self.vista = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(190)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(300, 190)

    def definir(self, vista) -> None:
        self.vista = vista
        self.setVisible(vista is not None)
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.vista is not None:
            self._desenhar(p)
        p.end()

    def _desenhar(self, p) -> None:
        v, fm = self.vista, self.fontMetrics()
        def caixa_de(pontos) -> tuple:
            xs, ys = zip(*pontos)
            return min(xs), max(xs), min(ys), max(ys)
        x0, x1, y0, y1 = caixa_de(v.contorno)
        X0, X1, Y0, Y1 = caixa_de([q for c in (v.contorno, *v.perfis) for q in c]) if v.inteira else (x0, x1, y0, y1)
        embaixo, margem = fm.height() + 14, fm.horizontalAdvance("0000") + 14
        area = QRectF(8, fm.height() + 8, self.width() - margem - 12, self.height() - embaixo - fm.height() - 12)
        k = min(area.width() / max(X1 - X0, 1.0), area.height() / max(Y1 - Y0, 1.0), 2.0)
        cx, cy, mx, my = area.center().x(), area.center().y(), (X0 + X1) / 2, (Y0 + Y1) / 2

        def t(x, y) -> QPointF:
            return QPointF(cx + (x - mx) * k, cy - (y - my) * k)
        p.setPen(QColor(CORES.texto_secundario))
        p.drawText(QPointF(8, fm.ascent() + 3), v.titulo)
        p.save()
        p.setClipRect(QRectF(0, fm.height() + 4, self.width(), self.height()))
        cor = QColor(CORES.ambar)
        p.setPen(qd._caneta(cor, 1.6))  # noqa: SLF001
        cor.setAlpha(36)
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([t(*q) for q in v.contorno]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(qd._caneta(CORES.petroleo, 1.0, Qt.PenStyle.DashLine))  # noqa: SLF001
        for c in v.perfis:
            p.drawPolygon(QPolygonF([t(*q) for q in c]))
        p.setPen(qd._caneta(CORES.texto, 1.2))  # noqa: SLF001
        for x, y, d in v.furos:
            p.drawEllipse(t(x, y), max(d * k / 2, 1.5), max(d * k / 2, 1.5))
        p.restore()
        # as duas medidas da chapa, com o fundo limpo
        a, b, folga = t(x0, Y0), t(x1, y1), 2
        ao_lado = [y for x, y in v.contorno if x > x1 - 0.5] if v.altura else (y0, y1)
        no_meio = t(x1, (min(ao_lado) + max(ao_lado)) / 2).y()
        for texto, x, y in ((formatar_numero(x1 - x0, 0), (a.x() + b.x()) / 2, a.y() + 5 + fm.height() / 2),
                            (formatar_numero(v.altura or y1 - y0, 0), None, no_meio)):
            largura = fm.horizontalAdvance(texto) + 2 * folga
            caixa = QRectF((x - largura / 2) if x is not None else b.x() + 5, y - fm.height() / 2, largura, fm.height())
            p.fillRect(caixa, QColor(CORES.fundo_vista))
            p.setPen(QColor(CORES.texto))
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)


class PainelLigacao(mc.PainelMacro):
    fonte, COMO = lgm, COMO
    AO_MUDAR = "Mude os valores e aplique. A ligação se refaz sozinha quando uma das peças muda."
    tipoEscolhido = Signal(str)                         # MET.36: na lista de «Ligar peças»
    vinculo = Signal(str)                               # MET.29e: uma chave de DO_GRUPO

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.modelo: dict = {}                          # AS.3b: o da montada à mão, que não tem campo
        self.so_do_lugar = False                        # escrava: só a posição dela se muda aqui
        self.tipos = CampoEscolha([])
        self.tipos.setToolTip("As ligações que servem às peças clicadas. A escolhida fica para as próximas peças assim.")
        self.tipos.escolhaAlterada.connect(lambda t: self.tipoEscolhido.emit(t))
        self.desenho = DesenhoDaChapa()
        self.desenho.hide()
        self.avisos = QLabel(wordWrap=True)
        self.avisos.setStyleSheet("font-weight: 600")
        self.trocar = QCheckBox("Trocar as ligações que já estão nas peças")
        self.trocar.setToolTip("A ligação que já existe no lugar passa a ser como a copiada. Desligado, ela fica como está.")
        self.trocar.toggled.connect(lambda _v: self.mudou.emit())
        self.coluna.insertWidget(1, self.tipos)
        self.coluna.insertWidget(3, self.desenho)
        self.coluna.insertWidget(4, self._faixa_do_grupo())
        self.biblioteca = FaixaBiblioteca()             # AS.3
        self.coluna.insertWidget(5, self.biblioteca)
        self.coluna.insertWidget(self.coluna.count() - 1, self.avisos)
        self.coluna.insertWidget(self.coluna.count() - 1, self.trocar)
        self.botao_chanfros = QPushButton("Levar os chanfros aos outros suportes", toolTip="Aplica este suporte e põe os mesmos chanfros nas nervuras dos outros")
        self.botao_chanfros.hide()
        self.coluna.insertWidget(self.coluna.count() - 1, self.botao_chanfros)
        self.botao_apagar.setToolTip("Apaga as chapas, os parafusos e as soldas da ligação. O perfil volta a ficar inteiro.")

    def _faixa_do_grupo(self) -> QWidget:
        """MET.29e: de quem a ligação é cópia ou quem a segue, e o que se faz com isso."""
        self.faixa = QWidget()
        grade = QGridLayout(self.faixa)
        grade.setContentsMargins(0, 2, 0, 2)
        self.texto_do_grupo = QLabel(wordWrap=True)
        grade.addWidget(self.texto_do_grupo, 0, 0, 1, 2)
        self.do_grupo: dict[str, QPushButton] = {}
        for nome, (texto, dica) in DO_GRUPO.items():
            botao = self.do_grupo[nome] = QPushButton(texto, self.faixa, toolTip=dica)
            botao.clicked.connect(lambda _=False, n=nome: self.vinculo.emit(n))
        return self.faixa

    def abrir(self, tipo: str, conjunto=None) -> None:
        super().abrir(tipo, conjunto)
        if conjunto is not None and tipo == lgm.MONTADA:
            self.como.setText("O detalhe se troca pela biblioteca. A ligação se refaz sozinha quando uma das peças muda.")
        self.como.show()
        self.rolagem.show()
        self.botao_aplicar.show()
        self.botao_soltar.hide()                        # solta, a chapa ficaria com o perfil inteiro por cima
        self.mostrar_feito(None)
        self.faixa.setVisible(conjunto is not None)
        self.trocar.hide()
        self.biblioteca.hide()                          # quem abre diz se há biblioteca
        self.tipos.hide()
        self.botao_padrao.show()
        self._travar(False)

    def valores(self) -> dict:
        return {**super().valores(), **({lgm.MODELO: self.modelo} if self.tipo == lgm.MONTADA else {})}

    def _escrever(self, valores: dict) -> None:
        self.modelo = valores.get(lgm.MODELO) or {}
        super()._escrever(valores)

    def _so_o_lugar_se_muda(self) -> bool:
        """Se a ligação tem, na peça, um lugar que se escolhe."""
        return not lgi.DO_LUGAR.isdisjoint(lgm.valendo(self.tipo, self.valores()))

    def mostrar_tipos(self, tipos, atual: str, titulo: str) -> None:
        """MET.36: em «Ligar peças», as ligações que servem às peças clicadas; sem nenhuma, só o que clicar."""
        self.titulo.setText(titulo)
        self.tipos.trocar_opcoes([(t, t) for t in tipos], atual if atual in tipos else None)
        self.tipos.setVisible(bool(tipos))
        self.como.setText(lgr.DICA if not tipos else self.COMO[atual])
        self.como.setVisible(not tipos)
        self.botao_padrao.setVisible(bool(tipos))
        self.rolagem.setVisible(bool(tipos))

    def _travar(self, so_do_lugar: bool) -> None:
        self.so_do_lugar = so_do_lugar
        for chave, campo in self.campos.items():
            campo.setEnabled(not so_do_lugar or chave in lgi.DO_LUGAR)

    def mostrar_grupo(self, ligacao, grupo, dona, calculo: str = "") -> None:
        """`grupo` e `dona`: como em `comandos_do_grupo`. `calculo`: o `texto_do_calculo`, quando há `dona`."""
        mestre = grupo is None or grupo.mestre.id == ligacao.id
        if grupo is None:
            texto = calculo
        elif mestre:
            texto = f"Mestre de {_lista(grupo.escravas)}. O que mudar aqui vale em todas."
            if calculo:
                texto += f" {calculo}"
        else:
            texto = f"Segue {grupo.mestre.nome}: os valores se mudam nela" + (", menos a posição" if self._so_o_lugar_se_muda() else "") + "."
            if calculo:
                texto += f" {calculo} Para mudar só este nó, separe-o em «Ligações do projeto»."
            else:
                texto += " O resultado do cálculo da mestre não vale para esta."
        self.texto_do_grupo.setText(texto)
        self.texto_do_grupo.setVisible(bool(texto))
        valem = comandos_do_grupo(ligacao, grupo, dona)
        for nome, botao in self.do_grupo.items():
            botao.setVisible(nome in valem)
        for k, botao in enumerate(b for b in self.do_grupo.values() if not b.isHidden()):
            self.faixa.layout().addWidget(botao, 1 + k // 2, k % 2)
        self._travar(not mestre)
        if not mestre:
            self.como.setText("A ligação se refaz sozinha quando a mestre ou uma das peças muda.")
        self.botao_aplicar.setVisible(mestre or self._so_o_lugar_se_muda())

    def abrir_copia(self, modelo, seguir: bool) -> None:
        """Os valores de `modelo`, para criar as cópias dele."""
        self.abrir(modelo.tipo, modelo)
        self.faixa.hide()
        self.botao_padrao.hide()
        self.trocar.show()
        self.titulo.setText(f"{COPIAS[COPIAR_VARIAS if seguir else COPIAR][0]}: {modelo.nome}")
        self.como.setText(self.COMO[modelo.tipo] + " " + COPIAS[COPIAR_VARIAS if seguir else COPIAR][1])
        self.botao_aplicar.setText("Criar")
        self.botao_apagar.hide()
        self._travar(seguir)

    def escrever(self, valores: dict) -> None:
        """Outros valores nos campos, sem contar como mudança do usuário (AS.3)."""
        self._calado = True
        self._escrever({**lgm.padroes(self.tipo), **valores})
        self._calado = False
        self._mostrar_os_que_valem()

    def _campo(self, p) -> QWidget:
        campo = super()._campo(p)
        if isinstance(campo, (QSpinBox, QLineEdit)):
            campo.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if p.automatico and isinstance(campo, QSpinBox):
            campo.setSpecialValueText("auto")
        return campo

    def mostrar_feito(self, feito) -> None:
        """O desenho, os avisos e, nos campos vazios, o valor que a macro adotou."""
        auto = feito.auto if feito is not None else {}
        for p in lgm.PARAMETROS[self.tipo]:
            if not p.automatico:
                continue
            campo, valor = self.campos[p.chave], auto.get(p.chave)
            if isinstance(campo, QSpinBox):
                campo.setSpecialValueText(f"auto: {valor}" if valor else "auto")
            elif isinstance(campo, QLineEdit):
                campo.setPlaceholderText(f"auto: {valor}" if valor else "auto")
            elif isinstance(campo, CampoNumerico):
                campo.editor.setPlaceholderText(f"auto: {formatar_numero(valor, 0 if abs(valor - round(valor)) < 0.05 else 1)}" if valor is not None else "auto")
        self.botao_chanfros.setVisible(feito is not None and self.tipo in lgm.SUPORTES and not self.botao_apagar.isHidden()
                                       and self.valores()["nervura"] in lgm.NERVURAS)
        self.desenho.definir(feito.vista if feito is not None else None)
        self.avisos.setText("\n".join(feito.avisos) if feito is not None else "")
        self.avisos.setVisible(bool(self.avisos.text()))


def _linhas(c) -> list[tuple]:
    """As da peça na prévia: o contorno da chapa ou, no pedaço de cantoneira, as duas pontas e as arestas entre elas."""
    seguinte = [*c.contorno[1:], c.contorno[0]]
    if not c.perfil:
        return [(c.ponto(*a), c.ponto(*b)) for a, b in zip(c.contorno, seguinte)]
    pontas, anterior = (-c.espessura / 2000, c.espessura / 2000), [c.contorno[-1], *c.contorno[:-1]]
    vira = lambda a, p, b: abs(math.remainder(math.atan2(b[1] - p[1], b[0] - p[0]) - math.atan2(p[1] - a[1], p[0] - a[0]), math.tau)) > 0.75  # noqa: E731 — não o raio
    return [(c.ponto(*a, z), c.ponto(*b, z)) for z in pontas for a, b in zip(c.contorno, seguinte)] + \
           [tuple(c.ponto(*p, z) for z in pontas) for a, p, b in zip(anterior, c.contorno, seguinte) if vira(a, p, b)]


class ModoLigacoes(UsoDaBiblioteca):
    """A parte da janela da vista de trabalho que cria e muda as ligações, no plano e no 3D."""

    def _acoes_das_ligacoes(self, grupo) -> None:
        self.acoes[lgr.LIGAR] = acao_da_fita(self, lgr.TEXTO, "ligar_pecas", lgr.DICA, lambda: self.usar(lgr.LIGAR), grupo)      # MET.36
        for tipo in lgm.TIPOS:
            if tipo in lgm.SO_CORTAM:                       # MET.34: criadas com as do ajuste
                continue
            self.acoes[tipo] = acao_da_fita(self, CURTOS.get(tipo, tipo), DESENHOS[tipo], f"{tipo}. {COMO[tipo]}", lambda t=tipo: self.usar(t), grupo)
        for nome, texto, desenho, dica, funcao in (
                ("categorias", "Ligações por categoria", "ligacoes_categoria", "As figuras de todas as ligações, no painel à esquerda.", self.abrir_categorias),      # MET.38
                # MET.29
                ("ligacoes_projeto", "Ligações do projeto", "ligacoes_projeto", "Os nós, os grupos sugeridos pelos esforços e o dimensionamento.",
                 lambda: self.ligacoes_do_projeto.abrir_lista()),
                ("importar_ligacoes", "Importar ligações", "importar_ligacoes", "Traz para o 3D as ligações, os suportes das terças e as cantoneiras dos vãos da cobertura que atendem.",
                 self.importar_ligacoes),
                ("biblioteca_ligacoes", "Biblioteca", "biblioteca_ligacoes", "Os detalhes de ligação do escritório, para qualquer obra.",          # AS.3
                 lambda: self.ligacoes_do_projeto.biblioteca.abrir())):
            self.acoes[nome] = acao_da_fita(self, texto, desenho, dica, funcao)

    def _acoes_das_copias(self, grupo) -> None:
        """MET.29e."""
        for nome, (texto, dica) in COPIAS.items():
            self.acoes[nome] = acao_da_fita(self, texto, nome, dica, lambda n=nome: self.copiar_ligacao(n == COPIAR_VARIAS), grupo)

    def importar_ligacoes(self) -> bool:
        feito = self.ligacoes_do_projeto.importar()
        self.avisar(self.recusa())                          # a janela principal diz o que entrou e o que ficou de fora
        return feito

    def _montar_painel_da_ligacao(self) -> None:
        self.painel_ligacao = PainelLigacao()
        self.painel_ligacao.mudou.connect(self._painel_mudou)
        self._montar_faixa_da_biblioteca()
        self.painel_ligacao.aplicar.connect(self.aplicar_ligacao)
        self.painel_ligacao.apagar.connect(self.apagar_ligacao)
        self.painel_ligacao.botao_chanfros.clicked.connect(self.levar_chanfros)
        self.painel_ligacao.vinculo.connect(self._do_grupo)
        self.painel_ligacao.guardarPadrao.connect(self.salvar_padrao)            # MET.38c
        self.copia: tuple[str, bool] | None = None          # MET.29e: a ligação que se copia e se as cópias a seguem
        self.vai_ao_grupo = ""                               # MET.29f: a ligação que espera o clique na que vai seguir
        self.painel_ligacao.fechar.connect(lambda: (self.usar(qd.SELECIONAR), self._peca_clicada("", False)))
        self.painel_ligacao.hide()
        self._montar_ligar()                                # MET.36
        self._montar_alcas()
        self._montar_enrijecer()                            # MET.36b

    # --- a ferramenta -------------------------------------------------------------------------------------------------
    def _usar_ligacao(self, tipo: str, ligando: bool = False, modelo=None) -> None:
        """`modelo`: o da biblioteca por categoria (MET.38)."""
        self.macro, self.tipo_da_macro = None, ""
        self.painel.hide()
        self.painel_pecas.hide()
        self.quadro.definir_ferramenta(qd.LIGACAO)
        self.quadro.marcados = []
        self.tipo_da_ligacao = tipo
        self.quadro_3d.nos_escolhidos = []
        self.ligando, self.ordem, self.quadro.ordem, self.quadro.ultimo_clique = ligando, [], [], None
        self.modelo = modelo
        self.ultima_ligacao = lgr.LIGAR if ligando else modelo.id if modelo is not None else tipo
        self.acoes[lgr.LIGAR if ligando else tipo].setChecked(True)
        self.rotulo_instrucao.setText(INSTRUCAO)
        self.painel_ligacao.abrir(tipo)
        if modelo is not None:
            self.painel_ligacao.mostrar_modelo(modelo)
        self._comecar_na_biblioteca()
        if modelo is not None:                              # a figura escolhida manda; o detalhe do escritório fica na lista
            self.detalhe_sozinho = False
        self.painel_ligacao.show()
        self.definir_selecao(self._que_ligam(self.selecao))
        self._mostrar_ou_nao_propriedades()
        self._por_na_ordem()
        self._escolher_o_tipo()
        self._atualizar_ligacao()
        self.quadro.setFocus()                              # o Enter é da ligação, não do botão clicado

    def copiar_ligacao(self, seguir: bool = False) -> bool:
        """MET.29e: as peças escolhidas daqui em diante recebem a ligação que está no painel."""
        modelo = self.ligacao
        if modelo is None:
            self.usar(qd.SELECIONAR)
            self.avisar("Clique numa chapa da ligação a copiar e repita o comando.")
            return False
        if seguir:
            modelo = lgi.mestre_de(self.edificio, modelo.id) or modelo
        self.selecao = frozenset()
        ultima = self.ultima_ligacao
        self.usar(modelo.tipo)
        self.ultima_ligacao = ultima
        self.copia = (modelo.id, seguir)
        self.acoes[COPIAR_VARIAS if seguir else COPIAR].setChecked(True)
        self.painel_ligacao.abrir_copia(modelo, seguir)
        self._atualizar_ligacao()
        return True

    def _modelo_da_copia(self):
        return next((x for x in self.edificio.ligacoes_metalicas if x.id == self.copia[0]), None)

    def _do_grupo(self, comando: str) -> None:
        """Os botões da faixa do painel."""
        if comando in COPIAS:
            self.copiar_ligacao(comando == COPIAR_VARIAS)
            return
        if comando == "por":
            self.vai_ao_grupo = self.ligacao.id
            self.avisar(f"Clique na ligação que {self.ligacao.nome} passa a seguir. Esc desiste.")
            return
        x, grupo = self.ligacao, lgi.grupo_de(self.edificio, self.ligacao.id)
        if grupo is None:
            return
        if comando == "mestre":
            self._mostrar_ligacao(grupo.mestre, escolher=True)
        elif comando == "escolher":
            chapas = {c.id for c in self.edificio.chapas_metalicas}
            self.definir_selecao([i for q in grupo.todas for i in q.criadas.values() if i in chapas])
            self.elementoClicado.emit("", True)
        else:
            try:
                self._executar_e_avisar((lgi.tornar_mestre if comando == "tornar" else lgi.soltar)(self.edificio, x.id))
            except cm.ComandoRecusado as recusa:
                self.avisar(f"Não feito: {recusa}.")
            self._mostrar_ligacao(next((q for q in self.edificio.ligacoes_metalicas if q.id == x.id), None))

    def _por_no_grupo(self, ident: str) -> None:
        """O clique depois de «Pôr no grupo»; fora de uma ligação, o comando espera outro clique, e o Esc ou o vazio desiste."""
        x = next((q for q in self.edificio.ligacoes_metalicas if q.id == self.vai_ao_grupo), None)
        alvo = lgm.da_peca(self.edificio, ident) if ident else None
        if x is not None and ident and alvo is None:
            self.avisar(f"Clique numa chapa da ligação que {x.nome} passa a seguir. Esc desiste.")
            return
        self.vai_ao_grupo = ""
        if x is None or alvo is None:
            self.avisar("Nada mudou.")
            return
        try:
            feito = self._executar_e_avisar(lgi.por_no_grupo(self.edificio, x.id, alvo.id))
        except (cm.ComandoRecusado, lgm.LigacaoInvalida) as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return
        self.recarregar()
        x = next((q for q in self.edificio.ligacoes_metalicas if q.id == x.id), None)
        self._mostrar_ligacao(x, escolher=True)
        if feito is not False and x is not None and (mestre := lgi.mestre_de(self.edificio, x.id)) is not None:
            self.avisar(f"{x.nome} segue {mestre.nome}.")

    def menu_da_ligacao(self, menu, ident: str) -> None:
        """MET.29f: no botão direito de uma chapa, os mesmos comandos da faixa do painel."""
        x = lgm.da_peca(self.edificio, ident)
        if x is None:
            return
        sub = menu.addMenu(f"Ligação {x.nome}")
        sub.setObjectName("menuLigacao")
        sub.setToolTipsVisible(True)
        for nome in comandos_do_grupo(x, lgi.grupo_de(self.edificio, x.id), lgi.donas(self.edificio).get(x.id)):
            texto, dica = DO_GRUPO[nome]
            acao = sub.addAction(icone(nome), texto) if nome in COPIAS else sub.addAction(texto)
            acao.setObjectName(nome)
            acao.setToolTip(dica)
            acao.triggered.connect(lambda _=False, n=nome, i=x.id: self._do_menu(i, n))

    def _do_menu(self, ident: str, comando: str) -> None:
        self.usar(qd.SELECIONAR)
        self._mostrar_ligacao(next((x for x in self.edificio.ligacoes_metalicas if x.id == ident), None), escolher=True)
        if self.ligacao is not None:
            self._do_grupo(comando)

    def _largar_ligacao(self) -> None:
        self.vai_ao_grupo = ""
        self._guardar_usados()
        if self.tipo_da_ligacao or self.ligacao is not None:
            self.quadro_plano.previa = self.quadro_3d.previa = self.posicao.previa = []
            self.quadro.update()
        self.ligacao, self.tipo_da_ligacao, self.copia = None, "", None
        self.ligando, self.ordem, self.chave_editada, self.solda_escolhida = False, [], "", None
        if self.modelo is not None:
            self.modelo, self.recusado = None, ""
            self.categorias.marcar("")
        self.rotulo_instrucao.setStyleSheet("")
        self.lugar, self._retas = None, {}
        self._pedir_choques(None, None)
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.ordem = []
            quadro.editor.definir(None)
            quadro.editor.choques, quadro.editor.fantasma = [], None
        self.painel_ligacao.hide()

    def _guardar_usados(self) -> None:
        """Os últimos valores de cada macro, para a próxima. Os de um padrão do usuário são só dele (MET.38c)."""
        if self.tipo_da_ligacao and self.copia is None and not (self.modelo is not None and self.modelo.do_usuario):
            self.painel_ligacao.guardados[self.tipo_da_ligacao] = self._valores_a_guardar()

    def _que_ligam(self, ids) -> set[str]:
        todas = ps.pecas(self.edificio)
        return {i for i in ids if i in todas and todas[i][0] != ps.CHAPA}

    def _pecas_da_ligacao(self, ids, somando: bool) -> None:
        """O clique põe e tira; a janela do 3D só põe quando traz alguma nova."""
        novas = self._que_ligam(ids)
        if self.tipo_da_ligacao == lgm.NA_PONTA and self.copia is None and len(novas) == 1 and len(ids) == 1:
            self._ponta_a_recortar(next(iter(novas)))
            return
        if ids and not novas:
            self.avisar("Escolha perfis: pilares, vigas ou barras.")
            return
        if ids and self.lugar is not None:                  # MET.36b: a posição clicada era só da primeira
            self._levar_posicao(None)
            self.lugar = None
        if ids:
            self.definir_selecao(self.selecao - novas if novas <= self.selecao else self.selecao | novas)
            feita = next((x for x in self.edificio.ligacoes_metalicas if x.tipo == self.tipo_da_ligacao == lgm.ENCONTRO and set(x.pecas) == self.selecao), None)
            if feita is not None:                           # MET.34: o corte não tem chapa em que clicar; escolher as duas peças o abre
                self.usar(qd.SELECIONAR)
                self._mostrar_ligacao(feita)
                self.avisar(f"{feita.nome}: estas peças já têm o corte. Mude os valores ou apague.")
                return
        self._por_na_ordem()
        self._escolher_o_tipo()
        self._atualizar_ligacao()

    def _ponta_a_recortar(self, ident: str) -> None:
        """MET.42: o clique diz a peça e a ponta; a que já tem recorte ali se abre para mudar."""
        ponta = (lgm.NO_INICIO, lgm.NO_FIM)[min(1, self._lado_clicado(ident))]
        valores = self.painel_ligacao.valores()
        servem = (ponta, lgm.NAS_DUAS_PONTAS) if valores["ponta"] != lgm.NAS_DUAS_PONTAS else (lgm.NO_INICIO, lgm.NO_FIM, lgm.NAS_DUAS_PONTAS)
        feita = next((x for x in self.edificio.ligacoes_metalicas if x.tipo == lgm.NA_PONTA and x.pecas == [ident] and x.parametros.get("ponta") in servem), None)
        if feita is not None:
            self.usar(qd.SELECIONAR)
            self._mostrar_ligacao(feita)
            self.avisar(f"{feita.nome}: esta ponta já tem o recorte. Mude os valores ou apague.")
            return
        if valores["ponta"] != lgm.NAS_DUAS_PONTAS:
            self.painel_ligacao.levar({**valores, "ponta": ponta})
        self.definir_selecao({ident})
        self.quadro.ordem = []
        self._por_na_ordem()
        self._atualizar_ligacao()

    def _novas(self) -> list:
        from estructo.aplicacoes.ligar_pecas import candidatas
        self._por_na_ordem()
        self.novas = self._com_a_biblioteca(candidatas(self.edificio, self.tipo_da_ligacao, self.ordem, self.painel_ligacao.valores()))
        return self.novas

    def _diferenca_da_ligacao(self, no_maximo: int | None = None):
        """(diferença, avisos das que não couberam, quantas ao todo); `ComandoRecusado` com o motivo."""
        if not self.painel_ligacao.valido():
            raise cm.ComandoRecusado("corrija os valores marcados")
        if self.ligacao is not None:
            return lgm.lancar(self.edificio, replace(self.ligacao, parametros=self.painel_ligacao.valores())), [], 1
        if self.copia is not None:
            return self._diferenca_da_copia(no_maximo)
        novas = self._novas()
        if self._falta():
            raise cm.ComandoRecusado("")
        if not novas:
            if self.tipo_da_ligacao == lgm.ENCONTRO and len(self.selecao) > 1:
                raise cm.ComandoRecusado("nenhuma ponta chega perto da outra peça, ou o corte já existe. Leve a ponta até lá com «Estender»")
            raise cm.ComandoRecusado(self._porque_nao())
        fora: list[str] = []
        return lgm.lancar(self.edificio, novas[:no_maximo], puladas=fora), fora, len(novas)

    def _diferenca_da_copia(self, no_maximo: int | None):
        modelo = self._modelo_da_copia()
        if modelo is None:
            raise cm.ComandoRecusado("a ligação copiada foi apagada")
        if not self.selecao:
            raise cm.ComandoRecusado("")
        novas, fora = lgi.copias(self.edificio, modelo, sorted(self.selecao), self.copia[1], self.painel_ligacao.trocar.isChecked(),
                                 self.painel_ligacao.valores())
        if not novas:
            raise cm.ComandoRecusado(fora[0] if fora else lgi.SEM_LUGAR)
        dif = lgm.lancar(self.edificio, novas[:no_maximo], lgi.descricao(modelo, len(novas)), puladas=fora)
        return dif, fora, len(novas)

    def _atualizar_ligacao(self) -> None:
        """O desenho, a prévia no edifício e a conta do que o painel vai criar."""
        if not self.tipo_da_ligacao and self.ligacao is None:
            return
        from estructo.geometria.ligacoes_metalicas import gerar, muitas
        from estructo.geometria.no_do_banzo_u import com_elas, de_costas
        painel, previa, feito, pode, texto = self.painel_ligacao, [], None, False, ""
        try:
            with muitas(self.edificio, len(self.selecao)):
                self._seguir_a_biblioteca()
                dif, fora, todas = self._diferenca_da_ligacao(NA_PREVIA)
            prontas = [e.objeto if e.objeto is not None else e.depois for e in (*dif.criados, *dif.alterados)]
            ligacoes = [o for o in prontas if isinstance(o, lgm.LigacaoMetalica)] or [self.ligacao]
            feito = gerar(com_elas(self.edificio, de_costas(self.edificio, ligacoes[:1])), copy.deepcopy(ligacoes[0]))
            pode = bool(dif.criados or dif.alterados or dif.apagados) and not dif.sem_mudanca
            if pode:
                previa = [linha for x in prontas if isinstance(x, ps.ChapaMetalica) for c in (x, x.outra_aba) if c is not None for linha in _linhas(c)]
                for x in ligacoes if ligacoes[0].tipo in lgm.SO_CORTAM else ():       # MET.34: sem chapa, a prévia é o corte
                    previa += gerar(self.edificio, copy.deepcopy(x)).linhas
            texto = _resumo(feito) if todas == 1 else f"{todas} encontros a cortar." if ligacoes[0].tipo == lgm.ENCONTRO else \
                f"{todas} perfis a recortar." if ligacoes[0].tipo in (lgm.NA_PONTA, lgm.ABERTURA) else \
                f"{todas} ligações. A primeira tem {_resumo(feito)}"
            if self.ligacao is not None and len(ligacoes) > 1:                      # MET.29e: a mestre leva as escravas
                texto += f" {'Muda' if len(ligacoes) == 2 else 'Mudam'} junto {_lista(ligacoes[1:])}."
                if sem := [x for x in ligacoes[1:] if x.problema]:
                    texto += f" Sem chapas com estes valores: {_lista(sem)}, porque {sem[0].problema}."
            texto += self._quantas_da_biblioteca(todas)
            if fora:
                texto += f" {len(fora)} não couberam: {fora[0]}."
        except cm.ComandoRecusado as recusa:
            texto = str(recusa)[:1].upper() + str(recusa)[1:] + "." if str(recusa) else ""
        except lgm.LigacaoInvalida as erro:
            texto = f"{erro}."
        if self.ligacao is not None and self.ligacao.problema and feito is None:
            texto = f"{'Não cabe' if self.ligacao.tipo in lgm.SO_CORTAM else 'Sem chapas'} agora: {self.ligacao.problema}."
        self._pedir_choques(ligacoes[0] if feito is not None else None, feito)            # MET.36b
        painel.mostrar_feito(feito)
        painel.resumo.setText(texto)
        painel.botao_aplicar.setEnabled(pode)
        painel.biblioteca.pode_guardar(self.ligacao is not None and feito is not None and not pode)
        if self.tipo_da_ligacao:
            self._dizer_o_passo(self.novas if feito is not None else [])
        else:
            self._mostrar_alcas()
        self.quadro.previa = self.posicao.previa = previa
        self.quadro.update()
        self.posicao.update()

    def _mostrar_ao_vivo(self, feito) -> None:
        """MET.36: a ligação enquanto a alça anda."""
        self.painel_ligacao.mostrar_feito(feito)
        self.painel_ligacao.resumo.setText(_resumo(feito))

    # --- criar, mudar e apagar ----------------------------------------------------------------------------------------
    def aplicar_ligacao(self) -> bool:
        try:
            dif, fora, _todas = self._diferenca_da_ligacao()
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}." if str(recusa) else "Escolha as peças antes.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        criando = self.ligacao is None
        ids = [e.id for e in dif.criados if e.tipo == "LigacaoMetalica"] if criando else [self.ligacao.id]
        if self.copia is not None:                          # com a trocada, que já existia
            ids += [e.id for e in dif.alterados if e.tipo == "LigacaoMetalica"]
            if self.copia[1]:
                self._continuar_copiando(ids, fora)
                return True
            self.usar(qd.SELECIONAR)
        elif criando:
            self.usar(qd.SELECIONAR)                        # criada, fica escolhida para ajustar
        self.recarregar()
        feitas = [x for x in self.edificio.ligacoes_metalicas if x.id in ids]
        if criando and len(feitas) > 1:
            self.avisar(f"{len(feitas)} ligações criadas." + (f" {len(fora)} não couberam: {fora[0]}." if fora else ""))
        elif feitas:
            self._mostrar_ligacao(feitas[0], escolher=criando)
            self.avisar(f"{feitas[0].nome} {'criada' if criando else 'refeita'}.")
        return True

    def _continuar_copiando(self, ids, fora) -> None:
        """Criadas as escravas, o comando espera as próximas peças."""
        self.definir_selecao(())
        self.recarregar()
        self._atualizar_ligacao()
        nome = self._modelo_da_copia().nome
        self.avisar(f"{_conta(len(ids), 'escrava', 'escravas')} de {nome}. Escolha outras peças, ou Esc para sair."
                    + (f" {len(fora)} não couberam: {fora[0]}." if fora else ""))

    def _mostrar_ligacao(self, ligacao, escolher: bool = False) -> None:
        if ligacao is None and self.ligacao is None:
            return
        self.ligacao, self._soldas_da_ligacao = ligacao, None
        self.painel_ligacao.setVisible(ligacao is not None)
        if ligacao is not None:
            self._parametros_vistos = dict(ligacao.parametros)
            self.painel_ligacao.abrir(ligacao.tipo, ligacao)
            self._comecar_na_biblioteca()
            self._mostrar_grupo()
            if escolher:
                chapas = {c.id for c in self.edificio.chapas_metalicas}
                self.definir_selecao([i for i in ligacao.criadas.values() if i in chapas][:1] or ligacao.pecas)
                self.chave_editada = al.chave_da_peca(ligacao, next(iter(self.selecao), ""))
                self.elementoClicado.emit("", True)
            self._atualizar_ligacao()
        else:
            self.quadro.previa = self.posicao.previa = []
            self._pedir_choques(None, None)
            self._mostrar_alcas()
            self.rotulo_instrucao.setText(self._instrucao_de_escolher())
            self.quadro.update()
        self._mostrar_ou_nao_propriedades()

    def _mostrar_grupo(self) -> None:
        x = self.ligacao
        dona = lgi.donas(self.edificio).get(x.id)
        calculo = texto_do_calculo(self.edificio, x, dona) if dona is not None else ""
        self.painel_ligacao.mostrar_grupo(x, lgi.grupo_de(self.edificio, x.id), dona, calculo)

    def _reler_ligacao(self) -> None:
        """Desfeita, refeita ou mudada noutra tela."""
        self._esquecer_caixas()
        if self.copia is not None and self._modelo_da_copia() is None:
            self.usar(qd.SELECIONAR)
            self.avisar("A ligação que estava sendo copiada não existe mais.")
        elif self.tipo_da_ligacao:
            self._atualizar_ligacao()
        elif self.ligacao is None:
            if self.solda_escolhida is not None:            # MET.36b: a solda feita à mão
                self._mostrar_alcas()
        else:
            atual = next((x for x in self.edificio.ligacoes_metalicas if x.id == self.ligacao.id), None)
            if atual is None or atual.parametros != self._parametros_vistos or atual.tipo != self.ligacao.tipo:
                self._mostrar_ligacao(atual)
            else:
                self.ligacao, self._soldas_da_ligacao = atual, None
                self._mostrar_grupo()
                self._atualizar_ligacao()

    def levar_chanfros(self) -> bool:
        """Os chanfros do painel nas nervuras de todos os suportes de terça, num passo só."""
        v = self.painel_ligacao.valores()
        novos = {k: v[k] for k in ("chanfro_x", "chanfro_y", "canto")}
        fora: list[str] = []
        try:
            if not self.painel_ligacao.valido():
                raise cm.ComandoRecusado("corrija os valores marcados")
            outros = [replace(x, parametros={**x.parametros, **novos}) for x in self.edificio.ligacoes_metalicas
                      if x.id != self.ligacao.id and x.tipo == self.ligacao.tipo and x.parametros.get("nervura") in lgm.NERVURAS
                      and {k: x.parametros.get(k, p) for k, p in SEM_CHANFRO.items()} != novos]
            dif = lgm.lancar(self.edificio, [replace(self.ligacao, parametros=v), *outros], "Chanfrar as nervuras dos suportes", puladas=fora)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.recarregar()
        self._mostrar_ligacao(next(x for x in self.edificio.ligacoes_metalicas if x.id == self.ligacao.id))
        n = len(outros) - len(fora)
        self.avisar(("Os outros suportes já tinham estes chanfros." if not outros else "Suporte refeito." if not n else f"Chanfros levados a {n} suporte{'s' if n != 1 else ''}.")
                    + (f" {len(fora)} não couberam: {fora[0]}." if fora else ""))
        return True

    def apagar_ligacao(self) -> None:
        if self.ligacao is not None and self.executor(cm.apagar(self.edificio, [self.ligacao.id])):
            self.avisar(f"{self.ligacao.nome} apagada.")
            self._mostrar_ligacao(None)
            self.recarregar()


def texto_do_calculo(edificio, ligacao, dona) -> str:
    """Se a ligação do 3D ainda é o detalhe calculado da ligação do projeto `dona`: mudada no desenho, o resultado não vale mais para ela (MET.36)."""
    lugar = next(q for q in dona.lugares if q.macro == ligacao.id)
    if il.no_3d(edificio, dona, lugar):
        return f"É o detalhe calculado de {dona.nome}. Mudado aqui, o cálculo deixa de valer."
    return f"Diferente do calculado em {dona.nome}: o cálculo não vale para este detalhe. Calcule-o em «Ligações do projeto», ou importe de novo o calculado."


def _resumo(feito) -> str:
    if feito.linhas and not feito.chapas:                   # MET.34
        if feito.vazios:                                 # MET.42d
            return _conta(len(feito.vazios), "abertura na alma", "aberturas na alma") + "."
        return _conta(len({i for i, *_ in (*feito.cortes, *feito.recortes)}), "peça cortada", "peças cortadas") + "."
    n = sum(len(g.lugares) for g in feito.parafusos.values())
    chumbador = any(g.chumbador for g in feito.parafusos.values())
    cantoneiras = sum(1 for c in feito.chapas.values() if c.perfil)
    partes = [_conta(cantoneiras, "cantoneira", "cantoneiras")] if cantoneiras else []
    if len(feito.chapas) > cantoneiras or not cantoneiras:
        partes.append(_conta(len(feito.chapas) - cantoneiras, "chapa", "chapas"))
    if n:
        partes.append(_conta(n, "chumbador", "chumbadores") if chumbador else _conta(n, "parafuso", "parafusos"))
    if feito.soldas:
        partes.append(_conta(len(feito.soldas), "solda", "soldas"))
    texto = ", ".join(partes[:-1]) + f" e {partes[-1]}" if len(partes) > 1 else partes[0]
    return texto + ("." if feito.soldas else ", sem solda.")


def _lista(ligacoes) -> str:
    """«CT2, CT3 e mais 4»."""
    nomes = [x.nome for x in ligacoes]
    if len(nomes) > 4:
        return f"{', '.join(nomes[:3])} e mais {len(nomes) - 3}"
    return " e ".join(q for q in (", ".join(nomes[:-1]), nomes[-1]) if q)


def _conta(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"
