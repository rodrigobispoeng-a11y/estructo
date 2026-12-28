"""MET.28o: a viga inclinada nas «Ligações do projeto», da lista ao 3D, com um GIF do uso, e o recorte da viga inclinada de altura variável.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28o.py <pasta de saída> [projeto|variavel]

Sem a parte, faz as duas; separadas, podem rodar ao mesmo tempo."""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
PARTES = ("projeto", "variavel")


def main(saida: Path, partes=PARTES) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_bp2f_bp2g import no_3d
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_ligacoes_do_projeto_met29 import galpao, macro
    from test_macros_altura_variavel_as4j import PILAR, Y, Z, fazer, obra

    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.desenho import saida_folha
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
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
                im = im.convert("RGB")
                im.thumbnail((1280, 720))
                tela = Image.new("RGB", (1280, 720), (245, 246, 247))
                tela.paste(im, ((1280 - im.width) // 2, (720 - im.height) // 2))
                quadros.append((tela, gif))

    def de_lado(alvo, escala: float, nome: str, gif: int = 0):
        def duas(vista, da_vista: str, **_k) -> None:
            foto(vista, da_vista, gif)
            q = vista.quadro_3d
            q.olhar(0.0 if alvo[0] == 3.0 else 270.0, 4.0)
            q._ajustar, q.camera.alvo, q.camera.escala = False, alvo, escala  # noqa: SLF001
            foto(vista, nome, gif)
        return duas

    if "projeto" in partes:
        g = galpao()
        meio = 4.0 - 0.155                                    # duas vigas de rampa da V1 a outra W 310, 1 m mais alta
        g.e.barras_metalicas.append(bm.BarraMetalica("VR3", inicio=(0.0, 5.0, meio + 1.0), fim=(6.0, 5.0, meio + 1.0), perfil="W 310 × 38,7", funcao="Viga"))
        g.e.barras_metalicas += [bm.BarraMetalica(f"VR{k}", inicio=(x, 0.0, meio), fim=(x, 5.0, meio + 1.0), perfil="W 250 × 17,9", funcao="Viga", carga_permanente=8.0,
                                                  articulada_inicio=True, articulada_fim=True) for k, x in ((1, 3.0), (2, 4.5))]
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        lista = j.ligacoes.abrir_lista()
        lista.resize(1500, 620)
        lista.sugerir_bt.click()
        foto(lista, "met28o-1-lista", gif=2500)
        x = next(x for x in g.e.ligacoes_projeto if x.no == lgp.VIGA and x.entrada["viga"].get("sobe", 0.0) > 0)
        aberta = j.ligacoes.abrir(x.id) or j.ligacoes.calculadoras[x.id]
        c = aberta.calc
        c.resize(1700, 960)
        c.show()
        foto(c, "met28o-2-calculadora", gif=2500)
        c.calcular()
        foto(c, "met28o-3-calculada", gif=2500)
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(c.resultado, x.nome, de.perfis_dos(c.dados())), pdf)
        png(pdf, saida / "met28o-4-detalhe.png", 130)
        aberta.importar()
        foto(lista, "met28o-5-lista-no-3d", gif=2000)
        x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
        print(x.nome, x.origem, x.resultado, x.entrada["casos"])
        no_3d(j, app, g, macro(g, x), de_lado((3.0, 0.16, 3.88), 1000.0, "met28o-7-no-3d-de-lado", 3000), "met28o-6-no-3d", qd, None)
        quadros[0][0].save(saida / "met28o-uso.gif", save_all=True, append_images=[q for q, _t in quadros[1:]], duration=[t for _q, t in quadros], loop=0)
        j.ligacoes.fechar()
    if "variavel" in partes:
        g = obra(("VX", (0.0, Y, Z), (4.0, Y, Z + 0.8), "IV 600/300 × 200 × 8 × 12,5", "Meio"), ("VA", (0.0, Y - 1.5, Z), (0.0, Y + 1.5, Z), PILAR, "Meio"))
        g.e.barras_metalicas.remove(g.P)                      # o pilar do teste, que a viga de apoio atravessaria
        [x] = fazer(g, lgm.SIMPLES, g.VX, g.VA)
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        no_3d(j, app, g, x, de_lado((0.2, Y, Z + 0.04), 620.0, "met28o-9-altura-variavel-de-lado"), "met28o-8-altura-variavel", qd, None)


if __name__ == "__main__":
    main(Path(sys.argv[1]), tuple(sys.argv[2:]) or PARTES)
