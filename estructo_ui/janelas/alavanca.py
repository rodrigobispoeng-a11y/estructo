"""P.6a4d2c: janela da aplicação de viga alavanca (sapata de divisa com viga alavanca e, opcional, a sapata do P2).
Como a janela da sapata: o formulário à esquerda (geometria, pilares, arranjo do dimensionamento da viga e da sapata de
divisa, sapata do P2) e o documento à direita; cada campo refaz o documento pelo comando
`alavanca_desenho.refazer`, com desfazer, sem botão "Aplicar". Dado inválido não muda o desenho e a mensagem diz o
porquê. Sem cálculo aqui: tudo vem de `estructo.aplicacoes`."""
from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QScrollArea, QSpinBox, QSplitter, QVBoxLayout,
                               QWidget)

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import alavanca_desenho as ad
from estructo.aplicacoes import sapata as sp
from estructo.desenho import documento as dd
from estructo.desenho.ferros import BITOLAS
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.ferramenta_isolada import (
    BarraContexto, CabecalhoFerramenta, FaixaInfo, Rodape, SecaoRecolhivel, aplicar_estilo, botao_principal, cartao)
from estructo_ui.janelas.cenas_calculadoras import alavanca as cena_alavanca
from estructo_ui.janelas.esquema_3d import Esquema3D
from estructo_ui.janelas.sapata import _spin
from estructo_ui.textos_tela import sem_codigos


def _form(secao: SecaoRecolhivel) -> QFormLayout:
    """Formulário dentro de uma seção recolhível (P.12d4)."""
    f = QFormLayout()
    f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    f.setVerticalSpacing(8)
    secao.layout_conteudo.addLayout(f)
    return f

ESCALAS = (("1:25", None), ("1:50", 50))
# campo: (rótulo, mínimo, máximo) em cm
GEOMETRIA = (("f", "f (divisa à face do P1)", 0.0, 500.0), ("z", "z (eixo P1 ao eixo P2)", 20.0, 3000.0),
             ("B1", "B1 (sapata de divisa, ∥ viga)", 20.0, 1000.0), ("A1", "A1 (transversal)", 20.0, 2000.0),
             ("h1", "h1 (junto à viga)", 10.0, 500.0), ("h0", "h0 (na borda)", 5.0, 500.0),
             ("bw", "bw (viga)", 10.0, 300.0), ("hv", "hv (viga)", 10.0, 500.0),
             ("cobrimento", "Cobrimento", 1.0, 20.0))
S2 = (("B", "B (∥ viga)", 20.0, 2000.0), ("L", "L (transversal)", 20.0, 2000.0), ("h", "h", 10.0, 500.0))


dados_iniciais = av.dados_iniciais                # o caso inicial mora no domínio (Detalhar elementos)
sapata2_inicial = av.sapata2_inicial


def _ret(bx, by):
    return [(-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2)]


def _inteiro(nome, minimo, maximo) -> QSpinBox:
    s = QSpinBox()
    s.setObjectName(nome)
    s.setRange(minimo, maximo)
    s.setKeyboardTracking(False)
    return s


class JanelaAlavanca(QDialog):
    def __init__(self, doc: dd.DocumentoDesenho | None = None, caminho: str | Path | None = None,
                 parent=None, gravar_no_projeto=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaAlavanca")
        # P.7i: `gravar_no_projeto(doc) -> str` grava o detalhe no projeto aberto (a janela principal liga)
        self._gravar_no_projeto = gravar_no_projeto
        self.caminho = Path(caminho) if caminho else None
        self._carregando = False
        self._aplicando = False
        if doc is None:
            d0 = dados_iniciais()
            doc = ad.novo(d0, sapata2_inicial(d0))
        self.vista = VistaDocumento(doc)
        self.vista.setObjectName("vistaAlavanca")
        self.vista.documentoMudou.connect(self._ao_mudar_documento)
        self.vista.comandoRecusado.connect(lambda m: self.mensagem.setText(f"Dados inválidos, o desenho não mudou: {m}"))
        self.combos: list[QComboBox] = []

        # JA.14 (20/12/2026, notebook): a janela é montada de fora para dentro (janela → corpo → divisor → rolagem →
        # painel) antes de encher o painel. De dentro para fora, cada nível pendurava a árvore inteira já cheia no de
        # cima e o Qt refazia fonte, paleta e estilo de todos os filhos a cada vez
        self.cabecalho = CabecalhoFerramenta("Viga alavanca — desenho e detalhamento")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self.cabecalho)
        corpo = QWidget()
        raiz.addWidget(corpo, 1)
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 6)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Edição do detalhamento · arranjo informado, sem dimensionamento nesta janela"))
        divisor = QSplitter()
        cc.addWidget(divisor, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setMinimumWidth(460)
        divisor.addWidget(rolagem)
        painel = QWidget()
        rolagem.setWidget(painel)
        col = QVBoxLayout(painel)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        self.esquema = Esquema3D(lambda: cena_alavanca(*self.dados()))     # P.12f2: acompanha os campos
        self.esquema.setMinimumHeight(330)
        col.addWidget(cartao(self.esquema, "Esquema"))
        geo = SecaoRecolhivel("Geometria (cm)")
        g = _form(geo)
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeViga")
        g.addRow("Nome da viga", self.nome)
        self.geo = {}
        for chave, rotulo, a, b in GEOMETRIA:
            self.geo[chave] = _spin(f"alavanca_{chave}", a, b)
            g.addRow(rotulo, self.geo[chave])
        self.magro = _spin("magroAlavanca", 0.0, ad.MAGRO_MAX * 100)
        g.addRow("Lastro de concreto magro", self.magro)
        col.addWidget(geo)

        pil = SecaoRecolhivel("Pilares (cm; bx na direção da viga)")
        p = _form(pil)
        self.pilares = {}
        for k in ("p1", "p2"):
            nome = QLineEdit()
            nome.setObjectName(f"nome_{k}")
            bx, by = _spin(f"{k}_bx", 5.0, 1000.0), _spin(f"{k}_by", 5.0, 1000.0)
            linha = QHBoxLayout()
            for w in (nome, QLabel("bx"), bx, QLabel("by"), by):
                linha.addWidget(w)
            p.addRow(k.upper(), linha)
            self.pilares[k] = (nome, bx, by)
        col.addWidget(pil)

        mat = SecaoRecolhivel("Materiais e desenho")
        m = _form(mat)
        self.aco = QComboBox()
        self.aco.setObjectName("acoAlavanca")
        for a in BITOLAS:
            self.aco.addItem(f"CA-{a[:2]}", a)
        self.fck = _spin("fckAlavanca", 0.0, 100.0, " MPa", 0)
        self.fck.setSpecialValueText("não informado")
        self.escala = QComboBox()
        self.escala.setObjectName("escalaAlavanca")
        for rotulo, v in ESCALAS:
            self.escala.addItem(rotulo, v)
        m.addRow("Aço", self.aco)
        m.addRow("fck", self.fck)
        m.addRow("Escala", self.escala)
        col.addWidget(mat)

        viga = SecaoRecolhivel("Viga (arranjo do dimensionamento)")
        v = _form(viga)
        self.phi_l = self._combo("phi_l")
        self.n_topo, self.n_fundo = _inteiro("n_topo", 0, 50), _inteiro("n_fundo", 0, 50)
        v.addRow("ø longitudinal", self.phi_l)
        v.addRow("Barras do topo", self.n_topo)
        v.addRow("Barras do fundo", self.n_fundo)
        self.usar_pele = QCheckBox("Armadura de pele")
        self.usar_pele.setObjectName("usarPele")
        self.phi_pele, self.n_pele = self._combo("phi_pele"), _inteiro("n_pele", 1, 20)
        v.addRow(self.usar_pele)
        v.addRow("ø e barras por face", self._lado(self.phi_pele, self.n_pele))
        self.costura = _spin("costura", 0.0, 500.0, " cm²", 2)
        self.costura.setSpecialValueText("sem costura")
        self.phi_costura = self._combo("phi_costura")
        v.addRow("Costura 0,4·As", self.costura)
        v.addRow("ø da costura", self.phi_costura)
        self.phi_t = self._combo("phi_t")
        v.addRow("ø estribos", self.phi_t)
        self.estribos = {}
        for k, rotulo in (("estribos_sapata", "Estribos em [0, B1]"), ("estribos_vao", "Estribos além")):
            s, r = _spin(f"{k}_s", 1.0, 100.0), _inteiro(f"{k}_ramos", 2, 12)
            v.addRow(f"{rotulo}: s e ramos", self._lado(s, r))
            self.estribos[k] = (s, r)
        col.addWidget(viga)

        sap = SecaoRecolhivel("Sapata de divisa (arranjo do dimensionamento)")
        s_ = _form(sap)
        self.arranjos = {}
        for k, rotulo in (("principal", "Principal ∥ A1"), ("distribuicao", "Distribuição ∥ B1")):
            usar = QCheckBox(rotulo)
            usar.setObjectName(f"usar_{k}")
            phi, n, s = self._combo(f"phi_{k}"), _inteiro(f"n_{k}", 1, 200), _spin(f"s_{k}", 2.0, 100.0, " cm", 2)
            s_.addRow(usar)
            s_.addRow("ø, barras e s", self._lado(phi, n, s))
            self.arranjos[k] = (usar, phi, n, s)
        col.addWidget(sap)

        s2 = SecaoRecolhivel("Sapata do P2")
        q = _form(s2)
        self.usar_s2 = QCheckBox("Desenhar a sapata do P2")
        self.usar_s2.setObjectName("usarS2")
        q.addRow(self.usar_s2)
        self.nome_s2 = QLineEdit()
        self.nome_s2.setObjectName("nomeS2")
        q.addRow("Nome", self.nome_s2)
        self.s2 = {}
        for chave, rotulo, a, b in S2:
            self.s2[chave] = _spin(f"s2_{chave}", a, b)
            q.addRow(rotulo, self.s2[chave])
        self.malhas_s2 = {}
        for chave, rotulo in (("inferior_x", "Malha ∥ viga"), ("inferior_y", "Malha transversal")):
            phi, n, s = self._combo(f"s2_phi_{chave}"), _inteiro(f"s2_n_{chave}", 1, 200), \
                _spin(f"s2_s_{chave}", 2.0, 100.0, " cm", 3)
            q.addRow(f"{rotulo}: ø, barras e s", self._lado(phi, n, s))
            self.malhas_s2[chave] = (phi, n, s)
        col.addWidget(s2)

        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosAlavanca")
        self.avisos.setMaximumHeight(120)
        avisos = SecaoRecolhivel("Avisos do detalhamento")
        avisos.layout_conteudo.addWidget(self.avisos)
        col.addWidget(avisos)
        col.addStretch(1)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # 06/12/2026 (Eng. Rodrigo): abrir ou recolher uma seção não muda a largura dos quadros (a barra de rolagem
        # que aparecia e sumia comia 10 px da coluna)
        rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        # P.12d4: padrão visual das ferramentas isoladas (como a janela da sapata, P.12d3)
        barra = BarraContexto()
        enquadrar = QPushButton("⛶  Enquadrar")
        enquadrar.setObjectName("enquadrarAlavanca")
        enquadrar.clicked.connect(self.vista.enquadrar)
        barra.adicionar("", enquadrar)
        barra.fim()
        lado_desenho = QWidget()
        divisor.addWidget(lado_desenho)
        cdes = QVBoxLayout(lado_desenho)
        cdes.setContentsMargins(0, 0, 0, 0)
        cdes.setSpacing(8)
        cdes.addWidget(barra)
        cdes.addWidget(cartao(self.vista), 1)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([520, 1000])
        divisor.setHandleWidth(10)
        rodape = Rodape()
        for texto, nome, acao in (("↶", "desfazerAlavanca", self.vista.desfazer),
                                  ("↷", "refazerAlavanca", self.vista.refazer)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip("Desfazer" if nome.startswith("desfazer") else "Refazer")
            b.clicked.connect(acao)
            rodape.adicionar(b)
        rodape.adicionar(QLabel("Arranjo informado — não dimensionado nesta janela."), 1)
        for texto, nome, acao in (("Abrir…", "abrirAlavanca", self.abrir),
                                  *((("Gravar no projeto", "gravarNoProjetoAlavanca", self.gravar_no_projeto),)
                                    if gravar_no_projeto is not None else ()),
                                  ("💾  Salvar", "salvarAlavanca", self.salvar),
                                  ("Exportar DXF…", "exportarAlavanca", self.exportar_dxf),
                                  ("✕  Fechar", "fecharAlavanca", self.reject)):
            b = botao_principal(texto) if nome == "salvarAlavanca" else QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            rodape.adicionar(b)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemAlavanca")
        self.mensagem.setWordWrap(True)
        cc.addWidget(self.mensagem)
        raiz.addWidget(rodape)
        self.resize(1500, 900)
        aplicar_estilo(self)

        self._ligar()
        self._preencher()
        self.vista.enquadrar()
        QTimer.singleShot(0, self.vista.canvas, self.vista.enquadrar)   # de novo com o tamanho final da janela

    # --- montagem ---------------------------------------------------------------------------------------------------
    def _combo(self, nome: str) -> QComboBox:
        c = QComboBox()
        c.setObjectName(nome)
        self.combos.append(c)
        return c

    @staticmethod
    def _lado(*widgets) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        for x in widgets:
            h.addWidget(x)
        return w

    def _ligar(self) -> None:
        spins = [*self.geo.values(), self.magro, self.fck, self.n_topo, self.n_fundo, self.n_pele, self.costura,
                 *[w for p in self.pilares.values() for w in p[1:]], *[w for e in self.estribos.values() for w in e],
                 *[w for a in self.arranjos.values() for w in a[2:]], *self.s2.values(),
                 *[w for m in self.malhas_s2.values() for w in m[1:]]]
        for w in spins:
            w.valueChanged.connect(self.aplicar)
        for w in (self.nome, self.nome_s2, *[p[0] for p in self.pilares.values()]):
            w.editingFinished.connect(self.aplicar)
        for w in (self.usar_pele, self.usar_s2, *[a[0] for a in self.arranjos.values()]):
            w.toggled.connect(self.aplicar)
        for c in self.combos:
            c.currentIndexChanged.connect(self.aplicar)
        self.escala.currentIndexChanged.connect(self.aplicar)
        self.aco.currentIndexChanged.connect(self._ao_trocar_aco)

    def _bitolas(self, combo: QComboBox, atual: float) -> None:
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
        for c in self.combos:
            self._bitolas(c, c.currentData())
        self._carregando = False
        self.aplicar()

    # --- dados ↔ campos ---------------------------------------------------------------------------------------------
    def _gravados(self) -> tuple:
        app = self.vista.doc.aplicacao
        if app.get("tipo") != "alavanca":
            return None, None
        try:
            d = av.de_dict(app["dados"])
            s2 = sp.de_dict(app["sapata2"]) if app.get("sapata2") is not None else None
        except (ValueError, KeyError, TypeError):
            return None, None
        return d, s2

    def _preencher(self) -> None:
        d, s2 = self._gravados()
        app = self.vista.doc.aplicacao
        d = d or dados_iniciais()
        usar_s2 = s2 is not None
        s2 = s2 or sapata2_inicial(d)
        self._carregando = True
        try:
            self.nome.setText(d.nome)
            for chave, w in self.geo.items():
                w.setValue(getattr(d, chave) * 100)
            self.magro.setValue(app.get("magro", ad.MAGRO_PADRAO) * 100)
            for k, (nome, bx, by) in self.pilares.items():
                p = getattr(d, k)
                nome.setText(p.id)
                bx.setValue(p.bx * 100)
                by.setValue(p.by * 100)
            self.aco.setCurrentIndex(max(self.aco.findData(d.aco), 0))
            self.fck.setValue(d.fck or 0.0)
            self.escala.setCurrentIndex(max(self.escala.findData(app.get("escala")), 0))
            self._bitolas(self.phi_l, d.phi_l)
            self.n_topo.setValue(d.n_topo)
            self.n_fundo.setValue(d.n_fundo)
            self.usar_pele.setChecked(d.pele is not None)
            self._bitolas(self.phi_pele, d.pele.phi if d.pele else 10.0)
            self.n_pele.setValue(d.pele.n if d.pele else 2)
            self.costura.setValue(d.costura * 1e4)
            self._bitolas(self.phi_costura, d.phi_costura)
            self._bitolas(self.phi_t, d.phi_t)
            for k, (s, r) in self.estribos.items():
                e = getattr(d, k)
                s.setValue(e.s * 100)
                r.setValue(e.ramos)
            for k, (usar, phi, n, s) in self.arranjos.items():
                a = getattr(d, k)
                usar.setChecked(a is not None)
                self._bitolas(phi, a.phi if a else 10.0)
                n.setValue(a.n if a else 10)
                s.setValue((a.s if a else 0.15) * 100)
            self.usar_s2.setChecked(usar_s2)
            self.nome_s2.setText(s2.nome)
            for chave, w in self.s2.items():
                w.setValue(getattr(s2, chave) * 100)
            for chave, (phi, n, s) in self.malhas_s2.items():
                mm = s2.malhas.get(chave) or sp.Malha(10.0, 8, 0.15)
                self._bitolas(phi, mm.phi)
                n.setValue(mm.n)
                s.setValue(mm.s * 100)
            self._mostrar_avisos(d, s2)
        finally:
            self._carregando = False
            self.esquema.update()

    def dados(self) -> tuple:
        """(AlavancaDados, SapataDados do P2 ou None) dos campos (m)."""
        def arranjo(k):
            usar, phi, n, s = self.arranjos[k]
            return av.ArranjoBarras(phi.currentData(), n.value(), s.value() / 100) if usar.isChecked() else None
        pil = {k: av.Pilar(nome.text().strip() or k.upper(), bx.value() / 100, by.value() / 100)
               for k, (nome, bx, by) in self.pilares.items()}
        d = av.AlavancaDados(
            nome=self.nome.text().strip() or "VA1", **{k: w.value() / 100 for k, w in self.geo.items()}, **pil,
            aco=self.aco.currentData(), fck=self.fck.value() or None, phi_l=self.phi_l.currentData(),
            n_topo=self.n_topo.value(), n_fundo=self.n_fundo.value(),
            pele=av.ArranjoBarras(self.phi_pele.currentData(), self.n_pele.value()) if self.usar_pele.isChecked()
            else None, costura=self.costura.value() / 1e4, phi_costura=self.phi_costura.currentData(),
            phi_t=self.phi_t.currentData(),
            **{k: av.EstribosTrecho(s.value() / 100, r.value()) for k, (s, r) in self.estribos.items()},
            principal=arranjo("principal"), distribuicao=arranjo("distribuicao"),
            compativel_sapatacalc=bool(self._gravados()[0] and self._gravados()[0].compativel_sapatacalc)).com_os_metalicos(self._gravados()[0])
        if not self.usar_s2.isChecked():
            return d, None
        _d, antes = self._gravados()
        malhas = {k: sp.Malha(phi.currentData(), n.value(), s.value() / 100)
                  for k, (phi, n, s) in self.malhas_s2.items()}
        campos = dict(nome=self.nome_s2.text().strip() or "S2", **{k: w.value() / 100 for k, w in self.s2.items()},
                      cobrimento=d.cobrimento, aco=d.aco, fck=d.fck, malhas=malhas,
                      pilares=[(d.p2.id, _ret(d.p2.bx, d.p2.by))])
        # o que só o arquivo traz (trapezoidal, estribos, faixas) fica
        s2 = dataclasses.replace(antes, **campos) if antes is not None else sp.SapataDados(**campos)
        if antes is not None and (antes.pilares[0][0] != d.p2.id if antes.pilares else True):
            s2 = dataclasses.replace(s2, faixas={})
        if d.p2.id in d.perfis:                      # a viga acompanha a borda da sapata do P2 metálico (D-3556)
            d = dataclasses.replace(d, alem=max(0.0, (s2.B - d.p2.bx) / 2))
        return d, s2

    def aplicar(self, *_args) -> bool:
        if self._carregando:
            return False
        self.esquema.update()
        d, s2 = self.dados()
        erros = av.validar(d) + ([f"{s2.nome}: {e}" for e in sp.validar(s2)] if s2 is not None else [])
        if erros:
            self.mensagem.setText("Dados inválidos, o desenho não mudou: " + "; ".join(map(sem_codigos, erros)))
            return False
        app = self.vista.doc.aplicacao
        escala, magro = self.escala.currentData(), self.magro.value() / 100
        if (app.get("tipo") == "alavanca" and app.get("dados") == av.para_dict(d)
                and app.get("sapata2") == (sp.para_dict(s2) if s2 is not None else None)
                and app.get("escala") == escala and abs(app.get("magro", -1) - magro) < 1e-9):
            return False
        self._aplicando = True
        try:
            feito = self.vista.comando_documento(ad.refazer, d, s2, escala, magro)
        finally:
            self._aplicando = False
        if feito:
            self._mostrar_avisos(d, s2)
            self.mensagem.setText(f"Viga alavanca {d.nome} refeita")
        return feito

    def _mostrar_avisos(self, d: av.AlavancaDados, s2=None) -> None:
        self.avisos.clear()
        try:
            self.avisos.addItems(av.detalhar(d, s2)[1])
        except ValueError as erro:
            self.avisos.addItem(str(erro))

    def _ao_mudar_documento(self) -> None:
        if self._carregando or self._aplicando:
            return
        self._preencher()

    # --- arquivo ----------------------------------------------------------------------------------------------------
    def perguntar_arquivo(self, salvar: bool) -> str | None:
        filtro = f"Desenho do Estructo (*{dd.EXTENSAO_DOCUMENTO})"
        if salvar:
            sugestao = str(self.caminho or Path.home() / f"{self.vista.doc.nome or 'alavanca'}{dd.EXTENSAO_DOCUMENTO}")
            caminho, _ = QFileDialog.getSaveFileName(self, "Salvar viga alavanca", sugestao, filtro)
        else:
            caminho, _ = QFileDialog.getOpenFileName(self, "Abrir viga alavanca", str(Path.home()), filtro)
        return caminho or None

    def perguntar_destino_dxf(self) -> str | None:
        base = self.caminho.parent if self.caminho else Path.home()
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", str(base / f"{self.vista.doc.nome}.dxf"),
                                                 "Desenho DXF (*.dxf)")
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
        self.mensagem.setText(f"Viga alavanca gravada em {caminho}")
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
        erros = ad.validar_aplicacao(doc.aplicacao)
        if erros:
            self.mensagem.setText("Não foi possível abrir: " + "; ".join(erros))
            return False
        antes, historico = self.vista.doc, self.vista.historico
        try:
            self.vista.abrir(doc)
            self._preencher()
        except (TypeError, ValueError) as erro:
            self.vista.abrir(antes)
            self.vista.historico = historico
            self._preencher()
            self.mensagem.setText(f"Não foi possível abrir: {erro}")
            return False
        self.caminho = Path(caminho)
        self.vista.enquadrar()
        self.mensagem.setText(f"Viga alavanca aberta de {caminho}")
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
