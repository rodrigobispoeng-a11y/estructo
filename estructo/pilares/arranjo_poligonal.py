"""Arranjos de armadura longitudinal para seções poligonais quaisquer: L, U, vazadas e outras (U.10b2c; D-228).

Sem Qt. Complementa o catálogo retangular do U.10b1 (`arranjos.py`), que segue para o retângulo.

Regras (NBR 6118:2023 + Emenda 1:2026):
- eixo das barras a d = c + φt + φ/2 de cada face (18.4.2.2 e 7.4.7.6): cada aresta do contorno anda d para dentro
  do concreto e as barras ficam nos vértices do contorno deslocado; nos furos (seção vazada) o deslocamento é para
  fora do furo, também para dentro do concreto, e as barras dos vértices do furo armam a face interna;
- uma barra em cada vértice da seção poligonal, convexo ou reentrante, e nos vértices do furo (18.4.2.2; CONSERVADOR,
  D-301);
- barras intermediárias igualmente espaçadas em cada aresta do contorno deslocado, com distância entre eixos de
  barras vizinhas ≤ s (o catálogo começa em s = mín(2·bmín; 400 mm), 18.4.2.2, e desce em passos de 25 mm);
- bmín da seção não convexa ou vazada (CONSERVADOR, D-301): a menor espessura da seção (largura medida na normal de cada face até a face
  oposta), que é a espessura da perna mais fina da L ou da U e a parede da vazada (`menor_espessura`).

O catálogo usa uma bitola só por arranjo e a mesma distância-alvo em todas as arestas: mais barras só nas arestas
longas não é explorado (os arranjos ficam simétricos quando a seção é). Uniformização entre lances e bitolas do
escritório seguem na D-228 (aberta).
Unidades: m, mm nas bitolas e nas distâncias do catálogo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.unidades import mm_para_m

PASSO_CATALOGO_MM = 25.0


def _aneis(secao) -> list[np.ndarray]:
    """Contornos (anti-horários) e furos (horários): em todos o concreto fica à esquerda de cada aresta."""
    return [np.asarray(c, dtype=float) for c in list(secao.contornos) + list(secao.furos)]


def deslocar_anel(anel: np.ndarray, d: float) -> np.ndarray:
    """Anel com cada aresta deslocada `d` para a esquerda (para dentro do concreto); vértices = interseção das retas
    das arestas vizinhas. ValueError se alguma aresta some ou inverte (a seção não comporta a barra)."""
    p = np.asarray(anel, dtype=float)
    m = len(p)
    t = np.roll(p, -1, axis=0) - p
    comp = np.hypot(t[:, 0], t[:, 1])
    u = t / comp[:, None]
    nrm = np.column_stack([-u[:, 1], u[:, 0]])
    a = p + d * nrm                                    # um ponto de cada reta deslocada
    out = np.empty_like(p)
    for i in range(m):
        j = i - 1                                      # aresta anterior (chega ao vértice i)
        cruz = u[j, 0] * u[i, 1] - u[j, 1] * u[i, 0]
        if abs(cruz) < 1e-12:                          # vértice colinear: o ponto deslocado basta
            out[i] = p[i] + d * nrm[i]
            continue
        w = a[i] - a[j]
        s = (w[0] * u[i, 1] - w[1] * u[i, 0]) / cruz
        out[i] = a[j] + s * u[j]
    t2 = np.roll(out, -1, axis=0) - out
    if np.any(np.einsum("ij,ij->i", t2, u) <= 1e-9):
        raise ValueError("a seção não comporta o cobrimento, o estribo e a barra")
    return out


def _cruzamento(o, r, a, b) -> float | None:
    """Distância de `o` na direção unitária `r` até o segmento ab (None se não cruza à frente)."""
    e = b - a
    den = r[0] * e[1] - r[1] * e[0]
    if abs(den) < 1e-14:
        return None
    w = a - o
    s = (w[0] * e[1] - w[1] * e[0]) / den
    v = (w[0] * r[1] - w[1] * r[0]) / den
    return s if s > 1e-9 and -1e-12 <= v <= 1.0 + 1e-12 else None


def menor_espessura(secao) -> float:
    """Menor espessura da seção (m): em cada face, a distância na normal para dentro até a primeira face oposta, nos
    trechos entre as projeções dos vértices (exata para faces paralelas, caso das L, U e vazadas retangulares)."""
    aneis = _aneis(secao)
    arestas = [(c[i], c[(i + 1) % len(c)]) for c in aneis for i in range(len(c))]
    vertices = np.vstack(aneis)
    menor = math.inf
    for a, b in arestas:
        t = b - a
        L = math.hypot(*t)
        u = t / L
        r = np.array([-u[1], u[0]])
        proj = np.clip((vertices - a) @ u / L, 0.0, 1.0)
        ts = np.unique(np.concatenate([[0.0, 1.0], proj]))
        amostras = list((ts[:-1] + ts[1:]) / 2.0)
        for f in amostras:
            o = a + f * t
            ds = [s for p, q in arestas if (s := _cruzamento(o, r, p, q)) is not None]
            if ds:
                menor = min(menor, min(ds))
    return menor


def encontros_do_anel(q: np.ndarray) -> dict[int, list[np.ndarray]]:
    """Encontros dos estribos (Eng. Rodrigo, 20/11/2026: «uma barra em cada vértice do encontro dos estribos»): na L e
    na U cada retângulo tem o seu estribo (D-316), e o canto do estribo de uma perna cai na face da outra. No anel
    deslocado `q` (eixo das barras), cada vértice reentrante prolonga as duas arestas que chegam nele até a face
    oposta: o ponto onde o prolongamento corta o anel é o canto do estribo. Devolve {aresta: [pontos]} em ordem ao
    longo da aresta."""
    m = len(q)
    out: dict[int, list[np.ndarray]] = {}
    for i in range(m):
        a, o, b = q[i - 1], q[i], q[(i + 1) % m]
        u_in, u_out = (o - a) / math.hypot(*(o - a)), (b - o) / math.hypot(*(b - o))
        if u_in[0] * u_out[1] - u_in[1] * u_out[0] >= -1e-12:        # convexo (o concreto à esquerda)
            continue
        for r in (u_in, -u_out):
            achado = None
            for j in range(m):
                if j in (i - 1 if i else m - 1, i):
                    continue
                t = _cruzamento(o, r, q[j], q[(j + 1) % m])
                if t is not None and (achado is None or t < achado[0]):
                    achado = (t, j)
            if achado is not None:
                out.setdefault(achado[1], []).append(o + achado[0] * r)
    for j, pts in out.items():
        a = q[j]
        pts.sort(key=lambda p: math.hypot(*(p - a)))
    return out


def _nos_da_aresta(a, b, juncoes) -> list:
    """Os nós da aresta ab: a, os encontros sobre ela (sem repetir os extremos) e b."""
    nos = [a]
    for p in juncoes:
        if math.hypot(*(p - nos[-1])) > 1e-9 and math.hypot(*(p - b)) > 1e-9:
            nos.append(p)
    return nos + [b]


def _repartir(comprimentos, k: int) -> list[int]:
    """k intermediárias pelos trechos: cada uma vai ao trecho de maior vão atual (os vãos ficam iguais dentro de cada
    trecho e o maior vão é o menor possível; a barra fica centrada no trecho de uma só)."""
    n = [0] * len(comprimentos)
    for _ in range(k):
        i = max(range(len(n)), key=lambda t: (comprimentos[t] / (n[t] + 1), -t))
        n[i] += 1
    return n


def com_encontros(secao) -> bool:
    """Seção não convexa sem furo (L, U, T...): os estribos por retângulo pedem barra nos encontros."""
    if list(secao.furos):
        return False
    for c in secao.contornos:
        q = np.asarray(c, dtype=float)
        for i in range(len(q)):
            u, v = q[i] - q[i - 1], q[(i + 1) % len(q)] - q[i]
            if u[0] * v[1] - u[1] * v[0] < -1e-12:
                return True
    return False


@dataclass(frozen=True)
class ArranjoPoligonal:
    """Uma bitola; uma barra em cada vértice de cada anel deslocado e `intermediarias[anel][aresta]` barras
    igualmente espaçadas em cada aresta. `espacamento_mm`: a distância-alvo que gerou o arranjo (só informativa).
    `encontros` (L, U; Eng. Rodrigo, 20/11/2026): quantas barras nos encontros dos estribos (`encontros_do_anel`);
    com elas, as intermediárias de cada aresta se repartem pelos trechos entre os nós, equidistantes em cada um."""
    bitola_mm: float
    intermediarias: tuple[tuple[int, ...], ...]
    espacamento_mm: float = 0.0
    encontros: int = 0

    @property
    def n_barras(self) -> int:
        return sum(len(r) + sum(r) for r in self.intermediarias) + self.encontros

    @property
    def bitola_max_mm(self) -> float:
        return self.bitola_mm

    @property
    def bitola_min_mm(self) -> float:
        return self.bitola_mm

    @property
    def area(self) -> float:
        return self.n_barras * math.pi * mm_para_m(self.bitola_mm) ** 2 / 4.0

    def descricao(self) -> str:
        return f"{self.n_barras} φ {self.bitola_mm:g}".replace(".", ",") + \
            (f" (eixos a até {self.espacamento_mm:.0f} mm)" if self.espacamento_mm else "")

    def barras(self, secao, *, cobrimento: float, estribo_mm: float, aco=None):
        from estructo.concreto.secao import Aco, Barra
        d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(self.bitola_mm) / 2.0
        kw = {"aco": Aco() if aco is None else aco}      # um aço só para todas as barras (PG.70)
        out = []
        aneis = _aneis(secao)
        if len(aneis) != len(self.intermediarias):
            raise ValueError("arranjo de outra seção (número de contornos diferente)")
        for anel, inter in zip(aneis, self.intermediarias):
            q = deslocar_anel(anel, d)
            if len(inter) != len(q):
                raise ValueError("arranjo de outra seção (número de arestas diferente)")
            juncoes = encontros_do_anel(q) if self.encontros else {}
            for i, k in enumerate(inter):
                a, b = q[i], q[(i + 1) % len(q)]
                nos = _nos_da_aresta(a, b, juncoes.get(i, []))
                trechos = list(zip(nos, nos[1:]))
                ns = _repartir([math.hypot(*(y - x)) for x, y in trechos], k)
                for t, ((x, y), n) in enumerate(zip(trechos, ns)):
                    out.append(Barra(float(x[0]), float(x[1]), self.bitola_mm, **kw))    # vértice ou encontro
                    for j in range(1, n + 1):
                        p = x + (y - x) * j / (n + 1)
                        out.append(Barra(float(p[0]), float(p[1]), self.bitola_mm, **kw))
        if self.encontros and len(out) != self.n_barras:
            raise ValueError("arranjo de outra seção (número de encontros diferente)")
        return out


@dataclass(frozen=True)
class ArranjoCircular:
    """U.10b2l: seção circular de diâmetro `diametro` (m), `n` barras de uma bitola igualmente espaçadas num círculo de
    raio D/2 − (c + φt + φℓ/2), a primeira no eixo +x (18.4.2.2: no mínimo seis barras no perímetro)."""
    bitola_mm: float
    n: int
    diametro: float

    @property
    def n_barras(self) -> int:
        return self.n

    @property
    def bitola_max_mm(self) -> float:
        return self.bitola_mm

    @property
    def bitola_min_mm(self) -> float:
        return self.bitola_mm

    @property
    def area(self) -> float:
        return self.n * math.pi * mm_para_m(self.bitola_mm) ** 2 / 4.0

    def descricao(self) -> str:
        return f"{self.n} φ {self.bitola_mm:g}".replace(".", ",")

    def raio(self, *, cobrimento: float, estribo_mm: float) -> float:
        return self.diametro / 2.0 - cobrimento - mm_para_m(estribo_mm) - mm_para_m(self.bitola_mm) / 2.0

    def barras(self, secao, *, cobrimento: float, estribo_mm: float, aco=None):
        from estructo.concreto.secao import Aco, Barra
        r = self.raio(cobrimento=cobrimento, estribo_mm=estribo_mm)
        kw = {"aco": Aco() if aco is None else aco}      # um aço só para todas as barras (PG.70)
        return [Barra(r * math.cos(2.0 * math.pi * k / self.n), r * math.sin(2.0 * math.pi * k / self.n),
                      self.bitola_mm, **kw) for k in range(self.n)]


def catalogo_circular(diametro: float, *, bitolas, cobrimento: float = 0.03, estribo_mm: float = 5.0,
                      dmax_agregado_mm: float = 19.0, espacamento_maximo_mm: float = 400.0) -> list[ArranjoCircular]:
    """Arranjos da seção circular que cabem, em ordem de peso (18.4.2.2): n ≥ 6; distância entre eixos de vizinhas
    (corda 2r·sen(π/n)) ≤ mín(2·D; 400 mm), com bmín = D; espaço livre entre barras ≥ máx(20 mm; φ; 1,2·dmáx).
    Empate de área: menos barras, depois bitola maior. `espacamento_maximo_mm`: o critério, no lugar dos 400 mm (D-4539)."""
    from estructo.pilares.verificacao import limite_dos_eixos
    out = []
    lim = limite_dos_eixos(diametro, espacamento_maximo_mm)
    for phi in sorted(bitolas):
        r = ArranjoCircular(phi, 6, diametro).raio(cobrimento=cobrimento, estribo_mm=estribo_mm)
        if r <= 0.0:
            continue
        livre = max(20.0, phi, 1.2 * dmax_agregado_mm)
        n = 6
        while 2.0 * r * math.sin(math.pi / n) * 1000.0 > lim + 1e-9:
            n += 1
        while 2.0 * r * math.sin(math.pi / n) * 1000.0 - phi >= livre - 1e-9:
            out.append(ArranjoCircular(phi, n, diametro))
            n += 1
    return sorted(out, key=lambda a: (round(a.area, 12), a.n_barras, -a.bitola_mm))


def intermediarias_para(secao, bitola_mm: float, espacamento_mm: float, *, cobrimento: float,
                        estribo_mm: float, encontros: bool = False) -> tuple[tuple[int, ...], ...]:
    """Menor número de intermediárias por aresta com distância entre eixos ≤ `espacamento_mm`; com `encontros`, por
    trecho entre os nós (vértices e encontros dos estribos) da aresta."""
    d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(bitola_mm) / 2.0
    s = mm_para_m(espacamento_mm)
    out = []
    for anel in _aneis(secao):
        q = deslocar_anel(anel, d)
        juncoes = encontros_do_anel(q) if encontros else {}
        ks = []
        for i in range(len(q)):
            nos = _nos_da_aresta(q[i], q[(i + 1) % len(q)], juncoes.get(i, []))
            ks.append(sum(max(0, math.ceil(math.hypot(*(y - x)) / s - 1e-9) - 1) for x, y in zip(nos, nos[1:])))
        out.append(tuple(ks))
    return tuple(out)


def n_encontros(secao, bitola_mm: float, *, cobrimento: float, estribo_mm: float) -> int:
    """Quantas barras nos encontros dos estribos (0 na seção convexa ou vazada)."""
    if not com_encontros(secao):
        return 0
    d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(bitola_mm) / 2.0
    tot = 0
    for anel in _aneis(secao):
        q = deslocar_anel(anel, d)
        for i, pts in encontros_do_anel(q).items():
            tot += len(_nos_da_aresta(q[i], q[(i + 1) % len(q)], pts)) - 2
    return tot


_CATALOGOS: dict = {}
_CATALOGOS_MAX = 256


def catalogo_poligonal(secao, *, bitolas, cobrimento: float = 0.03, estribo_mm: float = 5.0,
                       dmax_agregado_mm: float = 19.0, espacamento_maximo_mm: float = 400.0) -> list[ArranjoPoligonal]:
    """`_catalogo_poligonal` guardado pelos argumentos exatos (PG.70): só depende do contorno, e a busca de cada bitola,
    a troca do estribo e a uniformização entre os lances pediam o mesmo catálogo de novo."""
    from estructo.pilares.verificacao import chave_dos_aneis
    bitolas = tuple(bitolas)
    chave = (chave_dos_aneis(secao), repr((bitolas, cobrimento, estribo_mm, dmax_agregado_mm, espacamento_maximo_mm)))
    cat = _CATALOGOS.get(chave)
    if cat is None:
        cat = tuple(_catalogo_poligonal(secao, bitolas=bitolas, cobrimento=cobrimento, estribo_mm=estribo_mm,
                                        dmax_agregado_mm=dmax_agregado_mm, espacamento_maximo_mm=espacamento_maximo_mm))
        if len(_CATALOGOS) >= _CATALOGOS_MAX:
            _CATALOGOS.clear()
        _CATALOGOS[chave] = cat
    return list(cat)


def _catalogo_poligonal(secao, *, bitolas, cobrimento: float, estribo_mm: float,
                        dmax_agregado_mm: float, espacamento_maximo_mm: float = 400.0) -> list[ArranjoPoligonal]:
    """Arranjos que cabem, em ordem de peso: para cada bitola, distância-alvo de mín(2·bmín; 400 mm) para baixo em
    passos de 25 mm até o espaçamento livre mínimo da 18.4.2.2 (máx(20 mm; φ; 1,2·dmáx)) entre barras da mesma
    aresta. Empate de área: menos barras, depois bitola maior. `espacamento_maximo_mm`: o critério, no lugar dos 400 mm (D-4539)."""
    from estructo.pilares.verificacao import limite_dos_eixos
    s_max = limite_dos_eixos(menor_espessura(secao), espacamento_maximo_mm)
    vistos, out = set(), []
    for phi in sorted(bitolas):
        d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(phi) / 2.0
        try:
            aneis_q = [deslocar_anel(a, d) for a in _aneis(secao)]
        except ValueError:
            continue
        livre = max(20.0, phi, 1.2 * dmax_agregado_mm)
        enc = com_encontros(secao)          # L, U: barra nos encontros dos estribos (Eng. Rodrigo, 20/11/2026)
        n_enc = n_encontros(secao, phi, cobrimento=cobrimento, estribo_mm=estribo_mm) if enc else 0
        s = s_max
        while s >= livre + phi - 1e-9:
            inter = intermediarias_para(secao, phi, s, cobrimento=cobrimento, estribo_mm=estribo_mm, encontros=enc)
            if enc:
                arr = ArranjoPoligonal(phi, inter, s, n_enc)
                pts = [(b.x, b.y) for b in arr.barras(secao, cobrimento=cobrimento, estribo_mm=estribo_mm)]
                cabe = all(math.dist(p, r) * 1000.0 - phi >= livre - 1e-9
                           for k, p in enumerate(pts) for r in pts[k + 1:])
            else:
                cabe = all(
                    math.hypot(*(q[(i + 1) % len(q)] - q[i])) * 1000.0 / (k + 1) - phi >= livre - 1e-9
                    for q, ks in zip(aneis_q, inter) for i, k in enumerate(ks))
            if cabe and (phi, inter) not in vistos:
                vistos.add((phi, inter))
                out.append(ArranjoPoligonal(phi, inter, s, n_enc))
            s -= PASSO_CATALOGO_MM
    return sorted(out, key=lambda a: (round(a.area, 12), a.n_barras, -a.bitola_mm))


def menor_arranjo_poligonal(lance, esforcos, rotacao: float, *, bitolas, cobrimento: float = 0.03,
                            estribo_mm: float = 5.0, dmax_agregado_mm: float = 19.0, emenda_traspasse: bool = True,
                            fator_vertice: float = 1.25, gama_n: float = 1.0, torcao: dict | None = None,
                            catalogo=None, circular: bool = False, aceita=None, aceita_secao=None,
                            pilar_padrao: dict | None = None, taxa_maxima: float = 0.08, aco=None,
                            espacamento_maximo_mm: float = 400.0, **kw_lance):
    """Arranjo de menor peso do `catalogo_poligonal` que passa no detalhamento (U.10a, com a D-301) e em todas as
    seções do lance com a 2ª ordem pelo método geral (`lance_metodo_geral`, U.10b2d), refeitas por arranjo (a lei
    M-1/r depende da armadura). `lance.secao` dá o concreto e o contorno; as barras dela são ignoradas.
    `gama_n` (13.2.3; D-300): envoltória de (a) N e Md,tot finais × γn e (b) a 2ª ordem com a entrada × γn, como no
    retângulo. `torcao` (U.10b2g): {combinação: (caixas, Asl de cada parte)}; as seções da combinação são verificadas
    com a Asl de torção descontada (`transversal_poligonal.secao_sem_torcao_poligonal`, 17.7.1.2), e o As,mín também.
    `catalogo` (U.10b2l): outro catálogo (o `catalogo_circular`), com `circular=True` no detalhamento.
    `aceita` (U.10b2n) e `aceita_secao` (U.11b2b2): como em `arranjos.menor_arranjo`.
    `pilar_padrao` (PG.14, só com `circular`): argumentos de `secoes_lance.analisar_lance_pilar_padrao` (`metodo`,
    `caso_d`, `altera_mb_tqs`); a 2ª ordem do arranjo sai pelo pilar-padrão da seção circular e, fora do domínio dele
    (λ > 90, armadura não simétrica nos dois eixos), pelo método geral, como sem a opção.
    Devolve `arranjos.Escolha`; SemArranjo se nenhum passa."""
    from dataclasses import replace

    from estructo.pilares.arranjos import (
        Escolha,
        SemArranjo,
        _majorar,
        _primeira_falha_de_secao,
        _verificar_grupos,
    )
    from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
    from estructo.pilares.esbeltez import M1D_MIN_COEF
    from estructo.pilares.pilar_padrao import ForaDoDominio
    from estructo.pilares.transversal_poligonal import secao_sem_torcao_poligonal
    from estructo.pilares.verificacao import verificar_arranjo

    base = replace(lance.secao, barras=[])
    cat = list(catalogo) if catalogo is not None else catalogo_poligonal(
        base, bitolas=bitolas, cobrimento=cobrimento, estribo_mm=estribo_mm, dmax_agregado_mm=dmax_agregado_mm,
        espacamento_maximo_mm=espacamento_maximo_mm)
    if not cat:
        raise SemArranjo("nenhum arranjo cabe na seção")

    def analisar(la, es):
        if pilar_padrao is not None and circular:
            from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao
            try:
                return analisar_lance_pilar_padrao(la, es, rotacao, verificar=False, circular=True,
                                                   m1d_min_coef=kw_lance.get("m1d_min_coef", M1D_MIN_COEF),
                                                   **pilar_padrao)[0]
            except ForaDoDominio:
                pass                              # λ > 90 ou armadura não simétrica: o método geral, como sem a opção
        return analisar_lance_metodo_geral(la, es, rotacao, verificar=False, **kw_lance)[0]

    def secoes_de(la):
        ss = analisar(la, esforcos)
        if gama_n == 1.0:
            return ss
        g = gama_n
        entrada = [replace(e, N=e.N * g, Mx=e.Mx * g, My=e.My * g, Vx=e.Vx * g, Vy=e.Vy * g, T=e.T * g)
                   for e in esforcos]
        sb = analisar(la, entrada)
        gtxt = f"{g:.3f}".replace(".", ",")
        return _majorar(ss, g) + tuple(replace(s, porque=f"{s.porque}; entrada × γn = {gtxt} (13.2.3, D-300)")
                                       for s in sb)

    # Nd do As,mín: o maior N de compressão do lance (× γn), sem precisar da 2ª ordem (o detalhamento vem antes)
    nd = gama_n * max((e.N for e in esforcos if e.estado_limite == "ELU" and e.lance == lance.id), default=0.0)
    # PG.54 (13/12/2026): as seções da 2ª ordem de cada arranjo (ou o ForaDoDominio dele) guardadas no processo pela
    # impressão exata dos argumentos, como o PG.22 do retângulo. A D-2060 (`preferir_bitola_maior`) repete a busca
    # para cada bitola maior, a troca do estribo e a uniformização entre lances refazem o lance: o método geral do
    # arranjo já avaliado era refeito a cada volta (OBRA-7, P404 circular: mais de 20 min num lance). Os filtros
    # (`aceita`, `aceita_secao` e a prévia das faixas, que tem estado) continuam chamados na mesma ordem; só a conta
    # da 2ª ordem, a mesma função com os mesmos argumentos, sai da memória.
    from estructo.pilares.arranjos import _avaliados
    guardadas = _avaliados("poligonal", lance, esforcos, rotacao, bitolas, cobrimento, estribo_mm, dmax_agregado_mm,
                           emenda_traspasse, fator_vertice, gama_n, cat, circular, pilar_padrao, kw_lance,
                           *(() if taxa_maxima == 0.08 else (taxa_maxima,)),           # D-2065
                           *(() if aco is None else ("aco", aco)))                      # D-2431
    recusados = []
    previa = getattr(aceita_secao, "previa", None)       # VI.10d7 (FiltroFaixas dos pilares-parede)
    for arr in cat:
        if aceita is not None and (motivo := aceita(arr)) is not None:
            recusados.append((arr, motivo))
            continue
        sec = replace(base, barras=arr.barras(base, cobrimento=cobrimento, estribo_mm=estribo_mm, aco=aco))
        la = replace(lance, secao=sec)
        det = verificar_arranjo(sec, [("Nd", nd, 0.0, 0.0)], dmax_agregado_mm=dmax_agregado_mm,
                                emenda_traspasse=emenda_traspasse, cobrimento=cobrimento, estribo_mm=estribo_mm,
                                aproveitamento=False, fator_vertice=fator_vertice, circular=circular,
                                taxa_maxima=taxa_maxima, espacamento_maximo_mm=espacamento_maximo_mm)
        falha = next((v for v in det if not v.ok), None)
        if falha is not None:
            recusados.append((arr, f"{falha.item}: {falha.porque}"))
            continue
        if previa is not None and (motivo := previa(sec)) is not None:    # VI.10d7: antes da 2ª ordem e das seções
            recusados.append((arr, motivo))
            continue
        ss = guardadas.get(arr) if guardadas is not None else None
        if ss is None:
            try:
                ss = secoes_de(la)
            except ForaDoDominio as erro:
                ss = erro
            if guardadas is not None:
                guardadas[arr] = ss
        if isinstance(ss, ForaDoDominio):
            recusados.append((arr, f"2ª ordem (método geral): {ss}"))
            continue
        memo: dict = {}
        if not torcao:
            razao = _primeira_falha_de_secao(sec, ss, memo)
            if razao is not None:
                recusados.append((arr, razao))
                continue
            if aceita_secao is not None and (motivo := aceita_secao(sec)) is not None:
                recusados.append((arr, motivo))
                continue
            return Escolha(arr, sec, _verificar_grupos([(sec, ss)], ss, memo), tuple(recusados), tuple(det))
        por_comb = {}
        for s in ss:
            por_comb.setdefault(s.combinacao, []).append(s)
        try:
            grupos = [(secao_sem_torcao_poligonal(sec, *torcao[c]) if c in torcao else sec, g)
                      for c, g in por_comb.items()]
        except ValueError as erro:
            recusados.append((arr, str(erro)))
            continue
        # As,mín das solicitações normais também sem a Asl de torção (17.7.1.2; CONSERVADOR, D-239)
        as_min = next(v for v in det if v.item == "17.3.5.3.1")
        curta = next((sf for sf, _ in grupos if sf.area_aco < as_min.limite - 1e-12), None)
        if curta is not None:
            as_t, as_m = (f"{v * 1e4:.2f}".replace(".", ",") for v in (curta.area_aco, as_min.limite))
            recusados.append((arr, (f"17.3.5.3.1: As sem a Asl de torção = {as_t} cm² < As,mín = {as_m} cm² "
                                    "(17.7.1.2)")))
            continue
        razao = next((r for sf, g in grupos if (r := _primeira_falha_de_secao(sf, g, memo)) is not None), None)
        if razao is not None:
            recusados.append((arr, razao + " (sem a Asl de torção, 17.7.1.2)"))
            continue
        if aceita_secao is not None and (motivo := aceita_secao(sec)) is not None:
            recusados.append((arr, motivo))
            continue
        return Escolha(arr, sec, _verificar_grupos(grupos, ss, memo), tuple(recusados), tuple(det))
    raise SemArranjo(f"nenhum dos {len(cat)} arranjos passa; o mais pesado: {recusados[-1][1]}")
