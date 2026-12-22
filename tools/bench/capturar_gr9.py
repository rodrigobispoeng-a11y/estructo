"""GR.9: captura do desenho da grelha do Estructo com a laje de rampa nos níveis da laje inclinada (84/85/86), numa
obra importada do TQS (pasta do edifício) ou num .estr.

capturar_gr9.py <pasta do TQS ou .estr> <planta> <pasta de saída> [xmin ymin xmax ymax]
(janela real: xvfb-run, QT_QPA_PLATFORM=xcb; sem caixa, a envolvente das lajes de rampa com 2 m de folga)

Grava a janela inteira, o recorte da rampa e o DXF; imprime as lajes de rampa e as linhas por nível."""
import collections
import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    origem, planta, saida = sys.argv[1], sys.argv[2], sys.argv[3]
    caixa = tuple(map(float, sys.argv[4:8])) if len(sys.argv) >= 8 else None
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
    if origem.lower().endswith(".estr"):
        from estructo.modelo import arquivo
        proj = arquivo.abrir(origem)
        ed = proj.edificios[0]
    else:
        from estructo.modelo import Obra, Projeto
        from estructo.tqs import edificio_pasta as ep
        lido = ep.ler_pasta(origem)
        ed, _av = ep.importar(lido, 25.0, semente_ids="GR.9", fck_vigas_por_planta=True)
        proj = Projeto(obra=Obra("GR.9"), edificios=[ed], criterios=ep.criterios_do_tqs(lido, ed))
    pav = next(p for p in ed.pavimentos if p.nome.lower().replace(" ", "") == planta.lower().replace(" ", "")
               or p.nome.lower().startswith(planta.lower()))
    rampas = dg.lajes_inclinadas(ed, pav.id)
    nomes = {la.id: la.nome for la in pav.lajes}
    print("lajes de rampa:", sorted(nomes[i] for i in rampas))
    j = JanelaDesenhoGrelha(proj, ed, pav.id, f"{ed.nome} › {pav.nome}")
    j.resize(1600, 1100)
    j.show()
    from PySide6.QtGui import QCursor
    QCursor.setPos(4000, 3000)                    # o ponteiro fora do desenho
    for _ in range(20):
        app.processEvents()
    if caixa is None:
        pts = [q for ln in j.desenho.linhas if ln.nivel in dg.NIVEIS_INCLINADA for q in (ln.a, ln.b)]
        if pts:
            caixa = (min(p[0] for p in pts) - 2, min(p[1] for p in pts) - 2,
                     max(p[0] for p in pts) + 2, max(p[1] for p in pts) + 2)
    for nome, cx in {"GR9-estructo-rampa": caixa, "GR9-estructo-inteira": None}.items():
        if cx is None:
            j.vista.enquadrar()
        else:
            j.vista.enquadrar(margem=0.0, caixa=cx)
        for _ in range(10):
            app.processEvents()
        j.grab().save(os.path.join(saida, nome + ".png"))
        print(nome, "caixa", cx)
    print("linhas por nível:", dict(sorted(collections.Counter(ln.nivel for ln in j.desenho.linhas).items())))
    dg.gravar_dxf(j.desenho, os.path.join(saida, "GR9-estructo.dxf"))
    print("ok", saida)
