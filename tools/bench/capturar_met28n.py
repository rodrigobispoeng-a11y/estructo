"""MET.28n: a alma recortada e reforçada com a viga inclinada: a calculadora, o detalhe e o 3D, com um GIF do uso.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28n.py <pasta de saída> [tela|dois|3d]

Sem a parte, faz todas; separadas, podem rodar ao mesmo tempo."""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
PARTES = ("tela", "dois", "3d")


def main(saida: Path, partes=PARTES) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_bp2f_bp2g import no_3d
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_alma_reforcada_viga_inclinada_met28n import W31, W41, _no_modelo, _sugerida

    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.desenho import saida_folha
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

    def calculadora(p):
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.abrir_dados(p, 5.0, 6.0)
        return c

    def detalhe(c, nome: str) -> None:
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(c.resultado, "Viga inclinada em viga", de.perfis_dos(c.dados())), pdf)
        png(pdf, saida / f"{nome}.png", 130)

    forcas = {"ELU 1": (0.0, 0.0, -19.2, 2.76, 0.0, 0.0)}
    if "tela" in partes:
        c = calculadora(replace(_sugerida(0.0, W31, W41), casos=forcas))
        c.escolher_item(cj.VIGA)
        foto(c, "met28n-0-nivelada", gif=2000)
        c.sobe_viga.setValue(15.0)
        foto(c, "met28n-1-inclinacao-na-viga", gif=2500)
        c._escrever(lt.com_reforco(c.dados()))  # noqa: SLF001
        c.escolher_item(cj.RECORTE)
        foto(c, "met28n-2-com-as-chapas", gif=2000)
        c.calcular()
        foto(c, "met28n-3-verificada", gif=3000)
        detalhe(c, "met28n-4-detalhe")
        quadros[0][0].save(saida / "met28n-uso.gif", save_all=True, append_images=[q for q, _t in quadros[1:]], duration=[t for _q, t in quadros], loop=0)
        c.close()
    if "dois" in partes:                                      # a mesma viga dos dois lados do apoio, na mesma reta
        p = lt.sugerir_outra(replace(_sugerida(0.15, W31, W41), casos=forcas), replace(_sugerida(0.15, W31, W41).viga, sobe=-0.15))
        p = replace(lt.com_reforco(p), outra=replace(lt.com_reforco(p.outra), casos=forcas))
        c = calculadora(p)
        c.calcular()
        foto(c, "met28n-5-dois-lados")
        detalhe(c, "met28n-6-detalhe-dois-lados")
        c.close()
    if "3d" in partes:
        g, _b, x = _no_modelo(0.20, 0.030)
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)

        def duas(vista, nome: str, gif: int = 0) -> None:
            foto(vista, nome)
            q = vista.quadro_3d                               # e de lado, com a inclinação à vista
            q.olhar(0.0, 5.0)
            q._ajustar, q.camera.alvo, q.camera.escala = False, (3.0, 0.18, 3.93), 1000.0  # noqa: SLF001
            foto(vista, "met28n-8-no-3d-de-lado")
        no_3d(j, app, g, x, duas, "met28n-7-no-3d", qd, None)


if __name__ == "__main__":
    main(Path(sys.argv[1]), tuple(sys.argv[2:]) or PARTES)
