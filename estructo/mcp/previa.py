"""M.2b2 (ADR-0008, 4 e 6): prévia fantasma de uma proposta da IA. Sem Qt.

A diferença é aplicada numa cópia profunda do projeto (com a própria diferença, para os objetos ficarem ligados à
cópia); o modelo aberto não muda. Da cópia saem:
- na planta, por pavimento, os contornos dos elementos criados ou alterados (os mesmos da `figuras_da_planta`, e a
  silhueta dos sólidos de volumetria);
- no 3D, os prismas desses elementos (`solidos_do_elemento`; volumetria pela silhueta entre as cotas exatas);
- os contornos dos apagados, tirados do modelo aberto (antes da mudança).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

Contorno = tuple[tuple[float, float], ...]


@dataclass
class PreviaProposta:
    ids: frozenset[str]                                               # criados e alterados
    apagados: frozenset[str]
    contornos: dict[str, list[Contorno]] = field(default_factory=dict)          # pavimento → contornos novos
    contornos_apagados: dict[str, list[Contorno]] = field(default_factory=dict)  # pavimento → contornos que somem
    prismas: list = field(default_factory=list)

    def contornos_do_pavimento(self, pavimento_id) -> list[Contorno]:
        return self.contornos.get(pavimento_id, [])


def _contornos_da_planta(edificio, ids: frozenset[str]) -> dict[str, list[Contorno]]:
    from estructo.geometria import volumetria as gv
    from estructo.planta import figuras_da_planta
    saida: dict[str, list[Contorno]] = {}
    for pav in edificio.pavimentos:
        lista = [tuple(map(tuple, c)) for f in figuras_da_planta(edificio, pav.id)
                 if f.elemento_id in ids and f.camada == "ativo" for c in f.contornos]
        lista += [tuple(map(tuple, c)) for obj in getattr(pav, "volumetria", ()) if obj.id in ids
                  for c in gv.projecao_planta(obj)]
        if lista:
            saida[pav.id] = lista
    return saida


def _prismas(edificio, ids: frozenset[str]) -> list:
    from estructo.geometria import volumetria as gv
    from estructo.geometria.solidos import Prisma, solidos_do_elemento
    prismas = [p for i in sorted(ids) for p in solidos_do_elemento(edificio, i)]
    for pav in edificio.pavimentos:
        for obj in getattr(pav, "volumetria", ()):
            if obj.id not in ids:
                continue
            if obj.tipo == "Composto":                    # N.5: a silhueta tem furos e partes soltas; vai o sólido
                prismas += gv.solidos_da_volumetria(edificio, obj, pav.id)[:1]
                continue
            _x0, _y0, z0, _x1, _y1, z1 = gv.caixa_envolvente(obj, pav.cota)
            for k, c in enumerate(gv.projecao_planta(obj)):
                prismas.append(Prisma(f"{obj.id}:{pav.id}:0:{k}", obj.id, "Volumetria", pav.id, 0,
                                      tuple(map(tuple, c)), z0=z0, z1=z1))
    return prismas


def previa_da_diferenca(projeto, dif) -> PreviaProposta:
    """A prévia da diferença `dif` sobre o projeto aberto, sem mudar nada nele."""
    from estructo.modelo.comandos import aplicar
    ids = frozenset(e.id for e in (*dif.criados, *dif.alterados))
    apagados = frozenset(e.id for e in dif.apagados)
    original = next((e for e in projeto.edificios if e.id == dif.edificio_id), None)
    copia, dif_copia = copy.deepcopy((projeto, dif))
    edificio = next((e for e in copia.edificios if e.id == dif.edificio_id), None)
    if edificio is None or original is None:
        return PreviaProposta(ids, apagados)
    try:
        aplicar(edificio, dif_copia)
    except Exception as erro:  # noqa: BLE001 - a diferença não cabe no modelo atual: sem prévia, nada muda
        from estructo.modelo.comandos import ComandoRecusado
        raise ComandoRecusado(f"a proposta não se aplica ao modelo atual ({type(erro).__name__})") from erro
    return PreviaProposta(ids, apagados, _contornos_da_planta(edificio, ids),
                          _contornos_da_planta(original, apagados), _prismas(edificio, ids))
