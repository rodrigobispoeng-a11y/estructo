"""MET.38f2: o tubo rasgado por onde passa uma chapa, nas soldas do modelo (D-4354 e D-4355). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

Com o rasgo na ponta do tubo, a chapa é a de nó ou a do tubo, que se parafusa na de nó, encostada numa face dela ou entre duas chapas de fora: a força da barra segue até a chapa
de nó, e aqui se confere tudo por onde ela passa. Com o rasgo no meio do tubo, a chapa o atravessa e a parede se confere em `chapa_em_pe_no_tubo`."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import chapa_de_no as cn
from estructo.aco import cordoes as cd
from estructo.aco import fabricacao as fb
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco import tubo_na_chapa as tn
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

CURTA = "Comprimento da solda ao longo do tubo, pelo menos a largura dele"
NO_MEIO = 0.002                  # m, do meio da chapa ao meio do rasgo
NA_PONTA = 0.005                 # m, do começo do rasgo ao fim do tubo
ABERTA = 30.0                    # graus que o canto entre a chapa e a parede do tubo redondo passa de 90 (D-3350)
ALINHADOS = 1.0                  # mm, dos furos de uma fila
TORCE = 0.05                     # da torção que a chapa mais fina aguenta: até aqui se despreza
SEM_FORCA = 0.01                 # kN e kN·m
SOLTO = 0.01                     # kN·m, o momento que um parafuso só não segura
TOTAL = "a chapa no rasgo do tubo se solda com filetes, e não com penetração total"
FECHADO = "a chapa encosta no tubo num ângulo fechado demais para o filete"
OUTRO_JEITO = "a chapa do tubo não se prende como nas ligações que o programa confere: encostada na chapa de nó ou entre duas chapas"
SEM_APOIO = "a chapa de nó não se solda em nada que a segure, e o caminho da força daí em diante não se confere"
PARAFUSADA = "a chapa de nó se parafusa no que a segura, e essa parte da ligação não se confere"
UM_PARAFUSO = "a barra gira num parafuso só: a força fora do eixo dela não tem quem a segure"
SEM_ARRANJO = "os parafusos não formam filas ao longo do tubo"
OBLONGO = "furo oblongo na chapa do tubo"
TORCIDA = "a barra chega torcida à chapa, e a ligação não se confere com torção"
FORA_DA_CHAPA = "a força da barra não chega à chapa: os furos ou o tubo ficam fora dela"


# --- o contato ----------------------------------------------------------------------------------------------------------
def regioes(ligados: dict, a, b) -> list[cd.Regiao]:
    """Onde a chapa passa nos rasgos das paredes do tubo: uma região por parede e trecho, na face de fora dela; vazia se não é isso."""
    from shapely.geometry import LineString, Polygon, box
    for tubo, chapa in ((a, b), (b, a)):
        if chapa.nome or not tubo.nome or tubo.id not in ligados or pf.perfil(tubo.nome).forma not in ("TR", "TC"):
            continue
        saida, lados = [], set()
        t, X = chapa.s1 - chapa.s0, tubo.R[:, 0]
        for p, q, n, largura in ligados[tubo.id].rasgos:
            p, q, n = (np.array(x, float) for x in (p, q, n))
            na_chapa = chapa.local(np.array([p, q]))
            if abs(float(n @ chapa.R[:, 0])) < 0.999 or np.abs(na_chapa[:, 0] - (chapa.s0 + chapa.s1) / 2).max() > NO_MEIO or 1000 * t > largura:
                continue
            r = tubo.R[:, 1:] @ tubo.local(p)[1:]
            r = r - float(r @ n) * n
            r, corte = r / np.linalg.norm(r), LineString(na_chapa[:, 1:]).intersection(Polygon(chapa.secao))
            o = p - float(tubo.local(p)[0]) * X
            for g in getattr(corte, "geoms", [corte]):
                if g.geom_type != "LineString" or g.is_empty:              # os da outra ponta, no mesmo plano
                    continue
                s = [float(tubo.local(chapa.origem + chapa.R[:, 1:] @ np.array(c))[0]) for c in g.coords]
                s0, s1 = max(min(s), tubo.s0), min(max(s), tubo.s1)
                if s1 - s0 > cd.MENOR:
                    y = np.cross(r, X)               # X × y = r: a normal sai do tubo
                    f = box(s0, -t / 2, s1, t / 2)
                    saida.append(cd.Regiao(o, X, y, f, (f, f), (False, False), rasgada=True))
                    lados.add(bool(r @ np.cross(n, X) > 0))
        if len(lados) == 2:
            return saida
    return []


def _quem(a, b) -> tuple:
    return (a, b) if a.nome else (b, a)


def na_ponta(a, b, rs) -> np.ndarray | None:
    """A ponta do tubo, se é nela que está o rasgo."""
    tubo, _chapa = _quem(a, b)
    for s, qual in ((tubo.s0, 0), (tubo.s1, 2)):
        if any(abs(r.poligono.bounds[qual] - s) < NA_PONTA for r in rs):
            return tubo.origem + s * tubo.R[:, 0]
    return None


def grupos(a, b, s: ps.SoldaMetalica, rs) -> list[cd.Grupo]:
    """Um filete de cada lado da chapa em cada parede. Atrás dele, a parede do tubo; a chapa, só se o atravessa, porque na ponta quem conta é o rasgamento dela inteira."""
    if s.tipo == ps.TOTAL:
        raise cd.SemConta(TOTAL)
    tubo, chapa = _quem(a, b)
    p, t = pf.perfil(tubo.nome), 1000 * (chapa.s1 - chapa.s0)
    lados = (1,) if s.lados == ps.UM_LADO else (1, -1)
    da_chapa = 0.0 if na_ponta(a, b, rs) is not None else t / len(lados)
    fundos = (p.tw, da_chapa) if tubo is a else (da_chapa, p.tw)
    cordoes = []
    for r in rs:
        s0, y0, s1, y1 = r.poligono.bounds
        raio = np.linalg.norm(tubo.local(r.o)[1:])
        abertura = math.degrees(math.asin(min(abs(float((r.o - tubo.origem) @ r.y)) / raio, 1.0))) if p.forma == "TC" else 0.0
        if abertura > ABERTA:
            raise cd.SemConta(FECHADO)
        cordoes += [cd.Cordao(r.ponto((s0, y)), r.ponto((s1, y)), r.normal, t / 2, fundos, True, abertura) for y in (y1, y0)[:len(lados)]]
    return [cd.Grupo(cordoes, False)]


# --- o caminho até a chapa de nó ----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Furos:
    """Os parafusos de um lado da ligação, nos eixos da barra: x para dentro dela, a partir da ponta do tubo, e w na largura; mm."""
    xw: np.ndarray
    grupo: object                # `ParafusosMetalicos`
    direcao: int                 # para onde a chapa do meio os puxa na tração: 1 para dentro da barra

    @property
    def d(self) -> float:
        return fb.PARAFUSOS[self.grupo.diametro][0]

    @property
    def furo(self) -> float:
        return self.grupo.largura_do_furo

    def filas(self) -> tuple[list[float], list[float]]:
        """(os x, os w) do arranjo retangular."""
        eixos = []
        for q in self.xw.T:
            v: list[float] = []
            for c in sorted(q):
                if not v or c - v[-1] > ALINHADOS:
                    v.append(float(c))
            eixos.append(v)
        if len(eixos[0]) * len(eixos[1]) != len(self.xw):
            raise cd.SemConta(SEM_ARRANJO)
        return eixos[0], eixos[1]


class _Quadro:
    """O plano das chapas, com a origem na ponta do tubo."""

    def __init__(self, tubo, ponta, n) -> None:
        self.o = ponta
        self.D = tubo.R[:, 0] * (1.0 if abs(float(tubo.local(ponta)[0]) - tubo.s0) < 1e-6 else -1.0)
        self.n = n
        self.W = np.cross(self.n, self.D)

    def xw(self, pontos) -> np.ndarray:
        q = 1000 * (np.asarray(pontos, float) - self.o)
        return np.column_stack([q @ self.D, q @ self.W])

    def contorno(self, chapa) -> np.ndarray:
        return self.xw([chapa.origem + chapa.R[:, 1:] @ np.array(c) for c in chapa.secao])

    def ponto(self, x: float, w: float = 0.0) -> np.ndarray:
        return self.o + (x * self.D + w * self.W) / 1000


def _ate_a_borda(contorno, p, d) -> float:
    """mm, do ponto à borda da chapa na direção `d`."""
    from shapely.geometry import LineString, Point, Polygon
    chapa = Polygon(contorno)
    if not chapa.contains(Point(p)):
        raise cd.SemConta(FORA_DA_CHAPA)
    corte = chapa.intersection(LineString([p, np.add(p, 1e4 * np.array(d, float))]))
    return round(max(g.length for g in getattr(corte, "geoms", [corte]) if g.distance(Point(p)) < 1e-6), 3)


def _borda_mais_perto(contorno, pontos) -> float:
    """mm, em qualquer direção."""
    from shapely.geometry import Point, Polygon
    return round(min(Polygon(contorno).exterior.distance(Point(p)) for p in pontos), 3)


def _largura(contorno, x: float, sentido: int, comprimento: float, entre: float, minima: float = 0.0) -> float:
    """mm da seção de Whitmore em `x`, com a força espalhada desde `comprimento` antes dela."""
    c = cn.Chapa(tuple(map(tuple, contorno)), 1.0, None, (), 0.0)
    entre = max(entre, minima - 2 * comprimento * cn.ESPALHA)
    largura = sum(cn._corte(c, cn.Ponta((x, 0.0), (float(sentido), 0.0), comprimento, entre)))  # noqa: SLF001
    if largura <= 0:
        raise cd.SemConta(FORA_DA_CHAPA)
    return largura


def _apoios(v, quadro: _Quadro, chapa, tubo) -> tuple[tuple, set]:
    """(os trechos em que a borda da chapa se solda no que a segura, no plano dela, as barras a que eles levam). A barra soldada de lado nela, a que chega de topo e o tubo rasgado são outras barras do nó."""
    saida, barras = [], set()
    for a, b, rs in v.contatos[chapa.id]:
        if tubo in (a, b):
            continue
        outra = b if chapa is a else a
        for r in rs:
            if abs(float(r.normal @ chapa.R[:, 0])) > 0.5 or (_chega(outra, a, b, rs, r) if outra.nome else not _segura(v, outra, chapa)):
                continue
            barras |= {outra.id} if outra.nome else {x[0] for x in _alcanca(v, outra.id, chapa.id)}
            x0, y0, x1, y1 = r.poligono.bounds
            meio = ((x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)) if x1 - x0 > y1 - y0 else (((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1))
            saida.append(tuple(map(tuple, quadro.xw([r.ponto(q) for q in meio]))))
    return tuple(saida), barras


def _alcanca(v, de: str, sem: str) -> set:
    """As barras (com a ponta ou o meio em que se prendem) e o concreto a que se chega da peça `de` por soldas, parafusos e chapas, sem passar pela chapa `sem`."""
    visto, achados, fila = {sem}, set(), [de]
    while fila:
        i = fila.pop()
        visto.add(i)
        for no in ((i, k) for k in range(len(v.prismas.get(i, ())))):
            for x in (x for u in v.de.get(no, ()) for x in (u.a, u.b)):
                if len(x) != 2:
                    achados.add(x)
                elif x[0] not in visto:
                    fila.append(x[0])
    return achados


def _chega(barra, a, b, rs, r) -> bool:
    """Se a barra acaba nesta solda, de topo ou rasgada: ela é que se apoia na chapa."""
    return na_ponta(a, b, rs) is not None if r.rasgada else r.na_ponta[0 if barra is a else 1]


def _segura(v, peca, sem) -> bool:
    """Se por esta chapa se chega ao concreto ou à lateral de uma barra: a nervura solta e a chapa em que outra barra do nó se solda de topo não seguram nada."""
    visto, fila = {sem.id}, [peca.id]
    if any(x[-1] == "concreto" for x in _alcanca(v, peca.id, sem.id)):
        return True
    while fila:
        i = fila.pop()
        visto.add(i)
        for a, b, rs in v.contatos[i]:
            outra = b if a.id == i else a
            if outra.nome and any(not _chega(outra, a, b, rs, r) for r in rs):
                return True
            if not outra.nome and outra.id not in visto:
                fila.append(outra.id)
    return False


def _so_de_barras(v, no, dela: set, apoiam: set) -> None:
    """`cd.SemConta` se a chapa de nó se parafusa no que a segura, e não só nas outras barras: essa parte do caminho não se confere aqui. `dela`: as peças da ligação desta barra;
    `apoiam`: as barras em que ela se solda, porque perto da ponta do pilar o lugar não diz se ele acaba ali."""
    vizinhos = {x for u in v.de.get((no.id, 0), ()) for x in (u.a, u.b)}
    for i in {i for ids, _lugar, _d in v.parafusos_da.get(no.id, ()) for i in ids} - {no.id} - dela:
        presos = {x for x in vizinhos if x[0] == i} if any(p.nome for p in v.prismas.get(i, ())) else _alcanca(v, i, no.id)
        if any(x[-1] in ("meio", "concreto") or x[0] in apoiam for x in presos):
            raise cd.SemConta(PARAFUSADA)


def _parafusos(v, quadro: _Quadro, chapa, outras: set) -> _Furos | None:
    """Os que prendem a chapa exatamente em `outras`."""
    dela = [(lugar, v.do_parafuso[tuple(lugar)]) for ids, lugar, _d in v.parafusos_da.get(chapa.id, ()) if set(ids) - {chapa.id} == outras]
    if not dela:
        return None
    if len({(g.diametro, g.classe, g.largura_do_furo) for _l, g in dela}) > 1:
        raise cd.SemConta(OUTRO_JEITO)
    if any(g.oblongo_em(i) for _l, g in dela for i in (chapa.id, *outras)):
        raise cd.SemConta(OBLONGO)
    return _Furos(quadro.xw([x for x, _g in dela]), dela[0][1], 0)


def _caminho(v, quadro: _Quadro, tubo, chapa) -> tuple:
    """(chapa do tubo ou None, chapa de nó, chapas de fora, [furos])."""
    conjuntos = {frozenset(set(ids) - {chapa.id}) for ids, _lugar, _d in v.parafusos_da.get(chapa.id, ())}
    trechos, barras = _apoios(v, quadro, chapa, tubo)
    if not conjuntos or trechos:                       # a que se solda no apoio, ou só se solda, é a de nó
        _so_de_barras(v, chapa, set(), barras)
        return None, chapa, (), []
    if v.juntas[chapa.id] - {tubo.id}:
        raise cd.SemConta(OUTRO_JEITO)
    if any(p.nome for ids in conjuntos for i in ids for p in v.prismas.get(i, ())):
        raise cd.SemConta(PARAFUSADA)
    unica = lambda i: v.prismas[i][0] if len(v.prismas.get(i, ())) == 1 and not v.prismas[i][0].nome else None  # noqa: E731
    outras = next(iter(conjuntos))
    if len(conjuntos) != 1 or any(unica(i) is None for i in outras):
        raise cd.SemConta(OUTRO_JEITO)
    dela = _parafusos(v, quadro, chapa, set(outras))
    if len(outras) == 1:
        return chapa, unica(next(iter(outras))), (), [dela]
    if len(outras) == 2:
        fora = tuple(unica(i) for i in sorted(outras))
        do_outro_lado = {frozenset(ids) for i in outras for ids, _lugar, _d in v.parafusos_da[i] if chapa.id not in ids}
        no = {i for ids in do_outro_lado for i in ids} - outras
        if len(no) == 1 and do_outro_lado == {outras | no} and (no_ := unica(next(iter(no)))) and not any(v.presas[i] for i in outras):
            return chapa, no_, fora, [dela, _parafusos(v, quadro, no_, set(outras))]
    raise cd.SemConta(OUTRO_JEITO)


def _espessura(chapa) -> float:
    return 1000 * (chapa.s1 - chapa.s0)


def conferir(v, a, b, rs, pontas: list[tuple]) -> tuple[list[tuple], np.ndarray]:
    """([(conferência, combinação)], m do centro da solda à linha de ação da força) da ponta do tubo e das chapas até a de nó, com a força das `pontas`."""
    nada = np.zeros(3)
    tubo, chapa = _quem(a, b)
    quadro = _Quadro(tubo, na_ponta(a, b, rs), chapa.R[:, 0])
    quadro.o = quadro.o + float((chapa.origem + (chapa.s0 + chapa.s1) / 2 * chapa.R[:, 0] - quadro.o) @ quadro.n) * quadro.n       # no meio da chapa
    if (lida := v._somar(pontas, quadro.o)) is None or max(np.abs(q).max() for q in lida[1:]) < SEM_FORCA:  # noqa: SLF001
        return [], nada                                                        # quem chama diz que a barra não está no pórtico ou que chega sem força
    lingua, no, fora, furos = _caminho(v, quadro, tubo, chapa)
    contas = _Conta(v, quadro, pontas)

    # o tubo e a chapa dentro dele
    paredes = quadro.xw([r.ponto((r.poligono.bounds[0], 0.0)) for r in rs])[:, 1]
    p, entre = pf.perfil(tubo.nome), float(np.ptp(paredes))
    comprimento = min(sum(1000 * (r.poligono.bounds[2] - r.poligono.bounds[0]) for r, w in zip(rs, paredes) if (w > paredes.mean()) == lado) for lado in (True, False))
    por_fora = p.h if p.forma == "TC" else p.h + p.b - entre
    contas.maior(lambda n: tn.secao_rasgada(n, 1e6 * v.secao(tubo, tubo.s0).area, p.tw, _espessura(chapa), tn.excentricidade_do_rasgado(p.forma == "TC", entre, por_fora),
                                             comprimento, v.aco(tubo).fu), contas.traciona)
    da_chapa, t = v.aco(chapa), _espessura(chapa)
    contas.maior(lambda n: _com_nome(lig.rasgamento_em_bloco(n, 2 * comprimento * t, 2 * comprimento * t, entre * t, da_chapa.fy, da_chapa.fu), "Rasgamento da chapa junto do tubo"),
                 contas.traciona)
    contas.lista.append((pt.do_rasgado(por_fora, p.tw), contas.nomes[0]))
    if p.forma == "TR":
        contas.lista.append((lig.Conferencia(CURTA, "NBR 16239, 5.1.1", round(comprimento, 1), round(entre, 1), "mm", False), contas.nomes[0]))

    apoios, barras = _apoios(v, quadro, no, tubo)
    if lingua is not None:
        _so_de_barras(v, no, {chapa.id, *(f.id for f in fora)}, barras)
    if not apoios:
        raise cd.SemConta(SEM_APOIO)
    contorno_no = quadro.contorno(no)
    apoiada = cn.Chapa(tuple(map(tuple, contorno_no)), _espessura(no), v.aco(no), apoios, 0.0)
    if lingua is None:
        largura = _largura(contorno_no, 0.0, 1, comprimento, entre)
        k = cn.K_CANTO if cn._em_canto(apoiada) else cn.K_UMA_BORDA  # noqa: SLF001
        livre = _ate_o_apoio(apoiada, 0.0, largura)
        contas.folha(tn.Folha("chapa de nó", apoiada.t, apoiada.aco, largura, livre, k), 0.0, -livre)
        return contas.lista, nada

    if fora:
        do_tubo, do_no = furos
        furos = [_Furos(do_tubo.xw, do_tubo.grupo, 1), _Furos(do_no.xw, do_no.grupo, -1)]
        desvio, planos, pega = 0.0, 2, _espessura(fora[0]) + _espessura(fora[1])
    else:
        furos = [_Furos(furos[0].xw, furos[0].grupo, 1)]
        desvio, planos, pega = (_espessura(chapa) + _espessura(no)) / 4, 1, 0.0          # metade da excentricidade em cada uma
    lado = float((no.origem + (no.s0 + no.s1) / 2 * no.R[:, 0] - quadro.o) @ quadro.n)   # da chapa do tubo para a de nó
    recuo = math.copysign(desvio / 1000, lado) * quadro.n if desvio else nada
    perto_do_no = furos[-1]
    xs, ws = perto_do_no.filas()
    fura, minima = perto_do_no.furo + cn.ALEM_DO_FURO, 2 * lig.borda_minima(perto_do_no.d)
    largura = _largura(contorno_no, xs[0], 1, xs[-1] - xs[0], ws[-1] - ws[0], minima)
    alem = _ate_o_apoio(apoiada, xs[0], largura)
    livre = alem - xs[0]                                                       # da ponta do tubo à solda da chapa de nó
    contas.folha(tn.Folha("chapa de nó", apoiada.t, apoiada.aco, largura, livre, tn.K_SOLTA, len(ws) * fura, desvio), xs[-1], xs[0] - alem)
    xt, wt = furos[0].filas()
    contas.folha(tn.Folha("chapa do tubo", t, da_chapa, _largura(quadro.contorno(chapa), xt[-1], -1, xt[-1] - xt[0], wt[-1] - wt[0], minima), livre, tn.K_SOLTA, len(wt) * fura, desvio), 0.0, xt[0])
    for f in fora:
        larguras = [_largura(quadro.contorno(f), x, s, xf[-1] - xf[0], wf[-1] - wf[0], minima) for (xf, wf), x, s in (((xt, wt), xt[0], 1), ((xs, ws), xs[-1], -1))]
        contas.folha(tn.Folha("chapas de fora", _espessura(f), v.aco(f), min(larguras), livre, tn.K_SOLTA, max(len(wt), len(ws)) * fura, 0.0, 0.5), xt[-1], xs[0])

    # os parafusos e os furos
    for k, g in enumerate(furos):
        meio = chapa if k == 0 else no
        contas.parafusos(g, planos, pega + _espessura(meio) + (0.0 if fora else _espessura(no)), desvio)
        puxadas = [(meio, "chapa do tubo" if k == 0 else "chapa de nó", 1.0, -g.direcao)]
        puxadas += [(f, "chapas de fora", 0.5, g.direcao) for f in fora] or [(no, "chapa de nó", 1.0, g.direcao)]
        for c, nome, parte, sai in puxadas:
            contas.furada(g, quadro.contorno(c), _espessura(c), v.aco(c), nome, parte, sai)
    return contas.lista, recuo


def _ate_o_apoio(c: cn.Chapa, x: float, largura: float) -> float:
    """mm, de `x` até a solda da chapa de nó: no eixo ou a média com as bordas da seção de Whitmore, o maior."""
    p = cn.Ponta((x, 0.0), (1.0, 0.0), 0.0, 0.0)
    a, *lados = (cn._ate_a_solda(c, p, y) for y in (0.0, -largura / 2, largura / 2))  # noqa: SLF001
    return max(a, (a + sum(lados)) / 3)


def _com_nome(c: lig.Conferencia, nome: str) -> lig.Conferencia:
    return lig.Conferencia(nome, c.item, c.sd, c.rd, c.unidade, c.maximo, c.passos)


class _Conta:
    """As conferências da ligação de uma barra, com os esforços dela em cada ponto do caminho."""

    def __init__(self, v, quadro: _Quadro, pontas) -> None:
        self.v, self.q, self.pontas, self.lista = v, quadro, pontas, []
        self.nomes, F, _M = v._somar(pontas, quadro.o)  # noqa: SLF001
        self.N, self.V, self.H = F @ quadro.D, F @ quadro.W, F @ quadro.n
        self.traciona = np.maximum(self.N, 0.0)

    def momentos(self, x: float) -> tuple:
        """kN·m, com sinal, a `x` mm da ponta do tubo: (no plano da chapa, fora dele, de torção)."""
        _nomes, _F, M = self.v._somar(self.pontas, self.q.ponto(x))  # noqa: SLF001
        return M @ self.q.n, M @ self.q.W, M @ self.q.D

    def maior(self, conta, forca: np.ndarray) -> None:
        k = int(forca.argmax())
        self.lista.append((conta(float(forca[k])), self.nomes[k]))

    def folha(self, f: tn.Folha, *onde: float) -> None:
        """Uma chapa, com os momentos do pior dos dois fins do trecho dela."""
        dos_fins = [self.momentos(x) for x in onde]
        no_plano, fora, torce = (np.max([np.abs(m[i]) for m in dos_fins], axis=0) for i in range(3))
        if (f.parte * torce).max() > TORCE * f.largura * f.t ** 2 / 3 * 0.6 * f.aco.fy / tn.GAMA_A1 / 1e6:
            raise cd.SemConta(TORCIDA)
        x = [self.N, self.V, self.H, no_plano, fora]
        k = int(tn.parcelas(f, *x)["uso"].argmax())
        self.lista.append((tn.normal_e_flexao(f, *(float(q[k]) for q in x)), self.nomes[k]))

    def por_parafuso(self, g: _Furos) -> np.ndarray:
        """kN no mais carregado, em cada combinação: a força dividida por igual e o momento no centro do grupo."""
        c = g.xw.mean(0)
        r = g.xw - c
        j = float((r ** 2).sum())
        m = 1000 * self.v._somar(self.pontas, self.q.ponto(*c))[2] @ self.q.n  # noqa: SLF001
        if j <= 1e-6 and np.abs(m).max() > 1000 * SOLTO:
            raise cd.SemConta(UM_PARAFUSO)
        gira = m[:, None] / j if j > 1e-6 else np.zeros((len(m), 1))
        return np.hypot(self.N[:, None] / len(r) - gira * r[None, :, 1], self.V[:, None] / len(r) + gira * r[None, :, 0]).max(1)

    def parafusos(self, g: _Furos, planos: int, pega: float, desvio: float) -> None:
        cada, classe = self.por_parafuso(g), lig.classe(g.grupo.classe)
        self.maior(lambda f: lig.corte(f, g.d, classe, planos, pega=pega), cada)
        xs, ws = g.filas()
        c = float(g.xw[:, 0].mean())
        fora = np.abs(self.momentos(c)[1]) + np.abs(self.N) * desvio / 1000
        # as linhas seguram a chapa que gira; com uma só, ela se apoia na borda
        braco = ((g.xw[:, 0] - c) ** 2).sum() / max(xs[-1] - c, 1e-9) if len(xs) > 1 else len(ws) * lig.borda_minima(g.d)
        puxa = 1000 * fora / braco + np.abs(self.H) / len(g.xw)
        if planos == 1 and puxa.max() > 0.01:
            k = max(range(len(puxa)), key=lambda i: lig.combinados(float(puxa[i]), float(cada[i]), g.d, classe, pega=pega).sd)
            self.lista.append((lig.combinados(float(puxa[k]), float(cada[k]), g.d, classe, pega=pega), self.nomes[k]))
        if len(g.xw) > 1:
            perto = min(float(np.linalg.norm(p - q)) for i, p in enumerate(g.xw) for q in g.xw[:i])
            self.lista.append((lig.espacamento_minimo(perto, g.d), self.nomes[0]))

    def furada(self, g: _Furos, contorno, t: float, aco, nome: str, parte: float, sai: int) -> None:
        """O furo e o bloco de uma das chapas; `sai`: o sentido, ao longo da barra, em que o bloco sairia dela na tração."""
        xs, ws = g.filas()
        ao_longo = min(_ate_a_borda(contorno, p, (s, 0.0)) for p in g.xw for s in (1.0, -1.0))
        de_lado = min(_ate_a_borda(contorno, p, (0.0, s)) for p in g.xw for s in (1.0, -1.0))
        livre = min([ao_longo - g.furo / 2, *(b - a - g.furo for a, b in zip(xs, xs[1:]))])
        self.maior(lambda f: _com_nome(lig.contato(f, livre, g.d, t, aco.fu), f"Pressão de contato no furo, {nome}"), parte * self.por_parafuso(g))
        ponta = min(_ate_a_borda(contorno, p, (float(sai), 0.0)) for p in g.xw if abs(p[0] - (xs[-1] if sai > 0 else xs[0])) < ALINHADOS)
        self.maior(lambda n: tn.rasgamento(f"Rasgamento em bloco, {nome}", n, t, aco, ponta + xs[-1] - xs[0], len(xs), len(ws), g.furo + cn.ALEM_DO_FURO, ws[-1] - ws[0], de_lado),
                   parte * self.traciona)
        self.lista.append((lig.distancia_a_borda(_borda_mais_perto(contorno, g.xw), g.d), self.nomes[0]))
