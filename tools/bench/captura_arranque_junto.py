"""Prumadas do pilar com o arranque junto ao 1º lance e a seção que muda acima, uma ao lado da outra num PNG.

captura_arranque_junto.py <raiz do repo> <saida.png>   (com a raiz de outra versão, compara antes e depois)"""
import sys

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration, HatchPolicy
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    from estructo.aplicacoes import pilar_detalhe as pdt
    from estructo.desenho import dxf_documento
    from estructo.pilares import armacao as ar

    def la(nivel, z0, z1, b, h, arranjo, origem=(0.0, 0.0)):
        n = 2 * arranjo[0] + 2 * (arranjo[1] - 2)
        return ar.LanceArmacao(nivel, z0, z1, b, h, n, 12.5, 5.0, 0.12, arranjo=arranjo, origem=origem)
    casos = [("P1 GIRADO", [la("TER", 0, 1.8, .2, .6, (2, 4)), la("SUP", 1.8, 4.8, .6, .2, (4, 2), (-.2, .2))]),
             ("P2 MENOS BARRAS", [la("TER", 0, 1.8, .2, .4, (2, 4)), la("SUP", 1.8, 4.8, .2, .4, (2, 3))]),
             ("P3 RECUA 5 CM", [la("TER", 0, 1.8, .45, .2, (4, 2)), la("SUP", 1.8, 4.8, .45, .15, (4, 2), (0, .05))])]
    fig, eixos = plt.subplots(1, len(casos), figsize=(8 * len(casos), 11))
    for ax, (nome, lances) in zip(eixos, casos, strict=True):
        arm = ar.armar_pilar(lances, fck=30.0, cobrimento=0.03, prolongamento_topo=0.35, embutimento_arranque=0.5,
                             arranque_junto=True, traspasse_escritorio=True, fim_no_topo=True,
                             estribos_traspasse=ar.TRASPASSE_CONSTANTE, variacao_secao=ar.VARIACAO_SEGUEM)
        (doc, *_resto) = pdt.documentos(nome, lances, arm, nivel_base="FUND", cobrimento=0.03,
                                        embutimento_arranque=0.5)
        r = dxf_documento.exportar(doc)
        dxf = r[0] if isinstance(r, tuple) else r
        cfg = Configuration(color_policy=ColorPolicy.BLACK, background_policy=BackgroundPolicy.WHITE,
                            hatch_policy=HatchPolicy.IGNORE)
        Frontend(RenderContext(dxf), MatplotlibBackend(ax), config=cfg).draw_layout(dxf.modelspace())
    fig.set_size_inches(8 * len(casos), 11)
    fig.subplots_adjust(0.01, 0.01, 0.99, 0.99, 0.02)
    fig.savefig(saida, dpi=110, facecolor="white")
