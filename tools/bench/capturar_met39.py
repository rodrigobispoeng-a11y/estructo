"""MET.39: o galpão com tirantes de barra redonda, a ferramenta «Tirante flexível» e a verificação.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met39.py <pasta de saída> [perfil]"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def modelo():
    from tests.test_vistas_de_trabalho_met20c import _galpao
    p, e = _galpao()
    e.vento.v0 = 45.0
    return p, e


def main(saida: Path, perfil: str = "") -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, e = modelo()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    j.resize(1800, 1000)
    j.show()
    vista = j.abrir_macro_metalica(qd.TIRANTE)
    vista.resize(1700, 960)
    if perfil:
        vista.definir_perfil(perfil)
    quadros = []

    def foto(nome: str = "", espera: int = 400) -> None:
        QTest.qWait(espera)
        arquivo = saida / f"met39-{nome or f'passo{len(quadros)}'}.png"
        vista.grab().save(str(arquivo))
        quadros.append(Image.open(arquivo).convert("RGB"))
    foto("ferramenta")
    for a, b in (((0.0, 0.0, 0.0), (6.0, 0.0, 4.0)), ((6.0, 0.0, 0.0), (0.0, 0.0, 4.0)), ((6.0, 0.0, 4.0), (12.0, 0.0, 7.0)), ((12.0, 0.0, 4.0), (6.0, 0.0, 7.0))):
        vista.quadro.marcar(a)
        foto()
        vista.quadro.marcar(b)
        foto()
    foto("plano")
    vista.abrir_3d()
    for a, b in (((0.0, 5.0, 0.0), (6.0, 5.0, 4.0)), ((6.0, 5.0, 0.0), (0.0, 5.0, 4.0))):
        vista.lancar(a, b)
    vista.usar(qd.SELECIONAR)
    foto("3d", 900)
    b = e.barras_metalicas[0]
    vista._peca_clicada(b.id, False)  # noqa: SLF001
    foto("propriedades", 900)
    j.ribbon.mostrar_etapa(2)
    j.ribbon.setCurrentIndex(j.ribbon.nomes_das_abas().index("Estrutura metálica"))
    QTest.qWait(500)
    j.grab().save(str(saida / "met39-principal.png"))
    menores = [q.resize((1190, 672), Image.LANCZOS) for q in quadros]
    menores[0].save(saida / "met39.gif", save_all=True, append_images=menores[1:], duration=[900] * (len(menores) - 1) + [2500], loop=0)


if __name__ == "__main__":
    main(Path(sys.argv[1]), *sys.argv[2:3])
