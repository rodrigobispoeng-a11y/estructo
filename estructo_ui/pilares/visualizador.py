"""U.12a: visualizador da interação do pilar (proposta U.0, seção do visualizador; ADR-0011; D-233).

Uma tela, sem cálculo próprio: a superfície N-Mx-My em 3D com as combinações (verde dentro, vermelho fora) e as setas
da 2ª ordem (do ponto de 1ª ordem ao de Md,tot), a curva Mx-My no N da combinação escolhida (também desenhada no 3D)
e a curva N-M no plano do momento dela, mais a tabela das combinações com o aproveitamento a N constante (D-224).
Esforços na unidade da tela (tf, como o TQS; kN no cálculo). Faixa permanente: resultado ainda não comparado com o
TQS (a paridade é o U.8 e o gate G10P).
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QSlider, QSplitter, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget)

from estructo.pilares import vista as vp
from estructo import unidades as un
from estructo.unidades import KN_POR_TF
from estructo_ui.pilares.curvas import nova_mx_my, nova_n_m
from estructo_ui.pilares import mapas_cores
from estructo_ui.pilares.secao_tensoes import DeformadaGrafico, SecaoTensoes
from estructo_ui.pilares.superficie3d import Vista3DInteracao
from estructo_ui.ferramenta_isolada import BarraContexto, BotaoCamadas, FaixaAviso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

CAMADAS = (("superficie", "Superfície de interação"), ("malha", "Malha da superfície"),
           ("pontos", "Combinações"), ("setas", "Setas da 2ª ordem"), ("plano", "Plano Mx-My no N escolhido"),
           ("plano_nmx", "Plano N-Mx (só na combinação)"), ("plano_nmy", "Plano N-My (só na combinação)"))
MODOS_3D = (("envoltoria", "Envoltória (cores por N)"), ("combinacao", "Combinação (planos de corte)"))
UNIDADES = {"tf": (1.0 / KN_POR_TF, "tf", "tf·m"), "kN": (1.0, "kN", "kN·m")}
AVISO_TQS = "Resultado ainda não validado."
DETALHE_TQS = "Resultado ainda não validado contra o TQS: use para conferência."


def _fmt(v: float, casas: int = 2) -> str:
    if not math.isfinite(v):
        return "—"
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


class VisualizadorInteracao(QWidget):
    def __init__(self, secao, solicitacoes, titulo: str = "Pilar", unidade: str | None = None, parent=None,
                 aviso_exemplo: str = "", deformadas: dict | None = None, mapa_cores: int | None = None) -> None:
        """`solicitacoes` = [(nome, N, Mx1, My1, Mx, My), ...] em kN e kN·m no sistema do núcleo. `mapa_cores`: índice
        do critério `pilares_mapa_cores_tensoes` (sem ele, o valor efetivo do critério)."""
        super().__init__(parent)
        self.setWindowTitle(f"{titulo} — interação N-Mx-My")
        self.secao = secao
        # IU.F25 (06/12/2026): a superfície de interação (64 × 51 ruínas, ~1,5 s) numa linha de cálculo, com a janela
        # de andamento; a tela se monta depois, com a mesma cena
        from estructo_ui.janelas import em_segundo_plano
        self.cena = em_segundo_plano.executar(lambda: vp.cena_interacao(secao, solicitacoes, n_theta=64, n_t=51),
                                              "Calculando a superfície de interação…", parent,
                                              titulo="Interação N-Mx-My")
        self._curvas: dict[int, tuple] = {}
        self._secoes: dict[int, object] = {}
        self.deformadas = dict(deformadas or {})        # nome da combinação → vista.DeformadaLance

        # P.12d2: sem a lateral fixa de 300 px; seção, combinação e unidades numa barra acima das vistas, camadas num
        # menu recolhível (mesmo padrão do bloco, `estructo_ui/ferramenta_isolada.py`)
        self.resumo = QLabel(self._resumo_secao().replace("<br>", " · "))
        self.resumo.setObjectName("textoSecundario")
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoPilar")
        for p in self.cena.pontos:
            self.combinacao.addItem(p.nome)
        self.unidade = QComboBox()
        for u in UNIDADES:
            self.unidade.addItem(u, u)
        if unidade not in UNIDADES:                  # item 11 da revisão de otimização: abre na unidade do projeto
            unidade = un.unidade_de_apresentacao("forca") if un.unidade_de_apresentacao("forca") in UNIDADES else "tf"
        self.unidade.setCurrentIndex(list(UNIDADES).index(unidade))
        self.unidade.setToolTip("Unidade dos esforços nesta janela")
        self.situacao = QLabel()
        self.situacao.setWordWrap(True)
        if mapa_cores is None:
            mapa_cores = mapas_cores.indice_do_criterio()
        self.mapa_cores = QComboBox()
        for k, nome in enumerate(mapas_cores.NOMES):
            self.mapa_cores.addItem(nome, k)
        self.mapa_cores.setCurrentIndex(int(mapa_cores))
        self.mapa_cores.setToolTip("Padrão no critério de Pilares \"mapa de cores das tensões\"; aqui só nesta janela")
        self.botao_camadas = BotaoCamadas("Camadas")
        self.modo_3d = QComboBox()
        for k, rot in MODOS_3D:
            self.modo_3d.addItem(rot, k)
        self.modo_3d.currentIndexChanged.connect(self._camadas_mudaram)
        self.botao_camadas.adicionar_widget(self.modo_3d)
        self.botao_camadas.separador()
        for k, rot in CAMADAS:
            self.botao_camadas.adicionar(k, rot, k not in ("plano_nmx", "plano_nmy")).toggled.connect(
                self._camadas_mudaram)
        self.camadas: dict[str, QCheckBox] = dict(self.botao_camadas.caixas)
        self.botao_camadas.separador()
        op = QWidget()
        linha_op = QHBoxLayout(op)
        linha_op.setContentsMargins(0, 0, 0, 0)
        linha_op.addWidget(QLabel("Opacidade da superfície"))
        self.opacidade = QSlider(Qt.Orientation.Horizontal)
        self.opacidade.setObjectName("opacidadeSuperficie")
        self.opacidade.setRange(10, 100)
        self.opacidade.setMinimumWidth(120)
        self.opacidade.setValue(round(self.vista3d_opacidade_inicial() * 100))
        self.opacidade.setToolTip("Padrão no critério de Pilares \"opacidade da superfície\"; aqui só nesta janela")
        self.rotulo_opacidade = QLabel(f"{self.opacidade.value()} %")
        self.opacidade.valueChanged.connect(self._opacidade_mudou)
        linha_op.addWidget(self.opacidade, 1)
        linha_op.addWidget(self.rotulo_opacidade)
        self.botao_camadas.adicionar_widget(op)
        self.botao_camadas.adicionar_widget(QLabel("Mapa de cores das tensões"))
        self.botao_camadas.adicionar_widget(self.mapa_cores)
        barra = BarraContexto()
        barra.adicionar("", self.resumo, 1)
        barra.adicionar("Combinação", self.combinacao)
        barra.adicionar("Unidade", self.unidade)
        barra.adicionar("", self.botao_camadas)
        legenda = QLabel(f"<span style='color:{CORES.verde_ok}'>●</span> dentro da superfície &nbsp; "
                         f"<span style='color:{CORES.vermelho}'>●</span> fora &nbsp; "
                         f"<span style='color:{CORES.texto_secundario}'>○</span> 1ª ordem &nbsp; "
                         f"<span style='color:{CORES.ambar}'>➜</span> acréscimo da 2ª ordem (Md,tot) &nbsp; "
                         "número junto ao ponto: aproveitamento |M|/|MR| com N constante")
        legenda.setWordWrap(True)
        legenda.setObjectName("textoSecundario")
        self.faixa_tqs = FaixaAviso((aviso_exemplo + " " if aviso_exemplo else "") + AVISO_TQS)
        self.faixa_tqs.setToolTip(DETALHE_TQS)

        self.vista3d = Vista3DInteracao()
        self.graf_mxmy = nova_mx_my()
        self.graf_nm = nova_n_m()
        for g in (self.graf_mxmy, self.graf_nm):
            g.setMinimumWidth(320)
        direita = QSplitter(Qt.Orientation.Vertical)
        direita.addWidget(self.graf_mxmy)
        direita.addWidget(self.graf_nm)
        topo = QSplitter(Qt.Orientation.Horizontal)
        topo.addWidget(self.vista3d)
        topo.addWidget(direita)
        topo.setSizes([680, 500])

        self.tabela = QTableWidget(0, 8)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)

        self.secao_elu = SecaoTensoes(mapa_cores=int(mapa_cores))
        self.mapa_cores.currentIndexChanged.connect(lambda _k: self.secao_elu.grafico.trocar_mapa(
            int(self.mapa_cores.currentData())))
        self.deformada = DeformadaGrafico()
        self.abas = QTabWidget()
        self.abas.addTab(self.tabela, "Combinações")
        self.abas.addTab(self.secao_elu, "Seção no ELU")
        self.abas.addTab(self.deformada, "Método geral")
        # «Análise de uma seção» como no TQS (pedido do Eng. Rodrigo, 22/11/2026): N, M, 1/r e tensão em serviço
        from estructo_ui.pilares.analise_abas import DiagramaNM1rAba, TensaoServicoAba
        self.nm1r = DiagramaNM1rAba(secao)
        self.servico = TensaoServicoAba(secao, mapa_cores=int(mapa_cores))
        self.mapa_cores.currentIndexChanged.connect(lambda _k: self.servico.grafico.trocar_mapa(
            int(self.mapa_cores.currentData())))
        self.abas.addTab(self.nm1r, "Diagrama N, M, 1/r")
        self.abas.addTab(self.servico, "Tensão nas armaduras (ELS)")
        baixo = QWidget()
        cb = QVBoxLayout(baixo)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.addWidget(self.situacao)
        cb.addWidget(self.abas, 1)
        centro = QSplitter(Qt.Orientation.Vertical)
        centro.addWidget(topo)
        centro.addWidget(baixo)
        centro.setSizes([500, 400])
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(6, 6, 6, 6)
        coluna.setSpacing(6)
        coluna.addWidget(self.faixa_tqs)
        coluna.addWidget(barra)
        coluna.addWidget(legenda)
        coluna.addWidget(centro, 1)

        self.combinacao.currentIndexChanged.connect(self.atualizar)
        self.unidade.currentIndexChanged.connect(self.atualizar)
        self.tabela.currentCellChanged.connect(lambda r, *_: r >= 0 and self.combinacao.setCurrentIndex(r))
        self.atualizar()

    # ------------------------------------------------------------------ só chama o domínio
    def _resumo_secao(self) -> str:
        s = self.secao
        ext = s.extremos()
        b = float(ext[:, 0].max() - ext[:, 0].min())
        h = float(ext[:, 1].max() - ext[:, 1].min())
        rho = s.area_aco / s.area
        fis = sorted({bb.bitola_mm for bb in s.barras})
        circular = len(s.contornos) == 1 and len(s.contornos[0]) >= 16 and abs(b - h) < 1e-9 and not s.furos
        if circular:
            forma = f"Seção circular Ø {b * 100:.0f} cm"
        elif s.furos:
            forma = f"Seção vazada {b * 100:.0f} × {h * 100:.0f} cm"
        elif len(s.contornos) == 1 and len(s.contornos[0]) == 4:
            forma = f"Seção {b * 100:.0f} × {h * 100:.0f} cm"
        else:
            nv = len(s.contornos[0]) if len(s.contornos) == 1 else 0
            nome = {6: "em L", 8: "em U"}.get(nv, "poligonal")
            forma = f"Seção {nome} na caixa {b * 100:.0f} × {h * 100:.0f} cm"
        return (f"{forma}, C{s.concreto.fck:g}<br>"
                f"{len(s.barras)} barras φ {', '.join(f'{f:g}' for f in fis)} mm<br>"
                f"As = {_fmt(s.area_aco * 1e4)} cm², ρ = {_fmt(rho * 100)} %")

    def selecionado(self) -> int:
        return max(self.combinacao.currentIndex(), 0)

    def curvas(self, k: int):
        """(curva Mx-My no N da combinação k, β do plano N-M, corte N-M), em kN; guardadas por combinação."""
        if k not in self._curvas:
            p = self.cena.pontos[k]
            mx, my = vp.curva_mx_my_fechada(self.secao, p.n)
            beta = vp.beta_do_ponto(p.mx, p.my, p.mx1, p.my1)
            self._curvas[k] = (mx, my, beta, vp.corte_n_m(self.cena.malha, beta))
        return self._curvas[k]

    def atualizar(self) -> None:
        if not self.cena.pontos:
            return
        k = self.selecionado()
        f, un_f, un_m = UNIDADES[self.unidade.currentData()]
        p = self.cena.pontos[k]
        mx, my, beta, (m_nm, n_nm) = self.curvas(k)
        self.vista3d.mostrar_interacao(self.cena, k, (mx, my), f, un_f, un_m)
        self.graf_mxmy.setTitle(f"Mx-My em N = {_fmt(p.n * f, 1)} {un_f} ({p.nome})", color=CORES.texto)
        self.graf_mxmy.mostrar(my * f, mx * f, [(p.nome, p.my1 * f, p.mx1 * f, p.my * f, p.mx * f, p.ok, True)],
                               (f"My ({un_m})", f"Mx ({un_m})"))
        m1 = float(vp.momento_na_direcao(p.mx1, p.my1, beta))
        mt = float(vp.momento_na_direcao(p.mx, p.my, beta))
        self.graf_nm.setTitle(f"N-M no plano do momento, β = {math.degrees(beta):.0f}°", color=CORES.texto)
        self.graf_nm.mostrar(m_nm * f, n_nm * f, [(p.nome, m1 * f, p.n * f, mt * f, p.n * f, p.ok, True)],
                             (f"M na direção β ({un_m})", f"N ({un_f}), compressão +"))
        if math.isfinite(p.aproveitamento):
            estado = "dentro da superfície" if p.ok else "FORA da superfície"
            self.situacao.setText(f"Aproveitamento {_fmt(p.aproveitamento, 3)} com N constante: {estado}.")
        else:
            self.situacao.setText("N fora dos limites resistentes da seção: FORA da superfície.")
        pintar(self.situacao, lambda: f"color:{CORES.verde_ok if p.ok else CORES.vermelho}; font-weight:600;")
        self._preencher_tabela(f, un_f, un_m)
        self.secao_elu.mostrar(self.cena_secao(k), f"Seção no ELU de {p.nome}: N = {_fmt(p.n * f, 1)} {un_f}, "
                               f"Mx,tot = {_fmt(p.mx * f)} e My,tot = {_fmt(p.my * f)} {un_m}")
        self.deformada.mostrar(self.deformadas.get(p.nome), f, un_m)
        self.nm1r.definir(p.n, f, un_f, un_m)
        self.servico.definir_unidade(f, un_f, un_m)

    def cena_secao(self, k: int):
        """Tensões na seção no plano de equilíbrio do ELU com Md,tot (None fora da superfície); por combinação."""
        if k not in self._secoes:
            p = self.cena.pontos[k]
            plano = vp.plano_elu(self.secao, p.n, p.mx, p.my) if p.ok else None
            self._secoes[k] = vp.cena_secao(vp.secao_elu(self.secao), plano) if plano is not None else None
        return self._secoes[k]

    def _preencher_tabela(self, f: float, un_f: str, un_m: str) -> None:
        t = self.tabela
        t.blockSignals(True)
        t.setHorizontalHeaderLabels(["Combinação", f"N ({un_f})", f"Mx 1ª ({un_m})", f"My 1ª ({un_m})",
                                     f"Mx,tot ({un_m})", f"My,tot ({un_m})", "Aproveitamento", "Situação"])
        t.setRowCount(len(self.cena.pontos))
        for i, p in enumerate(self.cena.pontos):
            valores = [p.nome, _fmt(p.n * f), _fmt(p.mx1 * f), _fmt(p.my1 * f), _fmt(p.mx * f), _fmt(p.my * f),
                       _fmt(p.aproveitamento, 3), "OK" if p.ok else "NÃO ATENDE"]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if 1 <= j <= 6:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == 7:
                    item.setForeground(QColor(CORES.verde_ok if p.ok else CORES.vermelho))
                t.setItem(i, j, item)
        t.selectRow(self.selecionado())
        t.blockSignals(False)

    @staticmethod
    def vista3d_opacidade_inicial() -> float:
        from estructo.criterios import valor_efetivo
        return float(valor_efetivo("pilares_opacidade_superficie", (), "NBR 6118:2023 + Emenda 2026").valor)

    def _opacidade_mudou(self, v: int) -> None:
        self.rotulo_opacidade.setText(f"{v} %")
        self.vista3d.opacidade = v / 100.0
        self.vista3d.redesenhar()

    def _camadas_mudaram(self) -> None:
        self.vista3d.camadas = {k for k, cb in self.camadas.items() if cb.isChecked()}
        self.vista3d.modo = self.modo_3d.currentData()
        self.vista3d.redesenhar()


def exemplo() -> VisualizadorInteracao:
    """Pilar 25 × 60 cm, C30, 10φ16, lance de 4,20 m (dados de exemplo, não de projeto), com quatro combinações de ELU.
    Os esforços de 1ª ordem são ilustrativos; a 2ª ordem em My (direção de 25 cm) sai do método geral (U.7a, barra
    biapoiada com a falta de retilineidade ea = θ1·H/2 da 11.3.3.4.2 e M1 de base e topo dados); Mx fica só com a
    1ª ordem."""
    from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
    from estructo.pilares.fluencia import excentricidade_imperfeicao
    from estructo.pilares.metodo_geral import LeiSecao, analisar_barra
    xs, ys = (-0.085, 0.085), (-0.255, -0.085, 0.085, 0.255)
    barras = [Barra(x, y, 16.0) for x in xs for y in ys] + [Barra(0.0, -0.255, 16.0), Barra(0.0, 0.255, 16.0)]
    s = SecaoConcreto.retangular(Concreto(30), 0.25, 0.60, barras)
    t = KN_POR_TF
    ell = 4.2
    # (nome, N, Mx1, My1 na base, My1 no topo), em tf e tf·m
    dados = [("ELU1", 180, 6.0, 1.5, -1.0), ("ELU2", 150, 14.0, 1.2, 0.6), ("ELU3", 120, -9.0, 3.0, 2.0),
             ("ELU4", 210, 3.0, 5.5, 4.0)]
    comb, deformadas = [], {}
    for nome, n, mx1, myb, myt in dados:
        r = analisar_barra(LeiSecao(s, n * t, 0.0), n=n * t, comprimento=ell, m_base=myb * t, m_topo=myt * t,
                           imperfeicao=excentricidade_imperfeicao(ell))
        my1 = max(abs(myb), abs(myt)) * t
        my1_sinal = (myb if abs(myb) >= abs(myt) else myt) * t
        comb.append((nome, n * t, mx1 * t, my1_sinal, mx1 * t, r.m_max if abs(r.m_max) >= my1 else my1_sinal))
        deformadas[nome] = vp.DeformadaLance(nome, "My", r, myb * t, myt * t)
    return VisualizadorInteracao(s, comb, "P12 (exemplo)", deformadas=deformadas, aviso_exemplo=(
        "DADOS DE EXEMPLO: 1ª ordem ilustrativa; 2ª ordem em My pelo método geral (ℓe = 4,20 m), Mx só de 1ª ordem."))
