"""MET.20z: a chapa de nó no pé do pilar com nervura na alma e com travessas na placa de base, antes e depois, no 3D da janela principal.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20z.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter
    app = QApplication.instance() or QApplication([])
    from test_chapa_de_no_lancada_met20v import _Obra

    from estructo.geometria import ligacoes_reforcos as rf
    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
    agora = rf.dar_lugar_ao_no
    for k, (nome, nervuras) in enumerate((("nervura-na-alma", lm.NA_ALMA), ("travessas", lm.TRAVESSAS)), 1):
        quadros = []
        for quando, conta in (("Antes", lambda *_a: None), ("Depois", agora)):
            rf.dar_lugar_ao_no = conta
            o = _Obra()
            o.base(nervuras=nervuras)
            o.no()
            j = JanelaPrincipal()
            j.resize(1760, 1000)
            j.show()
            j.definir_projeto(o.p)
            j.trocar_etapa(2)
            j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
            j.abrir_editor(j.vista_principal.alvo)
            j.definir_arranjo("Planta e 3D")
            girar()
            (v3,) = [w for w in j.findChildren(Vista3D) if w.isVisible()]
            divisor = v3.parentWidget()
            while not isinstance(divisor, QSplitter):
                divisor = divisor.parentWidget()
            divisor.setSizes([200, 1200])
            v3.definir_modo("edificio")
            girar()
            v3.enquadrar({i for x in o.e.ligacoes_metalicas for i in x.criadas.values()})
            girar()
            ren = v3.renderer.ren
            cam, alvo = ren.GetActiveCamera(), np.array((0.16, 0.0, 0.20))
            cam.SetFocalPoint(*alvo)
            cam.SetPosition(*(alvo + 1.0 * np.array((0.75, -1.1, 0.75))))
            cam.SetViewUp(0, 0, 1)
            if cam.GetParallelProjection():
                cam.SetParallelScale(0.33)
            ren.ResetCameraClippingRange()
            v3.update()
            ren.GetRenderWindow().Render()
            girar()
            arquivo = saida / "quadro.png"
            da_no = {i for x in o.e.ligacoes_metalicas if x.tipo == lm.NO for i in x.criadas.values()}
            for legenda, some in ((quando, ()), (f"{quando}, sem a chapa de nó e a barra", {*da_no, o.diagonal.id}))[:1 if nervuras == lm.NA_ALMA else 2]:
                if some:
                    v3.cena.ocultar(some)
                    for _ in range(3):                       # o primeiro quadro depois de ocultar às vezes ainda é o anterior
                        v3.desenhar()
                        ren.GetRenderWindow().Render()
                        QTest.qWait(200)
                v3.screen().grabWindow(v3.winId()).save(str(arquivo))
                im = Image.open(arquivo).convert("RGB")
                ImageDraw.Draw(im).text((24, 20), legenda, fill="white", font=ImageFont.truetype("DejaVuSans-Bold.ttf", 34))
                quadros.append(im)
            j.close()
        filas = len(quadros) // 2
        w, h = quadros[0].size
        folha = Image.new("RGB", (2 * w + 12, filas * (h + 12) - 12), "white")
        for i, q in enumerate(quadros):                      # antes à esquerda, depois à direita
            folha.paste(q, ((i // filas) * (w + 12), (i % filas) * (h + 12)))
        folha.save(saida / f"met20z-{k}-{nome}.png")
        arquivo.unlink()
    rf.dar_lugar_ao_no = agora


if __name__ == "__main__":
    main(Path(sys.argv[1]))
