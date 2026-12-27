"""AS.4l: a base das colunas de altura variável do galpão da AS.4b, calculada em «Ligações do projeto» e levada ao 3D.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_as4l.py <pasta de saída>

Grava também os quadros do GIF, em `gif/`. A análise por elementos finitos é de verdade, com malha de 60 mm."""
import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_as4b import galpao

    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_portico as lp
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.calculadora_ligacao_metalica import PILAR
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, e = galpao()
    colunas = [b for b in e.barras_metalicas if b.funcao == "Pilar"]
    vigas = [b for b in e.barras_metalicas if b.funcao == "Viga de cobertura"]
    for v in vigas:
        v.carga_permanente = 6.0
    (saida / "gif").mkdir(exist_ok=True)
    quadros = iter(range(100))

    def foto(janela, nome: str = "") -> None:
        """Com nome, a captura; sempre, um quadro do GIF."""
        janela.raise_()
        QTest.qWait(700)
        tela = app.primaryScreen().grabWindow(janela.winId())
        tela.save(str(saida / "gif" / f"{next(quadros):02d}.png"))
        if nome:
            tela.save(str(saida / f"as4l-{nome}.png"))
    j = JanelaPrincipal()
    j.definir_projeto(p)
    esf = lp.Esforcos(p, e, portico_resolvido(p, e, "captura", extras=False))
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 760)
    foto(lista)
    leitura = lj.Leitura(p, e, lp.lugares(e), esf, j.ligacoes.chave())
    novas, _saem = lj.sugerir_grupos(leitura)
    for x in novas:
        if x.no == lgp.BASE:
            j.ligacoes.guardar(x)
    print(*[(x.nome, x.no, len(x.lugares), x.origem, x.entrada["pilar"]["perfil"], x.entrada["casos"]) for x in e.ligacoes_projeto], sep="\n")
    base = max((x for x in e.ligacoes_projeto if x.no == lgp.BASE), key=lambda x: len(x.lugares))
    foto(lista)
    y = copy.deepcopy(base)
    y.entrada["elemento"] = 60.0
    y, a = lj.ajustar(y)
    print(y.nome, a.ok, a.motivo, [(m.o_que, m.antes, m.depois) for m in a.mudancas], y.resultado)
    j.ligacoes.guardar(y)
    foto(lista)
    j.ligacoes.abrir(base.id)
    calc = j.ligacoes.calculadoras[base.id].calc
    calc.resize(1700, 960)
    calc.escolher_item(PILAR)
    foto(calc, "1-calculadora")
    calc.calcular()
    calc.modos.setCurrentIndex(1)
    foto(calc, "2-verificacao")
    x = next(x for x in e.ligacoes_projeto if x.id == base.id)
    print(il.situacao(e, x, j.ligacoes.chave(), p))
    j.ligacoes.importar([x.id])
    calc.close()
    lista.arvore.clearSelection()
    foto(lista, "3-lista")
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    ficam = {b.id for b in (*colunas, *vigas)}               # de perto, sem as terças e os contraventamentos por cima
    vista.executor(cm.apagar(e, [b.id for b in e.barras_metalicas if b.id not in ficam]))
    vista.usar(qd.SELECIONAR)
    q.olhar(300.0, 12.0)
    foto(vista, "4-galpao")
    macro = next(m for m in e.ligacoes_metalicas if m.id == next(x for x in e.ligacoes_projeto if x.id == base.id).lugares[0].macro)
    chapa = next(c for c in e.chapas_metalicas if c.id == macro.criadas["CH"])
    vista._peca_clicada_3d(chapa.id, False)  # noqa: SLF001
    q._ajustar = False  # noqa: SLF001
    x0, y0, z0 = (float(c) for c in chapa.ponto(0.0, 0.0, 0.0))
    for k, escala in enumerate((150.0, 450.0, 1500.0)):
        q.camera.alvo, q.camera.escala = (x0, y0, z0 + (1.0, 0.5, 0.05)[k]), escala
        q.update()
        foto(vista, "5-base-no-3d" if escala == 1500.0 else "")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
