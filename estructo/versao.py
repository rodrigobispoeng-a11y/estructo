"""Número de versão do programa (pedido do Eng. Rodrigo, 14/11/2026: "um versionamento do aplicativo, a cada
atualização"). Sem Qt.

Esquema: `SERIE.N`, com a série da versão de entrega do PLANEJAMENTO (R0 = "0.1") e N = quantidade de commits da
história até o commit aberto. Cada PR entra na main por squash (um commit por PR), então cada atualização publicada
soma 1 ao N, sem ninguém editar número à mão e sem o CI precisar gravar nada no repositório. O atalho
(`iniciar.ps1`) roda a partir do clone do git, por isso o número é lido do git na abertura (uma vez, em cache).

Fora da main (ramo de trabalho de uma frente, ainda não mesclado) a versão leva o sufixo `+<commit>`, para nunca
parecer uma versão publicada. Clone raso (o CI usa profundidade 1) e pasta sem git não têm contagem: N fica "?".

As novidades (o changelog) saem da mesma história: o título de cada commit da main é o título do PR, com o número
"(#416)" no fim.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

SERIE = "0.1"                     # R0 (PLANEJAMENTO, versões R0–R5): muda à mão a cada versão de entrega
RAIZ = Path(__file__).resolve().parents[1]
_RE_PR = re.compile(r"\s*\(#(\d+)\)\s*$")
_RE_VERSAO = re.compile(r"^(\d+)\.(\d+)\.(\d+)")


@dataclass(frozen=True)
class Versao:
    numero: str          # "0.1.421", "0.1.421+1a2b3c4" fora da main, "0.1.?" sem contagem
    commit: str = ""     # hash curto
    data: str = ""       # data do commit, ISO 8601
    publicada: bool = False   # o commit já está na main do servidor

    @property
    def data_curta(self) -> str:
        try:
            return datetime.fromisoformat(self.data).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return ""

    def __str__(self) -> str:
        return self.numero


@dataclass(frozen=True)
class Novidade:
    commit: str
    data: str            # ISO 8601
    titulo: str          # sem o "(#NNN)"
    pr: int | None

    @property
    def data_curta(self) -> str:
        try:
            return datetime.fromisoformat(self.data).strftime("%d/%m/%Y")
        except ValueError:
            return ""


def _git(*args: str, raiz: Path) -> str | None:
    """Saída do git, ou None se o git não existir, a pasta não for um clone ou o comando falhar. No Windows o
    processo não abre janela de console (o app abre pelo pythonw)."""
    try:
        r = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True, encoding="utf-8", check=False,
                           errors="replace", timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


ARQ_EMPACOTADA = "versao_empacotada.json"   # gravado pelo instalador/construir.ps1 (G15.1), ao lado deste módulo


def ler_versao_empacotada(pasta: Path) -> Versao | None:
    """Versão gravada no build do instalador (G15.1): a cópia instalada não tem git, então o `construir.ps1` lê o
    git da main no momento do build e grava `versao_empacotada.json`. None quando o arquivo não existe ou é inválido
    (aí vale a leitura do git, como no clone)."""
    import json
    try:
        d = json.loads((pasta / ARQ_EMPACOTADA).read_text(encoding="utf-8"))
        return Versao(str(d["numero"]), str(d.get("commit", "")), str(d.get("data", "")), bool(d.get("publicada", True)))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def gravar_versao_empacotada(pasta: Path, v: Versao) -> Path:
    """Grava a versão do build (chamado pelo `instalador/construir.ps1` via `python -m estructo.versao --gravar`)."""
    import json
    arq = pasta / ARQ_EMPACOTADA
    arq.write_text(json.dumps({"numero": v.numero, "commit": v.commit, "data": v.data, "publicada": v.publicada},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return arq


def ler_versao(raiz: Path = RAIZ) -> Versao:
    """Versão do código em `raiz`: a do build do instalador, se houver; senão, lida do git."""
    empacotada = ler_versao_empacotada(raiz / "estructo")
    if empacotada is not None:
        return empacotada
    linha = _git("log", "-1", "--format=%h %cI", raiz=raiz)
    if not linha:
        return Versao(f"{SERIE}.?")
    commit, data = linha.split(" ", 1)
    raso = _git("rev-parse", "--is-shallow-repository", raiz=raiz) == "true"
    contagem = None if raso else _git("rev-list", "--count", "HEAD", raiz=raiz)
    n = contagem if contagem and contagem.isdigit() else "?"
    # publicada = o commit aberto está na main do servidor (origin/main) ou na main local
    publicada = any(_git("merge-base", "--is-ancestor", "HEAD", ref, raiz=raiz) is not None
                    for ref in ("origin/main", "main"))
    numero = f"{SERIE}.{n}" if publicada else f"{SERIE}.{n}+{commit}"
    return Versao(numero, commit, data, publicada)


@lru_cache(maxsize=1)
def atual() -> Versao:
    """Versão deste programa (em cache: o código não muda com o programa aberto)."""
    return ler_versao()


def chave(numero: str) -> tuple[int, int, int] | None:
    """(série maior, série menor, N) para comparar versões; None quando o N é desconhecido ("0.1.?")."""
    m = _RE_VERSAO.match(numero or "")
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def mais_nova(numero: str, referencia: str) -> bool:
    """`numero` é de uma versão posterior à `referencia` (False se alguma das duas não tem contagem)."""
    a, b = chave(numero), chave(referencia)
    return a is not None and b is not None and a > b


def novidades(limite: int = 60, desde: str | None = None, raiz: Path = RAIZ) -> list[Novidade]:
    """As últimas atualizações (um commit por PR na main), da mais nova para a mais antiga. Com `desde` (um número
    de versão), só as posteriores a ela."""
    if desde is not None:
        atual_k, desde_k = chave(ler_versao(raiz).numero), chave(desde)
        if atual_k is None or desde_k is None or atual_k[:2] != desde_k[:2]:
            return []
        limite = min(limite, max(0, atual_k[2] - desde_k[2]))
        if limite == 0:
            return []
    saida = _git("log", f"-{int(limite)}", "--first-parent", "--format=%h%x1f%cI%x1f%s", raiz=raiz)
    itens = []
    for linha in (saida or "").splitlines():
        partes = linha.split("\x1f")
        if len(partes) != 3:
            continue
        commit, data, titulo = partes
        m = _RE_PR.search(titulo)
        itens.append(Novidade(commit, data, _RE_PR.sub("", titulo) if m else titulo, int(m[1]) if m else None))
    return itens


def novidades_markdown(itens: list[Novidade]) -> str:
    """Lista de novidades em Markdown, agrupada por dia (usada pelo `tools/novidades.py`)."""
    linhas: list[str] = []
    dia = None
    for n in itens:
        if n.data_curta != dia:
            dia = n.data_curta
            linhas += ["", f"## {dia}", ""]
        linhas.append(f"- {n.titulo}" + (f" (#{n.pr})" if n.pr else ""))
    return "\n".join(linhas).strip() + "\n"


if __name__ == "__main__":   # `python -m estructo.versao --gravar` (instalador/construir.ps1)
    import sys
    if "--gravar" in sys.argv:
        print(gravar_versao_empacotada(RAIZ / "estructo", ler_versao(RAIZ)))
    else:
        print(atual())
