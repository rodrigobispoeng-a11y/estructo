"""O conteúdo do manual: as marcas dos capítulos trocadas pelos nomes atuais dos comandos, a tabela de comandos de cada
capítulo tirada do registro e a busca.

Marcas: `{cmd:id}` nome do comando com link para a ajuda dele; `{onde:id}` o caminho no ribbon, com o atalho;
`{tecla:id}` só o atalho; `{cap:chave}` link para o capítulo; `{atalhos}` e `{abreviaturas}` as tabelas do apêndice A."""
from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape

from estructo.cargas.biblioteca import normalizar
from estructo_ui.comandos import ABREVIATURAS, NOMES_INGLES
from estructo_ui.dicas_comandos import dica
from estructo_ui.manual.conversor import Estilo, Pagina, Secao, converter, tabela
from estructo_ui.manual.sumario import FIGURAS, PARTES, SUMARIO, Capitulo, capitulo, capitulo_do_comando, comandos_do_capitulo

_MARCA = re.compile(r"\{(cmd|onde|tecla|cap):([\w.]+)\}|\{(atalhos|abreviaturas)\}")
SEM_TECLA = "sem atalho"
ESCALA_DAS_FIGURAS = 1.5                         # px da imagem por ponto da tela (`tools/manual/figuras.py`)


@dataclass(frozen=True)
class Achado:
    capitulo: str
    ancora: str
    titulo: str
    trecho: str


class Manual:
    """O manual para um registro de comandos (`extras`: as dicas que a janela principal acrescenta)."""

    def __init__(self, registro, extras: dict[str, str] | None = None) -> None:
        self.registro = registro
        self.extras = extras or {}
        self._indice: list[tuple[Capitulo, Secao]] | None = None
        self._larguras: dict[str, int] = {}

    # ------------------------------------------------------------------ texto
    def rotulo(self, id_: str) -> str:
        return self.registro.obter(id_).rotulo.replace("\n", " ")

    def _trocar(self, m: re.Match) -> str:
        tipo, alvo, lista = m.groups()
        if lista == "atalhos":
            return self._tabela_de_atalhos()
        if lista == "abreviaturas":
            return self._tabela_de_abreviaturas()
        if tipo == "cap":
            c = capitulo(alvo)
            return f"[{'apêndice' if c.numero.isalpha() else 'capítulo'} {c.numero}](#cap/{c.chave})"
        if tipo == "tecla":
            return f"`{self.registro.atalho(alvo) or SEM_TECLA}`"
        c = self.registro.obter(alvo)
        nome = f"[**{self.rotulo(alvo)}**](estructo:cmd/{c.id})"
        if tipo == "cmd":
            return nome
        tecla = self.registro.atalho(alvo)
        return " › ".join([*(p for p in (c.etapa_nome, c.aba, c.grupo) if p), nome]) + (f" (`{tecla}`)" if tecla else "")

    def _linhas_de_atalhos(self):
        return sorted(((self.registro.atalho(c.id), c) for c in self.registro.todos() if self.registro.atalho(c.id)),
                      key=lambda p: (len(p[0].split("+")), p[0]))

    def _tabela_de_atalhos(self) -> str:
        return "\n".join(["| Tecla | Comando | Onde fica |", "|---|---|---|",
                          *(f"| `{t}` | [{self.rotulo(c.id)}](estructo:cmd/{c.id}) | {c.caminho.replace('|', '›') or '—'} |"
                            for t, c in self._linhas_de_atalhos())])

    def _tabela_de_abreviaturas(self) -> str:
        por_comando: dict[str, list[str]] = {}
        for letra, id_ in ABREVIATURAS.items():
            por_comando.setdefault(id_, []).append(letra)
        return "\n".join(["| Digite | Comando | Nome em inglês |", "|---|---|---|",
                          *(f"| {' ou '.join(f'`{x}`' for x in letras)} | [{self.rotulo(i)}](estructo:cmd/{i}) | "
                            f"{NOMES_INGLES.get(i, '—')} |" for i, letras in por_comando.items())])

    def fonte(self, c: Capitulo) -> str:
        """O Markdown do capítulo com as marcas trocadas."""
        texto = c.arquivo.read_text(encoding="utf-8") if c.arquivo.exists() else ""
        if not c.pronto:
            texto = ("> Nota: este capítulo está em redação. Por enquanto ele traz a lista completa dos comandos, com o que "
                     "cada um faz. O texto com figuras e exemplos entra nas próximas versões do programa.\n\n" + texto)
        return _MARCA.sub(self._trocar, texto)

    def comandos(self, c: Capitulo) -> list:
        return comandos_do_capitulo(c, self.registro.todos())

    def _largura_da_figura(self, arquivo: str) -> int:
        if arquivo not in self._larguras:
            from PySide6.QtGui import QImageReader
            self._larguras[arquivo] = round(QImageReader(str(FIGURAS / arquivo)).size().width() / ESCALA_DAS_FIGURAS)
        return self._larguras[arquivo]

    def pagina(self, c: Capitulo, e: Estilo) -> Pagina:
        """O capítulo inteiro: título, texto e a tabela dos comandos."""
        p = converter(self.fonte(c), c.numero, e, self._largura_da_figura)
        tabelas = ""
        if comandos := self.comandos(c):
            n = len(p.secoes)
            titulo = f"{c.numero}.{n} Comandos deste capítulo"
            p.secoes.append(Secao(f"s{n}", titulo))
            tabelas = (f"<h2><a name='s{n}'></a>{titulo}</h2>" + self._tabela_de_comandos(comandos, e))
        html = (f"<style>{e.css()}</style><h1><a name='topo'></a>{escape(c.nome)}</h1><p class='sub'>{escape(c.resumo)}</p>"
                f"{p.html}{tabelas}")
        return Pagina(html, p.secoes, p.figuras)

    def _tabela_de_comandos(self, comandos, e: Estilo) -> str:
        grupos: dict[str, list] = {}
        for c in comandos:
            grupos.setdefault(c.caminho.replace(" | ", ": ") or c.rotulo, []).append(c)
        saida = []
        for caminho, lista in grupos.items():
            linhas = [["Comando", "O que faz", "Atalho"]]
            for c in lista:
                texto = dica(c, self.extras)
                obra = ("" if self.registro.implementado(c.id) else
                        f"<br><span style='color:{e.secundario}'>em construção</span>")
                linhas.append([f"<a name='cmd.{c.id}'></a><a href='estructo:cmd/{c.id}'><b>{escape(self.rotulo(c.id))}</b></a>"
                               f"{obra}", escape(texto), escape(self.registro.atalho(c.id))])
            saida.append(f"<h3>{escape(caminho)}</h3>" + tabela(linhas, e, (27, 60, 13)))
        return "".join(saida)

    def pagina_inicial(self, e: Estilo) -> str:
        """A folha de abertura: as partes e os capítulos, com o resumo de cada um."""
        html = [f"<style>{e.css()}</style><h1>Manual do Estructo</h1>"
                "<p class='sub'>Escolha um capítulo, ou digite na busca o que você quer fazer.</p>"]
        for parte, capitulos in PARTES:
            html.append(f"<h2>{escape(parte)}</h2><table width='100%' cellspacing='0' cellpadding='4'>")
            for c in capitulos:
                obra = "" if c.pronto else f" <span style='color:{e.secundario}'>(em redação)</span>"
                html.append(f"<tr><td width='42%'><a href='#cap/{c.chave}'><b>{escape(c.nome)}</b></a>{obra}</td>"
                            f"<td style='color:{e.secundario}'>{escape(c.resumo)}</td></tr>")
            html.append("</table>")
        return "".join(html)

    # ------------------------------------------------------------------ busca
    def indice(self) -> list[tuple[Capitulo, Secao]]:
        if self._indice is None:
            neutro = Estilo(600, *(["#000000"] * 6), *(["9pt"] * 5), links=False)
            self._indice = [(c, s) for c in SUMARIO for s in self.pagina(c, neutro).secoes]
            self._indice += [(c, Secao(f"cmd.{x.id}", self.rotulo(x.id),
                                       [dica(x, self.extras), " ".join((x.caminho, NOMES_INGLES.get(x.id, ""), *x.palavras))]))
                             for c in SUMARIO for x in self.comandos(c) if capitulo_do_comando(x) is c]
        return self._indice

    def buscar(self, texto: str, limite: int = 60) -> list[Achado]:
        """As seções com todas as palavras: primeiro as que têm no título, depois as do texto dos capítulos."""
        palavras = normalizar(texto).split()
        if not palavras:
            return []
        achados = []
        for ordem, (c, s) in enumerate(self.indice()):
            titulo = s.titulo or c.nome
            extra = NOMES_INGLES.get(s.ancora.removeprefix("cmd."), "") if s.titulo else c.resumo
            nt = normalizar(f"{titulo} {extra}")
            if all(p in nt for p in palavras):
                resumo = s.textos[0] if s.ancora.startswith("cmd.") else c.nome if s.titulo else c.resumo
                exato = normalizar(titulo).split() == palavras
                achados.append((-1 if exato else 0, ordem, Achado(c.chave, s.ancora, titulo, _recorte(resumo, palavras))))
                continue
            junto = normalizar(" ".join(s.textos))
            if not all(p in junto for p in palavras):
                continue
            # o parágrafo que tem mais das palavras é o trecho mostrado
            melhor = max(s.textos, key=lambda t: sum(p in normalizar(t) for p in palavras))
            inteiro = all(p in normalizar(melhor) for p in palavras)
            achados.append((1 if inteiro else 2, ordem, Achado(c.chave, s.ancora, titulo, _recorte(melhor, palavras))))
        return [a for _n, _o, a in sorted(achados, key=lambda t: t[:2])[:limite]]


def _recorte(texto: str, palavras: list[str], tamanho: int = 120) -> str:
    if len(texto) <= tamanho:
        return texto
    n = normalizar(texto)
    onde = min((k for k in (n.find(p) for p in palavras) if k >= 0), default=0)
    a = max(0, onde - tamanho // 3)
    if a:
        a = texto.find(" ", a) + 1 or a
    return ("…" if a else "") + texto[a:a + tamanho].rstrip(" .,;:") + ("…" if a + tamanho < len(texto) else "")
