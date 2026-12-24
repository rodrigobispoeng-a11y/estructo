"""Deslocamento vertical absurdo só com o peso próprio (D-2881, 24/12/2026). Sem Qt.

Na OBRA-7 duas rampas soltas dos patamares desciam 1,79 m com o peso próprio e nada avisava: o solver resolve (não é
mecanismo, a laje pende da quina de um pilar) e a flecha se confere só no elemento dimensionado. Um deslocamento assim é
sinal de peça sem o apoio que o projeto prevê, não de flecha a verificar.

A medida é o quanto um ponto da laje ou da viga desce em relação ao ponto dela mesma que menos desce, no caso «PP»: o
recalque da fundação e o encurtamento dos pilares, iguais em toda a peça, não contam. Limite no critério
`analise_deslocamento_absurdo`; no pórtico, dividido por `inercia_lajes`, porque ali as lajes têm a rigidez reduzida da
análise global (NBR 6118, 15.7.3)."""
from __future__ import annotations

from estructo import criterios as cr
from estructo.analitico import contrato as ct

CASO = "PP"
GRELHA, PORTICO = "K3-DESLOCAMENTO", "K2-DESLOCAMENTO"


def diagnosticos(projeto, edificio, snap, resultados, codigo: str = GRELHA) -> tuple[ct.Diagnostico, ...]:
    """Um aviso por laje ou viga acima do limite, com o ponto que mais desce; () sem o caso «PP» ou com o limite em 0."""
    def criterio(chave):
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    limite = criterio("analise_deslocamento_absurdo")
    res = resultados.get(CASO)
    if limite <= 0.0 or res is None:
        return ()
    if codigo == PORTICO:
        limite /= min(1.0, criterio("inercia_lajes")) or 1.0
    nomes = {x.id: x.nome for pav in edificio.pavimentos for x in (*pav.lajes, *pav.vigas)}
    nos: dict[tuple, set] = {}
    for b in snap.barras:
        o = b.origem[0] if b.origem else None
        if o is not None and b.tipo in ("grelha_laje", "grelha_viga", "portico") and o.elemento_id in nomes:
            nos.setdefault((o.elemento_id, o.ocorrencia), set()).update((b.no_i, b.no_j))
    uz = {n: float(v[2]) for n, v in res.deslocamentos.items()}
    piores: dict[str, tuple] = {}
    for (elemento, _oc), dele in nos.items():
        us = [(uz[n], n) for n in dele if n in uz]
        if not us:
            continue
        desce = max(us)[0] - min(us)[0]
        if desce > limite and desce > piores.get(elemento, (0.0, ""))[0]:
            piores[elemento] = (desce, min(us)[1])
    onde = {n.id: n for n in snap.nos} if piores else {}
    return tuple(ct.Diagnostico(
        "aviso", codigo, f"{nomes[e]}: desce {desce * 1000:.0f} mm só com o peso próprio em ({onde[n].x:.2f}; {onde[n].y:.2f}), "
        "em relação ao ponto dela que menos desce; confira os apoios, os esforços e a armadura dela não servem", e)
        for e, (desce, n) in sorted(piores.items(), key=lambda i: (-i[1][0], i[0])))
