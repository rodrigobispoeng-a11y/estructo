"""C dos estribos das vigas importadas × tabela de ferros do TQS (T.7d, D-4523), sem importar nem processar o edifício: lê os
desenhos e as listagens `_TB.LST` de cada pasta VIGAS e imprime quantas posições há por bitola, ramos e diferença em cm. Só leitura.

Uso: python tools/bench/c_dos_estribos_tqs.py <pasta do edifício no TQS>
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.tqs import armadura_vigas as av  # noqa: E402
from estructo.tqs import tabela_ferros as tf  # noqa: E402


def _entrada(nome: str, dados: dict):
    """O mínimo que `armacao_importada` pede da viga: o C do estribo não depende do vão nem dos apoios."""
    furos = [SimpleNamespace(nome=f["nome"], largura=f["largura"] / 100, altura=f["altura"] / 100, topo=f["topo"] / 100,
                             s=f["x"] / 100, circular=f["circular"]) for f in dados.get("furos", [])]
    return SimpleNamespace(nome=nome, apoios=[], vaos=[], furos=furos, secao=lambda _s: (0.20, 0.50))


def medir(pasta: Path) -> Counter:
    conta: Counter = Counter()
    for vigas in sorted(pasta.glob("**/VIGAS")):
        tabelas = tf.tabelas_da_pasta(vigas)
        for nome, arquivo in av.mapa_de_vigas(vigas).items():
            if nome not in tabelas:
                conta["vigas sem tabela"] += 1
                continue
            dados = av.ler_viga(arquivo)
            dados["tabela"] = [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] + ([True] if t.variavel else [])
                               for t in tabelas[nome]]
            arm = av.armacao_importada(_entrada(nome, dados), dados)
            conta["vigas"] += 1
            linhas = {t.pos: t for t in tabelas[nome]}
            pecas = [*arm.estribos, *(p for f in arm.furos for p in f.pecas if p.tipo == "estribo")]
            if any(p.qtd < 1 for p in pecas):
                conta["vigas com faixa de estribos sem espaçamento"] += 1
            for n, phi, ramos, c in sorted({(arm.marca(p), p.phi, p.ramos, p.comprimento) for p in pecas}):
                dif = f"{linhas[n].unitario - c:+d} cm" if n in linhas else "fora da tabela"
                conta[f"ø{phi:g}, {ramos} ramos: {dif}"] += 1
    return conta


if __name__ == "__main__":
    for chave, n in sorted(medir(Path(sys.argv[1])).items()):
        print(f"{n:6d}  {chave}")
