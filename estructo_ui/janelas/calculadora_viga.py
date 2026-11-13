"""V.13b: janela da calculadora de viga de concreto armado (menu Calculadora, botão `calculadora.viga`; D-289).

Dimensionamento isolado de uma seção: a entrada é só a seção transversal e os esforços de cálculo na seção, sem apoios
nem vãos, separada do cálculo das vigas do edifício. O formulário fica à esquerda e o resultado à direita, refeito a
cada campo válido, sem botão "Aplicar" (padrão da família). Sem cálculo aqui: tudo vem de `estructo.vigas.calculadora`.
Forças e momentos na unidade de apresentação do perfil (tf e tf·m no perfil TQS); o núcleo recebe kN e kN·m.
"""
from __future__ import annotations

import html

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QScrollArea, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from estructo import unidades as u
from estructo.vigas import calculadora as calc
from estructo.vigas import cortante as ct
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema import CORES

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
        self.resize(1100, 720)
        self.resultado: calc.ResultadoSecao | None = None
        self.erro: str | None = None

        def campo(nome, grandeza, valor, **kw):
            c = CampoNumerico(grandeza, valor, unidade=u.unidade_de_apresentacao(grandeza, perfil), **kw)
            c.setObjectName(nome)
            c.valorAlterado.connect(lambda _v: self.recalcular())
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
        for c in (self.fck, self.aco, self.aco_estribo, self.phi, self.phi_c, self.phi_t, self.phi_pele, self.brita,
                  self.agregado, self.caa, self.modelo, self.ramos):
            c.currentIndexChanged.connect(lambda _i: self.recalcular())

        form = QWidget()
        coluna = QVBoxLayout(form)
        for titulo, linhas in (
                ("Seção transversal", (("bw", self.bw), ("h", self.h), ("", self.secao_t), ("bf", self.bf),
                                       ("hf", self.hf), ("Cobrimento", self.cobrimento))),
                ("Materiais e bitolas", (("fck (MPa)", self.fck), ("Aço longitudinal", self.aco),
                                         ("Aço dos estribos", self.aco_estribo), ("Ø tracionada (mm)", self.phi),
                                         ("Ø comprimida (mm)", self.phi_c), ("Ø estribo (mm)", self.phi_t),
                                         ("Ø pele (mm)", self.phi_pele), ("Agregado máx. (mm)", self.brita),
                                         ("Agregado (Ecs)", self.agregado), ("CAA (wk,lim)", self.caa))),
                ("Cortante (17.4)", (("Modelo", self.modelo), ("θ (°), modelo II", self.theta),
                                     ("Ramos do estribo", self.ramos))),
                ("Esforços de cálculo na seção", (("Md (+ traciona embaixo)", self.md), ("Vd", self.vd),
                                                  ("Td", self.td), ("", self.com_fissuracao),
                                                  ("M frequente (serviço)", self.m_freq)))):
            g = QGroupBox(titulo)
            f = QFormLayout(g)
            for rot, w in linhas:
                f.addRow(rot, w)
            coluna.addWidget(g)
        nota = QLabel("Calculadora isolada: não lê o modelo nem o solver. Os esforços são de cálculo (já majorados); a "
                      "flecha das vigas do edifício vem da grelha do pavimento.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form)

        self.saida = QTextBrowser()
        self.saida.setObjectName("resultadoCalculadoraViga")
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.saida)
        divisor.setSizes([420, 680])
        caixa = QHBoxLayout(self)
        caixa.addWidget(divisor)
        self._habilitar()

    # --- dados e cálculo -------------------------------------------------------------------------------------------
    def _habilitar(self) -> None:
        for w in (self.bf, self.hf):
            w.setEnabled(self.secao_t.isChecked())
        self.m_freq.setEnabled(self.com_fissuracao.isChecked())
        self.theta.setEnabled(self.modelo.currentData() == ct.MODELO_II)
        self.recalcular()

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
            modelo=self.modelo.currentData(), theta=self.theta.valor() or 45.0, ramos=int(self.ramos.currentData()))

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
                f"MRd = {_n(v.mrd / 100 / km)} {um} ≥ |Md| = {_n(abs(r.dados.md) / km)} {um}</p>")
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
            texto = (f"wk = {_n(fi.wk, 3)} mm ≤ {_n(fi.wk_lim, 1)} mm" if fi.fissurada
                     else "M frequente < Mr: seção não fissurada")
            partes.append(f"<h4>Abertura de fissuras (17.3.3)</h4><p>Mr = {_n(fi.mr / 100 / km)} {um}; "
                          f"σs = {_n(fi.sigma_s * 10, 1)} MPa; {texto}</p>")
        if r.avisos:
            itens = "".join(f"<li>{html.escape(a)}</li>" for a in r.avisos)
            partes.append(f"<h4 style='color:{CORES.ambar}'>Avisos</h4><ul>{itens}</ul>")
        return "".join(partes)
