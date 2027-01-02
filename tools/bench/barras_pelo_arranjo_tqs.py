"""U.11d6: quantas barras os NOSSOS esforços pedem no alojamento do TQS, lance a lance e bitola a bitola.

Comparar o aço adotado (`aco_das_faixas_tqs.py`) mistura três coisas: resistência, taxa mínima e espaçamento máximo entre barras, que são
critérios de cada escritório no TQS. Este roteiro toma o alojamento da LISPIL (barras nas faces curtas fixas) e procura o menor número de
barras por face longa que resiste, sem os mínimos de detalhamento, separando a seção inteira das faixas. Ao lado, o «piso» do TQS: o menor
número que a mesma seção tem na listagem com a bitola, que não depende dos esforços. A coluna da seção inteira não desconta a Asl de torção, que
o dimensionamento desconta até 5:1 e no lance com nó interno (D-4536).

    python tools/bench/barras_pelo_arranjo_tqs.py <esforcos.pkl> <pasta PILAR do TQS> [--pilares P1,P2] [--processos 4] [--csv saida.csv]

`esforcos.pkl` como no `aco_das_faixas_tqs.py`. Só pilares retangulares com faixas. Só leitura na pasta do TQS. A saída tem dados da obra:
fica no material privado, nunca no repositório.
"""
from __future__ import annotations

import argparse
import csv
import pickle
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
for _p in (str(RAIZ), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CAMPOS = ("pilar", "lance", "bitola", "tqs", "piso_tqs", "secao", "faixas", "governa", "razao")
_LINHA = re.compile(r"^\|(?:L\.\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+\S+|\s+)\s+(\d+\.\d)\s+(\d+\.\d)\s+(\d+)\s+(\d+)\s+(\d+)\s+[\d.]+")


def ler_lispil(pasta: Path) -> dict:
    """{(pilar, lance do TQS): ((b, h) em cm, [(φ, φt, total de barras, intermediárias por face longa, por face curta)])} das LISPIL.LST de
    um pilar por pasta. O bloco do lance começa na linha do título do pavimento, antes do número dele."""
    out: dict = {}
    for f in sorted(pasta.glob("*/LISPIL.LST")):
        pilar, lance, bloco = None, None, []
        for ln in f.read_text(encoding="latin-1").splitlines():
            if m := re.match(r"\s*PILAR:\s*(\S+)", ln):
                pilar = m[1]
            if re.match(r"^\|\s.*\.\.\.\|", ln):
                lance, bloco = None, []
            if m := _LINHA.match(ln):
                bloco.append((float(m[4]), float(m[5]), int(m[6]), int(m[7]), int(m[8])))
                if m[1]:
                    lance = int(m[1])
                    out[pilar, lance] = ((float(m[2]), float(m[3])), bloco)
    return out


class _Entrada(Exception):
    """Os argumentos da busca de arranjos do lance, tirados antes de ela começar."""


def _preparar_processo(arquivo: str) -> None:
    global _PROJETO, _EDIFICIO, _POR
    import estructo.pilares.arranjos as A
    import estructo.pilares.memoria_lances as M
    import estructo.pilares.verificacao as V
    with open(arquivo, "rb") as fh:
        _PROJETO, _EDIFICIO, esforcos = pickle.load(fh)
    _POR = {}
    for e in esforcos:
        _POR.setdefault((e.pilar, e.lance), []).append(e)
    detalhar = V.verificar_arranjo
    V.verificar_arranjo = lambda *a, **k: [replace(v, ok=True, limite=0.0) for v in detalhar(*a, **k)]
    M.guardado = lambda _nome, f, *a, **k: f(*a, **k)

    def entrada(lance, esf, rot, **k):
        raise _Entrada(lance, esf, rot, k)
    A.menor_arranjo = entrada


def _barras_do_lance(tarefa):
    """[(φ, seção inteira, faixas)]: o total de barras que cada verificação pede; None quando nenhum número resolve."""
    pid, lid, arranjos = tarefa
    import estructo.pilares.arranjos as A
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import opcoes_dos_criterios
    p = next(x for x in _EDIFICIO.pilares if x.id == pid)
    op = replace(opcoes_dos_criterios(getattr(_PROJETO, "criterios", ()) or (), _EDIFICIO.norma, edificio=_EDIFICIO.id,
                                      pavimento=lid.partition("#")[0], elemento=pid), uniformizar_lances=False, folga_bitola_maior=0.0)
    try:
        dimensionar_lance_do_modelo(_EDIFICIO, p, lid, _POR[pid, lid], opcoes=op)
    except _Entrada as e:
        lance, esf, rot, k = e.args
    faixas = k.pop("aceita_secao")
    fixos = [k.pop(x, padrao) for x, padrao in (("metodo", None), ("cobrimento", 0.03), ("emenda_traspasse", True), ("fator_vertice", 1.25),
                                                ("torcao", None), ("gama_n", 1.0), ("taxa_maxima", 0.08), ("aco", None))]
    metodo, cobrimento, emenda, vertice, torcao, gn, _taxa, aco = fixos
    for x in ("aceita", "anterior", "saltos_canto", "bitolas", "estribo_mm", "dmax_agregado_mm", "espacamento_maximo_mm"):
        k.pop(x, None)
    ext = lance.secao.extremos()
    b, h = (float(ext[:, i].max() - ext[:, i].min()) for i in (0, 1))
    out = []
    for phi, phit, _total, _nh, nb in arranjos:
        avaliar = A._preparar(lance, esf, rot, metodo, (phi,), cobrimento, phit, 19.0, emenda, vertice, torcao, gn, 0, k, 0.99, aco, 400.0)[2]
        achou: dict = {"faixas": 0} if faixas is None else {}
        for n in range(2, int((max(b, h) - 0.07) / 0.045) + 2):
            arr = A.ArranjoRetangular(n, nb + 2, phi) if b > h else A.ArranjoRetangular(nb + 2, n, phi)
            if "secao" not in achou and avaliar(arr)[0] == "passa":
                achou["secao"] = 2 * n + 2 * nb
            if "faixas" not in achou and faixas(replace(lance.secao, barras=arr.barras(b, h, cobrimento=cobrimento, estribo_mm=phit,
                                                                                         aco=aco))) is None:
                achou["faixas"] = 2 * n + 2 * nb
            if len(achou) == 2:
                break
        out.append((phi, achou.get("secao"), achou.get("faixas")))
    return out


def comparar(tqs: int, piso: int, secao, faixas) -> tuple:
    """(quem governa, nosso número com o piso do TQS ÷ número do TQS)."""
    if secao is None or faixas is None:
        return "não resolve", None
    nosso = max(secao, faixas)
    if nosso <= piso:
        return ("mínimo" if tqs <= piso else "só o TQS"), piso / tqs
    return ("faixas" if faixas > secao else "seção"), nosso / tqs


def medir(arquivo: str, pasta: Path, processos: int, pilares=()) -> list[dict]:
    from aco_das_faixas_tqs import lances_do_tqs, ler_asfocs
    with open(arquivo, "rb") as fh:
        _projeto, edificio, esforcos = pickle.load(fh)
    lispil, tqs = ler_lispil(pasta), ler_asfocs(pasta)
    piso: dict = {}
    for (pilar, _l), (secao, arranjos) in lispil.items():
        for phi, _pt, total, _nh, _nb in arranjos:
            piso[pilar, secao, phi] = min(total, piso.get((pilar, secao, phi), total))
    cotas: dict = {}
    com_faixas = {e.pilar for e in esforcos if any(x.faixa for x in e.laminas or ())}
    for e in esforcos:
        if e.estacao == "base" and e.pilar in com_faixas:
            d = cotas.setdefault(e.pilar, {})
            d[e.lance] = min(e.cota, d.get(e.lance, e.cota))
    tarefas, rotulos = [], []
    for p in edificio.pilares:
        if p.id not in cotas or p.forma != "Retangular" or (pilares and p.nome not in pilares):
            continue
        lances = sorted(cotas[p.id], key=cotas[p.id].get)
        for i, (lance, num) in enumerate(zip(lances, lances_do_tqs(tqs, p.nome, len(lances)), strict=True)):
            if (p.nome, num) in lispil:
                secao, arranjos = lispil[p.nome, num]
                tarefas.append((p.id, lance, arranjos))
                rotulos.append((p.nome, i + 1, secao, {a[0]: a[2] for a in arranjos}))
    with ProcessPoolExecutor(processos, initializer=_preparar_processo, initargs=(str(arquivo),)) as ex:
        respostas = list(ex.map(_barras_do_lance, tarefas))
    out = []
    for (nome, n, secao, totais), resp in zip(rotulos, respostas, strict=True):
        for phi, s, f in resp:
            chao = piso[nome, secao, phi]
            governa, razao = comparar(totais[phi], chao, s, f)
            out.append(dict(zip(CAMPOS, (nome, n, phi, totais[phi], chao, s, f, governa, razao), strict=True)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("esforcos")
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--pilares", default="")
    ap.add_argument("--processos", type=int, default=4)
    ap.add_argument("--csv")
    a = ap.parse_args()
    linhas = medir(a.esforcos, a.pasta, a.processos, tuple(x for x in a.pilares.split(",") if x))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, CAMPOS, delimiter=";")
            w.writeheader()
            w.writerows(linhas)
    lances = {(x["pilar"], x["lance"]) for x in linhas}
    fora = [x for x in linhas if x["razao"] is None or abs(x["razao"] - 1.0) > 0.10]
    minimo = lances - {(x["pilar"], x["lance"]) for x in linhas if x["governa"] != "mínimo"}
    print(f"{len(lances)} lances, {len(linhas)} arranjos; {len(minimo)} lances só pelo mínimo do TQS; {len(linhas) - len(fora)} arranjos a ±10 %")
    for x in fora:
        razao = "-" if x["razao"] is None else f"{x['razao']:.2f}"
        print(f"{x['pilar']} L{x['lance']} ø{x['bitola']:g}: TQS {x['tqs']} (piso {x['piso_tqs']}), seção {x['secao']}, faixas {x['faixas']}: {x['governa']} {razao}")


if __name__ == "__main__":
    main()
