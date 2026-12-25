"""R.7: o relatório completo do edifício em PDF (frente «Apresentação dos resultados»). Sem Qt.

Pedido do Eng. Rodrigo (28/11/2026, fila da frente): exportar os relatórios da janela única em PDF. Aqui fica o que
o documento contém e em que ordem (o roteiro), a capa, o sumário e a versão de impressão de cada página; quem
diagrama e grava o PDF é `estructo_ui/relatorio_pdf.py` (o mesmo HTML da tela, desenhado pelo Qt, para o papel sair
igual ao que o engenheiro conferiu na janela).

Conteúdo, na ordem da janela de Relatórios:
1. Validação por grupo (a página «Relatórios»), com a conferência de cada grupo;
2. Resumo estrutural e Resumo de materiais;
3. um capítulo por grupo (Pilares, Vigas, Lajes, Sapatas, Blocos, Muros, Cortinas…), com a página do grupo e, a partir
   do nível Intermediário, a página de cada elemento; no Completo, também cada lance dos pilares;
4. Anexo: as ocorrências do processamento (erros, elementos sem dimensionamento e avisos).

Níveis (o mesmo vocabulário do memorial de cálculo, critério `memorial_nivel`): Básico (sem as páginas por elemento),
Intermediário (padrão) e Completo. Cada capítulo e cada elemento começa em folha nova.

Na impressão, os links de ação da tela (3D, curvas de interação, marcar o grupo como conferido…) saem, os links de
navegação viram texto e as frases de navegação («Clique no…») saem; o título de cada página ganha o número da seção.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from html import escape

from estructo import memoria_enxuta as mx
from estructo import notas_calculo as nc
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo.memoria import limpar

BASICO, INTERMEDIARIO, COMPLETO = "Básico", "Intermediário", "Completo"
NIVEIS = (BASICO, INTERMEDIARIO, COMPLETO)

# Altura das letras maiúsculas do título de cada página no papel (regra 7 do projeto, 27/11/2026: título com 4 mm)
ALTURA_TITULO_MM = 4.0


@dataclass(frozen=True)
class Secao:
    numero: str           # «1», «4.2», «A»
    titulo: str           # o que entra no sumário
    endereco: str         # a página da janela de Relatórios (ou «ocorrencias»)
    nivel: int = 1        # 1 = capítulo (sumário em negrito), 2 = elemento, 3 = lance
    situacao: str = ""    # do elemento, por extenso no título («Viga V1 — ATENDE»), como o memorial


@dataclass
class Opcoes:
    nivel: str = INTERMEDIARIO
    grupos: set | None = None                 # chaves dos grupos; None = todos os do processamento
    resumo: bool = True
    materiais: bool = True
    ocorrencias: bool = True
    titulo: str = "Relatório de resultados"
    extras: dict = field(default_factory=dict)


def _paginas_dos_elementos(ctx, g, opcoes: Opcoes, numero: str) -> list[Secao]:
    """As páginas por elemento de um grupo (só pilares, vigas, lajes, muros, cortinas, piscinas e escadas têm página própria; sapatas e
    blocos ficam inteiros na tabela do grupo, como na janela)."""
    if opcoes.nivel == BASICO:
        return []
    saida: list[Secao] = []
    k = 0
    for el in g.elementos:
        if g.chave == rgp.PILARES:
            endereco = f"pilar/{el.elemento_id}"
        elif g.chave == rgp.VIGAS:
            endereco = f"viga/{el.elemento_id}"
        elif g.chave in rr.PAGINA_DO_ELEMENTO:
            endereco = f"{rr.PAGINA_DO_ELEMENTO[g.chave]}/{el.elemento_id}"
        else:
            continue
        k += 1
        rotulo = f"{el.nome}" + (f" — {el.local}" if el.local else "")
        situacao = SITUACAO_POR_EXTENSO.get(rr.ROTULO_SITUACAO.get(el.situacao, ""), "")
        saida.append(Secao(f"{numero}.{k}", rotulo, endereco, 2, situacao))
        if g.chave == rgp.PILARES and opcoes.nivel == COMPLETO:
            for la in ctx.lances(el.elemento_id):
                saida.append(Secao(f"{numero}.{k}.{la.numero}", f"Lance {la.numero}"
                                   + (f" — {la.nivel}" if getattr(la, "nivel", "") else ""),
                                   f"pilar/{el.elemento_id}/{la.numero}", 3))
    return saida


def roteiro(ctx, opcoes: Opcoes | None = None) -> list[Secao]:
    """As seções do relatório, na ordem do documento."""
    opcoes = opcoes or Opcoes()
    saida: list[Secao] = []
    n = 0

    def capitulo(titulo, endereco):
        nonlocal n
        n += 1
        saida.append(Secao(str(n), titulo, endereco, 1))
        return str(n)

    if ctx.resultado is not None:
        capitulo("Validação por grupo", "inicio")
    if opcoes.resumo and ctx.resultado is not None:
        capitulo("Resumo estrutural", "resumo")
    if opcoes.materiais and getattr(ctx, "edificio", None) is not None:
        capitulo("Resumo de plantas e materiais", "materiais")
        from estructo.modelo.pre_moldado import e_pre_moldado
        if e_pre_moldado(ctx.edificio):                          # PRE.4
            capitulo("Peças pré-moldadas", "pecas")
    for g in ctx.grupos:
        if opcoes.grupos is not None and g.chave not in opcoes.grupos:
            continue
        num = capitulo(g.titulo, f"grupo/{g.chave}")
        saida.extend(_paginas_dos_elementos(ctx, g, opcoes, num))
        if g.chave == rgp.VIGAS and opcoes.nivel == COMPLETO:      # R.8: o relatório geral de vigas de cada pavimento
            procs = getattr(ctx.resultado, "vigas", None) or {}
            for p in sorted(ctx.edificio.pavimentos, key=lambda p: -p.cota):
                if p.id in procs and procs[p.id].vigas:
                    capitulo(f"Relatório geral de vigas — {p.nome}", f"geral/vigas/{p.id}")
    if getattr(ctx.resultado, "incendio", None) is not None:              # INC.3
        capitulo("Situação de incêndio", "incendio")
    if opcoes.ocorrencias and ctx.resultado is not None:
        saida.append(Secao("A", "Anexo A — Ocorrências do processamento", "ocorrencias", 1))
    return saida


# --------------------------------------------------------------------------------------------- páginas
def pagina_ocorrencias(ctx, nivel: str = COMPLETO) -> str:
    """O anexo com a lista da aba Ocorrências (mesma classificação: erro, sem dimensionamento, aviso). Fora do Completo
    (RE.1), uma linha por elemento com todos os avisos dele, e os elementos com o mesmo texto juntos."""
    from estructo import relatorio_global as rg
    lista = rg.ocorrencias(ctx.edificio, ctx.resultado) if ctx.resultado is not None else []
    cor = {rg.ERRO: rr.COR["erro"], rg.SEM_DIMENSIONAMENTO: rr.COR["sem"], rg.AVISO: rr.COR["aviso"]}
    corpo = ["<h1>Ocorrências do processamento</h1>"]
    if not lista:
        corpo.append("<p class='sub'>Nenhuma ocorrência: todos os elementos do processamento fecharam sem aviso.</p>")
        return rr._pagina("".join(corpo))
    n = rg.contagem(lista)
    corpo.append("<p class='sub'>" + " · ".join(
        f"<span style='color:{cor[g]}'>{n[g]} {g.lower()}{'s' if n[g] != 1 and g != rg.SEM_DIMENSIONAMENTO else ''}"
        "</span>" for g in rg.ORDEM_GRAVIDADE if n[g]) + "</p>")
    linhas = [[f"<span style='color:{cor[o.gravidade]}; font-weight:600'>{escape(o.gravidade)}</span>",
               escape(o.etapa), escape(o.local), escape(o.elemento or "—"), escape(o.mensagem)] for o in lista]
    if nivel != COMPLETO:
        lista, rotina = _sem_rotina(lista)
        lista = [replace(o, mensagem=limpar(rr._texto_de_tela(o.mensagem))) for o in lista]      # como na página do elemento
        linhas = [[f"<span style='color:{cor[g]}; font-weight:600'>{escape(g)}</span>", escape(etapa), escape(local),
                   escape(", ".join(quais)), "<br>".join(escape(t) for t in textos)]
                  for quais, (g, etapa, local, textos) in _ocorrencias_juntas(lista)]
        corpo += [f'<p class="nota">{escape(t)}</p>' for t in rotina]
    corpo.append(rr._tabela(["Gravidade", "Etapa", "Local", "Elemento", "Mensagem"], linhas,
                            ["left", "left", "left", "center", "left"], larguras=[19, 12, 12, 11, 46]))
    return rr._pagina("".join(corpo))


def _sem_rotina(lista) -> tuple[list, list[str]]:
    """RE.3: as escolhas de rotina do cálculo (`notas_calculo`: mínima adotada, torção residual desprezada, αf da flecha)
    saem do quadro e viram uma linha por tipo, com os elementos de cada pavimento; os números estão na página do elemento. O
    texto que não é rotina fica na lista."""
    ficam, onde = [], {}
    for o in lista:
        notas, resto = nc.separar(o.mensagem) if o.gravidade == "Aviso" else ([], o.mensagem)
        for tipo, _rotulo, _fonte in notas:
            nomes = onde.setdefault(tipo, {}).setdefault(o.local, [])
            if o.elemento not in nomes:
                nomes.append(o.elemento)
        if not notas:
            ficam.append(o)
        elif resto:
            ficam.append(replace(o, mensagem=resto))
    linhas = [f"{nc.TITULOS[tipo]}, na página de cada elemento: "
              + "; ".join(f"{local}: {', '.join(nomes)}" for local, nomes in onde[tipo].items()) + "."
              for tipo in nc.TITULOS if tipo in onde]
    return ficam, linhas


def _ocorrencias_juntas(lista) -> list:
    por_elemento: dict[tuple, list[str]] = {}
    for o in lista:
        por_elemento.setdefault((o.gravidade, o.etapa, o.local, o.elemento or "—"), []).append(o.mensagem)
    return mx.juntar_por_texto((el, (g, etapa, local, tuple(mx.avisos_juntos(dict.fromkeys(textos)))))
                               for (g, etapa, local, el), textos in por_elemento.items())


_MEMORIA_LAJE = re.compile(r"<h2>Memória de cálculo</h2>.*?(?=<h2>|</body>|$)", re.S)
_NOTA_MEMORIA = re.compile(r'<p class="nota">A memória abaixo é a mesma.*?</p>', re.S)
_NOTA = re.compile(r'<p class="nota">.*?</p>', re.S)
# RE.3: a mínima adotada já se lê na tabela da flexão (calculada, mínima e adotada em cada seção)
_MINIMA_NA_TABELA = re.compile(r'<p class="nota">' + re.escape(escape(nc.TITULOS[nc.MINIMA])) + r'.*?</p>', re.S)
_TITULO_SEM_NOTAS = re.compile(r'<h2>Notas de cálculo</h2>(?!<p class="nota">)')
_LISTA = re.compile(r"(?:<h2>Avisos \(\d+\)</h2>)(<ul[^>]*>)(.*?)</ul>", re.S)


def enxugar(html: str, numero: str, notas: dict[str, str]) -> str:
    """RE.1: a página do elemento fora do Completo. A memória corrida das lajes fica no Completo (a tabela de armaduras já
    traz Md, d, As e o arranjo de cada camada), as notas iguais às de outro elemento saem uma vez (`notas`: texto →
    seção) e os avisos com número na tabela saem numa linha."""
    html = _MINIMA_NA_TABELA.sub("", _NOTA_MEMORIA.sub("", _MEMORIA_LAJE.sub("", html)))
    vistas: list[str] = []

    def nota(m):
        onde = notas.setdefault(m.group(0), numero)
        if onde == numero:
            return m.group(0)
        if onde not in vistas:
            vistas.append(onde)
        return ""

    def lista(m):
        itens = re.findall(r"<li>(.*?)</li>", m.group(2), re.S)
        juntos = mx.avisos_juntos(itens)
        return (f"<h2>Avisos ({len(juntos)})</h2>{m.group(1)}" + "".join(f"<li>{t.rstrip('.')}.</li>" for t in juntos)
                + "</ul>")
    html = _TITULO_SEM_NOTAS.sub("", _LISTA.sub(lista, _NOTA.sub(nota, html)))
    if vistas:                          # RE.3: uma linha só, no fim da página
        ver = vistas[0] if len(vistas) == 1 else f"{', '.join(vistas[:-1])} e {vistas[-1]}"
        corpo, fecha, resto = html.partition("</body>")
        html = f'{corpo}<p class="nota">Notas: ver {ver}.</p>{fecha}{resto}'
    return html


_COM_PAGINA = (rgp.PILARES, rgp.VIGAS, *rr.PAGINA_DO_ELEMENTO)


def pagina_da_secao(secao: Secao, ctx, nivel: str = COMPLETO, notas: dict[str, str] | None = None) -> str:
    if secao.endereco == "ocorrencias":
        return pagina_ocorrencias(ctx, nivel)
    html = rr.pagina(secao.endereco, ctx)
    if nivel != COMPLETO and secao.nivel == 2:
        html = enxugar(html, secao.numero, notas if notas is not None else {})
    if nivel == INTERMEDIARIO and secao.nivel == 1 and secao.endereco.removeprefix("grupo/") in _COM_PAGINA:
        # RE.3: o aviso do elemento sai na página dele, logo adiante
        html = _LISTA.sub('<p class="nota">Avisos: na página de cada elemento, a seguir.</p>', html)
    if secao.endereco == "inicio":       # no papel o capítulo é a validação (o edifício já está no cabeçalho)
        html = re.sub(r"<h1>.*?</h1>", "<h1>Validação por grupo</h1>", html, count=1, flags=re.S)
        html = html.replace("<h2>Validação por grupo</h2>", "", 1).replace("<h2>Edifício</h2>",
                                                                            "<h2>Relatórios do edifício</h2>", 1)
    return html


_LINHA_PDF = re.compile(r"<tr[^>]*>(?:(?!</tr>).)*acao:pdf_completo(?:(?!</tr>).)*</tr>", re.S)
_ACAO = re.compile(r"<a\s[^>]*href=(['\"])acao:[^'\"]*\1[^>]*>.*?</a>", re.S)
_NAVEGACAO = re.compile(r"<a\s[^>]*href=(['\"])(?:estructo:|#)[^'\"]*\1[^>]*>(.*?)</a>", re.S)
_SO_LINKS = re.compile(r"<p[^>]*>(?:\s|&nbsp;|[|·]|<span[^>]*>\s*[|·]\s*</span>|<a\s[^>]*>(?:(?!</a>).)*</a>)*</p>",
                       re.S)                     # barra de atalhos/navegação: no papel sai inteira
_TABELA_COM_MOLDURA = re.compile(r"<table cellspacing='0'(?: cellpadding='\d+')?(?: width='100%')? "
                                 r"style='border:1px solid #[0-9A-Fa-f]{6}'>")
_SO_SEPARADORES = re.compile(r"<p[^>]*>(?:\s|&nbsp;|<span[^>]*>\s*[|·]\s*</span>|[|·])*</p>")
_CLIQUE = re.compile(r"\s*Clique[^.<]*\.")
_PRIMEIRO_H1 = re.compile(r"<h1>")


# Padrão do memorial de cálculo da família (`desenho/memorial_pdf.py`, PADRAO-MEMORIAL-PDF; pedido do Eng. Rodrigo,
# 29/11/2026 18h25 Cuiabá: «em PDF, quero o layout igual aos de memorial de cálculo»; 18h26: «as barras de
# aproveitamento podem ficar coloridas»): monocromático, situação por extenso, cabeçalho de tabela cinza-claro.
TEXTO, SECUNDARIA, FIO, CABECALHO = "#222222", "#444444", "#D8D8D8", "#F0F0F0"
SITUACAO_POR_EXTENSO = {"OK": "ATENDE", "OK com avisos": "ATENDE COM AVISOS", "Não ok": "NÃO ATENDE",
                        "Sem dimensionamento": "NÃO DIMENSIONADO"}
_SELO = re.compile(r'<span style="color:#[0-9A-Fa-f]{6}; font-weight:600">(' +
                   "|".join(re.escape(k) for k in SITUACAO_POR_EXTENSO) + r")</span>")
_LEGENDA = re.compile(r"(<span style='color:#[0-9A-Fa-f]{6}'>)■</span>")      # a cor da legenda dos gráficos fica
_BGCOLOR = re.compile(r"""\s*bgcolor=(['"])#[0-9A-Fa-f]{6}\1""")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def monocromatico(html: str) -> str:
    """A página da tela no padrão do memorial: textos em cinza-escuro (secundários em cinza), fios cinza-claro, linhas
    sem fundo alternado e a situação por extenso («ATENDE», «NÃO ATENDE»). Os gráficos (barras de aproveitamento,
    roscas, croquis) são imagens cujas cores vêm no endereço do recurso, sem «#»: continuam coloridos, e a legenda
    deles (■) também."""
    t = _SELO.sub(lambda m: f"<b>{SITUACAO_POR_EXTENSO[m.group(1)]}</b>", html)
    legendas: list[str] = []

    def guardar(m):
        legendas.append(m.group(1))
        return f"\x00{len(legendas) - 1}\x00"
    t = _LEGENDA.sub(guardar, t)
    t = _BGCOLOR.sub("", t)
    t = _TABELA_COM_MOLDURA.sub("<table class='m' cellspacing='0' width='100%'>", t)   # quadros viram tabela do memorial
    cab = rr.COR["cabecalho"].upper()
    t = re.sub(r"background(?:-color)?:\s*(#[0-9A-Fa-f]{6})",           # fundo de título de tabela fica cinza-claro
               lambda m: "background:\x01" if m.group(1).upper() == cab else "background:transparent", t)
    mapa = {rr.COR["secundario"].upper(): SECUNDARIA, rr.COR["borda"].upper(): FIO,
            rr.COR["barra_fundo"].upper(): FIO, rr.COR["linha"].upper(): "#FFFFFF",
            rr.COR["linha_alt"].upper(): "#FFFFFF"}
    t = _HEX.sub(lambda m: mapa.get(m.group(0).upper(), TEXTO), t)
    t = t.replace("\x01", CABECALHO)
    return re.sub("\x00(\\d+)\x00", lambda m: legendas[int(m.group(1))] + "■</span>", t)


_TABELA_T = re.compile(r"<table class='t'[^>]*>.*?</table>", re.S)
_LINHA_TR = re.compile(r"<tr[^>]*>.*?</tr>", re.S)
_CELULA = re.compile(r"<t([hd])([^>]*)>(.*?)</t\1>", re.S)


def _sem_coluna_ver(html: str) -> str:
    """Tira a última coluna «Ver» (o link para a vista 3D, que some no papel) das tabelas da tela; a linha de seção que
    ocupa a largura toda perde uma coluna no colspan."""
    def tabela(m):
        t = m.group(0)
        linhas = _LINHA_TR.findall(t)
        if not linhas:
            return t
        cab = _CELULA.findall(linhas[0])
        if not cab or re.sub(r"<[^>]+>", "", cab[-1][2]).strip() != "Ver":
            return t

        def linha(mt):
            tr = mt.group(0)
            cel = list(_CELULA.finditer(tr))
            if len(cel) == 1:
                return re.sub(r'colspan="(\d+)"', lambda c: f'colspan="{max(1, int(c.group(1)) - 1)}"', tr, count=1)
            ult = cel[-1]
            return tr[:ult.start()] + tr[ult.end():]
        return _LINHA_TR.sub(linha, t)
    return _TABELA_T.sub(tabela, html)


def _tabelas_largas(html: str, colunas: int = 11) -> str:
    """As tabelas de muitas colunas (sapatas, blocos) ganham a classe «tl»: letra menor no papel, para nenhuma palavra
    quebrar no meio."""
    def tabela(m):
        t = m.group(0)
        linhas = _LINHA_TR.findall(t)
        # R.8: a coluna agrupada (colspan) conta pelas que ficam sob ela
        if linhas and sum(int(m.group(1)) if (m := re.search(r'colspan="(\d+)"', c)) else 1
                          for c in re.findall(r"<t[hd][^>]*>", linhas[0])) >= colunas:
            return t.replace("<table class='t'", "<table class='tl'", 1)
        return t
    return _TABELA_T.sub(tabela, html)


def para_impressao(html: str, numero: str = "", estilo: str = "", sufixo: str = "") -> str:
    """A página da tela pronta para o papel: sem os links de ação, com a navegação como texto, sem as frases de
    navegação, monocromática como o memorial, com o número da seção (e a situação, `sufixo`) no título e com `estilo`
    (CSS do papel) no lugar do estilo da tela."""
    t = _LINHA_PDF.sub("", html)                  # a linha que gera este PDF não tem sentido no papel
    t = _SO_LINKS.sub("", t)
    t = _ACAO.sub("", t)
    t = _sem_coluna_ver(t)
    t = _tabelas_largas(t)
    t = _NAVEGACAO.sub(lambda m: m.group(2), t)
    t = _SO_SEPARADORES.sub("", t)
    t = _CLIQUE.sub("", t)
    t = monocromatico(t)
    # barras de aproveitamento mais curtas no papel: sobra largura para as colunas de texto das tabelas largas
    t = re.sub(r'(<img src="barra:[^"]*" width=")(\d+)(")', lambda m: f"{m.group(1)}{int(m.group(2)) * 2 // 3}{m.group(3)}",
               t)
    t = re.sub(r'(<td width=")(\d+)(" style="padding:0 6px 0 0; white-space:nowrap" align="right">)',
               lambda m: f"{m.group(1)}{int(m.group(2)) * 3 // 4}{m.group(3)}", t)
    if numero:
        t = _PRIMEIRO_H1.sub(f"<h1>{escape(numero)} ", t, count=1)
    if sufixo:
        t = re.sub(r"(<h1>.*?)(</h1>)", lambda m: m.group(1) + f" — {escape(sufixo)}" + m.group(2), t, count=1,
                   flags=re.S)
    # o Qt não aplica o tamanho de fonte do CSS em h1/h2/h3: no papel o título é parágrafo com classe
    t = re.sub(r"<h([123])( class='capa')?>", lambda m: "<p class='capa'>" if m.group(2) else f"<p class='h{m.group(1)}'>",
               t)
    t = re.sub(r"</h[123]>", "</p>", t)
    if estilo:                 # o estilo do papel substitui o da tela (o Qt mistura mal duas regras do mesmo seletor)
        t = re.sub(r"<style>.*?</style>", lambda _m: f"<style>{estilo}</style>", t, count=1, flags=re.S)
    return t


def _tabela_simples(cabecalho: list[str], linhas: list[list[str]], larguras: list[str] | None = None,
                    alinhar: list[str] | None = None) -> str:
    """Tabela do memorial: cabeçalho cinza-claro em negrito com fio escuro embaixo, fios finos entre as linhas."""
    def al(j):
        return alinhar[j] if alinhar and j < len(alinhar) else "left"

    def lg(j):
        return f" width='{larguras[j]}'" if larguras and j < len(larguras) else ""
    h = [f"<table class='m' cellspacing='0' width='100%'><tr>"]
    h += [f"<th align='{al(j)}'{lg(j)}>{c}</th>" for j, c in enumerate(cabecalho)]
    h.append("</tr>")
    for ln in linhas:
        h.append("<tr>" + "".join(f"<td align='{al(j)}'>{c}</td>" for j, c in enumerate(ln)) + "</tr>")
    h.append("</table>")
    return "".join(h)


def dados_da_obra(ctx) -> dict:
    """Obra, cliente, local e responsáveis do projeto (os mesmos campos da capa do memorial)."""
    obra = getattr(getattr(ctx, "projeto", None), "obra", None)
    if obra is None:
        return {"obra": "", "cliente": "", "local": "", "autores": ""}
    from estructo.modelo.obra import separar
    clientes = [separar(c)[0] for c in getattr(obra, "clientes", [])] or [getattr(obra, "cliente", "")]
    return {"obra": getattr(obra, "nome", "") or "", "cliente": " / ".join(c for c in clientes if c),
            "local": "/".join(x for x in (getattr(obra, "cidade", ""), getattr(obra, "uf", "")) if x),
            "autores": ", ".join(separar(a)[0] for a in getattr(obra, "autores", []))}


def capa(ctx, opcoes: Opcoes, data: str, revisao: str = "") -> str:
    """A folha de rosto no modelo da capa do memorial: identificação da obra, natureza do documento e a situação da
    conferência dos grupos (R.1b: o documento avisa grupo não conferido, não bloqueia)."""
    e = ctx.edificio
    nome = escape(getattr(e, "nome", "") or "Edifício")
    d = dados_da_obra(ctx)
    ni = "Não informado"
    elementos = sum(len(g.elementos) for g in ctx.grupos)
    linhas = [["Obra", escape(d["obra"] or ni)], ["Edifício", nome], ["Cliente", escape(d["cliente"] or ni)],
              ["Local", escape(d["local"] or ni)], ["Responsável técnico", escape(d["autores"] or ni)],
              ["Data", escape(data)], ["Elementos", str(elementos)], ["Cálculo", "Estructo"]]
    pend = [g.titulo for g in ctx.grupos if rgp.estado_conferencia(ctx.registro, g)[0] != rgp.CONFERIDO]
    if ctx.resultado is None:
        conferencia = "Sem resultado do processamento nesta sessão: o relatório traz só o resumo de materiais."
    elif pend:
        conferencia = f"Grupos ainda não conferidos pelo engenheiro: {', '.join(pend)}."
    else:
        conferencia = "Todos os grupos conferidos pelo engenheiro."
    sub = f"RELATÓRIO DE RESULTADOS · REVISÃO {revisao or '--'} · NÍVEL {opcoes.nivel.upper()}"
    corpo = (f"<p class='topo'>ESTRUTURAS / {escape(opcoes.titulo.upper())}</p>"
             f"<h1 class='capa'>{escape(opcoes.titulo)}<br>{nome}</h1>"
             f"<p class='topo' style='margin-bottom:18px'>{escape(sub)}</p>"
             + _tabela_simples(["Identificação", "Informação"], linhas, ["32%", "68%"]) +
             "<p class='corpo'>Natureza do documento: relatório dos resultados do último processamento global do "
             "edifício, por grupo de elementos, gerado pelo programa a partir do modelo; as barras mostram o "
             "aproveitamento de cada verificação (solicitação/resistência).</p>"
             f"<p class='corpo'><b>{escape(conferencia)}</b></p>")
    return rr._pagina(corpo)


def sumario(secoes: list[Secao], paginas: dict[str, int] | None = None) -> str:
    """O sumário no modelo do memorial (Seção | Folha); os capítulos em negrito e os elementos recuados (os lances
    do nível Completo ficam fora, para o sumário não crescer demais). `paginas`: número da seção → folha; sem ela,
    «000» só para medir."""
    linhas = []
    for s in secoes:
        if s.nivel > 2:
            continue
        folha = str(paginas.get(s.numero, "")) if paginas is not None else "000"
        texto = f"{escape(s.numero)} {escape(s.titulo)}"
        if s.nivel == 1:
            texto = f"<b>{texto}</b>"
        else:
            texto = f"&nbsp;&nbsp;&nbsp;&nbsp;{texto}"
        linhas.append([texto, folha])
    return rr._pagina("<h1>Sumário</h1>" + _tabela_simples(["Seção", "Folha"], linhas, ["88%", "12%"],
                                                            ["left", "right"]))


def nome_do_arquivo(edificio, data_iso: str) -> str:
    """«Relatorio-<edifício>-<aaaa-mm-dd>.pdf», sem caracteres que o Windows recusa."""
    base = re.sub(r'[\\/:*?"<>|]+', "", getattr(edificio, "nome", "") or "edificio").strip().replace(" ", "-")
    return f"Relatorio-{base or 'edificio'}-{data_iso}.pdf"
