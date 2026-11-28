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
from pathlib import Path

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
        def primeira(c, documento, pagina=pagina):
            c.showOutline()                   # o leitor abre com os marcadores (disciplina › item › comentário)
            pagina(c, documento)
        doc.build(montar(), onFirstPage=primeira, onLaterPages=pagina)
        total_paginas = doc.page
    return n


def comentarios(anotacao) -> list[str]:
    """Os comentários do item, na ordem em que aparecem no relatório: a descrição, cada texto marcado na vista e os
    comentários acrescentados depois (com autor e data); o resolvido leva « — resolvido»."""
    from estructo.modelo.anotacoes import comentarios_do_item
    saida = []
    for _chave, texto, resolvido, quem in comentarios_do_item(anotacao):
        saida.append((f"{texto} ({quem})" if quem else texto) + (" — resolvido" if resolvido else ""))
    return saida


def navegacao(grupos) -> list[dict]:
    """Roteiro de navegação do relatório (pedido do Eng. Rodrigo de 27/11/2026: navegar entre disciplinas, itens e
    comentários): um registro por item, com a âncora dele, a da disciplina, as dos comentários e as do item anterior e
    do próximo (None nas pontas), na ordem do relatório."""
    itens = []
    for k, (disc, lista) in enumerate(grupos, start=2):
        for j, a in enumerate(lista, start=1):
            itens.append({"anotacao": a, "numero": f"{k}.{j}", "ancora": f"item-{k}-{j}",
                          "area": f"area-{k}", "disciplina": disc,
                          "comentarios": [f"item-{k}-{j}-c{c}" for c in range(1, len(comentarios(a)) + 1)]})
    for n, item in enumerate(itens):
        item["anterior"] = itens[n - 1]["ancora"] if n > 0 else None
        item["proximo"] = itens[n + 1]["ancora"] if n + 1 < len(itens) else None
    return itens


def _marcador(titulo: str, chave: str, nivel: int):
    """Âncora e entrada nos marcadores laterais do PDF (o leitor mostra a árvore disciplina › item › comentário)."""
    from reportlab.platypus import Flowable

    class Marcador(Flowable):
        width = height = 0

        def wrap(self, *_):
            return 0, 0

        def draw(self):
            self.canv.bookmarkPage(chave)
            self.canv.addOutlineEntry(titulo, chave, level=nivel, closed=nivel >= 1)
    return Marcador()


def _link(texto: str, ancora: str | None) -> str:
    return f'<a href="#{ancora}" color="#1E4E8C">{mp._e(texto)}</a>' if ancora else f'<font color="#999999">{mp._e(texto)}</font>'


def _historia(edificio, grupos, est, largura, obra, data, n, disciplinas, incluir_internas, pasta_base) -> list:
    from reportlab.platypus import KeepTogether, PageBreak, Paragraph, Spacer
    roteiro = navegacao(grupos)
    por_area: dict[str, list] = {}
    for item in roteiro:
        por_area.setdefault(item["area"], []).append(item)
    historia = [_marcador("Capa e síntese", "inicio", 0),
                Paragraph(mp._e("Relatório de compatibilização"), est["capa"]), Spacer(1, 10),
                Paragraph(mp._e(f"{obra} — {edificio.nome}" if obra else edificio.nome), est["h2"]),
                Paragraph(mp._e(f"Emitido em {data}. {n} anotação(ões) em {len(grupos)} área(s)."), est["corpo"]),
                Spacer(1, 12), Paragraph("1. Síntese por disciplina", est["h1"])]
    if grupos:
        colunas, linhas, total = resumo(edificio, disciplinas, incluir_internas)
        historia.append(mp._tabela(colunas, linhas, est, total=total))
        # sumário clicável: disciplina e itens, cada um leva à folha dele
        historia += [Spacer(1, 12), _marcador("Sumário", "sumario", 0), Paragraph("Sumário", est["h1"])]
        for k, (disc, _lista) in enumerate(grupos, start=2):
            historia.append(Paragraph(_link(f"{k}. {titulo_area(disc)}", f"area-{k}"), est["h2"]))
            for item in por_area[f"area-{k}"]:
                a = item["anotacao"]
                historia.append(Paragraph(f"{_link(item['numero'] + ' ' + a.titulo, item['ancora'])} "
                                          f"<font color='#444444'>({mp._e(a.status.lower())}, "
                                          f"{len(item['comentarios'])} comentário(s))</font>", est["topo"]))
    else:
        historia.append(Paragraph("Nenhuma anotação de compatibilização registrada.", est["corpo"]))
    for k, (disc, lista) in enumerate(grupos, start=2):
        anterior = f"area-{k - 1}" if k > 2 else None
        proxima = f"area-{k + 1}" if k - 1 < len(grupos) else None
        historia += [PageBreak(), _marcador(f"{k}. {titulo_area(disc)}", f"area-{k}", 0),
                     Paragraph(mp._e(f"{k}. {titulo_area(disc)}"), est["h1"]),
                     Paragraph(" · ".join([_link("< Disciplina anterior", anterior), _link("Sumário", "sumario"),
                                           _link("Próxima disciplina >", proxima)]), est["topo"]),
                     Spacer(1, 6)]
        for item in por_area[f"area-{k}"]:
            a = item["anotacao"]
            bloco = [_marcador(f"{item['numero']} {a.titulo}", item["ancora"], 1),
                     Paragraph(mp._e(f"{item['numero']} {a.titulo}"), est["h2"]),
                     Paragraph(" · ".join([_link("< Item anterior", item["anterior"]),
                                           _link(f"Disciplina {k}", f"area-{k}"), _link("Sumário", "sumario"),
                                           _link("Próximo item >", item["proximo"])]), est["topo"]),
                     Spacer(1, 4),
                     mp._tabela(["Dado", "Valor"],
                                [["Categoria", a.categoria], ["Situação", a.status],
                                 ["Autor", a.autor or "não informado"], ["Data", a.data or "não informada"],
                                 ["Elemento", a.elemento or "não informado"], ["Origem", a.origem]],
                                est, [largura * 0.3, largura * 0.7], esquerda=True), Spacer(1, 6)]
            figura = None
            if a.captura:
                arquivo = a.captura if os.path.isabs(a.captura) or not pasta_base else os.path.join(pasta_base,
                                                                                                    a.captura)
                figura = _imagem(arquivo, largura, 110 * mp.MM)
                if figura is None:
                    bloco.append(Paragraph(mp._e(f"Captura não encontrada: {a.captura}."), est["nota"]))
            if figura is not None:
                bloco += [figura, Spacer(1, 6)]
            historia.append(KeepTogether(bloco))
            textos = comentarios(a)
            if textos:
                historia.append(Paragraph("Comentários", est["h2"]))
            for c, (texto, ancora) in enumerate(zip(textos, item["comentarios"]), start=1):
                resumo_c = texto if len(texto) <= 60 else texto[:57] + "..."
                historia += [_marcador(f"Comentário {c}: {resumo_c}", ancora, 2),
                             Paragraph(f"<b>{c}.</b> {mp._e(texto)}", est["corpo"])]
            anexos = getattr(a, "anexos", [])
            if anexos:                       # 28/11/2026: nome com link para a cópia ao lado do projeto
                historia.append(Paragraph("Anexos", est["h2"]))
            for x in anexos:
                arquivo = x.caminho if os.path.isabs(x.caminho) or not pasta_base else os.path.join(pasta_base,
                                                                                                    x.caminho)
                quem = " · ".join(v for v in (x.autor, x.data) if v)
                alvo = Path(arquivo).as_uri() if os.path.isabs(arquivo) else arquivo
                historia.append(Paragraph(f'<a href="{mp._e(alvo)}" color="blue">{mp._e(x.nome)}</a>'
                                          + (f" ({mp._e(quem)})" if quem else ""), est["corpo"]))
            historia.append(Spacer(1, 14))
    return historia
