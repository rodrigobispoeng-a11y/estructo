"""P.6a3b: janela da aplicação de sapata. O formulário à esquerda (forma, pilar, cobrimento, aço e o arranjo das
malhas) e o documento de desenho à direita; cada campo mudado refaz o documento pelo comando `sapata_desenho.refazer`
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
                 parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaSapata")
        self.resize(1280, 800)
        self.caminho = Path(caminho) if caminho else None
        self._carregando = False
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

        pilar = QGroupBox("Pilar (retangular)")
        p = QFormLayout(pilar)
        self.pilar_nome = QLineEdit()
        self.pilar_nome.setObjectName("nomePilar")
        self.bx = _spin("pilarBx", 5.0, 1000.0)
        self.by = _spin("pilarBy", 5.0, 1000.0)
        self.ex = _spin("pilarEx", -1000.0, 1000.0)
        self.ey = _spin("pilarEy", -1000.0, 1000.0)
        p.addRow("Nome", self.pilar_nome)
        p.addRow("Lado em x", self.bx)
        p.addRow("Lado em y", self.by)
        p.addRow("Centro em x", self.ex)
        p.addRow("Centro em y", self.ey)
        col.addWidget(pilar)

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
        rolagem.setMinimumWidth(380)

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
        for w in (self.B, self.L, self.h, self.h0, self.folga, self.cobrimento, self.magro, self.bx, self.by, self.ex,
                  self.ey, self.fck):
            w.valueChanged.connect(self.aplicar)
        for w in (self.nome, self.pilar_nome):
            w.editingFinished.connect(self.aplicar)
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
        combo.clear()
        for b in BITOLAS[self.aco.currentData()]:
            combo.addItem(f"{b:g}".replace(".", ","), b)
        k = combo.findData(atual)
        combo.setCurrentIndex(k if k >= 0 else 0)

    def _ao_trocar_aco(self) -> None:
        if self._carregando:
            return
        self._carregando = True
        for _u, bit, _n, _s in self.malhas.values():
            self._bitolas(bit, bit.currentData())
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
            if d.pilares:
                nome, contorno = d.pilares[0]
                xs, ys = zip(*contorno)
                self.pilar_nome.setText(nome)
                self.bx.setValue((max(xs) - min(xs)) * 100)
                self.by.setValue((max(ys) - min(ys)) * 100)
                self.ex.setValue((max(xs) + min(xs)) / 2 * 100)
                self.ey.setValue((max(ys) + min(ys)) / 2 * 100)
            for chave, (usar, bit, n, s) in self.malhas.items():
                malha = d.malhas.get(chave)
                usar.setChecked(malha is not None)
                self._bitolas(bit, malha.phi if malha else 10.0)
                n.setValue(malha.n if malha else 10)
                s.setValue((malha.s if malha else 0.15) * 100)
            self._mostrar_avisos(d)
        finally:
            self._carregando = False

    def dados(self) -> sp.SapataDados:
        """Os dados dos campos (m); a validação é a de `sapata.validar`."""
        bx, by, ex, ey = self.bx.value() / 100, self.by.value() / 100, self.ex.value() / 100, self.ey.value() / 100
        contorno = [(ex - bx / 2, ey - by / 2), (ex + bx / 2, ey - by / 2), (ex + bx / 2, ey + by / 2),
                    (ex - bx / 2, ey + by / 2)]
        trap = self.trapezoidal.isChecked()
        malhas = {chave: sp.Malha(bit.currentData(), n.value(), s.value() / 100)
                  for chave, (usar, bit, n, s) in self.malhas.items() if usar.isChecked()}
        return sp.SapataDados(nome=self.nome.text().strip() or "S1", B=self.B.value() / 100, L=self.L.value() / 100,
                              h=self.h.value() / 100, h0=self.h0.value() / 100 if trap else None,
                              cobrimento=self.cobrimento.value() / 100, aco=self.aco.currentData(),
                              fck=self.fck.value() or None, malhas=malhas,
                              pilares=[(self.pilar_nome.text().strip() or "P1", contorno)],
                              folga=self.folga.value() / 100 if trap else None)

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
        feito = self.vista.comando_documento(sd.refazer, d, escala, magro)
        if feito:
            self.mensagem.setText(f"Sapata {d.nome} refeita")
        return feito

    def _mostrar_avisos(self, d: sp.SapataDados) -> None:
        self.avisos.clear()
        try:
            self.avisos.addItems(sp.detalhar(d).avisos)
        except ValueError as erro:
            self.avisos.addItem(str(erro))

    def _ao_mudar_documento(self) -> None:
        """Desfazer e refazer trazem os dados de antes: os campos acompanham."""
        if self._carregando:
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
