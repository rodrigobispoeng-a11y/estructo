"""AS.4i: o joelho e a cumeeira das «Ligações do projeto» calculados e levados ao 3D, no galpão de altura variável da AS.4b.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_as4i.py <pasta de saída>

As análises por elementos finitos são de verdade, com malha de 80 mm para a captura não demorar."""
import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    from capturar_as4h import modelo
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.avisos import ESTRUTURA_METALICA, montar_central
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, e, colunas, vigas = modelo()                         # com as macros de partida, ainda sem cálculo

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"as4i-{nome}.png"))

    def central() -> None:
        print("Central:", [a.mensagem for a in montar_central(p, e).por_origem.get(ESTRUTURA_METALICA, []) if a.codigo == "ACO-04"])
    central()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 760)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    dos = [x for x in e.ligacoes_projeto if x.no in lgp.DE_PORTICO]
    print([(x.nome, x.no, len(x.lugares), x.origem) for x in dos])
    for x in dos:
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        j.ligacoes.guardar(y)
    # o detalhe engrossa até atender, como no botão «Ajustar até passar»
    for x in [x for x in e.ligacoes_projeto if x.no in lgp.DE_PORTICO]:
        y, a = lj.ajustar(x)
        print(x.nome, a.ok, a.motivo, y.resultado)
        j.ligacoes.guardar(y)
    joelho = next(x for x in e.ligacoes_projeto if x.no == lgp.JOELHO)
    j.ligacoes.abrir(joelho.id)
    calc = j.ligacoes.calculadoras[joelho.id].calc
    calc.resize(1700, 960)
    calc.calcular()
    foto(calc, "1-calculadora")
    r = [x for x in e.ligacoes_projeto if x.no in lgp.DE_PORTICO]
    print([(x.nome, il.situacao(e, x, j.ligacoes.chave(), p)) for x in r])
    j.ligacoes.importar([x.id for x in r])
    calc.close()
    lista.arvore.clearSelection()
    for i in range(lista.arvore.topLevelItemCount()):
        lista.arvore.topLevelItem(i).setExpanded(lista.arvore.topLevelItem(i).text(0).startswith(joelho.nome))
    foto(lista, "2-lista")
    central()
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    ficam = {b.id for b in (*colunas, *vigas)}               # de perto, sem as terças e os contraventamentos por cima
    vista.executor(cm.apagar(e, [b.id for b in e.barras_metalicas if b.id not in ficam]))
    macro = next(m for m in e.ligacoes_metalicas if m.id == next(x for x in e.ligacoes_projeto if x.id == joelho.id).lugares[0].macro)
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d(macro.criadas["CH"], False)  # noqa: SLF001
    ponto = next(c for c in e.chapas_metalicas if c.id == macro.criadas["CH"]).ponto(0.0, 0.0, 0.0)
    q.olhar(235.0, 14.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = tuple(float(c) for c in ponto), 600.0
    foto(vista, "3-no-3d")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
