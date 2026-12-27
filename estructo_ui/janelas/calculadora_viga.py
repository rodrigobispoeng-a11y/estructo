"""V.13b: janela da calculadora de viga de concreto armado (menu Calculadora, botão `calculadora.viga`; D-289).

Dimensionamento isolado de uma seção: a entrada é só a seção transversal e os esforços de cálculo na seção, sem apoios
nem vãos, separada do cálculo das vigas do edifício. O formulário fica à esquerda e o resultado à direita, refeito a
cada campo válido, sem botão "Aplicar" (padrão da família). Sem cálculo aqui: tudo vem de `estructo.vigas.calculadora`.
Forças e momentos na unidade de apresentação do perfil (tf e tf·m no perfil TQS); o núcleo recebe kN e kN·m.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QScrollArea, QSplitter,
                               QTextBrowser, QVBoxLayout, QWidget)

from estructo import unidades as u
from estructo.vigas import calculadora as calc
from estructo.vigas import cortante as ct
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.entrada import CampoNumerico
from estructo_ui.ferramenta_isolada import (
    botao_calcular, marcar_desatualizado,
    ATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo, Rodape, SecaoRecolhivel,
    aplicar_estilo, cartao)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiSecaoViga
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.tema import CORES
from estructo_ui.exportar_calculadora import Exportador

CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
BITOLAS = tuple(f"{b:g}" for b in pm.BITOLAS_MM)


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _combo(nome: str, opcoes, atual) -> QComboBox:
    c = QComboBox()
    c.setObjectName(nome)
    for o in opcoes:
        c.addItem(str(o).replace(".", ","), o)
    c.setCurrentIndex(list(opcoes).index(atual))
    return c


class JanelaCalculadoraViga(QDialog):
    def __init__(self, pai: QWidget | None = None, perfil: str | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCalculadoraViga")
        self.setWindowTitle("Calculadora de viga de concreto armado")
        self.resultado: calc.ResultadoSecao | None = None
        self.erro: str | None = None
        self.painel_verificacao = None            # R.15: o resultado do elemento do modelo que abriu a calculadora
        self._crit, self._alpha = pm.PADRAO, 90.0

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda *_: self._entrada_mudou())
            return c

        # seção
        self.bw = campo("bw", "dimensao_secao", 0.20, minimo=0.05, maximo=3.0)
        self.h = campo("h", "dimensao_secao", 0.50, minimo=0.10, maximo=5.0)
        self.secao_t = QCheckBox("Seção T (mesa comprimida com Md positivo)")
        self.secao_t.setObjectName("secaoT")
        self.bf = campo("bf", "dimensao_secao", 0.80, minimo=0.05, maximo=10.0)
        self.hf = campo("hf", "dimensao_secao", 0.10, minimo=0.03, maximo=1.0)
        self.cobrimento = campo("cobrimento", "dimensao_secao", 0.03, minimo=0.01, maximo=0.10)
        # materiais e bitolas
        self.fck = _combo("fck", CLASSES, 25)
        self.aco = _combo("aco", tuple(pm.ACOS), "CA-50")
        self.aco_estribo = _combo("acoEstribo", tuple(pm.ACOS), "CA-50")
        self.phi = _combo("phi", BITOLAS, "16")
        self.phi_c = _combo("phiC", BITOLAS, "12.5")
        self.phi_t = _combo("phiT", BITOLAS, "5")
        self.phi_pele = _combo("phiPele", BITOLAS, "8")
        self.brita = _combo("brita", ("9.5", "12.5", "19", "25"), "19")
        self.agregado = _combo("agregado", tuple(els.AGREGADOS), "granito")
        self.caa = _combo("caa", tuple(els.CAA), "II")
        self.modelo = _combo("modelo", (ct.MODELO_I, ct.MODELO_II), ct.MODELO_I)
        self.theta = campo("theta", "adimensional", 45.0, minimo=30.0, maximo=45.0, casas=1)
        self.ramos = _combo("ramos", (2, 3, 4, 5, 6), 2)
        # esforços de cálculo na seção
        self.md = campo("md", "momento", 140.0)
        self.vd = campo("vd", "forca", 0.0, minimo=0.0)
        self.td = campo("td", "momento", 0.0, minimo=0.0)
        self.com_fissuracao = QCheckBox("Verificar a abertura de fissuras")
        self.com_fissuracao.setObjectName("comFissuracao")
        self.m_freq = campo("mFreq", "momento", 70.0)

        for w in (self.secao_t, self.com_fissuracao):
            w.toggled.connect(self._habilitar)
        self.modelo.currentIndexChanged.connect(self._habilitar)            # o θ só vale no modelo II
        for c in (self.fck, self.aco, self.aco_estribo, self.phi, self.phi_c, self.phi_t, self.phi_pele, self.brita,
                  self.agregado, self.caa, self.ramos):
            c.currentIndexChanged.connect(lambda *_: self._entrada_mudou())

        # P.12d4: padrão visual das ferramentas isoladas (seções recolhíveis, indicadores, memória e estado)
        form = QWidget()
        coluna = QVBoxLayout(form)
        coluna.setContentsMargins(0, 0, 6, 0)
        coluna.setSpacing(10)
        self.secoes: dict[str, SecaoRecolhivel] = {}
        for titulo, simbolo, aberta, linhas in (
                ("Seção transversal", "⬡", True, (("bw", self.bw), ("h", self.h), ("", self.secao_t), ("bf", self.bf),
                                                  ("hf", self.hf), ("Cobrimento", self.cobrimento))),
                ("Esforços de cálculo na seção", "⤓", True, (("Md (+ traciona embaixo)", self.md), ("Vd", self.vd),
                                                            ("Td", self.td), ("", self.com_fissuracao),
                                                            ("M frequente (serviço)", self.m_freq))),
                ("Materiais e bitolas", "▦", True, (("fck (MPa)", self.fck), ("Aço longitudinal", self.aco),
                                                     ("Aço dos estribos", self.aco_estribo),
                                                     ("Ø tracionada (mm)", self.phi), ("Ø comprimida (mm)", self.phi_c),
                                                     ("Ø estribo (mm)", self.phi_t), ("Ø pele (mm)", self.phi_pele),
                                                     ("Agregado máx. (mm)", self.brita), ("Agregado (Ecs)", self.agregado),
                                                     ("CAA (wk,lim)", self.caa))),
                ("Cortante (17.4)", "⟲", False, (("Modelo", self.modelo), ("θ (°), modelo II", self.theta),
                                                 ("Ramos do estribo", self.ramos)))):
            sec = SecaoRecolhivel(titulo, aberta, simbolo=simbolo)
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                f.addRow(rot, w)
            sec.layout_conteudo.addLayout(f)
            coluna.addWidget(sec)
            self.secoes[titulo] = sec
        nota = QLabel("Os esforços são de cálculo (já majorados); a flecha das vigas do edifício vem da grelha do "
                      "pavimento.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # 06/12/2026 (Eng. Rodrigo): abrir ou recolher uma seção não muda a largura dos quadros (a barra de rolagem
        # que aparecia e sumia comia 10 px da coluna)
        rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        rolagem.setMinimumWidth(400)

        self.saida = QTextBrowser()
        self.saida.setObjectName("resultadoCalculadoraViga")
        self.ind_longitudinal = CartaoIndicador("Armadura longitudinal", "⫽⫽")
        self.ind_estribos = CartaoIndicador("Estribos", "⊓")
        self.ind_situacao = CartaoIndicador("Situação", "✓")
        kpis = QHBoxLayout()
        kpis.setSpacing(10)
        for c in (self.ind_longitudinal, self.ind_estribos, self.ind_situacao):
            kpis.addWidget(c, 1)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        cd.setSpacing(10)
        cd.addLayout(kpis)
        # AB.3 (06/12/2026): a seção dimensionada desenhada ao lado da memória, redesenhada a cada recálculo
        self.croqui = CroquiSecaoViga()
        meio = QSplitter()
        meio.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.viga(self.croqui), "Seção", juntos=True),
                                "Esquema e seção"))
        meio.addWidget(cartao(self.saida, "Memória de cálculo"))
        meio.setStretchFactor(0, 1)
        meio.setStretchFactor(1, 1)
        meio.setSizes([420, 420])
        meio.setHandleWidth(10)
        cd.addWidget(meio, 1)
        divisor = self._divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([460, 820])
        divisor.setHandleWidth(10)

        cabecalho = self._cabecalho = CabecalhoFerramenta("Calculadora de viga")
        self.calcular_bt = botao_calcular(self.recalcular)
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de viga", documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        perfil_un = " · ".join(u.unidade_de_apresentacao(g, perfil) for g in ("dimensao_secao", "forca", "momento"))
        self.faixa_estado = FaixaEstado()
        rodape = Rodape()
        rodape.adicionar(self.faixa_estado, 1)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        self.faixa_info = FaixaInfo("Cálculo isolado de uma seção · sem apoios nem vãos · não lê o modelo nem o solver",
                                    perfil_un)
        cc.addWidget(self.faixa_info)
        self._corpo = cc
        cc.addWidget(divisor, 1)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(0)
        caixa.addWidget(cabecalho)
        caixa.addWidget(corpo, 1)
        caixa.addWidget(rodape)
        self.resize(1300, 820)
        aplicar_estilo(self)
        self._habilitar()
        self.recalcular()

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def _habilitar(self, *_args) -> None:
        for w in (self.bf, self.hf):
            w.setEnabled(self.secao_t.isChecked())
        self.m_freq.setEnabled(self.com_fissuracao.isChecked())
        self.theta.setEnabled(self.modelo.currentData() == ct.MODELO_II)
        if hasattr(self, "faixa_estado"):
            self._entrada_mudou()

    def preencher_secao(self, bw: float, h: float, fck: float | None = None, cobrimento: float | None = None) -> None:
        """Atalho do editor de armaduras de vigas (pedido do Eng. Rodrigo, 13/12/2026, «de fácil acesso como no TQS»):
        a seção da viga do detalhe (m) e o fck/cobrimento dela; os esforços ficam para o usuário."""
        self.secao_t.setChecked(False)
        self.bw.definir_valor(bw)
        self.h.definir_valor(h)
        if cobrimento is not None:
            self.cobrimento.definir_valor(cobrimento)
        if fck is not None and self.fck.findData(int(round(fck))) >= 0:
            self.fck.setCurrentIndex(self.fck.findData(int(round(fck))))
        self._entrada_mudou()

    def mostrar_elemento(self, verificacao, modelo_mudou: bool = False) -> None:
        """R.15: abre com a viga do modelo: as seções de cálculo do último processamento no alto e a que governa nos campos,
        já calculada. Outra linha da tabela troca a seção."""
        from estructo_ui.janelas.painel_verificacao import PainelVerificacao, por_painel
        por_painel(self, self._corpo, PainelVerificacao(
            verificacao, "Clique numa seção para levá-la à calculadora; no apoio, Vd e Td são os maiores dos vãos que chegam "
            "nele. Mudar os campos e calcular de novo não altera o modelo.", modelo_mudou), self.faixa_info, self._divisor,
            self._cabecalho)
        self.painel_verificacao.escolhida.connect(
            lambda i: self.carregar(verificacao.linhas[i].dados, verificacao.linhas[i].valores[0]))
        self.painel_verificacao.escolher(verificacao.governa)

    def carregar(self, d: calc.DadosSecao, rotulo: str = "") -> None:
        """Os dados `d` nos campos, e o cálculo deles."""
        for c, v in ((self.bw, d.bw), (self.h, d.h), (self.cobrimento, d.cobrimento), (self.theta, d.theta),
                     (self.md, d.md), (self.vd, abs(d.vd)), (self.td, abs(d.td))):
            c.definir_valor(v)
        self.secao_t.setChecked(d.bf is not None)
        if d.bf is not None:
            self.bf.definir_valor(d.bf)
            self.hf.definir_valor(d.hf)
        self.com_fissuracao.setChecked(d.m_freq is not None)
        if d.m_freq is not None:
            self.m_freq.definir_valor(d.m_freq)
        for combo, v in ((self.fck, d.fck), (self.aco, d.aco), (self.aco_estribo, d.aco_estribo), (self.phi, f"{d.phi:g}"),
                         (self.phi_c, f"{d.phi_c:g}"), (self.phi_t, f"{d.phi_estribo:g}"), (self.phi_pele, f"{d.phi_pele:g}"),
                         (self.brita, f"{d.brita:g}"), (self.agregado, d.agregado), (self.caa, d.caa),
                         (self.modelo, d.modelo), (self.ramos, d.ramos)):
            if combo.findData(v) < 0:                      # valor do projeto fora da lista da calculadora
                combo.addItem(f"{v:g}".replace(".", ",") if isinstance(v, float) else str(v), v)
            combo.setCurrentIndex(combo.findData(v))
        self._crit, self._alpha = d.crit, d.alpha
        titulo = self.windowTitle().removesuffix(" · verificação")
        self.exportador.nome = lambda: f"{titulo} · {rotulo}" if rotulo else titulo
        self.recalcular()

    def _entrada_mudou(self) -> None:
        """06/12/2026 (Eng. Rodrigo): sem cálculo em tempo real; a mudança só marca o resultado como desatualizado.
        07/12/2026: a seção do croqui acompanha os campos na hora (sem as barras, que esperam o Calcular)."""
        marcar_desatualizado(self.faixa_estado)
        if hasattr(self, "croqui"):
            d = self.dados()
            self.croqui.aviso = "" if d is not None else "Corrija os campos marcados."
            self.croqui.definir(d, None)
            self.croqui.marcar_pendente("Armadura: clique em Calcular (F5)")

    def dados(self) -> calc.DadosSecao | None:
        """Os dados do formulário em m, kN e kN·m, ou None se algum campo está inválido."""
        campos = [self.bw, self.h, self.cobrimento, self.md, self.vd, self.td]
        if self.secao_t.isChecked():
            campos += [self.bf, self.hf]
        if self.com_fissuracao.isChecked():
            campos.append(self.m_freq)
        if any(c.valor() is None for c in campos):
            return None
        t = self.secao_t.isChecked()
        return calc.DadosSecao(
            bw=self.bw.valor(), h=self.h.valor(), fck=float(self.fck.currentData()), md=self.md.valor(),
            vd=self.vd.valor(), td=self.td.valor(),
            m_freq=self.m_freq.valor() if self.com_fissuracao.isChecked() else None,
            bf=self.bf.valor() if t else None, hf=self.hf.valor() if t else None, aco=self.aco.currentData(),
            aco_estribo=self.aco_estribo.currentData(), cobrimento=self.cobrimento.valor(),
            phi=float(self.phi.currentData()), phi_c=float(self.phi_c.currentData()),
            phi_estribo=float(self.phi_t.currentData()), phi_pele=float(self.phi_pele.currentData()),
            brita=float(self.brita.currentData()), agregado=self.agregado.currentData(), caa=self.caa.currentData(),
            modelo=self.modelo.currentData(), theta=self.theta.valor() or 45.0, ramos=int(self.ramos.currentData()),
            alpha=self._alpha, crit=self._crit)

    def recalcular(self) -> None:
        if not hasattr(self, "saida"):
            return
        d = self.dados()
        if d is None:
            self.resultado, self.erro = None, "Corrija os campos marcados."
        else:
            try:
                self.resultado, self.erro = calc.calcular(d), None
            except (fx.ErroEntrada, dt.ErroDetalhamento, ValueError) as e:
                self.resultado, self.erro = None, str(e)
        self.saida.setHtml(self._html())
        if hasattr(self, "croqui"):
            self.croqui.aviso = self.erro or ""
            self.croqui.pendente = ""
            self.croqui.definir(d, self.resultado)
        self._indicadores()

    def _indicadores(self) -> None:
        r = self.resultado
        if r is None:
            for c in (self.ind_longitudinal, self.ind_estribos, self.ind_situacao):
                c.definir("—")
            self.faixa_estado.definir(FALHA, f"Sem resultado: {(self.erro or '').rstrip('.')}. Nenhum valor anterior "
                                             "é mostrado.")
            return
        if r.flexao is not None:
            dupla = f" + {r.arranjo_comp.texto()} (comprimida)" if r.arranjo_comp else ""
            self.ind_longitudinal.definir(r.arranjo.texto(), f"As,calc = {_n(r.flexao.as_calc)} cm²{dupla}")
        else:
            self.ind_longitudinal.definir("—", "sem flexão")
        self.ind_estribos.definir(r.estribos.texto(), f"s,máx = {_n(r.estribos.s_max, 1)} cm")
        self.ind_situacao.definir("Atende" if r.ok else "NÃO atende", "às verificações executadas",
                                  CORES.verde_ok if r.ok else CORES.vermelho)
        self.faixa_estado.definir(ATUALIZADO, "Resultado das entradas atuais; \"Atende\" vale só para as verificações "
                                              "executadas.")

    # --- apresentação ----------------------------------------------------------------------------------------------
    def _html(self) -> str:
        if self.resultado is None:
            return f"<p style='color:{CORES.vermelho}'><b>Sem resultado.</b> {html.escape(self.erro or '')}</p>"
        r = self.resultado
        um = u.unidade_de_apresentacao("momento")
        uf = u.unidade_de_apresentacao("forca")
        km, kf = u.grandeza("momento").fator(um), u.grandeza("forca").fator(uf)
        cor = CORES.verde_ok if r.ok else CORES.vermelho
        partes = [f"<h3 style='color:{cor}'>{'Atende' if r.ok else 'NÃO atende'}</h3>"]
        if r.flexao is not None:
            f, v = r.flexao, r.verificacao
            dupla = f" + As′ = {_n(f.as_comp)} cm² ({r.arranjo_comp.texto()})" if r.arranjo_comp else ""
            partes.append(
                "<h4>Flexão (17.2)</h4>"
                f"<p>As,calc = {_n(f.as_calc)} cm², As,mín = {_n(f.as_min)} cm² → <b>{r.arranjo.texto()}</b> "
                f"({_n(r.arranjo.area)} cm², {r.arranjo.camadas} camada(s)){dupla}<br>"
                f"d real = {_n(v.d)} cm; x/d = {_n(v.x / v.d, 3)} (domínio {v.dominio}); "
                f"MRd = {_n(v.mrd / 100 / km)} {um} {'≥' if v.md <= v.mrd * (1 + 1e-9) else '<'} |Md| = {_n(abs(r.dados.md) / km)} {um}</p>")
            if r.pele is not None:
                partes.append(f"<p>Pele (17.3.5.2.3): {r.pele.texto()} ({_n(r.pele.area_face)} cm² por face)</p>")
        c = r.cortante
        partes.append(
            "<h4>Cortante e torção (17.4, 17.5, 17.7)</h4>"
            f"<p>Vd = {_n(c.vsd / kf)} {uf}; VRd2 = {_n(c.vrd2 / kf)} {uf}; Vc = {_n(c.vc / kf)} {uf}<br>"
            f"Asw/s = {_n(c.asw_calc * 100)} cm²/m (mínima {_n(c.asw_min * 100)} cm²/m)")
        if r.torcao is not None:
            t = r.torcao
            partes.append(f"<br>Td: A90/s = {_n(t.a90 * 100)} cm²/m por ramo; Asl = {_n(t.asl_total)} cm² no "
                          f"perímetro; VSd/VRd2 + TSd/TRd2 = {_n(t.interacao, 3)}")
        partes.append(f"<br><b>Estribos: {r.estribos.texto()}</b> (s,máx = {_n(r.estribos.s_max, 1)} cm)</p>")
        if r.fissuracao is not None:
            fi = r.fissuracao
            texto = (f"wk = {_n(fi.wk, 3)} mm {'≤' if fi.ok else '>'} {_n(fi.wk_lim, 1)} mm" if fi.fissurada
                     else "M frequente < Mr: seção não fissurada")
            partes.append(f"<h4>Abertura de fissuras (17.3.3)</h4><p>Mr = {_n(fi.mr / 100 / km)} {um}; "
                          f"σs = {_n(fi.sigma_s * 10, 1)} MPa; {texto}</p>")
        if r.avisos:
            itens = "".join(f"<li>{html.escape(nas_unidades_da_tela(a))}</li>" for a in r.avisos)
            partes.append(f"<h4 style='color:{CORES.ambar}'>Avisos</h4><ul>{itens}</ul>")
        return "".join(partes)

    def documentos_do_detalhe(self) -> list:
        """P.12d6b: a seção com as barras, o estribo e a forma dele, pelo desenho do corte das vigas."""
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        return [cdet.documento_viga(self.resultado)] if self.resultado is not None else []
