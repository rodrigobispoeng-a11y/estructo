"""PRE.23i (D-4101): o vento no diafragma da laje de painéis pré-moldados (alveolar ou π) com capa. Sem Qt.

A laje leva o vento da fachada aos pilares, como uma viga deitada. No pórtico do edifício pré-moldado as vigas são articuladas nas pontas e cada
pórtico fica com o vento da fachada dele: a laje não aparece. Aqui os casos de vento se resolvem de novo com o piso rígido no plano, que manda a
força aos pilares mais rígidos e dá à laje o esforço maior. Entre as meias alturas de baixo e de cima do piso, cada pilar recebe a diferença dos
cortantes dos dois lances e a carga que o vento lhe deu. A do vento chega espalhada na fachada, com carga linear de mesma força e mesmo momento;
a dos cortantes, no eixo dele. Num corte s, paralelo ao vento, com tudo o que fica de um lado:

    V(s) = Σ forças na direção do vento        M(s) = Σ força · braço, no meio do piso

Verificações no ELU (γf·V, γf·M), com o braço z do banzo de viga-parede no trecho contínuo de laje do corte (`braco`):
- junta: v = Vd/z por metro, igual ao fluxo nas juntas paralelas e nas perpendiculares ao vento, só na capa. Até 0,15·fctd·capa dispensa a
  verificação (NBR 9062:2017, 7.2.4.1.4.2); acima, a tela que atravessa a junta leva tudo, As = v/(µ·fyd), com µ = 1,0 e fyd ≤ 435 MPa;
- compressão das bielas da capa: v ≤ 0,27·αv2·fcd·capa (NBR 6118:2023, 17.4.2.2);
- borda: As = Md/(z·fyd) nas duas, porque o vento inverte;
- ligação com o pilar: As = Rd/fyd, com R a diferença dos cortantes do pilar no piso, toda ela passando pela laje.

O equilíbrio do piso é conferido em cada caso. O que não fecha (pilar em cascas, carga fora dos pilares) sai como NÃO VERIFICADO.

Unidades: m, kN e MPa.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.analitico import desaprumo as dp
from estructo.analitico import vento as vt
from estructo.concreto import ancoragem as anc
from estructo.geometria.solidos import faixa_viga
from estructo.lajes import junta_pi as jp
from estructo.modelo import alveolares as al
from estructo.modelo.conjuntos_metalicos import fazem_de_pilar

FYD = 500.0 / anc.GAMA_S             # MPa; o da tela CA-60 fica no mesmo valor
MU = 1.0
PASSO = 0.25                         # m, entre os cortes
FECHA = 0.02                         # da força do piso: o erro do equilíbrio que se aceita
PEQUENA = 0.02                       # da força do piso: o cortante que pode sobrar onde não há laje
ENCOSTA = 0.60                       # m, do eixo do pilar à laje: o pilar de canto com a laje na face da viga
FRESTA = 0.0025                      # m, a metade da folga de desenho entre a laje e a viga que se fecha
TOL = 1e-6
RIGIDO = "portico_diafragma_mestre_escravo"
SEM_CAPA = "laje sem capa: a força teria de passar pelo graute e pelos conectores, e essa conta não é feita"
SEM_VENTO = "o pórtico não tem casos de vento: ligue as ações horizontais nos critérios"


@dataclass(frozen=True)
class NoPiso:
    """O que um pilar traz ao piso: posição (s: de través ao vento; r: na direção dele), vento, forças do corte dos lances (na direção do vento e de
    s) e o momento de eixo vertical."""
    pilar: str
    s: float
    r: float
    vento: float
    fd: float
    fs: float = 0.0
    mz: float = 0.0


@dataclass(frozen=True)
class Corte:
    s: float
    v: float                         # kN, o maior em módulo dos dois lados
    m: float                         # kN·m
    sobra: tuple[float, float] = (0.0, 0.0)          # (V, M) logo depois do corte


@dataclass(frozen=True)
class Diafragma:
    """Um piso numa direção do vento, com o maior de cada esforço de cálculo entre os casos dela."""
    pavimento: str
    ocorrencia: int
    direcao: str
    forca: float = 0.0               # kN, a característica do vento no piso, a maior
    vd: float = 0.0                  # kN no corte da junta mais solicitada
    junta: float = 0.0               # kN/m
    dispensa: float = 0.0            # kN/m
    biela: float = 0.0               # kN/m
    tela: float = 0.0                # cm²/m, a atravessar as juntas; 0: dispensada
    md: float = 0.0                  # kN·m no corte da borda mais solicitada
    borda: float = 0.0               # cm² em cada borda
    rd: float = 0.0                  # kN no pilar mais solicitado
    pilar: str = ""
    motivo: str = ""
    pavimento_id: str = ""
    graus: int = 0                   # a direção do vento
    por_pilar: tuple = ()            # PRE.23j: ((id do pilar, ((Fx, Fy) de cálculo em cada caso, kN, …)), …)
    onde_tela: tuple = ()            # PRE.23j: ((s0, s1), …), as faixas de través ao vento em que a junta passa da dispensa

    @property
    def ligacao(self) -> float:
        """cm², do piso ao pilar mais solicitado."""
        return self.rd / FYD * 10.0

    @property
    def ok(self) -> bool:
        return not self.motivo and self.junta <= self.biela * (1.0 + TOL)

    @property
    def nome(self) -> str:
        return self.pavimento + (f" ({self.ocorrencia}ª)" if self.ocorrencia > 1 else "")


# --- estática ------------------------------------------------------------------------------------------------------------
def braco(vao: float, altura: float) -> float:
    """m, o de viga-parede biapoiada (Leonhardt e Mönnig, v. 2), até 0,8 da altura."""
    if altura <= 0.0:
        return 0.0
    return min(0.6 * vao if vao <= altura else 0.15 * (vao + 3.0 * altura), 0.8 * altura)


class Fachada:
    """O vento espalhado na fachada: a carga linear com a força e o momento das cargas que o pórtico recebeu nos pilares."""

    def __init__(self, nos: list[NoPiso], extensao: tuple[float, float]):
        self.s0, s1 = min(extensao[0], *(n.s for n in nos)), max(extensao[1], *(n.s for n in nos))
        self.largura = s1 - self.s0
        meio = (self.s0 + s1) / 2.0
        self.media = sum(n.vento for n in nos) / self.largura
        self.inclinacao = 12.0 * sum(n.vento * (n.s - meio) for n in nos) / self.largura ** 3

    def ate(self, s: float) -> tuple[float, float]:
        """(kN, kN·m em relação a s) do trecho até s."""
        x, w = s - self.s0, self.largura
        return self.media * x + self.inclinacao * (x ** 2 - w * x) / 2.0, self.media * x ** 2 / 2.0 + self.inclinacao * (x ** 3 / 6.0 - w * x ** 2 / 4.0)


def cortes(nos: list[NoPiso], extensao: tuple[float, float], outros=()) -> list[Corte]:
    """V e M ao longo do piso, de ponta a ponta, também nos s de `outros`; no último, o que sobra. O momento é tomado no meio dos pilares, na direção do vento."""
    vento = Fachada(nos, extensao)
    r0 = (min(n.r for n in nos) + max(n.r for n in nos)) / 2.0
    n = max(math.ceil(vento.largura / PASSO), 1)
    lugares = sorted({round(float(x), 6) for x in (*np.linspace(vento.s0, vento.s0 + vento.largura, n + 1), *(x.s for x in nos), *(x for x in outros if vento.s0 < x < vento.s0 + vento.largura))})
    saida = []
    for s in lugares:
        v, m = vento.ate(s)
        lados = []
        for deles in ([n for n in nos if n.s < s - TOL], [n for n in nos if n.s <= s + TOL]):
            lados.append((float(v + sum(n.fd for n in deles)), float(m + sum(n.fd * (s - n.s) + n.fs * (n.r - r0) + n.mz for n in deles))))
        saida.append(Corte(s, *(max(x, key=abs) for x in zip(*lados)), sobra=lados[-1]))
    return saida


def resistencias(fck: float, capa: float) -> tuple[float, float]:
    """(kN/m que dispensa a verificação da junta, kN/m das bielas), na capa."""
    alfa_v2 = 1.0 - fck / 250.0
    return jp.LIMITE_DA_JUNTA * anc.fctd(fck) * capa * 1000.0, 0.27 * alfa_v2 * fck / 1.4 * capa * 1000.0


# --- pórtico -------------------------------------------------------------------------------------------------------------
class Lances:
    """As barras de pilar que cruzam cada cota."""

    def __init__(self, edificio, snap):
        self.snap = snap
        self.nomes = {p.id: p.nome for p in edificio.pilares}
        de_pilar = {*self.nomes, *fazem_de_pilar(edificio)}
        offs = {o.id: o.vetor for o in snap.offsets}
        self.barras = []
        for b in snap.barras:
            if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in de_pilar:
                (p, _i, _oi), (q, _j, _oj) = dp._pontas(snap, b, offs)  # noqa: SLF001
                if abs(p[2] - q[2]) > TOL:
                    self.barras.append((b, p, q))
        self.dono = {}
        for b, p, q in self.barras:
            for no, z in ((b.no_i, p[2]), (b.no_j, q[2])):
                self.dono.setdefault(no, b.origem[0].elemento_id)

    def forcas(self, resultado, cota: float):
        """[(pilar, x, y, Fx, Fy, Mz)]: o que a parte de cima faz na de baixo, no corte em `cota`."""
        for b, p, q in self.barras:
            if not min(p[2], q[2]) < cota <= max(p[2], q[2]) or b.id not in resultado.esforcos:
                continue
            e, eixos = resultado.esforcos[b.id], np.array(resultado.eixos[b.id])
            k, ponta = (0, p) if p[2] < q[2] else (6, q)
            f, m = -np.array(e[k:k + 3]) @ eixos, -np.array(e[k + 3:k + 6]) @ eixos
            t = (cota - p[2]) / (q[2] - p[2])
            x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
            yield b.origem[0].elemento_id, x, y, f[0], f[1], m[2] + (ponta[0] - x) * f[1] - (ponta[1] - y) * f[0]


def nos_do_piso(lances: Lances, resultado, caso: str, angulo: float, baixo: float | None, cima: float | None) -> list[NoPiso]:
    """`baixo`, `cima`: as meias alturas dos lances; None sem lance."""
    d, t = (math.cos(angulo), math.sin(angulo)), vt._transversal(angulo)  # noqa: SLF001
    snap, saida = lances.snap, []
    for cota, sinal in ((baixo, -1.0), (cima, 1.0)):
        for pilar, x, y, fx, fy, mz in lances.forcas(resultado, cota) if cota is not None else ():
            saida.append(NoPiso(pilar, x * t[0] + y * t[1], x * d[0] + y * d[1], 0.0, sinal * (fx * d[0] + fy * d[1]), sinal * (fx * t[0] + fy * t[1]), sinal * mz))
    posicao = {n.id: n for n in snap.nos}
    for c in snap.cargas_nodais:
        n = posicao[c.no]
        if c.caso == caso and (baixo is None or n.z > baixo) and (cima is None or n.z <= cima):
            saida.append(NoPiso(lances.dono.get(c.no, ""), n.x * t[0] + n.y * t[1], n.x * d[0] + n.y * d[1],
                                c.forca[0] * d[0] + c.forca[1] * d[1], 0.0, c.forca[0] * t[0] + c.forca[1] * t[1], c.momento[2]))
    return saida


# --- laje ----------------------------------------------------------------------------------------------------------------
class Piso:
    """As lajes de uma repetição do pavimento, com as vigas entre elas."""

    def __init__(self, edificio, pavimento, ocorrencia: int):
        from estructo.modelo import pavimento_tipo as pt
        lidas = [pt.ler(x, pavimento.id, ocorrencia) for x in pavimento.lajes if x.contorno]
        vazios = unary_union([Polygon(a.contorno).buffer(0) for a in getattr(pavimento, "aberturas", ()) if len(getattr(a, "contorno", ()) or ()) > 2])
        vigas = [Polygon(faixa_viga(*_ate_a_face(a, b, float(v.b)), float(v.b), v.alinhamento, float(v.excentricidade))).buffer(0)
                 for v in (pt.ler(x, pavimento.id, ocorrencia) for x in pavimento.vigas) for a, b in itertools.pairwise(v.pontos)]
        lajes = unary_union([Polygon(x.contorno, x.furos).buffer(0) for x in lidas])
        # a viga une as lajes dos dois lados dela, mas sozinha, sem laje, não é diafragma: a faixa da largura dela sai
        tira = max((float(v.b) for v in pavimento.vigas), default=0.0) / 2.0 + 0.01
        inteira = unary_union([lajes, *vigas]).buffer(FRESTA, join_style=2).buffer(-FRESTA, join_style=2).difference(vazios)
        inteira = inteira.buffer(-tira, join_style=2).buffer(tira, join_style=2)
        self.capas = [(Polygon(x.contorno).buffer(0), float(x.nervura.capa)) for x in lidas if al.e_de_paineis(x)]
        # a laje solta, sem painel, não participa
        self.tudo = unary_union([q for q in getattr(inteira, "geoms", [inteira]) if any(q.intersects(p) for p, _c in self.capas)])
        self.fck = float(edificio.fck_do_pavimento(pavimento))

    def girado(self, angulo: float):
        """(as lajes, [(painéis, capa)]) com s em x e o vento em −y."""
        def girar(p):
            t = vt._transversal(angulo)  # noqa: SLF001
            return affinity.affine_transform(p, [t[0], t[1], -math.cos(angulo), -math.sin(angulo), 0.0, 0.0])
        return girar(self.tudo), [(girar(p), capa) for p, capa in self.capas]


def _ate_a_face(a, b, largura: float) -> tuple:
    """O trecho com meia largura a mais em cada ponta: no canto do piso as duas vigas fecham a quina, onde está o pilar."""
    n = math.dist(a, b)
    if n <= TOL:
        return a, b
    x, y = ((q - p) / n * largura / 2.0 for p, q in zip(a, b))
    return (a[0] - x, a[1] - y), (b[0] + x, b[1] + y)


def _linha(planta, s: float) -> LineString:
    return LineString([(s, planta.bounds[1] - 1.0), (s, planta.bounds[3] + 1.0)])


def quinas(*plantas) -> list[float]:
    """Os s dos vértices da laje e os do meio entre dois seguidos: nenhum rasgo, por estreito que seja, fica entre dois cortes."""
    partes = [q for p in plantas for q in getattr(p, "geoms", [p])]
    s = sorted({round(p[0], 4) for q in partes for anel in (q.exterior, *q.interiors) for p in anel.coords})
    return [*s, *((a + b) / 2.0 for a, b in itertools.pairwise(s))]


def alturas(planta, lugares) -> dict[float, float]:
    """{s: m do maior trecho contínuo de laje no corte}."""
    saida = {}
    for s in lugares:
        x = planta.intersection(_linha(planta, s))
        saida[s] = max((g.length for g in getattr(x, "geoms", [x])), default=0.0)
    return saida


# --- verificação ---------------------------------------------------------------------------------------------------------
def tem_paineis(edificio) -> bool:
    return any(al.e_de_paineis(x) for p in edificio.pavimentos for x in p.lajes)


def portico_do_vento(projeto, edificio) -> tuple:
    """(snapshot, {caso: resultado}) só dos casos de vento, com cada piso rígido no plano dele."""
    from estructo.analitico import portico
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.modelo import Criterio
    outros = [c for c in projeto.criterios if c.chave != RIGIDO]
    rigido = replace(projeto, criterios=[*outros, Criterio(RIGIDO, 1.0, "edifício", edificio.id)])
    if not vt.ligado(rigido, edificio):
        return None, {}
    snap = portico.gerar(rigido, edificio)
    casos = vt.casos_do_edificio(rigido, edificio)[0]
    snap, _avisos = vt.com_vento(snap, edificio, casos, vt.base_no_primeiro_piso(rigido, edificio), vt.faixa_de_cima_no_pe(rigido, edificio))
    resolver = ResolvedorDeCasos()
    return snap, {c.nome: resolver(snap, c.nome) for c in casos}


def verificar(projeto, edificio) -> list[Diafragma]:
    """Vazia sem laje de painéis."""
    if not tem_paineis(edificio):
        return []
    return do_portico(projeto, edificio, portico_do_vento(projeto, edificio))


_ULTIMO: list = [None, None]          # PRE.23j: (chave do modelo, resultado), para a prancha avulsa não refazer o pórtico a cada tipo


def do_modelo(projeto, edificio, resultado=None) -> list[Diafragma]:
    """O do modelo como está; `resultado`: o que o global acabou de fazer."""
    if not tem_paineis(edificio):
        return []
    chave = _chave(projeto, edificio)
    if resultado is not None or _ULTIMO[0] != chave:
        _ULTIMO[:] = [chave, resultado if resultado is not None else verificar(projeto, edificio)]
    return _ULTIMO[1]


def guardado(projeto, edificio) -> list[Diafragma] | None:
    """O último calculado, se é deste modelo; None sem ele. O memorial do pilar vê por aqui as bainhas da prancha, sem refazer o pórtico."""
    if _ULTIMO[0] is None or not tem_paineis(edificio):
        return None
    return _ULTIMO[1] if _ULTIMO[0] == _chave(projeto, edificio) else None


def _chave(projeto, edificio) -> str:
    from estructo import processamento as prc
    return repr((edificio.id, prc.assinaturas(edificio, projeto.criterios)))


def do_portico(projeto, edificio, portico) -> list[Diafragma]:
    por_id = {p.id: p for p in edificio.pavimentos}
    instancias = edificio.instancias()
    com = [k for k, i in enumerate(instancias) if any(al.e_de_paineis(x) for x in por_id[i.pavimento_id].lajes)]
    from estructo.analitico.combinacoes import coeficientes_do_projeto
    snap, resultados = portico[0], portico[1]
    casos = [c for c in vt.casos_do_edificio(projeto, edificio)[0] if c.nome in resultados]
    gama = coeficientes_do_projeto(projeto, edificio)[0].gama_q
    lances = Lances(edificio, snap) if casos else None
    saida = []
    for k in com:
        inst = instancias[k]
        pav = por_id[inst.pavimento_id]
        if not casos:
            saida.append(Diafragma(pav.nome, inst.indice, "", motivo=SEM_VENTO, pavimento_id=pav.id))
            continue
        piso = Piso(edificio, pav, inst.indice)
        baixo = (instancias[k - 1].cota + inst.cota) / 2.0 if k else None
        cima = (inst.cota + instancias[k + 1].cota) / 2.0 if k + 1 < len(instancias) else None
        por_direcao: dict[int, list] = {}
        for c in casos:
            por_direcao.setdefault(round(math.degrees(c.angulo)) % 180, []).append(c)
        for graus, deles in por_direcao.items():
            saida.append(_da_direcao(piso, lances, resultados, deles, gama, baixo, cima, Diafragma(pav.nome, inst.indice, f"{graus}°", pavimento_id=pav.id, graus=graus)))
    return saida


def _da_direcao(piso: Piso, lances: Lances, resultados, casos, gama: float, baixo, cima, base: Diafragma) -> Diafragma:
    if any(capa <= 0.0 for _p, capa in piso.capas):
        return replace(base, motivo=SEM_CAPA)
    if baixo is None:
        return replace(base, motivo="o piso não tem lance de pilar embaixo: a força vai direto à fundação")
    x, forcas, passam = base, {}, []
    for c in casos:
        nos = nos_do_piso(lances, resultados[c.nome], c.nome, c.angulo, baixo, cima)
        forca = sum(n.vento for n in nos)
        planta, paineis = piso.girado(c.angulo)
        extensao = planta.bounds[0], planta.bounds[2]
        # a referência: o vento do piso ou, se for pouco, o cortante que passa pelos pilares
        passa = max(abs(forca), sum(abs(n.fd) for n in nos) / 2.0)
        if not nos or passa <= TOL:
            continue
        esforcos = cortes(nos, extensao, quinas(planta, *(p for p, _capa in paineis)))
        v, m = esforcos[-1].sobra
        if abs(v) > FECHA * passa or abs(m) > FECHA * passa * (extensao[1] - extensao[0]):
            return replace(base, motivo="as forças dos pilares não equilibram o vento do piso (pilar em cascas ou carga fora dos pilares)")
        solto = _fora_da_laje(piso, lances, nos, c.angulo, passa)
        if solto:
            return replace(base, motivo=solto)
        alt = alturas(planta, [e.s for e in esforcos if extensao[0] < e.s < extensao[1]])
        x = replace(x, forca=max(x.forca, abs(forca)))
        for k, e in enumerate(esforcos):
            h = alt.get(e.s, 0.0)
            z = braco(extensao[1] - extensao[0], h)
            if z <= 0.1:
                if max(abs(e.v), abs(e.m) / (extensao[1] - extensao[0])) > PEQUENA * passa and extensao[0] < e.s < extensao[1]:
                    return replace(base, motivo=f"o piso não é contínuo: o corte a {_n(e.s - extensao[0])} m da ponta não tem laje")
                continue
            if gama * abs(e.m) / (z * FYD) * 10.0 > x.borda:
                x = replace(x, md=gama * abs(e.m), borda=gama * abs(e.m) / (z * FYD) * 10.0)
            aqui = [capa for p, capa in paineis if p.intersects(_linha(planta, e.s))]
            if aqui:
                dispensa, biela = resistencias(piso.fck, min(aqui))
                v = gama * abs(e.v) / z
                if v > dispensa * (1.0 + TOL):
                    passam.append((esforcos[max(k - 1, 0)].s, esforcos[min(k + 1, len(esforcos) - 1)].s))
                if x.dispensa == 0.0 or v / dispensa > x.junta / x.dispensa:
                    x = replace(x, vd=gama * abs(e.v), junta=v, dispensa=dispensa, biela=biela, tela=v / (MU * FYD) * 10.0 if v > dispensa * (1.0 + TOL) else 0.0)
        por_pilar: dict[str, list[float]] = {}
        for n in nos:
            soma = por_pilar.setdefault(n.pilar, [0.0, 0.0])
            soma[0] += n.fd
            soma[1] += n.fs
        (dx, dy), (tx, ty) = (math.cos(c.angulo), math.sin(c.angulo)), vt._transversal(c.angulo)  # noqa: SLF001
        for pilar, (a, b) in por_pilar.items():
            forcas.setdefault(pilar, []).append((float(gama * (a * dx + b * tx)), float(gama * (a * dy + b * ty))))
            if gama * math.hypot(a, b) > x.rd:
                x = replace(x, rd=gama * math.hypot(a, b), pilar=lances.nomes.get(pilar, ""))
    x = replace(x, por_pilar=tuple((k, tuple(v)) for k, v in forcas.items()), onde_tela=_unidas(passam))
    return x if x.rd > 0.0 else replace(base, motivo="nenhum pilar leva o vento deste piso")


def _unidas(faixas) -> tuple:
    """As faixas (de, até) que se tocam, juntas."""
    saida: list = []
    for a, b in sorted(faixas):
        if saida and a <= saida[-1][1] + TOL:
            saida[-1] = (saida[-1][0], max(b, saida[-1][1]))
        else:
            saida.append((a, b))
    return tuple(saida)


def _fora_da_laje(piso: Piso, lances: Lances, nos: list[NoPiso], angulo: float, passa: float) -> str:
    """Por que a laje não liga todos os pilares que recebem força; vazio quando liga."""
    if len(getattr(piso.tudo, "geoms", [0])) != 1:
        return "o piso não é contínuo: a laje está em pedaços separados"
    (dx, dy), (tx, ty) = (math.cos(angulo), math.sin(angulo)), vt._transversal(angulo)  # noqa: SLF001
    for n in nos:
        longe = piso.tudo.distance(Point(n.s * tx + n.r * dx, n.s * ty + n.r * dy))
        if longe > ENCOSTA and max(abs(n.fd), abs(n.fs), abs(n.vento)) > PEQUENA * passa:
            return f"o piso não é contínuo: o {lances.nomes.get(n.pilar, 'pilar')} recebe força e está a {_n(longe)} m da laje"
    return ""


# --- textos --------------------------------------------------------------------------------------------------------------
def situacao(d: Diafragma) -> str:
    if d.motivo:
        return f"NÃO VERIFICADO: {d.motivo}"
    if not d.ok:
        return "não atende: a capa não leva a compressão; aumente a espessura dela"
    return f"tela de {_n(d.tela)} cm²/m a mais nas juntas" if d.tela > 0.0 else "atende"


def avisos(lista: list[Diafragma]) -> list[str]:
    """Do que não se verifica, não atende ou pede tela nas juntas."""
    return [f"{d.nome}: diafragma da laje{f', vento a {d.direcao}' if d.direcao else ''}: {situacao(d)}" for d in lista if d.motivo or not d.ok or d.tela > 0.0]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")
