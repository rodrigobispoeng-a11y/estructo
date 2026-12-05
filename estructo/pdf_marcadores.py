"""R.7b (05/12/2026): marcadores (sumário lateral, «outline») no PDF do relatório completo. Sem Qt.

O `QPdfWriter` que pagina o relatório (R.7, `estructo_ui.relatorio_pdf`) não grava marcadores; este módulo os
acrescenta depois, com o pypdf (BSD-3-Clause, puro Python; `docs/inventario/LICENCAS.md`): um marcador por item do
sumário, aninhados pelo nível (capítulo → elemento → lance), apontando a folha onde cada um começa, e o leitor abre
com o painel de marcadores à mostra.
"""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass


@dataclass(frozen=True)
class Marcador:
    titulo: str
    folha: int               # 1 = a primeira folha do PDF
    nivel: int = 1           # 1 = capítulo; 2, 3… = dentro do anterior de nível menor


def gravar_marcadores(caminho: str, marcadores: list[Marcador]) -> int:
    """Grava os marcadores no PDF `caminho` (reescreve o arquivo). Folha fora do PDF fica de fora; um nível sem pai
    (ex.: 3 logo depois de 1) entra sob o último marcador de nível menor. Devolve quantos entraram."""
    from pypdf import PdfReader, PdfWriter
    leitor = PdfReader(caminho)
    escritor = PdfWriter(clone_from=leitor)
    n_folhas = len(escritor.pages)
    pilha: list[tuple[int, object]] = []          # (nível, marcador) dos pais abertos
    feitos = 0
    for m in marcadores:
        if not 1 <= m.folha <= n_folhas:
            continue
        while pilha and pilha[-1][0] >= m.nivel:
            pilha.pop()
        pai = pilha[-1][1] if pilha else None
        item = escritor.add_outline_item(m.titulo, m.folha - 1, parent=pai)
        pilha.append((m.nivel, item))
        feitos += 1
    if feitos:
        escritor.page_mode = "/UseOutlines"
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, temporario = tempfile.mkstemp(suffix=".pdf", dir=pasta)
    try:
        with os.fdopen(fd, "wb") as f:
            escritor.write(f)
        os.replace(temporario, caminho)
    except BaseException:
        if os.path.exists(temporario):
            os.remove(temporario)
        raise
    return feitos


def ler_marcadores(caminho: str) -> list[tuple[int, str, int]]:
    """(nível, título, folha) dos marcadores do PDF, em ordem (para os testes e a conferência)."""
    from pypdf import PdfReader
    leitor = PdfReader(caminho)
    saida = []

    def andar(itens, nivel):
        for it in itens:
            if isinstance(it, list):
                andar(it, nivel + 1)
            else:
                saida.append((nivel, str(it.title), leitor.get_destination_page_number(it) + 1))
    andar(leitor.outline, 1)
    return saida
