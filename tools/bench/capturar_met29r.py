"""MET.29r: a folha dos conjuntos do montante da escada marinheiro, com o símbolo da solda dos degraus e dos braços:
QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met29r.py <pasta de saída>"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from tests.test_escada_marinheiro_as10 import _escada, _galpao
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = _galpao(2)
    c = _escada(e)
    p.criterios_pranchas.arranjo_metalicas = {"met_conjuntos": ["individual", "A2"]}
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    r = gf.gerar(e, {gf.METALICAS}, None, p.criterios_pranchas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    montante = next(b.nome for b in e.barras_metalicas if b.id == c.barras["ME"])
    nomes = {d.id: d.nome for d in e.documentos}
    for k, f in enumerate(e.folhas):
        quais = [nomes[v.documento_id] for v in e.vistas_folha if v.folha_id == f.id]
        print(k, f.formato, quais[:6], montante)
        if f.formato == "A2":
            saida_folha.exportar_pdf(p, e, f, saida / "f.pdf", p.criterios_pranchas)
            png(saida / "f.pdf", saida / f"met29r-{k}.png", 110)
    (saida / "f.pdf").unlink(missing_ok=True)


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    main(sys.argv[1])
