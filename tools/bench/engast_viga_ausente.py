"""D-2665: nas seções de RPU em que uma viga da faixa NÃO tem barra, a soma do «ENGAST» do TQS é o P·e inteiro?

Uso: python tools/bench/engast_viga_ausente.py <pasta da planta no TQS> [<pasta da planta> ...]
Para cada RPU sem RTE da planta: corta a grelha FOR<nnnn>M.GRE a cada 0,37 m, soma o momento do hiperestático de protensão nas
barras cortadas e divide pelo P∞·e do RPU-<nnnn>.DAT. Só entram as seções sem elo rígido em que falta a barra de alguma viga que
passa pela faixa em outro trecho. «prevista» = o que sobraria nas outras barras se a linha da viga contasse mesmo ausente
(leitura antiga da D-1231). Só lê; as saídas com dados de obra ficam fora do repositório."""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.tqs import rpu_dat as rd  # noqa: E402
from tools.bench.engast_na_secao import TF, ler  # noqa: E402

PASSO = 0.37
P_E_MINIMO = 1.0            # tf·m: abaixo disso a razão não diz nada


def tipos_de_secao(caminho) -> dict[int, int]:
    """{seção: tipo}, a 9.ª coluna de SECOES: 0 = rígida, 1 = viga, 2 e 4 = laje."""
    linhas = Path(caminho).read_text(encoding="latin-1").split("\n")
    i = next(k for k, ln in enumerate(linhas) if ln.startswith("SECOES"))
    return {int(a[0]): int(a[8]) for a in (ln.split() for ln in linhas[i + 1:i + 1 + int(linhas[i].split()[1])])}


def da_planta(pasta: Path) -> dict[int, list[tuple[float, float]]]:
    """{RPU: [(soma ÷ P·e, prevista pela leitura antiga)]}."""
    numero = rd.planta_atual(pasta)
    grelha = pasta / f"FOR{numero:04d}M.GRE"
    nos, secoes, barras, pe = ler(str(grelha))
    tipo = tipos_de_secao(grelha)
    indice, vivas = rd.ler_pavimento(pasta, numero)
    entradas = {e.numero: e for e in indice.rpus}
    saida: dict[int, list[tuple[float, float]]] = {}
    for reg in vivas:
        eixo = [(x / 100.0, y / 100.0) for x, y in entradas[reg.numero].eixo]
        if any(entradas[reg.numero].nas_regioes):
            continue
        k = 0 if abs(eixo[-1][0] - eixo[0][0]) > abs(eixo[-1][1] - eixo[0][1]) else 1
        sentido = 1.0 if eixo[-1][k] > eixo[0][k] else -1.0
        lado = [q[1 - k] / 100.0 for q in reg.cantos]
        faixa = []
        for b, (i, j, sec) in barras.items():
            p, q = nos[i], nos[j]
            if abs(p[1 - k] - q[1 - k]) <= 0.02 and min(lado) - 0.002 <= p[1 - k] <= max(lado) + 0.002:
                larg, alt = secoes[sec]
                faixa.append((round(p[1 - k], 2), p[k], q[k], tipo[sec], larg * alt ** 3 / 12.0, pe.get(b, (0.0, 0.0))))
        vigas: dict[float, float] = {}
        for linha, _a, _b, t, inercia, _m in faixa:
            if t == 1:
                vigas[linha] = max(vigas.get(linha, 0.0), inercia)
        s = PASSO / 2.0
        xs = [q / 100.0 for q in reg.x]
        while vigas and s < xs[-1]:
            i = max(1, next((n for n, q in enumerate(xs) if q >= s), len(xs) - 1))
            u = (s - xs[i - 1]) / (xs[i] - xs[i - 1]) if xs[i] > xs[i - 1] else 0.0
            pes = [reg.vetor(1)[n] / 100.0 * reg.vetor(rd.V_PINF)[n] for n in (i - 1, i)]
            alvo, onde = pes[0] * (1 - u) + pes[1] * u, eixo[0][k] + sentido * s
            s += PASSO
            corte = [b for b in faixa if min(b[1], b[2]) + 0.01 < onde < max(b[1], b[2]) - 0.01]
            faltam = [linha for linha in vigas if not any(b[0] == linha for b in corte)]
            if abs(alvo) < P_E_MINIMO or not corte or not faltam or any(b[3] == 0 for b in corte):
                continue
            soma = sum(m[0] * (b1 - onde) / (b1 - a1) + m[1] * (onde - a1) / (b1 - a1) for _l, a1, b1, _t, _i, m in corte) / TF
            presente = sum(b[4] for b in corte)
            saida.setdefault(reg.numero, []).append(
                (abs(soma / alvo), presente / (presente + sum(vigas[v] for v in faltam))))
    return saida


def main(argv) -> int:
    for pasta in map(Path, argv):
        for numero, pares in da_planta(pasta).items():
            soma, prevista = (statistics.median(q) for q in zip(*pares))
            print(f"{pasta.name} RPU {numero}: {len(pares)} seções, soma/P·e {soma:.2f}; prevista com a viga ausente {prevista:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
