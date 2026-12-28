"""A macro que põe a chapa de reforço na alma do pilar (MET.25j), com as condições que a verificação do nó cobra (NBR 8800:2024, 5.7.7.2; D-3419, D-3921 e D-3922):
dos dois lados da alma, de uma mesa do pilar à outra, soldada nas duas e 150 mm além das mesas das vigas ou até a ponta do pilar. Sem Qt.

A chapa fica fora do raio do pilar, e o enrijecedor das outras ligações passa a nascer na face dela (`apoiar_nas_chapas`, D-3926)."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lg
from estructo.aco import materiais as mt
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

EM_PE = 0.70                     # seno: a peça mais inclinada que isto é o pilar
NA_MESA = 0.70                   # cosseno, da face em que a viga chega com a altura da seção do pilar
ATRAVESSA = 0.002                # m, de uma peça dentro da chapa
POR_CIMA = 0.02                  # m, o que a viga tem de descer abaixo do topo do pilar
AFASTA = 5.0                     # mm, da alma: passa do raio ou do filete do perfil soldado e do contato de 3 mm (D-3202)
MALHA = 0.020                    # m, entre as retas que procuram o que atravessa a chapa
DE_TRAVES = ("EN", "ED")         # as chapas das macros que saem da alma do pilar


def _alturas(q, s: float) -> tuple[float, float]:
    x = (s - q.s0) / (q.s1 - q.s0) if q.secao1 else 0.0              # o joelho estica o pilar, que segue abrindo além da ponta
    vs = [a[1] * (1 - x) + b[1] * x for a, b in zip(q.secao, q.secao1 or q.secao)]
    return min(vs), max(vs)


def _esticado(obra, pilar: str) -> dict[str, list]:
    """As peças com o pilar mais comprido uma altura de seção em cada ponta livre: no beiral, o eixo da viga inclinada cruza a face dele acima do topo."""
    todos, saida = obra.de[pilar], []
    for q in todos:
        s0, s1 = q.s0, q.s1
        mais = pf.perfil(q.nome).h / 1000
        livre = [not any(o is not q and o.s0 - 0.01 <= float(o.local(q.origem + s * q.R[:, 0])[0]) <= o.s1 + 0.01 and
                         np.linalg.norm(o.local(q.origem + s * q.R[:, 0])[1:]) < mais for o in todos) for s in (s0, s1)]
        n0, n1 = s0 - mais * livre[0], s1 + mais * livre[1]
        secoes = (q.secao, q.secao1)
        if q.secao1:
            secoes = [tuple((u0 + (u1 - u0) * x, v0 + (v1 - v0) * x) for (u0, v0), (u1, v1) in zip(q.secao, q.secao1)) for x in ((n - s0) / (s1 - s0) for n in (n0, n1))]
        saida.append(replace(q, s0=n0, s1=n1, secao=secoes[0], secao1=secoes[1]))
    return {**obra.de, pilar: saida}


def _nas_mesas(obra, viga: str, pilar: str) -> list[tuple[float, float, object]]:
    """[(embaixo, em cima, encontro)] da viga em cada nó do pilar, m, ao longo dele."""
    saida, reais = [], obra.de[pilar]
    obra = copy.copy(obra)
    obra.de = _esticado(obra, pilar)
    for e in gl._encontros(obra, viga, pilar, ler=True):  # noqa: SLF001
        if abs(float(e.X @ e.w.R[:, 2])) < NA_MESA:
            continue
        ponta = e.q.s0 if np.linalg.norm(e.q.origem + e.q.s0 * e.q.R[:, 0] - e.o) < np.linalg.norm(e.q.origem + e.q.s1 * e.q.R[:, 0] - e.o) else e.q.s1
        zs = e.faces(0.0) if e.mesas else [1000 * v / e.cos for v in _alturas(e.q, ponta)]             # na viga de altura variável, onde as mesas furam a face
        ss = [float((e.p(0.0, 0.0, z) - e.w.origem) @ e.w.R[:, 0]) for z in zs]
        # a viga apoiada em cima do pilar não chega à mesa dele
        pontas = [float(e.w.local(r.origem + s * r.R[:, 0])[0]) for r in reais for s in (r.s0, r.s1)]
        if min(ss) < max(pontas) - POR_CIMA and max(ss) > min(pontas) + POR_CIMA:
            saida.append((min(ss), max(ss), e))
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(viga)} chega à alma de {obra.nome(pilar)}: a chapa de reforço é para a viga que chega à mesa dele")
    return saida


def _nos(achados, embaixo: float, em_cima: float) -> list[list]:
    """As vigas juntas nos nós em que as chapas se encontrariam."""
    grupos: list[list] = []
    for x in sorted(achados, key=lambda x: x[0]):
        if grupos and x[0] - embaixo < max(y[1] for y in grupos[-1]) + em_cima:
            grupos[-1].append(x)
        else:
            grupos.append([x])
    return grupos


def _alem(q, v: dict) -> tuple[float, float]:
    """m, o que a chapa passa das vigas no começo e no fim do pilar, que pode ter sido lançado de cima para baixo."""
    return tuple(v[c] / 1000 for c in (("alem_baixo", "alem_cima") if q.R[2, 0] > 0 else ("alem_cima", "alem_baixo")))


def candidatas(edificio, ids, v: dict) -> list[list[str]]:
    """[[pilar, vigas]] de cada nó dos pilares escolhidos com as vigas escolhidas ou, só com pilares, com todas as que chegam às mesas deles."""
    todas = ps.pecas(edificio)
    prismas: dict[str, list] = {}
    for q in pa.prismas(edificio, inteiras=True):
        if q.nome:
            prismas.setdefault(q.id, []).append(q)
    em_pe = {i for i, qs in prismas.items() if abs(float(qs[0].R[2, 0])) > EM_PE}
    pilares = [i for i in ids if i in em_pe]
    vigas = [i for i in ids if i in prismas and i not in em_pe] or [i for i in prismas if i not in em_pe]
    ja = {(x.pecas[0], i) for x in edificio.ligacoes_metalicas if x.tipo == lm.REFORCO for i in x.pecas[1:]}
    saida = []
    for p in pilares:
        achados = []
        for i in vigas:
            if (p, i) in ja or pf.perfil(prismas[i][0].nome).forma not in ("I", "U") or not gl._perto(todas[i], todas[p]):  # noqa: SLF001
                continue
            try:
                achados += [(*x[:2], i) for x in _nas_mesas(gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.REFORCO, pecas=[p, i])), i, p)]  # noqa: SLF001
            except LigacaoInvalida:
                continue
        for no in _nos(achados, *_alem(prismas[p][0], v)):
            novo = [p, *dict.fromkeys(x[2] for x in no)]
            if novo not in saida:                    # nas repetições do pavimento, a mesma ligação serve a todas
                saida.append(novo)
    return saida


def perna_da_chapa(t: float, aco: str, tf: float) -> float:
    """mm: o filete de um lado que transmite todo o cortante da chapa (5.4.3 e 6.2.5), e a mínima da Tabela 10."""
    por_mm = 0.6 * cd.FW[ps.ELETRODOS[0]] / math.sqrt(2) / lg.GAMA_W2
    return max(lg.perna_minima(min(t, tf)), math.ceil(0.6 * mt.aco(aco).fy * t / 1.10 / por_mm - 1e-6))


def fazer(obra, v: dict, f) -> None:
    pilar, *vigas = obra.x.pecas
    w = pf.perfil(obra.de[pilar][0].nome)
    if w.forma != "I":
        raise LigacaoInvalida("a chapa de reforço pede pilar I ou H")
    t = v["espessura"] or next((c for c in _comerciais() if c >= w.tw - 0.4), _comerciais()[-1])
    afasta = max(AFASTA, float(math.ceil(gl._raio(w.nome)))) if v["afastamento"] is None else v["afastamento"]  # noqa: SLF001
    perna = perna_da_chapa(t, v["aco"], w.tf) if v["perna"] is None else v["perna"]
    f.auto.update(espessura=t, afastamento=afasta, perna=perna)
    y = w.tw / 2 + afasta + t / 2
    if y + t / 2 > w.b / 2:
        raise LigacaoInvalida("a chapa fica para fora das mesas do pilar: diminua a espessura ou a distância à alma")
    if w.tw / 2 + afasta > w.b / 4 + 0.5:
        f.avisar(f"A chapa está a {afasta:.0f} mm da alma, além do meio da aba da mesa: a verificação do nó não a aceita tão longe.")
    if v["solda"] == ps.FILETE and perna > t + 0.5 and v["perna"] is None:
        f.avisar(f"Para o filete levar tudo o que a chapa resiste, a perna sai com {perna:.0f} mm: a penetração total gasta menos solda.")
    inteiros = cd.inteiros(obra.de[pilar])
    pontas = [_ate_os_cortes(obra.e, pilar, q) for q in inteiros]
    achados = [(k, x) for viga in vigas for x in _nas_mesas(obra, viga, pilar) for k in (_trecho(inteiros, x),)]
    n = 0
    for k, q in enumerate(inteiros):
        embaixo, em_cima = _alem(q, v)
        for no in _nos([x for i, x in achados if i == k], embaixo, em_cima):
            s0, s1 = max(min(x[0] for x in no) - embaixo, pontas[k][0]), min(max(x[1] for x in no) + em_cima, pontas[k][1])
            _um_par(obra, v, f, q, s0, s1, y, t, perna, gl._numero(n), no)  # noqa: SLF001
            n += 1


def _comerciais():
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS
    return CHAPAS_COMERCIAIS


def _trecho(inteiros, x) -> int:
    """O trecho do pilar em que o nó está; o de altura ou perfil diferente não recebe a mesma chapa."""
    meio = x[2].w.origem + (x[0] + x[1]) / 2 * x[2].w.R[:, 0]
    return min(range(len(inteiros)), key=lambda k: max(inteiros[k].s0 - float(inteiros[k].local(meio)[0]), float(inteiros[k].local(meio)[0]) - inteiros[k].s1))


def _ate_os_cortes(edificio, pilar: str, q) -> tuple[float, float]:
    """m: as pontas do trecho, já com o que a placa de base, a emenda e o joelho cortam. A ponta inclinada vale pelo canto mais curto."""
    pontas = []
    for r in pa.prismas(edificio, {pilar}):
        a, b = sorted((q.local(x)[:, 0] for x in r.faces[:2]), key=lambda s: float(s.mean()))
        if a.mean() < q.s1 and b.mean() > q.s0:
            pontas.append((float(a.max()), float(b.min())))
    return (min(a for a, _b in pontas), max(b for _a, b in pontas)) if pontas else (q.s0, q.s1)


def _um_par(obra, v: dict, f, q, s0: float, s1: float, y: float, t: float, perna: float, s: str, no) -> None:
    w = pf.perfil(q.nome)
    if s1 - s0 < 0.05:
        raise LigacaoInvalida("não sobra pilar para a chapa neste nó")
    vaos = [(lambda a, b: (1000 * a + w.tf, 1000 * b - w.tf))(*_alturas(q, x)) for x in (s0, s1)]
    folga = (vaos[0][1] - vaos[0][0]) % 1.0 / 2 if not q.secao1 else 0.0       # na altura constante, a largura em mm inteiros
    meio = (s0 + s1) / 2
    m0, m1 = 1000 * (s0 - meio), 1000 * (s1 - meio)
    contorno = [(vaos[0][0] + folga, m0), (vaos[0][1] - folga, m0), (vaos[1][1] - folga, m1), (vaos[1][0] + folga, m1)]
    chaves = []
    for letra, lado in (("A", 1.0), ("B", -1.0)):
        chave = f"RA{letra}{s}"
        f.chapa(chave, q.origem + meio * q.R[:, 0] + lado * y / 1000 * q.R[:, 1], q.R[:, 2], q.R[:, 0], contorno, t, v["aco"])
        chaves.append(chave)
    # entre a chapa e a alma não cabe o eletrodo: só o cordão de fora, em cada mesa
    f.soldar(f"S{s}", obra.x.pecas[0], chaves, {**v, "perna": perna}, lados=ps.UM_LADO)
    f.soldas[f"S{s}"].tipo = v["solda"]
    _conferir_parafusos(obra, f, q, s0, s1, y + t / 2 + (perna if v["solda"] == ps.FILETE else 0.0))
    _conferir_lugar(obra, f, [f.chapas[c] for c in chaves])
    if f.vista is None:
        h0, h1 = (1000 * a for a in _alturas(q, meio))
        perfis = [[(h0, m0 - 60), (h1, m0 - 60), (h1, m1 + 60), (h0, m1 + 60)]]
        for a, b, e in no:
            fora = 1.0 if float(e.X @ q.R[:, 2]) > 0 else -1.0
            face = h1 if fora > 0 else h0
            perfis.append([(face, 1000 * (a - meio)), (face + fora * 400, 1000 * (a - meio)), (face + fora * 400, 1000 * (b - meio)), (face, 1000 * (b - meio))])
        f.vista = gl.Vista(contorno, [], perfis, "Chapa de reforço, vista de lado")


def _conferir_parafusos(obra, f, q, s0: float, s1: float, ate: float) -> None:
    """A porca dentro da mesa do pilar precisa de lugar ao lado da chapa e do cordão."""
    from estructo.aco.fabricacao import PARAFUSOS
    for g in obra.e.parafusos_metalicos:
        if g.so_furo or abs(float(np.array(g.direcao) @ q.R[:, 2])) < 0.99:
            continue
        for p in q.local(g.lugares):
            d = PARAFUSOS[g.diametro][0]
            if s0 < p[0] < s1 and 1000 * abs(p[1]) < min(ate + 0.9 * d, pf.perfil(q.nome).b / 2):
                f.avisar(f"A porca de {g.nome or 'um parafuso'} bate na chapa ou no cordão dela: aumente a distância entre as colunas de parafusos.")
                return


def _conferir_lugar(obra, f, chapas) -> None:
    """O que atravessa a chapa, menos os enrijecedores das macros, que se encurtam até a face dela."""
    from shapely.geometry import LineString, Polygon
    minhas = {*obra.x.criadas.values(), *f.chapas, *obra.x.pecas}
    minhas |= {i for x in obra.e.ligacoes_metalicas if obra.x.pecas[0] in x.pecas for k, i in x.criadas.items() if k.startswith(DE_TRAVES)}
    nomes = {i: o.nome for i, (_t, o) in obra.todas.items()}
    for c in chapas:
        p = pa.da_chapa(c)
        dentro = Polygon(c.contorno).buffer(-0.005, join_style="mitre")
        x0, z0, x1, z1 = dentro.bounds
        riscos = [((x, z0), (x, z1)) for x in np.linspace(x0, x1, max(2, math.ceil((x1 - x0) / MALHA)))] + \
                 [((x0, z), (x1, z)) for z in np.linspace(z0, z1, max(2, math.ceil((z1 - z0) / MALHA)))]
        cortadas = [r for a, b in riscos if (r := dentro.intersection(LineString([a, b]))).geom_type == "LineString" and r.length > ATRAVESSA]
        retas = [(np.array(c.ponto(*a)), (np.array(c.ponto(*b)) - np.array(c.ponto(*a))) / r.length, r.length) for r in cortadas for a, b in (r.coords,)]
        for q in pa.prismas(obra.e, perto=p.caixa):
            if q.id in minhas or np.any(q.caixa[0] > p.caixa[1]) or np.any(q.caixa[1] < p.caixa[0]):
                continue
            if any(min(b, L) - max(a, 0.0) > ATRAVESSA for o, d, L in retas for a, b in q.trechos(o, d)):
                f.avisar(f"{nomes.get(q.id) or 'Outra peça'} atravessa a chapa de reforço: ligue essa peça na face da chapa ou mude uma das duas.")


# --- o enrijecedor das outras ligações ------------------------------------------------------------------------------------
def _do_pilar(edificio, pecas) -> list[tuple]:
    """[(pilar, chapa de reforço)] das macros dos pilares desta ligação."""
    por_id = None
    saida = []
    for x in edificio.ligacoes_metalicas:
        if x.tipo == lm.REFORCO and x.pecas and x.pecas[0] in pecas:
            por_id = por_id or {c.id: c for c in edificio.chapas_metalicas}
            saida += [(x.pecas[0], por_id[i]) for i in x.criadas.values() if i in por_id]
    return saida


def apoiar_nas_chapas(edificio, x, f) -> None:
    """Encurta os enrijecedores e as diagonais que `x` põe no pilar até a face de fora da chapa de reforço, e os solda nela (D-3926)."""
    if x.tipo == lm.REFORCO or not any(k.startswith(DE_TRAVES) for k in f.chapas) or not (reforcos := _do_pilar(edificio, x.pecas)):
        return
    from shapely.geometry import Polygon, box

    from estructo.modelo.trabalho_em_chapas import _bordas_no as bordas_no
    lados = {p: [(q.origem, q.R[:, 1]) for q in pa.prismas(edificio, {p}, inteiras=True)] for p in {p for p, _c in reforcos}}
    for n, (pilar, r) in enumerate(reforcos):
        origem, largura = min(lados[pilar], key=lambda q: abs(float((np.array(r.origem) - q[0]) @ q[1])))
        y = float((np.array(r.origem) - origem) @ largura)
        fora = math.copysign(1.0, y) * largura
        face = abs(y) + r.espessura / 2000
        dele, encurtadas = Polygon(r.contorno), []
        for chave, c in list(f.chapas.items()):
            if not chave.startswith(DE_TRAVES) or abs(float(np.array(c.normal) @ largura)) > 0.05:
                continue
            pontos = np.array([c.ponto(*p) for p in c.contorno])
            longe = (pontos - origem) @ fora
            no_plano = np.array([r.no_plano(p)[:2] for p in pontos])
            if longe.max() < face or longe.min() > face - 1e-6 or not dele.intersects(Polygon(no_plano).buffer(0.001) if Polygon(no_plano).area > 1e-9 else
                                                                                   box(*no_plano.min(0), *no_plano.max(0)).buffer(0.001)):
                continue
            # no plano da chapa de través, a face do reforço é uma reta
            a, b = float(np.array(c.u) @ fora), float(np.array(c.v) @ fora)
            d = face - float((np.array(c.origem) - origem) @ fora)
            modulo = math.hypot(a, b)
            p0, ao_longo, sai = np.array([a, b]) * d / modulo ** 2, np.array([-b, a]) / modulo, np.array([a, b]) / modulo
            fica = Polygon([p0 - 10 * ao_longo, p0 + 10 * ao_longo, p0 + 10 * ao_longo + 10 * sai, p0 - 10 * ao_longo + 10 * sai])
            novo = Polygon(c.contorno).intersection(fica)
            if novo.geom_type != "Polygon" or novo.is_empty or longe.max() - face < 0.010:
                raise LigacaoInvalida("o enrijecedor não cabe entre a chapa de reforço da alma e a borda da mesa do pilar")
            novo = novo.simplify(1e-6)
            sentido = 1 if Polygon(c.contorno).exterior.is_ccw == novo.exterior.is_ccw else -1
            contorno = [(round(p, 7), round(q, 7)) for p, q in list(novo.exterior.coords)[:-1][::sentido]]
            f.chapas[chave] = replace(c, contorno=contorno, biseis=bordas_no(c.contorno, contorno, c.biseis))
            encurtadas.append(chave)
        if encurtadas:
            f.soldar(f"SR{gl._numero(n)}", r.id, encurtadas, {"perna": None}, lados=ps.CONTORNO)  # noqa: SLF001
