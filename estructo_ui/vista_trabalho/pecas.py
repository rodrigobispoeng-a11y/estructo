"""Painel das chapas e dos parafusos na vista de trabalho (MET.25): os valores da próxima peça. Não toca no modelo."""
from __future__ import annotations

import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget

from estructo.aco.fabricacao import CHAPAS_COMERCIAIS, PARAFUSOS
from estructo.aplicacoes import lancar_pecas as lp
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.ligacoes_modelo import CLASSES
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico, CampoSegmentado
from estructo_ui.vista_trabalho import quadro as qd

ACOS = ("ASTM A36", "ASTM A572 Gr. 50", "ASTM A588")
COMO = {qd.CHAPA: "Marque dois cantos opostos, ou o primeiro e @largura;altura em metros. Captura cantos e faces das peças.",
        qd.CONTORNO: "Marque os vértices. Clique de novo no primeiro, ou Enter, fecha a chapa.",
        qd.PARAFUSOS: "Furos, parafusos ou chumbadores nas peças de aço, a partir de um ponto, em um retângulo ou em volta de um centro."}
TITULOS = {qd.CHAPA: "Chapa", qd.CONTORNO: "Chapa por contorno", qd.PARAFUSOS: "Furos e parafusos"}
# AS.7d: as distribuições
COMO_DISTRIBUIR = {lp.RETANGULAR: "Marque o centro do grupo.", lp.CANTO: "Marque o canto. As linhas e as colunas crescem para o lado escolhido.",
                   lp.NO_RETANGULO: "Marque dois cantos opostos do retângulo.", lp.CIRCULAR: "Marque o centro do círculo."}
COMO_PELO_RAIO = "Marque o centro do círculo e depois o lugar do primeiro."
PELO_DIAMETRO, PELO_RAIO = MEDIR_O_CIRCULO = "Diâmetro digitado", "Segundo ponto na vista"
ROTULOS = {"objeto": "", "diametro": "Diâmetro", "classe": "Classe", "tipo": "Tipo", "embutimento": "Embutimento", "graute": "Graute",
           "furo": "Diâmetro do furo", "furo_maior": "Diâmetro do furo", "pecas": "Furar", "arranjo": "Distribuição", "sentido": "Para", "linhas": "Linhas",
           "colunas": "Colunas", "medida": "Medida dada", "passo_v": "Entre linhas", "passo_h": "Entre colunas", "borda_v": "Borda na vertical",
           "borda_h": "Borda na horizontal", "quantidade": "Quantidade", "medir": "Círculo", "circulo": "Diâmetro do círculo", "inicio": "Ângulo do primeiro",
           "abertura": "Ângulo total", "onde": "Posição", "inverter": ""}
DO_OBJETO = {lp.FUROS: ("furo", "pecas"), lp.PARAFUSOS: ("diametro", "classe", "furo_maior", "inverter"),
             lp.CHUMBADORES: ("diametro", "classe", "tipo", "embutimento", "graute", "furo_maior", "inverter")}
DICAS = {"furo_maior": "Vazio: o furo padrão do diâmetro", "embutimento": "Da face do concreto ao fundo do chumbador", "graute": "Entre a chapa e o concreto",
         "pecas": "As chapas e os perfis encostados uns nos outros, ou só o que está do lado de quem olha",
         "medida": "A outra sai do tamanho do retângulo", "borda_v": "Do canto ou do lado do retângulo à primeira linha",
         "borda_h": "Do canto ou do lado do retângulo à primeira coluna", "circulo": "O que passa pelo centro dos furos",
         "inicio": "A partir da horizontal da vista", "abertura": "Do primeiro ao último; 360° é a volta inteira"}
AJUDA_ONDE = "Onde a peça fica: no plano da vista ou na face da peça de aço que está ali, do lado de quem olha ou do lado de trás"


def espessuras() -> list[tuple[str, float]]:
    return [(f"{formatar_numero(t, 2 if round(t, 1) != t else 1 if t % 1 else 0)} mm", t) for t in CHAPAS_COMERCIAIS]


class PainelPecas(QFrame):
    mudou = Signal()
    fechar = Signal()

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMinimumWidth(300)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo, self.como = QLabel(), QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        topo.addWidget(fechar)
        chapa, parafusos = lp.ValoresDaChapa(), lp.ValoresDosParafusos()

        def onde() -> CampoEscolha:
            return CampoEscolha([(o, o) for o in lp.ONDE], lp.NO_PLANO)
        self.chapa = {"espessura": CampoEscolha(espessuras(), chapa.espessura), "aco": CampoEscolha([(a, a) for a in ACOS], chapa.aco),
                      "onde": onde(), "soldar": QCheckBox("Soldar na peça em que encosta", checked=True)}
        self.parafusos = self._campos_do_grupo(parafusos, onde())
        self.formas = {}
        for chave, campos, textos in (("chapa", self.chapa, ("Espessura", "Aço", "Posição", "")),
                                      ("parafusos", self.parafusos, ROTULOS.values())):
            caixa = QWidget()
            forma = QFormLayout(caixa)
            forma.setContentsMargins(0, 6, 0, 0)
            for texto, campo in zip(textos, campos.values()):
                forma.addRow(texto, campo) if texto else forma.addRow(campo)
                for sinal in ("escolhaAlterada", "valorAlterado", "valueChanged", "toggled"):
                    if hasattr(campo, sinal):
                        getattr(campo, sinal).connect(lambda *_: self._ao_mudar())
                        break
            campos["onde"].setToolTip(AJUDA_ONDE)
            self.formas[chave] = caixa
        self.no_3d = False                                   # AS.7e: os furos vão na face apontada, sem escolher a posição
        self._mostrar_do_grupo()
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        for caixa in self.formas.values():
            coluna.addWidget(caixa)
        coluna.addStretch(1)

    @staticmethod
    def _campos_do_grupo(v: lp.ValoresDosParafusos, onde: CampoEscolha) -> dict:
        """AS.7d: os mesmos campos para furos, parafusos e chumbadores, na ordem de `ROTULOS`."""
        def escolha(opcoes, valor) -> CampoEscolha:
            return CampoEscolha([(o, o) for o in opcoes], valor)

        def mm(valor, minimo=0.0, maximo=5.0, **k) -> CampoNumerico:
            return CampoNumerico("comprimento", valor, unidade="mm", minimo=minimo, maximo=maximo, casas=0, **k)

        def quantos(valor, minimo=1, maximo=20) -> QSpinBox:
            return QSpinBox(minimum=minimo, maximum=maximo, value=valor)
        campos = {
            "objeto": CampoSegmentado([(o, o) for o in lp.OBJETOS], v.objeto), "diametro": escolha(PARAFUSOS, v.diametro), "classe": escolha(CLASSES, v.classe),
            "tipo": escolha(ps.CHUMBADORES, v.tipo), "embutimento": mm(v.embutimento / 1000.0, 0.03), "graute": mm(v.graute / 1000.0, maximo=1.0),
            "furo": mm(PARAFUSOS[v.diametro][1] / 1000.0, 0.003, 0.5), "furo_maior": mm(None, 0.003, 0.5, obrigatorio=False),
            "pecas": escolha(lp.QUAIS_PECAS, v.pecas), "arranjo": escolha(lp.ARRANJOS, v.arranjo), "sentido": escolha(lp.SENTIDOS, v.sentido),
            "linhas": quantos(v.linhas), "colunas": quantos(v.colunas), "medida": escolha(lp.MEDIDAS_DO_RETANGULO, v.medida),
            "passo_v": mm(v.passo_v, 0.02, 2.0), "passo_h": mm(v.passo_h, 0.02, 2.0), "borda_v": mm(v.borda_v, maximo=2.0), "borda_h": mm(v.borda_h, maximo=2.0),
            "quantidade": quantos(v.quantidade, 2, 60), "medir": escolha(MEDIR_O_CIRCULO, PELO_DIAMETRO), "circulo": mm(v.circulo, 0.02),
            "inicio": CampoNumerico("angulo", math.radians(v.inicio), casas=1),
            "abertura": CampoNumerico("angulo", math.radians(v.abertura), minimo=math.radians(1.0), maximo=2 * math.pi + 1e-9, casas=1),
            "onde": onde, "inverter": QCheckBox()}
        for chave, dica in DICAS.items():
            campos[chave].setToolTip(dica)
        return campos

    def _ao_mudar(self) -> None:
        self._mostrar_do_grupo()
        self.mudou.emit()

    def _mostrar_do_grupo(self) -> None:
        """Só o que o objeto e a distribuição escolhidos usam."""
        p = self.parafusos
        objeto, arranjo = p["objeto"].valor(), p["arranjo"].valor()
        classes = lgm.CLASSES_DE_CHUMBADOR if objeto == lp.CHUMBADORES else CLASSES
        if objeto != lp.FUROS and p["classe"].valor() not in classes:
            p["classe"].trocar_opcoes([(c, c) for c in classes], classes[0])
        usa = {"objeto", "arranjo", *(() if self.no_3d else ("onde",)), *DO_OBJETO[objeto]}
        if arranjo == lp.CIRCULAR:
            usa |= {"quantidade", "medir", "abertura", *(("circulo", "inicio") if p["medir"].valor() == PELO_DIAMETRO else ())}
        else:
            borda, passo = {"borda_v", "borda_h"}, {"passo_v", "passo_h"}
            usa |= {"linhas", "colunas"} | {lp.RETANGULAR: passo, lp.CANTO: {"sentido"} | borda | passo,
                                            lp.NO_RETANGULO: {"medida"} | (borda if p["medida"].valor() == lp.PELA_BORDA else passo)}[arranjo]
        p["furo_maior"].editor.setPlaceholderText(f"padrão: {formatar_numero(PARAFUSOS[p['diametro'].valor()][1], 0)}")
        p["inverter"].setText("Concreto do lado de quem olha" if objeto == lp.CHUMBADORES else "Cabeça do outro lado")
        self.em_uso = usa
        for chave, campo in p.items():
            self.formas["parafusos"].layout().setRowVisible(campo, chave in usa)
        if self.formas["parafusos"].isVisibleTo(self):
            self.como.setText(self.instrucao())

    def instrucao(self) -> str:
        """O que marcar na vista, com a distribuição escolhida."""
        v = self.dos_parafusos()
        como = COMO_DISTRIBUIR[v.arranjo] if v.pontos == 1 or v.arranjo == lp.NO_RETANGULO else COMO_PELO_RAIO
        return f"Aponte a face da chapa ou do perfil. {como}" if self.no_3d else como

    def abrir(self, ferramenta: str, no_3d: bool = False) -> None:
        self.no_3d = no_3d
        self._mostrar_do_grupo()
        self.titulo.setText(TITULOS[ferramenta])
        self.como.setText(COMO[ferramenta])
        self.formas["chapa"].setVisible(ferramenta != qd.PARAFUSOS)
        self.formas["parafusos"].setVisible(ferramenta == qd.PARAFUSOS)
        if ferramenta == qd.PARAFUSOS:
            self.como.setText(self.instrucao())

    def da_chapa(self) -> lp.ValoresDaChapa:
        return lp.ValoresDaChapa(self.chapa["espessura"].valor(), self.chapa["aco"].valor(), self.chapa["onde"].valor(), self.chapa["soldar"].isChecked())

    def dos_parafusos(self) -> lp.ValoresDosParafusos:
        p = self.parafusos
        x = {c: campo.isChecked() if isinstance(campo, QCheckBox) else campo.value() if isinstance(campo, QSpinBox) else campo.valor() for c, campo in p.items()}
        furo = x.pop("furo_maior")
        if x["objeto"] == lp.FUROS:
            furo = x["furo"]
        if self.no_3d:
            x["onde"] = lp.NO_PLANO                          # o da face
        if x.pop("medir") == PELO_RAIO:
            x["circulo"] = None
        return lp.ValoresDosParafusos(**{**x, "furo": 1000.0 * (furo or 0.0), "inicio": math.degrees(x["inicio"] or 0.0), "abertura": math.degrees(x["abertura"] or 0.0),
                                         "embutimento": 1000.0 * (x["embutimento"] or 0.0), "graute": 1000.0 * (x["graute"] or 0.0)})

    def valido(self) -> bool:
        return all(campo.valido() for c, campo in self.parafusos.items() if c in self.em_uso and isinstance(campo, CampoNumerico))
