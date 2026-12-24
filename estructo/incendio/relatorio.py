"""Relatório e avisos da verificação em situação de incêndio (INC.3), a partir do `verificacao.ResultadoIncendio`. Sem Qt.

Uma linha por vão de viga, laje e lance de pilar, com o adotado contra o mínimo do TRRF; o que não atende sai em vermelho,
com o motivo. Nada se calcula aqui.
"""
from __future__ import annotations

from html import escape

from estructo.incendio import verificacao as vi

CODIGO_NAO_ATENDE, CODIGO_NAO_VERIFICADO = "INC-01", "INC-02"


def _n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def avisos_de_incendio(projeto, edificio, r: vi.ResultadoIncendio | None) -> list:
    """A lista da Central (origem «incêndio»): um item por elemento e pavimento, com os vãos ou lances que não atendem
    (INC-01, erro) ou que não se verificaram (INC-02, aviso)."""
    from estructo import avisos as av
    if r is None:
        return []
    saida = []
    for situacao, codigo, gravidade in ((vi.NAO_ATENDE, CODIGO_NAO_ATENDE, av.ERRO),
                                        (vi.NAO_VERIFICADO, CODIGO_NAO_VERIFICADO, av.AVISO)):
        por_elemento: dict[tuple, list] = {}
        for e in r.elementos:
            if e.situacao == situacao:
                por_elemento.setdefault((e.grupo, e.elemento_id, e.nome, "" if e.grupo == vi.PILARES else e.pavimento_id),
                                        []).append(e)
        for (_grupo, elemento, nome, pav), lista in por_elemento.items():
            frase = "não atende o" if situacao == vi.NAO_ATENDE else "não verificado para o"
            partes = "; ".join(f"{e.local}: {e.motivo}" if e.local else e.motivo for e in lista[:3])
            mais = f"; e mais {len(lista) - 3}" if len(lista) > 3 else ""
            saida.append(av.Aviso(codigo, gravidade, f"{nome}: {frase} TRRF de {r.trrf} min ({partes}{mais}).", elemento,
                                  av.INCENDIO, pav or None))
    return saida


def mensagem(r: vi.ResultadoIncendio) -> str:
    """A linha do painel Processamento."""
    c = r.contagem()
    n = sum(c.values())
    texto = f"Incêndio (TRRF {r.trrf} min): {c[vi.ATENDE]} de {n} verificação(ões) atendem"
    return texto + (f"; {c[vi.NAO_VERIFICADO]} não verificada(s)" if c[vi.NAO_VERIFICADO] else "")


def _selo(e: vi.ElementoIncendio) -> str:
    from estructo import relatorios_resultados as rr
    cor = {vi.ATENDE: "ok", vi.NAO_ATENDE: "erro", vi.NAO_VERIFICADO: "aviso"}[e.situacao]
    return f'<span style="color:{rr.COR[cor]}; font-weight:600">{e.situacao}</span>'


def _par(e: vi.ElementoIncendio, *grandezas: str) -> str:
    """«adotado / mínimo» das grandezas da linha; em vermelho a que não atende. Com o mesmo adotado contra dois mínimos
    (b e bw da viga retangular), só o maior."""
    from estructo import relatorios_resultados as rr
    partes = []
    vs = [v for v in e.verificacoes if v.grandeza in grandezas]
    for v in vs:
        if not any(o.valor == v.valor and o.minimo > v.minimo for o in vs):
            t = f"{_n(v.valor)} / {_n(v.minimo)}"
            partes.append(t if v.ok else f'<span style="color:{rr.COR["erro"]}; font-weight:600">{t}</span>')
    return "<br>".join(partes) or "—"


def _referencias(e: vi.ElementoIncendio) -> str:
    return "<br>".join(dict.fromkeys(v.referencia for v in e.verificacoes)) or "—"


def _link(e: vi.ElementoIncendio) -> str:
    pagina = {vi.VIGAS: "viga", vi.LAJES: "laje", vi.PILARES: "pilar"}[e.grupo]
    return f'<a href="estructo:{pagina}/{e.elemento_id}">{escape(e.nome)}</a>'


def _situacao(e: vi.ElementoIncendio) -> str:
    from estructo import relatorios_resultados as rr
    motivo = e.motivo if e.situacao != vi.ATENDE else ""
    extra = "; ".join(t for t in (motivo, *(n.rstrip(".") for n in e.notas)) if t)
    return _selo(e) + (f'<br><span style="color:{rr.COR["secundario"]}">{escape(extra)}</span>' if extra else "")


def _linhas_por_pavimento(elementos, nomes: dict[str, str], linha) -> list:
    saida, atual = [], None
    for e in elementos:
        if e.pavimento_id != atual:
            atual = e.pavimento_id
            saida.append(escape(nomes.get(atual, atual)))
        saida.append(linha(e))
    return saida


def _quadro_vigas(elementos, nomes) -> str:
    return _tabela(["Viga", "Vão", "Tipo", "Seção (cm)", "b (mm)", "c1 (mm)", "c1 do canto (mm)", "Tabela", "Situação"],
                      _linhas_por_pavimento(elementos, nomes, lambda e: [
                          _link(e), escape(e.local), escape(e.tipo), escape(e.dimensoes.replace(" cm", "")),
                          _par(e, "b", "bw"), _par(e, "c1"), _par(e, "c1ℓ"), _referencias(e), _situacao(e)]),
                      ["left", "center", "left", "center", "center", "center", "center", "center", "left"])


def _quadro_lajes(elementos, nomes) -> str:
    return _tabela(["Laje", "Tipo", "Espessura", "h ou capa (mm)", "Nervura (mm)", "c1 (mm)", "Tabela", "Situação"],
                      _linhas_por_pavimento(elementos, nomes, lambda e: [
                          _link(e), escape(e.tipo), escape(e.dimensoes), _par(e, "h", "hf"), _par(e, "b", "bw"),
                          _par(e, "c1"), _referencias(e), _situacao(e)]),
                      ["left", "left", "center", "center", "center", "center", "center", "left"])


def _tabela(titulos, linhas, alinhamento) -> str:
    """A tabela dos Relatórios sem as colunas do meio que ficaram todas vazias (dependem do método escolhido)."""
    from estructo import relatorios_resultados as rr
    fica = [k for k in range(len(titulos))
            if any(isinstance(x, list) and x[k] not in ("—", "") for x in linhas)]
    return rr._tabela([titulos[k] for k in fica], [[x[k] for k in fica] if isinstance(x, list) else x for x in linhas],
                      [alinhamento[k] for k in fica])


def _quadro_pilares(elementos) -> str:
    from estructo import relatorios_resultados as rr
    forca = lambda t: rr._g(float(t.replace(",", ".")), "forca") if t else "—"      # noqa: E731
    linhas, atual = [], None
    for e in elementos:
        if e.elemento_id != atual:
            atual = e.elemento_id
            linhas.append(_link(e))
        d = dict(e.dados)
        linhas.append([escape(e.local), escape(e.dimensoes.replace(" cm", "")), forca(d.get("NSd,fi (kN)")),
                       forca(d.get("NRd (kN)")), d.get("μfi", "—"), d.get("ℓef,fi (m)", "—"), _par(e, "b"),
                       _par(e, "c1") if any(v.grandeza == "c1" for v in e.verificacoes) else d.get("c1 (mm)", "—"),
                       _par(e, "TRF"), _referencias(e), _situacao(e)])
    return _tabela(["Lance", "Seção (cm)", f"NSd,fi ({rr._u('forca')})", f"NRd ({rr._u('forca')})", "μfi", "ℓef,fi (m)", "b (mm)", "c1 (mm)",
                       "Tempo (min)", "Método", "Situação"], linhas, ["left"] + ["center"] * 9 + ["left"])


def resumo_html(r: vi.ResultadoIncendio | None, trrf: int, com_link: bool = True) -> str:
    """O item do resumo estrutural: a contagem por grupo e o caminho do relatório."""
    from estructo import relatorios_resultados as rr
    if r is None:
        return ("<p>A estrutura não foi verificada em situação de incêndio.</p>"
                + (f"<p>TRRF informado: {trrf} min.</p>" if trrf else ""))
    linhas = []
    for g, titulo in vi.TITULOS.items():
        c = r.contagem(g)
        n = sum(c.values())
        if n:
            linhas.append([titulo, str(n), *(_contado(c[s], s) for s in (vi.ATENDE, vi.NAO_ATENDE, vi.NAO_VERIFICADO))])
    cabeca = (f"<p>TRRF de {r.trrf} min, pela NBR 15200. <a href='estructo:incendio'>Relatório de incêndio</a></p>"
              if com_link else "")
    return (cabeca + rr._tabela(["Elementos", "Verificações", "Atendem", "Não atendem", "Não verificadas"], linhas,
                         ["left"] + ["center"] * 4))


def _contado(n: int, situacao: str) -> str:
    from estructo import relatorios_resultados as rr
    cor = {vi.ATENDE: "ok", vi.NAO_ATENDE: "erro", vi.NAO_VERIFICADO: "aviso"}[situacao]
    return f'<span style="color:{rr.COR[cor]}; font-weight:600">{n}</span>' if n else "—"


def pagina(ctx) -> str:
    """A página «Situação de incêndio» dos Relatórios."""
    from estructo import relatorios_resultados as rr
    r = getattr(ctx.resultado, "incendio", None)
    projeto = getattr(ctx, "projeto", None)
    trrf = int(getattr(getattr(projeto, "incendio", None), "trrf", 0) or 0)
    if r is None:
        return rr._pagina("<h1>Situação de incêndio</h1>" + resumo_html(None, trrf) + rr._notas(
            "Informe o TRRF em Projeto › Incêndio e marque o grupo Incêndio no Processamento global."))
    nomes = {p.id: p.nome for p in ctx.edificio.pavimentos}
    c = r.criterios
    corpo = ["<h1>Situação de incêndio</h1>",
             f"<p class='sub'>NBR 15200, TRRF de {r.trrf} min"
             + (f" ({escape(projeto.incendio.origem_trrf)})" if projeto is not None and projeto.incendio.origem_trrf.strip()
                else "") + ". Esforço em incêndio igual a " + f"{c.multiplicador:.2f}".replace(".", ",")
             + " do último sem vento. Adotado / mínimo em cada coluna.</p>", resumo_html(r, trrf, com_link=False)]
    for g, quadro in ((vi.VIGAS, lambda x: _quadro_vigas(x, nomes)), (vi.LAJES, lambda x: _quadro_lajes(x, nomes)),
                      (vi.PILARES, _quadro_pilares)):
        elementos = r.do_grupo(g)
        if elementos:
            corpo += [f"<h2>{vi.TITULOS[g]}</h2>", quadro(elementos)]
        elif g == vi.LAJES and any(p.lajes for p in ctx.edificio.pavimentos):
            corpo += ["<h2>Lajes</h2>", "<p>Não verificadas: o processamento não detalhou as lajes.</p>"]
    corpo.append(rr._notas(
        "c1: distância do eixo da barra à face exposta; nas vigas, a média das barras de baixo ponderada pela área.",
        "NRd: normal resistente do lance " + ("com o momento de primeira ordem da combinação." if c.nrd_pilares == vi.NRD_MOMENTO
                                              else "na reta da origem aos esforços da combinação, com a segunda ordem."),
        "Pilares comuns pelo método analítico (8.3)." if c.metodo_pilares == vi.ANALITICO else
        "Pilares comuns pelas dimensões mínimas por μfi da NBR 15200:2004.",
        "Escadas, fundações e ligações não entram na verificação."))
    return rr._pagina("".join(corpo))
