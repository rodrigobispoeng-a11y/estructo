"""PRE.13d: a armadura única do pilar pré-moldado e as bainhas da armadura da capa em «Ferros em 3D», no IFC e no Viewer. Sem Qt.

Eixos (m) da peça: origem no centro da seção, x ao longo de b, y ao longo de h, z da ponta de baixo para cima. O documento guarda as medidas
(`dados`), e `colocar` monta as barras delas. A bainha não é aço da peça: fica fora da colisão e do resumo de ferros."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.colisao import alca_3d as a3
from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp

BAINHA = "bainha"                       # uso da `Barra3D` e da `BarraIFC`
PAREDE_BAINHA = 0.0005                  # m, da chapa corrugada
COR_BAINHA = (0.36, 0.44, 0.52)
OPACIDADE_BAINHA = 0.75
LADOS_BAINHA = 24
NO_MEIO = 0.03                          # m do eixo do pilar: o grampo que abraça a barra do meio da face
PERTO = 0.05                            # m, na altura: as barras que o grampo pode encontrar


def dados(p) -> dict:
    """O que o documento guarda da `peca_pre_moldada_armadura.PilarArmado`, em tipos simples."""
    from estructo.aplicacoes.pilar_desenho import ACO_FERRO
    a, estribo = p.armada, p.estribo
    d = {"nome": p.peca.nome, "b": round(a.dados.b, 6), "h": round(a.dados.h, 6), "comprimento": a.dados.comprimento, "cobrimento": a.dados.cobrimento,
         "arranjo": [a.arranjo.nx, a.arranjo.ny], "bitola": a.arranjo.bitola_mm, "estribo_mm": estribo.bitola_mm,
         "aco_estribo": ACO_FERRO[p.lance.aco_estribo], "barras": [[k, b.inicio, b.comprimento_cm] for k, b in enumerate(a.barras, 1)],
         "faixas": [[f.s0, f.s1, f.quantidade, f.cinta_mm] for f in a.faixas], "marca_estribo": estribo.numero,
         "grampos": [[g.numero, g.medidas_cm[0], g.quantidade] for g, _n in p.grampos],
         "em_toda_barra": any(g.em_toda_barra for g, _n in p.grampos),
         "bainhas": [list(x) for x in p.peca.bainhas]}
    if p.esperas:
        d |= {"esperas": [[e.u, e.v, e.eixo, e.sentido, e.phi, e.embutida, e.altura, e.aba] for e in p.esperas], "marca_esperas": p.marca_das_esperas}
    if a.alca is not None:                                              # PRE.23g
        x = a.alca
        d["alca"] = {"lugar": a.dados.fases[0].apoio, "phi": x.phi, "desce": x.desce, "perna": x.perna, "fora": a.alcas_fora}
    if p.cinta is not None:
        from estructo.aplicacoes.peca_pre_moldada_armadura import _aco_da_cinta
        d |= {"marca_cinta": p.cinta.numero, "aco_cinta": ACO_FERRO[_aco_da_cinta(p.cinta)]}
    return d


def _niveis(d: dict) -> list[tuple[float, float | None]]:
    """[(z do eixo do estribo, bitola da cinta ou None)], a quantidade de cada faixa por igual nela; só a de cima leva o do fim."""
    saida = []
    for k, (s0, s1, n, cinta) in enumerate(d["faixas"]):
        fim = k == len(d["faixas"]) - 1
        passo = (s1 - s0) / max(n - 1 if fim else n, 1)
        saida += [(s0 + i * passo, cinta) for i in range(n)]
    return saida


def bainhas(d: dict) -> list[b3.Barra3D]:
    """Uma por bainha, de face a face do pilar, com o diâmetro interno."""
    saida = []
    for k, (s, eixo, posicao, diametro) in enumerate(d.get("bainhas") or (), 1):
        meia, lado = (d["b"] / 2, posicao - d["h"] / 2) if eixo == "u" else (d["h"] / 2, posicao - d["b"] / 2)
        pontas = [(t, lado, s) if eixo == "u" else (lado, t, s) for t in (-meia, meia)]
        saida.append(b3.Barra3D(f"Bainha ø{diametro * 1000:.0f}#{k}", tuple(pontas), bitola=diametro * 1000.0, uso=BAINHA, papel=BAINHA, marca=None,
                                elemento=d["nome"]))
    return saida


def _alcas(d: dict, barras, contatos=()) -> tuple[list[b3.Barra3D], list[b3.Barra3D]]:
    """(barras, alças): as duas na face −y, a da fôrma que mostra as alças, com o laço ao longo do pilar, no meio dela ou ao lado do furo de
    levantamento. O estribo ou grampo que ainda encontra uma delas sobe ou desce o preciso (D-4539), como na viga (PRE.23q)."""
    if not d.get("alca"):
        return list(barras), []
    meia, fora, c = d["h"] / 2, d["alca"]["fora"], d["cobrimento"]

    def em_pe(b, **campos):
        return replace(b, pontos=tuple((y, meia - z, x) for x, y, z in b.pontos), **campos)
    deitadas = [replace(b, pontos=tuple((z, x, meia - y) for x, y, z in b.pontos)) for b in barras]
    alcas = a3.colocar(d["alca"], [(fora, False, 1.0), (-fora, True, -1.0)], d["comprimento"], d["h"], deitadas, d["nome"])
    afastadas = a3.afastar_estribos(alcas, deitadas, d["comprimento"], contatos,
                                    lambda b, x: c <= x - b.diametro() / 2000.0 and x + b.diametro() / 2000.0 <= d["comprimento"] - c)
    alcas = [em_pe(b, sai_por=(0.0, -1.0, 0.0, meia)) for b in alcas]
    barras = [b if nova is antes else em_pe(nova) for b, antes, nova in zip(barras, deitadas, afastadas)]
    return _grampos_do_outro_lado(barras, alcas, contatos), alcas


def _grampos_do_outro_lado(barras, alcas, contatos) -> list[b3.Barra3D]:
    """O grampo da barra do meio da face que corre onde está o gancho de uma alça passa a abraçar a barra pelo outro lado, se ali ficar livre."""
    from estructo.colisao import ocorrencias as oc
    saida, contatos = list(barras), tuple(contatos)
    for k, g in enumerate(saida):
        if g.papel != "estribo" or g.fechada or len(g.pontos) != 2 or not oc.interpenetracoes([g, *alcas], contatos):
            continue
        eixo = 0 if abs(g.pontos[0][0] - g.pontos[1][0]) < 1e-9 else 1
        if abs(g.pontos[0][eixo]) > NO_MEIO:
            continue
        outro = replace(g, pontos=tuple(tuple(-v if i == eixo else v for i, v in enumerate(p)) for p in g.pontos))
        perto = [*alcas, *(b for b in saida if b.id != g.id and min(p[2] for p in b.pontos) < g.pontos[0][2] + PERTO and max(p[2] for p in b.pontos) > g.pontos[0][2] - PERTO)]
        if not any(g.id in o.ids for o in oc.interpenetracoes([outro, *perto], contatos)):
            saida[k] = outro
    return saida


def colocar(d: dict, pilar: str | None = None) -> tuple[list, list, set, list, list]:
    """(barras, concreto, contatos esperados, sólidos só de vista, bainhas). `pilar`: o id do pilar do grupo de que saem os consolos; sem ele, o
    primeiro."""
    from estructo.colisao import consolo_no_pilar as c3p
    from estructo.colisao.colocacao import _grampos_da_camada, _sinal
    from estructo.desenho.barra import pino_minimo
    from estructo.pilares.armacao import LanceArmacao
    from estructo.pilares.arranjos import ArranjoRetangular
    b, h, c, (nx, ny), phi = d["b"], d["h"], d["cobrimento"], d["arranjo"], d["bitola"]
    por_pilar = d.get("consolos") or {}
    consolos = por_pilar.get(pilar, []) if pilar is not None else next(iter(por_pilar.values()), [])
    # as barras são retas: o estribo ou a cinta mais grossa as recua na peça toda (`armar_dimensionado`), e o laço do consolo também
    mais_grosso, aco_grosso = max([(d["estribo_mm"], d["aco_estribo"]), *((f[3], d["aco_cinta"]) for f in d["faixas"] if f[3]), (c3p.bitola_do_laco(consolos), "50A")])
    posicoes = ArranjoRetangular(nx, ny, phi).barras(b, h, cobrimento=c, estribo_mm=mais_grosso)
    f, ft = phi / 1000.0, d["estribo_mm"] / 1000.0
    pino = pino_minimo(d["estribo_mm"], d["aco_estribo"], "estribo") or 0.0
    rd, rl = (pino_minimo(mais_grosso, aco_grosso, "estribo") or 0.0) / 2000.0, f / 2
    na_dobra = max(0.0, rd - (rd - rl) / math.sqrt(2.0) - rl) if rd > rl else 0.0     # a de canto assenta na dobra do estribo (D-383)
    n_x = 4 + 2 * max(nx - 2, 0)
    barras, contatos, contador = [], set(), {}

    def nova(marca: int, pontos, bitola: float, aco: str, **campos):
        contador[marca] = contador.get(marca, 0) + 1
        barras.append(b3.Barra3D(f"N{marca}#{contador[marca]}", tuple(pontos), bitola=bitola, aco=aco, marca=marca, elemento=d["nome"], **campos))
        return barras[-1]
    for k, q in enumerate(posicoes):
        canto, na_face_x = k < 4, k < n_x
        x, y = (q.x - _sinal(q.x) * na_dobra, q.y - _sinal(q.y) * na_dobra) if canto else (q.x, q.y)
        anterior = None
        for n, (marca, inicio, comprimento) in enumerate(d["barras"]):
            # a emendada fica ao lado, para dentro da face, e volta à posição na seguinte
            fora = f * (n % 2)
            px, py = (x - (_sinal(x) or 1.0) * fora, y) if na_face_x else (x, y - (_sinal(y) or 1.0) * fora)
            atual = nova(marca, ((px, py, inicio), (px, py, inicio + comprimento / 100.0)), phi, "50A")
            if anterior is not None:
                contatos.add(frozenset((anterior.id, atual.id)))
            anterior = atual
    lance = LanceArmacao(d["nome"], 0.0, d["comprimento"], b, h, len(posicoes), phi, d["estribo_mm"], 0.15, arranjo=(nx, ny))
    if d.get("em_toda_barra"):
        em_pe = sorted({round(q.x, 9) for q in posicoes[4:n_x]})
        deitados = sorted({round(q.y, 9) for q in posicoes[n_x:]})
    else:
        em_pe, deitados = _grampos_da_camada(lance, c, mais_grosso)
    por_medida = {round(m, 1): n for n, m, _q in d["grampos"]}
    de_dentro = [(z0, z0 + cm / 100.0) for n, (_m, z0, cm) in enumerate(d["barras"]) if n % 2]
    pino_est = max(pino, phi)

    def niveis_com(ferros) -> tuple[list, int]:
        return c3p.niveis_livres(_niveis(d), c3p.ocupado(ferros, b, h, c),
                                 *(lambda cinta, tem=tem: 1.15 * (((cinta or 0.0) / 2000.0 or ft / 2) + (ft if tem else 0.0)) for tem in (deitados, em_pe)))
    dos_consolos, misulas, encostos = c3p.colocar(consolos, list(barras), lambda ferros: niveis_com(ferros)[1])
    contatos |= encostos
    niveis, _sem = niveis_com(dos_consolos)
    alto = d["comprimento"] - c
    for z, cinta in niveis:
        bitola, marca, aco = (cinta, d["marca_cinta"], d["aco_cinta"]) if cinta else (d["estribo_mm"], d["marca_estribo"], d["aco_estribo"])
        fe = bitola / 1000.0
        z = min(max(z, c + fe / 2 + (ft if deitados else 0.0)), alto - fe / 2 - (ft if em_pe else 0.0))
        ex, ey = b / 2 - c - fe / 2, h / 2 - c - fe / 2
        est = nova(marca, ((-ex, -ey, z), (ex, -ey, z), (ex, ey, z), (-ex, ey, z)), bitola, aco, uso="estribo", fechada=True, papel="estribo",
                   pino=max(pino_est, pino_minimo(bitola, aco, "estribo") or 0.0))
        salto = (fe + ft) / 2
        for vs, medida, zg, em_x in ((em_pe, h, z + salto, False), (deitados, b, z - salto, True)):
            for v in vs:
                # onde passa a barra emendada, o grampo abraça as duas pelo lado de dentro
                dupla = any(z0 - ft <= zg <= z1 + ft for z0, z1 in de_dentro)
                lado = v - _sinal(v) * ((f + ft) / 2 + (f if dupla else 0.0))
                m = medida / 2 - c - ft / 2
                g = nova(por_medida[round((medida - 2 * c) * 100.0, 1)],
                         ((-m, lado, zg), (m, lado, zg)) if em_x else ((lado, -m, zg), (lado, m, zg)), d["estribo_mm"], d["aco_estribo"],
                         uso="estribo", papel="estribo")
                contatos.add(frozenset((g.id, est.id)))
    for marca, _m, quantidade in d["grampos"]:
        if contador.get(marca, 0) != quantidade:
            raise ValueError(f"N{marca}: {contador.get(marca, 0)} grampos no 3D e {quantidade} na prancha")
    for u, v, eixo, sentido, phi_e, embutida, altura, aba in d.get("esperas") or ():      # como fica na obra, já dobrada
        x, y, topo = u - b / 2, v - h / 2, d["comprimento"]
        ponta = (x + sentido * aba, y, topo + altura) if eixo == "u" else (x, y + sentido * aba, topo + altura)
        nova(d["marca_esperas"], ((x, y, topo - embutida), (x, y, topo + altura), ponta), phi_e, "50A", sai_por=(0.0, 0.0, 1.0, topo))
    concreto = [hp.Prisma(d["nome"], ((-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)), d["comprimento"], cobrimento=c, papel="pilar")]
    barras += dos_consolos
    tubos = bainhas(d)
    todas, alcas = _alcas(d, [*barras, *tubos], contatos)
    barras = [*todas[:len(barras)], *alcas]
    concreto += misulas
    vista = [cn._solido(f"{d['nome']}:{x.id}", d["nome"], BAINHA, cn.tubo(x, lados=LADOS_BAINHA), COR_BAINHA, OPACIDADE_BAINHA) for x in tubos]
    return barras, concreto, contatos, vista, tubos
