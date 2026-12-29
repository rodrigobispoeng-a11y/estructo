"""Capturas da MET.43 (rigidez da ligação no pórtico): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met43.py <pasta> [painel].

Um galpão pequeno, sem dados de obra. A rigidez sai dos elementos finitos, com malha de 80 mm para a captura não demorar. Com `painel`, só o painel de propriedades da
barra que já tem a mola.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, so_painel: bool = False) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea
    from test_ligacoes_do_projeto_met29 import carregar, galpao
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
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met43-{nome}.png"))

    j = JanelaPrincipal()
    j.resize(1700, 960)
    j.show()
    if so_painel:
        g = galpao()                                             # a barra solta, com a mola já posta
        carregar(g)
        b = g.e.barras_metalicas[0]
        b.articulada_inicio, b.semirrigidas = False, {"inicio": {"sj": 50804.7, "lateral_livre": False}}
        j.definir_projeto(g.projeto)
        j._selecionar_do_3d_agora([b.id])
        j.painel_propriedades.show()
        j.painel_central.hide()
        j.resizeDocks([j.painel_propriedades], [430], Qt.Orientation.Horizontal)
        QTest.qWait(300)
        rolagem = j.inspector.findChild(QScrollArea)
        rolagem.verticalScrollBar().setValue(830)
        foto(j, "6-painel")
        return
    g = galpao()
    e = g.e
    for p, permanente, variavel in ((e.pavimentos[1], 9.0, 8.0), (e.pavimentos[2], 1.5, 0.0)):
        for v in p.vigas:
            v.cargas = [el.CargaAplicada(valor=permanente)] + ([el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=variavel)] if variavel else [])
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        if x.no == lgp.MESA:
            y.entrada["perna_mesa"] = 9.0
        j.ligacoes.guardar(y)
    j.ligacoes.calcular(pai=lista)
    QTest.qWait(300)
    print(*[(x.nome, x.no, x.resultado.get("ok"), x.resultado.get("rigidez")) for x in e.ligacoes_projeto], sep="\n")
    divergem = [c for c in j.ligacoes.rigidezes() if c.diverge]
    print(*[c.texto for c in divergem], sep="\n")
    for i in range(lista.arvore.topLevelItemCount()):
        lista.arvore.topLevelItem(i).setExpanded(True)
    foto(lista, "1-lista-avisa")
    j.atualizar_central()
    foto(j, "2-central")
    aberta = j.ligacoes.abrir(divergem[0].ligacao)
    aberta.calc.resize(1700, 960)
    foto(aberta.calc, "3-calculadora-avisa")
    aberta.rigidez_bt.click()
    foto(aberta.calc, "4-calculadora-levada")
    aberta.calc.close()
    lista.botoes["rigidez"].click()
    foto(lista, "5-lista-levada")
    print(lista.aviso.text())
    print([(v.nome, v.articulacoes) for p in e.pavimentos for v in p.vigas if v.articulacoes], [(b.nome, b.semirrigidas) for b in e.barras_metalicas if b.semirrigidas])
    j.ligacoes.fechar()

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["painel"])
