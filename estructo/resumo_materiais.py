"""R.6 (29/11/2026): Resumo de materiais do edifício na janela de Relatórios, no espírito do resumo de materiais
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
    corpo = [f"<h1>Resumo de materiais — {escape(e.nome)}</h1>",
             "<p class='sub'>Concreto e fôrmas do modelo; aço e cordoalhas dos detalhes já gerados. Valores de todas "
             "as repetições de cada pavimento.</p>"]
    try:
        c = consumo_do_edificio(e)
    except Exception as erro:                       # noqa: BLE001 (a página não cai pelo consumo)
        return rr._pagina("".join(corpo) + f"<p style='color:{rr.COR['aviso']}'>Consumo indisponível: "
                          f"{escape(str(erro))}</p>")
    n = rr._n
    # ---------------------------------------------------------------- por pavimento
    linhas = []
    for p in c.pavimentos:
        nome = escape(p.nome) + (f" (×{p.repeticoes})" if p.repeticoes > 1 else "")
        fck = _classe(p.fck) if p.fck == p.fck_pilares else f"{_classe(p.fck)} · pilares {_classe(p.fck_pilares)}"
        linhas.append([nome, fck, n(p.area, 1), n(p.concreto_total, 2), n(p.forma_total, 1),
                       n(p.aco_total, 0) if p.aco_total > 0 else "—", n(p.cordoalha, 0) if p.cordoalha > 0 else "—"])
    if c.aco_prumadas > 0:
        linhas.append(["Pilares (prumadas)", "", "", "", "", n(c.aco_prumadas, 0), "—"])
    linhas.append(["<b>Total</b>", "", f"<b>{n(c.area, 1)}</b>", f"<b>{n(c.concreto, 2)}</b>",
                   f"<b>{n(c.forma, 1)}</b>", f"<b>{n(c.aco, 0)}</b>" if c.aco > 0 else "—",
                   f"<b>{n(c.cordoalha, 0)}</b>" if c.cordoalha > 0 else "—"])
    corpo += ["<h2>Por pavimento</h2>",
              rr._tabela(["Pavimento", "Concreto", "Área (m²)", "Concreto (m³)", "Fôrmas (m²)", "Aço (kg)",
                          "Cordoalhas (kg)"], linhas, ["left", "left", "right", "right", "right", "right", "right"])]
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
    corpo.append("<h2>Aço por bitola (kg)</h2>")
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
        corpo.append(rr.custo_html(c.concreto, c.forma, c.aco, area, precos, c.cordoalha)
                     .replace("<h3>Custo estimado da estrutura</h3>", "<h2>Custo estimado da estrutura</h2>"))
    corpo.append(rr._notas("Concreto por classe: pilares com o fck dos pilares da planta; vigas, lajes, escadas, "
                           "fundações e contenções com o fck da planta (hipótese: a viga protendida isolada, com o fck "
                           "dos protendidos, entra com o da planta)."))
    return rr._pagina("".join(corpo))
