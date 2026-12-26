"""D-543: armação das escadas com VIGA INCLINADA, espinha de peixe (viga central, degraus em balanço dos dois lados) e
balanço (viga lateral, degraus em balanço de um lado), pelas regras de detalhamento da rotina de escadas do Eng. Rodrigo
estendidas (pedido de 23/11/2026 20h43 UTC: «em seguida extrapole essas regras de detalhamento para as escadas espinha
de peixe e escada em balanço com viga lateral»). A rotina (lisa.lsp e plissada.lsp 1.9) não tem esses tipos. Sem Qt.

Regras (hipóteses da D-543, a validar):
- a viga inclinada é a laje da lisa com h = h_v e largura b_v: a principal, a negativa do pé, a chegada e o reforço saem
  de `escada_lisa._armar_com_apoios` com o topo da viga (`escadas.topo_da_viga_no_pe`) no lugar da linha dos cantos dos
  degraus (deslocamento `delta`); a quantidade de cada uma é a da rotina na largura da viga, q = 1 + ⌈(b_v − 2c)/s⌉;
  nos patamares a viga segue com a mesma seção até o apoio, como a laje da lisa;
- a distribuição da lisa vira estribo fechado (b_v − 2c) × (h_v − 2c), comprimento da plissada
  ⌈2(a + b) + 2·máx(5 cm; 0,5ø) − 0,05⌉ e quantidade 1 + ⌈(ℓ − 2c)/s⌉ no comprimento inclinado ℓ = L / cos α;
- porta-estribos: 2 barras no topo da viga, de apoio a apoio, ganchos de h_v − 2c para baixo (como a negativa);
- cada degrau: a negativa por cima, 1 + ⌈(p − 2c)/s⌉ barras por degrau, de ponta a ponta com ganchos de placa − 2c
  (espinha) ou da ponta livre até a face de trás da viga − c, com perna para baixo de máx(placa − 2c; ℓb − (b_v − c))
  limitada à altura da viga (balanço); a distribuição embaixo dela, máx(1, ⌊(b − 2c)/s⌋) barras retas de p − 2c por
  degrau (a regra dos círculos da rotina);
- comprimentos: soma dos trechos arredondados para cima (esc:compr-tqs); degraus e estribos agrupados «n×q».
- espinha sem espelho: cada degrau preso à viga por U no plano perpendicular ao eixo dela, por fora das barras da viga e no
  alinhamento dos estribos, do topo da placa até ℓb dentro da viga (`_ligacao`, D-2722).
Sem patamar, sem piso de ajuste e sem desnível manual da viga (fora do arranjo, como na lisa).
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_viga_calculo as cv
from estructo.aplicacoes.escada_plissada import PosicaoPlissada, _comp_estribo
from estructo.modelo import escadas as es


@dataclass
class ArmacaoViga:
    nome: str
    tipo: str
    largura: float          # m, dos degraus
    espessura: float        # m, da placa do degrau (ou o espelho no degrau maciço)
    cobrimento: float
    vao: float
    subida: float
    pecas: list = field(default_factory=list)
    geo: dict = field(default_factory=dict)

    def peca(self, familia: str) -> PosicaoPlissada:
        return next(p for p in self.pecas if p.familia == familia)


FOLGA = 0.001          # m, entre a negativa do degrau e as barras de cima da viga (como as famílias, D-554 item 2)


def _trechos_cm(pts) -> int:
    return sum(el._trechos(pts))


def armar(escada, cobrimento: float, par: el.ParametrosEscada, apoios, fck: float = 20.0) -> ArmacaoViga:
    tipo = es.tipo(escada)
    if not apoios:
        raise el.ForaDoArranjo(f"{escada.nome}: a escada de {tipo.lower()} precisa dos apoios no corte (D-543)")
    if any(abs(d) > 1e-9 for d in es.desniveis_da_viga(escada)):
        raise el.ForaDoArranjo(f"{escada.nome}: viga com desnível manual ainda não tem arranjo (D-543)")
    c = float(cobrimento)
    bv, hv = float(escada.viga_b), es.altura_da_viga(escada)
    b, e, p = float(escada.largura), float(escada.espelho), float(escada.piso)
    placa = es.espessura_do_degrau(escada)
    if bv - 2 * c <= 0 or hv - 2 * c <= 0 or placa - 2 * c <= 0:
        raise el.ForaDoArranjo(f"{escada.nome}: viga ou degrau menor que dois cobrimentos")
    delta = es.topo_da_viga_no_pe(escada, 0.0)
    # D-575 (pedido do Eng. Rodrigo de 27/11/2026, «a viga deve ter a armadura completa»): a viga dimensionada com o
    # motor das vigas; a armadura da rotina fica como mínimo e cresce até a calculada
    calc, n_inf, n_pe = _dimensionar(escada, apoios, c, fck, par)
    if calc is not None:
        par = calc["par"]
    pseudo = dataclasses.replace(escada, tipo="Lisa", espessura=hv, largura=bv)
    viga = el._armar_com_apoios(pseudo, c, par, tuple(apoios), fck, delta)
    r = viga.rotina
    u = viga.um_sobre_cos
    tg = math.sqrt(max(u * u - 1.0, 0.0))
    L, n = viga.vao, es.numero_de_espelhos(escada)
    s_k = es.inicios_dos_pisos(escada)
    pecas: list[PosicaoPlissada] = []

    def nova(fam, phi, s_, q, comp, pts, grupos=1):
        pecas.append(PosicaoPlissada(len(pecas) + 1, fam, phi, s_, q, int(comp),
                                     tuple((round(x, 6), round(z, 6)) for x, z in pts), grupos))

    # viga: as barras da lisa (sem a distribuição), na ordem da rotina, com os porta-estribos depois da principal
    a = r["a"]
    hk = hv - 2 * c
    y1, y4 = r["topo_i"] - a, r["ne"] - a
    xa, xb = viga.peca("inferior").pontos[0][0], viga.peca("inferior").pontos[-1][0]

    def yT(x):                                         # eixo dos porta-estribos, a `a` do topo da viga
        return delta + x * tg - a * u

    def xT(y):
        return (y - delta + a * u) / tg

    ini = (xa, y1) if xT(y1) >= xa else (xa, yT(xa))
    fim = (xb, y4) if xT(y4) <= xb else (xb, yT(xb))
    pe_pts = [ini]
    if xT(y1) > xa:
        pe_pts.append((xT(y1), y1))
    if xT(y4) < xb:
        pe_pts.append((xT(y4), y4))
    pe_pts.append(fim)
    pe_pts = [(ini[0], ini[1] - hk)] + pe_pts + [(fim[0], fim[1] - hk)]
    for pc in viga.pecas:
        if pc.familia == "distribuicao":
            continue
        q_pc = max(pc.quantidade, n_inf) if pc.familia == "inferior" else pc.quantidade
        nova({"chegada": "viga chegada", "inferior": "viga inferior", "negativa": "viga negativa",
              "reforco": "viga reforço"}[pc.familia], pc.bitola, 0.0, q_pc, pc.comprimento_cm, pc.pontos)
        if pc.familia == "inferior":
            nova("viga porta-estribo", par.bitola_porta_estribo, 0.0, n_pe, _trechos_cm(pe_pts), pe_pts)
    # estribos da viga
    fe, se = par.bitola_estribo, par.espacamento_estribo
    if calc is not None:                               # D-575: o espaçamento calculado (cortante + torção), se menor
        se = min(se, calc["res"].estribos.s / 100.0)
    ae, be = (bv - 2 * c) * 100.0, (hv - 2 * c) * 100.0
    q_est = el._qtd_rotina(L * u - 2 * c, se)
    ret = [(0.0, 0.0), (bv - 2 * c, 0.0), (bv - 2 * c, hv - 2 * c), (0.0, hv - 2 * c)]
    nova("estribo viga", fe, se, q_est, _comp_estribo(ae, be, fe), ret)
    # degraus (seção B-B no meio do degrau do meio, y na largura, + à esquerda da subida; z do corte A-A)
    km = (n - 1) // 2
    sm = 0.5 * (s_k[km] + s_k[km + 1])
    T = (km + 1) * e
    zt = delta + sm * tg                                # topo da viga na seção (vertical)
    zb = zt - hv * u
    fn, sn = par.bitola_negativa, par.espacamento_negativa
    fd, sd = par.bitola_distribuicao, par.espacamento_distribuicao
    ad = c + fn / 2000.0
    hkd = placa - 2 * c
    faixa = es.faixa_da_viga(escada)
    yv0, yv1 = faixa
    if tipo == "Espinha de peixe":
        dg = [(-b / 2 + c, T - ad - hkd), (-b / 2 + c, T - ad), (b / 2 - c, T - ad), (b / 2 - c, T - ad - hkd)]
    else:
        # balanço (Eng. Rodrigo, 27/11/2026, D-554 item 12, «pode fazer»): a negativa do degrau entra na viga POR BAIXO
        # das barras de cima da viga, por dentro do estribo, e desce a perna de ancoragem no meio da largura da viga,
        # no vão entre as barras longitudinais dos dois lados (`colocacao._ys_familias`); antes ela corria na altura
        # das barras de cima (reforço) e descia na face de trás, em cima do ramo do estribo
        lb = el.lb_cm(fck, fn) / 100.0
        fnm, ft = fn / 1000.0, par.bitola_estribo / 1000.0
        f1, fr = par.bitola_principal / 1000.0, par.bitola_reforco / 1000.0
        d_cima = a + max(f1, fn / 1000.0, par.bitola_porta_estribo / 1000.0) / 2.0     # face de baixo das de cima
        if any(pc.familia == "reforco" for pc in viga.pecas):
            d_cima = max(d_cima, a + (f1 + fr) / 2.0 + fr / 2.0)
        d_baixo = c + ft                                # face de cima do ramo de baixo do estribo

        def z_topo(s_):                                 # topo da viga no corte A-A (vertical)
            z = delta + s_ * tg
            z = min(z, r["ne"]) if r["temPS"] else z
            return max(z, r["topo_i"]) if r["temPI"] else z

        def z_fundo(s_):
            z = delta + s_ * tg - hv * u
            z = min(z, r["ne"] - hv) if r["temPS"] else z
            return max(z, r["topo_i"] - hv) if r["temPI"] else z

        # o mesmo desenho em todos os degraus (agrupados «n×q»): a altura (relativa ao topo T do degrau) que passa por
        # baixo das barras de cima em todos, na 1ª negativa de cada degrau (onde o topo da viga é mais baixo), e o
        # fundo da perna acima das barras de baixo na última (onde o fundo é mais alto); a inclinação conta por u
        rel = -ad
        lim = -1e9
        for k in range(n - 1):
            Tk = (k + 1) * e
            rel = min(rel, z_topo(s_k[k] + c + fnm / 2.0) - (d_cima + fnm / 2.0 + FOLGA) * u - Tk)
            lim = max(lim, z_fundo(s_k[k + 1] - c - fnm / 2.0) + (d_baixo + fnm / 2.0) * u - Tk)
        rel = max(rel, -(placa - c - fnm / 2.0))       # dentro da placa do degrau (o arranjo não desce além)
        yb = (yv0 + yv1) / 2.0                          # meio da viga
        ya = -b / 2 + c if yv0 >= b / 2 - 1e-9 else b / 2 - c       # ponta livre (viga à esquerda, +y, ou à direita)
        disp = rel - lim
        perna = min(disp, max(hkd, lb - bv / 2.0))
        # ponta livre RETA, sem gancho (Eng. Rodrigo, 27/11/2026, D-575): a barra desce por baixo das de cima da viga e
        # o gancho que sobrava (~2 cm) era mais curto que a dobra do pino; 3 cm passariam do cobrimento da placa
        dg = [(ya, T + rel), (yb, T + rel), (yb, T + rel - perna)]
    q_d = el._qtd_rotina(p - 2 * c, sn)
    nova("degrau negativa", fn, sn, q_d * (n - 1), _trechos_cm(dg), dg, n - 1)
    k_dist = el._n_pontos(b - 2 * c, sd)
    k_lados = None
    if tipo == "Espinha de peixe" and es.com_espelho(escada):
        # degrau maciço (Eng. Rodrigo, 27/11/2026, D-554 item 13, «pode fazer»): a distribuição do degrau só fora da
        # largura da viga, de cada lado (por cima da viga ela cruzava o ramo de cima dos estribos)
        k_lados = (el._n_pontos(yv0 + b / 2 - c, sd), el._n_pontos(b / 2 - yv1 - c, sd))
        k_dist = sum(k_lados)
    nova("degrau distribuição", fd, sd, k_dist * (n - 1), el._ceil_rotina((p - 2 * c) * 100.0),
         [(0.0, 0.0), (p - 2 * c, 0.0)], n - 1)
    arm = ArmacaoViga(escada.nome, tipo, b, placa, c, L, viga.subida, pecas)
    arm.geo = {"rotina": r, "delta": delta, "tg": tg, "u": u, "bv": bv, "hv": hv, "faixa": (yv0, yv1), "s_k": s_k,
               "e": e, "p": p, "n": n, "km": km, "sm": sm, "T": T, "zt": zt, "zb": zb, "q_degrau": q_d,
               "k_dist": k_dist, "k_lados": k_lados, "ad": ad, "espelho": es.com_espelho(escada)}
    _ganchos_no_concreto(arm, apoios)
    # estribos em toda a viga, também nos trechos horizontais (Eng. Rodrigo, 26/11/2026: «os trechos horizontais
    # também devem receber estribos»; antes só no lance inclinado, D-554 item 11)
    trechos = estribos_da_viga(arm, apoios)
    arm.geo["estribos"] = trechos
    k_est = next(k for k, p_ in enumerate(arm.pecas) if p_.familia == "estribo viga")
    arm.pecas[k_est] = dataclasses.replace(arm.pecas[k_est], quantidade=sum(len(t_["posicoes"]) for t_ in trechos))
    arm.geo["calculo"] = calc["res"] if calc is not None else None
    if calc is not None:
        _pele(arm, calc["res"], par, pe_pts[1:-1], a)
    if es.tem_triangulos_de_ligacao(escada):
        _ligacao(arm, escada, par, fck, apoios)
    return arm


def _cabe(n: int, phi_mm: float, bv: float, c: float, ft_mm: float) -> bool:
    """n barras de ø phi numa camada da viga de largura bv: espaçamento livre horizontal ≥ máx(2 cm; ø; 1,2·dmáx)
    (NBR 6118:2023, 18.3.2.2), dmáx = 19 mm (brita 1, HIPÓTESE da D-575)."""
    phi, ah = phi_mm / 1000.0, max(0.02, phi_mm / 1000.0, 1.2 * 0.019)
    return n * phi + (n - 1) * ah <= bv - 2 * c - 2 * ft_mm / 1000.0 + 1e-9


BITOLAS = (6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0)
ESTRIBO_MAX = 10.0         # mm, a maior bitola de estribo que a troca automática usa (D-575)


def _dimensionar(escada, apoios, c: float, fck: float, par):
    """D-575: a viga pelo motor das vigas; devolve ({"res", "par"}, n da principal, n dos porta-estribos), com a
    bitola da principal subindo só se as barras não cabem numa camada; (None, 0, 2) se o esquema não fecha."""
    from estructo.vigas import flexao as vf
    try:
        res = cv.dimensionar(escada, apoios, c, fck, par.bitola_estribo, par.bitola_principal)
        # Eng. Rodrigo (27/11/2026, D-575, «sim»): espaçamento calculado abaixo do mínimo → estribo de bitola maior
        for fe in (x for x in BITOLAS if x > par.bitola_estribo and x <= ESTRIBO_MAX):
            if res.estribos.s >= par.espacamento_minimo_estribo * 100.0 - 1e-9:
                break
            par = dataclasses.replace(par, bitola_estribo=fe)
            res = cv.dimensionar(escada, apoios, c, fck, fe, par.bitola_principal)
    except vf.ErroEntrada:
        return None, 0, 2
    bv = float(escada.viga_b)
    # Eng. Rodrigo (27/11/2026, D-575, «bitola maior»): a área a mais sobe a bitola e mantém as barras da rotina
    # (q = 1 + ⌈(b_v − 2c)/s⌉); só se nem a maior bitola basta o número cresce, na maior bitola que cabe numa camada
    q_rot = el._qtd_rotina(bv - 2 * c, par.espacamento_principal)
    # até a bitola máxima da viga (ø10 padrão: com ø12,5 as dobras da subida da principal no patamar de cima não cabem
    # no trecho de 4 cm da rotina, pino 5ø, NBR 6118 9.4.2.3; D-575)
    candidatas = [x for x in BITOLAS if par.bitola_principal <= x <= max(par.bitola_maxima_viga, par.bitola_principal)]
    phi = next((x for x in candidatas if cv.barras(res.as_inferior, x) <= q_rot), None)
    if phi is None:
        phi = next((x for x in reversed(candidatas)
                    if _cabe(cv.barras(res.as_inferior, x), x, bv, c, par.bitola_estribo)), candidatas[-1])
    n = cv.barras(res.as_inferior, phi)
    n_pe = cv.barras(res.as_superior, par.bitola_porta_estribo)
    return {"res": res, "par": dataclasses.replace(par, bitola_principal=phi)}, n, n_pe


def _paralela(pts, dist: float) -> list:
    """A polilinha (s, z), s crescente, deslocada `dist` para baixo na normal de cada trecho; as pontas na mesma
    vertical das originais."""
    linhas = []
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        ln = math.hypot(x1 - x0, z1 - z0)
        nx, nz = (z1 - z0) / ln, -(x1 - x0) / ln
        linhas.append(((x0 + nx * dist, z0 + nz * dist), ((x1 - x0) / ln, (z1 - z0) / ln)))

    def em_x(linha, x):
        (px, pz), (dx, dz) = linha
        return (x, pz + (x - px) * dz / dx)

    saida = [em_x(linhas[0], pts[0][0])]
    for (p0, d0), (p1, d1) in zip(linhas, linhas[1:]):
        den = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(den) < 1e-12:
            continue
        t = ((p1[0] - p0[0]) * d1[1] - (p1[1] - p0[1]) * d1[0]) / den
        saida.append((p0[0] + d0[0] * t, p0[1] + d0[1] * t))
    saida.append(em_x(linhas[-1], pts[-1][0]))
    return saida


def _pele(arm, res, par, linha_topo, a: float) -> None:
    """D-575: barras nas duas faces laterais da viga, a maior área entre a pele (17.3.5.2.3, h > 60 cm) e o ΔAsl da
    torção na face (17.5.1.6 b), distribuídas como nas vigas (`vigas.detalhamento.armar_pele`, s ≤ 20 cm, entre c + 2
    e h − c − 2 cm), retas ao longo da viga (a linha dos porta-estribos deslocada), sem ganchos, de ponta a ponta. No
    3D ficam encostadas no estribo e as famílias da viga entram uma vaga (`colocacao.barras_escada_viga`)."""
    from estructo.vigas import detalhamento as vdet
    area = res.as_lateral
    if area <= 0.0:
        return
    g = arm.geo
    bv, hv, c = g["bv"], g["hv"], arm.cobrimento
    fp = par.bitola_pele
    # espaçamento regular na altura toda (Eng. Rodrigo, 27/11/2026); no 3D a negativa do degrau do balanço que cairia
    # numa barra lateral anda ao longo do degrau (`colocacao._fora_das_pernas`)
    y_sup, y_inf = c * 100 + 2.0, hv * 100 - c * 100 - 2.0
    pele = vdet.armar_pele(area, fp, bv * 100, c * 100, par.bitola_estribo, y_sup, y_inf)
    n = pele.n_face
    profs = [round((y_sup + (y_inf - y_sup) * (i + 1) / (n + 1)) / 100.0, 6) for i in range(n)]
    linhas = [tuple((round(x, 6), round(z, 6)) for x, z in _paralela(linha_topo, prof - a)) for prof in profs]
    g["pele"] = {"linhas": linhas, "profs": profs, "n_face": n, "area_face": area}
    arm.pecas.append(PosicaoPlissada(len(arm.pecas) + 1, "viga pele", fp, 0.0, 2 * len(profs),
                                     max(_trechos_cm(x) for x in linhas), linhas[0], 1))


U_POR_DEGRAU = 3           # além disso a ligação do degrau sobe de bitola (D-2722)
LIVRE = 0.02               # m, espaço livre mínimo entre barras paralelas (NBR 6118:2023, 18.3.2.2)


def _dist_segmentos(a0, a1, b0, b1) -> float:
    """Distância entre dois segmentos do plano (0 se eles se cruzam)."""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def ponto(p, q, r):
        dx, dz = r[0] - q[0], r[1] - q[1]
        f = max(0.0, min(1.0, ((p[0] - q[0]) * dx + (p[1] - q[1]) * dz) / (dx * dx + dz * dz)))
        return math.dist(p, (q[0] + f * dx, q[1] + f * dz))
    if lado(a0, a1, b0) * lado(a0, a1, b1) < 0 and lado(b0, b1, a0) * lado(b0, b1, a1) < 0:
        return 0.0
    return min(ponto(a0, b0, b1), ponto(a1, b0, b1), ponto(b0, a0, a1), ponto(b1, a0, a1))


def _ligacao(arm, escada, par, fck: float, apoios) -> None:
    """K.10k2 (D-2722): os U que ligam o degrau à viga na espinha sem espelho. O U fica no plano perpendicular ao eixo da
    viga (paralelo aos estribos dela, sem os cruzar), abraça as barras da viga por fora, com a largura do estribo
    (b_v − 2c), e o ramo de cima, no topo da placa, corre entre as negativas do degrau. As pernas, iguais em todos os
    U, entram ℓb na viga a partir do U mais alto, limitadas ao cobrimento do fundo dela. O U inteiro fica no concreto do
    corte A-A com o cobrimento c: no último degrau ele recua da face de fora da viga de chegada e, se os U não cabem
    recuados, as pernas encurtam até caber (D-2805).

    Grava em `geo["ligacao"]` o cálculo, a situação e `posicoes`, uma lista por degrau de (alto, baixo) em (s, z) do corte A-A."""
    from estructo.aplicacoes import escada_viga_desenho as evd
    from estructo.vigas import parametros as pm
    g = arm.geo
    c, placa, hv, bv, tg, u, dl = float(arm.cobrimento), arm.espessura, g["hv"], g["bv"], g["tg"], g["u"], g["delta"]
    sen, cos_, s_k, e = tg / u, 1.0 / u, g["s_k"], g["e"]
    fn = arm.peca("degrau negativa").bitola / 1000.0
    ft = arm.peca("estribo viga").bitola / 1000.0

    pernas = [(b_, (b_[0] + hv * d_[0], b_[1] + hv * d_[1])) for t_ in g["estribos"] for b_, d_ in t_["posicoes"]]
    q_d = g["q_degrau"]

    def fora(s_, z_):                                   # do ramo de cima ao topo da viga, na perpendicular
        return (z_ - dl - s_ * tg) * cos_

    bordas = [q_ for pol in evd.concreto_do_corte(arm, apoios) for q_ in zip(pol, pol[1:] + pol[:1])]

    def no_concreto(alto, compr, fl):
        """A perna de comprimento `compr` a partir de `alto` fica a c, ou mais, de todas as faces do corte: o eixo a
        c + ø/2 dos lados e a ponta, cortada no esquadro, a c."""
        r_ = fl / 2.0
        ponta = (alto[0] + compr * sen, alto[1] - compr * cos_)
        fim = (ponta[0] - r_ * sen, ponta[1] + r_ * cos_)
        p0, p1 = (ponta[0] - r_ * cos_, ponta[1] - r_ * sen), (ponta[0] + r_ * cos_, ponta[1] + r_ * sen)
        lim = c + fl
        perto = [(a_, b_) for a_, b_ in bordas
                 if max(a_[0], b_[0]) > alto[0] - lim and min(a_[0], b_[0]) < ponta[0] + lim
                 and max(a_[1], b_[1]) > ponta[1] - lim and min(a_[1], b_[1]) < alto[1] + lim]
        return all(_dist_segmentos(alto, fim, *q_) >= c + r_ - 1e-5 and _dist_segmentos(p0, p1, *q_) >= c - 1e-5
                   for q_ in perto)

    def livres(fl, livre_neg):
        """Por degrau, (s0, s1, z, trechos): a altura do ramo de cima e os s em que o U não toca as negativas nem os
        estribos."""
        ad = c + fl / 2.0
        saida = []
        for k in range(g["n"] - 1):
            z_ = (k + 1) * e - ad
            s0 = s_k[k] + c + fl / 2.0
            s1 = s_k[k + 1] - c - fl / 2.0
            if k == g["n"] - 2:                             # no último, sem degrau à frente, a perna desce dentro da placa
                s1 = s_k[k + 1] - (c + fl / 2.0) * u - (placa - ad) * tg
            n0, n1 = s_k[k] + c + fn / 2.0, s_k[k + 1] - c - fn / 2.0
            negs = [n0 + (n1 - n0) * (i / (q_d - 1) if q_d > 1 else 0.5) for i in range(q_d)]

            def livre(s_, z_=z_, negs=negs):
                alto = (s_, z_)
                fundo = fora(s_, z_) + hv - c
                baixo = (s_ + fundo * sen, z_ - fundo * cos_)
                # a perna desce para a frente: a distância à negativa que está adiante é na perpendicular a ela
                desce = (fn - fl) / 2.0 * sen
                return (all((s_ - x if x < s_ else (x - s_) * cos_ - desce) >= (fn + fl) / 2.0 + livre_neg for x in negs)
                        and all(_dist_segmentos(alto, baixo, *q_) >= (ft + fl) / 2.0 + FOLGA for q_ in pernas))

            grade = [s0 + i * PASSO_BUSCA for i in range(int((s1 - s0) / PASSO_BUSCA + 1e-9) + 1)] if s1 >= s0 else []
            saida.append((s0, s1, z_, [s_ for s_ in grade if livre(s_)]))
        return saida

    def posicoes(degraus, fl, n_u, perna):
        """(s, z) do eixo do ramo de cima dos U de cada degrau, com pernas de até `perna`; None se não cabem. Os `degraus`
        são os de `livres`."""
        saida = []
        for s0, s1, z_, grade in reversed(degraus):         # o último primeiro: é o que tem menos lugar
            postos: list[float] = []
            cabem = [s_ for s_ in grade if no_concreto((s_, z_), min(perna, fora(s_, z_) + hv - c), fl)]
            for i in range(n_u):
                alvo = s0 + (s1 - s0) * i / (n_u - 1)
                vagos = [s_ for s_ in cabem if all(abs(s_ - x) * cos_ >= fl + LIVRE for x in postos)]
                if not vagos:
                    return None
                postos.append(min(vagos, key=lambda s_: abs(s_ - alvo)))
            saida.append([(s_, z_) for s_ in sorted(postos)])
        return saida[::-1]

    livres_de: dict[float, list] = {}                       # por bitola: com 2 cm livres das negativas e encostado nelas

    def tentar(phi, n_u):
        fl = phi / 1000.0
        res = cv.ligacao(escada, c, fck, phi)
        lb = el.lb_cm(fck, phi) / 100.0
        as_ef = n_u * pm.area_barra(phi)
        lb_nec = max(lb * res.as_calc_ramo / as_ef, 0.3 * lb, 10.0 * fl, 0.10)      # NBR 6118:2023, 9.4.2.5
        # a perna com ℓb inteiro no U mais alto que pode haver; se os U não cabem no concreto, 1 cm a menos por vez, e fica a
        # maior que cabe. Entre as negativas com 2 cm livres; se não dá, encostado numa delas (amarrado)
        alto_max = fora(s_k[0] + c + fl / 2.0, e - c - fl / 2.0)
        maior, menor = math.ceil((alto_max + lb) * 100.0 - 1e-6), math.ceil(alto_max * 100.0)
        if fl not in livres_de:
            livres_de[fl] = [livres(fl, LIVRE), livres(fl, 2.0 * FOLGA)]
        degraus, candidatos = None, livres_de[fl]
        for perna_cm in range(maior, menor - 1, -1):
            degraus = next((x for d_ in candidatos if (x := posicoes(d_, fl, n_u, perna_cm / 100.0)) is not None), None)
            if degraus is not None:
                break
        if degraus is None:
            return None
        altos = [fora(s_, z_) for d_ in degraus for s_, z_ in d_]
        cabe = min(altos) + hv - c                          # até o cobrimento do fundo da viga, no U mais baixo
        perna = min(math.ceil((max(altos) + lb) * 100.0 - 1e-6), perna_cm, math.floor(cabe * 100.0 + 1e-6)) / 100.0
        ancorado = perna - max(altos)
        return {"calculo": res, "n_u": n_u, "bitola": phi, "as_ef_ramo": as_ef, "perna": perna, "ancorado": ancorado,
                "lb_nec": lb_nec, "atende": res.as_ramo <= as_ef + 1e-9 and ancorado >= lb_nec - 1e-9,
                "posicoes": [[((s_, z_), (s_ + perna * sen, z_ - perna * cos_)) for s_, z_ in d_] for d_ in degraus]}

    # a menor bitola e o menor número de U que atendem à área e à ancoragem; sem nenhum, o mais forte que cabe, e a
    # memória acusa que não atende
    def folga(x):
        return min(x["as_ef_ramo"] / x["calculo"].as_ramo, x["ancorado"] / x["lb_nec"])

    lig = None
    for phi in dict.fromkeys([par.bitola_ligacao, *(x for x in BITOLAS if par.bitola_ligacao < x <= ESTRIBO_MAX)]):
        for n_u in range(2, U_POR_DEGRAU + 1):              # 2 no mínimo: um em cada lado do piso
            nova = tentar(phi, n_u) if lig is None or not lig["atende"] else None
            if nova and (lig is None or nova["atende"] or folga(nova) > folga(lig)):
                lig = nova
    if lig is None:                                         # nenhum U cabe: o detalhe sai sem eles e a memória acusa
        g["ligacao"] = {"calculo": cv.ligacao(escada, c, fck, par.bitola_ligacao), "n_u": 0,
                        "bitola": par.bitola_ligacao, "as_ef_ramo": 0.0, "perna": 0.0, "ancorado": 0.0, "lb_nec": 0.0,
                        "atende": False, "posicoes": []}
        return
    n_u, phi, perna = lig["n_u"], lig["bitola"], lig["perna"]
    larg = bv - 2 * c
    pts = [(0.0, 0.0), (0.0, perna), (larg, perna), (larg, 0.0)]
    n_deg = g["n"] - 1
    g["ligacao"] = lig
    arm.pecas.append(PosicaoPlissada(len(arm.pecas) + 1, "degrau ligação", phi, 0.0, n_u * n_deg, _trechos_cm(pts),
                                     tuple(pts), n_deg))


def _dentro(p, pol, tol: float = 1e-7) -> bool:
    """Ponto (s, z) dentro do polígono ou a até `tol` da borda."""
    dentro = False
    for a_, b_ in zip(pol, pol[1:] + pol[:1]):
        dx, dz = b_[0] - a_[0], b_[1] - a_[1]
        ln2 = dx * dx + dz * dz
        f = 0.0 if ln2 == 0 else max(0.0, min(1.0, ((p[0] - a_[0]) * dx + (p[1] - a_[1]) * dz) / ln2))
        if math.dist(p, (a_[0] + f * dx, a_[1] + f * dz)) <= tol:
            return True
        if (a_[1] > p[1]) != (b_[1] > p[1]) and p[0] < a_[0] + (p[1] - a_[1]) * dx / dz:
            dentro = not dentro
    return dentro


PASSO_BUSCA = 0.001        # m, passo da busca dos trechos em que o estribo cabe
FOLGA_GANCHO = 0.003       # m, além de (ø + ø_t)/2 entre o estribo e o gancho de uma barra (a dobra arredondada)


def estribos_da_viga(arm, apoios) -> list[dict]:
    """Os estribos da viga inclinada em todos os trechos dela (pedido do Eng. Rodrigo de 26/11/2026; hipóteses na
    D-575): verticais nos trechos horizontais (patamares), perpendiculares ao eixo no lance. Um estribo cabe onde a
    seção inteira dele (fundo e topo da viga) está no concreto da viga (`escada_viga_desenho._faixa_da_viga`), fora das
    vigas e pilares de apoio, com o cobrimento c antes e depois na direção do trecho; cada trecho contínuo em que cabe
    leva 1 + ⌈ℓ/s⌉ estribos igualmente espaçados de ponta a ponta (a contagem da rotina, esc:qtd). Nas quebras entre o
    patamar e o lance, o estribo vertical fica a c da projeção do inclinado (sen α · h_v para trás), sem cruzá-lo.

    Devolve [{"tipo": "vertical" | "inclinado", "posicoes": [(base (s, z) no fundo, perna (ds, dz) unitária)]}]."""
    from estructo.aplicacoes import escada_viga_desenho as evd
    g = arm.geo
    c, hv, u, tg = float(arm.cobrimento), g["hv"], g["u"], g["tg"]
    dl, r = g["delta"], g["rotina"]
    se = arm.peca("estribo viga").espacamento
    faixa = evd._faixa_da_viga(arm, apoios)
    duros = [a.retangulo() for a in apoios if a.tipo in ("Viga", "Pilar")]
    sen, cos_ = tg / u, 1.0 / u

    def fora_dos_apoios(p):
        return not any(min(x for x, _z in q) + 1e-9 < p[0] < max(x for x, _z in q) - 1e-9 and
                       min(z for _x, z in q) + 1e-9 < p[1] < max(z for _x, z in q) - 1e-9 for q in duros)

    # entre os ganchos verticais das pontas das barras da viga (quando ficam dentro do concreto da viga), sem cruzá-los
    ft = arm.peca("estribo viga").bitola / 1000.0
    longas = [p_ for p_ in arm.pecas if p_.familia.startswith("viga")]
    phi_v = max((p_.bitola for p_ in longas), default=0.0) / 1000.0
    pontas = [a_[0] for p_ in longas for a_, b_ in ((p_.pontos[0], p_.pontos[1]), (p_.pontos[-1], p_.pontos[-2]))
              if len(p_.pontos) > 1 and abs(a_[0] - b_[0]) < 1e-6]                     # só os ganchos verticais
    folga_p = (phi_v + ft) / 2.0 + FOLGA_GANCHO

    def ok(base, perna, ao_longo):
        for d_ in (-c, c):
            for k in (0.0, hv):
                p = (base[0] + d_ * ao_longo[0] + k * perna[0], base[1] + d_ * ao_longo[1] + k * perna[1])
                if not _dentro(p, faixa) or not fora_dos_apoios(p):
                    return False
        # o estribo do lance não passa por um gancho vertical (a projeção dele vai de s − sen α·h_v a s); o vertical
        # que cai num gancho anda até encostar (abaixo)
        if perna[0] != 0.0 and any(base[0] + hv * perna[0] - folga_p <= x <= base[0] + folga_p for x in pontas):
            return False
        return True

    def intervalos(params, fn):
        saida, ini, ant = [], None, None
        for t_ in params:
            if fn(t_):
                ini = t_ if ini is None else ini
                ant = t_
            elif ini is not None:
                saida.append((ini, ant))
                ini = None
        if ini is not None:
            saida.append((ini, ant))
        return saida

    s0 = min(x for x, _z in faixa) - 0.01
    s1 = max(x for x, _z in faixa) + 0.01
    ss = [s0 + k * PASSO_BUSCA for k in range(int((s1 - s0) / PASSO_BUSCA) + 1)]
    trechos = []

    def fundo_inclinado(s_):
        return dl + s_ * tg - hv * u

    # as quebras das faces: o estribo do lance encosta nas faces inclinadas (fundo entre as quebras de baixo xi e xs,
    # topo entre as de cima, onde o topo inclinado encontra o piso dos patamares); o do patamar, nas horizontais
    inf_, sup_ = -1e9, 1e9
    xi_ = r["xi"] if r["temPI"] else inf_
    xs_ = r["xs"] if r["temPS"] else sup_
    tbi = (r["topo_i"] - dl) / tg if r["temPI"] or dl + min(x for x, _z in faixa) * tg > r["topo_i"] + 1e-9 else inf_
    tbs = (r["ne"] - dl) / tg if r["temPS"] or dl + max(x for x, _z in faixa) * tg > r["ne"] + 1e-9 else sup_

    def nas_faces_inclinadas(s_):
        st = s_ - sen * hv
        return xi_ + c * cos_ - 1e-9 <= s_ <= xs_ - c * cos_ + 1e-9 and tbi + c * cos_ - 1e-9 <= st <= tbs - c * cos_ + 1e-9

    # lance: a base no fundo inclinado, perna perpendicular ao eixo
    perna_n, ao_n = (-sen, cos_), (cos_, sen)
    for a_, b_ in intervalos(ss, lambda s_: nas_faces_inclinadas(s_) and ok((s_, fundo_inclinado(s_)), perna_n, ao_n)):
        trechos.append(("inclinado", a_, b_, lambda s_: ((s_, fundo_inclinado(s_)), perna_n), (b_ - a_) * u))
    # patamares: a base no fundo horizontal, perna vertical; nas quebras, fora da projeção dos estribos do lance (que
    # se inclinam para trás sen α · h_v) mais c, para os dois não se cruzarem
    sombra = [(a_ - sen * hv - c, b_ + c) for _t, a_, b_, _p, _l in trechos]

    def livre(s_):
        return not any(x0 - 1e-9 <= s_ <= x1 + 1e-9 for x0, x1 in sombra)

    for z_f, tem, lado in ((r["topo_i"] - hv, r["temPI"], (inf_, min(xi_, tbi) - c)),
                           (r["ne"] - hv, r["temPS"], (max(xs_, tbs) + c, sup_))):
        if not tem:
            continue
        for a_, b_ in intervalos(ss, lambda s_, z_f=z_f, lado=lado: lado[0] - 1e-9 <= s_ <= lado[1] + 1e-9 and livre(s_)
                                 and ok((s_, z_f), (0.0, 1.0), (1.0, 0.0))):
            trechos.append(("vertical", a_, b_, lambda s_, z_f=z_f: ((s_, z_f), (0.0, 1.0)), b_ - a_))
    # ganchos perpendiculares ao eixo das barras da viga no lance (pontas da negativa, da chegada, do reforço): o
    # estribo que cairia no mesmo plano anda ao longo do eixo até encostar neles (como a regra do item 16 da D-554)
    ganchos = []
    for p_ in arm.pecas:
        if not p_.familia.startswith("viga"):
            continue
        for q0, q1 in zip(p_.pontos, p_.pontos[1:]):
            d_ = (q1[0] - q0[0], q1[1] - q0[1])
            ln = math.hypot(*d_)
            if ln > 1e-9 and abs(d_[0] * cos_ + d_[1] * sen) / ln < 1e-4:          # perpendicular ao eixo
                ganchos.append((q0[0] * cos_ + q0[1] * sen, (p_.bitola / 1000.0 + ft) / 2.0 + FOLGA_GANCHO))
        # e as dobras da barra (a curva passa mais perto do canto do estribo que o trecho reto)
        for q_ in p_.pontos[1:-1]:
            ganchos.append((q_[0] * cos_ + q_[1] * sen, (p_.bitola / 1000.0 + ft) / 2.0 + FOLGA_GANCHO))
    saida = []
    for tipo, a_, b_, ponto, comp in sorted(trechos, key=lambda t_: t_[1]):
        q = el._qtd_rotina(comp, se) if comp > 1e-9 else 1
        posicoes = [ponto(a_ + (b_ - a_) * (i / (q - 1) if q > 1 else 0.5)) for i in range(q)]
        if tipo == "vertical":
            for k, (base, perna) in enumerate(posicoes):
                for x in pontas:
                    if abs(base[0] - x) < folga_p:
                        base = (x + math.copysign(folga_p, base[0] - x if abs(base[0] - x) > 1e-12 else -1.0), base[1])
                posicoes[k] = (base, perna)
        if tipo == "inclinado":
            for k, (base, perna) in enumerate(posicoes):
                t_b = base[0] * cos_ + base[1] * sen
                for t_h, folga in ganchos:
                    if abs(t_b - t_h) < folga:
                        dt = t_h + math.copysign(folga, t_b - t_h if abs(t_b - t_h) > 1e-12 else 1.0) - t_b
                        base = (base[0] + dt * cos_, base[1] + dt * sen)
                        t_b += dt
                posicoes[k] = (base, perna)
        saida.append({"tipo": tipo, "posicoes": posicoes})
    return saida


def folga_da_distribuicao(arm) -> float:
    """D-2722: quanto a distribuição do degrau desce a mais (m), quando o ramo de cima dos U da ligação é mais grosso que
    a negativa e as duas têm a mesma face de cima."""
    lig = next((p for p in arm.pecas if p.familia == "degrau ligação"), None)
    return max(0.0, lig.bitola - arm.peca("degrau negativa").bitola) / 1000.0 if lig is not None else 0.0


def ys_distribuicao(arm, y0: float, y1: float) -> list[float]:
    """Posições (y) da distribuição dos degraus entre `y0` e `y1`, iguais no 2D (seção B-B) e no 3D: igualmente
    espaçadas; na espinha com degrau maciço, só fora da largura da viga, `k_lados` de cada lado, até a face dela
    (D-554 item 13)."""
    g = arm.geo
    k = int(g["k_dist"])

    def faixa(a_, b_, n_):
        return [] if n_ <= 0 else [(a_ + b_) / 2.0] if n_ == 1 else [a_ + (b_ - a_) * i / (n_ - 1) for i in range(n_)]

    if g.get("k_lados"):
        fd = float(arm.peca("degrau distribuição").bitola) / 1000.0
        yv0, yv1 = g["faixa"]
        return faixa(y0, yv0 - fd / 2.0, g["k_lados"][0]) + faixa(yv1 + fd / 2.0, y1, g["k_lados"][1])
    ys = faixa(y0, y1, k)
    if g.get("ligacao", {}).get("n_u"):                    # D-2722: não cruza a perna dos U, encosta nela por fora
        yl = g["bv"] / 2.0 - arm.cobrimento
        folga = (g["ligacao"]["bitola"] + float(arm.peca("degrau distribuição").bitola)) / 2000.0 + FOLGA
        ys = [math.copysign(yl + folga, y) if abs(abs(y) - yl) < folga else y for y in ys]
    return ys


def _cruzamentos(polis, s):
    zs = []
    for pol in polis:
        for (ax, az), (bx, bz) in zip(pol, pol[1:] + pol[:1]):
            if abs(bx - ax) > 1e-12 and min(ax, bx) - 1e-9 <= s <= max(ax, bx) + 1e-9:
                zs.append(az + (s - ax) * (bz - az) / (bx - ax))
    return zs


def _ganchos_no_concreto(arm, apoios) -> None:
    """Os ganchos das pontas das barras da viga terminam a c da face do concreto (pedido do Eng. Rodrigo, 23/11/2026:
    «essa dobra para baixo está errada»: com a viga de apoio mais baixa que a inclinada, o gancho de h_v − 2c saía do
    concreto). O comprimento volta a ser a soma dos trechos."""
    from estructo.aplicacoes import escada_viga_desenho as evd
    polis = [evd._faixa_da_viga(arm, apoios)] + [list(a.retangulo()) for a in apoios]
    c = arm.cobrimento
    novas = []
    for p in arm.pecas:
        pts = [list(q) for q in p.pontos]
        if p.familia.startswith("viga") and len(pts) >= 3:
            for i, j in ((0, 1), (-1, -2)):
                e_, n_ = pts[i], pts[j]
                if abs(e_[0] - n_[0]) > 1e-6:
                    continue
                zs = _cruzamentos(polis, e_[0])
                if not zs:
                    continue
                hk = abs(n_[1] - e_[1])
                if e_[1] < n_[1]:
                    lim = min(zs) + c
                    if e_[1] < lim - 1e-4:
                        # não cabe para baixo: o gancho vira para cima, no concreto (como o do pé da principal), se
                        # couber mais para cima do que para baixo
                        cima, baixo = max(zs) - c - n_[1], n_[1] - lim
                        e_[1] = n_[1] + min(hk, cima) if cima > baixo else lim
                else:
                    e_[1] = min(e_[1], max(zs) - c)
            pts_t = tuple((round(x, 6), round(z, 6)) for x, z in pts)
            if pts_t != p.pontos:
                p = dataclasses.replace(p, pontos=pts_t, comprimento_cm=_trechos_cm(pts_t))
        novas.append(p)
    arm.pecas = novas
