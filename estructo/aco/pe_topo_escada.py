"""AS.5c: a placa do pé e a ligação do topo da escada, com as forças do pórtico, e o momento do montante na alma do apoio (D-3639). Sem Qt.

Entradas em mm e kN, salvo nota. As forças são (ao longo da escada, de través, para cima), da longarina sobre o apoio."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.ligacoes_escada import PARABOLT, cordao, placa_rigida
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco

CHUMBADORES = {**PARABOLT, '3/4"': 20.0}
SEM_BORDA = 1000.0                       # mm: o piso de concreto do pé, além da placa (D-3639)


def _do_grupo(antes: str, base: bp.Base, e: bp.EsforcoBase) -> list[Conferencia]:
    saida = [c for _g, _n, c in anc.verificar(base, e)] + [c for _n, c in anc.disposicoes(base) if not c.ok]
    return [Conferencia(f"{antes}: {c.titulo[0].lower()}{c.titulo[1:]}", c.item, c.sd, c.rd, c.unidade, c.maximo, c.passos) for c in saida]


def _base(furos, lados, t, bloco, fck, argamassa, d, embutimento) -> tuple[bp.Base, dict]:
    cat = anc.PARABOLTS[d]
    a = anc.Ancoragem(anc.PARABOLT, d, anc.ACOS[anc.PARABOLT][0], min(cat.hef, embutimento), nrk_p=cat.nrk_p[1], fendilhamento=False)
    nomes = {f"C{k}": q for k, q in enumerate(furos, 1)}
    chumbadores = [bp.Chumbador(k, np.array([*q, 0.0]) / 1000, ("PL",), d, a.hef, a) for k, q in nomes.items()]
    return bp.Base("PL", *lados, t, *bloco, fck, argamassa, bp.ARRUELAS, chumbadores, ancoragem=a), nomes


# ------------------------------------------------------------------------------------------------ pé e topo
def placa_do_pe(f, furos, lados: tuple[float, float], t: float, corte: tuple[float, float], alma: float, perna: float, fw: float, d: float, embutimento: float,
                graute: float, fck: float, aco: Aco) -> list[Conferencia]:
    """`furos`: (ao longo, de través) do centro da placa; `lados` da placa; `corte`: (comprimento, largura) da longarina cortada na horizontal e
    `alma`, a espessura dela. A articulação do pórtico fica no centro da placa."""
    fx, fy, fz = (float(x) for x in f)
    baixo, puxa, v = max(-fz, 0.0), max(fz, 0.0), math.hypot(fx, fy)
    base, nomes = _base(furos, lados, t, (lados[0] + 2 * SEM_BORDA, lados[1] + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), fck, graute, d, embutimento)
    n = len(furos)
    e = bp.EsforcoBase(baixo, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (puxa / n, v / n) for k in nomes}, v, {k: (fx / n, fy / n) for k in nomes})
    linha = 2 * corte[1] + corte[0]                                              # as duas mesas e a alma, um filete só em cada
    saida = [*_do_grupo("Chumbadores do pé", base, e),
             cordao("Solda do pé", 1000 * math.hypot(v, fz) / linha, perna, fw, Passo("F", math.hypot(v, fz), "kN"), Passo("comprimento", linha, "mm"))]
    if baixo > 0.0:
        c = bp.pressao(base, e)
        saida.append(Conferencia("Pressão no concreto do pé", c.item, c.sd, c.rd, c.unidade, passos=c.passos))
        # o maior balanço da placa: ao longo, ou de través, da alma do U até a borda do lado aberto
        m = max((lados[0] - corte[0]) / 2, corte[1] - alma + (lados[1] - corte[1]) / 2)
        saida.append(Conferencia("Flexão da placa do pé", "5.4.2", c.sd * m * m / 2 / 1e3, t * t / 4 * aco.fy / GAMA_A1 / 1e3, "kN·m/m", passos=(
            Passo("σ", c.sd, "MPa"), Passo("balanço", m, "mm"), Passo("t", t, "mm"))))
    if puxa > 0.0:
        b = min(abs(x) - corte[0] / 2 for x, _y in furos)
        if b > 0.0:
            p = min(3.5 * b, lados[1] / 2)
        else:                                                                    # ao lado da longarina: até a ponta da mesa
            b = min(abs(y) - corte[1] / 2 for _x, y in furos)
            p = 2 * min(1.75 * b, lados[0] / 2 - max(abs(x) for x, _y in furos))
        saida.append(placa_rigida("Flexão da placa do pé", t, b, p, d, puxa / n, aco.fu))
    return saida


def pe_com_cantoneiras(f, furos, entre: float, comprimento: float, q, g: float, diametro: str, alma: tuple[float, float, float], d: float, embutimento: float, fck: float,
                       aco: Aco) -> list[Conferencia]:
    """D-4346: as duas cantoneiras `q` do pé, com `comprimento` mm, uma de cada lado da alma, com o furo a `g` da quina nas duas abas. `furos`: os quatro chumbadores (ao longo, de
    través) do meio da ligação; `entre`: os dois parafusos da alma; `alma`: (espessura, fu, do furo ao corte). A articulação do pórtico está no piso para os parafusos e na
    linha deles para os chumbadores: a favor da segurança, cada um leva o momento da força horizontal nos `g` mm."""
    from estructo.aco.fabricacao import PARAFUSOS
    fx, fy, fz = (float(x) for x in f)
    baixo, puxa, v, t = max(-fz, 0.0), max(fz, 0.0), math.hypot(fx, fy), 1000 * q.tw
    db, furo, _porca = PARAFUSOS[diametro]
    n, x, y = len(furos), max(abs(p[0]) for p in furos), max(abs(p[1]) for p in furos)
    # --- os parafusos da alma, em corte duplo; de través, a alma empurra uma cantoneira e puxa a outra
    m = abs(fx) * g
    corte = math.hypot(fx / 2, abs(fz) / 2 + m / entre)
    c = lg.combinados(abs(fy) / 2, corte / 2, db, lg.classe("ASTM A325"))
    passos = (Passo("V", abs(fz), "kN"), Passo("H", abs(fx), "kN"), Passo("de través", abs(fy), "kN"), Passo("altura dos furos", g, "mm"), Passo("entre eles", entre, "mm"))
    saida = [Conferencia("Parafusos do pé", c.item, c.sd, c.rd, "", passos=(*passos, *c.passos))]
    for nome, esp, fu, livre, forca in (("Pressão no furo da cantoneira do pé", t, aco.fu, 1000 * q.b - g - furo / 2, corte / 2),
                                        ("Pressão no furo da longarina no pé", alma[0], alma[1], alma[2] - furo / 2, corte)):
        c = lg.contato(forca, livre, db, esp, fu)
        saida.append(Conferencia(nome, c.item, c.sd, c.rd, passos=c.passos))
    # --- os chumbadores: de través, a cantoneira puxada leva a força toda e gira na quina dela, com o furo de baixo a `g` como o de cima; ao longo da escada, as duas
    # giram, com o concreto apertado na metade da frente ou de trás
    de_lado, ao_longo = abs(fy) * g / g / 2, m / (x + comprimento / 4) / 2
    t_max = puxa / n + de_lado + ao_longo
    aperta = baixo + 2 * (de_lado + ao_longo)
    base, nomes = _base(furos, (comprimento, 2 * (y + 1000 * q.b - g)), t, (comprimento + 2 * SEM_BORDA, 2 * y + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), fck, 0.0, d, embutimento)
    e = bp.EsforcoBase(aperta, (0.0, 0.0), 0.0, 0.0, np.zeros(0),
                       {k: (puxa / n + (de_lado if p[1] > 0 else 0.0) + (ao_longo if p[0] > 0 else 0.0), v / n) for k, p in nomes.items()}, v, {k: (fx / n, fy / n) for k in nomes})
    saida += _do_grupo("Chumbadores do pé", base, e)
    # --- a aba deitada
    if t_max > 0.0:
        b = g - t
        saida.append(placa_rigida("Flexão da cantoneira do pé", t, b, min(1.75 * b, comprimento / 2 - x) + min(1.75 * b, x), d, t_max, aco.fu))
    # de través, a aba em pé puxada pelos parafusos, em balanço da quina
    if abs(fy) > 0.0:
        saida.append(Conferencia("Aba em pé da cantoneira do pé", "5.4.2", abs(fy) * (g - t / 2) / 1000, (comprimento - 2 * (furo + 2.0)) * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
            Passo("de través", abs(fy), "kN"), Passo("braço", g - t / 2, "mm"), Passo("comprimento", comprimento, "mm"), Passo("t", t, "mm"))))
    if aperta > 0.0:
        sigma = bp.pressao_resistente(fck, 1.0)
        c = min(t * math.sqrt(aco.fy / GAMA_A1 / (3 * sigma)), 1000 * q.b - t)               # EN 1993-1-8:2005, 6.2.5(4)
        area = 2 * (t + c) * comprimento
        # as parcelas dos momentos apertam uma cantoneira só, ou uma ponta
        s = 1000 * (baixo / area + 2 * de_lado / (area / 2) + 2 * ao_longo / (area / 4))
        saida.append(Conferencia("Pressão no concreto do pé", "6.6.5", s, sigma, "MPa", passos=(Passo("C", baixo, "kN"), Passo("balanço", c, "mm"), Passo("área", area, "mm²"))))
    return saida


def pe_da_central(f, torcao: float, de_pe: float, furos, lados: tuple[float, float], t: float, corte: tuple[float, float], parede: float, perna: float, fw: float, d: float,
                  embutimento: float, graute: float, fck: float, aco: Aco, na_frente: bool = False) -> list[Conferencia]:
    """D-4347: a placa do pé da longarina central. `torcao` e `de_pe`: kN·m em torno do eixo da escada em planta e da vertical, nos dois sentidos; `furos`: (ao longo, de través) do
    meio dos chumbadores, em duas ou três filas ao longo; `corte`: (comprimento, largura) do tubo cortado na horizontal e `parede`, a espessura dele. A torção puxa os chumbadores de um lado e aperta o concreto
    embaixo da parede do outro, sem contar com a carga que alivia a tração. `na_frente`: a torção entra pelo primeiro degrau, e o chumbador da frente leva a tração sozinho."""
    fx, fy, fz = (float(x) for x in f)
    baixo, puxa, v = max(-fz, 0.0), max(fz, 0.0), math.hypot(fx, fy)
    n, ys = len(furos), [abs(p[1]) for p in furos]
    polar, y = sum(a * a + b * b for a, b in furos), min(ys)
    frente = min(a for a, _b in furos) + 1.0                                     # a fila do meio fica em zero só a menos do arredondamento
    par = 1000 * torcao / (y + corte[1] / 2)                                      # kN, o binário
    base, nomes = _base(furos, lados, t, (lados[0] + 2 * SEM_BORDA, lados[1] + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), fck, graute, d, embutimento)
    saida = []
    for lado in (1.0, -1.0):
        for sinal in (1.0, -1.0):
            vs = {k: (fx / n - sinal * 1000 * de_pe * b / polar, fy / n + sinal * 1000 * de_pe * a / polar) for k, (a, b) in nomes.items()}
            fila = [k for k, (a, b) in nomes.items() if b * lado > 0 and (a < frente or not na_frente)]
            ns = {k: puxa / n + (par / len(fila) if k in fila else 0.0) for k in nomes}
            e = bp.EsforcoBase(baixo + par, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (ns[k], math.hypot(*vs[k])) for k in nomes}, v, vs)
            saida += _do_grupo("Chumbadores do pé", base, e)
    b = y - corte[1] / 2
    ao_longo = sorted({round(p[0], 3) for p in furos})
    # o que cabe a cada furo: até a borda da placa ou até o meio do vão para o vizinho
    divisas = [-lados[0] / 2, *((x + z) / 2 for x, z in zip(ao_longo, ao_longo[1:])), lados[0] / 2]
    leva = min(min(1.75 * b, x - de) + min(1.75 * b, ate - x) for x, de, ate in zip(ao_longo, divisas, divisas[1:]))
    saida.append(placa_rigida("Flexão da placa do pé", t, b, leva, d, max(ns.values()), aco.fu))
    sigma = bp.pressao_resistente(fck, 1.0)
    c = min(t * math.sqrt(aco.fy / GAMA_A1 / (3 * sigma)), (lados[1] - corte[1]) / 2, (corte[1] - 2 * parede) / 2)               # EN 1993-1-8:2005, 6.2.5(4)
    area = (parede + 2 * c) * corte[0]
    saida.append(Conferencia("Pressão no concreto do pé", "6.6.5", 1000 * (baixo / 2 + par) / area, sigma, "MPa", passos=(
        Passo("C", baixo, "kN"), Passo("binário da torção", par, "kN"), Passo("balanço", c, "mm"), Passo("área embaixo de uma parede", area, "mm²"))))
    saida.append(solda_do_tubo("Solda do pé", math.hypot(v, fz), torcao, de_pe, corte, perna, fw))
    return saida


def solda_do_tubo(titulo: str, forca: float, momento: float, torcao: float, corte: tuple[float, float], perna: float, fw: float) -> Conferencia:
    """O filete em volta do tubo cortado, `corte` = (comprimento, largura), com o `momento` que o dobra para os lados e a `torcao` no plano do corte, kN·m."""
    h, b = corte
    q = 1000 * forca / (2 * (h + b)) + 1e6 * momento / (b * h + b * b / 3) + 1e6 * torcao / (2 * b * h)
    return cordao(titulo, q, perna, fw, Passo("F", forca, "kN"), Passo("M", momento, "kN·m"), Passo("T", torcao, "kN·m"), Passo("comprimento", 2 * (h + b), "mm"))


def perna_do_vies(perna: float, t: float, vies: float) -> float:
    """mm: a perna, num canto reto, com a garganta do filete do lado aberto da chapa: a fresta sai dela e o canto abre de 90° para 90° + viés."""
    return max(perna - t * abs(math.tan(vies)), 0.0) * math.cos(math.pi / 4 + abs(vies) / 2) * math.sqrt(2.0) if vies else perna


def topo_no_aco(f, zs: list[float], alto: float, borda: float, da_alma: float, do_eixo: float, t: float, diametro: str, perna: float, fw: float,
                alma: tuple[float, float], viga: tuple[float, float], aco: Aco, vies: float = 0.0) -> list[Conferencia]:
    """A chapa soldada na alma da viga e parafusada na da longarina. `zs`: altura dos furos na chapa de altura `alto`; `borda`: do furo à ponta da
    chapa; `da_alma` e `do_eixo`: do furo à solda e ao eixo da viga, onde o pórtico tem a articulação; `alma`: (espessura, fu) da longarina;
    `viga`: (espessura, fy) da alma da viga. Os parafusos levam o momento até o eixo da viga e a chapa, o deles até a solda: a favor da segurança,
    cada peça trabalha com a articulação do lado oposto a ela. A força de través flete a chapa no lado fraco. `vies`, rad: da alma da viga com o esquadro da chapa,
    que encosta por uma quina: o filete do lado aberto perde a fresta e trabalha num canto obtuso (D-3727)."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, furo, _porca = PARAFUSOS[diametro]
    h, lado, v = (abs(float(x)) for x in f)
    n, meio, classe = len(zs), sum(zs) / len(zs), lg.classe("ASTM A325")
    ip, longe = sum((z - meio) ** 2 for z in zs), max(abs(z - meio) for z in zs)
    m = v * do_eixo
    fv = math.hypot(v / n, h / n + m * longe / ip)
    lf = min(borda, min(zs), alto - max(zs)) - furo / 2
    passos = (Passo("V", v, "kN"), Passo("H", h, "kN"), Passo("braço", do_eixo, "mm"), Passo("parafusos", n))
    c = lg.combinados(lado / n, fv, d, classe)
    saida = [Conferencia("Parafusos do topo", c.item, c.sd, c.rd, "", passos=(*passos, *c.passos))]
    for nome, esp, fu, livre in (("Pressão no furo da chapa do topo", t, aco.fu, lf), ("Pressão no furo da longarina no topo", *alma, borda - furo / 2)):
        c = lg.contato(fv, livre, d, esp, fu)
        saida.append(Conferencia(nome, c.item, c.sd, c.rd, passos=c.passos))
    liquida = t * (alto - n * (furo + 2.0))
    vrd = min(0.6 * aco.fy * t * alto / GAMA_A1, 0.6 * aco.fu * liquida / GAMA_A2) / 1e3
    mc, fraco = v * da_alma / 1e3, lado * da_alma / 1e3
    saida.append(Conferencia("Cortante na chapa do topo", "6.5.5", v, vrd, passos=(Passo("t", t, "mm"), Passo("altura", alto, "mm"), Passo("An", liquida, "mm²"))))
    saida.append(Conferencia("Flexão da chapa do topo", "5.5.1.2", mc / (t * alto * alto / 6 * aco.fy / GAMA_A1 / 1e6) + h / (min(
        aco.fy * t * alto / GAMA_A1, aco.fu * liquida / GAMA_A2) / 1e3) + fraco / (t * t * alto / 6 * aco.fy / GAMA_A1 / 1e6), 1.0, "", passos=(
            Passo("M", mc, "kN·m"), Passo("M no lado fraco", fraco, "kN·m"), Passo("N", h, "kN"), Passo("braço", da_alma, "mm"))))
    abaixo = alto - min(zs)                                                      # a linha dos furos rasga até a borda de cima ou a de baixo: simétrica
    c = lg.rasgamento_em_bloco(v, abaixo * t, (abaixo - (n - 0.5) * (furo + 2.0)) * t, (borda - (furo + 2.0) / 2) * t, aco.fy, aco.fu)
    saida.append(Conferencia("Rasgamento da chapa do topo", c.item, c.sd, c.rd, passos=c.passos))
    # no lado fraco, um filete puxa e o outro aperta, com a espessura da chapa de braço
    q = math.hypot(1000 * v / (2 * alto), 1000 * h / (2 * alto) + 3e6 * mc / alto ** 2 + 1e6 * fraco / (alto * t), 1000 * lado / (2 * alto))
    do_vies = (Passo("fresta", t * abs(math.tan(vies)), "mm"), Passo("perna que vale", perna_do_vies(perna, t, vies), "mm")) if vies else ()
    saida.append(cordao("Solda da chapa do topo", q, perna_do_vies(perna, t, vies), fw, Passo("V", v, "kN"), Passo("H", h, "kN"), Passo("M", mc, "kN·m"),
                        Passo("comprimento", 2 * alto, "mm"), *do_vies))
    normal = h * math.cos(vies) + lado * abs(math.sin(vies))
    # a força que puxa a alma da viga: uma faixa de mesa a mesa, espalhada a 45°, tão larga quanto o vão dela: H·d/4 ≤ d·tw²/4·fy/γa1
    saida.append(Conferencia("Flexão da alma da viga do topo", "5.4.2", normal, viga[0] ** 2 * viga[1] / GAMA_A1 / 1e3, passos=(Passo("tw", viga[0], "mm"), Passo("fy", viga[1], "MPa"))))
    return saida


def topo_no_concreto(f, furos, lados: tuple[float, float], t: float, larg: float, comprimento: float, do_eixo: float, perna: float, fw: float, d: float,
                     embutimento: float, bloco: tuple[float, float, float], fck: float, aco: Aco, vies: float = 0.0,
                     torcao: float = 0.0, momento: float | None = None, tubo: tuple[float, float] | None = None) -> list[Conferencia]:
    """A chapa chumbada na face da viga. `furos`: (altura, de través) do centro da chapa; `larg`: a da longarina; `comprimento` da solda; `do_eixo`:
    da face da viga ao eixo dela, onde o pórtico tem a articulação: o momento até lá puxa a fila de cima ou a de baixo. `f`: (normal à face, ao longo dela, para cima).
    `vies`, rad: da longarina com a normal da face: a articulação fica de lado e a força vertical torce a chapa no plano dela (D-3727). `torcao`: kN·m que a
    longarina central traz nesse plano (D-4347). `momento`, kN·m: o que puxa uma das filas, no lugar do da força vertical até o eixo; `tubo`: de onde a onde ele encosta na
    chapa, na altura, do centro dela: o chumbador acima ou abaixo dele fica mais longe da parede (D-4447)."""
    fx, fy, fz = (float(x) for x in f)
    base, nomes = _base(furos, lados, t, bloco, fck, 0.0, d, embutimento)
    base.em_viga = True
    n, z, saida = len(furos), max(q[0] for q in furos) - min(q[0] for q in furos), []
    m = abs(fz) * do_eixo / 1e3 if momento is None else abs(momento)
    v, torce = math.hypot(fy, fz), abs(fz) * do_eixo * abs(math.tan(vies)) / 1e3 + torcao
    polar = sum(a * a + b * b for a, b in nomes.values())
    for lado, sinal in ((1.0, 1.0), (-1.0, 1.0), *(((1.0, -1.0), (-1.0, -1.0)) if torce else ())):
        vs = {k: (fz / n + sinal * 1000 * torce * b / polar, fy / n - sinal * 1000 * torce * a / polar) for k, (a, b) in nomes.items()}
        fila = {k for k, q in nomes.items() if q[0] * lado > 0}
        ns = {k: max(0.0, max(-fx, 0.0) / n + (1000 * m / z / len(fila) if k in fila else 0.0)) for k in nomes}
        e = bp.EsforcoBase(1000 * m / z, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (ns[k], math.hypot(*vs[k])) for k in nomes}, v, vs)
        saida += _do_grupo("Chumbadores do topo", base, e)
    ft = max(ns.values())
    b = min(abs(q[1]) for q in furos) - larg / 2
    if tubo is not None:
        b = math.hypot(b, max(0.0, *(max(tubo[0] - q[0], q[0] - tubo[1]) for q in furos)))
    saida.append(placa_rigida("Flexão da chapa do topo", t, b, min(1.75 * b, lados[0] / 2 - z / 2) + min(1.75 * b, z / 2), d, ft, aco.fu))
    q = 1000 * math.hypot(v, fx) / comprimento + 6e6 * math.hypot(m, torce) / comprimento ** 2
    return [*saida, cordao("Solda da chapa do topo", q, perna, fw, Passo("F", math.hypot(v, fx), "kN"), Passo("M", m, "kN·m"), *((Passo("torção", torce, "kN·m"),) if torce else ()), Passo("comprimento", comprimento, "mm"))]


# ------------------------------------------------------------------------------------------------ alma do apoio do montante
def alma_sob_a_mesa(m: float, largura: float, entre: float, apoio, aco: Aco) -> Conferencia:
    """O momento do montante passa da mesa para a alma: por flexão da alma, na `largura` em que chega e no que a mesa, torcida, leva para cada lado
    (no máximo o vão `entre` montantes). Mesa: torção plástica do retângulo, 0,6·fy·tf²·(b − tf/3)/2; alma: t²·fu/4 por mm, como em 6.3.5.3."""
    tw, tf, b = 1000 * apoio.tw, 1000 * apoio.tf, 1000 * apoio.b
    da_mesa = 0.6 * aco.fy * tf * tf * (b - tf / 3) / 2 / GAMA_A1 / 1e6
    da_alma = tw * tw * aco.fu / 4 / GAMA_A1 / 1e6                               # kN·m por mm
    rd = min(2 * da_mesa + da_alma * largura, da_alma * entre)
    return Conferencia("Flexão da alma do apoio", "6.3.5.3", m, rd, "kN·m", passos=(
        Passo("Torção de cada lado da mesa", da_mesa, "kN·m"), Passo("alma por metro", 1000 * da_alma, "kN·m/m"), Passo("largura", largura, "mm"), Passo("tw", tw, "mm")))
