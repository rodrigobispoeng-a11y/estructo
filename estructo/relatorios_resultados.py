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
ações: `acao:conferir/<grupo>` e `acao:desmarcar/<grupo>` (aceite), `acao:3d/<id>` (o elemento em 3D com os
vizinhos em transparência), `acao:interacao/<pilar>/<lance>` (curvas de interação), `acao:esforcos/<id>` (diagramas
no pórtico) e `acao:diagramas/<viga>` (Diagramas da viga); a janela trata. Croqui do lance: `<img src="croqui:<id>/
<lance>">`, desenhado pela janela a partir de `LancePilar.contornos/barras`.

Valores na unidade de apresentação do projeto (tf no perfil TQS); internamente kN, m, kPa.
"""
from __future__ import annotations

import re
from collections import Counter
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


def _pct(v: float | None, casas: int = 0) -> str:
    return "" if v is None else _n(v * 100, casas) + " %"


def cor_da_fracao(f: float) -> str:
    """Verde até 70 %, âmbar até 100 %, vermelho acima (aproveitamento ou fração do limite)."""
    return COR["ok"] if f <= 0.70 else COR["aviso"] if f <= 1.0 + 1e-9 else COR["erro"]


def cor_do_perfil(f: float) -> str:
    """Perfil de aço (Eng. Rodrigo, 25/12/2026): verde se passa, vermelho se não passa, sem o âmbar."""
    return COR["ok"] if f <= 1.0 + 1e-6 else COR["erro"]


def barra(fracao: float | None, texto: str = "", largura: int = 56, cor: str | None = None,
          largura_texto: int = 62) -> str:
    """Barra horizontal com o texto ao lado: a parte cheia é a fração (limitada a 100 % no desenho).

    A barra é uma imagem (`barra:<fração>/<cor>`, desenhada pela janela) de largura fixa, e o texto fica numa célula de
    largura fixa alinhada à direita: as barras de uma coluna começam e terminam no mesmo ponto (pedido do Eng. Rodrigo,
    28/11/2026: «mantenha os alinhamentos», «não deixe colunas com conteúdos desalinhados»).
    Sem `cor`, a cor segue o aproveitamento (`cor_da_fracao`); com `cor`, é fixa (ex.: fração dos que atendem)."""
    if fracao is None:
        return texto or "—"
    c = (cor or cor_da_fracao(fracao)).lstrip("#")
    return (f'<table cellspacing="0" cellpadding="0"><tr>'
            f'<td width="{largura_texto}" style="padding:0 6px 0 0; white-space:nowrap" align="right">{texto}</td>'
            f'<td valign="middle"><img src="barra:{max(0.0, float(fracao)):.4f}/{c}" width="{largura}" height="8">'
            f'</td></tr></table>')


# cores dos grupos nos gráficos de consumo (tons sóbrios do tema; uma cor por grupo em todos os gráficos)
COR_GRUPO = {"Pilares": "#1E7F78", "Vigas": "#3B6EA8", "Lajes": "#9BB3CF", "Escadas": "#C08A2E",
             "Fundações": "#7A4FB0", "Muros e cortinas": "#5B6574"}
LARGURA_PILHA = 300            # px, a barra empilhada dos gráficos de consumo


def pilha(partes: list[tuple[float, str]], escala: float, largura: int = LARGURA_PILHA) -> str:
    """Barra empilhada (`pilha:<largura>/<fração>-<cor>_…`, desenhada pela janela): cada parte é (valor, cor), a
    escala é o valor que enche a barra (o maior total do gráfico); largura fixa para as barras alinharem."""
    if escala <= 0:
        return ""
    spec = "_".join(f"{max(0.0, v) / escala:.4f}-{c.lstrip('#')}" for v, c in partes if v > 0)
    return f'<img src="pilha:{largura}/{spec}" width="{largura}" height="12">'


def legenda(grupos) -> str:
    itens = [f"<span style='color:{COR_GRUPO.get(g, COR['secundario'])}'>■</span> {escape(g)}" for g in grupos]
    return f"<p class='sub' style='margin:2px 0 6px 0'>{' &nbsp; '.join(itens)}</p>"


def barra_de_acoes(*itens: tuple[str, str, str]) -> str:
    """Os atalhos da página do elemento (pedido do Eng. Rodrigo, 28/11/2026: ao clicar num pilar, vê-lo em 3D com as
    vigas chegando nele em transparência, entrar nas curvas resistentes e ver os diagramas de normal e momento; o
    mesmo nos outros elementos). Itens: (ação, alvo, rótulo)."""
    links = [f"<a href='acao:{a}/{alvo}' style='color:{COR['destaque']}; text-decoration:none'>{escape(rot)}</a>"
             for a, alvo, rot in itens]
    sep = f" <span style='color:{COR['borda']}'>|</span> "
    return f"<p style='margin:4px 0 8px 0'>{sep.join(links)}</p>"


def barra_do_memorial(chave: str, elemento_id: str = "") -> str:
    """M.7: o atalho «Memorial de cálculo» do elemento (a janela pergunta onde gravar o PDF)."""
    alvo = f"{chave}/{elemento_id}" if elemento_id else chave
    rotulo = "Memorial de cálculo deste elemento" if elemento_id else "Memorial de cálculo do grupo"
    return barra_de_acoes(("memorial", alvo, rotulo))


def selo(situacao: str) -> str:
    return f'<span style="color:{COR_SITUACAO[situacao]}; font-weight:600">{ROTULO_SITUACAO[situacao]}</span>'


def _tabela(cabecalho: list, linhas: list[list[str]], alinhar: list[str] | None = None, cab2: list | None = None,
            larguras: list[int] | None = None) -> str:
    """Tabela com cabeçalho escuro e linhas alternadas. `cabecalho`: [(texto, colspan, rowspan)] ou textos. Uma linha
    que é texto (e não lista) é o título de uma seção (R.4: um pavimento), na largura toda da tabela.

    O título de cada coluna segue o alinhamento do conteúdo dela (pedido do Eng. Rodrigo, 28/11/2026: «não deixe
    colunas com conteúdos desalinhados»); um título que abrange várias colunas fica centrado sobre elas. `larguras`
    (R.8): a de cada coluna, em %, na tabela larga em que a divisão automática corta palavras no papel."""
    def al(j):
        return alinhar[j] if alinhar and j < len(alinhar) else "center"

    h = ["<table class='t' cellspacing='0' width='100%'>"]
    ths, sob = [], []                       # sob: colunas sob os títulos de colspan > 1 (recebem o cab2)
    j = 0
    for c in cabecalho:
        t, cs, rs = c if isinstance(c, tuple) else (c, 1, 1)
        a = al(j) if cs == 1 else "center"
        largura = f' width="{larguras[j]}%"' if larguras and cs == 1 else ""
        ths.append(f'<th colspan="{cs}" rowspan="{rs}" align="{a}"{largura}>{t}</th>')
        if cs > 1:
            sob.extend(range(j, j + cs))
        j += cs
    h.append("<tr>" + "".join(ths) + "</tr>")
    if cab2:
        h.append("<tr>" + "".join(f'<th align="{al(sob[k]) if k < len(sob) else "center"}">{c}</th>'
                                  for k, c in enumerate(cab2)) + "</tr>")
    k, n_colunas = 0, j
    for ln in linhas:
        if isinstance(ln, str):            # linha de seção (o pavimento), na largura toda: as colunas seguem alinhadas
            h.append(f'<tr><td colspan="{n_colunas}" style="padding:8px 8px 3px 8px; border-bottom:2px solid '
                     f'{COR["cabecalho"]}; color:{COR["cabecalho"]}; font-weight:600">{ln}</td></tr>')
            k = 0
            continue
        fundo = COR["linha_alt"] if k % 2 else COR["linha"]
        k += 1
        h.append(f'<tr bgcolor="{fundo}">' + "".join(f'<td align="{al(j)}">{c}</td>' for j, c in enumerate(ln))
                 + "</tr>")
    h.append("</table>")
    return "".join(h)


def _pagina(corpo: str) -> str:
    return f"<html><head><style>{ESTILO}</style></head><body>{corpo}</body></html>"


def aviso_detalhes_fora(c) -> str:
    """D1 (revisão de 10/12/2026): detalhes cujo aço não entrou no consumo (`Consumo.detalhes_fora`), em destaque,
    para o total de aço não parecer completo. Vazio se todos entraram."""
    fora = getattr(c, "detalhes_fora", None) or []
    if not fora:
        return ""
    itens = "".join(f"<li>{escape(t)}</li>" for t in fora)
    return (f"<p style='color:{COR['aviso']}'><b>Aço de {len(fora)} detalhe(s) fora da soma</b> (o resumo de aço "
            f"do detalhe não pôde ser montado; o total de aço está abaixo do real):</p><ul>{itens}</ul>")


def _notas(*linhas: str) -> str:
    return "".join(f'<p class="nota">{t}</p>' for t in linhas)


# --------------------------------------------------------------------------------------------- contexto
class Contexto:
    """O que as páginas leem: o edifício, o resultado do global, os grupos e o registro do processamento."""

    def __init__(self, edificio, resultado, central=None, registro=None, projeto=None):
        self.edificio = edificio
        self.projeto = projeto
        self.resultado = resultado
        self.registro = registro if registro is not None else getattr(edificio, "processamento", None)
        self.grupos = rgp.grupos(edificio, resultado, central) if resultado is not None else []
        self._lances: dict[str, list] = {}
        self._pisos_abaixo: dict[str, int] | None = None    # PL.10: pilar → pisos abaixo do primeiro lance dele
        self.comparacao: list = []
        self.caminho_base = ""               # base de índices do escritório (faixa típica); vazio = sem base          # IndicesEdificio escolhidos na «Comparar edifícios» (o 1º é a referência)
        self._vigas: dict[str, object] = {}
        self._ligacoes: dict | None = None
        self._pecas_dos_pilares: dict = {}              # PRE.15b: as armaduras únicas, guardadas quando há grupos
        self._memorias: dict[tuple, object] = {}             # R.1c: (pilar, lance) → memória do lance

    def grupo(self, chave: str):
        return next((g for g in self.grupos if g.chave == chave), None)

    def pilar(self, pilar_id: str):
        r = self.resultado
        return None if r is None or r.pilares is None else r.pilares.pilares.get(pilar_id)

    def viga(self, viga_id: str):
        """(id do pavimento, VigaProcessada) da viga no último processamento, ou (None, None)."""
        for pav_id, proc in (getattr(self.resultado, "vigas", None) or {}).items():
            vp = proc.vigas.get(viga_id)
            if vp is not None:
                return pav_id, vp
        return None, None

    def resumo_viga(self, viga_id: str):
        if viga_id not in self._vigas:
            _pav, vp = self.viga(viga_id)
            self._vigas[viga_id] = rgp.resumo_da_viga(vp) if vp is not None else None
        return self._vigas[viga_id]

    def lance_processado(self, pilar_id: str, numero: int):
        """O lance do processamento (com `resultado.escolha.secao` e `resultado.solicitacoes`, para as curvas de
        interação), na numeração dos relatórios: 1 = o mais baixo."""
        p = self.pilar(pilar_id)
        if p is None:
            return None
        ordenados = sorted(p.lances, key=lambda la: la.cota_base)
        return ordenados[numero - 1] if 1 <= numero <= len(ordenados) else None

    def numero_do_lance(self, pilar_id: str, numero: int) -> int:
        """PL.10: o número que os relatórios mostram para o lance `numero` do pilar (1 = o mais baixo dele, a chave das
        páginas): o do piso do topo, contado do primeiro lance do edifício, como o TQS. O pilar que nasce no piso 1 vai
        de 2 em diante (obra-padrão: P16, lances 2 a 8 na SELEC, na LISPIL e na CARPIL)."""
        if self._pisos_abaixo is None:
            from estructo.modelo.elementos import trechos_do_pilar
            primeira: dict[str, int] = {}
            for k, i in enumerate(getattr(self.edificio, "instancias", list)()):
                primeira.setdefault(i.pavimento_id, k)
            nasce = {p.id: primeira[p.nasce_pavimento_id] for p in getattr(self.edificio, "pilares", ())
                     if p.nasce_pavimento_id in primeira and trechos_do_pilar(self.edificio, p)}
            base = min(nasce.values(), default=0)
            self._pisos_abaixo = {pid: k - base for pid, k in nasce.items()}
        return numero + self._pisos_abaixo.get(pilar_id, 0)

    def _ligacoes_dos_pilares(self) -> dict | None:
        """PRE.13b: o que as vigas trazem aos pilares pré-moldados, calculado uma vez por processamento."""
        if self.projeto is None or not self.resultado.pilares.esforcos:
            return None
        if self._ligacoes is None:
            from estructo.aplicacoes import ligacoes_do_pilar
            self._ligacoes = ligacoes_do_pilar.do_modelo(self.projeto, self.edificio, dict(getattr(self.resultado, "vigas", None) or {}), processar=False,
                                                        diafragmas=getattr(self.resultado, "diafragmas", None))
        return self._ligacoes

    def memoria_do_lance(self, pilar_id: str, numero: int):
        """R.1c: a memória do lance pela `pilares.memoria_pilar` (fonte única com o memorial em PDF), com os mesmos
        critérios do processamento (`aplicacoes.memorias.memorias_de_pilares`); None fora do último processamento."""
        chave = (pilar_id, numero)
        if chave not in self._memorias:
            from dataclasses import replace

            from estructo.aplicacoes.memorias import memorias_de_pilares
            p, la = self.pilar(pilar_id), self.lance_processado(pilar_id, numero)
            m = None
            if p is not None and la is not None:
                proc = replace(self.resultado.pilares, pilares={pilar_id: replace(p, lances=[la], avisos=[])})
                ms = memorias_de_pilares(self.edificio, {"pilares": proc, "ligacoes_dos_pilares": self._ligacoes_dos_pilares(),
                                                         "pecas_dos_pilares": self._pecas_dos_pilares}, projeto=self.projeto)
                m = ms[0] if ms else None
            self._memorias[chave] = m
        return self._memorias[chave]

    def lances(self, pilar_id: str) -> list:
        if pilar_id not in self._lances:
            p = self.pilar(pilar_id)
            self._lances[pilar_id] = rgp.lances_do_pilar(p) if p is not None else []
        return self._lances[pilar_id]


# R.4 e R.9: grupo → prefixo da página do elemento (lajes, muros, cortinas, piscinas e escadas; pilares e vigas têm as suas acima)
PAGINA_DO_ELEMENTO = {rgp.LAJES: "laje", rgp.MUROS: "muro", rgp.CORTINAS: "cortina",
                      rgp.PISCINAS: "piscina", rgp.ESCADAS: "escada"}                      # R.9


def endereco_do_elemento(ctx: Contexto, elemento_id: str) -> str:
    """A página da verificação de um elemento do modelo (pedido de 28/11/2026: da marcação de erro na folha de
    emissão ao relatório de verificação): pilar e viga têm página própria; os outros, a do grupo; fora do último
    processamento, o início."""
    for g in ctx.grupos:
        if any(el.elemento_id == elemento_id for el in g.elementos):
            if g.chave == rgp.PILARES:
                return f"pilar/{elemento_id}"
            if g.chave == rgp.VIGAS:
                return f"viga/{elemento_id}"
            if g.chave in PAGINA_DO_ELEMENTO:                            # R.4
                return f"{PAGINA_DO_ELEMENTO[g.chave]}/{elemento_id}"
            return f"grupo/{g.chave}"
    if any(p.elemento_id == elemento_id for p in getattr(getattr(ctx.resultado, "metalicas", None), "perfis", ())):
        return f"perfil/{elemento_id}"                                   # MET.21b
    return "inicio"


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
            t.append((f"Lance {ctx.numero_do_lance(partes[1], int(partes[2]))}", endereco))
    elif partes[0] == "viga" and len(partes) > 1:
        r = ctx.resumo_viga(partes[1])
        t.append(("Vigas", "grupo/vigas"))
        t.append((f"Viga {r.nome if r else partes[1]}", endereco))
    elif partes[0] in PAGINA_DO_ELEMENTO.values() and len(partes) > 1:      # R.4 e R.9
        chave = next(k for k, v in PAGINA_DO_ELEMENTO.items() if v == partes[0])
        g = ctx.grupo(chave)
        el = next((x for x in (g.elementos if g else ()) if x.elemento_id == partes[1]), None)
        t.append((rgp.TITULOS[chave], f"grupo/{chave}"))
        t.append((f"{partes[0].capitalize()} {el.nome if el else partes[1]}", endereco))
    elif partes[0] == "resumo":
        t.append(("Resumo estrutural", endereco))
    elif partes[:2] == ["geral", "vigas"]:             # R.8
        t.append(("Relatório geral de vigas", "geral/vigas"))
        if len(partes) > 2:
            pav = next((x for x in getattr(ctx.edificio, "pavimentos", ()) if x.id == partes[2]), None)
            t.append((pav.nome if pav else partes[2], endereco))
    elif partes[0] == "materiais":                     # R.6
        t.append(("Resumo de plantas e materiais", "materiais"))
        if len(partes) > 1:                            # PV.1: quantitativos de um pavimento
            pav = next((x for x in getattr(ctx.edificio, "pavimentos", ()) if x.id == partes[1]), None)
            t.append((f"Quantitativos {pav.nome if pav else partes[1]}", endereco))
    elif partes[0] == "incendio":                      # INC.3
        t.append(("Situação de incêndio", endereco))
    elif partes[0] in ("perfis", "perfil"):            # MET.21
        t.append(("Perfis de aço", "perfis"))
        if len(partes) > 1:
            from estructo.aco.relatorio import nome_do_elemento
            t.append((nome_do_elemento(ctx, partes[1]), endereco))
    elif partes[0] == "pecas":                         # PRE.4
        t.append(("Peças pré-moldadas", endereco))
    elif partes[0] == "avaliacao":                     # FR.9b
        t.append(("Avaliação prévia", endereco))
    elif partes[0] == "comparar":
        t.append(("Resumo estrutural", "resumo"))
        t.append(("Comparar edifícios", endereco))
    elif partes[0] == "ocorrencias":
        t.append(("Ocorrências do processamento", endereco))
    elif partes[0] == "tqs":                           # PL.1: relatório de pilares no layout do TQS
        from estructo.relatorios_pilares_tqs import trilha as trilha_tqs
        t.extend(trilha_tqs(partes[1:], ctx))
    t[-1] = (t[-1][0], None)
    return t


def pagina(endereco: str, ctx: Contexto) -> str:
    partes = endereco.split("/")
    if partes[0] == "comparar":                       # o consumo não depende do processamento
        from estructo.comparacao_edificios import pagina_comparacao
        precos = None
        if getattr(ctx, "projeto", None) is not None:
            from estructo.consumo import precos_do_projeto
            precos = precos_do_projeto(ctx.projeto, ctx.edificio)
        from estructo import base_indices as bi
        caminho = getattr(ctx, "caminho_base", "") or ""
        return pagina_comparacao(list(getattr(ctx, "comparacao", []) or []), precos,
                                 bi.ler(caminho) if caminho else [], caminho)
    if partes[0] == "materiais":                       # R.6 (o consumo não depende do processamento)
        from estructo.resumo_materiais import pagina_materiais, pagina_materiais_do_pavimento
        if len(partes) > 1:                            # PV.1: o pavimento escolhido na árvore
            return pagina_materiais_do_pavimento(ctx, partes[1])
        return pagina_materiais(ctx)
    if partes[0] == "pecas":                           # PRE.4 (só geometria)
        from estructo.relatorio_pecas import pagina as pagina_pecas
        return pagina_pecas(ctx)
    if partes[0] == "avaliacao":                       # FR.9b (picos só com processamento; taxa e semelhança sem)
        from estructo.avaliacao_previa import pagina_avaliacao
        return pagina_avaliacao(ctx)
    if ctx.resultado is None:
        materiais = ("<p><a href='estructo:materiais'>Resumo de plantas e materiais</a> (concreto, fôrmas, aço, cordoalhas e "
                     "custo estimado; não depende do processamento)</p>"
                     "<p><a href='estructo:avaliacao'>Avaliação prévia</a> (taxa de aço × quantitativo preliminar e "
                     "pavimentos semelhantes; os picos pedem o processamento)</p>" + _linha_das_pecas(ctx.edificio)
                     if getattr(ctx, "edificio", None) is not None else "")
        return _pagina("<h1>Relatórios</h1><p class='sub'>Ainda não há resultado nesta sessão. Rode o Processamento "
                       "global (ou o Dimensionar de um grupo) e os relatórios aparecem aqui.</p>" + materiais)
    if partes[0] == "tqs":                             # PL.1: relatório de pilares no layout do TQS
        from estructo.relatorios_pilares_tqs import pagina as pagina_tqs
        return pagina_tqs(partes[1:], ctx)
    if partes[0] == "grupo" and len(partes) > 1:
        if partes[1] == rgp.PILARES:
            return pagina_pilares(ctx, partes[2:] == [POR_USO])
        if partes[1] == rgp.VIGAS:
            return pagina_vigas(ctx, partes[2:] == [POR_USO])
        if partes[1] in (rgp.SAPATAS, rgp.BLOCOS):
            return pagina_fundacoes(ctx, partes[1])
        if partes[1] in (rgp.LAJES, rgp.MUROS, rgp.CORTINAS):            # R.4
            from estructo import relatorios_lajes_contencoes as rlc
            return {rgp.LAJES: rlc.pagina_lajes, rgp.MUROS: rlc.pagina_muros,
                    rgp.CORTINAS: rlc.pagina_cortinas}[partes[1]](ctx)
        if partes[1] in (rgp.PISCINAS, rgp.ESCADAS):                       # R.9
            from estructo import relatorios_piscinas_escadas as rpe
            return (rpe.pagina_piscinas if partes[1] == rgp.PISCINAS else rpe.pagina_escadas)(ctx)
        return pagina_grupo(ctx, partes[1])
    if partes[0] in ("piscina", "escada") and len(partes) == 2:             # R.9
        from estructo import relatorios_piscinas_escadas as rpe
        return (rpe.pagina_piscina if partes[0] == "piscina" else rpe.pagina_escada)(ctx, partes[1])
    if partes[0] in ("laje", "muro", "cortina") and len(partes) == 2:   # R.4
        from estructo import relatorios_lajes_contencoes as rlc
        return {"laje": rlc.pagina_laje, "muro": rlc.pagina_muro, "cortina": rlc.pagina_cortina}[partes[0]](
            ctx, partes[1])
    if partes[0] == "resumo":
        return pagina_resumo(ctx)
    if partes[:2] == ["geral", "vigas"]:               # R.8: relatório geral de vigas por pavimento
        from estructo.relatorio_geral_vigas import pagina as pagina_geral
        return pagina_geral(ctx, partes[2] if len(partes) > 2 else "")
    if partes[0] == "incendio":                        # INC.3
        from estructo.incendio.relatorio import pagina as pagina_incendio
        return pagina_incendio(ctx)
    if partes[0] in ("perfis", "perfil"):              # MET.21
        from estructo.aco import relatorio as perfis
        return perfis.pagina_do_elemento(ctx, partes[1]) if len(partes) > 1 else perfis.pagina(ctx)
    if partes[0] == "viga" and len(partes) == 2:
        return pagina_viga(ctx, partes[1])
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


def _linha_das_pecas(edificio) -> str:
    """PRE.4: o relatório das peças, só no edifício pré-moldado."""
    from estructo.modelo.pre_moldado import e_pre_moldado
    if not e_pre_moldado(edificio):
        return ""
    return f"<p><a href='estructo:pecas'>Peças pré-moldadas</a> ({CONTEUDO_PECAS})</p>"


CONTEUDO_PECAS = "comprimento real, folgas, volume e peso de cada peça; não depende do processamento"


def _validacao(ctx: Contexto) -> str:
    """A tabela «Validação por grupo» da página inicial."""
    linhas = []

    def linha(endereco, titulo, c, n, conferencia):
        ok = c[rgp.ATENDE] + c[rgp.COM_AVISOS]

        def num(s):
            v = c[s]
            return f'<span style="color:{COR_SITUACAO[s]}; font-weight:600">{v}</span>' if v else "—"
        linhas.append([f'<a href="estructo:{endereco}">{titulo}</a>', str(n),
                       barra(ok / n, f"{ok} de {n}", cor=COR["ok"] if ok == n else COR["aviso"]) if n else "—",
                       num(rgp.COM_AVISOS), num(rgp.NAO_ATENDE), num(rgp.SEM_DIMENSIONAMENTO), conferencia])
    de_aco: dict[str, list[str]] = {}               # MET.21b: a peça de aço conta uma vez, pelo pior trecho
    for p in getattr(getattr(ctx.resultado, "metalicas", None), "perfis", ()):
        de_aco.setdefault(p.elemento_id, []).append(p.situacao)
    for g in ctx.grupos:
        if g.elementos or not de_aco:               # no edifício de aço, vigas e pilares de concreto sem peça não aparecem
            linha(f"grupo/{g.chave}", g.titulo, g.contagem(), len(g.elementos), _conferencia(ctx, g))
    if de_aco:
        linha("perfis", "Perfis de aço", Counter(rgp.pior(*s) for s in de_aco.values()), len(de_aco), "—")
    # R.10: o grupo que existe no modelo e não veio no processamento não pode sumir da lista
    for chave, n in grupos_sem_resultado(ctx):
        linhas.append([escape(rgp.TITULOS[chave]), str(n), f'<span style="color:{COR["sem"]}">Sem resultado</span>',
                       "—", "—", "—", f'<span style="color:{COR["secundario"]}">Falta o Gerar detalhamento</span>'])
    if not linhas:
        return "<p class='sub'>O processamento não trouxe nenhum grupo dimensionado.</p>"
    return _tabela(["Grupo", "Elementos", "Atendem", "Com avisos", "Não atendem", "Sem dimensionamento", "Conferência"],
                   linhas, ["left", "center", "left", "center", "center", "center", "left"])


def pagina_inicio(ctx: Contexto) -> str:
    e = ctx.edificio
    corpo = [f"<h1>Relatórios — {escape(e.nome)}</h1>",
             "<p class='sub'>Resultados do último processamento, por grupo de elementos. Clique no grupo para ver "
             "os elementos; no elemento, para ver o detalhe.</p>", "<h2>Validação por grupo</h2>", _validacao(ctx)]
    corpo.append(_a_conferir(ctx))
    corpo.append(_mais_solicitados(ctx))
    corpo.append("<h2>Edifício</h2>")
    corpo.append(_tabela(["Relatório", "Conteúdo"], [
        ['<a href="estructo:resumo">Resumo estrutural</a>',
         'Dados do edifício, durabilidade, modelo, ações, estabilidade global, serviço, parâmetros qualitativos e '
         'quantitativos, consumo e avisos'],
        ['<a href="estructo:geral/vigas">Relatório geral de vigas</a>',                       # R.8
         'Por pavimento: geometria, flexão, cisalhamento, torção e reações de cada vão de todas as vigas'],
        ['<a href="estructo:incendio">Situação de incêndio</a>',                            # INC.3
         'Vigas, lajes e pilares contra as dimensões e distâncias mínimas do TRRF (NBR 15200)'],
        *([['<a href="estructo:perfis">Perfis de aço</a>', "Aproveitamento de pilares, vigas e barras metálicas (NBR 8800 e NBR 14762)"]]
          if getattr(ctx.resultado, "metalicas", None) is not None else []),                 # MET.21
        ['<a href="estructo:materiais">Resumo de plantas e materiais</a>',
         'Relação de plantas, aço por bitola, concreto, fôrmas e cordoalhas por pavimento, índices, custos por '
         'piso e preços cadastrados'],
        ['<a href="estructo:avaliacao">Avaliação prévia</a>',                                 # FR.9b
         'Picos de esforço por pavimento, taxa de aço × quantitativo preliminar e pavimentos semelhantes para '
         'reaproveitar a armação'],
        *([['<a href="estructo:pecas">Peças pré-moldadas</a>', CONTEUDO_PECAS.capitalize()]]
          if _linha_das_pecas(e) else []),                                                   # PRE.4
        ['<a href="acao:pdf_completo/">Relatório completo em PDF</a>',                        # R.7
         'Capa, sumário, os grupos com a página de cada elemento, os resumos e as ocorrências num PDF A4']],
        ["left", "left"]))
    return _pagina("".join(corpo))


def grupos_sem_resultado(ctx: Contexto) -> list[tuple[str, int]]:
    """R.10: [(grupo, nº de elementos no modelo)] dos que saem no detalhamento (lajes, muros, cortinas, piscinas e
    escadas) e não têm resultado no último processamento."""
    pavimentos = getattr(ctx.edificio, "pavimentos", None) or []
    vieram = {g.chave for g in ctx.grupos}
    saida = []
    for chave in (rgp.LAJES, rgp.MUROS, rgp.CORTINAS, rgp.PISCINAS, rgp.ESCADAS):
        n = sum(1 for p in pavimentos for x in getattr(p, chave, None) or []
                if chave != rgp.LAJES or not getattr(x, "base_elastica", 0.0))   # o radier sai nas fundações
        if n and chave not in vieram:
            saida.append((chave, n))
    return saida


def _maior(itens):
    """O item de maior fração (o último campo) entre os que têm fração, ou None."""
    com = [x for x in itens if x[-1] is not None]
    return max(com, key=lambda x: x[-1]) if com else None


def mais_solicitados(ctx: Contexto) -> list[tuple]:
    """R.10: [(grupo, elemento, endereço, local, verificação, fração)], o elemento mais solicitado de cada verificação,
    do maior ao menor. Só lê o que as páginas dos grupos já mostram."""
    saida = []
    g = ctx.grupo(rgp.PILARES)
    if g is not None:
        x = _maior((el, la, la.aproveitamento) for el in g.elementos for la in ctx.lances(el.elemento_id))
        if x is not None:
            el, la, f = x
            saida.append((g.titulo, el.nome, f"pilar/{el.elemento_id}/{la.numero}", la.nivel,
                          "Flexão composta (solicitação/resistência)", f))
    g = ctx.grupo(rgp.VIGAS)
    if g is not None:
        resumos = [(el, ctx.resumo_viga(el.elemento_id)) for el in g.elementos]
        resumos = [(el, r) for el, r in resumos if r is not None and not r.erro]
        for nome, campo in (("Cortante, VSd/VRd2", "vsd_vrd2_max"), ("Torção com cortante", "torcao_max"),
                            ("Flecha / limite", "flecha_rel_max")):
            x = _maior((el, getattr(r, campo)) for el, r in resumos)
            if x is not None:
                saida.append((g.titulo, x[0].nome, f"viga/{x[0].elemento_id}", x[0].local, nome, x[1]))
    for chave, nome, campo in ((rgp.SAPATAS, "Tensão no solo, σ/σadm", 4), (rgp.BLOCOS, "Carga na estaca, R/adm", 5)):
        g = ctx.grupo(chave)
        if g is None:
            continue
        x = _maior((el, _fracao(el, campo)) for el in g.elementos)
        if x is not None:
            saida.append((g.titulo, x[0].nome, f"grupo/{chave}", x[0].local, nome, x[1]))
    return sorted(saida, key=lambda x: -x[-1])


def _fracao(el, campo: int) -> float | None:
    """A razão «valor / limite» da coluna `campo` da tabela do processamento da sapata ou do bloco."""
    par = _razao_de_texto(el.valores[campo]) if len(el.valores) >= 12 else None
    return par[0] / par[1] if par else None


def _mais_solicitados(ctx: Contexto) -> str:
    linhas = [[escape(grupo), f'<a href="estructo:{endereco}">{escape(nome)}</a>', escape(local or "—"),
               escape(verificacao), barra(f, _pct(f))]
              for grupo, nome, endereco, local, verificacao, f in mais_solicitados(ctx)]
    if not linhas:
        return ""
    return "<h2>Mais solicitados</h2>" + _tabela(["Grupo", "Elemento", "Local", "Verificação", "Aproveitamento"], linhas,
                                                 ["left", "center", "left", "left", "left"])


A_CONFERIR_MAX = 12            # linhas de «O que conferir primeiro» na página inicial; o resto fica no grupo


def motivo_curto(nome: str, motivo: str) -> str:
    """O motivo na unidade da tela, sem o código da Central nem o nome do elemento (que já está ao lado)."""
    return _texto_de_tela(re.sub(rf"^(?:[A-Z]+(?:-[A-Z]+)*-\d+[a-z]?: )?(?:{re.escape(nome)}: )?", "", motivo))


def _a_conferir(ctx: Contexto) -> str:
    """R.10: o que não atende, o que ficou sem dimensionamento e os avisos que pedem decisão, do pior ao melhor."""
    itens = sorted(((g, el) for g in ctx.grupos for el in g.elementos if el.situacao != rgp.ATENDE),
                   key=lambda x: rgp.ORDEM_SITUACAO.index(x[1].situacao))
    if not itens:
        return ""
    juntos: dict[tuple, list] = {}               # os elementos do mesmo local com os mesmos motivos numa linha só
    for g, el in itens:
        motivos = tuple(motivo_curto(el.nome, m) for m in el.motivos)
        juntos.setdefault((el.situacao, el.local or g.titulo, motivos), []).append(el)
    linhas = []
    for (situacao, local, motivos), elementos in list(juntos.items())[:A_CONFERIR_MAX]:
        texto = escape(motivos[0]) if motivos else "—"
        if len(motivos) > 1:
            texto += f' <span style="color:{COR["secundario"]}">(+{len(motivos) - 1})</span>'
        nomes = [f'<a href="estructo:{endereco_do_elemento(ctx, el.elemento_id)}">{escape(el.nome)}</a>'
                 for el in elementos[:A_CONFERIR_MAX]]
        if len(elementos) > A_CONFERIR_MAX:
            nomes.append(f"e mais {len(elementos) - A_CONFERIR_MAX}")
        linhas.append([", ".join(nomes), escape(local), selo(situacao), texto])
    corpo = "<h2>O que conferir primeiro</h2>" + _tabela(["Elementos", "Local", "Situação", "Motivo"], linhas,
                                                       ["left", "left", "left", "left"])
    if len(juntos) > A_CONFERIR_MAX:
        corpo += _notas(f"Mais {len(juntos) - A_CONFERIR_MAX} ocorrência(s) nas páginas dos grupos.")
    return corpo


def _ordens(chave: str, por_uso: bool, rotulo_padrao: str) -> str:
    """R.10: a troca de ordem da tabela do grupo (só links: no papel a linha não sai)."""
    def link(alvo, rotulo, ativo):
        cor = COR["texto"] if ativo else COR["destaque"]
        return f"<a href='estructo:{alvo}' style='color:{cor}; text-decoration:none'>{'● ' if ativo else ''}{rotulo}</a>"
    sep = f" <span style='color:{COR['borda']}'>|</span> "
    return (f"<p style='margin:6px 0 0 0'>{link(f'grupo/{chave}', rotulo_padrao, not por_uso)}{sep}"
            f"{link(f'grupo/{chave}/{POR_USO}', 'Do mais solicitado ao menos', por_uso)}</p>")


POR_USO = "uso"                # R.10: `grupo/<chave>/uso`, a tabela do grupo do mais solicitado ao menos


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
    acao += f' &nbsp;|&nbsp; <a href="acao:memorial/{g.chave}">Memorial de cálculo do grupo</a>'      # M.7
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
def faixa_de_lances(ctx, pilar_id: str, lances) -> str:
    """«1 a 8», ou «3» com um lance só, na numeração de `Contexto.numero_do_lance`; vazio sem lances."""
    nums = [ctx.numero_do_lance(pilar_id, la.numero) for la in lances]
    return f"{min(nums)} a {max(nums)}" if len(nums) > 1 else "".join(map(str, nums))


def _secoes_do_pilar(lances) -> str:
    s = []
    for la in lances:
        if la.secao not in s:
            s.append(la.secao)
    return " / ".join(s)


def pagina_pilares(ctx: Contexto, por_uso: bool = False) -> str:
    g = ctx.grupo(rgp.PILARES)
    if g is None:
        return pagina_grupo(ctx, rgp.PILARES)
    up = _u("pressao")
    linhas, usos = [], []                 # usos: sem dimensionamento vem antes de todos
    for el in g.elementos:
        lances = ctx.lances(el.elemento_id)
        ok = [la for la in lances if la.rho is not None]
        sig = rgp.faixa(la.sigma for la in ok)
        nu = rgp.faixa(la.nu for la in ok)
        lam = rgp.faixa(max(la.esbeltez) for la in ok if la.esbeltez)
        rho = rgp.faixa(la.rho for la in ok)
        aprov = max((la.aproveitamento for la in ok), default=None)
        rho_txt = _faixa(rho, lambda v: _n(v * 100, 2))
        usos.append(aprov if aprov is not None else float("inf"))
        linhas.append([
            f'<a href="estructo:pilar/{el.elemento_id}">{escape(el.nome)}</a>',
            faixa_de_lances(ctx, el.elemento_id, lances) or "—",
            _secoes_do_pilar(lances) or "—",
            _faixa(sig, lambda v: _g(v, "pressao", 0)),
            _faixa(nu, lambda v: _n(v, 2)),
            _faixa(lam, lambda v: _n(v, 0)),
            barra(rho[1] / RHO_MAX if rho else None, rho_txt),
            barra(aprov, _n(aprov * 100, 0) + " %" if aprov is not None else ""),
            selo(el.situacao)])
    if por_uso:
        linhas = [ln for _u_, ln in sorted(zip(usos, linhas), key=lambda x: -x[0])]
    corpo = _cabecalho_grupo(ctx, g) + _ordens(rgp.PILARES, por_uso, "Por nome") + "<h2>Lances por pilar</h2>" + _tabela(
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
        lk = f'<a href="estructo:pilar/{pilar_id}/{la.numero}">{ctx.numero_do_lance(pilar_id, la.numero)}</a>'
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
             barra_de_acoes(("3d", pilar_id, "Ver em 3D com as vigas que chegam"),
                            ("esforcos", pilar_id, "Diagramas N, M e V no pórtico"),
                            ("memorial", f"pilares/{pilar_id}", "Memorial de cálculo")),
             "<h2>Armadura longitudinal</h2>",
             _tabela([("Lance", 1, 2), ("Pavimento", 1, 2), ("Seção (cm)", 1, 2), ("Armadura", 4, 1), ("ν", 1, 2),
                      (f"σd ({up})", 1, 2), ("λx / λy", 1, 2), ("2ª ordem local", 1, 2), ("Situação", 1, 2)],
                     longitudinal, ["center", "left", "center", "center", "center", "center", "left", "center",
                                    "center", "center", "left", "center"],
                     cab2=["n", "ø (mm)", "As (cm²)", "ρ (%)"]),
             "<h2>Cisalhamento</h2>",
             _tabela([("Lance", 1, 2), ("Pavimento", 1, 2), ("Estribo", 1, 2), ("VSd/VRd2", 2, 1)], transversal,
                     ["center", "left", "center", "left", "left"], cab2=["x", "y"])]
    corpo.append(_notas(
        "O número do lance é o do piso do topo (1 = o que sai da fundação; o pilar que nasce em viga ou laje "
        "começa no piso seguinte); a tabela vai do topo para a base, como o pilar na planta.",
        "2ª ordem local (PP = pilar-padrão): " + "; ".join(escape(METODOS_2A_ORDEM.get(m, m)) for m in metodos) + "."
        if metodos else "",
        "λ = ℓe/i de cada direção (15.8.2); ρ = As/Ac (17.3.5.3); VSd/VRd2: biela comprimida (17.4.2.2).",
        "Clique no número do lance para ver o arranjo adotado (croqui) e o detalhe: armadura, esbeltez, método de 2ª "
        "ordem, cisalhamento e as combinações verificadas (análise local)."))
    return _pagina("".join(corpo))


LADO_CROQUI_LANCE = 240        # px, o croqui na página do lance


def _arranjo_do_lance(pilar_id: str, la) -> str:
    """O croqui do arranjo ao lado dos dados do lance (pedido do Eng. Rodrigo, 28/11/2026: «os arranjos adotados por
    lance devem aparecer ao clicar no número do lance, aonde haverão informações mais detalhadas»)."""
    from estructo.pilares.calculadora import METODOS_2A_ORDEM
    if la.rho is None:
        return "<p class='sub'>Sem arranjo dimensionado.</p>"
    lx, ly = la.esbeltez if la.esbeltez else (None, None)
    vx, vy = la.vsd_vrd2
    bit = _n(la.bitola, 1).replace(",0", "")
    dados = [("Seção", f"{la.secao} cm · Ac = {_n(la.area * 1e4, 0)} cm²"),
             ("Armadura longitudinal", f"{la.n_barras} ø{bit} · As = {_n(la.as_ * 1e4, 2)} cm²"),
             ("ρ = As/Ac", barra(la.rho / RHO_MAX, _n(la.rho * 100, 2) + " %")),
             ("Estribos", escape(la.estribo or "—")),
             ("ν = Nd/(Ac·fcd)", _n(la.nu, 2)),
             (f"σd = Nd/Ac ({_u('pressao')})", _g(la.sigma, "pressao", 0)),
             ("λx / λy", f"{_n(lx, 1)} / {_n(ly, 1)}"),
             ("2ª ordem local", escape(METODOS_2A_ORDEM.get(la.metodo, la.metodo or "—"))),
             ("Aproveitamento (flexo-compressão)", barra(la.aproveitamento, _pct(la.aproveitamento))),
             ("VSd/VRd2 em x", barra(abs(vx), _pct(abs(vx))) if vx is not None else "—"),
             ("VSd/VRd2 em y", barra(abs(vy), _pct(abs(vy))) if vy is not None else "—")]
    linhas = "".join(f"<tr bgcolor='{COR['linha_alt'] if k % 2 else COR['linha']}'>"
                     f"<td style='padding:4px 10px; color:{COR['secundario']}'>{t}</td>"
                     f"<td style='padding:4px 10px'>{v}</td></tr>" for k, (t, v) in enumerate(dados))
    return (f"<table cellspacing='0' cellpadding='0'><tr>"
            f"<td valign='top' style='padding:0 18px 0 0'><img src='croqui:{pilar_id}/{la.numero}/{LADO_CROQUI_LANCE}'>"
            f"</td><td valign='top'><table cellspacing='0' style='border:1px solid {COR['borda']}'>{linhas}</table>"
            f"</td></tr></table>")


def pagina_lance(ctx: Contexto, pilar_id: str, numero: int) -> str:
    p = ctx.pilar(pilar_id)
    la = next((x for x in ctx.lances(pilar_id) if x.numero == numero), None)
    if p is None or la is None:
        return _pagina("<h1>Lance</h1><p class='sub'>Lance fora do último processamento.</p>")
    mem = ctx.memoria_do_lance(pilar_id, numero)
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
    corpo = [f"<h1>Pilar {escape(p.nome)} — lance {ctx.numero_do_lance(pilar_id, numero)}</h1>",
             f"<p class='sub'>{escape(la.nivel)} · {la.secao} cm · {selo(la.situacao)}"
             + (f" · {escape(la.motivo)}" if la.motivo else "") + "</p>",
             barra_de_acoes(*((("interacao", f"{pilar_id}/{numero}", "Curvas de interação deste lance"),)
                              if la.rho is not None else ()),
                            ("3d", f"{pilar_id}/{numero}", "Ver o lance em 3D com as vigas que chegam"),
                            ("esforcos", pilar_id, "Diagramas N, M e V no pórtico")),
             _falha_do_lance(mem),
             "<h2>Arranjo adotado</h2>", _arranjo_do_lance(pilar_id, la),
             _passos(mem),
             "<h2>Análise local (seções verificadas)</h2>",
             _tabela(["Combinação", "Seção", f"Nd ({uf})", f"Mxd ({um})", f"Myd ({um})", "Sd/Rd"], linhas,
                     ["left", "center", "right", "right", "right", "left"]),
             _notas("Por combinação e estação do lance, a seção que governa (maior Sd/Rd), já com o momento mínimo "
                    "(11.3.3.4.3) e a 2ª ordem local; em negrito, a que governa o lance.",
                    "Sd/Rd: aproveitamento na superfície de interação com N constante (17.2).")]
    if la.recusados:
        corpo += ["<h2>Arranjos testados antes do adotado</h2>",
                  _tabela(["Arranjo", "Passo que não atendeu"], [[escape(a), escape(m)] for a, m in la.recusados],
                          ["left", "left"]),
                  _notas("Do mais leve ao mais pesado; o adotado é o primeiro que passa em todos os passos.")]
    return _pagina("".join(corpo))


# R.10: o número inteiro do texto, com vírgula («1.234,56», «44,39») ou com ponto decimal («44.39»); sem o ponto na lista, só os
# algarismos depois dele eram convertidos («44.39 kN·m» saía «44.3,98 tf·m»)
_NUM = r"(?<![\d.,])(-?(?:\d{1,3}(?:\.\d{3})+,\d+|\d+(?:[.,]\d+)?))"
_KNM = re.compile(_NUM + r" kN·m")
_KN = re.compile(_NUM + r" kN(?![·/])")
_KN_M = re.compile(_NUM + r" kN/m(?![²2\w])")                   # R.4: muros e cortinas, por metro
_KPA = re.compile(_NUM + r" (?:kPa|kN/m²)")
# «VSd = 49,23 ≤? VRd1 = 107,69 kN/m»: o número da esquerda recebe a unidade da direita antes da conversão (senão um
# lado sairia em tf e o outro em kN)
_LADO_SEM_UNIDADE = re.compile(_NUM + r"(?= (?:≤\?|≥\?|<=|>=|≤|≥) [^;()≤≥<>]*?-?\d+(?:[.,]\d+)* "
                               r"(kN·m|kN/m(?![²2])|kN|kPa)(?![\w²]))")


def _sem_milhar(n: str) -> str:
    """«1.234,56», «44,39» ou «44.39» na escrita do Python."""
    return n.replace(".", "").replace(",", ".") if "," in n else n


def _texto_de_tela(t: str) -> str:
    """Texto de um motor (kN, kN·m, vírgula decimal) na unidade da tela (tf no perfil TQS) e sem as referências
    internas do desenvolvimento (`memoria.limpar`, como no memorial)."""
    from estructo.memoria import limpar

    def conv(m, grandeza):
        n = _sem_milhar(m.group(1))
        v, casas = float(n), len(n.partition(".")[2])
        return f"{_g(v, grandeza, max(casas, 2))} {_u(grandeza)}"
    t = _LADO_SEM_UNIDADE.sub(lambda m: f"{m.group(1)} {m.group(2)}", str(t))
    t = _KNM.sub(lambda m: conv(m, "momento"), t)
    t = _KN_M.sub(lambda m: conv(m, "forca_por_comprimento"), t)
    t = _KPA.sub(lambda m: conv(m, "pressao"), t)
    t = _KN.sub(lambda m: conv(m, "forca"), t)
    return limpar(t)


def _verificacoes(mem) -> list:
    """R.1c: as verificações da memória do lance numeradas na ordem do memorial: [(k, título da seção, Verificacao)];
    k é a âncora `passo-k` da página."""
    if mem is None:
        return []
    from estructo import memoria as me
    return [(k, s, v) for k, (s, v) in enumerate(((s, b) for s in mem.secoes if not s.completo for b in s.blocos
                                                   if isinstance(b, me.Verificacao)), 1)]


def _sem_nivel(titulo: str) -> str:
    """«Térreo: flexão composta oblíqua (17.2)» → «Flexão composta oblíqua (17.2)» (a página já é do lance)."""
    t = titulo.partition(": ")[2] or titulo
    return t[:1].upper() + t[1:]


def _item(referencia: str) -> str:
    return referencia.rpartition(", ")[2] if ", " in referencia else ""


def _falha_do_lance(mem) -> str:
    """Faixa vermelha com o primeiro passo que não atende (`Memoria.falhas()[0]`; «com a indicação exatamente do
    passo que não atende», Eng. Rodrigo, 28/11/2026); sem falha, o primeiro passo sem verificação (lance sem
    dimensionamento ou pendência do motor), em âmbar."""
    from estructo import memoria as me
    vs = _verificacoes(mem)
    if not vs:
        return ""
    falhas = mem.falhas()
    alvo = falhas[0][2] if falhas else next((v for _k, _s, v in vs if v.situacao != me.ATENDE), None)
    if alvo is None:
        return ""
    k, s, v = next(x for x in vs if x[2] is alvo)
    item = f" ({escape(_item(v.referencia))})" if _item(v.referencia) else ""
    if v.situacao == me.NAO_ATENDE:
        cor, fundo, rotulo = COR["erro"], "#FDECEC", f"✗ Não atende no passo {k}"
    else:
        cor, fundo, rotulo = COR["aviso"], "#FFF6E5", f"⚠ {v.situacao.capitalize()} no passo {k}"
    return (f"<table cellspacing='0' cellpadding='8' width='100%' style='border:1px solid {cor}'>"
            f"<tr><td bgcolor='{fundo}' style='color:{cor}'><b>{rotulo}: {escape(v.nome)}{item}.</b> "
            f"<span>{escape(_sem_nivel(s.titulo))}.</span> <a href='#passo-{k}'>Ver o desenvolvimento</a>"
            f"</td></tr></table>")


def _estado(v) -> str:
    from estructo import memoria as me
    if v.situacao == me.ATENDE:
        return f'<span style="color:{COR["ok"]}; font-weight:600">✓</span>'
    if v.situacao == me.NAO_ATENDE:
        return f'<span style="color:{COR["erro"]}; font-weight:600">✗ Não atende</span>'
    return f'<span style="color:{COR["aviso"]}; font-weight:600">{escape(v.situacao.capitalize())}</span>'


def _bloco_da_memoria(b, ancora: dict) -> str:
    """Um bloco da memória do lance na página (o mesmo conteúdo do memorial em PDF, no visual da janela)."""
    from estructo import memoria as me
    if isinstance(b, me.Verificacao):
        k = ancora[id(b)]
        ok, falha = b.situacao == me.ATENDE, b.situacao == me.NAO_ATENDE
        cor = COR["ok"] if ok else COR["erro"] if falha else COR["aviso"]
        fundo = COR["linha"] if ok else "#FDECEC" if falha else "#FFF6E5"
        situacao = ("✓ Atende" if ok else "✗ NÃO ATENDE: é este o passo que reprova o lance" if falha
                    else b.situacao.capitalize())
        r = b.razao
        eta = f" · Sd/Rd = {_pct(r, 1)}" if r is not None and not b.construtiva else ""
        linhas = [f"<b>{k}. {escape(b.nome)}</b> <span style='color:{COR['secundario']}'>· {escape(b.referencia)}"
                  + (f" · {escape(b.combinacao)}" if b.combinacao else "") + "</span>"]
        if b.expressao:
            linhas.append(f"<span style='color:{COR['secundario']}'>Condição:</span> {escape(b.expressao)}")
        if b.calculo:
            linhas.append(escape(_texto_de_tela(b.calculo)))
        linhas.append(f"<span style='color:{cor}; font-weight:600'>{situacao}{eta}</span>")
        return (f"<a name='passo-{k}'></a><table cellspacing='0' cellpadding='6' width='100%' "
                f"style='margin:6px 0; border-left:4px solid {cor}'><tr><td bgcolor='{fundo}'>"
                + "<br>".join(linhas) + "</td></tr></table>")
    if isinstance(b, me.Paragrafo):
        return f"<p>{escape(_texto_de_tela(b.texto))}</p>"
    if isinstance(b, me.Aviso):
        return f"<p style='color:{COR['aviso']}'>⚠ {escape(b.texto)}</p>"
    if isinstance(b, me.ChaveValor):
        linhas = "".join(f"<tr bgcolor='{COR['linha_alt'] if k % 2 else COR['linha']}'>"
                         f"<td style='padding:3px 10px; color:{COR['secundario']}'>{escape(str(t))}</td>"
                         f"<td style='padding:3px 10px'>{escape(_texto_de_tela(str(v)))}</td></tr>"
                         for k, (t, v) in enumerate(b.pares))
        return f"<table cellspacing='0' style='border:1px solid {COR['borda']}; margin:4px 0'>{linhas}</table>"
    if isinstance(b, me.Tabela):
        return _tabela([escape(str(c)) for c in b.colunas], [[escape(str(c)) for c in ln] for ln in b.linhas],
                       ["left"] + ["right"] * (len(b.colunas) - 1))
    return ""                     # figura e desenho: o croqui do arranjo já está no topo da página


def _passos(mem) -> str:
    """R.1c: o passo a passo do lance desenhado da memória do pilar (`pilares.memoria_pilar`, a mesma do memorial em
    PDF): resumo com uma linha por verificação (a conta e a barra de Sd/Rd) e o desenvolvimento por seção, no modelo
    das memórias do CYPE 3D (referência do Eng. Rodrigo, 28/11/2026); o passo que não atende fica em vermelho."""
    vs = _verificacoes(mem)
    if not vs:
        return ""
    from estructo import memoria as me
    linhas, secao_atual = [], None
    for k, s, v in vs:
        if s is not secao_atual:
            linhas.append(escape(_sem_nivel(s.titulo)))
            secao_atual = s
        tit = f'<a href="#passo-{k}">{escape(v.nome)}</a>'
        if v.situacao == me.NAO_ATENDE:
            tit = f'<b style="color:{COR["erro"]}">{tit}</b>'
        r = v.razao
        linhas.append([str(k), tit, escape(_item(v.referencia)) or "—",
                       escape(_texto_de_tela(v.calculo)) or "—",
                       barra(r, _pct(r, 1)) if r is not None else "—", _estado(v)])
    resumo = _tabela(["Nº", "Verificação", "Item", "Cálculo", "Sd/Rd", "Estado"], linhas,
                     ["center", "left", "center", "left", "left", "left"])
    ancora = {id(v): k for k, _s, v in vs}
    blocos = []
    for s in mem.secoes:
        if s.completo or not s.blocos:
            continue
        corpo = []
        pular = False
        for b in s.blocos:
            # os arranjos recusados têm tabela própria no fim da página (com o passo que recusou cada um)
            if isinstance(b, me.Paragrafo) and b.texto.startswith("Arranjos mais leves"):
                pular = True
                continue
            if pular and isinstance(b, me.Tabela):
                pular = False
                continue
            corpo.append(_bloco_da_memoria(b, ancora))
        blocos.append(f"<h3>{escape(_sem_nivel(s.titulo))}</h3>" + "".join(corpo))
    return ("<h2>Verificações passo a passo</h2>" + resumo + "<h2>Desenvolvimento</h2>" + "".join(blocos)
            + _notas("Sd/Rd: solicitação sobre o limite (nos mínimos, limite sobre o valor); acima de 100 % não "
                     "atende. Clique na verificação para ir ao desenvolvimento.",
                     "O mesmo passo a passo do memorial de cálculo em PDF (uma só memória por pilar)."))


# --------------------------------------------------------------------------------------------- vigas (R.2)


def _uso_da_viga(r) -> float:
    """O maior aproveitamento da viga entre cortante, torção e flecha; sem dimensionamento, antes de todas."""
    if r is None or r.erro:
        return float("inf")
    return max((v for v in (r.vsd_vrd2_max, r.torcao_max, r.flecha_rel_max) if v is not None), default=0.0)


def pagina_vigas(ctx: Contexto, por_uso: bool = False) -> str:
    """Uma tabela por pavimento (como o relatório de vigas do TQS), uma linha por viga; `por_uso` (R.10): uma tabela só,
    da viga mais solicitada (cortante, torção ou flecha) à menos."""
    g = ctx.grupo(rgp.VIGAS)
    if g is None:
        return pagina_grupo(ctx, rgp.VIGAS)
    por_local: dict[str, list] = {}
    if por_uso:
        por_local[""] = sorted(g.elementos, key=lambda el: -_uso_da_viga(ctx.resumo_viga(el.elemento_id)))
    else:
        for el in g.elementos:
            por_local.setdefault(el.local or "—", []).append(el)
    corpo = [_cabecalho_grupo(ctx, g),                     # R.8: o relatório com todos os quadros de cada vão
             "<p><a href='estructo:geral/vigas'>Relatório geral de vigas, por pavimento</a></p>",
             _ordens(rgp.VIGAS, por_uso, "Por pavimento")]
    coluna = ["Pavimento"] if por_uso else []
    for local, elementos in por_local.items():
        linhas = []
        for el in elementos:
            r = ctx.resumo_viga(el.elemento_id)
            nome = f'<a href="estructo:viga/{el.elemento_id}">{escape(el.nome)}</a>'
            onde = [escape(el.local or "—")] if por_uso else []
            if r is None or r.erro:
                linhas.append([nome, *onde, "—", escape(r.secao if r else "—"), "—", "—", "—", "—", selo(el.situacao)])
                continue
            rho, vv, fl, tor = r.rho_max, r.vsd_vrd2_max, r.flecha_rel_max, r.torcao_max
            linhas.append([
                nome, *onde, str(len(r.vaos)), escape(r.secao),
                barra(rho / RHO_MAX if rho is not None else None, _n(rho * 100, 2) if rho is not None else ""),
                barra(vv, _pct(vv)), barra(fl, _pct(fl)), barra(tor, _pct(tor)) if tor is not None else "—",
                selo(el.situacao)])
        corpo.append(f"<h2>{escape(local) if local else 'Todas as vigas'}</h2>")
        corpo.append(_tabela(["Viga", *coluna, "Vãos", "Seção (cm)", "ρ máx (%)", "VSd/VRd2 máx", "Flecha / limite",
                              "Torção", "Situação"], linhas,
                             ["center", *(["left"] if por_uso else []), "center", "center", "left", "left", "left", "left",
                              "center"]))
    corpo.append(_notas(
        "ρ = (As + As′)/Ac da seção de cálculo mais armada; a barra é a fração de 4 % (As,máx, NBR 6118:2023, "
        "17.3.5.2.4).",
        "VSd/VRd2: biela comprimida no vão mais solicitado (17.4.2.2). Torção: interação TSd/TRd2 + VSd/VRd2 "
        "(17.7.2.2), só nos vãos com torção.",
        "Flecha / limite: a flecha total diferida verificada (at, descontada a contraflecha quando o limite permite) "
        "sobre o limite do vão (13.3, Tabela 13.3).",
        "Clique na viga para ver as seções de flexão, a cortante e a flecha de cada vão."))
    return _pagina("".join(corpo))


def pagina_viga(ctx: Contexto, viga_id: str) -> str:
    r = ctx.resumo_viga(viga_id)
    g = ctx.grupo(rgp.VIGAS)
    el = next((x for x in (g.elementos if g else ()) if x.elemento_id == viga_id), None)
    if r is None or el is None:
        return _pagina("<h1>Viga</h1><p class='sub'>Viga fora do último processamento.</p>")
    uf, um = _u("forca"), _u("momento")
    corpo = [f"<h1>Viga {escape(r.nome)}</h1>",
             f"<p class='sub'>{escape(el.local or '')} · {escape(r.secao)} cm · {_n(r.comprimento, 2)} m · "
             f"{len(r.vaos)} vão(s) · {selo(el.situacao)}</p>",
             barra_de_acoes(("3d", viga_id, "Ver em 3D com os apoios"), ("diagramas", viga_id, "Diagramas da viga"),
                            ("esforcos", viga_id, "Diagramas no pórtico"),
                            ("memorial", f"vigas/{viga_id}", "Memorial de cálculo"))]
    if r.erro:
        corpo.append(f"<p style='color:{COR['erro']}'>Sem dimensionamento: {escape(r.erro)}</p>")
        return _pagina("".join(corpo))
    flexao = []
    for s in r.secoes:
        flexao.append([escape(s.rotulo), _g(s.md, "momento"), _n(s.as_calc, 2), _n(s.as_min, 2),
                       f"<b>{_n(s.as_adot, 2)}</b>", _n(s.as_comp, 2) if s.as_comp > 1e-9 else "—",
                       barra(s.rho / RHO_MAX, _n(s.rho * 100, 2)), _n(s.x_d, 2), escape(s.dominio),
                       selo(rgp.ATENDE if s.ok else rgp.NAO_ATENDE)])
    cortante, flechas = [], []
    for v in r.vaos:
        nome = f"{v.indice}" + (" (balanço)" if v.balanco else "")
        cortante.append([nome, _n(v.livre, 2), _g(v.vsd, "forca"), _g(v.vrd2, "forca"),
                         barra(v.vsd_vrd2, _pct(v.vsd_vrd2)), escape(v.estribo or "—"), _n(v.asw, 2),
                         barra(v.torcao, _pct(v.torcao)) if v.torcao is not None else "—",
                         selo(rgp.ATENDE if v.cortante_ok else rgp.NAO_ATENDE)])
        if v.flecha is not None:
            flechas.append([nome, _n(v.vao_ef, 2), _n(v.flecha * 100, 2), _n(v.flecha_lim * 100, 2),
                            f"ℓ/{v.flecha_den}", barra(v.flecha_rel, _pct(v.flecha_rel)),
                            selo(rgp.ATENDE if v.flecha_ok else rgp.NAO_ATENDE)])
    corpo += ["<h2>Flexão (seções de cálculo)</h2>",
              _tabela([("Seção", 1, 2), (f"Md ({um})", 1, 2), ("Armadura tracionada (cm²)", 3, 1),
                       ("As′ (cm²)", 1, 2), ("ρ (%)", 1, 2), ("x/d", 1, 2), ("Domínio", 1, 2), ("Situação", 1, 2)],
                      flexao, ["left", "right", "right", "right", "right", "right", "left", "center", "center",
                               "center"], cab2=["calculada", "mínima", "adotada"]),
              "<h2>Cortante e torção por vão</h2>",
              _tabela(["Vão", "ℓ0 (m)", f"VSd ({uf})", f"VRd2 ({uf})", "VSd/VRd2", "Estribos", "Asw (cm²/m)",
                       "Torção", "Situação"], cortante,
                      ["center", "right", "right", "right", "left", "center", "right", "left", "center"])]
    if flechas:
        corpo += ["<h2>Flechas (ELS-DEF)</h2>",
                  _tabela(["Vão", "ℓ (m)", "Flecha (cm)", "Limite (cm)", "Critério", "Flecha / limite", "Situação"],
                          flechas, ["center", "right", "right", "right", "center", "left", "center"])]
    corpo.append(_notas(
        "Flexão: positivo máximo de cada vão e negativo de cada apoio (envoltória de ELU já redistribuída); "
        "As adotada = max(As,calc; As,mín) (17.3.5.2.1); ρ = (As + As′)/Ac, barra em relação a 4 % (17.3.5.2.4).",
        "Cortante: modelo de cálculo dos critérios, VRd2 da biela (17.4.2.2); Asw com todos os ramos dos estribos "
        "adotados. Torção: interação TSd/TRd2 + VSd/VRd2 ≤ 1 (17.7.2.2).",
        "Flecha: total diferida no tempo com a fluência (17.3.2.1.2), descontada a contraflecha quando o limite "
        "permite; limite da Tabela 13.3."))
    corpo.append(_lista_de_avisos([_texto_de_tela(m) for m in el.motivos], el.notas))
    return _pagina("".join(corpo))


def _lista_de_avisos(motivos, notas=()) -> str:
    """Os motivos e avisos do elemento numa lista no fim da página (sem repetir), não no cabeçalho; depois, as notas de
    rotina do cálculo resumidas (R.10)."""
    from estructo.notas_calculo import resumir
    linhas = resumir(notas)
    das_notas = ("<h2>Notas de cálculo</h2>" + _notas(*(f"{escape(_texto_de_tela(t))}." for t in linhas))) if linhas else ""
    return _avisos_em_lista(motivos) + das_notas


def _avisos_em_lista(motivos) -> str:
    vistos = []
    for m in motivos:
        for parte in str(m).split(".; "):
            t = parte.strip().rstrip(".")
            if t and t not in vistos:
                vistos.append(t)
    if not vistos:
        return ""
    itens = "".join(f"<li>{escape(t)}.</li>" for t in vistos)
    return f"<h2>Avisos ({len(vistos)})</h2><ul style='margin-top:2px'>{itens}</ul>"


# --------------------------------------------------------------------------------------------- sapatas e blocos (R.3)
def _estado_curto(t: str) -> str:
    """«OK» / «Não atende» / «Não verificado» das tabelas dos processamentos, com cor."""
    if t == "OK":
        return f'<span style="color:{COR["ok"]}; font-weight:600">✓</span>'
    if t == "Não atende":
        return f'<span style="color:{COR["erro"]}; font-weight:600">✗</span>'
    return f'<span style="color:{COR["secundario"]}">—</span>'


def _razao_de_texto(t) -> tuple[float, float] | None:
    """«235 / 300» das tabelas dos processamentos (valor / limite, internos) → (235, 300); sem limite, None."""
    m = re.match(r"\s*(-?[\d.,]+)\s*/\s*(-?[\d.,]+)\s*$", str(t or ""))
    if not m:
        return None
    a, b = (float(x.replace(",", ".")) for x in m.groups())
    return (a, b) if b else None


def _sem_admissivel(t, grandeza: str, casas: int) -> str:
    """«248 / —» (sem o admissível): o valor calculado na unidade da tela, sem barra."""
    m = re.match(r"\s*(-?[\d.,]+)\s*/\s*—\s*$", str(t or ""))
    return f"{_g(float(m.group(1).replace(',', '.')), grandeza, casas)} / —" if m else "—"


def pagina_fundacoes(ctx: Contexto, chave: str) -> str:
    """Sapatas e blocos: uma linha por elemento, como o relatório de blocos do TQS (dimensões, estacas, esforço,
    armadura principal x/y e as verificações), com a barra do esforço sobre o admissível (solo ou estaca)."""
    g = ctx.grupo(chave)
    if g is None:
        return pagina_grupo(ctx, chave)
    uf, up = _u("forca"), _u("pressao")
    linhas = []
    for el in g.elementos:
        v = el.valores
        ver = (f"<a href='acao:3d/{el.elemento_id}' style='color:{COR['destaque']}; text-decoration:none'>3D</a> · "
               f"<a href='acao:memorial/{chave}/{el.elemento_id}' style='color:{COR['destaque']}; "
               "text-decoration:none'>Memorial</a>" if el.elemento_id else "")             # M.7
        if not v or len(v) < 12:
            linhas.append([escape(el.nome)] + ["—"] * (10 if chave == rgp.SAPATAS else 9) + [selo(el.situacao), ver])
            continue
        if chave == rgp.SAPATAS:
            nome, pilares, dim, nk, razao, mx, my, solo, flex, cort, pun, _sit = v
            par = _razao_de_texto(razao)
            barra_ = (barra(par[0] / par[1], f"{_g(par[0], 'pressao', 0)} / {_g(par[1], 'pressao', 0)}",
                            largura_texto=90) if par else _sem_admissivel(razao, "pressao", 0))
            linhas.append([escape(nome), escape(pilares), escape(dim), _g(nk, "forca") if isinstance(nk, (int, float))
                           else "—", barra_, escape(mx or "—"), escape(my or "—"), _estado_curto(solo),
                           _estado_curto(flex), _estado_curto(cort), _estado_curto(pun), selo(el.situacao), ver])
        else:
            nome, pilares, est, dim, nk, razao, ix, iy, estacas, nos, metodo, _sit = v
            par = _razao_de_texto(razao)
            barra_ = (barra(par[0] / par[1], f"{_g(par[0], 'forca', 1)} / {_g(par[1], 'forca', 1)}",
                            largura_texto=90) if par else _sem_admissivel(razao, "forca", 1))
            linhas.append([escape(nome), escape(pilares), escape(est), escape(dim),
                           _g(nk, "forca") if isinstance(nk, (int, float)) else "—", barra_, escape(ix or "—"),
                           escape(iy or "—"), _estado_curto(estacas), _estado_curto(nos), selo(el.situacao), ver])
    if chave == rgp.SAPATAS:
        tab = _tabela(["Sapata", "Pilares", "B × L × h (cm)", f"Nk máx ({uf})", f"σ máx / σadm ({up})",
                       "Malha inferior x", "Malha inferior y", "Solo", "Flexão", "Cortante", "Punção", "Situação", "Ver"],
                      linhas, ["center", "center", "center", "right", "left", "center", "center", "center", "center",
                               "center", "center", "center", "center"])
        notas = _notas("σ máx: a maior tensão no solo das combinações características; σadm do solo do projeto "
                       "(NBR 6122:2022). Na corrida, a carga é por metro.", "3D: a sapata com o pilar em transparência.",
                       "Flexão e cortante pela NBR 6118:2023 (22.6); punção nas faces e no contorno crítico (19.5).")
    else:
        tab = _tabela(["Bloco", "Pilares", "Estacas", "Lx × Ly × h (cm)", f"Nk máx ({uf})",
                       f"R máx / adm ({uf})", "Inferior x", "Inferior y", "Estacas", "Bielas e nós", "Situação", "Ver"],
                      linhas, ["center", "center", "center", "center", "right", "left", "center", "center", "center",
                               "center", "center", "center"])
        notas = _notas("R máx: a maior reação característica numa estaca; adm: a carga admissível da estaca "
                       "(NBR 6122:2022).", "3D: o bloco com o pilar e as estacas em transparência.",
                       "Bielas e nós: modelo de bielas e tirantes do bloco (NBR 6118:2023, 22.7).")
    corpo = _cabecalho_grupo(ctx, g) + "<h2>Elementos</h2>" + tab + notas + _lista_de_avisos(
        [f"{e.nome}: {m}" for e in g.elementos for m in e.motivos])
    return _pagina(corpo)


# --------------------------------------------------------------------------------------------- memória em HTML
def html_da_memoria(secoes, nivel: int = 2) -> str:
    """As seções de uma `estructo.memoria` (as mesmas do memorial em PDF) em HTML das páginas: uma fonte só para a
    tela e o documento (combinado com a frente do memorial, 28/11/2026)."""
    from estructo import memoria as me
    saida = []
    for sec in secoes:
        saida.append(f"<h{nivel}>{escape(sec.titulo)}</h{nivel}>")
        for b in sec.blocos:
            if isinstance(b, me.Paragrafo):
                saida.append(f"<p>{escape(_texto_de_tela(b.texto))}</p>")
            elif isinstance(b, me.Aviso):
                saida.append(f"<p style='color:{COR['aviso']}'>⚠ {escape(_texto_de_tela(b.texto))}</p>")
            elif isinstance(b, me.ChaveValor):
                linhas = "".join(f"<tr bgcolor='{COR['linha_alt'] if k % 2 else COR['linha']}'>"
                                 f"<td style='padding:4px 10px; color:{COR['secundario']}'>{escape(str(c))}</td>"
                                 f"<td style='padding:4px 10px'>{escape(_texto_de_tela(v))}</td></tr>"
                                 for k, (c, v) in enumerate(b.pares))
                saida.append(f"<table cellspacing='0' style='border:1px solid {COR['borda']}'>{linhas}</table>")
            elif isinstance(b, me.Formulas):
                saida.append("".join(f"<p>{escape(_texto_de_tela(f))} <span style='color:{COR['secundario']}'>"
                                     f"({escape(r)})</span></p>" for f, r in b.linhas))
            elif isinstance(b, me.Tabela):
                linhas = [[escape(_texto_de_tela(c)) for c in ln] for ln in b.linhas]
                if b.total:
                    linhas.append([f"<b>{escape(_texto_de_tela(c))}</b>" for c in b.total])
                saida.append(_tabela([escape(c) for c in b.colunas], linhas, ["left"] * len(b.colunas)))
            elif isinstance(b, me.Verificacao):
                cor = COR["ok"] if b.situacao == me.ATENDE else COR["erro"] if b.situacao == me.NAO_ATENDE \
                    else COR["aviso"]
                saida.append(f"<p><b>{escape(b.nome)}</b> <span style='color:{COR['secundario']}'>"
                             f"{escape(b.referencia)}</span> · <span style='color:{cor}; font-weight:600'>"
                             f"{escape(b.situacao)}</span></p>")
    return "".join(saida)


# --------------------------------------------------------------------------------------------- resumo estrutural (R.5)
def pagina_resumo(ctx: Contexto) -> str:
    """Resumo estrutural do edifício com o conteúdo do resumo estrutural do TQS (R.8, `estructo.resumo_estrutural`)."""
    from estructo.resumo_estrutural import pagina as pagina_do_resumo
    return pagina_do_resumo(ctx)


def rosca(partes: list[tuple[float, str]], lado: int = 132) -> str:
    """Gráfico de rosca (`rosca:<lado>/<fração>-<cor>_…`, desenhado pela janela): partes (valor, cor) somando o todo."""
    total = sum(v for v, _c in partes if v > 0)
    if total <= 0:
        return ""
    spec = "_".join(f"{v / total:.4f}-{c.lstrip('#')}" for v, c in partes if v > 0)
    return f'<img src="rosca:{lado}/{spec}" width="{lado}" height="{lado}">'


def _reais(v: float) -> str:
    return "R$ " + _n(v, 0)


def custo_html(concreto: float, forma: float, aco: float, area: float, precos, cordoalha: float = 0.0,
               ancoragens: tuple[int, int] = (0, 0), nervuras: int = 0) -> str:
    """Custo estimado (pedido do Eng. Rodrigo, 28/11/2026, sugestão aceita): volume, fôrma e aço (e as cordoalhas de
    protensão, R.6) vezes os preços dos critérios «Custo estimado»; rosca com a parte de cada material e o custo por m²
    de pavimento."""
    from estructo.consumo import COR_CUSTO, custo
    c = custo(concreto, forma, aco, precos, cordoalha, *ancoragens, nervuras=nervuras)
    total = sum(c.values())
    if total <= 0:
        return ""
    unit = {"Concreto": f"{_reais(precos.concreto)}/m³", "Fôrmas": f"{_reais(precos.forma)}/m²",
            "Aço": f"{_reais(precos.aco)}/kg", "Cordoalhas": f"{_reais(precos.cordoalha)}/kg",
            "Ancoragens": f"{ancoragens[0]} × {_reais(precos.ancoragem_ativa)} + {ancoragens[1]} × "
                          f"{_reais(precos.ancoragem_passiva)}",
            "Fôrmas de nervuras": f"{nervuras} × {_reais(precos.forma_nervura)}"}
    linhas = [[f"<span style='color:{COR_CUSTO[m]}'>■</span> {m}", unit[m], _reais(v), _pct(v / total)]
              for m, v in c.items()]
    linhas.append(["<b>Total</b>", "", f"<b>{_reais(total)}</b>", "100 %"])
    linhas.append(["Por m² de pavimento", "", f"<b>{_reais(total / area)}/m²</b>" if area > 0 else "—", ""])
    tabela = _tabela(["Material", "Preço", "Custo", "Parte"], linhas, ["left", "right", "right", "right"])
    return ("<h3>Custo estimado da estrutura</h3>" + barra_de_acoes(("precos", "", "Cadastrar os preços dos materiais"))
            + f"<table cellspacing='0' width='100%'><tr><td width='150' valign='middle'>"
            f"{rosca([(v, COR_CUSTO[m]) for m, v in c.items()])}</td><td valign='top'>{tabela}</td></tr></table>"
            + _notas("Preços nos critérios «Custo estimado» (escritório ou edifício); os de fábrica são hipótese de "
                     "partida, a trocar pela cotação. O aço e as cordoalhas só contam os detalhes já gerados."))


def bitolas_html(aco_por_bitola: dict) -> str:
    """Aço por bitola (sugestão aceita em 28/11/2026): kg de cada diâmetro, em barra, e a parte do total."""
    from estructo.consumo import ordenar_bitolas
    total = sum(aco_por_bitola.values())
    if total <= 0:
        return ""
    maior = max(aco_por_bitola.values())
    linhas = [[f"φ {b.replace('.', ',')}", barra(aco_por_bitola[b] / maior, _n(aco_por_bitola[b], 0), largura=240,
                                                 cor=COR["destaque"], largura_texto=70),
               _pct(aco_por_bitola[b] / total)] for b in ordenar_bitolas(aco_por_bitola)]
    return ("<h3>Aço por bitola (kg)</h3>"
            + _tabela(["Bitola (mm)", "Peso (kg)", "Parte"], linhas, ["left", "left", "right"]))


def _consumo_html(e, precos=None, consumo=None) -> str:
    """Consumo de materiais com gráficos (pedido do Eng. Rodrigo, 28/11/2026): índices do edifício; concreto e fôrmas
    por pavimento em barras empilhadas por grupo, com a espessura média e a taxa de fôrmas; aço por grupo com a taxa
    em kg/m³. Os mesmos números da tabela da planta de fôrmas (`estructo.consumo`)."""
    from estructo.consumo import consumo_do_edificio
    from estructo.desenho.quantitativos_planta import GRUPOS
    c = consumo if consumo is not None else consumo_do_edificio(e)     # R.14: o do resumo, já somado
    if c.concreto <= 0:
        return ""
    area = c.area
    grupos = [g for g in GRUPOS if any(p.concreto.get(g, 0) > 0 or p.forma.get(g, 0) > 0 for p in c.pavimentos)]
    indices = [("Área dos pavimentos (m²)", _n(area, 1)), ("Concreto (m³)", _n(c.concreto, 2)),
               ("Fôrmas (m²)", _n(c.forma, 1)),
               ("Aço detalhado (kg)", _n(c.aco, 0) if c.aco > 0 else "— (sem detalhes de armadura)"),
               ("Espessura média (cm)", _n(c.concreto / area * 100, 1) if area else "—"),
               ("Taxa de fôrmas (m²/m²)", _n(c.forma / area, 2) if area else "—"),
               ("Taxa de aço (kg/m²)", _n(c.aco / area, 1) if area and c.aco > 0 else "—"),
               ("Taxa de aço (kg/m³)", _n(c.aco / c.concreto, 1) if c.aco > 0 else "—")]
    if c.cordoalha > 0:                                # R.6: só com viga protendida detalhada
        indices += [("Cordoalhas de protensão (kg)", _n(c.cordoalha, 0)),
                    ("Taxa de cordoalhas (kg/m²)", _n(c.cordoalha / area, 2) if area else "—")]
    linhas_kv = "".join(f"<tr bgcolor='{COR['linha_alt'] if k % 2 else COR['linha']}'>"
                        f"<td style='padding:4px 10px; color:{COR['secundario']}'>{t}</td>"
                        f"<td style='padding:4px 10px' align='right'>{v}</td></tr>" for k, (t, v) in enumerate(indices))
    saida = ["<h2>Consumo de materiais</h2>", aviso_detalhes_fora(c),
             f"<table cellspacing='0' style='border:1px solid {COR['borda']}'>{linhas_kv}</table>",
             "<h3>Concreto por pavimento (m³)</h3>", legenda(grupos)]
    escala = max(p.concreto_total for p in c.pavimentos)
    linhas = []
    for p in c.pavimentos:
        nome = escape(p.nome) + (f" (×{p.repeticoes})" if p.repeticoes > 1 else "")
        linhas.append([nome, pilha([(p.concreto.get(g, 0.0), COR_GRUPO[g]) for g in grupos], escala),
                       _n(p.concreto_total, 2), _n(p.concreto_total / p.area * 100, 1) if p.area else "—"])
    saida.append(_tabela(["Pavimento", "Concreto por grupo", "Total (m³)", "Espessura média (cm)"], linhas,
                         ["left", "left", "right", "right"]))
    saida += ["<h3>Fôrmas por pavimento (m²)</h3>", legenda(grupos)]
    escala = max(p.forma_total for p in c.pavimentos) or 1.0
    linhas = []
    for p in c.pavimentos:
        nome = escape(p.nome) + (f" (×{p.repeticoes})" if p.repeticoes > 1 else "")
        linhas.append([nome, pilha([(p.forma.get(g, 0.0), COR_GRUPO[g]) for g in grupos], escala),
                       _n(p.forma_total, 1), _n(p.forma_total / p.area, 2) if p.area else "—"])
    saida.append(_tabela(["Pavimento", "Fôrmas por grupo", "Total (m²)", "Taxa (m²/m²)"], linhas,
                         ["left", "left", "right", "right"]))
    saida.append("<h3>Aço por grupo e taxa de armadura</h3>")
    if c.aco > 0:
        conc = c.concreto_por_grupo()
        maior = max(c.aco_por_grupo.values())
        taxas = {g: v / conc[g] for g, v in c.aco_por_grupo.items() if conc.get(g)}
        maior_t = max(taxas.values(), default=0.0) or 1.0
        linhas = []
        for g in GRUPOS:
            if g not in c.aco_por_grupo:
                continue
            kg = c.aco_por_grupo[g]
            linhas.append([f"<span style='color:{COR_GRUPO[g]}'>■</span> {escape(g)}",
                           barra(kg / maior, _n(kg, 0), largura=160, cor=COR_GRUPO[g], largura_texto=70),
                           barra(taxas[g] / maior_t, _n(taxas[g], 1), largura=120, cor=COR_GRUPO[g],
                                 largura_texto=50) if g in taxas else "—"])
        saida.append(_tabela(["Grupo", "Aço (kg)", "Taxa (kg/m³)"], linhas, ["left", "left", "left"]))
        saida.append(_notas("Aço dos detalhes de armadura já gerados (Detalhamento do processamento global ou "
                            "Gerar detalhamento), com 7,5 % de perdas, vezes os elementos igualados e as repetições "
                            "do pavimento; o detalhe de pilar vale a prumada inteira.",
                            "Taxas pela área do pavimento (projeção em planta) e "
                            "pelo volume de concreto do grupo.",
                            "Laje com cubeta sem fôrma na "
                            "região das cubetas."))
        saida.append(bitolas_html(c.aco_por_bitola))
    else:
        saida.append("<p class='sub'>Sem detalhes de armadura gerados: o aço aparece depois do Detalhamento.</p>")
    if precos is not None:
        from estructo.resumo_estrutural import total_de_enchimentos
        saida.append(custo_html(c.concreto, c.forma, c.aco, area, precos, c.cordoalha, c.ancoragens,
                                total_de_enchimentos(e)))
    return "".join(saida)
