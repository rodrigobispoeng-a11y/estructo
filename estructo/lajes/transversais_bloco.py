"""CT.4 (D-2543): barras das nervuras transversais que os blocos com calha da laje treliçada formam (CT.3, D-2541). Sem
Qt; m na planta, cm nos trechos.

A seção é a da CT.3 e cada nervura tem a armadura dela, 2 barras embaixo e 2 em cima (CT.6, D-2544:
`aberturas.armar_transversais_do_bloco`). Aqui saem as posições, com as regras das outras lajes; nervuras seguidas com a
mesma barra formam uma faixa:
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
from estructo.lajes.aberturas import JUNTO_DA_VIGA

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


def _posicoes(modelo, coords, passo: float, a: float, b: float, trechos, n: int, frac: float,
              meio: float | None = None) -> list:
    """A posição `modelo` nas nervuras `coords`, reta de `a` a `b`, com `n` barras em cada uma. A barra desenhada fica na
    nervura mais perto de `frac` do grupo; no grupo antes do `meio` da laje, de 1 − `frac` (do lado de dentro, longe da
    viga ao lado, onde passa a linha da distribuição do negativo da outra direção)."""
    d = modelo.direcao
    saida = []

    def pt(u, v):
        return (u, v) if d == "x" else (v, u)
    for g in _seguidas(coords, passo):
        fr = 1 - frac if meio is not None and (g[0] + g[-1]) / 2 < meio - TOL else frac
        rep = min(g, key=lambda c: abs(c - (g[0] + fr * (g[-1] - g[0]))))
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


def _cortes(lp, k: int, c: float, b: float, cobrimento: float = 0.0) -> list[tuple[float, float]]:
    """[(início, fim)] ao longo da nervura `c` (largura `b`) dos shafts, com o `cobrimento` de cada lado, e das nervuras
    transversais deles."""
    # CT.10 (D-2546): a que só encosta na nervura do shaft, com o eixo fora dela, passa inteira ao lado, como na grelha do TQS
    todos = [(v, cobrimento, b / 2) for v in lp.vazios_laje] + [(r, 0.0, 0.0) for r in lp.nervuras_aberturas]
    return [(min(q[k] for q in v) - folga, max(q[k] for q in v) + folga) for v, folga, meia in todos
            if min(q[1 - k] for q in v) - meia < c < max(q[1 - k] for q in v) + meia]


def trechos(lp, direcao: str, b: float) -> list[tuple[float, float, float, bool, bool]]:
    """[(coordenada, início, fim, início em viga, fim em viga)] de cada nervura transversal da laje, de eixo a eixo das
    vigas, cortada nos shafts; só os trechos com bloco dos dois lados (a sobra entre a viga e o shaft é maciça)."""
    k = 0 if direcao == "x" else 1
    saida = []
    for painel in lp.paineis_transversais:
        e0, e1 = painel.eixos(direcao)
        em_viga = [not painel.apoios[lado].livre for lado in painel.lados_da_direcao(direcao)]
        saida += [(c, i, f, i <= e0 + TOL and em_viga[0], f >= e1 - TOL and em_viga[1])
                  for c in _do_painel(lp, painel, direcao) for i, f in _livres(e0, e1, _cortes(lp, k, c, b))
                  if any(cc == c and i < (t0 + t1) / 2 < f for cc, t0, t1 in lp.transversais_do_bloco)]
    return saida


def positivas(lp, par, dobras: dict) -> list:
    """As barras de baixo de cada nervura transversal da laje processada `lp`."""
    a = lp.nervura_do_bloco
    k = 0 if a.direcao == "x" else 1
    c_b = par.cobrimento
    saida: list = []
    for painel in lp.paineis_transversais:
        coords = _do_painel(lp, painel, a.direcao)
        e0, e1 = painel.eixos(a.direcao)
        nervuras = [n for n in lp.nervuras_do_bloco if n.coord in coords and n.inicio >= e0 - TOL and n.fim <= e1 + TOL]
        # a perna da dobra pela altura da nervura (a da laje menos a base da vigota)
        alto = dataclasses.replace(painel, h=a.h)
        la, lb = painel.lados_da_direcao(a.direcao)
        for phi, quantas in sorted({(n.armadura.phi_inf, n.armadura.n_inf) for n in nervuras}):      # a D-2549 põe barras a mais
            modelo, r0, r1 = _armar(alto, par, _camada(dm.INFERIOR, dm.INFERIOR, "", a, phi), dobras,
                                    lp.trelicada.avisos)
            if painel.apoios[la].livre:             # recortada, lado sem viga: um cobrimento para dentro
                r0, modelo.trechos[0] = e0 + c_b, 0
            if painel.apoios[lb].livre:
                r1, modelo.trechos[2] = e1 - c_b, 0
            por_trecho: dict = {}
            for c in sorted({n.coord for n in nervuras if (n.armadura.phi_inf, n.armadura.n_inf) == (phi, quantas)}):
                for i, f in _livres(r0, r1, _cortes(lp, k, c, a.b, c_b)):
                    if any(n.coord == c and (n.armadura.phi_inf, n.armadura.n_inf) == (phi, quantas) and n.inicio < (i + f) / 2 < n.fim
                           for n in nervuras) and \
                            any(i < (t0 + t1) / 2 < f for cc, t0, t1 in lp.transversais_do_bloco if cc == c):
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
                saida += _posicoes(modelo, cs, lp.passo_transversais, i, f, [pernas[0], reta, pernas[1]], quantas,
                                   0.3 if painel.apoios[la].vizinha_id else 0.6)
    return saida


def _do_painel(lp, painel, direcao: str) -> list[float]:
    """As coordenadas das nervuras transversais (na `direcao`) que passam no `painel`."""
    f0, f1 = painel.faces("y" if direcao == "x" else "x")
    e0, e1 = painel.eixos(direcao)
    return sorted({c for c, t0, t1 in lp.transversais_do_bloco if f0 < c < f1 and e0 < (t0 + t1) / 2 < e1})


def _phi_no_apoio(lp, c: float, eixo: float, sentido: int, largura: float) -> float:
    """A bitola de cima do trecho da nervura `c` que chega à viga do `eixo` pelo lado `sentido` (+1: a laje está depois
    dela); 0 sem nervura ali."""
    return max((n.phi_inicio if sentido > 0 else n.phi_fim for n in lp.nervuras_do_bloco if abs(n.coord - c) < largura / 2
                and abs((n.inicio if sentido > 0 else n.fim) - eixo) < TOL), default=0.0)


def _por_bitola(coords, phi) -> list[tuple[float, list[float]]]:
    """[(bitola, coordenadas)] das nervuras `coords`, pela bitola que `phi(c)` dá a cada uma."""
    grupos: dict = {}
    for c in coords:
        grupos.setdefault(phi(c), []).append(c)
    return sorted(grupos.items())


def _vazios(lp) -> list:
    """Os contornos dos shafts e furos da laje processada `lp`."""
    furos = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, y0, x1, y1 in getattr(lp.painel, "furos", ()) or ()]
    return [*(getattr(lp, "vazios_laje", ()) or ()), *furos]


def _limite(vazios, k: int, c: float, largura: float, face: float, sentido: int) -> float | None:
    """A borda do primeiro vazio que a nervura `c` encontra a partir da `face` da viga, no `sentido` (+1 ou −1)."""
    bordas = []
    for v in vazios:
        t, u = [q[1 - k] for q in v], [q[k] for q in v]
        if min(t) - largura / 2 < c < max(t) + largura / 2 and (max(u) if sentido > 0 else -min(u)) > face * sentido:
            bordas.append(min(u) if sentido > 0 else max(u))
    return min(bordas, key=lambda b: b * sentido) if bordas else None


def _cortar(i: float, f: float, trechos, antes: float | None, depois: float | None, cobrimento: float):
    """A reta de `i` a `f` parada um cobrimento antes dos vazios `antes` e `depois`; o trecho reto em cm inteiros."""
    novo_i = i if antes is None else max(i, antes + cobrimento)
    novo_f = f if depois is None else min(f, depois - cobrimento)
    t = list(trechos)
    if novo_i > i:
        t[0] = 0
    if novo_f < f:
        t[2] = 0
    if (novo_i, novo_f) == (i, f):
        return i, f, t
    t[1] = int((novo_f - novo_i) * 100 + 1e-6)
    if novo_f < f:
        return novo_i, novo_i + t[1] / 100, t
    return novo_f - t[1] / 100, novo_f, t


def negativas(res, par, dobras: dict, fracao: float) -> None:
    """As barras de cima das nervuras transversais do pavimento, em `transversais` da laje que as desenha. Na viga comum,
    uma barra só para as duas lajes, na maior bitola, quando a nervura da vizinha chega no mesmo alinhamento. No shaft a
    barra para um cobrimento antes; com o shaft encostado na viga não há laje daquele lado, e a da outra laje é a de
    borda."""
    feitas: dict = {}                               # par de lajes → coordenadas já armadas sobre a viga comum
    lajes = [q for q in sorted(res.lajes.values(), key=lambda q: q.nome)
             if q.nervura_do_bloco is not None and not q.erro]
    for lp in lajes:
        a = lp.nervura_do_bloco
        k, c_b = 0 if a.direcao == "x" else 1, par.cobrimento
        for painel in lp.paineis_transversais:
            faces = painel.faces(a.direcao)
            meio = sum(painel.faces("y" if a.direcao == "x" else "x")) / 2
            for n_lado, lado in enumerate(painel.lados_da_direcao(a.direcao)):
                ap = painel.apoios[lado]
                if ap.livre:
                    continue
                para_dentro = 1 if n_lado == 0 else -1
                face = faces[n_lado]
                eixo = painel.eixos(a.direcao)[n_lado]

                def limite(c, laje=lp, f_=face, s_=para_dentro):
                    return _limite(_vazios(laje), k, c, a.b, f_, s_)

                def sem_laje(b, f_):
                    return b is not None and abs(b - f_) < JUNTO_DA_VIGA
                coords = [c for c in _do_painel(lp, painel, a.direcao) if not sem_laje(limite(c), face)]
                if not coords:
                    continue
                de_borda = [] if ap.vizinha_id else coords
                viz = res.lajes.get(ap.vizinha_id) if ap.vizinha_id else None
                if ap.vizinha_id and (viz is None or viz.painel is None):
                    lp.avisos.append(f"{lado}: nervuras transversais dos blocos sem a barra de cima sobre a viga "
                                     f"{ap.viga} (a vizinha {ap.vizinha} não foi detalhada)")
                    continue
                if viz is not None:
                    face_v = 2 * eixo - face            # a outra face da viga comum

                    def limite_v(c):
                        return limite(c, viz, face_v, -para_dentro)
                    de_borda = [c for c in coords if sem_laje(limite_v(c), face_v)]
                    b = viz.nervura_do_bloco
                    mesma = b is not None and b.direcao == a.direcao
                    prontas = feitas.setdefault(frozenset((lp.laje_id, viz.laje_id)), [])
                    comuns = [c for c in coords if c not in de_borda and not any(abs(c - q) < a.b / 2 for q in prontas)]
                    prontas += comuns

                    def da_viga(c):
                        return max(_phi_no_apoio(lp, c, eixo, para_dentro, a.b),
                                   _phi_no_apoio(viz, c, eixo, -para_dentro, a.b) if mesma else 0.0) or a.phi_sup
                    for phi, cs in _por_bitola(comuns, da_viga):
                        cam = _camada(dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR, lado, a, phi)
                        p = am.armar_continuidade(painel, lado, viz.painel, cam, c_b, dobras["negativo_submultiplo"],
                                                  dobras["negativo_minimo_cm"], fracao, dobra_no_vao=False)
                        lp.transversais += _cortadas(lp, p, cs, k, para_dentro, limite, limite_v, c_b, a.n_sup, 0.3,
                                                    meio)
                if de_borda and par.negativo_de_borda:
                    so = dataclasses.replace(ap, vizinha_id=None, vizinha=None)
                    alvo = dataclasses.replace(painel, apoios={**painel.apoios, lado: so}) if ap.vizinha_id else painel
                    for phi, cs in _por_bitola(de_borda, lambda c: _phi_no_apoio(lp, c, eixo, para_dentro, a.b)
                                               or a.phi_sup):
                        p, _i, _f = _armar(alvo, par, _camada(dm.NEGATIVA_BORDA, dm.SUPERIOR, lado, a, phi), dobras,
                                           lp.avisos)
                        lp.transversais += _cortadas(lp, p, cs, k, para_dentro, limite, lambda _c: None, c_b, a.n_sup,
                                                     0.5, meio)


def _cortadas(lp, p, coords, k: int, para_dentro: int, dentro, fora, cobrimento: float, n: int, frac: float,
              meio: float) -> list:
    """A posição `p` nas nervuras `coords`, cortada nos vazios da laje (`dentro`) e da vizinha (`fora`)."""
    (pa, pb) = p.faixas[0].eixo
    grupos: dict = {}                               # reta e dobras → nervuras (o vazio longe da barra não divide a faixa)
    for c in coords:
        antes, depois = (fora(c), dentro(c)) if para_dentro > 0 else (dentro(c), fora(c))
        i, f, trechos = _cortar(pa[k], pb[k], p.trechos, antes, depois, cobrimento)
        grupos.setdefault((i, f, tuple(trechos)), []).append(c)
    return [q for (i, f, trechos), cs in grupos.items()
            for q in _posicoes(p, cs, lp.passo_transversais, i, f, trechos, n, frac, meio)]
