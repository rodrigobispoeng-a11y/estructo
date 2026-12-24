"""P.15d3b: armadura adotada × calculada do pilar, pelos ferros do desenho (`conferencia_armadura`).

O detalhe guarda, na criação, o As necessário de cada lance e os estribos que o cálculo pediu.

- As por lance: `pilares.as_necessario` (17.3.5.3.1 e a seção resistente com todas as barras reduzidas pelo mesmo fator). Cada
  ferro do desenho tem de cobrir a parte dele, área × As,nec/As do arranjo: sobra num canto não paga falta no outro.
- O As contínuo não vale quando a conta do lance depende da própria armadura (N-M-1/r e método geral), nem com torção ou com as
  faixas do pilar-parede, que ele não desconta: aí o pedido é o arranjo do cálculo inteiro (conservador).
- Arranque: as barras do pé emendam com as do 1º lance e cobrem o mesmo As.
- Traspasse no topo e no pé do lance e ancoragem do arranque: crescem com a bitola; a barra trocada por uma mais grossa conta pela fração
  do comprimento que tem (9.4.2.5). Menos barras que a 18.4.2.2 pede (uma por vértice, seis no circular) não atende.
- Barra quebrada: as peças valem pela menor delas se ainda cobrem a altura da original com o traspasse do lance.
- Estribos e grampos: taxa por ramo e espaçamento máximo (18.3.3.2 e 18.4.3), na altura toda do lance; a 18.4.3 se refaz
  com as bitolas longitudinais que estão no desenho.

Pilar inclinado (desenho girado), com a armadura do TQS ou com a de partida fica sem a conferência."""
from __future__ import annotations

import math

from estructo.aplicacoes.conferencia_armadura import TOLERANCIA, LinhaConferencia, _area, _arranjo
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf

FOLGA = 0.02               # m: acerto de desenho na ponta da barra
METODOS_FIXOS = ("curvatura", "kappa_iterativo", "kappa_direto")     # a 2ª ordem não depende da armadura (15.8.3.3.2 e 15.8.3.3.3)


def _alturas(f) -> tuple[float, float]:
    ys = [p[1] for p in f.pontos]
    return min(ys), max(ys)


def _as_pedido(r) -> float:
    """Fração do As do arranjo que o cálculo do lance pede (≤ 1)."""
    from estructo.pilares.as_necessario import as_necessario
    t = getattr(r, "transversal", None)
    if (getattr(r, "metodo", "") not in METODOS_FIXOS or getattr(r, "torcao_no_arranjo", None) or getattr(r, "faixas", ())
            or (t is not None and getattr(t, "asl_torcao", 0.0) > 0.0)):
        return 1.0
    a = as_necessario(r.escolha)
    return min(1.0, a.as_nec / a.as_arranjo)


def _estribo_pedido(r, la) -> dict:
    """{por_ramo (cm²/cm), s_max (cm), phi_min} do lance; sem a armadura transversal calculada, o estribo adotado."""
    t = getattr(r, "transversal", None)
    if t is None or getattr(t, "minimo", None) is None or t.phi_t is None:
        return {"por_ramo": 0.0, "s_max": la.s_estribo * 100.0, "phi_min": la.estribo_mm}
    direcoes = [d for c in t.combinacoes for d in ((c.por_ramo_x, c.s_max_x), (c.por_ramo_y, c.s_max_y)) if d[0] > 0.0]
    finas = [phi for phi, _motivo in t.recusadas if phi < t.phi_t]
    return {"por_ramo": max([0.0] + [100.0 * req for req, _s in direcoes]),                      # m²/m → cm²/cm
            "s_max": min([t.minimo.s_max] + [s for _req, s in direcoes]) / 10.0,
            # as mais finas que o cálculo recusou (18.4.3, tabela do escritório) não servem; as outras, sim
            "phi_min": t.phi_t if finas else 0.0}


def exigencias(doc, lances, arm, membros, fracoes: dict) -> dict | None:
    """`aplicacao["exigido"]` do detalhe recém-desenhado. `membros`: de cada pilar do detalhe, os `ResultadoPilar` na ordem dos
    lances; `fracoes`: a conta de cada lance, guardada entre os detalhes dele. None quando o desenho não é o do cálculo."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    niveis = app.get("lances")
    if not niveis or not membros or any(len(m) != len(lances) for m in membros):
        return None
    ferros = rf._ferros(doc)
    saida, estribos, usados = [], {}, set()
    for nv in niveis:
        k = next((k for k, la in enumerate(lances) if abs(la.cota_base - nv["base"]) < 1e-6), None)
        if k is None:
            return None
        la, do_lance = lances[k], [m[k] for m in membros]
        meio = (nv["base"] + nv["topo"]) / 2
        barras = {i: f for i, f in ferros if f.uso == "longitudinal" and f.faixa is None
                  and _alturas(f)[0] < meio < _alturas(f)[1]}
        area = _area(list(barras.values()))
        if any(abs(area - float(r.escolha.secao.area_aco) * 1e4) > 0.01 * area for r in do_lance):
            return None                              # a armadura desenhada não é a do cálculo (partida, TQS)
        for r in do_lance:
            if id(r) not in fracoes:
                fracoes[id(r)] = _as_pedido(r)
        fracao = max(fracoes[id(r)] for r in do_lance)
        minimo = {"retangular": 4, "circular": 6, "L": 6}.get(la.forma, 8)      # vértices; U e T têm 8
        saida.append(_grupo(f"Lance {nv['nivel']}", barras, area * fracao, la, arm, nv["topo"], minimo))
        # a emenda do pé é pela maior bitola dos dois lances (`pilares.armacao`); no lance isolado a barra de baixo não está
        # no desenho, e o comprimento fica o do cálculo
        saida[-1]["pe"] = {"base": float(nv["base"]), "bitola": float(max(la.bitola_mm, lances[max(k - 1, 0)].bitola_mm)),
                           "comum": _emenda_do_pe([f for i, f in ferros if i not in barras], nv["base"])}
        if k + 1 < len(lances):                      # nas esperas a barra para no nível e a de cima é que desce
            saida[-1]["topo"] = {"bitola": float(max(la.bitola_mm, lances[k + 1].bitola_mm)),
                                 "esperas": _descida_das_esperas([f for i, f in ferros if i not in barras], nv["topo"])}
        usados |= set(barras)
        if k == 0:
            pe = {i: f for i, f in ferros if i not in barras and f.uso == "longitudinal" and f.faixa is None
                  and _alturas(f)[0] < nv["base"] - FOLGA and _alturas(f)[1] > nv["base"] + FOLGA}
            if pe:
                saida.append(_grupo("Arranque", pe, area * fracao, la, arm, nv["base"], minimo))
                usados |= set(pe)
        pedidos = [_estribo_pedido(r, la) for r in do_lance]
        pedido = {"por_ramo": max(p["por_ramo"] for p in pedidos), "s_max": min(p["s_max"] for p in pedidos),
                  "phi_min": max(p["phi_min"] for p in pedidos)}
        lados = [x for x0, y0, x1, y1 in la.caixas for x in (x1 - x0, y1 - y0)] or [la.b, la.h]
        nomes: dict[str, int] = {}
        for i, f in ferros:
            if f.faixa is None or i in usados or not nv["base"] - FOLGA <= (f.faixa[0][1] + f.faixa[1][1]) / 2 <= nv["topo"] + FOLGA:
                continue
            fechado = f.tipo == "estribo"
            nome = "estribos" if fechado else "grampos"
            nomes[nome] = nomes.get(nome, 0) + 1
            y0, y1 = sorted((f.faixa[0][1], f.faixa[1][1]))
            camadas = max(1, math.ceil((y1 - y0) / f.faixa[2] - 1e-6))
            estribos[i] = {"rotulo": f"Lance {nv['nivel']}", "s0": y0, "s1": y1, "bitola": float(f.bitola), "espaco_da_ponta": 1,
                           "papel": nome if nomes[nome] == 1 else f"{nome} ({nomes[nome]})", "ramos": 2 if fechado else 1,
                           "por_posicao": max(1, round(fdz.quantidade_total(f) / camadas)),
                           "secao": len(saida) - (2 if k == 0 and pe else 1), "menor_lado": float(min(lados)), **pedido, "por_ramo": pedido["por_ramo"] if fechado else 0.0}
            usados.add(i)
    return {"secoes": saida, "estribos": estribos, "outros": [i for i, _f in ferros if i not in usados], "eixo": 1}


def _grupo(rotulo: str, barras: dict, req: float, la, arm, nivel: float, minimo: int) -> dict:
    """O pedido do lance repartido pelos ferros, na proporção da área de cada um, com a altura e o traspasse deles."""
    total = _area(list(barras.values()))
    trasp = {phi: cm / 100.0 for (phi, trac), cm in arm.traspasses_cm.items() if bool(trac) == bool(la.tracionadas)}
    return {"rotulo": rotulo, "req": float(req), "nivel": float(nivel), "minimo": min(minimo, _quantas(barras.values())),
            "ferros": {i: {"req": float(req * _area([f]) / total), "y0": float(_alturas(f)[0]), "y1": float(_alturas(f)[1]),
                           "bitola": float(f.bitola),
                           "traspasse_phi": float(trasp.get(f.bitola, 0.040 * f.bitola) / f.bitola)}      # m/mm; 40ø sem o valor
                       for i, f in barras.items()}}


def _emenda_do_pe(de_baixo: list, base: float) -> float | None:
    """m: quanto a menor barra que vem de baixo sobe além do nível; None se nenhuma passa por ele."""
    return min((float(_alturas(f)[1] - base) for f in de_baixo if f.uso == "longitudinal" and f.faixa is None
                and _alturas(f)[0] < base - FOLGA and _alturas(f)[1] > base + FOLGA), default=None)


def _descida_das_esperas(de_cima: list, nivel: float) -> float | None:
    """m: quanto a barra do lance de cima que menos desce passa abaixo do nível; None sem esperas no desenho."""
    return min((float(nivel - _alturas(f)[0]) for f in de_cima if f.uso == "longitudinal" and f.faixa is None
                and _alturas(f)[0] < nivel - FOLGA and _alturas(f)[1] > nivel + FOLGA), default=None)


def _quantas(ferros) -> int:
    return sum(fdz.quantidade_total(f) for f in ferros)


def _fracao_do_comprimento(e: dict, sec: dict, pecas: list, de_fora: list) -> float:
    """Com bitola maior que a do cálculo, o traspasse nas duas pontas (no arranque, a ancoragem embaixo) teria de crescer na
    proporção: a barra conta pelo que tem sobre o que precisa (9.4.2.5)."""
    baixo, cima = min(pecas, key=lambda f: _alturas(f)[0]), max(pecas, key=lambda f: _alturas(f)[1])
    topo = sec.get("topo") or {"bitola": e["bitola"], "esperas": None}
    acima, parada = _alturas(cima)[1] - sec["nivel"], e["y1"] - sec["nivel"]
    fr = 1.0
    if cima.bitola > topo["bitola"] + 1e-6:
        razao = topo["bitola"] / cima.bitola
        if parada > FOLGA:
            fr = max(0.0, acima) / parada * razao
        elif "topo" in sec:                           # emenda por esperas, com a barra que desce do lance de cima
            descida = _descida_das_esperas(de_fora, sec["nivel"])
            tem = 1.0
            if descida is not None and topo["esperas"]:
                tem = max(0.0, descida + acima) / (topo["esperas"] + parada)
            fr = tem * razao                          # no lance isolado as esperas não estão no desenho
    if sec["rotulo"] == "Arranque" and baixo.bitola > e["bitola"] + 1e-6:
        fr = min(fr, max(0.0, sec["nivel"] - _alturas(baixo)[0]) / (sec["nivel"] - e["y0"]) * e["bitola"] / baixo.bitola)
    pe = sec.get("pe")
    if pe and baixo.bitola > pe["bitola"] + 1e-6:
        tem = _emenda_do_pe(de_fora, pe["base"])
        tem = 1.0 if tem is None or not pe["comum"] else tem / pe["comum"]
        fr = min(fr, tem * pe["bitola"] / baixo.bitola)
    return min(1.0, fr)


def _que_cobrem(e: dict, dele, novas: list) -> list:
    """As peças que levam a força na altura toda da barra original: ela inteira ou, quebrada, a sequência com o traspasse
    em cada emenda; vazio se alguma parte ficou sem barra."""
    pecas, usadas = ([dele] if dele is not None else []), []
    pecas = sorted(pecas + [f for f in novas if dele is None or f.marca == dele.marca or f.bitola == dele.bitola],
                   key=lambda f: _alturas(f)[0])
    alcance = None
    while alcance is None or alcance < e["y1"] - FOLGA:
        def comeca(f, ate=alcance):
            y = _alturas(f)[0]
            return y <= e["y0"] + FOLGA if ate is None else y <= ate - e["traspasse_phi"] * f.bitola + 0.01
        opcoes = [f for f in pecas if f not in usadas and comeca(f) and (alcance is None or _alturas(f)[1] > alcance + 1e-6)]
        if not opcoes:
            return []
        melhor = max(opcoes, key=lambda f: (f is dele, _alturas(f)[1]))
        usadas.append(melhor)
        alcance = _alturas(melhor)[1]
    return usadas


def _linha_do_lance(por_id: dict, ex: dict, i: int, sec: dict) -> LinhaConferencia:
    do_calculo = {k for s in ex["secoes"] for k in s["ferros"]} | set(ex["estribos"]) | set(ex["outros"])
    novas = [f for k, f in por_id.items() if k not in do_calculo and f.uso == "longitudinal" and f.faixa is None]
    de_fora = [f for k, f in por_id.items() if k not in sec["ferros"]]
    valem, total, pior = [], 0.0, None
    for k, e in sec["ferros"].items():
        pecas = _que_cobrem(e, por_id.get(k), novas)
        for f in pecas:                               # cada peça nova serve a uma barra só
            if f in novas:
                novas.remove(f)
        menor = min(pecas, key=lambda f: _area([f]), default=None)
        adot = 0.0
        if menor is not None:
            adot = _area([menor]) * _fracao_do_comprimento(e, sec, pecas, de_fora)
            valem.append(menor)
            total += adot
        if adot < e["req"] - TOLERANCIA and (pior is None or adot / e["req"] < pior[1] / pior[2]):
            pior = (menor, adot, e["req"])
    linha = LinhaConferencia(f"lance{i}", f"{sec['rotulo']}, barras", _arranjo(valem), total, sec["req"])
    if linha.atende and _quantas(valem) < sec["minimo"]:
        cada = max(_area([f]) / _quantas([f]) for f in valem)
        return LinhaConferencia(linha.chave, f"{linha.descricao} (mínimo de {sec['minimo']})", linha.arranjo, total,
                                cada * sec["minimo"])
    if pior is not None and linha.atende:             # a soma fecha, mas um grupo de barras não
        f, adot, req = pior
        return LinhaConferencia(linha.chave, f"{linha.descricao} (um grupo)", _arranjo([f] if f is not None else []), adot, req)
    return linha


def _com_as_bitolas(por_id: dict, ex: dict, id_: str, e: dict) -> dict:
    """O pedido do estribo com a 18.4.3 das bitolas longitudinais que estão no lance."""
    from estructo.pilares.transversal import estribo_18_4_3
    sec = ex["secoes"][e["secao"]]
    meio = (min(f["y0"] for f in sec["ferros"].values()) + sec["nivel"]) / 2
    phis = [f.bitola for f in por_id.values() if f.uso == "longitudinal" and f.faixa is None
            and _alturas(f)[0] < meio < _alturas(f)[1]]
    if not phis:
        return e
    phi_t = por_id[id_].bitola if id_ in por_id else e["bitola"]
    try:
        s_max = estribo_18_4_3(max(phis), e["menor_lado"], phi_t_mm=phi_t, phi_long_min_mm=min(phis)).s_max
        return dict(e, s_max=min(e["s_max"], s_max / 10.0))
    except ValueError:                                # φt menor que φℓ/4 sem ser do mesmo aço
        return dict(e, s_max=min(e["s_max"], 1.2 * min(phis)), phi_min=max(e["phi_min"], 5.0, max(phis) / 4.0))


def conferir(doc, ex: dict) -> list[LinhaConferencia]:
    """De baixo para cima: em cada lance as barras e depois os estribos e grampos."""
    from estructo.aplicacoes.conferencia_viga import _linha_dos_estribos
    por_id = dict(rf._ferros(doc))
    linhas = []
    for i, sec in enumerate(ex["secoes"]):
        linhas.append(_linha_do_lance(por_id, ex, i, sec))
        linhas += [_linha_dos_estribos(por_id, ex, k, _com_as_bitolas(por_id, ex, k, e)) for k, e in ex["estribos"].items() if e["rotulo"] == sec["rotulo"]]
    return linhas
