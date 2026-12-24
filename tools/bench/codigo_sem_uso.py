"""Funções, classes e constantes de módulo que o programa não alcança: segue, a partir dos pontos de entrada, os nomes
resolvidos pelos apelidos de importação (e não só pelo texto, que confunde nomes iguais de módulos diferentes).

Uso: python tools/bench/codigo_sem_uso.py [prefixo do módulo, ex.: estructo.fundacoes.sapatas] [--testes]
Com `--testes`, o que só os testes usam deixa de aparecer. É lista de CANDIDATOS: não enxerga `getattr` com nome
montado e marca com «?» o nome lido de um objeto desconhecido ou escrito num texto; confira cada um por busca e rode a
suíte antes de apagar.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _modulo(p: Path) -> str:
    q = list(p.relative_to(RAIZ).with_suffix("").parts)
    return ".".join(q[:-1] if q[-1] == "__init__" else q)


def _base(n: ast.ImportFrom, modulo: str, pacote: bool) -> str:
    if not n.level:
        return n.module or ""
    b = modulo.split(".")
    b = b if pacote else b[:-1]
    b = b[:len(b) - (n.level - 1)]
    return ".".join(b + ([n.module] if n.module else []))


def alcance(testes: bool = False):
    """({(módulo, nome): nós} das definições, o conjunto das alcançadas e o das incertas: não alcançadas, mas com o nome
    lido de um objeto que não se sabe qual é (`for m in modulos: m.ACOES`) ou escrito num texto)."""
    arquivos = [p for d in ("estructo", "estructo_ui", "tools") + (("tests",) if testes else ())
                for p in (RAIZ / d).rglob("*.py")] + [RAIZ / "app.py"]
    arvores = {_modulo(p): (p, ast.parse(p.read_text(encoding="utf8"))) for p in arquivos}
    mods, nomes, estrela = {}, {}, {}
    for m, (p, t) in arvores.items():
        mods[m], nomes[m], estrela[m] = {}, {}, []
        for n in ast.walk(t):
            if isinstance(n, ast.ImportFrom):
                b = _base(n, m, p.name == "__init__.py")
                for a in n.names:
                    k = a.asname or a.name
                    if a.name == "*":
                        estrela[m].append(b)
                    elif f"{b}.{a.name}" in arvores:
                        mods[m][k] = f"{b}.{a.name}"
                    elif b in arvores:
                        nomes[m][k] = (b, a.name)
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in arvores:
                        mods[m][a.asname or a.name] = a.name
    # módulo que se troca por outro (`sys.modules[__name__] = x`): quem o importa usa o outro
    troca = {m: mods[m][n.value.id] for m, (_p, t) in arvores.items() for n in t.body
             if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "sys.modules[__name__]"
             and isinstance(n.value, ast.Name) and n.value.id in mods[m]}
    for m in mods:
        mods[m] = {k: troca.get(v, v) for k, v in mods[m].items()}
        nomes[m] = {k: (troca.get(b, b), n) for k, (b, n) in nomes[m].items()}
    defs, locais, topo = {}, {}, []
    incertos = {x.attr for m, (_p, t) in arvores.items() for x in ast.walk(t) if isinstance(x, ast.Attribute)
                and not (isinstance(x.value, ast.Name) and x.value.id in mods[m])}
    for _p, t in arvores.values():                     # nome em texto: a Central registra ("módulo", "função") em `avisos`
        for n in t.body:
            if not (isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "__all__"):
                incertos |= {x.value for x in ast.walk(n) if isinstance(x, ast.Constant) and isinstance(x.value, str)
                             and x.value.isidentifier()}
    for m, (_p, t) in arvores.items():
        loc = locais[m] = {}
        for f in t.body:
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                loc[f.name] = [*loc.get(f.name, ()), f]
            elif isinstance(f, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                for a in (f.targets if isinstance(f, ast.Assign) else [f.target]):
                    for x in ast.walk(a):
                        if isinstance(x, ast.Name):
                            loc[x.id] = [*loc.get(x.id, ()), f]

    todos = {nome for loc in locais.values() for nome in loc}

    def usos(no, m):
        s = set()
        for x in ast.walk(no):
            if isinstance(x, ast.Attribute):
                alvo = (x.value.id if isinstance(x.value, ast.Name) else
                        ast.unparse(x.value) if isinstance(x.value, ast.Attribute) else "")
                if alvo in mods[m]:
                    s.add((mods[m][alvo], x.attr))
            elif isinstance(x, ast.Name):
                if x.id in nomes[m]:
                    s.add(nomes[m][x.id])
                if x.id in locais[m]:
                    s.add((m, x.id))
                s |= {(b, x.id) for b in estrela[m] if x.id in locais.get(b, ())}
            elif isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value in todos:
                s |= {(a, x.value) for a in (*mods[m].values(), m) if x.value in locais.get(a, ())}   # getattr, setattr
            elif isinstance(x, ast.ImportFrom):
                s |= {nomes[m][a.asname or a.name] for a in x.names if (a.asname or a.name) in nomes[m]}
        return s

    for m, (_p, t) in arvores.items():
        for nome, nos in locais[m].items():
            defs[(m, nome)] = nos
        raiz = m.split(".")[0] not in ("estructo", "estructo_ui")
        for f in t.body:
            solto = not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign,
                                       ast.AugAssign, ast.Import, ast.ImportFrom))
            if raiz or solto or getattr(f, "decorator_list", None):
                topo += usos(f, m)
                if getattr(f, "decorator_list", None):
                    topo.append((m, f.name))
    vivos = set()

    def seguir(fila):
        while fila:
            u = fila.pop()
            if u in vivos:
                continue
            vivos.add(u)
            if u in defs:
                fila += [v for f in defs[u] for v in usos(f, u[0])]
            elif u[0] in nomes and u[1] in nomes[u[0]]:            # reexportado
                fila.append(nomes[u[0]][u[1]])
            elif u[0] in estrela:
                fila += [(b, u[1]) for b in estrela[u[0]]]

    seguir(topo)
    talvez = {u for u in defs if u not in vivos and u[1] in incertos}
    seguir([v for u in talvez for f in defs[u] for v in usos(f, u[0])])   # o que um incerto usa não é morto certo
    return defs, vivos, talvez - vivos


def main(argv: list[str]) -> int:
    prefixo = next((a for a in argv if not a.startswith("-")), "")
    defs, vivos, incertas = alcance("--testes" in argv)
    por_modulo, total = {}, 0
    for (m, nome), nos in defs.items():
        if (m, nome) in vivos or nome.startswith("__") or m.split(".")[0] not in ("estructo", "estructo_ui"):
            continue
        if m.startswith(prefixo):
            linhas = sum(f.end_lineno - f.lineno + 1 for f in nos)
            por_modulo.setdefault(m, []).append((nome + "?" * ((m, nome) in incertas), linhas))
    for m, itens in sorted(por_modulo.items()):
        n = sum(k for _nome, k in itens)
        total += n
        print(f"{m}: {n} linhas: {' '.join(nome for nome, _k in itens)}")
    print(f"total: {total} linhas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
