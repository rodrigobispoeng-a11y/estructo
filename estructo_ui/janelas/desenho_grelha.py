"""GR.1 (Eng. Rodrigo, 15/12/2026): janela do desenho da grelha do pavimento, como a «Entrada gráfica de grelhas» do
TQS abre o GRE####.DWG: fundo do CAD, barras, ligações com os pilares e as propriedades de cada barra nos níveis e nas
cores do TQS. Só mostra (a grelha muda pelo modelo); exporta o DXF como o do TQS. O dado vem de
`estructo.analitico.desenho_grelha` (sem Qt)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from estructo.analitico import desenho_grelha as dg


class JanelaDesenhoGrelha(QDialog):
    def __init__(self, projeto, edificio, pavimento_id: str, local: str = "", parent=None) -> None:
        super().__init__(parent)
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        self.setObjectName("janelaDesenhoGrelha")
        self.setWindowTitle(f"Desenho da grelha • {local}" if local else "Desenho da grelha")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1280, 820)
        pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
        # GR.13: a carga do pilar que nasce em viga pela grelha do último global (a das vigas), se houver
        from estructo_ui import resultado_do_global as rg
        proc = rg.grelha_do_global(projeto, edificio, pavimento_id, parent)
        self.desenho = dg.desenho_do_pavimento(projeto, edificio, pavimento_id,
                                               grelha_do_global=getattr(proc, "snapshot", None))
        self.documento = dg.para_documento(self.desenho, f"Grelha {getattr(pav, 'nome', '')}".strip())
        col = QVBoxLayout(self)
        col.setContentsMargins(6, 6, 6, 6)
        barra = QHBoxLayout()
        self.niveis: dict[int, QCheckBox] = {}
        for n in self.desenho.niveis_usados():
            c = QCheckBox(dg.NIVEIS.get(n, (f"Nível {n}", 7))[0])
            c.setObjectName(f"nivelGrelha{n}")
            c.setToolTip(f"Nível {n}")
            c.setChecked(True)
            c.toggled.connect(lambda ligado, n=n: self._mostrar_nivel(n, ligado))
            self.niveis[n] = c
        linha_niveis = QWidget()
        lay = QHBoxLayout(linha_niveis)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel("Níveis:"))
        for c in self.niveis.values():
            lay.addWidget(c)
        lay.addStretch(1)
        barra.addWidget(linha_niveis, 1)
        enquadrar = QPushButton("Zoom extensão")
        enquadrar.clicked.connect(lambda: self.vista.enquadrar())
        exportar = QPushButton("Exportar DXF…")
        exportar.setObjectName("exportarDxfGrelha")
        exportar.clicked.connect(self._exportar)
        barra.addWidget(enquadrar)
        barra.addWidget(exportar)
        col.addLayout(barra)
        self.vista = VistaDocumento(self.documento)
        self.vista.esmaecer_travados = False     # os níveis são travados (só mostrar), mas com a cor do TQS
        self.vista.redesenhar()
        col.addWidget(self.vista, 1)
        self.vista.enquadrar()

    def _mostrar_nivel(self, numero: int, ligado: bool) -> None:
        nivel = self.documento.nivel(numero)
        if nivel is not None:
            nivel.visivel = ligado
            self.vista.redesenhar()

    def _exportar(self) -> None:
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar o desenho da grelha", "grelha.dxf", "DXF (*.dxf)")
        if caminho:
            dg.gravar_dxf(self.desenho, caminho)
