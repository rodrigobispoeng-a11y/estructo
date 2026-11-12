"""Ocorrências de colisão (P.4a: classe C1, interpenetração; PLANEJAMENTO 12.2). Sem Qt.

C1: distância entre eixos menor que a soma dos raios envolventes, severidade grave. Exceções pelo papel das barras,
não por tolerância (12.2): estribo × longitudinal e pares declarados em contato (emenda por traspasse, feixe) só contam
quando os diâmetros NOMINAIS se interpenetram (encostar é o esperado). A mesma barra não é comparada consigo.
Uma ocorrência por par de barras, no ponto de menor folga.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import indice

TOL = 1e-9                     # m: encostar exatamente não é interpenetração


@dataclass(frozen=True)
class Ocorrencia:
    classe: str
    severidade: str
    ids: tuple
    ponto: tuple               # meio entre os pontos mais próximos dos eixos
    distancia: float           # m, entre eixos
    limite: float              # m, soma dos raios usada
    mensagem: str


def _contato_esperado(a: b3.Barra3D, b: b3.Barra3D, contatos: set) -> bool:
    return {a.papel, b.papel} == {"estribo", "longitudinal"} or frozenset((a.id, b.id)) in contatos


def interpenetracoes(barras, contatos=(), erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """C1 entre as barras dadas. `contatos`: pares de ids declarados em contato (emenda, feixe)."""
    por_id = {b.id: b for b in barras}
    if len(por_id) != len(barras):
        raise ValueError("ids de barra repetidos")
    pares_contato = {frozenset(p) for p in contatos}
    caps = []
    for b in barras:
        caps += b3.capsulas(b, erro_corda, envolvente=True)
    pior: dict = {}
    for i, j in indice.pares_candidatos(caps):
        ci, cj = caps[i], caps[j]
        if ci.barra == cj.barra:
            continue
        a, b = por_id[ci.barra], por_id[cj.barra]
        if _contato_esperado(a, b, pares_contato):
            # cápsula nominal: raio nominal + a mesma flecha da corda (o que passou do envolvente)
            ri = ci.raio - (a.diametro(True) - a.bitola) / 2000.0
            rj = cj.raio - (b.diametro(True) - b.bitola) / 2000.0
        else:
            ri, rj = ci.raio, cj.raio
        d, p, q = dist.segmentos(ci.a, ci.b, cj.a, cj.b)
        limite = ri + rj
        if d >= limite - TOL:
            continue
        chave = tuple(sorted((a.id, b.id)))
        folga = d - limite
        if chave not in pior or folga < pior[chave][0]:
            # limite declarado sem a flecha: a soma dos raios das barras (nominal ou envolvente)
            nominal = _contato_esperado(a, b, pares_contato)
            lim_barras = (a.diametro(not nominal) + b.diametro(not nominal)) / 2000.0
            d_eixo = d - (limite - lim_barras)          # folga efetiva: a corda desconta a flecha (conservador)
            meio = tuple((p[k] + q[k]) / 2.0 for k in range(3))
            pior[chave] = (folga, Ocorrencia(
                "C1", "grave", chave, meio, d_eixo, lim_barras,
                f"Interpenetração entre {chave[0]} e {chave[1]}: eixos a {d_eixo * 1000:.1f} mm, mínimo "
                f"{lim_barras * 1000:.1f} mm ({'nominal' if nominal else 'envolvente'})."))
    return [o for _, o in sorted(pior.values(), key=lambda x: (x[0], x[1].ids))]
