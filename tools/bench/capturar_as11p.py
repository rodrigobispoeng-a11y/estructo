"""AS.11p: de perto, os cantos em planta do guarda-corpo e o joelho da escada. Os modelos são os dos testes.

QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2800x1900x24" python tools/bench/capturar_as11p.py <pasta de saída> [prefixo]"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

# modelo → [(nome da imagem, peças enquadradas, de onde se olha)]
FOTOS = {
    "u": [("patamar", ["GC1-1.M6", "GC1-2.M1", "GC1-2.M4", "GC1-3.M1"], (0.8, -1, 0.5)), ("canto-corrimao", ["GC1.1.CS7", "GC1.2.CS1"], (-0.6, 1, 0.6)),
          ("canto-pe", ["GC1.1.PL7", "GC1.2.PL1"], (-0.6, 1, 0.8))],
    "reta": [("joelho", ["ES1-LE2"], (1, 0.25, 0.45))],
    "concreto": [("concreto-canto", ["GC1.1.PL8", "GC1.2.PL1"], (-0.8, 1, 0.9))],
}


def modelo(qual: str):
    import test_escada_com_giro_as11 as giro
    import test_escada_helicoidal_piso_as10d as piso
    import test_escada_metalica_as5 as reta
    from test_macros_metalicas_met20d import _por

    from estructo.modelo import conjuntos_metalicos as cj
    if qual == "u":
        projeto, e = giro._mezanino()  # noqa: SLF001
        giro._guarda_corpo(e, giro._escada(e))  # noqa: SLF001
    elif qual == "reta":
        projeto, e = reta._com_viga()  # noqa: SLF001
        _por(e, cj.GUARDA_CORPO, base=[reta._escada(e, linha=cj.NA_ESQUERDA).barras["LE1"]])  # noqa: SLF001
    else:
        projeto, e = piso._predio()  # noqa: SLF001
        _por(e, cj.GUARDA_CORPO, base=[x.id for x in e.pavimentos[-1].vigas[:2]])
    return projeto


def main(saida: Path, prefixo: str) -> None:
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    for qual, fotos in FOTOS.items():
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.resize(1380, 900)
        j.show()
        j.definir_projeto(modelo(qual))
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
            v3.enquadrar([por_nome[p] for p in pecas if p in por_nome])
            QTest.qWait(700)
            app.primaryScreen().grabWindow(v3.winId()).save(str(saida / f"{prefixo}{nome}.png"))
        j.hide()


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta, sys.argv[2] if len(sys.argv) > 2 else "")
    sys.stdout.flush()
    os._exit(0)
