"""MET.14l2: a emenda de pilar em viga caixão ou tubo retangular. Sem Qt.

Três jeitos: chapas nas quatro faces, soldadas no pilar de baixo e parafusadas no de cima (Box girder splice 45, D-4273); solda de topo em toda a volta, feita na obra, com as
orelhas parafusadas que seguram o pilar enquanto se solda (Column site weld splice 137, D-4274); e uma chapa de topo em cada pilar.
Como em `ligacao_emendas`, monta-se deitado, com o eixo em X, a altura da seção em Z e a largura em Y, e quem levanta é `montar_pilar`. Parâmetros em mm, geometria em m."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_viga_u_e_tubo as ut
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco.barras import Passo
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z
from estructo.aco.materiais import GAMA_A1
from estructo.aco.secoes import SecaoAco

CAIXA, OBRA = "caixa", "obra"
COMO = {CAIXA: "Chapas nas quatro faces, soldadas embaixo e parafusadas em cima", OBRA: "Solda de topo na obra, com orelhas de montagem", em.CHAPAS: em.COMO[em.CHAPAS]}
PRONTA, MONTAGEM = "pronta", "montagem"
ETAPAS = {PRONTA: "Emenda pronta, já soldada", MONTAGEM: "Na montagem, só com as orelhas"}
# (nome, normal da face, direção da largura dela, paredes do tubo)
FACES = ("direita", Z, Y, "mesa superior"), ("esquerda", -Z, Y, "mesa inferior"), ("frente", Y, Z, "alma, dir."), ("trás", -Y, Z, "alma, esq.")
IGUAIS = 0.0005                                             # m: até aí as faces de fora dos dois tubos estão no mesmo plano
RECUO_MINIMO = 20.0                                         # mm, para o eletrodo chegar à solda em volta do tubo (D-4274)
SOLDA_DE_TOPO, EXCENTRICA = "Metal-base junto da solda de topo", "Paredes de espessuras diferentes na solda de topo"


def e_tubo(b: lt.Barra | None) -> bool:
    return b is not None and b.secao.forma == "TR"


def plana(s: SecaoAco, na_largura: bool) -> float:
    """mm, a parte plana da face, entre as curvas dos cantos."""
    return 1000 * ((s.b if na_largura else s.h) - 2 * s.raio)


# ------------------------------------------------------------------------------------------------ o que a norma dá e a malha não confere
@dataclass
class SoldaDeTopo:
    """A solda de penetração total em volta do tubo: vale o metal-base dos dois lados (NBR 8800:2024, 6.2.5, Tabela 9), no regime elástico. Com paredes de espessuras diferentes, faceadas por fora,
    a força troca de plano médio, e o momento dela dobra a parede (D-4274)."""
    cima: str                                               # a barra que traz os esforços, aplicados no meio da emenda
    barras: tuple[lt.Barra, lt.Barra]
    paredes: tuple[str, ...] = ()

    def verificar(self, g: Ligacao, c: lm.ResultadoCaso) -> list[tuple[str, str, lig.Conferencia]]:
        n, vy, vz, mx, my, mz = next(x for x in g.extremos if x.barra == self.cima).esforcos[c.caso]
        fina = min((b.secao for b in self.barras), key=lambda s: s.tw)
        fora = abs(self.barras[0].secao.tw - self.barras[1].secao.tw) / 2
        s, t = fina, fina.tw
        sigma = (abs(n) / s.area + abs(my) / s.wx + abs(mz) / s.wy) / 1000
        # a maior tensão do cortante, V·S/(I·2t), com S = Z/2, ou V na parte plana das duas paredes (5.4.3.2), a que for maior
        corta = max(abs(v) * max(z / 2 / i, 1 / (plana(s, na_largura) / 1000)) / (2 * t) for v, z, i, na_largura in ((vz, s.zx, s.ix, False), (vy, s.zy, s.iy, True)))
        tau = (corta + abs(mx) / (2 * (s.b - t) * (s.h - t) * t)) / 1000
        r = []
        for b in self.barras:
            # a força por metro é a mesma nos dois lados; cada parede a leva com a sua espessura
            k, fyd = t / b.secao.tw, b.aco.fy / GAMA_A1
            vm, dobra = math.hypot(k * sigma, math.sqrt(3) * k * tau) / fyd, k * sigma / fyd * fora / b.secao.tw
            uso = 2 * dobra + math.sqrt(4 * dobra ** 2 + vm ** 2)                                 # (u/λ)² + 4·(σ/fyd)·(e/t)/λ = 1: força e momento plásticos na parede
            r.append(("Perfis", b.nome, lig.Conferencia(EXCENTRICA if fora > 1e-6 else SOLDA_DE_TOPO, "6.2.5", uso * fyd, fyd, "MPa", passos=(
                Passo("σ", k * sigma, "MPa"), Passo("τ", k * tau, "MPa"), Passo("e", 1000 * fora, "mm"), Passo("t", 1000 * b.secao.tw, "mm"), Passo("fy", b.aco.fy, "MPa")))))
        return r

    def disposicoes(self, g: Ligacao) -> list[lm.Verificacao]:
        return []


@dataclass
class OrelhasNoTubo:
    """A parede do tubo sob cada orelha, pela NBR 16239 (6.5, Tabela 22), com as forças que os parafusos dela dão na análise."""
    orelhas: dict[str, tuple[lt.Barra, str, float, float]]  # orelha → (tubo, parede, largura da face e o outro lado em mm)

    @property
    def paredes(self) -> tuple[str, ...]:
        return tuple(x[1] for x in self.orelhas.values())

    @staticmethod
    def soldado(g: Ligacao, orelha: str) -> tuple[float, np.ndarray]:
        """(comprimento de cada lado em mm, meio) dos cordões da orelha, que um corte livre encurta."""
        cordoes = [(float(np.linalg.norm(s.b - s.a)), (s.a + s.b) / 2) for s in g.soldas if s.de == orelha]
        total = sum(c for c, _ in cordoes)
        if total < 1e-6:
            raise LigacaoInvalida(f"o corte tirou toda a solda de «{orelha}» no tubo")
        return 500 * total, sum(c * m for c, m in cordoes) / total

    def _parede(self, g: Ligacao, orelha: str, uso: float = 0.0) -> pt.Parede:
        b, _, larga, funda = self.orelhas[orelha]
        return pt.Parede(False, larga, funda, 1000 * b.secao.tw, b.aco.fy, b.aco.fu, 1000 * g.peca(orelha).t, self.soldado(g, orelha)[0], uso)

    def verificar(self, g: Ligacao, c: lm.ResultadoCaso) -> list[tuple[str, str, lig.Conferencia]]:
        eixo = next(x for x in g.extremos if not x.preso).eixos[0]
        n, _, _, _, my, mz = next(x for x in g.extremos if not x.preso).esforcos[c.caso]
        r = []
        for nome, (b, parede, _, _) in self.orelhas.items():
            centro, fora = self.soldado(g, nome)[1], g.peca(parede).normal
            forcas = [(f, np.asarray(q.centro) - centro) for q in g.parafusos if (f := c.parafusos[q.nome].no_furo.get(nome)) is not None]
            soma, momento = sum(f for f, _ in forcas), sum(np.cross(d, f) for f, d in forcas)
            s = b.secao
            uso = (max(-n, 0.0) / s.area + abs(my) / s.wx + abs(mz) / s.wy) / 1000 / (b.aco.fy / GAMA_A1)
            r += [("Perfis", parede, x) for x in pt.verificar(self._parede(g, nome, uso), float(soma @ fora), float(soma @ eixo), float(momento @ np.cross(fora, eixo)))]
        return r

    def disposicoes(self, g: Ligacao) -> list[lm.Verificacao]:
        return [lm.Verificacao("Perfis", self.orelhas[nome][1], "", x) for nome in self.orelhas for x in pt.disposicoes(self._parede(g, nome))]


# ------------------------------------------------------------------------------------------------ montagem
def montar(p: lt.Parametros, g: Ligacao, q: em.Emenda) -> None:
    if q.como not in COMO:
        raise LigacaoInvalida("o tubo não tem acesso por dentro para as talas do perfil I: use chapas nas quatro faces, solda de topo ou chapas de topo")
    if q.como == em.CHAPAS:
        em.com_chapas(p, g, q)
        _livrar_o_tubo(p, g)
        return
    a, b = p.viga.secao, p.pilar.secao
    if max(abs(a.h - b.h), abs(a.b - b.b)) > IGUAIS:
        raise LigacaoInvalida("os dois tubos têm medidas de fora diferentes: use as chapas de topo")
    (_caixa if q.como == CAIXA else _na_obra)(p, g, q)


def _livrar_o_tubo(p: lt.Parametros, g: Ligacao) -> None:
    """Sem parafuso dentro de um tubo nem com a porca em cima da solda dele."""
    for b, z0 in ((p.viga, 0.0), (p.pilar, em.desvio(p))):
        for f in g.parafusos:
            y, z = abs(float(f.centro @ Y)), abs(float(f.centro @ Z) - z0)
            livre = 1000 * math.hypot(max(0.0, y - b.secao.b / 2), max(0.0, z - b.secao.h / 2))
            if livre < (pede := max(p.solda_mesa, p.solda_alma) * math.sqrt(2) + 0.866 * f.d) - 0.05:
                raise LigacaoInvalida(f"o parafuso {f.nome} cai dentro do tubo «{b.nome}» ou em cima da solda dele: o centro pede {math.ceil(pede)} mm livres até a face")


def _paredes(b: lt.Barra, x0: float, x1: float, t: float | None = None, tiras: int = 1) -> list[Peca]:
    """O tubo de `x0` a `x1`; `t`: m, a espessura que dá o lugar do plano médio, quando não é a dele; `tiras`: em que se divide cada parede, para a malha pegar a flexão dela."""
    r = []
    for q in ut.tubo(replace(b, secao=replace(b.secao, tw=t)) if t else b, x0, x1):
        c = q.poligonos[0]
        lado = (c[3] - c[0]) / tiras
        r.append(replace(q, t=b.secao.tw, poligonos=[np.array([c[0] + k * lado, c[1] + k * lado, c[1] + (k + 1) * lado, c[0] + (k + 1) * lado]) for k in range(tiras)]))
    return r


def _pilares(p: lt.Parametros, g: Ligacao, ponta: float, alcance: float, t: float | None = None, tiras: int = 1) -> None:
    for b, k in ((p.viga, 1), (p.pilar, -1)):
        fim = max(ponta + 1.1 * max(b.secao.h, b.secao.b), ponta + 0.25, alcance + 0.5 * max(b.secao.h, b.secao.b))
        g.pecas += _paredes(b, k * ponta, k * fim, t, tiras)
        g.extremos.append(lm.Extremo(b.nome, k * fim * X, np.array([k * X, k * Y, Z]), k < 0, *((np.zeros(3), {c: tuple(v[:6]) for c, v in p.casos.items()}) if k > 0 else ())))


def _caixa(p: lt.Parametros, g: Ligacao, q: em.Emenda) -> None:
    if not p.furos_mesa.posicoes or not p.furos.posicoes:
        raise LigacaoInvalida("a emenda da caixa tem de ter parafusos nas quatro faces")
    if not q.encostadas and p.folga < 1:
        raise LigacaoInvalida("a folga entre as pontas tem de ser de pelo menos 1 mm; se elas se encostam, marque «Pontas encostadas»")
    ponta, s = em.FRESTA / 2 if q.encostadas else p.folga / 2000, p.viga.secao
    comeco, solda = 0.0 if q.encostadas else ponta, p.cobre / 1000
    if solda < 0.040:
        raise LigacaoInvalida("a chapa tem de cobrir pelo menos 40 mm do pilar de baixo para se soldar nele")
    ate = lambda f: comeco + (max(x for x, _ in f.posicoes) + em.acima(1.75 * f.d)) / 1000
    _pilares(p, g, ponta, max(ate(p.furos_mesa), ate(p.furos), comeco + solda))
    for face, n, v, parede in FACES:
        na_mesa = n @ Z != 0
        f, t, larg, garganta = (p.furos_mesa, p.t_tala, p.placa_y, p.solda_mesa) if na_mesa else (p.furos, p.t_chapa, p.altura_chapa, p.solda_alma)
        cabe = min(plana(b.secao, na_mesa) for b in (p.viga, p.pilar)) - 2 * garganta * math.sqrt(2)
        if larg > cabe + 0.05:
            raise LigacaoInvalida(f"a chapa de {larg:.0f} mm não cabe com a solda na parte plana da face, que dá para {math.floor(cabe)} mm")
        chapa, la, de_ca = f"Chapa, {face}", f"{p.pilar.nome} {parede}", f"{p.viga.nome} {parede}"
        fora = (s.h if na_mesa else s.b) / 2 * n
        x0, x1, y = -(comeco + solda), ate(f), larg / 2000
        plano = fora + t / 2000 * n
        g.pecas.append(Peca(chapa, [lt._faixa(x0 * X - y * v + plano, x1 * X - y * v + plano, 2 * y * v)], t / 1000, p.aco_chapa))
        g.contatos += [(chapa, la), (chapa, de_ca)]
        g.soldas += [Solda(f"{chapa}, de lado, {i}", chapa, la, x0 * X + k * y * v + plano, -ponta * X + k * y * v + plano, k * v, garganta, p.fw) for i, k in ((1, -1), (2, 1))]
        g.soldas.append(Solda(f"{chapa}, embaixo", chapa, la, x0 * X - y * v + plano, x0 * X + y * v + plano, -X, garganta, p.fw))
        lt._parafusos(f, g, comeco * X + fora, X, v, -n, (chapa, de_ca), "M" if na_mesa else "A")
    if q.encostadas:
        _encostar(p, g)
    g.da_norma.append(NaParede(tuple(f"{p.pilar.nome} {parede}" for *_, parede in FACES)))


@dataclass
class NaParede:
    """Só diz que os cordões estão na parede de um tubo, em que o ângulo da força não aumenta a resistência deles (NBR 16239, 6.1.5.5)."""
    paredes: tuple[str, ...]

    def verificar(self, g: Ligacao, c: lm.ResultadoCaso) -> list:
        return []

    def disposicoes(self, g: Ligacao) -> list:
        return []


def _encostar(p: lt.Parametros, g: Ligacao) -> None:
    """A área comum das duas pontas, faceadas por fora, em cada parede, sem os cantos."""
    s, t = p.viga.secao, min(p.viga.secao.tw, p.pilar.secao.tw)
    for face, n, v, parede in FACES:
        na_mesa = n @ Z != 0
        onde, meia = ((s.h if na_mesa else s.b) - t) / 2 * n, plana(max((p.viga.secao, p.pilar.secao), key=lambda x: x.raio), na_mesa) / 2000
        g.encostos.append(lm.Encosto(f"Contato, {face}", f"{p.viga.nome} {parede}", f"{p.pilar.nome} {parede}", onde - meia * v, onde + meia * v, t, X))


def _na_obra(p: lt.Parametros, g: Ligacao, q: em.Emenda) -> None:
    if q.etapa not in ETAPAS:
        raise LigacaoInvalida("escolha se a emenda está pronta ou na montagem")
    if q.etapa == PRONTA:
        _pilares(p, g, 0.0, 0.0, min(p.viga.secao.tw, p.pilar.secao.tw))
        g.da_norma.append(SoldaDeTopo(p.viga.nome, (p.viga, p.pilar)))
        g.mede_rigidez = False
        return
    if p.folga < 1:
        raise LigacaoInvalida("a solda de topo pede uma abertura de pelo menos 1 mm entre os dois pilares")
    if not p.furos.posicoes:
        raise LigacaoInvalida("as orelhas de montagem não têm parafusos")
    if q.faces not in (2, 4):
        raise LigacaoInvalida("as orelhas vão em duas faces opostas ou nas quatro")
    if q.recuo < (pede := max(RECUO_MINIMO, p.solda_alma * math.sqrt(2) + 5)) - 0.05:
        raise LigacaoInvalida(f"as orelhas e as chapas de montagem têm de ficar a pelo menos {math.ceil(pede)} mm da ponta e da face do tubo, para se soldar em volta")
    if p.largura_chapa < q.recuo + 2 * lig.borda_minima(p.furos.d) - 0.05:
        raise LigacaoInvalida(f"a orelha tem de passar da face do tubo pelo menos {math.ceil(q.recuo + 2 * lig.borda_minima(p.furos.d))} mm, para caber o parafuso com as bordas")
    ponta, t, tc = p.folga / 2000, p.t_tala / 1000, p.t_chapa / 1000
    x0, x1, sai, recuo = ponta + q.recuo / 1000, ponta + (q.recuo + p.altura_chapa) / 1000, p.largura_chapa / 1000, q.recuo / 1000
    fim = ponta + (max(x for x, _ in p.furos.posicoes) + 1.75 * p.furos.d) / 1000
    _pilares(p, g, ponta, x1, tiras=8)
    orelhas = {}
    for face, n, v, parede in FACES if q.faces == 4 else FACES[:2] if q.nas_mesas else FACES[2:]:
        na_mesa, s = n @ Z != 0, p.viga.secao
        fora = (s.h if na_mesa else s.b) / 2 * n
        nomes = {}
        for b, k, onde in ((p.viga, 1, "em cima"), (p.pilar, -1, "embaixo")):
            orelha, na = f"Orelha {onde}, {face}", f"{b.nome} {parede}"
            nomes[k] = orelha
            g.pecas.append(Peca(orelha, [lt._faixa(k * x0 * X + fora, k * x1 * X + fora, sai * n)], t, p.aco_chapa))
            g.soldas += [Solda(f"{orelha}, {i}", orelha, na, k * x0 * X + fora, k * x1 * X + fora, lado * v, p.solda_alma, p.fw, binario=True) for i, lado in ((1, -1), (2, 1))]
            larga, funda = 1000 * (b.secao.b if na_mesa else b.secao.h), 1000 * (b.secao.h if na_mesa else b.secao.b)
            orelhas[orelha] = b, na, larga, funda
        chapas = []
        for lado, onde in ((-1, "1"), (1, "2")):
            chapa = f"Chapa de montagem, {face}, {onde}"
            chapas.append(chapa)
            meio = fora + lado * (t + tc) / 2 * v
            g.pecas.append(Peca(chapa, [lt._faixa(-fim * X + recuo * n + meio, fim * X + recuo * n + meio, (sai - recuo) * n)], tc, p.aco_chapa))
            g.contatos += [(chapa, o) for o in nomes.values()]
        for k, orelha in nomes.items():
            lt._parafusos(p.furos, g, k * ponta * X + fora, k * X, n, v, (chapas[0], orelha, chapas[1]), "O")
    g.da_norma.append(OrelhasNoTubo(orelhas))
    g.mede_rigidez = False


# ------------------------------------------------------------------------------------------------ medidas usuais
def sugerir(p: lt.Parametros, d_max: float) -> lt.Parametros:
    return {CAIXA: _sugerir_caixa, OBRA: _sugerir_obra, em.CHAPAS: _sugerir_chapas}.get(p.emenda.como, _sugerir_caixa)(p, d_max)


def _d(p: lt.Parametros, d_max: float) -> float:
    menor = 1000 * min(min(b.secao.h, b.secao.b) for b in (p.viga, p.pilar))
    return next((d for d in (22.2, 19.05, 15.9, 12.7) if d <= min(d_max, 12.7 if menor < 120 else 15.9 if menor < 200 else 19.05 if menor < 300 else 22.2) + 0.1), 12.7)


def _sugerir_caixa(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, t = replace(p.emenda, como=CAIXA), 1000 * min(p.viga.secao.tw, p.pilar.secao.tw)
    d = _d(p, d_max)
    p.emenda, p.folga = q, 0.0 if q.encostadas else 10.0
    p.t_tala = p.t_chapa = lt._chapa(max(1.2 * t, 6.3))
    perna = max(lig.perna_minima(min(t, p.t_tala)), min(lig.perna_maxima_na_borda(p.t_tala), math.floor(t)))
    p.solda_mesa = p.solda_alma = perna / math.sqrt(2)
    while True:
        borda, entre, larguras = em.acima(1.75 * d), em.acima(3 * d), []
        for na_mesa in (True, False):
            larguras.append(5.0 * math.floor((min(plana(b.secao, na_mesa) for b in (p.viga, p.pilar)) - 2 * perna) / 5 + 1e-9))
        if min(larguras) >= 2 * lig.borda_minima(d) or d < 13:
            break
        d = {22.2: 19.05, 19.05: 15.9}.get(d, 12.7)
    if min(larguras) < 2 * lig.borda_minima(d):
        raise LigacaoInvalida("o tubo é estreito demais para chapas parafusadas nas faces: use a solda de topo ou as chapas de topo")
    furos = []
    for larg in larguras:
        y = min(5.0 * math.floor((larg / 2 - lig.borda_minima(d)) / 5 + 1e-9), 75.0)
        ys = (-y, y) if 2 * y >= 3 * d else (0.0,)
        furos.append(lt.Furacao(d, posicoes=[(borda + i * entre, v) for i in range(2) for v in ys]))
    (p.placa_y, p.altura_chapa), (p.furos_mesa, p.furos) = larguras, furos
    p.cobre = max(em.acima(0.8 * max(larguras)), 80.0)
    return p


def _sugerir_obra(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, d = p.emenda, min(_d(p, d_max), 19.05)
    borda, entre = em.acima(1.75 * d), em.acima(3 * d)
    p.folga, p.t_tala, p.t_chapa, p.solda_alma = 6.0, lt._chapa(0.5 * d), 6.3, 5.0 / math.sqrt(2)
    linha = q.recuo + borda
    p.furos = lt.Furacao(d, posicoes=[(q.recuo + borda + i * entre, linha) for i in range(2)])
    p.altura_chapa, p.largura_chapa = entre + 2 * borda, linha + borda
    return p


def com_as_bordas(p: lt.Parametros, borda: float) -> lt.Parametros:
    """Na montagem, com os parafusos de outro diâmetro: os furos a `borda` das pontas da orelha e das chapas, e a orelha do tamanho que eles pedem."""
    if p.emenda.etapa != MONTAGEM or not p.furos.posicoes:
        return p
    livre = p.emenda.recuo + borda
    dx, dy = (max(livre - min(v[k] for v in p.furos.posicoes), 0.0) for k in (0, 1))
    furos = replace(p.furos, posicoes=[(x + dx, y + dy) for x, y in p.furos.posicoes])
    return replace(p, furos=furos, altura_chapa=max(p.altura_chapa, max(x for x, _ in furos.posicoes) - p.emenda.recuo + borda),
                   largura_chapa=max(p.largura_chapa, max(y for _, y in furos.posicoes) + borda))


def _sugerir_chapas(p: lt.Parametros, d_max: float) -> lt.Parametros:
    a, b, z0 = p.viga.secao, p.pilar.secao, em.desvio(p)
    cima, baixo, larg = max(a.h / 2, b.h / 2 + z0), max(a.h / 2, b.h / 2 - z0), 1000 * max(a.b, b.b)
    d, perna = _d(p, d_max), max(lig.perna_minima(16.0), math.floor(1000 * max(a.tw, b.tw)))
    p.solda_mesa = p.solda_alma = perna / math.sqrt(2)
    p.t_chapa = max(lt._chapa(0.8 * d), 16.0)
    borda, H = em.acima(1.75 * d), 1000 * (cima + baixo)
    fila = em.acima(H / 2 + perna + 0.9 * d + 2)
    p.placa_x, p.placa_y = 2 * (fila + borda), em.acima(larg + 2 * perna + 10)
    y = max(5.0 * math.floor((p.placa_y / 2 - borda) / 5 + 1e-9), em.acima(1.5 * d))
    p.placa_y = max(p.placa_y, 2 * (y + borda))
    p.furos = lt.Furacao(d, posicoes=[(k * y, z) for z in (-fila, fila) for k in (-1, 1)])
    return p
