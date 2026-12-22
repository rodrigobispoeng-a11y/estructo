"""CT.4 (D-2543): barras das nervuras transversais que os blocos com calha da laje treliçada formam (CT.3, D-2541). Sem
Qt; m na planta, cm nos trechos.

A seção e as bitolas são as da CT.3 (`aberturas.armar_transversal_do_bloco`: 2 barras embaixo e 2 em cima, uma armadura
para todas as da laje). Aqui saem as posições, uma por nervura, com as regras das outras lajes:
- embaixo: de viga a viga, como o positivo da maciça (`armacao.armar`): até a face externa menos o cobrimento da viga,
  com dobra no apoio extremo, ou até depois da ancoragem na viga comum com a vizinha (D-552); cortadas no shaft;
- em cima: só onde há momento negativo, não de viga a viga. Sobre a viga comum, a barra do negativo de continuidade
  (`armacao.armar_continuidade`, 0,25 do vão para cada lado); na viga de borda, a do negativo de borda. No meio do vão
  não há M− e a nervura não leva estribo, então a barra de cima ali não teria função.
"""
from __future__ import annotations

import dataclasses

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm

TOL = 0.005                        # m: vão entre dois blocos igual a 2 · calha


def coordenadas(cubetas, direcao_vigota: str, calha: float) -> list[tuple[float, float, float]]:
    """[(coordenada ao longo da vigota, t0, t1)] de cada nervura transversal: o meio do vão de 2 · calha entre dois blocos
    seguidos de uma fileira; t0 e t1, das fileiras em que ela aparece."""
    k = 0 if direcao_vigota == "x" else 1
    fileiras: dict = {}
    for c in cubetas:
        u, t = [q[k] for q in c.contorno], [q[1 - k] for q in c.contorno]
        fileiras.setdefault((round(min(t), 3), round(max(t), 3)), []).append((min(u), max(u)))
    achadas: dict = {}
    for (t0, t1), blocos in fileiras.items():
        blocos.sort()
        for (_a, fim), (ini, _b) in zip(blocos, blocos[1:]):
            if abs(ini - fim - 2 * calha) <= TOL:
                achadas.setdefault(round((ini + fim) / 2, 3), []).append((t0, t1))
    return [(c, t0, t1) for c, ts in sorted(achadas.items()) for t0, t1 in sorted(ts)]


def _livres(a: float, b: float, cortes) -> list[tuple[float, float]]:
    """O intervalo [a, b] menos os `cortes` [(c0, c1)]."""
    saida, ini = [], a
    for c0, c1 in sorted(cortes):
        if c1 <= ini or c0 >= b:
            continue
        if c0 > ini:
            saida.append((ini, c0))
        ini = max(ini, c1)
    if ini < b:
        saida.append((ini, b))
    return saida


def _seguidas(coords, passo: float) -> list[list[float]]:
    """As coordenadas em grupos de nervuras vizinhas (a cada `passo`): cada grupo é uma faixa do desenho."""
    grupos: list = []
    for c in sorted(coords):
        if grupos and abs(c - grupos[-1][-1] - passo) <= 2 * TOL:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    return grupos


def _posicoes(modelo, coords, passo: float, a: float, b: float, trechos, n: int, frac: float) -> list:
    """A posição `modelo` nas nervuras `coords`, reta de `a` a `b`, com `n` barras em cada uma. A barra desenhada fica na
    nervura mais perto de `frac` do grupo."""
    d = modelo.direcao
    saida = []

    def pt(u, v):
        return (u, v) if d == "x" else (v, u)
    for g in _seguidas(coords, passo):
        rep = min(g, key=lambda c: abs(c - (g[0] + frac * (g[-1] - g[0]))))
        f0 = modelo.faixas[0]
        faixa = am.Faixa([pt(a, rep), pt(b, rep)], pt((a + b) / 2, g[0]), pt((a + b) / 2, g[-1]), len(g), f0.lado, d,
                         f0.chave)
        saida.append(dataclasses.replace(modelo, espacamento=passo, trechos=list(trechos), faixas=[faixa],
                                         por_nervura=n))
    return saida


def _camada(papel: str, face: str, lado: str, a, phi: float) -> dm.Camada:
    cam = dm.Camada(papel, a.direcao, face, lado, 0.0, a.h, 0.0, 0.0, "")
    cam.bitola, cam.espacamento = phi, 1.0
    return cam


def _armar(painel, par, cam, dobras: dict, avisos: list):
    """A posição e a reta (início, fim) que o motor da maciça dá à camada `cam` no `painel`."""
    arm = am.armar(dm.DimensionamentoLaje(painel, None, par, [cam]), **dobras)
    avisos += [f"nervuras transversais dos blocos: {t}" for t in arm.avisos]
    p = arm.posicoes[0]
    k = 0 if cam.direcao == "x" else 1
    (pa, pb) = p.faixas[0].eixo
    return p, pa[k], pb[k]


def positivas(lp, par, dobras: dict) -> list:
    """As barras de baixo de cada nervura transversal da laje processada `lp`."""
    a = lp.nervura_do_bloco
    k = 0 if a.direcao == "x" else 1
    c_b = par.cobrimento
    cortes = [(v, True) for v in lp.vazios_laje] + [(r, False) for r in lp.nervuras_aberturas]
    saida: list = []
    for painel in lp.paineis_transversais:
        # a perna da dobra pela altura da nervura (a da laje menos a base da vigota)
        alto = dataclasses.replace(painel, h=a.h)
        modelo, r0, r1 = _armar(alto, par, _camada(dm.INFERIOR, dm.INFERIOR, "", a, a.phi_inf), dobras,
                                lp.trelicada.avisos)
        la, lb = painel.lados_da_direcao(a.direcao)
        e0, e1 = painel.eixos(a.direcao)
        if painel.apoios[la].livre:                 # recortada, lado sem viga: um cobrimento para dentro
            r0, modelo.trechos[0] = e0 + c_b, 0
        if painel.apoios[lb].livre:
            r1, modelo.trechos[2] = e1 - c_b, 0
        por_trecho: dict = {}
        for c in _do_painel(lp, painel):
            vaos = _livres(r0, r1, [(min(q[k] for q in v) - (c_b if vazio else 0.0),
                                     max(q[k] for q in v) + (c_b if vazio else 0.0))
                                    for v, vazio in cortes
                                    if min(q[1 - k] for q in v) - a.b / 2 < c < max(q[1 - k] for q in v) + a.b / 2])
            for i, f in vaos:
                if any(i < (t0 + t1) / 2 < f for cc, t0, t1 in lp.transversais_do_bloco if cc == c):
                    por_trecho.setdefault((round(i, 4), round(f, 4)), []).append(c)
        for (i, f), cs in sorted(por_trecho.items()):
            pernas = (modelo.trechos[0] if i <= r0 + TOL else 0, modelo.trechos[2] if f >= r1 - TOL else 0)
            # a reta em cm inteiros: cresce para dentro da viga comum (folga até a face de fora) ou, sem ela, encolhe
            reta = am._cm(f - i)
            if f >= r1 - TOL and painel.apoios[lb].vizinha_id:
                f = i + reta / 100
            elif i <= r0 + TOL and painel.apoios[la].vizinha_id:
                i = f - reta / 100
            else:
                reta = int((f - i) * 100 + 1e-6)
                i, f = (i + f) / 2 - reta / 200, (i + f) / 2 + reta / 200
            saida += _posicoes(modelo, cs, lp.passo_transversais, i, f, [pernas[0], reta, pernas[1]], a.n_inf,
                               0.3 if painel.apoios[la].vizinha_id else 0.6)
    return saida


def _do_painel(lp, painel) -> list[float]:
    """As coordenadas das nervuras transversais que passam no `painel`."""
    f0, f1 = painel.faces("y" if lp.nervura_do_bloco.direcao == "x" else "x")
    e0, e1 = painel.eixos(lp.nervura_do_bloco.direcao)
    return sorted({c for c, t0, t1 in lp.transversais_do_bloco if f0 < c < f1 and e0 < (t0 + t1) / 2 < e1})


def _junto_da_viga(lp, painel, lado: str, c: float) -> bool:
    """A nervura `c` chega à viga do `lado` (o shaft encostado na viga a corta)?"""
    k = 0 if lp.nervura_do_bloco.direcao == "x" else 1
    face = painel.faces(lp.nervura_do_bloco.direcao)[0 if lado.endswith("0") else 1]
    return not any(min(q[1 - k] for q in v) < c < max(q[1 - k] for q in v)
                   and min(abs(q[k] - face) for q in v) < 0.30 for v in lp.vazios_laje)


def negativas(res, par, dobras: dict, fracao: float) -> None:
    """As barras de cima das nervuras transversais do pavimento, em `transversais` da laje que as desenha. Na viga comum,
    uma barra só para as duas lajes, na maior bitola, quando a nervura da vizinha chega no mesmo alinhamento."""
    feitas: dict = {}                               # par de lajes → coordenadas já armadas sobre a viga comum
    lajes = [q for q in sorted(res.lajes.values(), key=lambda q: q.nome)
             if q.nervura_do_bloco is not None and not q.erro]
    for lp in lajes:
        a = lp.nervura_do_bloco
        for painel in lp.paineis_transversais:
            for lado in painel.lados_da_direcao(a.direcao):
                ap = painel.apoios[lado]
                coords = [c for c in _do_painel(lp, painel) if _junto_da_viga(lp, painel, lado, c)]
                if ap.livre or not coords:
                    continue
                if not ap.vizinha_id:
                    if not par.negativo_de_borda:
                        continue
                    cam = _camada(dm.NEGATIVA_BORDA, dm.SUPERIOR, lado, a, a.phi_sup)
                    p, i, f = _armar(painel, par, cam, dobras, lp.avisos)
                    lp.transversais += _posicoes(p, coords, lp.passo_transversais, i, f, p.trechos, a.n_sup, 0.5)
                    continue
                viz = res.lajes.get(ap.vizinha_id)
                if viz is None or viz.painel is None:
                    lp.avisos.append(f"{lado}: nervuras transversais dos blocos sem a barra de cima sobre a viga "
                                     f"{ap.viga} (a vizinha {ap.vizinha} não foi detalhada)")
                    continue
                b = viz.nervura_do_bloco
                mesma = b is not None and b.direcao == a.direcao
                prontas = feitas.setdefault(frozenset((lp.laje_id, viz.laje_id)), [])
                coords = [c for c in coords if not any(abs(c - q) < a.b / 2 for q in prontas)]
                if not coords:
                    continue
                prontas += coords
                cam = _camada(dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR, lado, a,
                              max(a.phi_sup, b.phi_sup) if mesma else a.phi_sup)
                p = am.armar_continuidade(painel, lado, viz.painel, cam, par.cobrimento, dobras["negativo_submultiplo"],
                                          dobras["negativo_minimo_cm"], fracao, dobra_no_vao=False)
                k = 0 if a.direcao == "x" else 1
                (pa, pb) = p.faixas[0].eixo
                lp.transversais += _posicoes(p, coords, lp.passo_transversais, pa[k], pb[k], p.trechos, a.n_sup, 0.3)
