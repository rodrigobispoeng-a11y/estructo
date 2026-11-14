"""P.6a3b: janela da aplicação de sapata. O formulário à esquerda (forma, pilares e faixas sob
eles (P.6a4b), cobrimento, aço e o arranjo das malhas) e o documento de desenho à direita; cada campo mudado refaz o documento pelo comando `sapata_desenho.refazer`
(com desfazer e refazer), sem botão "Aplicar". Dado inválido não muda o desenho e a mensagem diz o porquê. O que foi
desenhado à mão no documento fica a cada refazer (D-153). Sem cálculo aqui: tudo vem de `estructo.aplicacoes`."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea,
                               QSpinBox, QSplitter, QVBoxLayout, QWidget)

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferros import BITOLAS
from estructo_ui.desenho2d.documento_vista import VistaDocumento

LOCAL_BR = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
ESCALAS = (("Automática", None), ("1:20", 20), ("1:25", 25), ("1:50", 50))


COLUNAS_PILAR = ("nome", "bx", "by", "x", "y", "eixo", "phi", "n", "s", "apagar")


def dados_iniciais() -> sp.SapataDados:
    """Sapata nova: o caso 2,00 × 3,00 × 0,60 m do SapataCalc (c = 5 cm, ø12,5 nas duas direções, pilar 40 × 40)."""
    return sp.SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A",
                          malhas={"inferior_x": sp.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                  "inferior_y": sp.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                          pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])


def _spin(nome: str, minimo: float, maximo: float, sufixo: str = " cm", casas: int = 1) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setObjectName(nome)
    s.setLocale(LOCAL_BR)
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSuffix(sufixo)
    s.setKeyboardTracking(False)               # refaz ao terminar de digitar, não a cada tecla
    return s


class JanelaSapata(QDialog):
    def __init__(self, doc: dd.DocumentoDesenho | None = None, caminho: str | Path | None = None,
                 parent=None, gravar_no_projeto=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaSapata")
        # P.7i: `gravar_no_projeto(doc) -> str` grava o detalhe no projeto aberto (a janela principal liga)
        self._gravar_no_projeto = gravar_no_projeto
        self.resize(1280, 800)
        self.caminho = Path(caminho) if caminho else None
        self._carregando = False
        self._aplicando = False
        doc = doc if doc is not None else sd.novo(dados_iniciais())
        self.vista = VistaDocumento(doc)
        self.vista.setObjectName("vistaSapata")
        self.vista.documentoMudou.connect(self._ao_mudar_documento)

        # --- formulário -------------------------------------------------------------------------------------------
        painel = QWidget()
        col = QVBoxLayout(painel)
        forma = QGroupBox("Forma")
        f = QFormLayout(forma)
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeSapata")
        self.B = _spin("ladoB", 20.0, 2000.0)
        self.L = _spin("ladoL", 20.0, 2000.0)
        self.h = _spin("alturaH", 10.0, 500.0)
        self.trapezoidal = QCheckBox("Trapezoidal")
        self.trapezoidal.setObjectName("trapezoidal")
        self.h0 = _spin("alturaH0", 5.0, 500.0)
        self.folga = _spin("folgaPlataforma", 0.0, 200.0)
        self.cobrimento = _spin("cobrimento", 1.0, 20.0)
        self.magro = _spin("magro", 0.0, sd.MAGRO_MAX * 100)
        f.addRow("Nome", self.nome)
        f.addRow("B (lado em x)", self.B)
        f.addRow("L (lado em y)", self.L)
        f.addRow("h", self.h)
        f.addRow(self.trapezoidal)
        f.addRow("h0 (na borda)", self.h0)
        f.addRow("Folga da plataforma", self.folga)
        f.addRow("Cobrimento", self.cobrimento)
        f.addRow("Lastro de concreto magro", self.magro)
        col.addWidget(forma)

        # P.6a4b: vários pilares, cada um com a faixa transversal opcional (sapata associada)
        pilares = QGroupBox("Pilares e faixas sob os pilares")
        self.grade_pilares = QGridLayout(pilares)
        for k, t in enumerate(("Pilar", "bx", "by", "x", "y", "Faixa ∥", "ø", "Barras", "s", "")):
            self.grade_pilares.addWidget(QLabel(t), 0, k)
        self.linhas_pilar: list[dict] = []
        self.novo_pilar_botao = QPushButton("Novo pilar")
        self.novo_pilar_botao.setObjectName("novoPilar")
        self.novo_pilar_botao.clicked.connect(self.novo_pilar)
        col.addWidget(pilares)
        col.addWidget(self.novo_pilar_botao)

        mat = QGroupBox("Materiais e desenho")
        m = QFormLayout(mat)
        self.aco = QComboBox()
        self.aco.setObjectName("acoSapata")
        for a in BITOLAS:
            self.aco.addItem(f"CA-{a[:2]}", a)
        self.fck = _spin("fckSapata", 0.0, 100.0, " MPa", 0)
        self.fck.setSpecialValueText("não informado")
        self.escala = QComboBox()
        self.escala.setObjectName("escalaSapata")
        for rotulo, v in ESCALAS:
            self.escala.addItem(rotulo, v)
        m.addRow("Aço", self.aco)
        m.addRow("fck", self.fck)
        m.addRow("Escala", self.escala)
        col.addWidget(mat)

        malhas = QGroupBox("Armadura de flexão (arranjo do dimensionamento)")
        g = QGridLayout(malhas)
        for k, t in enumerate(("Malha", "ø (mm)", "Barras", "s")):
            g.addWidget(QLabel(t), 0, k)
        self.malhas: dict[str, tuple] = {}
        for i, chave in enumerate(sp.ORDEM_MALHAS, start=1):
            usar = QCheckBox(sp.NOME_MALHA[chave].replace("Malha ", "").replace(", barras paralelas a", " ∥"))
            usar.setObjectName(f"usar_{chave}")
            bit = QComboBox()
            bit.setObjectName(f"bitola_{chave}")
            n = QSpinBox()
            n.setObjectName(f"barras_{chave}")
            n.setRange(1, 999)
            n.setKeyboardTracking(False)
            s = _spin(f"espacamento_{chave}", 2.0, 100.0, " cm", 3)     # 13,125 cm sem perder a casa
            for k, w in enumerate((usar, bit, n, s)):
                g.addWidget(w, i, k)
            self.malhas[chave] = (usar, bit, n, s)
        col.addWidget(malhas)

        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosSapata")
        self.avisos.setMaximumHeight(120)
        col.addWidget(QLabel("Avisos do detalhamento"))
        col.addWidget(self.avisos)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(painel)
        # a grade de pilares inteira sem rolagem lateral (P.6a4b)
        rolagem.setMinimumWidth(730)

        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.vista)
        divisor.setStretchFactor(1, 1)

        botoes = QHBoxLayout()
        for texto, nome, acao in (("Desfazer", "desfazerSapata", self.vista.desfazer),
                                  ("Refazer", "refazerSapata", self.vista.refazer),
                                  ("Abrir…", "abrirSapata", self.abrir),
                                  ("Salvar", "salvarSapata", self.salvar),
                                  ("Exportar DXF…", "exportarSapata", self.exportar_dxf),
                                  *((("Gravar no projeto", "gravarNoProjetoSapata", self.gravar_no_projeto),)
                                    if gravar_no_projeto is not None else ()),
                                  ("Fechar", "fecharSapata", self.reject)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            botoes.addWidget(b)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemSapata")
        self.mensagem.setWordWrap(True)

        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor, 1)
        raiz.addWidget(self.mensagem)
        raiz.addLayout(botoes)

        self._ligar()
        self._preencher()
        self.vista.enquadrar()

    # --- formulário ↔ dados -----------------------------------------------------------------------------------------
    def _ligar(self) -> None:
        for w in (self.B, self.L, self.h, self.h0, self.folga, self.cobrimento, self.magro, self.fck):
            w.valueChanged.connect(self.aplicar)
        self.nome.editingFinished.connect(self.aplicar)
        self.trapezoidal.toggled.connect(self._habilitar_trapezoidal)
        self.trapezoidal.toggled.connect(self.aplicar)
        self.aco.currentIndexChanged.connect(self._ao_trocar_aco)
        self.escala.currentIndexChanged.connect(self.aplicar)
        for usar, bit, n, s in self.malhas.values():
            usar.toggled.connect(self.aplicar)
            bit.currentIndexChanged.connect(self.aplicar)
            n.valueChanged.connect(self.aplicar)
            s.valueChanged.connect(self.aplicar)

    def _habilitar_trapezoidal(self, ligado: bool) -> None:
        self.h0.setEnabled(ligado)
        self.folga.setEnabled(ligado)

    def _bitolas(self, combo: QComboBox, atual: float) -> None:
        """Refaz a lista de bitolas do aço sem disparar o campo (quem chama aplica depois)."""
        bloqueado = combo.blockSignals(True)
        try:
            combo.clear()
            for b in BITOLAS[self.aco.currentData()]:
                combo.addItem(f"{b:g}".replace(".", ","), b)
            k = combo.findData(atual)
            combo.setCurrentIndex(k if k >= 0 else 0)
        finally:
            combo.blockSignals(bloqueado)

    def _ao_trocar_aco(self) -> None:
        if self._carregando:
            return
        self._carregando = True
        for _u, bit, _n, _s in self.malhas.values():
            self._bitolas(bit, bit.currentData())
        for linha in self.linhas_pilar:
            self._bitolas(linha["phi"], linha["phi"].currentData())
        self._carregando = False
        self.aplicar()

    def _preencher(self) -> None:
        """Os campos com os dados gravados no documento."""
        app = self.vista.doc.aplicacao
        d = sp.de_dict(app["dados"]) if app.get("tipo") == "sapata" else dados_iniciais()
        self._carregando = True
        try:
            self.nome.setText(d.nome)
            self.B.setValue(d.B * 100)
            self.L.setValue(d.L * 100)
            self.h.setValue(d.h * 100)
            self.trapezoidal.setChecked(d.h0 is not None)
            self._habilitar_trapezoidal(d.h0 is not None)
            self.h0.setValue((d.h0 if d.h0 is not None else d.h / 2) * 100)
            self.folga.setValue((d.folga or 0.0) * 100)
            self.cobrimento.setValue(d.cobrimento * 100)
            self.magro.setValue(app.get("magro", sd.MAGRO_PADRAO) * 100)
            self.aco.setCurrentIndex(max(self.aco.findData(d.aco), 0))
            self.fck.setValue(d.fck or 0.0)
            self.escala.setCurrentIndex(max(self.escala.findData(app.get("escala")), 0))
            self._preencher_pilares(d)
            for chave, (usar, bit, n, s) in self.malhas.items():
                malha = d.malhas.get(chave)
                usar.setChecked(malha is not None)
                self._bitolas(bit, malha.phi if malha else 10.0)
                n.setValue(malha.n if malha else 10)
                s.setValue((malha.s if malha else 0.15) * 100)
            self._mostrar_avisos(d)
        finally:
            self._carregando = False

    # --- pilares ----------------------------------------------------------------------------------------------------
    def _linha_pilar(self) -> dict:
        """Os campos de um pilar na grade: nome, lados e centro (cm) e a faixa (eixo, ø, barras, s)."""
        k = len(self.linhas_pilar) + 1
        nome = QLineEdit()
        nome.setObjectName(f"nomePilar{k}")
        campos = {"nome": nome}
        for chave, (a, b) in (("bx", (5.0, 1000.0)), ("by", (5.0, 1000.0)), ("x", (-1000.0, 1000.0)),
                              ("y", (-1000.0, 1000.0))):
            campos[chave] = _spin(f"pilar{chave}{k}", a, b, "")
        eixo = QComboBox()
        eixo.setObjectName(f"faixaEixo{k}")
        for rotulo, v in (("sem", None), ("x", "x"), ("y", "y")):
            eixo.addItem(rotulo, v)
        phi = QComboBox()
        phi.setObjectName(f"faixaBitola{k}")
        self._bitolas(phi, 12.5)
        n = QSpinBox()
        n.setObjectName(f"faixaBarras{k}")
        n.setRange(1, 999)
        n.setKeyboardTracking(False)
        sp_ = _spin(f"faixaEspacamento{k}", 2.0, 100.0, "", 3)
        apagar = QPushButton("×")
        apagar.setObjectName(f"apagarPilar{k}")
        apagar.setToolTip("Apagar o pilar")
        apagar.setMaximumWidth(32)
        campos.update(eixo=eixo, phi=phi, n=n, s=sp_, apagar=apagar, contorno=None)
        linha = len(self.linhas_pilar) + 1
        for c, chave in enumerate(COLUNAS_PILAR):
            self.grade_pilares.addWidget(campos[chave], linha, c)
        nome.editingFinished.connect(self.aplicar)
        for chave in ("bx", "by", "x", "y", "s"):
            campos[chave].valueChanged.connect(self.aplicar)
        n.valueChanged.connect(self.aplicar)
        eixo.currentIndexChanged.connect(self.aplicar)
        phi.currentIndexChanged.connect(self.aplicar)
        apagar.clicked.connect(lambda _c=False, l=campos: self.apagar_pilar(l))
        self.linhas_pilar.append(campos)
        return campos

    def _remover_linha(self, linha: dict) -> None:
        """Tira a linha da grade; as de baixo sobem uma casa."""
        k = self.linhas_pilar.index(linha)
        for chave in COLUNAS_PILAR:
            self.grade_pilares.removeWidget(linha[chave])
            linha[chave].deleteLater()
        self.linhas_pilar.pop(k)
        for i, l in enumerate(self.linhas_pilar[k:], start=k + 1):
            for c, chave in enumerate(COLUNAS_PILAR):
                self.grade_pilares.removeWidget(l[chave])
                self.grade_pilares.addWidget(l[chave], i, c)

    def _preencher_pilares(self, d: sp.SapataDados) -> None:
        """A grade com os pilares de `d`: reaproveita as linhas que existem (o campo em edição não some), cria ou
        tira só as que sobram ou faltam no fim."""
        while len(self.linhas_pilar) > len(d.pilares):
            self._remover_linha(self.linhas_pilar[-1])
        while len(self.linhas_pilar) < len(d.pilares):
            self._linha_pilar()
        for l, (nome, contorno) in zip(self.linhas_pilar, d.pilares):
            xs, ys = zip(*contorno)
            l["nome"].setText(nome)
            l["bx"].setValue((max(xs) - min(xs)) * 100)
            l["by"].setValue((max(ys) - min(ys)) * 100)
            l["x"].setValue((max(xs) + min(xs)) / 2 * 100)
            l["y"].setValue((max(ys) + min(ys)) / 2 * 100)
            l["contorno"] = [tuple(p) for p in contorno]
            fx = d.faixas.get(nome)
            l["eixo"].setCurrentIndex(max(l["eixo"].findData(fx.eixo if fx else None), 0))
            self._bitolas(l["phi"], fx.phi if fx else 12.5)
            l["n"].setValue(fx.n if fx else 5)
            l["s"].setValue((fx.s if fx else 0.10) * 100)

    def _pilares(self) -> list:
        """(nome, contorno, faixa ou None) de cada linha. O contorno gravado (pilar não retangular) fica enquanto os
        lados e o centro dos campos forem os da caixa dele; mudou um deles, vira o retângulo dos campos."""
        saida = []
        for k, l in enumerate(self.linhas_pilar, start=1):
            bx, by, cx, cy = (l[c].value() / 100 for c in ("bx", "by", "x", "y"))
            ret = [(cx - bx / 2, cy - by / 2), (cx + bx / 2, cy - by / 2), (cx + bx / 2, cy + by / 2),
                   (cx - bx / 2, cy + by / 2)]
            contorno = l["contorno"]
            if contorno:
                xs, ys = zip(*contorno)
                caixa = ((max(xs) - min(xs)), (max(ys) - min(ys)), (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
                if not all(abs(a - b) < 5e-5 for a, b in zip(caixa, (bx, by, cx, cy))):
                    contorno = None
            eixo = l["eixo"].currentData()
            faixa = sp.FaixaPilar(eixo, l["phi"].currentData(), l["n"].value(), l["s"].value() / 100) if eixo else None
            saida.append((l["nome"].text().strip() or f"P{k}", contorno or ret, faixa))
        return saida

    def novo_pilar(self) -> bool:
        """Um pilar 40 × 40 no centro, com o próximo nome livre (o usuário o leva ao lugar)."""
        usados = {l["nome"].text().strip() for l in self.linhas_pilar}
        k = next(i for i in range(1, 1000) if f"P{i}" not in usados)
        self._carregando = True
        l = self._linha_pilar()
        l["nome"].setText(f"P{k}")
        l["bx"].setValue(40.0)
        l["by"].setValue(40.0)
        l["n"].setValue(5)
        l["s"].setValue(10.0)
        self._carregando = False
        return self.aplicar()

    def _guardar_contornos(self, d: sp.SapataDados) -> None:
        for l, (_nome, contorno) in zip(self.linhas_pilar, d.pilares):
            l["contorno"] = [tuple(p) for p in contorno]

    def apagar_pilar(self, linha: dict) -> bool:
        """Tira o pilar (e a faixa dele) e refaz; recusado pela validação, a grade fica como estava."""
        if linha not in self.linhas_pilar:
            return False
        self._remover_linha(linha)
        feito = self.aplicar()
        if not feito:
            self._preencher()
        return feito

    def _gravado(self) -> sp.SapataDados | None:
        """Os dados gravados no documento (o que só o arquivo traz: posições e trecho das malhas, estribos)."""
        app = self.vista.doc.aplicacao
        try:
            return sp.de_dict(app["dados"]) if app.get("tipo") == "sapata" else None
        except (ValueError, KeyError):
            return None

    def _malha(self, chave: str, phi: float, n: int, s: float) -> sp.Malha:
        """A malha dos campos com o que só o arquivo traz (P.6a4c): trecho e vão da plataforma ficam; as posições dadas
        ficam enquanto a quantidade for a mesma (mudou n, a malha volta a cobrir a base)."""
        antes = self._gravado().malhas.get(chave) if self._gravado() else None
        if antes is None:
            return sp.Malha(phi, n, s)
        return sp.Malha(phi, n, s, coordenadas=antes.coordenadas if antes.n == n else None, trecho=antes.trecho,
                        vao=antes.vao)

    def dados(self) -> sp.SapataDados:
        """Os dados dos campos (m); a validação é a de `sapata.validar`."""
        trap = self.trapezoidal.isChecked()
        malhas = {chave: self._malha(chave, bit.currentData(), n.value(), s.value() / 100)
                  for chave, (usar, bit, n, s) in self.malhas.items() if usar.isChecked()}
        return sp.SapataDados(nome=self.nome.text().strip() or "S1", B=self.B.value() / 100, L=self.L.value() / 100,
                              h=self.h.value() / 100, h0=self.h0.value() / 100 if trap else None,
                              cobrimento=self.cobrimento.value() / 100, aco=self.aco.currentData(),
                              fck=self.fck.value() or None, malhas=malhas,
                              pilares=[(nome, contorno) for nome, contorno, _f in self._pilares()],
                              faixas={nome: f for nome, _c, f in self._pilares() if f is not None},
                              folga=self.folga.value() / 100 if trap else None,
                              estribos=self._gravado().estribos if self._gravado() else None)

    def aplicar(self, *_args) -> bool:
        """Refaz o documento com os dados dos campos (comando com desfazer). Igual ao que já está: nada muda."""
        if self._carregando:
            return False
        d = self.dados()
        erros = sp.validar(d)
        if erros:
            self.mensagem.setText("Dados inválidos, o desenho não mudou: " + "; ".join(erros))
            return False
        app = self.vista.doc.aplicacao
        escala, magro = self.escala.currentData(), self.magro.value() / 100
        if (app.get("tipo") == "sapata" and app.get("dados") == sp.para_dict(d) and app.get("escala") == escala
                and abs(app.get("magro", -1) - magro) < 1e-9):
            return False
        self._aplicando = True
        try:
            feito = self.vista.comando_documento(sd.refazer, d, escala, magro)
        finally:
            self._aplicando = False
        if feito:
            self._guardar_contornos(d)
            self._mostrar_avisos(d)
            self.mensagem.setText(f"Sapata {d.nome} refeita")
        return feito

    def _mostrar_avisos(self, d: sp.SapataDados) -> None:
        self.avisos.clear()
        try:
            self.avisos.addItems(sp.detalhar(d).avisos)
        except ValueError as erro:
            self.avisos.addItem(str(erro))

    def _ao_mudar_documento(self) -> None:
        """Desfazer e refazer trazem os dados de antes: os campos acompanham (o comando dos próprios campos não refaz a
        grade, para não tirar o campo em edição)."""
        if self._carregando or self._aplicando:
            return
        self._preencher()

    # --- arquivo ----------------------------------------------------------------------------------------------------
    def perguntar_arquivo(self, salvar: bool) -> str | None:
        filtro = f"Desenho do Estructo (*{dd.EXTENSAO_DOCUMENTO})"
        if salvar:
            sugestao = str(self.caminho or Path.home() / f"{self.vista.doc.nome or 'sapata'}{dd.EXTENSAO_DOCUMENTO}")
            caminho, _ = QFileDialog.getSaveFileName(self, "Salvar sapata", sugestao, filtro)
        else:
            caminho, _ = QFileDialog.getOpenFileName(self, "Abrir sapata", str(Path.home()), filtro)
        return caminho or None

    def perguntar_destino_dxf(self) -> str | None:
        sugestao = str((self.caminho.parent if self.caminho else Path.home()) / f"{self.vista.doc.nome or 'sapata'}.dxf")
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", sugestao, "Desenho DXF (*.dxf)")
        return caminho or None

    def gravar_no_projeto(self) -> bool:
        """P.7i (DOC-16): grava o detalhe no projeto aberto; ele aparece na árvore do edifício, com miniatura."""
        if self._gravar_no_projeto is None:
            return False
        mensagem = self._gravar_no_projeto(self.vista.doc)
        self.mensagem.setText(mensagem or "Não foi gravado no projeto")
        return bool(mensagem)

    def salvar(self) -> bool:
        caminho = self.caminho or self.perguntar_arquivo(True)
        if not caminho:
            return False
        try:
            dd.gravar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.caminho = Path(caminho)
        self.mensagem.setText(f"Sapata gravada em {caminho}")
        return True

    def abrir(self) -> bool:
        caminho = self.perguntar_arquivo(False)
        if not caminho:
            return False
        try:
            doc = dd.ler(caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível abrir: {erro}")
            return False
        erros = sd.validar_aplicacao(doc.aplicacao)          # antes de trocar vista, caminho e campos
        if erros:
            self.mensagem.setText("Não foi possível abrir: " + "; ".join(erros))
            return False
        antes, historico = self.vista.doc, self.vista.historico
        try:
            self.vista.abrir(doc)
            self._preencher()
        except (TypeError, ValueError) as erro:          # defesa: o que a validação não pegou volta tudo
            self.vista.abrir(antes)
            self.vista.historico = historico               # o desfazer de antes continua valendo
            self._preencher()
            self.mensagem.setText(f"Não foi possível abrir: {erro}")
            return False
        self.caminho = Path(caminho)
        self.vista.enquadrar()
        self.mensagem.setText(f"Sapata aberta de {caminho}")
        return True

    def exportar_dxf(self) -> bool:
        from estructo.desenho import dxf_documento as dx
        caminho = self.perguntar_destino_dxf()
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True
