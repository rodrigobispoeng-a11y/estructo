"""AS.4j: a emenda da viga de altura variável do galpão da AS.4b, calculada em «Ligações do projeto» e levada ao 3D.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_as4j.py <pasta de saída>

As análises por elementos finitos são de verdade, com malha de 80 mm para a captura não demorar."""
import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """O galpão com as vigas partidas a 4 m do pilar."""
    import numpy as np
    from capturar_as4h import modelo as galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import perfis_metalicos as pf
    p, e, colunas, vigas = galpao(macros=False)
    partidas = []
    for v in vigas:
        a, b = np.array(v.inicio), np.array(v.fim)
        h0, h1, *resto = pf.medidas_do_variavel(v.perfil)
        L, corte = float(np.linalg.norm(b - a)), -v.ponta_inicio          # a viga começa na face do pilar: a altura corre daí
        meio, h = tuple(float(c) for c in a + 4.0 / L * (b - a)), round(h0 + (4.0 - corte) / (L - corte) * (h1 - h0))
        outra = copy.deepcopy(v)
        outra.id, outra.nome, outra.inicio, outra.perfil = bm.BarraMetalica("").id, f"{v.nome}B", meio, pf.nome_variavel(h, h1, *resto)
        outra.ponta_inicio = 0.0
        v.fim, v.perfil = meio, pf.nome_variavel(h0, h, *resto)
        partidas.append(outra)
    e.barras_metalicas += partidas
    return p, e, colunas, [*vigas, *partidas]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.calculadora_ligacao_metalica import VIGA
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    p, e, colunas, vigas = modelo()

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"as4j-{nome}.png"))
    j = JanelaPrincipal()
    j.definir_projeto(p)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 760)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    print(*[(x.nome, x.no, len(x.lugares), x.origem, x.entrada["tipo"], (x.entrada["viga"] or x.entrada["pilar"])["perfil"]) for x in e.ligacoes_projeto], sep="\n")
    emenda = next(x for x in e.ligacoes_projeto if x.no == lgp.EMENDA)
    y = copy.deepcopy(emenda)
    y.entrada["elemento"] = 80.0
    y, a = lj.ajustar(y)
    print(y.nome, a.ok, a.motivo, y.resultado)
    j.ligacoes.guardar(y)
    j.ligacoes.abrir(emenda.id)
    calc = j.ligacoes.calculadoras[emenda.id].calc
    calc.resize(1700, 960)
    calc.escolher_item(VIGA)
    foto(calc, "1-calculadora")
    calc.calcular()
    calc.modos.setCurrentIndex(1)
    foto(calc, "2-verificacao")
    x = next(x for x in e.ligacoes_projeto if x.id == emenda.id)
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
    macro = next(m for m in e.ligacoes_metalicas if m.id == next(x for x in e.ligacoes_projeto if x.id == emenda.id).lugares[0].macro)
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d(macro.criadas["CH"], False)  # noqa: SLF001
    ponto = next(c for c in e.chapas_metalicas if c.id == macro.criadas["CH"]).ponto(0.0, 0.0, 0.0)
    q.olhar(235.0, 14.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = tuple(float(c) for c in ponto), 600.0
    foto(vista, "4-no-3d")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
