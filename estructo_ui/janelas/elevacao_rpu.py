"""Modo Elevação do editor de lajes protendidas (LP.3a, frente «Lajes protendidas», 06/12/2026).

O arranjo do modo Elevação do EAGLPRO do TQS (captura 06 do levantamento de 05/12/2026, só o arranjo): fundo preto,
quadro «Momentos fletores» em cima, «Perfil do cabo» embaixo com as excentricidades nos pontos notáveis, as linhas de
valores (Mcab e M) no pé e o painel de dados da RPU à direita. As cores dos diagramas são as do editor de armaduras de
as do TQS, como o Eng. Rodrigo explicou em 06/12/2026: verde = momento do cabo (Mcab), vermelho = momento fletor médio
na largura da RPU, magenta = máximo e ciano = mínimo por metro ao longo do corte. Momento positivo desenhado para baixo
(lado tracionado). Sem cálculo aqui: tudo vem de `estructo.lajes.elevacao_rpu`.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import visualizar as lv
from estructo.modelo import protensao_lajes as pl

PRETO = QColor("#000000")
CIANO = QColor(lv.COR_POSITIVO)
VERMELHO = QColor(lv.COR_NEGATIVO)
VERDE = QColor(lv.COR_TEXTO)
AMARELO = QColor("#F2D95A")
MAGENTA = QColor("#FF00FF")
# curvas do quadro de momentos (as do TQS): Mcab, médio, máximo e mínimo
COR_MCAB, COR_MEDIO, COR_MAXIMO, COR_MINIMO = VERDE, VERMELHO, MAGENTA, CIANO
# Cabo na cor do diagrama correspondente (Mcab, verde), pedido do Rodrigo 06/12.
CINZA = QColor("#8A8A8A")
BRANCO = QColor("#E8E8E8")
LARGURA_PAINEL = 300


APOIO_ABAIXO_PX = 18.0          # quanto do apoio aparece abaixo da laje (a 1:50 da viga, 40 cm)


def _fora_dos_apoios(xa: float, xb: float, vaos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Trechos de [xa, xb] fora dos intervalos `vaos` (largura dos apoios em px). Segmento vertical (xa = xb) fica
    se não estiver estritamente dentro de um apoio."""
    if xb < xa:
        xa, xb = xb, xa
    if xa == xb:
        return [] if any(v0 < xa < v1 for v0, v1 in vaos) else [(xa, xb)]
    trechos = [(xa, xb)]
    for v0, v1 in vaos:
        novos = []
        for a, b in trechos:
            if v1 <= a or v0 >= b:
                novos.append((a, b))
                continue
            if v0 > a:
                novos.append((a, v0))
            if v1 < b:
                novos.append((v1, b))
        trechos = novos
    return trechos


def _interrupcao(xa: float, xb: float, y: float) -> list[tuple[float, float]]:
    """Linha de interrupção do apoio como a «quebra» da elevação de vigas (`viga_desenho._quebra`): reta com um
    zigue-zague no meio."""
    m, w, z = (xa + xb) / 2, min(9.0, (xb - xa) / 4), 6.0
    return [(xa, y), (m - w, y), (m - w / 3, y - z), (m + w / 3, y + z), (m + w, y), (xb, y)]


def _texto_centrado(p: QPainter, x: float, y: float, texto: str) -> None:
    """Texto centrado em x com a linha de base em y."""
    p.drawText(QPointF(x - QFontMetricsF(p.font()).horizontalAdvance(texto) / 2.0, y), texto)


def _texto_a_direita(p: QPainter, q: QRectF, y: float, texto: str, margem: float = 10.0) -> None:
    """Texto encostado à direita de dentro do quadro (não invade o painel ao lado)."""
    p.drawText(QPointF(q.right() - margem - QFontMetricsF(p.font()).horizontalAdvance(texto), y), texto)


def _fmt(v: float, casas: int = 2) -> str:
    texto = f"{v:.{casas}f}"
    if texto.startswith("-") and float(texto) == 0.0:          # sem «-0,0»
        texto = texto[1:]
    return texto.replace(".", ",")


# LP.4b: o que cada combinação especial mostra (a 2ª linha do painel)
NOTAS_ESPECIAIS = {"HIPER": "hiperestático de protensão (P∞)",
                   "ATOPRO": "ato: PP + hiperestático em t = 0",
                   "ALÍVIO": "forças de alívio: M total do cabo"}


class VistaElevacaoRpu(QWidget):
    """Elevação de uma RPU: `mostrar(rpu, elevacao, envoltoria, combinacao)`."""

    perfilAlterado = Signal()
    perfilConcluido = Signal()        # fim de uma edição na tela (arrasto solto, excentricidade digitada): gravar

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("elevacaoRpu")
        self.setMinimumSize(700, 420)
        self.rpu = None
        self.ev: el.ElevacaoRpu | None = None
        self.env = None
        self.combinacao = 0
        self.modo = "esforcos"                       # «esforcos» ou «tensoes» (LP.3b)
        self.fck = 30.0                              # MPa, do pavimento (limites do modo Tensões)
        self.finalidades: list[str] = []             # finalidade de cada combinação da lista
        self.criterios: dict = {}                    # «lajes_prot_*» da Central (limites de tensão, perdas)
        self._ponto_ativo: int | None = None
        self._arrastando = False
        self.mensagem = "Escolha uma RPU (Elevação › Detalhar outra RPU) para ver a elevação."

    # --- dados
    def mostrar(self, rpu, ev: el.ElevacaoRpu | None, env, combinacao: int = 0) -> None:
        self.rpu, self.ev, self.env, self.combinacao = rpu, ev, env, combinacao
        if ev is None or self._ponto_ativo is None or self._ponto_ativo >= len(ev.cabo.elevacao):
            self._ponto_ativo = None
        self.__dict__.pop("_cache_calculo", None)
        self.update()

    def momentos(self) -> list[float]:
        """M por metro (kN·m/m) da combinação escolhida ao longo da RPU."""
        return self.env.por_metro(self.combinacao) if self.env is not None and self.env.combinacoes else []

    def picos(self) -> tuple[list[float], list[float]]:
        """(máximo, mínimo) do momento por metro ao longo do corte da RPU na combinação escolhida, kN·m/m."""
        if self.env is None or not self.env.combinacoes:
            return [], []
        k = self.combinacao
        return [v[k] for v in self.env.pico_max], [v[k] for v in self.env.pico_min]

    def finalidade(self) -> str:
        return self.finalidades[self.combinacao] if 0 <= self.combinacao < len(self.finalidades) else ""

    def no_ato(self) -> bool:
        """A combinação escolhida é a do ato da protensão (ATOPRO, LP.4b)."""
        return (self.finalidade() or "").lower() == el.FINALIDADE_ATO

    def isostatico(self) -> bool:
        """HIPER ou ALÍVIO (LP.4b): a curva verde é o momento isostático M1 = P∞·e (o Mcab não se compara com elas)."""
        return (self.finalidade() or "").lower() in ("hiperestático", "forças de alívio")

    def servico(self) -> bool:
        """Combinação de serviço (ELS: característica, frequente, quase permanente): no quadro de momentos o Mf vai
        tracejado; ELU (e as especiais) contínuo, como o EAGLPRO (LP.4c, confronto da LP.4b)."""
        f = (self.finalidade() or "").lower()
        return any(k in f for k in ("caracter", "frequente", "quase", "rara"))

    def curva_do_cabo(self) -> list[float]:
        """A curva verde do quadro de momentos: Mcab (ou Mcab0 no ato) ou, na HIPER e na ALÍVIO, M1 = P∞·e
        (alívio = hiperestático + M1)."""
        ev, s = self.ev, self.env.s
        if self.isostatico():
            return [ev.p_por_metro * ev.excentricidade(x) for x in s]
        pc = self.p_combinacao()
        return [ev.mcab_do_cabo(x, pc) for x in s]

    def rotulo_curva_do_cabo(self) -> str:
        return "M1" if self.isostatico() else ("Mcab0" if self.no_ato() else "Mcab")

    def p_combinacao(self) -> float | None:
        """Força de protensão por metro das curvas da combinação (kN/m): no ato γp·P(t = 0) (17.2.4.3.2); nas demais
        None, a P∞ adotada (LP.4b)."""
        if not self.no_ato() or self.ev is None:
            return None
        from estructo.lajes import detalhar_rpus as dt
        return self._memo(f"p_ato:{self.combinacao}",
                          lambda: dt.forca_da_combinacao(self.ev, self.rpu, el.FINALIDADE_ATO, self.criterios))

    def momentos_de_projeto(self) -> list[float]:
        """Momento de projeto da combinação (critérios «momento positivo/negativo»: padrão do TQS, positivo máximo
        no corte e negativo médio na largura)."""
        mx, mn = self.picos()
        c = self.criterios
        return el.momentos_de_projeto(self.momentos(), mx, mn, *el.criterios_de_momento(self.finalidade(), c))

    def tensoes(self) -> tuple[list[float], list[float]]:
        """(σsup, σinf) em MPa, tração positiva, ao longo da RPU na combinação escolhida, com a força do cabo no ponto
        (P∞(x), ou γp·P(t = 0)(x) no ato; D-1510) e o momento de projeto (modo Tensões)."""
        sup, inf = [], []
        for x, m in zip(self.env.s, self.momentos_de_projeto()):
            a, b = self.ev.tensoes(x, m, self.forca_no_ponto(x))
            sup.append(a)
            inf.append(b)
        return sup, inf

    def forca_no_ponto(self, x: float) -> float | None:
        """Força do cabo por metro na abscissa x para as tensões da combinação escolhida: P∞(x), ou γp·P(t = 0)(x) no
        ato, como o TQS (D-1510); sem RPU, a força única da combinação (None = a adotada)."""
        from estructo.lajes import detalhar_rpus as dt
        forcas = None
        if getattr(self, "rpu", None) is not None:
            forcas = self._memo(f"forcas:{self.combinacao}",
                                lambda: dt.forcas_da_combinacao(self.ev, self.rpu, self.finalidade(), self.criterios))
        px = dt.forca_no_ponto(self.ev, forcas, x)
        return self.p_combinacao() if px is None else px

    def perdas(self) -> el.PerdasRpu:
        """Perdas ao longo da RPU com os critérios da Central (μ, k, acomodação e Ep), modo Perdas (LP.3b)."""
        c = self.criterios
        return el.perdas_da_rpu(self.ev, self.rpu, float(c.get("mu", el.MU_ENGRAXADA)),
                                float(c.get("k", el.K_ENGRAXADA)), float(c.get("acomodacao", el.ACOMODACAO_MM)),
                                float(c.get("ep", el.EP_MPA)))

    def limites(self) -> tuple[float | None, float | None]:
        return el.limites_pelos_criterios(self.finalidade(), self.fck, self.criterios)

    def excedidos(self) -> bool:
        """Algum ponto passa dos limites de tensão da combinação (o «Limite(s) de tensões excedido» do EAGLPRO)."""
        lc, lt = self.limites()
        if lc is None:
            return False
        return any(v > lt + 1e-6 or v < -lc - 1e-6 for fibra in self.tensoes() for v in fibra)

    def _indices(self, finalidade: str) -> list[int]:
        return [k for k, f in enumerate(self.finalidades) if (f or "").lower() == finalidade.lower()]

    def rotulo_envoltoria(self, finalidade: str) -> str:
        n = len(self._indices(finalidade))
        return f"{finalidade} ({n} comb.)" if n else f"sem combinações {finalidade}"

    def envoltoria_de_projeto(self, finalidade: str) -> tuple[list[float], list[float]] | None:
        """(máximo, mínimo) por estação dos momentos de projeto (critérios positivo/negativo) entre as combinações da
        finalidade, kN·m/m: a «CTNM» (ELU) e a «CFREQ» (frequente) do EAGLPRO."""
        ks = self._indices(finalidade)
        if not ks or self.env is None:
            return None
        c = self.criterios
        cols = []
        for k in ks:
            mx = [v[k] for v in self.env.pico_max]
            mn = [v[k] for v in self.env.pico_min]
            cols.append(el.momentos_de_projeto(self.env.por_metro(k), mx, mn, c.get("momento_positivo", "Máximo"),
                                               c.get("momento_negativo", "Médio")))
        return [max(col) for col in zip(*cols)], [min(col) for col in zip(*cols)]

    def _memo(self, nome: str, calcular):
        """Resultado guardado enquanto RPU, cabo, critérios e fck não mudam (o desenho pede várias vezes)."""
        ev = self.ev
        chave = (nome, id(ev), id(self.env), id(getattr(ev, "cabo", None)), getattr(ev, "n_adotado", None), self.fck,
                 tuple(sorted((k, str(v)) for k, v in self.criterios.items())), tuple(self.finalidades))
        cache = self.__dict__.setdefault("_cache_calculo", {})
        if chave not in cache:
            if len(cache) > 8:
                cache.clear()
            cache[chave] = calcular()
        return cache[chave]

    def armaduras(self) -> el.ArmadurasRpu | None:
        return self._memo("armaduras", self._armaduras)

    def fissuracao(self) -> el.FissuracaoRpu | None:
        return self._memo("fissuracao", self._fissuracao)

    def _armaduras(self) -> el.ArmadurasRpu | None:
        """Passiva ao longo da RPU pela envoltória de ELU (modo Armaduras, LP.3b2)."""
        env = self.envoltoria_de_projeto("ELU")
        if env is None or self.ev is None:
            return None
        c = self.criterios
        return el.armaduras_da_rpu(self.ev, self.rpu, env[0], env[1], self.fck,
                                   float(c.get("c_passiva_sup", el.COBRIMENTO_PASSIVA_CM)),
                                   float(c.get("c_passiva_inf", el.COBRIMENTO_PASSIVA_CM)),
                                   float(c.get("fyk_passiva", el.FYK_PASSIVA)))

    def _fissuracao(self) -> el.FissuracaoRpu | None:
        """wk nas fibras pela envoltória frequente, com a passiva do ELU (modo Fissuração, LP.3b2)."""
        env = self.envoltoria_de_projeto("frequente")
        arm = self.armaduras()
        if env is None or arm is None:
            return None
        c = self.criterios
        lim_t = el.limites_de_tensao("frequente", self.fck, float(c.get("compressao_qp", 0.6)),
                                     float(c.get("tracao_qp", 0.0)), float(c.get("compressao_freq", 0.6)),
                                     float(c.get("tracao_freq", 1.5)))[1]
        kw = dict(wk_lim=float(c.get("wk_lim", 0.20)), eta1=float(c.get("eta_b", 1.5)),
                  phi_mm=float(c.get("bitola_passiva", el.BITOLA_PASSIVA_MM)),
                  c_sup=float(c.get("c_passiva_sup", el.COBRIMENTO_PASSIVA_CM)),
                  c_inf=float(c.get("c_passiva_inf", el.COBRIMENTO_PASSIVA_CM)))
        a = el.fissuracao_da_rpu(self.ev, env[0], arm, self.fck, lim_t, **kw)
        b = el.fissuracao_da_rpu(self.ev, env[1], arm, self.fck, lim_t, **kw)
        for nome in ("wk_sup", "wk_inf", "sigma_s_sup", "sigma_s_inf"):
            setattr(a, nome, [max(u, v) for u, v in zip(getattr(a, nome), getattr(b, nome))])
        return a

    def rotulo_combinacao(self) -> str:
        return self.env.combinacoes[self.combinacao] if self.env is not None and self.env.combinacoes else "—"

    # --- conversões da tela
    @staticmethod
    def _um() -> str:
        return un.unidade_de_apresentacao("momento")

    @staticmethod
    def _uf() -> str:
        return un.unidade_de_apresentacao("forca")

    def _m(self, v: float) -> float:
        return un.de_interna(v, "momento", self._um())

    def _f(self, v: float) -> float:
        return un.de_interna(v, "forca", self._uf())

    def quadros(self) -> dict[str, QRectF]:
        """Retângulos (px) dos quadros: momentos, perfil, valores e painel."""
        w, h = float(self.width()), float(self.height())
        # os quadros de momentos e do perfil terminam exatamente nas pontas da RPU (pedido do Eng. Rodrigo, 06/12/2026);
        # o das linhas de valores sobra um pouco para os números das pontas
        esq, dir_ = 100.0, w - LARGURA_PAINEL - 50.0
        topo = 16.0
        alt = h - 2 * topo
        if self.modo in ("tensoes", "armaduras", "fissuracao"):   # como o EAGLPRO: fibras sup. em cima, perfil, fibras inf. embaixo
            return {"sup": QRectF(esq, topo, dir_ - esq, 0.27 * alt),
                    "perfil": QRectF(esq, topo + 0.29 * alt, dir_ - esq, 0.25 * alt),
                    "inf": QRectF(esq, topo + 0.56 * alt, dir_ - esq, 0.27 * alt),
                    "valores": QRectF(esq - 30.0, topo + 0.86 * alt, dir_ - esq + 55.0, 0.14 * alt),
                    "painel": QRectF(dir_ + 35.0, topo, LARGURA_PAINEL, alt)}
        return {"momentos": QRectF(esq, topo, dir_ - esq, 0.42 * alt),
                "perfil": QRectF(esq, topo + 0.46 * alt, dir_ - esq, 0.30 * alt),
                "valores": QRectF(esq - 30.0, topo + 0.80 * alt, dir_ - esq + 55.0, 0.20 * alt),
                "painel": QRectF(dir_ + 35.0, topo, LARGURA_PAINEL, alt)}

    def x_de(self, s: float, q: QRectF) -> float:
        L = max(self.ev.comprimento, 1e-9)
        return q.left() + q.width() * (s - self.env.s[0]) / L

    # --- desenho
    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        if self.ev is None or self.env is None or not self.env.s:
            p.setPen(BRANCO)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.mensagem)
            return
        q = self.quadros()
        if self.modo == "tensoes":
            sup, inf = self.tensoes()
            self._fibra(p, q["sup"], "Fibras sup. (MPa)", sup, tracao_para_cima=True)
            self._fibra(p, q["inf"], "Fibras inf. (MPa)", inf, tracao_para_cima=False)
        elif self.modo == "armaduras":
            self._modo_armaduras(p, q)
        elif self.modo == "fissuracao":
            self._modo_fissuracao(p, q)
        elif self.modo == "perdas":
            self._forcas(p, q["momentos"])
        else:
            self._momentos(p, q["momentos"])
        self._perfil(p, q["perfil"])
        self._valores(p, q["valores"])
        self._painel(p, q["painel"])

    def _titulo(self, p: QPainter, q: QRectF, texto: str) -> None:
        p.setPen(QPen(CINZA, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(q)
        p.setPen(CIANO)
        p.setFont(QFont("Consolas", 12))
        p.drawText(QPointF(q.left() + 12, q.top() + 22), texto)

    def _momentos(self, p: QPainter, q: QRectF) -> None:
        """Como o quadro do TQS: Mcab (verde), médio (vermelho), máximo (magenta) e mínimo (ciano) da combinação,
        positivo para baixo, com a legenda no canto."""
        self._titulo(p, q, f"Momentos fletores ({self._um()}/m)")
        ev, s, m = self.ev, self.env.s, self.momentos()
        mx, mn = self.picos()
        mc = self.curva_do_cabo()
        curvas = ((mx, COR_MAXIMO, 1.4), (mn, COR_MINIMO, 1.4), (m, COR_MEDIO, 2.0), (mc, COR_MCAB, 2.0))
        escala_v = max([abs(v) for c, _cor, _l in curvas for v in c] + [1e-9])
        zero = q.top() + 40.0 + (q.height() - 50.0) * 0.5
        k = (q.height() - 64.0) * 0.5 / escala_v

        def y(v: float) -> float:
            return zero + k * v                      # positivo para baixo

        p.setPen(QPen(CINZA, 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(self.x_de(s[0], q), zero), QPointF(self.x_de(s[-1], q), zero))
        for valores, cor, largura in curvas:
            if valores is mc:
                tracejada = self.isostatico()                           # M1 de referência, tracejado (LP.4b)
            else:
                tracejada = self.servico()                              # Mf: ELU contínuo, ELS tracejado (LP.4c)
            p.setPen(QPen(cor, largura, Qt.PenStyle.DashLine if tracejada else Qt.PenStyle.SolidLine))
            p.drawPolyline(QPolygonF([QPointF(self.x_de(x, q), y(v)) for x, v in zip(s, valores)]))
        p.setFont(QFont("Consolas", 9))
        x = q.right() - 10.0
        for rotulo, cor in reversed(((self.rotulo_curva_do_cabo(), COR_MCAB), ("médio", COR_MEDIO), ("máximo", COR_MAXIMO),
                                     ("mínimo", COR_MINIMO))):
            largura = QFontMetricsF(p.font()).horizontalAdvance(rotulo)
            x -= largura
            p.setPen(cor)
            p.drawText(QPointF(x, q.top() + 22.0), rotulo)
            p.setPen(QPen(cor, 2.0))
            p.drawLine(QPointF(x - 22.0, q.top() + 18.0), QPointF(x - 6.0, q.top() + 18.0))
            x -= 40.0

    def _forcas(self, p: QPainter, q: QRectF) -> None:
        """Como o modo Perdas do EAGLPRO: força de protensão na largura da RPU depois do atrito (tracejada), em t = 0
        (ciano) e em t = ∞ (magenta), e o alongamento na ponta ativa."""
        uf = self._uf()
        self._titulo(p, q, f"Força de protensão ({uf}/RPU)")
        pr = self.perdas()
        s = pr.s
        curvas = ((pr.p_atrito, BRANCO, Qt.PenStyle.DashLine, "atrito"), (pr.p_t0, CIANO, Qt.PenStyle.SolidLine, "t = 0"),
                  (pr.p_inf, MAGENTA, Qt.PenStyle.SolidLine, "t = ∞"))
        vmax = max(max(c[0]) for c in curvas)
        vmin = min(min(c[0]) for c in curvas)
        if vmax - vmin < 1e-9:
            vmin -= 1.0
        topo_util, base_util = q.top() + 44.0, q.bottom() - 34.0

        def y(v: float) -> float:
            return base_util - (base_util - topo_util) * (v - vmin) / (vmax - vmin)

        p.setFont(QFont("Consolas", 8))
        for valores, cor, estilo, _r in curvas:
            p.setPen(QPen(cor, 2.0 if estilo == Qt.PenStyle.SolidLine else 1.0, estilo))
            p.drawPolyline(QPolygonF([QPointF(self.x_de(x, q), y(v)) for x, v in zip(s, valores)]))
        p.setPen(BRANCO)
        for v in (vmax, vmin):
            rot = _fmt(self._f(v), 1)
            p.drawText(QPointF(q.left() - 8.0 - QFontMetricsF(p.font()).horizontalAdvance(rot), y(v) + 4.0), rot)
        p.setFont(QFont("Consolas", 9))
        x = q.right() - 10.0
        for _v, cor, estilo, rot in reversed(curvas):
            largura = QFontMetricsF(p.font()).horizontalAdvance(rot)
            x -= largura
            p.setPen(cor)
            p.drawText(QPointF(x, q.top() + 22.0), rot)
            p.setPen(QPen(cor, 2.0, estilo))
            p.drawLine(QPointF(x - 22.0, q.top() + 18.0), QPointF(x - 6.0, q.top() + 18.0))
            x -= 40.0
        p.setPen(CIANO)
        p.setFont(QFont("Consolas", 10))
        texto = "Along. = " + " / ".join(f"{_fmt(a, 0)} mm" for a in pr.alongamentos) + \
                "   Alcance da acomodação = " + " / ".join(f"{_fmt(w)} m" for w in pr.alcances)
        p.drawText(QPointF(q.left() + 12.0, q.bottom() - 10.0), texto)

    def _fibra(self, p: QPainter, q: QRectF, titulo: str, valores: list[float], tracao_para_cima: bool) -> None:
        """Tensão numa fibra ao longo da RPU, como o modo Tensões do EAGLPRO: eixo zero e linhas tracejadas dos limites
        da combinação (tração e −compressão) com o valor à esquerda; a curva fica verde dentro dos limites e vermelha
        onde passa deles. A compressão aponta para o perfil do cabo (fibra sup.: tração para cima; inf.: para baixo)."""
        self._titulo(p, q, titulo)
        s = self.env.s
        lc, lt = self.limites()
        refs = [0.0] + ([lt, -lc] if lc is not None else [])
        # a faixa entre o menor e o maior valor (curva e limites) ocupa toda a altura útil do quadro: mais exagero
        # vertical entre os limites (pedido do Eng. Rodrigo, 06/12/2026)
        vmin, vmax = min(valores + refs), max(valores + refs)
        if vmax - vmin < 1e-9:
            vmin, vmax = vmin - 1.0, vmax + 1.0
        topo_util, base_util = q.top() + 40.0, q.bottom() - 18.0
        k = (base_util - topo_util) / (vmax - vmin)

        def y(v: float) -> float:
            if tracao_para_cima:
                return base_util - k * (v - vmin)
            return topo_util + k * (v - vmin)

        x0, x1 = self.x_de(s[0], q), self.x_de(s[-1], q)
        p.setFont(QFont("Consolas", 8))
        for r in refs:
            p.setPen(QPen(BRANCO if r else CINZA, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x0, y(r)), QPointF(x1, y(r)))
            p.setPen(BRANCO)
            rotulo = _fmt(r)
            p.drawText(QPointF(q.left() - 8.0 - QFontMetricsF(p.font()).horizontalAdvance(rotulo), y(r) + 4.0), rotulo)

        def fora(v: float) -> bool:
            return lc is not None and (v > lt + 1e-6 or v < -lc - 1e-6)

        for i in range(len(s) - 1):
            ruim = fora(valores[i]) or fora(valores[i + 1])
            p.setPen(QPen(VERMELHO if ruim else VERDE, 2.0))
            p.drawLine(QPointF(self.x_de(s[i], q), y(valores[i])), QPointF(self.x_de(s[i + 1], q), y(valores[i + 1])))
        # valores nos extremos de cada trecho (máximo e mínimo), como os números do EAGLPRO
        p.setFont(QFont("Consolas", 8))
        i_max = max(range(len(s)), key=lambda j: valores[j])
        i_min = min(range(len(s)), key=lambda j: valores[j])
        for i, acima in ((i_max, tracao_para_cima), (i_min, not tracao_para_cima)):
            p.setPen(VERMELHO if fora(valores[i]) else VERDE)
            _texto_centrado(p, min(max(self.x_de(s[i], q), x0 + 24.0), x1 - 24.0),
                            y(valores[i]) + (-6.0 if acima else 14.0), _fmt(valores[i]))

    def _sem_combinacoes(self, p: QPainter, q: QRectF, finalidade: str) -> None:
        self._titulo(p, q, "")
        p.setPen(BRANCO)
        p.drawText(q, Qt.AlignmentFlag.AlignCenter, f"A grelha do pavimento não tem combinações {finalidade}.")

    def _modo_armaduras(self, p: QPainter, q: dict) -> None:
        arm = self.armaduras()
        if arm is None:
            for k in ("sup", "inf"):
                self._sem_combinacoes(p, q[k], "ELU")
            return
        n = len(arm.s)
        sup = [arm.adotada_sup(i) for i in range(n)]
        inf = [arm.adotada_inf(i) for i in range(n)]
        self._grandeza(p, q["sup"], "Fibras sup. (cm²/m)", sup, arm.as_min_sup, None, True,
                       [arm.as_sup[i] > arm.as_min_sup[i] for i in range(n)])
        self._grandeza(p, q["inf"], "Fibras inf. (cm²/m)", inf, arm.as_min_inf, None, False,
                       [arm.as_inf[i] > arm.as_min_inf[i] for i in range(n)])

    def _modo_fissuracao(self, p: QPainter, q: dict) -> None:
        f = self.fissuracao()
        if f is None:
            for k in ("sup", "inf"):
                self._sem_combinacoes(p, q[k], "frequentes" if self.armaduras() is not None else "ELU e frequentes")
            return
        self._grandeza(p, q["sup"], "Fibras sup. (mm)", f.wk_sup, None, f.lim, True,
                       [w > f.lim + 1e-9 for w in f.wk_sup])
        self._grandeza(p, q["inf"], "Fibras inf. (mm)", f.wk_inf, None, f.lim, False,
                       [w > f.lim + 1e-9 for w in f.wk_inf])

    def _grandeza(self, p: QPainter, q: QRectF, titulo: str, valores: list[float], minimas: list[float] | None,
                  limite: float | None, para_cima: bool, destaque: list[bool]) -> None:
        """Grandeza não negativa por fibra (As em cm²/m ou wk em mm), como os modos Armaduras e Fissuração do EAGLPRO:
        a partir da face da laje (de baixo para cima na fibra sup., de cima para baixo na inf.); a mínima (As) ou o
        limite (wk) tracejados com o valor à esquerda; vermelho onde o cálculo governa (As acima da mínima) ou o
        limite é excedido, verde no resto; valores nos picos."""
        self._titulo(p, q, titulo)
        s = self.env.s
        finitos = [v for v in valores if v != float("inf")]
        refs = ([limite] if limite is not None else []) + (list(minimas) if minimas else [])
        vmax = max(finitos + refs + [1e-9])
        base = q.bottom() - 18.0 if para_cima else q.top() + 40.0
        topo = q.top() + 40.0 if para_cima else q.bottom() - 18.0
        k = (topo - base) / vmax

        def y(v: float) -> float:
            return base + k * min(v, vmax)

        x0, x1 = self.x_de(s[0], q), self.x_de(s[-1], q)
        p.setPen(QPen(CINZA, 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x0, base), QPointF(x1, base))
        p.setFont(QFont("Consolas", 8))
        if minimas:
            p.setPen(QPen(BRANCO, 1, Qt.PenStyle.DashLine))
            p.drawPolyline(QPolygonF([QPointF(self.x_de(x, q), y(v)) for x, v in zip(s, minimas)]))
            rot = _fmt(minimas[0])
            p.setPen(BRANCO)
            p.drawText(QPointF(q.left() - 8.0 - QFontMetricsF(p.font()).horizontalAdvance(rot), y(minimas[0]) + 4.0), rot)
        if limite is not None:
            p.setPen(QPen(BRANCO, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x0, y(limite)), QPointF(x1, y(limite)))
            rot = _fmt(limite)
            p.setPen(BRANCO)
            p.drawText(QPointF(q.left() - 8.0 - QFontMetricsF(p.font()).horizontalAdvance(rot), y(limite) + 4.0), rot)
        for i in range(len(s) - 1):
            p.setPen(QPen(VERMELHO if destaque[i] or destaque[i + 1] else VERDE, 2.0))
            p.drawLine(QPointF(self.x_de(s[i], q), y(valores[i])), QPointF(self.x_de(s[i + 1], q), y(valores[i + 1])))
        # valores nos picos de cada trecho em destaque
        p.setFont(QFont("Consolas", 8))
        ultimo = -1e9
        i = 0
        while i < len(s):
            if not destaque[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(s) and destaque[j + 1]:
                j += 1
            pico = max(range(i, j + 1), key=lambda t: valores[t])
            xp = min(max(self.x_de(s[pico], q), x0 + 24.0), x1 - 24.0)
            if xp - ultimo > 48.0:
                p.setPen(VERMELHO)
                v = valores[pico]
                # ao lado do pico, longe da subida da curva (textos afastados das linhas)
                _texto_centrado(p, min(xp + 22.0, x1 - 24.0), y(v) + (-6.0 if para_cima else 14.0),
                                "∞" if v == float("inf") else _fmt(v))
                ultimo = xp
            i = j + 1

    def _geometria_perfil(self, q: QRectF):
        """(base, altura em px, altura total em cm, py) da elevação: z do cabo (cm a partir do fundo mais baixo) → y."""
        ev = self.ev
        htot = max((sc.topo - ev.referencia) * 100.0 for sc in ev.secoes)
        base = q.bottom() - 36.0
        alt = q.height() - 72.0

        def py(z: float) -> float:
            return base - alt * z / htot

        return base, alt, htot, py

    def _perfil(self, p: QPainter, q: QRectF) -> None:
        """Laje (h exagerado) com a seção de cada estação (topo, fundo e CG variam ao longo da RPU), cabo, pontos do
        cabo (arrastáveis), excentricidades nos pontos notáveis, apoios e ancoragens."""
        self._titulo(p, q, "Perfil do cabo")
        ev = self.ev
        base, _alt, _htot, py = self._geometria_perfil(q)
        ref = ev.referencia
        s_est = ev.estacoes
        x0, x1 = self.x_de(s_est[0], q), self.x_de(s_est[-1], q)

        def degraus(cota) -> QPolygonF:
            """Linha em degraus pelas estações (a seção muda no limite entre lajes)."""
            pts = []
            for i, (s, sc) in enumerate(zip(s_est, ev.secoes)):
                xa = self.x_de(s if i == 0 else (s_est[i - 1] + s) / 2.0, q)
                xb = self.x_de(s if i == len(s_est) - 1 else (s + s_est[i + 1]) / 2.0, q)
                y = py(100.0 * (cota(sc) - ref))
                pts += [QPointF(xa, y), QPointF(xb, y)]
            return QPolygonF(pts)

        p.setPen(QPen(BRANCO, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        topo_l, fundo_l = degraus(lambda sc: sc.topo), degraus(lambda sc: sc.fundo)
        p.drawPolyline(topo_l)
        # fundo da laje interrompido nos apoios, como a face inferior da viga na elevação de armaduras: a laje continua
        # no apoio, sem linha separando os dois (pedido do Eng. Rodrigo, 06/12/2026)
        vaos = [(min(self.x_de(a, q), self.x_de(b, q)), max(self.x_de(a, q), self.x_de(b, q)))
                for a, b, _n, _t in ev.apoios]
        for k in range(fundo_l.size() - 1):
            for xa, xb in _fora_dos_apoios(fundo_l.at(k).x(), fundo_l.at(k + 1).x(), vaos):
                ya, yb = fundo_l.at(k).y(), fundo_l.at(k + 1).y()
                if abs(ya - yb) > 1e-9 and xa == xb:
                    p.drawLine(QPointF(xa, ya), QPointF(xb, yb))
                elif xb > xa:
                    p.drawLine(QPointF(xa, ya), QPointF(xb, ya))
        p.drawLine(topo_l.first(), fundo_l.first())
        p.drawLine(topo_l.last(), fundo_l.last())
        # CG da seção: tracejado branco, como no TQS; varia onde a RPU pega seções diferentes
        p.setPen(QPen(BRANCO, 1, Qt.PenStyle.DashLine))
        cg_l = degraus(lambda sc: sc.cg)
        p.drawPolyline(cg_l)
        p.setFont(QFont("Consolas", 9))
        p.drawText(QPointF(x1 - 28.0, cg_l.last().y() + 14.0), "CG")

        def y_cg(s: float) -> float:
            return py(100.0 * (ev.secao_em(s).cg - ref))

        # cabo
        n = 240
        pts = []
        for i in range(n + 1):
            s = s_est[0] + ev.comprimento * i / n
            pts.append(QPointF(self.x_de(s, q), py(ev.cabo.z(s * 100.0))))
        p.setPen(QPen(COR_MCAB, 2.4))
        p.drawPolyline(QPolygonF(pts))
        # pontos do cabo: quadradinhos que se arrastam (excentricidade num ponto; duplo clique digita o valor)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(COR_MCAB))
        for k, pt in enumerate(ev.cabo.elevacao):
            c = QPointF(self.x_de(pt.x / 100.0, q), py(pt.z))
            lado = 9.0 if k == self._ponto_ativo else 6.0
            p.drawRect(QRectF(c.x() - lado / 2, c.y() - lado / 2, lado, lado))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # pontos notáveis: linha amarela do CG ao cabo e a excentricidade em cm (verde)
        for pn in ev.pontos:
            x = self.x_de(pn.s, q)
            z = ev.cabo.z(pn.s * 100.0)
            p.setPen(QPen(AMARELO, 1))
            p.drawLine(QPointF(x, y_cg(pn.s)), QPointF(x, py(z)))
            e = 100.0 * ev.excentricidade(pn.s)
            p.setPen(VERDE)
            ty = py(z) + (15.0 if e < 0 else -7.0)
            texto = _fmt(e, 1)
            if pn.tipo == "ponta":                             # nas pontas, para dentro da laje (longe da linha)
                largura = QFontMetricsF(p.font()).horizontalAdvance(texto)
                p.drawText(QPointF(x + 5.0 if pn.s == ev.pontos[0].s else x - 5.0 - largura, py(z) - 7.0), texto)
            else:
                _texto_centrado(p, x, ty, texto)
        # apoios (vigas e pilares sob a RPU) como na elevação de armadura de vigas: as faces descem abaixo da laje e
        # terminam numa linha de interrupção, com o nome à direita (pedido do Eng. Rodrigo, 06/12/2026)
        p.setFont(QFont("Consolas", 9))
        for s0, s1, nome, _tipo in ev.apoios:
            xa, xb = self.x_de(s0, q), self.x_de(s1, q)
            if xb - xa < 4.0:
                xa, xb = (xa + xb) / 2 - 2.0, (xa + xb) / 2 + 2.0
            ya = py(100.0 * (ev.secao_em(s0 - 0.05).fundo - ref)) if s0 > s_est[0] + 0.05 else base
            yb = py(100.0 * (ev.secao_em(s1 + 0.05).fundo - ref)) if s1 < s_est[-1] - 0.05 else base
            y_q = max(ya, yb) + APOIO_ABAIXO_PX
            p.setPen(QPen(BRANCO, 1))
            p.drawLine(QPointF(xa, ya), QPointF(xa, y_q))
            p.drawLine(QPointF(xb, yb), QPointF(xb, y_q))
            p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in _interrupcao(xa, xb, y_q)]))
            p.drawText(QPointF(xb + 4.0, y_q), nome)
        # ancoragens: ativa = cunha (triângulo), passiva = círculo
        esquerda_ativa = self.rpu.ancoragem in ("Ativa à esquerda", "Duplamente ativa", "Alternada")
        direita_ativa = self.rpu.ancoragem in ("Ativa à direita", "Duplamente ativa", "Alternada")
        for x, s, ativa, lado in ((x0, s_est[0], esquerda_ativa, -1), (x1, s_est[-1], direita_ativa, 1)):
            y = py(ev.cabo.z(s * 100.0))
            p.setPen(QPen(BRANCO, 1.2))
            if ativa:
                p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + lado * 14.0, y - 6.0),
                                         QPointF(x + lado * 14.0, y + 6.0)]))
            else:
                p.drawEllipse(QPointF(x + lado * 8.0, y), 5.0, 5.0)
        if self.rpu.ancoragem == "Alternada":
            p.setPen(BRANCO)
            p.drawText(QPointF(x0, base + 22.0), "ancoragem alternada")
        p.setPen(CINZA)
        _texto_a_direita(p, q, q.top() + 22.0, "excentricidades em cm, comprimentos em m; arraste os pontos do cabo")

    # --- edição do cabo: arrastar um ponto muda a excentricidade e o Mcab na hora
    def ponto_no_pixel(self, pos) -> int | None:
        if self.ev is None:
            return None
        q = self.quadros()["perfil"]
        _b, _a, _h, py = self._geometria_perfil(q)
        for k, pt in enumerate(self.ev.cabo.elevacao):
            if abs(self.x_de(pt.x / 100.0, q) - pos.x()) <= 7 and abs(py(pt.z) - pos.y()) <= 7:
                return k
        return None

    def excentricidade_no_pixel(self, k: int, y: float) -> float:
        """e (m) do ponto k do cabo para a posição vertical y (px) do mouse."""
        q = self.quadros()["perfil"]
        base, alt, htot, _py = self._geometria_perfil(q)
        z = (base - y) * htot / alt
        s = self.ev.cabo.elevacao[k].x / 100.0
        return z / 100.0 + self.ev.referencia - self.ev.secao_em(s).cg

    def mudar_excentricidade(self, k: int, e: float) -> None:
        self.ev.definir_excentricidade(k, e)
        self.__dict__.pop("_cache_calculo", None)
        self.perfilAlterado.emit()
        self.update()

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        k = self.ponto_no_pixel(ev.position())
        self._ponto_ativo = k
        self._arrastando = k is not None
        self.update()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._arrastando and self._ponto_ativo is not None:
            k = self._ponto_ativo
            self._movido = True
            self.mudar_excentricidade(k, self.excentricidade_no_pixel(k, ev.position().y()))

    def mouseReleaseEvent(self, _ev) -> None:  # noqa: N802
        if self._arrastando and getattr(self, "_movido", False):
            self.perfilConcluido.emit()
        self._arrastando = False
        self._movido = False

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        """Como o «Excentricidade num ponto» do TQS: o valor digitado em cm."""
        k = self.ponto_no_pixel(ev.position())
        if k is None:
            return
        from PySide6.QtWidgets import QInputDialog
        s = self.ev.cabo.elevacao[k].x / 100.0
        valor, ok = QInputDialog.getDouble(self, "Excentricidade num ponto",
                                           f"Valor da excentricidade do cabo em x = {_fmt(s)} m (cm, + acima do CG):",
                                           round(100.0 * self.ev.excentricidade(s), 2), -100.0, 100.0, 2)
        if ok:
            self.mudar_excentricidade(k, valor / 100.0)
            self.perfilConcluido.emit()

    def _valores(self, p: QPainter, q: QRectF) -> None:
        """Linhas de valores como o pé da elevação do TQS: s (m), Mcab,inf e M da combinação, em colunas."""
        p.setPen(QPen(CINZA, 1))
        p.drawRect(q)
        ev, s, m = self.ev, self.env.s, self.momentos()
        qm = self.quadros()["perfil"]              # colunas alinhadas com as abscissas dos diagramas
        mx, mn = self.picos()
        colunas = max(4, min(len(s), int(q.width() // 58)))
        idx = sorted({round(i * (len(s) - 1) / (colunas - 1)) for i in range(colunas)})
        p.setFont(QFont("Consolas", 8))
        # Unidade dos momentos indicada no topo do diagrama (Rodrigo, 06/12): rótulos só com o nome.
        if self.modo == "perdas":
            pr = self.perdas()
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO),
                      ("Patr", lambda i: _fmt(self._f(pr.p_atrito[i]), 1), BRANCO),
                      ("Pt=0", lambda i: _fmt(self._f(pr.p_t0[i]), 1), CIANO),
                      ("Pt=∞", lambda i: _fmt(self._f(pr.p_inf[i]), 1), MAGENTA))
        elif self.modo == "armaduras" and self.armaduras() is not None:
            arm = self.armaduras()
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO),
                      ("As sup", lambda i: _fmt(arm.adotada_sup(i)), VERDE),
                      ("As inf", lambda i: _fmt(arm.adotada_inf(i)), VERDE))
        elif self.modo == "fissuracao" and self.fissuracao() is not None:
            fis = self.fissuracao()
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO), ("wk sup", lambda i: _fmt(fis.wk_sup[i]), VERDE),
                      ("wk inf", lambda i: _fmt(fis.wk_inf[i]), VERDE))
        elif self.modo in ("armaduras", "fissuracao"):
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO),)
        elif self.modo == "tensoes":
            sup, inf = self.tensoes()
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO), ("σsup", lambda i: _fmt(sup[i]), VERDE),
                      ("σinf", lambda i: _fmt(inf[i]), VERDE))
        else:
            mc = self.curva_do_cabo()
            # LP.4c: como o pé da elevação do EAGLPRO, só o Mcab e o Mf com o par máximo/mínimo na largura (o médio
            # fica no diagrama, em vermelho)
            linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO),
                      (self.rotulo_curva_do_cabo(), lambda i: _fmt(self._m(mc[i])), COR_MCAB),
                      ("Mf máx", lambda i: _fmt(self._m(mx[i])), COR_MAXIMO),
                      ("   mín", lambda i: _fmt(self._m(mn[i])), COR_MINIMO))
        passo = q.height() / (len(linhas) + 0.5)
        for k, (rot, f, cor) in enumerate(linhas):
            yb = q.top() + passo * (k + 1)
            p.setPen(cor)
            p.drawText(QPointF(q.left() - 62.0, yb), rot)
            for i in idx:
                p.drawText(QPointF(self.x_de(s[i], qm) - 20.0, yb), f(i))

    def linhas_do_painel(self) -> list[str]:
        ev, r = self.ev, self.rpu
        uf = self._uf()
        if self.modo == "perdas":
            pr = self.perdas()
            esp = pl.espacamento(r, ev.n_adotado) * 100.0
            return [f"Anc. ativa: {r.ancoragem}", "",
                    f"RPU        = {r.nome}",
                    f"Cabos      = {ev.n_adotado}",
                    f"Cord./cabo = {r.cordoalhas_por_cabo}",
                    f"Diâmetro   = {_fmt(r.bitola, 1)} mm",
                    f"Espaç.     = {_fmt(esp, 1)} cm",
                    f"Perda est. = {_fmt(100 * r.perda_estimada, 0)} %",
                    f"Perda imed.= {_fmt(100 * pr.perda_imediata, 1)} %",
                    f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}",
                    f"Aço        = {el._cordoalha_da_bitola(r.bitola)}",
                    f"Larg. RPU  = {_fmt(r.largura * 100, 0)} cm",
                    f"Comp. RPU  = {_fmt(ev.comprimento * 100, 0)} cm",
                    self._linha_altura(),
                    f"C. atrito  = {_fmt(pr.mu)}",
                    f"Perda /m   = {_fmt(pr.k, 4)}",
                    f"Acomodação = {_fmt(pr.acomodacao, 0)} mm",
                    "Tipo prot. = engraxada",
                    "",
                    "Diferidas: perda est. sobre t = 0",
                    "Hipóteses: D-1155"]
        if self.modo == "armaduras":
            c, arm = self.criterios, self.armaduras()
            linhas = [f"Envoltória: {self.rotulo_envoltoria('ELU')}", "",
                      f"fck        = {_fmt(self.fck, 0)} MPa",
                      f"fctk,inf   = {_fmt(el.fctk_inf(self.fck))} MPa",
                      f"fyk        = {_fmt(float(c.get('fyk_passiva', el.FYK_PASSIVA)), 0)} MPa",
                      f"GamaH (fav.)= {_fmt(float(c.get('gama_hiper_favoravel', 0.9)), 1)}",
                      f"GamaH (des.)= {_fmt(float(c.get('gama_hiper_desfavoravel', 1.2)), 1)}",
                      f"c Pass. Sup.= {_fmt(float(c.get('c_passiva_sup', el.COBRIMENTO_PASSIVA_CM)), 1)} cm",
                      f"c Pass. Inf.= {_fmt(float(c.get('c_passiva_inf', el.COBRIMENTO_PASSIVA_CM)), 1)} cm",
                      f"Feixes     = {ev.n_adotado}",
                      f"Cord./feixe= {r.cordoalhas_por_cabo}",
                      f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}",
                      f"Hip. grelha= {'Sim' if r.hiperestatico_calculado else 'Não'}"]
            if arm is not None:
                linhas += ["",
                           f"Ap         = {_fmt(arm.ap_por_metro)} cm²/m",
                           f"Δσp        = {_fmt(arm.delta_sigma_p, 0)} MPa",
                           f"σpd        = {_fmt(arm.sigma_pd, 0)} MPa",
                           "",
                           "As: ELU (17.2.2) e mínima",
                           " (Tabela 19.1), tracejada",
                           "Hipóteses: D-1156"]
            return linhas
        if self.modo == "fissuracao":
            c, f = self.criterios, self.fissuracao()
            _lc, lt = el.limites_de_tensao("frequente", self.fck, compressao_freq=float(c.get("compressao_freq", 0.6)),
                                           tracao_freq=float(c.get("tracao_freq", 1.5)))
            linhas = [f"Envoltória: {self.rotulo_envoltoria('frequente')}", "",
                      f"fck        = {_fmt(self.fck, 0)} MPa",
                      f"Lim. tração= {_fmt(lt)} MPa",
                      f"wk lim     = {_fmt(float(c.get('wk_lim', 0.20)))} mm",
                      f"ηb         = {_fmt(float(c.get('eta_b', 1.5)))}",
                      f"Bitola     = {_fmt(float(c.get('bitola_passiva', el.BITOLA_PASSIVA_MM)), 1)} mm",
                      f"Feixes     = {ev.n_adotado}",
                      f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}"]
            if f is not None:
                linhas += ["",
                           f"wk máx sup = {_fmt(max(f.wk_sup))} mm",
                           f"wk máx inf = {_fmt(max(f.wk_inf))} mm",
                           "",
                           "wk: 17.3.3.2, estádio II",
                           " com a passiva do ELU",
                           "Hipóteses: D-1156"]
            return linhas
        if self.modo == "tensoes":
            lc, lt = self.limites()
            pc = self.p_combinacao()
            pa = [ev.tensao_media(x, self.forca_no_ponto(x)) for x in self.env.s]   # P(x)/S ao longo da RPU (D-1510)
            if pc is not None:                         # ato da protensão (LP.4b): fckj, γp·P0
                c = self.criterios
                fckj = float(c.get("fckj", 21.0))
                topo = [f"fckj       = {_fmt(fckj, 0)} MPa",
                        f"fct,m,j    = {_fmt(el.fctm(fckj))} MPa"]
                forca = [f"γp ato     = {_fmt(float(c.get('gama_p_ato', 1.1)), 2)}",
                         f"P0·γp      = {_fmt(self._f(pc * ev.largura / max(ev.n_adotado, 1)))} {uf}/cabo"]
                rotulo_n = "Tensão normal (γp·P0/S):"
                hip = "Limites: 17.2.4.3.2, D-1231"
            else:
                topo = [f"fck        = {_fmt(self.fck, 0)} MPa", f"fctk,inf   = {_fmt(el.fctk_inf(self.fck))} MPa"]
                forca = [f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}"]
                rotulo_n = "Tensão normal (Pinf/S):"
                hip = "Limites: hipótese D-1154"
            return [f"Combinação: {self.rotulo_combinacao()}", "", *topo,
                    f"Lim. compr.= {'—' if lc is None else _fmt(lc) + ' MPa'}",
                    f"Lim. tração= {'—' if lt is None else _fmt(lt) + ' MPa'}",
                    f"Cabos      = {ev.n_adotado}",
                    f"Cord./cabo = {r.cordoalhas_por_cabo}",
                    *forca,
                    f"Hip. grelha= {'Sim' if r.hiperestatico_calculado else 'Não'}",
                    "",
                    rotulo_n,
                    f" Mínima = {_fmt(min(pa))} MPa",
                    f" Máxima = {_fmt(max(pa))} MPa",
                    f" Média  = {_fmt(sum(pa) / len(pa))} MPa",
                    "",
                    "Tensões: (+) tração",
                    hip]
        esp = pl.espacamento(r, ev.n_adotado) * 100.0
        pc = self.p_combinacao()
        nota = NOTAS_ESPECIAIS.get(self.rotulo_combinacao().split(" (")[0], "")
        return [f"Combinação: {self.rotulo_combinacao()}", nota,
                f"RPU        = {r.nome}",
                f"Cabos      = {ev.n_adotado}" + ("  (dado)" if ev.fixado else ""),
                f"Cord./cabo = {r.cordoalhas_por_cabo}",
                f"Diâmetro   = {_fmt(r.bitola, 1)} mm",
                f"Espaç.     = {_fmt(esp, 1)} cm",
                f"Perda      = {_fmt(100 * r.perda_estimada, 0)} %",
                # LP.4c: no ato, Pt=0 = Pinf/(1 − perda) = P0, sem γp, como o painel ATOPRO do EAGLPRO
                *([f"Pt=0       = {_fmt(self._f(el.forca_no_ato(ev, r) * ev.largura / max(ev.n_adotado, 1)))} {uf}"]
                  if pc is not None else [f"P0         = {_fmt(self._f(ev.p0))} {uf}",
                                          f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}"]),
                f"Aço        = {el._cordoalha_da_bitola(r.bitola)}",
                f"Hip. grelha= {'Sim' if r.hiperestatico_calculado else 'Não'}",
                f"Larg. RPU  = {_fmt(r.largura * 100, 0)} cm",
                f"Comp. RPU  = {_fmt(ev.comprimento * 100, 0)} cm",
                self._linha_altura(),
                "",
                ("M1 = Pinf·e (isostático)" if self.isostatico() else
                 "Mcab0 = P0·ei + P0·Wi/S" if pc is not None else "Mcab = Pinf·ei + Pinf·Wi/S"),
                "",
                "Número de cabos",
                f" pelos esforços (QP)   = {ev.n_esforcos}",
                f" mín. por {_fmt(ev.espacamento_max_h, 0)}h e 120 cm  = {ev.n_espacamento_max}",
                f" mín. por σcp ≥ 1 MPa  = {ev.n_compressao}",
                f" máx. por {_fmt(100 * ev.espacamento_min, 0)} cm        = {ev.n_espacamento_min}",
                f" ADOTADO               = {ev.n_adotado}"]

    def _linha_altura(self) -> str:
        hs = [sc.altura * 100 for sc in self.ev.secoes]
        if max(hs) - min(hs) < 0.05:
            return f"Altu. RPU  = {_fmt(max(hs), 0)} cm"
        return f"Altu. RPU  = {_fmt(min(hs), 0)} a {_fmt(max(hs), 0)} cm"

    def _painel(self, p: QPainter, q: QRectF) -> None:
        p.setPen(QPen(CIANO, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(q)
        p.setFont(QFont("Consolas", 10))
        y = q.top() + 24.0
        for linha in self.linhas_do_painel():
            p.drawText(QPointF(q.left() + 10.0, y), linha)
            y += 18.0


# --- «Dados da seção» (pedido do Eng. Rodrigo, 06/12/2026): as propriedades da seção de cálculo de cada trecho da RPU,
# como a janela «Dados de seção T ou I» do EAGLPRO (ycg da face inferior, área, inércia e módulos por metro, largura
# equivalente), com o desenho da seção como o dela: fundo cinza, seção branca de contorno preto e cotas azuis.

COR_FUNDO_SECAO = QColor("#BDBDBD")
COR_CONCRETO = QColor("#FFFFFF")
COR_COTA = QColor("#1C1CE0")


def propriedades_por_metro(sc: el.Secao, largura: float) -> dict[str, float]:
    """Propriedades da seção por metro de largura, em cm: ycg (da face inferior), A (cm²/m), I (cm⁴/m), Ws e Wi
    (cm³/m), h e a largura equivalente (cm). W = I / distância do CG à fibra (resistência dos materiais)."""
    a = sc.area / largura * 1e4
    i = sc.inercia / largura * 1e8
    ycg = (sc.cg - sc.fundo) * 100.0
    ysup = (sc.topo - sc.cg) * 100.0
    return {"ycg": ycg, "area": a, "inercia": i, "ws": i / ysup, "wi": i / ycg,
            "h": sc.altura * 100.0, "largura": largura * 100.0}


class VistaSecao(QWidget):
    """Desenho da seção de cálculo: os retângulos do corte lado a lado (larguras somadas por cota de topo e altura),
    altura ampliada quando a seção é muito chata, cotas de largura e altura e a linha do CG."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.secao: el.Secao | None = None
        self.setMinimumSize(520, 220)

    def mostrar(self, sc: el.Secao) -> None:
        self.secao = sc
        self.update()

    def blocos(self) -> list[tuple[float, float, float]]:
        """(largura, topo, altura) com as larguras de mesma cota e altura somadas, mais alto primeiro (m)."""
        soma: dict[tuple[float, float], float] = {}
        for b, t, h in self.secao.retangulos:
            k = (round(t, 6), round(h, 6))
            soma[k] = soma.get(k, 0.0) + b
        return sorted(((b, t, h) for (t, h), b in soma.items()), key=lambda x: (-x[2], -x[1]))

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), COR_FUNDO_SECAO)
        sc = self.secao
        if sc is None:
            return
        blocos = self.blocos()
        bt = sum(b for b, _t, _h in blocos)
        margem_x, margem_sup, margem_inf = 70.0, 60.0, 40.0
        w = self.width() - 2 * margem_x
        hpx_max = self.height() - margem_sup - margem_inf
        ex = w / bt
        ey = min(ex * 6.0, hpx_max / sc.altura) if sc.altura > 0 else ex
        ey = max(ey, ex)
        x0, ytopo = margem_x, margem_sup

        def py(y: float) -> float:
            return ytopo + (sc.topo - y) * ey

        x = x0
        p.setBrush(QBrush(COR_CONCRETO))
        p.setPen(QPen(PRETO, 2))
        for b, t, h in blocos:
            p.drawRect(QRectF(x, py(t), b * ex, h * ey))
            x += b * ex
        x1 = x
        # cotas: linha, tiques e texto
        p.setFont(QFont("Consolas", 10))
        p.setPen(QPen(COR_COTA, 1))
        yc = ytopo - 24.0
        self._cota(p, QPointF(x0, yc), QPointF(x1, yc), f"{bt * 100:.0f}", horizontal=True)
        xc = x0 - 28.0
        self._cota(p, QPointF(xc, py(sc.topo)), QPointF(xc, py(sc.fundo)), f"{sc.altura * 100:.0f}",
                   horizontal=False)
        # CG
        p.setPen(QPen(COR_COTA, 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x0 - 6.0, py(sc.cg)), QPointF(x1 + 6.0, py(sc.cg)))
        p.setFont(QFont("Consolas", 9))
        p.drawText(QPointF(x1 + 10.0, py(sc.cg) + 4.0), "CG")
        if ey > ex * 1.01:
            p.setPen(PRETO)
            p.drawText(QPointF(x0, self.height() - 12.0), f"altura ampliada {ey / ex:.1f}×".replace(".", ","))

    @staticmethod
    def _cota(p: QPainter, a: QPointF, b: QPointF, texto: str, horizontal: bool) -> None:
        p.drawLine(a, b)
        for c in (a, b):
            p.drawLine(QPointF(c.x() - 6.0, c.y() + 6.0), QPointF(c.x() + 6.0, c.y() - 6.0))
            if horizontal:
                p.drawLine(QPointF(c.x(), c.y() - 10.0), QPointF(c.x(), c.y() + 14.0))
            else:
                p.drawLine(QPointF(c.x() - 10.0, c.y()), QPointF(c.x() + 14.0, c.y()))
        m = QPointF((a.x() + b.x()) / 2.0, (a.y() + b.y()) / 2.0)
        if horizontal:
            _texto_centrado(p, m.x(), m.y() - 6.0, texto)
        else:
            p.save()
            p.translate(m.x() - 6.0, m.y())
            p.rotate(-90.0)
            _texto_centrado(p, 0.0, 0.0, texto)
            p.restore()
