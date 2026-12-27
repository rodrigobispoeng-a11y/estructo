"""Barra no espaço com a curva exata (P.4a, PLANEJAMENTO 11.1 e 12.1). Sem Qt.

- Eixo dado como poligonal 3D (m); cada canto com deflexão θ vira um arco de raio r no eixo, r = D/2 + ø/2, com o pino
  D da NBR 6118:2023 9.4.2.3 / 9.4.6.1 (`estructo.desenho.barra.pino_minimo`) ou o informado.
- Recuo de cada lado do canto: r·tan(θ/2); comprimento desenvolvido = Σ retos + Σ r·θ (o "eixo" do `barra.py`).
- Para a colisão, cada reto é uma cápsula (segmento + raio) e cada arco uma cadeia de cápsulas sobre as cordas, com
  flecha máxima declarada (`erro_corda`); o raio da cápsula da corda soma a flecha, de modo que a cadeia cobre o arco
  (conservador: nunca esconde contato, pode antecipar um aviso em até a flecha).
- Dois diâmetros por bitola (PLANEJAMENTO 11.1): nominal e envolvente. Sem tabela do fabricante, envolvente =
  1,15 × nominal (D-150, hipótese a confirmar com a tabela do fabricante; nervuras de 0,05ø a 0,07ø dão cerca de
  1,10ø a 1,14ø; a tabela por bitola é critério configurável).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho import barra as br

FATOR_ENVOLVENTE = 1.15            # D-150: hipótese a confirmar (cobre nervuras até 0,075ø)
ERRO_CORDA = 0.0005                # m: flecha máxima das cordas de um arco (0,5 mm)
PAPEIS = ("longitudinal", "estribo")
_TOL = 1e-12


def diametro_envolvente(bitola: float, tabela: dict | None = None) -> float:
    """Diâmetro envolvente (mm): o da tabela por bitola, se houver; senão FATOR_ENVOLVENTE × nominal (D-150)."""
    if tabela:
        for chave, valor in tabela.items():
            if abs(float(chave) - bitola) < 1e-9:
                return float(valor)
    return FATOR_ENVOLVENTE * bitola


ACO_LISO = "A36"                                 # PRE.23d: a alça de içamento, com o pino informado e sem saliências


@dataclass(frozen=True)
class Barra3D:
    """Uma ocorrência de barra: eixo poligonal 3D (m), bitola nominal (mm), papel na colisão e envolvente (mm)."""
    id: str
    pontos: tuple
    bitola: float
    aco: str = "50A"
    uso: str = "longitudinal"
    fechada: bool = False
    pino: float | None = None            # mm; None = o mínimo da norma
    papel: str = "longitudinal"          # longitudinal | estribo (exceções de contato, PLANEJAMENTO 12.2)
    envolvente: float | None = None      # mm; None = diametro_envolvente(bitola)
    marca: int | None = None
    elemento: str | None = None          # viga, pilar ou laje a que a barra pertence (id do hospedeiro, se houver)
    cobrimento_aceito: float | None = None   # m; P.4e3d2d: menor cobrimento aceito para a barra no C3 (lajes, tela)
    sem_c2: bool = False                 # P.4e3d2d: armadura de laje; o C2 não vale entre duas barras assim (Eng. Rodrigo)
    sai_por: tuple | None = None         # PRE.23d: alça de içamento, que sai do concreto pela face (nx, ny, nz, nível em m na normal)
    so_choque: bool = False              # P.6h8e: cópia de uma peça já verificada (estacas iguais da cortina): só C1/C2

    def diametro(self, envolvente: bool = True) -> float:
        """mm: o envolvente (choque físico) ou o nominal (regras normativas)."""
        if not envolvente:
            return self.bitola
        return self.envolvente if self.envolvente is not None else diametro_envolvente(self.bitola)


@dataclass(frozen=True)
class Reto:
    inicio: tuple
    fim: tuple

    @property
    def comprimento(self) -> float:
        return math.dist(self.inicio, self.fim)


@dataclass(frozen=True)
class Arco:
    centro: tuple
    inicio: tuple
    fim: tuple
    raio: float
    angulo: float                      # rad
    e1: tuple                          # (inicio − centro)/r
    e2: tuple                          # tangente no início

    @property
    def comprimento(self) -> float:
        return self.raio * self.angulo

    def ponto(self, fi: float) -> tuple:
        c, s = math.cos(fi), math.sin(fi)
        o, r, e1, e2 = self.centro, self.raio, self.e1, self.e2
        return (o[0] + r * (c * e1[0] + s * e2[0]), o[1] + r * (c * e1[1] + s * e2[1]),
                o[2] + r * (c * e1[2] + s * e2[2]))


@dataclass(frozen=True)
class Capsula:
    """Segmento a–b com raio (m), da barra `barra`, trecho `trecho` da curva."""
    a: tuple
    b: tuple
    raio: float
    barra: str
    trecho: int


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n < _TOL:
        raise ValueError("pontos repetidos no eixo da barra")
    return (v[0] / n, v[1] / n, v[2] / n)


def _mais(p, v, t):
    return (p[0] + v[0] * t, p[1] + v[1] * t, p[2] + v[2] * t)


def _ponto3(p) -> tuple:
    q = tuple(float(x) for x in p)
    if len(q) != 3 or not all(math.isfinite(x) for x in q):
        raise ValueError("ponto da barra deve ter x, y, z finitos")
    return q


def raio_dobra(b: Barra3D) -> float:
    """Raio de dobra no eixo (m), r = D/2 + ø/2 (barra.raio_eixo)."""
    # a barra lisa não está na tabela da NBR 7480 e traz o pino
    if b.uso == "cordoalha" or b.aco == ACO_LISO:       # W.8: cordoalha de protensão não é dobrada (o traçado já é a curva): r = pino/2 + ø/2
        return ((b.pino or 0.0) + b.bitola) / 2000.0
    return br.raio_eixo(br.Barra(pontos=((0.0, 0.0), (1.0, 0.0)), bitola=b.bitola, aco=b.aco, uso=b.uso, pino=b.pino))


# IU.F18 (06/12/2026): a curva de cada barra, feita uma vez (a verificação de colisões pedia a mesma curva a cada par
# de cápsulas). Guardada pelo id do objeto e conferida com `is` (a barra é imutável); devolve uma cópia da lista
_CURVAS: dict = {}


def curva(b: Barra3D) -> list:
    """Retos e arcos da barra, na ordem do eixo. Recusa dobra de 180° num só canto e trecho curto para os recuos."""
    par = _CURVAS.get(id(b))
    if par is not None and par[0] is b:
        return list(par[1])
    saida = _curva(b)
    if len(_CURVAS) >= 20000:
        _CURVAS.clear()
    _CURVAS[id(b)] = (b, tuple(saida))
    return saida


def _curva(b: Barra3D) -> list:
    pts = [_ponto3(p) for p in b.pontos]
    n = len(pts)
    if n < 2 or (b.fechada and n < 3):
        raise ValueError("barra precisa de 2 pontos (3 se fechada)")
    lados = [(pts[k], pts[(k + 1) % n]) for k in range(n if b.fechada else n - 1)]
    dirs = [_unit(_sub(q, p)) for p, q in lados]
    m = len(lados)
    cantos = range(m) if b.fechada else range(1, m)          # canto k entre o lado k−1 e o lado k
    r = None
    arcos, recuo = {}, [[0.0, 0.0] for _ in range(m)]
    for k in cantos:
        u, v = dirs[k - 1], dirs[k]
        th = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1] + u[2] * v[2])))
        if th < 1e-6:                  # alinhados (ruído numérico de pontos quase colineares, W.8): sem dobra
            continue
        if th > math.pi - 1e-6:
            raise ValueError("dobra de 180° num só canto: use dois cantos")
        r = raio_dobra(b) if r is None else r
        t = r * math.tan(th / 2.0)
        canto = lados[k][0]
        ini, fim = _mais(canto, u, -t), _mais(canto, v, t)
        w = _sub(v, tuple(x * (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) for x in u))
        nrm = _unit(w)
        centro = _mais(ini, nrm, r)
        e1 = _unit(_sub(ini, centro))
        arcos[k] = Arco(centro, ini, fim, r, th, e1, u)
        recuo[k - 1][1] += t
        recuo[k][0] += t
    saida = []
    for k, (p, q) in enumerate(lados):
        if k in arcos and not (b.fechada and k == 0):
            saida.append(arcos[k])
        comp = math.dist(p, q)
        if recuo[k][0] + recuo[k][1] > comp + 1e-9:
            raise ValueError(f"trecho {k + 1} curto demais para as dobras")
        a, z = _mais(p, dirs[k], recuo[k][0]), _mais(q, dirs[k], -recuo[k][1])
        if math.dist(a, z) > 1e-12:
            saida.append(Reto(a, z))
    if b.fechada and 0 in arcos:
        saida.append(arcos[0])
    return saida


def comprimento_desenvolvido(b: Barra3D) -> float:
    """m, da curva exata (retos + arcos)."""
    return sum(t.comprimento for t in curva(b))


def capsulas(b: Barra3D, erro_corda: float = ERRO_CORDA, envolvente: bool = True) -> list[Capsula]:
    """Cápsulas da barra: uma por reto, as cordas de cada arco com flecha ≤ erro_corda (raio acrescido da flecha)."""
    raio = b.diametro(envolvente) / 2000.0
    saida = []
    for k, t in enumerate(curva(b)):
        if isinstance(t, Reto):
            saida.append(Capsula(t.inicio, t.fim, raio, b.id, k))
            continue
        passo = 2.0 * math.acos(1.0 - erro_corda / t.raio) if erro_corda < t.raio else math.pi
        n = max(1, math.ceil(t.angulo / passo - 1e-12))
        flecha = t.raio * (1.0 - math.cos(t.angulo / n / 2.0))
        pts = [t.inicio] + [t.ponto(t.angulo * i / n) for i in range(1, n)] + [t.fim]
        saida += [Capsula(pts[i], pts[i + 1], raio + flecha, b.id, k) for i in range(n)]
    return saida


def de_ferro(f, id: str, origem, eixo_u, eixo_v, papel: str | None = None, envolvente: float | None = None,
             elemento: str | None = None) -> Barra3D:
    """O ferro do documento 2D posto no espaço: (u, v) → origem + u·eixo_u + v·eixo_v (eixos unitários)."""
    o, eu, ev = _ponto3(origem), _unit(_ponto3(eixo_u)), _unit(_ponto3(eixo_v))
    pts = tuple(tuple(o[k] + float(p[0]) * eu[k] + float(p[1]) * ev[k] for k in range(3)) for p in f.pontos)
    return Barra3D(id=id, pontos=pts, bitola=float(f.bitola), aco=f.aco, uso=f.uso, fechada=bool(f.fechada),
                   pino=f.pino, papel=papel or ("estribo" if f.uso == "estribo" else "longitudinal"),
                   envolvente=envolvente, marca=f.marca, elemento=elemento)
