"""P.6h7b (D-684 2, D-685): as reações das lajes que travam a cortina de estacas integrada, como carga horizontal no
pórtico do edifício (decisão do Eng. Rodrigo de 28/11/2026: «Reações como carga nas lajes»; a cortina segue calculada
isolada, com as fases do app, `cortinas.dimensionamento`).

Para cada trecho da linha e cada laje da fase final (`resumo.fases[final].reacoes` do motor do MuroCalc, item 8.37 e
8.38 do app): a força na laje é F = Rk_m · L (kN), com Rk_m a reação característica por metro (kN/m; positiva = a laje
escora a cortina, comprimida) e L o comprimento do trecho, na direção normal à linha, do lado contido para o lado
escavado (a cortina empurra a laje para a escavação). A resultante passa no meio do trecho (reação uniforme ao longo
dele).

Como entra no pórtico (D-685, decidido pelo Eng. Rodrigo em 28/11/2026, «Corpo rígido nas vigas e pilares»):
- com diafragma por nó mestre na planta (Q3 (a), `portico_diafragma_mestre_escravo` ou topo de muro travado): força e
  momento de transporte no mestre, M_z = (x − x_m)·F_y − (y − y_m)·F_x;
- sem diafragma (P16, o padrão): a laje como corpo rígido no plano, repartida pelos nós das vigas e dos pilares da
  planta: F_i = F/n + M_c·(−(y_i − y_c), x_i − x_c)/Σr², com c o centro dos n nós e M_c o momento da resultante em
  torno dele; ΣF_i = F e ΣM_c,i = M_c exatos (estática, equivalência de forças num corpo rígido).
Caso de carga: `Empuxo` (o empuxo da cortina já soma a sobrecarga no terreno contido, como no app; aviso).
"""
from __future__ import annotations

import math
from collections import defaultdict

from estructo.analitico import contrato as ct

TOL_COTA = 1e-3


def _fase_final(analise: dict):
    fases = (analise.get("resumo") or {}).get("fases") or []
    finais = [f for f in fases if f.get("final")]
    return finais[-1] if finais else (fases[-1] if fases else None)


def _direcao(a, b, lado_contido: str) -> tuple[float, float, float]:
    """(ux, uy, L): o unitário do lado contido para o escavado e o comprimento do trecho a→b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ex, ey = dx / L, dy / L
    esquerda = (-ey, ex)                          # normal à esquerda do sentido do primeiro para o último ponto
    s = -1.0 if lado_contido == "Esquerdo" else 1.0
    return s * esquerda[0], s * esquerda[1], L


def forcas_da_cortina(edificio, cortina, projeto, diag) -> list[tuple[float, float, float, float, float]]:
    """(cota, x, y, Fx, Fy) por trecho e laje (kN, m), ou [] quando a cortina não é travada pelas lajes."""
    from estructo.fundacoes.cortinas import dimensionamento as dc
    from estructo.modelo import cortinas as mc
    try:
        if not dc.lajes_da_cortina(edificio, cortina):
            return []
    except ValueError:
        return []
    nome = cortina.nome or "Cortina"
    r = dc.dimensionar_cortina(edificio, cortina, projeto)
    if r.erro:
        diag.append(ct.Diagnostico("erro", "P6H7-CORTINA-REACOES", f"cortina {nome}: sem as reações das lajes no "
                                   f"pórtico, o cálculo da cortina falhou ({r.erro})", cortina.id))
        return []
    topo = mc.cota_do_topo(cortina, dc._pavimento(edificio, cortina).cota)
    trechos = mc._trechos([(float(x), float(y)) for x, y in cortina.pontos])
    saida = []
    for (a, b), t in zip(trechos, r.trechos):
        fase = _fase_final(t.analise)
        reacoes = (fase or {}).get("reacoes") or []
        if not reacoes or any(x.get("Rk_m") is None for x in reacoes):
            diag.append(ct.Diagnostico("erro", "P6H7-CORTINA-REACOES", f"cortina {nome}, {t.nome}: a fase final não "
                                       "tem equilíbrio; reações das lajes fora do pórtico", cortina.id))
            continue
        ux, uy, L = _direcao(a, b, cortina.lado_contido)
        xm, ym = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        for x in reacoes:
            if x.get("tipo") != "laje":
                continue
            F = float(x["Rk_m"]) * L
            saida.append((topo - float(x["cota"]), xm, ym, F * ux, F * uy))
    return saida


def _nos_da_planta(snap, pav, ocorrencia, cota) -> list[str]:
    """Os nós das vigas da ocorrência e os dos pilares na cota da planta (onde a laje encosta no pórtico)."""
    vigas = {v.id for v in pav.vigas}
    z = {n.id: n.z for n in snap.nos}
    nos = set()
    for b in snap.barras:
        if b.tipo != "portico" or not b.origem or b.origem[0].papel != "barra":
            continue
        o = b.origem[0]
        if o.motivo == "trecho_viga" and o.elemento_id in vigas and o.ocorrencia == ocorrencia:
            nos |= {b.no_i, b.no_j}
        elif o.motivo == "lance_pilar":
            nos |= {n for n in (b.no_i, b.no_j) if abs(z[n] - cota) <= TOL_COTA}
    return sorted(nos)


def repartir(nos_xy: dict[str, tuple[float, float]], x: float, y: float, fx: float, fy: float) -> dict:
    """{nó: (Fx, Fy)}: a força (fx, fy) em (x, y) repartida nos nós de um corpo rígido no plano, estaticamente
    equivalente (soma das forças e momento em torno do centro iguais aos da força)."""
    n = len(nos_xy)
    xc = sum(p[0] for p in nos_xy.values()) / n
    yc = sum(p[1] for p in nos_xy.values()) / n
    mc_ = (x - xc) * fy - (y - yc) * fx
    r2 = sum((p[0] - xc) ** 2 + (p[1] - yc) ** 2 for p in nos_xy.values())
    saida = {}
    for no, (xi, yi) in nos_xy.items():
        gx, gy = fx / n, fy / n
        if r2 > 1e-12:
            gx += -mc_ * (yi - yc) / r2
            gy += mc_ * (xi - xc) / r2
        saida[no] = (gx, gy)
    return saida


def cargas_das_cortinas(projeto, edificio, snap: ct.AnalysisSnapshot, diag) -> list[ct.CargaNodal]:
    """As cargas nodais (caso `Empuxo`) das lajes que travam as cortinas integradas, por planta e ocorrência."""
    from estructo.analitico import empuxo_muro as em
    cortinas = [(p, c) for p in edificio.pavimentos for c in getattr(p, "cortinas", ()) or () if c.integrado]
    if not cortinas:
        return []
    pavs = {p.id: p for p in edificio.pavimentos}
    insts = [i for i in edificio.instancias() if getattr(pavs[i.pavimento_id], "tipo", "") != "Fundação"]
    mestres = {(d.planta_id, d.ocorrencia): d.mestre for d in snap.diafragmas}
    xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    acumulado: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0] * 6)
    origens: dict[tuple[str, str], ct.OrigemAnalitica] = {}
    alguma = []
    for _pav, c in sorted(cortinas, key=lambda pc: pc[1].id):
        for cota, x, y, fx, fy in forcas_da_cortina(edificio, c, projeto, diag):
            inst = next((i for i in insts if abs(i.cota - cota) <= TOL_COTA), None)
            if inst is None:
                diag.append(ct.Diagnostico("erro", "P6H7-CORTINA-REACOES", f"cortina {c.nome}: sem planta na cota "
                                           f"{cota:.2f} para a reação da laje", c.id))
                continue
            pav = pavs[inst.pavimento_id]
            origem = ct.OrigemAnalitica(c.id, 0, "carga", None, inst.indice, 1, "reacao_laje_cortina")
            mestre = mestres.get((pav.id, inst.indice))
            if mestre is not None:
                xm, ym, _ = xyz[mestre]
                partes = {mestre: (fx, fy, (x - xm) * fy - (y - ym) * fx)}
            else:
                nos = _nos_da_planta(snap, pav, inst.indice, inst.cota)
                if not nos:
                    diag.append(ct.Diagnostico("erro", "P6H7-CORTINA-REACOES", f"cortina {c.nome}: a planta "
                                               f"{inst.nome} não tem viga nem pilar no pórtico para receber a reação "
                                               "da laje", c.id))
                    continue
                partes = {no: (gx, gy, 0.0) for no, (gx, gy) in
                          repartir({n: xyz[n][:2] for n in nos}, x, y, fx, fy).items()}
            for no, (gx, gy, mz) in partes.items():
                acc = acumulado[(c.id, no)]
                acc[0] += gx
                acc[1] += gy
                acc[5] += mz
                origens[(c.id, no)] = origem
            alguma.append(c.nome)
    saida = [ct.CargaNodal(ct.id_curto("N", cid, no, em.EMPUXO), em.EMPUXO, no,
                           (ct.arred(v[0]), ct.arred(v[1]), 0.0), (0.0, 0.0, ct.arred(v[5])), (origens[(cid, no)],))
             for (cid, no), v in sorted(acumulado.items())]
    for nome in sorted(set(alguma)):
        diag.append(ct.Diagnostico("aviso", "P6H7-CORTINA-REACOES", f"cortina {nome}: as reações das lajes que a "
                                   "travam (fase final, empuxo em repouso com a sobrecarga do terreno contido) entram "
                                   "no pórtico como carga horizontal no caso Empuxo; a cortina segue calculada isolada "
                                   "(P.6h7, D-684; repartição na planta, D-685)"))
    return saida
