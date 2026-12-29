"""MET.28s: a viga inclinada em pilar: nas «Ligações do projeto», na alma dele, da lista ao 3D; e na calculadora, na mesa, com vigas dos dois lados e soldada.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28s.py <pasta de saída> [projeto|mesa|soldada]

Sem a parte, faz todas; separadas, podem rodar ao mesmo tempo."""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
PARTES = ("projeto", "mesa", "soldada")


def main(saida: Path, partes=PARTES) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_bp2f_bp2g import no_3d
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_ligacoes_do_projeto_met29 import macro
    from test_viga_inclinada_em_pilar_met28s import W41, com, das_barras, ligacao

    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.desenho import saida_folha
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(1500)                                     # a prévia espera 0,3 s e refaz a malha
        if hasattr(janela, "vista") and hasattr(janela.vista, "girar"):          # sem gerenciador de janelas, a tela guarda o quadro anterior
            janela.vista.girar(0)
            QTest.qWait(400)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"{nome}.png"))

    def detalhe(c, titulo: str, nome: str) -> None:
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(de.documento(c.resultado, titulo, de.perfis_dos(c.dados())), pdf)
        png(pdf, saida / f"{nome}.png", 130)

    def calcular(p, titulo: str, nome: str) -> None:
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.abrir_dados(p, 5.0, 6.0)
        c.calcular()
        print(nome, c.resultado.ok, round(c.resultado.aproveitamento, 3))
        foto(c, f"{nome}-calculadora")
        detalhe(c, titulo, f"{nome}-detalhe")

    def de_lado(vista, nome: str, **_k) -> None:
        foto(vista, nome)
        q = vista.quadro_3d
        q.olhar(270.0, 4.0)
        q._ajustar, q.camera.alvo, q.camera.escala = False, (0.15, 0.0, 3.03), 900.0  # noqa: SLF001
        foto(vista, "met28s-5-no-3d-de-lado")

    if "projeto" in partes:
        g = com((0.2, 1))
        b = g.e.barras_metalicas[-1]
        b.nome, b.fim, b.carga_permanente, b.articulada_inicio, b.articulada_fim = "VR1", (6.0, 0.0, 4.2), 10.0, True, True
        j = JanelaPrincipal()
        j.definir_projeto(g.projeto)
        lista = j.ligacoes.abrir_lista()
        lista.resize(1500, 620)
        lista.sugerir_bt.click()
        foto(lista, "met28s-1-lista")
        do_p1 = das_barras(g)[0].pecas
        x = next(x for x in g.e.ligacoes_projeto if any(tuple(q.pecas) == do_p1 for q in x.lugares))
        aberta = j.ligacoes.abrir(x.id) or j.ligacoes.calculadoras[x.id]
        c = aberta.calc
        c.resize(1700, 960)
        c.show()
        c.calcular()
        foto(c, "met28s-2-na-alma-calculada")
        detalhe(c, x.nome, "met28s-3-na-alma-detalhe")
        aberta.importar()
        x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
        print(x.nome, x.origem, x.resultado, x.entrada["casos"])
        no_3d(j, app, g, macro(g, x), de_lado, "met28s-4-no-3d", qd, None)
        j.ligacoes.fechar()
    if "mesa" in partes:
        p = ligacao(lt.TOPO, lt.MESA, 0.2, W41, (0.0, 0.0, -60.0, 0.0, -50.0, 0.0))
        p = lt.sugerir_outra(p, replace(p.viga, sobe=-0.2))
        p.outra.casos = {"A": (0.0, 0.0, -60.0, 0.0, -30.0, 0.0)}
        calcular(p, "Vigas inclinadas nas duas mesas do pilar", "met28s-6-na-mesa")
    if "soldada" in partes:
        calcular(ligacao(lt.SOLDADA, lt.MESA, 7 / 24, W41, (0.0, 0.0, -60.0, 0.0, -50.0, 0.0)), "Viga inclinada soldada na mesa do pilar", "met28s-7-soldada")


if __name__ == "__main__":
    main(Path(sys.argv[1]), tuple(sys.argv[2:]) or PARTES)
