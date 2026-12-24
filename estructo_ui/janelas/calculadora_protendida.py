"""W.10 (D-289): janela da calculadora de viga e de laje protendidas (menu Calculadora, botões
`calculadora.viga_protendida` e `calculadora.laje_protendida`).

Verificação isolada de uma seção com monocordoalhas engraxadas: seção, cabo na seção e esforços característicos na
seção, sem apoios nem vãos (a laje é uma faixa de 1 m). Formulário à esquerda; à direita os indicadores, o diagrama
das tensões nas fibras extremas com os limites e a memória, refeitos a cada campo válido, sem botão "Aplicar" (padrão
das ferramentas isoladas, P.12d). Sem cálculo aqui: tudo vem de `estructo.protensao.calculadora`.
"""
from __future__ import annotations

import html

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QScrollArea, QSplitter,
                               QTextBrowser, QVBoxLayout, QWidget)

from estructo import unidades as u
from estructo.protensao import calculadora as calc
from estructo.vigas import flexao as fx
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.entrada import CampoNumerico
from estructo_ui.ferramenta_isolada import (
    botao_calcular, marcar_desatualizado,
    ATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo, Rodape, SecaoRecolhivel,
    aplicar_estilo, cartao)
from estructo_ui.tema import CORES
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.esquema_3d import ComEsquema3D, Esquema3D

CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
NOMES_COMBO = {"ato": "Ato", "qp": "Quase perm.", "freq": "Frequente", "rara": "Rara"}


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _combo(nome: str, opcoes, atual, rotulos=None) -> QComboBox:
    c = QComboBox()
    c.setObjectName(nome)
    for i, o in enumerate(opcoes):
        c.addItem(rotulos[i] if rotulos else str(o).replace(".", ","), o)
    c.setCurrentIndex(list(opcoes).index(atual))
    return c


class DiagramaTensoes(ComEsquema3D, QWidget):
    """Seção com o cabo e o centroide e, ao lado, o diagrama linear das tensões de cada combinação (topo e fundo),
    com a faixa admissível sombreada e o valor nas fibras; fora do limite em vermelho."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diagramaTensoesProtendida")
        self.setMinimumHeight(250)
        self.resultado: calc.ResultadoProtendida | None = None
        self.geometria = None          # 07/12: (SecaoProt, y_cabo em m) dos campos, sem cálculo

    def definir(self, r: calc.ResultadoProtendida | None) -> None:
        self.resultado = r
        self.geometria = None
        self.update()

    def definir_geometria(self, sp, y_cabo: float | None) -> None:
        """07/12/2026 (Eng. Rodrigo): seção e cabo acompanham os campos na hora; as tensões esperam o Calcular."""
        self.resultado = None
        self.geometria = (sp, y_cabo) if sp is not None else None
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        r = self.resultado
        if r is None and self.geometria is None:
            p.end()
            return
        texto = QColor(CORES.texto)
        sec = r.sp.sec if r is not None else self.geometria[0].sec
        y_cabo_m = r.dados.y_cabo if r is not None else self.geometria[1]
        m_top, m_bot = 46.0, 34.0
        alt = max(self.height() - m_top - m_bot, 40.0)
        # seção na própria escala (cabe em 22 % da largura e na altura); os diagramas usam a altura toda, para a laje
        # fina não achatar as tensões
        esc = min(alt / sec.h, 0.22 * self.width() / max(sec.bf, sec.bw))
        hs = sec.h * esc
        y0 = m_top + (alt - hs) / 2
        cx = 16 + max(sec.bf, sec.bw) * esc / 2
        caneta = QPen(texto, 1.4)
        p.setPen(caneta)
        p.setBrush(QBrush(QColor(CORES.hachura_corte_fundo)))
        pts = []
        bw, bf, hf = sec.bw * esc, sec.bf * esc, sec.hf * esc
        if sec.tipo == "T" or (sec.hf > 0 and sec.bf > sec.bw):
            pts = [(-bf / 2, 0), (bf / 2, 0), (bf / 2, hf), (bw / 2, hf), (bw / 2, hs), (-bw / 2, hs), (-bw / 2, hf),
                   (-bf / 2, hf)]
        else:
            pts = [(-bw / 2, 0), (bw / 2, 0), (bw / 2, hs), (-bw / 2, hs)]
        p.drawPolygon(QPolygonF([QPointF(cx + x, y0 + y) for x, y in pts]))
        # centroide e cabo
        y_cg = y0 + sec.y_cg * esc
        p.setPen(QPen(QColor(CORES.texto_secundario), 1, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(cx - bf / 2 - 6, y_cg), QPointF(cx + bf / 2 + 6, y_cg))
        f = QFont(self.font())
        f.setPointSizeF(max(f.pointSizeF() - 1, 7))
        p.setFont(f)
        if y_cabo_m is not None and 0 <= y_cabo_m * 100 <= sec.h:
            y_cabo = y0 + hs - y_cabo_m * 100 * esc
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(CORES.vermelho)))
            p.drawEllipse(QPointF(cx, y_cabo), 4.5, 4.5)
            if r is not None:
                p.setPen(texto)
                p.drawText(QPointF(cx + bw / 2 + 6, y_cabo + 4), f"e = {_n(r.e, 1)} cm")
        p.setPen(texto)
        p.drawText(QRectF(4, 4, cx * 2 + 40, 18), Qt.AlignmentFlag.AlignLeft, "Seção")
        if r is None:                         # só a geometria: as tensões esperam o Calcular
            x_ini = cx + max(bf, bw) / 2 + 40
            p.setPen(QColor(CORES.ambar))
            p.drawText(QRectF(x_ini, 0, self.width() - x_ini - 10, self.height()),
                       Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       "Tensões: clique em Calcular (F5)")
            p.end()
            return
        # diagramas: um por combinação
        x_ini = cx + max(bf, bw) / 2 + 70
        y0, hs = m_top, alt
        largura = (self.width() - x_ini - 10) / 4
        por = {(t.combo, t.fibra): t for t in r.tensoes}
        valores = [abs(v) for t in r.tensoes for v in (t.sigma_t, t.sigma_c, t.limite_c, t.limite_t or 0.0)]
        smax = max(valores + [1.0])
        for k, combo in enumerate(calc.COMBOS):
            x_c = x_ini + k * largura + largura / 2
            meia = largura / 2 - 14
            esc_s = meia / smax
            p.setPen(texto)
            p.drawText(QRectF(x_c - largura / 2, 4, largura, 18), Qt.AlignmentFlag.AlignHCenter, NOMES_COMBO[combo])
            ti, ts = por[combo, "inf"], por[combo, "sup"]
            # faixa admissível (tração à direita, compressão à esquerda)
            lt = ti.limite_t if ti.limite_t is not None else smax * 1.05
            faixa = QRectF(x_c + ti.limite_c * esc_s, y0, (lt - ti.limite_c) * esc_s, hs)
            p.fillRect(faixa, QColor(46, 125, 50, 28))
            p.setPen(QPen(QColor(CORES.verde_ok), 1, Qt.PenStyle.DashLine))
            for xl in ((ti.limite_c,) + ((ti.limite_t,) if ti.limite_t is not None else ())):
                p.drawLine(QPointF(x_c + xl * esc_s, y0 - 4), QPointF(x_c + xl * esc_s, y0 + hs + 4))
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.drawLine(QPointF(x_c, y0 - 6), QPointF(x_c, y0 + hs + 6))
            # envoltória: os dois diagramas (variável presente e ausente) com os extremos de cada fibra
            for s_sup, s_inf in ((ts.sigma_t, ti.sigma_c), (ts.sigma_c, ti.sigma_t)):
                ok = ti.ok and ts.ok
                cor = QColor(CORES.petroleo_escuro if ok else CORES.vermelho)
                cor_f = QColor(cor)
                cor_f.setAlpha(60)
                p.setPen(QPen(cor, 1.4))
                p.setBrush(QBrush(cor_f))
                p.drawPolygon(QPolygonF([QPointF(x_c, y0), QPointF(x_c + s_sup * esc_s, y0),
                                         QPointF(x_c + s_inf * esc_s, y0 + hs), QPointF(x_c, y0 + hs)]))
            for t, y_txt in ((ts, y0 - 8), (ti, y0 + hs + 18)):
                v = t.sigma_t if abs(t.sigma_t) >= abs(t.sigma_c) and t.sigma_t > 0 else t.sigma_c
                p.setPen(QColor(CORES.vermelho) if not t.ok else texto)
                p.drawText(QRectF(x_c - largura / 2, y_txt - 13, largura, 16), Qt.AlignmentFlag.AlignHCenter,
                           _n(v, 2))
        p.setPen(QColor(CORES.texto_secundario))
        p.drawText(QRectF(x_ini, self.height() - 14, self.width() - x_ini, 14), Qt.AlignmentFlag.AlignRight,
                   "MPa · compressão à esquerda · faixa verde = admissível")
        p.end()


class JanelaCalculadoraProtendida(QDialog):
    def __init__(self, pai: QWidget | None = None, elemento: str = calc.VIGA, perfil: str | None = None) -> None:
        super().__init__(pai)
        self.elemento = elemento
        laje = elemento == calc.LAJE
        self.setObjectName("janelaCalculadoraLajeProtendida" if laje else "janelaCalculadoraVigaProtendida")
        titulo = "Calculadora de laje protendida" if laje else "Calculadora de viga protendida"
        self.setWindowTitle(titulo)
        self.resultado: calc.ResultadoProtendida | None = None
        self.erro: str | None = None
        base = calc.DadosProtendida()

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda *_: self._entrada_mudou())
            return c

        def numero(nome, valor, minimo, maximo, casas=2):
            return campo(nome, "adimensional", valor, minimo=minimo, maximo=maximo, casas=casas)

        # seção
        self.bw = campo("bw", "dimensao_secao", 0.30, minimo=0.10, maximo=3.0)
        self.h = campo("h", "dimensao_secao", 0.20 if laje else 0.70, minimo=0.10, maximo=5.0)
        self.secao_t = QCheckBox("Seção T (mesa em cima)")
        self.secao_t.setObjectName("secaoT")
        self.bf = campo("bf", "dimensao_secao", 1.20, minimo=0.10, maximo=10.0)
        self.hf = campo("hf", "dimensao_secao", 0.12, minimo=0.04, maximo=1.0)
        self.fck = _combo("fck", CLASSES, 35)
        self.fckj = numero("fckj", 25.0, 15.0, 90.0, 1)
        # cabo
        self.cordoalha = _combo("cordoalha", tuple(calc.CORDOALHAS), "12,7",
                                [f"Ø{k} mm CP 190 RB ({_n(v, 3)} cm²)" for k, v in calc.CORDOALHAS.items()])
        self.n = numero("n", 8.0, 1.0, 60.0, 0)
        self.feixe = numero("feixe", 4.0, 1.0, 6.0, 0)
        self.espacamento = campo("espacamento", "dimensao_secao", 0.80, minimo=0.10, maximo=3.0)
        self.y_cabo = campo("yCabo", "dimensao_secao", 0.04 if laje else 0.08, minimo=0.01, maximo=5.0)
        self.perda_i = numero("perdaImediata", 100 * base.perda_imediata, 0.0, 49.0, 1)
        self.perda_d = numero("perdaDiferida", 100 * base.perda_diferida, 0.0, 49.0, 1)
        # esforços característicos
        mg1, mg2, mq, vg, vq = (32.0, 12.8, 19.2, 28.0, 12.0) if laje else (157.5, 120.0, 150.0, 150.0, 80.0)
        self.mg1 = campo("mg1", "momento", mg1)
        self.mg2 = campo("mg2", "momento", mg2)
        self.mq = campo("mq", "momento", mq)
        self.m_hip = campo("mHip", "momento", 0.0)
        self.vg = campo("vg", "forca", vg, minimo=0.0)
        self.vq = campo("vq", "forca", vq, minimo=0.0)
        self.alfa = numero("alfaCabo", 0.0, -30.0, 30.0, 1)
        # critérios
        self.nivel = _combo("nivel", (1, 2, 3), 1, ["1 — parcial (CAA I e II)", "2 — limitada (CAA III e IV)",
                                                    "3 — completa"])
        self.esbeltez = _combo("esbeltez", (False, True), laje, ["ℓ/dp ≤ 35", "ℓ/dp > 35"])
        self.psi1 = numero("psi1", base.psi1, 0.0, 1.0)
        self.psi2 = numero("psi2", base.psi2, 0.0, 1.0)
        self.dl = campo("dl", "dimensao_secao", base.dl, minimo=0.02, maximo=0.20)

        self.secao_t.toggled.connect(self._habilitar)
        for c in (self.fck, self.cordoalha, self.nivel, self.esbeltez):
            c.currentIndexChanged.connect(lambda *_: self._entrada_mudou())

        un = "por metro" if laje else "na seção"
        linhas_secao = ((("h", self.h),) if laje else
                        (("bw", self.bw), ("h", self.h), ("", self.secao_t), ("bf", self.bf), ("hf", self.hf)))
        linhas_secao += (("fck (MPa)", self.fck), ("fckj no ato (MPa)", self.fckj))
        linhas_cabo = (("Cordoalha", self.cordoalha),)
        linhas_cabo += ((("Cordoalhas por feixe", self.feixe), ("Espaçamento dos feixes", self.espacamento)) if laje
                        else (("Cordoalhas", self.n),))
        linhas_cabo += (("Cabo: altura do fundo", self.y_cabo), ("Perda imediata (%)", self.perda_i),
                        ("Perda diferida (%)", self.perda_d))
        form = QWidget()
        coluna = QVBoxLayout(form)
        coluna.setContentsMargins(0, 0, 6, 0)
        coluna.setSpacing(10)
        # P.12f2: o esquema em 3D cotado acompanha os campos junto com a seção do diagrama
        self.esquema = Esquema3D(lambda: cenas.laje_protendida(self.dados(), self.espacamento.valor()) if laje
                                 else cenas.viga_protendida(self.dados()))
        self.diagrama = DiagramaTensoes()
        self.diagrama.espelho = self.esquema
        coluna.addWidget(cartao(self.esquema, "Esquema"))
        self.secoes: dict[str, SecaoRecolhivel] = {}
        for titulo_s, simbolo, aberta, linhas in (
                ("Faixa de 1 m da laje" if laje else "Seção transversal", "⬡", True, linhas_secao),
                ("Cordoalhas na seção", "≈", True, linhas_cabo),
                (f"Esforços característicos {un}", "⤓", True,
                 (("Mg1 (no ato: peso próprio)", self.mg1), ("Mg2 (demais permanentes)", self.mg2),
                  ("Mq (variável)", self.mq), ("M hiperestático (P∞)", self.m_hip), ("Vg", self.vg), ("Vq", self.vq),
                  ("Inclinação do cabo (°, + alivia V)", self.alfa))),
                ("Critérios", "⚙", False, (("Nível de protensão", self.nivel), ("Esbeltez do tramo (17.2.2)",
                                                                                 self.esbeltez),
                                           ("ψ1", self.psi1), ("ψ2", self.psi2), ("d′ da passiva", self.dl)))):
            sec = SecaoRecolhivel(titulo_s, aberta, simbolo=simbolo)
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                f.addRow(rot, w)
            sec.layout_conteudo.addLayout(f)
            coluna.addWidget(sec)
            self.secoes[titulo_s] = sec
        nota = QLabel("Momentos positivos tracionam embaixo. Monocordoalhas engraxadas (sem aderência); as perdas são "
                      "frações informadas (sem traçado). A aplicação «Viga protendida» calcula as perdas pelo cabo.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(420)

        self.saida = QTextBrowser()
        self.saida.setObjectName("resultadoCalculadoraProtendida")
        self.ind_cordoalhas = CartaoIndicador("Cordoalhas", "≈")
        self.ind_passiva = CartaoIndicador("Armadura passiva", "⫽⫽")
        self.ind_situacao = CartaoIndicador("Situação", "✓")
        kpis = QHBoxLayout()
        kpis.setSpacing(10)
        for c in (self.ind_cordoalhas, self.ind_passiva, self.ind_situacao):
            kpis.addWidget(c, 1)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.setSpacing(10)
        cd.addLayout(kpis)
        cd.addWidget(cartao(self.diagrama, "Tensões nas fibras extremas (estádio I)"))
        cd.addWidget(cartao(self.saida, "Memória de cálculo"), 1)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([470, 830])
        divisor.setHandleWidth(10)

        cabecalho = CabecalhoFerramenta(titulo.replace("Calculadora de ", "Calculadora de ").strip())
        self.calcular_bt = botao_calcular(self.recalcular)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora protendida",
                                     documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        perfil_un = " · ".join(u.unidade_de_apresentacao(g, perfil) for g in ("dimensao_secao", "forca", "momento"))
        self.faixa_estado = FaixaEstado()
        rodape = Rodape()
        rodape.adicionar(self.faixa_estado, 1)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        info = ("Faixa de 1 m · cordoalhas por metro" if laje else "Uma seção") + \
            " · sem apoios nem vãos · não lê o modelo nem o solver"
        cc.addWidget(FaixaInfo(info, perfil_un))
        cc.addWidget(divisor, 1)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(0)
        caixa.addWidget(cabecalho)
        caixa.addWidget(corpo, 1)
        caixa.addWidget(rodape)
        self.resize(1320, 900)
        aplicar_estilo(self)
        self._habilitar()
        self.recalcular()

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def _habilitar(self) -> None:
        for w in (self.bf, self.hf):
            w.setEnabled(self.secao_t.isChecked())
        if hasattr(self, "faixa_estado"):
            self._entrada_mudou()

    def _entrada_mudou(self) -> None:
        """06/12/2026 (Eng. Rodrigo): sem cálculo em tempo real; a mudança só marca o resultado como desatualizado.
        07/12/2026: a seção e o cabo do diagrama acompanham os campos na hora (as tensões esperam o Calcular)."""
        marcar_desatualizado(self.faixa_estado)
        if hasattr(self, "diagrama"):
            d = self.dados()
            try:
                sp = calc.secao(d) if d is not None else None
            except (calc.ErroCalculadora, fx.ErroEntrada, ValueError):
                sp = None
            self.diagrama.definir_geometria(sp, d.y_cabo if d is not None else None)

    def _campos(self) -> list[CampoNumerico]:
        cs = [self.h, self.fckj, self.y_cabo, self.perda_i, self.perda_d, self.mg1, self.mg2, self.mq, self.m_hip,
              self.vg, self.vq, self.alfa, self.psi1, self.psi2, self.dl]
        if self.elemento == calc.LAJE:
            return cs + [self.feixe, self.espacamento]
        cs += [self.bw, self.n]
        return cs + ([self.bf, self.hf] if self.secao_t.isChecked() else [])

    def dados(self) -> calc.DadosProtendida | None:
        """Os dados do formulário em m, kN, kN·m e MPa, ou None se algum campo está inválido."""
        if any(c.valor() is None for c in self._campos()):
            return None
        laje = self.elemento == calc.LAJE
        t = not laje and self.secao_t.isChecked()
        n = self.feixe.valor() / self.espacamento.valor() if laje else round(self.n.valor())
        return calc.DadosProtendida(
            elemento=self.elemento, bw=self.bw.valor(), h=self.h.valor(), bf=self.bf.valor() if t else None,
            hf=self.hf.valor() if t else None, fck=float(self.fck.currentData()), fckj=self.fckj.valor(), n=float(n),
            cordoalha=self.cordoalha.currentData(), y_cabo=self.y_cabo.valor(),
            perda_imediata=self.perda_i.valor() / 100, perda_diferida=self.perda_d.valor() / 100,
            mg1=self.mg1.valor(), mg2=self.mg2.valor(), mq=self.mq.valor(), m_hip=self.m_hip.valor(),
            vg=self.vg.valor(), vq=self.vq.valor(), alfa_cabo=self.alfa.valor(),
            esbelta=bool(self.esbeltez.currentData()), nivel=int(self.nivel.currentData()), psi1=self.psi1.valor(),
            psi2=self.psi2.valor(), dl=self.dl.valor())

    def documentos_do_detalhe(self):
        """P.12d6b: a seção com a ativa e a passiva do último Calcular (`calculadoras_detalhe.documento_protendida`)."""
        from estructo.aplicacoes import calculadoras_detalhe as cd
        return [cd.documento_protendida(self.resultado)] if self.resultado is not None else []

    def recalcular(self) -> None:
        if not hasattr(self, "saida"):
            return
        d = self.dados()
        if d is None:
            self.resultado, self.erro = None, "Corrija os campos marcados."
        else:
            try:
                self.resultado, self.erro = calc.calcular(d), None
            except (calc.ErroCalculadora, fx.ErroEntrada, ValueError) as e:
                self.resultado, self.erro = None, str(e)
        self.saida.setHtml(self._html())
        self.diagrama.definir(self.resultado)
        self._indicadores()

    def _texto_n(self, n: float) -> str:
        if self.elemento == calc.LAJE:
            return f"{_n(n, 2)} /m"
        return f"{n:.0f}"

    def _indicadores(self) -> None:
        r = self.resultado
        if r is None:
            for c in (self.ind_cordoalhas, self.ind_passiva, self.ind_situacao):
                c.definir("—")
            self.faixa_estado.definir(FALHA, f"Sem resultado: {(self.erro or '').rstrip('.')}. Nenhum valor anterior "
                                             "é mostrado.")
            return
        d = r.dados
        sem_protensao = r.n_min is not None and r.n_min <= (1 if d.elemento == calc.VIGA else 0.05)
        minimo = (f"mínimo {self._texto_n(r.n_min)}" if r.n_min is not None else "nenhum n atende em serviço")
        if sem_protensao:
            minimo = "as tensões em serviço não pedem mais"
        elif d.elemento == calc.LAJE and r.n_min is not None:
            minimo += f" (feixe a cada {_n(self.feixe.valor() / r.n_min, 2)} m)"
        self.ind_cordoalhas.definir(self._texto_n(d.n), minimo,
                                    CORES.verde_ok if r.ok_servico else CORES.vermelho)
        sufixo = "/m" if d.elemento == calc.LAJE else ""
        self.ind_passiva.definir(f"{_n(r.as_inf)} | {_n(r.as_sup)}", f"cm²{sufixo} · embaixo | em cima")
        self.ind_situacao.definir("Atende" if r.ok else "NÃO atende", "às verificações executadas",
                                  CORES.verde_ok if r.ok else CORES.vermelho)
        self.faixa_estado.definir(ATUALIZADO, "Resultado das entradas atuais; \"Atende\" vale só para as verificações "
                                              "executadas.")

    # --- apresentação ----------------------------------------------------------------------------------------------
    def _html(self) -> str:
        if self.resultado is None:
            return f"<p style='color:{CORES.vermelho}'><b>Sem resultado.</b> {html.escape(self.erro or '')}</p>"
        r, d = self.resultado, self.resultado.dados
        um = u.unidade_de_apresentacao("momento")
        uf = u.unidade_de_apresentacao("forca")
        km, kf = u.grandeza("momento").fator(um), u.grandeza("forca").fator(uf)
        laje = d.elemento == calc.LAJE
        pm_ = "/m" if laje else ""
        sp = r.sp
        cor = CORES.verde_ok if r.ok else CORES.vermelho
        partes = [f"<h3 style='color:{cor}'>{'Atende' if r.ok else 'NÃO atende'}</h3>"]
        partes.append(
            "<h4>Seção e protensão</h4>"
            f"<p>A = {_n(sp.area, 0)} cm²; I = {_n(sp.inercia, 0)} cm⁴; y<sub>inf</sub> = {_n(sp.yb, 1)} cm; "
            f"W<sub>inf</sub> = {_n(sp.w_inf, 0)} cm³; W<sub>sup</sub> = {_n(sp.w_sup, 0)} cm³; e = {_n(r.e, 1)} cm<br>"
            f"σpi = {_n(r.p_i / r.ap * 10, 1)} MPa (9.6.1.2.1) → Pi = {_n(r.p_i / kf)} {uf} por cordoalha; "
            f"n = {self._texto_n(d.n)}<br>"
            f"P0 = {_n(r.p0 / kf)} {uf}{pm_} (perda imediata {_n(100 * d.perda_imediata, 1)} %); "
            f"P∞ = {_n(r.pinf / kf)} {uf}{pm_} (perda diferida {_n(100 * d.perda_diferida, 1)} %)<br>"
            f"Núcleo com P∞: momentos externos entre {_n(r.nucleo[1] / km)} e {_n(r.nucleo[0] / km)} {um}{pm_} não "
            "tracionam a seção.</p>")
        linhas = []
        for t in r.tensoes:
            cor_t = CORES.verde_ok if t.ok else CORES.vermelho
            lt = "—" if t.limite_t is None else _n(t.limite_t)
            linhas.append(f"<tr><td>{NOMES_COMBO[t.combo]}</td><td>{'fundo' if t.fibra == 'inf' else 'topo'}</td>"
                          f"<td align='right'>{_n(t.sigma_c)}</td><td align='right'>{_n(t.sigma_t)}</td>"
                          f"<td align='right'>{_n(t.limite_c)}</td><td align='right'>{lt}</td>"
                          f"<td style='color:{cor_t}'>{'✓' if t.ok else '✕'}</td></tr>")
        criterios = sorted({(t.combo, t.criterio) for t in r.tensoes}, key=lambda c: calc.COMBOS.index(c[0]))
        partes.append(
            "<h4>Tensões (MPa, compressão negativa; envoltória com e sem a variável)</h4>"
            "<table cellspacing='0' cellpadding='3' border='1' style='border-collapse:collapse'>"
            "<tr><th>Combinação</th><th>Fibra</th><th>σ mín.</th><th>σ máx.</th><th>Lim. compr.</th>"
            "<th>Lim. tração</th><th></th></tr>" + "".join(linhas) + "</table><p>" +
            "<br>".join(f"{NOMES_COMBO[c]}: {html.escape(txt)}" for c, txt in criterios) + "</p>")
        n_txt = (f"menor número que atende às tensões em serviço: <b>{self._texto_n(r.n_min)}</b>"
                 if r.n_min is not None else "nenhum número de cordoalhas até o máximo atende em serviço")
        partes.append(f"<p>Cordoalhas: {n_txt} (o ato não melhora com mais cordoalhas: pede passiva ou etapas).</p>")
        partes.append(
            "<h4>ELU de flexão (17.2.2, 11.7.1)</h4>"
            f"<p>Md,máx = {_n(r.md_max / km)} {um}{pm_}; Md,mín = {_n(r.md_min / km)} {um}{pm_}<br>"
            f"Δσp = {_n(r.delta_sigma_p[0], 1)} MPa (positivo), {_n(r.delta_sigma_p[1], 1)} MPa (negativo), "
            f"{'ℓ/dp > 35' if d.esbelta else 'ℓ/dp ≤ 35'}<br>"
            f"As,ELU = {_n(r.as_elu_inf)} cm²{pm_} embaixo e {_n(r.as_elu_sup)} cm²{pm_} em cima; "
            f"As,mín = {_n(r.as_min)} cm²{pm_} (ρmin − 0,5ρp ≥ 0,5ρmin); armadura do ato (17.2.4.3.2) "
            f"{_n(r.as_ato_inf)} | {_n(r.as_ato_sup)} cm²{pm_}<br>"
            f"<b>Passiva: {_n(r.as_inf)} cm²{pm_} embaixo e {_n(r.as_sup)} cm²{pm_} em cima</b></p>")
        c = r.cortante
        if laje:
            partes.append(
                "<h4>Cortante sem armadura transversal (19.4.1)</h4>"
                f"<p>VSd = {_n(c.vsd / kf)} {uf}/m; σcp = 0,9·P∞/A = {_n(c.sigma_cp)} MPa; ρ1 = {_n(100 * c.rho1, 3)} %; "
                f"k = 1 (hipótese conservadora); VRd1 = {_n(c.vrd1 / kf)} {uf}/m "
                f"{'≥' if c.ok(calc.LAJE) else '<'} VSd</p>")
        else:
            partes.append(
                "<h4>Cortante (17.4, modelo I)</h4>"
                f"<p>VSd = {_n(c.vsd / kf)} {uf} (componente do cabo {_n(c.vp / kf)} {uf}); "
                f"VRd2 = {_n(c.vrd2 / kf)} {uf}; M0 = {_n(c.m0 / km)} {um}; Vc = {_n(c.vc / kf)} {uf}<br>"
                f"<b>Asw/s = {_n(c.asw)} cm²/m</b> (mínima {_n(c.asw_min)} cm²/m)</p>")
        if r.avisos:
            itens = "".join(f"<li>{html.escape(nas_unidades_da_tela(a))}</li>" for a in r.avisos)
            partes.append(f"<h4 style='color:{CORES.ambar}'>Avisos</h4><ul>{itens}</ul>")
        partes.append("<p style='color:gray'>Hipóteses adotadas: perdas como frações informadas; compressão em serviço "
                      "≤ 0,6·fck; Δσp com bc = bw; laje com k = 1 e σcp com 0,9·P∞.</p>")
        return "".join(partes)
