"""Capturas da MET.29d (alma do pilar, viga em viga e opostas diferentes): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29d.py <pasta> [3d].

O galpão dos testes, sem dados de obra: pilares girados no eixo de baixo (as vigas chegam às mesas) e não girados no de cima (chegam às almas).
Com `3d`, só as vistas da estrutura, com os detalhes sugeridos e sem calcular.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def calculadas(j, lista, foto) -> None:
    from estructo.modelo import ligacoes_projeto as lgp
    e = j.projeto.edificios[0]
    dif = next(x for x in e.ligacoes_projeto if x.dois_detalhes)
    calc = j.ligacoes.abrir(dif.id).calc
    calc.resize(1700, 960)
    calc.ajustar()
    foto(calc, "1-opostas-diferentes")
    calc.trocar_lado(True)
    calc.modos.setCurrentIndex(0)
    foto(calc, "2-opostas-a-outra-viga")
    calc.close()
    for no, nome in ((lgp.ALMA, "3-na-alma-do-pilar"), (lgp.VIGA, "4-viga-em-viga")):
        for x in [x for x in e.ligacoes_projeto if x.no == no]:
            calc = j.ligacoes.abrir(x.id).calc
            calc.resize(1700, 960)
            calc.ajustar()
            foto(calc, nome)
            calc.close()
    j.ligacoes.calcular(pai=lista)
    j.ligacoes.importar()
    lista.arvore.collapseAll()
    foto(lista, "5-lista")
    print(*[(x.nome, x.no, x.dois_detalhes, len(x.lugares), x.entrada["tipo"], x.resultado) for x in e.ligacoes_projeto], j.statusBar().currentMessage(), sep="\n")


def main(pasta: str, so_3d: bool = False) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29d-{nome}.png"))

    j = JanelaPrincipal()
    g = galpao()
    e = g.e
    for q in e.pilares[3:]:
        q.angulo = 0.0
    m = e.pavimentos[1]
    m.vigas[0].pontos = m.vigas[0].pontos[:2]
    m.vigas += [el.Viga(nome="V5", pontos=[(6.0, 0.0), (12.0, 0.0)], perfil="W 250 × 32,7"),
                el.Viga(nome="V6", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil="W 200 × 15,0"),
                el.Viga(nome="V7", pontos=[(9.0, 0.0), (9.0, 5.0)], perfil="W 200 × 15,0")]
    for v in m.vigas:
        v.cargas = [el.CargaAplicada(valor=3.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=3.0)]
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        for d in (y.entrada, y.entrada.get("outra") or {}):
            d["elemento"] = 60.0
        j.ligacoes.guardar(y)
    if so_3d:
        for x in list(e.ligacoes_projeto):
            y = copy.deepcopy(x)
            y.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(y.entrada)}
            j.ligacoes.guardar(y)
        j.ligacoes.importar()
    else:
        calculadas(j, lista, foto)
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    q = vista.quadro_3d
    for nome, onde, giro in (("6-3d-opostas-diferentes", (6.0, 0.0, 3.85), 300.0), ("7-3d-na-alma", (6.0, 5.0, 3.85), 300.0), ("8-3d-viga-em-viga", (3.0, 0.0, 3.9), 60.0)):
        q.olhar(giro, 25.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = onde, 800.0
        foto(vista, nome)
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["3d"])
