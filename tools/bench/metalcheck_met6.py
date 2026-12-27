"""MET.6: compara as barras de aço do Estructo com o MetalCheck, com a tolerância de 2 % aprovada em 25/12/2026.

    python tools/bench/metalcheck_met6.py casos casos.txt
    powershell -ExecutionPolicy Bypass -File metalcheck_met6.ps1 -Casos casos.txt -Saida metalcheck.txt        (no notebook)
    python tools/bench/metalcheck_met6.py comparar metalcheck.txt

O MetalCheck monta a seção só com as chapas, sem o raio de concordância. A comparação usa a mesma geometria, e o fim da
saída mostra quanto o raio do catálogo muda. A saída do MetalCheck não vai para o repositório.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.aco import barras, edicao_2008, secoes
from estructo.aco.materiais import Aco

TOLERANCIA = 2.0                                                            # %
LAMINADOS = ("W 150 × 13,0", "W 200 × 46,1", "W 310 × 38,7", "W 410 × 60,0", "W 530 × 72,0", "W 610 × 101,0", "HP 310 × 79,0")
US = ('U 3" × 6,10', 'U 6" × 12,20', 'U 8" × 17,10')
SOLDADOS = {"VS 1000 alma esbelta": (1.0, 0.3, 0.0125, 0.00635, 0.3, 0.0125), "VS 500 mesa fina": (0.5, 0.3, 0.0063, 0.0063, 0.3, 0.0063),
            "CS 300": (0.3, 0.3, 0.0125, 0.0095, 0.3, 0.0125), "VSM 500 mesas diferentes": (0.5, 0.25, 0.0125, 0.008, 0.15, 0.0095)}
DESTRAVADOS, TRAVAMENTOS, CBS = (2.0, 4.0, 8.0), (0.5, 3.0, 6.0, 12.0), (1.0, 1.3)
CARGAS = ((100.0, 60.0, 5.0), (300.0, 40.0, 8.0), (300.0, 40.0, 0.0))       # N de compressão, Mx e My (kN, kN·m), em 4 m
GRUPOS = ("tração", "compressão", "flexão x, comprime em cima", "flexão x, comprime embaixo", "flexão y", "cortante y e x", "interação")
ACO_I, ACO_U = Aco("fy 345", 345, 450), Aco("fy 250", 250, 400)


def casos() -> list[str]:
    linhas = []
    for nome in LAMINADOS + US:
        s, aco = secoes.secao(nome), ACO_U if nome in US else ACO_I
        linhas.append((nome, s.forma, s.h, s.b, s.tf, s.tw, s.b, s.tf, 0, aco.fy, aco.fu))
    linhas += [(nome, "I", *m, 1, 345, 450) for nome, m in SOLDADOS.items()]
    linhas.append(("T 200", "T", 0.2, 0.15, 0.0095, 0.0063, 0.15, 0.0095, 0, 345, 450))
    return ["|".join(x if isinstance(x, str) else f"{x:g}" for x in linha) for linha in linhas]


def secao(nome: str) -> secoes.SecaoAco:
    """A mesma geometria do MetalCheck: chapas, sem raio."""
    if nome in SOLDADOS:
        d, b, tf, tw, bi, tfi = SOLDADOS[nome]
        return replace(secoes.secao_i(d, b, tw, tf, 0.0, bi, tfi), soldado=True)
    p = secoes.secao(nome)
    return secoes.secao_i(p.h, p.b, p.tw, p.tf)


def _numero(conta, *dados) -> float | None:
    try:
        return conta(*dados).rd
    except barras.NaoPrevisto:
        return None


def resistencias(s: secoes.SecaoAco, aco: Aco, ano: int) -> list[list[float | None]]:
    """Na ordem dos grupos do roteiro do notebook. A edição de 2008 só existe para a dupla simetria."""
    m = edicao_2008 if ano == 2008 else barras
    fx = [[_numero(m.flexao_x, s, aco, lb, cb, *((cima,) if ano == 2024 else ())) for lb in TRAVAMENTOS for cb in CBS] for cima in (True, False)]
    nrd, mx, my = _numero(m.compressao, s, aco, 4.0, 4.0), _numero(m.flexao_x, s, aco, 4.0), barras.flexao_y(s, aco).rd
    return [[barras.tracao(s, aco).rd], [_numero(m.compressao, s, aco, x, x) for x in DESTRAVADOS], *fx, [my],
            [_numero(m.cortante_y, s, aco), barras.cortante_x(s, aco).rd],
            [barras.interacao(n, nrd, x, mx, y, my) if nrd and mx else None for n, x, y in CARGAS]]


def comparar(texto: str) -> None:
    dentro = total = 0
    print("Diferença do Estructo para o MetalCheck, em % (* passa da tolerância; - um dos dois não calcula)")
    for linha in filter(None, texto.splitlines()):
        nome, ano, *grupos = linha.split("|")
        if nome in US or nome == "T 200":
            print(f"\n{nome} {ano}: o MetalCheck só dá a tração")
            continue
        print(f"\n{nome} {ano}")
        for grupo, deles, nossos in zip(GRUPOS, grupos, resistencias(secao(nome), ACO_I, int(ano))):
            dif = [None if d == "-" or n is None else 100 * (n / float(d) - 1) for d, n in zip(deles.split(), nossos)]
            valem = [x for x in dif if x is not None]
            total, dentro = total + len(valem), dentro + sum(abs(x) <= TOLERANCIA for x in valem)
            print(f"  {grupo:28s}", " ".join("-" if x is None else f"{x:+.1f}{'*' if abs(x) > TOLERANCIA else ''}" for x in dif))
    print(f"\n{dentro} de {total} dentro de {TOLERANCIA:g} %")
    print("\nEfeito do raio do catálogo, que o MetalCheck despreza (2024, % sobre a seção sem raio)")
    for nome in LAMINADOS:
        com, sem = (resistencias(s, ACO_I, 2024) for s in (secoes.secao(nome), secao(nome)))
        difs = {g: [100 * (a / b - 1) for a, b in zip(x, y)] for g, x, y in zip(GRUPOS, com, sem)}
        print(f"  {nome:15s}", " ".join(f"{g.split(',')[0]} {min(d):+.1f}/{max(d):+.1f}" for g, d in difs.items() if "embaixo" not in g))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "casos":
        Path(sys.argv[2]).write_text("\n".join(casos()) + "\n", encoding="utf-8")
    else:
        comparar(Path(sys.argv[2]).read_text(encoding="utf-8"))
