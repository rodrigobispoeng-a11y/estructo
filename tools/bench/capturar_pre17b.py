"""PRE.17b: capturas das plantas de montagem dos painéis π e das vigotas por etapa, num prédio de quatro pisos e duas regiões.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre17b.py <pasta> (precisa do pdftoppm)
"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import XS, YS, montar, png


def edificio(com_vigotas: bool):
    """O piso da PRE.23a em quatro repetições; a região B, o vão da direita, vai uma etapa atrás."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo import enchimentos as en
    from estructo.modelo import etapas_montagem as em
    p, e, _h = montar()
    piso = e.pavimentos[1]
    piso.nome, piso.tipo, piso.repeticoes = "Tipo", "Tipo", 4
    for k, y in enumerate(reversed(YS)):                                  # a viga de cada eixo, um vão por peça
        v = next(v for v in piso.vigas if v.nome == f"V{k + 1}")
        v.pontos = [(XS[0], y), (XS[1], y)]
        piso.vigas.append(el.Viga(f"V{k + 7}", b=v.b, h=v.h, pontos=[(XS[1], y), (XS[2], y)], capa_h=v.capa_h, capa_b=v.capa_b, capa_alma_h=v.capa_alma_h,
                                  capa_alma_b=v.capa_alma_b))
    if com_vigotas:
        item = en.item_proprio("H12/30/100", "EPS", "Treliçada", 0.12, 1.00, 1.00, 0.30, 0.30, 0.0, 0.42)
        cm.Historico(p).executar(en.distribuir_nas_lajes(e, [x.id for x in piso.lajes], item, 0.05, 0.0, en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    e.pre_moldado.regioes = [em.RegiaoMontagem("Bloco A", "A"), em.RegiaoMontagem("Bloco B", "B")]
    for x, _t, _pav in em.elementos(e):
        xs = [x.x] if isinstance(x, el.Pilar) else [q[0] for q in getattr(x, "pontos", None) or x.contorno]
        x.regiao = "B" if max(xs) > XS[1] + 0.1 else "A"
    e.pre_moldado.etapas = [em.EtapaMontagem(f"Etapa {k + 1}", f"e{k}", montada={"A": a, "B": b}, solidarizada={"A": max(a - 2, 0), "B": max(b - 2, 0)})
                            for k, (a, b) in enumerate(((2, 0), (4, 2), (4, 4)))]
    return p, e


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import painel_pi_montagem_desenho as ppm
    from estructo.aplicacoes import vigota_montagem_desenho as vmd
    from estructo.desenho import saida_folha
    from estructo.lajes import processamento as lpr
    _app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    _p, e = edificio(False)
    docs = [("paineis", d) for d in ppm.documentos(e)]
    p, e = edificio(True)
    piso = e.pavimentos[1]
    docs += [("vigotas", d) for d in vmd.documentos(e, piso, list(lpr.processar_pavimento(p, e, piso.id).lajes.values()), 50)]
    for k, (qual, doc) in enumerate(docs, 1):
        print(k, doc.nome, f"1:{doc.escala}", {c: v for c, v in doc.aplicacao.items() if c not in ("lajes", "objetos")})
        saida_folha.exportar_pdf_documento(doc, pdf)
        png(pdf, pasta / f"pre17b-{qual}-{k}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
