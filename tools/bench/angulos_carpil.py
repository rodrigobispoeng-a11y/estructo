"""PL.5 (D-2380): ângulo do eixo y local de cada pilar na CARPIL × «Ang.L» da «Relação formas - pórtico» do PORFOR.LST
do TQS, numa obra do TQS importada (só o pórtico é montado, sem resolver; ~1 min).

Uso: python tools/bench/angulos_carpil.py <pasta do edifício no TQS>
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def ang_l_do_tqs(pasta: Path) -> dict[str, list[int]]:
    """{pilar: [Ang.L por piso]} da «Relação formas - pórtico» do ESPACIAL/PORFOR.LST."""
    texto = (pasta / "ESPACIAL" / "PORFOR.LST").read_text(encoding="latin-1")
    saida, atual = {}, None
    for ln in texto.splitlines():
        m = re.match(r"^(\S+)\s+Piso :", ln)
        if m:
            atual = m.group(1)
        elif atual and ln.strip().startswith("Ang.L:"):
            saida[atual] = [int(x) for x in ln.split(":", 1)[1].split()]
            atual = None
    return saida


def main(pasta_tqs: str) -> int:
    from estructo import relatorios_pilares_tqs as rpt
    from estructo.analitico import portico
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    pasta = Path(pasta_tqs)
    edificio, _av = ep.importar(ep.ler_pasta(pasta_tqs), 25.0, semente_ids=f"VI.10:{pasta.name}")
    proj = Projeto(obra=Obra("ângulos CARPIL", autores=["Eng. Rodrigo"]), edificios=[edificio])
    snap = portico.gerar(proj, edificio)
    secoes = {s.id: s for s in snap.secoes}
    nossos: dict[str, set[int]] = {}
    for p in edificio.pilares:
        for b in snap.barras_de(p.id):
            if b.tipo == "portico" and b.origem and b.origem[0].elemento_id == p.id:
                nossos.setdefault(p.nome, set()).add(rpt.angulo_local_secao(p, secoes.get(b.secao_id)))
    tqs = ang_l_do_tqs(pasta)
    difs = 0
    for nome in sorted(tqs, key=rpt.chave_natural):
        a_tqs, a_nos = sorted(set(tqs[nome])), sorted(nossos.get(nome, ()))
        ok = a_tqs == a_nos
        difs += not ok
        print(f"{nome:<8} TQS {a_tqs}  Estructo {a_nos}  {'ok' if ok else 'DIFERENTE'}")
    print(f"{len(tqs) - difs}/{len(tqs)} pilares iguais")
    return 1 if difs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
