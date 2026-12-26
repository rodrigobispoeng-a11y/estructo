"""BP.4b: a aba «Telhas e painéis» da Central, com produtos fictícios do escritório, e as janelas da telha, da fôrma e do painel.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3400x2300x24" python tools/bench/capturar_bp4b.py <pasta de saída>"""
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from PySide6.QtWidgets import QApplication

    from estructo.aco import biblioteca as bb
    from estructo.modelo import produtos_fechamento as pr
    from estructo.modelo import produtos_proprios as pp
    from estructo_ui.janelas import central_fechamentos as cf
    from estructo_ui.janelas import central_perfis as cp
    from estructo_ui.tema.qt import aplicar_tema
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(saida / f"bp4b-{nome}.png"))
        print(nome)
    ficticio = "Catálogo fictício, 2026"
    telha = replace(pp.de_fabrica("Trapezoidal 40/980", "Telha 40 do fornecedor X"), fonte=ficticio)
    base = pp.de_fabrica("MF-75", "Fôrma 75 do fornecedor Y")
    forma = pp.completo(replace(base, fonte=ficticio, deck=tuple((*x[:8], 120.0, 0.03, 1.25) for x in base.deck)))
    painel = replace(pp.de_fabrica("Isofachada 1100", "Painel de fachada Z"), fonte=ficticio, util=1.0)
    b = bb.Biblioteca()
    for x in (telha, forma, painel):
        bb.guardar_produto(b, x)
    arquivo = Path(tempfile.mkdtemp()) / bb.NOME_ARQUIVO
    bb.gravar(b, arquivo)
    bb.usar(b)
    central = cp.CentralDePerfis(arquivo)
    central.resize(1360, 640)
    central.abas.setCurrentWidget(central.fechamentos)
    for k, x in enumerate((telha, forma), 1):
        central.fechamentos.grupos.setCurrentRow(list(cf.NOTAS).index(x.linha))
        central.fechamentos.recarregar(x.nome)
        foto(central, f"{k}-central-{'telhas' if x.linha == pr.TELHA else 'steel-deck'}")
    for k, (x, nome) in enumerate(((telha, "telha"), (forma, "steel-deck"), (painel, "painel")), 3):
        foto(cf.JanelaProduto(x, f"Editar {x.nome}", pp.problemas), f"{k}-janela-{nome}")
    sys.stdout.flush()
    os._exit(0)
