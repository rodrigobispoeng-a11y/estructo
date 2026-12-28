"""AS.5e: a torção que a força no corrimão causa na viga de concreto em que o guarda-corpo metálico se apoia (D-3725). Sem Qt; kN e m.

A força horizontal da NBR 6120 no alto do guarda-corpo torce a viga até o eixo dela. É torção de equilíbrio (NBR 6118:2023, 17.5.1.2): entra no T de cada combinação de
ELU, nos dois sentidos, e daí no dimensionamento."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.cargas.forca_no_corrimao import sugestao
from estructo.vigas import entrada as en
from estructo.vigas import esforcos as esf


def torques(edificio, viga_id: str, eixo) -> list[tuple[float, float]]:
    """[(posição no eixo em planta, kN·m)], sem ponderar, dos montantes na viga; vazia quando o piso a segura."""
    from estructo.modelo import conjuntos_metalicos as cj
    macros = [c for c in getattr(edificio, "conjuntos_metalicos", None) or () if c.tipo == cj.GUARDA_CORPO and viga_id in c.base]
    if not macros:
        return []
    from estructo.cargas.forca_no_corrimao import montantes
    from estructo.modelo.ligacoes_modelo import dos_perfis
    barras, cortes, saida = {b.id: b for b in edificio.barras_metalicas}, dos_perfis(edificio), []
    for c in macros:
        v = cj.conferir(cj.GUARDA_CORPO, c.parametros)
        if v["piso_segura"]:
            continue
        for m in montantes(edificio, c, barras, cortes).lista:
            if m.apoio is None or m.apoio.id != viga_id or m.apoio.perfil:
                continue
            a, d = m.apoio.a, m.apoio.b - m.apoio.a
            topo = np.array(m.barra.fim, float)
            no_eixo = a + float((topo - a) @ d) / float(d @ d) * d
            saida.append((_posicao(topo, eixo), v["horizontal"] * m.leva * float(np.linalg.norm(topo - no_eixo))))
    return saida


def _posicao(p, eixo) -> float:
    """m ao longo da poligonal `eixo`, em planta, do ponto dela mais perto de `p`."""
    melhor, anda = (math.inf, 0.0), 0.0
    for a, b in zip(eixo, eixo[1:]):
        a, b = np.array(a[:2], float), np.array(b[:2], float)
        L = float(np.linalg.norm(b - a))
        if L > 1e-9:
            t = min(max(float((p[:2] - a) @ (b - a)) / L, 0.0), L)
            melhor = min(melhor, (float(np.linalg.norm(a + t * (b - a) / L - p[:2])), anda + t))
            anda += L
    return melhor[1]


def torcao(vaos, cargas, x: float) -> float:
    """|T| (kN·m) em `x` da viga com as `cargas` [(posição, kN·m)] no mesmo sentido. As faces dos pilares seguram o giro; a viga ou outra peça que serve de apoio
    pode segurar ou ceder, e fica o pior. Entre dois apoios que seguram, a torção divide-se pela distância, com a mesma inércia; além do último, vai toda a ele."""
    apoios = [(vaos[0].apoio_esq, -math.inf, vaos[0].s0), *((a.apoio_dir or b.apoio_esq, a.s1, b.s0) for a, b in zip(vaos, vaos[1:])), (vaos[-1].apoio_dir, vaos[-1].s1, math.inf)]
    apoios = [q for q in apoios if q[0] is not None]
    if any(de < x < ate for _a, de, ate in apoios):          # dentro do apoio, as faces dele
        return max(torcao(vaos, cargas, p) for _a, de, ate in apoios if de < x < ate for p in (de, ate) if math.isfinite(p))

    def ate_o_pilar(lista):
        saida = []
        for a, p in lista:
            saida.append(p)
            if a.tipo == en.PILAR:
                return saida
        return [*saida, None]                                # sem pilar deste lado, pode não haver quem segure
    antes = ate_o_pilar([(a, ate) for a, _de, ate in reversed(apoios) if ate <= x + 1e-9])
    depois = ate_o_pilar([(a, de) for a, de, _ate in apoios if de >= x - 1e-9])
    maior = 0.0
    for e in antes:
        for d in depois:
            if e is None and d is None:
                continue
            dentro = [(s, m) for s, m in cargas if (e is None or s > e + 1e-6) and (d is None or s < d - 1e-6)]
            reacao = 0.0 if e is None else sum(m for _s, m in dentro) if d is None else sum(m * (d - s) for s, m in dentro) / (d - e)
            maior = max(maior, *(abs(reacao - sum(m for s, m in dentro if s < x + folga)) for folga in (-1e-9, 1e-9)))          # dos dois lados do montante
    return maior


def somar(esforco: esf.EsforcoViga, vaos, cargas, gama: float) -> esf.EsforcoViga:
    """O esforço com a torção das `cargas` no T de cada diagrama de ELU, no sentido que ele já tem."""
    if not cargas or not vaos:
        return esforco

    def com(d):
        if d.tipo != esf.ELU:
            return d
        t = d.t or (0.0,) * len(d.x)
        return replace(d, t=tuple(float(a + math.copysign(gama * torcao(vaos, cargas, x), a)) for x, a in zip(d.x, t)))
    return replace(esforco, diagramas=tuple(com(d) for d in esforco.diagramas))


def aplicar(projeto, edificio, viga, vp) -> bool:
    """Se há torção do guarda-corpo na viga. Soma a torção ao esforço de `vp`, já com a entrada pronta, e diz na memória quanto foi."""
    achadas = torques(edificio, viga.id, vp.entrada.eixo)
    if not achadas:
        return False
    from estructo import criterios as cr
    gama = float(cr.valor_efetivo("gama_f", projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    k = 1.0 / math.cos(vp.entrada.inclinacao) if vp.entrada.inclinacao else 1.0
    cargas = [(s * k, m) for s, m in achadas]
    vp.esforco = somar(vp.esforco, vp.entrada.vaos, cargas, gama)
    maior = gama * max(torcao(vp.entrada.vaos, cargas, x) for v in vp.entrada.vaos for x in (v.s0, v.s1))
    vp.avisos.append(f"torção do guarda-corpo no dimensionamento: até {maior:.2f} kN·m (NBR 6118, 17.5.1.2; D-3725)".replace(".", ",", 1))
    if vp.entrada.lajes_lado:
        vp.avisos.append(sugestao("laje", vp.nome))
    else:
        vp.avisos.append("flexão de lado da força no guarda-corpo sem verificação: não há laje encostada na viga (D-3725)")
    if _dobra_sem_pilar(vp.entrada, k):
        vp.avisos.append("a viga muda de direção sem pilar no canto: a torção do guarda-corpo num trecho vira flexão do outro, e essa parte não está na conta (D-3725)")
    return True


def _dobra_sem_pilar(entrada, k: float) -> bool:
    """`k`: da planta para a verdadeira grandeza, em que estão os vãos."""
    eixo, anda = [np.array(p[:2], float) for p in entrada.eixo], 0.0
    eixo = eixo[:1] + [q for p, q in zip(eixo, eixo[1:]) if np.linalg.norm(q - p) > 1e-6]
    pilares = [(a.s1, b.s0) for a, b in zip(entrada.vaos, entrada.vaos[1:]) if (a.apoio_dir or b.apoio_esq) is not None and (a.apoio_dir or b.apoio_esq).tipo == en.PILAR]
    for a, b, c in zip(eixo, eixo[1:], eixo[2:]):
        u, v = b - a, c - b
        anda += float(np.linalg.norm(u))
        if abs(u[0] * v[1] - u[1] * v[0]) > 0.05 * np.linalg.norm(u) * np.linalg.norm(v) and not any(de - 1e-3 <= anda * k <= ate + 1e-3 for de, ate in pilares):
            return True
    return False
