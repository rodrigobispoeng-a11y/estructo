"""U.12e: janela da calculadora de pilar isolado (aba Calculadora, botão `calculadora.pilar`; P.12).

Um lance retangular com uma combinação de ELU: o formulário fica à esquerda e o resultado à direita, refeito a cada
campo válido, sem botão "Aplicar" (padrão da família e da calculadora de viga). O botão "Interação N-Mx-My" abre o
visualizador do pilar (U.12) com a seção escolhida e as seções verificadas. Sem cálculo aqui: tudo vem de
`estructo.pilares.calculadora`. Forças e momentos na unidade de apresentação do perfil (tf e tf·m no perfil TQS); o
núcleo recebe kN e kN·m. As opções do pilar vêm da Central de critérios do projeto aberto (U.10e) ou dos padrões.
"""
from __future__ import annotations

import html

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as u
from estructo.pilares import calculadora as calc
from estructo.pilares.arranjos import SemArranjo
from estructo.pilares.obliqua import (
    METODO_CURVATURA,
    METODO_KAPPA_DIRETO,
    METODO_KAPPA_ITERATIVO,
    METODO_NM1R,
)
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema import CORES

FORMAS_PILAR = (("retangular", "Retangular"), ("L", "Em L"), ("U", "Em U"), ("vazada", "Vazada"),
               ("circular", "Circular"))                                              # U.10b2e, U.10b2m
CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
ESTRIBOS = (None, 5.0, 6.3, 8.0, 10.0, 12.5)       # None: o de menor consumo entre as bitolas dos critérios (U.10c2)
METODOS = ((METODO_CURVATURA, "Curvatura aproximada (15.8.3.3.2)"),
           (METODO_KAPPA_ITERATIVO, "Rigidez κ aproximada, iterativa (15.8.3.3.3)"),
           (METODO_KAPPA_DIRETO, "Rigidez κ aproximada, direta (15.8.3.3.3)"),
           (METODO_NM1R, "Diagrama N-M-1/r (15.8.3.3.4)"))

NOMES_SECAO = {"topo": "topo", "base": "base", "intermediaria": "intermediária",
               "max_1a_ordem": "máximo de 1ª ordem", "envoltoria_minima": "envoltória mínima"}


def _n(v: float, casas: int = 2) -> str:
    if round(v, casas) == 0:
        v = 0.0                                     # sem "-0,00"
    return f"{v:.{casas}f}".replace(".", ",")


def _combo(nome: str, opcoes, atual, rotulos=None) -> QComboBox:
    c = QComboBox()
    c.setObjectName(nome)
    for i, o in enumerate(opcoes):
        c.addItem(rotulos[i] if rotulos else f"{o:g}".replace(".", ","), o)
    c.setCurrentIndex(list(opcoes).index(atual))
    return c


def _opcoes_do_pai(pai):
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios

    projeto = getattr(pai, "projeto", None)
    try:
        return opcoes_dos_criterios(projeto.criterios if projeto is not None else ())
    except ValueError:
        return OpcoesPilar()


class JanelaCalculadoraPilar(QDialog):
    def __init__(self, pai: QWidget | None = None, perfil: str | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCalculadoraPilar")
        self.setWindowTitle("Calculadora de pilar de concreto armado")
        self.resize(1100, 740)
        self.resultado: calc.ResultadoPilar | None = None
        self.erro: str | None = None
        self.opcoes = _opcoes_do_pai(pai)
        self._interacao = None

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda _v: self.recalcular())
            return c

        d0 = calc.DadosPilar()
        self.forma = _combo("formaPilar", tuple(k for k, _ in FORMAS_PILAR), "retangular",
                            rotulos=[t for _, t in FORMAS_PILAR])
        self.esp_x = campo("espX", "dimensao_secao", d0.esp_x, minimo=0.10, maximo=2.0)
        self.esp_y = campo("espY", "dimensao_secao", d0.esp_y, minimo=0.10, maximo=2.0)
        # U.10b2m: aba da direita da U (U.10b2k); 0 = igual à da esquerda
        self.esp_x2 = campo("espX2", "dimensao_secao", d0.esp_x2, minimo=0.0, maximo=2.0)
        self.h2 = campo("h2", "dimensao_secao", d0.h2, minimo=0.0, maximo=5.0)
        self.b = campo("b", "dimensao_secao", d0.b, minimo=0.12, maximo=3.0)
        self.h = campo("h", "dimensao_secao", d0.h, minimo=0.12, maximo=5.0)
        self.cobrimento = campo("cobrimento", "dimensao_secao", d0.cobrimento, minimo=0.015, maximo=0.10)
        self.comprimento = campo("comprimento", "comprimento", d0.comprimento, minimo=0.5, maximo=30.0)
        self.le_x = campo("leX", "comprimento", d0.le_x, minimo=0.5, maximo=60.0)
        self.le_y = campo("leY", "comprimento", d0.le_y, minimo=0.5, maximo=60.0)
        self.fck = _combo("fck", CLASSES, 30)
        self.estribo = _combo("estribo", ESTRIBOS, 5.0,
                              rotulos=["automático"] + [f"{e:g}".replace(".", ",") for e in ESTRIBOS[1:]])
        self.metodo = _combo("metodo", tuple(m for m, _ in METODOS), METODO_CURVATURA,
                             rotulos=[t for _, t in METODOS])
        self.n = campo("n", "forca", d0.n)
        self.mx_topo = campo("mxTopo", "momento", 0.0)
        self.my_topo = campo("myTopo", "momento", 0.0)
        self.mx_base = campo("mxBase", "momento", 0.0)
        self.my_base = campo("myBase", "momento", 0.0)
        self.vx = campo("vx", "forca", 0.0)
        self.vy = campo("vy", "forca", 0.0)
        self.t = campo("t", "momento", 0.0)
        for c in (self.fck, self.estribo, self.metodo, self.forma):
            c.currentIndexChanged.connect(lambda _i: self.recalcular())

        form = QWidget()
        coluna = QVBoxLayout(form)
        self._form_de: dict = {}
        for titulo, linhas in (
                ("Seção (b em x, h em y)", (("Forma", self.forma), ("b", self.b), ("h", self.h),
                                            ("Espessura em x (pernas em y)", self.esp_x),
                                            ("Espessura em y (pernas em x)", self.esp_y),
                                            ("Espessura da aba direita (0 = igual)", self.esp_x2),
                                            ("Altura da aba direita (0 = h)", self.h2), ("Cobrimento", self.cobrimento),
                                            ("fck (MPa)", self.fck), ("Ø estribo (mm)", self.estribo))),
                ("Lance e 2ª ordem local", (("Comprimento", self.comprimento), ("ℓe para Mx", self.le_x),
                                            ("ℓe para My", self.le_y), ("Método", self.metodo))),
                ("Esforços de cálculo (ELU)", (("Nd (+ compressão)", self.n), ("Mx no topo", self.mx_topo),
                                               ("My no topo", self.my_topo), ("Mx na base", self.mx_base),
                                               ("My na base", self.my_base), ("Vx", self.vx), ("Vy", self.vy),
                                               ("T (torção)", self.t)))):
            g = QGroupBox(titulo)
            f = QFormLayout(g)
            for rot, w in linhas:
                f.addRow(rot, w)
                self._form_de[w] = f
            coluna.addWidget(g)
        nota = QLabel("Calculadora isolada: não lê o modelo nem o pórtico. Esforços de cálculo de 1ª ordem (já "
                      "majorados, com a 2ª ordem global se houver); My > 0 comprime o lado +x e Mx > 0 o lado −y. "
                      "A 2ª ordem local e o momento mínimo são do próprio cálculo.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form)

        self.saida = QTextBrowser()
        self.saida.setObjectName("resultadoCalculadoraPilar")
        self.botao_interacao = QPushButton("Interação N-Mx-My…")
        self.botao_interacao.setObjectName("abrirInteracao")
        self.botao_interacao.clicked.connect(self.abrir_interacao)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.addWidget(self.saida, 1)
        cd.addWidget(self.botao_interacao)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setSizes([420, 680])
        caixa = QHBoxLayout(self)
        caixa.addWidget(divisor)
        self.recalcular()

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def dados(self) -> calc.DadosPilar | None:
        """Os dados do formulário em m, kN e kN·m, ou None se algum campo está inválido."""
        campos = (self.b, self.h, self.cobrimento, self.comprimento, self.le_x, self.le_y, self.n, self.mx_topo,
                  self.my_topo, self.mx_base, self.my_base, self.vx, self.vy, self.t)
        forma = self.forma.currentData()
        circular = forma == "circular"
        if circular:                                      # U.10b2m: h = b (diâmetro); o campo h fica escondido
            campos = tuple(c for c in campos if c is not self.h)
        if forma in ("L", "U", "vazada"):
            campos += (self.esp_x, self.esp_y)
        if forma == "U":
            campos += (self.esp_x2, self.h2)
        if any(c.valor() is None for c in campos):
            return None
        u_ = forma == "U"
        return calc.DadosPilar(
            forma=forma, esp_x=self.esp_x.valor() or 0.0, esp_y=self.esp_y.valor() or 0.0,
            esp_x2=(self.esp_x2.valor() or 0.0) if u_ else 0.0, h2=(self.h2.valor() or 0.0) if u_ else 0.0,
            b=self.b.valor(), h=self.b.valor() if circular else self.h.valor(), comprimento=self.comprimento.valor(), le_x=self.le_x.valor(),
            le_y=self.le_y.valor(), fck=float(self.fck.currentData()), cobrimento=self.cobrimento.valor(),
            estribo_mm=self.estribo.currentData(), metodo=self.metodo.currentData(), n=self.n.valor(),
            mx_topo=self.mx_topo.valor(), my_topo=self.my_topo.valor(), mx_base=self.mx_base.valor(),
            my_base=self.my_base.valor(), vx=self.vx.valor(), vy=self.vy.valor(), t=self.t.valor(),
            opcoes=self.opcoes)

    def _visibilidade(self) -> None:
        """U.10b2e/f: L, U e vazada mostram as espessuras e saem com o método geral; cortante e torção pelas almas e
        pelos retângulos (U.10b2f). U.10b2m: a U mostra a aba da direita; a circular só o diâmetro (no campo b)."""
        forma = self.forma.currentData()
        poli = forma in ("L", "U", "vazada")
        for w, ver in ((self.esp_x, poli), (self.esp_y, poli), (self.metodo, forma == "retangular"),
                       (self.esp_x2, forma == "U"), (self.h2, forma == "U"), (self.h, forma != "circular")):
            self._form_de[w].setRowVisible(w, ver)
        self._form_de[self.b].labelForField(self.b).setText("Diâmetro" if forma == "circular" else "b")

    def recalcular(self) -> None:
        if not hasattr(self, "saida"):
            return
        self._visibilidade()
        d = self.dados()
        if d is None:
            self.resultado, self.erro = None, "Corrija os campos marcados."
        else:
            try:
                self.resultado, self.erro = calc.calcular(d), None
            except (SemArranjo, ValueError) as e:
                self.resultado, self.erro = None, str(e)
        self.botao_interacao.setEnabled(self.resultado is not None)
        self.saida.setHtml(self._html())

    def abrir_interacao(self) -> None:
        """Visualizador do pilar (U.12) com a seção do arranjo escolhido e as seções verificadas."""
        if self.resultado is None:
            return
        from estructo_ui.pilares.visualizador import VisualizadorInteracao

        uf = u.unidade_de_apresentacao("forca")
        self._interacao = VisualizadorInteracao(self.resultado.escolha.secao, list(self.resultado.solicitacoes),
                                                titulo="Calculadora de pilar", unidade=uf if uf in ("tf", "kN")
                                                else "tf")
        self._interacao.resize(1200, 760)
        self._interacao.show()

    # --- apresentação ----------------------------------------------------------------------------------------------
    def _html(self) -> str:
        if self.resultado is None:
            return f"<p style='color:{CORES.vermelho}'><b>Sem resultado.</b> {html.escape(self.erro or '')}</p>"
        r = self.resultado
        um, uf = u.unidade_de_apresentacao("momento"), u.unidade_de_apresentacao("forca")
        km, kf = u.grandeza("momento").fator(um), u.grandeza("forca").fator(uf)
        e = r.escolha
        cor = CORES.verde_ok if r.ok else CORES.vermelho
        g = e.resultado.governante()
        partes = [f"<h3 style='color:{cor}'>{'Atende' if r.ok else 'NÃO atende'}</h3>",
                  (f"<p>Dimensões (13.2.3): {html.escape(r.dimensoes.porque)}"
                   f"{' — envoltória do γn nos esforços finais e na entrada da 2ª ordem (conservador, D-300)' if r.dimensoes.gama_n > 1.0 else ''}</p>"),
                  ("<h4>Armadura longitudinal (17.3.5.3, 18.4.2; arranjo de menor peso)</h4>"
                   f"<p><b>{html.escape(e.arranjo.descricao())}</b> — As = {_n(e.arranjo.area * 1e4)} cm² "
                  f"(ρ = {_n(100 * r.taxa)} %)<br>"
                  f"Seção que governa: {html.escape(NOMES_SECAO.get(g.secao.estacao, g.secao.estacao))} — Nd = {_n(g.secao.n / kf)} {uf}, "
                  f"Md,tot (Mx; My) = ({_n(calc.momentos_globais(g.secao)[0] / km)}; "
                  f"{_n(calc.momentos_globais(g.secao)[1] / km)}) {um}, aproveitamento "
                  f"{_n(g.aproveitamento, 3)}</p>")]
        # a envoltória mínima tem muitos pontos: só o pior entra na tabela (todos vão para a interação)
        envoltoria = [v for v in e.resultado.verificadas if v.secao.estacao == "envoltoria_minima"]
        # no método geral (L, U, vazada) há uma intermediária por nó da barra: só a pior entra na tabela
        inter = [v for v in e.resultado.verificadas if v.secao.estacao == "intermediaria"]
        muitas = len(inter) > 2
        mostradas = [v for v in e.resultado.verificadas if v.secao.estacao != "envoltoria_minima"
                     and not (muitas and v.secao.estacao == "intermediaria")]
        if muitas:
            mostradas.insert(min(2, len(mostradas)), max(inter, key=lambda v: v.aproveitamento))
        if envoltoria:
            mostradas.append(max(envoltoria, key=lambda v: v.aproveitamento))

        def rotulo(v):
            nome = NOMES_SECAO.get(v.secao.estacao, v.secao.estacao)
            if v.secao.estacao == "envoltoria_minima":
                return f"{nome} (pior de {len(envoltoria)})"
            if muitas and v.secao.estacao == "intermediaria":
                return f"{nome} (pior de {len(inter)} nós, método geral)"
            if r.dimensoes.gama_n > 1.0:                 # D-300: as duas leituras do γn
                return nome + (" — γn na entrada" if "entrada × γn" in v.secao.porque else " — γn no final")
            return nome

        linhas = "".join(f"<tr><td>{html.escape(rotulo(v))}</td><td>{_n(v.secao.n / kf)}</td>"
                         f"<td>{_n(calc.momentos_globais(v.secao)[0] / km)}</td>"
                         f"<td>{_n(calc.momentos_globais(v.secao)[1] / km)}</td>"
                         f"<td>{_n(v.aproveitamento, 3)}</td></tr>" for v in mostradas)
        sem_asl = " — aproveitamento sem a Asl de torção (17.7.1.2)" if r.torcao_no_arranjo else ""
        partes.append("<h4>Seções verificadas (2ª ordem local, 15.8; momento mínimo, 11.3.3.4.3)"
                      f"{sem_asl}</h4>"
                      f"<table cellspacing=0 cellpadding=3 border=1><tr><th>Seção</th><th>Nd ({uf})</th>"
                      f"<th>Mx ({um})</th><th>My ({um})</th><th>Aproveitamento</th></tr>{linhas}</table>")
        if e.recusados:
            itens = "".join(f"<li>{html.escape(a.descricao())}: {html.escape(m)}</li>" for a, m in e.recusados[-4:])
            partes.append(f"<p>Mais leves recusados (últimos {min(4, len(e.recusados))} de {len(e.recusados)}):"
                          f"</p><ul>{itens}</ul>")
        tr = r.transversal
        cor_t = CORES.verde_ok if tr.ok else CORES.vermelho
        partes.append("<h4>Estribos (18.4.3), cortante (17.4.2.2, modelo I) e torção (17.5)</h4>"
                      f"<p><b style='color:{cor_t}'>Estribo do lance: {html.escape(tr.texto())}</b>"
                      f"{' — governa ' + html.escape(tr.governa) if tr.governa else ''}"
                      f"{'' if tr.ok else ' (NÃO atende: bielas ou sem bitola)'}<br>"
                      f"{html.escape(r.estribo.porque)}</p>")
        if self.forma.currentData() == "circular":
            partes.append("<p>Circular: seção como polígono inscrito de 48 lados, n barras iguais no círculo (mínimo 6, "
                          "18.4.2.2), 2ª ordem pelo método geral; cortante e torção no quadrado inscrito D/√2 "
                          "(hipótese conservadora, D-305).</p>")
        elif self.forma.currentData() != "retangular":
            partes.append("<p>L, U ou vazada: cortante pelas almas paralelas a cada direção (bw = soma delas), torção "
                          "pelos retângulos (17.5.1.4.2) ou pela parede real (17.5.1.4.3); mínimo da 17.4.1.1.1 "
                          "sempre; 2ª ordem pelo método geral (D-301, D-302 e D-303).</p>")
        for c in tr.combinacoes:
            for i, t in enumerate(c.torcoes):
                partes.append(f"<p><b>T</b> no {'retângulo ' + str(i + 1) if len(c.torcoes) > 1 else 'contorno'} = "
                              f"{_n(t.tsd / km)} {um}: TRd2 = {_n(t.trd2 / km)} {um}; A90/s = {_n(t.a90_s * 1e4)} "
                              f"cm²/m por ramo; Asl = {_n(t.asl_total * 1e4)} cm² (descontada das barras da parte na verificação do arranjo, 17.7.1.2)</p>")
            if c.torcoes:
                partes.append(f"<p>VSd/VRd2 + máx(TSd,i/TRd2,i) = {_n(c.interacao_x, 3)} (x), "
                              f"{_n(c.interacao_y, 3)} (y)</p>")
            elif c.torcao is not None:
                t = c.torcao
                partes.append(f"<p><b>T</b> = {_n(t.tsd / km)} {um}: TRd2 = {_n(t.trd2 / km)} {um}; "
                              f"A90/s = {_n(t.a90_s * 1e4)} cm²/m por ramo; Asl = {_n(t.asl_total * 1e4)} cm² "
                              "(descontada das barras na verificação do arranjo, 17.7.1.2); "
                              f"VSd/VRd2 + TSd/TRd2 = {_n(c.interacao_x, 3)} (x), {_n(c.interacao_y, 3)} (y)"
                              "</p>")
        for phi, motivo in tr.recusadas:
            partes.append(f"<p>φ{_n(phi, 1)} recusado: {html.escape(motivo)}</p>")
        for p in r.pendencias:
            partes.append(f"<p style='color:{CORES.vermelho}'><b>Pendente:</b> {html.escape(p)}</p>")
        for nome, c in (("Vx", r.cortante_x), ("Vy", r.cortante_y)):
            ok = "" if c.ok_biela else f" <b style='color:{CORES.vermelho}'>biela esmagada</b>"
            partes.append(f"<p><b>{nome}</b> = {_n(c.vsd / kf)} {uf}: VRd2 = {_n(c.vrd2 / kf)} {uf}, "
                          f"Vc = {_n(c.vc / kf)} {uf}; Asw/s = {_n(c.asw_s * 1e4)} cm²/m"
                          f"{' (dispensada a mínima)' if c.dispensa_minimo else ''}; s,máx = {c.s_max:.0f} mm"
                          f"{ok}</p>")
        return "".join(partes)
