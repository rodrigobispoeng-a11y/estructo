"""Relatório de compatibilização do edifício em PDF (G.11, ANO-03/ANO-04; thread «Visualizador 3D», pedido do Eng.
Rodrigo de 27/11/2026: as capturas por disciplina e as anotações entram no relatório AUTOMATICAMENTE). Sem Qt;
reportlab (BSD).

Nada é escolhido à mão: o relatório lê todas as anotações de compatibilização do edifício (as internas só com
`incluir_internas`), agrupa por disciplina na ordem de `DISCIPLINAS` e, em cada uma, põe as abertas primeiro. Cada
anotação sai com título, ficha (categoria, situação, autor, data, elemento, origem), descrição, a captura da vista
com as marcações e a lista dos textos marcados. Usa o padrão editorial do memorial (`memorial_pdf`: A4 retrato,
monocromático, cabeçalho e rodapé em todas as folhas).
"""
from __future__ import annotations

import datetime
import os

from estructo.desenho import memorial_pdf as mp
from estructo.modelo.anotacoes import (DESCRICAO_DISCIPLINA, DISCIPLINAS, STATUS_ANOTACAO, STATUS_ABERTOS,
                                       contagem_por_status, da_area)

INTERNAS = "Anotações internas"


def titulo_area(disciplina: str) -> str:
    return INTERNAS if not disciplina else f"{disciplina} ({DESCRICAO_DISCIPLINA[disciplina]})"


def areas(edificio, disciplinas=None, incluir_internas: bool = False) -> list[tuple[str, list]]:
    """As áreas do relatório com as anotações de cada uma: (disciplina, anotações), só as que têm anotação, na ordem
    de DISCIPLINAS (as internas por último); dentro da área, as abertas (pendente, em análise) antes, depois as
    outras, cada grupo na ordem em que foram criadas."""
    escolhidas = [d for d in DISCIPLINAS if disciplinas is None or d in disciplinas]
    if incluir_internas:
        escolhidas.append("")
    saida = []
    for d in escolhidas:
        lista = da_area(edificio.anotacoes, d)
        if lista:
            saida.append((d, [a for a in lista if a.status in STATUS_ABERTOS]
                          + [a for a in lista if a.status not in STATUS_ABERTOS]))
    return saida


def resumo(edificio, disciplinas=None, incluir_internas: bool = False) -> tuple[list[str], list[list], list]:
    """Tabela da síntese: uma linha por área com a contagem por situação e o total."""
    colunas = ["Área", *STATUS_ANOTACAO, "Total"]
    linhas, totais = [], [0] * (len(STATUS_ANOTACAO) + 1)
    for d, lista in areas(edificio, disciplinas, incluir_internas):
        c = contagem_por_status(lista)
        valores = [c[s] for s in STATUS_ANOTACAO] + [len(lista)]
        totais = [t + v for t, v in zip(totais, valores)]
        linhas.append([titulo_area(d), *valores])
    return colunas, linhas, ["Total", *totais]


def textos_marcados(anotacao) -> list[str]:
    return [m.texto for m in anotacao.marcacoes if m.tipo == "Texto" and m.texto.strip()]


def _imagem(caminho: str, largura_max: float, altura_max: float):
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image
    try:
        w, h = ImageReader(caminho).getSize()
    except Exception:      # noqa: BLE001 (arquivo ausente ou ilegível: a ficha diz que a captura não foi achada)
        return None
    escala = min(largura_max / w, altura_max / h, 1.0)
    return Image(caminho, w * escala, h * escala)


def gerar_pdf(projeto, edificio, caminho, disciplinas=None, incluir_internas: bool = False, codigo: str = "",
              revisao: int = 0, data: str | None = None, pasta_base: str | None = None) -> int:
    """Grava o relatório e devolve o número de anotações nele. Capturas com caminho relativo são procuradas em
    `pasta_base` (a pasta do projeto)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate

    est = mp._estilos()
    data = data or datetime.date.today().strftime("%d/%m/%Y")
    obra = getattr(getattr(projeto, "obra", None), "nome", "") or ""
    e, d, s, i = (v * mp.MM for v in mp.MARGENS)
    largura = A4[0] - e - d
    cabecalho = f"ESTRUTURAS | RELATÓRIO DE COMPATIBILIZAÇÃO | {edificio.nome}"
    rodape = f"{codigo or 'COMPAT'} · Rev. {revisao:02d} · {data}"
    grupos = areas(edificio, disciplinas, incluir_internas)
    n = sum(len(lista) for _d, lista in grupos)

    def montar() -> list:
        return _historia(edificio, grupos, est, largura, obra, data, n, disciplinas, incluir_internas, pasta_base)

    class _Doc(SimpleDocTemplate):
        pass
    total_paginas = "?"
    for passo in (1, 2):                      # 1º passo conta as folhas para o «X / Y» do rodapé
        doc = _Doc(str(caminho), pagesize=A4, leftMargin=e, rightMargin=d, topMargin=s, bottomMargin=i,
                   title=f"Relatório de compatibilização — {edificio.nome}", author=", ".join(
                       getattr(getattr(projeto, "obra", None), "autores", []) or []))
        doc.total_paginas = total_paginas
        pagina = mp._pagina(cabecalho, rodape)
        doc.build(montar(), onFirstPage=pagina, onLaterPages=pagina)
        total_paginas = doc.page
    return n


def _historia(edificio, grupos, est, largura, obra, data, n, disciplinas, incluir_internas, pasta_base) -> list:
    from reportlab.platypus import KeepTogether, PageBreak, Paragraph, Spacer
    historia = [Paragraph(mp._e("Relatório de compatibilização"), est["capa"]), Spacer(1, 10),
                Paragraph(mp._e(f"{obra} — {edificio.nome}" if obra else edificio.nome), est["h2"]),
                Paragraph(mp._e(f"Emitido em {data}. {n} anotação(ões) em {len(grupos)} área(s)."), est["corpo"]),
                Spacer(1, 12), Paragraph("1. Síntese por disciplina", est["h1"])]
    if grupos:
        colunas, linhas, total = resumo(edificio, disciplinas, incluir_internas)
        historia.append(mp._tabela(colunas, linhas, est, total=total))
    else:
        historia.append(Paragraph("Nenhuma anotação de compatibilização registrada.", est["corpo"]))
    for k, (disc, lista) in enumerate(grupos, start=2):
        historia += [PageBreak(), Paragraph(mp._e(f"{k}. {titulo_area(disc)}"), est["h1"])]
        for j, a in enumerate(lista, start=1):
            bloco = [Paragraph(mp._e(f"{k}.{j} {a.titulo}"), est["h2"]),
                     mp._tabela(["Dado", "Valor"],
                                [["Categoria", a.categoria], ["Situação", a.status], ["Autor", a.autor or "não informado"],
                                 ["Data", a.data or "não informada"], ["Elemento", a.elemento or "não informado"],
                                 ["Origem", a.origem]],
                                est, [largura * 0.3, largura * 0.7], esquerda=True), Spacer(1, 6)]
            if a.descricao:
                bloco.append(Paragraph(mp._e(a.descricao), est["corpo"]))
            textos = textos_marcados(a)
            if textos:
                bloco.append(Paragraph(mp._e("Marcado na vista: " + "; ".join(textos) + "."), est["nota"]))
            figura = None
            if a.captura:
                arquivo = a.captura if os.path.isabs(a.captura) or not pasta_base else os.path.join(pasta_base,
                                                                                                    a.captura)
                figura = _imagem(arquivo, largura, 120 * mp.MM)
                if figura is None:
                    bloco.append(Paragraph(mp._e(f"Captura não encontrada: {a.captura}."), est["nota"]))
            if figura is not None:
                bloco += [Spacer(1, 4), figura]
            historia += [KeepTogether(bloco), Spacer(1, 14)]

    return historia
