"""Trabalho em chapas na vista de trabalho (AS.7, pedido do Eng. Rodrigo de 25/12/2026, «como no Advance Steel»): dividir, juntar, dobrar, chanfrar,
furar, alongar e escarear furos e mudar o contorno; recortar por forma ou em volta de outra peça e levar um lado ao encontro dela (MET.42b).

As ferramentas usam os cliques da barra «Ajuste» (`ajuste.ModoAjuste`): a chapa, o lado, o canto ou o furo mais perto do cursor. O painel mostra a
prévia antes de aplicar. As contas são de `modelo.trabalho_em_chapas` e `modelo.recorte_de_chapas`.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QCheckBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QToolBar, QVBoxLayout, QWidget

from estructo.geometria import chapa_dobrada as cd
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import recorte_de_chapas as rc
from estructo.modelo import trabalho_em_chapas as tc
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.ajuste import DOIS_PONTOS, LIMITE, PECAS, PONTOS
from estructo_ui.vista_trabalho.ajuste import XY as NO_SCU

DIVIDIR, JUNTAR, DOBRAR, CHANFRAR, OBLONGO, CONTORNO = "ch_dividir", "ch_juntar", "ch_dobrar", "ch_chanfrar", "ch_oblongo", "ch_contorno"
FURAR, ESCAREAR = "ch_furar", "ch_escarear"                 # AS.7b
RECORTAR, ENCONTRO = "ch_recortar", "ch_encontro"          # MET.42b
FERRAMENTAS = (DIVIDIR, JUNTAR, RECORTAR, ENCONTRO, DOBRAR, CHANFRAR, FURAR, OBLONGO, ESCAREAR, CONTORNO)
TITULOS = {DIVIDIR: "Dividir chapa", JUNTAR: "Juntar chapas", DOBRAR: "Dobrar chapa", CHANFRAR: "Chanfro", OBLONGO: "Furo oblongo",
           CONTORNO: "Ampliar ou encolher", FURAR: "Furar chapa", ESCAREAR: "Furo escareado",
           RECORTAR: "Recortar chapa", ENCONTRO: "Encontro de chapa"}
DESENHOS = {DIVIDIR: "chapa_dividir", JUNTAR: "chapa_juntar", DOBRAR: "chapa_dobrar", CHANFRAR: "chapa_chanfro", OBLONGO: "furo_oblongo",
            CONTORNO: "chapa_ampliar", FURAR: "chapa_furar", ESCAREAR: "furo_escareado",
            RECORTAR: "chapa_recortar", ENCONTRO: "chapa_encontro"}
DICAS = {DIVIDIR: "Corta a chapa por uma linha, com ou sem folga. As soldas e os furos ficam na parte de cada um.",
         JUNTAR: "Une chapas encostadas numa só. As que se encontram em ângulo viram uma chapa dobrada.",
         DOBRAR: "Cria uma aba num lado ou dobra a chapa numa linha. A fabricação recebe a chapa aberta e as linhas de dobra.",
         CHANFRAR: "Corta os cantos (reto, arredondado ou côncavo) ou abre o chanfro de solda nos lados.",
         OBLONGO: "Troca os furos redondos da chapa ou do perfil por oblongos: pouco alongado, muito alongado (NBR 8800:2024, Tabela 14) ou pelo comprimento.",
         CONTORNO: "Leva o contorno inteiro para fora ou para dentro, à mesma distância.",
         FURAR: "Abre um furo redondo num ponto da chapa, sem parafuso, ou fecha os que já foram abertos.",
         ESCAREAR: "Abre a boca em cone do furo, para a cabeça do parafuso ficar embutida na chapa.",
         RECORTAR: "Tira da chapa um retângulo, um círculo ou o lugar por onde outra peça passa, com folga. No meio da chapa, abre um vazio.",
         ENCONTRO: "Leva um lado da chapa à face de outra peça, com a borda em bisel ou no esquadro, ou fecha duas chapas em meia-esquadria."}
CLIQUE = {DIVIDIR: "Clique nas chapas para pôr e tirar.", JUNTAR: "Clique nas chapas. A primeira dá o nome e o lado da frente.",
          CONTORNO: "Clique nas chapas para pôr e tirar."}
NUM_LADO, ABA = "Paralela a um lado", "Aba num lado"
SOLDA = "Chanfro de solda"
DE_CANTO = {f"Canto {x.lower()}": x for x in tc.CANTOS}
ABRIR, FECHAR = "Abrir furo", "Fechar furos"
RETANGULO, CIRCULO, EM_VOLTA = "Retângulo", "Círculo", "Em volta de outra peça"
# a letra de cada medida na prévia, em traços na face da chapa: as duas se leem igual pelos dois lados
LETRA, LETRA_X, LETRA_Y = 0.014, (((-0.35, 0.0), (0.35, 1.0)), ((-0.35, 1.0), (0.35, 0.0))), (((-0.35, 0.5), (0.0, 0.0)), ((0.35, 0.5), (0.0, 0.0)), ((0.0, 0.0), (0.0, -0.5)))
NO_PERFIL, NA_CHAPA = ("ao longo da peça", "atravessados"), ("na horizontal da chapa", "na vertical da chapa")       # 0° e 90° (AS.7c)
PONTO, PASSO_DO_FURO = "ponto", 0.005                       # m: o clique vai à medida redonda mais perto
AVISO_DO_ESCAREADO = "O programa não verifica a resistência do parafuso de cabeça escareada."
FEITO = {RECORTAR: "Recortada", ENCONTRO: "No encontro", FURAR: "Furada", ESCAREAR: "Furos escareados", DIVIDIR: "Dividida", JUNTAR: "Juntas", DOBRAR: "Dobrada", CHANFRAR: "Chanfrada", OBLONGO: "Furos mudados", CONTORNO: "Contorno mudado"}
AVISO_DO_OBLONGO = "O tipo de ligação e a arruela mudam com o furo alongado (NBR 8800:2024, Tabela 15). O programa não verifica a ligação com ele."


class PainelChapas(QFrame):
    """Os valores de cada ferramenta. Não toca no modelo: avisa a janela."""
    mudou = Signal()
    aplicar = Signal()
    tirar = Signal()
    fechar = Signal()

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMinimumWidth(340)
        self.ferramenta = ""
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo, self.como, self.escolha, self.resumo = QLabel(), QLabel(wordWrap=True), QLabel(wordWrap=True), QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        topo.addWidget(fechar)
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        coluna.addWidget(self.escolha)
        mm = {"unidade": "mm", "casas": 0}
        self.onde = CampoEscolha([(x, x) for x in (NUM_LADO, DOIS_PONTOS, NO_SCU)], NUM_LADO)
        self.distancia = CampoNumerico("comprimento", 0.1, minimo=0.001, **mm)
        self.distancia.setToolTip("Do lado clicado à linha, na chapa aberta")
        self.folga = CampoNumerico("comprimento", 0.0, minimo=0.0, maximo=0.5, **mm)
        self.folga.setToolTip("O que se tira de material entre as partes, metade de cada lado da linha")
        self.raio_da_quina = CampoNumerico("comprimento", None, minimo=0.0, maximo=0.5, obrigatorio=False, unidade="mm", casas=1)
        self.raio_da_quina.setToolTip("Da dobra, se as chapas se encontram em ângulo. Vazio: 1,5 vez a espessura")
        self.dobra = CampoEscolha([(x, x) for x in (ABA, NUM_LADO, DOIS_PONTOS)], ABA)
        self.altura = CampoNumerico("comprimento", 0.1, minimo=0.005, **mm)
        self.altura.setToolTip("Por fora: da face de fora da chapa à ponta da aba")
        self.ate_a_dobra = CampoNumerico("comprimento", 0.1, minimo=0.001, **mm)
        self.ate_a_dobra.setToolTip("Do lado clicado ao meio da dobra, na chapa aberta")
        self.angulo = CampoNumerico("angulo", math.radians(90.0), minimo=math.radians(-150.0), maximo=math.radians(150.0), casas=1)
        self.angulo.setToolTip("Positivo dobra para a frente da chapa; negativo, para trás")
        self.raio = CampoNumerico("comprimento", None, minimo=0.0, maximo=0.5, obrigatorio=False, unidade="mm", casas=1)
        self.raio.setToolTip("Raio interno. Vazio: 1,5 vez a espessura")
        self.recuo = CampoNumerico("comprimento", 0.0, minimo=0.0, **mm)
        self.recuo.setToolTip("Em cada ponta do lado, para a aba não chegar ao canto")
        self.por_dentro = QCheckBox("Manter a medida da chapa por fora", toolTip="Desmarcado, a dobra começa na borda e a chapa cresce com o raio e a espessura")
        self.outro_lado = QCheckBox("Dobrar a outra parte", toolTip="Sem marcar, a parte menor sai do plano e a maior fica no lugar")
        self.corte = CampoEscolha([(x, x) for x in (*DE_CANTO, SOLDA)], next(iter(DE_CANTO)))
        self.medida = CampoNumerico("comprimento", 0.02, minimo=0.001, **mm)
        self.outra = CampoNumerico("comprimento", None, minimo=0.001, obrigatorio=False, **mm)
        self.outra.setToolTip("Ao longo do outro lado do canto. Vazia: igual à primeira")
        self.angulo_da_solda = CampoNumerico("angulo", math.radians(45.0), minimo=math.radians(5.0), maximo=math.radians(70.0), casas=1)
        self.nariz = CampoNumerico("comprimento", 0.002, minimo=0.0, unidade="mm", casas=1)
        self.nariz.setToolTip("A espessura que fica sem chanfro")
        self.face = CampoEscolha([(x, x) for x in ps.FACES_DO_CHANFRO], ps.CHANFRO_NA_FRENTE)
        self.todos_os_cantos = QCheckBox("Todos da chapa")
        self.furo = CampoEscolha([(x, x) for x in tc.FUROS], tc.POUCO_ALONGADO)
        self.comprimento = CampoNumerico("comprimento", 0.04, minimo=0.005, **mm)
        self.comprimento.setToolTip("Total, de ponta a ponta do furo")
        self.direcao = CampoNumerico("angulo", 0.0, casas=1)
        self.direcao.setToolTip("Do comprimento do furo, a partir do eixo horizontal da chapa. No perfil, 0° ao longo da peça ou 90° atravessado; na chapa de ligação, 0° ou 90°")
        self.todos_os_furos = QCheckBox("Todos os furos da peça", checked=True)
        self.quanto = CampoNumerico("comprimento", 0.01, **mm)
        self.quanto.setToolTip("Negativa encolhe")
        self.que_furo = CampoEscolha([(x, x) for x in (ABRIR, FECHAR)], ABRIR)
        self.diametro = CampoNumerico("comprimento", 0.021, minimo=0.003, maximo=1.0, unidade="mm", casas=1)
        self.furo_x, self.furo_y = (CampoNumerico("comprimento", None, minimo=0.0, obrigatorio=False, unidade="mm", casas=1) for _ in "xy")
        for campo, rumo in ((self.furo_x, "X"), (self.furo_y, "Y")):
            campo.setToolTip(f"Da borda ao centro do furo, na linha {rumo} da prévia. O clique na chapa preenche, de 5 em 5 mm")
        self.boca = CampoNumerico("comprimento", None, minimo=0.004, maximo=0.3, obrigatorio=False, unidade="mm", casas=1)
        self.boca.setToolTip("Na face da chapa. Vazia: a da cabeça do parafuso do furo (ASME B18.3)")
        self.cone = CampoNumerico("angulo", math.radians(tc.ANGULO_DO_ESCAREADO), minimo=math.radians(30.0), maximo=math.radians(150.0), casas=1)
        self.cone.setToolTip("Do cone inteiro: 82° na cabeça em polegadas, 90° na métrica")
        self.face_da_boca = CampoEscolha([(x, x) for x in tc.FACES_DA_BOCA], tc.FACE_DA_CABECA)
        self.todos_a_escarear = QCheckBox("Todos os furos da chapa", checked=True)
        self.recorte = CampoEscolha([(x, x) for x in (RETANGULO, CIRCULO, EM_VOLTA)], RETANGULO)
        self.largura, self.altura_do_recorte = (CampoNumerico("comprimento", 0.1, minimo=0.001, **mm) for _ in "xy")
        self.diametro_do_recorte = CampoNumerico("comprimento", 0.1, minimo=0.005, **mm)
        self.recorte_x, self.recorte_y = (CampoNumerico("comprimento", None, minimo=0.0, obrigatorio=False, unidade="mm", casas=1) for _ in "xy")
        for campo, rumo in ((self.recorte_x, "X"), (self.recorte_y, "Y")):
            campo.setToolTip(f"Da borda ao centro do recorte, na linha {rumo} da prévia. O clique na chapa preenche, de 5 em 5 mm")
        self.giro = CampoNumerico("angulo", 0.0, casas=1)
        self.giro.setToolTip("Da largura do recorte, a partir do eixo horizontal da chapa")
        self.em_volta = CampoEscolha([(x, x) for x in rc.FORMAS_EM_VOLTA], rc.CONTORNO_REAL)
        self.folga_em_volta = CampoNumerico("comprimento", 0.002, minimo=0.0, maximo=0.5, unidade="mm", casas=1)
        self.folga_em_volta.setToolTip("Entre a peça e a chapa, em toda a volta")
        self.raio_do_recorte = CampoNumerico("comprimento", 0.0, minimo=0.0, maximo=0.5, unidade="mm", casas=1)
        self.raio_do_recorte.setToolTip("Nos cantos do recorte; zero deixa o canto vivo")
        self.encontro = CampoEscolha([(x, x) for x in rc.ENCONTROS], rc.RENTE)
        self.folga_do_encontro = CampoNumerico("comprimento", 0.0, minimo=0.0, maximo=0.5, unidade="mm", casas=1)
        self.folga_do_encontro.setToolTip("Entre as duas faces, para a solda")
        self.formas = {
            RECORTAR: self._forma(("Forma", self.recorte), ("Largura", self.largura), ("Altura", self.altura_do_recorte), ("Diâmetro", self.diametro_do_recorte),
                                  ("Medida X", self.recorte_x), ("Medida Y", self.recorte_y), ("Giro", self.giro), ("Contorno", self.em_volta),
                                  ("Folga", self.folga_em_volta), ("Raio nos cantos", self.raio_do_recorte)),
            ENCONTRO: self._forma(("Lado", self.encontro), ("Folga", self.folga_do_encontro)),
            FURAR: self._forma(("O quê", self.que_furo), ("Diâmetro", self.diametro), ("Medida X", self.furo_x), ("Medida Y", self.furo_y)),
            ESCAREAR: self._forma(("Boca", self.boca), ("Ângulo do cone", self.cone), ("Face", self.face_da_boca), ("", self.todos_a_escarear)),
            DIVIDIR: self._forma(("Onde", self.onde), ("Distância", self.distancia), ("Folga", self.folga)),
            JUNTAR: self._forma(("Raio interno", self.raio_da_quina)),
            DOBRAR: self._forma(("Onde", self.dobra), ("Altura da aba", self.altura), ("Distância", self.ate_a_dobra), ("Ângulo", self.angulo),
                                ("Raio interno", self.raio), ("Recuo nas pontas", self.recuo), ("", self.por_dentro), ("", self.outro_lado)),
            CHANFRAR: self._forma(("O quê", self.corte), ("Medida", self.medida), ("Outra medida", self.outra), ("Ângulo", self.angulo_da_solda),
                                  ("Nariz", self.nariz), ("Face", self.face), ("", self.todos_os_cantos)),
            OBLONGO: self._forma(("Furo", self.furo), ("Comprimento", self.comprimento), ("Direção", self.direcao), ("", self.todos_os_furos)),
            CONTORNO: self._forma(("Distância", self.quanto))}
        for caixa in self.formas.values():
            coluna.addWidget(caixa)
        coluna.addWidget(self.resumo)
        self.botao, self.botao_tirar = QPushButton("Aplicar", default=True), QPushButton("")
        self.botao.clicked.connect(self.aplicar)
        self.botao_tirar.clicked.connect(self.tirar)
        coluna.addWidget(self.botao)
        coluna.addWidget(self.botao_tirar)
        coluna.addStretch(1)

    def _forma(self, *linhas) -> QWidget:
        caixa = QWidget()
        forma = QFormLayout(caixa)
        forma.setContentsMargins(0, 6, 0, 0)
        for texto, campo in linhas:
            forma.addRow(texto, campo) if texto else forma.addRow(campo)
            sinal = next(s for s in ("escolhaAlterada", "valorAlterado", "toggled") if hasattr(campo, s))
            getattr(campo, sinal).connect(lambda *_: self._ao_mudar())
        return caixa

    def _ao_mudar(self) -> None:
        self._mostrar_campos()
        self.mudou.emit()

    def _mostrar_campos(self) -> None:
        aba, solda, canto = self.dobra.valor() == ABA, self.corte.valor() == SOLDA, DE_CANTO.get(self.corte.valor())
        abrir, recorte = self.que_furo.valor() == ABRIR, self.recorte.valor()
        for ferramenta, campo, vale in (
                *((RECORTAR, x, recorte == RETANGULO) for x in (self.largura, self.altura_do_recorte, self.giro)), (RECORTAR, self.diametro_do_recorte, recorte == CIRCULO),
                *((RECORTAR, x, recorte != EM_VOLTA) for x in (self.recorte_x, self.recorte_y)), (RECORTAR, self.raio_do_recorte, recorte != CIRCULO),
                *((RECORTAR, x, recorte == EM_VOLTA) for x in (self.em_volta, self.folga_em_volta)),
                (FURAR, self.diametro, abrir), (FURAR, self.furo_x, abrir), (FURAR, self.furo_y, abrir),
                (DIVIDIR, self.distancia, self.onde.valor() == NUM_LADO), (DOBRAR, self.altura, aba), (DOBRAR, self.recuo, aba), (DOBRAR, self.por_dentro, aba),
                (DOBRAR, self.ate_a_dobra, self.dobra.valor() == NUM_LADO), (DOBRAR, self.outro_lado, not aba), (CHANFRAR, self.medida, not solda),
                (CHANFRAR, self.outra, canto == tc.RETO), (CHANFRAR, self.angulo_da_solda, solda), (CHANFRAR, self.nariz, solda), (CHANFRAR, self.face, solda),
                (OBLONGO, self.comprimento, self.furo.valor() == tc.POR_MEDIDA), (OBLONGO, self.direcao, self.furo.valor() != tc.REDONDO)):
            self.formas[ferramenta].layout().setRowVisible(campo, vale)
        self.formas[CHANFRAR].layout().labelForField(self.medida).setText("Medida" if canto == tc.RETO else "Raio")
        self.todos_os_cantos.setText("Todos os lados da chapa" if solda else "Todos os cantos da chapa")
        self.botao_tirar.setText({DOBRAR: "Tirar as dobras", ESCAREAR: "Voltar aos furos retos"}.get(self.ferramenta, "Tirar os chanfros de solda"))
        self.botao_tirar.setVisible(self.ferramenta in (DOBRAR, ESCAREAR) or self.ferramenta == CHANFRAR and solda)
        self.botao.setText({DIVIDIR: "Dividir", JUNTAR: "Juntar", DOBRAR: "Dobrar", ESCAREAR: "Escarear", RECORTAR: "Recortar", ENCONTRO: "Ajustar",
                            FURAR: ABRIR if abrir else FECHAR}.get(self.ferramenta, "Aplicar"))

    def abrir(self, ferramenta: str) -> None:
        self.ferramenta = ferramenta
        self.titulo.setText(TITULOS[ferramenta])
        for nome, caixa in self.formas.items():
            caixa.setVisible(nome == ferramenta)
        self.resumo.clear()
        self._mostrar_campos()

    # --- o que os cliques escolhem ------------------------------------------------------------------------------------
    def por_pontos(self) -> bool:
        return {DIVIDIR: self.onde, DOBRAR: self.dobra}.get(self.ferramenta, self.quanto).valor() == DOIS_PONTOS

    def lugar(self) -> str:
        """O que se escolhe na chapa clicada: um "lado", um "canto", um "furo", um "ponto" ou, vazio, ela inteira."""
        if self.ferramenta == FURAR:
            return PONTO if self.que_furo.valor() == ABRIR else "furo"
        if self.ferramenta == RECORTAR:
            return "" if self.com_outra() else PONTO
        if self.ferramenta == ENCONTRO:
            return "lado"
        if self.ferramenta == ESCAREAR:
            return "" if self.todos_a_escarear.isChecked() else "furo"
        if self.ferramenta == DIVIDIR:
            return "lado" if self.onde.valor() == NUM_LADO else ""
        if self.ferramenta == DOBRAR:
            return "" if self.por_pontos() else "lado"
        if self.ferramenta == CHANFRAR and not self.todos_os_cantos.isChecked():
            return "lado" if self.corte.valor() == SOLDA else "canto"
        return "furo" if self.ferramenta == OBLONGO and not self.todos_os_furos.isChecked() else ""

    def com_outra(self) -> bool:
        """Depois da chapa, os cliques escolhem a outra peça."""
        return self.ferramenta == ENCONTRO or self.ferramenta == RECORTAR and self.recorte.valor() == EM_VOLTA

    def ponto(self) -> tuple:
        """Os campos das duas medidas do lugar clicado."""
        return (self.recorte_x, self.recorte_y) if self.ferramenta == RECORTAR else (self.furo_x, self.furo_y)

    def um_so(self) -> bool:
        """Um lado, ou o ponto do furo, de uma chapa por vez."""
        return self.lugar() == PONTO or self.lugar() == "lado" and self.ferramenta in (DIVIDIR, DOBRAR, ENCONTRO)

    def instrucao(self, papel: str) -> str:
        if papel == PONTOS:
            return "Marque dois pontos da linha."
        lugar = self.lugar()
        if self.ferramenta == OBLONGO:
            return "Clique na chapa ou no perfil, perto de cada furo. Outro clique tira." if lugar else "Clique nas chapas e nos perfis para pôr e tirar."
        if self.com_outra():
            return ("Clique na chapa, perto do lado que vai andar, e depois na outra peça." if lugar else
                    "Clique na chapa e depois nas peças que passam por ela.") + " Outro clique na chapa troca a escolha."
        if lugar == PONTO:
            return f"Clique na chapa, no lugar do {'recorte' if self.ferramenta == RECORTAR else 'furo'}, e acerte as medidas."
        if self.ferramenta == DOBRAR:
            return "Clique na chapa, perto do lado." if lugar else "Clique na chapa e marque dois pontos da linha."
        if lugar:
            return {"lado": "Clique na chapa, perto do lado.", "canto": "Clique na chapa, perto de cada canto.",
                    "furo": "Clique na chapa, perto de cada furo."}[lugar] + (" Outro clique tira." if not self.um_so() else "")
        return CLIQUE.get(self.ferramenta, "Clique nas chapas para pôr e tirar. Uma janela no 3D pega várias.")

    def valido(self) -> bool:
        campos = {DIVIDIR: (self.distancia, self.folga), JUNTAR: (self.raio_da_quina,), CHANFRAR: (self.medida, self.outra, self.angulo_da_solda, self.nariz),
                  DOBRAR: (self.altura, self.ate_a_dobra, self.angulo, self.raio, self.recuo), OBLONGO: (self.comprimento, self.direcao), CONTORNO: (self.quanto,),
                  FURAR: (self.diametro, self.furo_x, self.furo_y), ESCAREAR: (self.boca, self.cone), ENCONTRO: (self.folga_do_encontro,),
                  RECORTAR: (self.largura, self.altura_do_recorte, self.diametro_do_recorte, self.recorte_x, self.recorte_y, self.giro, self.folga_em_volta, self.raio_do_recorte)}
        forma = self.formas[self.ferramenta].layout()
        return all(c.valido() for c in campos[self.ferramenta] if forma.isRowVisible(c))


def _mm(v) -> float | None:
    return None if v is None else round(1000 * v, 3)


def _graus(v) -> float:
    return round(math.degrees(v), 4)


class ModoChapas:
    """A parte da janela da vista de trabalho que trabalha as chapas; vem antes de `ajuste.ModoAjuste`, de que usa os cliques."""

    def _barra_das_chapas(self, grupo) -> QToolBar:
        barra = QToolBar("Chapas")
        barra.setMovable(False)
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for nome in FERRAMENTAS:
            curto = {DOBRAR: "Dobrar", CONTORNO: "Ampliar chapa", FURAR: "Furar", ESCAREAR: "Escarear"}.get(nome, TITULOS[nome])
            acao = grupo.addAction(QAction(icone(DESENHOS[nome]), curto, self, checkable=True, toolTip=f"{TITULOS[nome]}. {DICAS[nome]}"))
            acao.triggered.connect(lambda _=False, n=nome: self.usar(n))
            barra.addAction(acao)
            self.acoes[nome] = acao
        return barra

    def _montar_painel_das_chapas(self) -> None:
        self.lugares: dict[str, dict[int, tuple]] = {}         # chapa → {lado, canto ou furo: (x, y) do clique na chapa aberta}
        self.painel_chapas = PainelChapas()
        self.painel_chapas.mudou.connect(self._campos_das_chapas)
        self.painel_chapas.aplicar.connect(self.aplicar_ajuste)
        self.painel_chapas.tirar.connect(self.tirar_das_chapas)
        self.painel_chapas.fechar.connect(lambda: self.usar(qd.SELECIONAR))
        self.painel_chapas.hide()

    @property
    def _em_chapas(self) -> bool:
        return self.ajuste in FERRAMENTAS

    # --- a ferramenta -------------------------------------------------------------------------------------------------
    def _usar_ajuste(self, ferramenta: str) -> None:
        if ferramenta not in FERRAMENTAS:
            super()._usar_ajuste(ferramenta)
            return
        self.macro, self.tipo_da_macro = None, ""
        self.painel.hide()
        self.painel_pecas.hide()
        self.quadro_3d.nos_escolhidos = []
        self.ajuste, self.lugares = ferramenta, {}
        self.escolhido = {PECAS: list(self._servem_no_ajuste(self.selecao)), PONTOS: [], LIMITE: []}
        self.acoes[ferramenta].setChecked(True)
        self.painel_chapas.abrir(ferramenta)
        self.painel_chapas.show()
        self._campos_das_chapas()
        self._mostrar_ou_nao_propriedades()

    def _largar_ajuste(self) -> None:
        self.painel_chapas.hide()
        self.lugares = {}
        super()._largar_ajuste()

    def _campos_das_chapas(self) -> None:
        if not self._em_chapas:
            return
        lugar = self.painel_chapas.lugar()
        if getattr(self, "_lugar_de_antes", "") != (self.ajuste, lugar):             # o que estava clicado era outra coisa
            self._lugar_de_antes, self.lugares, self.escolhido[LIMITE] = (self.ajuste, lugar), {}, []
        if self.painel_chapas.com_outra():
            self.escolhido[PECAS] = self.escolhido[PECAS][:1]
        if not self.painel_chapas.por_pontos():
            self.escolhido[PONTOS] = []
        self._usar_papel(PONTOS if self.painel_chapas.por_pontos() and self.escolhido[PECAS] and not self.escolhido[PONTOS] else PECAS)

    def _usar_papel(self, papel: str) -> None:
        if not self._em_chapas:
            super()._usar_papel(papel)
            return
        self.papel = papel
        self.quadro.definir_ferramenta(qd.AJUSTE_2 if papel == PONTOS else qd.AJUSTE)
        self._mostrar_ajuste()

    def _reler_ajuste(self) -> None:
        if not self._em_chapas:
            super()._reler_ajuste()
            return
        chapas = self._servem_no_ajuste(self.escolhido[PECAS])
        self.escolhido[PECAS] = list(chapas)
        self.escolhido[LIMITE] = [i for i in self.escolhido[LIMITE] if i in ps.pecas(self.edificio)] if chapas else []
        self.lugares = {i: ks for i, ks in self.lugares.items() if i in chapas}
        self._mostrar_ajuste()

    def _mostrar_ajuste(self) -> None:
        if not self._em_chapas:
            super()._mostrar_ajuste()
            return
        p, ids = self.painel_chapas, self.escolhido[PECAS]
        self.definir_selecao([*ids, *self.escolhido.get(LIMITE, ())])
        p.como.setText(p.instrucao(self.papel))
        self.rotulo_instrucao.setText(p.como.text() + " Esc sai.")
        p.escolha.setText(self._o_que_esta_escolhido())
        previa, pode, texto = [], False, ""
        try:
            dif, fora = self._diferenca_do_ajuste()
            pode, previa = True, self._linhas_da_previa(dif)
            texto = self._resumo_do_ajuste(dif, fora)
        except (cm.ComandoRecusado, cd.DobraInvalida) as recusa:
            texto = f"{str(recusa)[:1].upper()}{str(recusa)[1:]}." if str(recusa) else ""
        if self.ajuste == OBLONGO and p.furo.valor() != tc.REDONDO:
            texto += ("\n" if texto else "") + AVISO_DO_OBLONGO
        if self.ajuste == ESCAREAR:
            texto += ("\n" if texto else "") + AVISO_DO_ESCAREADO
        p.resumo.setText(texto)
        p.botao.setEnabled(pode)
        p.botao_tirar.setEnabled(any({DOBRAR: c.dobras, ESCAREAR: c.escareados}.get(self.ajuste, c.bordas) for c in self._chapas_escolhidas()))
        self.quadro_plano.previa = self.quadro_3d.previa = self.posicao.previa = previa
        self._mostrar_scu()
        self.quadro.update()
        self.posicao.update()

    def _mostrar_scu(self) -> None:
        super()._mostrar_scu()
        if self.ajuste == DIVIDIR and self.painel_chapas.onde.valor() == NO_SCU:
            for quadro in (self.quadro_plano, self.quadro_3d):
                quadro.scu, quadro.scu_em_uso = self.scu, True
                quadro.update()

    def _servem_no_ajuste(self, ids) -> dict[str, object]:
        """{id: objeto}, na ordem dada: as chapas e, no furo oblongo, também os perfis que têm furos de parafuso (AS.7c)."""
        chapas, saida = {c.id: c for c in self.edificio.chapas_metalicas}, {}
        for i in filter(None, ids):
            if i in chapas:
                saida[i] = chapas[i]
            elif self.ajuste == OBLONGO and pa.furos_dos_grupos(self.edificio, i):
                saida[i] = cm.localizar(self.edificio, i)[3]
        return saida

    def _chapas_escolhidas(self) -> list:
        chapas = {c.id: c for c in self.edificio.chapas_metalicas}
        return [chapas[i] for i in self.escolhido.get(PECAS, ()) if i in chapas]

    def _o_que_esta_escolhido(self) -> str:
        chapas, lugar = list(self._servem_no_ajuste(self.escolhido.get(PECAS, ())).values()), self.painel_chapas.lugar()
        if not chapas:
            return "Nenhuma chapa ou perfil com furos." if self.ajuste == OBLONGO else "Nenhuma chapa escolhida."
        nomes = ", ".join(c.nome for c in chapas[:4]) + (f" e mais {len(chapas) - 4}" if len(chapas) > 4 else "")
        if lugar == PONTO:
            return f"{nomes}: medidas da borda ao centro do furo"
        if self.painel_chapas.com_outra():
            pecas = ps.pecas(self.edificio)
            outras = [getattr(pecas[i][1], "nome", "") for i in self.escolhido.get(LIMITE, ()) if i in pecas]
            if lugar and not self.lugares.get(chapas[0].id):
                return f"{nomes}: falta clicar perto do lado"
            return f"{nomes}; {'encontra' if lugar else 'passa'}: {', '.join(outras) or 'falta clicar na outra peça'}"
        n = sum(len(self.lugares.get(c.id, ())) for c in chapas)
        if not lugar:
            return nomes
        return f"{nomes}: {n} {lugar if n == 1 else {'furo': 'furos'}.get(lugar, lugar + 's')}" if n else f"{nomes}: falta clicar perto do {lugar}"

    # --- cliques ------------------------------------------------------------------------------------------------------
    def _pecas_do_ajuste(self, ids, janela: bool = False) -> None:
        if not self._em_chapas:
            super()._pecas_do_ajuste(ids, janela)
            return
        chapas = self._servem_no_ajuste(ids)
        if self.painel_chapas.com_outra() and self._outra_peca(ids, janela):
            return
        servem, lugar = list(chapas), self.painel_chapas.lugar()
        if not servem:
            if any(ids):
                self.avisar("Escolha uma chapa ou um perfil com furos de parafuso." if self.ajuste == OBLONGO else "Escolha chapas lançadas no modelo.")
            return
        atuais = self.escolhido[PECAS]
        if lugar:
            if janela:
                self.avisar(f"Clique perto do {lugar}, uma chapa de cada vez, ou marque «{self.painel_chapas.todos_os_furos.text() if lugar == 'furo' else self.painel_chapas.todos_os_cantos.text()}»."
                            if not self.painel_chapas.um_so() else "Clique na chapa, perto do lado.")
                return
            i = servem[0]
            achado = self._lugar_clicado(chapas[i], lugar)
            if achado is None:
                self.avisar(f"{chapas[i].nome} não tem furos." if lugar == "furo" else f"Gire a vista: {chapas[i].nome} está de perfil.")
                return
            k, onde = achado
            if lugar == PONTO:
                for campo, v in zip(self.painel_chapas.ponto(), (a - b for a, b in zip(onde, tc.canto(chapas[i])))):
                    campo.definir_valor(max(0.0, round(v / PASSO_DO_FURO) * PASSO_DO_FURO))
            if self.painel_chapas.um_so():
                self.lugares, self.escolhido[PECAS] = {i: {k: onde}}, [i]
            else:
                meus = self.lugares.setdefault(i, {})
                if k in meus:
                    del meus[k]
                else:
                    meus[k] = onde
                self.escolhido[PECAS] = [*(x for x in atuais if x != i and self.lugares.get(x)), *([i] if meus else [])]
        elif self.ajuste == DOBRAR:                          # por dois pontos, uma de cada vez
            self.escolhido[PECAS] = servem[:1]
        else:
            self.escolhido[PECAS] = [i for i in atuais if i not in servem] if set(servem) <= set(atuais) else [*atuais, *(i for i in servem if i not in atuais)]
        self._campos_das_chapas()

    def _outra_peca(self, ids, janela: bool) -> bool:
        """MET.42b: com a chapa já escolhida, o clique noutra peça de aço a põe ou tira; o clique na chapa volta a escolhê-la."""
        minha, pecas = self.escolhido[PECAS], ps.pecas(self.edificio)
        if not minha:
            return False
        outras = [i for i in ids if i in pecas and i not in minha]
        if not outras:
            if any(i in minha for i in ids) and not self.painel_chapas.lugar():          # solta a chapa
                self.escolhido[PECAS], self.escolhido[LIMITE] = [], []
                self._campos_das_chapas()
                return True
            return not any(i in minha for i in ids)
        if self.painel_chapas.lugar() and not self.lugares.get(minha[0]):                # falta o lado: o clique é noutra chapa
            return False
        ja = self.escolhido[LIMITE]
        if self.ajuste == ENCONTRO:
            self.escolhido[LIMITE] = outras[:1]
        elif janela:
            self.escolhido[LIMITE] = list(dict.fromkeys([*ja, *outras]))
        else:
            self.escolhido[LIMITE] = [i for i in ja if i != outras[0]] if outras[0] in ja else [*ja, outras[0]]
        self._campos_das_chapas()
        return True

    def _lugar_clicado(self, c, lugar: str) -> tuple[int, tuple[float, float]] | None:
        """(número, ponto na chapa aberta) do lado, canto ou furo que na tela está mais perto do clique."""
        chapa = isinstance(c, ps.ChapaMetalica)
        onde, n = self.quadro.onde_clicou, len(c.contorno) if chapa else 0

        def longe(p) -> float:
            q = self.quadro._ponto_na_tela(c.ponto(*p) if chapa else p)  # noqa: SLF001
            return math.hypot(q.x() - onde.x(), q.y() - onde.y())
        if lugar == "lado":
            pontos = [(k, tuple(a + (b - a) * (j + 0.5) / 24 for a, b in zip(c.contorno[k], c.contorno[(k + 1) % n]))) for k in range(n) for j in range(24)]
        elif lugar == PONTO:
            achado = self._ponto_clicado(c)
            return None if achado is None else (0, achado)
        elif lugar == "canto":
            pontos = list(enumerate(map(tuple, c.contorno)))
        elif not chapa:
            pontos = list(enumerate(p for _g, p, _d in pa.furos_dos_grupos(self.edificio, c.id)))
        else:
            furos = (*pa.furos_da_chapa(self.edificio, c), *(() if self.ajuste == ESCAREAR else pa.com_os_oblongos(self.edificio, c).oblongos),
                     *(map(tc.dentro_da_abertura, c.aberturas) if self.ajuste == FURAR else ()))
            pontos = list(enumerate(f[:2] for f in furos))
        return min(pontos, key=lambda x: longe(x[1]), default=None)

    def _ponto_clicado(self, c) -> tuple[float, float] | None:
        """O ponto da chapa aberta que aparece embaixo do cursor; None na chapa vista de perfil."""
        from shapely.geometry import Point, Polygon
        alvo, dentro = self.quadro.onde_clicou, Polygon(c.contorno).buffer(1e-9)

        def na_tela(q) -> np.ndarray:
            t = self.quadro._ponto_na_tela(c.ponto(*map(float, q)))  # noqa: SLF001
            return np.array([t.x() - alvo.x(), t.y() - alvo.y()])
        x0, y0, x1, y1 = dentro.bounds
        malha = [q for x in np.linspace(x0, x1, 25) for y in np.linspace(y0, y1, 25) if dentro.covers(Point(q := (x, y)))]
        ponto, passo = np.array(min(malha, key=lambda q: float(np.linalg.norm(na_tela(q))))), 1e-4
        for _ in range(8):                                   # da malha ao ponto certo, com a inclinação da tela ali
            erro = na_tela(ponto)
            J = np.column_stack([(na_tela(ponto + passo * d) - erro) / passo for d in np.eye(2)])
            if abs(np.linalg.det(J)) < 1e-4 * float(np.linalg.norm(J)) ** 2:
                return None
            novo = ponto - np.linalg.solve(J, erro)
            if not dentro.covers(Point(novo)):
                break
            ponto = novo
        return float(ponto[0]), float(ponto[1])

    def _pontos_do_ajuste(self, pontos) -> None:
        if not self._em_chapas:
            super()._pontos_do_ajuste(pontos)
            return
        self.escolhido[PONTOS] = [tuple(p) for p in pontos]
        self._usar_papel(PECAS)

    # --- o que vai sair -----------------------------------------------------------------------------------------------
    def _linha_marcada(self, c):
        """Na vista plana, o corte é perpendicular ao desenho; no 3D, à chapa."""
        if len(self.escolhido[PONTOS]) != 2:
            raise cm.ComandoRecusado("marque dois pontos da linha")
        return tc.linha_por_pontos(c, *self.escolhido[PONTOS], None if self.em_3d or self.vista is None else self.vista.normal)

    def _diferenca_do_ajuste(self):
        if not self._em_chapas:
            return super()._diferenca_do_ajuste()
        p, e, ids, fora, f = self.painel_chapas, self.edificio, self.escolhido[PECAS], [], self.ajuste
        if not p.valido():
            raise cm.ComandoRecusado("corrija os valores marcados")
        lugar = p.lugar()
        if lugar == PONTO:
            if len(ids) != 1 or None in (x := p.ponto()[0].valor(), y := p.ponto()[1].valor()):
                raise cm.ComandoRecusado("escolha uma chapa só" if len(ids) > 1 else "")
            x0, y0 = tc.canto(self._chapas_escolhidas()[0])
            if f == RECORTAR:
                redondo = p.recorte.valor() == CIRCULO
                forma = rc.circulo(x0 + x, y0 + y, p.diametro_do_recorte.valor()) if redondo else \
                    rc.retangulo(x0 + x, y0 + y, p.largura.valor(), p.altura_do_recorte.valor(), _graus(p.giro.valor()))
                return rc.recortar(e, ids[0], forma, 0.0 if redondo else p.raio_do_recorte.valor()), fora
            return tc.furar(e, ids[0], [(x0 + x, y0 + y)], _mm(p.diametro.valor())), fora
        ids = [i for i in ids if self.lugares.get(i)] if lugar else ids
        if not ids or p.com_outra() and not self.escolhido[LIMITE]:
            raise cm.ComandoRecusado("")
        if f == RECORTAR:
            return rc.recortar_em_volta(e, ids[0], self.escolhido[LIMITE], p.folga_em_volta.valor(), p.em_volta.valor(), p.raio_do_recorte.valor()), fora
        if f == ENCONTRO:
            return rc.encontrar(e, ids[0], self.escolhido[LIMITE][0], p.encontro.valor(), next(iter(self.lugares[ids[0]])), p.folga_do_encontro.valor()), fora
        if f == JUNTAR:
            return tc.juntar(e, ids, _mm(p.raio_da_quina.valor())), fora
        if f == CONTORNO:
            return tc.ampliar(e, ids, p.quanto.valor(), fora), fora
        if f == DIVIDIR:
            def linha(c):
                if p.onde.valor() == NUM_LADO:
                    return tc.linha_paralela(c, next(iter(self.lugares[c.id])), p.distancia.valor())
                return self._linha_marcada(c) if p.onde.valor() == DOIS_PONTOS else tc.linha_do_plano(c, self.scu)
            return tc.dividir(e, ids, linha, p.folga.valor(), fora), fora
        if f == DOBRAR:
            c, angulo, raio = self._chapas_escolhidas()[0], _graus(p.angulo.valor()), _mm(p.raio.valor())
            if p.dobra.valor() == ABA:
                [(lado, onde)] = self.lugares[c.id].items()
                return tc.criar_aba(e, c.id, lado, p.altura.valor(), angulo, raio, p.recuo.valor(), p.por_dentro.isChecked(), onde), fora
            linha = self._linha_marcada(c) if p.por_pontos() else tc.linha_paralela(c, next(iter(self.lugares[c.id])), p.ate_a_dobra.valor())
            return tc.dobrar(e, c.id, linha, angulo, raio, p.outro_lado.isChecked()), fora
        lugares = {i: sorted(self.lugares[i]) for i in ids} if lugar else None
        if f == CHANFRAR:
            if p.corte.valor() == SOLDA:
                return tc.chanfrar_lados(e, ids, _graus(p.angulo_da_solda.valor()), _mm(p.nariz.valor()), p.face.valor(), lugares, puladas=fora), fora
            tipo = DE_CANTO[p.corte.valor()]
            return tc.chanfrar_cantos(e, ids, tipo, p.medida.valor(), p.outra.valor() if tipo == tc.RETO else None, lugares, fora), fora
        perto = {i: [self.lugares[i][k] for k in ks] for i, ks in lugares.items()} if lugares else None
        if f == FURAR:
            return tc.tirar_furos(e, ids, perto, fora), fora
        if f == ESCAREAR:
            return tc.escarear(e, ids, _mm(p.boca.valor()), _graus(p.cone.valor()), p.face_da_boca.valor(), perto, puladas=fora), fora
        return tc.alongar_furos(e, ids, p.furo.valor(), _graus(p.direcao.valor()), _mm(p.comprimento.valor()), perto, fora), fora

    def _grupos_mudados(self, dif) -> list[tuple]:
        """[(grupo de parafusos como fica, id da peça)] em que o furo muda de forma."""
        return [(x.depois, i) for x in dif.alterados if x.tipo == "ParafusosMetalicos"
                for i in dict.fromkeys(o[0] for o in (*x.antes.oblongos, *x.depois.oblongos)) if x.antes.oblongo_em(i) != x.depois.oblongo_em(i)]

    def _linhas_da_previa(self, dif) -> list:
        if not self._em_chapas:
            return super()._linhas_da_previa(dif)
        chapas = [o for x in (*dif.criados, *dif.alterados) if isinstance(o := x.objeto if x.objeto is not None else x.depois, ps.ChapaMetalica)]
        linhas = [(a, b) for g, i in self._grupos_mudados(dif) for volta in pa.contornos_no_grupo(self.edificio, g, i) for a, b in zip(volta, [*volta[1:], volta[0]])]
        for c in chapas:
            bocas = pa.escareados_da_chapa(self.edificio, c)
            vazios = [*pa.contornos_dos_oblongos(c), *pa.aneis_dos_escareados(c, bocas),
                      *(cd.oblongo(x, y, d, d, 0.0) for x, y, d in c.furos if not any(math.dist((x, y), b[:2]) < 0.002 for b in bocas))]
            linhas += [(tuple(map(float, a)), tuple(map(float, b))) for a, b in cd.corpo(c, vazios).linhas]
        p = self.painel_chapas
        if p.lugar() == PONTO and not chapas[0].dobras:        # as duas medidas, dos lados ao centro
            c, (x0, y0), z = chapas[0], tc.canto(chapas[0]), max(chapas[0].faixa)
            x, y = (o + campo.valor() for o, campo in zip((x0, y0), p.ponto()))
            tracos = [((x0, y), (x, y)), ((x, y0), (x, y))]
            for tracado, (mx, my) in ((LETRA_X, ((x0 + x) / 2, y + 0.6 * LETRA)), (LETRA_Y, (x + 0.8 * LETRA, (y0 + y) / 2))):
                tracos += [tuple((mx + a * LETRA, my + b * LETRA) for a, b in t) for t in tracado]
            linhas += [tuple(tuple(map(float, c.ponto(*q, z))) for q in t) for t in tracos]
        return linhas

    def _resumo_do_ajuste(self, dif, fora) -> str:
        if not self._em_chapas:
            return super()._resumo_do_ajuste(dif, fora)
        chapas = [o for x in (*dif.alterados, *dif.criados) if isinstance(o := x.objeto if x.objeto is not None else x.depois, ps.ChapaMetalica)]
        linhas = []
        for c in chapas[:4]:
            a, b = (formatar_numero(m := round(1000 * v, 1), 0 if m == int(m) else 1) for v in c.medidas)
            linhas.append(f"{c.nome}: {a} × {b} mm{', aberta' if c.dobras else ''}, {formatar_numero(ps.massa(self.edificio, ps.CHAPA, c), 1)} kg"
                          + "".join(f", bisel de {formatar_numero(abs(g), 1)}°" for _k, g in c.biseis if self.ajuste == ENCONTRO))
        for g, i in self._grupos_mudados(dif):               # AS.7c
            forma, furos = g.oblongo_em(i), [f for f in pa.furos_dos_grupos(self.edificio, i) if f[0].id == g.id]
            largura, nome = furos[0][2] if furos else 0.0, getattr(cm.localizar(self.edificio, i)[3], "nome", "")
            medida = f"{formatar_numero(largura, 0 if largura == int(largura) else 1)}"
            linhas.append(f"{nome}: {len(furos)} furos de {medida} × {formatar_numero(forma[0], 0 if forma[0] == int(forma[0]) else 1)} mm, "
                          + f"{(NA_CHAPA if isinstance(cm.localizar(self.edificio, i)[3], ps.ChapaMetalica) else NO_PERFIL)[forma[1]]}" if forma else f"{nome}: {len(furos)} furos redondos de {medida} mm")
        if self.ajuste == ESCAREAR and chapas:
            novas = sorted({(b, ps.fundo_do_escareado(d, b, a)) for c in chapas for _x, _y, d, b, a, _f in pa.escareados_da_chapa(self.edificio, c)})
            linhas += [f"boca de {formatar_numero(b, 0 if b == int(b) else 1)} mm e cone de {formatar_numero(h, 1)} mm" for b, h in novas]
        texto = "; ".join(linhas) + (f" e mais {len(chapas) - 4}" if len(chapas) > 4 else "") + "."
        return texto + (f" {len(fora)} de fora: {fora[0]}." if fora else "")

    # --- aplicar ------------------------------------------------------------------------------------------------------
    def aplicar_ajuste(self) -> bool:
        if not self._em_chapas:
            return super().aplicar_ajuste()
        try:
            dif, fora = self._diferenca_do_ajuste()
        except (cm.ComandoRecusado, cd.DobraInvalida) as recusa:
            self.avisar(f"Não feito: {recusa}." if str(recusa) else "Escolha as chapas antes.")
            return False
        return self._feito_nas_chapas(dif, f"{FEITO[self.ajuste]}: {self._resumo_do_ajuste(dif, fora)}")

    def tirar_das_chapas(self) -> bool:
        ids = [c.id for c in self._chapas_escolhidas()]
        try:
            perto = {i: list(self.lugares[i].values()) for i in ids if self.lugares.get(i)} if self.painel_chapas.lugar() else None
            dif = tc.desdobrar(self.edificio, ids) if self.ajuste == DOBRAR else \
                tc.escarear(self.edificio, ids if perto is None else list(perto), perto=perto, tirar=True) if self.ajuste == ESCAREAR else \
                tc.chanfrar_lados(self.edificio, ids, tirar=True)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False
        return self._feito_nas_chapas(dif, {DOBRAR: "Dobras tiradas: a chapa ficou aberta.",
                                            ESCAREAR: "Os furos voltaram a ser retos."}.get(self.ajuste, "Chanfros de solda tirados."))

    def _feito_nas_chapas(self, dif, texto: str) -> bool:
        ficam = [] if self.ajuste in (DIVIDIR, CONTORNO) or self.painel_chapas.com_outra() else list(self.escolhido[PECAS])
        self.lugares, self.escolhido[PONTOS], self.escolhido[LIMITE] = {}, [], []
        self.escolhido[PECAS] = ficam
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.recarregar()
        self.painel_chapas.ponto()[0].definir_valor(None)    # o próximo furo costuma ficar na mesma altura
        self._campos_das_chapas()
        self.avisar(texto)
        return True
