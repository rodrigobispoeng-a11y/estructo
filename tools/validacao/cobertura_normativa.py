"""Relatório de cobertura normativa: itens de norma citados no código × fichas da matriz normativa × testes de fronteira.

Camadas C1 e C9 do plano de validação independente (`docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md`, C1 e seção 6;
item VI.1). Lacuna = item citado no código sem ficha, ou ficha sem teste de fronteira.

Três fontes, todas lidas como texto (nada é importado nem executado):
1. **Citações no código** (`estructo/`, o pacote de domínio e cálculo): «NBR 6118:2023, 17.3.5.2», «NBR 8681 5.1.3 e
   5.1.5», «NBR 6118, item 14.6.2.2», «NBR 6118:2023, 11.8.2.4 e tabela 11.2». Uma citação sem número de item («NBR
   6122:2022 (fundações)») é contada à parte, como citação genérica.
2. **Fichas** em `docs/validacao/matriz-normativa/<NBR-nnnn>.md`: um título de nível 2 por item, começando pelo
   número: «## 11.3.3.4.3 — M1d,mín». Formato no README da pasta. A ficha cita o item e escreve a fórmula; nunca
   reproduz o texto da norma (CLAUDE.md).
3. **Testes** em `tests/`: o marcador `@pytest.mark.norma("NBR 6118", "11.3.3.4.3", fronteira=True)` (lido pela
   árvore sintática, também em `pytestmark`). `fronteira=True` = um pouco abaixo, no limite e um pouco acima (C1).

Uso: `python -m tools.validacao.cobertura_normativa [--saida docs/validacao/relatorios/cobertura-normativa.md]`.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_FICHAS = Path("docs/validacao/matriz-normativa")
SAIDA_PADRAO = Path("docs/validacao/relatorios/cobertura-normativa.md")

_NBR = re.compile(r"NBR\s?(\d{4,5})(?:\s*:\s*(\d{4}))?")
_ITEM = r"(?:tabela\s+|anexo\s+)?\d{1,2}(?:\.\d{1,3})+"
# depois da norma: separador, «item(ns)»/«seção», e a lista de itens ligados por vírgula, «e» ou «a»
_LISTA = re.compile(
    r"^\s*,?\s*(?:(?:itens|item|seções|seção|subseção)\s+)?"
    r"(" + _ITEM + r"(?:\s*(?:,|\be\b|\ba\b)\s*" + _ITEM + r")*)", re.IGNORECASE)
_UM_ITEM = re.compile(_ITEM, re.IGNORECASE)
_TITULO_FICHA = re.compile(r"^##\s+((?:tabela\s+|anexo\s+)?\d{1,2}(?:\.\d{1,3})*)\b", re.IGNORECASE)


def normalizar_item(item: str) -> str:
    """«Tabela 11.2» → «tabela 11.2»; espaços simples. Sem mudar a numeração."""
    return re.sub(r"\s+", " ", item.strip()).lower()


def normalizar_norma(norma: str) -> str:
    """«NBR 6118», «NBR6118:2023», «6118» → «NBR 6118» (a edição fica à parte)."""
    m = re.search(r"(\d{4,5})", norma)
    if not m:
        raise ValueError(f"norma sem número: {norma!r}")
    return f"NBR {m.group(1)}"


@dataclass
class Citacao:
    norma: str
    item: str
    edicao: str | None
    arquivo: str
    linha: int


@dataclass
class Ficha:
    norma: str
    item: str
    arquivo: str


@dataclass
class TesteNorma:
    norma: str
    item: str
    fronteira: bool
    teste: str


@dataclass
class Relatorio:
    citacoes: list[Citacao] = field(default_factory=list)
    genericas: list[Citacao] = field(default_factory=list)
    fichas: list[Ficha] = field(default_factory=list)
    testes: list[TesteNorma] = field(default_factory=list)

    # ------------------------------------------------------------------ agregados
    def itens_citados(self) -> dict[tuple[str, str], list[Citacao]]:
        d: dict[tuple[str, str], list[Citacao]] = defaultdict(list)
        for c in self.citacoes:
            d[(c.norma, c.item)].append(c)
        return dict(sorted(d.items(), key=lambda kv: _ordem_chave(kv[0])))

    def chaves_fichas(self) -> set[tuple[str, str]]:
        return {(f.norma, f.item) for f in self.fichas}

    def chaves_fronteira(self) -> set[tuple[str, str]]:
        return {(t.norma, t.item) for t in self.testes if t.fronteira}

    def lacunas_sem_ficha(self) -> list[tuple[str, str]]:
        fichas = self.chaves_fichas()
        return [k for k in self.itens_citados() if k not in fichas]

    def lacunas_sem_fronteira(self) -> list[tuple[str, str]]:
        fr = self.chaves_fronteira()
        return sorted({(f.norma, f.item) for f in self.fichas if (f.norma, f.item) not in fr},
                      key=_ordem_chave)

    def fichas_sem_citacao(self) -> list[tuple[str, str]]:
        citados = self.itens_citados()
        return sorted({k for k in self.chaves_fichas() if k not in citados},
                      key=_ordem_chave)

    def resumo_por_norma(self) -> list[dict]:
        citados = self.itens_citados()
        fichas, fr = self.chaves_fichas(), self.chaves_fronteira()
        normas = sorted({k[0] for k in citados} | {k[0] for k in fichas} | {c.norma for c in self.genericas}, key=lambda n: int(n.split()[1]))
        saida = []
        for n in normas:
            itens = [k for k in citados if k[0] == n]
            saida.append({
                "norma": n,
                "citacoes": sum(len(citados[k]) for k in itens),
                "genericas": sum(1 for c in self.genericas if c.norma == n),
                "itens": len(itens),
                "com_ficha": sum(1 for k in itens if k in fichas),
                "com_fronteira": sum(1 for k in itens if k in fichas and k in fr),
            })
        return saida


def _ordem_chave(chave: tuple[str, str]) -> tuple:
    return (int(chave[0].split()[1]), _ordem_item(chave[1]))


def _ordem_item(item: str) -> tuple:
    prefixo = 0 if item[0].isdigit() else 1
    nums = tuple(int(x) for x in re.findall(r"\d+", item))
    return (prefixo, nums)


# ---------------------------------------------------------------------------------------------- leitura
def citacoes_no_texto(texto: str, arquivo: str = "") -> tuple[list[Citacao], list[Citacao]]:
    """(citações com item, citações genéricas) de um texto. Ver o cabeçalho do módulo."""
    com_item, genericas = [], []
    for nlin, linha in enumerate(texto.splitlines(), 1):
        for m in _NBR.finditer(linha):
            norma, edicao = f"NBR {m.group(1)}", m.group(2)
            lista = _LISTA.match(linha[m.end():])
            if not lista:
                genericas.append(Citacao(norma, "", edicao, arquivo, nlin))
                continue
            for it in _UM_ITEM.findall(lista.group(1)):
                com_item.append(Citacao(norma, normalizar_item(it), edicao, arquivo, nlin))
    return com_item, genericas


def ler_codigo(raiz: Path, pastas=("estructo",)) -> tuple[list[Citacao], list[Citacao]]:
    com_item, genericas = [], []
    for pasta in pastas:
        for arq in sorted((raiz / pasta).rglob("*.py")):
            rel = arq.relative_to(raiz).as_posix()
            a, b = citacoes_no_texto(arq.read_text(encoding="utf-8"), rel)
            com_item += a
            genericas += b
    return com_item, genericas


def fichas_no_texto(texto: str, norma: str, arquivo: str = "") -> list[Ficha]:
    return [Ficha(norma, normalizar_item(m.group(1)), arquivo)
            for m in (_TITULO_FICHA.match(l) for l in texto.splitlines()) if m]


def ler_fichas(raiz: Path) -> list[Ficha]:
    """Fichas de `docs/validacao/matriz-normativa/NBR-<n>.md` (o README e outros nomes são ignorados)."""
    saida = []
    pasta = raiz / PASTA_FICHAS
    if not pasta.is_dir():
        return saida
    for arq in sorted(pasta.glob("NBR-*.md")):
        norma = normalizar_norma(arq.stem)
        saida += fichas_no_texto(arq.read_text(encoding="utf-8"), norma, arq.relative_to(raiz).as_posix())
    return saida


def _e_marcador_norma(no: ast.AST) -> bool:
    """`pytest.mark.norma(...)` ou `mark.norma(...)`."""
    return (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and no.func.attr == "norma"
            and isinstance(no.func.value, ast.Attribute) and no.func.value.attr == "mark")


def _marcador(no: ast.Call) -> tuple[str, str, bool] | None:
    args = [a.value for a in no.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
    kw = {k.arg: k.value for k in no.keywords}
    norma = args[0] if args else (kw["norma"].value if isinstance(kw.get("norma"), ast.Constant) else None)
    item = args[1] if len(args) > 1 else (kw["item"].value if isinstance(kw.get("item"), ast.Constant) else None)
    if not norma or not item:
        return None
    fr = kw.get("fronteira")
    return normalizar_norma(norma), normalizar_item(item), bool(isinstance(fr, ast.Constant) and fr.value is True)


def testes_no_texto(texto: str, arquivo: str = "") -> list[TesteNorma]:
    arvore = ast.parse(texto)
    saida = []
    do_modulo = []
    for no in arvore.body:      # pytestmark = pytest.mark.norma(...) ou [ ... ] vale para o arquivo todo
        if isinstance(no, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in no.targets):
            do_modulo += [m for m in ast.walk(no.value) if _e_marcador_norma(m)]
    for m in do_modulo:
        r = _marcador(m)
        if r:
            saida.append(TesteNorma(*r, f"{arquivo}"))

    def visitar(corpo, prefixo):
        for no in corpo:
            if isinstance(no, ast.ClassDef):
                visitar(no.body, f"{prefixo}{no.name}::")
            elif isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name.startswith("test"):
                for dec in no.decorator_list:
                    if _e_marcador_norma(dec):
                        r = _marcador(dec)
                        if r:
                            saida.append(TesteNorma(*r, f"{arquivo}::{prefixo}{no.name}"))
    visitar(arvore.body, "")
    return saida


def ler_testes(raiz: Path) -> list[TesteNorma]:
    saida = []
    for arq in sorted((raiz / "tests").rglob("test_*.py")):
        texto = arq.read_text(encoding="utf-8")
        if "norma(" not in texto:
            continue
        saida += testes_no_texto(texto, arq.relative_to(raiz).as_posix())
    return saida


def montar(raiz: Path = RAIZ) -> Relatorio:
    com_item, genericas = ler_codigo(raiz)
    return Relatorio(com_item, genericas, ler_fichas(raiz), ler_testes(raiz))


# ---------------------------------------------------------------------------------------------- saída
def markdown(rel: Relatorio, data: str = "") -> str:
    """Relatório em Markdown. Determinístico (ordem fixa): o arquivo versionado só muda quando a cobertura muda."""
    l = ["# Cobertura normativa", "",
         ("Gerado por `python -m tools.validacao.cobertura_normativa` (item VI.1; plano de validação independente, "
          "camada C1 e seção 6)." + (f" Data: {data}." if data else "")), "",
         ("Lacuna = item citado no código sem ficha na matriz normativa, ou ficha sem teste de fronteira. A citação "
          "genérica (norma sem número de item) não entra nas lacunas, mas é contada. Limite conhecido: item citado "
          "sem o nome da norma na mesma linha (por exemplo «(17.4.2.2)» ou o campo `item` dos critérios) não é "
          "contado; ao criar a ficha, citar a norma junto do item no código."), "",
         "## Resumo por norma", "",
         "| Norma | Citações com item | Citações genéricas | Itens distintos | Com ficha | Com ficha e fronteira |",
         "|---|---:|---:|---:|---:|---:|"]
    tot = defaultdict(int)
    for r in rel.resumo_por_norma():
        l.append(f"| {r['norma']} | {r['citacoes']} | {r['genericas']} | {r['itens']} | {r['com_ficha']} | "
                 f"{r['com_fronteira']} |")
        for k in ("citacoes", "genericas", "itens", "com_ficha", "com_fronteira"):
            tot[k] += r[k]
    l.append(f"| **Total** | {tot['citacoes']} | {tot['genericas']} | {tot['itens']} | {tot['com_ficha']} | "
             f"{tot['com_fronteira']} |")
    fichas, fr = rel.chaves_fichas(), rel.chaves_fronteira()
    l += ["", "## Itens citados no código", "",
          "| Norma | Item | Edições citadas | Citações | Ficha | Fronteira | Onde (primeiros arquivos) |",
          "|---|---|---|---:|:-:|:-:|---|"]
    for (n, it), cs in rel.itens_citados().items():
        ed = ", ".join(sorted({c.edicao for c in cs if c.edicao})) or "—"
        arqs = sorted({c.arquivo for c in cs})
        onde = ", ".join(f"`{a}`" for a in arqs[:3]) + (f" e mais {len(arqs) - 3}" if len(arqs) > 3 else "")
        l.append(f"| {n} | {it} | {ed} | {len(cs)} | {'✓' if (n, it) in fichas else '—'} | "
                 f"{'✓' if (n, it) in fr else '—'} | {onde} |")
    l += ["", "## Fichas sem teste de fronteira", ""]
    sem = rel.lacunas_sem_fronteira()
    l += [f"- {n}, {it}" for n, it in sem] or ["Nenhuma."]
    l += ["", "## Fichas de itens que o código não cita", "",
          "Pode ser item verificado só nos testes ou citação escrita fora do padrão no código; conferir.", ""]
    orf = rel.fichas_sem_citacao()
    l += [f"- {n}, {it}" for n, it in orf] or ["Nenhuma."]
    return "\n".join(l) + "\n"


def main(argv=None) -> int:
    # o console do runner no Windows é cp1252: a seta do resumo derrubava o passo depois de gravar o relatório (D-2750)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(SAIDA_PADRAO), help="arquivo Markdown (relativo à raiz do repositório)")
    ap.add_argument("--data", default="", help="data impressa no cabeçalho (opcional; vazio = sem data)")
    a = ap.parse_args(argv)
    rel = montar(RAIZ)
    destino = RAIZ / a.saida
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(markdown(rel, a.data), encoding="utf-8")
    tot = sum(r["itens"] for r in rel.resumo_por_norma())
    print(f"{tot} itens citados; {len(rel.lacunas_sem_ficha())} sem ficha; "
          f"{len(rel.lacunas_sem_fronteira())} fichas sem fronteira → {a.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
