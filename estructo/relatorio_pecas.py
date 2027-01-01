"""Relatório «Peças pré-moldadas» (PRE.4): a lista do que a fábrica produz, por fôrma. Sem Qt."""
from __future__ import annotations

from dataclasses import replace
from html import escape

from estructo.lajes import diafragma_pre as dgp
from estructo.lajes import paineis_pi as lpi
from estructo.lajes import vigota_montagem as vm
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_alveolares as pa
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.unidades import KN_POR_TF

TITULO = "Peças pré-moldadas"
ALINHAR = ["left", "center", "left", "center", "center", "center", "center", "center"]


VIGOTAS_SEM_CALCULO = "As vigotas das lajes treliçadas dependem do cálculo da laje: rode o processamento global."


def vigotas_sem_calculo(edificio, lajes) -> bool:
    return pm.e_pre_moldado(edificio) and any(x.tipo == "Treliçada" for p in edificio.pavimentos if p.id not in lajes for x in p.lajes)


def pagina(ctx) -> str:
    from estructo.relatorios_resultados import _notas, _pagina, _tabela
    e = ctx.edificio
    criterios = getattr(getattr(ctx, "projeto", None), "criterios", ()) or ()
    lista = pc.pecas(e, criterios)
    corpo = [f"<h1>{TITULO} — {escape(e.nome)}</h1>"]
    paineis, do_pi = pa.posicoes(e), lpi.pecas(e, tuple(criterios))
    lajes = getattr(ctx.resultado, "lajes", None) or {}
    vigotas = vm.pecas(e, lajes)
    sem_calculo = vigotas_sem_calculo(e, lajes)
    if not lista and not paineis and not do_pi and not vigotas and not sem_calculo:
        return _pagina(corpo[0] + "<p class='sub'>O edifício não tem viga, pilar, painel nem vigota pré-moldada.</p>")
    planilha = " <a href='acao:planilha_pecas'>Gravar planilha</a>" if lista or paineis or do_pi or vigotas else ""
    corpo.append(f"<p class='sub'>Uma linha por fôrma: as peças iguais saem juntas.{planilha}</p>")
    lista, provisorias = _das_formas(ctx, lista)
    grupos = pc.grupos(lista)
    for elemento, titulo in ((pc.PILAR, "Pilares"), (pc.VIGA, "Vigas")):
        do_tipo = [(g, m) for g, m in zip(grupos, pc.marcas(grupos)) if g.peca.elemento == elemento]
        if not do_tipo:
            continue
        corpo.append(f"<h2>{titulo}</h2>")
        corpo.append(_tabela(["Fôrma", "Peças", "Nomes", "Seção (cm)", "Comprimento (m)", "Folgas (cm)" if elemento == pc.VIGA
                              else "Embutimento (cm)", "Volume (m³)", "Peso (tf)"], [_linha(g, m) for g, m in do_tipo], ALINHAR))
        corpo.append(f"<h2>{titulo} na montagem</h2>")
        com_etapa = ["Etapa"] if e.pre_moldado.etapas else []
        corpo.append(_tabela(["Nome na montagem", "Peça", "Pavimento", *com_etapa, "Armação"], _na_montagem(e, do_tipo),
                             ["left", "left", "left", *["left"] * len(com_etapa), "center"]))
    if paineis:
        corpo.append("<h2>Painéis alveolares</h2>")
        corpo.append(_tabela(["Posição", "Peças", "Lajes", "Seção", "Comprimento (m)", "Largura (cm)", "Volume (m³)", "Peso (tf)"],
                             [_do_painel(p) for p in paineis], ALINHAR))
        corpo.append("<h2>Painéis alveolares pela tabela do fabricante</h2>")
        corpo.append(_tabela(["Posição", "Tabela", "Armação", "Laje mais desfavorável", "Vão (m)", "Sobrecarga (kgf/m²)", "Limite (kgf/m²)",
                              "Situação"], [_da_tabela(p) for p in paineis], ALINHAR))
    if do_pi:
        corpo.append("<h2>Painéis π</h2>")
        corpo.append(_tabela(["Posição", "Peças", "Lajes", "Seção", "Comprimento (m)", "Largura (cm)", "Volume (m³)", "Peso (tf)"],
                             [_do_painel(p.posicao) for p in do_pi], ALINHAR))
        corpo.append("<h2>Armadura dos painéis π</h2>")
        corpo.append(_tabela(["Posição", "Vão (m)", "Embaixo", "Em cima", "Estribos", "Telas da mesa e da capa", "Contraflecha (cm)", "Situação"],
                             [_do_pi(p) for p in do_pi], ALINHAR))
    if paineis or do_pi:
        corpo += _do_diafragma(getattr(ctx.resultado, "diafragmas", None), _tabela)
    if vigotas:
        corpo.append("<h2>Vigotas treliçadas</h2>")
        corpo.append(_tabela(["Vigota", "Peças", "Laje", "Treliça", "Comprimento (m)", "Volume (m³)", "Peso (kgf)", "Total (tf)"],
                             [_da_vigota(v) for v in vigotas], ALINHAR))
    if sem_calculo:
        corpo.append(f"<p>{VIGOTAS_SEM_CALCULO}</p>")
    todas = [*lista, *paineis, *(p.posicao for p in do_pi), *vigotas]
    volume = sum(p.volume * p.quantidade for p in todas)
    peso = sum(p.peso * p.quantidade for p in todas) / KN_POR_TF
    corpo.append(f"<h2>Total</h2><p>{sum(p.quantidade for p in todas)} peças em {len(grupos) + len(paineis) + len(do_pi) + len(vigotas)} fôrmas, "
                 f"{pc._numero(volume)} m³ de concreto e {pc._numero(peso)} tf.</p>")
    avisos = pc.avisos(e, criterios, lista) + pa.avisos(e, criterios)
    if avisos:
        corpo.append("<h2>Avisos</h2><ul>" + "".join(f"<li>{codigo}: {escape(m)}</li>" for codigo, m in avisos) + "</ul>")
    if provisorias:
        corpo.append("<p>As marcas dos pilares ainda podem mudar: as bainhas e as barras do topo, que entram na fôrma, dependem do processamento global.</p>")
    corpo.append(_notas("Nome na montagem: o grupo de fôrma e a letra da peça nele; nas repetidas, as letras sobem com o pavimento. "
                        "Armação: o desenho da peça no último detalhamento.",
                        "Comprimento da viga: distância entre as faces dos apoios menos a folga em cada ponta.",
                        "Volume e peso de uma peça, sem descontar os furos; peso com 25 kN/m³ (NBR 6118, 8.2.2)."))
    return _pagina("".join(corpo))


def _do_diafragma(lista, tabela) -> list[str]:
    """PRE.23i: o vento na laje de painéis, como viga deitada (D-4101)."""
    corpo = ["<h2>Vento no diafragma da laje</h2>"]
    if lista is None:
        return [*corpo, "<p>Depende do pórtico: rode o processamento global.</p>"]
    n = pc._numero
    linhas = [[escape(d.nome), d.direcao, *(["—"] * 7 if d.motivo else [
        n(d.forca / KN_POR_TF), n(d.vd / KN_POR_TF), f"{n(d.junta / KN_POR_TF)} / {n(d.dispensa / KN_POR_TF)}", n(d.tela) if d.tela else "—",
        n(d.md / KN_POR_TF), n(d.borda), f"{escape(d.pilar)}: {n(d.ligacao)}" if d.pilar else "—"]), escape(dgp.situacao(d)[:1].upper() + dgp.situacao(d)[1:])] for d in lista]
    return [*corpo, tabela(["Pavimento", "Vento", "Força no piso (tf)", "Vd (tf)", "Junta / dispensa (tf/m)", "Tela nas juntas (cm²/m)", "Md (tf·m)",
                            "Aço em cada borda (cm²)", "Aço do piso ao pilar (cm²)", "Situação"], linhas, ["left", *["center"] * 8, "left"]),
            *(["<p>Vigas entre os pedaços da laje:</p><ul>", *(f"<li>{escape(d.nome)}, vento a {d.direcao}: {escape(dgp.da_viga(d))}.</li>" for d in lista if d.viga), "</ul>"]
              if any(d.viga for d in lista) else []),
            *(["<p>Sem capa, o graute das juntas da laje alveolar ou os conectores das mesas da π levam a força, com as juntas fechadas por aço corrido em volta "
               "do piso: o das bordas e o dos pilares vai na viga de contorno ou numa cinta concretada no local, com barras também na ponta dos painéis, "
               "sobre as vigas do meio, para a força da junta. O detalhe está na prancha «Armadura do diafragma».</p>"] if any(d.tem_sem_capa for d in lista) else []),
            "<p>A laje leva o vento da fachada aos pilares como viga deitada, com o piso rígido no plano. A tela das juntas soma-se à que a capa já tem; "
            "o aço das bordas é corrido de ponta a ponta, na capa ou nas vigas de contorno ligadas de vão a vão, dos dois lados; o do pilar liga a laje a ele. "
            + ("O desaprumo está somado ao vento, como no pórtico. " if any(d.com_desaprumo for d in lista) else "") + "Aço CA-50.</p>"]


def _da_vigota(v) -> list[str]:
    n, phi = v.adicional
    trelica = v.trelica + (f" + {n} ø{phi:g}".replace(".", ",") if n else "")
    return [v.nome, str(v.quantidade), escape(f"{v.laje} ({v.pavimento})"), trelica, pc._numero(v.comprimento), pc._numero(v.volume, 3),
            pc._numero(1000 * v.peso / KN_POR_TF, 0), pc._numero(v.quantidade * v.peso / KN_POR_TF)]


def _das_formas(ctx, lista) -> tuple[list, bool]:
    """(as peças com a fôrma da prancha, se as marcas dos pilares ainda podem mudar por faltar o cálculo das bainhas e das barras do topo)"""
    from estructo.aplicacoes import ligacoes_do_pilar as lp
    projeto, r = getattr(ctx, "projeto", None), ctx.resultado
    vigas = dict(getattr(r, "vigas", None) or {})
    if projeto is None or not any(p.elemento == pc.PILAR for p in lista):
        return lista, False
    faltam = (any(p.com_capa and not getattr(vigas.get(p.pavimento_id), "vigas", None) for p in lista)
              or (getattr(r, "diafragmas", None) is None and bool(pa.posicoes(ctx.edificio) or lpi.pecas(ctx.edificio, tuple(projeto.criterios)))))
    return lp.das_formas(projeto, ctx.edificio, lista, vigas, getattr(r, "diafragmas", None))[0], faltam


def _onde(p, pavimento, instancias: int) -> str:
    """O pavimento e, no que se repete, em que repetições a peça está."""
    nome = escape(pavimento.nome) if pavimento else ""
    if instancias <= 1 or not p.repeticoes:
        return nome + (f" ({p.quantidade}×)" if p.quantidade > 1 else "")
    return f"{nome}, {'repetição' if len(p.repeticoes) == 1 else 'repetições'} {', '.join(map(str, p.repeticoes))}"


def _na_montagem(edificio, grupos) -> list[list[str]]:
    """PRE.15c (D-4541): uma linha por peça do modelo; a que se repete leva uma letra por repetição. PRE.17: com etapas de montagem, uma linha por
    etapa em que as repetições dela sobem."""
    pavimentos = {p.id: (p, len(edificio.instancias_de(p.id))) for p in edificio.pavimentos}
    armacoes, etapas = _armacoes(edificio), mp.Etapas(edificio) if edificio.pre_moldado.etapas else None
    linhas = []
    for g, marca in grupos:
        for p, primeiro, ultimo in pc.nomes_na_montagem(g, marca):
            armacao = escape(armacoes.get(_chave(p), "—"))
            if etapas is None:
                linhas.append([_de_ate(primeiro, ultimo), escape(p.nome), _onde(p, *pavimentos.get(p.pavimento_id, (None, 1))), armacao])
                continue
            por_etapa: dict[int | None, list] = {}
            for x in mp.da_peca(etapas, marca, p, primeiro.rsplit("-", 1)[1]):
                por_etapa.setdefault(x.etapa, []).append(x)
            for etapa, xs in por_etapa.items():
                parte = replace(p, repeticoes=tuple(x.piso.indice for x in xs)) if p.repeticoes else p
                linhas.append([_de_ate(xs[0].nome, xs[-1].nome), escape(p.nome), _onde(parte, *pavimentos.get(p.pavimento_id, (None, 1))),
                               escape(etapas.nome(etapa)), armacao])
    return linhas


def _de_ate(primeiro: str, ultimo: str) -> str:
    return primeiro if primeiro == ultimo else f"{primeiro} a {ultimo}"


def _chave(p) -> tuple:
    return (p.elemento_id, p.pavimento_id, p.ordem) if p.elemento == pc.VIGA else (p.elemento_id,)


def _armacoes(edificio) -> dict[tuple, str]:
    """{peça: nome do desenho de armação dela, «VP1» ou «PP1»}, do último detalhamento."""
    saida: dict[tuple, str] = {}
    for d in edificio.documentos:
        a = getattr(d, "aplicacao", None)
        if isinstance(a, dict) and a.get("peca_pre_moldada") and a.get("marca") and d.tipo.startswith("armadura"):
            for x in a.get("elementos") or ():
                saida[tuple(x) if isinstance(x, (list, tuple)) else (x,)] = a["marca"]
    return saida


def _linha(g, marca: str) -> list[str]:
    p = g.peca
    secoes = dict.fromkeys(f"{t.secao} {pc._numero(t.b * 100, 0)} × {pc._numero(t.h * 100, 0)}".strip()
                           for t in pc.fora_dos_dentes(p))
    if p.elemento == pc.VIGA:
        meio = "; ".join(dict.fromkeys(_folga(par) for par in sorted(g.folgas)))
    else:
        meio = pc._numero(p.embutimento * 100, 0) if p.embutimento > pc.TOL else "—"
    return [marca, str(g.quantidade), escape(", ".join(g.nomes)), ", ".join(secoes), pc._numero(p.comprimento),
            meio, pc._numero(p.volume), pc._numero(p.peso / KN_POR_TF)]


def _do_painel(p) -> list[str]:
    lajes = ", ".join(dict.fromkeys(laje for _pav, laje in p.lajes))
    return [p.nome, str(p.quantidade), escape(lajes), escape(f"{p.secao.nome} {p.secao.fabricante}".strip()),
            pc._numero(p.comprimento), pc._numero(p.largura * 100, 0) + ("" if p.inteiro else " (cortado)"),
            pc._numero(p.volume), pc._numero(p.peso / KN_POR_TF)]


def _do_pi(p) -> list[str]:
    nada = "—"
    if p.armado is None:
        return [p.nome, *[nada] * 6, f"NÃO ATENDE: {escape(p.falha)}" if p.falha else f"NÃO VERIFICADO: {escape(p.motivo)}"]
    textos = [o_que for _onde, o_que in lpi.armadura(p.armado)]
    fora = next((x.motivo for _laje, x in p.paineis if x.motivo), "")
    situacao = f"Atende, {100 * p.armado.pior.razao:.0f} %" if p.ok else f"NÃO ATENDE: {escape(p.texto_da_falta)}"
    if fora:
        situacao = f"NÃO VERIFICADO: {escape(fora)}" + ("" if p.ok else f". {situacao}")
    return [p.nome, pc._numero(p.armado.dados.vao), f"2 × {textos[0]}", f"2 × {textos[1]}", textos[2], " e ".join(textos[3:]),
            pc._numero(p.contraflecha * 100, 1) if p.contraflecha > 0 else nada, situacao]


def _da_tabela(p) -> list[str]:
    laje, motivo, v = p.pior
    nada = "—"
    if motivo:
        return [p.nome, escape(p.tabela or nada), escape(p.armacao or nada), escape(laje), nada, nada, nada, "NÃO VERIFICADO: " + escape(motivo)]
    valores = [nada, nada] if v.motivo else [pa.kgf(v.sobrecarga), pa.kgf(v.limite) if v.limite is not None else nada]
    situacao = f"NÃO VERIFICADO: {escape(v.motivo)}" if v.motivo else f"Atende, {100 * v.aproveitamento:.0f} %" if v.ok else \
        "NÃO ATENDE" if v.limite is not None else f"NÃO ATENDE: a tabela vai até {pc._numero(v.vao_maximo)} m"
    return [p.nome, escape(p.tabela), escape(p.armacao), escape(laje), pc._numero(v.vao), *valores, situacao]


def _folga(par) -> str:
    """Uma medida só quando as duas pontas têm a mesma folga, como na prancha."""
    return " e ".join(dict.fromkeys(pc._numero(f * 100, 1) for f in par))
