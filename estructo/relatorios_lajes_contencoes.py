"""Páginas dos Relatórios de lajes, muros de arrimo e cortinas (frente «Apresentação dos resultados», R.4). Sem Qt.

Mesmo padrão das páginas de pilares, vigas e fundações (`relatorios_resultados`): o cabeçalho do grupo com o aceite
do engenheiro, uma tabela por pavimento com uma linha por elemento e a barra do aproveitamento (verde até 70 %, âmbar
até 100 %, vermelho acima), «Não ok» em vermelho, clique no elemento para a página dele e, nela, o detalhe de cada
verificação com o desenvolvimento do motor. Os valores vêm de `resumos_lajes_contencoes` (nada é recalculado) e saem
na unidade da tela (tf no perfil TQS).

Endereços: `grupo/lajes`, `laje/<id>`, `grupo/muros`, `muro/<id>`, `grupo/cortinas`, `cortina/<id>`.
"""
from __future__ import annotations

from dataclasses import replace
from html import escape

from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo import resumos_lajes_contencoes as rlc

COR, barra, selo, _tabela, _pagina, _notas = rr.COR, rr.barra, rr.selo, rr._tabela, rr._pagina, rr._notas
_n, _g, _u, _pct = rr._n, rr._g, rr._u, rr._pct
LARGURA_TEXTO_ARMADURA = 84        # px, «ø12,5 c/10» ao lado da barra


# --------------------------------------------------------------------------------------------- comuns
def _estado_motor(estado: str) -> str:
    """O estado de uma verificação do motor (MuroCalc), com cor."""
    if estado == "Atende":
        return f'<span style="color:{COR["ok"]}; font-weight:600">✓</span>'
    if estado == "Não atende":
        return f'<span style="color:{COR["erro"]}; font-weight:600">✗ Não atende</span>'
    if estado.startswith("Atende"):                   # «Atende com ressalva»
        return f'<span style="color:{COR["aviso"]}; font-weight:600">✓ {escape(estado[6:].strip(" —,"))}</span>'
    return f'<span style="color:{COR["secundario"]}">{escape(estado or "—")}</span>'


def _ver(elemento_id: str, texto: str = "Ver") -> str:
    return (f"<a href='acao:3d/{elemento_id}' style='color:{COR['destaque']}; text-decoration:none'>{texto}</a>"
            if elemento_id else "")


def _por_pavimento(ctx, g) -> list[tuple[str, list]]:
    """Os elementos do grupo por pavimento, na ordem do edifício (de baixo para cima)."""
    ordem = {p.id: k for k, p in enumerate(sorted(ctx.edificio.pavimentos, key=lambda p: p.cota))}
    por: dict[str, list] = {}
    for el in g.elementos:
        por.setdefault(el.pavimento_id, []).append(el)
    nomes = {p.id: p.nome for p in ctx.edificio.pavimentos}
    return [(nomes.get(k, k) or "—", v) for k, v in sorted(por.items(), key=lambda kv: ordem.get(kv[0], 999))]


def _sem_interrogacao(t: str) -> str:
    """«a ≤? b» do motor (a pergunta da verificação) vira «a ≤ b» na tela."""
    return t.replace("≤?", "≤").replace("≥?", "≥").replace("<=", "≤").replace(">=", "≥")


def _texto(t: str) -> str:
    return escape(_sem_interrogacao(rr._texto_de_tela(t)))


def _verificacoes(lista, coluna_parte: str = "Parte") -> str:
    """Resumo das verificações (uma linha cada, com η) e o desenvolvimento das que não atendem; o texto do motor
    passa à unidade da tela."""
    if not lista:
        return ""
    linhas = []
    for k, v in enumerate(lista, 1):
        nome = escape(v.nome)
        if v.estado == "Não atende":
            nome = f'<b style="color:{COR["erro"]}">{nome}</b>'
        linhas.append([str(k), escape(v.parte or "—"), nome, _texto(v.detalhe) or "—",
                       barra(v.eta, _pct(v.eta, 1)) if v.eta is not None else "—", _estado_motor(v.estado)])
    return _tabela(["Nº", coluna_parte, "Verificação", "Desenvolvimento", "η", "Estado"], linhas,
                   ["center", "left", "left", "left", "left", "left"],
                   larguras=[4, 18, 21, 33, 14, 10] if coluna_parte == "Etapa" else [4, 9, 25, 37, 15, 10])


def _faixa_vermelha(texto: str) -> str:
    return (f"<table cellspacing='0' cellpadding='8' width='100%' style='border:1px solid {COR['erro']}'>"
            f"<tr><td bgcolor='#FDECEC' style='color:{COR['erro']}'><b>✗ {escape(texto)}</b></td></tr></table>")


def _hipoteses(hip) -> str:
    if not hip:
        return ""
    return "<h2>Hipóteses de cálculo</h2><ul style='margin-top:2px'>" + "".join(
        f"<li>{_texto(h)}</li>" for h in hip) + "</ul>"


# --------------------------------------------------------------------------------------------- lajes
def _laje_processada(ctx, laje_id: str):
    """(id do pavimento, LajeProcessada, {id: LajeProcessada} do pavimento) do último processamento."""
    for pav_id, proc in (getattr(ctx.resultado, "lajes", None) or {}).items():
        lp = proc.lajes.get(laje_id)
        if lp is not None:
            return pav_id, lp, proc.lajes
    return None, None, {}


def _celula_armadura(a) -> str:
    if a is None:
        return "—"
    return barra(a.razao, escape(a.armadura), largura_texto=LARGURA_TEXTO_ARMADURA)


def _celula_cortante(a) -> str:
    """VSd/VRd1 da peça; acima de 100 % numa nervura que atende, ela leva estribos (19.4.2): âmbar, não vermelho."""
    if a.cortante is None:
        return "—"
    if a.cortante > 1.0 and a.ok and a.estribos:
        return barra(a.cortante, f"{_pct(a.cortante, 0)} estribos", cor=COR["aviso"], largura_texto=96)
    return barra(a.cortante, _pct(a.cortante, 0), largura_texto=96)


def pagina_lajes(ctx) -> str:
    g = ctx.grupo(rgp.LAJES)
    if g is None or not (getattr(ctx.resultado, "lajes", None) or {}):
        return rr.pagina_grupo(ctx, rgp.LAJES)
    um = _u("momento")
    linhas: list = []
    for local, elementos in _por_pavimento(ctx, g):
        linhas.append(escape(local))
        for el in elementos:
            _pav, lp, _viz = _laje_processada(ctx, el.elemento_id)
            nome = f'<a href="estructo:laje/{el.elemento_id}">{escape(el.nome)}</a>'
            if lp is None:
                linhas.append([nome] + ["—"] * 7 + [selo(el.situacao)])
                continue
            r = rlc.resumo_da_laje(lp)
            h = _n(r.h * 100, 0) if r.h else "—"
            vaos = f"{_n(r.vao_x)} × {_n(r.vao_y)}" if r.vao_x is not None else "—"
            if r.erro:
                motivo = ("Md acima da armadura simples" if "não cabe" in r.erro else "—")
                linhas.append([nome, escape(r.tipo), h, vaos,
                               f'<span style="color:{COR["secundario"]}">{motivo}</span>', "—", "—", "—",
                               selo(el.situacao)])
                continue
            if r.alveolar is not None:                                              # PRE.8b
                razao = r.alveolar.pior.aproveitamento or 0.0
                linhas.append([nome, escape(r.tipo), h, vaos, barra(razao, f"{_pct(razao, 0)} da tabela", largura_texto=96), "—", "—", "—",
                               selo(el.situacao)])
                continue
            if r.pi is not None:                                                    # PRE.23
                razao = r.pi.pior.aproveitamento or 0.0
                linhas.append([nome, escape(r.tipo), h, vaos, barra(razao, f"{_pct(razao, 0)} no painel", largura_texto=96), "—", "—", "—",
                               selo(el.situacao)])
                continue
            md = max((abs(a.md) for a in r.armaduras if a.por_metro), default=None)
            linhas.append([nome, escape(r.tipo), h, vaos, _celula_armadura(r.positivo("x")),
                           _celula_armadura(r.positivo("y")), _celula_armadura(r.negativo),
                           _g(md, "momento") if md is not None else "—", selo(el.situacao)])
    corpo = [rr._cabecalho_grupo(ctx, g), "<h2>Elementos</h2>",
             _tabela(["Laje", "Tipo", "h (cm)", "Vãos x × y (m)", "Positivo x", "Positivo y",
                      "Negativo mais solicitado", f"Md máx ({um}/m)", "Situação"], linhas,
                     ["center", "center", "center", "center", "left", "left", "left", "right", "center"],
                     larguras=[5.7, 10.6, 6, 8.4, 13, 11.8, 11.8, 9.2, 23.5])]
    corpo.append(_notas(
        "Barra: As,nec/As,ef da armadura mais solicitada da direção, com As,nec = máx(As,calc; As,mín) "
        "(NBR 6118:2023, 17.3.5.2.1 e 19.3.3.2) e As,ef a da bitola e do espaçamento adotados; acima de 100 % não "
        "atende.",
        "Treliçada: a vigota mais solicitada (treliça + adicional); nervurada: a nervura mais solicitada da "
        "direção (seção T, 14.6.2.2). Md máx: o maior momento por metro das camadas (envoltória de ELU da grelha).",
        "Clique na laje para ver cada armadura, o cortante das peças e a memória de cálculo."))
    corpo.append(rr._lista_de_avisos([f"{e.nome}: {m}" for e in g.elementos for m in e.motivos]))
    return _pagina("".join(corpo))


def _memoria_laje_html(lp, vizinhas) -> str:
    from estructo.lajes.memoria import memoria_laje
    try:
        itens = memoria_laje(lp, vizinhas)
    except Exception as erro:                       # noqa: BLE001 (a memória é complemento; a tabela já mostra)
        return f"<p class='nota'>Memória indisponível ({escape(str(erro))}).</p>"
    blocos = []
    for k, it in enumerate(itens, 1):
        cor = COR["ok"] if it.ok else COR["erro"]
        fundo = COR["linha"] if it.ok else "#FDECEC"
        linhas = "<br>".join(_texto(t) for t in it.linhas)
        situacao = "" if it.ok else f"<br><span style='color:{cor}; font-weight:600'>✗ NÃO ATENDE</span>"
        blocos.append(f"<table cellspacing='0' cellpadding='6' width='100%' style='margin:6px 0; border-left:4px "
                      f"solid {cor}'><tr><td bgcolor='{fundo}'><b>{k}. {escape(it.titulo)}</b><br>{linhas}{situacao}"
                      f"</td></tr></table>")
    return "<h2>Memória de cálculo</h2>" + "".join(blocos)


def pagina_laje(ctx, laje_id: str) -> str:
    _pav, lp, vizinhas = _laje_processada(ctx, laje_id)
    g = ctx.grupo(rgp.LAJES)
    el = next((x for x in (g.elementos if g else ()) if x.elemento_id == laje_id), None)
    if lp is None or el is None:
        return _pagina("<h1>Laje</h1><p class='sub'>Laje fora do último processamento.</p>")
    r = rlc.resumo_da_laje(lp)
    um, uf = _u("momento"), _u("forca")
    geo = []
    if r.h:
        geo.append(f"h = {_n(r.h * 100, 0)} cm")
    if r.vao_x is not None:
        geo.append(f"vãos {_n(r.vao_x)} × {_n(r.vao_y)} m (λ = {_n(r.lam)}, "
                   + ("uma direção" if r.uma_direcao else "duas direções") + ")")
    corpo = [f"<h1>Laje {escape(r.nome)}</h1>",
             f"<p class='sub'>{escape(el.local or '')} · {escape(r.tipo)} · {' · '.join(geo)} · {selo(el.situacao)}</p>",
             rr.barra_de_acoes(("3d", laje_id, "Ver em 3D com os apoios"))]
    paineis = r.alveolar or r.pi
    if paineis is not None and paineis.paineis:                                   # PRE.8b e PRE.23
        if r.erro:
            corpo.append(_faixa_vermelha(r.erro))
        corpo.append(_memoria_laje_html(lp, vizinhas))
        corpo.append(rr._lista_de_avisos(el.motivos))
        return _pagina("".join(corpo))
    if r.erro:
        corpo.append(f"<p style='color:{COR['erro']}'>Sem dimensionamento: {escape(r.erro)}</p>")
        return _pagina("".join(corpo))
    falhas = [a.rotulo for a in r.armaduras if not a.ok]
    if falhas:
        corpo.append(_faixa_vermelha("Não atende: " + ", ".join(falhas) + "."))
    camadas = [a for a in r.armaduras if a.por_metro]
    pecas = [a for a in r.armaduras if not a.por_metro]
    if pecas:
        linhas = []
        for a in pecas:
            linhas.append([escape(a.rotulo), _g(a.md, "momento"), _n(a.as_calc, 2), _n(a.as_min, 2),
                           f"<b>{escape(a.armadura)}</b>", _n(a.as_ef, 2),
                           barra(a.razao, _pct(a.razao, 0)),
                           _celula_cortante(a),
                           selo(rgp.ATENDE if a.ok else rgp.NAO_ATENDE)])
        corpo += [f"<h2>{'Vigotas' if r.tipo == rlc.TIPO_TRELICADA else 'Nervuras'} (por peça)</h2>",
                  _tabela([("Peça", 1, 2), (f"Md ({um})", 1, 2), ("As (cm²)", 2, 1), ("Adotado", 1, 2),
                           ("As,ef (cm²)", 1, 2), ("As,nec/As,ef", 1, 2), ("VSd/VRd1", 1, 2), ("Situação", 1, 2)],
                          linhas, ["left", "right", "right", "right", "center", "right", "left", "left", "center"],
                          cab2=["calculada", "mínima"])]
    if camadas:
        linhas = []
        for a in camadas:
            linhas.append([escape(a.rotulo), _g(a.md, "momento"), _n(a.d * 100, 1) if a.d else "—",
                           _n(a.as_calc, 2), _n(a.as_min, 2), f"<b>{escape(a.armadura)}</b>", _n(a.as_ef, 2),
                           barra(a.razao, _pct(a.razao, 0)), selo(rgp.ATENDE if a.ok else rgp.NAO_ATENDE)])
        titulo = "Armaduras por metro" if not pecas else "Armaduras da capa (por metro)"
        corpo += [f"<h2>{titulo}</h2>",
                  _tabela([("Armadura", 1, 2), (f"Md ({um}/m)", 1, 2), ("d (cm)", 1, 2), ("As (cm²/m)", 2, 1),
                           ("Adotado", 1, 2), ("As,ef (cm²/m)", 1, 2), ("As,nec/As,ef", 1, 2), ("Situação", 1, 2)],
                          linhas, ["left", "right", "right", "right", "right", "center", "right", "left", "center"],
                          cab2=["calculada", "mínima"])]
    corpo.append(_notas(
        "As,calc: flexão simples numa faixa de 1 m (por peça na treliçada e na nervurada, seção T), NBR 6118:2023, "
        "17.2; As,mín pela Tabela 19.1 (lajes) ou 17.3.5.2.1 (nervuras e vigotas).",
        f"VSd/VRd1: cortante da peça sem armadura transversal (19.4.1); acima de 100 %, a nervura leva estribos "
        f"(19.4.2), em âmbar quando eles atendem. Forças em {uf}.",
        "A memória abaixo é a mesma do dimensionamento das lajes: faixas, pico, agrupamento %M1/%M2 e escolha da "
        "bitola."))
    corpo.append(_memoria_laje_html(lp, vizinhas))
    corpo.append(rr._lista_de_avisos(el.motivos))
    return _pagina("".join(corpo))


# --------------------------------------------------------------------------------------------- muros
def _muro_do_modelo(ctx, muro_id: str):
    for p in ctx.edificio.pavimentos:
        for m in getattr(p, "muros", None) or []:
            if m.id == muro_id:
                return m
    return None


def _resumo_muro(ctx, muro_id: str):
    res = (getattr(ctx.resultado, "muros", None) or {}).get(muro_id)
    return rlc.resumo_do_muro(_muro_do_modelo(ctx, muro_id), res) if res is not None else None


def _celula_eta(v) -> str:
    if v is None:
        return "—"
    if v.eta is None:
        return _estado_motor(v.estado)
    cor = COR["erro"] if v.estado == "Não atende" else None
    return barra(v.eta, _pct(v.eta, 0), cor=cor)


def pagina_muros(ctx) -> str:
    g = ctx.grupo(rgp.MUROS)
    if g is None:
        return rr.pagina_grupo(ctx, rgp.MUROS)
    linhas: list = []
    for local, elementos in _por_pavimento(ctx, g):
        linhas.append(escape(local))
        for el in elementos:
            nome = f'<a href="estructo:muro/{el.elemento_id}">{escape(el.nome)}</a>'
            r = _resumo_muro(ctx, el.elemento_id)
            if r is None or r.erro:
                linhas.append([nome] + ["—"] * 8 + [selo(el.situacao), _ver(el.elemento_id)])
                continue
            linhas.append([nome, _n(r.altura, 2) if r.altura else "—", _n(r.largura_base, 2) if r.largura_base else "—",
                           _celula_eta(r.pior_estabilidade("FS tombamento")),
                           _celula_eta(r.pior_estabilidade("FS deslizamento")),
                           _celula_eta(r.pior_estabilidade("Excentricidade")),
                           _celula_eta(r.pior_estabilidade("Tensão na base")),
                           _celula_eta(r.pior_dimensionamento("Flexão")),
                           _celula_eta(r.pior_dimensionamento("Cortante")), selo(el.situacao), _ver(el.elemento_id)])
    corpo = [rr._cabecalho_grupo(ctx, g), "<h2>Elementos</h2>",
             _tabela([("Muro", 1, 2), ("H (m)", 1, 2), ("B (m)", 1, 2), ("Estabilidade (pior etapa)", 4, 1),
                      ("Dimensionamento", 2, 1), ("Situação", 1, 2), ("3D", 1, 2)], linhas,
                     ["center", "center", "center", "left", "left", "left", "left", "left", "left", "center",
                      "center"],
                     cab2=["Tombamento", "Deslizamento", "e/B", "σmáx/σadm", "Flexão", "Cortante"])]
    corpo.append(_notas(
        "Estabilidade pelo motor do MuroCalc, na etapa construtiva mais desfavorável: tombamento e deslizamento com "
        "η = FS mínimo/FS obtido (NBR 11682); e/B e σmáx/σadm na base (NBR 6122:2022). Acima de 100 % não atende.",
        "Dimensionamento: a parte mais solicitada (fuste, ponta ou talão) na envoltória das etapas: flexão "
        "As,nec/As,ef (NBR 6118:2023, 17.2) e cortante VSd/VRd1 (19.4.1).",
        "Clique no muro para ver cada etapa, todas as verificações e as armaduras adotadas."))
    corpo.append(rr._lista_de_avisos([f"{e.nome}: {m}" for e in g.elementos for m in e.motivos]))
    return _pagina("".join(corpo))


def pagina_muro(ctx, muro_id: str) -> str:
    g = ctx.grupo(rgp.MUROS)
    el = next((x for x in (g.elementos if g else ()) if x.elemento_id == muro_id), None)
    r = _resumo_muro(ctx, muro_id)
    if el is None or r is None:
        return _pagina("<h1>Muro</h1><p class='sub'>Muro fora do último processamento.</p>")
    geo = []
    if r.altura:
        geo.append(f"H = {_n(r.altura, 2)} m")
    if r.largura_base:
        geo.append(f"B = {_n(r.largura_base, 2)} m")
    if r.espessura_topo:
        geo.append(f"fuste {_n(r.espessura_topo * 100, 0)}" + (
            f" a {_n(r.espessura_base * 100, 0)}" if r.espessura_base and abs(r.espessura_base - r.espessura_topo) > 1e-6
            else "") + " cm")
    if r.altura_base:
        geo.append(f"base h = {_n(r.altura_base * 100, 0)} cm")
    corpo = [f"<h1>Muro {escape(r.nome)}</h1>",
             f"<p class='sub'>{escape(el.local or '')} · {' · '.join(geo)} · {selo(el.situacao)}</p>",
             rr.barra_de_acoes(("3d", muro_id, "Ver em 3D"))]
    if r.erro:
        corpo.append(f"<p style='color:{COR['erro']}'>Sem cálculo: {escape(r.erro)}</p>")
        return _pagina("".join(corpo))
    reprovadas = [v for v in (*r.estabilidade, *r.dimensionamento) if v.estado == "Não atende"]
    if reprovadas:
        v = reprovadas[0]
        onde = f" ({v.etapa})" if v.etapa and v in r.estabilidade else ""
        corpo.append(_faixa_vermelha(f"Não atende: {v.nome}{onde}" + (
            f" e mais {len(reprovadas) - 1} verificação(ões)" if len(reprovadas) > 1 else "") + "."))
    # estabilidade: uma linha por etapa, uma coluna por verificação
    etapas = list(dict.fromkeys(v.etapa for v in r.estabilidade))
    nomes = list(dict.fromkeys(v.nome for v in r.estabilidade))
    if etapas:
        linhas = []
        for et in etapas:
            ln = [escape(et)]
            for nm in nomes:
                v = next((x for x in r.estabilidade if x.etapa == et and x.nome == nm), None)
                ln.append(_celula_eta(v))
            linhas.append(ln)
        corpo += [f"<h2>Estabilidade externa ({_estado_motor(r.estado_estabilidade)})</h2>",
                  _tabela(["Etapa"] + [escape(n) for n in nomes], linhas, ["left"] + ["left"] * len(nomes)),
                  "<h3>Desenvolvimento</h3>",
                  _verificacoes([replace(v, parte=v.etapa) for v in r.estabilidade], "Etapa")]
    if r.dimensionamento:
        corpo += [f"<h2>Dimensionamento ({_estado_motor(r.estado_dimensionamento)})</h2>",
                  _verificacoes(r.dimensionamento)]
    if r.armaduras:
        linhas = [[escape(a.posicao), f"<b>{escape(a.texto)}</b>", _n(a.as_m, 2)] for a in r.armaduras]
        corpo += ["<h2>Armaduras adotadas</h2>",
                  _tabela(["Posição", "Armadura", "As (cm²/m)"], linhas, ["left", "center", "right"])]
    corpo.append(_notas(
        "η: aproveitamento da verificação, como o motor a compara (FS mínimo/FS obtido nos fatores de segurança; "
        "solicitação/resistência nas demais); acima de 100 % não atende.",
        "Dimensionamento na envoltória das etapas construtivas: de cada verificação, a etapa mais desfavorável."))
    corpo.append(_hipoteses(r.hipoteses))
    corpo.append(rr._lista_de_avisos(el.motivos))
    return _pagina("".join(corpo))


# --------------------------------------------------------------------------------------------- cortinas
def _cortina_do_modelo(ctx, cortina_id: str):
    for p in ctx.edificio.pavimentos:
        for c in getattr(p, "cortinas", None) or []:
            if c.id == cortina_id:
                return c
    return None


def _resumo_cortina(ctx, cortina_id: str):
    res = (getattr(ctx.resultado, "cortinas", None) or {}).get(cortina_id)
    return rlc.resumo_da_cortina(_cortina_do_modelo(ctx, cortina_id), res) if res is not None else None


def _celula_desloc(t) -> str:
    if t is None or t.delta is None:
        return "—"
    texto = f"{_n(t.delta * 1000, 0)} / {_n(t.delta_limite * 1000, 0)} mm" if t.delta_limite else \
        f"{_n(t.delta * 1000, 0)} mm"
    cor = None
    if t.delta_admissivel and t.delta > t.delta_admissivel + 1e-12 and (t.deslocamento or 0) <= 1.0:
        cor = COR["aviso"]                         # acima de H/200 sem reprovar: aviso
    return barra(t.deslocamento, texto, largura_texto=96, cor=cor)


def pagina_cortinas(ctx) -> str:
    g = ctx.grupo(rgp.CORTINAS)
    if g is None:
        return rr.pagina_grupo(ctx, rgp.CORTINAS)
    linhas: list = []
    for local, elementos in _por_pavimento(ctx, g):
        linhas.append(escape(local))
        for el in elementos:
            nome = f'<a href="estructo:cortina/{el.elemento_id}">{escape(el.nome)}</a>'
            r = _resumo_cortina(ctx, el.elemento_id)
            if r is None or r.erro or not r.trechos:
                linhas.append([nome] + ["—"] * 8 + [selo(el.situacao), _ver(el.elemento_id)])
                continue
            pior = max(r.trechos, key=lambda t: max(t.flexao or 0, t.cortante or 0, t.deslocamento or 0))
            estacas = sum(t.n_estacas for t in r.trechos)
            phi_s = f"{_n(r.diametro * 100, 0)} / {_n(pior.s * 100, 0)}" if r.diametro else "—"
            linhas.append([nome, escape(r.tipologia or "—"), phi_s, str(estacas),
                           _n(r.ficha_max, 2) if r.ficha_max is not None else "—",
                           escape(pior.armadura), barra(r.flexao, _pct(r.flexao, 0)),
                           barra(r.cortante, _pct(r.cortante, 0)), _celula_desloc(pior), selo(el.situacao),
                           _ver(el.elemento_id)])
    corpo = [rr._cabecalho_grupo(ctx, g), "<h2>Elementos</h2>",
             _tabela(["Cortina", "Tipologia", "Ø / s (cm)", "Estacas", "Ficha máx (m)", "Armadura da estaca",
                      "Md/MRd", "Vd/VRd", "Deslocamento do topo", "Situação", "3D"], linhas,
                     ["center", "center", "center", "center", "center", "center", "left", "left", "left",
                      "center", "center"])]
    corpo.append(_notas(
        "Cortina pelo motor do MuroCalc: ficha pelo equilíbrio (critério de segurança da Central), esforços por "
        "estaca com γf; Md/MRd da seção circular (NBR 6118:2023, 17.2) e Vd/VRd pelo menor entre a biela e a "
        "tração diagonal (17.4.2).",
        "Deslocamento do topo: estimativa δ do app sobre o limite de reprovação (3·H/200 no padrão); âmbar entre "
        "H/200 e esse limite.",
        "Clique na cortina para ver os trechos e todas as verificações (estaca, viga de coroamento e geotecnia)."))
    corpo.append(rr._lista_de_avisos([f"{e.nome}: {m}" for e in g.elementos for m in e.motivos]))
    return _pagina("".join(corpo))


def pagina_cortina(ctx, cortina_id: str) -> str:
    g = ctx.grupo(rgp.CORTINAS)
    el = next((x for x in (g.elementos if g else ()) if x.elemento_id == cortina_id), None)
    r = _resumo_cortina(ctx, cortina_id)
    if el is None or r is None:
        return _pagina("<h1>Cortina</h1><p class='sub'>Cortina fora do último processamento.</p>")
    um, uf = _u("momento"), _u("forca")
    geo = [escape(r.tipologia)] if r.tipologia else []
    if r.diametro:
        geo.append(f"Ø {_n(r.diametro * 100, 0)} cm")
    if r.altura_escavacao:
        geo.append(f"escavação {_n(r.altura_escavacao, 2)} m")
    corpo = [f"<h1>Cortina {escape(r.nome)}</h1>",
             f"<p class='sub'>{escape(el.local or '')} · {' · '.join(geo)} · {selo(el.situacao)}</p>",
             rr.barra_de_acoes(("3d", cortina_id, "Ver em 3D"))]
    if r.erro:
        corpo.append(f"<p style='color:{COR['erro']}'>Sem cálculo: {escape(r.erro)}</p>")
        return _pagina("".join(corpo))
    reprovadas = [(t, v) for t in r.trechos for v in t.verificacoes if v.estado == "Não atende"]
    if reprovadas:
        t, v = reprovadas[0]
        corpo.append(_faixa_vermelha(f"Não atende no trecho {t.nome}: {v.nome}" + (
            f" e mais {len(reprovadas) - 1} verificação(ões)" if len(reprovadas) > 1 else "") + "."))
    linhas = []
    for t in r.trechos:
        linhas.append([escape(t.nome), _n(t.comprimento, 2), str(t.n_estacas), _n(t.s * 100, 0),
                       _n(t.ficha, 2) if t.ficha is not None else "—",
                       _n(t.comprimento_estaca, 2) if t.comprimento_estaca is not None else "—",
                       f"<b>{escape(t.armadura)}</b>", _g(t.md, "momento") if t.md is not None else "—",
                       barra(t.flexao, _pct(t.flexao, 0)), _g(t.vd, "forca") if t.vd is not None else "—",
                       barra(t.cortante, _pct(t.cortante, 0)), _celula_desloc(t), rr.selo(
                           rgp.ATENDE if t.estado == "Atende" else rgp.NAO_ATENDE if t.estado == "Não atende"
                           else rgp.COM_AVISOS if t.estado.startswith("Atende") else rgp.SEM_DIMENSIONAMENTO)])
    corpo += ["<h2>Trechos</h2>",
              _tabela(["Trecho", "L (m)", "Estacas", "s (cm)", "Ficha (m)", "Estaca (m)", "Armadura",
                       f"Md ({um}/estaca)", "Md/MRd", f"Vd ({uf}/estaca)", "Vd/VRd", "Deslocamento do topo",
                       "Situação"], linhas,
                      ["center", "right", "center", "right", "right", "right", "center", "right", "left", "right",
                       "left", "left", "center"])]
    for t in r.trechos:
        corpo += [f"<h2>Verificações do trecho {escape(t.nome)}</h2>", _verificacoes(t.verificacoes, "Elemento")]
    corpo.append(_notas(
        "η pelo sentido da comparação do motor: solicitação/resistência nos «≤», mínimo/obtido nos «≥»; acima de "
        "100 % não atende. Verificações sem limite numérico mostram só o estado.",
        "A estaca de canto, comum a dois trechos, conta em um só: o mais solicitado."))
    corpo.append(_hipoteses(r.hipoteses))
    corpo.append(rr._lista_de_avisos(el.motivos))
    return _pagina("".join(corpo))
