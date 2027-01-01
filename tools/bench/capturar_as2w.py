"""Capturas da AS.2w (marca própria do perfil dos conjuntos soldados): python tools/bench/capturar_as2w.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem.

O galpão de `capturar_met25`, com as folhas do conjunto e do perfil e as janelas «Peças e conjuntos» e «Exportar CNC»."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def folhas(saida: Path, p, e, h, nomes) -> None:
    from capturar_pre11d import png

    from estructo.desenho import folha as fl
    from estructo.desenho import saida_folha
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for nome in nomes:
        doc = next(d for d in e.documentos if d.nome == nome)
        f = fl.folha_nova_para(e, doc.id)
        e.folhas.append(f)
        h.executar(fl.inserir_vista(e, f.id, doc.id))
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        png(tmp, saida / f"AS2w-{nome.replace(' ', '-')}.png", 220)


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_met25 import montar

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import etapas_detalhamento as etapas
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, h, _v = montar()

    def gravar(w, nome: str) -> None:
        w.show()
        for _ in range(4):
            app.processEvents()
        w.grab().save(str(saida / f"{nome}.png"))
    j = JanelaPecasEConjuntos(p, e, lambda d: (h.executar(d), True)[1], marcas=True)
    j.resize(1180, 600)
    j.marcas.numerar()
    gravar(j, "AS2w-numerar")
    c = JanelaExportarCNC(p, e, "")
    c.resize(1180, 640)
    gravar(c, "AS2w-cnc")
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.criar(e, md.peca_simples(e, p.criterios, "PL3")))
    folhas(saida, p, e, h, ("PL3", "Perfil PF2"))


if __name__ == "__main__":
    main(sys.argv[1])
