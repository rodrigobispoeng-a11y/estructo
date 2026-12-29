"""MET.14l: os campos da emenda de pilar e da emenda de cantoneira na calculadora «Ligação metálica»."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox

from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

EMENDA = "emenda"
TIPOS = (lt.EMENDA_PILAR, lt.EMENDA_L)
NOMES = {lt.EMENDA_PILAR: ("Pilar de cima", "Pilar de baixo"), lt.EMENDA_L: ("Barra", "")}                 # a barra que traz os esforços e a presa
NOTA_CONTATO = ("Pontas encostadas (D-4270): a compressão passa de um pilar ao outro por contato, o que pede as pontas cortadas em serra ou usinadas, em esquadro (NBR 8800, 6.1.6). Tração, "
                "cortante e o lado que o momento abre são das talas. {quanto}A emenda precisa ainda segurar as peças na montagem e a tração de 4.13.8, contra o colapso progressivo: acrescente esse caso.")
NOTA_FOLGA = "Emenda sem contato: toda a força passa pelas talas e pelos parafusos. A tração de 4.13.8, contra o colapso progressivo, entra como mais um caso."
NOTA_CHAPAS = ("Chapas de topo: a compressão passa de uma chapa à outra por contato, e a tração, pelos parafusos, com o efeito de alavanca que sai da análise. A tração de 4.13.8, contra o colapso "
               "progressivo, entra como mais um caso.")
NOTA_CALCOS = "Calços (D-4271): soltos, de {t} mm no parafuso mais desfavorável. Não levam força e {efeito} (6.5.7.2)."
NOTA_L = ("Emenda da cantoneira (D-4272): a força corre no centro de gravidade da barra, e os dois lados são iguais. A análise deixa a barra livre para se deslocar para o lado; a seção líquida dela, "
          "com estes furos, e a flambagem entre apoios são conferidas no dimensionamento da barra. Barra comprimida tem mínimos próprios em 6.1.6.2.")


class EmendaDaLigacao:
    def __init__(self) -> None:
        self.como, self.mesas, self.alinhado, self.barra = (QComboBox() for _ in range(4))
        for w, itens in ((self.como, em.COMO), (self.mesas, em.NAS_MESAS), (self.alinhado, em.ALINHADOS), (self.barra, em.DA_CANTONEIRA)):
            for dado, rotulo in itens.items():
                w.addItem(rotulo, dado)
        self.mesas.setToolTip("Onde ficam as talas das mesas. Dos dois lados, cada parafuso resiste em dois planos de corte")
        self.alinhado.setToolTip("Quando os dois pilares têm alturas diferentes: o que se mantém na mesma linha. O programa põe os calços que faltarem")
        self.barra.setToolTip("O que liga uma ponta à outra. Por dentro ou por fora, a cobrejunta é uma cantoneira só")
        self.encostadas = QCheckBox("Pontas encostadas, uma apoiada na outra")
        self.encostadas.setToolTip("A compressão passa pelo contato, e as pontas têm de ser cortadas em serra ou usinadas. Desmarcada, fica a folga da seção «Talas»")
        self.encostadas.setChecked(True)
        self.alma = QCheckBox("Talas na alma, uma de cada lado")
        self.alma.setChecked(True)
        self.t_dentro = campo_numero(3, 100, 9.5, 1, "mm")
        self.secoes = {EMENDA: secao_formulario("Emenda", "‖", (
            ("Tipo", self.como), ("Talas das mesas", self.mesas), ("Espessura das de dentro", self.t_dentro), ("Pilares alinhados", self.alinhado), (None, self.encostadas), (None, self.alma), ("Tipo", self.barra)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    @staticmethod
    def itens(tipo: str) -> list[tuple[str, str]]:
        return [(EMENDA, "Emenda")] if tipo in TIPOS else []

    def resumos(self, tipo: str) -> dict[str, str]:
        curto = {em.L_FORA: "cantoneira por fora", em.L_DENTRO: "cantoneira por dentro", em.L_CHAPAS: "chapas nas abas", em.L_DUPLA: "dos dois lados", em.TRASPASSE: "traspasse"}
        return {EMENDA: curto[self.barra.currentData()] if tipo == lt.EMENDA_L else "chapas de topo" if self.como.currentData() == em.CHAPAS else "pontas encostadas" if self.encostadas.isChecked() else "com folga"}

    def com_talas(self, tipo: str) -> bool:
        return tipo == lt.EMENDA_PILAR and self.como.currentData() == em.TALAS

    def com_chapas(self, tipo: str) -> bool:
        return tipo == lt.EMENDA_PILAR and self.como.currentData() == em.CHAPAS

    def tem_chapa(self, tipo: str) -> bool:
        """Se a ligação leva chapas: no traspasse uma barra se parafusa na outra."""
        return tipo != lt.EMENDA_L or self.barra.currentData() != em.TRASPASSE

    def nome_da_chapa(self, tipo: str) -> str | None:
        return "Cobrejunta" if tipo == lt.EMENDA_L and self.tem_chapa(tipo) else None if tipo == lt.EMENDA_L else "Chapas de topo" if self.com_chapas(tipo) else "Talas"

    def folga(self, tipo: str) -> bool:
        return self.tem_chapa(tipo) if tipo == lt.EMENDA_L else self.com_talas(tipo) and not self.encostadas.isChecked()

    def mostrar_campos(self, tipo: str) -> None:
        pilar, talas, mesas = tipo == lt.EMENDA_PILAR, self.com_talas(tipo), self.mesas.currentData()
        form = self.secoes[EMENDA].layout_conteudo.itemAt(0).layout()
        for w, sim in ((self.como, pilar), (self.mesas, talas), (self.t_dentro, talas and mesas != em.FORA), (self.alinhado, pilar), (self.encostadas, talas), (self.alma, talas), (self.barra, not pilar)):
            form.setRowVisible(w, sim)

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def modelo(self) -> em.Emenda:
        return em.Emenda(self.como.currentData(), self.mesas.currentData(), self.t_dentro.value(), self.encostadas.isChecked(), self.alinhado.currentData(), self.alma.isChecked(), self.barra.currentData())

    def escrever(self, p: lt.Parametros) -> None:
        if (q := p.emenda) is None:
            return
        self.t_dentro.setValue(q.t_dentro)
        for w, v in ((self.como, q.como), (self.mesas, q.mesas), (self.alinhado, q.alinhado), (self.barra, q.barra)):
            w.blockSignals(True)
            w.setCurrentIndex(max(w.findData(v), 0))
            w.blockSignals(False)
        for w, v in ((self.encostadas, q.encostadas), (self.alma, q.alma)):
            w.blockSignals(True)
            w.setChecked(v)
            w.blockSignals(False)

    def ligar(self, sugerir) -> None:
        for w in (self.como, self.mesas, self.alinhado, self.barra):
            w.currentIndexChanged.connect(lambda *_: sugerir())
        for w in (self.encostadas, self.alma):
            w.toggled.connect(lambda *_: sugerir())

    @staticmethod
    def notas(p: lt.Parametros, r) -> list[str]:
        if p.tipo == lt.EMENDA_L:
            return [NOTA_L]
        if p.emenda.como == em.CHAPAS:
            return [NOTA_CHAPAS]
        notas = [NOTA_FOLGA]
        if p.emenda.encostadas:
            quanto = [(c.caso, sum(c.encostos.values()), -float(p.casos[c.caso][0])) for c in r.casos if p.casos[c.caso][0] < 0]
            pior = max(quanto, key=lambda x: x[2], default=None)
            notas = [NOTA_CONTATO.format(quanto=f"No caso {pior[0]}, o contato leva {min(100 * pior[1] / pior[2], 100):.0f} % da compressão. " if pior and pior[1] <= pior[2] * 1.005 else "")]
        if r.ligacao.calcos:
            ts = 1000 * max(sum(c.peca.t for c in r.ligacao.calcos_de(b)) for b in r.ligacao.parafusos)
            notas.append(NOTA_CALCOS.format(t=f"{ts:.1f}".replace(".", ","), efeito="reduzem a resistência do parafuso" if ts > 6.3 else "não reduzem a resistência do parafuso, porque não passam de 6,3 mm"))
        return notas
