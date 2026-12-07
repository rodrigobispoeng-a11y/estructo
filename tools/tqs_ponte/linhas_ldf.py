r"""PB.8c: compara, linha a linha, as fundações do LDF de um edifício do TQS com as de outro (o original × a ida).

A volta (`rodada_pb8 conferir`) só olha o que o Estructo guarda; esta comparação olha as LINHAS do LDF (lição da PB.8b):
ANG, pilar fictício, EMCONTSOL, SY do bloco triangular e o resto dos números depois de FUNDACAO.

    python -m tools.tqs_ponte.linhas_ldf C:\TQS\<original> C:\TQS\EST-PB8C-<rótulo> [--saida ARQ]

Casa as fundações pelo título ('B1', 'S1'…), depois pela posição do nó e por fim pelos pilares que nascem nelas; os
pilares pela posição do nó. Ignora o número do elemento e do nó, os espaços e diferenças numéricas de até 0,01. Só
lê: não grava nada nas pastas do TQS. Os edifícios reais têm dados de cliente: a saída fica no material privado.
"""
from __future__ import annotations

import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

TOL = 0.01


@dataclass
class Elemento:
    nome: str                       # P8001
    titulo: str                     # 'B1' sem aspas, ou ""
    no: int
    geo: str                        # linha da GEOMETRIA sem o nome
    dim: str = ""                   # linha das DIMENSOES sem o nome
    nascem: list[str] = field(default_factory=list)   # pilares com «NAS AP<nome>»


def _blocos(texto: str, secao: str) -> list[str]:
    linhas, dentro = [], False
    for bruta in texto.splitlines():
        s = bruta.strip()
        if s == secao:
            dentro = True
            continue
        if dentro and s == "FIM":
            dentro = False
            continue
        if dentro and s:
            if linhas and linhas[-1].endswith(" -"):
                linhas[-1] = linhas[-1][:-2] + " " + s
            else:
                linhas.append(s)
    return linhas


def ler(texto: str) -> tuple[dict[int, tuple[float, float]], dict[str, Elemento]]:
    """Nós (número → x, y) e pilares/fundações (nome → Elemento) do LDF de uma planta."""
    nos, elementos = {}, {}
    for s in _blocos(texto, "GEOMETRIA"):
        m = re.match(r"^(\d+)\s+(-?[\d.]+)\s*,\s*(-?[\d.]+)", s)
        if m:
            nos[int(m.group(1))] = (float(m.group(2)), float(m.group(3)))
            continue
        m = re.match(r"^(P\d+)\s+(?:'([^']*)'\s+)?(\d+)\s*(.*)$", s)
        if m:
            elementos[m.group(1)] = Elemento(m.group(1), m.group(2) or "", int(m.group(3)), m.group(4))
    for s in _blocos(texto, "DIMENSOES"):
        nome, _, resto = s.partition(" ")
        if nome in elementos and not elementos[nome].dim:
            elementos[nome].dim = resto.strip()
    for e in elementos.values():
        m = re.search(r"\bNAS\s+AP(P?\d+)", e.geo)
        if m:
            apoio = m.group(1) if m.group(1).startswith("P") else "P" + m.group(1)
            if apoio in elementos:
                elementos[apoio].nascem.append(e.nome)
    return nos, elementos


def _numero(t: str) -> float | None:
    try:
        return float(t)
    except ValueError:
        return None


def _tokens(linha: str) -> list[str]:
    return re.findall(r"[^\s,;]+", linha)


def diferencas(a: str, b: str) -> list[str]:
    """Tokens que diferem entre duas linhas, alinhados por `difflib` (um token a mais não desalinha o resto; números
    iguais até TOL contam como iguais); vazio = iguais."""
    import difflib
    ta, tb = _tokens(a), _tokens(b)

    def chave(t):
        n = _numero(t)
        return f"#{round(n / TOL)}" if n is not None else t
    sm = difflib.SequenceMatcher(a=[chave(t) for t in ta], b=[chave(t) for t in tb], autojunk=False)
    saida = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        x, y = " ".join(ta[i1:i2]) or "∅", " ".join(tb[j1:j2]) or "∅"
        if op == "replace" and i2 - i1 == j2 - j1 and all(
                _numero(p) is not None and _numero(q) is not None and abs(_numero(p) - _numero(q)) <= TOL
                for p, q in zip(ta[i1:i2], tb[j1:j2])):
            continue                                  # arredondamento na borda da tolerância
        saida.append(f"[{i1}] {x} → {y}")
    return saida


def _parear(fa: dict[str, Elemento], fb: dict[str, Elemento], nos_a, nos_b, pil_a, pil_b):
    pares, sobra_b = [], dict(fb)
    pos = {k: nos_a.get(e.no) for k, e in fa.items()}
    for k, e in fa.items():
        alvo = next((x for x in sobra_b.values() if e.titulo and x.titulo == e.titulo), None)
        if alvo is None:
            alvo = next((x for x in sobra_b.values() if pos[k] and nos_b.get(x.no)
                         and math.dist(pos[k], nos_b[x.no]) <= TOL), None)
        if alvo is None and e.nascem:
            # pelos pilares que nascem nela (o nome do pilar não muda na ida; o título e o nó da fundação podem mudar)
            alvo = next((x for x in sobra_b.values() if set(x.nascem) == set(e.nascem)), None)
        pares.append((e, alvo))
        if alvo is not None:
            sobra_b.pop(alvo.nome)
    return pares, list(sobra_b.values())


def comparar(texto_a: str, texto_b: str) -> list[str]:
    """Relatório das fundações (e dos pilares que nascem nelas) de duas plantas; linha com «!!» = difere."""
    nos_a, el_a = ler(texto_a)
    nos_b, el_b = ler(texto_b)
    fa = {k: e for k, e in el_a.items() if "FUNDACAO" in e.geo}
    fb = {k: e for k, e in el_b.items() if "FUNDACAO" in e.geo}
    pares, sobra = _parear(fa, fb, nos_a, nos_b, el_a, el_b)
    rel, n_dif = [], 0
    for a, b in pares:
        rotulo = a.titulo or a.nome
        if b is None:
            rel.append(f"!! [{rotulo}] {a.nome} sem par na segunda")
            n_dif += 1
            continue
        itens = []
        if a.titulo != b.titulo:
            itens.append(f"título {a.titulo!r} → {b.titulo!r}")
        if nos_a.get(a.no) and nos_b.get(b.no) and math.dist(nos_a[a.no], nos_b[b.no]) > TOL:
            itens.append(f"nó {nos_a[a.no]} → {nos_b[b.no]}")
        d = diferencas(a.dim, b.dim)
        if d:
            itens.append("DIM " + "; ".join(d))
        for na in a.nascem:
            pa = el_a[na]
            pb = next((el_b[n] for n in b.nascem if nos_b.get(el_b[n].no) and nos_a.get(pa.no)
                       and math.dist(nos_b[el_b[n].no], nos_a[pa.no]) <= TOL), None)
            if pb is None:
                itens.append(f"pilar {na} sem par")
                continue
            if pa.titulo != pb.titulo:
                itens.append(f"pilar {na}: título {pa.titulo!r} → {pb.titulo!r}")
            d = diferencas(pa.dim, pb.dim)
            if d:
                itens.append(f"pilar {na}: DIM " + "; ".join(d))
        if itens:
            n_dif += 1
            rel.append(f"!! [{rotulo}] {a.nome}/{b.nome}: " + " | ".join(itens))
            rel.append(f"     1ª: {a.nome} {a.dim}")
            rel.append(f"     2ª: {b.nome} {b.dim}")
        else:
            rel.append(f"=  [{rotulo}] {a.nome}/{b.nome}")
    for b in sobra:
        rel.append(f"!! [{b.titulo or b.nome}] {b.nome} só na segunda")
        n_dif += 1
    rel.append(f"{len(pares)} fundações, {n_dif} com diferença")
    return rel


def ldf_da_fundacao(pasta: Path) -> Path | None:
    """O LDF da planta que tem elementos FUNDACAO (um por edifício nas obras conferidas)."""
    for ldf in sorted(pasta.glob("*/*.LDF")):
        texto = ldf.read_text(encoding="latin-1", errors="replace")
        if re.search(r"\sFUNDACAO\b", texto):
            return ldf
    return None


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    la, lb = ldf_da_fundacao(Path(argv[1])), ldf_da_fundacao(Path(argv[2]))
    if la is None or lb is None:
        print("sem planta com FUNDACAO num dos edifícios")
        return 1
    rel = [f"1ª: {la}", f"2ª: {lb}"] + comparar(la.read_text(encoding="latin-1", errors="replace"),
                                               lb.read_text(encoding="latin-1", errors="replace"))
    texto = "\n".join(rel)
    if "--saida" in argv:
        Path(argv[argv.index("--saida") + 1]).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
