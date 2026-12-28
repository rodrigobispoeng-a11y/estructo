"""AS.4k: o joelho com viga dos dois lados do pilar, num galpão de dois vãos de altura variável: calculadora, lista, 3D e detalhe.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_as4k.py <pasta de saída>

As análises por elementos finitos são de verdade, com malha de 80 mm para a captura não demorar."""
import copy
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_pre11d import png                         # depois do app: ele escolhe a plataforma sem tela
    from test_joelho_dois_lados_3d_as4k import PILAR, S, V, dois_vaos
    from test_joelho_e_cumeeira_as4h import VIGA, Y

    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.desenho import saida_folha
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    g = dois_vaos(PILAR, VIGA, sobe=-S)                     # uma água só, que segue por cima do pilar do meio
    g.V4.fim, g.V4.inicio = (3 * V, Y, g.V3.fim[2]), (4 * V, Y, g.V3.fim[2] - S)
    g.C3.fim = (4 * V, Y, g.V3.fim[2] - S)
    for v in (g.V1, g.V2, g.V3, g.V4):
        v.carga_permanente = 4.0
    e = g.e

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"as4k-{nome}.png"))
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 760)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    print([(x.nome, x.no, len(x.lugares), x.origem, x.dois_detalhes) for x in e.ligacoes_projeto])
    x = next(x for x in e.ligacoes_projeto if x.no == lgp.JOELHO and any(q.pecas[1] == g.C2.id for q in x.lugares))
    y = copy.deepcopy(x)
    y.entrada["elemento"] = y.entrada["outra"]["elemento"] = 80.0
    y, a = lj.ajustar(y)
    print(y.nome, a.ok, a.motivo, y.resultado)
    j.ligacoes.guardar(y)
    j.ligacoes.abrir(x.id)
    calc = j.ligacoes.calculadoras[x.id].calc
    calc.resize(1700, 960)
    foto(calc, "1-modelagem")
    calc.trocar_lado(True)
    calc.escolher_item("viga")
    foto(calc, "2-outra-viga")
    calc.trocar_lado(False)
    calc.calcular()
    foto(calc, "3-verificacao")
    pdf = Path(tempfile.mkdtemp()) / "a.pdf"
    saida_folha.exportar_pdf_documento(de.documento(calc.resultado, x.nome, de.perfis_dos(calc.dados())), pdf)
    png(pdf, saida / "as4k-4-detalhe.png", 130)
    x = j.ligacoes.ligacao(x.id)
    print(il.situacao(e, x, j.ligacoes.chave(), g.projeto))
    j.ligacoes.importar([x.id])
    calc.close()
    foto(lista, "5-lista")
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    vista.usar(qd.SELECIONAR)
    macro = next(m for m in e.ligacoes_metalicas if any(k.startswith("EN") for k in m.criadas))
    vista._peca_clicada_3d(macro.criadas["CH"], False)  # noqa: SLF001
    q.olhar(250.0, 14.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (2 * V, Y, 5.75), 480.0
    foto(vista, "6-no-3d")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
