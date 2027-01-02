"""AS.2z: as folhas que o «Gerar detalhamento» monta para um galpão modelado no programa, num PDF só.

Uso: python tools/bench/capturar_as2z.py <saida.pdf> [galpao], com galpao = met21b (padrão, com mezanino) ou as9a (terças, longarinas e telhas)."""
from __future__ import annotations

import importlib
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]


def main(saida: str, galpao: str = "met21b") -> None:
    import pypdfium2 as pdfium

    from estructo.desenho import etapas_detalhamento as etapas
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    p, e = importlib.import_module(f"capturar_{galpao}").galpao()[:2]
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    junto = pdfium.PdfDocument.new()
    with tempfile.TemporaryDirectory() as pasta:
        for k, f in enumerate(e.folhas):
            arquivo = Path(pasta) / f"{k:03d}.pdf"
            saida_folha.exportar_pdf(p, e, f, arquivo, p.criterios_pranchas)
            junto.import_pages(pdfium.PdfDocument(arquivo.read_bytes()))
    junto.save(saida)
    print(len(e.folhas), "folhas em", saida)


if __name__ == "__main__":
    main(*sys.argv[1:])
