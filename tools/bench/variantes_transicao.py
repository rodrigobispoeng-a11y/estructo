"""VI.11d2: variantes do modelo-padrão de transição para isolar a parada sem mensagem do FXEXTME do TQS na planta
Transição (lição do HANDOFF: «isolar por variantes, uma peça por vez»). Grava um ida.json por variante, com 1 tipo
(rápido no TQS), e as versões altas que cabem no limite de 20 pavimentos do TQS do notebook.

Variantes (EST-OP-TRV-<n>):
- 0 base com 1 tipo (deve parar como a curta);
- 1 P2 e P4 nascendo na fundação (sem pilar nascendo em viga);
- 2 P2 e P4 na V1, sem as vigas V6 e V8 da Transição (pilar sem cruzamento de vigas embaixo);
- 3 só a V1 da Transição baixa para 30 × 90;
- 4 P3 e P8 retangulares (sem o «Poligonal» por planta);
- 5 sem os pilares do Ático nascendo em laje.

Uso: python -m tools.bench.variantes_transicao <pasta> [variantes...]   (padrão: todas, mais as altas)
"""
from __future__ import annotations

import sys
from pathlib import Path


def _variante(n: int):
    from estructo.modelo.elementos import sincronizar_lances
    from tools.obra_padrao_trans_tqs import projeto_transicao
    proj = projeto_transicao(1)
    e = proj.edificios[0]
    e.nome = f"OP TRV {n}"
    pav = {p.nome: p for p in e.pavimentos}
    pil = {p.nome: p for p in e.pilares}
    if n == 1:
        for nome in ("P2", "P4"):
            p = pil[nome]
            p.nasce_pavimento_id, p.nasce_em = pav["Fundação"].id, "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
    elif n == 2:
        trans = pav["Transição"]
        trans.vigas = [v for v in trans.vigas if v.nome not in ("V6", "V8")]
    elif n == 3:
        v1 = next(v for v in pav["Transição"].vigas if v.nome == "V1")
        v1.b, v1.h = 0.30, 0.90
    elif n == 4:
        for nome in ("P3", "P8"):
            p = pil[nome]
            p.forma = "Retangular"
            for lc in p.lances:
                lc.poligono = None
    elif n == 5:
        e.pilares = [p for p in e.pilares if p.nasce_em != "Laje"]
        e.pavimentos.remove(pav["Ático"])
    return proj


def main(argv: list[str]) -> int:
    from tools.obra_padrao_prot_tqs import projeto_protendidas
    from tools.obra_padrao_trans_tqs import projeto_transicao
    from tools.tqs_ponte.rodada_pb8 import _gravar_ida
    pasta = Path(argv[1])
    pedidas = [int(a) for a in argv[2:]] or list(range(6))
    for n in pedidas:
        _gravar_ida(_variante(n), pasta / f"EST-OP-TRV-{n}")
    if len(argv) <= 2:                       # versões altas no limite de 20 pavimentos acima da fundação
        _gravar_ida(projeto_transicao(16), pasta / "EST-OP-TRANSICAO-16")
        _gravar_ida(projeto_protendidas(19), pasta / "EST-OP-PROTENDIDAS-19")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
