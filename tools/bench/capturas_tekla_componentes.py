"""Capturas da TK.5b sem o Tekla: o resumo da importação e as ligações dos componentes do Tekla abertas na vista de trabalho.

    QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturas_tekla_componentes.py PASTA
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def modelo():
    """O galpão dos testes com três componentes, com as medidas que o Tekla 2025 deu a eles."""
    import test_tekla_componentes_tk5b as t
    g = t.galpao()
    lido, p = t._modelo(g, comeco=(0, 15.25))
    p2 = next(q for q in lido["pecas"] if q["guid"].split(":")[0] == g.p2.id)
    p["V1"]["maximo"][0] = 5984.75
    base = {"guid": "C1", "numero": 1042, "nome": "", "pecas": [p["P1"]["guid"]]}
    simples = {"guid": "C2", "numero": 146, "nome": "", "pecas": [p["P1"]["guid"], p["V1"]["guid"]]}
    topo = {"guid": "C3", "numero": 144, "nome": "", "pecas": [p2["guid"], p["V1"]["guid"]]}
    x = 5989.75
    lido["pecas"] += [t._chapa_lida("B", base, [(-250, -225, 6), (250, -225, 6), (250, 225, 6), (-250, 225, 6)], 12.0, [0, 0, 6]),
                      t._chapa_lida("S", simples, [(5.25, 0, 3955), (5.25, 0, 3725), (90.25, 0, 3725), (90.25, 0, 3955)], 10.0, [47.75, 7.9, 3840]),
                      t._chapa_lida("T", topo, [(x, -85, 3700), (x, 85, 3700), (x, 85, 3990), (x, -85, 3990)], 10.0, [x, 0, 3845])]
    lido["parafusos"] += [{**t._grupo(base, [(a, b, 12) for b in (175, -175) for a in (200, -200)], [0, 0, 1], 20.0, 6.0, True), "guid": "F1"},
                          {**t._grupo(simples, [(50.25, 0, z) for z in (3920, 3840, 3760)], [0, -1, 0]), "guid": "F2"},
                          {**t._grupo(topo, [(5984.75, y, z) for z in (3920, 3840, 3760) for y in (45, -45)], [1, 0, 0]), "guid": "F3"}]
    lido["soldas"] += [t._solda("W1", base, p["P1"]["guid"], "B", 6.0, True), t._solda("W2", simples, p["P1"]["guid"], "S"), t._solda("W3", topo, p["V1"]["guid"], "T")]
    return lido


def main(pasta: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import ligacoes_modelo as lm
    from estructo.tekla.receber import tekla_para_edificio
    from estructo_ui.comandos_modelador import resumo_importacao
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app, "claro")
    pasta.mkdir(parents=True, exist_ok=True)
    e, avisos = tekla_para_edificio(modelo(), "OBRA-1")
    assert [x.tipo for x in e.ligacoes_metalicas] and len(e.ligacoes_metalicas) == 3, avisos
    w = JanelaResultadoConsulta("Importar do Tekla: OBRA-1", resumo_importacao(e, avisos), "Modelo lido: EST-TEKLA-01. Nada mudou no Tekla.")
    w.resize(1100, 420)
    w.show()
    QTest.qWait(500)
    w.grab().save(str(pasta / "tk-5b-resumo.png"))
    w.close()
    j = JanelaPrincipal()
    j.definir_projeto(Projeto(obra=Obra(nome="OBRA-1"), edificios=[e]))
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    vista.usar(qd.SELECIONAR)
    e = j.projeto.edificios[0]
    for tipo, alvo, escala, giro, altura, nome in ((lm.SIMPLES, (0.1, 0.0, 3.85), 900.0, 235.0, 25.0, "chapa-simples"), (lm.TOPO, (5.9, 0.0, 3.85), 900.0, 305.0, 20.0, "chapa-de-topo"),
                                                   (lm.BASE, (0.0, 0.0, 0.1), 700.0, 215.0, 35.0, "placa-de-base")):
        x = next(q for q in e.ligacoes_metalicas if q.tipo == tipo)
        vista._peca_clicada_3d(next(i for k, i in x.criadas.items() if k.startswith("CH")), False)
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False
        q.camera.alvo, q.camera.escala = alvo, escala
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / f"tk-5b-{nome}.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
