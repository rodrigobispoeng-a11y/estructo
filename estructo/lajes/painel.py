"""Painel retangular de laje maciça apoiada em vigas (fatia 1 de lajes, 21/11/2026). Sem Qt; m.

O contorno da laje no modelo passa pelos eixos das vigas (H.1). O painel guarda o retângulo dos eixos, a viga de cada
lado (largura, para a face e o comprimento das barras), os vãos entre eixos e a direção principal:

- lx = menor vão, ly = maior vão, λ = ly/lx;
- armada em uma direção quando λ > λlim (critério `lajes_lambda_uma_direcao`, padrão 2: Carvalho e Figueiredo
  Filho, Cálculo e detalhamento de estruturas usuais de concreto armado, 4ª ed., EdUFSCar, 2014, item 3.4; Pinheiro,
  Fundamentos do concreto e projeto de edifícios, EESC-USP, 2007, cap. 11);
- a direção principal é a do menor vão: as barras principais correm paralelas a ele.

Lados: "y0" (borda de baixo, y = y0), "y1" (de cima), "x0" (esquerda), "x1" (direita). Contorno fora do retângulo
alinhado aos eixos, com furo ou com lado sem viga: `ErroPainel` (fica para as próximas fatias: L.7c).

Continuidade (fatia 3, 22/11/2026): o lado tem continuidade quando outra laje maciça do pavimento tem um lado sobre o
mesmo segmento inteiro (o mesmo eixo de viga, de ponta a ponta). Laje vizinha que cobre só parte do lado fica como
borda, com aviso (D-443).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

TOL = 1e-6
LADOS = ("y0", "y1", "x0", "x1")


class ErroPainel(ValueError):
    """Laje fora do escopo da fatia (não retangular, com furo ou com borda sem viga)."""


class ErroContorno(ErroPainel):
    """O contorno ou o apoio dos lados não cabe no painel retangular: a maciça vai pela recortada (`macica_recortada`, D-2914)."""


@dataclass(frozen=True)
class Apoio:
    lado: str
    viga_id: str
    viga: str            # nome
    b: float             # m, largura da viga
    cobrimento: float    # m, da viga (para a ponta da barra da laje dentro dela)
    # fatia 3 de lajes (22/11/2026): a laje maciça do outro lado da viga, quando ela cobre o lado inteiro (continuidade)
    vizinha_id: str = ""
    vizinha: str = ""
    # FR.3b2 (procedimento França 9074, D-1163): ação local da viga da borda (balancim, gancho, impacto; `Viga.acao_local`)
    acao_local: str = ""
    # D-2919: m, a menor reta além da face do negativo de borda deste lado (a laje segue numa vizinha protendida, que não sai armada)
    alem_minimo: float = 0.0

    @property
    def livre(self) -> bool:
        """L.10n5 (D-504): borda livre da laje lisa nervurada (sem viga; b = 0, a ponta da barra a um cobrimento da
        borda). A junta sem viga da rampa com o patamar (D-2915) não é borda livre: a laje segue na vizinha."""
        return not self.viga_id and not self.vizinha_id


@dataclass(frozen=True)
class Painel:
    laje_id: str
    nome: str
    x0: float
    y0: float
    x1: float
    y1: float
    h: float
    apoios: dict          # lado → Apoio
    lambda_lim: float = 2.0
    # L.7c4 (D-508): furos retangulares alinhados aos eixos, dentro da laje maciça: (x0, y0, x1, y1) m
    furos: tuple = ()
    # TR.2 (D-1392): o trecho de apoio da treliçada recortada usa o lx da laje inteira (o painel do trecho é estreito)
    lx_fixo: float = 0.0

    @property
    def vao_x(self) -> float:
        return self.x1 - self.x0

    @property
    def vao_y(self) -> float:
        return self.y1 - self.y0

    @property
    def lx(self) -> float:
        return self.lx_fixo or min(self.vao_x, self.vao_y)

    @property
    def ly(self) -> float:
        return max(self.vao_x, self.vao_y)

    @property
    def lam(self) -> float:
        return self.ly / self.lx

    @property
    def uma_direcao(self) -> bool:
        return self.lam > self.lambda_lim + 1e-9

    @property
    def direcao_principal(self) -> str:
        """Direção das barras principais: a do menor vão ("x" se o vão em x é o menor)."""
        return "x" if self.vao_x <= self.vao_y + TOL else "y"

    @property
    def direcao_secundaria(self) -> str:
        return "y" if self.direcao_principal == "x" else "x"

    def faces(self, direcao: str) -> tuple[float, float]:
        """Faces internas das vigas nas pontas do vão na `direcao` (m, coordenada nessa direção)."""
        if direcao == "x":
            return self.x0 + self.apoios["x0"].b / 2, self.x1 - self.apoios["x1"].b / 2
        return self.y0 + self.apoios["y0"].b / 2, self.y1 - self.apoios["y1"].b / 2

    def eixos(self, direcao: str) -> tuple[float, float]:
        return (self.x0, self.x1) if direcao == "x" else (self.y0, self.y1)

    def lados_da_direcao(self, direcao: str) -> tuple[str, str]:
        """Os lados onde as barras na `direcao` se apoiam."""
        return ("x0", "x1") if direcao == "x" else ("y0", "y1")


def _sobre(a, b, p, q) -> float:
    """Comprimento do trecho do segmento pq que coincide com o segmento ab (0 se não são colineares)."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    if L < TOL:
        return 0.0
    ux, uy = ux / L, uy / L
    for r in (p, q):
        if abs((r[0] - a[0]) * uy - (r[1] - a[1]) * ux) > 1e-4:
            return 0.0
    t = sorted(((r[0] - a[0]) * ux + (r[1] - a[1]) * uy) for r in (p, q))
    return max(0.0, min(L, t[1]) - max(0.0, t[0]))


def painel(edificio, pavimento, laje, cobrimento_viga, lambda_lim: float = 2.0,
           cobrimento_borda: float | None = None, furos: list | None = None, pilares: list | None = None,
           furo_na_viga: bool = False, juntas=()) -> Painel:
    """O painel da `laje` (já lida na ocorrência, `pavimento_tipo.ler`) com as vigas do `pavimento` nos lados.
    `cobrimento_viga(viga) -> m`. L.10n5 (D-504): com `cobrimento_borda` (laje lisa nervurada), o lado sem viga vira
    borda livre (`Apoio.livre`, b = 0, a barra para a esse cobrimento da borda); sem ele, erro (maciça: L.7c).
    L.7c4 (D-508): `furos` (contornos, m: os furos da laje e as aberturas do pavimento nela) entram no painel quando
    retangulares, alinhados aos eixos e afastados da face das vigas; sem `furos`, o furo da laje continua erro. D-2732: com
    `furo_na_viga` o furo que encosta na face da viga (ou entra na largura dela, até o eixo) também entra, cortado na face.
    TR.4c (D-1440): o lado sobre várias vigas em seguida é apoio (OBRA-9 L202, OBRA-2 L112); com `pilares`
    (polígonos das seções na planta) a folga entre duas vigas dentro de um pilar também conta.
    VI.10e5 (D-2915): `juntas`, ids das lajes que se juntam a esta sem viga (a rampa e o patamar, `rampas.juntas`): o lado
    comum inteiro tem continuidade; o lado comum só em parte é `ErroContorno`, como o lado em parte sobre viga."""
    pts = [tuple(map(float, p)) for p in laje.contorno]
    if len(pts) > 4:      # vértices colineares no contorno (o modelador corta nas vigas que chegam)
        pts = _sem_colineares(pts, TOL_CONTORNO)
    xs, ys = _valores(p[0] for p in pts), _valores(p[1] for p in pts)
    if len(pts) != 4 or len(xs) != 2 or len(ys) != 2:
        raise ErroContorno(f"{laje.nome}: só a laje retangular alinhada aos eixos entra nesta versão")
    if laje.furos and furos is None:
        raise ErroPainel(f"{laje.nome}: laje com furo fica para a solução de bordas e furos (L.7c)")
    x0, x1 = xs
    y0, y1 = ys
    retangulos = tuple(_furo_retangular(laje.nome, f, (x0, y0, x1, y1), furo_na_viga) for f in (furos or ()))
    lados = {"y0": ((x0, y0), (x1, y0)), "y1": ((x0, y1), (x1, y1)), "x0": ((x0, y0), (x0, y1)),
             "x1": ((x1, y0), (x1, y1))}
    apoios = {}
    for lado, (a, b) in lados.items():
        comp = math.dist(a, b)
        melhor = None
        for v in pavimento.vigas:
            cobre = sum(_sobre(a, b, p, q) for p, q in zip(v.pontos, v.pontos[1:]))
            if cobre > (melhor[0] if melhor else 0.0):
                melhor = (cobre, v)
        if melhor is not None and melhor[0] < comp - 1e-3:
            varias = _varias_vigas(pavimento, a, b, pilares)
            if varias is not None:
                # TR.4c (D-1440): duas vigas em seguida no lado (com o pilar entre elas): a de nome é a que mais cobre e a
                # largura é a menor (o vão livre maior), como no trecho de apoio da recortada (D-1392)
                v, b_min = varias
                viz = _vizinha(pavimento, laje, a, b)
                apoios[lado] = Apoio(lado, v.id, v.nome, b_min, float(cobrimento_viga(v)),
                                     viz.id if viz is not None else "", viz.nome if viz is not None else "",
                                     _acao_local(v))
                continue
        if (melhor is None or melhor[0] < comp - 1e-3) and cobrimento_borda is not None:
            # sem viga nenhuma no lado: borda livre; viga cobrindo só um pedaço continua erro
            if melhor is None or melhor[0] <= 1e-3:
                viz = _na_junta(pavimento, laje, a, b, juntas)
                if viz is not None:
                    apoios[lado] = Apoio(lado, "", "", 0.0, float(cobrimento_borda), viz.id, viz.nome)
                    continue
                apoios[lado] = Apoio(lado, "", "", 0.0, float(cobrimento_borda))
                continue
        if melhor is None or melhor[0] < comp - 1e-3:
            raise ErroContorno(f"{laje.nome}: o lado {lado} não está todo sobre uma viga (borda livre fica para a L.7c)")
        v = melhor[1]
        viz = _vizinha(pavimento, laje, a, b)
        apoios[lado] = Apoio(lado, v.id, v.nome, float(v.b), float(cobrimento_viga(v)),
                             viz.id if viz is not None else "", viz.nome if viz is not None else "",
                             _acao_local(v))
    pn = Painel(laje.id, laje.nome, x0, y0, x1, y1, float(laje.espessura), apoios, lambda_lim, retangulos)
    if furo_na_viga:
        retangulos = tuple(_na_face(pn, r) for r in retangulos)
        pn = replace(pn, furos=retangulos)
    for r in retangulos:
        fx0, fx1, fy0, fy1 = *pn.faces("x"), *pn.faces("y")
        if r[2] <= r[0] + TOL or r[3] <= r[1] + TOL:
            raise ErroPainel(f"{laje.nome}: furo todo dentro da largura da viga (D-2732)")
        na_viga = lados_na_viga(pn, r) if furo_na_viga else ()
        folgas = {"x0": r[0] - fx0, "x1": fx1 - r[2], "y0": r[1] - fy0, "y1": fy1 - r[3]}
        perto = [lado for lado, folga in folgas.items() if folga < 0.05 - TOL and lado not in na_viga]
        if perto and furo_na_viga:
            raise ErroPainel(f"{laje.nome}: furo a menos de 5 cm da face da viga ou na borda livre: encoste o furo na viga ou afaste-o "
                             "(D-508, D-2732)")
        if perto:
            raise ErroPainel(f"{laje.nome}: furo encostado na viga ou na borda fica para depois (D-508)")
    return pn


def lados_na_viga(pn: Painel, furo) -> tuple:
    """D-2732: os lados do painel em que o `furo` (x0, y0, x1, y1) encosta na face da viga."""
    (fx0, fx1), (fy0, fy1) = pn.faces("x"), pn.faces("y")
    toca = {"x0": furo[0] <= fx0 + TOL_CONTORNO, "x1": furo[2] >= fx1 - TOL_CONTORNO,
            "y0": furo[1] <= fy0 + TOL_CONTORNO, "y1": furo[3] >= fy1 - TOL_CONTORNO}
    return tuple(lado for lado in LADOS if toca[lado] and not pn.apoios[lado].livre)


def _na_face(pn: Painel, furo) -> tuple:
    """O `furo` com os lados que encostam na viga postos na face dela."""
    (fx0, fx1), (fy0, fy1) = pn.faces("x"), pn.faces("y")
    na_viga = lados_na_viga(pn, furo)
    return tuple(face if lado in na_viga else v for lado, face, v in
                 zip(("x0", "y0", "x1", "y1"), (fx0, fy0, fx1, fy1), furo))


# 08/12/2026 (treliçadas das obras reais): o contorno importado do TQS tem ruído de décimo de milímetro (OBRA-2
# 02-COBERTURA L101: x = 21,1167 e 21,1168 no mesmo lado), e a laje retangular era recusada como «não retangular» (7
# lajes só na OBRA-2). Vértice a até 1 mm da reta das vizinhas é colinear; coordenadas a até 1 mm são a mesma.
TOL_CONTORNO = 1e-3


def retangular(contorno) -> bool:
    """O contorno é um retângulo alinhado aos eixos (com o ruído de até `TOL_CONTORNO` do contorno importado)."""
    pts = [tuple(map(float, p)) for p in contorno]
    if len(pts) > 4:
        pts = _sem_colineares(pts, TOL_CONTORNO)
    xs, ys = _valores(p[0] for p in pts), _valores(p[1] for p in pts)
    return len(pts) == 4 and len(xs) == 2 and len(ys) == 2


def _sem_colineares(pts: list, tol: float) -> list:
    """O contorno sem os vértices a até `tol` (m) da reta entre o anterior e o seguinte (repetindo até estabilizar)."""
    while len(pts) > 3:
        n = len(pts)
        for i, p in enumerate(pts):
            a, b = pts[i - 1], pts[(i + 1) % n]
            L = math.dist(a, b)
            dist = math.dist(a, p) if L < 1e-12 else \
                abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / L
            if dist <= tol:
                pts = pts[:i] + pts[i + 1:]
                break
        else:
            return pts
    return pts


def _valores(vs, tol: float = TOL_CONTORNO) -> list:
    """Os valores distintos de `vs`, juntando os que diferem até `tol` (fica a média do grupo)."""
    grupos: list = []
    for v in sorted(vs):
        if grupos and v - grupos[-1][-1] <= tol:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    return [sum(g) / len(g) for g in grupos]


def _furo_retangular(nome: str, contorno, caixa, no_contorno: bool = False) -> tuple:
    """(x0, y0, x1, y1) do furo retangular alinhado aos eixos dentro da `caixa` da laje (`no_contorno`: pode chegar até ela);
    outro formato: erro."""
    pts = [tuple(map(float, p)) for p in contorno]
    xs, ys = sorted({round(p[0], 6) for p in pts}), sorted({round(p[1], 6) for p in pts})
    if len(xs) != 2 or len(ys) != 2 or len({(round(p[0], 6), round(p[1], 6)) for p in pts}) != 4:
        raise ErroPainel(f"{nome}: só o furo retangular alinhado aos eixos entra nesta versão (D-508)")
    r = (xs[0], ys[0], xs[1], ys[1])
    folga = -TOL_CONTORNO if no_contorno else 0.0
    if r[0] <= caixa[0] + folga or r[2] >= caixa[2] - folga or r[1] <= caixa[1] + folga or r[3] >= caixa[3] - folga:
        raise ErroPainel(f"{nome}: furo fora da laje ou no contorno dela (D-508)")
    return r


def _tipo(laje) -> str:
    """Maciça (sem nervura), Treliçada, Nervurada (fatia 6, D-500: nervurada com nervurada) ou outro tipo (sem
    continuidade com nenhuma)."""
    if laje.tipo in ("Treliçada", "Nervurada"):
        return laje.tipo
    if laje.tipo == "Maciça" and getattr(laje, "nervura", None) is None:
        return "Maciça"
    return ""


def _varias_vigas(pavimento, a, b, pilares=None, tol: float = 1e-3):
    """TR.4c (D-1440): (viga que mais cobre, menor largura) quando as vigas do `pavimento` com o eixo sobre o segmento
    ab, somadas às seções dos `pilares` (polígonos) que o segmento atravessa, cobrem o segmento inteiro (folga de até
    `tol`); None se sobra um trecho sem viga nem pilar (borda livre de verdade)."""
    L = math.dist(a, b)
    if L < TOL:
        return None
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    trechos, vigas = [], []
    for v in pavimento.vigas:
        cobre = 0.0
        for p, q in zip(v.pontos, v.pontos[1:]):
            c = _sobre(a, b, p, q)
            if c > TOL:
                t = sorted(((r[0] - a[0]) * ux + (r[1] - a[1]) * uy) for r in (p, q))
                trechos.append((max(0.0, t[0]), min(L, t[1])))
                cobre += c
        if cobre > TOL:
            vigas.append((cobre, v))
    if len(vigas) < 1:
        return None
    for poli in pilares or ():
        # o trecho do segmento dentro da seção (a reta do lado cruza o polígono: projeção das arestas que ela corta)
        n = (-uy, ux)
        ds = [((r[0] - a[0]) * n[0] + (r[1] - a[1]) * n[1], (r[0] - a[0]) * ux + (r[1] - a[1]) * uy) for r in poli]
        ts = []
        for (d0, t0), (d1, t1) in zip(ds, ds[1:] + ds[:1]):
            if abs(d0) <= tol:
                ts.append(t0)
            if (d0 < -tol < tol < d1) or (d1 < -tol < tol < d0):
                ts.append(t0 + (t1 - t0) * d0 / (d0 - d1))
        if len(ts) >= 2 and max(ts) > tol and min(ts) < L - tol:       # pilar na reta, mas fora do lado: não conta
            trechos.append((max(0.0, min(ts)), min(L, max(ts))))
    fim = 0.0
    for t0, t1 in sorted(trechos):
        if t0 > fim + tol:
            return None
        fim = max(fim, t1)
    if fim < L - tol:
        return None
    vigas.sort(key=lambda cv: (-cv[0], cv[1].nome))
    return vigas[0][1], min(float(v.b) for _c, v in vigas)


def _vizinha(pavimento, laje, a, b):
    """A laje do mesmo tipo (maciça sem nervura com maciça; fatia 5, 22/11/2026: treliçada com treliçada) do
    pavimento, outra que não `laje`, com lados cobrindo o segmento ab inteiro. Maciça ao lado de treliçada fica como
    borda nas duas (D-448)."""
    comp = math.dist(a, b)
    tipo = _tipo(laje)
    for o in pavimento.lajes:
        if o.id == laje.id or not tipo or _tipo(o) != tipo:
            continue
        if tipo == "Treliçada" and not retangular(o.contorno):
            continue          # TR.2 (D-1392): a treliçada recortada fica com negativo de borda dos dois lados
        c = [tuple(map(float, p)) for p in o.contorno]
        if sum(_sobre(a, b, p, q) for p, q in zip(c, c[1:] + c[:1])) >= comp - 1e-3:
            return o
    return None


def _na_junta(pavimento, laje, a, b, juntas):
    """D-2915: a laje de `juntas` que cobre o segmento ab inteiro; None sem nenhuma nele. Só em parte: `ErroContorno`."""
    L = math.dist(a, b)
    for o in pavimento.lajes:
        if o.id not in juntas or _tipo(o) != "Maciça":
            continue
        c = [tuple(map(float, p)) for p in o.contorno]
        comum = sum(_sobre(a, b, p, q) for p, q in zip(c, c[1:] + c[:1]))
        if comum >= L - 1e-3:
            return o
        if comum > 0.05:
            raise ErroContorno(f"{laje.nome}: o lado se junta à laje {o.nome} só em parte")
    return None


def oposto(lado: str) -> str:
    """O lado da laje vizinha sobre o mesmo eixo: x1 ↔ x0, y1 ↔ y0."""
    return lado[0] + ("0" if lado[1] == "1" else "1")


def _acao_local(viga) -> str:
    """FR.3b2 (D-1163): a ação local da viga da borda («» sem ação)."""
    a = getattr(viga, "acao_local", "Nenhuma") or "Nenhuma"
    return "" if a == "Nenhuma" else a
