"""Confere as importações e as chamadas do código contra os módulos de verdade (revisão do código, 24/12/2026).

Para cada função dos pacotes, resolve os nomes que não são locais e acusa: importação dentro de função que não existe,
`modulo.atributo` que não existe e chamada com argumentos que a assinatura não aceita. São erros que o ruff não vê e que
só aparecem quando alguém usa o comando (o botão «Corte da piscina» caía assim). Não vê métodos de objetos.

Uso: `python tools/conferir_chamadas.py [pasta ...]` (padrão: estructo e estructo_ui). Sai com 1 se achar algo.
"""
from __future__ import annotations

import ast
import builtins
import importlib
import inspect
import os
import sys
import types
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTAS = ("estructo", "estructo_ui")
FORA = {"__main__.py"}                       # rodam ao importar
# só existem no Windows, no programa empacotado ou com a placa de vídeo
SISTEMA = {"sys", "ctypes", "mitsuba", "winreg", "threadpoolctl"}
_NADA = object()


def _importados(no, modulo, onde: str, achados: list[str]) -> dict:
    """{nome: objeto} de um `import` dentro de função; o que não importa vai para `achados`."""
    saida = {}
    nomes = [a.name for a in no.names] if isinstance(no, ast.Import) else [no.module or ""]
    if not getattr(no, "level", 0) and any(n.split(".")[0] in SISTEMA for n in nomes):
        return saida
    if isinstance(no, ast.Import):
        for a in no.names:
            try:
                m = importlib.import_module(a.name)
            except ImportError as erro:
                achados.append(f"{onde}:{no.lineno} importação {a.name}: {erro}")
                continue
            saida[a.asname or a.name.split(".")[0]] = m if a.asname else sys.modules[a.name.split(".")[0]]
        return saida
    base = "." * no.level + (no.module or "")
    try:
        m = importlib.import_module(base, modulo.__package__)
    except ImportError as erro:
        achados.append(f"{onde}:{no.lineno} importação {base}: {erro}")
        return saida
    for a in no.names:
        if a.name == "*":
            continue
        try:
            saida[a.asname or a.name] = getattr(m, a.name) if hasattr(m, a.name) else \
                importlib.import_module(f"{m.__name__}.{a.name}")
        except ImportError as erro:
            achados.append(f"{onde}:{no.lineno} de {base} importar {a.name}: {erro}")
    return saida


def _locais(funcao) -> set[str]:
    nomes = set()
    for n in ast.walk(funcao):
        if isinstance(n, ast.arg):
            nomes.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            nomes.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n is not funcao:
            nomes.add(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            nomes.add(n.name)
    return nomes


def _conferir_funcao(funcao, globais: dict, modulo, onde: str, achados: list[str]) -> int:
    locais, ambiente, chamadas = _locais(funcao), dict(globais), 0
    for n in ast.walk(funcao):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            ambiente.update({k: v for k, v in _importados(n, modulo, onde, achados).items() if k not in locais})

    def objeto(e):
        if isinstance(e, ast.Name):
            return _NADA if e.id in locais else ambiente.get(e.id, _NADA)
        if isinstance(e, ast.Attribute):
            dono = objeto(e.value)
            if isinstance(dono, (types.ModuleType, type)):
                return getattr(dono, e.attr, _NADA)
        return _NADA

    for n in ast.walk(funcao):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
            dono = objeto(n.value)
            if isinstance(dono, types.ModuleType) and not hasattr(dono, n.attr) and \
                    dono.__name__.split(".")[0] not in SISTEMA:
                achados.append(f"{onde}:{n.lineno} {ast.unparse(n)} não existe")
        elif isinstance(n, ast.Call):
            f = objeto(n.func)
            if f is _NADA or not callable(f) or not str(getattr(f, "__module__", "") or "").startswith("estructo") or \
                    any(isinstance(a, ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords):
                continue
            try:
                assinatura = inspect.signature(f)
            except (TypeError, ValueError):
                continue
            chamadas += 1
            try:
                assinatura.bind(*n.args, **{k.arg: None for k in n.keywords})
            except TypeError as erro:
                achados.append(f"{onde}:{n.lineno} {ast.unparse(n.func)}(...): {erro}")
    return chamadas


def _funcoes_de_fora(no):
    """As funções que não estão dentro de outra (as de dentro são conferidas com a de fora)."""
    for f in ast.iter_child_nodes(no):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield f
        else:
            yield from _funcoes_de_fora(f)


def conferir(pastas=PASTAS) -> tuple[int, list[str]]:
    """(chamadas conferidas, achados «arquivo:linha o quê»)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    achados, chamadas = [], 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for pasta in pastas:
            for p in sorted((RAIZ / pasta).rglob("*.py")):
                if p.name in FORA:
                    continue
                onde = p.relative_to(RAIZ).as_posix()
                nome = ".".join(p.relative_to(RAIZ).with_suffix("").parts).removesuffix(".__init__")
                try:
                    modulo = importlib.import_module(nome)
                except ImportError as erro:
                    achados.append(f"{onde}: {erro}")
                    continue
                globais = {**vars(builtins), **vars(modulo)}
                for f in _funcoes_de_fora(ast.parse(p.read_text(encoding="utf-8"))):
                    chamadas += _conferir_funcao(f, globais, modulo, onde, achados)
    return chamadas, achados


if __name__ == "__main__":
    total, erros = conferir(sys.argv[1:] or PASTAS)
    print("\n".join(erros))
    print(f"{total} chamadas conferidas, {len(erros)} erro(s)")
    sys.exit(1 if erros else 0)
