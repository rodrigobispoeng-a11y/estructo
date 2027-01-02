"""MET.22b4: a chapa de nó de uma barra solicitada só por força normal, com as resistências da NBR 8800:2024. Sem Qt.

A norma pede as chapas de ligação pela 6.5 e deixa o comprimento de flambagem para os métodos aceitos pela comunidade técnica. Aqui (D-3404): a força
se espalha a 30° ao longo da ligação e chega à chapa na seção de Whitmore; na compressão, a faixa dessa largura flamba como barra, no comprimento
dela até a solda (Thornton). As soldas nos perfis, pelo método elástico do grupo. Entradas em mm e MPa, forças em kN; tração positiva."""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo, fator_chi
from estructo.aco.materiais import E, GAMA_A1, GAMA_A2, Aco
from estructo.geometria.ligacoes_metalicas import RASGO

ESPALHA = math.tan(math.radians(30.0))
QUASE_NA_RETA = 0.5          # seno do ângulo entre duas bordas presas, 30°: abaixo dele não fazem canto
K_CANTO, K_UMA_BORDA = 1.0, 1.2          # a favor da segurança: a chapa presa em duas bordas e a presa numa só, que pode sair do plano
ALEM_DO_FURO = 2.0                       # mm, 5.2.4.1
SO_TRACAO = ("Tração na chapa de nó", "Rasgamento da chapa junto do tubo", "Rasgamento da chapa junto das cantoneiras", "Cantoneiras, na seção da solda", "Seção rasgada do tubo", "Rasgamento da aba",
              "Seção líquida da barra", "Chapa de ponta, no furo e no rasgo", "Rasgamento da chapa de ponta", "Solda da barra na chapa de ponta, um dos quatro cordões",
              "Chapa de ponta junto da solda da barra")
ELETRODO = lg.ELETRODOS["E70"]
PASSO_DO_PE = 5.0                        # mm
FORCA_MINIMA = 45.0                      # kN, NBR 8800, 6.1.5.2


@dataclass(frozen=True)
class Tubo:
    """A ponta rasgada e soldada na chapa com quatro cordões."""
    area: float                          # mm²
    parede: float
    ec: float                            # 5.2.5 e): do plano da chapa ao centro geométrico da meia seção
    perna: float
    aco: Aco


@dataclass(frozen=True)
class Cantoneiras:
    """MET.37g: a ponta das cantoneiras de treliça soldadas na chapa com dois cordões longitudinais cada uma: as duas, de costas com a chapa no meio, ou uma só."""
    area: float                          # mm², das que estão nesta chapa
    t: float                             # da aba
    ec: float                            # 5.2.5 c): da face presa ao centro geométrico de cada uma
    perna: float
    cordoes: int                         # 4 nas duas de costas, 2 numa só
    aco: Aco


@dataclass(frozen=True)
class Parafusada:
    """Uma linha de parafusos na aba da barra."""
    aba: float                           # mm, espessura
    lateral: float                       # do centro do furo à borda mais próxima da aba
    ponta: float                         # do último furo ao fim da barra ou da chapa, na direção da força
    passo: float
    d: float
    furo: float
    classe: lg.ClasseParafuso
    aco: Aco
    area: float                          # mm², da barra
    ligada: float                        # mm², da aba presa: Ac de 5.2.5
    ec: float                            # do centro geométrico da barra à face presa


@dataclass(frozen=True)
class Redonda:
    """A chapa de ponta da barra redonda (D-4303): parafusada na chapa de nó e, do outro lado, com a barra soldada num rasgo, em quatro cordões."""
    largura: float                       # mm, da chapa de ponta
    t: float
    rasgo: float                         # a largura dele
    cordao: float                        # o comprimento de cada um dos quatro
    garganta: float
    aco: Aco                             # da chapa de ponta
    barra: float                         # kN, o que a barra e a rosca resistem: a ligação não precisa de mais


@dataclass(frozen=True)
class Olhal:
    """A chapa de olhal do cabo de aço (MET.39c, D-4305): parafusada na chapa de nó e, do outro lado, com o pino do terminal."""
    nariz: float                         # mm, a largura no pino
    t: float
    ponta: float                         # do centro do pino ao fim dela
    pino: float
    furo: float
    aco: Aco
    barra: float                         # kN, o que o cabo resiste


@dataclass(frozen=True)
class Chapa:
    contorno: tuple                      # [(x, y)] mm
    t: float
    aco: Aco
    apoios: tuple                        # [((x, y), (x, y))], os trechos do contorno soldados nos perfis
    perna: float                         # a menor das soldas nos apoios, nos dois lados da chapa


@dataclass(frozen=True)
class Ponta:
    """Como a barra se prende na chapa. `inicio`: no eixo da ligação, onde ela começa do lado do nó; `direcao`: daí para dentro da barra."""
    inicio: tuple
    direcao: tuple
    comprimento: float                   # do começo ao fim dos cordões, ou do primeiro ao último furo
    largura: float                       # entre os cordões; 0 na linha de parafusos
    furos: int = 0
    tubo: Tubo | None = None
    parafusada: Parafusada | None = None
    redonda: Redonda | Olhal | None = None
    cantoneiras: Cantoneiras | None = None


def _corte(c: Chapa, p: Ponta) -> tuple[float, float]:
    """mm, de um lado e do outro do eixo: a largura de Whitmore que cabe na chapa."""
    from shapely.geometry import LineString, Point, Polygon
    o, d = np.array(p.inicio, float), np.array(p.direcao, float)
    w = np.array([-d[1], d[0]])
    meia = p.largura / 2 + p.comprimento * ESPALHA
    # a borda da chapa pode passar no começo da ligação: 0,01 mm para dentro
    linha = LineString([o + 0.01 * d - meia * w, o + 0.01 * d + meia * w]).intersection(Polygon(c.contorno))
    partes = [g for g in getattr(linha, "geoms", [linha]) if not g.is_empty and g.length > 0 and g.distance(Point(o)) < 0.1]
    if not partes:
        return 0.0, 0.0
    ys = [float((np.array(q) - o) @ w) for q in partes[0].coords]
    return max(0.0, -min(ys)), max(0.0, max(ys))


def _ate_a_solda(c: Chapa, p: Ponta, y: float) -> float:
    """mm, da seção de Whitmore até o perfil, para o lado do nó, a `y` do eixo. Se a reta sai antes por uma borda livre, a distância até a solda mais
    próxima."""
    from shapely.geometry import LineString, Point
    d = np.array(p.direcao, float)
    o = np.array(p.inicio, float) + y * np.array([-d[1], d[0]])
    reta = LineString([o, o - 1e5 * d])
    ts = []
    for a, b in c.apoios:
        q = reta.intersection(LineString([a, b]))
        ts += [Point(o).distance(q)] if not q.is_empty else []
    return min(ts) if ts else min(Point(o).distance(LineString(s)) for s in c.apoios)


def flambagem(c: Chapa, p: Ponta, n: float) -> lg.Conferencia:
    """6.5.4: a faixa de Whitmore como barra; o comprimento é o do eixo ou a média dos três (eixo e bordas da seção), o maior."""
    a, b = _corte(c, p)
    meio, *lados = (_ate_a_solda(c, p, y) for y in (0.0, -a, b))
    comprimento = max(meio, (meio + sum(lados)) / 3)
    k = K_CANTO if _em_canto(c) else K_UMA_BORDA
    r = c.t / math.sqrt(12)
    esbeltez = k * comprimento / r
    lambda0 = esbeltez / math.pi * math.sqrt(c.aco.fy / E)
    chi = 1.0 if esbeltez <= 25 else fator_chi(lambda0)
    rd = chi * (a + b) * c.t * c.aco.fy / GAMA_A1 / 1e3
    return lg.Conferencia("Flambagem da chapa de nó", "6.5.4", n, rd, passos=(
        Passo("Largura de Whitmore", a + b, "mm"), Passo("L", comprimento, "mm"), Passo("K", k), Passo("KL/r", esbeltez, "", "6.5.4"),
        Passo("λ0", lambda0, "", "5.3.3.2"), Passo("χ", chi, "", "5.3.3.1"), Passo("t", c.t, "mm"), Passo("fy", c.aco.fy, "MPa")))


def _em_canto(c: Chapa) -> bool:
    """Se duas das bordas presas fazem canto. As das metades de um banzo que quebra pouco no nó valem por uma só (D-4460)."""
    ds = list(_direcoes(c))
    return any(abs(a[0] * b[1] - a[1] * b[0]) > QUASE_NA_RETA for a, b in itertools.combinations(ds, 2))


def _direcoes(c: Chapa) -> set:
    saida = set()
    for a, b in c.apoios:
        d = np.subtract(b, a) / math.dist(a, b)
        d = d if (d[0], d[1]) > (0, 0) and d[0] > 1e-6 or abs(d[0]) <= 1e-6 and d[1] > 0 else -d
        saida.add(tuple(np.round(d, 2) + 0.0))
    return saida


def tracao(c: Chapa, p: Ponta, n: float) -> lg.Conferencia:
    """6.5.3 na seção de Whitmore."""
    a, b = _corte(c, p)
    fura = p.parafusada.furo + ALEM_DO_FURO if p.parafusada else 0.0
    liquida = max(0.0, a + b - fura) * c.t
    bruta = (a + b) * c.t
    if p.parafusada:
        liquida = min(liquida, 0.85 * bruta)
    rd = min(bruta * c.aco.fy / GAMA_A1, liquida * c.aco.fu / GAMA_A2) / 1e3
    return lg.Conferencia("Tração na chapa de nó", "6.5.3", n, rd, passos=(
        Passo("Largura de Whitmore", a + b, "mm"), Passo("Ag", bruta, "mm²"), Passo("Ae", liquida, "mm²"), Passo("fy", c.aco.fy, "MPa"),
        Passo("fu", c.aco.fu, "MPa")))


def cisalhamento(nome: str, n: float, bruta: float, liquida: float, a: Aco) -> lg.Conferencia:
    """6.5.5; áreas em mm²."""
    rd = min(0.6 * a.fy * bruta / GAMA_A1, 0.6 * a.fu * liquida / GAMA_A2) / 1e3
    return lg.Conferencia(nome, "6.5.5", n, rd, passos=(Passo("Agv", bruta, "mm²"), Passo("Anv", liquida, "mm²"), Passo("fy", a.fy, "MPa"),
                                                        Passo("fu", a.fu, "MPa")))


def da_barra(c: Chapa, p: Ponta, traciona: float, comprime: float) -> list[lg.Conferencia]:
    """A ligação da barra na chapa e a chapa junto dela. `traciona` e `comprime`: as maiores forças de cada sinal, em módulo."""
    maior = max(traciona, comprime)
    saida = [tracao(c, p, traciona), flambagem(c, p, comprime)]
    if p.tubo:
        q, cordoes = p.tubo, 4 * p.comprimento
        solda = lg.filete(maior, cordoes, 0.7071 * q.perna, 0.0, ELETRODO)
        ct = (1 + (q.ec / p.comprimento) ** 3.2) ** -10
        liquida = q.area - 2 * q.parede * (c.t + RASGO)
        saida += [_com_nome(solda, "Solda do tubo na chapa"),
                  cisalhamento("Parede do tubo junto da solda", maior, cordoes * q.parede, cordoes * q.parede, q.aco),
                  _com_nome(lg.rasgamento_em_bloco(traciona, 2 * p.comprimento * c.t, 2 * p.comprimento * c.t, p.largura * c.t, c.aco.fy, c.aco.fu),
                            "Rasgamento da chapa junto do tubo"),
                  lg.Conferencia("Seção rasgada do tubo", "5.2.5", traciona, ct * liquida * q.aco.fu / GAMA_A2 / 1e3, passos=(
                      Passo("An", liquida, "mm²"), Passo("ec", q.ec, "mm"), Passo("ℓc", p.comprimento, "mm"), Passo("Ct", ct, "", "5.2.5"),
                      Passo("fu", q.aco.fu, "MPa")))]
    if p.cantoneiras:
        saida += _das_cantoneiras(c, p, traciona, maior)
    if p.parafusada:
        q = p.parafusada
        fura, cada = q.furo + ALEM_DO_FURO, maior / p.furos
        livre = min(q.ponta - q.furo / 2, q.passo - q.furo) if p.furos > 1 else q.ponta - q.furo / 2
        corre = q.ponta + p.comprimento
        fino = min(((c.t, c.aco), (q.aba, q.aco)), key=lambda x: x[0] * x[1].fu)
        if p.redonda:
            return [*saida, lg.corte(cada, q.d, q.classe), lg.contato(cada, livre, q.d, fino[0], fino[1].fu),
                    _com_nome(lg.rasgamento_em_bloco(traciona, corre * q.aba, (corre - (p.furos - 0.5) * fura) * q.aba, max(0.0, q.lateral - fura / 2) * q.aba,
                                                     q.aco.fy, q.aco.fu), "Rasgamento da chapa de ponta"), *(_do_olhal(p.redonda, traciona) if isinstance(p.redonda, Olhal) else _da_redonda(p.redonda, fura, traciona))]
        saida += [lg.corte(cada, q.d, q.classe), lg.contato(cada, livre, q.d, fino[0], fino[1].fu),
                  _com_nome(lg.rasgamento_em_bloco(traciona, corre * q.aba, (corre - (p.furos - 0.5) * fura) * q.aba, max(0.0, q.lateral - fura / 2) * q.aba,
                                                   q.aco.fy, q.aco.fu), "Rasgamento da aba"),
                  _secao_furada(q, p.comprimento, traciona)]
    return saida


def filete_longo(comprimento: float, perna: float) -> float:
    """6.2.2.2 d): a parte do filete longitudinal que conta, pelo comprimento sobre a perna."""
    return 1.0 if (k := comprimento / perna) <= 100 else 1.2 - 0.002 * k if k <= 300 else 180.0 / k


def _das_cantoneiras(c: Chapa, p: Ponta, traciona: float, maior: float) -> list[lg.Conferencia]:
    """MET.37g: com a força estática, a distância do eixo da cantoneira ao centro dos cordões dela não conta (6.1.8.2), e os cordões são iguais."""
    q, beta = p.cantoneiras, filete_longo(p.comprimento, p.cantoneiras.perna)
    cordoes, perna = q.cordoes * p.comprimento, 0.7071 * q.perna
    solda = lg.filete(maior, beta * cordoes, perna, 0.0, ELETRODO)
    ct = max(1 - q.ec / p.comprimento, p.largura * q.t / (q.area / (q.cordoes / 2)))       # não precisa ser menor que a parte da área que está presa
    saida = [_com_nome(replace(solda, passos=(Passo("Perna", q.perna, "mm"), *((Passo("β", beta, "", "6.2.2.2"),) if beta < 1 else ()), *solda.passos)), "Solda das cantoneiras na chapa"),
             cisalhamento("Aba das cantoneiras junto da solda", maior, cordoes * q.t, cordoes * q.t, q.aco),
             _com_nome(lg.rasgamento_em_bloco(traciona, 2 * p.comprimento * c.t, 2 * p.comprimento * c.t, p.largura * c.t, c.aco.fy, c.aco.fu),
                       "Rasgamento da chapa junto das cantoneiras"),
             lg.Conferencia("Cantoneiras, na seção da solda", "5.2.5", traciona, ct * q.area * q.aco.fu / GAMA_A2 / 1e3, passos=(
                 Passo("An", q.area, "mm²"), Passo("ec", q.ec, "mm"), Passo("ℓc", p.comprimento, "mm"), Passo("Ct", ct, "", "5.2.5"), Passo("fu", q.aco.fu, "MPa")))]
    # as medidas dos filetes só aparecem quando não servem: não medem a folga da ligação
    medidas = (lg.Conferencia("Comprimento mínimo do filete", "6.2.6.2.3", p.comprimento, max(4 * q.perna, 40.0), "mm", False), lg.conferir_perna(q.perna, min(c.t, q.t)),
               lg.perna_maxima(q.perna, q.t))
    return [*saida, *(x for x in medidas if x.aproveitamento > 1.0 + 1e-9)]


def _da_redonda(q: Redonda, furo: float, n: float) -> list[lg.Conferencia]:
    """A chapa de ponta à tração (6.5.3), na seção bruta e na do furo ou do rasgo, a menor, e a barra soldada nela. Quatro cordões iguais e simétricos: cada um leva
    um quarto da força (D-3356), e a chapa, em duas linhas de corte ao longo do rasgo."""
    bruta = q.largura * q.t
    liquida = min((q.largura - max(furo, q.rasgo)) * q.t, 0.85 * bruta)
    chapa = lg.Conferencia("Chapa de ponta, no furo e no rasgo", "6.5.3", n, min(bruta * q.aco.fy / GAMA_A1, liquida * q.aco.fu / GAMA_A2) / 1e3, passos=(
        Passo("Ag", bruta, "mm²"), Passo("Ae", liquida, "mm²"), Passo("fy", q.aco.fy, "MPa"), Passo("fu", q.aco.fu, "MPa")))
    solda = lg.filete(n / 4, q.cordao, q.garganta, 0.0, ELETRODO)
    corte = 2 * q.cordao * q.t
    return [chapa, _com_nome(solda, "Solda da barra na chapa de ponta, um dos quatro cordões"),
            cisalhamento("Chapa de ponta junto da solda da barra", n, corte, corte, q.aco)]


def _do_olhal(q: Olhal, n: float) -> list[lg.Conferencia]:
    """5.2.6: a chapa ligada por pino. A largura efetiva fica no que as duas bordas têm: a do lado do furo e a da ponta, dividida por 1,33."""
    a = q.ponta - q.furo / 2
    bef = min(2 * q.t + 16.0, (q.nariz - q.furo) / 2, a / 1.33)
    asf, bruta = 2 * q.t * (a + q.pino / 2), q.nariz * q.t
    comuns = (Passo("t", q.t, "mm"), Passo("dp", q.pino, "mm"), Passo("fy", q.aco.fy, "MPa"), Passo("fu", q.aco.fu, "MPa"))
    return [lg.Conferencia(nome, item, n, rd / 1e3, passos=(*passos, *comuns)) for nome, item, rd, passos in (
        ("Chapa de olhal, escoamento", "5.2.6", bruta * q.aco.fy / GAMA_A1, (Passo("Ag", bruta, "mm²"),)),
        ("Chapa de olhal, ruptura no pino", "5.2.6", 2 * q.t * bef * q.aco.fu / GAMA_A2, (Passo("bef", bef, "mm"), Passo("a", a, "mm"))),
        ("Chapa de olhal, rasgamento na ponta", "5.2.6", 0.60 * asf * q.aco.fu / GAMA_A2, (Passo("Asf", asf, "mm²"), Passo("a", a, "mm"))),
        ("Chapa de olhal, pressão do pino", "6.6.2", 1.8 * q.pino * q.t * q.aco.fy / GAMA_A2, ()))]


def _secao_furada(q: Parafusada, comprimento: float, n: float) -> lg.Conferencia:
    """5.2.2 b) e 5.2.5 c): um furo na aba presa; Ct não precisa ser menor que a parte da área que está presa."""
    ct = max(1 - q.ec / comprimento if comprimento > 0 else 0.0, q.ligada / q.area)
    liquida = q.area - (q.furo + ALEM_DO_FURO) * q.aba
    return lg.Conferencia("Seção líquida da barra", "5.2.5", n, ct * liquida * q.aco.fu / GAMA_A2 / 1e3, passos=(
        Passo("An", liquida, "mm²"), Passo("ec", q.ec, "mm"), Passo("ℓc", comprimento, "mm"), Passo("Ct", ct, "", "5.2.5"), Passo("fu", q.aco.fu, "MPa")))


def _com_nome(x: lg.Conferencia, nome: str) -> lg.Conferencia:
    return replace(x, titulo=nome)


def nos_apoios(c: Chapa, forcas, pontos) -> list[tuple[lg.Conferencia, int]]:
    """A solda e a chapa junto dela, cada uma com a combinação que governa. `forcas`: combinação × barra × (x, y) kN, da barra na chapa; `pontos`: um da linha de ação de
    cada barra. O fluxo de força na solda é o da resultante mais o do momento dela no centro do grupo."""
    a, b = (np.array([s[k] for s in c.apoios], float) for k in (0, 1))
    comp = np.linalg.norm(b - a, axis=1)
    meio = (a + b) / 2
    total = comp.sum()
    g = (comp[:, None] * meio).sum(0) / total
    j = float((comp ** 3 / 12 + comp * ((meio - g) ** 2).sum(1)).sum())
    f = np.asarray(forcas, float) * 1e3                      # N
    r = np.asarray(pontos, float) - g
    soma, m = f.sum(1), (r[None, :, 0] * f[..., 1] - r[None, :, 1] * f[..., 0]).sum(1)
    q = np.concatenate([a, b]) - g                           # as pontas de cada trecho
    fluxo = soma[:, None, :] / total + (m[:, None] / j)[..., None] * np.stack([-q[:, 1], q[:, 0]], 1)[None]          # N/mm
    d = np.concatenate([(b - a) / comp[:, None]] * 2)
    corre = np.abs((fluxo * d[None]).sum(-1))
    puxa = np.abs(fluxo[..., 0] * -d[None, :, 1] + fluxo[..., 1] * d[None, :, 0])
    resulta = np.hypot(corre, puxa)
    k = int(resulta.max(1).argmax())
    solda = lg.Conferencia("Solda da chapa nos perfis", "6.2.5", float(resulta.max()) / 1e3, 2 * 0.7071 * c.perna * 0.6 * ELETRODO / lg.GAMA_W2 / 1e3, "kN/mm", passos=(
        Passo("Comprimento soldado", total, "mm"), Passo("Perna", c.perna, "mm"), Passo("fw", ELETRODO, "MPa"), Passo("γw2", lg.GAMA_W2)))
    limites = min(c.aco.fy / GAMA_A1, c.aco.fu / GAMA_A2) * c.t
    uso = np.maximum(puxa / limites, corre / (0.6 * limites))
    onde = np.unravel_index(int(uso.argmax()), uso.shape)
    normal = puxa[onde] / limites >= corre[onde] / (0.6 * limites)
    sd, rd = (puxa[onde], limites) if normal else (corre[onde], 0.6 * limites)
    chapa = lg.Conferencia("Chapa junto da solda nos perfis", "6.5.3" if normal else "6.5.5", float(sd) / 1e3, rd / 1e3, "kN/mm", passos=(
        Passo("t", c.t, "mm"), Passo("fy", c.aco.fy, "MPa"), Passo("fu", c.aco.fu, "MPa")))
    return [(solda, k), (chapa, int(onde[0]))]


def no_recorte(c: Chapa, forcas, pontos) -> tuple[lg.Conferencia, int] | None:
    """A seção da chapa que sai do canto de um recorte (o que passa por cima do chumbador, D-3559), com a normal, o cortante e o momento das barras no meio dela, e a
    combinação que governa; None na chapa sem recorte. Vale a pior de todas as direções que separam as barras da solda. Tensões elásticas, com os limites da 5.5.2.3.
    `forcas` e `pontos`: como em `nos_apoios`."""
    from shapely.geometry import LineString, Point, Polygon
    cs = np.array(c.contorno, float)
    if not Polygon(cs).exterior.is_ccw:
        cs = cs[::-1]
    antes, depois = cs - np.roll(cs, 1, 0), np.roll(cs, -1, 0) - cs
    reentra = antes[:, 0] * depois[:, 1] - antes[:, 1] * depois[:, 0] < -1.0
    f, r = np.asarray(forcas, float) * 1e3, np.asarray(pontos, float)
    casco, pior = Polygon(cs), None
    for o, vem, vai in zip(cs[reentra], antes[reentra], depois[reentra]):
        de = math.degrees(math.atan2(vai[1], vai[0]))        # do lado de dentro da chapa, sem as duas bordas do canto
        abre = (math.degrees(math.atan2(-vem[1], -vem[0])) - de) % 360.0
        for ang in np.radians(np.arange(5.0 * math.floor(de / 5.0) + 5.0, de + abre, 5.0)):
            s = np.array([math.cos(ang), math.sin(ang)])
            if min(ang - math.radians(de), math.radians(de + abre) - ang) < math.radians(1.0):
                continue
            corte = casco.intersection(LineString([o, o + 1e4 * s]))
            partes = [g for g in getattr(corte, "geoms", [corte]) if g.length > 1.0 and g.distance(Point(o)) < 1e-6]
            if not partes:
                continue
            h, n = partes[0].length, np.array([-s[1], s[0]])
            meio = o + h / 2 * s
            presos = [float((np.array(q) - o) @ n) for apoio in c.apoios for q in apoio]
            if min(presos) < -1e-6 < 1e-6 < max(presos):
                continue                                     # a solda fica dos dois lados: a força não passa toda por aqui
            soma = f.sum(1)
            m = ((r[None, :, 0] - meio[0]) * f[..., 1] - (r[None, :, 1] - meio[1]) * f[..., 0]).sum(1)
            sigma, tau = np.abs(soma @ n) / (h * c.t) + 6 * np.abs(m) / (c.t * h * h), np.abs(soma @ s) / (h * c.t)
            uso = np.maximum(sigma, tau / 0.6)
            k = int(uso.argmax())
            if pior is None or uso[k] > pior[0]:
                pior = float(uso[k]), k, h, float(sigma[k]), float(tau[k]), abs(float(soma[k] @ n)) / 1e3, abs(float(m[k])) / 1e6
    if pior is None:
        return None
    _uso, k, h, sigma, tau, n, m = pior
    normal, rd = sigma >= tau / 0.6, c.aco.fy / GAMA_A1
    return lg.Conferencia("Chapa no recorte do chumbador", "5.5.2.3", sigma if normal else tau, rd if normal else 0.6 * rd, "MPa", passos=(
        Passo("Altura da chapa no recorte", h, "mm"), Passo("t", c.t, "mm"), Passo("Normal", n, "kN"), Passo("Momento", m, "kN·m"), Passo("σ", sigma, "MPa"),
        Passo("τ", tau, "MPa"), Passo("fy", c.aco.fy, "MPa"))), k


def uso_da_minima(c: Chapa, pontas, eixos) -> float:
    """O maior aproveitamento da solda e do recorte com a força mínima da 6.1.5.2, ou com a que a ligação das barras na chapa aguenta, a menor, em todos os sentidos das barras."""
    forca = np.minimum([resistencia_da_barra(c, p) for p in pontas], FORCA_MINIMA)
    sinais = np.array([(1.0, *q) for q in itertools.product((1.0, -1.0), repeat=len(pontas) - 1)])
    f = sinais[:, :, None] * (forca[:, None] * np.array([p.direcao for p in pontas], float))[None]
    return max(x.aproveitamento for x, _k in filter(None, (*nos_apoios(c, f, eixos), no_recorte(c, f, eixos))))


def resistencia_da_barra(c: Chapa, p: Ponta) -> float:
    """kN: o que a ligação da barra na chapa, e a chapa junto dela, aguentam no sentido mais fraco."""
    if p.redonda:                                            # só puxa, e não mais do que ela mesma aguenta
        return min(p.redonda.barra, 1.0 / max(x.aproveitamento for x in da_barra(c, p, 1.0, 0.0)))
    return 1.0 / max(x.aproveitamento for x in da_barra(c, p, 1.0, 1.0))


def pe_maior(c: Chapa, pontas, eixos, livre) -> tuple | None:
    """MET.22b6: na chapa soldada numa borda só, o pé [a, b] que falta para a solda não ser a parte fraca (D-3406); None se o de agora basta. `eixos`: um ponto
    do eixo de cada barra; `livre`: mm que o pé pode crescer além de a e além de b.

    Primeiro cresce para o lado em que o eixo passa e, com o eixo já no meio, para os dois, até a solda aguentar o mesmo que as barras. Se não houver
    lugar do lado do eixo, cresce para o outro só até aguentar a força mínima da 6.1.5.2, porque ali a excentricidade cresce junto."""
    a, b = (np.array(q, float) for q in c.apoios[0])
    comp = float(np.linalg.norm(b - a))
    u = (b - a) / comp
    n = np.array([-u[1], u[0]])
    ds = np.array([p.direcao for p in pontas], float)
    cruzam = [float((np.array(e, float) - (np.array(e, float) - a) @ n / (d @ n) * d - a) @ u) for e, d in zip(eixos, ds)]
    menor, maior, meio = -livre[0], comp + livre[1], PASSO_DO_PE / 2 + 1e-6
    aguenta = np.array([resistencia_da_barra(c, p) for p in pontas])
    # cada barra puxa ou empurra: todos os sinais, a menos do conjunto trocado
    sinais = np.array([(1.0, *q) for q in itertools.product((1.0, -1.0), repeat=len(pontas) - 1)])

    def uso(e, forca) -> float:
        d = replace(c, apoios=((tuple(a + e[0] * u), tuple(a + e[1] * u)),))
        return max(x.aproveitamento for x, _k in nos_apoios(d, sinais[:, :, None] * (forca[:, None] * ds)[None], eixos))

    def crescer(e, forca, para_o_eixo: bool) -> tuple:
        while uso(e, forca) > 1.0:
            tentar = []
            if e[0] > menor and (not para_o_eixo or (e[0] + e[1]) / 2 > min(cruzam) - meio):
                tentar.append((max(menor, e[0] - PASSO_DO_PE), e[1]))
            if e[1] < maior and (not para_o_eixo or (e[0] + e[1]) / 2 < max(cruzam) + meio):
                tentar.append((e[0], min(maior, e[1] + PASSO_DO_PE)))
            if not tentar:
                break
            e = min(tentar, key=lambda q: uso(q, forca))
        return e
    e = crescer((0.0, comp), aguenta, True)
    e = crescer(e, np.minimum(aguenta, FORCA_MINIMA), False)
    return None if e == (0.0, comp) else (tuple(a + e[0] * u), tuple(a + e[1] * u))
