"""MET.29w: a chapa de nó em que o banzo de dois perfis acaba, na cumeeira ou onde ele muda de inclinação (D-4460). As duas metades dele param junto do nó, cada uma
parafusada na chapa que passa entre os perfis, e as outras barras chegam por dentro, parafusadas ou, os tubos, rasgados e soldados. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import medidas_redondas
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

LigacaoInvalida = gl.LigacaoInvalida
JUNTAS = 0.005                   # m, entre as pontas das duas metades
QUASE_RETA = math.cos(math.radians(45.0))          # `ligacao_tipos.ANGULO_DA_METADE`


def a_outra_metade(obra, principal: str, barras: list[str]):
    """(barra, ponta do principal, ponta dela) quando o banzo duplo acaba no nó e continua, com o mesmo perfil, em outra das `barras`."""
    w = obra.de[principal][0]
    if not gl._dupla(w):
        return None
    for i in barras:
        q = obra.de[i][0]
        if q.nome != w.nome:
            continue
        for k, (p, n) in enumerate(gl._pontas(w)):
            for j, (r, m) in enumerate(gl._pontas(q)):
                if math.dist(p, r) < JUNTAS and float(n @ m) < -QUASE_RETA:
                    return i, k, j
    return None


def gerar(obra, v: dict, f, principal: str, outra: tuple, ids: list[str], outros: list[str]) -> None:
    from shapely.geometry import MultiPoint, Polygon
    if outros:
        raise LigacaoInvalida(f"o banzo acaba no nó, e a chapa entre os dois perfis dele não se prende também em {obra.nome(outros[0])}")
    if v["prender"] == lm.SOLDADA:
        raise LigacaoInvalida(f"o banzo acaba no nó, e as duas metades dele se parafusam na chapa: escolha «{lm.PARAFUSADA}» ou «{lm.NO_BANZO_DUPLO}» em «Barras na chapa»")
    if v["forma"] == lm.RETANGULAR:
        raise LigacaoInvalida(f"o banzo acaba no nó, e a chapa acompanha as duas metades dele: use o contorno «{lm.ENVOLVE}»")
    if abs(v["desvio"]) > 0.05:
        raise LigacaoInvalida(f"a chapa fica entre os dois perfis de {obra.nome(principal)}: deixe zero em «Deslocar a chapa»")
    j, k0, k1 = outra
    w = obra.de[principal][0]
    O, fora = gl._pontas(w)[k0]
    lidas = []                                              # (barra, prisma, ponta, ponto, direção para dentro dela)
    for i in ids:
        q = obra.de[i][0]
        if pf.perfil(q.nome).forma == "R":                  # a chapa de ponta ou de olhal dela (MET.39b e MET.39c) só vai na chapa de nó das barras que seguem
            raise LigacaoInvalida(f"{obra.nome(i)} é {'cabo de aço' if pf.do_cabo(q.nome) else 'barra redonda'}, que não se prende na chapa em que o banzo acaba: escolha outro nó")
        if v["prender"] == lm.PARAFUSADA and pf.perfil(q.nome).forma in pf.FECHADAS:          # a chapa parafusada na ponta do tubo (MET.38f), também só lá
            raise LigacaoInvalida(f"{obra.nome(i)} é tubo: solde na chapa, com o tubo rasgado, em «{lm.NO_BANZO_DUPLO}»")
        k, (p, n) = (k1, gl._pontas(q)[k1]) if i == j else min(enumerate(gl._pontas(q)), key=lambda x: math.dist(x[1][0], O))
        if math.dist(p, O) > 0.25:
            raise LigacaoInvalida(f"{obra.nome(i)} não chega ao fim de {obra.nome(principal)}")
        lidas.append((i, q, k, p, -n))
    soma = sum((d for i, _q, _k, _p, d in lidas if i != j), np.zeros(3))
    M = soma - (soma @ fora) * fora
    if np.linalg.norm(M) < 0.05:
        raise LigacaoInvalida("escolha também as barras que chegam ao nó por dentro do banzo")
    Y, X = gl._uni(M), gl._uni(w.R[:, 0])
    N = gl._uni(np.cross(X, Y))
    if any(abs(float(d @ N)) > gl.FORA_DO_PLANO or abs(float((p - O) @ N)) > 0.10 for _i, _q, _k, p, d in lidas):
        raise LigacaoInvalida("as barras e o banzo não estão no mesmo plano: faça uma chapa de nó para cada plano")
    no_eixo = {**v, "eixo": lm.PELO_MEIO}                    # o banzo fica onde foi lançado, pelo meio da altura
    metades = [gl._lida_na_chapa(obra, no_eixo, principal, w, k0, O, -fora, O, X, Y, N, 0.0),
               gl._lida_na_chapa(obra, no_eixo, *next(x for x in lidas if x[0] == j), O, X, Y, N, 0.0)]
    todas = [metades[1] if x[0] == j else gl._lida_na_chapa(obra, v, *x, O, X, Y, N, 0.0) for x in lidas]
    de_dentro = [b for b in todas if b is not metades[1]]

    # para fora do nó, em cada metade: no lado oposto ao das barras
    girar = lambda d: np.array([-d[1], d[0]])  # noqa: E731
    s = 1.0 if girar(metades[0].D)[1] < 0 else -1.0
    para_fora = [s * girar(metades[0].D), -s * girar(metades[1].D)]          # elas correm em sentidos opostos
    g = gl._uni(-(para_fora[0] + para_fora[1]))              # a bissetriz, para o lado das barras
    for b, n in zip(metades, para_fora):
        if b.quina and b.quina * float(b.W @ n) < 0:
            raise LigacaoInvalida(f"{obra.nome(b.ident)}: gire o perfil para as mesas ficarem do lado oposto ao das barras")

    d_furo = gl._d(v)
    borda = v["borda"] if v["borda"] is not None else gl._borda(d_furo[0])
    f.auto["borda"] = borda
    recuos, quantos, gabaritos = (gl._das_minhas(obra, v, c, rotulo, minimo, todas) for c, rotulo, minimo in (
        ("recuos", "Do nó a cada barra", 0.0), ("quantidades", "Parafusos por fila", 1.0), ("gabaritos", "Linha dos furos", 0.0)))
    if any(n is not None and (n != int(n) or n > 30) for n in quantos):
        raise LigacaoInvalida("parafusos por fila: use números inteiros até 30")
    _recuar(obra, v, metades, de_dentro)
    recuos = dict(zip((b.ident for b in todas), recuos))
    for b in todas:
        b.t = gl._acima(b.t) if recuos[b.ident] is None else recuos[b.ident]
    metades[0].t = metades[1].t                             # as duas são cortadas à mesma distância do nó
    de_cada = {b.ident: (v["quantidade"] if n is None else int(n), gab) for b, n, gab in zip(todas, quantos, gabaritos)}
    da_alma = [de_cada[b.ident][0] for b in de_dentro]
    f.auto["n_banzo"] = 4 if v["prender"] == lm.NO_BANZO_DUPLO else max(2, math.ceil(1.5 * max(da_alma)))
    de_cada[principal] = v["n_banzo"] or f.auto["n_banzo"], v["gabarito_banzo"]
    if quantos[todas.index(metades[1])] is None:
        de_cada[j] = de_cada[principal]

    pontos, furos, retas, tubos = [], [], [], []
    for b in (metades[0], *todas):
        n, gabarito = de_cada[b.ident]
        do_banzo, tubo = any(b is m for m in metades), pf.perfil(b.q.nome).forma in pf.FECHADAS
        cobre = 2 * borda + (n - 1) * v["passo"]
        if tubo:
            f.auto["cobre"] = max(f.auto.get("cobre", 0.0), gl._acima(max(60.0, 1.5 * b.largura)))
            cobre = v["cobre"] or gl._acima(max(60.0, 1.5 * b.largura))
        if 1000 * (b.q.s1 - b.q.s0) < b.t + cobre + 20.0:
            raise LigacaoInvalida(f"{obra.nome(b.ident)} é curta demais para esta chapa")
        filas = [] if tubo else gl._filas_de_furos(b, gabarito)
        rente = lg.borda_do_tubo(v["perna"] or 0.0) if tubo else 0.0
        lo, hi = (b.ws[0] - rente, b.ws[1] + rente) if v["forma"] == lm.ENVOLVE or do_banzo else (b.contato[0] - v["margem"], b.contato[1] + v["margem"])
        if do_banzo:                                        # do lado de fora, só até a borda dos furos: a chapa não aparece atrás do banzo, nem com os cantos arredondados
            f.auto["gabarito_banzo"] = abs((b.ws[1] if b.quina > 0 else b.ws[0]) - filas[0]) if b.quina else filas[-1] - filas[0]
            if float(b.W @ para_fora[0 if b is metades[0] else 1]) > 0:
                hi = min(max(hi - (v["medidas"] or 0.0), filas[-1] + 1.25 * d_furo[0]), filas[-1] + borda)
            else:
                lo = max(min(lo + (v["medidas"] or 0.0), filas[0] - 1.25 * d_furo[0]), filas[0] - borda)
        em = lambda x, y, b=b: b.E + x * b.D + y * b.W  # noqa: E731
        pontos += [em(x, y) for x in (b.t, b.t + cobre) for y in (lo, hi)]
        reta = [em(x, y) for x, y in ((b.t, b.ws[0]), (b.t + cobre + 80, b.ws[0]), (b.t + cobre + 80, b.ws[1]), (b.t, b.ws[1]))]
        for c, dela in retas:
            if c.lado * b.lado != -1 and Polygon(reta).intersection(Polygon(dela)).area > 0.5:
                raise LigacaoInvalida(f"{obra.nome(b.ident)} bate em {obra.nome(c.ident)}: aumente o recuo delas")
        retas.append((b, reta))
        if filas:
            meus = [em(b.t + borda + q * v["passo"], y) for q in range(n) for y in filas]
            furos += [(float(x), float(y), d_furo[1]) for x, y in meus]
            na_barra = min(filas[0] - b.contato[0], b.contato[1] - filas[-1])
            if na_barra < lg.borda_minima(d_furo[0]) - 0.5:
                f.avisar(f"{obra.nome(b.ident)}: furo a {na_barra:.0f} mm da borda da barra; a mínima da NBR 8800 é {lg.borda_minima(d_furo[0]):.0f} mm.")
            face = b.lado or 1
            f.parafusar("PB" if b is metades[0] else f"PF{todas.index(b) + 1}", [O + (x * X + y * Y + face * v["espessura"] / 2 * N) / 1000.0 for x, y in meus], -face * N, v)
        _cortar(f, b, X, Y, N)
        if tubo:
            tubos.append(b)
            if pf.perfil(b.q.nome).forma in ("TR", "TC"):   # o tubo abraça a chapa: as duas paredes se abrem até onde ela entra
                d3 = b.D[0] * X + b.D[1] * Y
                for y in b.ws:
                    parede = _ponta(b) + b.t / 1000 * d3 + (b.desvio * N + y * (b.W[0] * X + b.W[1] * Y)) / 1000.0
                    f.rasgar(b.ident, parede, parede + cobre / 1000 * d3, N, v["espessura"])

    contorno = _contorno(v, MultiPoint([tuple(p) for p in pontos]).convex_hull, g, pontos)
    if contorno.geom_type != "Polygon" or contorno.area < 400.0:
        raise LigacaoInvalida("não sobra chapa entre o banzo e as barras")
    if tubos:
        gl._rasgos_ate_a_chapa(f, contorno, tubos, O, X, Y, v["medidas"], lg.ALEM_DO_RASGO)
    cantos = [(round(x, 2), round(y, 2)) for x, y in contorno.simplify(0.05).exterior.coords[:-1]]
    if not Polygon(cantos).exterior.is_ccw:
        cantos.reverse()
    gl._conferir_furos(f, cantos, furos, d_furo[0])
    f.chapa("CH", O, X, Y, cantos, v["espessura"], v["aco"])
    if tubos:
        f.soldar("SB", "CH", [b.ident for b in tubos], v, v["onde"], ps.DOIS_LADOS)
    f.vista = gl.Vista(cantos, furos, [[tuple(map(float, p)) for p in r] for _b, r in retas], "Chapa de nó, de frente")


def _recuar(obra, v: dict, metades, de_dentro) -> None:
    """O que a folga pede: as duas metades recuam juntas, e as outras param antes delas e umas das outras."""
    from shapely.geometry import Polygon

    def tira(b, alem: float):
        return Polygon([tuple(b.E + x * b.D + y * b.W) for x, y in ((b.t, b.ws[0]), (b.t + alem, b.ws[0]), (b.t + alem, b.ws[1]), (b.t, b.ws[1]))])
    while tira(metades[0], 500.0).distance(tira(metades[1], 500.0)) < v["folga"] - 1e-6:
        for b in metades:
            b.t += 2.5
    postas = list(metades)
    for b in de_dentro:
        while any(c.lado * b.lado != -1 and tira(b, 2000.0).distance(tira(c, 2000.0)) < v["folga"] - 1e-6 for c in postas):
            b.t += 2.5
            if b.t > 1000.0:
                raise LigacaoInvalida(f"{obra.nome(b.ident)} chega quase na direção de outra barra do nó")
        postas.append(b)


def _ponta(b) -> np.ndarray:
    return b.q.origem + (b.q.s1 if b.ponta else b.q.s0) * b.q.R[:, 0]


def _cortar(f, b, X, Y, N) -> None:
    d = b.D[0] * X + b.D[1] * Y
    f.cortar(b.ident, _ponta(b) + b.t / 1000 * d, _ponta(b) - gl.PARA_FORA * d, -d)
    f.desvios.append((b.ident, b.ponta, gl._t((b.desvio * N + b.desce * (b.W[0] * X + b.W[1] * Y)) / 1000.0)))


def _contorno(v: dict, casco, g, cobertos):
    """Em medidas redondas a partir da borda de trás, no esquadro da bissetriz `g`; a calculada, quando serve neste nó."""
    from shapely.geometry import Polygon
    if not v["medidas"]:
        return casco
    ao_longo = np.array([-g[1], g[0]])
    no_quadro = lambda q: (float(np.dot(q, g)), float(np.dot(q, ao_longo)))  # noqa: E731
    try:
        exata = Polygon(medidas_redondas.pela_bissetriz([no_quadro(q) for q in casco.exterior.coords[:-1]], v["medidas"]))
        da_marca, dados = medidas_redondas.ler_cantos(v["cantos"])
        # o detalhe vale para nós com até 1° de diferença: a barra pode passar um pouco da borda
        sobra = 1.0 + math.tan(math.radians(1.0)) * max(math.hypot(*no_quadro(q)) for q in casco.exterior.coords)
        pronta = medidas_redondas.da_conta(dados if da_marca in ("", medidas_redondas.marca(v)) else [], [no_quadro(q) for q in cobertos], exata, v["medidas"], sobra)
        cantos = (pronta if pronta is not None else exata).exterior.coords[:-1]
    except ValueError as erro:
        raise LigacaoInvalida(f"cantos da chapa: {erro}") from None
    return Polygon([tuple(a * g + b * ao_longo) for a, b in cantos])
