"""MET.28m: viga em perfil U ou em tubo, com chapa de topo ou soldada direto: a calculadora, o detalhe e o 3D, com um GIF do uso.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28m.py <pasta de saída> [u|tr|tc|gif|3d ...]

Sem a parte, faz todas; separadas, podem rodar ao mesmo tempo."""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
PARTES = ("u", "tr", "tc", "gif", "3d")


def main(saida: Path, partes=PARTES) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_bp2f_bp2g import no_3d
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_ligacoes_do_projeto_met29 import importar, leitura
    from test_ligacoes_do_projeto_met29d import aprovada
    from test_viga_u_e_tubo_de_topo_met28m import ALTA, TC, TR, U8, _com, _p

    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.desenho import saida_folha
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    quadros: list = []

    def foto(janela, nome: str, gif: int = 0) -> None:
        janela.raise_()
        QTest.qWait(1500)                                     # a prévia espera 0,3 s e refaz a malha
        if hasattr(janela, "vista") and hasattr(janela.vista, "girar"):          # sem gerenciador de janelas, a tela guarda o quadro anterior
            janela.vista.girar(0)
            QTest.qWait(400)
        arquivo = saida / f"{nome}.png"
        app.primaryScreen().grabWindow(janela.winId()).save(str(arquivo))
        if gif:
            with Image.open(arquivo) as im:
                quadros.append((im.convert("RGB").resize((1280, 1280 * im.height // im.width)), gif))

    def calculadora():
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        return c

    casos = {"u": ("u-no-pilar", _p(U8, forcas=(0.0, 0.0, -20.0, 0.0, 5.0, 0.0))),
             "tr": ("tubo-em-viga", _p(TR, apoio=lt.VIGA, pilar=ALTA, desnivel=60.0, forcas=(0.0, 0.0, -30.0, 0.0, 0.0, 0.0))),
             "tc": ("tubo-redondo", _p(TC, forcas=(0.0, 0.0, -30.0, 0.0, 10.0, 0.0)))}
    for parte in (q for q in casos if q in partes):
        nome, p = casos[parte]
        c = calculadora()
        p.elemento = 35.0
        c.abrir_dados(p, 5.0, 6.0)
        c.calcular()
        foto(c, f"met28m-{nome}")
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(c.resultado, "Ligação", de.perfis_dos(c.dados())), pdf)
        png(pdf, saida / f"met28m-{nome}-detalhe.png", 130)
        c.close()

    if "gif" in partes:
        c = calculadora()
        foto(c, "met28m-uso-1", gif=1500)
        for k, (campo, valor) in enumerate(((c.viga, U8), (c.viga, TR), (c.tipo, lt.TIPOS[lt.SOLDADA]), (c.viga, TC)), 2):
            campo.setCurrentText(valor)
            foto(c, f"met28m-uso-{k}", gif=2000)
        c.calcular()
        foto(c, "met28m-uso-6", gif=3000)
        quadros[0][0].save(saida / "met28m-uso.gif", save_all=True, append_images=[q for q, _t in quadros[1:]], duration=[t for _q, t in quadros], loop=0)
        c.close()

    if "3d" in partes:
        g, dois = _com(TR, lgp.VIGA)
        aprovada(g, lj.nova(leitura(g), dois))
        importar(g)
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        no_3d(j, app, g, g.e.ligacoes_metalicas[-1], foto, "met28m-no-3d", qd, None)


if __name__ == "__main__":
    main(Path(sys.argv[1]), tuple(sys.argv[2:]) or PARTES)
