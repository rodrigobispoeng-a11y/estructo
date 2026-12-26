"""Capturas da MET.29f (raio do canto do recorte): xvfb-run -a -s "-screen 0 3520x2000x24" env QT_SCALE_FACTOR=2 python tools/bench/capturar_met29f.py <pasta>.

O galpão dos testes, sem dados de obra: a V3 apoiada na V1, com o recorte de 40 mm e o raio que a macro sugere."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_pre11d import png
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_macros_de_ligacao_met28 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import saida_folha
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        QTest.qWait(900)
        janela.grab().save(str(saida / f"met29f-{nome}.png"))
    j = JanelaPrincipal()
    g = galpao()
    # a V3 curta, até uma viga paralela à V1: a peça inteira aparece de perto na prancha e no CNC
    g.v3.pontos = [(3.0, 0.0), (3.0, 1.2)]
    g.mez.vigas.append(el.Viga(nome="V8", pontos=[(0.0, 1.2), (6.0, 1.2)], perfil="W 310 × 38,7"))
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    vista.usar(lgm.SIMPLES)
    painel = vista.painel_ligacao
    painel._escrever({**painel.valores(), "recorte_cima": 40.0})  # noqa: SLF001
    vista._pecas_da_ligacao({g.v3.id, g.v1.id}, True)  # noqa: SLF001
    q = vista.quadro_3d
    q.olhar(20.0, 14.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (3.0, 0.10, 3.86), 1900.0
    from PySide6.QtWidgets import QScrollArea
    for a in painel.findChildren(QScrollArea):
        a.verticalScrollBar().setValue(a.verticalScrollBar().maximum())
    foto(vista, "1-macro")
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    foto(vista, "2-3d")
    r = ed.estrutura_metalica(g.projeto, e)
    tmp = Path(tempfile.mkdtemp())
    for d in (x.objeto for x in r.diferenca.criados if g.v3.id in str(vars(x.objeto))):
        saida_folha.exportar_pdf_documento(d, tmp / "f.pdf")
        png(tmp / "f.pdf", saida / f"met29f-3-prancha-{d.nome}.png", 220)
    from estructo.aco import fabricacao as fb
    marca = next(m.marca for m in fb.fabricacao(e).vigas for p in m.pecas if p.elemento_id == g.v3.id)
    c = JanelaExportarCNC(g.projeto, e, "C:/Obras/Galpão/CNC")
    c.resize(1320, 860)
    c.show()
    c.tabela.setCurrentCell(next(k for k, x in enumerate(c.linhas) if x.marca == marca), 0)
    foto(c, "4-cnc")


if __name__ == "__main__":
    main(sys.argv[1])
