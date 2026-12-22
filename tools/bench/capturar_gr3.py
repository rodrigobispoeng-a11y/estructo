"""GR.3: capturas do desenho da grelha do Estructo com as cargas de trecho e concentradas nos mesmos lugares do
GRE0003.DWG do modelo-padrão (Tipo, TQS V26), para o lado a lado com `gre_json_png.py`.

capturar_gr3.py <pasta de saída>

O snapshot é montado à mão com a geometria e as cargas lidas no FOR0003M.GRE (barra 3: viga y = 5,375 de −7,395 a
−6,175, .175 tf/m na barra inteira no PP e .85 tf/m de −7,245 ao fim nas permanentes; barras de laje em x = −2,1 com
.284 tf concentrados em (−2,025; 3,295/3,696/4,097/4,498) nas permanentes) e aberto na janela real do desenho da
grelha. Rodar com janela real (xvfb-run, QT_QPA_PLATFORM=xcb)."""
import os
import sys
from types import SimpleNamespace as NS


def _snap():
    from estructo.analitico import contrato as ct
    from estructo.analitico import desenho_grelha as dg
    nos, barras = {}, []

    def no(x, y):
        k = f"{x:.4f},{y:.4f}"
        nos.setdefault(k, NS(id=k, x=x, y=y))
        return k

    def barra(i, a, b, tipo, sec, larg=None):
        barras.append(ct.BarraAnalitica(i, tipo, no(*a), no(*b), (0, 0, 1), sec, "C30", "eb", (False,) * 6,
                                        (False,) * 6, None, None, None, None, (("grelha", (1, 1, 1, 1 / 6)),), "", (),
                                        largura_tributaria=larg))
    viga = ct.SecaoAnalitica("V", "Retangular", 0.05, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.14), ("h", 0.35)))
    laje = ct.SecaoAnalitica("L", "Retangular", 0.035, 1e-4, 1e-4, 0, 0, 1e-4, False, (("b", 0.35), ("h", 0.1)))
    barra("v3", (-7.395, 5.375), (-6.175, 5.375), "grelha_viga", "V")
    for x in (-7.35, -7.0, -6.65):
        barra(f"l{x}", (x, 5.385), (x, 8.0), "grelha_laje", "L", 0.35)
    barra("lh", (-7.595, 5.6), (-6.185, 5.6), "grelha_laje", "L", 0.35)
    for x in (-2.45, -2.1, -1.75, -1.4):
        barra(f"m{x}", (x, 3.235), (x, 5.365), "grelha_laje", "L", 0.35)
    for y in (3.5, 3.85, 4.2, 4.55, 4.9):
        barra(f"h{y}", (-3.015, y), (-0.085, y), "grelha_laje", "L", 0.35)
    TF = dg.TF
    o = (ct.OrigemAnalitica("parede", 0, "carga", None, 1, 1, "cargas_lancadas"),)
    cargas = [NS(caso="PP", barra_id="v3", q=(0, 0, -0.175 * TF), trecho=None, origem=()),
              NS(caso="PERM", barra_id="v3", q=(0, 0, -0.85 * TF), trecho=(0.15, 1.22), origem=o)]
    fz = -0.284 * TF
    conc = [ct.CargaConcentrada(f"c{y}", "PERM", "m-2.1", y - 3.235, (0, 0, fz), (0.0, -0.075 * fz, 0.0), ())
            for y in (3.295, 3.696, 4.097, 4.498)]
    return NS(nos=list(nos.values()), secoes=[viga, laje], barras=barras, casos=[NS(id="PP"), NS(id="PERM")],
              cargas=cargas, cargas_concentradas=conc, vinculos=[])


if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from estructo.analitico import desenho_grelha as dg
    from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    try:
        aplicar_tema(app)
    except TypeError:
        pass
    snap = _snap()
    dg.desenho_do_pavimento = lambda *_a, **_k: dg.montar(snap)
    j = JanelaDesenhoGrelha(None, NS(pavimentos=[]), "", "Modelo-padrão › Tipo (cargas do FOR0003M.GRE)")
    j.resize(1600, 900)
    j.show()
    from PySide6.QtGui import QCursor
    QCursor.setPos(1900, 1070)                    # o ponteiro fora do desenho (sem o realce de passar por cima)
    for _ in range(20):
        app.processEvents()
    for nome, caixa in {"GR3-estructo-carga-trecho": (-7.65, 5.2, -6.1, 5.75),
                        "GR3-estructo-carga-concentrada": (-2.6, 3.15, -1.3, 4.65)}.items():
        j.vista.enquadrar(margem=0.0, caixa=caixa)
        for _ in range(10):
            app.processEvents()
        j.grab().save(os.path.join(saida, nome + ".png"))
        vp = j.vista.canvas.viewport().rect()
        (xa, ya), (xb, yb) = j.vista._modelo_no_pixel(0, vp.height()), j.vista._modelo_no_pixel(vp.width(), 0)
        print(nome, "visível", round(xa, 4), round(ya, 4), round(xb, 4), round(yb, 4), vp.width(), vp.height())
    dg.gravar_dxf(j.desenho, os.path.join(saida, "GR3-estructo.dxf"))
    print("ok", saida)
