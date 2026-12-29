"""Capturas da MET.43b (repetir até a rigidez estabilizar): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met43b.py <pasta> [limite | estavel].

O galpão pequeno da MET.43, sem dados de obra, com malha de 80 mm. Imprime as repetições e o tempo.
"""
from __future__ import annotations

import copy
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, so: str = "") -> None:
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
        QTest.qWait(700)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met43b-{nome}.png"))

    j = JanelaPrincipal()
    j.resize(1700, 960)
    j.show()
    g = galpao()
    e = g.e
    for p, permanente, variavel in ((e.pavimentos[1], 9.0, 8.0), (e.pavimentos[2], 1.5, 0.0)):
        for v in p.vigas:
            v.cargas = [el.CargaAplicada(valor=permanente)] + ([el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=variavel)] if variavel else [])
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1300, 640)
    lista.sugerir_bt.click()
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        if x.no == lgp.MESA:
            y.entrada["perna_mesa"] = 9.0
        j.ligacoes.guardar(y)
    QTest.qWait(200)
    for nome, limite in (("2-no-limite", 1), ("1-estavel", None)):
        if so not in nome:
            continue
        t = time.perf_counter()
        w = j.ligacoes.repetir_rigidez(pai=lista) if limite is None else _com_limite(j, lista, limite)
        print(nome, f"{time.perf_counter() - t:.1f} s", w.estado.text(), w.detalhes.text(), *w.r.passos, sep="\n  ")
        foto(w, nome)
        w.close()
    if so != "limite":
        foto(lista, "3-lista")
    print(lista.aviso.text(), [(v.nome, v.articulacoes) for p in e.pavimentos for v in p.vigas if v.articulacoes], sep="\n")
    j.ligacoes.fechar()


def _com_limite(j, lista, limite: int):
    from estructo_ui.janelas.repetir_rigidez import JanelaRepetirRigidez
    w = JanelaRepetirRigidez(j.ligacoes, None, *j.ligacoes.calcular_repeticao(None, limite, lista), lista)
    w.limite.setValue(limite)
    w.show()
    return w


if __name__ == "__main__":
    main(*sys.argv[1:3])
