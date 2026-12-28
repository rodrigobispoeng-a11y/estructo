"""MET.28k: o reforço da alma recortada na viga em viga: a calculadora sem e com as chapas, o detalhe e o 3D, com um GIF do uso.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28k.py <pasta de saída> [tela|3d]

Sem a parte, faz as duas; separadas, podem rodar ao mesmo tempo."""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path, partes=("tela", "3d")) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_bp2f_bp2g import no_3d
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_cantoneiras_na_alma_met28d import dimensionada_no
    from test_ligacoes_do_projeto_met29d import W20, com_viga_em_viga, na_entrada, na_v1

    from estructo.aco import ligacao_guardada as gd
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacao_metalica_desenho as de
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

    if "tela" in partes:
        a = "ASTM A572 Gr. 50"
        p = lt.sugerir(lt.TOPO, gd.barra("Viga", "W 310 × 38,7", a), gd.barra("Viga de apoio", "W 410 × 38,8", a), apoio=lt.VIGA)
        p.casos = {"ELU 1": (0.0, 0.0, -19.2, 2.76, 0.0, 0.0)}
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.abrir_dados(p, 5.0, 6.0)
        c.escolher_item(cj.RECORTE)
        c.calcular()
        foto(c, "met28k-1-sem-reforco", gif=2500)
        c._escrever(lt.com_reforco(p))  # noqa: SLF001
        c.escolher_item(cj.RECORTE)
        foto(c, "met28k-2-com-as-chapas", gif=2000)
        c.calcular()
        foto(c, "met28k-3-verificada", gif=3000)
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(c.resultado, "Viga em viga", de.perfis_dos(c.dados())), pdf)
        png(pdf, saida / "met28k-4-detalhe.png", 130)
        quadros[0][0].save(saida / "met28k-uso.gif", save_all=True, append_images=[q for q, _t in quadros[1:]], duration=[t for _q, t in quadros], loop=0)
        c.close()

    if "3d" in partes:
        g = com_viga_em_viga()
        dimensionada_no(g, lgp.VIGA, lt.com_reforco(na_entrada(lgp.VIGA, lt.TOPO, W20, "W 310 × 38,7")), [na_v1(g)[0].pecas])
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        j.ligacoes.importar([x.id for x in g.e.ligacoes_projeto])
        no_3d(j, app, g, next(m for m in g.e.ligacoes_metalicas if "RA1" in m.criadas), foto, "met28k-5-no-3d", qd, None)


if __name__ == "__main__":
    main(Path(sys.argv[1]), tuple(sys.argv[2:]) or ("tela", "3d"))
