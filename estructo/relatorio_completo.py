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
from dataclasses import dataclass, field
from html import escape

from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp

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
    """As páginas por elemento de um grupo (só pilares, vigas, lajes, muros e cortinas têm página própria; sapatas e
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
        saida.append(Secao(f"{numero}.{k}", rotulo, endereco, 2))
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
        capitulo("Resumo de materiais", "materiais")
    for g in ctx.grupos:
        if opcoes.grupos is not None and g.chave not in opcoes.grupos:
            continue
        num = capitulo(g.titulo, f"grupo/{g.chave}")
        saida.extend(_paginas_dos_elementos(ctx, g, opcoes, num))
    if opcoes.ocorrencias and ctx.resultado is not None:
        saida.append(Secao("A", "Anexo A — Ocorrências do processamento", "ocorrencias", 1))
    return saida


# --------------------------------------------------------------------------------------------- páginas
def pagina_ocorrencias(ctx) -> str:
    """O anexo com a lista da aba Ocorrências (mesma classificação: erro, sem dimensionamento, aviso)."""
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
    corpo.append(rr._tabela(["Gravidade", "Etapa", "Local", "Elemento", "Mensagem"], linhas,
                            ["left", "left", "left", "center", "left"]))
    return rr._pagina("".join(corpo))


def pagina_da_secao(secao: Secao, ctx) -> str:
    if secao.endereco == "ocorrencias":
        return pagina_ocorrencias(ctx)
    return rr.pagina(secao.endereco, ctx)


_LINHA_PDF = re.compile(r"<tr[^>]*>(?:(?!</tr>).)*acao:pdf_completo(?:(?!</tr>).)*</tr>", re.S)
_ACAO = re.compile(r"<a\s[^>]*href=(['\"])acao:[^'\"]*\1[^>]*>.*?</a>", re.S)
_NAVEGACAO = re.compile(r"<a\s[^>]*href=(['\"])(?:estructo:|#)[^'\"]*\1[^>]*>(.*?)</a>", re.S)
_SO_SEPARADORES = re.compile(r"<p[^>]*>(?:\s|&nbsp;|<span[^>]*>\s*[|·]\s*</span>|[|·])*</p>")
_CLIQUE = re.compile(r"\s*Clique[^.<]*\.")
_PRIMEIRO_H1 = re.compile(r"<h1>")


def para_impressao(html: str, numero: str = "", estilo: str = "") -> str:
    """A página da tela pronta para o papel: sem os links de ação, com a navegação como texto, sem as frases de
    navegação, com o número da seção no título e com `estilo` (CSS) depois do estilo da tela."""
    t = _LINHA_PDF.sub("", html)                  # a linha que gera este PDF não tem sentido no papel
    t = _ACAO.sub("", t)
    t = _NAVEGACAO.sub(lambda m: m.group(2), t)
    t = _SO_SEPARADORES.sub("", t)
    t = _CLIQUE.sub("", t)
    if numero:
        t = _PRIMEIRO_H1.sub(f"<h1>{escape(numero)}&nbsp;&nbsp;", t, count=1)
    if estilo:
        t = t.replace("</style>", estilo + "</style>", 1)
    return t


def capa(ctx, opcoes: Opcoes, data: str, revisao: str = "") -> str:
    """A folha de rosto: edifício, data, nível e a situação da conferência dos grupos (R.1b: o documento avisa grupo
    não conferido, não bloqueia)."""
    e = ctx.edificio
    nome = escape(getattr(e, "nome", "") or "Edifício")
    projeto = getattr(getattr(ctx, "projeto", None), "nome", "") or ""
    linhas = [["Edifício", nome]]
    if projeto:
        linhas.append(["Projeto", escape(projeto)])
    linhas += [["Data", escape(data)], ["Nível de detalhe", escape(opcoes.nivel)]]
    if revisao:
        linhas.append(["Revisão do processamento", escape(revisao)])
    pend = [g.titulo for g in ctx.grupos if rgp.estado_conferencia(ctx.registro, g)[0] != rgp.CONFERIDO]
    aviso = ""
    if ctx.resultado is None:
        aviso = ("<p class='sub'>Sem resultado do processamento nesta sessão: o relatório traz só o resumo de "
                 "materiais.</p>")
    elif pend:
        aviso = (f"<p style='color:{rr.COR['aviso']}; font-weight:600; margin-top:18px'>Grupos ainda não conferidos "
                 f"pelo engenheiro: {escape(', '.join(pend))}.</p>")
    else:
        aviso = (f"<p style='color:{rr.COR['ok']}; font-weight:600; margin-top:18px'>Todos os grupos conferidos pelo "
                 "engenheiro.</p>")
    tabela = "".join(f"<tr><td style='padding:5px 18px 5px 0; color:{rr.COR['secundario']}'>{a}</td>"
                     f"<td style='padding:5px 0; font-weight:600'>{b}</td></tr>" for a, b in linhas)
    corpo = (f"<p style='margin-top:220px; color:{rr.COR['secundario']}; letter-spacing:2px'>ESTRUTURAS</p>"
             f"<h1 class='capa'>{escape(opcoes.titulo)}</h1>"
             f"<p class='sub' style='font-size:13pt'>{nome}</p>"
             f"<table cellspacing='0' style='margin-top:36px'>{tabela}</table>{aviso}")
    return rr._pagina(corpo)


def sumario(secoes: list[Secao], paginas: dict[str, int] | None = None) -> str:
    """O sumário com a folha de cada seção (`paginas`: número da seção → folha; sem ela, «000» só para medir)."""
    linhas = []
    for s in secoes:
        folha = str(paginas.get(s.numero, "")) if paginas is not None else "000"
        recuo = {1: 0, 2: 22, 3: 44}.get(s.nivel, 44)
        peso = "font-weight:600;" if s.nivel == 1 else ""
        cor = f"color:{rr.COR['cabecalho']};" if s.nivel == 1 else ""
        topo = "padding-top:7px;" if s.nivel == 1 else ""
        linhas.append(f"<tr><td style='padding-left:{recuo}px; {peso}{cor}{topo}'>"
                      f"{escape(s.numero)}&nbsp;&nbsp;{escape(s.titulo)}</td>"
                      f"<td align='right' style='{peso}{topo}'>{folha}</td></tr>")
    return rr._pagina("<h1>Sumário</h1><table cellspacing='0' cellpadding='2' width='100%'>"
                      + "".join(linhas) + "</table>")


def nome_do_arquivo(edificio, data_iso: str) -> str:
    """«Relatorio-<edifício>-<aaaa-mm-dd>.pdf», sem caracteres que o Windows recusa."""
    base = re.sub(r'[\\/:*?"<>|]+', "", getattr(edificio, "nome", "") or "edificio").strip().replace(" ", "-")
    return f"Relatorio-{base or 'edificio'}-{data_iso}.pdf"
