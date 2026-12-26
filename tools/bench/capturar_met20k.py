"""Capturas da MET.20k (a placa de base sobre a fundação lançada): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20k.py <pasta>.

O galpão dos testes, sem dados de obra: uma sapata centrada, uma excêntrica na divisa e um bloco baixo, onde o chumbador da Tabela 18 não cabe."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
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
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"MET.20k-{nome}.png"))

    g = galpao()
    e, f = g.e, g.e.pavimentos[0]
    a, b, c = e.pilares[:3]
    ret = lambda x, y: [(-x / 2, -y / 2), (x / 2, -y / 2), (x / 2, y / 2), (-x / 2, y / 2)]  # noqa: E731
    f.sapatas += [el.Sapata(nome="S1", origem=(a.x, a.y + 0.45), contorno=ret(1.6, 1.4), altura=0.7, altura_borda=0.7, pilares=[a.id], fck=30.0),
                  el.Sapata(nome="S2", origem=(b.x, b.y), contorno=ret(1.8, 1.8), altura=0.7, altura_borda=0.3, folga=0.25, pilares=[b.id], fck=30.0),
                  el.Sapata(nome="S3", origem=(c.x, c.y), contorno=ret(1.4, 1.4), altura=0.45, altura_borda=0.45, pilares=[c.id], fck=30.0)]
    for v in e.pavimentos[1].vigas:
        v.cargas = [el.CargaAplicada(valor=3.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=3.0)]
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    bases = [x for x in e.ligacoes_projeto if x.no == lgp.BASE]
    for k, x in enumerate(bases):
        print(x.nome, [q.pecas for q in x.lugares], {n: x.entrada.get(n) for n in ("bloco_x", "bloco_y", "bloco_dx", "bloco_dy", "bloco_h", "fck", "embutimento")})
        calc = j.ligacoes.abrir(x.id).calc
        calc.resize(1700, 960)
        calc.ajustar()
        foto(calc, f"{k}-base")
        calc.close()
    f.sapatas[0].altura = f.sapatas[0].altura_borda = 0.5
    j.ligacoes.modelo_mudou()
    QTest.qWait(600)
    foto(lista, "9-lista")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
