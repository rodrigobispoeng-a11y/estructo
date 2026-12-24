"""K.9d5: o detalhe que «Gerar detalhamento» faz das escadas em L, em U e helicoidal de um edifício de exemplo, em PNG e DXF.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_k9d5.py <pasta de saída> [L U Helicoidal Laje Direita Impossivel...]"""
import math
import os
import sys


def edificio(caso: str):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    sinal = -1.0 if caso == "Direita" else 1.0               # o edifício refletido, com a escada virando à direita

    def planta(*pontos):
        return [(float(x), sinal * y) for x, y in pontos]
    ed = Edificio("Exemplo", "Residencial", pavimentos=[Pavimento("Térreo", 3.0, 2.88, "Tipo"), Pavimento("Superior", 5.88, 2.88, "Tipo")])
    ter, sup = ed.pavimentos
    eixos = [((0, 0), (15, 0)), ((0, 5), (15, 5)), ((0, 0), (0, 5)), ((5, 0), (5, 5)), ((11, 0), (11, 5)), ((15, 0), (15, 5))]
    for pav in (ter, sup):
        nomes = eixos + ([((0, 3.84), (5, 3.84))] if pav is sup else [])
        pav.vigas += [el.Viga(f"V{k}", b=0.20, h=0.50, pontos=planta(*r)) for k, r in enumerate(nomes, 1)]
    ter.lajes.append(el.Laje("L1", contorno=planta((-3, 0), (15, 0), (15, 5), (-3, 5)), espessura=0.12))
    sup.lajes.append(el.Laje("L2", contorno=planta((0, 3.84), (5, 3.84), (5, 8), (0, 8)), espessura=0.12))

    def apoios(pe, topo):
        if caso == "Laje":
            return [el.ApoioEscada(ter.lajes[0].id, "Laje", "Início"), el.ApoioEscada(sup.lajes[0].id, "Laje", "Fim")]
        return [el.ApoioEscada(ter.vigas[pe].id, "Viga", "Início"), el.ApoioEscada(sup.vigas[topo].id, "Viga", "Fim")]
    comuns = dict(largura=1.20, espelho=0.18, piso=0.28, desnivel_inicio=2.88, desnivel_fim=0.0, giro="Direita" if sinal < 0 else "Esquerda",
                  cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento"),
                          el.CargaAplicada("Variável", 20.0 if caso == "Impossivel" else 3.0, "uso")])
    if caso == "U":
        e = el.Escada("E2", tipo="Em U", pontos=[(5.0, 1.2), (6.0, 1.2)], espessura=0.15, vao_central=0.20, patamar_comprimento=1.2,
                      apoios=apoios(3, 3), **comuns)
    elif caso == "Helicoidal":
        e = el.Escada("E3", tipo="Helicoidal", pontos=[(11.0, 1.0), (12.0, 1.0)], espessura=0.18, raio=16 * 0.28 / math.pi,
                      apoios=apoios(4, 4), **comuns)
    else:
        e = el.Escada("E1", tipo="Em L", pontos=planta((0, 1), (1, 1)), espessura=0.08 if caso == "Impossivel" else 0.15,
                      apoios=apoios(2, 6), **comuns)
    sup.escadas.append(e)
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]), ed


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho import dxf_documento as dx
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    app = QApplication([])
    for caso in sys.argv[2:] or ("L", "U", "Helicoidal", "Laje", "Direita", "Impossivel"):
        docs, avisos = dtl.gerar(*edificio(caso), ("escadas",))
        print(caso, *avisos, sep="\n  ")
        (doc,) = docs
        print("  colisões de textos:", *ct.colisoes(doc))
        alvo = os.path.join(saida, f"K9d5-{caso}")
        dx.exportar(doc, alvo + ".dxf")
        vista = VistaDocumento(doc)                                         # como a tela mostra
        app.processEvents()
        r0 = vista.cena.itemsBoundingRect()
        esc = 1000 / doc.escala * 6                                         # 6 pixels por mm de papel
        img = QImage(int(r0.width() * esc), int(r0.height() * esc), QImage.Format.Format_RGB32)
        img.fill(QColor("#111827"))
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(0, img.height())                                        # y para cima, como no documento
        q.scale(1, -1)
        vista.cena.render(q, QRectF(img.rect()), r0)
        q.end()
        img.save(alvo + ".png")
        vista.close()
