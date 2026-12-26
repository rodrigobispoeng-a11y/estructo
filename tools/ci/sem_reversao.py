"""PR que desfaz a main em silêncio (26/12/2026, fila de lotes).

Uma receita de juntar a main numa pilha (`git merge -s ours <squash da main>` antes de juntar os PRs que entraram
antes dele) deixava a árvore do PR sem o que três PRs já mesclados tinham posto na main (#2585, #2478 e #2568): o
merge registra a main como juntada, o diff do PR contra a main mostra as linhas da main como apagadas e o lote as
apagaria ao mesclar.

A conferência: com a main juntada no HEAD (o pré-teste faz isso), todo arquivo em que o HEAD difere da main tem que ter
sido mexido por um commit do próprio PR (os commits que não são de merge e não estão na main). Arquivo diferente que
só um merge mudou é a main desfeita. Não pega a main desfeita num arquivo que o PR também mexe (o conflito resolvido
à mão); esse caso fica com a revisão.

Uso: `python tools/ci/sem_reversao.py [--base origin/main]`. Sai com 1 e lista os arquivos se achar algum. Só
biblioteca padrão.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _git(raiz: Path, *args: str) -> list[str]:
    r = subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True, check=True)
    return [l for l in r.stdout.splitlines() if l.strip()]


def desfeitos(base: str = "origin/main", head: str = "HEAD", raiz: Path = RAIZ) -> list[str]:
    """Arquivos em que `head` difere de `base` sem que nenhum commit próprio (não merge, fora da base) os tenha mexido."""
    diferentes = _git(raiz, "diff", "--name-only", "--no-renames", base, head)
    if not diferentes:
        return []
    proprios = set(_git(raiz, "log", "--no-merges", "--no-renames", "--format=", "--name-only", f"{base}..{head}"))
    return sorted(set(diferentes) - proprios)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main")
    args = ap.parse_args(argv)
    try:
        achados = desfeitos(args.base)
    except subprocess.CalledProcessError as e:
        print(f"sem a base {args.base} ({e}); conferência pulada", file=sys.stderr)
        return 0
    if not achados:
        print("nenhum arquivo da main desfeito")
        return 0
    print(f"::error::o PR desfaz a main em {len(achados)} arquivo(s) que nenhum commit dele mexe (merge com "
          f"-s ours ou resolução que ficou com o lado do PR). Junte a main de novo, normalmente:")
    for a in achados:
        print(f"  {a}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
