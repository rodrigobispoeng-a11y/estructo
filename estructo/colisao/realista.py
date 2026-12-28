"""Ferro realista no 3D (pedido do Eng. Rodrigo, 23/11/2026, frente «Detalhe de armadura em 3D»). Sem Qt.

- Estribo fechado com os dois ganchos a 135° no mesmo canto (NBR 6118:2023 9.4.6.1: ponta reta ≥ 5øt e ≥ 5 cm; uso
  preferencial do 135° e ganchos em cima nas vigas, sem alternar: Manual de boas práticas, Nakajima et al., cap. 6
  e 7). O dobramento de 135° tem o mesmo pino D do canto (Tabela 9.2): o centro da dobra é o centro do canto de 90°,
  e as duas pontas são tangentes a esse círculo, uma de cada lado da barra do canto.
- Defasagem: o trecho que fecha o estribo (o último lado e o 2º gancho) vai deslocado, para fora do plano, de um
  diâmetro envolvente do estribo, para que as pontas não atravessem os lados vizinhos (no aço real o estribo fecha
  assim, uma perna encostada na outra). O deslocamento é feito no lado oposto ao canto do gancho (D-550, hipótese).
- Engarrafamento das barras no mesmo alinhamento: a menor bitola (empate: a que começa depois) desvia 1:6 e corre
  encostada na de bitola maior pelo trecho comum (pedido de 23/11/2026; inclinação 1:6 como o `propostas._engarrafar`
  dos pilares, NBR 6118:2023 9.4.2.1 não fixa a inclinação: D-550).

Geometria: m. As dobras seguem a `barra3d.curva` (raio no eixo = D/2 + ø/2, pino mínimo da Tabela 9.2).
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.colisao import barra3d as b3

INCLINACAO_ENGARRAFAMENTO = 6.0          # 1:6 (D-550, como os pilares, D-389)
FOLGA_DEFASAGEM = 0.0                    # m além do envolvente
FOLGA_RENTE = 0.001                      # m entre a ponta do gancho e a barra da capa por que ela passa (D-3882)
DEITADO = (40.0, 35.0, 30.0)             # graus entre o gancho e o lado maior, onde a 45° a ponta não cabe no estribo baixo (PRE.23q, D-3624)
ALCANCE_RENTE = 0.12                     # m do canto até a barra mais longe que esse gancho ainda contorna


def _v(a, b):
    return (b[0] - a[0], b[1] - a[1], b[2] - a[2])


def _u(v):
    n = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    return (v[0] / n, v[1] / n, v[2] / n)


def _m(p, v, t):
    return (p[0] + v[0] * t, p[1] + v[1] * t, p[2] + v[2] * t)


def _x(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def ponta_135(phi_mm: float) -> float:
    """m: ponta reta do gancho de 135° do estribo, máx(5øt; 5 cm) (NBR 6118:2023 9.4.6.1)."""
    return max(5.0 * phi_mm, 50.0) / 1000.0


def normal_do_plano(pts) -> tuple:
    """Normal unitária do polígono plano (Newell), com o sentido de componente dominante positiva."""
    n = [0.0, 0.0, 0.0]
    k = len(pts)
    for i in range(k):
        p, q = pts[i], pts[(i + 1) % k]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    n = _u(n)
    i = max(range(3), key=lambda j: abs(n[j]))
    return n if n[i] > 0 else (-n[0], -n[1], -n[2])


def canto_de_cima(pts) -> int:
    """Índice do canto dos ganchos: o mais alto (z); empate (estribo deitado ou os dois cantos de cima): o de maior x,
    depois o de maior y. Vigas: ganchos em cima, sem alternar (Manual de boas práticas, cap. 7)."""
    return max(range(len(pts)), key=lambda i: (round(pts[i][2], 6), round(pts[i][0], 6), round(pts[i][1], 6)))


def estribo_com_ganchos(b: b3.Barra3D, canto: int | None = None, defasagem: float | None = None,
                        voltas_extra: int = 0, sentido: float = 1.0, local: bool = False, abraco_ini: float = 0.0,
                        abraco_fim: float = 0.0, rente: bool = False, graus: float = 45.0) -> b3.Barra3D:
    """O estribo fechado `b` (polígono convexo de cantos retos, `fechada=True`) aberto no `canto` com dois ganchos de
    135°. `voltas_extra`: lados repetidos depois do canto (estribo fechado de torção com o lado de cima sobreposto,
    exemplo do escritório «C = normal + b»). `sentido` (±1) escolhe o lado da defasagem em relação à normal do plano
    (para dentro da peça no estribo da ponta). `local`: a defasagem só no fim do lado que chega ao canto, em rampa
    1:`INCLINACAO_ENGARRAFAMENTO` (o resto do estribo fica no plano: grampos que deitam no estribo não são cruzados,
    D-551). `abraco_ini`/`abraco_fim` (m): o gancho do início (perna no lado que sai do canto) / do fim (lado que chega)
    passa além do canto essa distância a mais, para abraçar também a barra que encosta na de canto pelo outro lado
    (engarrafada ou de encosto; D-551 opção A, a ponta entra depois das duas). `rente` (D-3882): depois da dobra
    de 45° do abraço, só a ponta reta da norma. `graus`: entre os ganchos, sem abraço, e o lado maior; as pontas seguem paralelas, tangentes à mesma
    dobra do canto. Devolve uma barra aberta com o mesmo id."""
    pts = [tuple(float(c) for c in p) for p in b.pontos]
    n = len(pts)
    if not b.fechada or n < 3:
        return b
    k = canto_de_cima(pts) if canto is None else canto % n
    pts = pts[k:] + pts[:k]                          # o canto dos ganchos é o 0
    nrm = normal_do_plano(pts)
    r = b3.raio_dobra(b)
    s_out = _u(_v(pts[0], pts[1]))                   # lado que sai do canto
    s_in = _u(_v(pts[-1], pts[0]))                   # lado que chega ao canto
    bis = _u(_v(s_in, s_out))                        # bissetriz para dentro
    # ganchos: o vértice do 135° fica na reta do lado, a √2·r do canto (centro da dobra = centro do canto de 90°)
    v1 = _m(pts[0], s_out, -math.sqrt(2.0) * r)
    v2 = _m(pts[0], s_in, math.sqrt(2.0) * r)
    perna = r * math.tan(math.radians(67.5)) + ponta_135(b.bitola)
    t1, t2 = _m(v1, bis, perna), _m(v2, bis, perna)
    antes_da_dobra = 3.0 * r                         # a dobra de 135° pede r·tg 67,5° = 2,41r de reta antes dela
    if graus != 45.0 and not (abraco_ini or abraco_fim or voltas_extra):
        do_que_sai = math.radians(graus if math.dist(pts[0], pts[1]) >= math.dist(pts[-1], pts[0]) else 90.0 - graus)
        para = _u(tuple(math.cos(do_que_sai) * a - math.sin(do_que_sai) * c for a, c in zip(s_out, s_in)))
        # cada dobra é de 180° menos o ângulo entre a ponta e o lado dela: a tangente vai do canto, a r, até r·tg da metade
        tg1, tg2 = (1.0 / math.tan(x / 2) for x in (do_que_sai, math.pi / 2 - do_que_sai))
        v1, v2 = _m(pts[0], s_out, r - r * tg1), _m(pts[0], s_in, r * tg2 - r)
        t1, t2 = _m(v1, para, r * tg1 + ponta_135(b.bitola)), _m(v2, para, r * tg2 + ponta_135(b.bitola))
        antes_da_dobra = max(antes_da_dobra, (tg2 + 0.5) * r)
    # abraço (D-551 opção A): a dobra de 135° vira 90° no canto + 45° depois da barra que encosta; o vértice dos 45°
    # fica no outro lado, a √2·r + abraço do canto (a ponta, paralela à bissetriz, passa a r do eixo dessa barra)
    perna_45 = r * math.tan(math.radians(22.5)) + ponta_135(b.bitola) if rente else perna
    inicio = [t1, v1]
    if abraco_ini > 0.0:
        w1 = _m(pts[0], s_in, -(math.sqrt(2.0) * r + abraco_ini))
        inicio = [_m(w1, bis, perna_45), w1, pts[0]]
    fim = [v2, t2]
    if abraco_fim > 0.0:
        w2 = _m(pts[0], s_out, math.sqrt(2.0) * r + abraco_fim)
        fim = [pts[0], w2, _m(w2, bis, perna_45)]
    extra = [pts[(1 + j) % n] for j in range(voltas_extra)]
    if voltas_extra:                                  # o lado sobreposto termina no canto seguinte, onde fecha
        v2 = _m(pts[voltas_extra % n], _u(_v(pts[(voltas_extra - 1) % n], pts[voltas_extra % n])), math.sqrt(2.0) * r)
        s_fim = _u(_v(pts[(voltas_extra - 1) % n], pts[voltas_extra % n]))
        s_prox = _u(_v(pts[voltas_extra % n], pts[(voltas_extra + 1) % n]))
        t2 = _m(v2, _u(_v(s_fim, s_prox)), perna)
        extra = extra[:-1]
        inicio, fim = [t1, v1], [v2, t2]
    d = ((b.diametro(True) / 1000.0 + FOLGA_DEFASAGEM) if defasagem is None else defasagem) * sentido
    # a defasagem entra no lado oposto ao canto (do canto 1 ao 2 de 4): o trecho do fecho fica todo a d do início
    if local and not voltas_extra:
        lado = math.dist(pts[-1], pts[0]) - math.sqrt(2.0) * r     # trecho reto do lado que chega (até v2)
        # o gancho do início abraçando corre neste lado
        reto = min(antes_da_dobra + (math.sqrt(2.0) * r + abraco_ini if abraco_ini > 0.0 else 0.0), 0.45 * lado)
        rampa = min(INCLINACAO_ENGARRAFAMENTO * abs(d), 0.9 * lado - reto)
        e2 = fim[0]                                                  # onde acaba a reta do lado que chega
        q1 = _m(_m(e2, s_in, -reto), nrm, d)                         # fim da rampa, já a d do plano
        q0 = _m(e2, s_in, -(reto + rampa))                           # início da rampa, ainda no plano
        cadeia = inicio + pts[1:] + [q0, q1] + [_m(p, nrm, d) for p in fim]
        return replace(b, pontos=tuple(_sem_colineares(cadeia)), fechada=False)
    meio = max(2, n // 2)
    cadeia = inicio + pts[1:meio]
    fecho = pts[meio:] + ([pts[0]] + extra if voltas_extra else []) + fim
    cadeia += [_m(p, nrm, d) for p in fecho]
    return replace(b, pontos=tuple(cadeia), fechada=False)


def realista(barras, sentido: float | None = None, local: bool = False, livrar: bool = False, contatos=(),
              so_livres: bool = False, serve=None, vizinhas=(), serve_abraco=None, deitar: bool = False) -> list:
    """Os estribos fechados (papel «estribo», uso «estribo», 4 cantos) com ganchos de 135° e defasagem; o resto igual.
    A defasagem vai para o lado do meio da distribuição (o centro dos estribos paralelos do mesmo elemento): o primeiro
    e o último estribo não avançam para as dobras das barras na ponta da peça (D-550). `sentido` (±1 na normal do
    plano, de componente dominante positiva) fixa o lado. `local`: defasagem só no fim do lado que fecha (D-551).
    `livrar`: o gancho vai para o primeiro canto (a partir do de cima, no sentido do polígono) cujas pontas não cruzam
    as outras barras (barra engarrafada que entra na diagonal do canto, estribos que se cruzam no bloco; D-551).
    `so_livres`: sem nenhum canto livre, o estribo fica fechado, sem os ganchos (D-3624). `serve(barra)`: o que mais
    o canto livre pede, como o cobrimento na mísula do consolo (D-3700). `vizinhas`: barras de outro desenho, que o gancho
    evita quando há canto para isso (as da capa, na viga pré-moldada; D-3882); `serve_abraco(barra)`:
    o que mais se pede (o cobrimento) do gancho que abraça uma barra, que sai do canto, ou que defasa para o lado da ponta da peça. `deitar`:
    sem lugar a 45°, o gancho vai mais deitado (`DEITADO`), para a ponta caber no estribo baixo (D-3624)."""
    alvo = [b for b in barras if b.fechada and b.papel == "estribo" and b.uso == "estribo" and len(b.pontos) == 4]
    grupos: dict = {}
    for b in alvo:
        nrm = normal_do_plano(b.pontos)
        chave = (b.elemento, tuple(round(x, 3) for x in nrm))
        grupos.setdefault(chave, []).append(sum(_esc(p, nrm) for p in b.pontos) / 4.0)
    saida = []
    for i_b, b in enumerate(barras):
        if any(b is a for a in alvo):
            nrm = normal_do_plano(b.pontos)
            pos = grupos[(b.elemento, tuple(round(x, 3) for x in nrm))]
            proprio = sum(_esc(p, nrm) for p in b.pontos) / 4.0
            meio = 0.5 * (min(pos) + max(pos))
            lado = sentido if sentido is not None else (-1.0 if meio < proprio - 1e-9 else 1.0)
            k0 = canto_de_cima(b.pontos)
            outras = saida + list(barras[i_b + 1:])   # como estão: as já abertas nos ganchos e as que ainda vêm
            novo, achou = None, False
            if perto := _que_passam_perto(b, vizinhas):
                antes = _folgas(b, perto)

                def livra(cand, perto=perto, antes=antes) -> bool:
                    return (serve is None or serve(cand)) and all(v >= antes.get(i, math.inf) - 1e-4 for i, v in _folgas(cand, perto).items())
                for rente in (False, True):
                    novo, achou = _com_o_gancho_livre(b, k0, lado, outras, local, livrar, contatos, livra, perto, rente, serve_abraco)
                    if achou or not livrar:
                        break
            if not achou:
                novo, achou = _com_o_gancho_livre(b, k0, lado, outras, local, livrar, contatos, serve)
            for graus in DEITADO if deitar and not achou else ():
                deitado, achou = _com_o_gancho_livre(b, k0, lado, outras, local, livrar, contatos, serve, graus=graus)
                if achou:
                    novo = deitado
                    break
            b = novo if novo is not None and (achou or not so_livres) else b
        saida.append(b)
    return saida


def _que_passam_perto(e: b3.Barra3D, vizinhas, folga: float = 0.03) -> list:
    lo, hi = ([f(p[k] for p in e.pontos) for k in range(3)] for f in (min, max))
    return [v for v in vizinhas if all(max(p[k] for p in v.pontos) > lo[k] - folga and min(p[k] for p in v.pontos) < hi[k] + folga for k in range(3))]


def _folgas(e: b3.Barra3D, vizinhas) -> dict[str, float]:
    """{id da vizinha que `e` interpenetra: m entre os eixos}."""
    from estructo.colisao import ocorrencias as oc
    ids = {v.id for v in vizinhas}
    return {i: o.distancia for o in oc.interpenetracoes([e, *vizinhas], ()) if e.id in o.ids for i in o.ids if i in ids}


def _com_o_gancho_livre(b, k0: int, lado: float, outras, local: bool, livrar: bool, contatos, serve,
                        vizinhas=(), rente: bool = False, serve_abraco=None, graus: float = 45.0) -> tuple:
    """(o estribo aberto ou None, se o gancho ficou livre). A ordem de preferência: o lado da defasagem do D-550, o gancho justo no canto,
    o canto de cima; só então o abraço (D-551 opção A) e, por fim, a defasagem para o outro lado. `rente`: o abraço é o de `_abraco`
    com o mesmo nome; `serve_abraco`: o que mais se pede de quem abraça ou defasa para o outro lado."""
    novo = None
    for sinal in ((lado, -lado) if livrar else (lado,)):
        for abracar in ((False, True) if livrar and graus == 45.0 else (False,)):
            for j in range(4 if livrar else 1):
                ab = _abraco(b, k0 + j, [*outras, *vizinhas], rente) if abracar else (0.0, 0.0)
                if abracar and not any(ab):
                    continue
                try:
                    cand = estribo_com_ganchos(b, canto=k0 + j, sentido=sinal, local=local, abraco_ini=ab[0], abraco_fim=ab[1], rente=rente, graus=graus)
                    b3.curva(cand)                     # as dobras cabem
                except (ValueError, ZeroDivisionError):
                    continue                           # trecho curto demais para a dobra
                if novo is None:
                    novo = cand
                if not livrar or ((serve is None or serve(cand)) and _ganchos_livres(cand, outras, contatos)
                                  and (serve_abraco is None or not abracar and sinal == lado or serve_abraco(cand))):
                    return cand, True
    return novo, False


def da_peca(barras, hospedeiros, contatos=()) -> list:
    """Os estribos de uma peça calculada (dente, consolo e cálice das calculadoras) com ganchos e defasagem, só onde não cruzam outra
    barra nem deixam o estribo com menos que o cobrimento nominal ou, se ele já não o tinha, com menos do que tinha; sem lugar em
    nenhum canto, o estribo fica fechado."""
    return realista(barras, local=True, livrar=True, contatos=contatos, so_livres=True, serve=com_o_cobrimento(barras, hospedeiros))


def com_o_cobrimento(barras, hospedeiros, quebras=None):
    """barra → se ela tem o cobrimento nominal ou, quando a fechada de mesmo id em `barras` já não o tinha, ao menos o que ela tinha.
    `quebras`: na peça ao longo de x, os x em que a seção dela muda, com as pontas; longe deles, a conta de um estribo vale para os iguais."""
    from estructo.colisao import ocorrencias as oc
    externas = oc.externas_do_concreto(hospedeiros)
    fechadas, antes = {b.id: b for b in barras if b.fechada}, {}

    def cobrimento(b) -> float:
        """m: o menor abaixo do nominal; infinito se não falta."""
        return min((o.distancia for o in oc.cobrimentos([b], hospedeiros, externas=externas) if o.severidade != "leve"), default=math.inf)

    prontas: dict = {}
    longe = 2 * ALCANCE_RENTE

    def serve(b) -> bool:
        xs = [p[0] for p in b.pontos]
        if quebras is None or any(min(xs) - longe < q < max(xs) + longe for q in quebras):
            return confere(b)
        x = fechadas[b.id].pontos[0][0]
        chave = (sum(q < x for q in quebras), b.bitola, tuple((round(p[0] - x, 6), round(p[1], 6), round(p[2], 6)) for p in b.pontos))
        if chave not in prontas:
            prontas[chave] = confere(b)
        return prontas[chave]

    def confere(b) -> bool:
        tem = cobrimento(b)
        if tem < math.inf and b.id not in antes:
            antes[b.id] = cobrimento(fechadas[b.id])
        return tem == math.inf or tem >= antes[b.id] - oc.TOL
    return serve


def _abraco(b: b3.Barra3D, canto: int, outras, rente: bool = False) -> tuple[float, float]:
    """Quanto cada gancho do canto vai além para abraçar a barra que a ponta cruzaria (D-551 opção A).

    No plano do estribo, a partir do vértice do canto: a = avanço ao longo do lado que sai, c = ao longo do lado que
    chega (para dentro); a barra de canto assentada tem a = c, e u = a − c mede o quanto ela se afasta da diagonal. A
    ponta do gancho do fim corre paralela à bissetriz em u = √2·r + abraço; a do início em u = −(√2·r + abraço). Uma
    barra que corta o plano perto do canto com eixo a menos de (øe + øl)/2 da reta da ponta faz o gancho ir até
    abraço = |u| + √2·máx(0; (øe + øl)/2 − r) (a ponta passa a máx(r; (øe + øl)/2) do eixo), repetido até nenhuma
    cruzar. Devolve (abraco_ini, abraco_fim) em m.
    `rente` (D-3882): a barra não assenta na dobra, e a ponta passa a (øe + øl)/2 + `FOLGA_RENTE` do eixo dela, mesmo com
    r maior; vê as barras até `ALCANCE_RENTE` do canto. É o que deixa a ponta descer entre duas barras da capa."""
    pts = [tuple(float(c) for c in p) for p in b.pontos]
    n = len(pts)
    k = canto % n
    c, s_out, s_in = pts[k], _u(_v(pts[k], pts[(k + 1) % n])), _u(_v(pts[k - 1], pts[k]))
    nrm = normal_do_plano(pts)
    h = _esc(c, nrm)
    r = b3.raio_dobra(b)
    perna = r * math.tan(math.radians(67.5)) + ponta_135(b.bitola)
    alcance = ALCANCE_RENTE if rente else 0.08
    perto = []                                           # (u, w ao longo da bissetriz, mínimo entre eixos)
    for lb in outras:
        if lb.id == b.id or lb.papel == "estribo" or len(lb.pontos) < 2:
            continue
        for p0, p1 in zip(lb.pontos, lb.pontos[1:]):
            d0, d1 = _esc(p0, nrm) - h, _esc(p1, nrm) - h
            if d0 * d1 > 0 or abs(d0 - d1) < 1e-9:
                continue                                 # o trecho não corta o plano (ou corre nele)
            t = d0 / (d0 - d1)
            d = _v(c, tuple(p0[i] + t * (p1[i] - p0[i]) for i in range(3)))
            a, cc = _esc(d, s_out), -_esc(d, s_in)
            if -0.002 < a < alcance and -0.002 < cc < alcance:
                perto.append((a - cc, (a + cc) / math.sqrt(2.0), (b.bitola + lb.bitola) / 2000.0 + (FOLGA_RENTE if rente else 0.0)))
    ini = fim = 0.0
    for _ in range(4):
        antes = (ini, fim)
        for u, w, lim in perto:
            if w > perna + 2.0 * r:
                continue                                 # além do alcance da ponta
            falta = math.sqrt(2.0) * (lim - r)           # barra maior que a de canto: a ponta passa a lim, não a r
            falta = falta if rente else max(0.0, falta)
            if (rente or u > 0.0) and abs(u - (math.sqrt(2.0) * r + fim)) / math.sqrt(2.0) < lim - 1e-6:
                fim = max(fim, u + falta + 1e-5)
            if (rente or u < 0.0) and abs(-u - (math.sqrt(2.0) * r + ini)) / math.sqrt(2.0) < lim - 1e-6:
                ini = max(ini, -u + falta + 1e-5)
        if (ini, fim) == antes:
            break
    return (ini, fim)


def _ganchos_livres(e: b3.Barra3D, outras, contatos=()) -> bool:
    """Os ganchos e o trecho defasado de `e` sem interpenetração (C1 exato, o mesmo da verificação, com os contatos
    declarados da colocação) com as barras que passam perto deles."""
    from estructo.colisao import ocorrencias as oc
    pts = list(e.pontos[:3]) + list(e.pontos[-5:])
    folga = 0.03
    lo = [min(p[k] for p in pts) - folga for k in range(3)]
    hi = [max(p[k] for p in pts) + folga for k in range(3)]
    perto = []
    for lb in outras:
        if lb.id == e.id:
            continue
        if any(max(p[k] for p in lb.pontos) < lo[k] or min(p[k] for p in lb.pontos) > hi[k] for k in range(3)):
            continue
        perto.append(lb)
    if not perto:
        return True
    return not any(e.id in o.ids for o in oc.interpenetracoes([e] + perto, contatos))


def _esc(p, n) -> float:
    return p[0] * n[0] + p[1] * n[1] + p[2] * n[2]


# --- engarrafamento -------------------------------------------------------------------------------------------------
def _reta(b: b3.Barra3D):
    """(início, fim, direção) do trecho reto de uma barra de 2 pontos; None para barra dobrada."""
    if len(b.pontos) != 2:
        return None
    a, z = b.pontos
    return a, z, _u(_v(a, z))


def engarrafar(barras, lateral, inclinacao: float = INCLINACAO_ENGARRAFAMENTO) -> tuple[list, set]:
    """Engarrafa as barras retas paralelas cujos eixos se interpenetram (mesmo alinhamento, ou quase) num trecho comum:
    a de bitola menor (empate: a que começa depois ao longo do eixo) corre encostada na outra, do lado `lateral`
    (vetor unitário perpendicular ao eixo, ou função barra → vetor), pelo trecho comum, e desvia a 1:`inclinacao`
    entre o seu eixo e essa posição. Uma barra pode engarrafar em mais de uma (nas duas pontas). Devolve as barras e os
    pares em contato esperado (emenda por contato)."""
    barras = list(barras)
    contatos: set = set()
    retas = {k: _reta(b) for k, b in enumerate(barras)}
    trechos: dict = {}                                       # índice da menor → [(lo, hi, deslocamento)]
    for i in range(len(barras)):
        for j in range(i + 1, len(barras)):
            a, b = barras[i], barras[j]
            ra, rb = retas[i], retas[j]
            if ra is None or rb is None or a.papel != "longitudinal" or b.papel != "longitudinal":
                continue
            dir_ = ra[2]
            if abs(abs(sum(dir_[k] * rb[2][k] for k in range(3))) - 1.0) > 1e-9:
                continue
            soma = (a.diametro(True) + b.diametro(True)) / 2000.0
            w = _v(ra[0], rb[0])
            al = sum(w[k] * dir_[k] for k in range(3))
            perp_b = tuple(w[k] - al * dir_[k] for k in range(3))      # eixo de b em relação ao de a
            if math.sqrt(sum(c * c for c in perp_b)) >= soma - 1e-9:
                continue
            ta = sorted(sum(_v(ra[0], p)[k] * dir_[k] for k in range(3)) for p in (ra[0], ra[1]))
            tb = sorted(sum(_v(ra[0], p)[k] * dir_[k] for k in range(3)) for p in (rb[0], rb[1]))
            lo, hi = max(ta[0], tb[0]), min(ta[1], tb[1])
            if hi - lo <= 1e-9:
                continue
            menor_b = (b.bitola < a.bitola - 1e-9) or (abs(b.bitola - a.bitola) < 1e-9 and tb[0] >= ta[0])
            k_menor = j if menor_b else i
            menor = barras[k_menor]
            lat = _u(lateral(menor) if callable(lateral) else lateral)
            # posição no trecho comum: o eixo da maior + lat·soma; o deslocamento é medido do eixo da própria menor
            alvo_rel = tuple(lat[k] * soma - (perp_b[k] if menor_b else -perp_b[k]) for k in range(3))
            rm = retas[k_menor]                                # trecho comum no referencial da própria menor
            tm = sorted(sum((ra[0][q] + dir_[q] * t - rm[0][q]) * rm[2][q] for q in range(3)) for t in (lo, hi))
            trechos.setdefault(k_menor, []).append((tm[0], tm[1], alvo_rel))
            contatos.add(frozenset((a.id, b.id)))
    for k, lista in trechos.items():
        b = barras[k]
        r = retas[k]
        o, dir_ = r[0], r[2]
        t0, t1 = 0.0, math.dist(r[0], r[1])
        ponto = lambda t, d: tuple(o[c] + dir_[c] * t + d[c] for c in range(3))   # noqa: E731
        zero = (0.0, 0.0, 0.0)
        pts = []
        cursor, estado = t0, zero
        for lo, hi, d in _emendas_juntas(lista, inclinacao, b.bitola / 1000.0):
            rampa = math.sqrt(sum(c * c for c in d)) * inclinacao
            if lo <= t0 + 1e-9:
                pts.append(ponto(t0, d))
            else:
                ini = max(cursor, lo - rampa)
                pts.append(ponto(cursor, estado))
                if ini > cursor + 1e-9:
                    pts.append(ponto(ini, zero))
                pts.append(ponto(lo, d))
            pts.append(ponto(hi, d))
            cursor, estado = min(t1, hi + rampa), zero
            if hi >= t1 - 1e-9:
                cursor, estado = t1, d
                break
            pts.append(ponto(cursor, zero))
        if cursor < t1 - 1e-9:
            pts.append(ponto(t1, zero))
        barras[k] = replace(b, pontos=tuple(_sem_colineares(pts)), pino=b.pino or _pino_folgado(b))
    return barras, contatos


def _emendas_juntas(lista, inclinacao: float, reto: float) -> list[tuple]:
    """Os trechos desviados em ordem. Dois tão próximos que a barra não chega a correr `reto` (m) no eixo entre eles viram um só, com o maior dos dois
    desvios (PRE.13n: antes o eixo voltava para trás)."""
    modulo = lambda d: math.sqrt(sum(c * c for c in d))   # noqa: E731
    saida: list[tuple] = []
    for lo, hi, d in sorted(lista, key=lambda x: x[0]):
        if saida and sum(p * q for p, q in zip(saida[-1][2], d)) > 0 and lo - modulo(d) * inclinacao < reto + saida[-1][1] + modulo(saida[-1][2]) * inclinacao:
            a, b, antes = saida[-1]
            saida[-1] = (a, max(b, hi), max(antes, d, key=modulo))
        else:
            saida.append((lo, hi, d))
    return saida


def _pino_folgado(b: b3.Barra3D) -> float:
    """mm: o desvio 1:6 é dobra suave; o pino mínimo de gancho basta (Tabela 9.2), sem trecho curto demais."""
    from estructo.desenho.barra import pino_minimo
    return pino_minimo(b.bitola, b.aco if b.aco in ("50A", "60A") else "50A", "longitudinal") or 5.0 * b.bitola


def _sem_colineares(pts: list) -> list:
    saida = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, p, q = saida[-1], pts[k], pts[k + 1]
        if math.dist(a, p) < 1e-9:
            continue
        u, w = _u(_v(a, p)), _u(_v(p, q)) if math.dist(p, q) > 1e-9 else _u(_v(a, p))
        if abs(sum(u[i] * w[i] for i in range(3)) - 1.0) < 1e-12:
            continue
        saida.append(p)
    if math.dist(saida[-1], pts[-1]) > 1e-9:
        saida.append(pts[-1])
    return saida
