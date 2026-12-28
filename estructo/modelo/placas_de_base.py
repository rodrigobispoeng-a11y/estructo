"""MET.20l: a placa de base do pilar metálico, com os chumbadores, como a sapata e o bloco a mostram no detalhe (D-3552). Vem da macro «Placa de
base» do 3D; sem ela, ou com o topo da fundação fora do nível dela, o detalhe fica só com o perfil. Sem Qt."""
from __future__ import annotations

from estructo.fundacoes.placa_de_base import Placa

MESMO_NIVEL = 0.005              # m, entre a face do concreto na macro e o topo da fundação


def do_pilar(edificio, pilar, fundacao=None) -> tuple[Placa, ...]:
    """As placas sob o pilar (no treliçado, uma por banzo). `fundacao`: só as que assentam no topo dela."""
    from estructo.modelo.ligacoes_modelo import BASE
    macros = [x for x in getattr(edificio, "ligacoes_metalicas", None) or () if x.tipo == BASE and x.pecas]
    if not macros:
        return ()
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.pecas_de_aco import raio_do_gancho, rosca_do_chumbador
    from estructo.modelo import pecas_soldadas as ps
    from estructo.modelo.conjuntos_metalicos import pilares_trelicados
    if fundacao is not None and abs(float(fundacao.desnivel_topo or 0.0)) > MESMO_NIVEL:
        return ()
    ids = {pilar.id}
    if getattr(edificio, "conjuntos_metalicos", None):
        ids |= next((set(q.ids) for q in pilares_trelicados(edificio)[0] if q.id == pilar.id), set())
    saida = []
    for x in macros:
        chapa = next((c for c in edificio.chapas_metalicas if c.id == x.criadas.get("CH")), None) if x.pecas[0] in ids else None
        grupo = next((g for g in edificio.parafusos_metalicos if g.id == x.criadas.get("CB")), None)
        if chapa is None or grupo is None or not grupo.lugares:
            continue
        saida.append(Placa(tuple(tuple(chapa.ponto(*q)[:2]) for q in chapa.contorno), tuple(tuple(q[:2]) for q in grupo.lugares), float(chapa.espessura),
                           float(grupo.graute), PARAFUSOS[grupo.diametro][0], grupo.diametro, float(grupo.embutimento),
                           float(rosca_do_chumbador(grupo, chapa.espessura)), grupo.tipo, raio_do_gancho(grupo) / 1000 if grupo.tipo == ps.GANCHO else 0.0))
    return tuple(saida)
