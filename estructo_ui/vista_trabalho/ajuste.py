"""Ajuste dos perfis e chapas na vista de trabalho (MET.34, pedido do Eng. Rodrigo de 25/12/2026, «como no Advance Steel»): estender, SCU,
enrijecer no SCU, copiar, copiar com ajuste, espelhar e girar (MET.34b).

Cada ferramenta pede uma sequência de papéis (as peças, o limite, os destinos, os pontos). O painel mostra o que cada papel já tem; clicar nele
volta a escolher. As contas são de `modelo.ajuste_de_pecas`.
"""
from __future__ import annotations

import copy
import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QToolBar, QToolButton,
                               QVBoxLayout, QWidget)

from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.pecas import espessuras

ESTENDER, SCU, ENRIJECER, COPIAR, COM_AJUSTE, ESPELHAR = "aj_estender", "aj_scu", "aj_enrijecer", "aj_copiar", "aj_com_ajuste", "aj_espelhar"
GIRAR = "aj_girar"
CORTAR = "aj_cortar"                                         # MET.42
DIVIDIR, UNIR = "aj_dividir", "aj_unir"                      # MET.42c
FERRAMENTAS = (ESTENDER, DIVIDIR, UNIR, SCU, CORTAR, ENRIJECER, COPIAR, COM_AJUSTE, ESPELHAR, GIRAR)
TITULOS = {ESTENDER: "Estender", SCU: "SCU", ENRIJECER: "Enrijecedor no SCU", COPIAR: "Copiar", COM_AJUSTE: "Copiar com ajuste", ESPELHAR: "Espelhar",
           GIRAR: "Girar", CORTAR: "Cortar no SCU", DIVIDIR: "Dividir perfil", UNIR: "Unir perfis"}
DESENHOS = {ESTENDER: "ajuste_estender", SCU: "ajuste_scu", ENRIJECER: "ajuste_enrijecedor", COPIAR: "copiar", COM_AJUSTE: "ajuste_copia",
            ESPELHAR: "espelhar", GIRAR: "ajuste_girar", CORTAR: "ajuste_cortar", DIVIDIR: "perfil_dividir", UNIR: "perfil_unir"}
DICAS = {DIVIDIR: "Divide a viga ou a barra no lugar clicado, em partes iguais, onde ela cruza outra peça ou no plano do SCU. A ligação e a solda ficam no "
                  "pedaço em que estão.",
         UNIR: "Junta numa só as vigas ou as barras que se encontram pela ponta, na mesma reta. As ligações continuam; a emenda entre elas sai.",
         ESTENDER: "Leva a ponta do perfil ou o lado da chapa até outra peça, até o plano do SCU ou por uma distância. O que passa é aparado.",
         SCU: "O sistema de coordenadas do usuário: origem, X, Y e Z. O enrijecedor, o limite e o espelho usam o plano dele.",
         CORTAR: "Corta os perfis no plano XY do SCU, também inclinado. Sai o lado mais curto, e a barra que acaba antes cresce até o plano.",
         ENRIJECER: "Enrijecedores no plano XY do SCU em cada perfil que ele atravessa, também inclinados.",
         COPIAR: "Cópias a uma distância ou por dois pontos, com as chapas, os parafusos, as soldas e as ligações das peças.",
         COM_AJUSTE: "Copia as chapas e os parafusos de um perfil para outros, ajustados à seção e ao comprimento de cada um.",
         ESPELHAR: "Espelha as peças e o que está ligado nelas, por dois pontos ou por um plano do SCU.",
         GIRAR: "Gira as peças ou faz cópias em volta de um eixo, em planta ou em pé, com o que está ligado nelas."}
PECAS, LIMITE, REFERENCIA, DESTINOS, PONTOS, LUGAR = "pecas", "limite", "referencia", "destinos", "pontos", "lugar"
NOMES = {PECAS: "Peças", LIMITE: "Limite", REFERENCIA: "Perfil de referência", DESTINOS: "Perfis de destino", PONTOS: "Pontos"}
COMO = {(ESTENDER, LIMITE): "Clique na peça que é o limite.",
        (ESTENDER, PECAS): "Clique em cada peça, perto da ponta ou do lado que vai andar. Uma janela no 3D pega várias.",
        (SCU, PONTOS): "Marque a origem, um ponto em X e um ponto do lado de Y.", (SCU, LUGAR): "Clique no perfil, no lugar em que o SCU o atravessa.",
        (DIVIDIR, PECAS): "Clique no perfil, no lugar do corte.", (DIVIDIR, LIMITE): "Clique na peça em que os perfis se dividem.",
        (UNIR, PECAS): "Clique nos perfis que se encontram pela ponta.",
        (CORTAR, PECAS): "Clique nos perfis para pôr e tirar, e em Cortar.",
        (ENRIJECER, PECAS): "Clique nos perfis para pôr e tirar, e em Criar.",
        (COPIAR, PECAS): "Clique nas peças para pôr e tirar.", (COPIAR, PONTOS): "Marque de onde e para onde.",
        (COM_AJUSTE, PECAS): "Clique nas chapas, nos parafusos ou nas barras do detalhe.",
        (COM_AJUSTE, REFERENCIA): "Clique no perfil em que o detalhe está.", (COM_AJUSTE, DESTINOS): "Clique nos perfis que recebem a cópia.",
        (ESPELHAR, PECAS): "Clique nas peças para pôr e tirar.", (ESPELHAR, PONTOS): "Marque dois pontos da linha do espelho.",
        (GIRAR, PECAS): "Clique nas peças para pôr e tirar.", (GIRAR, PONTOS): "Marque o centro do giro ou, no eixo por dois pontos, o começo e o fim dele."}
OUTRA_PECA, NO_SCU, DISTANCIA = "Outra peça", "Plano XY do SCU", "Distância"
NUM_LUGAR, PARTES, NA_PECA = "Lugar clicado", "Partes iguais", "Outra peça"
DOIS_PONTOS, YZ, XZ, XY = "Dois pontos", "Plano YZ do SCU", "Plano XZ do SCU", "Plano XY do SCU"
UM_PONTO, EIXO_2, EM_X, EM_Y, EM_Z = "Um ponto", "Dois pontos", "X do SCU", "Y do SCU", "Z do SCU"
ENTRE, TOTAL, VOLTA = "Entre as cópias", "Da peça à última cópia", "Na volta inteira"
CONTAM_PONTOS = {1: qd.AJUSTE_1, 2: qd.AJUSTE_2, 3: qd.AJUSTE_3}


class PainelAjuste(QFrame):
    """Os papéis e os valores de cada ferramenta. Não toca no modelo: avisa a janela."""
    mudou = Signal()
    papel = Signal(str)
    aplicar = Signal()
    fechar = Signal()
    scuMudou = Signal(str, float)                 # o que fazer com o SCU e a medida

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMinimumWidth(340)
        self.ferramenta = ""
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo, self.como, self.resumo = QLabel(), QLabel(wordWrap=True), QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        topo.addWidget(fechar)
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        self.linhas: dict[str, tuple[QPushButton, QLabel]] = {}
        papeis = QGridLayout()
        papeis.setColumnStretch(1, 1)
        for k, nome in enumerate((PECAS, REFERENCIA, LIMITE, DESTINOS, PONTOS)):
            botao, texto = QPushButton(NOMES[nome], checkable=True, toolTip="Escolher de novo no desenho"), QLabel(wordWrap=True)
            botao.clicked.connect(lambda _=False, n=nome: self.papel.emit(n))
            papeis.addWidget(botao, k, 0)
            papeis.addWidget(texto, k, 1)
            self.linhas[nome] = (botao, texto)
        coluna.addLayout(papeis)
        self.caixas = {f: funcao() for f, funcao in ((ESTENDER, self._do_estender), (SCU, self._do_scu), (ENRIJECER, self._do_enrijecer), (CORTAR, self._forma),
                                                     (DIVIDIR, self._do_dividir), (UNIR, self._forma),
                                                     (COPIAR, self._do_copiar), (COM_AJUSTE, self._do_ajuste), (ESPELHAR, self._do_espelho), (GIRAR, self._do_giro))}
        for caixa in self.caixas.values():
            coluna.addWidget(caixa)
        coluna.addWidget(self.resumo)
        self.botao = QPushButton("Criar", default=True)
        self.botao.clicked.connect(self.aplicar)
        coluna.addWidget(self.botao)
        coluna.addStretch(1)

    # --- os campos ----------------------------------------------------------------------------------------------------
    def _forma(self, *linhas) -> QWidget:
        caixa = QWidget()
        forma = QFormLayout(caixa)
        forma.setContentsMargins(0, 6, 0, 0)
        for texto, campo in linhas:
            forma.addRow(texto, campo) if texto else forma.addRow(campo)
            sinal = next((s for s in ("escolhaAlterada", "valorAlterado", "valueChanged", "toggled") if hasattr(campo, s)), None)
            if sinal is not None:
                getattr(campo, sinal).connect(lambda *_: self._ao_mudar())
        return caixa

    def _do_estender(self) -> QWidget:
        self.ate = CampoEscolha([(t, t) for t in (OUTRA_PECA, NO_SCU, DISTANCIA)], OUTRA_PECA)
        self.distancia = CampoNumerico("comprimento", 0.1, unidade="mm", casas=0)
        self.distancia.setToolTip("Negativa encurta")
        self.folga = CampoNumerico("comprimento", 0.0, unidade="mm", minimo=0.0, maximo=1.0, casas=0)
        self.folga.setToolTip("Entre a ponta e o limite")
        caixa = self._forma(("Até", self.ate), ("Distância", self.distancia), ("Folga", self.folga))
        self.forma_estender = caixa.layout()
        return caixa

    def _do_dividir(self) -> QWidget:
        self.em = CampoEscolha([(t, t) for t in (NUM_LUGAR, PARTES, NA_PECA, NO_SCU)], NUM_LUGAR)
        self.do_inicio = CampoNumerico("comprimento", None, unidade="mm", minimo=0.0, obrigatorio=False, casas=0)
        self.do_inicio.setToolTip("Do início da peça ao corte. O clique no perfil preenche")
        self.partes = QSpinBox(minimum=2, maximum=ee.MAXIMO_DE_PARTES, value=2)
        caixa = self._forma(("Onde", self.em), ("Do início", self.do_inicio), ("Partes", self.partes))
        self.forma_dividir = caixa.layout()
        return caixa

    def _do_scu(self) -> QWidget:
        caixa = QWidget()
        grade = QGridLayout(caixa)
        grade.setContentsMargins(0, 6, 0, 0)
        for k, (nome, texto, dica) in enumerate((("peca", "Na peça", "Atravessado no perfil clicado: X na largura, Y na altura e Z ao longo"),
                                                 ("pontos", "Por 3 pontos", "A origem, um ponto em X e um do lado de Y"),
                                                 ("vista", "No plano da vista", "O plano da vista de trabalho aberta"),
                                                 ("edificio", "Do edifício", "Volta aos eixos do edifício"))):
            botao = QPushButton(texto, toolTip=dica)
            botao.clicked.connect(lambda _=False, n=nome: self.scuMudou.emit(n, 0.0))
            grade.addWidget(botao, k // 2, 2 * (k % 2), 1, 2)
        self.giro = CampoNumerico("angulo", math.radians(15.0), casas=1)
        self.passo = CampoNumerico("comprimento", 0.1, unidade="mm", casas=0)
        for linha, (texto, campo, nome) in enumerate((("Girar", self.giro, "girar"), ("Deslocar", self.passo, "mover")), 2):
            grade.addWidget(QLabel(texto), linha, 0)
            grade.addWidget(campo, linha, 1)
            botoes = QHBoxLayout()
            for eixo in "XYZ":
                botao = QToolButton(text=eixo, toolTip=f"{'Em torno do' if nome == 'girar' else 'Ao longo do'} eixo {eixo} do SCU. Valor negativo, no sentido contrário")
                botao.clicked.connect(lambda _=False, n=nome, e=eixo, c=campo: c.valido() and self.scuMudou.emit(f"{n}{e}", c.valor()))
                botoes.addWidget(botao)
            grade.addLayout(botoes, linha, 2, 1, 2)
        grade.setColumnStretch(1, 1)
        return caixa

    def _do_enrijecer(self) -> QWidget:
        mm = {"unidade": "mm", "casas": 0}
        self.espessura = CampoEscolha(espessuras(), 9.5)
        self.lado = CampoEscolha([(x, x) for x in (lgm.DOIS_LADOS, lgm.UM_LADO, lgm.OUTRO_LADO)], lgm.DOIS_LADOS)
        self.largura = CampoNumerico("comprimento", None, minimo=0.01, obrigatorio=False, **mm)
        self.altura = CampoNumerico("comprimento", None, minimo=0.02, obrigatorio=False, **mm)
        self.chanfro = CampoNumerico("comprimento", 0.02, minimo=0.0, maximo=0.2, **mm)
        self.largura.setToolTip("Vazia: da alma à borda da mesa")
        self.altura.setToolTip("Vazia: de mesa a mesa")
        self.no_esquadro = QCheckBox("No esquadro da peça", toolTip="No ponto em que o SCU corta o perfil, mas perpendicular a ele")
        return self._forma(("Espessura", self.espessura), ("Lados", self.lado), ("Largura", self.largura), ("Altura", self.altura),
                           ("Chanfro na alma", self.chanfro), ("", self.no_esquadro))

    def _do_copiar(self) -> QWidget:
        self.vetor = [CampoNumerico("comprimento", v, casas=3) for v in (1.0, 0.0, 0.0)]
        self.eixos = CampoEscolha([(x, x) for x in ("Do edifício", "Do SCU")], "Do edifício")
        self.vezes = QSpinBox(minimum=1, maximum=200, value=1)
        return self._forma(("Eixos", self.eixos), ("Distância X", self.vetor[0]), ("Distância Y", self.vetor[1]), ("Distância Z", self.vetor[2]),
                           ("Cópias", self.vezes))

    def _do_ajuste(self) -> QWidget:
        self.medir = CampoEscolha([(x, x) for x in aj.REFERENCIAS], aj.DA_MAIS_PERTO)
        self.medir.setToolTip("De onde se guarda a distância ao longo do perfil")
        return self._forma(("Medir", self.medir))

    def _do_espelho(self) -> QWidget:
        self.plano = CampoEscolha([(x, x) for x in (DOIS_PONTOS, YZ, XZ, XY)], DOIS_PONTOS)
        self.apagar = QCheckBox("Apagar as originais")
        return self._forma(("Espelho", self.plano), ("", self.apagar))

    def _do_giro(self) -> QWidget:
        self.eixo = CampoEscolha([(x, x) for x in (UM_PONTO, EIXO_2, EM_X, EM_Y, EM_Z)], UM_PONTO)
        self.eixo.setToolTip("Um ponto: o eixo vertical no 3D e o perpendicular à vista no plano")
        self.copias = QSpinBox(minimum=0, maximum=360, value=0, specialValueText="Nenhuma: gira as peças")
        self.distribuir = CampoEscolha([(x, x) for x in (ENTRE, TOTAL, VOLTA)], ENTRE)
        self.angulo_do_giro = CampoNumerico("angulo", math.radians(90.0), casas=3)
        self.angulo_do_giro.setToolTip("Anti-horário para quem olha da ponta do eixo. Negativo, no sentido contrário")
        self.avanco = CampoNumerico("comprimento", 0.0, casas=3)
        self.avanco.setToolTip("O que se anda ao longo do eixo a cada giro, como na escada em caracol")
        caixa = self._forma(("Eixo", self.eixo), ("Cópias", self.copias), ("Ângulo", self.distribuir), ("Medida", self.angulo_do_giro), ("Avanço", self.avanco))
        self.forma_giro = caixa.layout()
        return caixa

    def passo_do_giro(self) -> float:
        n, qual = self.copias.value(), self.distribuir.valor()
        return self.angulo_do_giro.valor() if not n or qual == ENTRE else 2 * math.pi / (n + 1) if qual == VOLTA else self.angulo_do_giro.valor() / n

    # --- o que está à vista -------------------------------------------------------------------------------------------
    def _ao_mudar(self) -> None:
        self._mostrar_campos()
        self.mudou.emit()

    def _mostrar_campos(self) -> None:
        self.forma_estender.setRowVisible(self.distancia, self.ate.valor() == DISTANCIA)
        self.forma_estender.setRowVisible(self.folga, self.ate.valor() != DISTANCIA)
        self.forma_dividir.setRowVisible(self.do_inicio, self.em.valor() == NUM_LUGAR)
        self.forma_dividir.setRowVisible(self.partes, self.em.valor() == PARTES)
        copia = self.copias.value() > 0
        self.forma_giro.setRowVisible(self.distribuir, copia)
        self.forma_giro.setRowVisible(self.angulo_do_giro, not copia or self.distribuir.valor() != VOLTA)
        if self.ferramenta == GIRAR:
            self.botao.setText("Copiar" if copia else "Girar")

    def papeis(self) -> tuple[str, ...]:
        """Os da ferramenta, na ordem em que se escolhem."""
        return {ESTENDER: (LIMITE, PECAS) if self.ate.valor() == OUTRA_PECA else (PECAS,), CORTAR: (PECAS,), ENRIJECER: (PECAS,), UNIR: (PECAS,),
                DIVIDIR: (LIMITE, PECAS) if self.em.valor() == NA_PECA else (PECAS,), COPIAR: (PECAS, PONTOS),
                COM_AJUSTE: (PECAS, REFERENCIA, DESTINOS), ESPELHAR: (PECAS, PONTOS) if self.plano.valor() == DOIS_PONTOS else (PECAS,),
                GIRAR: (PECAS, PONTOS) if self.eixo.valor() in (UM_PONTO, EIXO_2) else (PECAS,)}.get(self.ferramenta, ())

    def abrir(self, ferramenta: str) -> None:
        self.ferramenta = ferramenta
        self.titulo.setText(TITULOS[ferramenta])
        for nome, caixa in self.caixas.items():
            caixa.setVisible(nome == ferramenta)
        self.botao.setVisible(ferramenta not in (ESTENDER, SCU))
        self.botao.setText({ENRIJECER: "Criar", ESPELHAR: "Espelhar", CORTAR: "Cortar", DIVIDIR: "Dividir", UNIR: "Unir"}.get(ferramenta, "Copiar"))
        self.resumo.clear()
        self._mostrar_campos()

    def mostrar(self, papel: str, conteudo: dict[str, str]) -> None:
        usados = self.papeis()
        for nome, (botao, texto) in self.linhas.items():
            botao.setVisible(nome in usados)
            texto.setVisible(nome in usados)
            botao.setChecked(nome == papel)
            texto.setText(conteudo.get(nome, ""))
        self.como.setText(COMO.get((self.ferramenta, papel), DICAS[self.ferramenta]))

    def valido(self) -> bool:
        return all(c.valido() for c in {ESTENDER: (self.distancia, self.folga), DIVIDIR: (self.do_inicio,), ENRIJECER: (self.largura, self.altura, self.chanfro),
                                        COPIAR: self.vetor, GIRAR: (self.angulo_do_giro, self.avanco)}.get(self.ferramenta, ()))

    def do_enrijecedor(self) -> dict:
        def mm(c):
            return None if c.valor() is None else round(1000 * c.valor(), 3)
        return {"espessura": self.espessura.valor(), "lado": self.lado.valor(), "largura": mm(self.largura), "altura": mm(self.altura),
                "chanfro": mm(self.chanfro)}


class ModoAjuste:
    """A parte da janela da vista de trabalho que ajusta as peças, no plano e no 3D."""

    def _barra_do_ajuste(self, grupo) -> QToolBar:
        from estructo_ui.vista_trabalho import ligacoes as lg
        barra = QToolBar("Ajuste")
        barra.setMovable(False)
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for nome, texto, desenho, dica in ((ESTENDER, TITULOS[ESTENDER], DESENHOS[ESTENDER], DICAS[ESTENDER]),
                                           (lgm.ENCONTRO, lgm.ENCONTRO, lg.DESENHOS[lgm.ENCONTRO], f"{lgm.ENCONTRO}. {lg.COMO[lgm.ENCONTRO]}"),
                                           (lgm.NA_PONTA, lgm.NA_PONTA, lg.DESENHOS[lgm.NA_PONTA], f"{lgm.NA_PONTA}. {lg.COMO[lgm.NA_PONTA]}"),
                                           (lgm.ABERTURA, lgm.ABERTURA, lg.DESENHOS[lgm.ABERTURA], f"{lgm.ABERTURA}. {lg.COMO[lgm.ABERTURA]}"),
                                           *((f, TITULOS[f], DESENHOS[f], DICAS[f]) for f in FERRAMENTAS[1:])):
            acao = grupo.addAction(QAction(icone(desenho), texto, self, checkable=True, toolTip=dica))
            acao.triggered.connect(lambda _=False, n=nome: self.usar(n))
            barra.addAction(acao)
            self.acoes[nome] = acao
        return barra

    def _montar_painel_do_ajuste(self) -> None:
        self.ajuste, self.papel = "", ""
        self.escolhido: dict[str, list] = {}
        self.scu = vt.VistaTrabalho(aj.SCU, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        self.scu_no_edificio = True
        self.painel_ajuste = PainelAjuste()
        self.painel_ajuste.mudou.connect(self._campos_do_ajuste)
        self.painel_ajuste.papel.connect(self._usar_papel)
        self.painel_ajuste.aplicar.connect(self.aplicar_ajuste)
        self.painel_ajuste.scuMudou.connect(self.mudar_scu)
        self.painel_ajuste.fechar.connect(lambda: self.usar(qd.SELECIONAR))
        self.painel_ajuste.hide()

    # --- a ferramenta -------------------------------------------------------------------------------------------------
    def _usar_ajuste(self, ferramenta: str) -> None:
        self.macro, self.tipo_da_macro = None, ""
        self.painel.hide()
        self.painel_pecas.hide()
        self.quadro_3d.nos_escolhidos = []
        nomes = {i: cm.localizar(self.edificio, i)[3].nome for i in self.selecao}
        escolhidas = sorted(nomes, key=lambda i: (len(nomes[i]), nomes[i]))
        if ferramenta == COM_AJUSTE:                         # o detalhe é o que está escolhido, menos os perfis lançados na estrutura
            detalhes = {c.id for c in (*self.edificio.chapas_metalicas, *self.edificio.parafusos_metalicos)}
            escolhidas = [i for i in escolhidas if i in detalhes]
        elif ferramenta in (ENRIJECER, CORTAR, DIVIDIR, UNIR):
            escolhidas = [i for i in escolhidas if i in self._que_ligam(self.selecao)]
        self.ajuste = ferramenta
        self.escolhido = {PECAS: [] if ferramenta in (ESTENDER, SCU) else escolhidas, LIMITE: [], REFERENCIA: [], DESTINOS: [], PONTOS: []}
        self.acoes[ferramenta].setChecked(True)
        self.painel_ajuste.abrir(ferramenta)
        self.painel_ajuste.show()
        papeis = self.painel_ajuste.papeis()
        self._usar_papel(next((p for p in papeis if not self.escolhido[p]), papeis[0]) if papeis else "")
        self._mostrar_ou_nao_propriedades()

    def _largar_ajuste(self) -> None:
        if not self.ajuste:
            return
        self.ajuste, self.papel, self.escolhido = "", "", {}
        self.quadro_plano.previa = self.quadro_3d.previa = self.posicao.previa = []
        self.painel_ajuste.hide()
        self._mostrar_scu()

    def _usar_papel(self, papel: str) -> None:
        """O papel que os próximos cliques preenchem."""
        self.papel = papel
        if papel == PONTOS:
            self.escolhido[PONTOS] = []
        self.quadro.definir_ferramenta(CONTAM_PONTOS[self._quantos_pontos()] if papel == PONTOS else qd.AJUSTE)
        self._mostrar_ajuste()

    def _quantos_pontos(self) -> int:
        return 3 if self.ajuste == SCU else 1 if self.ajuste == GIRAR and self.painel_ajuste.eixo.valor() == UM_PONTO else 2

    def _campos_do_ajuste(self) -> None:
        papeis = self.painel_ajuste.papeis()
        if PONTOS in papeis and self.ajuste == GIRAR and (n := len(self.escolhido[PONTOS])) and n != self._quantos_pontos() or \
                self.papel == PONTOS and self.quadro.ferramenta != CONTAM_PONTOS[self._quantos_pontos()]:
            self._usar_papel(PONTOS)                          # trocou o eixo: os pontos marcados não servem mais
            return
        if papeis and self.papel not in papeis:
            self._usar_papel(next((p for p in papeis if not self.escolhido[p]), papeis[0]))
        elif LIMITE in papeis and not self.escolhido[LIMITE]:
            self._usar_papel(LIMITE)
        else:
            self._mostrar_ajuste()

    def _mostrar_ajuste(self) -> None:
        """Os papéis no painel, as peças marcadas e a prévia do que vai sair."""
        if not self.ajuste:
            return
        e = self.escolhido
        marcadas = [i for p in (PECAS, LIMITE, REFERENCIA, DESTINOS) for i in e[p]]
        self.definir_selecao(marcadas)
        textos = {p: self._nomes_de(e[p]) for p in (PECAS, LIMITE, REFERENCIA, DESTINOS)}
        textos[PONTOS] = f"{formatar_numero(math.dist(*e[PONTOS]), 3)} m" if len(e[PONTOS]) == 2 else "ou a distância abaixo" if self.ajuste == COPIAR else "nenhum"
        if self.ajuste == GIRAR and e[PONTOS]:
            textos[PONTOS] = "; ".join(formatar_numero(c, 3) for c in e[PONTOS][0]) + " m" + ("" if len(e[PONTOS]) == 1 else ", na direção do segundo")
        if self.ajuste == ESTENDER:
            textos[PECAS] = "Um clique, uma ponta"
        self.painel_ajuste.mostrar(self.papel, textos)
        self.rotulo_instrucao.setText(self.painel_ajuste.como.text() + " Esc sai.")
        previa, pode, texto = [], False, self._texto_do_scu() if self.ajuste in (SCU, ENRIJECER, CORTAR) or self._divide_no_scu() else ""
        if self.ajuste not in (ESTENDER, SCU):
            try:
                dif, fora = self._diferenca_do_ajuste()
                pode, previa = True, self._linhas_da_previa(dif)
                texto = self._resumo_do_ajuste(dif, fora)
            except cm.ComandoRecusado as recusa:
                texto = f"{str(recusa)[:1].upper()}{str(recusa)[1:]}." if str(recusa) else texto
        self.painel_ajuste.resumo.setText(texto)
        self.painel_ajuste.botao.setEnabled(pode)
        self.quadro_plano.previa = self.quadro_3d.previa = self.posicao.previa = previa
        self._mostrar_scu()
        self.quadro.update()
        self.posicao.update()

    def _nomes_de(self, ids) -> str:
        nomes = []
        for i in ids[:3]:
            try:
                nomes.append(cm.localizar(self.edificio, i)[3].nome)
            except cm.ComandoRecusado:
                pass
        return (f"{len(ids)}: " if len(ids) > 1 else "") + ", ".join(nomes) + (" e outras" if len(ids) > 3 else "") if ids else "nenhum" if self.papel not in (PECAS,) else "nenhuma"

    def _reler_ajuste(self) -> None:
        """Desfeita, refeita ou mudada noutra tela: sai o que deixou de existir."""
        if not self.ajuste:
            return
        existentes = {p.peca.id for p in (*self.quadro.conteudo.pecas, *getattr(self.quadro.conteudo, "detalhes", ()))}
        for papel in (PECAS, LIMITE, REFERENCIA, DESTINOS):
            self.escolhido[papel] = [i for i in self.escolhido[papel] if i in existentes]
        self._mostrar_ajuste()

    # --- cliques ------------------------------------------------------------------------------------------------------
    def _pecas_do_ajuste(self, ids, janela: bool = False) -> None:
        aco = ps.pecas(self.edificio)
        ids = [i for i in ids if i]
        if self.ajuste == SCU:
            if ids and ids[0] in aco:
                self._scu_na_peca(ids[0])
            return
        if self.ajuste == ESTENDER and self.papel == PECAS:
            self._estender([i for i in ids if i in aco and i not in self.escolhido[LIMITE]], janela)
            return
        so_perfis = self.papel in (REFERENCIA, DESTINOS) or self.ajuste in (ENRIJECER, CORTAR, DIVIDIR, UNIR) and self.papel == PECAS
        servem = [i for i in ids if (i in aco or self.papel == PECAS and not so_perfis) and not (so_perfis and aco[i][0] == ps.CHAPA)]
        if ids and not servem:
            self.avisar("Escolha perfis: pilares, vigas ou barras." if so_perfis else "Escolha peças de aço.")
        if not servem:
            return
        e = self.escolhido
        if self.papel in (LIMITE, REFERENCIA):
            e[self.papel] = servem[:1]
            papeis = self.painel_ajuste.papeis()
            self._usar_papel(papeis[papeis.index(self.papel) + 1])
            return
        if self.papel == DESTINOS:
            servem = [i for i in servem if i not in e[REFERENCIA]]
        elif self.papel == PONTOS:
            return
        if self.ajuste == DIVIDIR and self.painel_ajuste.em.valor() == NUM_LUGAR:
            e[PECAS] = servem[:1]                            # cada clique, uma peça e um lugar
            self._lugar_do_corte(servem[0])
            self._mostrar_ajuste()
            return
        atuais = e[self.papel]
        e[self.papel] = [i for i in atuais if i not in servem] if set(servem) <= set(atuais) else [*atuais, *(i for i in servem if i not in atuais)]
        self._mostrar_ajuste()

    def _pontos_do_ajuste(self, pontos) -> None:
        if self.ajuste == SCU:
            try:
                self.scu = aj.scu_por_pontos(*pontos)
            except cm.ComandoRecusado as recusa:
                self.avisar(f"Não feito: {recusa}.")
            else:
                self.scu_no_edificio = False
            self._usar_papel("")
            return
        self.escolhido[PONTOS] = [tuple(p) for p in pontos]
        if self.ajuste == COPIAR:
            self.painel_ajuste.eixos.definir_valor("Do edifício")
            for campo, a, b in zip(self.painel_ajuste.vetor, *pontos):
                campo.definir_valor(round(b - a, 6) + 0.0)
        self.papel = PECAS
        self.quadro.definir_ferramenta(qd.AJUSTE)
        self._mostrar_ajuste()

    # --- estender -----------------------------------------------------------------------------------------------------
    def _lado_clicado(self, ident: str) -> int:
        """A ponta do perfil ou o lado da chapa mais perto do clique, na tela."""
        onde = self.quadro.onde_clicou
        pontos = [self.quadro._ponto_na_tela(p) for p in aj.pontas(self.edificio, ident)]  # noqa: SLF001
        return min(range(len(pontos)), key=lambda k: math.hypot(pontos[k].x() - onde.x(), pontos[k].y() - onde.y()))

    def _estender(self, ids, janela: bool) -> bool:
        p = self.painel_ajuste
        if not ids or not p.valido():
            return False
        ate, fora = p.ate.valor(), []
        limites = {"alvo": self.escolhido[LIMITE][0]} if ate == OUTRA_PECA else {"plano": self.scu} if ate == NO_SCU else {"distancia": p.distancia.valor()}
        folga = 0.0 if ate == DISTANCIA else p.folga.valor()
        try:
            lados = {} if janela else {ids[0]: self._lado_clicado(ids[0])}
            dif = aj.estender_varias(self.edificio, ids, lados, folga=folga, puladas=fora, **limites)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não estendido: {recusa}.")
            return False
        if not self._executar_e_avisar(dif):
            return False
        feitas = len(ids) - len(fora)
        self.avisar(f"{feitas} {'peça ajustada' if feitas == 1 else 'peças ajustadas'}." + (f" {len(fora)} de fora: {fora[0]}." if fora else ""))
        return True

    # --- SCU ----------------------------------------------------------------------------------------------------------
    def mudar_scu(self, acao: str, medida: float = 0.0) -> None:
        self.scu_no_edificio = acao == "edificio"
        if acao == "peca":
            self._usar_papel(LUGAR)
            return
        if acao == "pontos":
            self._usar_papel(PONTOS)
            return
        if acao == "edificio":
            self.scu = vt.VistaTrabalho(aj.SCU, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        elif acao == "vista" and self.vista is not None:
            self.scu = vt.VistaTrabalho(aj.SCU, self.vista.origem, self.vista.u, self.vista.v)
        elif acao.startswith("girar"):
            self.scu = aj.girar_scu(self.scu, acao[-1], medida)
        elif acao.startswith("mover"):
            self.scu = aj.mover_scu(self.scu, **{f"d{acao[-1].lower()}": medida})
        self._usar_papel("")

    def _scu_na_peca(self, ident: str) -> None:
        """No eixo da peça, no ponto dele que na tela fica mais perto do clique."""
        a, b = (aj.pontas(self.edificio, ident) + [None])[:2] if ps.pecas(self.edificio)[ident][0] != ps.CHAPA else (None, None)
        ponto = None
        if a is not None and b is not None:
            pa, pb, onde = self.quadro._ponto_na_tela(a), self.quadro._ponto_na_tela(b), self.quadro.onde_clicou  # noqa: SLF001
            dx, dy = pb.x() - pa.x(), pb.y() - pa.y()
            k = ((onde.x() - pa.x()) * dx + (onde.y() - pa.y()) * dy) / (dx * dx + dy * dy) if math.hypot(dx, dy) > 1.0 else 0.5
            L = math.dist(a, b)
            k = round(min(1.0, max(0.0, k)) * L, 2) / L                       # de 10 em 10 mm; o ajuste fino é pelo deslocamento
            ponto = tuple(p + k * (q - p) for p, q in zip(a, b))
        try:
            self.scu = aj.scu_na_peca(self.edificio, ident, ponto)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return
        self.scu_no_edificio = False
        self._usar_papel("")

    def _texto_do_scu(self) -> str:
        if self.scu_no_edificio:
            return "SCU nos eixos do edifício."
        def direcao(v) -> str:
            return "(" + "; ".join(formatar_numero(c + 0.0, 2) for c in v) + ")"
        o = "; ".join(formatar_numero(c + 0.0, 3) for c in self.scu.origem)
        return f"SCU em {o} m, com Z na direção {direcao(self.scu.normal)}."

    def _mostrar_scu(self) -> None:
        """O ícone sai enquanto a ferramenta usa o SCU e depois que ele deixa os eixos do edifício."""
        usa = self.ajuste in (SCU, ENRIJECER, CORTAR) or self.ajuste == ESTENDER and self.painel_ajuste.ate.valor() == NO_SCU or \
            self.ajuste == ESPELHAR and self.painel_ajuste.plano.valor() != DOIS_PONTOS or self.ajuste == COPIAR and self.painel_ajuste.eixos.valor() == "Do SCU" or \
            self.ajuste == GIRAR and self.painel_ajuste.eixo.valor() in (EM_X, EM_Y, EM_Z)
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.scu = self.scu if usa or not self.scu_no_edificio else None
            quadro.scu_em_uso = usa
            quadro.update()

    # --- o que vai sair -----------------------------------------------------------------------------------------------
    def _vetor(self) -> tuple[float, float, float]:
        v = [c.valor() for c in self.painel_ajuste.vetor]
        if self.painel_ajuste.eixos.valor() == "Do SCU":
            v = [sum(x * d[k] for x, d in zip(v, (self.scu.u, self.scu.v, self.scu.normal))) for k in range(3)]
        return tuple(round(x, 9) + 0.0 for x in v)

    def _espelho(self) -> vt.VistaTrabalho:
        s, qual = self.scu, self.painel_ajuste.plano.valor()
        if qual == DOIS_PONTOS:
            if len(self.escolhido[PONTOS]) != 2:
                raise cm.ComandoRecusado("marque os dois pontos do espelho")
            a, b = self.escolhido[PONTOS]
            atras = self.vista.normal if not self.em_3d and self.vista is not None else (0.0, 0.0, 1.0)      # no 3D, o plano de pé pela linha
            d = [q - p for p, q in zip(a, b)]
            d = [c - sum(x * n for x, n in zip(d, atras)) * n for c, n in zip(d, atras)]
            r = math.hypot(*d)
            if r < 1e-6:
                raise cm.ComandoRecusado("os dois pontos dão um espelho sem direção: marque outros")
            return vt.VistaTrabalho("Espelho", a, tuple(c / r for c in d), atras)
        u, v = {YZ: (s.v, s.normal), XZ: (s.u, s.normal), XY: (s.u, s.v)}[qual]
        return vt.VistaTrabalho("Espelho", s.origem, u, v)

    def _eixo_do_giro(self) -> vt.VistaTrabalho:
        s, qual, marcados = self.scu, self.painel_ajuste.eixo.valor(), self.escolhido[PONTOS]
        if qual in (EM_X, EM_Y, EM_Z):
            u, v = {EM_X: (s.v, s.normal), EM_Y: (s.normal, s.u), EM_Z: (s.u, s.v)}[qual]
            return vt.VistaTrabalho("Eixo", s.origem, u, v)
        if len(marcados) != self._quantos_pontos():
            raise cm.ComandoRecusado("marque o centro do giro" if qual == UM_PONTO else "marque os dois pontos do eixo")
        if qual == EIXO_2:
            return aj.eixo_por_pontos(*marcados)
        atras = self.vista.normal if not self.em_3d and self.vista is not None else (0.0, 0.0, 1.0)
        return aj.eixo_por_pontos(marcados[0], [a + b for a, b in zip(marcados[0], atras)])

    def _diferenca_do_ajuste(self):
        """(diferença, motivos das que ficaram de fora); recusa vazia enquanto falta escolher."""
        p, e, fora, padroes = self.painel_ajuste, self.escolhido, [], self.projeto.padroes_titulo
        if not p.valido():
            raise cm.ComandoRecusado("corrija os valores marcados")
        if not e[PECAS] or self.ajuste == COM_AJUSTE and not (e[REFERENCIA] and e[DESTINOS]):
            raise cm.ComandoRecusado("")
        if self.ajuste == DIVIDIR:
            return self._dividir(e[PECAS], fora), fora
        if self.ajuste == UNIR:
            if len(e[PECAS]) < 2:
                raise cm.ComandoRecusado("escolha também o perfil que continua este")
            return ee.unir(self.edificio, e[PECAS]), fora
        if self.ajuste == CORTAR:
            return aj.cortar_no_scu(self.edificio, e[PECAS], self.scu, fora), fora
        if self.ajuste == ENRIJECER:
            return aj.enrijecer_no_scu(self.edificio, e[PECAS], self.scu, p.do_enrijecedor(), p.no_esquadro.isChecked(), fora), fora
        if self.ajuste == COPIAR:
            return nm.copiar(self.edificio, e[PECAS], self._vetor(), p.vezes.value(), padroes=padroes), fora
        if self.ajuste == COM_AJUSTE:
            return aj.copiar_com_ajuste(self.edificio, e[PECAS], e[REFERENCIA][0], e[DESTINOS], p.medir.valor(), fora, padroes), fora
        if self.ajuste == GIRAR:
            return aj.girar(self.edificio, e[PECAS], self._eixo_do_giro(), p.passo_do_giro(), p.copias.value(), p.avanco.valor(), padroes), fora
        return aj.espelhar(self.edificio, e[PECAS], self._espelho(), p.apagar.isChecked(), padroes), fora

    def _divide_no_scu(self) -> bool:
        return self.ajuste == DIVIDIR and self.painel_ajuste.em.valor() == NO_SCU

    def _lugar_do_corte(self, ident: str) -> None:
        """No painel, a distância do início da peça ao ponto dela que na tela fica mais perto do clique, de 10 em 10 mm."""
        from estructo.aplicacoes.vista_de_trabalho import pecas
        obj, onde = ps.pecas(self.edificio)[ident][1], self.quadro.onde_clicou
        if hasattr(obj, "lances"):
            return
        # as pontas da barra são as do perfil, que pode passar da linha; a viga tem um trecho por tramo e se repete nos pavimentos iguais
        trechos = [tuple(bm.eixo_montado(obj))] if isinstance(obj, bm.BarraMetalica) else [(x.a, x.b) for x in pecas(self.edificio) if x.id == ident]
        volta, total = ee.comprimento(obj), sum(math.dist(a, b) for a, b in trechos)
        inteiras, andado, achados = max(1, round(total / volta)), 0.0, []
        for a, b in trechos:
            pa, pb = self.quadro._ponto_na_tela(a), self.quadro._ponto_na_tela(b)  # noqa: SLF001
            dx, dy = pb.x() - pa.x(), pb.y() - pa.y()
            k = ((onde.x() - pa.x()) * dx + (onde.y() - pa.y()) * dy) / (dx * dx + dy * dy) if math.hypot(dx, dy) > 1.0 else 0.5
            k = min(1.0, max(0.0, k))
            achados.append((math.hypot(pa.x() + k * dx - onde.x(), pa.y() + k * dy - onde.y()), andado + k * math.dist(a, b)))
            andado += math.dist(a, b)
            if andado > total / inteiras - 1e-6:
                andado = 0.0                                 # começa o pavimento seguinte
        s = min(achados)[1] - getattr(obj, "ponta_inicio", 0.0)
        self.painel_ajuste.do_inicio.definir_valor(round(min(max(s, 0.0), volta), 2))

    def _dividir(self, ids, fora):
        p, em, nomear = self.painel_ajuste, self.painel_ajuste.em.valor(), self._nomear_viga
        if em == PARTES:
            return ee.dividir(self.edificio, ids, p.partes.value(), nomear=nomear)
        if em == NUM_LUGAR:
            if p.do_inicio.valor() is None:
                raise cm.ComandoRecusado("clique no perfil, no lugar do corte, ou digite a distância do início")
            return ee.dividir(self.edificio, ids[:1], distancia=p.do_inicio.valor(), nomear=nomear)
        if em == NA_PECA and not self.escolhido[LIMITE]:
            raise cm.ComandoRecusado("")
        return aj.dividir_em(self.edificio, ids, self.escolhido[LIMITE][0] if em == NA_PECA else "", self.scu if em == NO_SCU else None, fora, nomear)

    def _nomear_viga(self, _viga, usados):
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        return proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo, "Viga"), usados)

    def _linhas_dos_cortes(self, dif) -> list:
        """A seção do perfil em cada lugar em que ele se divide."""
        from estructo.geometria.pecas_de_aco import prismas
        cortes = [o.inicio if isinstance(o, bm.BarraMetalica) else o.pontos[0] for x in dif.criados if x.tipo in ("BarraMetalica", "Viga") and (o := x.objeto)]
        linhas = []
        for w in prismas(self.edificio, set(self.escolhido[PECAS])):
            eixo = w.R[:, 0]
            for p in cortes:
                n = len(p)                                   # o ponto da viga é em planta
                s = float((p - w.origem[:n]) @ eixo[:n]) / max(float(eixo[:n] @ eixo[:n]), 1e-9)
                if w.s0 < s < w.s1 and math.dist(p, (w.origem + s * eixo)[:n]) < 0.5:
                    volta = [tuple(w.origem + w.R @ (s, *q)) for q in w._poligono_em(s).exterior.coords]  # noqa: SLF001
                    linhas += list(zip(volta, volta[1:]))
        return linhas

    def _linhas_da_previa(self, dif) -> list:
        from estructo.geometria.ligacoes_metalicas import gerar
        if self.ajuste == DIVIDIR:
            return self._linhas_dos_cortes(dif)
        linhas, prontas = [], [x.objeto if x.objeto is not None else x.depois for x in (*dif.criados, *dif.alterados)]
        for o in prontas:
            if isinstance(o, ps.ChapaMetalica):
                linhas += [(o.ponto(*a), o.ponto(*b)) for a, b in zip(o.contorno, [*o.contorno[1:], o.contorno[0]])]
            elif isinstance(o, bm.BarraMetalica):
                linhas.append(bm.eixo_montado(o))
            elif self.ajuste == CORTAR and isinstance(o, lgm.LigacaoMetalica):
                linhas += gerar(self.edificio, copy.deepcopy(o)).linhas
        # o pilar e a viga não têm cota própria: a linha deles é a da peça de hoje, levada pela mesma conta
        from estructo.aplicacoes.vista_de_trabalho import pecas
        do_piso = [x for x in pecas(self.edificio) if x.id in self.escolhido[PECAS] and x.tipo in ("Pilar", "Viga")]
        if do_piso and self.ajuste == COPIAR:
            v = self._vetor()
            linhas += [tuple(tuple(c + k * d for c, d in zip(q, v)) for q in (x.a, x.b)) for x in do_piso for k in range(1, self.painel_ajuste.vezes.value() + 1)]
        elif do_piso and self.ajuste == ESPELHAR:
            s = self._espelho()
            for x in do_piso:
                linhas.append(tuple(tuple(c - 2 * s.no_plano(q)[2] * n for c, n in zip(q, s.normal)) for q in (x.a, x.b)))
        elif do_piso and self.ajuste == GIRAR:
            eixo, passo = self._eixo_do_giro(), self.painel_ajuste.passo_do_giro()
            linhas += [tuple(aj.girado(eixo, q, k * passo) for q in (x.a, x.b)) for x in do_piso for k in range(1, max(1, self.painel_ajuste.copias.value()) + 1)]
        return linhas

    def _resumo_do_ajuste(self, dif, fora) -> str:
        mudam = [*dif.criados, *dif.alterados]
        contas = {}
        for x in mudam:
            nome = {"ChapaMetalica": ("chapa", "chapas"), "ParafusosMetalicos": ("grupo de parafusos", "grupos de parafusos"), "LigacaoMetalica": ("ligação", "ligações"),
                    "SoldaMetalica": ("solda", "soldas"), "BarraMetalica": ("barra", "barras"), "Pilar": ("pilar", "pilares"), "Viga": ("viga", "vigas")}.get(x.tipo)
            if nome is not None:
                contas[nome] = contas.get(nome, 0) + 1
        partes = [f"{n} {um if n == 1 else varios}" for (um, varios), n in contas.items()]
        if self.ajuste == CORTAR:                            # o corte que já existia só muda
            n = sum(x.tipo == "LigacaoMetalica" for x in mudam)
            partes = [f"{n} {'perfil' if n == 1 else 'perfis'}"]
        if self.ajuste == DIVIDIR:
            novas = sum(x.tipo in ("BarraMetalica", "Viga") for x in dif.criados)
            partes = [self._medidas_das_pecas(mudam) if len(self.escolhido[PECAS]) == 1 else f"{novas + len(self.escolhido[PECAS]) - len(fora)} peças"]
        elif self.ajuste == UNIR:
            partes = [self._medidas_das_pecas(mudam)]
        if self.ajuste in (DIVIDIR, UNIR) and ";" in dif.descricao:
            partes[0] += dif.descricao[dif.descricao.index(";"):]          # as ligações que saem
        texto = ", ".join(partes[:-1]) + f" e {partes[-1]}." if len(partes) > 1 else f"{partes[0]}." if partes else ""
        if fora:
            texto += f" {len(fora)} de fora: {fora[0]}."
        if self.ajuste == ESPELHAR:
            sem = [o for x in mudam if isinstance(o := x.objeto or x.depois, bm.BarraMetalica) and not bm.tem_espelho(o.perfil)]
            if sem:
                texto += f" A cantoneira de abas desiguais ({sem[0].perfil}) não tem perfil espelhado: confira a posição das abas."
        return texto

    @staticmethod
    def _medidas_das_pecas(mudam) -> str:
        pecas = sorted((o for x in mudam if x.tipo in ("BarraMetalica", "Viga") and (o := x.objeto or x.depois).perfil),
                       key=lambda o: tuple(o.inicio if isinstance(o, bm.BarraMetalica) else o.pontos[0]))
        texto = "; ".join(f"{o.nome}, {o.perfil}, {formatar_numero(ee.comprimento(o), 2)} m" for o in pecas[:4])
        return texto + (f"; e mais {len(pecas) - 4}" if len(pecas) > 4 else "")

    def aplicar_ajuste(self) -> bool:
        try:
            dif, fora = self._diferenca_do_ajuste()
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}." if str(recusa) else "Escolha as peças antes.")
            return False
        texto = self._resumo_do_ajuste(dif, fora)
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        feito = {DIVIDIR: "Dividido", UNIR: "Unido", ENRIJECER: "Criado", CORTAR: "Cortado", COPIAR: "Copiado", COM_AJUSTE: "Copiado com ajuste", ESPELHAR: "Espelhado",
                 GIRAR: "Copiado" if self.ajuste == GIRAR and self.painel_ajuste.copias.value() else "Girado"}[self.ajuste]
        self.escolhido[DESTINOS] = []
        if self.ajuste in (DIVIDIR, UNIR):
            self.escolhido[PECAS] = []
            self.painel_ajuste.do_inicio.definir_valor(None)
        if self.ajuste == ESPELHAR:
            self.escolhido[PONTOS] = []
        self.recarregar()
        self.avisar(f"{feito}: {texto}")
        return True
