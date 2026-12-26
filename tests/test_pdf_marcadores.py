"""R.7b (05/12/2026): marcadores no PDF do relatório completo. Oráculo: um PDF de 5 folhas feito à mão com o reportlab
(cada folha com o próprio número escrito) e a árvore de marcadores escrita aqui."""
from __future__ import annotations

from estructo.pdf_marcadores import Marcador, gravar_marcadores, ler_marcadores


def _pdf(caminho, folhas: int):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(caminho))
    for k in range(1, folhas + 1):
        c.drawString(100, 700, f"folha {k}")
        c.showPage()
    c.save()


def test_arvore_e_folhas(tmp_path):
    caminho = tmp_path / "r.pdf"
    _pdf(caminho, 5)
    feitos = gravar_marcadores(str(caminho), [
        Marcador("Capa", 1), Marcador("1 Pilares", 2), Marcador("1.1 Pilar P1 — ATENDE", 3, 2),
        Marcador("1.1.1 Lance 1", 4, 3), Marcador("1.2 Pilar P2", 4, 2), Marcador("2 Vigas", 5),
        Marcador("fora do PDF", 9)])
    assert feitos == 6
    assert ler_marcadores(str(caminho)) == [
        (1, "Capa", 1), (1, "1 Pilares", 2), (2, "1.1 Pilar P1 — ATENDE", 3), (3, "1.1.1 Lance 1", 4),
        (2, "1.2 Pilar P2", 4), (1, "2 Vigas", 5)]
    from pypdf import PdfReader
    r = PdfReader(str(caminho))
    assert len(r.pages) == 5 and r.page_mode == "/UseOutlines"
    assert "folha 3" in r.pages[2].extract_text()           # as folhas seguem na mesma ordem


def test_nivel_sem_pai_entra_sob_o_anterior(tmp_path):
    caminho = tmp_path / "r.pdf"
    _pdf(caminho, 2)
    gravar_marcadores(str(caminho), [Marcador("1 A", 1), Marcador("1.1.1 lance", 2, 3)])
    assert ler_marcadores(str(caminho)) == [(1, "1 A", 1), (2, "1.1.1 lance", 2)]
