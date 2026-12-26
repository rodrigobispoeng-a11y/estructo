"""O topo do pilar pré-moldado que termina num piso de painéis com capa (PRE.23o, D-4108). Sem Qt; m.

A peça acaba na junta, no nível do fundo da capa, que passa por cima dela: as barras da capa das vigas seguem direto e as que saem do pilar dobram
na capa. Vale na peça e nas pranchas. No 3D do edifício o pilar segue até o nível do piso, com o concreto da capa em cima
dele, porque o contorno da laje e o das vigas não o cobrem todo; o cálculo também segue com o lance até o nível do piso, como nas ligações metálicas (MET.28).
"""
from __future__ import annotations

from dataclasses import replace

from shapely.geometry import Point, Polygon

from estructo.modelo import alveolares as al
from estructo.modelo.pre_moldado import e_pre_moldado

ENCOSTA = 0.10                       # m, da seção do pilar ao contorno da laje, que pode parar na face da viga
TOL = 1e-3


def descida(edificio, pilar, prismas) -> float:
    """m, quanto o topo da peça desce para parar no fundo da capa das lajes de painéis que chegam nele. 0 onde ela fica como está: sem capa, com lajes em
    níveis ou de capas diferentes em volta, com outro pilar nascendo em cima, ou com o topo digitado abaixo da junta ou acima do piso."""
    from estructo.geometria.solidos import _desnivel_auxiliar
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.pecas_pre_moldadas import _pre_moldada
    if not prismas or not e_pre_moldado(edificio) or not _pre_moldada(pilar) or pilar.inclinado:
        return 0.0
    ultimo = max(prismas, key=lambda p: p.z1)
    pav = next((p for p in edificio.pavimentos if p.id == ultimo.pavimento_id), None)
    if pav is None or not any(al.e_de_paineis(x) for x in pav.lajes) or getattr(ultimo, "perfil", ""):
        return 0.0
    aqui = Polygon(ultimo.contorno)
    if any(q.nasce_pavimento_id == pav.id and q.id != pilar.id and aqui.distance(Point(q.x, q.y)) < TOL for q in edificio.pilares):
        return 0.0
    em_volta = [x for x in (pt.ler(y, pav.id, ultimo.ocorrencia) for y in pav.lajes)
                if x.contorno and al.e_de_paineis(x) and Polygon(x.contorno).distance(aqui) <= ENCOSTA]
    capas = [float(x.nervura.capa) for x in em_volta]
    if not capas or max(capas) - min(capas) > TOL or any(abs(float(x.rebaixo) + _desnivel_auxiliar(edificio, pav.id, x)) > TOL for x in em_volta):
        return 0.0
    fundo, topo = capas[0], float(pt.ler(pilar, pav.id, ultimo.ocorrencia).desnivel_topo)
    return fundo - topo if -TOL <= topo < fundo - TOL and fundo < ultimo.z1 - ultimo.z0 else 0.0


def na_junta(edificio, pilar, prismas) -> list:
    """Os prismas do pilar com o de cima até o fundo da capa."""
    dz = descida(edificio, pilar, prismas)
    if not dz:
        return prismas
    k = max(range(len(prismas)), key=lambda i: prismas[i].z1)
    return [replace(p, z1=p.z1 - dz) if i == k else p for i, p in enumerate(prismas)]


def solidos(edificio, pilar) -> list:
    """`solidos_do_pilar` da peça, com o topo na junta."""
    from estructo.geometria.solidos import solidos_do_pilar
    return na_junta(edificio, pilar, solidos_do_pilar(edificio, pilar))
