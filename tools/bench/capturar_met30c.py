"""Capturas da MET.30c (tags e solda no editor das peças metálicas): python tools/bench/capturar_met30c.py <pasta>."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def capturar(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import cotas_metalica as cm
    from estructo.desenho import ferramentas_metalica as fm
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.folha.editor_metalica import DADOS_DA_PECA, FERRAMENTAS
    from estructo_ui.janelas.desenho_metalica import JanelaTexto
    from estructo_ui.ribbon import Ribbon
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e, _h, _v = montar()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}

    def gravar(w, nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        w.grab().save(os.path.join(pasta, f"met30c-{nome}.png"))

    def abrir(nome: str):
        w = janela_do_documento(docs[nome], projeto=p, edificio=e)
        w.showNormal()
        w.resize(1760, 1000)
        w.findChild(Ribbon).setCurrentIndex(1)
        for _ in range(8):
            app.processEvents()
        return w

    def fazer(w, botao: str, *pontos, **opcoes) -> str:
        antes = {o.id for o in w.vista.doc.objetos}
        assert w.vista.iniciar_ferramenta(FERRAMENTAS[botao], **opcoes), botao
        for q in pontos:
            w.vista.clicar_ponto(q)
        w.vista.ativar_selecionar()
        return next((o.id for o in w.vista.doc.objetos if o.id not in antes), "")

    # 1. o pilar: tags de cada tipo, a da folha arrastada, uma linha dobrada, uma solda com duas setas, o cordão e o filete em corte
    w = abrir("PL3")
    doc = w.vista.doc
    m = next(v["caixa"] for v in doc.aplicacao["projecoes"] if v["nome"] == "mesa 0")
    c = max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == "CH1" and m[0] - 1e-6 <= x["caixa"][0] and x["caixa"][2] <= m[2] + 1e-6),
            key=lambda q: q[2] - q[0])
    b = max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == "B1" and m[1] - 0.1 <= x["caixa"][1] <= m[1] + 0.1), key=lambda q: -q[0])
    direita, alto = c[2] + 0.09, c[3]
    da_folha = next(o.id for o in doc.objetos if o.conjunto.startswith(cm.MARCA) and o.anotacao is not None and o.anotacao.texto == "CH1"
                    and fm.marca_editavel(doc, o.id) and c[0] <= fm.pontos_da_chamada(doc, o.id)[0][0] <= c[2])
    w.vista.executar(fm.mover_da_chamada(doc, da_folha, 1, (direita, fm.pontos_da_chamada(doc, da_folha)[0][1] + 0.03)))
    fazer(w, "tag_espessura", (c[2] - 0.02, c[3] - 0.03), (direita, alto + 0.09))
    fazer(w, "tag_dimensao", (c[2] - 0.03, c[3] - 0.07), (direita, alto + 0.02))
    nota = fazer(w, "nota_associativa", (b[2] - 0.05, (b[1] + b[3]) / 2), (direita + 0.12, b[1] - 0.1), texto="<marca>  <dimensao>\n<aco>", moldura="Retangular")
    k = len(fm.chamada_de(doc, nota)[0].anotacao.pontos)
    w.vista.executar(fm.mover_da_chamada(doc, nota, k, (b[2] - 0.05, b[1] - 0.1)))
    s = fazer(w, "solda_contorno", (c[2], c[1] + 0.05), (direita, c[1] - 0.03), tamanho="5")
    w.vista.executar(fm.com_a_seta(doc, s, (c[2], c[1] + 0.14)))
    fazer(w, "solda_cordao", (c[0], c[1]), (c[2], c[1]), ((c[0] + c[2]) / 2, c[1] - 0.05))
    fazer(w, "solda_cordao", (c[0], c[1]), (c[0], c[3]), (c[0] - 0.05, c[1]))
    w.vista.selecionar([nota])
    w.vista.enquadrar(caixa=(m[0] - 0.25, m[1] - 0.3, m[2] + 0.5, c[3] + 0.25))
    gravar(w, "1-tags-e-solda-no-pilar")
    # 2. a janela da nota com os dados da peça
    j = JanelaTexto("Nota com dados da peça", "<marca>  <dimensao>\n<aco>", "Retangular", 2.0, DADOS_DA_PECA)
    j.show()
    gravar(j, "2-nota-com-dados")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(sys.argv[1])
