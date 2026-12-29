"""MET.20zc: os cordões do rasgo com a chapa de nó inclinada em planta e a chapa de nó nos três contornos sobre a placa de base, no 3D da janela principal.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20zc.py <pasta> [<pasta das de antes>]
Sem a segunda pasta, grava os quadros soltos; com ela, junta os de antes, feitos por este roteiro noutra cópia do programa, com os de agora."""
import sys
from pathlib import Path

RAIZ = Path.cwd()
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def quadros(saida: Path) -> None:
    import numpy as np
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter
    app = QApplication.instance() or QApplication([])
    from test_chapa_de_no_lancada_met20v import _Obra

    from estructo.aplicacoes import soldas_do_modelo as sm
    from estructo.geometria.pecas_de_aco import solido_da_solda
    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()

    def fotografar(nome, o, alvo, de, escala, soldas=None, some=()):
        j = JanelaPrincipal()
        j.resize(1500, 1000)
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
        if soldas:
            v3.definir_mapa({k: (0.90, 0.10, 0.10) for k in soldas}, soldas)
        if some:
            v3.cena.ocultar(set(some))
        ren = v3.renderer.ren
        cam, alvo = ren.GetActiveCamera(), np.array(alvo)
        cam.SetFocalPoint(*alvo)
        cam.SetPosition(*(alvo + 1.2 * np.array(de)))
        cam.SetViewUp(*((0, 1, 0) if abs(de[2]) > 0.95 else (0, 0, 1)))
        cam.SetParallelProjection(True)
        cam.SetParallelScale(escala)
        for _ in range(4):
            v3.desenhar()
            ren.ResetCameraClippingRange()
            ren.GetRenderWindow().Render()
            QTest.qWait(150)
        v3.screen().grabWindow(v3.winId()).save(str(saida / f"{nome}.png"))
        j.close()

    # os cordões mais finos do que são, para se ver em que quina ficam
    for nome, y in (("rasgo-5", 0.5), ("rasgo-18", 2.0)):
        o = _Obra()
        o.diagonal.fim = (6.0, y, 4.0)
        o.base(nervuras=lm.TRAVESSAS)
        o.no()
        do_rasgo = {i for k, i in o.a(lm.BASE).criadas.items() if k[:2] == "SG"}
        soldas = {}
        for s in sm.verificar(o.p, o.e):
            if s.solda_id in do_rasgo:
                k = f"{s.solda_id}:{s.pecas[1]}"
                soldas[k] = (solido_da_solda(o.e, k, s.linhas, 2.0), s.pecas)
        ys = [p[1] for q, _p in soldas.values() for p in q.vertices if p[1] > 0]
        xs = [p[0] for q, _p in soldas.values() for p in q.vertices if p[1] > 0]
        fotografar(nome, o, (sum(xs) / len(xs), sum(ys) / len(ys), 0.16), (0.0, 0.0, 1.0), 0.022, soldas, {o.pilar.id, o.diagonal.id})
    for nome, v in (("retangular", {"forma": lm.RETANGULAR}), ("sem-solda", {"na_base": False}), ("cobre", {"forma": lm.ENVOLVE, "recuos": "260"})):
        o = _Obra()
        o.base()
        o.no(**v)
        fotografar(nome, o, (0.13, 0.0, 0.13), (0.12, -1.0, 0.22), 0.27)


def juntar(saida: Path, antes: Path, agora: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    fonte = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    for k, nomes in ((1, {"rasgo-5": "rasgo da travessa de cima, chapa de nó a 5°", "rasgo-18": "a mesma vista, a 18°"}), (2, {"retangular": "retangular", "sem-solda": "sem solda na placa"})):
        linhas = []
        for nome, legenda in nomes.items():
            par = []
            for quando, pasta in (("Antes", antes), ("Depois", agora)):
                im = Image.open(pasta / f"{nome}.png").convert("RGB")
                ImageDraw.Draw(im).text((24, 20), f"{quando}: {legenda}", fill="white", font=fonte)
                par.append(im)
            linhas.append(par)
        w, h = linhas[0][0].size
        folha = Image.new("RGB", (2 * w + 12, len(linhas) * (h + 12) - 12), "white")
        for i, par in enumerate(linhas):
            for j, im in enumerate(par):
                folha.paste(im, (j * (w + 12), i * (h + 12)))
        folha.save(saida / f"met20zc-{k}-{'cordoes-do-rasgo' if k == 1 else 'acima-da-placa'}.png")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        juntar(Path("docs/capturas"), Path(sys.argv[2]), Path(sys.argv[1]))
    else:
        quadros(Path(sys.argv[1]))
