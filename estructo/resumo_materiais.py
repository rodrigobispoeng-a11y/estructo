"""R.6 (29/11/2026; R.8, 22/12/2026: com o conteúdo inteiro do RESDES): Resumo de plantas e materiais do edifício na janela de Relatórios, no espírito do resumo de materiais
(RESDES) do TQS (`privado/REF-RESUMO/`), sem copiar o leiaute: por pavimento, o fck, o concreto, as fôrmas, o aço e as
cordoalhas de protensão; o concreto por classe; o aço por bitola em cada pavimento; as cordoalhas por tipo e diâmetro
(comprimento, massa linear, peso e peso + 4 %, ancoragens) e o custo estimado pelos preços do escritório (critérios
«Custo estimado»). Sem Qt: devolve HTML para a janela única de Relatórios.

Os números são os de `estructo.consumo` (os mesmos do resumo estrutural e da planta de fôrmas): concreto e fôrma do
modelo; aço e cordoalhas só dos detalhes já gerados, com as perdas (7,5 % no aço, D-06; 4 % nas cordoalhas, como o
resumo de protensão do TQS).
"""
from __future__ import annotations

from html import escape


def _classe(fck: float) -> str:
    return f"C{fck:.0f}" if fck > 0 else "—"


def pagina_materiais(ctx) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.consumo import consumo_do_edificio, ordenar_bitolas, precos_do_projeto
    e = ctx.edificio
    corpo = [f"<h1>Resumo de plantas e materiais — {escape(e.nome)}</h1>",
             "<p class='sub'>Concreto e fôrmas do modelo; aço e cordoalhas dos detalhes já gerados. Valores de todas "
             "as repetições de cada pavimento.</p>",
             rr.barra_de_acoes(("precos", "", "Cadastrar os preços dos materiais"), ("pdf", "", "Exportar PDF"))
             .replace("</p>", " <span style='color:#9AA3AF'>|</span> <a href='#por-elemento' style='text-decoration:"
                      "none'>Ver por peça</a></p>")]
    try:
        c = consumo_do_edificio(e)
    except Exception as erro:                       # noqa: BLE001 (a página não cai pelo consumo)
        return rr._pagina("".join(corpo) + f"<p style='color:{rr.COR['aviso']}'>Consumo indisponível: "
                          f"{escape(str(erro))}</p>")
    n = rr._n
    corpo.append(_plantas_html(ctx))
    # ---------------------------------------------------------------- consumo e taxas (RESEST)
    def taxa(v, base, casas):
        return n(v / base, casas) if v > 0 and base > 0 else "—"
    protensao = c.cordoalha > 0
    linhas = []
    for p in c.pavimentos:
        nome = escape(p.nome) + (f" (×{p.repeticoes})" if p.repeticoes > 1 else "")
        ln = [nome, n(p.concreto_total, 2), taxa(p.concreto_total, p.area, 2), n(p.forma_total, 1),
              taxa(p.forma_total, p.area, 2), n(p.aco_total, 0) if p.aco_total > 0 else "—",
              taxa(p.aco_total, p.area, 2), taxa(p.aco_total, p.concreto_total, 2)]
        linhas.append(ln + ([n(p.cordoalha, 0) if p.cordoalha > 0 else "—"] if protensao else []))
    if c.aco_prumadas > 0:
        linhas.append(["Pilares (prumadas)", "", "", "", "", n(c.aco_prumadas, 0), "", ""] + ([""] if protensao else []))
    linhas.append(["<b>Total</b>", f"<b>{n(c.concreto, 2)}</b>", taxa(c.concreto, c.area, 2), f"<b>{n(c.forma, 1)}</b>",
                   taxa(c.forma, c.area, 2), f"<b>{n(c.aco, 0)}</b>" if c.aco > 0 else "—", taxa(c.aco, c.area, 2),
                   taxa(c.aco, c.concreto, 2)] + ([f"<b>{n(c.cordoalha, 0)}</b>"] if protensao else []))
    cab = [("Pavimento", 1, 2), ("Concreto", 2, 1), ("Fôrmas", 2, 1), ("Aço", 3, 1)] + (
        [("Cordoalhas<br>(kg)", 1, 2)] if protensao else [])
    cab2 = ["m³", "m³/m²", "m²", "m²/m²", "kg", "kg/m²", "kg/m³"]
    corpo += ["<h2>Resumo do consumo e taxas</h2>", rr.aviso_detalhes_fora(c),
              rr._tabela(cab, linhas, ["left"] + ["right"] * 8, cab2=cab2),
              rr._notas("As taxas são divididas pela área do pavimento (projeção das peças) e pelo volume de "
                        "concreto.")]
    # ---------------------------------------------------------------- índices
    area = c.area
    indices = [("Espessura média (cm)", n(c.concreto / area * 100, 1) if area else "—"),
               ("Taxa de fôrmas (m²/m²)", n(c.forma / area, 2) if area else "—"),
               ("Taxa de aço (kg/m³)", n(c.aco / c.concreto, 1) if c.aco > 0 and c.concreto > 0 else "—"),
               ("Taxa de aço (kg/m²)", n(c.aco / area, 1) if c.aco > 0 and area else "—"),
               ("Taxa de cordoalhas (kg/m²)", n(c.cordoalha / area, 2) if c.cordoalha > 0 and area else "—")]
    corpo += ["<h2>Índices</h2>", rr._tabela(["Índice", "Valor"], [[t, v] for t, v in indices], ["left", "right"])]
    # ---------------------------------------------------------------- concreto por classe
    por_fck = c.concreto_por_fck()
    if por_fck:
        total = sum(por_fck.values()) or 1.0
        corpo += ["<h2>Concreto por classe</h2>",
                  rr._tabela(["Classe", "Volume (m³)", "Parte"],
                             [[_classe(f), rr.barra(v / total, n(v, 2), largura=240, cor=rr.COR["destaque"],
                                                    largura_texto=70), rr._pct(v / total)]
                              for f, v in por_fck.items()], ["left", "left", "right"])]
    # ---------------------------------------------------------------- aço por bitola e pavimento
    corpo.append("<h2>Consumo de aço por bitola (kg)</h2>")
    if c.aco > 0:
        bitolas = ordenar_bitolas(c.aco_por_bitola)
        cab = ["Pavimento"] + [f"φ {b.replace('.', ',')}" for b in bitolas] + ["Total"]
        linhas = []
        for p in c.pavimentos:
            if p.aco_total <= 0:
                continue
            linhas.append([escape(p.nome)] + [n(p.aco_por_bitola[b], 0) if p.aco_por_bitola.get(b) else "—"
                                              for b in bitolas] + [n(sum(p.aco_por_bitola.values()), 0)])
        prum = {b: c.aco_por_bitola[b] - sum(p.aco_por_bitola.get(b, 0.0) for p in c.pavimentos) for b in bitolas}
        if sum(prum.values()) > 0.5:
            linhas.append(["Pilares (prumadas)"] + [n(prum[b], 0) if prum[b] > 0.5 else "—" for b in bitolas]
                          + [n(sum(prum.values()), 0)])
        linhas.append(["<b>Total</b>"] + [f"<b>{n(c.aco_por_bitola[b], 0)}</b>" for b in bitolas]
                      + [f"<b>{n(sum(c.aco_por_bitola.values()), 0)}</b>"])
        corpo.append(rr._tabela(cab, linhas, ["left"] + ["right"] * (len(bitolas) + 1)))
        corpo.append(rr.bitolas_html(c.aco_por_bitola).replace("<h3>Aço por bitola (kg)</h3>", ""))
    else:
        corpo.append("<p class='sub'>Sem detalhes de armadura gerados: o aço aparece depois do Detalhamento.</p>")
    corpo.append(_por_piso_html(c))
    from estructo.resumo_estrutural import tabela_de_enchimentos, total_de_enchimentos
    corpo += ["<h2>Resumo de fôrmas de nervuras</h2>", tabela_de_enchimentos(e)]
    # ---------------------------------------------------------------- cordoalhas
    corpo.append("<h2>Cordoalhas de protensão</h2>")
    if c.cordoalhas:
        linhas = [[escape(k.tipo), n(k.diametro, 1), n(k.comprimento, 1), n(k.massa_linear, 3), n(k.peso, 1),
                   n(k.peso_acrescido, 1), str(k.ativas), str(k.passivas)] for k in c.cordoalhas]
        if len(c.cordoalhas) > 1:
            linhas.append(["<b>Total</b>", "", f"<b>{n(sum(k.comprimento for k in c.cordoalhas), 1)}</b>", "",
                           f"<b>{n(sum(k.peso for k in c.cordoalhas), 1)}</b>", f"<b>{n(c.cordoalha, 1)}</b>",
                           str(sum(k.ativas for k in c.cordoalhas)), str(sum(k.passivas for k in c.cordoalhas))])
        cab = [(t, 1, 2) for t in ("Tipo", "Ø (mm)", "Comprimento (m)", "Massa (kg/m)", "Peso (kg)",
                                   "Peso + 4 % (kg)")]
        corpo.append(rr._tabela(cab + [("Ancoragens", 2, 1)], linhas,
                                ["left", "right", "right", "right", "right", "right", "center", "center"],
                                cab2=["Ativas", "Passivas"]))
        corpo.append(rr._notas("Das tabelas de protensão dos detalhes das vigas protendidas (as mesmas da prancha), "
                               "vezes as vigas iguais e as repetições do pavimento. Comprimento com a ponta para "
                               "protensão em cada ancoragem ativa; massa linear pelo critério «Protensão: massa linear "
                               "da monocordoalha»."))
    else:
        corpo.append("<p class='sub'>Nenhuma viga protendida detalhada neste edifício.</p>")
    # ---------------------------------------------------------------- custo
    if getattr(ctx, "projeto", None) is not None:
        precos = precos_do_projeto(ctx.projeto, e)
        corpo.append(rr.custo_html(c.concreto, c.forma, c.aco, area, precos, c.cordoalha, c.ancoragens,
                                   total_de_enchimentos(e))
                     .replace("<h3>Custo estimado da estrutura</h3>", "<h2>Custo estimado da estrutura</h2>"))
        corpo.append(_custos_por_piso_html(e, c, precos))
        corpo.append(_precos_html(precos))
        corpo.append(_carbono_html(c, ctx.projeto, e))
    corpo.append(_por_elemento_html(e))
    corpo.append(rr._notas("Concreto por classe: pilares com o fck dos pilares da planta; vigas, lajes, escadas, "
                           "fundações e contenções com o fck da planta (hipótese: a viga protendida isolada, com o fck "
                           "dos protendidos, entra com o da planta)."))
    return rr._pagina("".join(corpo))


def _plantas_html(ctx) -> str:
    """R.8: a relação de plantas do RESDES (número, conteúdo, pavimento, arquivo), das folhas da emissão."""
    from estructo import relatorios_resultados as rr
    from estructo.desenho import emitir
    e = ctx.edificio
    saida = "<h2>Relação de plantas</h2>"
    if not e.folhas:
        return saida + "<p class='sub'>Nenhuma prancha criada na emissão.</p>"
    nomes = {p.id: p.nome for p in e.pavimentos}
    criterios = getattr(getattr(ctx, "projeto", None), "criterios", None)

    def arquivo(f) -> str:
        try:
            return emitir.nome_do_arquivo(getattr(ctx, "projeto", None), e, f, "pdf", criterios)
        except Exception:                           # noqa: BLE001 (sem o código do carimbo, a linha fica sem arquivo)
            return "—"
    return saida + rr._tabela(
        ["Nº", "Título", "Conteúdo", "Pavimento", "Formato", "Revisão", "Arquivo"],
        [[str(k), escape(f.titulo), escape(f.conteudo), escape(nomes.get(f.pavimento_id, "Edifício")), escape(f.formato),
          f.rotulo_revisao, escape(arquivo(f))] for k, f in enumerate(e.folhas, 1)],
        ["center", "left", "left", "left", "center", "center", "left"])


def _custos_por_piso_html(e, c, precos) -> str:
    """R.8: os custos do RESDES por pavimento (concreto por classe, aço, fôrmas e fôrmas de nervuras), com os preços
    cadastrados; valores de todas as repetições. A soma do quadro é o custo estimado sem cordoalhas e ancoragens."""
    from estructo import relatorios_resultados as rr
    from estructo.resumo_estrutural import enchimentos, pavimentos_de_cima
    _nomes, nerv = enchimentos(e)
    classes = sorted(c.concreto_por_fck())
    linhas, soma = [], [0.0] * (len(classes) + 5)

    def reais(v):
        return rr._n(v, 2) if v > 0 else "—"
    for p, cp in zip(pavimentos_de_cima(e), c.pavimentos):
        por = dict.fromkeys(classes, 0.0)
        for g, v in cp.concreto.items():
            por[cp.fck_pilares if g == "Pilares" else cp.fck] += v * precos.concreto
        valores = [*por.values(), sum(por.values()), cp.aco_total * precos.aco, cp.forma_total * precos.forma,
                   sum(nerv.get(p.id, {}).values()) * precos.forma_nervura]
        valores.append(sum(valores[len(classes):]))
        soma = [a + b for a, b in zip(soma, valores)]
        linhas.append([escape(cp.nome) + (f" (×{cp.repeticoes})" if cp.repeticoes > 1 else "")]
                      + [reais(v) for v in valores])
    resto = c.aco - sum(cp.aco_total for cp in c.pavimentos)      # pilares pela prumada e detalhes do edifício
    if resto > 0.5:
        v = resto * precos.aco
        soma[len(classes) + 1] += v
        soma[-1] += v
        linhas.append(["Pilares (prumadas) e gerais"] + ["—"] * (len(classes) + 1) + [reais(v), "—", "—", reais(v)])
    linhas.append(["<b>Total</b>"] + [f"<b>{reais(v)}</b>" for v in soma])
    return ("<h2>Custos por pavimento (R$)</h2>"
            + rr._tabela([("Pavimento", 1, 2), ("Concreto", len(classes) + 1, 1), ("Aço", 1, 2), ("Fôrmas", 1, 2),
                          ("Fôrmas de<br>nervuras", 1, 2), ("Total", 1, 2)], linhas,
                         ["left"] + ["right"] * (len(classes) + 5), cab2=[_classe(f) for f in classes] + ["Total"])
            + rr._notas("Valores de todas as repetições do pavimento, com os preços cadastrados abaixo."
                        + (" Sem as cordoalhas e as ancoragens, que estão no custo da estrutura."
                           if c.cordoalha > 0 else "")))


def _precos_html(precos) -> str:
    """R.8: os preços cadastrados usados nos custos (critérios «Custo estimado»)."""
    from estructo import relatorios_resultados as rr
    linhas = [("Concreto", "Concreto usinado e lançado", "m³", precos.concreto),
              ("Madeira", "Fôrma de madeira", "m²", precos.forma), ("Aço", "Aço CA-50 e CA-60", "kg", precos.aco),
              ("Aço de protensão", "Cordoalha engraxada", "kg", precos.cordoalha),
              ("Protensão", "Ancoragem ativa", "unidade", precos.ancoragem_ativa),
              ("Protensão", "Ancoragem passiva", "unidade", precos.ancoragem_passiva),
              ("Nervuras", "Fôrma ou enchimento de nervura", "unidade", precos.forma_nervura)]
    return ("<h2>Preços cadastrados</h2>"
            + rr.barra_de_acoes(("precos", "", "Cadastrar os preços dos materiais"))
            + rr._tabela(["Categoria", "Descrição", "Unidade", "Preço (R$)"],
                         [[a, b, u, rr._n(v, 2)] for a, b, u, v in linhas], ["left", "left", "center", "right"]))


def _carbono_html(c, projeto, e) -> str:
    """R.6c: carbono incorporado na estrutura (A1–A3) por pavimento e insumo, como no RESDES do TQS (critérios
    «Carbono incorporado»; os de fábrica são hipótese, D-1130)."""
    from estructo import relatorios_resultados as rr
    from estructo.consumo import carbono, fatores_carbono_do_projeto
    f = fatores_carbono_do_projeto(projeto, e)
    linhas_p, prumadas = carbono(c, f)
    total = sum(x.total for x in linhas_p) + prumadas
    if total <= 0:
        return ""
    n = rr._n
    protensao = any(x.cordoalha > 0 for x in linhas_p)

    def t(v):
        return n(v / 1000.0, 2) if v > 0 else "—"
    linhas = []
    for x in linhas_p:
        linhas.append([escape(x.nome), t(x.concreto), t(x.aco)] + ([t(x.cordoalha)] if protensao else [])
                      + [t(x.total), n(x.total / x.area, 0) if x.area > 0 and x.total > 0 else "—"])
    if prumadas > 0:
        linhas.append(["Pilares (prumadas)", "", t(prumadas)] + ([""] if protensao else []) + [t(prumadas), ""])
    soma = lambda a: sum(getattr(x, a) for x in linhas_p)          # noqa: E731
    area = sum(x.area for x in linhas_p)
    linhas.append(["<b>Total</b>", f"<b>{t(soma('concreto'))}</b>", f"<b>{t(soma('aco') + prumadas)}</b>"]
                  + ([f"<b>{t(soma('cordoalha'))}</b>"] if protensao else [])
                  + [f"<b>{t(total)}</b>", f"<b>{n(total / area, 0)}</b>" if area > 0 else "—"])
    cab = ["Pavimento", "Concreto (tCO2e)", "Aço (tCO2e)"] + (["Cordoalhas (tCO2e)"] if protensao else []) + [
        "Total (tCO2e)", "Por área (kgCO2e/m²)"]
    partes = [("Concreto", soma("concreto"), "#9BB3CF"), ("Aço", soma("aco") + prumadas, "#3B6EA8"),
              ("Cordoalhas", soma("cordoalha"), "#1E7F78")]
    rosca = rr.rosca([(v, cor) for _m, v, cor in partes if v > 0])
    leg = "".join(f"<p style='margin:2px 0'><span style='color:{cor}'>■</span> {m}: {rr._pct(v / total)}</p>"
                  for m, v, cor in partes if v > 0)
    fatores = (f"Concreto até C32: {n(f.concreto_ate_c32, 0)} kgCO2e/m³; acima de C32: {n(f.concreto_acima_c32, 0)} "
               f"kgCO2e/m³; aço: {n(f.aco, 2)} kgCO2e/kg" + (f"; cordoalha: {n(f.cordoalha, 2)} kgCO2e/kg"
                                                              if protensao else "") + ".")
    return ("<h2>Carbono incorporado na estrutura</h2>"
            + rr.barra_de_acoes(("precos", "", "Cadastrar os fatores de emissão"))
            + f"<table cellspacing='0' width='100%'><tr><td width='150' valign='middle'>{rosca}{leg}</td>"
            f"<td valign='top'>"
            + rr._tabela(cab, linhas, ["left"] + ["right"] * (len(cab) - 1))
            + "</td></tr></table>"
            + rr._notas("Em tCO2e (toneladas de CO2 equivalente), do berço ao portão da fábrica (A1–A3); kgCO2e/m²: "
                        "por m² de pavimento. Fôrmas, transporte e obra não entram.",
                        "Fatores (critérios «Carbono incorporado»): " + fatores + " Os de fábrica são HIPÓTESE "
                        "(ICE v3.0 pela Tabela 2 de Orr, Gibbons e Arnold, The Structural Engineer, jul/2020): trocar "
                        "pelos da base brasileira (Sidac) ou da DAP do fornecedor."))


def pagina_materiais_do_pavimento(ctx, pavimento_id: str) -> str:
    """PV.1 (pedido do Eng. Rodrigo, 15/12/2026): os quantitativos do pavimento escolhido na árvore, tirados do mesmo
    consumo do resumo de materiais (`consumo_do_edificio`, nenhuma conta nova): os totais e as taxas, a tabela do piso
    (grupo × bitola, aço, concreto, fôrmas e fck, como o RESDES) e as peças dele."""
    from estructo import relatorios_resultados as rr
    from estructo.consumo import Consumo, consumo_do_edificio
    e = ctx.edificio
    pavs = sorted(e.pavimentos, key=lambda p: -p.cota)          # a ordem de `consumo_do_edificio`
    k = next((i for i, p in enumerate(pavs) if p.id == pavimento_id), None)
    if k is None:
        return rr._pagina("<h1>Quantitativos</h1><p class='sub'>Pavimento não encontrado no edifício.</p>")
    try:
        p = consumo_do_edificio(e).pavimentos[k]
    except Exception as erro:                       # noqa: BLE001 (a página não cai pelo consumo)
        return rr._pagina(f"<h1>Quantitativos — {escape(pavs[k].nome)}</h1><p style='color:{rr.COR['aviso']}'>"
                          f"Consumo indisponível: {escape(str(erro))}</p>")
    n = rr._n
    vezes = f" (×{p.repeticoes}; valores de todas as repetições)" if p.repeticoes > 1 else ""
    corpo = [f"<h1>Quantitativos — {escape(p.nome)}</h1>",
             f"<p class='sub'>Concreto e fôrmas do modelo; aço dos detalhes já gerados{vezes}.</p>",
             rr.barra_de_acoes(("pdf", "", "Exportar PDF"))]

    def taxa(v, base, casas):
        return n(v / base, casas) if v > 0 and base > 0 else "—"
    linhas = [["Área do pavimento (m²)", n(p.area, 1)], ["Concreto (m³)", n(p.concreto_total, 2)],
              ["Fôrmas (m²)", n(p.forma_total, 1)], ["Aço (kg)", n(p.aco_total, 0) if p.aco_total > 0 else "—"],
              ["Espessura média (cm)", taxa(p.concreto_total * 100, p.area, 1)],
              ["Taxa de fôrmas (m²/m²)", taxa(p.forma_total, p.area, 2)],
              ["Taxa de aço (kg/m²)", taxa(p.aco_total, p.area, 1)],
              ["Taxa de aço (kg/m³)", taxa(p.aco_total, p.concreto_total, 1)]]
    if p.cordoalha > 0:
        linhas.append(["Cordoalhas (kg)", n(p.cordoalha, 0)])
    corpo += ["<h2>Totais e taxas</h2>", rr._tabela(["Quantidade", "Valor"], linhas, ["left", "right"])]
    so_ele = Consumo([p], 0.0, dict(p.aco), dict(p.aco_por_bitola))
    corpo.append(_por_piso_html(so_ele).replace("<h2>Resumo de materiais por piso</h2>",
                                                "<h2>Por grupo de elementos</h2>"))
    corpo.append(_por_elemento_html(e, pavimento=p.nome))
    return rr._pagina("".join(corpo))


def _por_elemento_html(e, pavimento: str | None = None) -> str:
    """Resumo de materiais por elemento (pedido do Eng. Rodrigo, 29/11/2026): uma tabela por grupo, com o subtotal;
    pilar pela prumada inteira; a taxa (kg/m³) em barra, na escala do maior do grupo. `pavimento` (PV.1): só as peças
    dele (o pilar, pela prumada, fica de fora)."""
    from estructo import relatorios_resultados as rr
    from estructo.consumo import consumo_por_elemento
    n = rr._n
    try:
        elementos = consumo_por_elemento(e)
    except Exception as erro:                       # noqa: BLE001 (a página não cai por esta seção)
        return f"<p style='color:{rr.COR['aviso']}'>Materiais por elemento indisponíveis: {escape(str(erro))}</p>"
    if pavimento is not None:
        elementos = [el for el in elementos if el.pavimento == pavimento]
    saida = ["<a name='por-elemento'></a><h2>Materiais por peça</h2>"]
    if not elementos:
        return "".join(saida) + "<p class='sub'>Nenhum elemento no modelo.</p>"
    grupos = list(dict.fromkeys(el.grupo for el in elementos))
    for g in grupos:
        lista = [el for el in elementos if el.grupo == g]
        maior = max((el.taxa or 0.0) for el in lista) or 1.0
        cor = rr.COR_GRUPO.get(g, rr.COR["destaque"])
        linhas = [[escape(el.nome), escape(el.pavimento), n(el.concreto, 3) if el.concreto > 0 else "—",
                   n(el.forma, 2) if el.forma > 0 else "—", n(el.aco, 1) if el.aco > 0 else "—",
                   n(el.cordoalha, 1) if el.cordoalha > 0 else "—",
                   rr.barra(el.taxa / maior, n(el.taxa, 1), largura=110, cor=cor, largura_texto=50)
                   if el.taxa is not None else "—"] for el in lista]
        conc, forma = sum(el.concreto for el in lista), sum(el.forma for el in lista)
        aco, cord = sum(el.aco for el in lista), sum(el.cordoalha for el in lista)
        linhas.append([f"<b>Total ({len(lista)})</b>", "", f"<b>{n(conc, 2)}</b>", f"<b>{n(forma, 1)}</b>",
                       f"<b>{n(aco, 0)}</b>" if aco > 0 else "—", f"<b>{n(cord, 0)}</b>" if cord > 0 else "—",
                       f"<b>{n(aco / conc, 1)}</b>" if aco > 0 and conc > 0 else "—"])
        saida += [f"<h3><span style='color:{cor}'>■</span> {escape(g)}</h3>",
                  rr._tabela(["Elemento", "Pavimento", "Concreto (m³)", "Fôrmas (m²)", "Aço (kg)", "Cordoalhas (kg)",
                              "Taxa (kg/m³)"], linhas, ["left", "left", "right", "right", "right", "right", "left"])]
    saida.append(rr._notas("Valores de todas as repetições do pavimento; pilar pela prumada (todos os lances). Aço e "
                           "cordoalhas pelo nome do detalhe; o detalhe de elementos iguais («V1=V2») reparte o peso "
                           "em partes iguais. «—» no aço: elemento ainda sem detalhe gerado."))
    return "".join(saida)


def _por_piso_html(c) -> str:
    """Resumo de materiais por piso no modelo do RESDES do TQS (pedido do Eng. Rodrigo, 29/11/2026, com a tabela
    «Piso 19: 07-ROOFTOP»): por grupo de elementos, o aço por bitola, o aço, o concreto, a fôrma e o fck, e as
    cordoalhas quando há protensão; a linha «Totais». Valores de UM piso (o TQS repete a tabela em cada piso; aqui o
    pavimento repetido mostra «×N» no título). O detalhe de pilar vale a prumada e não entra no piso (como no TQS)."""
    from estructo import relatorios_resultados as rr
    from estructo.consumo import ordenar_bitolas
    from estructo.desenho.quantitativos_planta import GRUPOS
    n = rr._n
    bitolas = ordenar_bitolas(c.aco_por_bitola)
    protensao = c.cordoalha > 0
    grupos = [g for g in GRUPOS if any(p.concreto.get(g) or p.forma.get(g) or p.aco.get(g) for p in c.pavimentos)]
    saida = ["<h2>Resumo de materiais por piso</h2>"]
    traco = "—"
    for p in c.pavimentos:
        k = max(p.repeticoes, 1)
        linhas = []
        for g in grupos:
            gb = p.aco_grupo_bitola.get(g, {})
            aco = p.aco.get(g, 0.0) / k
            fck = p.fck_pilares if g == "Pilares" else p.fck
            ln = ([escape(g)] + [n(gb[b] / k, 0) if gb.get(b) else traco for b in bitolas]
                  + [n(aco, 0) if aco > 0 else traco,
                     n(p.concreto.get(g, 0.0) / k, 2) if p.concreto.get(g) else traco,
                     n(p.forma.get(g, 0.0) / k, 2) if p.forma.get(g) else traco,
                     f"{fck:.0f}" if fck > 0 else traco])
            if protensao:
                ln.append(n(p.cordoalha / k, 0) if g == "Vigas" and p.cordoalha > 0 else traco)
            linhas.append(ln)
        tot = ["<b>Totais</b>"] + [f"<b>{n(p.aco_por_bitola[b] / k, 0)}</b>" if p.aco_por_bitola.get(b) else traco
                                   for b in bitolas]
        tot += [f"<b>{n(p.aco_total / k, 0)}</b>" if p.aco_total > 0 else traco,
                f"<b>{n(p.concreto_total / k, 2)}</b>", f"<b>{n(p.forma_total / k, 2)}</b>", traco]
        if protensao:
            tot.append(f"<b>{n(p.cordoalha / k, 0)}</b>" if p.cordoalha > 0 else traco)
        linhas.append(tot)
        cab = ["Grupo"] + [f"φ {b.replace('.', ',')}" for b in bitolas] + ["Aço", "Concreto", "Fôrmas", "fck"]
        cab2 = ["kg"] * len(bitolas) + ["kg", "m³", "m²", "MPa"]
        if protensao:
            cab.append("Cordoalhas")
            cab2.append("kg")
        titulo = escape(p.nome) + (f" <span class='sub'>(×{k}; valores de um piso)</span>" if k > 1 else "")
        saida += [f"<h3>{titulo}</h3>",
                  rr._tabela(cab, linhas, ["left"] + ["right"] * (len(cab) - 1))
                  .replace("</tr><tr bgcolor", "</tr>" + _linha_unidades(cab2) + "<tr bgcolor", 1)]
    return "".join(saida)


def _linha_unidades(unidades) -> str:
    """A segunda linha do cabeçalho com as unidades, como no RESDES («-  kgf  kgf … m3  m2  MPa»)."""
    from estructo import relatorios_resultados as rr
    return ("<tr>" + f"<th align='left' style='background:{rr.COR['cabecalho']}'>—</th>"
            + "".join(f"<th align='right' style='background:{rr.COR['cabecalho']}; font-weight:normal'>{u}</th>"
                      for u in unidades) + "</tr>")
