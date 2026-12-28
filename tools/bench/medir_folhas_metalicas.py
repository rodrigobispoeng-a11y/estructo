"""MT.1: gerar o detalhamento, montar as folhas e exportar as da estrutura metálica, sem tela.

QT_QPA_PLATFORM=offscreen python tools/bench/medir_folhas_metalicas.py [raiz do repositório] [projeto.pkl] ; PERFIL=<pasta> guarda o perfil de cada etapa.
Sem projeto, o galpão com tesouras da MET.20d. Meta: 0,3 s por folha."""
from __future__ import annotations

import cProfile
import os
import pickle
import sys
import tempfile
import time

if __name__ == "__main__":
    raiz = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [raiz]
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])                    # as fontes
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    if len(sys.argv) > 2:
        with open(sys.argv[2], "rb") as arq:
            p = pickle.load(arq)
        e = p.edificios[0]
    else:
        from tests.test_macros_metalicas_met20d import _completo
        p, e, *_ = _completo()
    pasta = os.environ.get("PERFIL")

    def etapa(nome, fazer):
        perfil = cProfile.Profile() if pasta else None
        t = time.perf_counter()
        r = perfil.runcall(fazer) if perfil else fazer()
        print(f"{nome:44s} {time.perf_counter() - t:8.2f} s", flush=True)
        if perfil:
            os.makedirs(pasta, exist_ok=True)
            perfil.dump_stats(os.path.join(pasta, nome.split(",")[0].replace(" ", "_") + ".prof"))
        return r
    print(f"{len(e.pilares)} pilares, {len(e.barras_metalicas)} barras, {len(e.ligacoes_metalicas)} ligações")
    r = etapa("detalhar", lambda: ed.estrutura_metalica(p, e))
    cm.aplicar(e, r.diferenca)
    etapa("detalhar de novo, sem mudança", lambda: ed.estrutura_metalica(p, e))
    g = etapa("montar as folhas", lambda: gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas))
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    nome = os.path.join(tempfile.mkdtemp(), "f.")
    for tipo, exportar in (("pdf", saida_folha.exportar_pdf), ("dxf", getattr(saida_folha, "exportar_dxf", None))):
        if exportar is not None:
            etapa(f"exportar {tipo}, {len(e.folhas)} folhas", lambda: [exportar(p, e, f, nome + tipo, p.criterios_pranchas) for f in e.folhas])
    documentos = getattr(e, "documentos", ())
    print(f"{len(documentos)} desenhos", flush=True)
