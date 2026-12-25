"""Capturas da MET.28b, a escala do detalhe metálico (galpão sintético): a folha antes e depois da troca, o mesmo detalhe em três escalas e a caixa
de escala do editor: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28b.py <pasta>."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: Path) -> None:
    from capturar_met21b import galpao
    from capturar_pre11d import png
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import metalica_escala as ms
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    p, e = galpao()
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    doc = {d.nome: d for d in e.documentos}

    def pdf(folha, nome: str, dpi: int = 110) -> None:
        saida_folha.exportar_pdf(p, e, folha, tmp / "f.pdf", p.criterios_pranchas)
        png(tmp / "f.pdf", pasta / f"MET28b-{nome}.png", dpi)

    # o mesmo detalhe em três escalas, numa folha só
    lado = em.Folha("Escalas", em.CONTEUDO_METALICA, "A1", "")
    e.folhas.append(lado)
    postos = []
    for nome, escalas in (("Detalhe 01", (5, 10, 20)), ("Base 01", (10, 20))):
        x, y = 40.0, 430.0 if nome == "Detalhe 01" else 240.0
        for n in escalas:
            novo = ms.na_escala(e, p.criterios, doc[nome], n)
            novo.nome = f"{nome} 1:{n}"
            e.documentos.append(novo)
            v = fl.VistaFolha(folha_id=lado.id, documento_id=novo.id, nome=novo.nome, escala=n, posicao=(0.0, 0.0))
            c = fl.caixa_no_papel(v, novo)
            v.posicao = (x - c[0], y - c[1])
            x += c[2] - c[0] + 20.0
            e.vistas_folha.append(v)
            postos.append((v, novo))
    pdf(lado, "escalas", 90)
    for v, novo in postos:
        e.vistas_folha.remove(v)
        e.documentos.remove(novo)
    e.folhas.remove(lado)

    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    folha = next(f for f in e.folhas for v in e.vistas_folha if v.folha_id == f.id and v.documento_id == doc["Detalhe 01"].id)
    pdf(folha, "folha-antes")
    cm.aplicar(e, ms.trocar(e, p.criterios, doc["Detalhe 01"].id, 5, p.criterios_pranchas))
    pdf(folha, "folha-depois")

    d = next(x for x in e.documentos if x.nome == "Detalhe 02")
    j = JanelaDocumentoProjeto(d, None, projeto=p, edificio=e)
    j.refazer_na_escala = lambda x, n: ms.na_escala(e, p.criterios, x, n)
    j.resize(1500, 900)
    j.show()
    for n in (10, 5):
        if n != 10:
            j.trocar_escala(n)
        QTest.qWait(1200)
        app.primaryScreen().grabWindow(j.winId()).save(str(pasta / f"MET28b-editor-{n}.png"))
    j.vista.desfazer()
    j.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
