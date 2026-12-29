"""As barras de aço em qualquer posição (`edificio.barras_metalicas`) no pórtico (MET.20c2, D-3074). Sem Qt.

Cada barra vai de nó a nó pelo eixo lançado. A ponta que cai no pilar, na viga ou noutra barra liga ao nó dele, com braço rígido
quando o nó não está no ponto lançado; a viga e o pilar ganham nó onde a barra chega no meio do vão. Duas barras que só se cruzam
também se ligam, salvo o contraventamento e o tirante, que passam um pelo outro, e as peças secundárias da MET.20e (corrente, longarina,
montante de fechamento e mão-francesa), que só se ligam pelas pontas. As que passam uma por cima da outra com as faces encostadas também se ligam (D-4164).

No perfil curvo (AS.4c) as abscissas correm pelo arco, e a barra se parte em trechos retos.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace
from functools import cached_property
from itertools import product

import numpy as np

from estructo.analitico import aco
from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos
from estructo.criterios.catalogo.metalicas import EXCENTRICIDADE
from estructo.geometria import poligonos as pg
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao, pilares_trelicados, prumos_da_fundacao
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.perfis_metalicos import na_altura, perfil
from estructo.modelo import requadros_na_planta as rp

MOTIVO = "barra_metalica"
MOTIVO_DO_NO = "no_metalico"
SEM_CRUZAR = bm.PASSAM
BANZOS = ("Banzo", "Banzo inferior")
# D-3148: o que chega ao meio do montante de fechamento e da longarina; o resto passa ao lado (a tesoura do oitão não se apoia neles)
CHEGAM_AO_FECHAMENTO = (*bm.PASSAM, bm.LONGARINA, bm.CORRENTE, bm.OMBREIRA, "Barra", "Terça")
FOLGA = 0.02                 # m: pontos a até isto são o mesmo nó
NO_TOPO = 0.05                       # m, entre as faces de cima do requadro do piso e da viga
PEDACOS = 8                  # AS.4b: quantos trechos de seção constante, pelo menos, na barra de altura variável, e retos, na curva
NO_ARCO = 0.001              # m: até onde a linha partida se afasta do arco, para achar o que cruza com ele
CURTA = 0.05                 # m: não se parte viga nem barra a menos disto da ponta
_ROTULA = (False, False, False, False, True, True)
_LIVRE = (False,) * 6
_GIRO = (False, False, False, False, True, False)          # a ponta da viga do pavimento: só o giro no plano vertical dela, como em `portico.ROTULA_Y`
ARTICULADA = (True, True, True, False, False, False)       # as restrições do nó articulado (MET.20g)
# D-3148, furo oblongo: o topo do montante de fechamento não segura carga vertical, e uma ponta da longarina corre ao longo dela (as duas,
# na que as correntes inclinadas seguram), para o fechamento não trabalhar como contraventamento da parede
_DESLIZA = (True, False, False, False, True, True)


def _soma(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _menos(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _em(a, b, s):
    n = math.dist(a, b)
    return tuple(x + (y - x) * s / n for x, y in zip(a, b))


def _partida(b) -> list:
    """Os vértices da linha da barra, com a curva partida até ficar a `NO_ARCO` do arco."""
    arco = bm.arco(b)
    if arco is None:
        return [b.inicio, b.fim]
    return arco.pontos(math.ceil(arco.abertura / (2 * math.acos(max(0.0, 1.0 - NO_ARCO / arco.raio)))))


def _abscissa(p, a, b) -> float:
    """Da projeção de p na reta de a a b, limitada ao trecho."""
    n = math.dist(a, b)
    return min(n, max(0.0, sum(u * v for u, v in zip(_menos(p, a), _menos(b, a))) / n))


def _mais_perto(a, b, c, d) -> tuple[float, float, float] | None:
    """(abscissa em ab, abscissa em cd, distância) entre as retas; None nas paralelas (Ericson, *Real-Time Collision
    Detection*, 5.1.9)."""
    u, v, w = _menos(b, a), _menos(d, c), _menos(a, c)
    uu, vv, uv = (sum(x * y for x, y in zip(p, q)) for p, q in ((u, u), (v, v), (u, v)))
    uw, vw = (sum(x * y for x, y in zip(p, w)) for p in (u, v))
    det = uu * vv - uv * uv
    if det <= 1e-9 * uu * vv:
        return None
    s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
    if not (0.0 <= s <= 1.0 and 0.0 <= t <= 1.0):
        return None
    s, t = s * math.sqrt(uu), t * math.sqrt(vv)
    return s, t, math.dist(_em(a, b, s), _em(c, d, t))


class BarrasSoltas:
    """`preparar` antes dos pilares, que ganham as cotas de ligação; `ligar` com os pilares e as vigas já no pórtico."""

    def __init__(self, gerador) -> None:
        self.g = gerador
        from estructo.modelo.perfis_metalicos import catalogo
        self.barras = [b for b in sorted(gerador.ed.barras_metalicas, key=ordem_estavel)
                       if b.perfil in catalogo() and b.comprimento >= bm.COMPRIMENTO_MINIMO and b.funcao not in bm.FORA_DO_PORTICO]          # D-3633
        self.cortes: dict[str, list[float]] = {b.id: [0.0, bm.desenvolvimento(b)] for b in self.barras}
        self.no_pilar: dict[tuple[str, float], tuple[str, float]] = {}
        self.guardados = [n for n in sorted(gerador.ed.nos_metalicos, key=ordem_estavel) if n.conta_na_analise]       # MET.20g
        self.no_no_pilar: dict[str, tuple[str, float]] = {}
        self.encostadas: list[tuple[object, float, object, float]] = []          # D-4164: (barra, abscissa, barra, abscissa)
        self.na_mesa: dict[tuple[str, float], tuple[object, float]] = {}         # ponta da mão-francesa, do requadro ou da peça que chega na viga do patamar → (a barra em que chega, abscissa)

    def _corte(self, barra, s: float) -> float:
        """A abscissa do nó da barra em `s`: a de um que já existe ali perto ou uma nova."""
        cortes = self.cortes[barra.id]
        perto = min(cortes, key=lambda c: abs(c - s))
        if abs(perto - s) <= CURTA:
            return perto
        cortes.append(ct.arred(s))
        return cortes[-1]

    # --- antes dos pilares ------------------------------------------------------------------------------------------
    def preparar(self) -> None:
        if not self.barras and not self.guardados:
            return
        if self.barras:
            self._entre_barras()
        cotas = [i.cota for i in self.g.instancias]
        for b in self.barras:
            for n in self.guardados:
                s = bm.abscissa_de(b, n.ponto)
                if math.dist(n.ponto, bm.ponto_em(b, s)) <= FOLGA:
                    self._corte(b, s)
            if b.funcao == bm.PILAR and abs(b.fim[2] - b.inicio[2]) > CURTA:          # o vento de cada piso precisa de um nó
                for z in cotas:
                    if min(b.inicio[2], b.fim[2]) < z < max(b.inicio[2], b.fim[2]):
                        self._corte(b, (z - b.inicio[2]) / (b.fim[2] - b.inicio[2]) * b.comprimento)
        from estructo.geometria.solidos import solidos_do_pilar
        for pilar in sorted(self.g.ed.pilares, key=ordem_estavel):
            prismas = sorted(solidos_do_pilar(self.g.ed, pilar), key=lambda p: p.z0)
            for b in self._perto_do_pilar(prismas):
                self._no_pilar(b, pilar, prismas)
            for n in self.guardados:
                prisma = next((p for p in prismas if p.z0 - FOLGA <= n.ponto[2] <= p.z1 + FOLGA
                               and pg.ponto_no_poligono(n.ponto[:2], _alargado(p.contorno, FOLGA)) != pg.FORA), None)
                if prisma is not None and n.id not in self.no_no_pilar:
                    z = ct.arred(next((c for c in (prisma.z0, prisma.z1) if abs(c - n.ponto[2]) <= CURTA), n.ponto[2]))
                    self.no_no_pilar[n.id] = (pilar.id, z)
                    if z not in self.g._cotas_escada[pilar.id]:
                        self.g._cotas_escada[pilar.id].append(z)

    def _entre_barras(self) -> None:
        linhas, caixas = self._linhas, self._caixas
        for i, p in enumerate(self.barras):
            perto = ((caixas[i + 1:, :3] <= caixas[i, 3:] + FOLGA) & (caixas[i + 1:, 3:] >= caixas[i, :3] - FOLGA)).all(axis=1)
            for j in (i + 1 + int(k) for k in np.flatnonzero(perto)):
                q = self.barras[j]
                for um, outro in ((p, q), (q, p)):           # a ponta de uma no meio da outra
                    if outro.funcao in bm.FECHAMENTO and um.funcao not in CHEGAM_AO_FECHAMENTO or \
                            outro.funcao in bm.PASSAM and um.funcao in bm.SECUNDARIAS:             # a corrente que cai no cruzamento do X
                        continue
                    for ponta in (um.inicio, um.fim):
                        s = bm.abscissa_de(outro, ponta)
                        if math.dist(ponta, bm.ponto_em(outro, s)) <= FOLGA:
                            self._corte(outro, s)
                if p.funcao in bm.NAO_CRUZAM or q.funcao in bm.NAO_CRUZAM:
                    continue
                for a, b in zip(linhas[i], linhas[i][1:]):
                    for c, d in zip(linhas[j], linhas[j][1:]):
                        achado = _mais_perto(a, b, c, d)
                        if achado is not None and achado[2] <= FOLGA:
                            self._corte(p, bm.abscissa_de(p, _em(a, b, achado[0])))
                            self._corte(q, bm.abscissa_de(q, _em(c, d, achado[1])))
        self._nas_mesas()
        self._no_patamar()
        self._face_com_face()

    def _no_patamar(self) -> None:
        """AS.11 (D-4340): na escada em L ou em U, as longarinas, as travessas e os pilaretes ligam-se ao eixo da viga do patamar por braço rígido. No canto, a
        viga do lado e o pilarete, que a tampa solda nas duas, vão para o mesmo nó, na ponta da viga da frente ou de trás."""
        from estructo.modelo.macros_escada_giro import no_patamar
        por_id = {b.id: b for b in self.barras}
        for (ident, ponta), (viga, canto) in no_patamar(self.g.ed).items():
            if ident in por_id and viga in por_id:
                b, v = por_id[ident], por_id[viga]
                s = bm.abscissa_de(v, b.fim if ponta else b.inicio)
                s = self._corte(v, (0.0 if 2 * s < v.comprimento else v.comprimento) if canto else s)
                self.na_mesa[(ident, bm.desenvolvimento(b) if ponta else 0.0)] = self.na_mesa.get((viga, s), (v, s))

    def _face_com_face(self) -> None:
        """D-4164: a peça que passa por cima da outra, com as faces encostadas no meio das duas, liga ali por braço rígido, do eixo de uma ao da outra.
        Só entre perfis retos de seção constante."""
        barras = [b for b in self.barras if b.funcao not in bm.NAO_CRUZAM and not perfil(b.perfil).alturas and bm.arco(b) is None]
        if len(barras) < 2:
            return
        eixos = [bm.eixo_montado(b) for b in barras]
        quadros = [bm.eixos_locais(b.inicio, b.fim, b.angulo)[1:] for b in barras]
        meias = [(perfil(b.perfil).b / 2000, perfil(b.perfil).h / 2000) for b in barras]
        redondas = [perfil(b.perfil).forma == "TC" for b in barras]
        pontas, alcance = np.array(eixos), np.array([math.hypot(*m) for m in meias])[:, None]
        lo, hi = pontas.min(1) - alcance, pontas.max(1) + alcance
        for i in range(len(barras) - 1):
            for k in np.flatnonzero(((lo[i + 1:] <= hi[i] + FOLGA) & (hi[i + 1:] >= lo[i] - FOLGA)).all(1)):
                j = i + 1 + int(k)
                achado = _mais_perto(*eixos[i], *eixos[j])
                if achado is None or achado[2] <= FOLGA:
                    continue
                n = [(y - x) / achado[2] for x, y in zip(_em(*eixos[i], achado[0]), _em(*eixos[j], achado[1]))]
                cheio = sum(meias[q][0] if redondas[q] else sum(m * abs(sum(x * y for x, y in zip(n, e))) for m, e in zip(meias[q], quadros[q])) for q in (i, j))
                if abs(achado[2] - cheio) > FOLGA:               # nem afastadas nem uma dentro da outra
                    continue
                p, q = barras[i], barras[j]
                s, r = achado[0] - p.ponta_inicio, achado[1] - q.ponta_inicio
                if CURTA < s < p.comprimento - CURTA and CURTA < r < q.comprimento - CURTA:
                    self.encostadas.append((p, self._corte(p, s), q, self._corte(q, r)))

    def _juntar_encostadas(self, nos) -> None:
        """Um nó só para as duas peças encostadas; o que já era do pilar ou da viga fica, e o livre passa para ele. As que outra peça já une ficam com ela."""
        do_no, das_barras, juntas = defaultdict(set), {b.id: {nos[(b.id, x)] for x in self.cortes[b.id]} for b in self.barras} if self.encostadas else {}, []
        for chave, no in nos.items():
            do_no[no].add(chave)
        for p, s, q, r in self.encostadas:
            fica, sai = nos[(p.id, s)], nos[(q.id, r)]
            if sai not in self.livres:
                fica, sai = sai, fica
            if fica == sai or sai not in self.livres or das_barras[p.id] & das_barras[q.id]:
                continue                                     # já ligadas em outro ponto, ou as duas presas ao que as sustenta
            if any(fica in das_barras[i] for i, _x in do_no[sai]):
                continue                                     # o calço que vai de uma à outra leva a carga
            for chave in do_no.pop(sai):
                nos[chave] = fica
                do_no[fica].add(chave)
                das_barras[chave[0]] = das_barras[chave[0]] - {sai} | {fica}
            juntas.append(f"{p.nome} e {q.nome}")
            del self.livres[sai], self.g.nos[sai]
        if juntas:
            self.g.aviso("K2-ENCOSTADAS", f"{len(juntas)} cruzamento(s) de barras com as faces encostadas, ligados por braço rígido (D-4164): {', '.join(juntas[:8])}"
                         f"{'…' if len(juntas) > 8 else ''}", self.encostadas[0][0].id)

    def _nas_mesas(self) -> None:
        """D-3149: a mão-francesa que chega à mesa de baixo da viga de alma cheia liga ao eixo dela por braço rígido."""
        cheias = [b for b in self.barras if b.funcao == "Viga de cobertura"]

        def longe(b, x: float) -> tuple[float, bool]:        # da ponta ao eixo do perfil, e se ela está na altura dele
            t = bm.fracao(b, x)
            d = math.dist(ponta, _soma(bm.ponto_em(b, x), bm.deslocamento(b, t)))
            return d, d <= na_altura(perfil(b.perfil), t).h / 2000 + FOLGA
        for m in self.barras if cheias else ():
            if m.funcao != bm.MAO:
                continue
            ponta, s = (m.inicio, 0.0) if m.inicio[2] < m.fim[2] else (m.fim, m.comprimento)
            perto = [(d, k, x) for k, b in enumerate(cheias) for x in (bm.abscissa_de(b, ponta),) for d, dentro in (longe(b, x),) if dentro]
            if perto:
                _d, k, x = min(perto)
                self.na_mesa[(m.id, s)] = (cheias[k], self._corte(cheias[k], x))
        self._do_requadro()

    def _do_requadro(self) -> None:
        """D-3741 e AS.9s: o requadro do piso tem a face de cima na da viga em que chega, e não o eixo: braço rígido na altura."""
        for m in self.barras:
            if m.funcao != bm.REQUADRO:
                continue
            for ponta, s in ((m.inicio, 0.0), (m.fim, m.comprimento)):
                perto = []
                for k, b in enumerate(self.barras):
                    if b is m or b.funcao in bm.PASSAM:
                        continue
                    q = _em(b.inicio, b.fim, x := _abscissa(ponta, b.inicio, b.fim))
                    if b.funcao == bm.REQUADRO and min(math.dist(q, b.inicio), math.dist(q, b.fim)) <= FOLGA:
                        continue                             # a ponta do requadro do vão do outro lado da viga: cada uma se liga à viga
                    meia, minha = (perfil(y.perfil).h / 2000 for y in (b, m))
                    if math.dist(ponta[:2], q[:2]) <= FOLGA and (abs(ponta[2] - q[2]) <= meia + FOLGA or abs(ponta[2] + minha - q[2] - meia) <= NO_TOPO):
                        perto.append((math.dist(ponta, q), k, x))
                if perto and min(perto)[0] > FOLGA:          # mais perto que isto, já é o mesmo nó
                    _d, k, x = min(perto)
                    self.na_mesa[(m.id, s)] = (self.barras[k], self._corte(self.barras[k], x))

    @cached_property
    def _linhas(self) -> list:
        return [_partida(b) for b in self.barras]

    @cached_property
    def _caixas(self) -> np.ndarray:
        """(barras, 6): os menores e os maiores x, y e z de cada uma, com o arco da curva."""
        return np.array([[*map(min, *q), *map(max, *q)] for q in self._linhas]).reshape(-1, 6)

    def _perto_do_pilar(self, prismas) -> list:
        """As barras com a caixa encostada na do pilar, na ordem delas: numa treliça lida do IFC são poucas de milhares."""
        if not prismas or not self.barras:
            return []
        xy = np.array([c for p in prismas for c in p.contorno], float)[:, :2]
        lo = (*(xy.min(0) - 2 * FOLGA), min(p.z0 for p in prismas) - 2 * FOLGA)
        hi = (*(xy.max(0) + 2 * FOLGA), max(p.z1 for p in prismas) + 2 * FOLGA)
        return [self.barras[k] for k in np.flatnonzero((self._caixas[:, :3] <= hi).all(1) & (self._caixas[:, 3:] >= lo).all(1))]

    def _no_pilar(self, b, pilar, prismas) -> None:
        cruza, linha = b.funcao not in bm.NAO_CRUZAM or b.funcao == bm.LONGARINA, _partida(b)
        for prisma in prismas:
            centro = pg.centroide(prisma.contorno)
            contorno = _alargado(prisma.contorno, FOLGA)
            abscissas = [0.0, bm.desenvolvimento(b)]
            if cruza and math.dist(b.inicio[:2], b.fim[:2]) > pg.TOL:
                for p, q in zip(linha, linha[1:]):
                    u = _menos(q[:2], p[:2])
                    t = sum(x * y for x, y in zip(_menos(centro, p[:2]), u)) / max(sum(x * x for x in u), pg.TOL ** 2)
                    if 0.0 < t < 1.0:
                        abscissas.append(bm.abscissa_de(b, _em(p, q, t * math.dist(p, q))))
            for s in abscissas:
                p = bm.ponto_em(b, s)
                if not prisma.z0 - FOLGA <= p[2] <= prisma.z1 + FOLGA or pg.ponto_no_poligono(p[:2], contorno) == pg.FORA:
                    continue
                s = self._corte(b, s)
                if (b.id, s) in self.no_pilar:
                    continue
                z = bm.ponto_em(b, s)[2]
                z = next((c for c in (prisma.z0, prisma.z1) if abs(c - z) <= CURTA), z)
                z = next((c for c in self.g._cotas_escada[pilar.id] if abs(c - z) <= FOLGA), z)            # o pilar não se parte em pedaço de milímetro
                self.no_pilar[(b.id, s)] = (pilar.id, ct.arred(z))
                if ct.arred(z) not in self.g._cotas_escada[pilar.id]:
                    self.g._cotas_escada[pilar.id].append(ct.arred(z))

    # --- depois dos pilares e das vigas -----------------------------------------------------------------------------
    def ligar(self) -> None:
        if not self.barras and not self.guardados:
            return
        g = self.g
        self.livres: dict[str, None] = {}
        self._grade: dict[tuple, list[tuple[int, str]]] = defaultdict(list)          # os nós livres por célula de 2 × FOLGA
        self.vigas = self._medidas_das_vigas()
        self._trechos = _TrechosDeViga(self._das_vigas())
        for b in self.barras:
            if b.funcao not in bm.NAO_CRUZAM:
                self._cruzar_vigas(b)
        self._receber_vigas()
        for b in self.barras:                                # por último, para nenhuma ligação ir para a ponta de um transpasse
            for s in (s for trecho in bm.trechos_duplos(b) for s in trecho):
                if min(abs(c - s) for c in self.cortes[b.id]) > FOLGA:
                    self.cortes[b.id].append(ct.arred(s))
        inteiras = {b.id for b in self.barras if len(self.cortes[b.id]) == 2}                # sem outra peça entre as pontas
        self._partir_variaveis()
        inst = {i.pavimento_id: i for i in reversed(g.instancias)}
        nos = {}
        for b in self.barras:
            planta = bm.pavimento_da_barra(g.ed, b)
            for s in sorted(self.cortes[b.id]):
                if (b.id, s) not in self.na_mesa:
                    nos[(b.id, s)] = self._no(b, s, planta, inst[planta].indice)
        nos.update((ponta, nos[(viga.id, s)]) for ponta, (viga, s) in self.na_mesa.items())
        self._juntar_encostadas(nos)
        self._apoiar_vigas(nos)
        usos = defaultdict(list)                             # nó → (barra, ponta, articulada) das barras soltas
        for b in self.barras:
            cortes = sorted(self.cortes[b.id])
            for s in cortes:
                usos[nos[(b.id, s)]].append((b.id, s, s == cortes[0] and b.articulada_inicio or s == cortes[-1] and b.articulada_fim))
        outros = {n for x in g.barras for n in (x.no_i, x.no_j)}
        self._fundacoes(nos)
        self._apoiar(nos, self._dos_nos(nos))
        self._molas(usos)
        rotulada = {b.id: b.articulada_inicio and b.articulada_fim for b in self.barras}
        presas = set()                                       # nó só de barras articuladas: uma delas segura o giro dele
        for no, quem in usos.items():
            if no not in outros and no not in self.no_chao and all(a for _b, _s, a in quem):
                # de preferência a que está engastada na outra ponta ou passa inteira por outro nó: a terça articulada nas duas giraria com o nó
                usadas = {i for i, _s in presas}
                presas.add(min(quem, key=lambda q: (rotulada[q[0]] and q[0] in inteiras, q[0] in usadas))[:2])
        # a diagonal com outra peça ligada entre as pontas tem de levar a carga dela: não afrouxa
        # os nós das correntes que não são nem horizontais nem de prumo
        seguros = {nos[(b.id, s)] for b in self.barras if b.funcao == bm.CORRENTE and 0.05 < abs(b.fim[2] - b.inicio[2]) / b.comprimento < 0.95 for s in self.cortes[b.id]}
        em_x = {i for i, j in bm.pares_em_x(g.ed).items() if i in inteiras and j in inteiras}
        excentricas = EXCENTRICIDADE in g.par and g.p(EXCENTRICIDADE) >= 0.5
        from estructo.modelo.encosto_longarinas import do_edificio
        from estructo.modelo.macros_escada_giro import presas_no_edificio
        no_edificio = presas_no_edificio(g.ed)
        por_fora = do_edificio(g.ed) if excentricas else []
        if por_fora:                                         # D-3585
            nomes = {c.id: c.nome for c in g.ed.conjuntos_metalicos}
            maior = max(p.face + p.altura / 2 for p in por_fora)
            g.aviso("K2-LONGARINA-FORA", f"{', '.join(dict.fromkeys(nomes[p.macro] for p in por_fora))}: longarinas por fora dos pilares; o peso da parede "
                    f"chega a até {f'{100 * maior:.0f}'} cm do eixo deles e dá momento no pilar (hipótese D-3585)", por_fora[0].macro)
        for b in self.barras:
            cortes = sorted(self.cortes[b.id])
            rotula_i = rotula_j = _ROTULA
            if b.funcao == bm.MONTANTE:
                rotula_i, rotula_j = (_ROTULA, _DESLIZA) if b.inicio[2] < b.fim[2] else (_DESLIZA, _ROTULA)
            elif b.funcao == bm.LONGARINA and b.articulada_inicio:
                rotula_i, rotula_j = _DESLIZA if any(nos[(b.id, s)] in seguros for s in cortes[1:-1]) else _ROTULA, _DESLIZA
            if b.id in no_edificio:                          # D-4348: a chapa da ponta não segura o giro em torno do eixo da viga
                rotula_i = rotula_j = (False, False, False, True, True, True)
            pecas = bm.pecas_da_linha(b)
            variavel = bool(perfil(b.perfil).alturas)

            def no_eixo(s, b=b):                             # MET.32 (D-3390): da linha ao eixo do perfil
                p = bm.ponto_em(b, s)
                return _soma(p, bm.deslocamento(b, bm.fracao(b, s))) if excentricas else p
            for s0, s1 in zip(cortes, cortes[1:]):
                ni, nj = nos[(b.id, s0)], nos[(b.id, s1)]
                off_i, off_j = (g.offset(n, _menos(p, g.xyz(n)), "eixo_barra", p, "barra_fora_do_no")
                                for n, p in ((ni, no_eixo(s0)), (nj, no_eixo(s1))))
                perfis = _perfis_no_trecho(pecas, s0, s1)
                solta_i = s0 == cortes[0] and (b.articulada_inicio or ni in self.pe_articulado) and (b.id, s0) not in presas
                solta_j = s1 == cortes[-1] and (b.articulada_fim or nj in self.pe_articulado) and (b.id, s1) not in presas
                antes = len(g.barras)
                g.barra("portico", ni, nj, bm.eixos_em(b, (s0 + s1) / 2)[2],
                        g.secao_de_aco(perfis[0], ct.arred(bm.fracao(b, (s0 + s1) / 2)) if variavel else None), g.material_do_aco(),
                        [ct.OrigemAnalitica(b.id, b.revisao, "barra", (ct.arred(s0), ct.arred(s1)), 1, 1, MOTIVO)],
                        lib_i=rotula_i if solta_i else _LIVRE, lib_j=rotula_j if solta_j else _LIVRE, off_i=off_i, off_j=off_j,
                        modificadores=aco.MEIA_AREA if b.id in em_x else
                        aco.perfis_juntos(perfis))
                if b.semirrigidas and len(g.barras) > antes:
                    self._molas_das_ligacoes(b, s0 == cortes[0] and not solta_i, s1 == cortes[-1] and not solta_j)

    def _molas_das_ligacoes(self, b, no_inicio: bool, no_fim: bool) -> None:
        """MET.43 (D-4490): as molas das ligações semirrígidas nas pontas da última barra criada, que é de `b`."""
        g, L, campos = self.g, bm.desenvolvimento(b), {}
        for vale, lado, campo in ((no_inicio, "inicio", "articulacao_i"), (no_fim, "fim", "articulacao_j")):
            if vale and (m := bm.mola_na_ponta(b, lado)):
                campos[campo] = (ct.arred(g._fator_da_ligacao(-1, m["sj"], L)), 0.0 if m.get("lateral_livre") else 1.0, 1.0, 1.0, ct.arred(L))  # noqa: SLF001
        if campos:
            g.barras[-1] = replace(g.barras[-1], **campos)

    def _fundacoes(self, nos) -> None:
        """Os pés de barra que a fundação conta como pilar: o do banzo do pilar treliçado (D-3146) e o do prumo (D-3430)."""
        ed = self.g.ed
        pes = [(b, q) for q in pilares_trelicados(ed)[0] for b in q.banzos] + [(q.barras[0], q) for q in prumos_da_fundacao(ed)]
        valem = {p.id for p in pilares_da_fundacao(ed)} if pes else set()
        self.pilar_do_pe = {}                                # nó → o pilar metálico
        for b, q in pes:
            if q.id in valem:
                self.pilar_do_pe[nos[(b.id, 0.0 if b.inicio[2] <= b.fim[2] else b.comprimento)]] = q
        self.com_fundacao = {i for pav in ed.pavimentos for f in (*pav.blocos, *pav.sapatas, *pav.tubuloes) for i in f.pilares} if pes else set()

    def _na_fundacao(self, no: str) -> tuple:
        """A origem que leva a reação do apoio ao pilar metálico da fundação."""
        q = self.pilar_do_pe.get(no)
        return () if q is None else (ct.OrigemAnalitica(q.id, 0, "apoio", None, 1, 1, ct.BASE_TRELICADO),)

    def _tem_fundacao(self, no: str) -> bool:
        return no in self.pilar_do_pe and self.pilar_do_pe[no].id in self.com_fundacao

    def _dos_nos(self, nos) -> set[str]:
        """O nó do pórtico de cada nó guardado (MET.20g), com o vínculo externo dele. Devolve os que não levam o apoio automático."""
        g, definidos, sem_base = self.g, {}, []
        presos = {v.no: v for v in g.vinculos}
        for n in self.guardados:
            perto = min(((math.dist(n.ponto, bm.ponto_em(b, s)), nos[(b.id, s)]) for b in self.barras for s in self.cortes[b.id]),
                        default=(math.inf, ""))
            no = perto[1] if perto[0] <= CURTA + FOLGA else g._nos_pilar_escada.get(self.no_no_pilar.get(n.id)) or self._no_da_viga(n.ponto)
            if no is None:
                g.erro("K2-NO-SOLTO", f"nó {n.nome}: tem vínculo ou carga e nenhuma peça passa por ele", n.id)
                continue
            origem = ct.OrigemAnalitica(n.id, n.revisao, "no", None, 1, 1, MOTIVO_DO_NO)
            if origem not in g.nos[no]["origem"]:
                g.nos[no]["origem"].append(origem)
            if n.presos is None:
                continue
            if no in presos:
                g.aviso("K2-NO-NO-APOIO", f"nó {n.nome}: já é a base de um pilar, e vale o apoio do pilar; o vínculo do nó não foi usado", n.id)
                continue
            if definidos.setdefault(no, n.presos) != n.presos:
                g.erro("K2-NO-REPETIDO", f"nó {n.nome}: outro nó no mesmo lugar tem vínculo diferente", n.id)
                continue
            if any(n.presos) and no not in {v.no for v in g.vinculos}:
                if not self._tem_fundacao(no):
                    sem_base.append(n.nome)
                g.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, n.presos, (), "", False,
                                             (ct.OrigemAnalitica(n.id, n.revisao, "apoio", None, 1, 1, MOTIVO_DO_NO), *self._na_fundacao(no))))
        if sem_base:
            g.aviso("K2-BASE-DO-NO", f"{', '.join(sem_base[:8])}{'…' if len(sem_base) > 8 else ''}: apoio do nó, sem sapata nem bloco "
                    "(hipótese D-3142)", self.guardados[0].id)
        self.giro_preso = {no for no, p in definidos.items() if all(p[3:])}
        return set(definidos)

    def _apoiar(self, nos, definidos) -> None:
        """D-3142: a ponta que chega ao nível mais baixo do edifício sem pilar da planta é base, como a do banzo e a do prumo: apoio fixo, com o
        giro solto pela rótula da barra. O contraventamento não vira apoio: sem pilar no pé dele, falta peça."""
        g, base, nomes = self.g, min((i.cota for i in self.g.instancias), default=0.0), []
        self.no_chao: set[str] = set(self.giro_preso)
        for b in self.barras:
            if b.funcao in SEM_CRUZAR:
                continue
            for s, p in ((0.0, b.inicio), (bm.desenvolvimento(b), b.fim)):
                no = nos[(b.id, s)]
                if no in self.livres and no not in self.no_chao and no not in definidos and abs(p[2] - base) <= FOLGA:
                    self.no_chao.add(no)
                    origens = (ct.OrigemAnalitica(b.id, b.revisao, "apoio", None, 1, 1, MOTIVO), *self._na_fundacao(no))
                    if not self._tem_fundacao(no):
                        nomes.append(b.nome)
                    g.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, (True,) * 6, (), "", False, origens))
        if nomes:
            g.aviso("K2-BASE-DA-BARRA", f"{', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}: base apoiada no nível mais baixo, sem sapata nem "
                    "bloco (hipótese D-3142)", self.barras[0].id)

    def _molas(self, usos) -> None:
        """D-3550: as molas da fundação lançada no pé das barras. Os pés do pilar treliçado se ligam por braços rígidos a um apoio só, no centro deles; no pé
        com o nó articulado, a rótula passa à ponta da barra e a fundação resiste ao giro. Vale o vínculo personalizado do nó, com aviso."""
        g = self.g
        self.pe_articulado: set[str] = set()
        pes: dict[str, list[str]] = defaultdict(list)
        for no, q in self.pilar_do_pe.items():
            if self._tem_fundacao(no):
                pes[q.id].append(no)
        if not pes or not round(g.p("portico_molas_dos_blocos")):
            return
        nomes, apoio = {q.id: q.nome for q in self.pilar_do_pe.values()}, {v.no: v for v in g.vinculos}
        com_momento = {n.id for n in self.guardados if any(any(c.momento) for c in n.cargas)}

        def rotula(no) -> bool:
            """Se o nó articulado vale o mesmo com a rótula na barra: uma só chega engastada e não há momento aplicado nele."""
            return sum(not solta for _b, _s, solta in usos[no]) <= 1 and not any(o.elemento_id in com_momento for o in g.nos[no]["origem"])
        fora = {i for i, nos in pes.items() for no in nos if no not in apoio or apoio[no].restricoes != (True,) * 6
                and not (apoio[no].restricoes == ARTICULADA and rotula(no))}
        for pav in g.ed.pavimentos:
            for f in (*pav.blocos, *pav.sapatas, *pav.tubuloes):
                quem = [nomes[i] for i in f.pilares if i in fora]
                if quem:
                    g.fundacoes_metalicas.discard(f.id)
                    g.aviso(molas_blocos.CODIGO, f"{f.nome}: sem as molas da sondagem; vale o vínculo informado no nó de {', '.join(quem)} (hipótese D-3550)", f.id)
                    fora.update(i for i in f.pilares if i in pes)
        engaste = {no for i, nos in pes.items() if i not in fora for no in nos}
        self.pe_articulado = {no for no in engaste if apoio[no].restricoes == ARTICULADA}
        self.no_chao |= engaste
        g.vinculos = [replace(v, restricoes=(True,) * 6) if v.no in self.pe_articulado else v for v in g.vinculos]
        for i, nos in pes.items():
            if len(nos) > 1 and i not in fora:
                self._no_centro(i, nos)
        metalicos = {p.id: p for p in pilares_da_fundacao(g.ed) if p.id in pes and p.id not in fora}
        g.blocos_com_varios_pilares(metalicos)
        molas_blocos.aplicar(g, metalicos)
        com_mola = {o.elemento_id for v in g.vinculos if "UZ" in dict(v.molas) for o in v.origem}
        fixos = [nomes[i] for i in pes if i not in com_mola]
        if fixos:
            g.aviso("K2-BASE-SEM-MOLA", f"{', '.join(fixos[:8])}{'…' if len(fixos) > 8 else ''}: base fixa no pórtico, sem as molas do solo "
                    "(hipótese D-3146)", self.barras[0].id)

    def _no_centro(self, pilar: str, nos: list[str]) -> None:
        """Um apoio só para os pés `nos` do pilar treliçado, no centro deles."""
        g, primeiro = self.g, self.g.nos[nos[0]]
        centro = g.no(*(sum(g.xyz(n)[k] for n in nos) / len(nos) for k in range(3)), primeiro["planta_id"], primeiro["ocorrencia"],
                      ct.OrigemAnalitica(pilar, 0, "no", None, 1, 1, ct.BASE_TRELICADO))
        for no in nos:
            g.elo(no, centro, [(pilar, 0, 1)], ct.BASE_TRELICADO)
        antes = next(v for v in g.vinculos if v.no == nos[0])
        g.vinculos = [v for v in g.vinculos if v.no not in nos] + [replace(antes, id=ct.id_curto("V", centro), no=centro)]

    def _partir_variaveis(self) -> None:
        """Nós ao longo da barra de altura variável (AS.4b), com a seção do meio de cada trecho, e da curva (AS.4c), com o eixo da corda dele."""
        for b in self.barras:
            arco = bm.arco(b)
            if arco is None and not perfil(b.perfil).alturas:
                continue
            quantos = PEDACOS if arco is None else bm.pedacos(arco.abertura, PEDACOS)
            cortes = sorted(self.cortes[b.id])
            for s0, s1 in zip(cortes, cortes[1:]):
                n = max(1, math.ceil((s1 - s0) * quantos / bm.desenvolvimento(b) - 1e-6))
                if arco is not None and b.funcao in BANZOS:           # D-3736: um nó no meio do painel, onde a força do banzo se afasta mais da corda
                    n = 2 * math.ceil(n / 2)
                self.cortes[b.id] += [ct.arred(s0 + (s1 - s0) * k / n) for k in range(1, n)]

    def _medidas_das_vigas(self) -> dict:
        """(viga, ocorrência) → (meia largura, quanto o eixo pode estar acima da ponta da barra, e abaixo)."""
        saida = {}
        for pav in self.g.ed.pavimentos:
            for inst in self.g.ed.instancias_de(pav.id):
                for v in pav.vigas:
                    r = pt.ler(v, pav.id, inst.indice)
                    desce = max(r.dfs, r.dfs if r.dfs_fim is None else r.dfs_fim, 0.0)
                    saida[(v.id, inst.indice)] = (r.b / 2 + FOLGA, r.h + desce + FOLGA, r.h / 2 + FOLGA)
        return saida

    def _das_vigas(self):
        """(barra, pontas do trecho deformável, medidas) das barras de viga."""
        for b in self.g.barras:
            o = b.origem[0] if b.tipo == "portico" and b.origem else None
            medidas = self.vigas.get((o.elemento_id, o.ocorrencia)) if o is not None and o.motivo == "trecho_viga" else None
            if medidas is not None:
                yield b, *self._pontas(b), medidas

    def _pontas(self, b):
        return tuple(_soma(self.g.xyz(n), self.g.offsets[o].vetor) if o else self.g.xyz(n)
                     for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)))

    def _cruzar_vigas(self, b) -> None:
        linha = _partida(b)
        for a, c in zip(linha, linha[1:]):
            plano = math.dist(a[:2], c[:2])
            if plano <= pg.TOL:
                continue
            for _v, p, q, (_meia, abaixo, acima) in self._trechos.perto(a, c):
                achado = _mais_perto((*a[:2], 0.0), (*c[:2], 0.0), (*p[:2], 0.0), (*q[:2], 0.0))
                if achado is None:
                    continue
                aqui = _em(a, c, achado[0] * math.dist(a, c) / plano)
                if -abaixo <= aqui[2] - _em(p, q, achado[1])[2] <= acima:
                    self._corte(b, bm.abscissa_de(b, aqui))

    def _receber_vigas(self) -> None:
        """AS.6k (D-4510): a barra do requadro ganha nó onde acaba nela uma viga de aço do pavimento que não tem outro apoio ali."""
        self.recebidas: list[tuple] = []                     # [(viga, ocorrência, nó da ponta, barra do requadro, abscissa, m em planta até o eixo)]
        requadros = [b for b in self.barras if b.funcao == bm.REQUADRO]
        if not requadros:
            return
        apoiadas = {}                                        # {(viga, ocorrência): (viga, {ponta: (barra do requadro, abscissa, m até o eixo)})}
        for pav in self.g.ed.pavimentos:
            for i in self.g.ed.instancias_de(pav.id) if any(v.perfil for v in pav.vigas) else ():
                perto = rp.requadros_da_planta(self.g.ed, pav, i.indice)
                apoiadas |= {(v.id, i.indice): (v, p) for v in pav.vigas if (p := rp.pontas_da_viga(self.g.ed, pav, v, perto, i.indice))}
        if not apoiadas:
            return
        trechos, no_no = defaultdict(list), self._por_no()
        for x in self.g.barras:
            o = x.origem[0] if x.origem else None
            if o is not None and o.motivo == "trecho_viga" and (o.elemento_id, o.ocorrencia) in apoiadas:
                trechos[(o.elemento_id, o.ocorrencia)].append(x)
        for chave, minhas in trechos.items():
            v, pontas = apoiadas[chave]
            for no in self._pontas_da_viga(minhas):
                aqui = self.g.xyz(no)[:2]
                fim = min((0, -1), key=lambda k: math.dist(v.pontos[k], aqui))
                if fim in pontas and not self._tem_apoio(no, chave[0], no_no):
                    barra, s, longe = pontas[fim]
                    self.recebidas.append((*chave, no, barra, self._corte(barra, s), longe))

    @staticmethod
    def _pontas_da_viga(barras) -> list[str]:
        vezes = defaultdict(int)
        for x in barras:
            vezes[x.no_i] += 1
            vezes[x.no_j] += 1
        return [n for n, k in vezes.items() if k == 1]

    def _por_no(self) -> dict[str, list]:
        saida = defaultdict(list)
        for x in self.g.barras:
            saida[x.no_i].append(x)
            saida[x.no_j].append(x)
        return saida

    def _tem_apoio(self, no: str, viga: str, no_no: dict[str, list]) -> bool:
        """Se o nó é do pilar, do muro, de um apoio ou de uma viga que passa por ele. A viga que também acaba ali não segura a outra."""
        outras = defaultdict(int)
        for x in no_no.get(no, ()):
            o = x.origem[0]
            if o.motivo != "trecho_viga":
                return True
            outras[o.elemento_id] += o.elemento_id != viga
        return any(k > 1 for k in outras.values()) or any(v.no == no for v in self.g.vinculos)

    def _apoiar_vigas(self, nos) -> None:
        """AS.6k (D-4510): a ponta da viga no nó do requadro, rotulada no eixo dele como na chapa parafusada na alma (D-3740). A engastada pelo usuário e a que não
        tem outro apoio ficam contínuas (D-1221)."""
        g, nomes = self.g, {v.id: v for pav in self.g.ed.pavimentos for v in pav.vigas}
        for viga, ocorrencia, no, requadro, s, longe in self.recebidas:
            v, dela = nomes[viga], nos[(requadro.id, s)]
            minhas = [x for x in g.barras if x.origem and (x.origem[0].elemento_id, x.origem[0].ocorrencia, x.origem[0].motivo) == (viga, ocorrencia, "trecho_viga")]
            b = next(x for x in minhas if no in (x.no_i, x.no_j))
            no_inicio = no == b.no_i
            pontas = {n for i, k, n, *_r in self.recebidas if (i, k) == (viga, ocorrencia)}
            no_no = self._por_no()
            segura = len(pontas) > 1 or any(self._tem_apoio(n, viga, no_no) for x in minhas for n in (x.no_i, x.no_j) if n != no)
            if not segura:
                g.aviso("K2-BALANCO-EM-VIGA", f"{v.nome}: o único apoio é a barra {requadro.nome} do requadro; a ponta fica contínua, sem rótula (hipótese D-1221)", viga)
            lado, novo = "i" if no_inicio else "j", {}
            if segura and not (v.engaste_inicio if no_inicio else v.engaste_fim):
                novo[f"liberacoes_{lado}"] = _GIRO
            if dela != no:                                   # a que para na face da mesa, ou em outra altura, vai até o eixo: a reação não torce o requadro
                antes = g.offsets.get(getattr(b, f"offset_{lado}"))
                z = g.xyz(no)[2] + (antes.vetor[2] if antes is not None else 0.0)
                novo[f"no_{lado}"] = dela
                novo[f"offset_{lado}"] = g.offset(dela, (0.0, 0.0, z - g.xyz(dela)[2]), "eixo_barra", (*g.xyz(dela)[:2], z), "altura_viga")
            g.barras[next(k for k, x in enumerate(g.barras) if x is b)] = replace(b, **novo)
            if dela != no and not any(no in (x.no_i, x.no_j) for x in g.barras) and no not in nos.values():
                del g.nos[no]
                g.offsets = {i: o for i, o in g.offsets.items() if o.no_analitico != no}

    def _no(self, b, s: float, planta: str, indice: int) -> str:
        g, p = self.g, bm.ponto_em(b, s)
        pilar = self.no_pilar.get((b.id, s))
        if pilar is not None and pilar in g._nos_pilar_escada:
            return g._nos_pilar_escada[pilar]
        if b.funcao == bm.REQUADRO:                          # AS.9s: o perfil mais alto que a viga encosta nela pela face de cima, não pelo eixo
            fora = any(longe > FOLGA and math.dist(p[:2], bm.ponto_em(x, y)[:2]) <= FOLGA for *_v, x, y, longe in self.recebidas)       # AS.6k
            na_viga = None if fora else self._no_da_viga((*p[:2], p[2] + perfil(b.perfil).h / 2000))
        else:
            na_viga = self._no_da_viga(p)
        if na_viga is not None:
            return na_viga
        celula = [math.floor(c / (2 * FOLGA)) for c in p]
        longe, _k, perto = min(((math.dist(g.xyz(n), p), k, n) for d in product((-1, 0, 1), repeat=3)
                                for k, n in self._grade.get(tuple(c + x for c, x in zip(celula, d)), ())), default=(math.inf, 0, ""))
        if longe <= 2 * FOLGA:
            return perto
        novo = g.no(*p, planta, indice, ct.OrigemAnalitica(b.id, b.revisao, "no", None, indice, 1, MOTIVO))
        if novo not in self.livres:
            self._grade[tuple(math.floor(c / (2 * FOLGA)) for c in g.xyz(novo))].append((len(self.livres), novo))
            self.livres[novo] = None
        return novo

    def _no_da_viga(self, p) -> str | None:
        """O nó da viga em que `p` cai: o da ponta mais perto ou um novo, que parte a barra dela."""
        g, melhor = self.g, None
        for b, a, c, (meia, abaixo, acima) in self._trechos.perto(p, p):
            if math.dist(a[:2], c[:2]) <= pg.TOL:
                continue
            s = _abscissa((*p[:2], 0.0), (*a[:2], 0.0), (*c[:2], 0.0))
            q = _em(a, c, s * math.dist(a, c) / math.dist(a[:2], c[:2]))
            d = math.dist(p[:2], q[:2])
            if d <= meia and -abaixo <= p[2] - q[2] <= acima and (melhor is None or (d, abs(p[2] - q[2])) < melhor[0]):
                melhor = (d, abs(p[2] - q[2])), b, a, c, math.dist(a, q), q
        if melhor is None:
            return None
        _d, b, a, c, s, q = melhor
        total = math.dist(a, c)
        antes, depois = (CURTA + (m.comprimento if m is not None else 0.0) for m in (b.mola_i, b.mola_j))
        if s <= antes or total - s <= depois:
            return b.no_i if s <= total / 2 else b.no_j
        o = b.origem[0]
        planta = g.nos[b.no_i]["planta_id"]
        novo = g.no(*q, planta, o.ocorrencia, ct.OrigemAnalitica(o.elemento_id, o.elemento_revisao, "no", None, o.ocorrencia, 1, "viga"))
        s0, s1 = o.intervalo
        ini, _fim = g._trecho_deformavel.get(b.id, (s0, s1))
        meio = ct.arred(min(max(ini + s, s0), s1))
        self.partir(next(k for k, x in enumerate(g.barras) if x is b), novo, meio)
        return novo

    def partir(self, k: int, novo: str, meio: float) -> None:
        """A barra `k` do gerador em duas, com o nó `novo` na abscissa `meio` da viga; o que é da ponta fica na ponta."""
        g, b = self.g, self.g.barras[k]
        o, resto = b.origem[0], b.origem[1:]
        solto = {"liberacoes": _LIVRE, "mola": None, "offset": None, "fixidez": (), "articulacao": (), "momento_imposto": (),
                 "rotula_caso": False, "liberacoes_caso": ()}
        ini, fim = g._trecho_deformavel.get(b.id, o.intervalo)
        partes = []
        for no_i, no_j, s0, s1, lado, trecho in ((b.no_i, novo, o.intervalo[0], meio, "j", (ini, meio)),
                                                 (novo, b.no_j, meio, o.intervalo[1], "i", (meio, fim))):
            origem = (replace(o, intervalo=(s0, s1)), *resto)
            ident = ct.id_curto("B", b.tipo, [(x.elemento_id, x.intervalo, x.ocorrencia, x.motivo) for x in origem], no_i, no_j)
            partes.append(replace(b, id=ident, no_i=no_i, no_j=no_j, origem=origem, **{f"{c}_{lado}": v for c, v in solto.items()}))
            g._trecho_deformavel[ident] = trecho
        g.barras[k:k + 1] = partes
        self._trechos.trocar(b, [(x, *self._pontas(x), self.vigas[(o.elemento_id, o.ocorrencia)]) for x in partes])


class _TrechosDeViga:
    """As barras de viga do pórtico, na ordem dele, achadas pela caixa em planta."""

    def __init__(self, trechos) -> None:
        self.trechos = list(trechos)                         # [(barra, ponta, ponta, medidas)]
        self.caixas = np.array([self._caixa(t) for t in self.trechos]).reshape(-1, 4)

    @staticmethod
    def _caixa(t) -> tuple:
        _b, a, c, (meia, _abaixo, _acima) = t
        folga = meia + FOLGA
        return min(a[0], c[0]) - folga, min(a[1], c[1]) - folga, max(a[0], c[0]) + folga, max(a[1], c[1]) + folga

    def perto(self, a, c) -> list:
        """Os trechos com a caixa cruzada com a de `a` a `c`."""
        x = self.caixas
        fora = (x[:, 0] > max(a[0], c[0])) | (x[:, 2] < min(a[0], c[0])) | (x[:, 1] > max(a[1], c[1])) | (x[:, 3] < min(a[1], c[1]))
        return [self.trechos[k] for k in np.flatnonzero(~fora)]

    def trocar(self, barra, novos) -> None:
        k = next(k for k, t in enumerate(self.trechos) if t[0] is barra)
        self.trechos[k:k + 1] = novos
        self.caixas = np.concatenate([self.caixas[:k], [self._caixa(t) for t in novos], self.caixas[k + 1:]])


def _alargado(contorno, folga: float) -> list:
    from shapely.geometry import Polygon
    return list(Polygon(contorno).buffer(folga, join_style="mitre").exterior.coords)[:-1]


def _perfis_no_trecho(pecas, s0: float, s1: float) -> list[str]:
    """Os perfis da terça que passam pelo trecho: dois no transpasse."""
    return [n for a, b, n in pecas if a < (s0 + s1) / 2 < b]


def erro_com_nomes(edificio, erro: Exception) -> str:
    """O texto do erro do pórtico. No mecanismo em peça da estrutura metálica, o nome das que ficaram sem apoio, em vez dos nós do cálculo."""
    nomes = {x.id: x.nome for x in (*edificio.barras_metalicas, *edificio.nos_metalicos)}
    ids = {i for _no, _gl, donos in getattr(erro, "locais", ()) for i in donos}
    if not ids & set(nomes):
        return str(erro)
    nomes.update((x.id, x.nome) for x in (*edificio.pilares, *(v for pav in edificio.pavimentos for v in pav.vigas)))
    soltas = sorted({nomes[i] for i in ids if i in nomes})
    return (f"o pórtico não se sustenta: falta apoio em {', '.join(soltas[:8])}{'…' if len(soltas) > 8 else ''}. Veja se a peça que segurava "
            "essa parte foi apagada ou se todas as pontas que chegam ali estão articuladas")


def partes_do_peso(barra, barras) -> list[tuple[str, float]]:
    """(barra do pórtico, fração do peso próprio): no transpasse contam os dois perfis."""
    pecas = bm.pecas_da_linha(barra)
    pesos = [(b.id, (s1 - s0) * sum(aco.peso_por_metro(n) for n in _perfis_no_trecho(pecas, s0, s1))) for b in barras for s0, s1 in [b.origem[0].intervalo]]
    total = sum(p for _b, p in pesos)
    return [(i, p / total) for i, p in sorted(pesos)] if total > 0 else []


def cargas(barra) -> dict[str, float]:
    """kN de cada caso: o peso do perfil, com os transpasses, e as cargas por metro da barra."""
    n = bm.desenvolvimento(barra)
    peso = sum(aco.peso_por_metro(p) * (b - a) for a, b, p in bm.pecas_da_linha(barra))
    return {"PP": 0.0 if barra.sem_peso_proprio else peso, "Permanente": barra.carga_permanente * n, "Variável": barra.carga_variavel * n}


def cargas_dos_nos(edificio, snap) -> list[ct.CargaNodal]:
    """MET.20g: as forças e os momentos dos nós guardados, no nó do pórtico em que eles caíram. Fora do lugar lançado, o braço da força vira momento
    (M = r × F)."""
    from estructo.modelo.casos_carga import nome_do_caso
    onde = {o.elemento_id: n for n in snap.nos for o in n.origem if o.motivo == MOTIVO_DO_NO}
    saida = []
    for n in sorted(edificio.nos_metalicos, key=ordem_estavel):
        alvo = onde.get(n.id)
        if alvo is None:
            continue                                         # sem peça: já é erro do pórtico (K2-NO-SOLTO)
        braco = _menos(n.ponto, (alvo.x, alvo.y, alvo.z))
        for k, c in enumerate(n.cargas):
            if c.nula:
                continue
            caso = nome_do_caso(edificio, c.caso, c.natureza)
            momento = _soma(c.momento, np.cross(braco, c.forca).tolist())
            saida.append(ct.CargaNodal(ct.id_curto("CN", n.id, k, caso), caso, alvo.id, tuple(ct.arred(v) + 0.0 for v in c.forca),
                                       tuple(ct.arred(v) + 0.0 for v in momento),
                                       (ct.OrigemAnalitica(n.id, n.revisao, "carga", None, 1, 1, MOTIVO_DO_NO),)))
    return saida
