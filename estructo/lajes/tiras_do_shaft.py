"""CT.9 (D-2545): armadura de baixo das tiras maciças ao lado dos shafts da laje treliçada, as que a grelha leva
(`trelicada.tiras_dos_shafts`). Sem Qt; m na planta, cm nos trechos.

Como no FAP do TQS V26 (EST-OP-TRE-SHAFT), cada tira é uma faixa com o momento da barra mais carregada dela na grelha, na
seção retangular b × h da tira, com a mínima. As barras correm a tira toda, de bloco a bloco (ou até a face de fora da
viga), um cobrimento para dentro, com dobra nas pontas: a tira acaba na nervura que a recebe, onde não cabe a ancoragem reta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.lajes import aberturas as ab
from estructo.lajes import armacao as am
from estructo.lajes import colapso as cl
from estructo.lajes import dimensionamento as dm
from estructo.lajes import estribos_do_shaft as eds
from estructo.lajes import trelicada as tl

ENTRE_BARRAS_MAX = 0.20            # m: distância máxima entre as barras da tira (20.1, laje maciça)
LARGURA_UMA_BARRA = 0.10           # m: a tira mais estreita que isto leva uma barra só
BITOLA_FOLGADA = 12.5              # mm: acima dela, antes mais uma barra


@dataclass
class TiraDoShaft:
    """Uma tira maciça ao longo das vigotas, com a armadura dela."""
    direcao: str
    tira: tuple                    # (t0, t1) m, na transversal das vigotas
    vao: tuple                     # (s0, s1) m, ao longo delas: de bloco (ou shaft) a bloco, ou o eixo da viga
    ao_lado: bool                  # passa ao lado do shaft
    armadura: ab.ArmaduraNervura   # Md, V e As da tira inteira
    posicao: am.PosicaoLaje


def _quantas(b: float) -> int:
    return 1 if b < LARGURA_UMA_BARRA else max(2, math.ceil(b / ENTRE_BARRAS_MAX - 1e-9))


def _dimensionar(b: float, h: float, comprimento: float, esforcos, par, estribos: bool = False, como_tqs: bool = False) -> ab.ArmaduraNervura:
    """A tira b × h com os esforços dela: a menor quantidade de barras com bitola até `BITOLA_FOLGADA`, se couber mais uma. Com
    `estribos` (CT.10), a tira que passa de VRd1 leva barras que bastem para os grampos na distância entre ramos."""
    n = _quantas(b)
    a = ab.armar_nervura(b, h, comprimento, *esforcos, par.fck, par.cobrimento, fyk=par.fyk, n=n)
    while a.phi_inf > BITOLA_FOLGADA and cl.cabe(n + 1, BITOLA_FOLGADA, b):
        n += 1
        a = ab.armar_nervura(b, h, comprimento, *esforcos, par.fck, par.cobrimento, fyk=par.fyk, n=n)
    if estribos and a.vd > a.vrd1 + 1e-9:
        mais = eds.barras_dos_estribos(n, b, h, a.vd, par, a.phi_inf, como_tqs)
        if mais > n:
            a = ab.armar_nervura(b, h, comprimento, *esforcos, par.fck, par.cobrimento, fyk=par.fyk, n=mais)
    return a


def _painel_da_tira(paineis, k: int, centro: float, meio: float):
    """O retângulo da laje (mais de um na recortada) em que a tira corre: o que tem o meio das barras dela, ou o mais perto."""
    def fora(p):
        (s0, s1), (t0, t1) = ((p.x0, p.x1), (p.y0, p.y1))[::1 if k == 0 else -1]
        return max(t0 - centro, centro - t1, 0.0) + max(s0 - meio, meio - s1, 0.0)
    return min(paineis, key=fora)


def armar(proc, paineis, direcao: str, cubetas, furos, par, largura: float, estribos: bool = False,
          como_tqs: bool = False) -> list[TiraDoShaft]:
    """As tiras da laje dos `paineis` (os retângulos dela, na recortada) que têm barra na grelha `proc`, armadas. `furos`: os contornos que a grelha viu; `largura`:
    a da vigota (critério `lajes_trelicada_largura_vigota`), que divide as tiras em barras."""
    k = 0 if direcao == "x" else 1
    snap, laje_id = proc.snapshot, paineis[0].laje_id
    esforcos = ab.esforcos_das_barras(proc, laje_id, direcao)
    barras = []                    # (id, transversal, início, fim)
    for b in snap.barras:
        if b.id in esforcos:
            p, q = snap.no(b.no_i), snap.no(b.no_j)
            p, q = (p.x, p.y), (q.x, q.y)
            barras.append((b.id, p[1 - k], min(p[k], q[k]), max(p[k], q[k])))
    grupos: dict = {}              # a mesma tira física → as barras em que ela se divide
    nos_blocos = {(*v, *q) for *_p, v, q in tl.pontas_nos_furos(cubetas, direcao, furos)}      # D-2735: uma barra por tira
    tiras = tl.tiras_dos_shafts(cubetas, direcao, furos, largura, nos_blocos=nos_blocos)
    if nos_blocos:                 # com o critério da D-2553 desligado, a grelha tem as da D-2545
        tiras += [t for t in tl.tiras_dos_shafts(cubetas, direcao, furos, largura)
                  if all(abs(t["eixo"] - q["eixo"]) > 2e-3 or t["vao"] != q["vao"] for q in tiras)]
    for t in tiras:
        ids = [i for i, c, a, z in barras if abs(c - t["eixo"]) < 2e-3
               and t["vao"][0] - 0.05 < (a + z) / 2 < t["vao"][1] + 0.05]
        if ids:
            grupos.setdefault((t["tira"], t["vao"]), []).append((t, ids))
    trecho = {b: (a, z) for b, _c, a, z in barras}
    saida = []
    for ((t0, t1), vao), partes in sorted(grupos.items()):
        n = len(partes)
        ids = {i for _t, q in partes for i in q}
        pior = ab.envoltoria(esforcos[i] for i in ids)
        painel = _painel_da_tira(paineis, k, (t0 + t1) / 2, (min(trecho[i][0] for i in ids) + max(trecho[i][1] for i in ids)) / 2)
        e0, e1 = painel.eixos(direcao)
        lados = painel.lados_da_direcao(direcao)
        pontas = []
        for s, e, lado, fora in ((vao[0], e0, lados[0], -1), (vao[1], e1, lados[1], 1)):
            ap = painel.apoios[lado]
            if math.isinf(s):      # chega à viga: até a face de fora menos o cobrimento, como o positivo da maciça
                pontas.append((e, e - fora * par.cobrimento if ap.livre else e + fora * (ap.b / 2 - ap.cobrimento)))
            else:
                pontas.append((s, s - fora * par.cobrimento))
        (s0, i), (s1, f) = pontas
        if math.isinf(vao[0]) or math.isinf(vao[1]):        # o M− do apoio é do negativo da laje: aqui, o da outra metade
            a0, a1 = (s0 if not math.isinf(vao[0]) else (s0 + s1) / 2), (s1 if not math.isinf(vao[1]) else (s0 + s1) / 2)
            neg = ab.envoltoria(ab.esforcos_das_barras(proc, laje_id, direcao, ids,
                                                       lambda q, u0=a0, u1=a1: u0 - 1e-6 <= q[k] <= u1 + 1e-6).values())[1]
            pior = (pior[0], neg, pior[2])
        a = _dimensionar(t1 - t0, painel.h, s1 - s0, [n * v for v in pior], par, estribos, como_tqs)
        a.direcao = direcao
        a.retangulo = [(s0, t0), (s1, t0), (s1, t1), (s0, t1)] if k == 0 else [(t0, s0), (t1, s0), (t1, s1), (t0, s1)]
        reta = int((f - i) * 100 + 1e-6)
        meio, c = (i + f) / 2, (t0 + t1) / 2
        i, f = meio - reta / 200, meio + reta / 200
        perna = int(math.floor((painel.h - 2 * par.cobrimento) * 100 + 1e-6))
        a.c_barra_cm = reta + 2 * perna

        def pt(u, t):
            return (u, t) if k == 0 else (t, u)
        faixa = am.Faixa([pt(i, c), pt(f, c)], pt(meio, c), pt(meio, c), 1, direcao=direcao)
        saida.append(TiraDoShaft(direcao, (t0, t1), (s0, s1), partes[0][0]["ao_lado"], a, am.PosicaoLaje(
            0, dm.INFERIOR, dm.INFERIOR, direcao, a.phi_inf, t1 - t0, [perna, reta, perna], [faixa], por_nervura=a.n_inf)))
    return saida


def avisos(tiras) -> list[str]:
    """Um aviso só para o cortante das tiras, com a pior; os da flexão, um por tira."""
    saida = [f"tira maciça ao lado do shaft: {t}" for x in tiras for t in x.armadura.avisos if "VRd1" not in t]
    acima = [x.armadura for x in tiras if x.armadura.vd > x.armadura.vrd1 + 1e-9 and not x.armadura.estribada]
    if acima:
        p = max(acima, key=lambda a: a.vd / a.vrd1)
        saida.append(f"tiras maciças ao lado do shaft: VSd > VRd1 (19.4.1) em {len(acima)} de {len(tiras)}, a pior com "
                     f"{p.b * 100:.0f}×{p.h * 100:.0f} cm, VSd = {p.vd:.2f} kN e VRd1 = {p.vrd1:.2f} kN: pede estribo")
    return saida


def repor_em_cima(tiras, reforcos, as_tela: float, bitola_min: float) -> list[str]:
    """O M− das tiras no meio do vão (pequeno; o do apoio é do negativo da laje) que passa da tela da capa vai para o reforço
    da face do shaft mais perto, que corre na mesma direção e passa pelo vão dela (hipótese: a tira e o reforço estão no mesmo
    maciço). Avisos, também da tira sem reforço que passe por ela."""
    faltas: dict = {}
    saida = []

    def comum(r, x) -> float:
        a, z = sorted(p[1 - k] for p in r.eixo)
        return min(z, x.vao[1]) - max(a, x.vao[0])
    for x in tiras:
        k = 1 if x.direcao == "x" else 0
        falta = x.armadura.as_sup - as_tela * x.armadura.b
        if falta <= 0:
            continue
        perto = [j for j, r in enumerate(reforcos) if r.direcao == x.direcao and comum(r, x) > 0.01]
        if not perto:
            saida.append(f"tira maciça ao lado do shaft: M- = {abs(x.armadura.md_neg):.2f} kN·m pede {falta:.2f} cm² em cima, além "
                         "da tela, e nenhum reforço de shaft passa por ela")
        else:
            j = min(perto, key=lambda j: (round(abs(reforcos[j].eixo[0][k] - sum(x.tira) / 2), 3), -comum(reforcos[j], x)))
            faltas[j] = max(faltas.get(j, 0.0), falta)      # as tiras antes e depois do shaft não se somam
    for j, falta in faltas.items():
        r = reforcos[j]
        r.as_nec += falta
        r.n, r.phi = ab.barras_do_reforco(r.as_nec, max(bitola_min, r.phi))
        if r.n * dm.area_barra(r.phi) < r.as_nec - 1e-9:
            saida.append(f"abertura: o reforço da face {r.face} pede {r.as_nec:.2f} cm² e {r.n} φ{r.phi:g} têm "
                         f"{r.n * dm.area_barra(r.phi):.2f} cm²")
    return saida
