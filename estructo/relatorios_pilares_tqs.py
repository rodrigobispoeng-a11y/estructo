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
- `tqs/corte/<id>/<n>[/<pavimento>]` (PL.9): o cisalhamento do lance, combinação por combinação, nas duas direções;
- `tqs/lance/<id>/<n>[/<pavimento>]`: a seção desenhada e a análise local (combinação, ν, Topo/Meio/Base, NSd, MSdx,
  MSdy, Sd/Rd);
- `tqs/comb/<id>/<n>/<k>[/<pavimento>]`: a k-ésima combinação do lance, do esforço inicial ao final (PL.8).

Unidades e números como no TQS: tf, tf·m (tfm), kgf/cm² e ponto decimal. Valores do processamento do Estructo (o que
`resultados_grupos.lances_do_pilar` já leu); nada é recalculado aqui. Sem Qt: HTML simples para o QTextBrowser da
janela de Relatórios. Imagens: `rhotqs:<fração>/<cor>` (a barra da taxa) e `lambdatqs:<nível>` (o ícone da esbeltez),
desenhadas pela janela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from html import escape

from estructo import resultados_grupos as rgp
from estructo.desenho.montagem import chave_natural
from estructo.normas import materiais_6118 as pm6118
from estructo.relatorios_resultados import COR as COR_ESTRUCTO
from estructo.relatorios_resultados import faixa_de_lances

G = 9.80665                       # kN por tf (1 tf = 9,80665 kN); 1 kgf/cm² = 98,0665 kPa
KPA_POR_KGF_CM2 = 98.0665

# quadros nas cores do tema do Estructo, como nos outros relatórios (Eng. Rodrigo, 22/12/2026); o layout é o do TQS
COR = {"cabecalho": COR_ESTRUCTO["cabecalho"], "linha_escura": "#E9ECF2", "linha_clara": "#F6F8FA",
       "borda": COR_ESTRUCTO["borda"], "texto": COR_ESTRUCTO["texto"], "link": COR_ESTRUCTO["destaque"],
       "nota": COR_ESTRUCTO["secundario"], "titulo": COR_ESTRUCTO["cabecalho"], "subtitulo": COR_ESTRUCTO["destaque"],
       "nao_ok": COR_ESTRUCTO["erro"], "apagado": "#9AA3AF"}
# cor da barra (ρ em relação a 4 %, NBR 6118:2023 17.3.5.3.2; ν e Sd/Rd em relação a 1): (fração, RGB) medidos nas
# capturas, com a cor intermediária entre eles (PL.8: na V26 a cor varia sem degraus)
COR_RHO = ((0.175, (130, 216, 0)), (0.335, (157, 213, 0)), (0.49, (191, 189, 0)), (0.615, (206, 167, 0)),
           (0.97, (252, 48, 0)), (1.0, (255, 0, 0)))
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
h3 {{ font-family: 'Segoe UI', Arial, sans-serif; font-weight: normal; font-size: 12pt; color: {COR['subtitulo']};
      margin: 8px 0 4px 0; }}
p.eq {{ font-size: 11pt; margin: 4px 0; }}
p.nota {{ color: {COR['nota']}; font-family: {FONTE_CABECALHO}; font-size: 9.5pt; margin: 2px 0; }}
table.tqs {{ border-collapse: collapse; }}
table.tqs th {{ background: {COR['cabecalho']}; color: #FFFFFF; font-family: {FONTE_CABECALHO}; font-weight: normal;
                font-size: 12pt; padding: 6px 8px; border: 1px solid {COR['borda']}; }}
table.tqs td {{ padding: 5px 8px; border: 1px solid {COR['borda']}; }}
a {{ color: {COR['link']}; text-decoration: underline; }}
"""


# --------------------------------------------------------------------------------------------- formatação
def _tf(kn: float) -> float:
    return kn / G


def _kgf_cm2(kpa: float) -> float:
    return kpa / KPA_POR_KGF_CM2


def _num(v: float, casas: int) -> str:
    """O número como nas tabelas do TQS: até `casas` decimais, sem zeros à direita (0.43, 0.5, 74)."""
    t = f"{v:.{casas}f}"
    return (t.rstrip("0").rstrip(".") if "." in t else t).replace("-0", "0", 1 if float(t) == 0 else 0)


def _faixa(vals, fmt) -> str:
    vs = [v for v in vals if v is not None]
    if not vs:
        return "-"
    return f"{fmt(min(vs))} a {fmt(max(vs))}"


def cor_da_taxa(fracao: float) -> str:
    """Cor da barra (RRGGBB) pela fração cheia, como o TQS: do verde ao vermelho, passando pela mostarda."""
    if fracao <= COR_RHO[0][0]:
        return "%02X%02X%02X" % COR_RHO[0][1]
    for (f0, c0), (f1, c1) in zip(COR_RHO, COR_RHO[1:]):
        if fracao <= f1:
            t = (fracao - f0) / (f1 - f0)
            return "%02X%02X%02X" % tuple(round(a + (b - a) * t) for a, b in zip(c0, c1))
    return "%02X%02X%02X" % COR_RHO[-1][1]


def barra_rho(rho: float) -> str:
    f = rho / RHO_ESCALA
    return f'<img src="rhotqs:{f:.4f}/{cor_da_taxa(f)}" width="30" height="10">'


def nivel_lambda(lam: float) -> int:
    return 1 + sum(lam > lim for lim in LIMITES_LAMBDA)


def icone_lambda(lam: float) -> str:
    return f'<img src="lambdatqs:{nivel_lambda(lam)}" width="19" height="12">'


def _celula(texto: str, alinhar: str = "center", extra: str = "") -> str:
    return f'<td align="{alinhar}"{extra}>{texto}</td>'


def _linhas(linhas: list[list[str]], alinhar: list[str] | None = None, da_ultima: bool = False) -> str:
    """Linhas alternadas como o TQS: a primeira escura, a seguinte clara (`da_ultima`: a escura é a última, como nos
    lances da página do pilar). Célula já pronta (`<td …>`) entra como está."""
    h = []
    for k, ln in enumerate(linhas):
        fundo = COR["linha_escura"] if (len(linhas) - 1 - k if da_ultima else k) % 2 == 0 else COR["linha_clara"]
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


def nu_das_combinacoes(la) -> dict[str, float]:
    """PL.8: {combinação: ν} do lance, com o maior NSd das seções verificadas de cada uma: ν = NSd/(Ac·fcd), com o fcd
    de ν = σ/fcd do próprio lance."""
    if not la.nu or not la.sigma or not la.area:
        return {}
    n: dict[str, float] = {}
    for s in la.secoes:
        n[s[0]] = max(n.get(s[0], -math.inf), s[2])
    return {c: v / (la.area * la.sigma / la.nu) for c, v in n.items()}


PERMANENTES = ("PP", "Permanente")


def sigmas_verticais(ctx) -> dict[tuple[str, int], tuple[float, float]]:
    """PL.9 (D-2572): {(pilar, nº do lance): (σ, ν)} da «Carga Vertical: Combinação 1 TQS PILAR», que é a primeira ELU do TQS, só
    com as permanentes (ELU1/PERM/PP+PERM): σ = γn·γg·N(PP + Permanente)/Ac, com o N da base do lance e a viga de
    transição enrijecida, como o caso 1 (kPa). γg = o maior fator do peso próprio nas ELU do pórtico. Vazio sem o
    pórtico guardado. Guardado no contexto."""
    guardado = getattr(ctx, "_sigmas_verticais", None)
    if guardado is not None:
        return guardado
    saida: dict[tuple[str, int], tuple[float, float]] = {}
    pilares = getattr(getattr(ctx, "resultado", None), "pilares", None)
    port = getattr(pilares, "portico", None)
    if port:
        from estructo.analitico import combinacoes as cm
        snap, resultados = _portico_caso1(port)
        casos = [c.id for c in snap.casos if c.id in PERMANENTES]
        gama_g = max((f for c in port[2] if c.finalidade == "ELU" for n, f in c.parcelas if n in PERMANENTES), default=None)
        if casos and gama_g:
            comb = cm.CombinacaoAnalise("Permanentes", "ELU", tuple((c, gama_g) for c in casos), "PL.9: combinação 1 do TQS")
            n = {(e.pilar, e.lance): float(e.N) for e in cm.esforcos_de_pilares(snap, resultados, [comb])
                 if e.estacao == "base"}
            for pid in pilares.pilares:
                for la in ctx.lances(pid):
                    proc = ctx.lance_processado(pid, la.numero)
                    v = n.get((pid, proc.lance_id)) if proc is not None and proc.erro is None else None
                    if v is None or not la.area or not la.sigma or not la.nu:
                        continue
                    sig = v * (getattr(proc.resultado.dimensoes, "gama_n", None) or 1.0) / la.area
                    saida[pid, la.numero] = (sig, sig * la.nu / la.sigma)
    try:
        ctx._sigmas_verticais = saida
    except AttributeError:
        pass
    return saida


def sigma_e_nu(ctx, pilar_id: str, la) -> tuple[float, float]:
    """(σ em kPa, ν) do lance na combinação 1 do TQS; sem o pórtico guardado, os da maior força normal das ELU."""
    return sigmas_verticais(ctx).get((pilar_id, la.numero), (la.sigma, la.nu))


def _nota_sigma(ctx) -> str:
    return ("σ: Tensão de Cálculo (Carga Vertical: só as permanentes na ELU, como a Combinação 1 do TQS Pilar)"
            if sigmas_verticais(ctx) else
            "σ: Tensão de Cálculo (maior força normal de cálculo das combinações ELU)")


def _nu_com_barra(valores) -> str:
    """«0.021 a 0.369» e a barra do maior (fração de 1), como o TQS."""
    vs = list(valores)
    return f"{_faixa(vs, lambda v: _num(v, 3))} {barra_rho(max(vs) * RHO_ESCALA)}" if vs else "-"


# formas que o TQS mostra pelo nome, sem as medidas
FORMAS_QUAISQUER = ("Em L", "Em U", "Em T", "Poligonal", "Perfil")


def formato_do_pilar(lances, forma: str) -> str:
    """PL.8: a seção como o TQS V26: «Sec. Qualquer» na poligonal, «Com variação» quando muda entre os lances."""
    if forma in FORMAS_QUAISQUER:
        return "Sec. Qualquer"
    secoes = {la.secao for la in lances}
    return next(iter(secoes)) if len(secoes) == 1 else "Com variação"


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
    """Endereços `tqs/pilares[/pav]`, `tqs/pilar/<id>[/pav]` `tqs/lance/<id>/<n>[/pav]`,
    `tqs/comb/<id>/<n>/<k>[/pav]` e `tqs/corte/<id>/<n>[/pav]` (sem o «tqs»)."""
    if partes and partes[0] == "pilar" and len(partes) >= 2:
        return pagina_pilar(ctx, partes[1], partes[2] if len(partes) > 2 else "")
    if partes and partes[0] == "lance" and len(partes) >= 3:
        return pagina_lance(ctx, partes[1], int(partes[2]), partes[3] if len(partes) > 3 else "")
    if partes and partes[0] == "comb" and len(partes) >= 4:    # PL.8
        return pagina_combinacao(ctx, partes[1], int(partes[2]), int(partes[3]), partes[4] if len(partes) > 4 else "")
    if partes and partes[0] == "corte" and len(partes) >= 3:   # PL.9
        return pagina_cisalhamento(ctx, partes[1], int(partes[2]), partes[3] if len(partes) > 3 else "")
    if partes and partes[0] in LISTAGENS:                     # PL.2
        funcao, arquivo = LISTAGENS[partes[0]]
        return pagina_listagem(funcao(ctx, partes[1] if len(partes) > 1 else ""), arquivo)
    return pagina_pilares(ctx, partes[1] if len(partes) > 1 else "")


def _sufixo(pav: str) -> str:
    return f"/{pav}" if pav else ""


def _cabecalho_relatorio(ctx) -> str:
    """PL.8: a linha do alto da lista: obra, endereço e data do processamento (sem registro, sem a data)."""
    obra = getattr(getattr(ctx, "projeto", None), "obra", None)
    partes = [(getattr(obra, "nome", "") or getattr(ctx.edificio, "nome", "") or "").upper(),
              (getattr(obra, "endereco", "") or "").upper(), getattr(ctx.registro, "data", "") or ""]
    return ("<p class='nota'>" + "&nbsp;" * 1 + ("&nbsp;" * 18).join(escape(x) for x in partes if x) + "</p><br>")


def pagina_pilares(ctx, pavimento_id: str = "") -> str:
    g = ctx.grupo(rgp.PILARES)
    linhas = []
    for el in (g.elementos if g is not None else ()):
        lances = lances_do_pavimento(ctx, el.elemento_id, pavimento_id)
        if not lances:
            continue
        ok = [la for la in lances if la.rho is not None]
        forma = getattr(_pilar_do_modelo(ctx, el.elemento_id), "forma", "")
        lam = [v for la in ok for v in la.esbeltez]
        lam_txt = (_faixa(lam, lambda v: f"{v:.0f}") + " " + icone_lambda(max(lam))) if lam else "-"
        if any(la.situacao in (rgp.NAO_ATENDE, rgp.SEM_DIMENSIONAMENTO) for la in lances) or not ok:
            rho = f'<span style="color:{COR["nao_ok"]}; font-size:12pt">Não ok</span>'
        else:
            rhos = [la.rho * 100 for la in ok]
            rho = _faixa(rhos, lambda v: _num(v, 2)) + " " + barra_rho(max(rhos) / 100)
        linhas.append([
            f'<a href="estructo:tqs/pilar/{el.elemento_id}{_sufixo(pavimento_id)}">{escape(el.nome)}</a>',
            faixa_de_lances(ctx, el.elemento_id, lances),
            formato_do_pilar(lances, forma),
            "Sim" if any(_parede(la) for la in lances) else "-",
            _faixa([_kgf_cm2(sigma_e_nu(ctx, el.elemento_id, la)[0]) for la in ok], lambda v: _num(v, 1)),
            _nu_com_barra(v for la in ok for v in nu_das_combinacoes(la).values()),
            lam_txt, rho])
    cab = "<tr>" + "".join(_th(t) for t in ("Pilar", "Lances", f"Seção {_un('(cm)')}", "Parede",
                                             f"σ {_un('(kgf/cm²)')}", "ν", "λ", "ρ")) + "</tr>"
    if not linhas:
        return _pagina("<p class='nota'>Nenhum pilar com lance dimensionado neste pavimento.</p>")
    corpo = _cabecalho_relatorio(ctx) + _tabela(cab, _linhas(linhas))
    corpo += _notas(_nota_sigma(ctx),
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
    forma = getattr(_pilar_do_modelo(ctx, pilar_id), "forma", "")
    long_, transv = [], []
    for la in reversed(lances):                    # do topo para a base, como o TQS
        num = ctx.numero_do_lance(pilar_id, la.numero)
        lk = f'<a href="estructo:tqs/lance/{pilar_id}/{la.numero}{_sufixo(pavimento_id)}">{num}</a>'
        fck, cob = _fck_e_cobrimento(ctx, pilar_id, la.numero)
        formato = formato_do_pilar([la], forma)
        if la.rho is None:
            long_.append([lk, escape(la.nivel), formato] + ["-"] * 13)
            transv.append([lk, escape(la.nivel), "-", "-", "-", "-"])
            continue
        lx, ly = la.esbeltez if la.esbeltez else (None, None)
        rho = la.rho * 100
        long_.append([
            lk, escape(la.nivel), formato, f"{la.area * 1e4:.2f}", str(la.n_barras), f"{la.bitola:g}",
            f"{la.as_ * 1e4:.2f}", f"{_num(rho, 2)} {barra_rho(la.rho)}", _num(2 * rho, 2),
            _nu_com_barra(nu_das_combinacoes(la).values()), _num(_kgf_cm2(sigma_e_nu(ctx, pilar_id, la)[0]), 1),
            f"{lx:.0f} {icone_lambda(lx)}" if lx is not None else "-",
            f"{ly:.0f} {icone_lambda(ly)}" if ly is not None else "-",
            f"{fck:g}" if fck else "-", f"{cob:g}" if cob is not None else "-",
            "Efeito localizado" if _faixas_do_lance(ctx, pilar_id, la.numero) else escape(_segunda_ordem(la))])
        vx, vy = _vsd_vc(ctx, pilar_id, la.numero)
        s = ""
        if la.estribo and "c/" in la.estribo:
            s = la.estribo.split("c/")[1].replace(",", ".")
        lk_corte = f'<a href="estructo:tqs/corte/{pilar_id}/{la.numero}{_sufixo(pavimento_id)}">{num}</a>'
        transv.append([lk_corte, escape(la.nivel), f"{la.phi_t:g}" if la.phi_t else "-", s or "-",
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
    localizado = any(_faixas_do_lance(ctx, pilar_id, la.numero) for la in lances)
    corpo = ["<h2>Flexão</h2>", _tabela(cab, _linhas(long_, da_ultima=True)),
             _notas("λ<sub>x</sub>: Índice de esbeltez em relação ao eixo x",
                    "λ<sub>y</sub>: Índice de esbeltez em relação ao eixo y",
                    "Em L e nas seções sem eixo de simetria paralelo aos lados, x e y são os eixos principais (x, o de "
                    "menor inércia)." if forma in ("Em L", "Poligonal", "Perfil") else "",
                    "A: Área bruta da seção transversal",
                    "c: Cobrimento utilizado no lance",
                    "f<sub>ck</sub>: Resistência característica do concreto à compressão",
                    "ν: Força normal adimensional",
                    _nota_sigma(ctx),
                    "Ø: Diâmetro das barras de armadura",
                    "ρ: Taxa geométrica de armadura",
                    "ρ<sub>Tras</sub>: Taxa geométrica de armadura na região do traspasse",
                    "2ª Ordem – Método geral: efeitos locais de 2ª ordem pelo método geral." if "geral" in metodos
                    else "",
                    "2ª Ordem – PP c/ κ aprox.: Pilar Padrão com κ aproximado.",
                    "2ª Ordem – PP c/ 1/r aprox.: Pilar Padrão com curvatura aproximada.",
                    "2ª Ordem – PP c/ N,M,1/r: Pilar Padrão acoplado a diagrama N,M,1/r .",
                    "2ª Ordem – Efeito localizado: Pilar-parede com os efeitos localizados de 2ª ordem (15.9.3)."
                    if localizado else ""),
             "<h2>Cisalhamento</h2>"]
    cab_t = ("<tr>" + _th("Lance", rowspan=2) + _th("Pavimento", rowspan=2) + _th("Armadura transversal", 2)
             + _th(f"V<sub>Sd</sub>/V<sub>c</sub> {_un('(%)')}", 2) + "</tr><tr>"
             + "".join(_th(t) for t in (f"Ø{_un('(mm)')}", f"c/ {_un('(cm)')}", "x", "y")) + "</tr>")
    corpo.append(_tabela(cab_t, _linhas(transv, da_ultima=True)))
    corpo.append(_notas("V<sub>Sd</sub>/V<sub>c</sub>: maior relação das combinações entre a força cortante de cálculo "
                        "e a parcela resistida pelo concreto (NBR 6118:2023, 17.4.2.2)"))
    return _pagina("".join(corpo))


def _secoes_por_combinacao(la) -> dict[str, dict[str, tuple]]:
    """{combinação: {«Topo» | «Meio» | «Base»: a seção de `LancePilar.secoes` com o maior Sd/Rd}}, na ordem do cálculo."""
    por_comb: dict[str, dict[str, tuple]] = {}
    for s in la.secoes:
        est = ESTACAO_TQS.get(s[1])
        if est is None:
            continue
        d = por_comb.setdefault(s[0], {})
        if est not in d or s[5] > d[est][5]:
            d[est] = s
    return por_comb


# a mesma combinação noutro pórtico: vigas de transição sem o enrijecimento (VTN) e com ele
SUFIXOS_VARIANTE = (" (VTN)", " (transição enrijecida)")


def _rotulo_da_combinacao(ctx, comb: str) -> tuple[str, str]:
    """(número, «20: ELU1/PP+PERM+0.8ACID+VENT2») da combinação; número vazio quando ela não está no pórtico."""
    combs = _combinacoes(ctx)
    comb, com, carga = comb.partition(" com carga concentrada ")                          # AS.9i4: a posição da força fica no fim do texto
    for sufixo in ("", *SUFIXOS_VARIANTE):
        if comb.endswith(sufixo) and comb.removesuffix(sufixo) in combs:
            num, texto = combs[comb.removesuffix(sufixo)]
            return str(num), f"{num}: {texto}{sufixo}{com}{carga}"
    return "", comb + com + carga


def pagina_lance(ctx, pilar_id: str, numero: int, pavimento_id: str = "") -> str:
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    if la is None:
        return _pagina("<p class='nota'>Lance fora do último processamento.</p>")
    por_comb = _secoes_por_combinacao(la)
    # em negrito, a maior relação de cada seção (topo, meio e base), como o TQS
    pior = {est: max((d[est][5] for d in por_comb.values() if est in d), default=None) for est in ESTACOES}
    nus = nu_das_combinacoes(la)
    h = []
    for k, (comb, ests) in enumerate(por_comb.items(), 1):
        nu = nus.get(comb)
        for j, est in enumerate(ESTACOES):
            fundo = COR["linha_escura"] if ((k - 1) * 3 + j) % 2 == 0 else COR["linha_clara"]
            linha = ""
            if j == 0:
                rotulo = escape(_rotulo_da_combinacao(ctx, comb)[1])
                linha += (f'<td rowspan="3" align="center" valign="middle" style="padding:4px 14px">'
                          f'<a href="estructo:tqs/comb/{pilar_id}/{numero}/{k}{_sufixo(pavimento_id)}">{rotulo}</a></td>'
                          f'<td rowspan="3" align="center" valign="middle">'
                          f'{f"{_num(nu, 3)} {barra_rho(nu * RHO_ESCALA)}" if nu is not None else "-"}</td>')
            s = ests.get(est)
            if s is None:
                linha += (f'<td align="center">{est}</td>'
                          + f'<td align="center" style="color:{COR["apagado"]}">-</td>' * 3
                          + '<td align="center">-</td>')
            else:
                v = s[5]
                txt = _num(v, 2)
                if abs(v - pior[est]) < 1e-9:
                    txt = f"<b>{txt}</b>"
                linha += (f'<td align="center">{est}</td><td align="center">{_tf(s[2]):.2f}</td>'
                          f'<td align="center">{_tf(s[3]):.2f}</td><td align="center">{_tf(s[4]):.2f}</td>'
                          f'<td align="center">{txt} {barra_rho(v * RHO_ESCALA)}</td>')
            h.append(f'<tr bgcolor="{fundo}">{linha}</tr>')
    cab = "<tr>" + "".join(_th(t) for t in ("Combinação", "ν", "Seção", f"N<sub>Sd</sub> {_un('(tf)')}",
                                             f"M<sub>Sdx</sub> {_un('(tfm)')}", f"M<sub>Sdy</sub> {_un('(tfm)')}",
                                             "S<sub>d</sub>/R<sub>d</sub>")) + "</tr>"
    minima = max((s[5] for s in la.secoes if s[1] == "envoltoria_minima"), default=None)
    desenho = (f'<h3>Seção transversal</h3><p><img src="secaotqs:{pilar_id}/{numero}"></p>' if la.contornos else "")
    corpo = [desenho, "<h2>Análise Local</h2>", _tabela(cab, "".join(h)),
             _notas("Obs: Em negrito, a maior relação de cada seção; «-»: seção sem verificação nesta combinação",
                    f"Envoltória mínima (NBR 6118:2023, 11.3.3.4.3): maior S<sub>d</sub>/R<sub>d</sub> = {_num(minima, 2)}"
                    if minima is not None else "",
                    "ν: Força normal adimensional",
                    "N<sub>Sd</sub>: Força normal solicitante de cálculo",
                    "M<sub>Sdx</sub>: Momento fletor solicitante de cálculo em torno do eixo x",
                    "M<sub>Sdy</sub>: Momento fletor solicitante de cálculo em torno do eixo y",
                    "S<sub>d</sub>/R<sub>d</sub>: Relação solicitação por resistência")]
    return _pagina("".join(corpo))


# --------------------------------------------------------------------------------------------- PL.8: a combinação
def _eq(simbolo: str, indice: str, valor: str) -> str:
    return f'<p class="eq">{simbolo}<sub>{indice}</sub> = {valor}</p>'


def _duas_colunas(esquerda: str, direita: str) -> str:
    return (f'<table cellspacing="0" cellpadding="0"><tr><td width="371" valign="top">{esquerda}</td>'
            f'<td width="371" valign="top">{direita}</td></tr></table>')


def _sub(texto: str) -> str:
    return f'<p class="eq"><b>{texto}</b></p>'


def _tfm(knm: float) -> str:
    return f"{_tf(knm) + 0.0:.2f} tfm"


METODO_POR_EXTENSO = {
    "curvatura": "Pilar-padrão com curvatura aproximada", "kappa_iterativo": "Pilar-padrão com rigidez κ aproximada",
    "kappa_direto": "Pilar-padrão com rigidez κ aproximada",
    "nm1r": "Pilar-padrão acoplado a diagramas N, M, 1/r", "geral": "Método geral"}


def _calculo_2a_ordem(la, d, e) -> str:
    """PL.9: o cálculo do efeito local de 2ª ordem de uma direção, com os números que o dimensionamento guardou: ν,
    κ = 32·(1 + 5·Md/(h·Nd))·ν (NBR 6118:2023, 15.8.3.3.3), 1/r = 10·M2/(Nd·ℓe²) (15.8.3.3.2 e 15.8.3.3.4) e
    M2 = Md − αb·M1d,A, com o Md do meio do lance."""
    t = f'<p class="eq">{escape(METODO_POR_EXTENSO.get(la.metodo, la.metodo or "-"))}</p>'
    md, m2 = d.no_meio(), d.no_meio() - e.alfa_b * d.m1d_a
    if not d.nd or not d.h or not la.sigma or not la.nu or not la.area or m2 < 0.0:
        return t
    nu = d.nd / (la.area * la.sigma / la.nu)
    t += f'<p class="eq">ν = {_num(nu, 3)}</p>'
    if la.metodo in ("kappa_iterativo", "kappa_direto"):
        t += f'<p class="eq">κ = {_num(32.0 * (1.0 + 5.0 * md / (d.h * d.nd)) * nu, 2)}</p>'
    elif la.metodo in ("curvatura", "nm1r"):
        t += f'<p class="eq">1/r = {10.0 * m2 / (d.nd * e.le ** 2):.5f} m⁻¹</p>'
    return t + _eq("M", "2d", _tfm(m2))


def pagina_cisalhamento(ctx, pilar_id: str, numero: int, pavimento_id: str = "") -> str:
    """PL.9: a força cortante do lance em cada combinação (modelo I, NBR 6118:2023, 17.4.2.2), com as grandezas que o
    PILAR.REP do TQS guarda (NSd, MSd, VSd, bw, d, M0, Vc, Asw/s, mínima, VRd2, VSd/VRd2 e VSd/Vc), direção a direção."""
    proc = ctx.lance_processado(pilar_id, numero)
    trans = getattr(getattr(proc, "resultado", None), "transversal", None) if proc is not None and proc.erro is None else None
    if trans is None or not trans.combinacoes:
        return _pagina("<p class='nota'>Lance sem verificação de cisalhamento no último processamento.</p>")
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    corpo = []
    if la is not None and la.estribo:
        s = la.estribo.split("c/")[1].replace(",", ".") if "c/" in la.estribo else "-"
        corpo.append(_sub("Armadura transversal") + f'<p class="eq">Ø {la.phi_t:g} mm c/ {s} cm</p>')

    def valor(v, casas, fator=1.0):
        return f"{v * fator:.{casas}f}" if v is not None else "-"
    for eixo in "xy":
        cs = [(c.combinacao, getattr(c, f"cortante_{eixo}")) for c in trans.combinacoes]
        cs = [(n, c) for n, c in cs if c is not None]
        if not cs:
            continue
        pior_vc = max((abs(c.vsd) / c.vc for _n, c in cs if c.vc), default=None)
        pior_rd = max(abs(c.vsd) / c.vrd2 for _n, c in cs)
        linhas = []
        for nome, c in cs:
            r_vc, r_rd = (abs(c.vsd) / c.vc if c.vc else None), abs(c.vsd) / c.vrd2
            t_vc = "-" if r_vc is None else f"{r_vc * 100:.1f}"
            t_rd = f"{r_rd:.3f}"
            linhas.append([escape(_rotulo_da_combinacao(ctx, nome)[1]), valor(c.n_sd, 2, 1 / G), valor(abs(c.vsd), 2, 1 / G),
                           valor(None if c.m_sd is None else abs(c.m_sd), 2, 1 / G), valor(c.m0, 2, 1 / G),
                           valor(c.vc, 2, 1 / G), f"<b>{t_vc}</b>" if r_vc is not None and r_vc == pior_vc else t_vc,
                           valor(c.asw_s_calc, 2, 1e4), "-" if c.dispensa_minimo else valor(c.asw_s_min, 2, 1e4),
                           valor(c.vrd2, 2, 1 / G),
                           (f"<b>{t_rd}</b>" if r_rd == pior_rd else t_rd) + " " + barra_rho(r_rd * RHO_ESCALA)])
        cab = "<tr>" + "".join(_th(t) for t in (
            "Combinação", f"N<sub>Sd</sub> {_un('(tf)')}", f"V<sub>Sd</sub> {_un('(tf)')}", f"M<sub>Sd</sub> {_un('(tfm)')}",
            f"M<sub>0</sub> {_un('(tfm)')}", f"V<sub>c</sub> {_un('(tf)')}", f"V<sub>Sd</sub>/V<sub>c</sub> {_un('(%)')}",
            f"A<sub>sw</sub>/s {_un('(cm²/m)')}", f"A<sub>sw,min</sub>/s {_un('(cm²/m)')}",
            f"V<sub>Rd2</sub> {_un('(tf)')}", "V<sub>Sd</sub>/V<sub>Rd2</sub>")) + "</tr>"
        c0 = cs[0][1]
        corpo.append(f"<h2>Direção {eixo.upper()}</h2>")
        if c0.bw is not None:
            corpo.append(_eq("b", "w", f"{_num(c0.bw * 100, 1)} cm") + f'<p class="eq">d = {_num(c0.d * 100, 1)} cm</p>')
        corpo.append(_tabela(cab, _linhas(linhas)))
    corpo.append(_notas("Obs: Em negrito, a maior relação de cada direção; «-» na mínima: dispensada (17.4.1.1.2)",
                        "N<sub>Sd</sub>: Força normal solicitante de cálculo (a menor do lance na combinação)",
                        "V<sub>Sd</sub>: Força cortante solicitante de cálculo",
                        "M<sub>Sd</sub>: Momento fletor de cálculo máximo no plano da força cortante",
                        "M<sub>0</sub>: Momento que anula a tensão na borda menos comprimida",
                        "V<sub>c</sub>: Força cortante resistida por mecanismos complementares ao da treliça",
                        "A<sub>sw</sub>/s: Armadura transversal calculada (zero quando V<sub>Sd</sub> não passa de V<sub>c</sub>)",
                        "V<sub>Rd2</sub>: Força cortante resistente de cálculo da biela de concreto"))
    return _pagina("".join(corpo))


def pagina_combinacao(ctx, pilar_id: str, numero: int, k: int, pavimento_id: str = "") -> str:
    """PL.8: a k-ésima combinação do lance (na ordem da tabela da análise local), como a página do TQS V26: γn, topo e
    base (esforços iniciais, momento mínimo e finais) e o meio nas duas direções (M1d,A, M1d,B, αb, λ1, mínimo, ℓe, λ e
    2ª ordem local). Só mostra o que o dimensionamento guardou nas seções verificadas; o que ele não calculou (método
    geral, por exemplo) fica com «-»."""
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    nomes = list(_secoes_por_combinacao(la)) if la is not None else []
    if not 1 <= k <= len(nomes):
        return _pagina("<p class='nota'>Combinação fora do último processamento.</p>")
    comb = nomes[k - 1]
    r0 = ctx.lance_processado(pilar_id, numero).resultado
    verificadas = [v for v in r0.escolha.resultado.verificadas if v.secao.combinacao == comb]

    taxas: dict[int, float] = {}

    def pior(*estacoes):
        vs = [v for v in verificadas if v.secao.estacao in estacoes]
        v = max(vs, key=lambda v: v.aproveitamento) if vs else None
        if v is not None:
            taxas[id(v.secao)] = v.aproveitamento
        return v.secao if v is not None else None
    meio = pior("intermediaria", "max_1a_ordem")
    dirs = next((v.secao.direcoes for v in verificadas if v.secao.direcoes), ())
    esb = [d.esbeltez for d in dirs]
    # M1d,mín por unidade de N (0,015 + 0,03·h): cada seção mostra o do próprio NSd
    minimos = [e.m1d_min / d.nd if e is not None and d.nd else None for d, e in zip(dirs, esb)] or [None, None]
    gama_n = getattr(r0.dimensoes, "gama_n", None)
    h = [f"<h3>{escape(_rotulo_da_combinacao(ctx, comb)[1])}</h3>"]
    if gama_n is not None:
        h += [_sub("Ponderador adicional"), _eq("γ", "n", _num(gama_n, 3)), "<br>"]

    def extremo(titulo, qual):
        s = pior(qual)
        if s is None:
            return f"<h2>{titulo}</h2>" + '<p class="eq">Seção sem verificação nesta combinação.</p>'
        ini = [getattr(d, f"m_{qual}") for d in dirs] or [s.mx, s.my]
        t = f"<h2>{titulo}</h2>" + _sub("Esforços iniciais") + _eq("N", "Sd,ini", f"{_tf(s.n):.2f} tf")
        t += "".join(_eq("M", f"Sd,ini,{e}", _tfm(m)) for e, m in zip("xy", ini))
        t += _sub("Imperfeição geométrica local")
        t += "".join(_eq("M", f"1d,min,{e}", _tfm(m * s.n) if m is not None else "-") for e, m in zip("xy", minimos))
        return t + _sub("Esforços finais") + _finais(s)

    def _finais(s):
        return (_eq("N", "Sd", f"{_tf(s.n):.2f} tf") + _eq("M", "Sdx", _tfm(s.mx)) + _eq("M", "Sdy", _tfm(s.my))
                + f'<p class="eq">S<sub>d</sub>/R<sub>d</sub> = {_num(taxas[id(s)], 2)} '
                  f'{barra_rho(taxas[id(s)] * RHO_ESCALA)}</p>')

    h.append(_duas_colunas(extremo("Seção do topo", "topo"), extremo("Seção da base", "base")))

    def direcao(eixo, d, e):
        a, b = (d.m_topo, d.m_base) if abs(d.m_topo) >= abs(d.m_base) else (d.m_base, d.m_topo)
        t = f"<h3>Direção {eixo}</h3>" + _sub("Esforços iniciais") + _eq("N", "Sd", f"{_tf(d.nd or meio.n):.2f} tf")
        t += _eq("M", "1d,A", _tfm(d.m1d_a)) + _eq("M", "1d,B", _tfm(b * d.sinal()))
        if e is None:
            return t + _eq("M", "d,tot", _tfm(d.no_meio() * d.sinal()))
        t += _eq("α", "b", _num(e.alfa_b, 3)) + _eq("λ", "1", _num(e.lambda_1, 1))
        t += _sub("Imperfeição geométrica local") + _eq("M", "1d,min", _tfm(e.m1d_min))
        t += _sub("Efeitos de 2ª ordem") + _eq("l", "e", f"{_num(e.le * 100, 1)} cm")
        t += f'<p class="eq">λ = {_num(e.lam, 0)}</p>'
        if e.dispensa:
            t += '<p class="eq">Não é necessário calcular os efeitos locais de 2ª ordem.</p>'
        else:
            t += _calculo_2a_ordem(la, d, e)
        return t + _eq("M", "d,tot", _tfm(d.no_meio() * d.sinal()))

    h.append("<h2>Seção do meio</h2>")
    if meio is None:
        h.append('<p class="eq">Seção sem verificação nesta combinação.</p>')
    else:
        if len(dirs) == 2:
            h.append(_duas_colunas(direcao("X", dirs[0], esb[0]), direcao("Y", dirs[1], esb[1])))
        else:
            h.append(f'<p class="eq">{escape(meio.porque)}</p>')
        h.append("<h3>Esforços finais na seção do meio</h3>" + _finais(meio))
    minima = pior("envoltoria_minima")
    if minima is not None:
        v = max(v.aproveitamento for v in verificadas if v.secao.estacao == "envoltoria_minima")
        h.append(_notas(f"O momento mínimo é verificado pela envoltória mínima (NBR 6118:2023, 11.3.3.4.3): maior "
                        f"S<sub>d</sub>/R<sub>d</sub> = {_num(v, 2)}, com M<sub>Sdx</sub> = {_tfm(minima.mx)} e "
                        f"M<sub>Sdy</sub> = {_tfm(minima.my)}."))
    return _pagina("".join(h))


def trilha(partes: list[str], ctx) -> list[tuple[str, str | None]]:
    """[(rótulo, endereço)] de «Pilares / Pilar P1 / Lance 6», como o cabeçalho do relatório do TQS."""
    pav = ""
    if partes and partes[0] == "pilares":
        pav = partes[1] if len(partes) > 1 else ""
    elif partes and partes[0] == "pilar":
        pav = partes[2] if len(partes) > 2 else ""
    elif partes and partes[0] in ("lance", "corte"):
        pav = partes[3] if len(partes) > 3 else ""
    elif partes and partes[0] == "comb":
        pav = partes[4] if len(partes) > 4 else ""
    if partes and partes[0] in LISTAGENS:
        return [(TITULOS_LISTAGENS[partes[0]], None)]
    t = [("Pilares", f"tqs/pilares{_sufixo(pav)}")]
    if partes and partes[0] in ("pilar", "lance", "comb", "corte") and len(partes) > 1:
        num = ctx.numero_do_lance(partes[1], int(partes[2])) if partes[0] != "pilar" and len(partes) > 2 else ""
        p = ctx.pilar(partes[1])
        nome = p.nome if p is not None else partes[1]
        t.append((f"Pilar {nome}", f"tqs/pilar/{partes[1]}{_sufixo(pav)}"))
        if partes[0] in ("lance", "comb") and len(partes) > 2:
            t.append((f"Lance {num}" + (" (Flexão)" if partes[0] == "lance" else ""),
                      f"tqs/lance/{partes[1]}/{partes[2]}{_sufixo(pav)}"))
        if partes[0] == "corte" and len(partes) > 2:              # PL.9
            t.append((f"Lance {num} (Cisalhamento)", None))
        if partes[0] == "comb" and len(partes) > 3:
            la = next((x for x in ctx.lances(partes[1]) if str(x.numero) == partes[2]), None)
            nomes = list(_secoes_por_combinacao(la)) if la is not None else []
            k = int(partes[3])
            comb = _rotulo_da_combinacao(ctx, nomes[k - 1])[0] if 1 <= k <= len(nomes) else ""
            t.append((f"Combinação {comb or k}", None))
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
    """PL.7: coluna «PP» da SELEC: «N», «S» ou «S*» (pilar-parede cuja armadura transversal não chega, por metro de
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
    """PL.7: a coluna «Seção» da SELEC: «25.x  40.» no retângulo (e na circular, os dois diâmetros) e o nome entre
    apóstrofos na seção qualquer."""
    nome = NOME_SECAO_QUALQUER.get(forma)
    if nome is not None:
        return f"{'':8}'{nome:<4}'{'':2}"
    b, h = _dimensoes(la)
    return f"{b:>9.0f}.x{h:>4.0f}."


def _faixas_do_lance(ctx, pilar_id: str, numero: int) -> tuple:
    """As demandas das faixas do pilar-parede (15.9.3) verificadas no lance; vazio sem efeitos localizados (as faixas só
    pelos esforços das lâminas, D-4530, não contam)."""
    proc = ctx.lance_processado(pilar_id, numero)
    if proc is None or proc.erro is not None or not _efeito_localizado(proc.resultado):
        return ()
    return tuple(proc.resultado.faixas)


def _efeito_localizado(r) -> bool:
    return bool(getattr(r, "efeito_localizado", getattr(r, "faixas", ())))


def _metodo_selec(la, localizado: bool = False) -> str:
    if localizado:                                  # PL.7: as faixas da 15.9.3 usam a rigidez κ (15.8.3.3.3)
        return f"ELZD {METODO_SELEC['kappa_direto']}"
    if la.esbeltez and max(la.esbeltez) < LIMITES_LAMBDA[0] or not la.metodo:
        return "----"
    return f"ELOL {METODO_SELEC.get(la.metodo, la.metodo)}"


def listagem_selec(ctx, pavimento_id: str = "", agora=None) -> str:
    """PL.2: «SELEC - Seleção autom. de bitolas de pilares» no layout de texto do TQS (colunas e larguras da listagem
    de referência), com os lances do pavimento (ou todos). Valores do processamento; tf, cm, kgf/cm2."""
    sep = "-" * LARGURA_LISTAGEM
    linhas = _cabecalho_listagem(ctx, "SELEC - Seleção autom. de bitolas de pilares", agora)
    legenda = list(LEGENDA_SELEC)
    if sigmas_verticais(ctx):                       # PL.9 (D-2572): T e Ni da combinação 1, como o TQS
        legenda = [x.replace("maior força normal de cálculo das combinações ELU", "Carga Vertical: só as permanentes na ELU")
                   for x in legenda]
    linhas += legenda + ["-" * 79, "", f"**** {getattr(ctx.edificio, 'nome', '') or 'EDIFÍCIO'} ****"]
    g = ctx.grupo(rgp.PILARES)
    for k, el in enumerate(g.elementos if g is not None else (), 1):
        lances = lances_do_pavimento(ctx, el.elemento_id, pavimento_id)
        if not lances:
            continue
        forma = getattr(_pilar_do_modelo(ctx, el.elemento_id), "forma", "")
        nums = [ctx.numero_do_lance(el.elemento_id, la.numero) for la in lances]
        linhas += [sep, f"{'PILAR:' + el.nome:<106}num:{k:>3} Lances:{min(nums):>3} à{max(nums):>4}", sep,
                   "Lance  Título         Seção         Área   NFer  Bitola PDD      As   Taxa  Estr   C/  PP  fck   "
                   "Cobr    T  Lbd    Ni  2OrdM",
                   "                       [cm]         [cm2]         [mm]  x y    [cm2]   [%]  [mm]  [cm]    (MPa)  "
                   "(cm)"]
        for la in reversed(lances):
            num = ctx.numero_do_lance(el.elemento_id, la.numero)
            if la.rho is None:
                linhas.append(f"{num:>4} {la.nivel[:10]:>10}  {la.secao}  NÃO DIMENSIONADO")
                continue
            fck, cob = _fck_e_cobrimento(ctx, el.elemento_id, la.numero)
            sigma, nu = sigma_e_nu(ctx, el.elemento_id, la)
            # larguras medidas na SELEC.LST do TQS (a linha montada aqui é igual, caractere a caractere, à de referência)
            linhas.append(
                f"{num:>4} {la.nivel[:10]:>10}{coluna_secao(la, forma)}{la.area * 1e4:>10.1f}{la.n_barras:>5}"
                f"{la.bitola:>8.1f}  N N{la.as_ * 1e4:>9.1f}{la.rho * 100:>6.2f}{la.phi_t or 0:>6.1f}{_passo_do_estribo(la):>6.1f}"
                f" {marca_parede(la):<2}{fck or 0:>5.1f}{cob or 0:>7.1f}{_kgf_cm2(sigma):>6.1f}"
                f"{max(la.esbeltez) if la.esbeltez else 0:>4.0f}. {nu:.4f} "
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


def _graus_inteiros(graus: float) -> int:
    """Inteiro mais próximo, de 0 a 359, com o meio grau para cima como o TQS (ANG 16,5 → 197ø; o `round` do Python
    vai ao par e daria 196)."""
    return math.floor(graus + 0.5 + 1e-9) % 360


def angulo_local(pilar) -> int:
    """Ângulo (graus) do eixo local y da barra do pilar na CARPIL: 180° no pilar sem rotação (as listagens do TQS dão
    180ø nos pilares sem rotação, 225ø no girado de 45° e 270ø no de 90°), somado à rotação do pilar."""
    return _graus_inteiros(180.0 + math.degrees(getattr(pilar, "angulo", 0.0) or 0.0))


def angulo_local_secao(pilar, secao) -> int:
    """Ângulo (graus) do eixo y local da CARPIL pela seção da barra do pórtico. Retangular e circular: `angulo_local`
    (180° + rotação). Poligonal (L, U, T e contorno livre; D-2380): o TQS
    usa o eixo principal (critério «Eixo local do pilar: Paralelo/principal») e o y local fica no eixo principal de
    MAIOR inércia, 180° + a direção dele em planta, de 0 a 180° (obra-padrão no TQS V25: P1 em L de abas iguais
    225ø, o eixo de simetria a 45°; P5 em U aberto para baixo 270ø, o eixo de simetria vertical; nos dois, a inércia
    em torno do eixo de simetria é a maior). Conferida em obras do TQS com L de abas desiguais (80 × 233: 353ø e 187ø;
    30 × 40: 204ø) e no U de eixo horizontal (0ø). O
    retângulo descrito por polígono (4 vértices, b no primeiro lado) segue o retangular. Inércia em torno do eixo a φ do y local, para o z local:
    I(φ) = Iy·cos²φ + Iz·sen²φ − 2·Iyz·senφ·cosφ (Iy = ∫z²dA, Iz = ∫y²dA, Iyz = ∫yz dA; Gere e Goodno, *Mechanics of
    Materials*, 8ª ed., 12.8, eixos rotacionados)."""
    if secao is None or getattr(secao, "forma", "") != "Poligonal":
        return angulo_local(pilar)

    cotas = [v for _n, v in getattr(secao, "dimensoes", ())]
    if len(cotas) == 8:      # retângulo girado só em algumas plantas (D-2401): no TQS é «R b/h ANG», 180° + a direção de b
        y0, z0, y1, z1 = cotas[:4]
        return _graus_inteiros(180.0 + math.degrees((getattr(pilar, "angulo", 0.0) or 0.0) + math.atan2(z1 - z0, y1 - y0)))

    def inercia(f):
        c, s = math.cos(f), math.sin(f)
        return secao.iy * c * c + secao.iz * s * s - 2.0 * secao.iyz * s * c
    th = secao.angulo_principal
    f = th if inercia(th) >= inercia(th + math.pi / 2) - 1e-12 * (secao.iy + secao.iz) else th + math.pi / 2
    phi = math.degrees((getattr(pilar, "angulo", 0.0) or 0.0) + f) % 180.0
    if phi < 1e-3:                       # folga do arredondamento das cotas da seção
        phi = 180.0                      # eixo horizontal: a direção vai de 0 (fora) a 180°, 0ø e não 180ø
    return _graus_inteiros(180.0 + phi)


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
    from estructo.analitico.pilar_em_faixas import secao_do_lance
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
    # D-2930: com o pilar em faixas, o pé da primeira barra é o da faixa; a reação fica no nó do apoio
    apoios = {p: no for p, no in cm._nos_das_bases(snap)[0].items() if any(cm._lamina_da_barra(b) for _l, bs in por_pilar.get(p, ()) for b in bs)}
    for pid in sorted(por_pilar, key=lambda p: chave_natural(nomes.get(p, p))):
        ls = sorted(por_pilar[pid], key=lambda t: snap.no(t[1][0].no_i).z, reverse=True)
        base_do_pilar[pid] = apoios.get(pid, ls[-1][1][0].no_i)
        for lance, bs in ls:
            ang = angulo_local_secao(modelo.get(pid), secoes.get(secao_do_lance(bs[-1])))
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
    """PL.7: a tabela «Cargas nas vigas de transição» da CARPIL: para cada pilar que nasce em viga, a normal do caso 1
    (as cargas verticais) na base do primeiro lance, no pórtico que a listagem imprime, e a carga com que a grelha do
    piso foi calculada (`pilares_nascendo.carregar`)."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.apoio_no_lado import preso_no_lado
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
            if d <= float(eixo.b) / 2 + 1e-3 or preso_no_lado(pn._secao_da_base(ctx.edificio, pilar), eixo, pilar.lances[0].perfil):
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
    if transicao:                                                                       # PL.7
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
            corpo += (f"<h2>Análise Local - Lance {ctx.numero_do_lance(el.elemento_id, la.numero)}</h2>"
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
    nb_h: int | None           # barras na face de comprimento H (cantos incluídos); None fora do retângulo (D-2573)
    nb_b: int | None           # barras intermediárias na face de comprimento B; idem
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
    as_nec: float | None       # cm²; None: as faixas da 15.9.3 também armam o lance, e só a seção inteira não o dá (D-4530)
    lambda_1: float | None
    lam: float | None
    fnd: float                 # tf
    mxd: float                 # tf·cm
    myd: float                 # tf·cm
    combinacao: int            # número da combinação que governa
    caso: int = 0              # caso do pórtico da linha «CASO PÓRTICO» (0 = o mesmo número da combinação)
    sel: tuple | None = None   # (nº de barras, ρ %) do arranjo adotado: SEL e ROS na linha «L.» (None: os da linha)
    localizados: bool = False  # PL.7: pilar-parede com efeitos localizados (15.9.3): sem As,nec nem esforços na linha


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
                        nd: float, restricao=None, adotado=None) -> OpcaoBitola | None:
    """O arranjo equivalente da bitola (a linha da LISPIL): o mais leve do catálogo de arranjos retangulares que cabem
    (espaçamento livre mínimo, 18.4.2.2) com As ≥ As,nec e que passa nas regras de detalhamento do arranjo
    (`verificacao.verificar_arranjo` sem as seções: nº mínimo de barras, barra em cada vértice, espaçamento máximo,
    As,mín e As,máx; 17.3.5.3 e 18.4.2). Sem dimensionar de novo: o As,nec é o do lance processado. b, h e cobrimento
    em m, as_nec em m². `restricao`: (seção armada) → motivo ou None, as faixas do pilar-parede (15.9.3; PL.7).
    `adotado`: o arranjo do lance processado; o poligonal (L, U, T, contorno livre) e o circular usam o catálogo do
    dimensionamento deles e ρ = As/Ac com a área da seção (PL.10)."""
    from estructo.pilares.arranjo_poligonal import (
        ArranjoCircular,
        ArranjoPoligonal,
        catalogo_circular,
        catalogo_poligonal,
    )
    from estructo.pilares.arranjos import catalogo_retangular
    from estructo.pilares.verificacao import verificar_arranjo
    phi_t = estribo_da_bitola(bitola, op)
    kw = {"cobrimento": cobrimento, "estribo_mm": phi_t}
    circular, retangular = isinstance(adotado, ArranjoCircular), False
    if circular:
        catalogo = catalogo_circular(adotado.diametro, bitolas=(bitola,), espacamento_maximo_mm=op.espacamento_maximo_mm, **kw)
    elif isinstance(adotado, ArranjoPoligonal):
        catalogo = catalogo_poligonal(replace(secao, barras=[]), bitolas=(bitola,), espacamento_maximo_mm=op.espacamento_maximo_mm,
                                      **kw)
    else:
        catalogo, retangular = catalogo_retangular(b, h, bitolas=(bitola,), **kw), True
    ac = b * h if retangular else secao.momentos_de_area()[0]
    for arr in catalogo:
        if arr.area < as_nec - 1e-12:
            continue
        sec = replace(secao, barras=arr.barras(b, h, **kw) if retangular else arr.barras(secao, **kw))
        det = verificar_arranjo(sec, [("Nd", nd, 0.0, 0.0)], emenda_traspasse=op.emenda_traspasse,
                                cobrimento=cobrimento, estribo_mm=phi_t, aproveitamento=False,
                                fator_vertice=op.fator_vertice, taxa_maxima=op.taxa_maxima, circular=circular,
                                espacamento_maximo_mm=op.espacamento_maximo_mm)
        if all(v.ok for v in det) and (restricao is None or restricao(sec) is None):
            return OpcaoBitola(bitola, phi_t, arr.n_barras, arr.ny if retangular else None,
                               arr.nx - 2 if retangular else None, arr.area * 1e4, arr.area / ac * 100.0)
    return None


def _as_nec_no_processo(escolha):
    from estructo.pilares.as_necessario import as_necessario
    try:
        return as_necessario(escolha).as_nec * 1e4
    except (ValueError, ArithmeticError, AttributeError):
        return None


def _bitolas_no_processo(escolha, as_adotado: float, pilar, lance_id: str, faixas: tuple, op, cobrimento: float,
                         nd: float) -> tuple:
    """(As,nec em cm², linhas da LISPIL, índice da adotada) de um lance: o As,nec e o arranjo equivalente de cada bitola.
    PG.59 (23/12/2026): os arranjos também vão aos processos; nos pilares-parede cada um passa pelas faixas da 15.9.3 e
    a OBRA-7 levava mais de 10 min nisso, um lance por vez, no processo principal."""
    as_nec = _as_nec_no_processo(escolha)
    as_nec = as_nec if as_nec is not None else as_adotado * 1e4
    secao, arr0 = escolha.secao, escolha.arranjo
    ext = secao.extremos()
    bx, hy = float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())
    filtro = None
    if faixas:                                      # PL.7: a linha só diz «passa» se as faixas da 15.9.3 passam
        from estructo.pilares.dimensionamento import filtro_do_lance
        filtro = filtro_do_lance(pilar, lance_id, faixas, secao.concreto)
    linhas, adotada = [], -1
    for bit in sorted(op.bitolas):
        try:
            o = arranjo_equivalente(secao, bx, hy, as_nec / 1e4, bit, op, cobrimento, nd, restricao=filtro, adotado=arr0)
        except (ValueError, ArithmeticError):
            o = None
        if o is None:
            continue
        if bit == getattr(arr0, "bitola_mm", None):
            adotada = len(linhas)
        linhas.append(o)
    return as_nec, linhas, adotada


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
            r0 = proc.resultado
            nd = max((v.secao.n for v in r0.escolha.resultado.verificadas), default=0.0)
            _fck, cob = _fck_e_cobrimento(ctx, el.elemento_id, la.numero)
            tarefas.append((_bitolas_no_processo, (r0.escolha, la.as_, pilar, proc.lance_id,
                                                   tuple(getattr(r0, "faixas", ()) or ()), op, (cob or 3.0) / 100.0, nd)))
    resultados = _rodar(tarefas, ctx.edificio, processos)
    novos: dict = {}
    for pid, la, proc, op, k0 in pedidos:
        r0 = proc.resultado
        as_nec, linhas, adotada = resultados[k0]
        arr0 = r0.escolha.arranjo
        sec = r0.escolha.resultado.governante().secao
        # λ1 da 15.8.2 da combinação que governa (as seções com 2ª ordem guardam a análise de esbeltez; topo e base não)
        dirs = [d.esbeltez for v in r0.escolha.resultado.verificadas if v.secao.combinacao == sec.combinacao
                for d in v.secao.direcoes if d.esbeltez is not None]
        maior = max(dirs, key=lambda e: e.lam, default=None)
        lam = max(la.esbeltez) if la.esbeltez else (maior.lam if maior else None)
        b, h = _dimensoes(la)
        lance = LanceLispil(la.numero, la.nivel, b, h, tuple(linhas), adotada,
                            None if getattr(r0, "faixas", ()) else as_nec,
                            maior.lambda_1 if maior else None, lam,
                            _tf(sec.n), round(sec.mx * TF_CM_POR_KNM, 1) + 0.0, round(sec.my * TF_CM_POR_KNM, 1) + 0.0,
                            int(_rotulo_da_combinacao(ctx, sec.combinacao)[0] or 0),
                            sel=(arr0.n_barras, la.rho * 100.0) if la.rho is not None else None,
                            localizados=_efeito_localizado(r0))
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


def _ou_traco(n: int | None) -> str:
    return "-" if n is None else str(n)


def linhas_lance_lispil(la: LanceLispil) -> list[str]:
    """As linhas de um lance: uma por bitola que passa; a do arranjo adotado leva «L.», o número, B, H, ROS e SEL; a
    primeira leva LBDALM, LAMBDA e os esforços; a segunda, a combinação; a terceira, a chamada da nota. Larguras medidas
    na listagem de referência (a linha montada com os mesmos números é igual, caractere a caractere)."""
    sel = la.opcoes[la.adotada] if 0 <= la.adotada < len(la.opcoes) else None
    direita = [f"{la.lambda_1 or 0:>7.1f}{la.lam or 0:>8.1f}  |{la.fnd:>8.1f}{la.mxd:>14.1f}{la.myd:>15.1f}     |",
               f"{'':17}|   CASO PÓRTICO ={la.caso or la.combinacao:>4} (COMBINAÇÃO={la.combinacao:>4})   |",
               f"{'':17}|  **VER NOTA (A)**{'':24}|"]
    if la.localizados:                              # PL.7: como o TQS, só a chamada dos efeitos localizados
        direita = [f"{la.lambda_1 or 0:>7.1f}{la.lam or 0:>8.1f}  |EFEITOS LOCALIZADOS: ESF PÓRTICO ESPACIAL |"]
    linhas = []
    for k, o in enumerate(la.opcoes or (None,)):
        if o is not None and k == la.adotada and sel is not None:
            n_sel, ros = la.sel if la.sel is not None else (sel.nb, sel.rho)
            ini = f"L.{la.numero:>3}{la.b:>6.1f}{la.h:>6.1f}{ros:>4.1f}{n_sel:>4}"
        else:
            ini = " " * 25
        meio = (f"{o.bitola:>5.1f}{o.estribo:>5.1f}{o.nb:>4}{_ou_traco(o.nb_h):>4}{_ou_traco(o.nb_b):>4}{o.as_cm2:>7.2f}{o.rho:>4.1f}"
                + (f"{'':7}" if la.localizados or la.as_nec is None else f"{la.as_nec:>7.2f}")) if o is not None else f"{'SEM ARRANJO':^40}"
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
            t += linhas_lance_lispil(replace(la, numero=ctx.numero_do_lance(el.elemento_id, la.numero)))
            t += _valores_criterios(op, fck or 0.0, cob or 0.0)
        t += [f"| {'Fundacao':<{LARGURA_LISPIL - 3}}|", TRACO_LISPIL, ""]
    t += ["=" * 126] + list(NOTA_LISPIL) + ["=" * 126]
    return "\r\n".join(t) + "\r\n"


LISTAGENS["lispil"] = (listagem_lispil, "LISPIL.LST")
TITULOS_LISTAGENS["lispil"] = "LISPIL - Armadura por bitola"
