"""MET.14j: os campos do contraventamento na calculadora «Ligação metálica»: a chapa de nó no canto, o cruzamento do X e a ponta da barra redonda com o esticador."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel

from estructo import unidades as un
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.materiais import aco as buscar_aco
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

CONTRA, FUROS, REDONDA, CRUZAMENTO, SEGUNDA = "contra", "contra_furos", "redonda", "cruzamento", "segunda"
RAIZ2 = math.sqrt(2)
CANTO, NA_BASE = "canto", "canto_da_base"
UMA_REDONDA = "1 Ø"
# barra, perfil, ângulo, parafusos e peças de partida de cada tabela de diagonais
DE_PARTIDA = {CANTO: (("D1", 'L 2.1/2" × 1/4"', "45", "3", "2 L"),), NA_BASE: (("D1", 'L 2.1/2" × 1/4"', "50", "3", "2 L"),), lt.CONTORNO: (("D1", 'L 2.1/2" × 1/4"', "45", "3", "2 L"),),
              cv.POR_CHAPA: (("D1", 'L 2.1/2" × 1/4"', "45", "3", "2 L"), ("D2", 'L 2.1/2" × 1/4"', "-45", "3", "2 L")),
              cv.POR_PARAFUSO: (("D1", 'L 2.1/2" × 1/4"', "45", "1", "1 L"), ("D2", 'L 2.1/2" × 1/4"', "-45", "1", "1 L"))}
MAXIMO = {CANTO: 2, NA_BASE: 2, lt.CONTORNO: 1, cv.POR_CHAPA: 2, cv.POR_PARAFUSO: 2}
NOTA_DAS_BARRAS = {
    CANTO: "Ângulo com a horizontal: positivo sobe, no canto acima da viga; negativo desce, no canto abaixo dela. Cada canto leva uma diagonal.",
    NA_BASE: "Ângulo com a horizontal, medido do lado direito do pilar: 50° sobe para a direita, e 130° sobe a 50° para a esquerda. Cada lado leva uma diagonal.",
    lt.CONTORNO: "Ângulo com o eixo da primeira viga, em planta.",
    cv.POR_CHAPA: "Ângulo com a horizontal. A primeira diagonal passa inteira; a segunda é interrompida na chapa.",
    cv.POR_PARAFUSO: "Ângulo com a horizontal. As duas passam inteiras, costas com costas, com um parafuso no meio."}
NOTA_CANTO = ("Contraventamento (D-3354): cada diagonal tem força só no eixo dela, positiva de tração, e a componente que ela põe na viga e no pilar tem de estar nos esforços deles. "
              "A rigidez da ligação é medida sem a força das diagonais. A flambagem da chapa de nó supõe a diagonal presa para fora do plano; a da diagonal é conferida no dimensionamento dela.")
NOTA_CONTORNO = ("Chapa em volta do pilar (D-4021): a chapa não toca o pilar, e a força da diagonal vai para as duas vigas. A ligação de cada viga com o pilar se confere à parte, com essa "
                 "parcela somada aos esforços da viga. A flambagem da chapa supõe a diagonal presa para fora do plano; a da diagonal é conferida no dimensionamento dela.")
NOTA_SEM_FORCA = "Diagonal sem força: {barras} em todos os casos. Digite a normal dela em «Casos de cálculo»; sem isso a ligação não foi conferida para o contraventamento."
NOTA_CRUZAMENTO = ("Cruzamento (D-3354): cada diagonal leva a força dela de uma ponta à outra. O travamento que uma dá à outra na flambagem é conferido no dimensionamento das barras.")
NOTA_REDONDA = ("Barra redonda (D-3355 e D-3356): só trabalha à tração. A resistência usual do esticador é 1,5 vez a carga de trabalho do forjado com garfo ou olhal (ASTM F1145): "
                "confira a do fabricante. Confira também a rosca e o comprimento de aperto na montagem.")


class ContraventoDaLigacao:
    """A tabela das diagonais, os esforços e os parafusos da viga são da calculadora."""

    def __init__(self, u_f: str, diametro: QComboBox, classe: QComboBox, aperto: QComboBox) -> None:
        """As três listas da calculadora, para as das diagonais serem iguais."""
        self.u_f = u_f
        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.com = QCheckBox("Com diagonais de contraventamento no canto")
        self.com.setToolTip("Uma chapa de nó soldada no pilar e na viga, ou no pilar e na placa de base, com a diagonal parafusada nela")
        self.apoio = QComboBox()
        for chave, rotulo in ((lt.MESA, "Mesa do pilar"), (lt.ALMA, "Alma do pilar")):
            self.apoio.addItem(rotulo, chave)
        self.t, self.perna = mm(3, 100, 9.5), mm(3, 40, 6)
        self.no_pilar, self.na_viga = mm(50, 3000, 250, 0), mm(50, 3000, 250, 0)
        self.no_pilar.setToolTip("Da face da viga ou da placa de base ao fim da chapa no pilar")
        self.na_viga.setToolTip("Da face do pilar ao fim da chapa na viga ou na placa de base")
        self.canto, self.folga = mm(0, 200, 25, 0), mm(3, 100, 10, 0)
        self.canto.setToolTip("O canto cortado da chapa, que livra as soldas do pilar com a viga ou a placa")
        self.folga.setToolTip("Da ponta da diagonal aos perfis")
        self.no_x, self.no_z = mm(-2000, 2000, 125, 0), mm(-2000, 2000, 0, 0)
        self.no_x.setToolTip("Da face do pilar ao encontro dos eixos, para dentro dele; «Sugerir medidas» põe esse ponto no eixo do pilar. Fora do eixo, a excentricidade entra na conta")
        self.no_z.setToolTip("Do eixo da viga ao encontro dos eixos, para o lado da diagonal; na base, do topo da placa para cima")
        self.recorte = mm(5, 200, 15, 0)
        self.recorte.setToolTip("Do recorte da chapa às faces do pilar, em toda a volta")
        self.segunda, self.aco_segunda = QComboBox(), QComboBox()
        self.segunda.setMaxVisibleItems(18)
        self.diametro, self.classe, self.aperto = QComboBox(), QComboBox(), QComboBox()
        for de, para in ((diametro, self.diametro), (classe, self.classe), (aperto, self.aperto)):
            for i in range(de.count()):
                para.addItem(de.itemText(i), de.itemData(i))
        self.entre_furos, self.ponta = mm(20, 500, 50, 0), mm(15, 300, 35, 0)
        self.ponta.setToolTip("Do último furo à ponta da diagonal e à borda da chapa")
        self.como = QComboBox()
        for chave, rotulo in cv.CRUZAMENTOS.items():
            self.como.addItem(rotulo, chave)
        # a ponta da barra redonda: os campos são os da barra escolhida
        self.qual = QComboBox()
        self.largura, self.t_ponta, self.cordao, self.perna_ponta = mm(30, 400, 80, 0), mm(3, 60, 9.5), mm(20, 600, 80, 0), mm(3, 30, 5)
        self.cordao.setToolTip("Comprimento de cada um dos quatro cordões da barra no rasgo da chapa de ponta")
        self.esticador = QCheckBox("Barra rosqueada, com esticador")
        self.esticador_rd = campo_numero(0, un.de_interna(2000, "forca", u_f), 0, 2, u_f)
        self.esticador_rd.setToolTip("Resistência de cálculo do esticador, pelo catálogo do fabricante. Zero usa a do forjado usual de mesmo diâmetro")
        self._pontas: dict[int, tuple[str, cv.PontaDaRedonda]] = {}                              # linha da tabela → (perfil, a ponta dela)
        self._lista: list[tuple[int, str, str]] = []                                              # linha, nome e perfil das redondas
        self._escrevendo = False
        self.nota_da_ponta = QLabel("A barra entra num rasgo da chapa de ponta, soldada nos dois lados do rasgo e nas duas faces. No 3D e na análise ela é quadrada, com a mesma área.")
        self.nota_da_ponta.setWordWrap(True)
        self.nota_da_ponta.setObjectName("textoSecundario")
        self.secoes = {
            CONTRA: secao_formulario("Contraventamento", "◿", (
                (None, self.com), ("Chapa na", self.apoio), ("Espessura da chapa", self.t), ("Perna da solda", self.perna), ("Comprimento no pilar", self.no_pilar),
                ("Comprimento na viga", self.na_viga), ("Folga em volta do pilar", self.recorte), ("Canto cortado", self.canto), ("Folga", self.folga), ("Encontro dos eixos, da face", self.no_x),
                ("Encontro dos eixos, em altura", self.no_z))),
            SEGUNDA: secao_formulario("Segunda viga", "I", (("Perfil", self.segunda), ("Aço", self.aco_segunda))),
            CRUZAMENTO: secao_formulario("Cruzamento", "╳", (("Ligação", self.como),)),
            FUROS: secao_formulario("Parafusos das diagonais", "⬡", (
                ("Diâmetro", self.diametro), ("Classe", self.classe), ("Aperto", self.aperto), ("Entre furos", self.entre_furos), ("Do furo à ponta", self.ponta))),
            REDONDA: secao_formulario("Barra redonda", "○", (
                ("Barra", self.qual), ("Largura da chapa de ponta", self.largura), ("Espessura", self.t_ponta), ("Solda no rasgo", self.cordao), ("Perna", self.perna_ponta),
                (None, self.esticador), ("Resistência do esticador", self.esticador_rd), (None, self.nota_da_ponta)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    def itens(self, tipo: str, pode: bool, ligado: bool) -> list[tuple[str, str]]:
        """As linhas da árvore; `pode`: a ligação recebe o contraventamento, `ligado`: tem."""
        if tipo == lt.CRUZAMENTO:
            return [(CRUZAMENTO, "Cruzamento")]
        return ([(CONTRA, "Chapa em volta do pilar" if tipo == lt.CONTORNO else "Contraventamento")] if pode or ligado else []) + ([(FUROS, "Parafusos das diagonais")] if ligado else []) + ([(REDONDA, "Barra redonda")] if ligado and self._lista else [])

    def listar_classes(self, de: QComboBox) -> None:
        """As mesmas da ligação, com a escolhida aqui."""
        atual = self.classe.currentText()
        nomes = [de.itemText(i) for i in range(de.count())]
        self.classe.blockSignals(True)
        self.classe.clear()
        for nome in dict.fromkeys((*nomes, atual)):
            self.classe.addItem(nome, nome)
        self.classe.setCurrentText(atual)
        self.classe.blockSignals(False)

    def resumos(self, ligado: bool) -> dict[str, str]:
        return {CONTRA: f"chapa de {self.t.text()}" if ligado else "sem diagonais", FUROS: f"{self.diametro.currentText()} {self.classe.currentText()}",
                REDONDA: "com esticador" if self.esticador.isChecked() else "sem esticador", SEGUNDA: self.segunda.currentText(), CRUZAMENTO: "chapa no meio" if self.como.currentData() == cv.POR_CHAPA else "um parafuso"}

    def mostrar_campos(self, tipo: str) -> None:
        base, volta = tipo == lt.BASE, tipo == lt.CONTORNO
        com = volta or self.com.isChecked()
        form = self.secoes[CONTRA].layout_conteudo.itemAt(0).layout()
        for w in (self.apoio, self.t, self.perna, self.no_pilar, self.na_viga, self.recorte, self.canto, self.folga, self.no_x, self.no_z):
            form.setRowVisible(w, com and {self.apoio: base or volta, self.recorte: volta, self.canto: not volta, self.no_x: not volta}.get(w, True))
        form.setRowVisible(self.com, not volta)
        self.secoes[CONTRA].rotulo.setText("Chapa em volta do pilar" if volta else "Contraventamento")
        for w, texto in ((self.apoio, "Primeira viga na" if volta else "Chapa na"), (self.na_viga, "Comprimento na primeira viga" if volta else "Comprimento na placa" if base else "Comprimento na viga"),
                         (self.no_pilar, "Comprimento na segunda viga" if volta else "Comprimento no pilar"), (self.folga, "Folga da diagonal às vigas" if volta else "Folga"), (self.no_z, "Chapa acima do eixo da primeira viga" if volta else "Encontro dos eixos, em altura")):
            form.labelForField(w).setText(texto)
        self.na_viga.setToolTip("Dos cordões da chapa na alma da primeira viga" if volta else "Da face do pilar ao fim da chapa na viga ou na placa de base")
        self.no_pilar.setToolTip("Dos cordões da chapa na alma da segunda viga" if volta else "Da face da viga ou da placa de base ao fim da chapa no pilar")
        self.no_z.setToolTip("Zero deixa a chapa no meio da alma da primeira viga. As duas vigas têm o topo no mesmo nível" if volta else
                             "Do eixo da viga ao encontro dos eixos, para o lado da diagonal; na base, do topo da placa para cima")
        form = self.secoes[REDONDA].layout_conteudo.itemAt(0).layout()
        form.setRowVisible(self.qual, len(self._lista) > 1)
        form.setRowVisible(self.esticador_rd, self.esticador.isChecked())

    # --- a ponta de cada barra redonda ----------------------------------------------------------------------------------
    def ponta_da(self, linha: int, perfil: str) -> cv.PontaDaRedonda:
        """A da linha da tabela; com outro diâmetro, a usual dele."""
        d = 1000 * cv.secao_redonda(perfil).h
        if linha not in self._pontas or self._pontas[linha][0] != perfil:
            self._pontas[linha] = (perfil, cv.ponta_usual(d))
        return replace(self._pontas[linha][1])

    def listar_redondas(self, barras: list[tuple[int, str, str]]) -> None:
        """(linha, nome, perfil) das redondas da tabela, para os campos serem os de uma delas."""
        for i, _, perfil in barras:
            self.ponta_da(i, perfil)
        self._pontas = {i: self._pontas[i] for i, *_ in barras}
        atual = self.qual.currentData()
        self._lista = barras
        self.qual.blockSignals(True)
        self.qual.clear()
        for i, nome, perfil in barras:
            self.qual.addItem(f"{nome} – {perfil}", i)
        self.qual.setCurrentIndex(max(self.qual.findData(atual), 0) if barras else -1)
        self.qual.blockSignals(False)
        self._mostrar_ponta()

    def _mostrar_ponta(self) -> None:
        i = self.qual.currentData()
        if i is None:
            return
        perfil, q = self._pontas[i]
        self._escrevendo = True
        for w, v in ((self.largura, q.largura), (self.t_ponta, q.t), (self.cordao, q.solda_comprimento), (self.perna_ponta, q.solda * RAIZ2),
                     (self.esticador_rd, un.de_interna(q.esticador_rd, "forca", self.u_f))):
            w.setValue(v)
        self.esticador.setChecked(q.esticador)
        usual = un.de_interna(cv.resistencia_do_esticador(next(d for d, n in cv.NOMES_REDONDAS.items() if perfil == f"Ø {n}")), "forca", self.u_f)
        self.esticador_rd.setSpecialValueText(f"usual, {un.formatar_numero(usual, 2)} {self.u_f}")
        self._escrevendo = False
        self.secoes[REDONDA].layout_conteudo.itemAt(0).layout().setRowVisible(self.esticador_rd, q.esticador)

    def _ponta_mudou(self) -> None:
        i = self.qual.currentData()
        if self._escrevendo or i is None:
            return
        perfil, q = self._pontas[i]
        # só o campo mexido: os outros têm mais casas do que a tela mostra
        novo = lambda w, antes, v: v if abs(w.value() - antes) > 0.5 * 10 ** -w.decimals() else None  # noqa: E731
        campos = {"largura": novo(self.largura, q.largura, self.largura.value()), "t": novo(self.t_ponta, q.t, self.t_ponta.value()),
                  "solda_comprimento": novo(self.cordao, q.solda_comprimento, self.cordao.value()), "solda": novo(self.perna_ponta, q.solda * RAIZ2, self.perna_ponta.value() / RAIZ2),
                  "esticador_rd": novo(self.esticador_rd, un.de_interna(q.esticador_rd, "forca", self.u_f), un.para_interna(self.esticador_rd.value(), "forca", self.u_f))}
        self._pontas[i] = (perfil, replace(q, esticador=self.esticador.isChecked(), **{k: v for k, v in campos.items() if v is not None}))
        self.secoes[REDONDA].layout_conteudo.itemAt(0).layout().setRowVisible(self.esticador_rd, self.esticador.isChecked())

    def tirar(self, linha: int) -> None:
        """A linha saiu da tabela: as pontas das de baixo sobem com elas."""
        self._pontas = {i - (i > linha): q for i, q in self._pontas.items() if i != linha}

    def esquecer_pontas(self) -> None:
        """As usuais de novo."""
        self._pontas = {}

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def da_segunda(self) -> lt.Barra:
        a = buscar_aco(self.aco_segunda.currentData())
        return lt.barra_do_perfil("Segunda viga", self.segunda.currentText(), lm.Aco(a.nome, a.fy, a.fu), 0, 0.0)

    def contra(self, tipo: str) -> cv.Contravento:
        """A chapa de nó do canto ou a que contorna o pilar."""
        furos = lt.Furacao(self.diametro.currentData(), self.classe.currentText(), atrito=self.aperto.currentData())
        return cv.Contravento(self.t.value(), self.perna.value() / RAIZ2, furos, self.entre_furos.value(), self.ponta.value(), self.folga.value(), self.no_pilar.value(), self.na_viga.value(),
                              self.canto.value(), self.no_x.value(), self.no_z.value(), self.apoio.currentData(),
                              **({"segunda": self.da_segunda(), "recorte": self.recorte.value()} if tipo == lt.CONTORNO else {}))

    def escrever(self, p: lt.Parametros) -> None:
        """Os campos de `p.contra` e as pontas das barras redondas, na ordem da tabela."""
        c = p.contra
        if c is None:                                         # a escolha fica para quando o tipo voltar a receber as diagonais
            return
        for w, dado in ((self.apoio, c.apoio), (self.como, c.como), (self.diametro, c.furos.d), (self.aperto, c.furos.atrito)):
            w.blockSignals(True)
            w.setCurrentIndex(max(w.findData(dado), 0))
            w.blockSignals(False)
        if p.tipo == lt.CRUZAMENTO:
            return
        if p.tipo != lt.CONTORNO:
            self.marcar(True)
        if self.classe.findText(c.furos.classe) < 0:                     # a que saiu da biblioteca fica na lista
            self.classe.addItem(c.furos.classe, c.furos.classe)
        self.classe.setCurrentText(c.furos.classe)
        for w, v in ((self.t, c.t), (self.perna, c.solda * RAIZ2), (self.entre_furos, c.entre_furos), (self.ponta, c.ponta), (self.folga, c.folga), (self.no_pilar, c.no_pilar),
                     (self.na_viga, c.na_viga), (self.canto, c.canto), (self.no_x, c.no_x), (self.no_z, c.no_z), (self.recorte, c.recorte)):
            w.setValue(v)
        if c.segunda is not None:
            for w, i in ((self.segunda, self.segunda.findText(c.segunda.secao.nome)), (self.aco_segunda, self.aco_segunda.findData(c.segunda.aco.nome))):
                w.blockSignals(True)
                w.setCurrentIndex(max(i, 0))
                w.blockSignals(False)
        self._pontas = {i: (d.barra.secao.nome, replace(d.redonda)) for i, d in enumerate(p.diagonais) if d.redonda}
        self.listar_redondas([(i, d.barra.nome, d.barra.secao.nome) for i, d in enumerate(p.diagonais) if d.redonda])

    def marcar(self, sim: bool) -> None:
        self.com.blockSignals(True)
        self.com.setChecked(sim)
        self.com.blockSignals(False)

    def ligar(self, mudou, sugerir, ponta) -> None:
        """`mudou`: a entrada; `sugerir`: a escolha que pede outras medidas; `ponta`: a da barra redonda. Os outros números já avisam pela calculadora."""
        for w in (self.com.toggled, self.apoio.currentIndexChanged, self.como.currentIndexChanged, self.segunda.currentIndexChanged):
            w.connect(lambda *_: sugerir())
        for w in (self.diametro, self.classe, self.aperto, self.aco_segunda):
            w.currentIndexChanged.connect(lambda *_: mudou())
        self.qual.currentIndexChanged.connect(lambda *_: self._mostrar_ponta())
        for w in (*(x.valueChanged for x in self.da_ponta()), self.esticador.toggled):
            w.connect(lambda *_: ponta())

    def da_ponta(self) -> tuple:
        return self.largura, self.t_ponta, self.cordao, self.perna_ponta, self.esticador_rd

    def na_ponta(self, mudou) -> None:
        """Um campo da ponta mexido pelo usuário, e não pela troca da barra à vista."""
        if not self._escrevendo:
            self._ponta_mudou()
            mudou()

    @staticmethod
    def da_peca(nome: str, parafuso: bool, no_canto: bool) -> str:
        """O item da árvore dono da peça, da solda ou do parafuso clicado; vazio quando é da ligação da viga ou uma barra."""
        if not no_canto:
            return ""
        nome = nome.removeprefix("Outro lado: ").replace(lt.OUTRO, "")
        return FUROS if parafuso else REDONDA if nome.endswith((cv.PONTA, "na " + cv.PONTA)) else CONTRA if nome.startswith(lt.CHAPA_DE_NO) else ""

    def descrever_o_outro(self, p: lt.Parametros) -> str:
        """No memorial, o contraventamento da viga que não está nos campos."""
        n, c = un.formatar_numero, p.contra
        t = [f"Chapa de nó de {n(c.t, 1)} mm com {n(c.no_pilar, 0)} mm no pilar e {n(c.na_viga, 0)} mm na viga, perna de {n(c.solda * RAIZ2, 1)} mm, canto cortado de {n(c.canto, 0)} mm."]
        for d in p.diagonais:
            t.append(f"{d.barra.nome}: {'' if d.redonda else f'{d.pecas} '}{d.barra.secao.nome}, {d.barra.aco.nome}, a {n(d.angulo, 1)}°, {d.n} parafusos de {n(c.furos.d, 1)} mm {c.furos.classe}.")
        return " ".join([*t, self.descrever(p, 1)]).strip()

    def descrever(self, p: lt.Parametros, desde: int = 2) -> str:
        """As pontas das barras redondas em texto, para o memorial, que mostra só os campos de uma."""
        n, t = un.formatar_numero, []
        for d in p.diagonais:
            if q := d.redonda:
                rd = q.esticador_rd or cv.resistencia_do_esticador(1000 * d.barra.secao.h)
                t.append(f"{d.barra.nome}, {d.barra.secao.nome}: chapa de ponta de {n(q.largura, 0)} x {n(q.t, 1)} mm, quatro cordões de {n(q.solda_comprimento, 0)} mm com perna de {n(q.solda * RAIZ2, 1)} mm"
                         + (f", esticador com resistência de cálculo de {n(un.de_interna(rd, 'forca', self.u_f), 2)} {self.u_f}." if q.esticador else ", sem esticador."))
        return " ".join(t) if len(t) >= desde else ""
