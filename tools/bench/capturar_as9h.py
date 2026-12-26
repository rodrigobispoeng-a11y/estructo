"""AS.9h: as folhas da laje de steel deck com pinos na viga ao longo das chapas: uma área só, 20 cm além das vigas de borda.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as9h.py <pasta de saída>"""
import os
import sys


def piso(perfil: str = "W 610 × 101,0"):
    """Mezanino de 12 × 15 m: vigas principais biapoiadas a cada 5 m, ao longo das chapas, e secundárias articuladas a cada 3 m."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    from tests.test_viga_mista_as9g import ARTICULADA
    p, e = _galpao()
    vigas = e.pavimentos[-1].vigas
    for y in (0.0, 5.0, 10.0, 15.0):
        vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil=perfil,
                             articulacoes=[{**a, "s": 0.0 if a["lado"] == "inicio" else 12.0} for a in ARTICULADA]))
    for y in (0.0, 5.0, 10.0):
        for x in (3.0, 6.0, 9.0):
            vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(x, y), (x, y + 5.0)], perfil="W 310 × 28,3", articulacoes=[dict(a) for a in ARTICULADA]))
    _por(e, cj.AREA, [(-0.2, -0.2, H), (12.2, -0.2, H), (12.2, 15.2, H), (-0.2, 15.2, H)], normal=(0.0, 0.0, 1.0), espessura="0,95 mm",
         sentido=cj.HORIZONTAL_DA_VISTA, viga_mista=True)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    app = QApplication([])
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = piso()
    for d in md.documentos(ed, projeto.criterios)[0]:
        if "steel deck" in d.nome or d.nome == "Vigas mistas":
            nome = os.path.join(saida, f"AS.9h-{d.nome.replace(' ', '-')}.pdf")
            saida_folha.exportar_pdf_documento(d, nome)
            print(nome)
