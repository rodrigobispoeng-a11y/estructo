"""Roda o processamento global do Estructo nos modelos-padrão novos (VI.11b/VI.11d), sem TQS: prova de que o modelo
processa (sem erro de pórtico, grelha, vigas, pilares, fundações) antes de levá-lo ao TQS. Imprime erros, «impossível
dimensionar», γz e o tempo.

Uso: python -m tools.bench.tipologias_global {transicao|protendidas} [--tipos N] [--processos N]
"""
from __future__ import annotations

import sys
import time


def main(argv: list[str]) -> int:
    from estructo import execucao_global as eg
    from tools.obra_padrao_comum import argumentos
    from tools.validar_obra import GRUPOS
    tipos, args = argumentos(argv)
    n = int(argv[argv.index("--processos") + 1]) if "--processos" in argv else 2
    qual = args[0] if args else "transicao"
    if qual == "transicao":
        from tools.obra_padrao_trans_tqs import projeto_transicao as fazer
    else:
        from tools.obra_padrao_prot_tqs import projeto_protendidas as fazer
    proj = fazer(tipos)
    e = proj.edificios[0]
    t = time.perf_counter()
    r = eg.executar(proj, e, GRUPOS, aviso=lambda a: a.estado != "rodando" and print(f"  {a.passo}: {a.texto}",
                                                                                     flush=True), processos=n)
    print(f"{e.nome}: {time.perf_counter() - t:.0f} s")
    print("erros:", dict(r.erros), dict(r.erros_vigas))
    for nome in ("estabilidade", "gama_z"):
        if hasattr(r, nome):
            print(nome, getattr(r, nome))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
