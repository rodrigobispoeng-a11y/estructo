"""VI.11f6 (D-2936): os lances e o patamar da escada como lajes inclinadas dentro do pórtico em Modelo VI, como o TQS. Sem Qt.

Nos FOR00nnMSE.GRE da OBRA-7 e da OBRA-8 (TQS V22; no V26 ainda não lido) o lance é uma laje inclinada com a malha de 35 cm: as linhas do lance e as transversais
nas mesmas coordenadas da malha das lajes, mais uma faixa de 1/20 da malha em cada borda livre; as barras chegam aos nós da
laje ou da viga na ponta e, no meio da subida, aos nós do patamar, que não tem outro apoio. O peso e as cargas ficam nas barras
da própria escada, e o empuxo sai da análise do pórtico. Área ÷ 10 (o divisor vale para os lances e os patamares, não para as
outras lajes), inércia como a das lajes do pórtico e torção como a das lajes maciças; a transversal tem a torção da largura
medida na inclinação e, com a D-3879, os eixos dela seguem o plano do lance, com a inércia inteira nele. A ponta sobre uma viga é articulada na flexão (código 000010 nas barras do lance que saem dela), no EST-OP-ESCADA (V26) e na
OBRA-4; no patamar e nas lajes o lance é contínuo (D-3873). A linha que acaba dentro de um pilar apoia nele pela mola G11 das lajes (D-3874).

Aqui: cada grupo de lances lisos retos com os patamares soltos em que eles chegam (`escadas.patamares_soltos`) entra inteiro ou
não entra. Fica como antes (carga nas pontas, D-114, D-1428, D-3006), com aviso, o grupo com escada de outro tipo, com patamar que
não é retangular ou com uma ponta sem viga nem laje na cota dela. A grelha do pavimento não muda."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import escadas as ae
from estructo.analitico import grelha as gr
from estructo.analitico import rampas
from estructo.geometria import poligonos as pg
from estructo.geometria import secoes as sec
from estructo.geometria import solidos
from estructo.modelo import escadas as esc
from estructo.modelo import pavimento_tipo as pt

MOTIVO, MOTIVO_BORDA, MOTIVO_LIGACAO = "malha_da_escada", "borda_da_escada", "escada_no_apoio"
MOTIVO_PILAR = "escada_no_pilar"
TOL_NO = 2e-3             # m: nós iguais (a precisão da grelha, D-97)
JUNTO = 0.02              # m: a linha da malha a menos disto da borda é a própria borda; idem do nó do apoio
PERTO_DA_FACE = 0.05 + 1e-6      # m
FRACAO_DA_BORDA = 20      # a faixa na borda livre é a malha ÷ 20 (0,0175 m no FOR0014MSE.GRE)
ROTULA = (False, False, False, False, True, False)       # a flexão da laje, em torno do y local («000010» no .GRE)
CONJUNTOS = ("ELS", "ELU_horizontal", "ELU_vertical")


@dataclass
class Peca:
    """Um lance ou um patamar: retângulo em planta com a cota linear em `s`, a linha de subida."""
    elemento_id: str
    revisao: int
    nome: str
    planta: str
    ocorrencia: int
    u: tuple[float, float]                       # unitário da subida (no patamar, um dos lados)
    s: tuple[float, float]                       # m, na direção de `u`, coordenadas da planta
    t: tuple[float, float]                       # m, à esquerda de `u`
    z: tuple[float, float]                       # m, em s[0] e s[1]
    h: float
    lance: bool
    pontas: tuple = ()                           # do lance: (pé, topo)
    lados_com_lance: set = field(default_factory=set)       # do patamar: "s0", "s1", "t0", "t1"
    cantos: tuple = ()                           # do lance: ((t0, t1) no pé, (t0, t1) no topo) da malha (D-3943); vazio = `t`

    def ponto(self, s: float, t: float) -> tuple[float, float, float]:
        (ux, uy), (s0, s1), (z0, z1) = self.u, self.s, self.z
        return s * ux - t * uy, s * uy + t * ux, z0 + (z1 - z0) * (s - s0) / (s1 - s0)

    @property
    def normal(self) -> tuple[float, float, float]:
        """Unitário normal ao plano da peça, para cima."""
        sobe = (self.z[1] - self.z[0]) / (self.s[1] - self.s[0])
        r = math.hypot(1.0, sobe)
        return -self.u[0] * sobe / r, -self.u[1] * sobe / r, 1.0 / r

    @property
    def t_malha(self) -> tuple[float, float]:
        """A largura toda que a malha ocupa: a de `t`, mais o que o canto preso ao pilar abre."""
        return (min(c[0] for c in self.cantos), max(c[1] for c in self.cantos)) if self.cantos else self.t

    def bordas(self, s: float) -> tuple[float, float]:
        """(t0, t1) das bordas da malha na abscissa `s`: retas entre os cantos do pé e os do topo."""
        if not self.cantos:
            return self.t
        r = (s - self.s[0]) / (self.s[1] - self.s[0])
        return tuple(a + (b - a) * r for a, b in zip(*self.cantos))

    def trecho(self, t: float) -> tuple[float, float]:
        """(s0, s1) da linha `t` entre as bordas."""
        s0, s1 = self.s
        for k in (0, 1) if self.cantos else ():
            a, b, sinal = self.cantos[0][k], self.cantos[1][k], 1.0 if k == 0 else -1.0
            if (sinal * (t - a) >= -1e-9) != (sinal * (t - b) >= -1e-9):
                corte = self.s[0] + (self.s[1] - self.s[0]) * (t - a) / (b - a)
                s0, s1 = (corte, s1) if sinal * (t - a) < 0.0 else (s0, corte)
        return s0, s1

    @property
    def cosseno(self) -> float:
        return (self.s[1] - self.s[0]) / math.hypot(self.s[1] - self.s[0], self.z[1] - self.z[0])


@dataclass
class Grupo:
    pecas: list[Peca]
    motivo: str = ""             # por que fica fora do pórtico; vazio = entra


def _local(u, q) -> tuple[float, float]:
    return q[0] * u[0] + q[1] * u[1], -q[0] * u[1] + q[1] * u[0]


def grupos(edificio) -> list[Grupo]:
    """Os lances de todas as ocorrências, juntos com os patamares soltos em que chegam."""
    pontas, contornos = ae.patamares_por_planta(edificio)
    pavs = {p.id: p for p in edificio.pavimentos}
    por_lance: dict[tuple, dict] = defaultdict(dict)
    for p in pontas:
        por_lance[(p.pavimento_id, p.ocorrencia, p.escada_id)][p.ponta] = p
    patamares = {(*chave, laje_id): dados for chave, d in contornos.items() for laje_id, dados in d.items()}
    pai = {k: k for k in (*por_lance, *patamares)}

    def raiz(k):
        while pai[k] != k:
            k = pai[k]
        return k
    chegam: dict[tuple, list] = defaultdict(list)
    for k, p in ((k, p) for k, d in por_lance.items() for p in d.values()):
        for kp, (poli, z) in patamares.items():
            if abs(p.z - z) <= ae.TOL_PATAMAR_Z and ae._dist_poligono(poli, list(p.pontos)) <= ae.TOL_PATAMAR:
                chegam[kp].append(p)
                pai[raiz(k)] = raiz(kp)
    membros: dict[tuple, list] = defaultdict(list)
    for k in sorted(pai):
        membros[raiz(k)].append(k)
    saida = []
    for ks in membros.values():
        g = Grupo([])
        for k in ks:
            try:
                if k in por_lance:
                    g.pecas.append(_lance(edificio, pavs[k[0]], k, por_lance[k]))
                else:
                    g.pecas.append(_patamar(pavs[k[0]], k, patamares[k], chegam[k]))
            except _Fora as erro:
                g.motivo = g.motivo or str(erro)
                nome = next(x.nome for x in (*pavs[k[0]].escadas, *pavs[k[0]].lajes) if x.id == k[2])
                g.pecas.append(Peca(k[2], 0, nome, k[0], k[1], (1.0, 0.0), (0.0, 1.0), (0.0, 1.0), (0.0, 0.0), 0.0, k in por_lance))
        saida.append(g)
    return saida


class _Fora(ValueError):
    pass


def _lance(edificio, pav, chave, pontas) -> Peca:
    e = pt.ler(next(x for x in pav.escadas if x.id == chave[2]), pav.id, chave[1])
    if set(pontas) != {"pé", "topo"} or any(p.especial for p in pontas.values()) or esc.tipo(e) != "Lisa":
        raise _Fora(f"{e.nome} não é um lance liso e reto")
    pe, topo = pontas["pé"], pontas["topo"]
    u = tuple(map(float, esc.direcao(e)))
    ls = [[_local(u, q) for q in p.pontos] for p in (pe, topo)]
    s, t = [sum(q[0] for q in l) / 2 for l in ls], sorted(q[1] for q in ls[0])
    if s[1] - s[0] <= 0.05 or t[1] - t[0] <= 0.05 or topo.z - pe.z <= 0.0:
        raise _Fora(f"{e.nome} não sobe do pé ao topo")
    return Peca(chave[2], int(e.revisao), e.nome, chave[0], chave[1], u, tuple(s), tuple(t), (pe.z, topo.z), float(e.espessura), True, (pe, topo))


def _patamar(pav, chave, dados, chegam) -> Peca:
    from estructo.escadas_especiais import com_patamar as cp
    contorno, z = dados
    laje = pt.ler(next(x for x in pav.lajes if x.id == chave[2]), pav.id, chave[1])
    d = chegam[0].direcao
    giro = min((math.remainder(math.atan2(q[1] - p[1], q[0] - p[0]) - math.atan2(d[1], d[0]), math.pi / 2)
                for p, q in zip(contorno, contorno[1:] + contorno[:1]) if math.dist(p, q) > cp.TOL), key=abs)
    ang = math.atan2(d[1], d[0]) + giro
    u = (math.cos(ang), math.sin(ang))
    try:
        s0, s1, t0, t1 = cp._retangulo(contorno, u, laje.nome)
    except cp.SemConjunto as erro:
        raise _Fora(str(erro)) from None
    p = Peca(chave[2], int(laje.revisao), laje.nome, chave[0], chave[1], u, (s0, s1), (t0, t1), (z, z), float(laje.espessura), False)
    for ponta in chegam:
        ls = [_local(u, q) for q in ponta.pontos]
        ms, mt = sum(q[0] for q in ls) / 2, sum(q[1] for q in ls) / 2
        p.lados_com_lance.add(min((abs(ms - s0), "s0"), (abs(ms - s1), "s1"), (abs(mt - t0), "t0"), (abs(mt - t1), "t1"))[1])
    return p


def _linhas(a: float, b: float, e: float) -> list[float]:
    return [c for c in gr._linhas_de(a, b, 0.0, e) if c - a > JUNTO and b - c > JUNTO]


class _Apoios:
    """O que as pontas dos lances acham no pórtico: nós, vigas e lajes das grelhas que entraram nele."""

    def __init__(self, m, grelhas, mapas, projeto=None, edificio=None, criterio=None) -> None:
        self.m, self.mapas = m, mapas
        self.projeto, self.edificio, self.criterio, self._pilares = projeto, edificio, criterio, None
        self.grelhas = {(pav, oc, nv): g for pav, oc, nv, g in grelhas}
        self._vigas: dict[tuple, list] = {}

    def vigas(self, chave) -> list:
        if chave not in self._vigas:
            g = self.grelhas[chave]
            nos, secoes = {n.id: n for n in g.nos}, {s.id: dict(s.dimensoes) for s in g.secoes}
            self._vigas[chave] = [(b.origem[0].elemento_id, (nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y),
                                   (secoes[b.secao_id].get("b") or secoes[b.secao_id].get("bw") or 0.0) / 2)
                                  for b in g.barras if b.tipo == "grelha_viga" and b.origem and b.secao_id in secoes]
        return self._vigas[chave]

    def pilares(self) -> list:
        """(pilar, prismas dos lances dele) de todo o edifício."""
        if self._pilares is None:
            self._pilares = [(p, solidos.solidos_do_pilar(self.edificio, p)) for p in self.edificio.pilares if not getattr(p, "apoio_na_planta", False)]
        return self._pilares

    def lance_do_pilar(self, pilar, p: Peca) -> tuple[float, float]:
        """(L, Σ 1/L) dos lances do pilar na planta da peça, como nas molas da grelha (D-183): na planta repetida o pé-direito dos dois lados; nas
        outras o lance de baixo, em dobro se o pilar segue acima dela. Na mais baixa, onde o pilar nasce, o lance fictício da grelha
        (`grelha_lance_fundacao`), que a planta de fundação sem pé-direito também usa."""
        pav = next(x for x in self.edificio.pavimentos if x.id == p.planta)
        cotas = {(i.pavimento_id, i.indice): i.cota for i in self.edificio.instancias()}
        if cotas[(p.planta, p.ocorrencia)] <= min(cotas.values()) + TOL_NO or pav.pe_direito <= 0.0:
            L = float(self.criterio("grelha_lance_fundacao"))
            return L, 1.0 / L
        L = float(pav.pe_direito)
        if pav.repeticoes > 1:
            return L, 2.0 / L
        cota = cotas[(p.planta, p.ocorrencia)]
        segue = any(pr.z1 > cota + TOL_NO for outro, prismas in self.pilares() if outro is pilar for pr in prismas)
        return L, (2.0 if segue else 1.0) / L

    def canto_no_no(self, chave, q) -> tuple[float, float] | None:
        """D-3943: o nó da viga (eixo do pilar ou cruzamento com outra viga) que toma o canto `q` do lance. O contorno do lance no TQS é feito
        dos nós da planta: o canto sobre o eixo da viga e dentro do pilar é o nó do pilar (`tqs.ida_escadas._cruzamentos` faz igual na ida)."""
        eixo = next(((v, a, b) for v, a, b, _m in self.vigas(chave) if math.dist(a, b) > JUNTO and pg.distancia_ponto_segmento(q[:2], a, b) <= 0.01), None)
        if eixo is None:
            return None
        viga, a, b = eixo
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        ao_longo = lambda x: (x[0] - a[0]) * d[0] + (x[1] - a[1]) * d[1]                # noqa: E731
        fora = lambda x: abs((x[1] - a[1]) * d[0] - (x[0] - a[0]) * d[1])               # noqa: E731
        achados, s = [], ao_longo(q)
        for _pilar, prismas in self.pilares():
            for poli in (pr.contorno for pr in prismas if pr.z0 - TOL_NO <= q[2] <= pr.z1 + TOL_NO):
                c = pg.centroide(list(poli))
                if fora(c) <= 0.01 and abs(s - ao_longo(c)) <= max(abs(ao_longo(x) - ao_longo(c)) for x in poli) + 0.01:
                    achados.append(ao_longo(c))
        for outra, c, e, meia in self.vigas(chave):
            na_reta = [x for x in (c, e) if fora(x) <= 0.01]
            if outra != viga and len(na_reta) == 1 and abs(s - ao_longo(na_reta[0])) <= meia + 0.01:
                achados.append(ao_longo(na_reta[0]))
        if not achados:
            return None
        no = min(achados, key=lambda x: (abs(x - s), x))
        return a[0] + d[0] * no, a[1] + d[1] * no

    def fator_g11(self, no_pilar: str, v) -> float:
        from estructo.analitico.modelo_vi import _fator_g11
        return _fator_g11(self.projeto, self.edificio, self.m, SimpleNamespace(materiais=list(self.m.materiais.values())), no_pilar, v)

    def sob_viga(self, chave, q) -> tuple[float, str]:
        """(folga além da meia largura, viga) da viga mais perto do ponto em planta."""
        return min(((pg.distancia_ponto_segmento(q[:2], a, b) - meia, viga) for viga, a, b, meia in self.vigas(chave)), default=(math.inf, ""))

    def achar(self, chave, q, alcance: float):
        """("nó", id) no mesmo ponto; ("viga", id) sob o ponto; ("laje", nó mais perto até `alcance`); ou None."""
        if chave not in self.grelhas:
            return None
        da_laje = [(math.dist(q[:2], self.m.xyz(k)[:2]), k) for k in set(self.mapas.get(chave, {}).values())
                   if abs(self.m.xyz(k)[2] - q[2]) <= ae.TOL_PATAMAR_Z]
        d, no = min(da_laje, default=(math.inf, ""))
        if d <= JUNTO:
            return "nó", no
        folga, viga = self.sob_viga(chave, q)
        if folga <= 0.01 and self.m.barra_da_viga(viga, *q) is not None:
            return "viga", viga
        return ("laje", no) if d <= alcance else None


def incorporar(projeto, edificio, m, grelhas, mapas, criterio) -> dict:
    """Põe em `m` (`modelo_vi._Montagem`) as barras das escadas que cabem nele. Devolve {"cargas": {(planta, ocorrência, elemento):
    [(barra, comprimento, x, y)]}, "lances": {(escada, ocorrência)}}: onde vão as cargas e as pontas que saem das grelhas."""
    saida: dict = {"cargas": {}, "lances": set()}
    if criterio("portico_vi_escadas") < 0.5:
        return saida
    e = criterio("grelha_espacamento_macica")
    apoios = _Apoios(m, grelhas, mapas, projeto, edificio, criterio)
    fora = defaultdict(list)
    nos: dict[tuple, str] = {}
    pes: dict[str, tuple] = {}
    grupos_dentro: list[Grupo] = []
    for g in grupos(edificio):
        achados = {}
        if not g.motivo:
            g.motivo = _pontas_no_modelo(edificio, g, apoios, e, achados, criterio("portico_vi_escadas_canto_no_pilar") >= 0.5)
        if g.motivo:
            fora[g.motivo].append(g)
            continue
        grupos_dentro.append(g)
        malha = _Malha(m, apoios, criterio, e, achados, nos)
        for p in sorted(g.pecas, key=lambda p: p.lance):         # o patamar antes: o lance chega aos nós dele
            saida["cargas"][(p.planta, p.ocorrencia, p.elemento_id)] = malha.peca(p)
            if p.lance:
                saida["lances"].add((p.elemento_id, p.ocorrencia))
        pes.update(malha.pes_soltos)
    _ligar_bordas_do_pe(m, apoios, pes, e)
    if criterio("portico_vi_escadas_inercia_no_plano") >= 0.5:
        _area_dos_patamares(edificio, m, [p for g in grupos_dentro for p in g.pecas if p.lance], criterio("portico_vi_escadas_divisor_axial"))
    for motivo, gs in sorted(fora.items()):
        ocorrencias = defaultdict(set)
        for p in (p for g in gs for p in g.pecas if p.lance):
            ocorrencias[(p.elemento_id, p.nome)].add(p.ocorrencia)
        for (ident, nome), oc in ocorrencias.items():
            so = "" if not any(q == ident for q, _o in saida["lances"]) else f" (só na repetição {', '.join(map(str, sorted(oc)))})"
            m.aviso("VI-ESCADA-FORA", f"{nome}{so}: fora do pórtico, com a carga nas pontas como na grelha: {motivo}", ident)
    return saida


def _area_dos_patamares(edificio, m, lances: list[Peca], divisor: float) -> None:
    """D-3879: o patamar apoiado em viga ou pilar, que entra no pórtico pela grelha do piso auxiliar, tem nas barras a mesma área dividida do lance
    (0,00525 m² em 0,35 × 0,15 no FOR0004MSE.GRE da EST-SONDA-ESCADA-R2). É a laje de nível auxiliar em que a ponta de um lance chega."""
    pavimentos = {p.id: p for p in edificio.pavimentos}
    patamares = set()
    for ponta in (q for p in lances for q in p.pontas):
        if ponta.grelha is None or not ponta.grelha[2]:
            continue
        planta, ocorrencia, nivel = ponta.grelha
        for x in pavimentos[planta].lajes:
            r = pt.ler(x, planta, ocorrencia)
            if rampas._nivel(r) == nivel and any(ae._dist_poligono(c, list(ponta.pontos)) <= ae.TOL_PATAMAR for c in rampas._partes(r)):
                patamares.add((x.id, ocorrencia))
    for barras in (m.novas, m.barras) if patamares and divisor != 1.0 else ():
        for i, b in enumerate(barras):
            o = b.origem[0] if b.origem else None
            if b.tipo == "grelha_laje" and o is not None and o.motivo != MOTIVO and (o.elemento_id, o.ocorrencia) in patamares:
                barras[i] = replace(b, modificadores=tuple((c, (f[0] / divisor, *f[1:])) for c, f in b.modificadores))


def _ligar_bordas_do_pe(m, apoios: _Apoios, pes: dict, e: float) -> None:
    """FOR0014MSE.GRE, barra 21987: a borda livre do lance que sobe do pavimento, sem nó no pé, vai por um RIGID ao nó mais perto dele
    (0,28 m); a que cai no mesmo ponto da borda do lance que chega fica só com ela, e a do topo fica solta."""
    barras = defaultdict(int)
    for b in m.novas:
        barras[b.no_i] += 1
        barras[b.no_j] += 1
    for ident, (p, chave) in sorted(pes.items()):
        if barras[ident] != 1:
            continue
        q = m.nos[ident]
        d, alvo = min(((math.dist((q.x, q.y), m.xyz(k)[:2]), k) for k in set(apoios.mapas.get(chave, {}).values())
                       if abs(m.xyz(k)[2] - q.z) <= ae.TOL_PATAMAR_Z), default=(math.inf, ""))
        if d <= 1.5 * e:
            m.elo(alvo, ident, ct.OrigemAnalitica(p.elemento_id, p.revisao, "trecho_rigido", None, p.ocorrencia, 1, MOTIVO_LIGACAO), MOTIVO_LIGACAO)


def _pontas_no_modelo(edificio, g: Grupo, apoios: _Apoios, e: float, achados: dict, nos_da_planta: bool = False) -> str:
    """Preenche {(peça, ponta, t): apoio} das pontas fora do patamar; devolve o motivo quando uma não acha apoio."""
    patamares = [p for p in g.pecas if not p.lance]
    for p in g.pecas:
        if nos_da_planta and p.lance:
            cantos = []
            for k, ponta in enumerate(p.pontas):
                chave = None if any(_no_patamar(q, p, k) for q in patamares) else rampas.grelha_da_ponta(edificio, ponta)
                presos = [apoios.canto_no_no(chave, p.ponto(p.s[k], t)) if chave in apoios.grelhas else None for t in p.t]
                cantos.append(tuple(t if q is None else _local(p.u, q)[1] for t, q in zip(p.t, presos)))
            if any(c != p.t for c in cantos) and all(c[1] - c[0] > 0.05 for c in cantos):
                p.cantos = tuple(cantos)
        for k, ponta in enumerate(p.pontas):
            if any(_no_patamar(q, p, k) for q in patamares):
                continue
            chave = rampas.grelha_da_ponta(edificio, ponta)
            ts = [t for t in _linhas(*p.t_malha, e) if p.trecho(t)[k] == p.s[k]]
            alvos = {t: apoios.achar(chave, p.ponto(p.s[k], t), 1.5 * e) for t in ts} if chave else {}
            if not ts:
                return f"{p.nome} é estreito demais para ter uma linha da malha"
            if any(alvos.get(t) is None for t in ts):
                return f"o {ponta.ponta} de {p.nome} não chega a viga nem laje do pórtico na cota {ponta.z:.3f} m".replace(".", ",")
            achados.update({(id(p), k, t): (chave, a) for t, a in alvos.items()})
    return ""


def _no_patamar(patamar: Peca, lance: Peca, k: int) -> bool:
    ponta = lance.pontas[k]
    (s0, s1), (t0, t1) = patamar.s, patamar.t
    poli = [patamar.ponto(s, t)[:2] for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
    return abs(ponta.z - patamar.z[0]) <= ae.TOL_PATAMAR_Z and ae._dist_poligono(poli, list(ponta.pontos)) <= ae.TOL_PATAMAR


class _Malha:
    """As barras de um grupo, com os nós dos patamares guardados para os lances."""

    def __init__(self, m, apoios: _Apoios, criterio, e: float, achados: dict, coordenadas: dict) -> None:
        self.coordenadas = coordenadas                            # (x, y, z) → nó, de todas as escadas
        # D-3877: a faixa da borda livre só existe na planta que tem laje nervurada ou treliçada (1, como o TQS); 0 nunca, 2 sempre
        regra = criterio("portico_vi_escadas_faixa_da_borda")
        self.plantas_com_faixa = {p.id for p in apoios.edificio.pavimentos if regra >= 1.5 or (
            regra >= 0.5 and any(x.tipo in ("Nervurada", "Treliçada") for x in p.lajes))}
        self.pes_soltos: dict[str, tuple] = {}                    # borda sem nó no pé → (lance, grelha)
        self.m, self.apoios, self.e, self.achados = m, apoios, e, achados
        self.fa = 1.0 / criterio("portico_vi_escadas_divisor_axial")
        self.fj = 1.0 / criterio("grelha_divisor_torcao_lajes")
        self.f = criterio("inercia_lajes")
        self.plano_inteiro = criterio("portico_vi_escadas_inercia_no_plano") >= 0.5                # D-3879
        self.articula = criterio("portico_vi_escadas_articuladas_na_viga") >= 0.5
        self.na_viga: set[tuple[int, str]] = set()                 # (peça, nó) das pontas sobre viga: giro solto (D-3873)
        self.nos: dict[str, tuple[float, float, float]] = {}       # os do patamar
        self.no_pilar = criterio("portico_vi_escadas_no_pilar") >= 0.5
        plastica = criterio("grelha_ponta_plastificada_pilar_g11") >= 0.5 and criterio("grelha_plastifica_lajes_pilar") >= 0.5
        self.c_ponta = max(0.0, criterio("grelha_comprimento_plastificado_pilar")) if plastica else 0.0
        self.div_ponta = max(1.0, criterio("grelha_divisor_plastificacao"))
        self.g11 = (criterio("grelha_g11_fator_espessura"), criterio("grelha_g11_divisor_rotacao"), criterio("grelha_g11_divisor_z"))
        self._materiais: dict[tuple, str] = {}

    def material(self, p: Peca) -> str:
        """O concreto das lajes (sem elas, das vigas) da planta da peça; planta sem grelha, o da primeira que tiver."""
        chave = (p.planta, p.ocorrencia)
        if chave not in self._materiais:
            grelhas = sorted(self.apoios.grelhas.items(), key=lambda kv: kv[0][:2] != chave)
            self._materiais[chave] = next(b.material_id for da_planta in (True, False) for tipo in ("grelha_laje", "grelha_viga")
                                          for c, g in grelhas if (c[:2] == chave) == da_planta for b in g.barras if b.tipo == tipo)
        return self._materiais[chave]

    def _origem(self, p: Peca, papel: str, motivo: str):
        return ct.OrigemAnalitica(p.elemento_id, p.revisao, papel, None, p.ocorrencia, 1, motivo)

    def no(self, p: Peca, s: float, t: float) -> str:
        x, y, z = map(ct.arred, p.ponto(s, t))
        if (x, y, z) in self.coordenadas:
            return self.coordenadas[(x, y, z)]
        ident = self.coordenadas[(x, y, z)] = ct.id_curto("N", "escada", p.elemento_id, p.ocorrencia, x, y, z)
        if ident not in self.m.nos:
            self.m.nos[ident] = ct.NoAnalitico(ident, x, y, z, (True,) * 6, "1", p.planta, p.ocorrencia, (self._origem(p, "no", MOTIVO),))
        return ident

    def ponta(self, p: Peca, k: int, t: float, borda: bool) -> str:
        """O nó da linha `t` na ponta `k`: o do patamar, o da viga ou o da laje. A borda fica no nó da laje do apoio que cai no mesmo ponto; sem
        ele fica solta, como no TQS."""
        q = p.ponto(p.s[k], t)
        d, perto = min(((math.dist(q[:2], x[:2]) if abs(q[2] - x[2]) <= ae.TOL_PATAMAR_Z else math.inf, i) for i, x in self.nos.items()),
                       default=(math.inf, ""))
        if d <= JUNTO:
            return perto
        if borda:
            chave = next((c for (i, kk, _t), (c, _a) in self.achados.items() if i == id(p) and kk == k), None)
            apoio = self.apoios.achar(chave, q, 0.0)
            if apoio is not None and apoio[0] == "nó":
                return self._sobre_a_viga(p, chave, q, apoio[1])
            solto = self.no(p, p.s[k], t)
            if k == 0 and chave is not None:
                self.pes_soltos[solto] = (p, chave)
            return solto
        if (id(p), k, t) not in self.achados:                       # no patamar, fora das linhas dele
            novo = self.no(p, p.s[k], t)
            self.m.elo(perto, novo, self._origem(p, "trecho_rigido", MOTIVO_LIGACAO), MOTIVO_LIGACAO)
            return novo
        chave, (tipo, alvo) = self.achados[(id(p), k, t)]
        if tipo == "nó":
            return self._sobre_a_viga(p, chave, q, alvo)
        if tipo == "viga":
            n = ct.NoAnalitico("escada|" + ct.id_curto("N", p.elemento_id, p.ocorrencia, k, t), *map(ct.arred, q), (True,) * 6, "1", p.planta,
                               p.ocorrencia, (self._origem(p, "no", MOTIVO),))
            return self._sobre_a_viga(p, chave, q, self.m.no_na_viga(n, alvo, chave))
        novo = self.no(p, p.s[k], t)
        self.m.elo(alvo, novo, self._origem(p, "trecho_rigido", MOTIVO_LIGACAO), MOTIVO_LIGACAO)
        return novo

    def _sobre_a_viga(self, p: Peca, chave, q, no: str) -> str:
        if self.apoios.sob_viga(chave, q)[0] <= 0.01:
            self.na_viga.add((id(p), no))
        return no

    def _face_do_pilar(self, p: Peca, ao_longo: bool, c: float, fim: float, dentro: float):
        """(coordenada da face, corda, pilar, nó dele) quando a linha `c` da malha acaba em `fim` dentro de um pilar (ou na face dele) que passa pela
        cota dela; None sem pilar, ou se ele chega à linha vizinha (`dentro`)."""
        ponto = (lambda x: p.ponto(x, c)) if ao_longo else (lambda x: p.ponto(c, x))
        q, sinal = ponto(fim), 1.0 if fim > dentro else -1.0
        a = ponto(fim + sinal)
        d = (a[0] - q[0], a[1] - q[1])
        for pilar, prismas in self.apoios.pilares():
            poli = next((pr.contorno for pr in prismas if pr.z0 - TOL_NO <= q[2] <= pr.z1 + TOL_NO), None)
            if poli is None:
                continue
            trecho = next(((t0, t1) for t0, t1 in gr._dentro(q[:2], d, list(poli), borda=True) if t0 <= TOL_NO and t1 > JUNTO), None)
            if trecho is None:
                continue
            face = fim + sinal * trecho[0]
            no = self.m.no_do_pilar(pilar.id, SimpleNamespace(x=q[0], y=q[1], z=q[2]))
            if no is not None and sinal * (face - dentro) > JUNTO:
                return face, trecho[1] - trecho[0], pilar, no[0]
        return None

    def _ligar_ao_pilar(self, p: Peca, no: str, ao_longo: bool, sinal: float, corda: float, pilar, no_pilar: str) -> None:
        """D-3874: a linha que entra no pilar apoia nele pela mola G11 das lajes (D-186, D-1972), com a espessura da peça e o pé-direito da planta."""
        from estructo.analitico.modelo_vi import coeficientes_g11
        fator, g_rot, g_z = self.g11
        b, d = self.e, min(corda, fator * p.h)
        L, soma = self.apoios.lance_do_pilar(pilar, p)
        t = tuple(sinal * x for x in (p.u if ao_longo else (-p.u[1], p.u[0])))
        coef = coeficientes_g11(*t, b, d, L, g_rot / (soma * L), g_z)
        material = self.material(p)
        origem = ct.OrigemAnalitica(p.elemento_id, p.revisao, "apoio", None, p.ocorrencia, 1, MOTIVO_PILAR)
        v = ct.Vinculo(ct.id_curto("V", no), no, (False,) * 6, (), "1", False, (origem,),
                       ct.MolaLigacao("G11: linha da escada no pilar (D-3874)", 1.0, g_rot, False, g_z, coef, material))
        if not self.m.ligacao_g11(no_pilar, no, v, ("escada", p.elemento_id, p.ocorrencia), self.apoios.fator_g11(no_pilar, v),
                                  rampa=sinal * (p.z[1] - p.z[0]) / (p.s[1] - p.s[0]) if ao_longo else 0.0):
            self.m.elo(no_pilar, no, origem, MOTIVO_PILAR)

    def secao(self, b: float, h: float) -> str:
        ident = ct.id_curto("S", "retangular", ct.arred(b), ct.arred(h))
        if ident not in self.m.secoes:
            pr = sec.propriedades("retangular", {"b": b, "h": h})
            self.m.secoes[ident] = ct.SecaoAnalitica(ident, "Retangular", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, pr.j, pr.j_aproximado,
                                                     (("b", ct.arred(b)), ("h", ct.arred(h))))
        return ident

    def barra(self, p: Peca, ni: str, nj: str, b: float, motivo: str, torcao: float = 1.0, longa: bool = False, divisor: float = 1.0):
        if ni == nj:
            return None
        a, c = self.m.xyz(ni), self.m.xyz(nj)
        ident = ct.id_curto("B", "escada", p.elemento_id, p.ocorrencia, ni, nj)
        fs = {c_: 1.0 if c_ == "ELS" else self.f for c_ in CONJUNTOS}
        transversal = self.plano_inteiro and p.lance and not longa
        inclina = 1.0 / p.cosseno**3 if transversal else 1.0
        mods = tuple((c_, (self.fa, f / divisor, inclina if self.plano_inteiro else f, self.fj * torcao)) for c_, f in fs.items())
        soltas = [ROTULA if longa and self.articula and (id(p), n) in self.na_viga else (False,) * 6 for n in (ni, nj)]
        self.m.novas.append(ct.BarraAnalitica(ident, "grelha_laje", ni, nj, p.normal if transversal else (0.0, 0.0, 1.0),
                                              self.secao(b, p.h), self.material(p), self.m.barras[0].formulacao if self.m.barras else "euler_bernoulli", *soltas,
                                              None, None, None, None, mods, "", (self._origem(p, "barra", motivo),), ct.arred(b)))
        return ident, math.dist(a, c), (a[0] + c[0]) / 2, (a[1] + c[1]) / 2

    def _faces(self, p: Peca, ss: list[float], ts: list[float]) -> dict:
        """{(s, t) da ponta de uma linha: (s, t) da face do pilar onde ela acaba}, com a ligação ao pilar já feita. No lance as transversais e, com o
        canto preso ao pilar (D-3943), as longitudinais que chegam à viga dentro dele; as outras chegam à viga ou ao patamar."""
        if not self.no_pilar:
            return {}
        s0, s1 = p.s
        pontas = []
        for s in ss:
            t0, t1 = p.bordas(s)
            dentro = [t for t in ts if t0 < t < t1] or [(t0 + t1) / 2]
            pontas += [(False, s, t0, dentro[0]), (False, s, t1, dentro[-1])]
        if p.cantos:
            pontas += [(True, t, p.s[k], ss[-k]) for t in ts for k in (0, 1)
                       if p.cantos[k] != p.t and p.trecho(t)[k] == p.s[k] and (id(p), k, t) in self.achados]
        if not p.lance:
            pontas += [(True, t, fim, viz) for t in ts for fim, viz, lado in ((s0, ss[0], "s0"), (s1, ss[-1], "s1")) if lado not in p.lados_com_lance]
        faces = {}
        for ao_longo, c, fim, viz in pontas:
            achada = self._face_do_pilar(p, ao_longo, c, fim, viz)
            if achada is not None:
                face, corda, pilar, no_pilar = achada
                st = (face, c) if ao_longo else (c, face)
                faces[(fim, c) if ao_longo else (c, fim)] = st
                no = self.no(p, *st)
                if p.lance and ao_longo:
                    self.na_viga.add((id(p), no))                # articulada na face, como na viga (código 000010)
                self._ligar_ao_pilar(p, no, ao_longo, 1.0 if fim > viz else -1.0, corda, pilar, no_pilar)
        return faces

    def peca(self, p: Peca) -> list[tuple]:
        """Barras da peça; devolve as que levam a carga (sem as faixas das bordas)."""
        (s0, s1), (t0, t1) = p.s, p.t
        ss, ts = _linhas(s0, s1, self.e) or [(s0 + s1) / 2], _linhas(*p.t_malha, self.e) or [(t0 + t1) / 2]
        faixa = self.e / FRACAO_DA_BORDA
        com_faixa = p.planta in self.plantas_com_faixa               # D-3877
        bordas_t = [t for t, lado in ((t0, "t0"), (t1, "t1")) if com_faixa and lado not in p.lados_com_lance]
        bordas_s = [] if p.lance or not com_faixa else [s for s, lado in ((s0, "s0"), (s1, "s1")) if lado not in p.lados_com_lance]
        def cruzam(c: float, ao_longo: bool) -> list[float]:
            """Onde a linha `c` tem nó: nas pontas dela e nas linhas da outra direção."""
            a, b = p.trecho(c) if ao_longo else p.bordas(c)
            return [a, *(x for x in (ss if ao_longo else ts) if a + TOL_NO < x < b - TOL_NO), b]
        nos: dict[tuple, str] = {}
        faces = self._faces(p, ss, ts)
        # a linha a até 5 cm da face não cruza a que entra no pilar (nó 374 do FOR0004MSE.GRE: x = 2,80, com a face do P7 em 2,85)
        pulados = {(s, t) for (s_, t_), (sf, tf) in faces.items() for s in ss for t in ts
                   if (s == s_ and abs(t - tf) <= PERTO_DA_FACE) or (t == t_ and abs(s - sf) <= PERTO_DA_FACE)}

        def no(s, t):
            if (s, t) not in nos:
                k = 0 if s == s0 else 1 if s == s1 else None
                if (s, t) in faces:
                    nos[(s, t)] = self.no(p, *faces[(s, t)])
                else:
                    nos[(s, t)] = self.ponta(p, k, t, t in (t0, t1) or t in p.bordas(s)) if p.lance and k is not None else self.no(p, s, t)
            return nos[(s, t)]
        b_i = self.e / p.cosseno
        torcao = sec.propriedades("retangular", {"b": b_i, "h": p.h}).j / sec.propriedades("retangular", {"b": self.e, "h": p.h}).j
        feitas = []
        for linhas, ao_longo, bordas in ((ts, True, bordas_t), (ss, False, bordas_s)):
            for c in (*linhas, *bordas):
                borda = c in bordas
                lado = (t0, t1).index(c) if borda and ao_longo else None         # a faixa segue a borda da malha, inclinada com o canto preso (D-3943)
                pontos = [s0, *(x for x in ss if s0 + TOL_NO < x < s1 - TOL_NO), s1] if lado is not None else cruzam(c, ao_longo)
                pontos = [x for x in pontos if ((x, c) if ao_longo else (c, x)) not in pulados]
                pontas = {}
                if not borda and self.c_ponta > 0.0 and not (p.lance and ao_longo):
                    for k, x in ((0, pontos[0]), (-1, pontos[-1])):
                        if (st := faces.get((x, c) if ao_longo else (c, x))) is not None:
                            pontas[k] = st[0 if ao_longo else 1] + (self.c_ponta if k == 0 else -self.c_ponta)
                    pontos = [pontos[0], *([pontas[0]] if 0 in pontas else []), *pontos[1:-1], *([pontas[-1]] if -1 in pontas else []), pontos[-1]]
                for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
                    ni, nj = (no(a, p.bordas(a)[lado]), no(b, p.bordas(b)[lado])) if lado is not None else (no(a, c), no(b, c)) if ao_longo else (no(c, a), no(c, b))
                    plastica = (i == 0 and 0 in pontas) or (i == len(pontos) - 2 and -1 in pontas)
                    feita = self.barra(p, ni, nj, faixa if borda else self.e, MOTIVO_BORDA if borda else MOTIVO, 1.0 if ao_longo or borda else torcao, ao_longo,
                                       self.div_ponta if plastica else 1.0)
                    if feita is not None and not borda:
                        feitas.append(feita)
        if not p.lance:
            self.nos.update({i: self.m.xyz(i) for i in nos.values()})
        return feitas


# --------------------------------------------------------------------------------------------------------------- as cargas
def cargas(projeto, edificio, plano: dict, casos: set[str]) -> list[ct.CargaBarra]:
    """O total de cada caso de cada peça (o do somatório) nas barras dela, por metro de barra, variando linearmente na planta para
    que a resultante fique no centro da peça."""
    from estructo.analitico import cargas as cg
    saida, somas = [], {}
    pecas = {(p.planta, p.ocorrencia, p.elemento_id): p for g in grupos(edificio) for p in g.pecas} if plano["cargas"] else {}
    for chave, barras in sorted(plano["cargas"].items()):
        planta = chave[:2]
        if planta not in somas:
            somas[planta] = cg._totais_da_planta(projeto, edificio, planta)
        p = pecas[chave]
        cx, cy, _z = p.ponto(sum(p.s) / 2, sum(p.t) / 2)
        w = _pesos(barras, cx, cy)
        for caso in cg._casos_com_total(somas[planta], p.elemento_id):
            total = somas[planta].get((p.elemento_id, caso), 0.0)
            if total == 0.0 or caso not in casos:
                continue
            origem = (ct.OrigemAnalitica(p.elemento_id, p.revisao, "carga", None, p.ocorrencia, 1, cg.MOTIVO.get(caso, "cargas_lancadas")),)
            saida += [ct.CargaBarra(ct.id_curto("Q", "escada", caso, b[0]), caso, b[0], (0.0, 0.0, -total * wi), origem) for b, wi in zip(barras, w)]
    return saida


def _pesos(barras, cx: float, cy: float) -> list[float]:
    """1/m por barra: Σ w·L = 1 e o centro de Σ w·L em (cx; cy), com w linear em planta."""
    L = np.array([b[1] for b in barras])
    A = np.array([[1.0, b[2] - cx, b[3] - cy] for b in barras])
    c = np.linalg.lstsq(A.T @ (A * L[:, None]), np.array([1.0, 0.0, 0.0]), rcond=None)[0]
    w = A @ c
    if (w < 0.0).any():
        w = np.full(len(L), 1.0 / L.sum())
    return [float(x) for x in w]


def sem_as_pontas(snap: ct.AnalysisSnapshot, lances: set) -> ct.AnalysisSnapshot:
    """O snapshot sem as cargas que as pontas dos lances do pórtico (`lances`: {(escada, ocorrência)}) davam às barras e aos nós."""
    if not lances:
        return snap

    def fica(c) -> bool:
        return not (c.origem and (c.origem[0].elemento_id, c.origem[0].ocorrencia) in lances)
    return replace(snap, cargas=tuple(c for c in snap.cargas if fica(c)),
                   cargas_concentradas=tuple(c for c in snap.cargas_concentradas if fica(c)),
                   cargas_nodais=tuple(c for c in snap.cargas_nodais if fica(c)))
