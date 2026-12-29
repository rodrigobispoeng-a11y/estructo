"""AS.11n: de perto, o rodapé do guarda-corpo na placa do montante e as pontas dos tubos da escada helicoidal. Os exemplos são os da biblioteca de ligações.

QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2800x1900x24" python tools/bench/capturar_as11n.py <pasta de saída> [prefixo]"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ)]

# modelo da biblioteca → [(nome da imagem, peças enquadradas, de onde se olha)]
FOTOS = {
    "guarda-corpo-balaustres": [("viga-geral", ["GC1.PL1", "GC1.PL3", "GC1.RD1"], (-0.4, -1, 0.35)), ("viga-placa", ["GC1.PL2"], (-0.5, -1, 0.35))],
    "guarda-corpo": [("escada-geral", ["GC1.PL1", "GC1.PL4", "GC1.RD1"], (0.4, -1, 0.35)), ("escada-placa", ["GC1.PL2"], (-0.4, 1, 0.45))],
    "helicoidal": [("helicoidal-geral", None, (0.5, -1, 0.4)), ("helicoidal-travessas", ["EH1-TV8C"], (-1, -0.7, 0.25)), ("helicoidal-chegada", ["EH1-CO13"], (1, -0.9, -0.15))],
}


def main(saida: Path, prefixo: str) -> None:
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.aplicacoes import catalogo_ligacoes as ct
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista_trabalho.figura_da_ligacao import _escada, exemplo
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    for ident, fotos in FOTOS.items():
        m = ct.POR_ID[ident]
        projeto, e, ids = exemplo(m)
        c = _escada(m, "EH1") if m.por_pontos else cj.ConjuntoMetalico("GC1", m.tipo, [], (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), ids, m.parametros())
        cm.Historico(projeto).executar(cj.lancar(e, c))
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.resize(1380, 900)
        j.show()
        j.definir_projeto(projeto)
        e = j.projeto.edificios[0]
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        QTest.qWait(1500)                  # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1500)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        por_nome = {x.nome: x.id for x in (*e.chapas_metalicas, *e.barras_metalicas)}
        for nome, pecas, de in fotos:
            v3.orientar(de)
            v3.enquadrar([por_nome[p] for p in pecas or por_nome])
            QTest.qWait(700)
            app.primaryScreen().grabWindow(v3.winId()).save(str(saida / f"{prefixo}{nome}.png"))
        j.hide()


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta, sys.argv[2] if len(sys.argv) > 2 else "")
    sys.stdout.flush()
    os._exit(0)
