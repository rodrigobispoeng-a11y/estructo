"""C1 (revisão do código, 10/12/2026): o roadmap em um arquivo por frente (`docs/roadmap/NN-<código>.md`) e o
`docs/ROADMAP.md` como índice gerado.

`docs/ROADMAP.md` entrava em mais da metade dos commits (286 de 557 em 14 dias), quase sempre no mesmo trecho: era a
maior causa de «fila-conflito». O diário já foi resolvido assim em novembro (`docs/progresso/`, um arquivo por
entrada). Agora cada frente mexe só no seu arquivo; o índice muda só quando nasce uma frente nova.

Uso:
    python tools/roadmap.py --gerar      regrava docs/ROADMAP.md a partir dos arquivos de docs/roadmap/
    python tools/roadmap.py --proximo    mostra o primeiro item `[ ]` (a ordem é a dos números dos arquivos)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "docs" / "roadmap"
INDICE = RAIZ / "docs" / "ROADMAP.md"
NOME = re.compile(r"^(\d{2})-([a-z]+)\.md$")
ITEM_ABERTO = re.compile(r"^\s*- \[ \]")

CABECALHO = """# Roadmap do Estructo

Fila de trabalho dos agentes. **Um arquivo por frente** em `docs/roadmap/` (C1 da revisão do código, 10/12/2026); este
índice é GERADO por `python tools/roadmap.py --gerar` e não se edita à mão.

Regra: pegar o **primeiro** `[ ]` na ordem dos arquivos abaixo (`python tools/roadmap.py --proximo` mostra qual), fazer
só ele, marcar `[x]` no arquivo da frente com teste verde e registrar em `docs/progresso/`. Itens grandes podem ser
quebrados no próprio arquivo antes de começar. Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO:` e só são marcados
`[x]` depois da resposta do Eng. Rodrigo, registrada no diário. Frente nova: arquivo novo `NN-<código>.md` com o
próximo número, começando por `## <título>`, e depois `python tools/roadmap.py --gerar`.

Ordem escolhida pelo Eng. Rodrigo em 05/11/2026: **interface primeiro** (janelas, botões, layout,
janelas de entrada de dados e configurações); inventário, protocolo TQS e análise depois.
Enquanto não houver cálculo, nenhuma tela mostra resultado de engenharia: só entrada de dados.
Referência: `docs/PLANEJAMENTO.md` seções 3 (Conceito A), 4.2 (cadastro), 7.2 (critérios) e 16.

| Ordem | Arquivo | Frente |
|---|---|---|
"""


def arquivos(pasta: Path = PASTA) -> list[Path]:
    """Os arquivos das frentes, na ordem do número; levanta ValueError se um nome fugir do padrão ou repetir número."""
    saida, numeros = [], set()
    for p in sorted(pasta.glob("*.md")):
        if p.name == "README.md":
            continue
        m = NOME.match(p.name)
        if m is None:
            raise ValueError(f"nome fora do padrão NN-<código>.md: {p.name}")
        if m.group(1) in numeros:
            raise ValueError(f"número repetido: {p.name}")
        numeros.add(m.group(1))
        saida.append(p)
    return saida


def titulo(p: Path) -> str:
    primeira = p.read_text(encoding="utf-8").split("\n", 1)[0]
    if not primeira.startswith("## "):
        raise ValueError(f"{p.name} não começa com «## <título>»")
    return primeira[3:].strip()


def indice(pasta: Path = PASTA) -> str:
    linhas = [f"| {NOME.match(p.name).group(1)} | [{p.name}](roadmap/{p.name}) | {titulo(p).replace('|', '/')} |"
              for p in arquivos(pasta)]
    return CABECALHO + "\n".join(linhas) + "\n"


def proximo(pasta: Path = PASTA) -> tuple[str, str] | None:
    """(arquivo, linha) do primeiro item `[ ]`, ou None se tudo estiver feito."""
    for p in arquivos(pasta):
        for linha in p.read_text(encoding="utf-8").splitlines():
            if ITEM_ABERTO.match(linha):
                return p.name, linha.strip()
    return None


def main(argv: list[str]) -> int:
    if "--gerar" in argv:
        INDICE.write_text(indice(), encoding="utf-8", newline="\n")
        print(f"{INDICE.relative_to(RAIZ)} regravado ({len(arquivos())} frentes)")
        return 0
    if "--proximo" in argv:
        p = proximo()
        print("ROADMAP CONCLUÍDO" if p is None else f"{p[0]}: {p[1]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
