"""T.6: conferência das posições importadas do TQS contra a tabela de ferros do próprio TQS. Sem Qt.

O TQS grava, ao lado de cada prancha de armação, a listagem da tabela de ferros ``<prancha>_TB.LST`` (e a da última
prancha em ``TABFER.LST``), em texto: um título por elemento (``S1``, ``V201``, ``02-TERREO - ARMADURA POSITIVA``) e
uma linha por posição com o aço, o número, a bitola (mm), a quantidade e os comprimentos unitário e total (cm).
Formato conferido nas pranchas de fundações, vigas e lajes do edifício Guilherme-Anna (V22).

A conferência compara, posição a posição, o detalhe do Estructo com a armadura importada (`relacao_ferros.posicoes`,
o que vai para a tabela da prancha do Estructo) com a linha do TQS: aço, bitola, quantidade e comprimento unitário
(tolerância de 1 cm, o arredondamento das duas tabelas). Posição que falta de um lado também é divergência.

O TQS chama o CA-60 de «60B» e o Estructo de «60A» (D-791): a comparação traduz o nome antes. Formato aceito: aço
dois algarismos e uma letra («50A»), bitola com ponto, comprimentos inteiros; título de elemento só com algarismos não é lido. Ver
`docs/inventario/TQS-TABELA-FERROS.md`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_LINHA = re.compile(r"^\s*(\d\d[A-Z])\s+(\d+)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$")
_POSICAO = re.compile(r"^\s*\d\d[A-Z]\s")           # linha de posição, mesmo fora do formato
# cabeçalho de página, que repete no meio de um elemento: «Tabela de Ferros», «=====», «Planta <prancha> dd/mm/aa hh:mm:ss»
_CABECALHO = re.compile(r"^(TABELA DE FERROS$|=+$|PLANTA \S+\s+\d\d/\d\d/\d\d\s+\d\d:\d\d:\d\d$)")
TOLERANCIA_CM = 1
ACO_DO_TQS = {"60B": "60A"}                         # D-791: CA-60 no TQS × no Estructo


@dataclass(frozen=True)
class PosicaoTQS:
    aco: str
    pos: int
    bitola: float           # mm
    quantidade: int
    unitario: int           # cm
    total: int              # cm


@dataclass(frozen=True)
class Divergencia:
    elemento: str
    pos: int | None
    mensagem: str


def ler_tabela(texto: str | bytes) -> dict[str, list[PosicaoTQS]]:
    """{elemento: [posições]} da listagem da tabela de ferros do TQS (o resumo de aço no fim é ignorado)."""
    if isinstance(texto, bytes):
        texto = texto.decode("cp1252", errors="replace")
    saida: dict[str, list[PosicaoTQS]] = {}
    atual: str | None = None
    dentro = False
    for linha in texto.splitlines():
        s = linha.strip()
        if s.startswith("ELEM"):
            dentro = True
            continue
        if _CABECALHO.match(s.upper()):
            dentro = False                          # nova página: o elemento atual continua depois do cabeçalho
            continue
        if not dentro or not s or set(s) <= {"-"} or s.startswith(("cm", "mm")):
            continue
        if "RESUMO DE A" in s.upper():
            dentro = False
            atual = None
            continue
        m = _LINHA.match(linha)
        if m:
            if atual is not None:
                aco, pos, bit, qtd, unit, tot = m.groups()
                saida[atual].append(PosicaoTQS(aco, int(pos), float(bit), int(qtd), int(unit), int(tot)))
        elif not re.fullmatch(r"[\d.\s]+", s) and not _POSICAO.match(linha):
            # posição fora do formato (comprimento «VAR», coluna a mais) não vira título: fica fora da tabela e a
            # conferência a aponta como «não está na tabela do TQS»
            atual = s
            saida.setdefault(atual, [])
    return {k: v for k, v in saida.items() if v}


def tabelas_da_pasta(pasta: str | Path) -> dict[str, list[PosicaoTQS]]:
    """Todas as tabelas ``*_TB.LST`` do edifício do TQS (raiz, plantas, VIGAS, PILAR, FUNDAC; até 3 níveis). O mesmo
    elemento em duas pranchas fica com a primeira lida, na ordem dos nomes."""
    raiz = Path(pasta)
    arquivos = sorted(p for p in raiz.glob("**/*") if p.is_file() and p.name.upper().endswith("_TB.LST")
                      and len(p.relative_to(raiz).parts) <= 3)
    saida: dict[str, list[PosicaoTQS]] = {}
    for arq in arquivos:
        for k, v in ler_tabela(arq.read_bytes()).items():
            saida.setdefault(k, v)
    return saida


def _bit(v: float) -> str:
    return f"{v:g}"


def comparar(elemento: str, do_estructo: list, do_tqs: list[PosicaoTQS]) -> list[Divergencia]:
    """Divergências entre as posições do detalhe do Estructo (`ferros.Posicao`, quantidade por elemento, sem o
    multiplicador do igualado) e as da tabela do TQS do elemento."""
    saida = []
    est = {p.marca: p for p in do_estructo}
    tqs = {p.pos: p for p in do_tqs}
    for n in sorted(set(est) | set(tqs)):
        e, t = est.get(n), tqs.get(n)
        if e is None:
            saida.append(Divergencia(elemento, n, f"N{n} ({t.quantidade} ø{_bit(t.bitola)} C={t.unitario}) está na "
                                                  "tabela do TQS e não no detalhe"))
            continue
        if t is None:
            saida.append(Divergencia(elemento, n, f"N{n} do detalhe não está na tabela do TQS"))
            continue
        qtd = e.quantidade * e.grupos
        dif = []
        if e.aco != ACO_DO_TQS.get(t.aco, t.aco):
            dif.append(f"aço {e.aco} × {t.aco}")
        if abs(e.bitola_mm - t.bitola) > 1e-6:
            dif.append(f"ø{_bit(e.bitola_mm)} × ø{_bit(t.bitola)}")
        if qtd != t.quantidade:
            dif.append(f"{qtd} × {t.quantidade} barras")
        if abs(e.comprimento_cm - t.unitario) > TOLERANCIA_CM:
            dif.append(f"C={e.comprimento_cm} × C={t.unitario}")
        if dif:
            saida.append(Divergencia(elemento, n, f"N{n}: " + ", ".join(dif) + " (Estructo × TQS)"))
    return saida
