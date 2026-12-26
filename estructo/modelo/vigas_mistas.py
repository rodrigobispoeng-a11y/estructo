"""As vigas e barras com pinos sob a laje de steel deck (AS.9g, D-3679): a laje de cada lado, onde ficam os pinos e a carga da concretagem. Sem Qt.

Tudo sai do modelo de agora, como as cargas de `cargas_steel_deck`: a macro da área guarda só o pino e o espaçamento. A conta é a de `aco.viga_mista`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

CABECAS = {0.0127: (0.0254, 0.0071), 0.0159: (0.0317, 0.0079), 0.01905: (0.0317, 0.0095)}        # m: diâmetro e altura da cabeça (AWS D1.1, tipo B)
ACO = 7850.0                 # kg/m³
NO_APOIO = 0.05              # m: a nervura a menos disto da ponta da viga não recebe pino
NA_LAJE = 0.15               # m: o contorno da laje pode parar na face da viga
SEM_LAJE = 0.30              # m: o que pode faltar de laje em cada ponta do vão (a folga da borda e a largura do pilar)
BORDA = 6                    # diâmetros do pino até a borda da laje (L.1.3.7)
LACO = 0.30                  # m: com a borda mais perto do que isto, armadura em laço
OBRA = 1.0                   # kN/m², a sobrecarga da concretagem (N.4.1.3)


@dataclass(frozen=True)
class Trecho:
    """Um trecho reto de viga ou barra sob uma área com pinos; abscissas em m no eixo da peça."""
    macro_id: str
    macro: str
    face: int
    pavimento_id: str
    apoio: fc.Apoio
    x0: float
    x1: float
    lados: tuple[float, float]                # m de laje até o meio do vão vizinho ou até a borda
    largura: float                            # m de laje cuja carga ela recebe
    chapa: float                              # kN/m
    concreto: float
    altura: float                             # da laje
    produto: str
    fck: float
    d: float
    hcs: float
    linha: int
    passo: float
    linhas: tuple[float, ...]                 # onde há pinos
    bordas: tuple[bool, bool] = (False, False)              # a laje da área acaba deste lado
    vaos: tuple[bool, bool] = (False, False)                # AS.9s: ou acaba num vão, que nenhuma área ao lado cobre
    mista: bool = True                        # falso: a área vizinha sem pinos, que só pesa na concretagem

    @property
    def quantos(self) -> int:
        return len(self.linhas) * self.linha

    @property
    def pino(self) -> str:
        return descrever_pino(self.d, self.hcs)

    def pontos(self, face) -> list[tuple[float, float]]:
        """(t, s) de cada pino na face da área."""
        a = self.apoio
        return [(a.t0 + a.sentido * (x - a.x0), a.s + dx) for x in self.linhas for dx in na_linha(self.d, self.linha)]

    @property
    def igual(self) -> tuple:
        return self.altura, self.produto, self.d, self.hcs, self.linha, round(self.passo, 6)


@dataclass(frozen=True)
class DoVao:
    """O que `aco.viga_mista.verificar` pede de um vão, com as abscissas a partir do começo dele; `motivo` quando a laje não serve."""
    laje: object = None
    linhas: tuple[float, ...] = ()
    obra: tuple = ()
    macro: str = ""
    motivo: str = ""
    borda: float = math.inf                   # m, do pino mais de fora à borda da laje


def na_linha(d: float, quantos: int) -> list[float]:
    """Os pinos de uma nervura, a 4 diâmetros um do outro, em volta do eixo da viga (L.4.3.4)."""
    return [4 * d * (k - (quantos - 1) / 2) for k in range(quantos)]


def descrever_pino(d: float, hcs: float) -> str:
    return f"Pino com cabeça ø{next(n for n, x in cj.PINOS.items() if x == d)} × {hcs * 1000:.0f} mm"


def massa_do_pino(d: float, hcs: float) -> float:
    cabeca, alta = CABECAS[d]
    return ACO * math.pi / 4 * (d * d * (hcs - alta) + cabeca * cabeca * alta)


def passo_da_nervura(produto: pr.Produto) -> float:
    return produto.util / max(1, round(produto.util / produto.passo))


def _nervuras(produto: pr.Produto, cada: int, t0: float, t1: float) -> list[float]:
    """O centro das nervuras com pinos entre t0 e t1, contadas do canto da área, onde começa a primeira chapa."""
    p = passo_da_nervura(produto) * cada
    return [k * p for k in range(int(t1 / p) + 1) if t0 + NO_APOIO < k * p < t1 - NO_APOIO]


def trechos(edificio, gama: float = csd.GAMA) -> tuple[list[Trecho], list[tuple[str, str]]]:
    """(os trechos com pinos, [(id da macro, a peça que os pinos não alcançam)])."""
    saida, avisos = [], []
    if not any(c.parametros.get("viga_mista") for c in edificio.conjuntos_metalicos):
        return saida, avisos
    for c, v, faces in csd.horizontais(edificio):
        if v["linha"] != pr.DECK:
            continue
        mista = v["viga_mista"]
        produto, _variante = pr.do_painel(v)
        q = csd.por_area(v, gama)
        for n, face in enumerate(faces):
            avisos += [(c.id, f"{c.nome}: {nome} é oblíqua às chapas e fica sem pinos") for nome in face.obliquas] if mista else []
            travessas = {id(a) for a in face.travessas}
            for f in csd.faixas(face):
                if len(f.apoios) < 2:
                    continue
                s = f.posicoes
                pontas = [0.0, *((a + b) / 2 for a, b in zip(s, s[1:])), f.comprimento]
                for i, (a, m) in enumerate(zip(f.apoios, csd.reacoes(s, f.comprimento))):
                    de, ate = max(f.t0, a.t0), min(f.t1, a.t1)
                    largura = m * f.largura / (ate - de)
                    x0, x1 = a.no_eixo(de, ate)
                    de_aco = mista and bool(a.peca(edificio)[0].perfil) and id(a) not in travessas          # a travessa do requadro só recebe a carga
                    if mista and not de_aco and id(a) not in travessas:
                        avisos.append((c.id, f"{c.nome}: {a.nome} não é de aço e fica sem pinos"))
                    # a borda da nervura do apoio: a ponta da peça, não o corte da faixa
                    em_t = [t for t in _nervuras(produto, v["conector_passo"], a.t0, a.t1) if de <= t < ate] if de_aco else []
                    inteiros = s[i] - pontas[i], pontas[i + 1] - s[i]
                    lados = _ate_os_vaos(face, a, de, ate, inteiros)
                    no_vao = [x < y - 1e-9 for x, y in zip(lados, inteiros)]
                    saida.append(Trecho(c.id, c.nome, n, face.pavimento_id, a, x0, x1, lados, largura, q.chapa * largura, q.concreto * largura,
                                        v["laje"], produto.nome, v["fck"], cj.PINOS[v["conector_d"]], v["conector_h"], v["conector_linha"],
                                        passo_da_nervura(produto) * v["conector_passo"], tuple(sorted(a.no_eixo(t, t)[0] for t in em_t)), (i == 0, i == len(s) - 1), tuple(no_vao), de_aco))
    return _sem_repetir(saida), list(dict.fromkeys(avisos))


def _ate_os_vaos(face, a, de: float, ate: float, lados) -> tuple[float, float]:
    """AS.9s: a laje que conta de cada lado da viga não passa do vão que há naquele trecho dela, com ou sem requadro."""
    antes, depois = lados
    for x in face.domos:
        if min(x.t1, ate) - max(x.t0, de) > 1e-6:
            if x.s1 <= a.s + fc.NA_LINHA:
                antes = min(antes, max(0.0, a.s - x.s1))
            else:
                depois = min(depois, max(0.0, x.s0 - a.s))
    return antes, depois


def _sem_repetir(todos: list[Trecho]) -> list[Trecho]:
    """Duas áreas que se encontram numa viga: os pinos são os da primeira."""
    donos: dict[tuple, list[Trecho]] = {}
    saida = []
    for t in todos:
        antes = donos.setdefault((t.apoio.tipo, t.apoio.id, t.apoio.ocorrencia), [])
        outros = [o for o in antes if o.mista and (o.macro_id, o.face) != (t.macro_id, t.face)]
        antes.append(t)
        saida.append(replace(t, linhas=tuple(x for x in t.linhas if not any(o.x0 - 1e-6 <= x <= o.x1 + 1e-6 for o in outros))) if outros else t)
    return saida


def por_peca(edificio, gama: float = csd.GAMA) -> dict[tuple[str, int], list[Trecho]]:
    saida: dict[tuple[str, int], list[Trecho]] = {}
    for t in trechos(edificio, gama)[0]:
        saida.setdefault((t.apoio.id, t.apoio.ocorrencia), []).append(t)
    return saida


def do_vao(da_peca: list[Trecho], a: float, b: float) -> DoVao:
    """O vão de `a` a `b` do eixo da peça."""
    from estructo.aco.viga_mista import Laje, Obra
    vao = b - a
    dele = [t for t in da_peca if min(t.x1, b) - max(t.x0, a) > 1e-3]
    todos, dele = dele, [t for t in dele if t.mista]
    if not dele:
        return DoVao()
    macro = ", ".join(dict.fromkeys(t.macro for t in dele))
    marcas = sorted({a, b, *(min(max(x, a), b) for t in dele for x in (t.x0, t.x1))})
    larguras, falta, borda = [], [], math.inf
    for x0, x1 in zip(marcas, marcas[1:]):
        aqui = [t for t in dele if t.x0 <= (x0 + x1) / 2 <= t.x1]
        if aqui:
            if len([t for t in todos if t.x0 <= (x0 + x1) / 2 <= t.x1]) == 1:                 # com outra área ao lado a laje segue
                borda = min([borda, *(x for x, acaba in zip(aqui[0].lados, aqui[0].bordas) if acaba)])
            borda = min([borda, *(x for t in aqui for x, acaba in zip(t.lados, t.vaos) if acaba)])
            larguras.append((min(vao / 8, sum(t.lados[0] for t in aqui)), min(vao / 8, sum(t.lados[1] for t in aqui))) if len(aqui) == 1 else
                            _dos_dois_lados(aqui, vao))
        else:
            falta.append((x0, x1))
    if any(x1 - x0 > SEM_LAJE + 1e-6 or (x0 > a + 1e-6 and x1 < b - 1e-6) for x0, x1 in falta):
        return DoVao(macro=macro, motivo="a laje não cobre o vão inteiro")
    if len({t.igual for t in dele}) > 1:
        return DoVao(macro=macro, motivo="as áreas têm laje ou pinos diferentes ao longo do vão")
    menor, t = min(larguras, key=sum), dele[0]
    if sum(menor) < 1e-6:
        return DoVao(macro=macro, motivo="não há laje ao lado da viga")
    borda -= max(na_linha(t.d, t.linha))
    if borda < BORDA * t.d - 1e-6:                                            # L.1.3.7
        return DoVao(macro=macro, motivo=f"a borda da laje fica a menos de 6 diâmetros do pino ({600 * t.d:.1f} cm); leve a área para além da viga".replace(".", ","))
    produto = pr.PRODUTOS[t.produto]
    laje = Laje(b=sum(menor), tc=t.altura - produto.altura, hf=produto.altura, fck=min(x.fck for x in dele), hef=t.altura - produto.concreto,
                assimetria=2 * max(menor) / sum(menor), nervura=passo_da_nervura(produto) - produto.crista - produto.rampa, d=t.d, hcs=t.hcs, linha=t.linha,
                passo=t.passo)
    obra = tuple(Obra(max(x.x0, a) - a, min(x.x1, b) - a, x.chapa, x.concreto, OBRA * x.largura) for x in todos)
    return DoVao(laje, tuple(sorted(x - a for y in dele for x in y.linhas if a + NO_APOIO <= x <= b - NO_APOIO)), obra, macro, borda=borda)


def laje_de_concreto(edificio, t: Trecho) -> bool:
    """Há laje do lançamento de concreto apoiada na peça: o peso dela na concretagem não se separa."""
    from shapely.geometry import LineString, Polygon
    pav = next((p for p in edificio.pavimentos if p.id == (t.apoio.pavimento_id or t.pavimento_id)), None)
    lajes = [x for x in pav.lajes if len(x.contorno) > 2] if pav is not None else []
    if not lajes:
        return False
    linha = LineString(t.apoio.peca(edificio)[1])
    return any(Polygon(x.contorno).buffer(NA_LAJE).intersection(linha).length > SEM_LAJE for x in lajes)


def _dos_dois_lados(aqui: list[Trecho], vao: float) -> tuple[float, float]:
    """Áreas que se encontram na viga: cada uma cobre um lado, seja qual for o sentido das chapas dela."""
    maiores = sorted((x for t in aqui for x in t.lados if x > 1e-6), reverse=True)[:2]
    lados = [min(vao / 8, x) for x in (*maiores, 0.0, 0.0)[:2]]
    return lados[0], lados[1]


def assinatura(edificio) -> list:
    """Os números da verificação, para as assinaturas do processamento."""
    return sorted([t.apoio.id, t.apoio.ocorrencia, t.produto, t.linha, t.mista, *t.bordas, *(round(x, 6) for x in (
        t.x0, t.x1, *t.lados, t.largura, t.chapa, t.concreto, t.altura, t.fck, t.d, t.hcs, t.passo, *t.linhas))] for t in trechos(edificio)[0])
