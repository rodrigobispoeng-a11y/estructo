"""python tools/bench/estabilidade_armadura_lajes.py PASTA_DO_EDIFICIO_TQS [--pavimento TEXTO] [--rodadas 8] [--ruido 1e-8]

Procura barras de laje maciça que mudam entre execuções iguais (VI.11l7). Importa o edifício do TQS, processa as lajes de cada pavimento e repete com
os momentos das faixas multiplicados por (1 ± ruído): uma escolha que cai para lados diferentes com ruído de arredondamento é instável.
Para ver o efeito da ordem dos conjuntos, rode duas vezes com PYTHONHASHSEED diferente e compare as saídas de `--barras`."""
from __future__ import annotations

import argparse
import dataclasses
import random
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]


def barras(resultado) -> set:
    """As barras de cada laje, como texto comparável."""
    saida = set()
    for lp in resultado.lajes.values():
        if lp.armacao is None:
            saida.add(repr((lp.nome, "erro", lp.erro)))
            continue
        for p in lp.armacao.posicoes:
            for f in p.faixas:
                saida.add(repr((lp.nome, p.papel, p.face, f.direcao or p.direcao, f.chave, p.bitola, round(p.espacamento, 4), tuple(p.trechos),
                                f.quantidade, tuple((round(x, 3), round(y, 3)) for x, y in f.eixo))))
    return saida


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta")
    ap.add_argument("--pavimento", default="")
    ap.add_argument("--rodadas", type=int, default=8)
    ap.add_argument("--ruido", type=float, default=1e-8)
    ap.add_argument("--barras", action="store_true", help="lista as barras da primeira rodada")
    a = ap.parse_args()

    import validar_obra as vo
    from estructo.lajes import esforcos as es
    from estructo.lajes import faixas as fx
    from estructo.lajes import processamento as pl
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.vigas import processamento as vp

    lido = ep.ler_pasta(a.pasta)
    fck_vigas, fck_pilares = vo._fck_do_tqs(a.pasta)
    ed, _avisos = ep.importar(lido, fck_vigas or 25.0, semente_ids="VI:" + Path(a.pasta).name, fck_vigas_por_planta=True)
    if fck_pilares:
        ed.fck_pilares = fck_pilares
    proj = Projeto(obra=Obra("medida"), edificios=[ed], criterios=ep.criterios_do_tqs(lido, ed))

    original, ruido = es.momentos, [0.0]

    def perturbado(f):
        return dataclasses.replace(f, m=f.m * (1 + random.uniform(-ruido[0], ruido[0])))

    def momentos(*args, **kw):
        m = original(*args, **kw)
        if ruido[0]:
            for d, fs in m.faixas.items():
                m.faixas[d] = [perturbado(f) for f in fs]
            for d in m.negativo:
                m.negativo[d] = max((f.m for f in m.faixas.get(d, [])), default=m.negativo[d])
            for d, g in list(m.agrupamentos.items()):
                m.agrupamentos[d] = dataclasses.replace(fx.agrupar([perturbado(f) for f in g.faixas], g.pm1, g.pm2, g.regra_demais, g.piso),
                                                        media_na_zona_unica=g.media_na_zona_unica)
        return m
    es.momentos = momentos

    total = 0
    for pav in ed.pavimentos:
        if a.pavimento not in pav.nome or not any(q.tipo == "Maciça" for q in pav.lajes):
            continue
        grelha = vp.resolver_grelha(proj, ed, pav.id)
        base, mudam = None, Counter()
        for i in range(a.rodadas):
            random.seed(i)
            ruido[0] = a.ruido if i else 0.0
            atual = barras(pl.processar_pavimento(proj, ed, pav.id, proc=grelha))
            if base is None:
                base = atual
                if a.barras:
                    print("\n".join(sorted(base)))
            mudam.update(base ^ atual)
        total += len(mudam)
        print(f"{pav.nome}: {len(base)} faixas de barras, {len(mudam)} instáveis")
        for texto, n in sorted(mudam.items()):
            print(f"  {n}x {'na base' if texto in base else 'com ruído'}: {texto}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
