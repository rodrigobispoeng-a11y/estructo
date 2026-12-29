"""Geometria das macros de linhas de corrente, fechamento e mão-francesa (MET.20e, D-3147 a D-3149). Sem Qt.

O fechamento são as longarinas de pilar a pilar, os montantes que dividem o vão grande e as correntes delas. O vento chega às longarinas em
`analitico.vento_paredes`; o que cada peça trava, em `aco.verificacao_edificio`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import contorno_da_parede as cp
from estructo.modelo.aberturas_metalicas import JUNTO, NO_APOIO, na_parede, na_viga, passa
from estructo.modelo.conjuntos_metalicos import MINIMA, PERTO, ConjuntoInvalido, _Barras, _escalar, _partes, _soma, _unitario
from estructo.modelo.perfis_metalicos import na_altura, perfil

NA_LINHA = 0.05              # m: folga entre a terça e o que a apoia
VIZINHA = 4.0                # m: terças ou longarinas mais afastadas que isto não formam painel de corrente
DUAS_LINHAS = 6.0            # m: vão a partir do qual a escolha automática passa a duas linhas
VAO_MINIMO = 1.0             # m: entre os dois banzos de um pilar treliçado não há vão de longarina
ALTURA_DA_MAO = 0.10         # m: menos que isto entre a terça e o banzo inferior não cabe mão-francesa


# --- correntes ------------------------------------------------------------------------------------------------------
def _linhas(saida: _Barras, nome: str, filas: list, t0: float, t1: float, n: int, perfis: tuple[str, str, str], alto: bool, baixo: bool = False,
            r: str = "") -> None:
    """As `n` linhas do vão [t0, t1] entre as `filas` (funções t → ponto, de baixo para cima). No painel de cima (`alto`) e no de baixo
    (`baixo`), as inclinadas vão da linha aos apoios e uma escora fecha o painel (arranjo da D-3065)."""
    reta, inclinada, escora = perfis
    ultimo = len(filas) - 2
    for k in range(1, n + 1):
        t = t0 + (t1 - t0) * k / (n + 1)
        apoios = (t0, t1) if n == 1 else (t0,) if k == 1 else (t1,)
        for i, (f, g) in enumerate(zip(filas, filas[1:])):
            em_cima, embaixo = alto and i == ultimo, baixo and i == 0 and ultimo > 0
            saida.por(f"{r}{'E' if em_cima or embaixo else 'C'}{nome}.{k}.{i + 1}", f(t), g(t), escora if em_cima or embaixo else reta, bm.CORRENTE)
            for j, a in enumerate(apoios if em_cima or embaixo else (), 1):
                saida.por(f"{r}I{nome}.{k}.{i + 1}.{j}", *((f(t), g(a)) if em_cima else (g(t), f(a))), inclinada, bm.CORRENTE)


def _horizontal(b) -> bool:
    return abs(b.fim[2] - b.inicio[2]) <= NA_LINHA and b.comprimento > NA_LINHA


def _aguas(filas: list[tuple[float, float]]) -> list[list[int]]:
    """Os índices de cada água, do beiral à cumeeira; `filas`: (s, z) em ordem de s. Terças afastadas demais separam os painéis."""
    aguas, atual, sobe = [], [0], 0                          # corta em cada cumeeira e em cada calha
    for i in range(1, len(filas)):
        dz = filas[i][1] - filas[i - 1][1]
        sentido = 0 if abs(dz) < 0.01 or ate_o_encontro(filas, i - 1) is not None else 1 if dz > 0 else -1
        if sentido != sobe and i > 1:
            aguas.append(atual)
            atual = [i - 1]
        sobe = sentido
        atual.append(i)
    aguas.append(atual)
    aguas = [g[::-1] if filas[g[0]][1] > filas[g[-1]][1] + 0.01 else g for g in aguas]
    saida = []
    for agua in aguas:
        atual = agua[:1]
        for i in agua[1:]:
            if math.dist(filas[i], filas[atual[-1]]) > VIZINHA:
                saida.append(atual)
                atual = []
            atual.append(i)
        saida.append(atual)
    return [a for a in saida if len(a) > 1]


def ate_a_cumeeira(filas, i: int) -> float | None:
    """AS.9n: da terça `i` à cumeeira, em planta, quando ela e a seguinte são o par dos dois lados dela: vizinhas, com as águas retas descendo para
    fora e se encontrando entre as duas. Com águas diferentes, as duas ficam em cotas diferentes. None quando não são."""
    if i < 1 or i + 2 >= len(filas) or filas[i + 1][0] - filas[i][0] >= cj.VAO_DA_CUMEEIRA:
        return None

    def rampa(a: int, b: int) -> float:
        return (filas[b][1] - filas[a][1]) / (filas[b][0] - filas[a][0])
    d, sobe, desce = filas[i + 1][0] - filas[i][0], rampa(i - 1, i), rampa(i + 2, i + 1)
    if sobe < 0.01 or -desce < 0.01:
        return None

    def arco(sinal: int, a: int, inclina: float) -> bool:
        """O trecho de trás, na mesma água, com outra inclinação. Na água de duas terças ele já passou para a vizinha."""
        b, c = a - sinal, a - 2 * sinal
        if not 0 <= b < len(filas):
            return False
        r = rampa(b, a)
        na_vizinha = r * inclina <= 0 or abs(r) < 0.01 or abs(filas[a][0] - filas[b][0]) < cj.VAO_DA_CUMEEIRA and 0 <= c < len(filas) and rampa(c, b) * inclina <= 0
        return not na_vizinha and abs(r - inclina) > 0.02 * abs(inclina)
    if arco(1, i - 1, sobe) or arco(-1, i + 2, desce):
        return None
    x = (filas[i + 1][1] - filas[i][1] - desce * d) / (sobe - desce)
    return x if 0.1 * d < x < 0.9 * d else None


def ate_a_calha(filas, i: int) -> float | None:
    """AS.9o: o mesmo, no par dos dois lados do ponto baixo entre duas águas."""
    return ate_a_cumeeira([(s, -z) for s, z in filas], i)


def ate_o_encontro(filas, i: int) -> float | None:
    x = ate_a_cumeeira(filas, i)
    return ate_a_calha(filas, i) if x is None else x


def na_cumeeira(filas, agua) -> bool:
    """O par de terças dos dois lados da cumeeira ou da calha, ou duas vizinhas na mesma cota. Entre elas não há água: na cumeeira vai só a corrente reta."""
    i, j = min(agua[0], agua[-1]), max(agua[0], agua[-1])
    return len(agua) == 2 and abs(filas[i][0] - filas[j][0]) < cj.VAO_DA_CUMEEIRA and (
        abs(filas[i][1] - filas[j][1]) < 0.01 or j == i + 1 and ate_o_encontro(filas, i) is not None)


def correntes(c, v: dict, barras, grupos, abertos=()) -> _Barras:
    ids = set(c.base)
    for g in grupos:                                         # uma terça da macro traz todas as dela, também as que ela ganhar depois
        ids |= g if g & ids else set()
    tercas = [b for b in barras if b.id in ids and b.funcao == "Terça" and _horizontal(b)]
    if not tercas:
        raise ConjuntoInvalido("escolha as terças")
    u = _unitario([q - p for p, q in zip(tercas[0].inicio, tercas[0].fim)])
    u = _unitario((u[0], u[1], 0.0))
    w = (-u[1], u[0], 0.0)
    w = w if (w[0], w[1]) > (0.0, 0.0) else (u[1], -u[0], 0.0)      # a água A é a mesma, qualquer que seja o sentido das terças
    if any(_escalar(u, [q - p for p, q in zip(b.inicio, b.fim)]) < 0 for b in tercas):
        u = (-w[1], w[0], 0.0)                               # AS.9n: as de uma água vão ao contrário das da outra; os vãos se contam no sentido da macro delas

    def local(p):
        return _escalar(p, u), _escalar(p, w), p[2]
    linhas = []                                              # (t0, t1, s, z)
    for b in tercas:
        (ta, sa, za), (tb, sb, zb) = local(b.inicio), local(b.fim)
        if abs(sa - sb) <= NA_LINHA:
            linhas.append((min(ta, tb), max(ta, tb), (sa + sb) / 2, (za + zb) / 2))
    if abertos:                                              # AS.9d: a terça cortada no vão conta inteira, e sai a corrente que passaria por ele
        linhas = _inteiras(linhas, local, abertos)
    planos: list[list] = []                                  # [t, [(s0, z0, s1, z1)]] das peças que apoiam as terças
    for b in cj.em_retas(barras):
        if b.funcao not in cj.APOIAM:
            continue
        (ta, sa, za), (tb, sb, zb) = local(b.inicio), local(b.fim)
        if abs(ta - tb) > NA_LINHA or abs(sa - sb) < NA_LINHA:
            continue
        p = next((p for p in planos if abs(p[0] - ta) <= NA_LINHA), None)
        if p is None:
            planos.append(p := [ta, []])
        p[1].append((sa, za, sb, zb) if sa < sb else (sb, zb, sa, za))

    def apoia(p) -> bool:
        return any(t0 - NA_LINHA <= p[0] <= t1 + NA_LINHA and s0 - NA_LINHA <= s <= s1 + NA_LINHA
                   and abs(z0 + (z1 - z0) * (s - s0) / (s1 - s0) - z) <= NA_LINHA for t0, t1, s, z in linhas for s0, z0, s1, z1 in p[1])
    ts = [p[0] for p in planos if apoia(p)]
    if len(ts) < 2:                                          # terças sobre vigas do pavimento ou pilares: de ponta a ponta
        ts = [t for x in linhas for t in x[:2]]
    ts = _sem_repetir(ts)
    saida, perfis = _Barras(), (v["perfil"], v["perfil_inclinada"], v["perfil_escora"])
    for vao, (t0, t1) in enumerate(zip(ts, ts[1:]), 1):
        filas: list[tuple[float, float]] = []
        for a, b, s, z in sorted(linhas, key=lambda x: x[2]):
            if a <= t0 + NA_LINHA and b >= t1 - NA_LINHA and (not filas or math.dist(filas[-1], (s, z)) > NA_LINHA):
                filas.append((s, z))
        if t1 - t0 < VAO_MINIMO or len(filas) < 2:
            continue
        n = v["linhas"] or (1 if t1 - t0 <= DUAS_LINHAS + PERTO else 2)
        for q, agua in enumerate(_aguas(filas)):
            pontos = [(lambda t, s=filas[i][0], z=filas[i][1]: _soma((0.0, 0.0, z), (t, u), (s, w))) for i in agua]
            par = na_cumeeira(filas, agua)
            if par and ate_a_calha(filas, min(agua)) is not None:            # AS.9o: a corrente passaria por dentro da calha
                continue
            _linhas(saida, f"{vao}{chr(65 + q)}", pontos, t0, t1, n, perfis, v["inclinadas"] != cj.SEM_INCLINADA and not par,
                    v["inclinadas"] == cj.NAS_DUAS and not par)
    for chave in [k for k, b in saida.items() if any(x.passa(b.inicio, b.fim) for x in abertos)]:
        del saida[chave]
    if not saida:
        raise ConjuntoInvalido(f"as correntes precisam de duas terças do mesmo vão a até {VIZINHA:.0f} m uma da outra")
    return saida


def _inteiras(linhas, local, abertos) -> list[tuple[float, float, float, float]]:
    """As linhas de terça com os vãos da cobertura fechados."""
    saida = []
    filas: list[tuple] = []                                  # (s, z, trechos)
    for a, b, s, z in linhas:
        fila = next((f for f in filas if math.dist(f[:2], (s, z)) <= PERTO), None)
        if fila is None:
            filas.append(fila := (s, z, []))
        fila[2].append((a, b))
    for s, z, trechos in filas:
        for x in abertos:
            (ta, sa, _za), (tb, sb, _zb) = local(x.ponto(x.a0, x.s0)), local(x.ponto(x.a1, x.s1))
            if min(sa, sb) < s < max(sa, sb) and any(abs(t - q) <= NA_LINHA for par in trechos for t in par for q in (ta, tb)):
                trechos.append((min(ta, tb), max(ta, tb)))
        juntos: list[list[float]] = []
        for a, b in sorted(trechos):
            if juntos and a <= juntos[-1][1] + PERTO:
                juntos[-1][1] = max(juntos[-1][1], b)
            else:
                juntos.append([a, b])
        saida += [(a, b, s, z) for a, b in juntos]
    return saida


def _sem_repetir(ts) -> list[float]:
    saida: list[float] = []
    for t in sorted(ts):
        if not saida or t - saida[-1] > NA_LINHA:
            saida.append(t)
    return saida


# --- fechamento -----------------------------------------------------------------------------------------------------
def fechamento(c, v: dict, barras, pilares, vigas, base: float, vaos=()) -> _Barras:
    a, b, _topo_b, topo_a = c.pontos[:4]
    contorno = cp.do_fechamento(c)
    if min(math.dist(a, b), math.dist(a, topo_a)) < 0.5 or abs(a[2] - b[2]) > NA_LINHA or math.dist(a[:2], topo_a[:2]) > NA_LINHA:
        raise ConjuntoInvalido("marque dois cantos opostos da parede, numa vista de pé")
    if v["primeira"] > topo_a[2] - a[2] - MINIMA:
        raise ConjuntoInvalido("a primeira longarina fica acima do painel")
    u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
    n = (-u[1], u[0], 0.0)
    n = n if _escalar(n, c.normal) >= 0 else tuple(-x for x in n)
    saida = _Barras()
    for r, desvio in cj._repeticoes(v, c.normal):  # noqa: SLF001
        _parede(saida, r, v, _soma(a, (1.0, desvio)), math.dist(a, b), topo_a[2], u, n, barras, pilares, vigas, base, vaos, contorno)
    return saida


def _parede(saida: _Barras, r: str, v: dict, pe, largura: float, topo: float, u, n, barras, pilares, vigas, base: float, aberturas=(), contorno=None) -> None:
    def local(p):
        """(ao longo da parede, cota, afastamento dela)."""
        d = [x - y for x, y in zip(p, pe)]
        return _escalar(d, u), p[2], _escalar(d, n)

    def no_plano(b):
        p, q = local(b.inicio), local(b.fim)
        return (p[:2], q[:2]) if max(abs(p[2]), abs(q[2])) <= NA_LINHA else None
    de_pe, cobertura, travessas = [], [], []                 # (x, z0, z1); (x0, z0, x1, z1); idem
    for b in cj.em_retas(barras, 2 * NA_LINHA):
        if b.funcao in bm.NAO_CRUZAM or (m := no_plano(b)) is None:
            continue
        (x0, z0), (x1, z1) = sorted(m)
        if x1 - x0 <= NA_LINHA:
            de_pe.append((x0, min(z0, z1), max(z0, z1), b.funcao))
        else:
            travessas.append((x0, z0, x1, z1))
            if b.funcao in ("Viga de cobertura", "Banzo") and max(z0, z1) >= topo - NA_LINHA:
                cobertura.append((x0, z0, x1, z1))
    dos_pilares = [x for x, _z, d in (local((*p, pe[2])) for p in pilares) if abs(d) <= NA_LINHA]
    dos_pilares += [x for x, z0, z1, funcao in de_pe if funcao in ("Banzo", "Barra") and z0 <= pe[2] + NA_LINHA and z1 > topo - 0.5]
    dos_pilares = _sem_repetir(x for x in dos_pilares if -NA_LINHA <= x <= largura + NA_LINHA)
    vaos = [(x0, x1) for x0, x1 in zip(dos_pilares, dos_pilares[1:]) if x1 - x0 >= VAO_MINIMO]
    if not vaos and contorno is None:
        raise ConjuntoInvalido("marque o painel de pilar a pilar: as longarinas vão de um ao outro")

    def alto(x: float) -> float | None:
        """A cota da cobertura sobre `x`, quando a parede sobe até ela."""
        zs = [z0 + (z1 - z0) * (x - x0) / (x1 - x0) for x0, z0, x1, z1 in (cobertura if v["oitao"] else ()) if x0 - NA_LINHA <= x <= x1 + NA_LINHA]
        return max(zs) if zs and max(zs) > topo + MINIMA else None

    def ponto(x, z):
        return _soma((pe[0], pe[1], z), (x, u))

    def tem_apoio(x: float, z: float) -> bool:
        p = ponto(x, z)
        if any(x0 - NA_LINHA <= x <= x1 + NA_LINHA and abs(z0 + (z1 - z0) * (x - x0) / (x1 - x0) - z) <= NA_LINHA for x0, z0, x1, z1 in travessas):
            return True
        return na_viga((p[0], p[1], z), vigas)
    abertos = _abertos(aberturas, pe, u, largura, dos_pilares, max([topo, *(z for q in cobertura if v["oitao"] for z in (q[1], q[3]))]))
    if contorno is not None:                                 # AS.9z2
        inteiras = cp.barras(saida, r, v, contorno, dos_pilares, abertos, travessas, tem_apoio, {cota for _p, _q, cota, _h in vigas}, base, ponto, n)
        for t, (x0, x1, zs) in enumerate(inteiras, 1):
            _correntes_da_parede(saida, r, t, zs, x0, x1, v, ponto, local, abertos)
        return
    montantes: dict[float, float] = {}                       # x → cota do topo
    ombreiras: dict[float, str] = {}                         # x → perfil das que vão do pé ao alto da parede
    vaos = [vaos[k] for k in cj._vaos_escolhidos(v, len(vaos))]  # noqa: SLF001
    trechos = []                                             # vãos de longarina
    for x0, x1 in vaos:
        dentro = [q for q in abertos if x0 < (q.x0 + q.x1) / 2 < x1 and q.inteira]
        lados = {x: q.perfil for q in dentro for x in (q.x0, q.x1) if x0 + PERTO < x < x1 - PERTO}
        ombreiras |= lados
        xs = [x0]
        for a, b in zip([x0, *sorted(lados)], [*sorted(lados), x1]):
            m = 1 if any(q.x0 <= (a + b) / 2 <= q.x1 for q in dentro) else _partes(b - a, v["vao_maximo"])
            xs += [a + (b - a) * k / m for k in range(1, m + 1)]
        abertos = [q if q.inteira else replace(q, x0=_encostado(q.x0, xs[1:-1]), x1=_encostado(q.x1, xs[1:-1])) for q in abertos]
        if cai := next(((x, q) for x in xs[1:-1] for q in abertos if not q.inteira and q.x0 + PERTO < x < q.x1 - PERTO), None):
            raise ConjuntoInvalido(f"{cai[1].nome} passa por um montante de fechamento; escolha ombreiras do pé ao alto da parede, mude a abertura ou "
                                   "aumente o vão da longarina")
        trechos += zip(xs, xs[1:])
        for x in xs[1:-1]:
            cota = alto(x)
            if cota is None and not tem_apoio(x, topo):
                raise ConjuntoInvalido("o montante de fechamento precisa de uma viga ou barra no alto do painel; lance-a antes ou aumente o vão da "
                                       "longarina")
            if pe[2] > base + NA_LINHA and not tem_apoio(x, pe[2]):
                raise ConjuntoInvalido("o montante de fechamento precisa de uma viga embaixo quando o painel não começa no nível mais baixo")
            montantes[x] = topo if cota is None else cota
    for letra, xs in (("M", [x for x in montantes if x not in ombreiras]), ("O", ombreiras)):
        for k, x in enumerate(sorted(xs), 1):
            saida.por(f"{r}{letra}{k}", ponto(x, pe[2]), ponto(x, montantes[x]), ombreiras.get(x, v["perfil_montante"]), bm.MONTANTE,
                      (v["pe"] == "Articulado", True), n)

    def ate_onde(x: float) -> float:
        """Até que cota há onde prender a longarina em `x`."""
        if x in montantes:
            return montantes[x]
        z = topo
        for _x, z0, z1, _f in sorted(q for q in de_pe if abs(q[0] - x) <= NA_LINHA):
            z = z1 if z0 <= z + NA_LINHA else z
        return max(z, topo)
    primeira = pe[2] + v["primeira"]
    partes = _partes(topo - primeira, v["espacamento"])
    passo = (topo - primeira) / partes
    cotas = [primeira + k * passo for k in range(partes + (1 if v["topo"] else 0))]
    maximo = max([topo, *(z for q in cobertura for z in (q[1], q[3]))]) if v["oitao"] else topo
    k = 1
    while topo + k * passo < maximo - MINIMA:
        cotas.append(topo + k * passo)
        k += 1
    for t, (x0, x1) in enumerate(trechos, 1):
        limite = min(ate_onde(x) for x in (x0, x1))
        de_cobrir = max(limite, topo)
        filas = [z for z in cotas if z <= topo + 1e-6 or z <= limite - NA_LINHA]
        for i, z in enumerate(filas):
            de = pe[2] if i == 0 else (filas[i - 1] + z) / 2
            ate = de_cobrir if i + 1 == len(filas) else (z + filas[i + 1]) / 2
            aqui = [q for q in abertos if q.x1 > x0 and q.x0 < x1]
            for sufixo, (a, b) in zip(("", *"bcdefghijk"), _fora(x0, x1, [q for q in aqui if q.z0 - JUNTO <= z <= q.z1 + JUNTO])):
                vazio = sum(max(0.0, min(b, q.x1) - max(a, q.x0)) * max(0.0, min(ate, q.z1) - max(de, q.z0)) for q in aqui)
                saida.por(f"{r}L{i + 1}.{t}{sufixo}", ponto(a, z), ponto(b, z), v["perfil"], bm.LONGARINA, (True, True), n,
                          carga_permanente=round(v["permanente"] * (ate - de - vazio / (b - a)), 6))
        _correntes_da_parede(saida, r, t, filas, x0, x1, v, ponto, local, abertos)


def _correntes_da_parede(saida: _Barras, r: str, t: int, filas, x0: float, x1: float, v: dict, ponto, local, abertos) -> None:
    if v["linhas"] and len(filas) > 1 and x1 - x0 >= VAO_MINIMO:
        antes, perfis = set(saida), (v["perfil_corrente"], v["perfil_inclinada"], v["perfil_inclinada"])
        _linhas(saida, str(t), [(lambda x, z=z: ponto(x, z)) for z in filas], x0, x1, v["linhas"], perfis, True, r=r)
        for chave in [k for k in saida if k not in antes and any(_passa(*(local(p)[:2] for p in (saida[k].inicio, saida[k].fim)), q) for q in abertos)]:
            del saida[chave]


@dataclass(frozen=True)
class _Aberto:
    """Uma abertura nas coordenadas da parede."""
    nome: str
    x0: float
    x1: float
    z0: float
    z1: float
    inteira: bool
    perfil: str


def _encostado(x: float, apoios) -> float:
    """O apoio a até 15 cm de `x`, ou o próprio."""
    return min((a for a in apoios if abs(a - x) <= NO_APOIO), key=lambda a: abs(a - x), default=x)


def _abertos(vaos, pe, u, largura: float, dos_pilares, maximo: float) -> list[_Aberto]:
    saida: list[_Aberto] = []
    for vao in vaos:
        trecho = na_parede(vao, pe, u, largura)
        if trecho is None or vao.z1 <= pe[2] or vao.z0 >= maximo:
            continue
        x0, x1 = (_encostado(x, dos_pilares) for x in trecho)
        if x0 < -NA_LINHA or x1 > largura + NA_LINHA or vao.z1 > maximo + NA_LINHA:
            raise ConjuntoInvalido(f"{vao.nome} passa da parede do fechamento")
        if any(x0 + NA_LINHA < p < x1 - NA_LINHA for p in dos_pilares):
            raise ConjuntoInvalido(f"{vao.nome} passa por um pilar")
        novo = _Aberto(vao.nome, x0, x1, vao.z0, vao.z1, vao.inteira, vao.v["perfil_inteira"])
        if outro := next((q for q in saida if min(q.x1, x1) - max(q.x0, x0) > PERTO and (min(q.z1, novo.z1) - max(q.z0, novo.z0) > -JUNTO
                                                                                    or q.inteira or novo.inteira)), None):
            raise ConjuntoInvalido(f"{vao.nome} e {outro.nome} ocupam o mesmo lugar da parede")
        saida.append(novo)
    return saida


def _fora(x0: float, x1: float, abertos) -> list[tuple[float, float]]:
    """Os pedaços de [x0, x1] que sobram entre as aberturas."""
    saida, x = [], x0
    for q in sorted(abertos, key=lambda q: q.x0):
        if q.x0 - x > PERTO:
            saida.append((x, q.x0))
        x = max(x, q.x1)
    return [*saida, (x, x1)] if x1 - x > PERTO else saida


def _passa(p, q, a: _Aberto) -> bool:
    """Se o segmento p–q entra na abertura ou acaba numa longarina que deu lugar à verga ou ao peitoril."""
    return passa(p, q, (a.x0 - PERTO, a.x1 + PERTO), (a.z0 - JUNTO, a.z1 + JUNTO))


# --- mão-francesa ---------------------------------------------------------------------------------------------------
def _mesa_de_baixo(b, linha, s: float, normal) -> tuple:
    """O vetor da linha da viga de alma cheia à mesa de baixo dela, na abscissa `s` de `linha`, com a posição (MET.32) e a altura do perfil ali."""
    x = s if math.dist(linha[0], b.inicio) <= math.dist(linha[0], b.fim) else bm.desenvolvimento(b) - s
    t = bm.fracao(b, x)
    return _soma(bm.deslocamento(b, t), (-na_altura(perfil(b.perfil), t).h / 2000, normal))


def maos(c, v: dict, barras, pilares, conjuntos=()) -> _Barras:
    g = cj.porticos(barras, c.base, pilares, c.eixos, conjuntos)
    por_id = {b.id: b for b in barras}
    o = g.linhas[0][0]
    d = _unitario((-g.n[1], g.n[0], 0.0))

    def local(p):
        """(no plano do pórtico, cota, ao longo das terças)."""
        w = [x - y for x, y in zip(p, o)]
        return _escalar(w, d), p[2], _escalar(w, g.n)
    tercas = []                                              # (s, z, de, até)
    for b in barras:
        if b.funcao == "Terça":
            p, q = local(b.inicio), local(b.fim)
            if abs(p[0] - q[0]) <= NA_LINHA and abs(p[1] - q[1]) <= NA_LINHA:
                tercas.append((p[0], p[1], min(p[2], q[2]), max(p[2], q[2])))
    if not tercas:
        raise ConjuntoInvalido("a mão-francesa prende na terça: lance as terças antes")
    inferiores = [(p, q) if p[0] < q[0] else (q, p) for b in barras if b.funcao == "Banzo inferior"
                  for p, q in ((local(b.inicio), local(b.fim)),) if abs(p[2] - q[2]) <= NA_LINHA and abs(p[0] - q[0]) > NA_LINHA]
    saida, feitos, cumeeiras, com_mao = _Barras(), [], cj._cumeeiras(g.linhas), set()  # noqa: SLF001
    for k, linha in enumerate(g.linhas):
        (s0, z0, _), (s1, z1, _) = (local(p) for p in linha)
        L = math.dist(*linha)
        if (arco := g.arcos[k]) is None:
            nela = _sem_repetir((s - s0) / (s1 - s0) * L for s, z, _a, _b in tercas if min(s0, s1) - NA_LINHA <= s <= max(s0, s1) + NA_LINHA
                                and abs(z0 + (z1 - z0) * (s - s0) / (s1 - s0) - z) <= NA_LINHA)
        else:
            pontos = [(*(x + s * y for x, y in zip(o[:2], d)), z) for s, z, _a, _b in tercas]
            nela = _sem_repetir(x for p in pontos for x in (arco.abscissa(p),) if math.dist(p, arco.em(x)) <= NA_LINHA)
        escolhidas = sorted({*range(0, len(nela), v["cada"]), *(() if not nela else (len(nela) - 1,))})
        for i in escolhidas:
            de_cima = g.no(k, nela[i], 0.0)
            # a cumeeira é das duas águas; com uma terça de cada lado, uma mão-francesa basta
            alto = next((q for q, p in enumerate(cumeeiras) if i == len(nela) - 1 and math.dist(de_cima, p) < cj.VAO_DA_CUMEEIRA / 2), None)
            if any(math.dist(de_cima, p) <= NA_LINHA for p in feitos) or alto in com_mao:
                continue
            com_mao |= {alto} - {None}
            feitos.append(de_cima)
            for j, x in enumerate(g.posicoes, 1):
                topo = g.no(k, nela[i], x)
                s, z, _t = local(topo)
                sob = [p[1] + (q[1] - p[1]) * (s - p[0]) / (q[0] - p[0]) for p, q in inferiores
                       if abs(p[2] - x) <= NA_LINHA and p[0] - PERTO <= s <= q[0] + PERTO]
                sob = [w for w in sob if w < z - PERTO]
                if sob:
                    embaixo = (topo[0], topo[1], max(sob))
                else:                                        # alma cheia: a mesa de baixo, a meia altura do eixo
                    embaixo = _soma(topo, (1.0, _mesa_de_baixo(por_id[g.ids[k]], linha, nela[i], g.normal(k, nela[i]))))
                altura = math.dist(topo, embaixo)
                if sob and altura < ALTURA_DA_MAO:
                    continue
                corre = v["distancia"] or altura
                lados = [q for q in (1, -1) if any(abs(ts - s) <= NA_LINHA and abs(tz - z) <= NA_LINHA and a - PERTO <= x + q * corre <= b + PERTO
                                                   for ts, tz, a, b in tercas)]
                for q in lados if v["lados"] == cj.DOIS_LADOS else lados[:1]:
                    saida.por(f"{j}|{chr(65 + k)}{i + 1}{'a' if q > 0 else 'b'}", _soma(topo, (q * corre, g.n)), embaixo, v["perfil"], bm.MAO)
    if not saida:
        raise ConjuntoInvalido("nenhuma terça sobre as barras escolhidas com altura para a mão-francesa")
    return saida
