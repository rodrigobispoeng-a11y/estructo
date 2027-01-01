"""«Verificar seção» do editor de armaduras do pilar (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

A seção é a do dimensionamento do lance (concreto, contorno, eixos com origem no centroide) com as barras como estão
no DESENHO: as do detalhe (posição real gravada em `aplicacao["barras_secao"]`) que não foram apagadas, mais os
círculos de barra que o editor acrescentou dentro da seção (ferro em corte, barras em círculo). As barras acrescentadas
levam a bitola da barra do meio do lance e a posição do centro do símbolo; o símbolo fica tangente por dentro ao
estribo, um pouco mais para fora que o eixo real (diferença de milímetros, a favor do braço de alavanca: registrado na
D-514, hipótese a conferir).

Verificações (NBR 6118:2023):
- 17.3.5.3.1: As ≥ As,mín = 0,15·Nd/fyd ≥ 0,004·Ac (Nd o maior de compressão entre os casos);
- 17.3.5.3.2: As ≤ 0,08·Ac, ou a taxa do critério `pilares_taxa_maxima` (D-2065) (aqui sem a sobreposição das emendas: a seção do meio do lance);
- Seção 17: Sd/Rd = |Md| / |MRd| na direção do momento, com N constante (D-224), ≤ 1 em cada caso, com Md,tot (1ª e 2ª
  ordem) das seções verificadas do lance.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

from estructo.desenho import documento as dd

KN_POR_TF = 9.80665          # tf na tela (decisão do Eng. Rodrigo), kN no cálculo
NIVEL_BARRA = "barra_corte"  # sobrescrito pelo chamador quando o nível do símbolo for outro


@dataclass(frozen=True)
class Caso:
    nome: str
    n: float                 # kN, compressão positiva
    mx: float                # kN·m
    my: float
    sd_rd: float

    @property
    def ok(self) -> bool:
        return self.sd_rd <= 1.0 + 1e-9


@dataclass
class RelatorioSecao:
    ac: float                # m²
    fck: float               # MPa
    gama_c: float
    as_: float               # m²
    n_barras: int
    fyk: float
    gama_s: float
    es: float                # MPa
    as_min: float            # m²
    as_max: float            # m²
    casos: list[Caso] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return (self.as_ >= self.as_min * (1 - 1e-9) and self.as_ <= self.as_max * (1 + 1e-9)
                and all(c.ok for c in self.casos))


def barras_do_desenho(doc, lance: str, nivel_simbolo: str) -> list[tuple[float, float, float]]:
    """[(x, y, φ mm)] das barras do `lance` como estão no desenho, nos eixos do lance (origem no centro da seção)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    mapa = {k: v for k, v in (ap.get("barras_secao") or {}).items() if v.get("lance") == lance and "x" in v}
    if not mapa:
        raise ValueError(f"o lance {lance} não tem a seção desenhada")
    por_id = {o.id: o for o in doc.objetos}
    presentes = [(por_id[k], v) for k, v in mapa.items() if k in por_id]
    girada = any(v.get("girada") for v in mapa.values())
    saida = [(v["x"], v["y"], float(v["phi"])) for _o, v in presentes]
    # documento ↔ seção desenhada: ponto = O + k·(dx, dy), pelos símbolos do detalhe (mesma escala nos dois eixos)
    ref = [(dd.geometria(o).pontos[0], (v["dx"], v["dy"])) for o, v in presentes]
    if len(ref) >= 2:
        (p0, q0), (p1, q1) = max(((a, b) for a in ref for b in ref), key=lambda ab: math.dist(ab[0][1], ab[1][1]))
        k = math.dist(p0, p1) / math.dist(q0, q1)
        ox, oy = p0[0] - k * q0[0], p0[1] - k * q0[1]
        dxs, dys = [q[0] for _p, q in ref], [q[1] for _p, q in ref]
        folga = 0.5 * (max(dxs) - min(dxs) + max(dys) - min(dys)) / 2 + 1e-6
        caixa = (min(dxs) - folga * 0.2, max(dxs) + folga * 0.2, min(dys) - folga * 0.2, max(dys) + folga * 0.2)
        # o que o detalhe gerou e não está no mapa não é barra do corte: na seção comprida e baixa o símbolo da legenda cai dentro
        # da folga da caixa (OBRA-7 P10, 351 × 25: 47 barras em vez de 46)
        fora = set(mapa) | set(ap.get("nascem_secao") or ()) | set(ap.get("objetos") or ())
        phi_meio = Counter(float(v["phi"]) for v in mapa.values()).most_common(1)[0][0]
        for o in doc.objetos:
            if o.id in fora or o.nivel != nivel_simbolo or o.primitiva is None or o.primitiva.tipo != "Círculo":
                continue
            p = o.primitiva.pontos[0]
            u, v = (p[0] - ox) / k, (p[1] - oy) / k
            if caixa[0] <= u <= caixa[1] and caixa[2] <= v <= caixa[3]:
                saida.append((u, v, phi_meio))
    if not saida:
        raise ValueError("a seção não tem barras")
    # desenho girado: a abscissa do desenho é a ordenada do lance (`pilar_detalhe`)
    return [(y, x, f) for x, y, f in saida] if girada else saida


def _alturas(f) -> tuple[float, float]:
    ys = [p[1] for p in f.pontos]
    return min(ys), max(ys)


def _barras_na_altura(ferros, base: float, topo: float) -> int:
    """Quantas barras dos `ferros` há no lance: o menor número na metade do meio dele, para a emenda (duas barras lado a lado no
    traspasse) valer uma vez."""
    a, b = base + 0.25 * (topo - base), base + 0.75 * (topo - base)
    lim = [(*_alturas(f), int(f.quantidade)) for f in ferros]
    cortes = sorted({a, b, *(y for y0, y1, _q in lim for y in (y0, y1) if a < y < b)})
    meios = [(u + v) / 2 for u, v in zip(cortes, cortes[1:]) if v - u > 0.005]
    return min((sum(q for y0, y1, q in lim if y0 <= y <= y1) for y in meios), default=0)


def cortes_que_nao_batem(doc, nivel_simbolo: str) -> list[tuple[str, int, int, tuple]]:
    """Os `lances_que_nao_batem` sem o identificador do lance."""
    return [x[1:] for x in lances_que_nao_batem(doc, nivel_simbolo)]


def lances_que_nao_batem(doc, nivel_simbolo: str) -> list[tuple[str, str, int, int, tuple]]:
    """T.7g: [(lance, nível dele, barras na elevação, barras no corte, ids)] dos lances em que a edição mudou uma coisa e não a outra.
    O ferro que continua com o comprimento desenhado, ou perto dele, conta nos cortes a que o detalhe o ligou (`aplicacao["barras_do_corte"]`: o pé
    alto ou a barra curta podem não chegar ao meio do lance). O posto depois, e o quebrado, dividido, juntado ou esticado, conta nos
    lances que ele atravessa. Detalhe de antes da T.7g não tem o vínculo e não é conferido."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    vinculos = ap.get("barras_do_corte") or {}
    if not vinculos:
        return []
    original = {k: compr for do_corte in vinculos.values() for k, compr in do_corte.items()}
    gerados = set(ap.get("objetos") or ())
    com_novo = any(o.ferro is not None and o.ferro.uso != "estribo" and o.id not in gerados for o in doc.objetos)
    iguais, mudados = {}, {}
    for o in doc.objetos:
        f = o.ferro
        if f is None or f.uso == "estribo" or f.tipo in ("estribo", "grampo") or len(f.pontos) < 2:
            continue
        y0, y1 = _alturas(f)
        # sem ferro novo no desenho, a ponta esticada ou encurtada até 1/4 não tira a barra do corte
        folga = 0.005 if com_novo else 0.25 * original.get(o.id, 0.0)
        if o.id in original and abs(y1 - y0 - original[o.id]) <= folga:
            iguais[o.id] = f
        elif (o.id in original or o.id not in gerados) and y1 - y0 > 2 * abs(f.pontos[0][0] - f.pontos[-1][0]):
            mudados[o.id] = f
    saida = []
    for lance, do_corte in vinculos.items():
        info = next((v for v in (ap.get("barras_secao") or {}).values() if v.get("lance") == lance), None)
        if info is None:
            continue
        ligados = {k: iguais[k] for k in do_corte if k in iguais}
        meio = (info["base"] + info["topo"]) / 2
        aqui = [k for k, f in mudados.items() if _alturas(f)[0] < meio < _alturas(f)[1]]
        q = sum(int(f.quantidade) for f in ligados.values()) + _barras_na_altura(mudados.values(), info["base"], info["topo"])
        try:
            no_corte = len(barras_do_desenho(doc, lance, nivel_simbolo))
        except ValueError:
            no_corte = 0
        if q != no_corte:
            saida.append((lance, info["nivel"], q, no_corte, (*ligados, *aqui)))
    return saida


def verificar(secao, barras, solicitacoes, taxa_maxima: float = 0.08) -> RelatorioSecao:
    """`secao`: a `SecaoConcreto` do dimensionamento (as barras dela dão o aço); `barras` = [(x, y, φ mm)];
    `solicitacoes` = [(nome, N, Mx1, My1, Mx, My)] do `ResultadoPilar` (kN, kN·m, Md,tot no sistema do núcleo);
    `taxa_maxima`: As,máx/Ac do critério `pilares_taxa_maxima`."""
    from estructo.concreto.secao.elu import aproveitamentos_n_constante
    from estructo.concreto.secao.geometria import Barra

    aco = secao.barras[0].aco if secao.barras else None
    novas = [Barra(x, y, phi, aco) if aco is not None else Barra(x, y, phi) for x, y, phi in barras]
    s = replace(secao, barras=novas)
    aco = novas[0].aco
    casos = []
    por_n: dict[float, list] = {}
    for k, (nome, n, _mx1, _my1, mx, my) in enumerate(solicitacoes):
        por_n.setdefault(n, []).append((k, nome, mx, my))
    resultado = {}
    for n, lista in por_n.items():
        apr = aproveitamentos_n_constante(s, n, [(mx, my) for _k, _nm, mx, my in lista])
        for (k, nome, mx, my), a in zip(lista, apr):
            resultado[k] = Caso(nome, n, mx, my, a)
    casos = [resultado[k] for k in sorted(resultado)]
    ac = s.area
    nd = max((c.n for c in casos), default=0.0)
    as_min = max(0.15 * max(nd, 0.0) / aco.fyd, 0.004 * ac)            # 17.3.5.3.1 (fyd em kPa: m²)
    conc = s.concreto
    return RelatorioSecao(ac, conc.fck, getattr(conc, "gama_c", 1.4), s.area_aco, len(novas), aco.fyk, aco.gama_s,
                          aco.es, as_min, taxa_maxima * ac, casos)


def _pontos(rotulo: str, valor: str, largura: int = 34) -> str:
    return f"   {rotulo} {'.' * max(2, largura - len(rotulo))} {valor}"


def linhas(r: RelatorioSecao) -> list[str]:
    """O relatório na ordem do «Verificar seção» do TQS: concreto, aço, resultado e a lista dos casos (tf e tf·m)."""
    cm2 = 1e4
    br = lambda v, c=2: f"{v:.{c}f}".replace(".", ",")       # noqa: E731
    out = ["Concreto", _pontos("Área total", f"{br(r.ac * cm2, 1)} cm²"), _pontos("fck", f"{br(r.fck, 0)} MPa"),
           _pontos("γc", br(r.gama_c)), "", "Aço", _pontos("Área total", f"{br(r.as_ * cm2)} cm²"),
           _pontos("Número de barras", str(r.n_barras)), _pontos("fyk", f"{br(r.fyk, 0)} MPa"),
           _pontos("γs", br(r.gama_s)), _pontos("Módulo de elasticidade", f"{br(r.es, 0)} MPa"), "",
           "Resultado", _pontos("Verificação", "OK" if r.ok else "NÃO PASSOU"),
           _pontos("As existente", f"{br(r.as_ * cm2)} cm²   ({br(100 * r.as_ / r.ac)} %)"),
           _pontos("As necessário (mínimo, 17.3.5.3.1)", f"{br(r.as_min * cm2)} cm²   ({br(100 * r.as_min / r.ac)} %)"),
           _pontos("As máximo (17.3.5.3.2)", f"{br(r.as_max * cm2)} cm²   ({br(100 * r.as_max / r.ac)} %)"), "",
           "Lista de casos (Md,tot: 1ª e 2ª ordem)",
           f"{'Caso':>5}  {'Combinação':<28}{'N (tf)':>9}{'Mx (tf·m)':>11}{'My (tf·m)':>11}{'Sd/Rd':>8}"]
    for i, c in enumerate(r.casos, 1):
        sd = "> 9" if math.isinf(c.sd_rd) else br(c.sd_rd)
        out.append(f"{i:>5}  {c.nome[:27]:<28}{br(c.n / KN_POR_TF):>9}{br(c.mx / KN_POR_TF):>11}"
                   f"{br(c.my / KN_POR_TF):>11}{sd:>8}  {'OK' if c.ok else 'NÃO'}")
    return out
