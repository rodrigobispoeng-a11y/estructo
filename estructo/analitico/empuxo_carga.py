"""VI.12 EMP.2 (D-2274): a carga de empuxo solta (`modelo.elementos.CargaEmpuxo`) nos pilares do pórtico.

Regra de repartição medida em duas rodadas-sonda no programa de referência (13/12/2026, EST-EMPUXO-SONDA e SONDA2;
números no repositório privado), que fecha todos os casos medidos com 3 casas:

1. recebem a carga os pilares cuja seção (a face) fica a até `DISTANCIA_MAXIMA` da linha, de qualquer lado dela, e cuja
   projeção na linha encosta no trecho carregado (D-4081, OBRA-9: o pilar 0,87 m além da ponta fica de fora, e o que
   acaba 15 mm antes dela também; o que só encosta na ponta entra). Se nenhum encosta, valem todos os que estão perto;
2. os elegíveis são ordenados pela projeção do centro na linha;
3. a largura do pilar interno é a metade da distância (centro a centro) a cada vizinho;
4. a do pilar de ponta é a metade da distância ao vizinho mais a metade da dimensão do pilar ao longo da linha;
5. as larguras são escaladas para somar o comprimento da linha (o trecho da linha além dos pilares é repartido na
   proporção); um pilar só leva a linha toda.

A pressão (permanente + acidental, somadas num caso só, como a referência faz) varia linearmente da cota da planta da
base à da planta do topo. Em cada barra do lance do pilar a carga horizontal por metro de altura é p(z)·L·wᵢ/Σw, na
direção que se afasta do aterro (o aterro fica à esquerda de quem anda do 1º ao 2º ponto). O contrato do pórtico só tem
carga distribuída uniforme e vertical (`_com_cargas` soma só a componente z), então a carga trapezoidal vira forças
concentradas: a barra é dividida em partes de até `PASSO` e cada parte leva a resultante do trapézio dela no centroide
(resultante e momento exatos em cada parte; Beer e Johnston, *Mechanics of Materials*, cargas distribuídas, 5.3).

Diferenças conhecidas: numa parede da OBRA-9, a parte do pilar da ponta (circular, com o centro 5 cm além do fim da
linha) foi somada ao vizinho dele. Na 1ª sonda um pilar com o centro na ponta da linha (e a linha passando por dentro dele) ficou de
fora na referência; esta regra o inclui (não há caso medido que explique a exclusão)."""
from __future__ import annotations

import math
from collections import defaultdict

from estructo.analitico import contrato as ct
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos as sol
from estructo.modelo.ids import ordem_estavel

DISTANCIA_MAXIMA = 1.00      # m: da face do pilar à linha de empuxo (sonda 2: face a 1,00 entra, a 1,05 não)
PASSO = 0.50                 # m: tamanho máximo das partes da barra (forças concentradas)
TOL_DIST = 1e-6
TOL_PONTA = 0.005            # m: folga para a projeção do pilar encostar na ponta da linha (D-4081)


def nome_do_caso(caso: int) -> str:
    """Caso 1 = o caso «Empuxo» (mesmo nome do empuxo do muro integrado, permanente); os demais casos independentes,
    «Empuxo 2», «Empuxo 3»… (cada um combina separadamente)."""
    from estructo.analitico import empuxo_muro as em
    return em.EMPUXO if int(caso or 1) <= 1 else f"{em.EMPUXO} {int(caso)}"


def distancia_poligono_segmento(poligono, a, b) -> float:
    """Menor distância entre a seção (polígono) e o segmento a-b: 0 quando se tocam ou o segmento entra no polígono."""
    if pg.ponto_no_poligono(a, poligono) != pg.FORA or pg.ponto_no_poligono(b, poligono) != pg.FORA:
        return 0.0
    arestas = list(zip(poligono, (*poligono[1:], poligono[0])))
    if any(pg.segmentos_se_tocam(a, b, p, q) for p, q in arestas):
        return 0.0
    d = min(pg.distancia_ponto_segmento(v, a, b) for v in poligono)
    return min(d, *(pg.distancia_ponto_segmento(e, p, q) for p, q in arestas for e in (a, b)))


def larguras(pilares: list[tuple[float, float]], comprimento: float) -> list[float]:
    """Larguras (m de linha) dos pilares elegíveis, na ordem dada: `pilares` = [(t, extensão)], t a projeção do centro
    na linha e extensão a dimensão do pilar ao longo dela, já ordenados por t. Regras 3 a 5 do módulo."""
    n = len(pilares)
    if n == 0:
        return []
    if n == 1:
        return [comprimento]
    w = []
    for i, (t, ext) in enumerate(pilares):
        if i == 0:
            w.append((pilares[1][0] - t) / 2 + ext / 2)
        elif i == n - 1:
            w.append((t - pilares[i - 1][0]) / 2 + ext / 2)
        else:
            w.append((pilares[i + 1][0] - pilares[i - 1][0]) / 2)
    soma = math.fsum(w)
    return [comprimento * x / soma for x in w] if soma > 0 else [comprimento / n] * n


def _cota_da_planta(edificio, pav_id: str):
    for inst in edificio.instancias():
        if inst.pavimento_id == pav_id:
            return inst
    return None


def cargas_de_empuxo(edificio, snap: ct.AnalysisSnapshot, diag: list | None = None) -> list:
    """Forças concentradas da carga de empuxo nas barras dos lances dos pilares (regra do módulo). Avisos em `diag`:
    EMP-SEM-PILAR quando nenhum pilar fica a até 1 m da linha."""
    from estructo.analitico.cargas import _Geometria
    diag = diag if diag is not None else []
    geo = _Geometria(snap)
    z_no = {n.id: n.z for n in snap.nos}
    barras = defaultdict(list)                       # pilar → [(barra, z do meio)]
    for b in snap.barras:
        if b.tipo == "portico" and b.origem and b.origem[0].papel == "barra" and b.origem[0].motivo == "lance_pilar":
            barras[b.origem[0].elemento_id].append((b, (z_no[b.no_i] + z_no[b.no_j]) / 2))
    prismas = {p.id: sol.solidos_do_pilar(edificio, p) for p in sorted(edificio.pilares, key=ordem_estavel)}
    nomes = {p.id: p.nome for p in edificio.pilares}
    so_no_trecho = next((float(p.valor) for p in snap.parametros if p.chave == "empuxo_pilar_no_trecho"), 0.0) >= 0.5
    saida = []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        for c in sorted(getattr(pav, "cargas_empuxo", ()) or (), key=ordem_estavel):
            topo, base = _cota_da_planta(edificio, pav.id), _cota_da_planta(edificio, c.pavimento_base_id)
            if topo is None or base is None or len(c.pontos) != 2:
                continue
            zb, zt = base.cota, topo.cota
            (xa, ya), (xb, yb) = (tuple(map(float, q)) for q in c.pontos)
            comp = math.hypot(xb - xa, yb - ya)
            if comp <= TOL_DIST or zt - zb <= pg.TOL:
                continue
            u = ((xb - xa) / comp, (yb - ya) / comp)
            n = (u[1], -u[0])                        # à direita de a→b: afasta do aterro (que fica à esquerda)
            pb, pt = c.g_base + c.q_base, c.g_topo + c.q_topo

            def pressao(z):
                return pb + (pt - pb) * (z - zb) / (zt - zb)

            def elegiveis(z):
                lista = []
                for pid, prs in prismas.items():
                    pr = next((q for q in prs if q.z0 - pg.TOL < z < q.z1 + pg.TOL), None)
                    if pr is None or distancia_poligono_segmento(pr.contorno, (xa, ya), (xb, yb)) > \
                            DISTANCIA_MAXIMA + TOL_DIST:
                        continue
                    proj = [(x - xa) * u[0] + (y - ya) * u[1] for x, y in pr.contorno]
                    cx, cy = pg.centroide(pr.contorno)
                    encosta = max(proj) >= -TOL_PONTA and min(proj) <= comp + TOL_PONTA
                    lista.append(((cx - xa) * u[0] + (cy - ya) * u[1], max(proj) - min(proj), nomes[pid], pid, encosta))
                if so_no_trecho:                                                      # D-4081
                    lista = [e for e in lista if e[4]] or lista
                lista.sort(key=lambda e: (round(e[0], 9), e[2]))
                return {e[3]: w for e, w in zip(lista, larguras([(e[0], e[1]) for e in lista], comp))}

            caso = nome_do_caso(c.caso)
            origem = (ct.OrigemAnalitica(c.id, c.revisao, "carga", None, topo.indice, 1, "empuxo"),)
            recebeu = False
            cache: dict = {}
            for pid in prismas:
                for b, zm in sorted(barras.get(pid, []), key=lambda e: geo.ordem(e[0].id)):
                    if not (zb - pg.TOL < zm < zt + pg.TOL):
                        continue
                    chave = round(zm, 6)
                    if chave not in cache:
                        cache[chave] = elegiveis(zm)
                    w = cache[chave].get(pid)
                    if not w:
                        continue
                    a, d, lb = geo.trecho(b.id)
                    if lb <= 0.0 or abs(d[2] - a[2]) <= pg.TOL:
                        continue
                    z0, z1 = max(min(a[2], d[2]), zb), min(max(a[2], d[2]), zt)
                    if z1 - z0 <= pg.TOL:
                        continue
                    partes = max(1, math.ceil((z1 - z0) / PASSO - 1e-9))
                    for k in range(partes):
                        za, zz = z0 + (z1 - z0) * k / partes, z0 + (z1 - z0) * (k + 1) / partes
                        p1, p2 = pressao(za), pressao(zz)
                        if p1 + p2 <= 0.0:
                            continue
                        f = (p1 + p2) / 2 * (zz - za) * w                     # kN: resultante do trapézio
                        zc = za + (zz - za) * (p1 + 2 * p2) / (3 * (p1 + p2))  # centroide do trapézio
                        pos = (zc - a[2]) / (d[2] - a[2]) * lb
                        saida.append(ct.CargaConcentrada(ct.id_curto("EP", caso, b.id, c.id, k), caso, b.id,
                                                         ct.arred(pos), (ct.arred(f * n[0]), ct.arred(f * n[1]), 0.0),
                                                         (0.0, 0.0, 0.0), origem))
                        recebeu = True
            if not recebeu:
                diag.append(ct.Diagnostico("aviso", "EMP-SEM-PILAR", f"carga de empuxo {c.nome or ''}: nenhum pilar a "
                                           f"até {DISTANCIA_MAXIMA:.2f} m da linha; a carga não entra no pórtico",
                                           c.id))
    return saida
