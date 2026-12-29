"""Capturas da MET.43c (rigidez da placa de base no pórtico): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met43c.py <pasta>.

O galpão pequeno da MET.43, sem dados de obra, com uma força horizontal no topo dos pilares e malha de 80 mm. Imprime a rigidez das bases.
"""
from __future__ import annotations

import copy
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met43c-{nome}.png"))

    j = JanelaPrincipal()
    j.resize(1700, 960)
    j.show()
    g = galpao()
    e = g.e
    for p, permanente in ((e.pavimentos[1], 9.0), (e.pavimentos[2], 1.5)):
        for v in p.vigas:
            v.cargas = [el.CargaAplicada(valor=permanente)]
    e.nos_metalicos = [nm.NoMetalico(f"N{k + 1}", ponto=(q.x, q.y, 7.0), cargas=[nm.CargaNoNo(el.NATUREZAS_CARGA[1], fx=6.0)]) for k, q in enumerate(e.pilares)]
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    bases = []
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        j.ligacoes.guardar(y)
        if x.no == lgp.BASE:
            bases.append(x.id)
    t = time.perf_counter()
    j.ligacoes.calcular(bases, pai=lista)
    QTest.qWait(300)
    print(f"{time.perf_counter() - t:.1f} s", lista.aviso.text())
    print(*[(x.nome, x.no, x.origem, x.resultado, x.entrada["vao"], x.entrada["casos"]) for x in e.ligacoes_projeto if x.id in bases], sep="\n")
    comparadas = j.ligacoes.rigidezes(bases)
    print(*[(c.onde, c.classe, c.sj, c.modelo, c.motivo, c.diverge) for c in comparadas], sep="\n")
    for i in range(lista.arvore.topLevelItemCount()):
        lista.arvore.topLevelItem(i).setExpanded(True)
    foto(lista, "1-lista-avisa")
    divergem = [c for c in comparadas if c.diverge]
    if not divergem:
        j.ligacoes.fechar()
        return
    aberta = j.ligacoes.abrir(divergem[0].ligacao)
    aberta.calc.resize(1700, 960)
    foto(aberta.calc, "2-calculadora-avisa")
    aberta.calc.close()
    w = j.ligacoes.repetir_rigidez(bases, pai=lista)
    print(w.estado.text(), w.detalhes.text(), *w.r.passos, sep="\n  ")
    foto(w, "3-repetir")
    w.close()
    if not any(p.semirrigidas for p in e.pilares):
        lista.botoes["rigidez"].click()
    foto(lista, "4-lista-levada")
    print(lista.aviso.text(), [(p.nome, p.semirrigidas, p.base_articulada_portico) for p in e.pilares], sep="\n")
    lista.hide()
    com_mola = [p.id for p in e.pilares if p.semirrigidas]
    if com_mola:
        j._selecionar_do_3d_agora(com_mola[:1])
        j.painel_propriedades.show()
        j.painel_central.hide()
        j.resizeDocks([j.painel_propriedades], [430], Qt.Orientation.Horizontal)
        QTest.qWait(300)
        rolagem = j.inspector.findChild(QScrollArea)
        rolagem.verticalScrollBar().setValue(830)
        foto(j, "5-painel")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
