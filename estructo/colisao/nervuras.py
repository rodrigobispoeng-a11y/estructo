"""Nervuras realistas das barras na vista 3D (thread «ARMADURA REALISTA NO 3D», 10/12/2026).

Pedido do Eng. Rodrigo: barras de aço com nervuras realistas, aparentes só quando o zoom chega perto o bastante para
vê-las, sem pesar a fluidez em obras grandes. Por isso a barra continua sendo o tubo liso de `colisao.cena.tubo`
(o que a cena, a seleção, a colisão e o render usam) e as nervuras são uma CAMADA DE EXIBIÇÃO por cima:

- o eixo da barra (o mesmo `cena.eixo_de_exibicao`) é cortado em trechos de `COMPRIMENTO_TRECHO`;
- cada trecho só ganha a malha nervurada quando o passo das nervuras, projetado na tela, passa de `LIMITE_PX`
  pixels e o trecho está no campo de visão (`escolher`); os mais perto da câmera primeiro, até o orçamento de
  triângulos `ORCAMENTO_TRIANGULOS`. Longe, nada muda: a obra inteira continua com o tubo liso de 24 lados;
- o núcleo da malha nervurada tem raio `FOLGA_NUCLEO`·R, um pouco maior que o tubo liso, que fica escondido dentro
  dela (sem briga de profundidade); a fase das nervuras e o referencial da seção seguem o comprimento de arco da
  barra inteira, então os trechos emendam sem degrau.

Forma (só aparência, sem efeito no cálculo): CA-50 com duas nervuras longitudinais diametralmente opostas e nervuras
transversais oblíquas em crescente, com inclinações opostas nas duas metades da barra, e CA-60 (ø < 6,3 mm) com
entalhes, como as barras e fios da NBR 7480:2022 (configuração geométrica das nervuras e entalhes). A altura, o
espaçamento e a inclinação adotados (`ALTURA_TRANSVERSAL`, `PASSO`, `INCLINACAO_GRAUS`) são valores típicos de
catálogo dentro das faixas da norma, escolhidos pela aparência; ver D-1640 (hipótese: o desenho não pretende
reproduzir a geometria de nenhum fabricante).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.colisao.barra3d import ACO_LISO

# --- forma da barra (D-1640: valores típicos, só aparência) ---------------------------------------------------------
PASSO = 0.70                   # espaçamento das nervuras transversais / ø (NBR 7480: faixa da norma para CA-50)
ALTURA_TRANSVERSAL = 0.075     # altura da nervura transversal / ø
ALTURA_LONGITUDINAL = 0.050    # altura da nervura longitudinal / ø
TOPO_TRANSVERSAL = 0.08        # meia largura do topo plano da crista / passo
FLANCO_TRANSVERSAL = 0.09      # largura do flanco (do topo ao núcleo) / passo
INCLINACAO_GRAUS = 65.0        # ângulo entre a nervura transversal e o eixo da barra
MEIA_LARGURA_LONGITUDINAL = 0.18   # rad, meia largura angular da nervura longitudinal
PROFUNDIDADE_ENTALHE = 0.035   # CA-60: profundidade do entalhe / ø
PHI_ENTALHADA = 6.3            # mm: abaixo disto a barra é CA-60 (entalhada)
FOLGA_NUCLEO = 1.004           # raio do núcleo nervurado / R (cobre o tubo liso de 24 lados)

# --- malha e nível de detalhe ---------------------------------------------------------------------------------------
LADOS_NERVURA = 40             # lados da seção da malha nervurada
ANEIS_POR_PASSO = 14           # anéis por passo das nervuras
COMPRIMENTO_TRECHO = 0.25      # m: trecho do eixo que liga e desliga junto
LIMITE_PX = 3.0                # passo das nervuras na tela a partir do qual elas aparecem
# anéis por passo pelo tamanho na tela (Eng. Rodrigo, 10/12/2026: «algumas barras ainda ficam lisas mesmo com a vista
# próxima»): com 14 anéis sempre, o orçamento acabava em poucas dezenas de trechos; de longe o relevo cabe em 5
NIVEIS_ANEIS = ((24.0, ANEIS_POR_PASSO), (10.0, 8), (0.0, 5))   # (passo na tela a partir de, anéis por passo)
ORCAMENTO_TRIANGULOS = 1_500_000


def entalhada(phi_mm: float) -> bool:
    return phi_mm < PHI_ENTALHADA - 1e-9


def passo_m(phi_mm: float) -> float:
    return PASSO * phi_mm / 1000.0


class EixoNervurado:
    """Eixo da barra pronto para varrer as nervuras: comprimentos acumulados, direção e referencial (transporte
    paralelo) de cada segmento e o referencial de cada vértice (meia-esquadria)."""

    def __init__(self, pontos, fechado: bool, phi_mm: float, ident: str = "") -> None:
        p = [np.asarray(x, dtype=np.float64) for x in pontos]
        if fechado:
            p = p + [p[0]]
        self.ident = ident
        self.phi = float(phi_mm)
        self.fechado = bool(fechado)
        self.pontos = np.array(p)
        d = np.diff(self.pontos, axis=0)
        comp = np.linalg.norm(d, axis=1)
        ok = comp > 1e-12
        self.pontos = np.vstack([self.pontos[0], self.pontos[1:][ok]])
        d, comp = d[ok], comp[ok]
        self.dirs = d / comp[:, None]
        self.acum = np.concatenate([[0.0], np.cumsum(comp)])
        self.comprimento = float(self.acum[-1])
        # referencial n1 por segmento, levado de um ao outro pela rotação mínima (sem torção da seção)
        n = len(self.dirs)
        self.n1 = np.zeros((n, 3))
        ref = np.array([0.0, 0.0, 1.0]) if abs(self.dirs[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        v = np.cross(ref, self.dirs[0])
        self.n1[0] = v / np.linalg.norm(v)
        for i in range(1, n):
            v = _transportar(self.n1[i - 1], self.dirs[i - 1], self.dirs[i])
            v = v - self.dirs[i] * np.dot(v, self.dirs[i])
            self.n1[i] = v / np.linalg.norm(v)

    def amostrar(self, s: np.ndarray):
        """Ponto, tangente e n1 nas abscissas `s` (crescentes). No vértice entre dois segmentos a tangente e o n1
        são a média dos dois (meia-esquadria), como no `cena.tubo`."""
        i = np.clip(np.searchsorted(self.acum, s, side="right") - 1, 0, len(self.dirs) - 1)
        t = self.dirs[i].copy()
        n1 = self.n1[i].copy()
        p = self.pontos[i] + t * (s - self.acum[i])[:, None]
        em_vertice = np.isclose(s, self.acum[i], atol=1e-12) & (i > 0)
        if em_vertice.any():
            j = i[em_vertice]
            tm = self.dirs[j - 1] + self.dirs[j]
            tm /= np.maximum(np.linalg.norm(tm, axis=1), 1e-12)[:, None]
            nm = self.n1[j - 1] + self.n1[j]
            nm -= tm * np.sum(nm * tm, axis=1)[:, None]
            nm /= np.maximum(np.linalg.norm(nm, axis=1), 1e-12)[:, None]
            t[em_vertice], n1[em_vertice] = tm, nm
        return p, t, n1


def _transportar(v, t0, t1):
    eixo = np.cross(t0, t1)
    s = np.linalg.norm(eixo)
    if s < 1e-12:
        return v.copy()
    c = float(np.clip(np.dot(t0, t1), -1.0, 1.0))
    k = eixo / s
    return v * c + np.cross(k, v) * s + k * np.dot(k, v) * (1.0 - c)


def raio_nervurado(phi_mm: float, s: np.ndarray, ang: np.ndarray) -> np.ndarray:
    """Raio da superfície (m) na abscissa s (m) e no ângulo da seção (rad), matriz (len(s), len(ang)).
    CA-50: nervuras longitudinais em 0 e π; transversais oblíquas, crescentes (somem junto das longitudinais), com
    inclinação oposta nas duas metades e defasadas de meio passo. CA-60: entalhes oblíquos (raio menor)."""
    r = phi_mm / 2000.0
    passo = passo_m(phi_mm)
    s = np.asarray(s, dtype=np.float64)[:, None]
    a = np.asarray(ang, dtype=np.float64)[None, :]
    # distância angular à nervura longitudinal mais próxima (0 ou π)
    d0 = np.abs(np.angle(np.exp(1j * a)))
    d0 = np.minimum(d0, np.pi - d0)
    metade = np.where(np.sin(a) >= 0.0, 1.0, -1.0)
    # avanço axial da crista por radiano de volta: tan(90° − inclinação) · r
    avanco = r / math.tan(math.radians(INCLINACAO_GRAUS)) / passo
    fase = s / passo + metade * avanco * a + np.where(metade < 0, 0.5, 0.0)
    f = fase - np.floor(fase)
    # crista trapezoidal: topo plano e flancos íngremes (a nervura lida de longe como um relevo nítido)
    crista = np.clip((TOPO_TRANSVERSAL + FLANCO_TRANSVERSAL - np.abs(f - 0.5)) / FLANCO_TRANSVERSAL, 0.0, 1.0)
    if entalhada(phi_mm):
        return r * FOLGA_NUCLEO - PROFUNDIDADE_ENTALHE * phi_mm / 1000.0 * crista * np.ones_like(d0)
    crescente = np.clip((d0 - MEIA_LARGURA_LONGITUDINAL) / 0.5, 0.0, 1.0) ** 0.7
    longitudinal = np.clip(1.0 - (d0 / MEIA_LARGURA_LONGITUDINAL) ** 2, 0.0, 1.0)
    h = np.maximum(ALTURA_LONGITUDINAL * longitudinal, ALTURA_TRANSVERSAL * crista * crescente) * phi_mm / 1000.0
    return r * FOLGA_NUCLEO + h


def aneis_por_passo(px: float) -> int:
    """Anéis por passo para um passo de `px` pixels na tela (NIVEIS_ANEIS)."""
    return next(n for limite, n in NIVEIS_ANEIS if px >= limite)


def abscissas(eixo: EixoNervurado, s0: float, s1: float, aneis: int = ANEIS_POR_PASSO) -> np.ndarray:
    """Anéis do trecho [s0, s1]: grade uniforme da barra inteira (ANEIS_POR_PASSO por passo, a mesma em todos os
    trechos) mais as pontas do trecho e os vértices do eixo dentro dele."""
    ds = passo_m(eixo.phi) / aneis
    k0, k1 = math.ceil(s0 / ds - 1e-9), math.floor(s1 / ds + 1e-9)
    grade = np.arange(k0, k1 + 1) * ds
    vert = eixo.acum[(eixo.acum > s0) & (eixo.acum < s1)]
    s = np.unique(np.concatenate([[s0, s1], grade[(grade > s0) & (grade < s1)], vert]))
    # anéis quase coincidentes com um vértice saem (ficaria um anel torto colado ao da meia-esquadria)
    if len(vert):
        perto = np.min(np.abs(s[:, None] - vert[None, :]), axis=1)
        s = s[(perto > ds * 0.25) | np.isin(s, vert) | (s == s0) | (s == s1)]
    return s


def malha_trecho(eixo: EixoNervurado, s0: float, s1: float, lados: int = LADOS_NERVURA,
                 aneis: int = ANEIS_POR_PASSO):
    """Vértices (V, 3) e triângulos (T, 3) da casca nervurada do trecho [s0, s1]: aberta entre trechos (o tubo liso
    fica por dentro) e fechada por uma tampa na ponta da barra."""
    s = abscissas(eixo, s0, s1, aneis)
    p, t, n1 = eixo.amostrar(s)
    n2 = np.cross(t, n1)
    ang = np.arange(lados) * (2.0 * math.pi / lados)
    r = raio_nervurado(eixo.phi, s, ang)
    c, sn = np.cos(ang)[None, :, None], np.sin(ang)[None, :, None]
    v = p[:, None, :] + r[:, :, None] * (c * n1[:, None, :] + sn * n2[:, None, :])
    m = len(s)
    i = np.arange(m - 1)[:, None] * lados
    j = np.arange(lados)[None, :]
    k = (j + 1) % lados
    a, b, cc, d = i + j, i + k, i + lados + k, i + lados + j
    tri = np.stack([np.stack([a, b, cc], -1), np.stack([a, cc, d], -1)], axis=2).reshape(-1, 3)
    v = v.reshape(-1, 3)
    tampas = []
    if not eixo.fechado:
        if s0 <= 1e-12:
            tampas.append((p[0], 0, True))
        if s1 >= eixo.comprimento - 1e-12:
            tampas.append((p[-1], (m - 1) * lados, False))
    for centro, base, inicio in tampas:
        c0 = len(v)
        v = np.vstack([v, centro])
        jj = np.arange(lados)
        kk = (jj + 1) % lados
        leque = np.stack([np.full(lados, c0), base + kk, base + jj] if inicio else
                         [np.full(lados, c0), base + jj, base + kk], -1)
        tri = np.vstack([tri, leque])
    return v, tri.astype(np.int64)


def triangulos_do_trecho(phi_mm: float, comprimento: float, lados: int = LADOS_NERVURA,
                         aneis: int = ANEIS_POR_PASSO) -> int:
    """Estimativa (para o orçamento) dos triângulos de um trecho reto."""
    n = comprimento / (passo_m(phi_mm) / aneis) + 1
    return int(2 * lados * n)


@dataclass(frozen=True)
class Trecho:
    ident: str               # id da barra
    k: int                   # índice do trecho na barra
    s0: float
    s1: float
    centro: tuple
    raio: float              # raio da esfera que envolve o trecho (m)
    phi: float               # mm
    aneis: int = ANEIS_POR_PASSO   # anéis por passo da malha (o `escolher` põe pelo tamanho na tela)


def trechos(eixo: EixoNervurado, comprimento: float = COMPRIMENTO_TRECHO) -> list[Trecho]:
    n = max(1, math.ceil(eixo.comprimento / comprimento - 1e-9))
    lim = np.linspace(0.0, eixo.comprimento, n + 1)
    saida = []
    for k in range(n):
        s0, s1 = float(lim[k]), float(lim[k + 1])
        dentro = eixo.acum[(eixo.acum > s0) & (eixo.acum < s1)]
        pts, _t, _n = eixo.amostrar(np.concatenate([[s0, s1], dentro]))
        c = pts.mean(axis=0)
        raio = float(np.max(np.linalg.norm(pts - c, axis=1))) + eixo.phi / 1000.0
        saida.append(Trecho(eixo.ident, k, s0, s1, tuple(map(float, c)), raio, eixo.phi))
    return saida


@dataclass(frozen=True)
class Visada:
    """O que a escolha precisa da câmera: olho, foco, cima, ângulo vertical de visão (graus), projeção paralela e a
    meia altura vista nela (m), e o tamanho da janela em pixels."""
    olho: tuple
    foco: tuple
    cima: tuple
    angulo: float
    paralela: bool
    escala_paralela: float
    largura_px: int
    altura_px: int


def passo_na_tela(phi_mm: float, distancia: float, visada: Visada) -> float:
    """Passo das nervuras em pixels a esta distância do olho (medida no sentido da visada). Perspectiva: a altura
    vista a uma distância d é 2·d·tan(θ/2); paralela: 2·escala, a mesma em toda distância."""
    if visada.paralela:
        altura = 2.0 * visada.escala_paralela
    else:
        altura = 2.0 * max(distancia, 1e-6) * math.tan(math.radians(visada.angulo) / 2.0)
    return passo_m(phi_mm) * visada.altura_px / max(altura, 1e-12)


def _base_da_visada(visada: Visada):
    olho = np.asarray(visada.olho, dtype=np.float64)
    frente = np.asarray(visada.foco, dtype=np.float64) - olho
    frente /= max(np.linalg.norm(frente), 1e-12)
    cima = np.asarray(visada.cima, dtype=np.float64)
    cima = cima - frente * np.dot(cima, frente)
    cima /= max(np.linalg.norm(cima), 1e-12)
    return olho, frente, cima, np.cross(frente, cima)


def no_alcance(centros, raios, phis, visada: Visada, limite_px: float = LIMITE_PX):
    """Máscara e profundidade de esferas (centro, raio) de barras de bitola `phis`: dentro do campo de visão e perto o
    bastante para o passo das nervuras, no ponto da esfera mais perto do olho, chegar a `limite_px` na tela."""
    centros = np.asarray(centros, dtype=np.float64).reshape(-1, 3)
    raios = np.asarray(raios, dtype=np.float64)
    phis = np.asarray(phis, dtype=np.float64)
    olho, frente, cima, lado = _base_da_visada(visada)
    c = centros - olho
    z, x, y = c @ frente, c @ lado, c @ cima
    aspecto = visada.largura_px / max(visada.altura_px, 1)
    tg = math.tan(math.radians(visada.angulo) / 2.0)
    if visada.paralela:
        meia_h = np.full(len(z), visada.escala_paralela)
        ok = np.ones(len(z), dtype=bool)
        altura = np.full(len(z), 2.0 * visada.escala_paralela)
    else:
        meia_h = np.maximum(z, 0.0) * tg
        ok = z + raios > 0.0
        altura = 2.0 * np.maximum(z - raios, 1e-6) * tg
    ok &= (np.abs(y) - raios <= meia_h) & (np.abs(x) - raios <= meia_h * aspecto)
    ok &= PASSO * phis / 1000.0 * visada.altura_px / np.maximum(altura, 1e-12) >= limite_px
    return ok, z


def escolher(lista, visada: Visada, limite_px: float = LIMITE_PX, orcamento: int = ORCAMENTO_TRIANGULOS,
             fora: frozenset = frozenset()) -> list[Trecho]:
    """Trechos que mostram as nervuras: no campo de visão, com o passo na tela ≥ `limite_px`, fora dos ids em
    `fora` (escondidos, transparentes, selecionados); do mais perto ao mais longe até o orçamento de triângulos."""
    lista = [t for t in lista if t.ident not in fora]
    if not lista:
        return []
    ok, z = no_alcance([t.centro for t in lista], [t.raio for t in lista], [t.phi for t in lista], visada, limite_px)
    escolhidos = []
    for i in np.argsort(np.where(ok, z, np.inf)):
        if not ok[i]:
            break
        t = lista[i]
        n = aneis_por_passo(passo_na_tela(t.phi, float(z[i]) - t.raio, visada))
        custo = triangulos_do_trecho(t.phi, t.s1 - t.s0, aneis=n)
        if custo > orcamento:
            break
        orcamento -= custo
        escolhidos.append(t if n == t.aneis else replace(t, aneis=n))
    return escolhidos


class Nervuras:
    """Guarda eixos, trechos e malhas já feitas (por barra e trecho). A barra é o objeto `Barra3D` da cena.

    Obra grande (milhares de barras): nada é feito de antemão. A cada parada da câmera, a caixa de cada barra (a do
    sólido liso, já pronta) corta quem está longe ou fora da tela (`no_alcance`, vetorizado); só as barras que
    sobram ganham eixo e trechos, guardados para as próximas paradas."""

    def __init__(self) -> None:
        self.barras: dict = {}
        self._eixos: dict = {}
        self._trechos: dict = {}
        self._malhas: dict = {}
        self._caixas = None            # (ids, centros, raios, phis) das barras, pelas caixas dos sólidos lisos

    def definir(self, barras) -> None:
        novas = {b.id: b for b in barras if getattr(b, "uso", "") != "cordoalha" and getattr(b, "aco", "") != ACO_LISO}
        if novas.keys() != self.barras.keys() or any(novas[k] is not self.barras[k] for k in novas):
            iguais = {k for k in novas if novas[k] is self.barras.get(k)}
            self._malhas = {k: v for k, v in self._malhas.items() if k[0] in iguais}
            self._eixos = {k: v for k, v in self._eixos.items() if k in iguais}
            self._trechos = {k: v for k, v in self._trechos.items() if k in iguais}
            self.barras = novas
            self._caixas = None

    def definir_caixas(self, caixas: dict) -> None:
        """Caixa (x0, y0, z0, x1, y1, z1) de cada barra, por id."""
        ids = [i for i in self.barras if i in caixas]
        cx = np.array([caixas[i] for i in ids], dtype=np.float64).reshape(-1, 6)
        centros = (cx[:, :3] + cx[:, 3:]) / 2.0
        raios = np.linalg.norm(cx[:, 3:] - cx[:, :3], axis=1) / 2.0
        phis = np.array([self.barras[i].diametro(False) for i in ids], dtype=np.float64)
        self._caixas = (ids, centros, raios, phis)

    def esquecer_caixas(self) -> None:
        self._caixas = None

    @property
    def com_caixas(self) -> bool:
        return self._caixas is not None

    def eixo(self, ident: str) -> EixoNervurado:
        e = self._eixos.get(ident)
        if e is None:
            from estructo.colisao.cena import eixo_de_exibicao
            b = self.barras[ident]
            pts, fechado = eixo_de_exibicao(b)
            e = self._eixos[ident] = EixoNervurado(pts, fechado, b.diametro(False), ident)
        return e

    def trechos_da_barra(self, ident: str) -> list[Trecho]:
        t = self._trechos.get(ident)
        if t is None:
            t = self._trechos[ident] = trechos(self.eixo(ident))
        return t

    def trechos(self, visada: Visada | None = None, limite_px: float = LIMITE_PX,
                fora: frozenset = frozenset()) -> list[Trecho]:
        """Trechos das barras ao alcance da visada (todas sem visada ou sem caixas)."""
        if visada is None or self._caixas is None:
            ids = [i for i in self.barras if i not in fora]
        else:
            todos, centros, raios, phis = self._caixas
            ok, _z = no_alcance(centros, raios, phis, visada, limite_px)
            ids = [todos[k] for k in np.flatnonzero(ok) if todos[k] not in fora]
        return [t for i in ids for t in self.trechos_da_barra(i)]

    def malha(self, t: Trecho):
        chave = (t.ident, t.k, t.aneis)
        m = self._malhas.get(chave)
        if m is None:
            m = self._malhas[chave] = malha_trecho(self.eixo(t.ident), t.s0, t.s1, aneis=t.aneis)
        return m

    def guardadas(self):
        """Chaves (ident, k, anéis) das malhas guardadas (JA.7: quem guarda algo derivado delas sabe o que soltar)."""
        return self._malhas.keys()

    def feita(self, t: Trecho) -> bool:
        return (t.ident, t.k, t.aneis) in self._malhas

    def esquecer_longe(self, manter: set) -> None:
        """Libera as malhas que não estão em uso quando o guardado passa de 4× o orçamento."""
        total = sum(len(tri) for _v, tri in self._malhas.values())
        if total <= 4 * ORCAMENTO_TRIANGULOS:
            return
        self._malhas = {k: v for k, v in self._malhas.items() if k in manter}
