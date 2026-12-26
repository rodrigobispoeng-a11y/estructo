"""Testes afetados por uma mudança (CI mais rápido sem custo, 30/11/2026, pedido do Eng. Rodrigo).

O CI do PR e do lote roda só os arquivos de teste que podem ser afetados pelos arquivos mudados em relação à main;
a suíte completa roda toda noite na main (workflow «testes», escopo «noturna»), então nenhum teste deixa de rodar:
o que a seleção deixar de fora aparece na rodada da noite.

Como escolhe (conservador: na dúvida, roda mais):
- grafo de importações de todo .py do repositório (ast, inclusive import dentro de função); um teste é afetado se
  importa, direta ou indiretamente, um módulo mudado, ou se é ele mesmo o arquivo mudado;
- arquivo que não é .py dentro de um pacote (ícone, JSON, tabela): conta como mudança de todos os .py da pasta mais
  próxima que tem .py; e todo teste cujo texto cita o nome do arquivo também entra;
- teste em subpasta de tests/ (motores trazidos dos apps da família): qualquer mudança na subpasta roda a subpasta;
- documentação (docs/, .md): entram os testes cujo texto cita a pasta ou o arquivo (registros, ROADMAP, dúvidas);
- mudança na configuração dos testes ou do CI (conftest, pytest.ini, requirements, .github, tools/ci) ou em arquivo
  fora de qualquer regra: a suíte inteira.

Pré-teste (11/12/2026, Eng. Rodrigo): com `--profundidade 2`, só os testes a até 2 importações do que mudou (o teste
importa o módulo mudado, ou um módulo que o importa). Sem limite, quase todo PR escolhia ~1.200 de ~1.480 arquivos (os
módulos centrais chegam a tudo por importação indireta), e o pré-teste repetia a suíte que o lote já roda; com 2,
a mediana dos últimos 25 PRs ficou em ~190. O lote continua com a suíte inteira.

Uso: `python tools/ci/afetados.py --base origin/main [--profundidade N] [--saida arquivo]`. Escreve um argumento do pytest por linha
(arquivo de argumentos «@arquivo» do pytest): os testes escolhidos, ou `tests` para a suíte inteira. Só biblioteca
padrão.
"""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PACOTES = ("estructo", "estructo_ui", "tools")
# mudança aqui pode mudar qualquer teste: suíte inteira
TUDO_SE_MUDAR = ("tests/conftest.py", "pytest.ini", ".github/", "tools/ci/")
TUDO_SE_PREFIXO = ("requirements",)
# sem a escolha, entram estes (rápidos, conferem os registros da documentação)
MINIMO = ("tests/test_registros_docs.py",)
# entram em toda escolha (12/12/2026): baratos e citados por nenhum arquivo mudado, derrubavam um lote em cada 3 ou 4
# (nome de obra de cliente em docs/duvidas, cabeçalho do diário fora do formato) sem o pré-teste ver. 15/12/2026: também
# as importações sobrando (ruff F401, ~1 s): roteiro novo em tools/bench não é citado por teste e derrubava o lote
SEMPRE = ("tests/test_sem_nomes_de_obras.py", "tests/test_registros_docs.py", "tests/test_sem_importacoes_sobrando.py")


def com_os_de_sempre(escolha: list[str], raiz: Path = RAIZ) -> list[str]:
    """A escolha com os testes de SEMPRE que existem e ainda não estão nela."""
    return escolha + [m for m in SEMPRE if m not in escolha and (raiz / m).exists()]


def _modulo_de(caminho: Path, raiz: Path) -> str:
    partes = list(caminho.relative_to(raiz).with_suffix("").parts)
    if partes[-1] == "__init__":
        partes = partes[:-1]
    return ".".join(partes)


def arquivos_python(raiz: Path) -> list[Path]:
    ignorar = {".git", ".venv", ".venv-ci", "__pycache__", "node_modules", "build", "dist"}
    return [p for p in raiz.rglob("*.py") if not ignorar.intersection(p.relative_to(raiz).parts)]


def raizes_de_importacao(raiz: Path) -> list[Path]:
    """Pastas de onde um nome importado pode vir: a raiz, tests/ e cada subpasta de tests/ (os testes dos motores da
    família põem a própria pasta no sys.path)."""
    raizes = [raiz, raiz / "tests"]
    t = raiz / "tests"
    if t.is_dir():
        raizes += [p for p in sorted(t.iterdir()) if p.is_dir() and p.name != "__pycache__"]
    return raizes


def importacoes(arquivo: Path, raiz: Path) -> set[str]:
    """Nomes de módulo importados pelo arquivo (absolutos; os relativos resolvidos pelo pacote do arquivo)."""
    try:
        arvore = ast.parse(arquivo.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    pacote = _modulo_de(arquivo, raiz).split(".")
    if arquivo.name != "__init__.py":
        pacote = pacote[:-1]
    nomes: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            nomes.update(a.name for a in no.names)
        elif isinstance(no, ast.ImportFrom):
            if no.level:
                base = pacote[: len(pacote) - (no.level - 1)] if no.level > 1 else pacote
                mod = ".".join([*base, no.module] if no.module else base)
            else:
                mod = no.module or ""
            if mod:
                nomes.add(mod)
                nomes.update(f"{mod}.{a.name}" for a in no.names if a.name != "*")
    return nomes


def mapa_de_modulos(raiz: Path) -> dict[str, Path]:
    """Nome de módulo → arquivo, para cada raiz de importação (o primeiro achado vale, como no sys.path)."""
    mapa: dict[str, Path] = {}
    arquivos = arquivos_python(raiz)
    for r in raizes_de_importacao(raiz):
        for p in arquivos:
            try:
                nome = _modulo_de(p, r)
            except ValueError:
                continue
            if nome and ".." not in nome:
                mapa.setdefault(nome, p)
    return mapa


def _resolver(nome: str, mapa: dict[str, Path]) -> set[Path]:
    """Arquivos de um nome importado: o próprio módulo e os pacotes acima dele (o __init__ roda na importação)."""
    achados: set[Path] = set()
    partes = nome.split(".")
    for i in range(1, len(partes) + 1):
        p = mapa.get(".".join(partes[:i]))
        if p is not None:
            achados.add(p)
    return achados


def grafo_reverso(raiz: Path) -> dict[Path, set[Path]]:
    """Arquivo → arquivos que o importam (diretamente)."""
    mapa = mapa_de_modulos(raiz)
    reverso: dict[Path, set[Path]] = {}
    for arq in arquivos_python(raiz):
        for nome in importacoes(arq, raiz):
            for alvo in _resolver(nome, mapa):
                if alvo != arq:
                    reverso.setdefault(alvo, set()).add(arq)
    return reverso


def _e_teste(p: Path, raiz: Path) -> bool:
    rel = p.relative_to(raiz)
    return rel.parts[0] == "tests" and p.name.startswith("test_") and p.suffix == ".py"


def _testes_que_citam(texto: str, raiz: Path) -> set[Path]:
    achados = set()
    for p in (raiz / "tests").rglob("test_*.py"):
        try:
            if texto in p.read_text(encoding="utf-8", errors="replace"):
                achados.add(p)
        except OSError:
            continue
    return achados


def escolher(mudados: list[str], raiz: Path = RAIZ, profundidade: int | None = None) -> list[str] | None:
    """Testes afetados (caminhos relativos, ordenados) ou None para a suíte inteira. profundidade = no máximo quantas
    importações separam o teste do arquivo mudado (None = sem limite)."""
    raiz = raiz.resolve()
    origem: set[Path] = set()      # .py mudados (ou tomados como mudados)
    testes: set[Path] = set()
    for rel in mudados:
        rel = rel.replace("\\", "/").strip()
        if not rel:
            continue
        if rel.startswith(TUDO_SE_MUDAR) or rel in TUDO_SE_MUDAR or Path(rel).name.startswith(TUDO_SE_PREFIXO):
            return None
        p = raiz / rel
        partes = Path(rel).parts
        if partes[0] == "tests" and len(partes) > 2 and partes[1] != "dados":
            sub = raiz / "tests" / partes[1]          # motor da família: a subpasta inteira
            testes.update(q for q in sub.rglob("test_*.py"))
        if rel.endswith(".py"):
            if partes[0] in PACOTES or partes[0] == "tests" or len(partes) == 1:
                origem.add(p)
                if p.exists() and _e_teste(p, raiz):
                    testes.add(p)
                continue
            return None
        if partes[0] == "docs" or rel.endswith(".md"):
            testes |= _testes_que_citam(Path(rel).name, raiz)
            testes |= _testes_que_citam(f"docs/{partes[1]}" if partes[0] == "docs" and len(partes) > 2 else "docs/",
                                        raiz)
            continue
        if partes[0] in PACOTES or partes[0] == "tests" or partes[0] in ("exemplos", "design"):
            pasta = p.parent
            while pasta != raiz and not any(pasta.glob("*.py")):
                pasta = pasta.parent
            if pasta == raiz:
                return None
            origem.update(pasta.glob("*.py"))
            testes |= _testes_que_citam(Path(rel).name, raiz)
            continue
        return None                                    # arquivo fora de qualquer regra: tudo
    reverso = grafo_reverso(raiz)
    # busca em largura: distância = importações entre o arquivo e o que mudou
    distancia = {p: 0 for p in origem}
    fila = list(origem)
    while fila:
        atual = fila.pop(0)
        if profundidade is not None and distancia[atual] >= profundidade:
            continue
        for quem in reverso.get(atual, ()):
            if quem not in distancia:
                distancia[quem] = distancia[atual] + 1
                fila.append(quem)
    vistos = set(distancia)
    testes |= {p for p in vistos if p.exists() and _e_teste(p, raiz)}
    return sorted(str(p.relative_to(raiz)).replace("\\", "/") for p in testes)


def mudados_desde(base: str, raiz: Path = RAIZ) -> list[str]:
    mb = subprocess.run(["git", "merge-base", base, "HEAD"], cwd=raiz, capture_output=True, text=True, check=True)
    diff = subprocess.run(["git", "diff", "--name-only", mb.stdout.strip(), "HEAD"], cwd=raiz, capture_output=True,
                          text=True, check=True)
    return [l for l in diff.stdout.splitlines() if l.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--saida", default="")
    ap.add_argument("--profundidade", type=int, default=None, help="no máximo N importações do que mudou")
    args = ap.parse_args(argv)
    # 26/12/2026: antes de escolher os testes, o pré-teste recusa o PR que desfaz a main em silêncio (merge -s ours)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sem_reversao
    if sem_reversao.main(["--base", args.base]):
        return 1
    try:
        mudados = mudados_desde(args.base)
    except subprocess.CalledProcessError as e:
        print(f"sem a base {args.base} ({e}); suíte inteira", file=sys.stderr)
        mudados = None
    escolha = None if mudados is None else escolher(mudados, profundidade=args.profundidade)
    if escolha is None:
        linhas = ["tests"]
        print(f"{len(mudados or [])} arquivos mudados: suíte inteira")
    else:
        linhas = com_os_de_sempre(escolha) or [m for m in MINIMO if (RAIZ / m).exists()] or ["tests"]
        print(f"{len(mudados)} arquivos mudados: {len(escolha)} arquivos de teste afetados")
    texto = "\n".join(linhas) + "\n"
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
