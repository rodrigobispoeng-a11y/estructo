"""Markdown do manual → HTML que o Qt desenha. Só o que os capítulos usam: títulos `##` (numerados) e `###`, parágrafos,
listas `-` e `1.`, tabelas `|`, figuras `![legenda](arquivo.png)` (numeradas; `{w=60}` no fim: largura em %), quadros
`> Dica: …`, **negrito**, `tecla` e links `[texto](#cap/chave)`. As marcas `{…}` são trocadas antes, por `conteudo`."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import escape

_FIGURA = re.compile(r"!\[(?P<legenda>.+)\]\((?P<arquivo>[\w./-]+)\)(?:\{w=(?P<w>\d+)\})?$")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_TITULO_DO_QUADRO = re.compile(r"^(Dica|Atenção|Nota|Norma|Exemplo): (.)")


@dataclass
class Secao:
    """Uma seção `##` (ou o texto antes da primeira): a âncora, o título numerado e o texto puro para a busca."""
    ancora: str
    titulo: str
    textos: list[str] = field(default_factory=list)


@dataclass
class Pagina:
    html: str
    secoes: list[Secao]
    figuras: list[tuple[str, str, str]]          # (número, arquivo, legenda)


@dataclass(frozen=True)
class Estilo:
    """Cores e medidas da página, na tela ou no papel."""
    largura: int                                 # px da coluna de texto
    texto: str
    secundario: str
    destaque: str
    fio: str
    cabecalho: str
    quadro: str
    corpo: str                                   # tamanhos de fonte com a unidade
    pequeno: str
    h1: str
    h2: str
    h3: str
    links: bool = True                           # figuras clicáveis

    def css(self) -> str:
        return (f"body, p, li, td, th {{ font-size:{self.corpo}; color:{self.texto}; }}"
                f"p {{ margin:0 0 9px 0; }} li {{ margin:0 0 4px 0; }}"
                f"h1 {{ font-size:{self.h1}; font-weight:600; color:{self.texto}; margin:0 0 4px 0; }}"
                f"h2 {{ font-size:{self.h2}; font-weight:600; color:{self.destaque}; margin:20px 0 7px 0; }}"
                f"h3 {{ font-size:{self.h3}; font-weight:600; color:{self.texto}; margin:13px 0 5px 0; }}"
                f"a {{ color:{self.destaque}; text-decoration:none; }}"
                f"p.sub {{ color:{self.secundario}; margin-bottom:14px; }}"
                f"p.legenda {{ font-size:{self.pequeno}; color:{self.secundario}; margin:3px 0 15px 0; }}"
                f"td, th {{ font-size:{self.pequeno}; }} th {{ text-align:left; font-weight:600; }}"
                f"code {{ font-family:Consolas,'DejaVu Sans Mono',monospace; font-size:{self.pequeno}; "
                f"background-color:{self.cabecalho}; }}")


def texto_puro(t: str) -> str:
    t = _LINK.sub(r"\1", t)
    return re.sub(r"\*\*|`", "", t)


def em_linha(t: str) -> str:
    """Negrito, tecla e link de um trecho."""
    partes = re.split(r"(`[^`]+`)", t)
    saida = []
    for p in partes:
        if len(p) > 2 and p[0] == p[-1] == "`":
            saida.append(f"<code>&nbsp;{escape(p[1:-1])}&nbsp;</code>")
            continue
        p = escape(p, quote=False)
        p = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", p)
        saida.append(_LINK.sub(lambda m: f"<a href='{m[2]}'>{m[1]}</a>", p))
    return "".join(saida)


def tabela(linhas: list[list[str]], e: Estilo, larguras: tuple[int, ...] = ()) -> str:
    """Tabela com a 1ª linha de título; as células já vêm em HTML. Célula vazia leva um espaço: sem ele, o Qt ignora a
    margem do título que vem logo depois da tabela."""
    def cel(tag, j, v, fundo=""):
        w = f" width='{larguras[j]}%'" if larguras else ""
        return f"<{tag}{w}{fundo} style='border-bottom:1px solid {e.fio}'>{v or '&nbsp;'}</{tag}>"
    topo = "".join(cel("th", j, v, f" bgcolor='{e.cabecalho}'") for j, v in enumerate(linhas[0]))
    corpo = "".join("<tr>" + "".join(cel("td", j, v) for j, v in enumerate(ln)) + "</tr>" for ln in linhas[1:])
    return (f"<table width='100%' cellspacing='0' cellpadding='5' style='border-collapse:collapse; margin-bottom:12px'>"
            f"<tr>{topo}</tr>{corpo}</table>")


def converter(fonte: str, numero: str, estilo: Estilo, tamanho=None) -> Pagina:
    """`tamanho(arquivo)` → largura da imagem em px (a figura nunca passa do tamanho dela na tela)."""
    e = estilo
    html: list[str] = []
    secoes = [Secao("topo", "")]
    figuras: list[tuple[str, str, str]] = []
    linhas = fonte.strip("\n").split("\n")
    i = 0
    while i < len(linhas):
        ln = linhas[i].rstrip()
        if not ln:
            i += 1
            continue
        if ln.startswith("## "):
            n = len(secoes)
            secoes.append(Secao(f"s{n}", f"{numero}.{n} {texto_puro(ln[3:])}"))
            html.append(f"<h2><a name='s{n}'></a>{numero}.{n} {em_linha(ln[3:])}</h2>")
            i += 1
            continue
        if ln.startswith("### "):
            secoes[-1].textos.append(texto_puro(ln[4:]))
            html.append(f"<h3>{em_linha(ln[4:])}</h3>")
            i += 1
            continue
        if m := _FIGURA.match(ln):
            figuras.append((f"{numero}.{len(figuras) + 1}", m["arquivo"], texto_puro(m["legenda"])))
            w = round(e.largura * int(m["w"] or 100) / 100)
            if tamanho is not None:
                w = min(w, tamanho(m["arquivo"]))
            img = f"<img src='figura:{m['arquivo']}?{w}' width='{w}'>"
            img = f"<a href='figura:{m['arquivo']}'>{img}</a>" if e.links else img
            html.append(f"<p style='margin:6px 0 0 0'>{img}</p>"
                        f"<p class='legenda'><b>Figura {figuras[-1][0]}.</b> {em_linha(m['legenda'])}</p>")
            secoes[-1].textos.append(texto_puro(m["legenda"]))
            i += 1
            continue
        if ln.startswith("|"):
            dados = []
            while i < len(linhas) and linhas[i].startswith("|"):
                dados.append([c.strip() for c in linhas[i].strip().strip("|").split("|")])
                i += 1
            dados = [d for d in dados if not all(re.fullmatch(r":?-+:?", c) for c in d)]
            secoes[-1].textos += [texto_puro(" · ".join(d)) for d in dados]
            html.append(tabela([[em_linha(c) for c in d] for d in dados], e))
            continue
        if ln.startswith("> "):
            bloco = []
            while i < len(linhas) and linhas[i].startswith(">"):
                bloco.append(linhas[i].lstrip("> ").rstrip())
                i += 1
            t = " ".join(bloco)
            secoes[-1].textos.append(texto_puro(t))
            t = _TITULO_DO_QUADRO.sub(lambda k: f"**{k[1]}.** {k[2].upper()}", t, count=1)
            html.append(f"<table width='100%' cellspacing='0' cellpadding='9' style='margin:4px 0 13px 0'><tr>"
                        f"<td width='3' bgcolor='{e.destaque}' style='padding:0'></td>"
                        f"<td bgcolor='{e.quadro}' style='font-size:{e.corpo}'>{em_linha(t)}</td></tr></table>")
            continue
        if re.match(r"(- |\d+\. )", ln):
            marca = "ul" if ln.startswith("- ") else "ol"
            inicio = re.compile(r"- " if marca == "ul" else r"\d+\. ")
            itens: list[str] = []
            while i < len(linhas) and linhas[i].strip():
                if m := inicio.match(linhas[i]):
                    itens.append(linhas[i][m.end():].strip())
                elif linhas[i].startswith("  "):
                    itens[-1] += " " + linhas[i].strip()
                else:
                    break
                i += 1
            secoes[-1].textos += [texto_puro(t) for t in itens]
            html.append(f"<{marca}>" + "".join(f"<li>{em_linha(t)}</li>" for t in itens) + f"</{marca}>")
            continue
        bloco = []
        while i < len(linhas) and linhas[i].strip() and not re.match(r"(#|\||> |!\[|- |\d+\. )", linhas[i]):
            bloco.append(linhas[i].strip())
            i += 1
        if not bloco:                            # linha que parece marca e não é: vira texto
            bloco = [ln]
            i += 1
        t = " ".join(bloco)
        secoes[-1].textos.append(texto_puro(t))
        html.append(f"<p>{em_linha(t)}</p>")
    return Pagina("".join(html), secoes, figuras)
