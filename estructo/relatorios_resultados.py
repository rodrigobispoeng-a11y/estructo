"""Páginas da janela «Relatórios» do edifício (frente «Apresentação dos resultados», R.1). Sem Qt: HTML simples (o
subconjunto que o QTextBrowser desenha), gerado do que `resultados_grupos` já leu do processamento global.

Pedidos do Eng. Rodrigo (28/11/2026, 11h29 a 11h39 Cuiabá):
- um relatório por grupo de elementos com indicação visual do aproveitamento e das taxas de armadura, parecido (não
  igual) com os do TQS (capturas em `privado/REF-RESUMO/`);
- tudo numa janela única de Relatórios, junto com o resumo estrutural e o resumo de materiais; a pasta de cada grupo
  no navegador abre o relatório do grupo;
- informação objetiva, com clique para descer ao detalhe: grupo → elemento → lance → combinações;
- em pilares, lance a lance: o arranjo adotado (croqui), λ e o método de 2ª ordem;
- visual limpo, bonito e intuitivo, sem exagero.

Endereços das páginas (links `estructo:<endereço>`): `inicio`, `grupo/<chave>`, `pilar/<id>`, `pilar/<id>/<lance>`;
ações: `acao:conferir/<grupo>` e `acao:desmarcar/<grupo>` (a janela trata). Croqui do lance: `<img src="croqui:<id>/
<lance>">`, desenhado pela janela a partir de `LancePilar.contornos/barras`.

Valores na unidade de apresentação do projeto (tf no perfil TQS); internamente kN, m, kPa.
"""
from __future__ import annotations

from html import escape

from estructo import resultados_grupos as rgp
from estructo import unidades as un

# cores do tema claro do Estructo (`estructo_ui/tema`: marinho, petróleo, bordas); o domínio não importa a interface
COR = {"cabecalho": "#122E4E", "cabecalho_texto": "#FFFFFF", "linha": "#FFFFFF", "linha_alt": "#F4F6F9",
       "borda": "#D3D8E0", "texto": "#1E2633", "secundario": "#5B6574", "destaque": "#1E7F78",
       "ok": "#2E7D32", "aviso": "#B26A00", "erro": "#C62828", "sem": "#7A4FB0", "barra_fundo": "#E6E9EE"}
COR_SITUACAO = {rgp.ATENDE: COR["ok"], rgp.COM_AVISOS: COR["aviso"], rgp.NAO_ATENDE: COR["erro"],
                rgp.SEM_DIMENSIONAMENTO: COR["sem"]}
ROTULO_SITUACAO = {rgp.ATENDE: "OK", rgp.COM_AVISOS: "OK com avisos", rgp.NAO_ATENDE: "Não ok",
                   rgp.SEM_DIMENSIONAMENTO: "Sem dimensionamento"}
# rótulo curto do método de 2ª ordem local na tabela do pilar (o completo vai na nota)
METODO_CURTO = {"curvatura": "PP c/ 1/r aprox.", "kappa_iterativo": "PP c/ κ aprox.", "kappa_direto": "PP c/ κ aprox.",
                "nm1r": "PP c/ N-M-1/r", "geral": "Método geral"}
RHO_MAX = 0.04          # NBR 6118:2023, 17.3.5.3.2: As,máx = 4 % Ac fora da região de emenda (escala da barra de ρ)

ESTILO = f"""
body {{ color: {COR['texto']}; font-size: 10pt; }}
h1 {{ font-size: 15pt; font-weight: 600; color: {COR['cabecalho']}; margin: 0 0 2px 0; }}
h2 {{ font-size: 12pt; font-weight: 600; color: {COR['cabecalho']}; margin: 14px 0 4px 0; }}
p.sub {{ color: {COR['secundario']}; margin: 0 0 8px 0; }}
p.nota {{ color: {COR['secundario']}; font-size: 8.5pt; margin: 1px 0; }}
table.t {{ border-collapse: collapse; }}
table.t th {{ background: {COR['cabecalho']}; color: {COR['cabecalho_texto']}; font-weight: 600; padding: 5px 8px; }}
table.t td {{ padding: 4px 8px; border-bottom: 1px solid {COR['borda']}; }}
a {{ color: {COR['destaque']}; text-decoration: none; font-weight: 600; }}
"""


# --------------------------------------------------------------------------------------------- formatação
def _sem_menos_zero(t: str) -> str:
    """«-0,00» vira «0,00»: o sinal de um valor que arredonda a zero não informa nada."""
    return t[1:] if t.startswith("-") and not any(c in "123456789" for c in t) else t


def _n(v: float | None, casas: int = 2) -> str:
    return "—" if v is None else _sem_menos_zero(un.formatar_numero(v, casas))


def _g(v: float | None, grandeza: str, casas: int = 2) -> str:
    """Valor interno na unidade da tela."""
    return "—" if v is None else _sem_menos_zero(un.formatar_numero(un.em_apresentacao(v, grandeza), casas))


def _u(grandeza: str) -> str:
    return un.unidade_de_apresentacao(grandeza)


def _faixa(par, fmt) -> str:
    if par is None:
        return "—"
    a, b = (fmt(x) for x in par)
    return a if a == b else f"{a} a {b}"


ESTACOES_LEGIVEIS = {"topo": "topo", "base": "base", "intermediaria": "intermediária",
                     "max_1a_ordem": "máximo de 1ª ordem", "envoltoria_minima": "envoltória mínima"}


def cor_da_fracao(f: float) -> str:
    """Verde até 70 %, âmbar até 100 %, vermelho acima (aproveitamento ou fração do limite)."""
    return COR["ok"] if f <= 0.70 else COR["aviso"] if f <= 1.0 + 1e-9 else COR["erro"]


def barra(fracao: float | None, texto: str = "", largura: int = 56, cor: str | None = None) -> str:
    """Barra horizontal com o texto ao lado: a parte cheia é a fração (limitada a 100 % no desenho).

    Sem `cor`, a cor segue o aproveitamento (`cor_da_fracao`); com `cor`, é fixa (ex.: fração dos que atendem)."""
    if fracao is None:
        return texto or "—"
    f = max(0.0, min(1.0, fracao))
    cheio = max(1, round(largura * f))
    vazio = largura - cheio
    celulas = f'<td width="{cheio}" bgcolor="{cor or cor_da_fracao(fracao)}" height="7"></td>'
    if vazio > 0:
        celulas += f'<td width="{vazio}" bgcolor="{COR["barra_fundo"]}" height="7"></td>'
    return (f'<table cellspacing="0" cellpadding="0" style="border-collapse:collapse"><tr>'
            f'<td style="padding:0 6px 0 0; white-space:nowrap" align="right">{texto}</td>'
            f'<td style="padding:0"><table cellspacing="0" cellpadding="0" style="border-collapse:collapse"><tr>'
            f'{celulas}</tr></table></td></tr></table>')


def selo(situacao: str) -> str:
    return f'<span style="color:{COR_SITUACAO[situacao]}; font-weight:600">{ROTULO_SITUACAO[situacao]}</span>'


def _tabela(cabecalho: list, linhas: list[list[str]], alinhar: list[str] | None = None, cab2: list | None = None) -> str:
    """Tabela com cabeçalho escuro e linhas alternadas. `cabecalho`: [(texto, colspan, rowspan)] ou textos."""
    def th(c):
        if isinstance(c, tuple):
            t, cs, rs = c
            return f'<th colspan="{cs}" rowspan="{rs}">{t}</th>'
        return f"<th>{c}</th>"
    h = ["<table class='t' cellspacing='0' width='100%'>", "<tr>" + "".join(th(c) for c in cabecalho) + "</tr>"]
    if cab2:
        h.append("<tr>" + "".join(th(c) for c in cab2) + "</tr>")
    for k, ln in enumerate(linhas):
        fundo = COR["linha_alt"] if k % 2 else COR["linha"]
        tds = []
        for j, c in enumerate(ln):
            al = alinhar[j] if alinhar and j < len(alinhar) else "center"
            tds.append(f'<td align="{al}">{c}</td>')
        h.append(f'<tr bgcolor="{fundo}">' + "".join(tds) + "</tr>")
    h.append("</table>")
    return "".join(h)


def _pagina(corpo: str) -> str:
    return f"<html><head><style>{ESTILO}</style></head><body>{corpo}</body></html>"


def _notas(*linhas: str) -> str:
    return "".join(f'<p class="nota">{t}</p>' for t in linhas)


# --------------------------------------------------------------------------------------------- contexto
class Contexto:
    """O que as páginas leem: o edifício, o resultado do global, os grupos e o registro do processamento."""

    def __init__(self, edificio, resultado, central=None, registro=None):
        self.edificio = edificio
        self.resultado = resultado
        self.registro = registro if registro is not None else getattr(edificio, "processamento", None)
        self.grupos = rgp.grupos(edificio, resultado, central) if resultado is not None else []
        self._lances: dict[str, list] = {}

    def grupo(self, chave: str):
        return next((g for g in self.grupos if g.chave == chave), None)

    def pilar(self, pilar_id: str):
        r = self.resultado
        return None if r is None or r.pilares is None else r.pilares.pilares.get(pilar_id)

    def lances(self, pilar_id: str) -> list:
        if pilar_id not in self._lances:
            p = self.pilar(pilar_id)
            self._lances[pilar_id] = rgp.lances_do_pilar(p) if p is not None else []
        return self._lances[pilar_id]


def trilha(endereco: str, ctx: Contexto) -> list[tuple[str, str | None]]:
    """A trilha do topo da janela: [(rótulo, endereço ou None para a página atual)]."""
    partes = endereco.split("/")
    t: list[tuple[str, str | None]] = [("Relatórios", "inicio")]
    if partes[0] == "grupo" and len(partes) > 1:
        t.append((rgp.TITULOS.get(partes[1], partes[1]), endereco))
    elif partes[0] == "pilar" and len(partes) > 1:
        p = ctx.pilar(partes[1])
        t.append(("Pilares", "grupo/pilares"))
        t.append((f"Pilar {p.nome if p else partes[1]}", f"pilar/{partes[1]}"))
        if len(partes) > 2:
            t.append((f"Lance {partes[2]}", endereco))
    elif partes[0] == "ocorrencias":
        t.append(("Ocorrências do processamento", endereco))
    t[-1] = (t[-1][0], None)
    return t


def pagina(endereco: str, ctx: Contexto) -> str:
    partes = endereco.split("/")
    if ctx.resultado is None:
        return _pagina("<h1>Relatórios</h1><p class='sub'>Ainda não há resultado nesta sessão. Rode o Processamento "
                       "global (ou o Dimensionar de um grupo) e os relatórios aparecem aqui.</p>")
    if partes[0] == "grupo" and len(partes) > 1:
        if partes[1] == rgp.PILARES:
            return pagina_pilares(ctx)
        return pagina_grupo(ctx, partes[1])
    if partes[0] == "pilar" and len(partes) == 2:
        return pagina_pilar(ctx, partes[1])
    if partes[0] == "pilar" and len(partes) == 3:
        return pagina_lance(ctx, partes[1], int(partes[2]))
    return pagina_inicio(ctx)


# --------------------------------------------------------------------------------------------- início
def _conferencia(ctx: Contexto, g) -> str:
    estado, reg = rgp.estado_conferencia(ctx.registro, g)
    if estado == rgp.CONFERIDO:
        quem = f" por {escape(reg.get('responsavel'))}" if reg.get("responsavel") else ""
        return (f'<span style="color:{COR["ok"]}; font-weight:600">✓ Conferido</span> '
                f'<span style="color:{COR["secundario"]}">{escape(reg.get("data", ""))}{quem}</span>')
    if estado == rgp.RESULTADO_MUDOU:
        return f'<span style="color:{COR["aviso"]}; font-weight:600">Resultado mudou desde o aceite</span>'
    return f'<span style="color:{COR["secundario"]}">Não conferido</span>'


def pagina_inicio(ctx: Contexto) -> str:
    e = ctx.edificio
    linhas = []
    for g in ctx.grupos:
        c = g.contagem()
        n = len(g.elementos)
        ok = c[rgp.ATENDE] + c[rgp.COM_AVISOS]
        def num(s):
            v = c[s]
            return f'<span style="color:{COR_SITUACAO[s]}; font-weight:600">{v}</span>' if v else "—"
        linhas.append([f'<a href="estructo:grupo/{g.chave}">{g.titulo}</a>', str(n),
                       barra(ok / n, f"{ok} de {n}", cor=COR["ok"] if ok == n else COR["aviso"]) if n else "—",
                       num(rgp.COM_AVISOS), num(rgp.NAO_ATENDE), num(rgp.SEM_DIMENSIONAMENTO), _conferencia(ctx, g)])
    corpo = [f"<h1>Relatórios — {escape(e.nome)}</h1>",
             "<p class='sub'>Resultados do último processamento, por grupo de elementos. Clique no grupo para ver "
             "os elementos; no elemento, para ver o detalhe.</p>", "<h2>Validação por grupo</h2>"]
    if linhas:
        corpo.append(_tabela(["Grupo", "Elementos", "Atendem", "Com avisos", "Não atendem", "Sem dimensionamento",
                              "Conferência"], linhas, ["left", "center", "left", "center", "center", "center",
                                                       "left"]))
    else:
        corpo.append("<p class='sub'>O processamento não trouxe nenhum grupo dimensionado.</p>")
    corpo.append("<h2>Edifício</h2>")
    corpo.append(_tabela(["Relatório", "Conteúdo"], [
        ['<span style="color:#9AA3AF">Resumo estrutural</span>',
         '<span style="color:#9AA3AF">Pavimentos, materiais, cobrimentos, ações, γz, deslocamentos (em construção, '
         'R.5)</span>'],
        ['<span style="color:#9AA3AF">Resumo de materiais</span>',
         '<span style="color:#9AA3AF">Aço por bitola, concreto, fôrma e cordoalhas por pavimento (em construção, '
         'R.6)</span>']], ["left", "left"]))
    return _pagina("".join(corpo))


# --------------------------------------------------------------------------------------------- grupo (genérico)
def _cabecalho_grupo(ctx: Contexto, g) -> str:
    c = g.contagem()
    n = len(g.elementos)
    partes = [f"{n} elemento(s)"] + [f'<span style="color:{COR_SITUACAO[s]}">{c[s]} {ROTULO_SITUACAO[s].lower()}</span>'
                                     for s in rgp.ORDEM_SITUACAO if c[s] and s != rgp.ATENDE]
    estado, _reg = rgp.estado_conferencia(ctx.registro, g)
    if estado == rgp.CONFERIDO:
        acao = f'<a href="acao:desmarcar/{g.chave}">Desfazer o aceite</a>'
    else:
        acao = f'<a href="acao:conferir/{g.chave}">Marcar o grupo como conferido</a>'
    erros = "".join(f'<p style="color:{COR["erro"]}; margin:2px 0">✗ {escape(x)}</p>' for x in g.erros)
    return (f"<h1>{g.titulo}</h1><p class='sub'>{' · '.join(partes)}</p>{erros}"
            f"<table cellspacing='0' cellpadding='6' width='100%' style='border:1px solid {COR['borda']}'>"
            f"<tr bgcolor='{COR['linha_alt']}'><td>Conferência do engenheiro: {_conferencia(ctx, g)}</td>"
            f"<td align='right'>{acao}</td></tr></table>")


def pagina_grupo(ctx: Contexto, chave: str) -> str:
    g = ctx.grupo(chave)
    if g is None:
        return _pagina(f"<h1>{rgp.TITULOS.get(chave, chave)}</h1><p class='sub'>Grupo fora do último processamento.</p>")
    linhas = [[escape(x.nome), escape(x.local or "—"), selo(x.situacao), escape("; ".join(x.motivos)) or "—"]
              for x in g.elementos]
    corpo = _cabecalho_grupo(ctx, g) + "<h2>Elementos</h2>" + _tabela(
        ["Elemento", "Local", "Situação", "Motivos e avisos"], linhas, ["center", "left", "center", "left"])
    corpo += _notas("O relatório detalhado deste grupo (taxas, aproveitamentos e página por elemento) entra nas "
                    "próximas fatias da frente; a situação e os motivos já são os do processamento.")
    return _pagina(corpo)


# --------------------------------------------------------------------------------------------- pilares
def _secoes_do_pilar(lances) -> str:
    s = []
    for la in lances:
        if la.secao not in s:
            s.append(la.secao)
    return " / ".join(s)


def pagina_pilares(ctx: Contexto) -> str:
    g = ctx.grupo(rgp.PILARES)
    if g is None:
        return pagina_grupo(ctx, rgp.PILARES)
    up = _u("pressao")
    linhas = []
    for el in g.elementos:
        lances = ctx.lances(el.elemento_id)
        ok = [la for la in lances if la.rho is not None]
        sig = rgp.faixa(la.sigma for la in ok)
        nu = rgp.faixa(la.nu for la in ok)
        lam = rgp.faixa(max(la.esbeltez) for la in ok if la.esbeltez)
        rho = rgp.faixa(la.rho for la in ok)
        aprov = max((la.aproveitamento for la in ok), default=None)
        rho_txt = _faixa(rho, lambda v: _n(v * 100, 2))
        linhas.append([
            f'<a href="estructo:pilar/{el.elemento_id}">{escape(el.nome)}</a>',
            f"1 a {len(lances)}" if len(lances) > 1 else ("1" if lances else "—"),
            _secoes_do_pilar(lances) or "—",
            _faixa(sig, lambda v: _g(v, "pressao", 0)),
            _faixa(nu, lambda v: _n(v, 2)),
            _faixa(lam, lambda v: _n(v, 0)),
            barra(rho[1] / RHO_MAX if rho else None, rho_txt),
            barra(aprov, _n(aprov * 100, 0) + " %" if aprov is not None else ""),
            selo(el.situacao)])
    corpo = _cabecalho_grupo(ctx, g) + "<h2>Lances por pilar</h2>" + _tabela(
        ["Pilar", "Lances", "Seção (cm)", f"σd ({up})", "ν", "λ máx", "ρ (%)", "Aproveitamento", "Situação"],
        linhas, ["center", "center", "center", "center", "center", "center", "left", "left", "center"])
    corpo += _notas(
        "σd = Nd/Ac e ν = Nd/(Ac·fcd) com o maior Nd de cálculo do lance (NBR 6118:2023, 15.8.2); faixa do lance mais "
        "leve ao mais carregado.",
        "λ máx: o maior entre λx e λy de cada lance (ℓe/i, 15.8.2); faixa entre os lances.",
        "ρ = As/Ac (17.3.5.3); a barra mostra o maior ρ do pilar em relação a 4 % (As,máx fora da emenda, 17.3.5.3.2).",
        "Aproveitamento: o maior das seções verificadas do pilar (solicitação/resistência na superfície de interação; "
        "acima de 100 % não atende).",
        "Clique no pilar para ver lance a lance o arranjo, a esbeltez, o método de 2ª ordem e o cisalhamento.")
    return _pagina(corpo)


def pagina_pilar(ctx: Contexto, pilar_id: str) -> str:
    from estructo.pilares.calculadora import METODOS_2A_ORDEM
    p = ctx.pilar(pilar_id)
    el = next((x for x in (ctx.grupo(rgp.PILARES).elementos if ctx.grupo(rgp.PILARES) else ())
               if x.elemento_id == pilar_id), None)
    if p is None or el is None:
        return _pagina("<h1>Pilar</h1><p class='sub'>Pilar fora do último processamento.</p>")
    lances = ctx.lances(pilar_id)
    up = _u("pressao")
    longitudinal, transversal = [], []
    for la in reversed(lances):                   # de cima para baixo, como o TQS
        lk = f'<a href="estructo:pilar/{pilar_id}/{la.numero}">{la.numero}</a>'
        if la.rho is None:
            longitudinal.append([lk, escape(la.nivel), la.secao] + ["—"] * 8 + [selo(la.situacao)])
            transversal.append([lk, escape(la.nivel), "—", "—", "—"])
            continue
        lx, ly = la.esbeltez if la.esbeltez else (None, None)
        longitudinal.append([
            lk, escape(la.nivel), la.secao, str(la.n_barras), _n(la.bitola, 1).replace(",0", ""),
            _n(la.as_ * 1e4, 2), barra(la.rho / RHO_MAX, _n(la.rho * 100, 2)), _n(la.nu, 2),
            _g(la.sigma, "pressao", 0), f"{_n(lx, 0)} / {_n(ly, 0)}",
            escape(METODO_CURTO.get(la.metodo, la.metodo or "—")),
            selo(la.situacao)])
        vx, vy = la.vsd_vrd2
        transversal.append([lk, escape(la.nivel), escape(la.estribo or "—"),
                            barra(abs(vx) if vx is not None else None, _n(abs(vx) * 100, 0) + " %" if vx is not None else ""),
                            barra(abs(vy) if vy is not None else None, _n(abs(vy) * 100, 0) + " %" if vy is not None else "")])
    metodos = sorted({la.metodo for la in lances if la.metodo})
    corpo = [f"<h1>Pilar {escape(p.nome)}</h1>",
             f"<p class='sub'>{len(lances)} lance(s) · {selo(el.situacao)}"
             + (f" · {escape('; '.join(el.motivos))}" if el.motivos else "") + "</p>",
             "<h2>Armadura longitudinal</h2>",
             _tabela([("Lance", 1, 2), ("Pavimento", 1, 2), ("Seção (cm)", 1, 2), ("Armadura", 4, 1), ("ν", 1, 2),
                      (f"σd ({up})", 1, 2), ("λx / λy", 1, 2), ("2ª ordem local", 1, 2), ("Situação", 1, 2)],
                     longitudinal, ["center", "left", "center", "center", "center", "center", "left", "center",
                                    "center", "center", "left", "center"],
                     cab2=["n", "ø (mm)", "As (cm²)", "ρ (%)"]),
             "<h2>Cisalhamento</h2>",
             _tabela([("Lance", 1, 2), ("Pavimento", 1, 2), ("Estribo", 1, 2), ("VSd/VRd2", 2, 1)], transversal,
                     ["center", "left", "center", "left", "left"], cab2=["x", "y"]),
             "<h2>Arranjo adotado por lance</h2>", _croquis(pilar_id, lances)]
    corpo.append(_notas(
        "Lance 1 é o da fundação; a tabela vai do topo para a base, como o pilar na planta.",
        "2ª ordem local (PP = pilar-padrão): " + "; ".join(escape(METODOS_2A_ORDEM.get(m, m)) for m in metodos) + "."
        if metodos else "",
        "λ = ℓe/i de cada direção (15.8.2); ρ = As/Ac (17.3.5.3); VSd/VRd2: biela comprimida (17.4.2.2).",
        "Clique no número do lance para ver as combinações verificadas (análise local)."))
    return _pagina("".join(corpo))


def _croquis(pilar_id: str, lances) -> str:
    cel = []
    for la in reversed(lances):
        if not la.contornos:
            continue
        arm = f"{la.n_barras} ø{_n(la.bitola, 1).replace(',0', '')}" if la.n_barras else ""
        cel.append(f'<td align="center" valign="bottom" style="padding:4px 10px">'
                   f'<img src="croqui:{pilar_id}/{la.numero}"><br>'
                   f'<b>Lance {la.numero}</b> · {escape(la.nivel)}<br>'
                   f'<span style="color:{COR["secundario"]}">{la.secao} · {arm} · {escape(la.estribo)}</span></td>')
    if not cel:
        return "<p class='sub'>Sem arranjo dimensionado.</p>"
    linhas = ["<tr>" + "".join(cel[k:k + 5]) + "</tr>" for k in range(0, len(cel), 5)]
    return "<table cellspacing='0'>" + "".join(linhas) + "</table>"


def pagina_lance(ctx: Contexto, pilar_id: str, numero: int) -> str:
    p = ctx.pilar(pilar_id)
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    if p is None or la is None:
        return _pagina("<h1>Lance</h1><p class='sub'>Lance fora do último processamento.</p>")
    uf, um = _u("forca"), _u("momento")
    por_comb: dict[str, list] = {}
    for s in la.secoes:
        por_comb.setdefault(s[0], []).append(s)
    pior = max((s[5] for s in la.secoes), default=None)
    linhas = []
    for comb, secoes in por_comb.items():
        # por estação, a seção que governa (o pilar-padrão gera várias por estação: mínimos, 2ª ordem)
        est: dict[str, tuple] = {}
        for s in secoes:
            if s[1] not in est or s[5] > est[s[1]][5]:
                est[s[1]] = s
        for k, (estacao, s) in enumerate(est.items()):
            negrito = pior is not None and abs(s[5] - pior) < 1e-9
            ap = _n(s[5] * 100, 0) + " %"
            linhas.append([escape(comb) if k == 0 else "",
                           escape(ESTACOES_LEGIVEIS.get(estacao, estacao)), _g(s[2], "forca"), _g(s[3], "momento"),
                           _g(s[4], "momento"), barra(s[5], f"<b>{ap}</b>" if negrito else ap)])
    corpo = [f"<h1>Pilar {escape(p.nome)} — lance {numero}</h1>",
             f"<p class='sub'>{escape(la.nivel)} · {la.secao} cm · {selo(la.situacao)}</p>",
             "<h2>Análise local (seções verificadas)</h2>",
             _tabela(["Combinação", "Seção", f"Nd ({uf})", f"Mxd ({um})", f"Myd ({um})", "Sd/Rd"], linhas,
                     ["left", "center", "right", "right", "right", "left"]),
             _notas("Por combinação e estação do lance, a seção que governa (maior Sd/Rd), já com o momento mínimo "
                    "(11.3.3.4.3) e a 2ª ordem local; em negrito, a que governa o lance.",
                    "Sd/Rd: aproveitamento na superfície de interação com N constante (17.2).")]
    return _pagina("".join(corpo))
