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

import math
from dataclasses import dataclass
from html import escape

from estructo import resultados_grupos as rgp
from estructo.desenho.montagem import chave_natural
from estructo.normas import materiais_6118 as pm6118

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
        if fck is not None:
            fck = pm6118.fck_da_classe(fck)        # D-2431: a classe, não o valor do cálculo em kgf/cm²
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
    if partes and partes[0] in LISTAGENS:                     # PL.2
        funcao, arquivo = LISTAGENS[partes[0]]
        return pagina_listagem(funcao(ctx, partes[1] if len(partes) > 1 else ""), arquivo)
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
    if partes and partes[0] in LISTAGENS:
        return [(TITULOS_LISTAGENS[partes[0]], None)]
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
    "             Nome da seção (seção qualquer)",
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
    "  PP       : S* :Pilar-Parede (Sim), mas Ast não atende o item 18.5 da NBR6118:2023",
    "  T        : Tensão de Cálculo (maior força normal de cálculo das combinações ELU) (kgf/cm2)",
    "  Lbd      : Índice de Esbeltez (Maior Lambda)",
    "  Ni       : Força Normal Admensional (Nsd / Ac*Fcd) (maior força normal de cálculo das combinações ELU)",
    "  2OrdM    : Método utilizado cálculo momento 2ªOrdem",
    "  ELOL     : Efeito Local (15.8.3)",
    "  ELZD     : Efeito Localizado (15.9.3)",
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


def _passo_do_estribo(la) -> float:
    """Espaçamento do estribo do lance em cm (0 sem estribo)."""
    return float(la.estribo.split("c/")[1].replace(",", ".")) if la.estribo and "c/" in la.estribo else 0.0


def marca_parede(la) -> str:
    """PL.6: coluna «PP» da SELEC: «N», «S» ou «S*» (pilar-parede cuja armadura transversal não chega, por metro de
    face, a 25 % da longitudinal por metro da maior face da lâmina: NBR 6118:2023, 18.5). Um ramo do estribo por face
    contra a metade das barras (D-2570)."""
    if not _parede(la):
        return "N"
    s = _passo_do_estribo(la) / 100.0
    transversal = math.pi * ((la.phi_t or 0.0) / 1000.0) ** 2 / 4 / s if s else 0.0
    longitudinal = (la.as_ or 0.0) / 2 / (max(_dimensoes(la)) / 100.0)
    return "S" if transversal >= 0.25 * longitudinal * (1 - 1e-6) else "S*"


# nome da seção qualquer na SELEC: o da forma do pilar, com até 4 letras (o TQS imprime o nome do catálogo da obra)
NOME_SECAO_QUALQUER = {"Em L": "L", "Em U": "U", "Em T": "T", "Poligonal": "POL", "Perfil": "PERF"}


def coluna_secao(la, forma: str) -> str:
    """PL.6: a coluna «Seção» da SELEC: «25.x  40.» no retângulo (e na circular, os dois diâmetros) e o nome entre
    apóstrofos na seção qualquer."""
    nome = NOME_SECAO_QUALQUER.get(forma)
    if nome is not None:
        return f"{'':8}'{nome:<4}'{'':2}"
    b, h = _dimensoes(la)
    return f"{b:>9.0f}.x{h:>4.0f}."


def _faixas_do_lance(ctx, pilar_id: str, numero: int) -> tuple:
    """As demandas das faixas do pilar-parede (15.9.3) verificadas no lance; vazio sem efeitos localizados."""
    proc = ctx.lance_processado(pilar_id, numero)
    return () if proc is None or proc.erro is not None else tuple(getattr(proc.resultado, "faixas", ()) or ())


def _metodo_selec(la, localizado: bool = False) -> str:
    if localizado:                                  # PL.6: as faixas da 15.9.3 usam a rigidez κ (15.8.3.3.3)
        return f"ELZD {METODO_SELEC['kappa_direto']}"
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
        forma = getattr(_pilar_do_modelo(ctx, el.elemento_id), "forma", "")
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
            # larguras medidas na SELEC.LST do TQS (a linha montada aqui é igual, caractere a caractere, à de referência)
            linhas.append(
                f"{la.numero:>4} {la.nivel[:10]:>10}{coluna_secao(la, forma)}{la.area * 1e4:>10.1f}{la.n_barras:>5}"
                f"{la.bitola:>8.1f}  N N{la.as_ * 1e4:>9.1f}{la.rho * 100:>6.2f}{la.phi_t or 0:>6.1f}{_passo_do_estribo(la):>6.1f}"
                f" {marca_parede(la):<2}{fck or 0:>5.1f}{cob or 0:>7.1f}{_kgf_cm2(la.sigma):>6.1f}"
                f"{max(la.esbeltez) if la.esbeltez else 0:>4.0f}. {la.nu:.4f} "
                f"{_metodo_selec(la, bool(_faixas_do_lance(ctx, el.elemento_id, la.numero))):<12}")
    linhas.append(sep)
    return "\r\n".join(linhas) + "\r\n"


def pagina_listagem(texto: str, arquivo: str, com_acao: bool = True) -> str:
    """A listagem de texto na janela de Relatórios, em fonte de largura fixa, com o atalho para gravar o .LST (sem
    ele no PDF exportado)."""
    acao = f"<p><a href='acao:gravar_lst/{arquivo}'>Gravar {escape(arquivo)}</a></p>" if com_acao else ""
    return (f"<html><body>{acao}"
            f"<pre style=\"font-family: 'Consolas', 'Courier New', monospace; font-size: 9pt\">{escape(texto)}</pre>"
            "</body></html>")


# --------------------------------------------------------------------------------------------- PL.2b: CARPIL
CAIXA_CARPIL = (
    "Os esforços listados a seguir são resultantes do",
    "cálculo da estrutura com pórtico espacial,",
    "listados exclusivamente para o caso de",
    "carregamento 1 (todas as forças verticais",
    "agindo simultaneamente)",
    "",
    "Os pilares são dimensionados com os esforços de",
    "todas as combinações do pórtico espacial; esta",
    "listagem serve para conferir as cargas verticais.",
    "",
    "As reações de apoio de todas as combinações estão",
    "na planta de cargas da fundação.",
)
CABECALHO_CARPIL = (
    "Pil  Ps Barr Cas  Mom Y   Mom Z  Normal      DeslXY   Mom Y   Mom Z  Normal      DeslXY",
    "                    Ini     Ini     Ini         Ini     Fim     Fim     Fim         Fim",
    "                    tfm     tfm     tf          cm      tfm     tfm     tf          cm",
)
LEGENDA_REACOES = (
    "Reações nos apoios - sistema GLOBAL",
    "A força X positiva empurra o apoio da esquerda para a direita",
    "O momento X positivo gira o apoio em torno do eixo X no sentido horário",
    "A força Y positiva empurra em planta o apoio de baixo para cima",
    "O momento Y positivo gira o apoio em torno do eixo Y no sentido horário",
    "A força Z positiva empurra o apoio de cima para baixo",
    "O momento Z positivo gira o apoio em torno do eixo Z no sentido horário",
    "=" * 71,
)


def angulo_local(pilar) -> int:
    """Ângulo (graus) do eixo local y da barra do pilar na CARPIL: 180° no pilar sem rotação (as listagens do TQS dão
    180ø nos pilares sem rotação, 225ø no girado de 45° e 270ø no de 90°), somado à rotação do pilar."""
    return round(180.0 + math.degrees(getattr(pilar, "angulo", 0.0) or 0.0)) % 360


def angulo_local_secao(pilar, secao) -> int:
    """Ângulo (graus) do eixo y local da CARPIL pela seção da barra do pórtico. Retangular e circular: `angulo_local`
    (180° + rotação). Poligonal (L, U, T e contorno livre; D-2380, hipótese pelas duas seções de referência): o TQS
    usa o eixo principal (critério «Eixo local do pilar: Paralelo/principal») e o y local fica no eixo principal de
    MAIOR inércia, 180° + a direção dele em planta, de 0 a 180° (obra-padrão no TQS V25: P1 em L de abas iguais
    225ø, o eixo de simetria a 45°; P5 em U aberto para baixo 270ø, o eixo de simetria vertical; nos dois, a inércia
    em torno do eixo de simetria é a maior). Inércia em torno do eixo a φ do y local, para o z local:
    I(φ) = Iy·cos²φ + Iz·sen²φ − 2·Iyz·senφ·cosφ (Iy = ∫z²dA, Iz = ∫y²dA, Iyz = ∫yz dA; Gere e Goodno, *Mechanics of
    Materials*, 8ª ed., 12.8, eixos rotacionados)."""
    if secao is None or getattr(secao, "forma", "") != "Poligonal":
        return angulo_local(pilar)

    def inercia(f):
        c, s = math.cos(f), math.sin(f)
        return secao.iy * c * c + secao.iz * s * s - 2.0 * secao.iyz * s * c
    th = secao.angulo_principal
    f = th if inercia(th) >= inercia(th + math.pi / 2) - 1e-12 * (secao.iy + secao.iz) else th + math.pi / 2
    phi = math.degrees((getattr(pilar, "angulo", 0.0) or 0.0) + f) % 180.0
    if phi >= 179.5:
        phi -= 180.0                     # a direção a 180° é a mesma a 0°: 180ø, não 0ø
    return round(180.0 + phi) % 360


def momentos_locais(mx: float, my: float, angulo_graus: float) -> tuple[float, float]:
    """(Mom Y, Mom Z) da CARPIL a partir de Mx e My globais (convenção do `EsforcoPilar`: ação do trecho de cima no de
    baixo). Eixos locais da barra: x ao longo do pilar, do topo (Ini) para a base (Fim), x = −Z; y em planta no ângulo
    α; z = x × y = (sen α, −cos α, 0). Mom Y = M·y, Mom Z = M·z (projeção do vetor momento nos eixos locais; Beer e
    Johnston, *Vector Mechanics for Engineers*, 3.11). Com α = 180°: Mom Y = −Mx e Mom Z = My, os sinais das
    listagens de referência (pilar de canto com a viga em +x dá Mom Z positivo no topo e a viga em +y, Mom Y positivo)."""
    a = math.radians(angulo_graus)
    c, s = math.cos(a), math.sin(a)
    return mx * c + my * s, mx * s - my * c


@dataclass(frozen=True)
class LinhaCarpil:
    pilar: str                  # nome
    angulo: int
    piso: int
    barra: int
    ini: tuple[float, float, float, float]      # Mom Y, Mom Z (tfm), Normal (tf), DeslXY (cm) no topo
    fim: tuple[float, float, float, float]      # o mesmo na base


@dataclass(frozen=True)
class ReacaoCarpil:
    pilar: str
    no: int
    forcas: tuple[float, ...]   # For X, For Y, For Z (tf), Mom X, Mom Y, Mom Z (tfm): ação do pilar no apoio


def _portico_caso1(portico):
    """(snapshot, resultados) do par do caso 1 do TQS: o pórtico enrijecido quando há (D-2237), senão o elástico."""
    outro = getattr(portico, "enrijecido", None)
    return outro if outro is not None else (portico[0], portico[1])


def dados_carpil(ctx, pavimento_id: str = "") -> tuple[list[LinhaCarpil], list[ReacaoCarpil], dict[int, float]]:
    """(linhas dos lances do topo para a base, pilar a pilar; reações; {piso: ΣN}) das cargas verticais (PP +
    Permanente + Variável, característicos) do pórtico guardado no processamento. Piso = ordem da cota do topo do
    lance entre os topos de todos os lances (0 = a base). Com `pavimento_id`, só os lances desse pavimento (as reações
    e a somatória continuam do edifício)."""
    from estructo.analitico import combinacoes as cm
    from estructo.tqs.comparar_pilares import combinacao_verticais
    port = getattr(getattr(ctx.resultado, "pilares", None), "portico", None)
    if not port:
        return [], [], {}
    snap, resultados = _portico_caso1(port)
    comb = combinacao_verticais(snap.casos)
    desl, _av = cm.deslocamentos_nodais(resultados, comb)
    ordem_no = {n.id: k for k, n in enumerate(snap.nos, 1)}
    ordem_barra = {b.id: k for k, b in enumerate(snap.barras, 1)}
    est = {(e.pilar, e.lance, e.estacao): e for e in cm.esforcos_de_pilares(snap, resultados, [comb])
           if e.estacao in ("topo", "base")}
    barras = cm._barras_de_pilar(snap)
    piso_da_cota = {z: k for k, z in enumerate(_topos_dos_lances(snap), 1)}
    modelo = {p.id: p for p in getattr(ctx.edificio, "pilares", ())}
    nomes = {p.id: p.nome for p in modelo.values()}
    secoes = {sc.id: sc for sc in snap.secoes}

    def xy(no):
        try:
            u = desl(no)
        except KeyError:
            return 0.0
        return math.hypot(u[0], u[1]) * 100.0

    linhas, somas = [], {}
    por_pilar: dict[str, list] = {}
    for (pid, lance), bs in barras.items():
        por_pilar.setdefault(pid, []).append((lance, bs))
    base_do_pilar = {}
    for pid in sorted(por_pilar, key=lambda p: chave_natural(nomes.get(p, p))):
        ls = sorted(por_pilar[pid], key=lambda t: snap.no(t[1][0].no_i).z, reverse=True)
        base_do_pilar[pid] = ls[-1][1][0].no_i
        for lance, bs in ls:
            ang = angulo_local_secao(modelo.get(pid), secoes.get(bs[-1].secao_id))
            topo, base = est.get((pid, lance, "topo")), est.get((pid, lance, "base"))
            if topo is None or base is None:
                continue
            piso = piso_da_cota[round(snap.no(bs[-1].no_j).z, 3)]
            somas[piso] = somas.get(piso, 0.0) + _tf(topo.N)
            if pavimento_id and lance.partition("#")[0] != pavimento_id:
                continue
            pontas = []
            for e, no in ((topo, bs[-1].no_j), (base, bs[0].no_i)):
                my_, mz_ = momentos_locais(e.Mx, e.My, ang)
                pontas.append((_tf(my_), _tf(mz_), _tf(e.N), xy(no)))
            linhas.append(LinhaCarpil(nomes.get(pid, pid), ang, piso, ordem_barra[bs[-1].id], *pontas))
    reacoes = []
    for pid, no in base_do_pilar.items():
        partes = [(resultados[n].reacoes.get(no), f) for n, f in comb.parcelas]
        if all(r is None for r, _f in partes):
            continue                                       # pilar que nasce em viga: sem apoio
        r = [0.0] * 6
        for v, f in partes:
            if v is not None:
                r = [a + f * x for a, x in zip(r, v)]
        # a ação do pilar no apoio é a reação do apoio na estrutura com o sinal trocado (3.ª lei de Newton); a força Z
        # da listagem é positiva para baixo («empurra o apoio de cima para baixo»), então fica com o sinal da reação
        acao = [-_tf(x) for x in r]
        acao[2] = -acao[2]
        reacoes.append(ReacaoCarpil(nomes.get(pid, pid), ordem_no.get(no, 0), tuple(acao)))
    if reacoes:
        somas[0] = sum(r.forcas[2] for r in reacoes)
    return linhas, reacoes, somas


@dataclass(frozen=True)
class CargaTransicao:
    viga: str
    pilar: str
    piso: int                  # o piso da viga (o topo dos lances que chegam a ela)
    carga: float               # tf, normal do caso 1 na base do pilar que nasce na viga (pórtico)
    estimada: float | None     # tf, a que a grelha do piso recebeu do pilar; None sem a grelha no processamento


def cargas_de_transicao(ctx) -> list[CargaTransicao]:
    """PL.6: a tabela «Cargas nas vigas de transição» da CARPIL: para cada pilar que nasce em viga, a normal do caso 1
    (as cargas verticais) na base do primeiro lance, no pórtico que a listagem imprime, e a carga com que a grelha do
    piso foi calculada (`pilares_nascendo.carregar`)."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import trechos_do_pilar
    from estructo.tqs.comparar_pilares import combinacao_verticais
    port = getattr(getattr(ctx.resultado, "pilares", None), "portico", None)
    if not port or ctx.edificio is None:
        return []
    snap, _resultados = _portico_caso1(port)
    normais = pn.normais_do_portico(ctx.edificio, port)
    parcelas = combinacao_verticais(snap.casos).parcelas
    topos = _topos_dos_lances(snap)
    saida = []
    for pilar in ctx.edificio.pilares:
        if getattr(pilar, "nasce_em", "") != "Viga" or pilar.id not in normais:
            continue
        base = trechos_do_pilar(ctx.edificio, pilar)[0].base
        pav = next(p for p in ctx.edificio.pavimentos if p.id == base.pavimento_id)
        centro = pn.centro_da_base(ctx.edificio, pilar)
        vigas = []
        for v in pav.vigas:
            eixo = pt.ler(v, base.pavimento_id, base.indice)
            d = pn._distancia_ao_eixo([tuple(map(float, q)) for q in eixo.pontos], centro)
            if d <= float(eixo.b) / 2 + 1e-3:
                vigas.append((d, v.nome))
        if not vigas:
            continue                                # o processamento já avisou: nenhuma viga sob o pilar
        carga = sum(f * normais[pilar.id].get(caso, 0.0) for caso, f in parcelas)
        grelha = (getattr(ctx.resultado, "vigas", None) or {}).get(base.pavimento_id)
        estimada = None
        if grelha is not None:
            na_grelha = [c for c in grelha.snapshot.cargas_concentradas if c.origem and
                         c.origem[0].elemento_id == pilar.id]
            if na_grelha:
                fator = dict(parcelas)
                estimada = _tf(sum(-c.forca[2] * fator.get(c.caso, 0.0) for c in na_grelha))
        cota = next((z for z in topos if abs(z - base.cota) < 0.05), None)
        saida.append(CargaTransicao(min(vigas)[1], pilar.nome, topos.index(cota) + 1 if cota is not None else 0,
                                    _tf(carga), estimada))
    return sorted(saida, key=lambda c: (chave_natural(c.viga), chave_natural(c.pilar)))


def _numero_do_nome(nome: str) -> str:
    """«V5» → «5» e «P16» → «16», como o TQS imprime; outro nome («VA», «V5A») sai inteiro."""
    return nome[1:] if nome[:1] in "VP" and nome[1:].isdigit() else nome


def linha_transicao(c: CargaTransicao) -> str:
    estimada = f"{c.estimada:.2f}" if c.estimada is not None else "-"
    return f"{_numero_do_nome(c.viga):>4}{_numero_do_nome(c.pilar):>8}{c.piso:>7}{1:>6}{c.carga:>15.2f}{estimada:>12}"


CABECALHO_TRANSICAO = (
    "Cargas nas vigas de transição",
    "=" * 68,
    " Viga   Pilar   Piso  Caso          Carga     Estimada no cálculo",
    f"{'':37}tf       dos pisos/vigas/grelha",
    "",
)


def _topos_dos_lances(snap) -> list[float]:
    """Cotas dos topos dos lances do pórtico, de baixo para cima: o piso k da CARPIL é o k-ésimo."""
    from estructo.analitico import combinacoes as cm
    return sorted({round(snap.no(bs[-1].no_j).z, 3) for bs in cm._barras_de_pilar(snap).values()})


def linha_carpil(ln: LinhaCarpil, primeira: bool) -> str:
    """Uma linha da tabela de esforços: o ângulo só na primeira linha do pilar; larguras medidas na listagem de
    referência (a linha montada com os mesmos números é igual, caractere a caractere)."""
    prefixo = f"{ln.angulo}ø".rjust(4) if primeira else " " * 4
    return (prefixo + f"{ln.piso:>3}{ln.barra:>5}{1:>3}" + "".join(f"{v:>8.2f}" for v in ln.ini[:3])
            + f"{ln.ini[3]:>12.2f}" + "".join(f"{v:>8.2f}" for v in ln.fim[:3]) + f"{ln.fim[3]:>12.2f}")


def linha_reacao(r: ReacaoCarpil) -> str:
    return f"{r.pilar:<15}{r.no:>6}{1:>6}" + "".join(f"{v:>8.2f}" for v in r.forcas)


def listagem_carpil(ctx, pavimento_id: str = "", agora=None) -> str:
    """PL.2b: «Relatório de esforços de pórtico em vigas e pilares» (CARPIL) no layout de texto da listagem de
    referência: o caso 1 (todas as cargas verticais), esforços nos eixos locais do topo (Ini) e da base (Fim) de cada
    lance, a somatória das normais por piso e as reações nos apoios. tf, tfm e cm."""
    import datetime as dt
    agora = agora or dt.datetime.now()
    linhas_, reacoes, somas = dados_carpil(ctx, pavimento_id)
    port = getattr(getattr(ctx.resultado, "pilares", None), "portico", None)
    avisos = list(port[3]) if port and len(port) > 3 else []
    obra = getattr(getattr(ctx, "projeto", None), "obra", None)
    edificio = getattr(ctx.edificio, "nome", "") or ""
    t = ["Mensagens do processamento do pórtico", "=" * 37, ""]
    import textwrap
    t += [ln for a in avisos for ln in textwrap.wrap(f"****** AVISO: {a}", 110, subsequent_indent=" " * 14)] \
        or ["Nenhuma mensagem."]
    t += ["", "", "", "", f"{'':9}{'=' * 49}{'':11}", f"{'':33}ATENÇÃO{'':29}", f"{'':9}{'=' * 49}{'':11}", " " * 69]
    t += [f"{'':9}{x:<60}" for x in CAIXA_CARPIL]
    t += [" " * 69, f"{'':9}{'=' * 49}{'':11}", ""]
    t += ["-" * 78, "              Relatorio de esforcos de portico em vigas e pilares",
          f"    Estructo              Pilares               {agora:%d/%m/%y %H:%M:%S}",
          edificio, (getattr(obra, "nome", "") or "").upper(), (getattr(obra, "endereco", "") or "").upper(), "-" * 78,
          "", "", f"Pórtico...... {edificio}", "Projeto......    1", f"Título 1 .... {getattr(obra, 'nome', '') or ''}",
          f"Título 2..... {edificio}", "", "",
          "Casos de carregamentos - Pilares", "=" * 32, "",
          "  1  'Todas permanentes e acidentais dos pavimentos'", "", "",
          "Esforços em pilares - sistema LOCAL", "=" * 35, ""]
    t += list(CABECALHO_CARPIL)
    anterior = None
    for ln in linhas_:
        if ln.pilar != anterior:
            t.append(ln.pilar)
        t.append(linha_carpil(ln, ln.pilar != anterior))
        anterior = ln.pilar
    t += ["", "", "Somatória de forças normais nas bases dos pilares", "(Não inclui outras cargas no baldrame)",
          "=" * 49, "", "        Piso  Caso  Força tf", ""]
    for piso in sorted(somas, reverse=True):
        t += [f"{piso:>12}{1:>6}{somas[piso]:>12.2f}", ""]
    t += list(LEGENDA_REACOES) + ["", " Pil               Nó    Cas  For X   For Y   For Z   Mom X   Mom Y   Mom Z",
                                  "                               tf      tf      tf      tfm     tfm     tfm", ""]
    for r in sorted(reacoes, key=lambda r: chave_natural(r.pilar)):
        t.append(linha_reacao(r))
    transicao = cargas_de_transicao(ctx)
    if transicao:                                                                       # PL.6
        t += ["", *CABECALHO_TRANSICAO, *(linha_transicao(c) for c in transicao)]
    t += ["", "", ""]
    return "\r\n".join(t) + "\r\n"


# PL.2: as listagens de texto: endereço → (função(ctx, pavimento), arquivo .LST)
LISTAGENS = {"selec": (listagem_selec, "SELEC.LST"), "carpil": (listagem_carpil, "CARPIL.LST")}
TITULOS_LISTAGENS = {"selec": "SELEC - Seleção de bitolas", "carpil": "CARPIL - Esforços do pórtico nos pilares"}


def texto_da_listagem(partes: list[str], ctx) -> str:
    """O texto do .LST da página `tqs/<listagem>[/pav]` (sem o «tqs»), ou "" se a página não é listagem."""
    if not partes or partes[0] not in LISTAGENS:
        return ""
    return LISTAGENS[partes[0]][0](ctx, partes[1] if len(partes) > 1 else "")


# --------------------------------------------------------------------------------------------- PL.4: exportar
# Pedido do Eng. Rodrigo (15/12/2026 15h54 UTC): «possibilite exportar os relatórios em PDF e TXT», «ao clicar com o
# direito na árvore». O relatório de pilares sai inteiro (a lista, cada pilar e a análise local de cada lance); as
# listagens saem como o .LST.
def _corpo(html: str) -> str:
    ini, fim = html.find("<body>"), html.rfind("</body>")
    return html[ini + 6:fim] if ini >= 0 and fim > ini else html


def paginas_para_exportar(pagina: str, ctx) -> list[tuple[str, str]]:
    """[(título, HTML)] da página `tqs/…` com tudo o que ela abre: no relatório de pilares, a lista e uma página por
    pilar (a armadura, o cisalhamento e a análise local dos lances do pavimento); na listagem, o texto sem o atalho
    de gravar."""
    partes = pagina.split("/")[1:]
    pav = partes[1] if len(partes) > 1 else ""
    if partes and partes[0] in LISTAGENS:
        funcao, arquivo = LISTAGENS[partes[0]]
        return [(TITULOS_LISTAGENS[partes[0]], pagina_listagem(funcao(ctx, pav), arquivo, com_acao=False))]
    saida = [("Pilares", pagina_pilares(ctx, pav))]
    g = ctx.grupo(rgp.PILARES)
    for el in (g.elementos if g is not None else ()):
        lances = lances_do_pavimento(ctx, el.elemento_id, pav)
        if not lances:
            continue
        corpo = _corpo(pagina_pilar(ctx, el.elemento_id, pav))
        for la in reversed(lances):
            corpo += (f"<h2>Análise Local - Lance {la.numero}</h2>"
                      + _corpo(pagina_lance(ctx, el.elemento_id, la.numero, pav)).replace("<h2>Análise Local</h2>", ""))
        saida.append((f"Pilar {el.nome}", _pagina(corpo)))
    return saida


def texto_para_exportar(pagina: str, ctx) -> str:
    """O TXT da página `tqs/…`: a listagem como o .LST; o relatório, página por página, com as tabelas em colunas de
    largura fixa (CR LF, como as listagens)."""
    partes = pagina.split("/")[1:]
    if partes and partes[0] in LISTAGENS:
        return texto_da_listagem(partes, ctx)
    blocos = []
    for titulo, html in paginas_para_exportar(pagina, ctx):
        blocos.append(html_para_texto(html, titulo))
    return "\r\n".join(blocos).replace("\r\n", "\n").replace("\n", "\r\n")


def html_para_texto(html: str, titulo: str = "") -> str:
    """O HTML das páginas do relatório em texto: títulos sublinhados, tabelas em colunas (cabeçalho de duas linhas
    com colspan vira uma linha só, com o grupo antes do subtítulo), notas em linhas soltas. Imagens (barras, ícones)
    saem fora."""
    from html.parser import HTMLParser

    class _Leitor(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.saida: list = []          # ("titulo", texto) | ("tabela", linhas) | ("texto", texto)
            self.tabela = None
            self.linha = None
            self.celula = None
            self.texto = None
            self.sub = False

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "table":
                self.tabela = []
            elif tag == "tr" and self.tabela is not None:
                self.linha = []
            elif tag in ("td", "th") and self.linha is not None:
                self.celula = {"texto": "", "colspan": int(a.get("colspan") or 1),
                               "rowspan": int(a.get("rowspan") or 1), "th": tag == "th"}
            elif tag in ("h2", "p", "pre"):
                self.texto = ""
            elif tag in ("sub",):
                self.sub = True
            elif tag == "br" and self.texto is not None:
                self.texto += "\n"

        def handle_endtag(self, tag):
            if tag in ("td", "th") and self.celula is not None:
                self.linha.append(self.celula)
                self.celula = None
            elif tag == "tr" and self.linha is not None:
                self.tabela.append(self.linha)
                self.linha = None
            elif tag == "table" and self.tabela is not None:
                self.saida.append(("tabela", self.tabela))
                self.tabela = None
            elif tag in ("h2", "p", "pre") and self.texto is not None:
                self.saida.append(("titulo" if tag == "h2" else "texto", self.texto))
                self.texto = None
            elif tag == "sub":
                self.sub = False

        def handle_data(self, data):
            if self.celula is not None:
                self.celula["texto"] += data
            elif self.texto is not None:
                self.texto += data

    leitor = _Leitor()
    leitor.feed(html)
    linhas = [titulo, "=" * len(titulo), ""] if titulo else []
    for tipo, conteudo in leitor.saida:
        if tipo == "titulo":
            linhas += ["", conteudo.strip(), "-" * len(conteudo.strip())]
        elif tipo == "texto":
            linhas += [x.rstrip() for x in conteudo.strip("\n").split("\n")]
        else:
            linhas += _tabela_em_texto(conteudo) + [""]
    return "\n".join(linhas).rstrip() + "\n"


def _tabela_em_texto(tabela: list[list[dict]]) -> list[str]:
    """Grade de texto da tabela, colunas de largura fixa: o cabeçalho mantém as linhas dele (o grupo com colspan
    centrado sobre as colunas que abrange, como na tela; o rowspan ocupa a primeira linha), o corpo alinhado à
    direita; a célula de rowspan do corpo aparece só na primeira linha."""
    linhas: list[list[tuple[int, int, str]]] = []     # (coluna inicial, colunas abrangidas, texto)
    ocupado: set[tuple[int, int]] = set()
    cab = 0
    for i, linha in enumerate(tabela):
        if all(c["th"] for c in linha):
            cab = i + 1
        j, celulas = 0, []
        for c in linha:
            while (i, j) in ocupado:
                j += 1
            celulas.append((j, c["colspan"], " ".join(c["texto"].split())))
            for di in range(1, c["rowspan"]):
                for dj in range(c["colspan"]):
                    ocupado.add((i + di, j + dj))
            j += c["colspan"]
        linhas.append(celulas)
    n = max((j + k for ls in linhas for j, k, _t in ls), default=0)
    largura = [0] * n
    for ls in linhas:
        for j, k, t in ls:
            if k == 1:
                largura[j] = max(largura[j], len(t))
    for ls in linhas:                                   # o grupo mais largo que as colunas alarga a última
        for j, k, t in ls:
            if k > 1:
                falta = len(t) - (sum(largura[j:j + k]) + 2 * (k - 1))
                if falta > 0:
                    largura[j + k - 1] += falta
    saida = []
    for i, ls in enumerate(linhas):
        partes = {j: (k, t) for j, k, t in ls}
        col, linha = 0, []
        while col < n:
            k, t = partes.get(col, (1, ""))
            w = sum(largura[col:col + k]) + 2 * (k - 1)
            linha.append(t.center(w) if i < cab else t.rjust(w))
            col += k
        saida.append("  ".join(linha).rstrip())
        if i == cab - 1:
            saida.append("  ".join("-" * w for w in largura))
    return saida


def titulo_da_pagina(pagina: str) -> str:
    partes = pagina.split("/")[1:]
    if partes and partes[0] in LISTAGENS:
        return TITULOS_LISTAGENS[partes[0]]
    return "Relatório de pilares"


def nome_do_arquivo(pagina: str, ctx) -> str:
    """Nome sugerido do arquivo exportado: SELEC/CARPIL ou «Relatorio-pilares», com o pavimento («-Tipo»)."""
    partes = pagina.split("/")[1:]
    base = partes[0].upper() if partes and partes[0] in LISTAGENS else "Relatorio-pilares"
    pav = partes[1] if len(partes) > 1 else ""
    nome = next((p.nome for p in getattr(ctx.edificio, "pavimentos", ()) if p.id == pav), "")
    limpo = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in nome).strip().replace(" ", "-")
    return f"{base}-{limpo}" if limpo else base


# --------------------------------------------------------------------------------------------- PL.3: LISPIL
TF_CM_POR_KNM = 100.0 / G          # 1 kN·m = 100/9,80665 tf·cm
LINHA_LISPIL = "+----.-----.-----.---.---.----.----.---.---.---.------.---.------.--------.--------+------------.--------------.---------------."
CAB_LISPIL = ("LANCE B(cm) H(cm) ROS SEL BITL BITE  Nb NbH NbB AS(cm)  RO ASnec | LBDALM   LAMBDA | FNd (tf)     Mxd (tf,cm)"
              "      Myd (tf,cm) |")
TRACO_LISPIL = "|____._____._____.___.___.____.____.___.___.___.______.___.______|________.________|____________.______________._______________|"
PONTOS_LISPIL = "|...|...|....|....|...|...|...|......|...|......|........|........|............|..............|...............|"
LARGURA_LISPIL = len(TRACO_LISPIL)
NOTA_LISPIL = (
    " **Nota A**: ",
    "  A combinação listada é a que governa o arranjo adotado no lance: a de maior relação Sd/Rd entre todas as",
    "  combinações e seções verificadas (topo, meio e base). Cada linha do lance é o arranjo mais leve que passa",
    "  com aquela bitola; a linha marcada com «L.» é a do arranjo adotado no detalhamento.",
)


@dataclass(frozen=True)
class OpcaoBitola:
    bitola: float              # mm
    estribo: float             # mm
    nb: int
    nb_h: int                  # barras na face de comprimento H (cantos incluídos)
    nb_b: int                  # barras intermediárias na face de comprimento B
    as_cm2: float
    rho: float                 # %


@dataclass(frozen=True)
class LanceLispil:
    numero: int
    nivel: str
    b: float                   # cm
    h: float                   # cm
    opcoes: tuple              # OpcaoBitola, das bitolas que passam
    adotada: int               # índice em `opcoes` do arranjo adotado (-1 se nenhuma coincide)
    as_nec: float              # cm²
    lambda_1: float | None
    lam: float | None
    fnd: float                 # tf
    mxd: float                 # tf·cm
    myd: float                 # tf·cm
    combinacao: int            # número da combinação que governa
    caso: int = 0              # caso do pórtico da linha «CASO PÓRTICO» (0 = o mesmo número da combinação)
    sel: tuple | None = None   # (nº de barras, ρ %) do arranjo adotado: SEL e ROS na linha «L.» (None: os da linha)
    localizados: bool = False  # PL.6: pilar-parede com efeitos localizados (15.9.3): sem As,nec nem esforços na linha


def _opcoes_do_lance(ctx, pilar, lance_id: str):
    from estructo.pilares.opcoes import opcoes_dos_criterios
    return opcoes_dos_criterios(getattr(ctx.projeto, "criterios", ()) or (), ctx.edificio.norma,
                                edificio=ctx.edificio.id, pavimento=lance_id.partition("#")[0], elemento=pilar.id)


def estribo_da_bitola(phi_l: float, op) -> float:
    """φt da linha da bitola: o menor das bitolas de estribo dos critérios com φt ≥ máx(5 mm; φℓ/4) (NBR 6118:2023,
    18.4.3) e, com o critério da tabela do escritório (D-2062), nunca abaixo dela."""
    from estructo.pilares.transversal import estribo_minimo_da_tabela
    minimo = max(5.0, phi_l / 4.0)
    if getattr(op, "estribo_tabela", False):
        minimo = max(minimo, estribo_minimo_da_tabela(phi_l))
    return min((t for t in getattr(op, "bitolas_estribo", (5.0, 6.3, 8.0, 10.0)) if t >= minimo - 1e-9),
               default=minimo)


def arranjo_equivalente(secao, b: float, h: float, as_nec: float, bitola: float, op, cobrimento: float,
                        nd: float, restricao=None) -> OpcaoBitola | None:
    """O arranjo equivalente da bitola (a linha da LISPIL): o mais leve do catálogo de arranjos retangulares que cabem
    (espaçamento livre mínimo, 18.4.2.2) com As ≥ As,nec e que passa nas regras de detalhamento do arranjo
    (`verificacao.verificar_arranjo` sem as seções: nº mínimo de barras, barra em cada vértice, espaçamento máximo,
    As,mín e As,máx; 17.3.5.3 e 18.4.2). Sem dimensionar de novo: o As,nec é o do lance processado. b, h e cobrimento
    em m, as_nec em m². `restricao`: (seção armada) → motivo ou None, as faixas do pilar-parede (15.9.3; PL.6)."""
    from dataclasses import replace

    from estructo.pilares.arranjos import catalogo_retangular
    from estructo.pilares.verificacao import verificar_arranjo
    phi_t = estribo_da_bitola(bitola, op)
    for arr in catalogo_retangular(b, h, bitolas=(bitola,), cobrimento=cobrimento, estribo_mm=phi_t):
        if arr.area < as_nec - 1e-12:
            continue
        sec = replace(secao, barras=arr.barras(b, h, cobrimento=cobrimento, estribo_mm=phi_t))
        det = verificar_arranjo(sec, [("Nd", nd, 0.0, 0.0)], emenda_traspasse=op.emenda_traspasse,
                                cobrimento=cobrimento, estribo_mm=phi_t, aproveitamento=False,
                                fator_vertice=op.fator_vertice, taxa_maxima=op.taxa_maxima)
        if all(v.ok for v in det) and (restricao is None or restricao(sec) is None):
            return OpcaoBitola(bitola, phi_t, arr.n_barras, arr.ny, arr.nx - 2, arr.area * 1e4,
                               arr.area / (b * h) * 100.0)
    return None


def _as_nec_no_processo(escolha):
    from estructo.pilares.as_necessario import as_necessario
    try:
        return as_necessario(escolha).as_nec * 1e4
    except (ValueError, ArithmeticError, AttributeError):
        return None


def _rodar(tarefas: list[tuple], edificio, processos: int) -> list:
    """[(função, argumentos)] em `processos` processos de trabalho (os mesmos do dimensionamento), na ordem; um só
    processo (ou uma tarefa) roda aqui mesmo."""
    from estructo.pilares import dimensionamento as dm
    if processos <= 1 or len(tarefas) <= 1:
        antes = dm._EDIFICIO_DO_PROCESSO
        dm._EDIFICIO_DO_PROCESSO = edificio
        try:
            return [f(*a) for f, a in tarefas]
        finally:
            dm._EDIFICIO_DO_PROCESSO = antes
    from concurrent.futures import ProcessPoolExecutor

    from estructo.processos_trabalho import limitar_fios_de_algebra
    limitar_fios_de_algebra()
    with ProcessPoolExecutor(min(processos, len(tarefas)), initializer=dm._iniciar_processo,
                             initargs=(edificio,)) as ex:
        futuros = [ex.submit(f, *a) for f, a in tarefas]
        return [fu.result() for fu in futuros]


def dados_lispil_todos(ctx, pavimento_id: str = "", processos: int | None = None) -> dict:
    """{pilar_id: ([LanceLispil do topo para a base], opções)} dos pilares com lance no pavimento (todos, sem ele).
    Sem dimensionar de novo (Eng. Rodrigo, 15/12/2026: a listagem mostra o arranjo equivalente): do processamento
    global vêm o arranjo adotado, as seções verificadas e a combinação que governa; o As,nec (`as_necessario`, a
    única conta, em paralelo nos processos de trabalho do global) dá o arranjo equivalente de cada bitola. Guardado
    no contexto (a página, o .LST e a exportação usam o mesmo)."""
    guardados = ctx.__dict__.setdefault("_lispil", {})
    if pavimento_id in guardados:
        return guardados[pavimento_id]
    if processos is None:
        from estructo.execucao_global import processos_disponiveis
        processos = processos_disponiveis()
    g = ctx.grupo(rgp.PILARES)
    # PL.3b (Eng. Rodrigo, 15/12/2026: «pode incluir a criação do relatório no processamento global»): os lances já
    # montados no global ficam no resultado (`ResultadoGlobal.lispil`, (pilar, lance) → (LanceLispil, opções)).
    feitos = getattr(ctx.resultado, "lispil", None)
    feitos = feitos if isinstance(feitos, dict) else {}
    pedidos, tarefas, ordem = [], [], []
    for el in (g.elementos if g is not None else ()):
        pilar = _pilar_do_modelo(ctx, el.elemento_id)
        if pilar is None:
            continue
        for la in reversed(lances_do_pavimento(ctx, el.elemento_id, pavimento_id)):
            chave = (el.elemento_id, la.numero)
            if chave in feitos:
                ordem.append(chave)
                continue
            proc = ctx.lance_processado(el.elemento_id, la.numero)
            if proc is None or proc.erro is not None:
                continue
            op = _opcoes_do_lance(ctx, pilar, proc.lance_id)
            pedidos.append((el.elemento_id, la, proc, op, len(tarefas)))
            ordem.append(chave)
            tarefas.append((_as_nec_no_processo, (proc.resultado.escolha,)))
    resultados = _rodar(tarefas, ctx.edificio, processos)
    combs = _combinacoes(ctx) if pedidos else {}
    novos: dict = {}
    for pid, la, proc, op, k0 in pedidos:
        r0 = proc.resultado
        as_nec = resultados[k0]
        as_nec = as_nec if as_nec is not None else la.as_ * 1e4
        secao = r0.escolha.secao
        ext = secao.extremos()
        bx, hy = float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())
        nd = max((v.secao.n for v in r0.escolha.resultado.verificadas), default=0.0)
        _fck, cob = _fck_e_cobrimento(ctx, pid, la.numero)
        arr0 = r0.escolha.arranjo
        faixas = tuple(getattr(r0, "faixas", ()) or ())
        filtro = None
        if faixas:                                  # PL.6: a linha só diz «passa» se as faixas da 15.9.3 passam
            from estructo.pilares.dimensionamento import filtro_do_lance
            filtro = filtro_do_lance(_pilar_do_modelo(ctx, pid), proc.lance_id, faixas, secao.concreto)
        linhas, adotada = [], -1
        for bit in sorted(op.bitolas):
            try:
                o = arranjo_equivalente(secao, bx, hy, as_nec / 1e4, bit, op, (cob or 3.0) / 100.0, nd,
                                        restricao=filtro)
            except (ValueError, ArithmeticError):
                o = None
            if o is None:
                continue
            if bit == getattr(arr0, "bitola_mm", None):
                adotada = len(linhas)
            linhas.append(o)
        sec = r0.escolha.resultado.governante().secao
        # λ1 da 15.8.2 da combinação que governa (as seções com 2ª ordem guardam a análise de esbeltez; topo e base não)
        dirs = [d.esbeltez for v in r0.escolha.resultado.verificadas if v.secao.combinacao == sec.combinacao
                for d in v.secao.direcoes if d.esbeltez is not None]
        maior = max(dirs, key=lambda e: e.lam, default=None)
        lam = max(la.esbeltez) if la.esbeltez else (maior.lam if maior else None)
        b, h = _dimensoes(la)
        lance = LanceLispil(la.numero, la.nivel, b, h, tuple(linhas), adotada, as_nec,
                            maior.lambda_1 if maior else None, lam,
                            _tf(sec.n), round(sec.mx * TF_CM_POR_KNM, 1) + 0.0, round(sec.my * TF_CM_POR_KNM, 1) + 0.0,
                            combs.get(sec.combinacao.replace(" (VTN)", ""), (0, ""))[0],
                            sel=(arr0.n_barras, la.rho * 100.0) if la.rho is not None else None,
                            localizados=bool(faixas))
        novos[(pid, la.numero)] = (lance, op)
    if novos and ctx.resultado is not None and hasattr(ctx.resultado, "lispil"):
        ctx.resultado.lispil.update(novos)
    saida: dict = {}
    for chave in ordem:
        lance, op = novos[chave] if chave in novos else feitos[chave]
        ls, _op = saida.setdefault(chave[0], ([], op))
        ls.append(lance)
    guardados[pavimento_id] = saida
    return saida


def lispil_no_global(edificio, resultado, processos: int = 1) -> dict:
    """PL.3b: monta no processamento global a LISPIL de todos os lances (`dados_lispil_todos` sem pavimento) e a
    guarda em `resultado.lispil`; a página, o .LST e a exportação de cada pavimento só leem."""
    from estructo import relatorios_resultados as rr
    ctx = rr.Contexto(edificio, resultado)
    dados_lispil_todos(ctx, "", processos)
    return resultado.lispil


def dados_lispil(ctx, pilar_id: str, pavimento_id: str = "") -> tuple[list[LanceLispil], object]:
    """Os lances do pilar na LISPIL (do topo para a base) e as opções dele (`dados_lispil_todos`)."""
    return dados_lispil_todos(ctx, pavimento_id).get(pilar_id, ([], None))


def linhas_lance_lispil(la: LanceLispil) -> list[str]:
    """As linhas de um lance: uma por bitola que passa; a do arranjo adotado leva «L.», o número, B, H, ROS e SEL; a
    primeira leva LBDALM, LAMBDA e os esforços; a segunda, a combinação; a terceira, a chamada da nota. Larguras medidas
    na listagem de referência (a linha montada com os mesmos números é igual, caractere a caractere)."""
    sel = la.opcoes[la.adotada] if 0 <= la.adotada < len(la.opcoes) else None
    direita = [f"{la.lambda_1 or 0:>7.1f}{la.lam or 0:>8.1f}  |{la.fnd:>8.1f}{la.mxd:>14.1f}{la.myd:>15.1f}     |",
               f"{'':17}|   CASO PÓRTICO ={la.caso or la.combinacao:>4} (COMBINAÇÃO={la.combinacao:>4})   |",
               f"{'':17}|  **VER NOTA (A)**{'':24}|"]
    if la.localizados:                              # PL.6: como o TQS, só a chamada dos efeitos localizados
        direita = [f"{la.lambda_1 or 0:>7.1f}{la.lam or 0:>8.1f}  |EFEITOS LOCALIZADOS: ESF PÓRTICO ESPACIAL |"]
    linhas = []
    for k, o in enumerate(la.opcoes or (None,)):
        if o is not None and k == la.adotada and sel is not None:
            n_sel, ros = la.sel if la.sel is not None else (sel.nb, sel.rho)
            ini = f"L.{la.numero:>3}{la.b:>6.1f}{la.h:>6.1f}{ros:>4.1f}{n_sel:>4}"
        else:
            ini = " " * 25
        meio = (f"{o.bitola:>5.1f}{o.estribo:>5.1f}{o.nb:>4}{o.nb_h:>4}{o.nb_b:>4}{o.as_cm2:>7.2f}{o.rho:>4.1f}"
                + (f"{'':7}" if la.localizados else f"{la.as_nec:>7.2f}")) if o is not None else f"{'SEM ARRANJO':^40}"
        lado = direita[k] if k < len(direita) else f"{'':17}|{'':42}|"
        linhas.append(f"|{ini}{meio}|{lado}")
    for k in range(len(linhas), len(direita)):
        linhas.append(f"|{'':65}|{direita[k]}")
    return linhas


def _valores_criterios(op, fck: float, cob: float) -> list[str]:
    gc = getattr(op, "gama_c", 1.4)
    gs = getattr(op, "gama_s", 1.15)
    tx_max = getattr(op, "taxa_maxima", 0.08) * 100
    tx_min = getattr(op, "taxa_minima", 0.004) * 100
    return [f"| VALORES CÁLCULOS DEFINIDOS ARQUIVO CRITÉRIOS".ljust(LARGURA_LISPIL - 1) + "|",
            "|  Cobrimento[cm]   fck[MPa] GamaAço  GamaConcreto   AsMax[%]  AsMin[%]".ljust(LARGURA_LISPIL - 1) + "|",
            f"|{cob:>8.1f}{fck:>17.1f}{gs:>9.2f}{gc:>11.2f}{tx_max:>12.2f}{tx_min:>9.2f}".ljust(LARGURA_LISPIL - 1)
            + "|"]


def listagem_lispil(ctx, pavimento_id: str = "", agora=None) -> str:
    """PL.3: «LISPIL - Listagem dos resultados -P-A-S- por pilar» (As resultante por bitola) no layout de texto da
    listagem de referência: cada lance dimensionado de novo com cada bitola dos critérios, o arranjo adotado marcado e
    a combinação que governa. tf e cm."""
    import datetime as dt
    agora = agora or dt.datetime.now()
    obra = getattr(getattr(ctx, "projeto", None), "obra", None)
    nome = (getattr(obra, "nome", "") or getattr(ctx.edificio, "nome", "") or "").upper()[:42]
    endereco = (getattr(obra, "endereco", "") or "").upper()[:70]
    cidade = " ".join(x for x in (getattr(obra, "cidade", ""), getattr(obra, "uf", "")) if x).upper()
    t = [f" {nome:<42}  LISPIL - Listagem dos resultados -P-A-S- por pil  (Estructo  )     Pg   1",
         f" {endereco:<74}{cidade:<36}",
         f"      Estructo        Edifício: {getattr(ctx.edificio, 'nome', '')[:60]:<68}{agora:%d/%m/%y}",
         f"    Pilares{'':89}{agora:%H:%M:%S}",
         " " + "-" * 131, "", ""]
    g = ctx.grupo(rgp.PILARES)
    fck_txt = None
    for k, el in enumerate(g.elementos if g is not None else (), 1):
        lances, op = dados_lispil(ctx, el.elemento_id, pavimento_id)
        if not lances:
            continue
        fck, cob = _fck_e_cobrimento(ctx, el.elemento_id, lances[0].numero)
        if fck_txt is None:
            fck_txt = fck or 0.0
            t += [f" AS RESULTANTE POR BITOLAS      fck ={fck_txt / 100:.3f}  [tf,cm]    fck(opc.) ={fck_txt / 100:.3f}",
                  "  --------------------------           ",
                  f"{'':31}SEL = Quantidade Efetiva de Barras na Seção",
                  f"{'':31}Nb  = Quantidades de Barras Dimensionadas na Seção",
                  f"{'':31}NbH = Número de Barras lado H",
                  f"{'':31}NbB = Número de Barras lado B", ""]
        t += [f" PILAR:{el.nome:<100}", f" num.{k:>3}{'':77}Esforço de Cálculo do Dimensionamento",
              LINHA_LISPIL, CAB_LISPIL, TRACO_LISPIL]
        for la in lances:
            t.append(f"|{la.nivel[:10]:>10} ....." + PONTOS_LISPIL)
            t += linhas_lance_lispil(la)
            t += _valores_criterios(op, fck or 0.0, cob or 0.0)
        t += [f"| {'Fundacao':<{LARGURA_LISPIL - 3}}|", TRACO_LISPIL, ""]
    t += ["=" * 126] + list(NOTA_LISPIL) + ["=" * 126]
    return "\r\n".join(t) + "\r\n"


LISTAGENS["lispil"] = (listagem_lispil, "LISPIL.LST")
TITULOS_LISTAGENS["lispil"] = "LISPIL - Armadura por bitola"
