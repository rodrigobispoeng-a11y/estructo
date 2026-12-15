"""PL.1: relatório de pilares no layout do relatório de pilares do TQS (Pilares › Pilar › Análise local).

Pedido do Eng. Rodrigo (15/12/2026 11h50 UTC): «relatórios idênticos ao TQS para pilares, além dos que já definimos;
mantenha o mesmo layout dos relatórios do TQS e disponibilize na pasta do pavimento». Referência (privada, nunca no
repositório): `privado/REF-RESUMO/relatorio-pilares-tqs.png`, `relatorio-pilar-P1-tqs.png` e
`relatorio-pilar-analise-local-tqs.png` (o «Pilar.rep» do TQS Pilar).

Três páginas, como o TQS:
- `tqs/pilares[/<pavimento>]`: Pilar | Lances | Seção (cm) | Parede | σ (kgf/cm²) | ν | λ | ρ, com a legenda embaixo;
  na pasta do pavimento, só os pilares que têm lance nele, com os valores do lance dele;
- `tqs/pilar/<id>[/<pavimento>]`: armadura longitudinal lance a lance (seção, n, Ø, As, ρ, ρTras, ν, σ, λx, λy, fck,
  c, 2ª ordem) e o cisalhamento (Ø e c/ do estribo, VSd/Vc em x e y);
- `tqs/lance/<id>/<n>[/<pavimento>]`: a análise local (combinação, ν, Topo/Meio/Base, NSd, MSdx, MSdy, Sd/Rd).

Unidades e números como no TQS: tf, tf·m (tfm), kgf/cm² e ponto decimal. Valores do processamento do Estructo (o que
`resultados_grupos.lances_do_pilar` já leu); nada é recalculado aqui. Sem Qt: HTML simples para o QTextBrowser da
janela de Relatórios. Imagens: `rhotqs:<fração>/<cor>` (a barra da taxa) e `lambdatqs:<nível>` (o ícone da esbeltez),
desenhadas pela janela.
"""
from __future__ import annotations

from html import escape

from estructo import resultados_grupos as rgp

G = 9.80665                       # kN por tf (1 tf = 9,80665 kN); 1 kgf/cm² = 98,0665 kPa
KPA_POR_KGF_CM2 = 98.0665

# cores medidas na captura do TQS (relatorio-pilares-tqs.png)
COR = {"cabecalho": "#4472C4", "linha_escura": "#B4C6E7", "linha_clara": "#D9E2F3", "texto": "#000000",
       "link": "#0563C1", "nota": "#808080", "titulo": "#2E75B6", "nao_ok": "#C00000", "apagado": "#9AA3AE"}
# barra da taxa ρ (fração de ρ em relação a 4 %, NBR 6118:2023 17.3.5.3.2): cores medidas na captura
COR_RHO = ((0.50, "9DD500"), (0.75, "CEA700"), (1.00, "FC3000"))
RHO_ESCALA = 0.04
# ícone da esbeltez: 1, 2 ou 3 barras cheias pelos limites usuais do índice de esbeltez (NBR 6118:2023, 15.8.2:
# λ1 ≥ 35 dispensa a 2ª ordem local; 15.8.3.3: até 90 pilar-padrão; acima de 90 os efeitos da fluência; 140 é o máximo)
LIMITES_LAMBDA = (35.0, 90.0)
# rótulo do método de 2ª ordem local como o do TQS (o completo vai na legenda)
METODO_TQS = {"curvatura": "PP c/ 1/r aprox.", "kappa_iterativo": "PP c/ κ aprox.", "kappa_direto": "PP c/ κ aprox.",
              "nm1r": "PP c/ N,M,1/r", "geral": "Método geral"}
ESTACAO_TQS = {"topo": "Topo", "intermediaria": "Meio", "max_1a_ordem": "Meio", "base": "Base"}
ESTACOES = ("Topo", "Meio", "Base")

FONTE_CABECALHO = "Cambria, 'Times New Roman', serif"
ESTILO = f"""
body {{ color: {COR['texto']}; font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.5pt; }}
h2 {{ font-family: 'Segoe UI Light', 'Segoe UI', Arial, sans-serif; font-weight: normal; font-size: 17pt;
      color: {COR['titulo']}; margin: 14px 0 6px 0; }}
p.nota {{ color: {COR['nota']}; font-family: {FONTE_CABECALHO}; font-size: 9.5pt; margin: 2px 0; }}
table.tqs {{ border-collapse: collapse; }}
table.tqs th {{ background: {COR['cabecalho']}; color: #FFFFFF; font-family: {FONTE_CABECALHO}; font-weight: normal;
                font-size: 12pt; padding: 6px 8px; border: 1px solid #FFFFFF; }}
table.tqs td {{ padding: 5px 8px; border: 1px solid #FFFFFF; }}
a {{ color: {COR['link']}; text-decoration: underline; }}
"""


# --------------------------------------------------------------------------------------------- formatação
def _tf(kn: float) -> float:
    return kn / G


def _kgf_cm2(kpa: float) -> float:
    return kpa / KPA_POR_KGF_CM2


def _faixa(vals, fmt) -> str:
    vs = [v for v in vals if v is not None]
    if not vs:
        return "-"
    return f"{fmt(min(vs))} a {fmt(max(vs))}"


def cor_da_taxa(fracao: float) -> str:
    """Cor da barra de ρ (fração de 4 %), como o TQS: verde, mostarda, laranja e vermelho."""
    return next((c for lim, c in COR_RHO if fracao < lim), "FF0000")


def barra_rho(rho: float) -> str:
    f = rho / RHO_ESCALA
    return f'<img src="rhotqs:{f:.4f}/{cor_da_taxa(f)}" width="30" height="10">'


def nivel_lambda(lam: float) -> int:
    return 1 + sum(lam > lim for lim in LIMITES_LAMBDA)


def icone_lambda(lam: float) -> str:
    return f'<img src="lambdatqs:{nivel_lambda(lam)}" width="16" height="11">'


def _celula(texto: str, alinhar: str = "center", extra: str = "") -> str:
    return f'<td align="{alinhar}"{extra}>{texto}</td>'


def _linhas(linhas: list[list[str]], alinhar: list[str] | None = None) -> str:
    """Linhas alternadas como o TQS: a primeira escura, a seguinte clara. Célula já pronta (`<td …>`) entra como está."""
    h = []
    for k, ln in enumerate(linhas):
        fundo = COR["linha_escura"] if k % 2 == 0 else COR["linha_clara"]
        cels = "".join(c if c.startswith("<td") else _celula(c, (alinhar or [])[j] if alinhar and j < len(alinhar)
                                                              else "center")
                       for j, c in enumerate(ln))
        h.append(f'<tr bgcolor="{fundo}">{cels}</tr>')
    return "".join(h)


def _tabela(cab: str, corpo: str) -> str:
    return f'<table class="tqs" cellspacing="0" cellpadding="0">{cab}{corpo}</table>'


def _th(texto: str, colspan: int = 1, rowspan: int = 1) -> str:
    return f'<th colspan="{colspan}" rowspan="{rowspan}" align="center">{texto}</th>'


def _un(u: str) -> str:
    return f'<span style="font-size:9pt">{u}</span>'


def _notas(*linhas: str) -> str:
    return "<br>" + "".join(f'<p class="nota">{t}</p>' for t in linhas if t)


def _pagina(corpo: str) -> str:
    return f"<html><head><style>{ESTILO}</style></head><body>{corpo}</body></html>"


# --------------------------------------------------------------------------------------------- dados
def _pavimento_do_lance(p, numero: int) -> str:
    """Id do pavimento do lance `numero` (1 = o mais baixo) do pilar processado: a chave do lance sem a ocorrência."""
    ordenados = sorted(p.lances, key=lambda la: la.cota_base)
    return ordenados[numero - 1].lance_id.partition("#")[0] if 1 <= numero <= len(ordenados) else ""


def lances_do_pavimento(ctx, pilar_id: str, pavimento_id: str | None) -> list:
    """Os lances (`resultados_grupos.LancePilar`) do pilar; com `pavimento_id`, só os desse pavimento."""
    lances = ctx.lances(pilar_id)
    if not pavimento_id:
        return lances
    p = ctx.pilar(pilar_id)
    return [la for la in lances if _pavimento_do_lance(p, la.numero) == pavimento_id]


def _pilar_do_modelo(ctx, pilar_id: str):
    return next((x for x in getattr(ctx.edificio, "pilares", ()) if x.id == pilar_id), None)


def _parede(la) -> bool:
    """Pilar-parede: maior dimensão da seção maior que 5 vezes a menor (NBR 6118:2023, 18.5)."""
    try:
        b, h = (float(x) for x in la.secao.split("X"))
    except ValueError:
        return False
    return max(b, h) > 5 * min(b, h)


def _fck_e_cobrimento(ctx, pilar_id: str, numero: int) -> tuple[float | None, float | None]:
    """fck (MPa) do concreto da seção dimensionada e cobrimento (cm) do pilar (`cobrimento_do_pilar`)."""
    la = ctx.lance_processado(pilar_id, numero)
    fck = None
    if la is not None and la.erro is None:
        concreto = la.resultado.escolha.secao.concreto
        fck = float(getattr(concreto, "fck", 0.0)) or None
        if fck is not None and fck > 1000:          # kPa → MPa
            fck /= 1000.0
    cob = None
    pilar = _pilar_do_modelo(ctx, pilar_id)
    if pilar is not None:
        try:
            from estructo.pilares.dimensionamento import cobrimento_do_pilar
            cob = cobrimento_do_pilar(ctx.edificio, pilar) * 100.0
        except (AttributeError, KeyError, TypeError, ValueError):
            cob = None
    return fck, cob


def _segunda_ordem(la) -> str:
    """O método de 2ª ordem local do lance; «-» quando λ < 35 nas duas direções (λ1 ≥ 35, NBR 6118:2023 15.8.2: a 2ª
    ordem local é dispensada com certeza), como o TQS."""
    if la.esbeltez and max(la.esbeltez) < LIMITES_LAMBDA[0]:
        return "-"
    return METODO_TQS.get(la.metodo, "-") if la.metodo else "-"


def _vsd_vc(ctx, pilar_id: str, numero: int) -> tuple[float | None, float | None]:
    """VSd/Vc (maior das combinações) em x e em y, como a coluna do TQS (Vc: parcela do concreto, 17.4.2.2)."""
    la = ctx.lance_processado(pilar_id, numero)
    if la is None or la.erro is not None or getattr(la.resultado, "transversal", None) is None:
        return None, None
    saida = []
    for eixo in ("cortante_x", "cortante_y"):
        rs = [getattr(c, eixo) for c in la.resultado.transversal.combinacoes]
        rs = [float(c.vsd) / float(c.vc) for c in rs if c is not None and c.vc]
        saida.append(max(rs, default=None))
    return tuple(saida)


# nomes curtos dos casos na combinação, como o TQS escreve (PP+PERM+ACID+0.6VENT1)
CASO_CURTO = {"PERMANENTE": "PERM", "VARIÁVEL": "ACID", "VARIAVEL": "ACID", "PESO DO ATERRO": "ATERRO",
              "SOBRECARGA NO ATERRO": "SOBREC", "PESO PRÓPRIO": "PP"}


def caso_curto(nome: str) -> str:
    """O caso de carregamento como no nome da combinação do TQS: «Variável» → «ACID», «Vento 2» → «VENT2»."""
    t = nome.strip().upper()
    if t in CASO_CURTO:
        return CASO_CURTO[t]
    if t.startswith("VENTO"):
        return "VENT" + "".join(ch for ch in t[5:] if ch.isalnum())
    return t.replace(" ", "")


def _combinacoes(ctx) -> dict[str, tuple[int, str]]:
    """{nome: (número, texto como «ELU1/PP+PERM+ACID»)} das combinações do pórtico que deu os esforços."""
    port = getattr(getattr(ctx.resultado, "pilares", None), "portico", None)
    combs = port[2] if port and len(port) > 2 else ()
    saida = {}
    for k, c in enumerate(combs, 1):
        parcelas = "+".join(caso_curto(nome) for nome, _f in getattr(c, "parcelas", ()))
        saida[c.nome] = (k, f"{c.nome}/{parcelas}" if parcelas else c.nome)
    return saida


# --------------------------------------------------------------------------------------------- páginas
def pagina(partes: list[str], ctx) -> str:
    """Endereços `tqs/pilares[/pav]`, `tqs/pilar/<id>[/pav]` e `tqs/lance/<id>/<n>[/pav]` (sem o «tqs»)."""
    if partes and partes[0] == "pilar" and len(partes) >= 2:
        return pagina_pilar(ctx, partes[1], partes[2] if len(partes) > 2 else "")
    if partes and partes[0] == "lance" and len(partes) >= 3:
        return pagina_lance(ctx, partes[1], int(partes[2]), partes[3] if len(partes) > 3 else "")
    if partes and partes[0] == "selec":                       # PL.2
        return pagina_listagem(listagem_selec(ctx, partes[1] if len(partes) > 1 else ""), "SELEC.LST")
    return pagina_pilares(ctx, partes[1] if len(partes) > 1 else "")


def _sufixo(pav: str) -> str:
    return f"/{pav}" if pav else ""


def pagina_pilares(ctx, pavimento_id: str = "") -> str:
    g = ctx.grupo(rgp.PILARES)
    linhas = []
    for el in (g.elementos if g is not None else ()):
        lances = lances_do_pavimento(ctx, el.elemento_id, pavimento_id)
        if not lances:
            continue
        ok = [la for la in lances if la.rho is not None]
        nums = [la.numero for la in lances]
        secoes = []
        for la in reversed(lances):
            if la.secao not in secoes:
                secoes.append(la.secao)
        lam = [max(la.esbeltez) for la in ok if la.esbeltez]
        lam_txt = (_faixa(lam, lambda v: f"{v:.0f}") + " " + icone_lambda(max(lam))) if lam else "-"
        if any(la.situacao in (rgp.NAO_ATENDE, rgp.SEM_DIMENSIONAMENTO) for la in lances) or not ok:
            rho = f'<span style="color:{COR["nao_ok"]}; font-size:12pt">Não ok</span>'
        else:
            rhos = [la.rho * 100 for la in ok]
            rho = _faixa(rhos, lambda v: f"{v:.2f}") + " " + barra_rho(max(rhos) / 100)
        linhas.append([
            f'<a href="estructo:tqs/pilar/{el.elemento_id}{_sufixo(pavimento_id)}">{escape(el.nome)}</a>',
            f"{min(nums)} a {max(nums)}" if len(nums) > 1 else str(nums[0]),
            " / ".join(secoes),
            "Sim" if any(_parede(la) for la in lances) else "-",
            _faixa([_kgf_cm2(la.sigma) for la in ok], lambda v: f"{v:.1f}"),
            _faixa([la.nu for la in ok], lambda v: f"{v:.2f}"),
            lam_txt, rho])
    cab = "<tr>" + "".join(_th(t) for t in ("Pilar", "Lances", f"Seção {_un('(cm)')}", "Parede",
                                             f"σ {_un('(kgf/cm²)')}", "ν", "λ", "ρ")) + "</tr>"
    if not linhas:
        return _pagina("<p class='nota'>Nenhum pilar com lance dimensionado neste pavimento.</p>")
    corpo = _tabela(cab, _linhas(linhas))
    corpo += _notas("σ: Tensão de Cálculo (maior força normal de cálculo das combinações ELU)",
                    "ν: Força normal adimensional",
                    "λ: Índice de esbeltez",
                    "ρ: Taxa geométrica de armadura",
                    "Na pasta do pavimento: só os pilares com lance neste pavimento, com os valores desse lance."
                    if pavimento_id else "")
    return _pagina(corpo)


def pagina_pilar(ctx, pilar_id: str, pavimento_id: str = "") -> str:
    p = ctx.pilar(pilar_id)
    if p is None:
        return _pagina("<p class='nota'>Pilar fora do último processamento.</p>")
    lances = ctx.lances(pilar_id)
    long_, transv = [], []
    for la in reversed(lances):                    # do topo para a base, como o TQS
        lk = f'<a href="estructo:tqs/lance/{pilar_id}/{la.numero}{_sufixo(pavimento_id)}">{la.numero}</a>'
        fck, cob = _fck_e_cobrimento(ctx, pilar_id, la.numero)
        if la.rho is None:
            long_.append([lk, escape(la.nivel), la.secao] + ["-"] * 12)
            transv.append([lk, escape(la.nivel), "-", "-", "-", "-"])
            continue
        lx, ly = la.esbeltez if la.esbeltez else (None, None)
        rho = la.rho * 100
        long_.append([
            lk, escape(la.nivel), la.secao, f"{la.area * 1e4:.2f}", str(la.n_barras), f"{la.bitola:g}",
            f"{la.as_ * 1e4:.2f}", f"{rho:.2f} {barra_rho(la.rho)}", f"{2 * rho:.2f}",
            f"{la.nu:.2f}", f"{_kgf_cm2(la.sigma):.1f}",
            f"{lx:.0f} {icone_lambda(lx)}" if lx is not None else "-",
            f"{ly:.0f} {icone_lambda(ly)}" if ly is not None else "-",
            f"{fck:g}" if fck else "-", f"{cob:g}" if cob is not None else "-",
            escape(_segunda_ordem(la))])
        vx, vy = _vsd_vc(ctx, pilar_id, la.numero)
        s = ""
        if la.estribo and "c/" in la.estribo:
            s = la.estribo.split("c/")[1].replace(",", ".")
        transv.append([lk, escape(la.nivel), f"{la.phi_t:g}" if la.phi_t else "-", s or "-",
                       f"{vx * 100:.0f}" if vx is not None else "-", f"{vy * 100:.0f}" if vy is not None else "-"])
    cab = ("<tr>" + _th("Lance", rowspan=2) + _th("Pavimento", rowspan=2) + _th("Seção", 2)
           + _th("Armadura longitudinal", 5) + _th("ν", rowspan=2) + _th(f"σ {_un('(kgf/cm²)')}", rowspan=2)
           + _th("Esbeltez", 2) + _th(f"f<sub>ck</sub> {_un('(MPa)')}", rowspan=2) + _th(f"c {_un('(cm)')}", rowspan=2)
           + _th("2ª Ordem", rowspan=2) + "</tr><tr>"
           + "".join(_th(t) for t in (f"Formato {_un('(cm)')}", f"A {_un('(cm²)')}", "n", f"Ø{_un('(mm)')}",
                                      f"A<sub>s</sub>{_un('(cm²)')}", f"ρ {_un('(%)')}",
                                      f"ρ<sub>Tras</sub> {_un('(%)')}", "λ<sub>x</sub>", "λ<sub>y</sub>"))
           + "</tr>")
    metodos = {la.metodo for la in lances if la.metodo}
    corpo = [_tabela(cab, _linhas(long_)),
             _notas("λ<sub>x</sub>: Índice de esbeltez em relação ao eixo x",
                    "λ<sub>y</sub>: Índice de esbeltez em relação ao eixo y",
                    "A: Área bruta da seção transversal",
                    "c: Cobrimento utilizado no lance",
                    "f<sub>ck</sub>: Resistência característica do concreto à compressão",
                    "ν: Força normal adimensional",
                    "σ: Tensão de Cálculo (maior força normal de cálculo das combinações ELU)",
                    "Ø: Diâmetro das barras de armadura",
                    "ρ: Taxa geométrica de armadura",
                    "ρ<sub>Tras</sub>: Taxa geométrica de armadura na região do traspasse",
                    "2ª Ordem – Método geral: efeitos locais de 2ª ordem pelo método geral." if "geral" in metodos
                    else "",
                    "2ª Ordem – PP c/ κ aprox.: Pilar Padrão com κ aproximado.",
                    "2ª Ordem – PP c/ 1/r aprox.: Pilar Padrão com curvatura aproximada.",
                    "2ª Ordem – PP c/ N,M,1/r: Pilar Padrão acoplado a diagrama N,M,1/r ."),
             "<h2>Cisalhamento</h2>"]
    cab_t = ("<tr>" + _th("Lance", rowspan=2) + _th("Pavimento", rowspan=2) + _th("Armadura transversal", 2)
             + _th(f"V<sub>Sd</sub>/V<sub>c</sub> {_un('(%)')}", 2) + "</tr><tr>"
             + "".join(_th(t) for t in (f"Ø{_un('(mm)')}", f"c/ {_un('(cm)')}", "x", "y")) + "</tr>")
    corpo.append(_tabela(cab_t, _linhas(transv)))
    corpo.append(_notas("V<sub>Sd</sub>/V<sub>c</sub>: maior relação das combinações entre a força cortante de cálculo "
                        "e a parcela resistida pelo concreto (NBR 6118:2023, 17.4.2.2)"))
    return _pagina("".join(corpo))


def pagina_lance(ctx, pilar_id: str, numero: int, pavimento_id: str = "") -> str:
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    if la is None:
        return _pagina("<p class='nota'>Lance fora do último processamento.</p>")
    combs = _combinacoes(ctx)
    por_comb: dict[str, dict[str, tuple]] = {}
    for s in la.secoes:                            # por estação, a seção que governa (maior Sd/Rd)
        est = ESTACAO_TQS.get(s[1])
        if est is None:
            continue
        d = por_comb.setdefault(s[0], {})
        if est not in d or s[5] > d[est][5]:
            d[est] = s
    pior = max((s[5] for d in por_comb.values() for s in d.values()), default=None)
    area, fcd = la.area, None
    if la.nu and la.sigma:                          # ν = σ/fcd → fcd = σ/ν (os dois do maior Nd do lance)
        fcd = la.sigma / la.nu
    h = []
    for k, (comb, ests) in enumerate(por_comb.items()):
        fundo = COR["linha_escura"] if k % 2 == 0 else COR["linha_clara"]
        num, texto = combs.get(comb.replace(" (VTN)", ""), (None, comb))
        rotulo = escape(f"{num}: {texto}" if num else texto)
        if comb.endswith("(VTN)"):
            rotulo += " (VTN)"
        n_max = max(s[2] for s in ests.values())
        nu = n_max / (area * fcd) if area and fcd else None
        for j, est in enumerate(ESTACOES):
            s = ests.get(est)
            linha = ""
            if j == 0:
                linha += (f'<td rowspan="3" align="center" valign="middle" style="padding:4px 14px">'
                          f'<a href="estructo:tqs/lance/{pilar_id}/{numero}{_sufixo(pavimento_id)}">{rotulo}</a></td>'
                          f'<td rowspan="3" align="center" valign="middle">{f"{nu:.2f}" if nu is not None else "-"}</td>')
            if s is None:
                linha += (f'<td align="center">{est}</td>'
                          + f'<td align="center" style="color:{COR["apagado"]}">-</td>' * 3
                          + '<td align="center">-</td>')
            else:
                v = s[5]
                txt = f"{v:.2f}"
                if pior is not None and abs(v - pior) < 1e-9:
                    txt = f"<b>{txt}</b>"
                linha += (f'<td align="center">{est}</td><td align="center">{_tf(s[2]):.2f}</td>'
                          f'<td align="center">{_tf(s[3]):.2f}</td><td align="center">{_tf(s[4]):.2f}</td>'
                          f'<td align="left">{txt} {barra_rho(v * RHO_ESCALA)}</td>')
            h.append(f'<tr bgcolor="{fundo}">{linha}</tr>')
    cab = "<tr>" + "".join(_th(t) for t in ("Combinação", "ν", "Seção", f"N<sub>Sd</sub> {_un('(tf)')}",
                                             f"M<sub>Sdx</sub> {_un('(tfm)')}", f"M<sub>Sdy</sub> {_un('(tfm)')}",
                                             f"S<sub>d</sub>/R<sub>d</sub> {_un('(%)')}")) + "</tr>"
    corpo = ["<h2>Análise Local</h2>", _tabela(cab, "".join(h)),
             _notas("Obs: As combinações verificadas estão na tabela; em negrito, a que governa o lance. Topo e Base "
                    "com o momento mínimo (11.3.3.4.3); Meio com a 2ª ordem local; «-»: estação sem verificação.")]
    return _pagina("".join(corpo))


def trilha(partes: list[str], ctx) -> list[tuple[str, str | None]]:
    """[(rótulo, endereço)] de «Pilares / Pilar P1 / Lance 6», como o cabeçalho do relatório do TQS."""
    pav = ""
    if partes and partes[0] == "pilares":
        pav = partes[1] if len(partes) > 1 else ""
    elif partes and partes[0] == "pilar":
        pav = partes[2] if len(partes) > 2 else ""
    elif partes and partes[0] == "lance":
        pav = partes[3] if len(partes) > 3 else ""
    if partes and partes[0] == "selec":
        return [("SELEC - Seleção de bitolas", None)]
    t = [("Pilares", f"tqs/pilares{_sufixo(pav)}")]
    if partes and partes[0] in ("pilar", "lance") and len(partes) > 1:
        p = ctx.pilar(partes[1])
        nome = p.nome if p is not None else partes[1]
        t.append((f"Pilar {nome}", f"tqs/pilar/{partes[1]}{_sufixo(pav)}"))
        if partes[0] == "lance" and len(partes) > 2:
            t.append((f"Lance {partes[2]}", f"tqs/lance/{partes[1]}/{partes[2]}{_sufixo(pav)}"))
    return t[:-1] + [(t[-1][0], None)]


# --------------------------------------------------------------------------------------------- PL.2: listagens
# 2ª ordem na coluna «2OrdM» da SELEC do TQS: efeito local (15.8.3) e o método do pilar-padrão
METODO_SELEC = {"curvatura": "CURV", "kappa_iterativo": "KAPA", "kappa_direto": "KAPA", "nm1r": "N,M,1/R",
                "geral": "MetGerl"}
LARGURA_LISTAGEM = 131
LEGENDA_SELEC = (
    "  LEGENDA",
    "  Seção    : Dimensões da seção tansversal  (seção retangular)",
    "  Área     : Área de concreto da seção transversal",
    "  NFer     : Número de ferros",
    "  PDD      : Pé-Direito Duplo (direções \"x\" e \"y\")",
    "             S: Sim       N: Não",
    "  As       : Área total de armadura utilizada",
    "  Taxa     : Taxa de Armadura da seção",
    "  Estr     : Bitola do estribo",
    "  C/       : Espaçamento do estribo",
    "  fck      : fck utilizado no lance",
    "  Cobr     : Cobrimento utilizado no lance",
    "  PP       : Pilar-Parede: (S) Sim    (N)Não",
    "  T        : Tensão de Cálculo (maior força normal de cálculo das combinações ELU) (kgf/cm2)",
    "  Lbd      : Índice de Esbeltez (Maior Lambda)",
    "  Ni       : Força Normal Admensional (Nsd / Ac*Fcd) (maior força normal de cálculo das combinações ELU)",
    "  2OrdM    : Método utilizado cálculo momento 2ªOrdem",
    "  ELOL     : Efeito Local (15.8.3)",
    "  KAPA     : Pilar Padrão com Rigidez Kapa Aproximada (15.8.3.3.3)",
    "  CURV     : Pilar Padrão com Curvatura Aproximada (15.8.3.3.2)",
    "  N,M,1/R  : Pilar Padrão Acoplado ao Diagrama N,M,1/r (15.8.3.3.4)",
    "  MetGerl  : Método Geral (15.8.3.2)",
)


def _cabecalho_listagem(ctx, titulo: str, agora=None) -> list[str]:
    """Cabeçalho das listagens como o do TQS: programa e título com a página, escritório/obra, projeto, data e hora."""
    import datetime as dt
    agora = agora or dt.datetime.now()
    obra = getattr(getattr(ctx, "projeto", None), "obra", None)
    nome = (getattr(obra, "nome", "") or getattr(ctx.edificio, "nome", "") or "").upper()[:50]
    cidade = " ".join(x for x in (getattr(obra, "cidade", ""), getattr(obra, "uf", "")) if x).upper()
    endereco = (getattr(obra, "endereco", "") or "").upper()[:60]
    edificio = (getattr(ctx.edificio, "nome", "") or "")[:60]
    return [f"{'Estructo Pilares':<26}{titulo:<48}Pg  1",
            f"{nome:<52}{cidade:>26}",
            f"{endereco:<78}",
            f"{edificio:<70}{agora:%d/%m/%y}",
            f"{'':<70}{agora:%H:%M:%S}",
            "-" * 78]


def _dimensoes(la) -> tuple[float, float]:
    try:
        b, h = la.secao.split("X")
        return float(b), float(h)
    except ValueError:
        return 0.0, 0.0


def _metodo_selec(la) -> str:
    if la.esbeltez and max(la.esbeltez) < LIMITES_LAMBDA[0] or not la.metodo:
        return "----"
    return f"ELOL {METODO_SELEC.get(la.metodo, la.metodo)}"


def listagem_selec(ctx, pavimento_id: str = "", agora=None) -> str:
    """PL.2: «SELEC - Seleção autom. de bitolas de pilares» no layout de texto do TQS (colunas e larguras da listagem
    de referência), com os lances do pavimento (ou todos). Valores do processamento; tf, cm, kgf/cm2."""
    sep = "-" * LARGURA_LISTAGEM
    linhas = _cabecalho_listagem(ctx, "SELEC - Seleção autom. de bitolas de pilares", agora)
    linhas += list(LEGENDA_SELEC) + ["-" * 79, "", f"**** {getattr(ctx.edificio, 'nome', '') or 'EDIFÍCIO'} ****"]
    g = ctx.grupo(rgp.PILARES)
    for k, el in enumerate(g.elementos if g is not None else (), 1):
        lances = lances_do_pavimento(ctx, el.elemento_id, pavimento_id)
        if not lances:
            continue
        nums = [la.numero for la in lances]
        linhas += [sep, f"{'PILAR:' + el.nome:<106}num:{k:>3} Lances:{min(nums):>3} à{max(nums):>4}", sep,
                   "Lance  Título         Seção         Área   NFer  Bitola PDD      As   Taxa  Estr   C/  PP  fck   "
                   "Cobr    T  Lbd    Ni  2OrdM",
                   "                       [cm]         [cm2]         [mm]  x y    [cm2]   [%]  [mm]  [cm]    (MPa)  "
                   "(cm)"]
        for la in reversed(lances):
            if la.rho is None:
                linhas.append(f"{la.numero:>4} {la.nivel[:10]:>10}  {la.secao}  NÃO DIMENSIONADO")
                continue
            fck, cob = _fck_e_cobrimento(ctx, el.elemento_id, la.numero)
            s = la.estribo.split("c/")[1].replace(",", ".") if la.estribo and "c/" in la.estribo else "0"
            b, h = _dimensoes(la)
            # larguras medidas na SELEC.LST do TQS (a linha montada aqui é igual, caractere a caractere, à de referência)
            linhas.append(
                f"{la.numero:>4} {la.nivel[:10]:>10}{b:>9.0f}.x{h:>4.0f}.{la.area * 1e4:>10.1f}{la.n_barras:>5}"
                f"{la.bitola:>8.1f}  N N{la.as_ * 1e4:>9.1f}{la.rho * 100:>6.2f}{la.phi_t or 0:>6.1f}{float(s):>6.1f}"
                f" {'S' if _parede(la) else 'N'}{fck or 0:>6.1f}{cob or 0:>7.1f}{_kgf_cm2(la.sigma):>6.1f}"
                f"{max(la.esbeltez) if la.esbeltez else 0:>4.0f}. {la.nu:.4f} {_metodo_selec(la):<12}")
    linhas.append(sep)
    return "\r\n".join(linhas) + "\r\n"


def pagina_listagem(texto: str, arquivo: str) -> str:
    """A listagem de texto na janela de Relatórios, em fonte de largura fixa, com o atalho para gravar o .LST."""
    return (f"<html><body><p><a href='acao:gravar_lst/{arquivo}'>Gravar {escape(arquivo)}</a></p>"
            f"<pre style=\"font-family: 'Consolas', 'Courier New', monospace; font-size: 9pt\">{escape(texto)}</pre>"
            "</body></html>")
