"""Capturas da AS.2b (marca à mão, avisos, nomes fixos dos nós): python tools/bench/capturar_as2b.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication, QInputDialog
    app = QApplication.instance() or QApplication([])
    from capturar_met21b import galpao

    from estructo import avisos as av
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.modelo import comandos as cm
    from estructo_ui.central_avisos import PainelCentral
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    h = cm.Historico(p)

    def gravar(w, nome: str) -> None:
        w.show()
        for _ in range(4):
            app.processEvents()
        w.grab().save(str(saida / f"{nome}.png"))
        w.close()

    def gerar(nome: str) -> None:
        j = JanelaGerarDetalhamento(e, metalica=EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas))
        j.marcar({"metalicas"})
        gravar(j, nome)
    gerar("as2b-1-gerar-sem-numerar")
    h.executar(np_.numerar(e, p.criterios))
    h.executar(np_.trocar_marca(e, "Peça", "VG1", "V-10A", p.criterios))
    j = JanelaPecasEConjuntos(p, e, lambda d: False, marcas=True)
    j.resize(1180, 560)
    j.marcas.tabela.selectRow(next(k for k, x in enumerate(j.marcas.linhas) if x.marca == "V-10A"))
    gravar(j, "as2b-2-marca-a-mao")
    dialogo = QInputDialog(windowTitle="Trocar marca", labelText="Nova marca de VG1 (W 310 × 38,7):")
    dialogo.setTextValue("V-10A")
    gravar(dialogo, "as2b-3-trocar")
    h.executar(cm.alterar(e, e.pavimentos[-1].vigas[0].id, perfil="W 310 × 52,0"))
    c = PainelCentral()
    c.resize(1180, 260)
    c.mostrar(av.montar_central(p, e), {x.id: x.nome for x in e.pavimentos})
    gravar(c, "as2b-4-central")
    gerar("as2b-5-gerar-a-rever")


if __name__ == "__main__":
    main(sys.argv[1])
