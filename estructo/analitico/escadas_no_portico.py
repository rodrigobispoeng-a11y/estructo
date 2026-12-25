"""VI.11f6 (D-2936): os lances e o patamar da escada como lajes inclinadas dentro do pórtico em Modelo VI, como o TQS. Sem Qt.

Nos FOR00nnMSE.GRE da OBRA-7 e da OBRA-8 (TQS V22; no V26 ainda não lido) o lance é uma laje inclinada com a malha de 35 cm: as linhas do lance e as transversais
nas mesmas coordenadas da malha das lajes, mais uma faixa de 1/20 da malha em cada borda livre; as barras chegam aos nós da
laje ou da viga na ponta e, no meio da subida, aos nós do patamar, que não tem outro apoio. O peso e as cargas ficam nas barras
da própria escada, e o empuxo sai da análise do pórtico. Área ÷ 10 (o divisor vale para os lances e os patamares, não para as
outras lajes), inércia como a das lajes do pórtico e torção como a das lajes maciças; a transversal tem a torção da largura
medida na inclinação.

Aqui: cada grupo de lances lisos retos com os patamares soltos em que eles chegam (`escadas.patamares_soltos`) entra inteiro ou
não entra. Fica como antes (carga nas pontas, D-114, D-1428, D-3006), com aviso, o grupo com escada de outro tipo, com patamar que
não é retangular ou com uma ponta sem viga nem laje na cota dela. A grelha do pavimento não muda."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import escadas as ae
from estructo.analitico import grelha as gr
from estructo.analitico import rampas
from estructo.geometria import poligonos as pg
from estructo.geometria import secoes as sec
from estructo.modelo import escadas as esc
from estructo.modelo import pavimento_tipo as pt

MOTIVO, MOTIVO_BORDA, MOTIVO_LIGACAO = "malha_da_escada", "borda_da_escada", "escada_no_apoio"
TOL_NO = 2e-3             # m: nós iguais (a precisão da grelha, D-97)
JUNTO = 0.02              # m: a linha da malha a menos disto da borda é a própria borda; idem do nó do apoio
FRACAO_DA_BORDA = 20      # a faixa na borda livre é a malha ÷ 20 (0,0175 m no FOR0014MSE.GRE)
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

    def ponto(self, s: float, t: float) -> tuple[float, float, float]:
        (ux, uy), (s0, s1), (z0, z1) = self.u, self.s, self.z
        return s * ux - t * uy, s * uy + t * ux, z0 + (z1 - z0) * (s - s0) / (s1 - s0)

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

    def __init__(self, m, grelhas, mapas) -> None:
        self.m, self.mapas = m, mapas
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

    def achar(self, chave, q, alcance: float):
        """("nó", id) no mesmo ponto; ("viga", id) sob o ponto; ("laje", nó mais perto até `alcance`); ou None."""
        if chave not in self.grelhas:
            return None
        da_laje = [(math.dist(q[:2], self.m.xyz(k)[:2]), k) for k in set(self.mapas.get(chave, {}).values())
                   if abs(self.m.xyz(k)[2] - q[2]) <= ae.TOL_PATAMAR_Z]
        d, no = min(da_laje, default=(math.inf, ""))
        if d <= JUNTO:
            return "nó", no
        sob = [(pg.distancia_ponto_segmento(q[:2], a, b) - meia, viga) for viga, a, b, meia in self.vigas(chave)]
        folga, viga = min(sob, default=(math.inf, ""))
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
    apoios = _Apoios(m, grelhas, mapas)
    fora = defaultdict(list)
    nos: dict[tuple, str] = {}
    pes: dict[str, tuple] = {}
    for g in grupos(edificio):
        achados = {}
        if not g.motivo:
            g.motivo = _pontas_no_modelo(edificio, g, apoios, e, achados)
        if g.motivo:
            fora[g.motivo].append(g)
            continue
        malha = _Malha(m, apoios, criterio, e, achados, nos)
        for p in sorted(g.pecas, key=lambda p: p.lance):         # o patamar antes: o lance chega aos nós dele
            saida["cargas"][(p.planta, p.ocorrencia, p.elemento_id)] = malha.peca(p)
            if p.lance:
                saida["lances"].add((p.elemento_id, p.ocorrencia))
        pes.update(malha.pes_soltos)
    _ligar_bordas_do_pe(m, apoios, pes, e)
    for motivo, gs in sorted(fora.items()):
        ocorrencias = defaultdict(set)
        for p in (p for g in gs for p in g.pecas if p.lance):
            ocorrencias[(p.elemento_id, p.nome)].add(p.ocorrencia)
        for (ident, nome), oc in ocorrencias.items():
            so = "" if not any(q == ident for q, _o in saida["lances"]) else f" (só na repetição {', '.join(map(str, sorted(oc)))})"
            m.aviso("VI-ESCADA-FORA", f"{nome}{so}: fora do pórtico, com a carga nas pontas como na grelha: {motivo}", ident)
    return saida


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


def _pontas_no_modelo(edificio, g: Grupo, apoios: _Apoios, e: float, achados: dict) -> str:
    """Preenche {(peça, ponta, t): apoio} das pontas fora do patamar; devolve o motivo quando uma não acha apoio."""
    patamares = [p for p in g.pecas if not p.lance]
    for p in g.pecas:
        for k, ponta in enumerate(p.pontas):
            if any(_no_patamar(q, p, k) for q in patamares):
                continue
            chave = rampas.grelha_da_ponta(edificio, ponta)
            ts = _linhas(*p.t, e)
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
        self.pes_soltos: dict[str, tuple] = {}                    # borda sem nó no pé → (lance, grelha)
        self.m, self.apoios, self.e, self.achados = m, apoios, e, achados
        self.fa = 1.0 / criterio("portico_vi_escadas_divisor_axial")
        self.fj = 1.0 / criterio("grelha_divisor_torcao_lajes")
        self.f = criterio("inercia_lajes")
        self.nos: dict[str, tuple[float, float, float]] = {}       # os do patamar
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
                return apoio[1]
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
            return alvo
        if tipo == "viga":
            n = ct.NoAnalitico("escada|" + ct.id_curto("N", p.elemento_id, p.ocorrencia, k, t), *map(ct.arred, q), (True,) * 6, "1", p.planta,
                               p.ocorrencia, (self._origem(p, "no", MOTIVO),))
            return self.m.no_na_viga(n, alvo, chave)
        novo = self.no(p, p.s[k], t)
        self.m.elo(alvo, novo, self._origem(p, "trecho_rigido", MOTIVO_LIGACAO), MOTIVO_LIGACAO)
        return novo

    def secao(self, b: float, h: float) -> str:
        ident = ct.id_curto("S", "retangular", ct.arred(b), ct.arred(h))
        if ident not in self.m.secoes:
            pr = sec.propriedades("retangular", {"b": b, "h": h})
            self.m.secoes[ident] = ct.SecaoAnalitica(ident, "Retangular", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, pr.j, pr.j_aproximado,
                                                     (("b", ct.arred(b)), ("h", ct.arred(h))))
        return ident

    def barra(self, p: Peca, ni: str, nj: str, b: float, motivo: str, torcao: float = 1.0):
        if ni == nj:
            return None
        a, c = self.m.xyz(ni), self.m.xyz(nj)
        ident = ct.id_curto("B", "escada", p.elemento_id, p.ocorrencia, ni, nj)
        mods = tuple((c_, (self.fa, *((1.0, 1.0) if c_ == "ELS" else (self.f, self.f)), self.fj * torcao)) for c_ in CONJUNTOS)
        self.m.novas.append(ct.BarraAnalitica(ident, "grelha_laje", ni, nj, (0.0, 0.0, 1.0), self.secao(b, p.h), self.material(p),
                                              self.m.barras[0].formulacao if self.m.barras else "euler_bernoulli", (False,) * 6, (False,) * 6,
                                              None, None, None, None, mods, "", (self._origem(p, "barra", motivo),), ct.arred(b)))
        return ident, math.dist(a, c), (a[0] + c[0]) / 2, (a[1] + c[1]) / 2

    def peca(self, p: Peca) -> list[tuple]:
        """Barras da peça; devolve as que levam a carga (sem as faixas das bordas)."""
        (s0, s1), (t0, t1) = p.s, p.t
        ss, ts = _linhas(s0, s1, self.e) or [(s0 + s1) / 2], _linhas(t0, t1, self.e) or [(t0 + t1) / 2]
        faixa = self.e / FRACAO_DA_BORDA
        bordas_t = [t for t, lado in ((t0, "t0"), (t1, "t1")) if lado not in p.lados_com_lance]
        bordas_s = [] if p.lance else [s for s, lado in ((s0, "s0"), (s1, "s1")) if lado not in p.lados_com_lance]
        todos_s, todos_t = [s0, *ss, s1], [t0, *ts, t1]
        nos: dict[tuple, str] = {}

        def no(s, t):
            if (s, t) not in nos:
                k = 0 if s == s0 else 1 if s == s1 else None
                nos[(s, t)] = self.ponta(p, k, t, t in (t0, t1)) if p.lance and k is not None else self.no(p, s, t)
            return nos[(s, t)]
        b_i = self.e / p.cosseno
        torcao = sec.propriedades("retangular", {"b": b_i, "h": p.h}).j / sec.propriedades("retangular", {"b": self.e, "h": p.h}).j
        feitas = []
        for linhas, outras, ao_longo, bordas in ((ts, todos_s, True, bordas_t), (ss, todos_t, False, bordas_s)):
            for c in (*linhas, *bordas):
                borda = c in bordas
                for a, b in zip(outras, outras[1:]):
                    ni, nj = (no(a, c), no(b, c)) if ao_longo else (no(c, a), no(c, b))
                    feita = self.barra(p, ni, nj, faixa if borda else self.e, MOTIVO_BORDA if borda else MOTIVO, 1.0 if ao_longo or borda else torcao)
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
