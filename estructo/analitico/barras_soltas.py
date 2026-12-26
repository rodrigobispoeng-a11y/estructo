"""As barras de aço em qualquer posição (`edificio.barras_metalicas`) no pórtico (MET.20c2, D-3074). Sem Qt.

Cada barra vai de nó a nó pelo eixo lançado. A ponta que cai no pilar, na viga ou noutra barra liga ao nó dele, com braço rígido
quando o nó não está no ponto lançado; a viga e o pilar ganham nó onde a barra chega no meio do vão. Duas barras que só se cruzam
também se ligam, salvo o contraventamento e o tirante, que passam um pelo outro, e as peças secundárias da MET.20e (corrente, longarina,
montante de fechamento e mão-francesa), que só se ligam pelas pontas. As que passam uma por cima da outra com as faces encostadas também se ligam (D-4164).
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
from estructo.criterios.catalogo.metalicas import EXCENTRICIDADE
from estructo.geometria import poligonos as pg
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.conjuntos_metalicos import pilares_trelicados
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.perfis_metalicos import na_altura, perfil

MOTIVO = "barra_metalica"
MOTIVO_DO_NO = "no_metalico"
SEM_CRUZAR = bm.PASSAM
# D-3148: o que chega ao meio do montante de fechamento e da longarina; o resto passa ao lado (a tesoura do oitão não se apoia neles)
CHEGAM_AO_FECHAMENTO = (*bm.PASSAM, bm.LONGARINA, bm.CORRENTE, "Barra", "Terça")
FOLGA = 0.02                 # m: pontos a até isto são o mesmo nó
PEDACOS = 8                  # AS.4b: quantos trechos de seção constante, pelo menos, na barra de altura variável
CURTA = 0.05                 # m: não se parte viga nem barra a menos disto da ponta
_ROTULA = (False, False, False, False, True, True)
_LIVRE = (False,) * 6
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
                       if b.perfil in catalogo() and b.comprimento >= bm.COMPRIMENTO_MINIMO]
        self.cortes: dict[str, list[float]] = {b.id: [0.0, b.comprimento] for b in self.barras}
        self.no_pilar: dict[tuple[str, float], tuple[str, float]] = {}
        self.guardados = [n for n in sorted(gerador.ed.nos_metalicos, key=ordem_estavel) if n.conta_na_analise]       # MET.20g
        self.no_no_pilar: dict[str, tuple[str, float]] = {}
        self.encostadas: list[tuple[object, float, object, float]] = []          # D-4164: (barra, abscissa, barra, abscissa)
        self.na_mesa: dict[tuple[str, float], tuple[object, float]] = {}         # ponta da mão-francesa → (viga de alma cheia, abscissa)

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
                s = _abscissa(n.ponto, b.inicio, b.fim)
                if math.dist(n.ponto, _em(b.inicio, b.fim, s)) <= FOLGA:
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
        caixas = self._caixas
        for i, p in enumerate(self.barras):
            perto = ((caixas[i + 1:, :3] <= caixas[i, 3:] + FOLGA) & (caixas[i + 1:, 3:] >= caixas[i, :3] - FOLGA)).all(axis=1)
            for q in (self.barras[i + 1 + k] for k in np.flatnonzero(perto)):
                for um, outro in ((p, q), (q, p)):           # a ponta de uma no meio da outra
                    if outro.funcao in bm.FECHAMENTO and um.funcao not in CHEGAM_AO_FECHAMENTO or \
                            outro.funcao in bm.PASSAM and um.funcao in bm.SECUNDARIAS:             # a corrente que cai no cruzamento do X
                        continue
                    for ponta in (um.inicio, um.fim):
                        s = _abscissa(ponta, outro.inicio, outro.fim)
                        if math.dist(ponta, _em(outro.inicio, outro.fim, s)) <= FOLGA:
                            self._corte(outro, s)
                if p.funcao in bm.NAO_CRUZAM or q.funcao in bm.NAO_CRUZAM:
                    continue
                achado = _mais_perto(p.inicio, p.fim, q.inicio, q.fim)
                if achado is not None and achado[2] <= FOLGA:
                    self._corte(p, achado[0])
                    self._corte(q, achado[1])
        self._nas_mesas()
        self._face_com_face()

    def _face_com_face(self) -> None:
        """D-4164: a peça que passa por cima da outra, com as faces encostadas no meio das duas, liga ali por braço rígido, do eixo de uma ao da outra."""
        barras = [b for b in self.barras if b.funcao not in bm.NAO_CRUZAM and not perfil(b.perfil).alturas]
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
            d = math.dist(ponta, _soma(_em(b.inicio, b.fim, x), bm.deslocamento(b, t)))
            return d, d <= na_altura(perfil(b.perfil), t).h / 2000 + FOLGA
        for m in self.barras if cheias else ():
            if m.funcao != bm.MAO:
                continue
            ponta, s = (m.inicio, 0.0) if m.inicio[2] < m.fim[2] else (m.fim, m.comprimento)
            perto = [(d, k, x) for k, b in enumerate(cheias) for x in (_abscissa(ponta, b.inicio, b.fim),) for d, dentro in (longe(b, x),) if dentro]
            if perto:
                _d, k, x = min(perto)
                self.na_mesa[(m.id, s)] = (cheias[k], self._corte(cheias[k], x))

    @cached_property
    def _caixas(self) -> np.ndarray:
        """(barras, 6): os menores e os maiores x, y e z de cada uma."""
        return np.array([[*map(min, b.inicio, b.fim), *map(max, b.inicio, b.fim)] for b in self.barras]).reshape(-1, 6)

    def _perto_do_pilar(self, prismas) -> list:
        """As barras com a caixa encostada na do pilar, na ordem delas: numa treliça lida do IFC são poucas de milhares."""
        if not prismas or not self.barras:
            return []
        xy = np.array([c for p in prismas for c in p.contorno], float)[:, :2]
        lo = (*(xy.min(0) - 2 * FOLGA), min(p.z0 for p in prismas) - 2 * FOLGA)
        hi = (*(xy.max(0) + 2 * FOLGA), max(p.z1 for p in prismas) + 2 * FOLGA)
        return [self.barras[k] for k in np.flatnonzero((self._caixas[:, :3] <= hi).all(1) & (self._caixas[:, 3:] >= lo).all(1))]

    def _no_pilar(self, b, pilar, prismas) -> None:
        cruza = b.funcao not in bm.NAO_CRUZAM or b.funcao == bm.LONGARINA
        for prisma in prismas:
            centro = pg.centroide(prisma.contorno)
            contorno = _alargado(prisma.contorno, FOLGA)
            abscissas = [0.0, b.comprimento]
            if cruza and math.dist(b.inicio[:2], b.fim[:2]) > pg.TOL:
                u = _menos(b.fim[:2], b.inicio[:2])
                t = sum(x * y for x, y in zip(_menos(centro, b.inicio[:2]), u)) / sum(x * x for x in u)
                if 0.0 < t < 1.0:
                    abscissas.append(t * b.comprimento)
            for s in abscissas:
                p = _em(b.inicio, b.fim, s)
                if not prisma.z0 - FOLGA <= p[2] <= prisma.z1 + FOLGA or pg.ponto_no_poligono(p[:2], contorno) == pg.FORA:
                    continue
                s = self._corte(b, s)
                if (b.id, s) in self.no_pilar:
                    continue
                z = _em(b.inicio, b.fim, s)[2]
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
        usos = defaultdict(list)                             # nó → (barra, ponta, articulada) das barras soltas
        for b in self.barras:
            cortes = sorted(self.cortes[b.id])
            for s in cortes:
                usos[nos[(b.id, s)]].append((b.id, s, s == cortes[0] and b.articulada_inicio or s == cortes[-1] and b.articulada_fim))
        outros = {n for x in g.barras for n in (x.no_i, x.no_j)}
        self._apoiar(nos, self._dos_nos(nos))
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
        for b in self.barras:
            cortes = sorted(self.cortes[b.id])
            rotula_i = rotula_j = _ROTULA
            if b.funcao == bm.MONTANTE:
                rotula_i, rotula_j = (_ROTULA, _DESLIZA) if b.inicio[2] < b.fim[2] else (_DESLIZA, _ROTULA)
            elif b.funcao == bm.LONGARINA and b.articulada_inicio:
                rotula_i, rotula_j = _DESLIZA if any(nos[(b.id, s)] in seguros for s in cortes[1:-1]) else _ROTULA, _DESLIZA
            altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)[2]
            variavel = bool(perfil(b.perfil).alturas)

            def no_eixo(s, b=b):                             # MET.32 (D-3390): da linha ao eixo do perfil
                p = _em(b.inicio, b.fim, s)
                return _soma(p, bm.deslocamento(b, bm.fracao(b, s))) if excentricas else p
            for s0, s1 in zip(cortes, cortes[1:]):
                ni, nj = nos[(b.id, s0)], nos[(b.id, s1)]
                off_i, off_j = (g.offset(n, _menos(p, g.xyz(n)), "eixo_barra", p, "barra_fora_do_no")
                                for n, p in ((ni, no_eixo(s0)), (nj, no_eixo(s1))))
                solta_i = s0 == cortes[0] and b.articulada_inicio and (b.id, s0) not in presas
                solta_j = s1 == cortes[-1] and b.articulada_fim and (b.id, s1) not in presas
                g.barra("portico", ni, nj, altura, g.secao_de_aco(b.perfil, ct.arred(bm.fracao(b, (s0 + s1) / 2)) if variavel else None), g.material_do_aco(),
                        [ct.OrigemAnalitica(b.id, b.revisao, "barra", (ct.arred(s0), ct.arred(s1)), 1, 1, MOTIVO)],
                        lib_i=rotula_i if solta_i else _LIVRE, lib_j=rotula_j if solta_j else _LIVRE, off_i=off_i, off_j=off_j,
                        modificadores=aco.MEIA_AREA if b.id in em_x else aco.SEM_REDUCAO)

    def _dos_nos(self, nos) -> set[str]:
        """O nó do pórtico de cada nó guardado (MET.20g), com o vínculo externo dele. Devolve os que não levam o apoio automático."""
        g, definidos, sem_base = self.g, {}, []
        presos = {v.no: v for v in g.vinculos}
        for n in self.guardados:
            perto = min(((math.dist(n.ponto, _em(b.inicio, b.fim, s)), nos[(b.id, s)]) for b in self.barras for s in self.cortes[b.id]),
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
                sem_base.append(n.nome)
                g.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, n.presos, (), "", False,
                                             (ct.OrigemAnalitica(n.id, n.revisao, "apoio", None, 1, 1, MOTIVO_DO_NO),)))
        if sem_base:
            g.aviso("K2-BASE-DO-NO", f"{', '.join(sem_base[:8])}{'…' if len(sem_base) > 8 else ''}: apoio do nó, sem sapata nem bloco "
                    "(hipótese D-3142)", self.guardados[0].id)
        self.giro_preso = {no for no, p in definidos.items() if all(p[3:])}
        return set(definidos)

    def _apoiar(self, nos, definidos) -> None:
        """D-3142: a ponta que chega ao nível mais baixo do edifício sem pilar é base, como a do banzo do pilar treliçado: apoio fixo, com o
        giro solto pela rótula da barra. O contraventamento não vira apoio: sem pilar no pé dele, falta peça."""
        g, base, nomes = self.g, min((i.cota for i in self.g.instancias), default=0.0), []
        self.no_chao: set[str] = set(self.giro_preso)
        do_banzo = {i: q for q in pilares_trelicados(g.ed)[0] for i in (b.id for b in q.banzos)}
        com_fundacao = {i for pav in g.ed.pavimentos for f in (*pav.blocos, *pav.sapatas, *pav.tubuloes) for i in f.pilares} if do_banzo else set()
        for b in self.barras:
            if b.funcao in SEM_CRUZAR:
                continue
            for s, p in ((0.0, b.inicio), (b.comprimento, b.fim)):
                no = nos[(b.id, s)]
                if no in self.livres and no not in self.no_chao and no not in definidos and abs(p[2] - base) <= FOLGA:
                    self.no_chao.add(no)
                    q = do_banzo.get(b.id)
                    origens = (ct.OrigemAnalitica(b.id, b.revisao, "apoio", None, 1, 1, MOTIVO),)
                    if q is not None:                        # D-3146: a reação dos banzos vai junta à fundação do pilar treliçado
                        origens += (ct.OrigemAnalitica(q.id, 0, "apoio", None, 1, 1, ct.BASE_TRELICADO),)
                    if q is None or q.id not in com_fundacao:
                        nomes.append(b.nome)
                    g.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, (True,) * 6, (), "", False, origens))
        if nomes:
            g.aviso("K2-BASE-DA-BARRA", f"{', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}: base apoiada no nível mais baixo, sem sapata nem "
                    "bloco (hipótese D-3142)", self.barras[0].id)
        juntos = list(dict.fromkeys(q.nome for q in do_banzo.values() if q.id in com_fundacao))
        if juntos and round(g.p("portico_molas_dos_blocos")):
            g.aviso("K2-BASE-SEM-MOLA", f"{', '.join(juntos[:8])}{'…' if len(juntos) > 8 else ''}: base fixa no pórtico, sem as molas do solo "
                    "(hipótese D-3146)", self.barras[0].id)

    def _partir_variaveis(self) -> None:
        """AS.4b: nós ao longo da barra de altura variável, com a seção do meio de cada trecho."""
        for b in self.barras:
            if not perfil(b.perfil).alturas:
                continue
            cortes = sorted(self.cortes[b.id])
            for s0, s1 in zip(cortes, cortes[1:]):
                n = max(1, math.ceil((s1 - s0) * PEDACOS / b.comprimento - 1e-6))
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
        if math.dist(b.inicio[:2], b.fim[:2]) <= pg.TOL:
            return
        for _v, p, q, (_meia, abaixo, acima) in self._trechos.perto(b.inicio, b.fim):
            achado = _mais_perto((*b.inicio[:2], 0.0), (*b.fim[:2], 0.0), (*p[:2], 0.0), (*q[:2], 0.0))
            if achado is None:
                continue
            s = achado[0] * b.comprimento / math.dist(b.inicio[:2], b.fim[:2])
            if -abaixo <= _em(b.inicio, b.fim, s)[2] - _em(p, q, achado[1])[2] <= acima:
                self._corte(b, s)

    def _no(self, b, s: float, planta: str, indice: int) -> str:
        g, p = self.g, _em(b.inicio, b.fim, s)
        pilar = self.no_pilar.get((b.id, s))
        if pilar is not None and pilar in g._nos_pilar_escada:
            return g._nos_pilar_escada[pilar]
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


def cargas(barra) -> dict[str, float]:
    """kN de cada caso: o peso do perfil e as cargas por metro da barra."""
    n = barra.comprimento
    return {"PP": aco.peso_por_metro(barra.perfil) * n, "Permanente": barra.carga_permanente * n, "Variável": barra.carga_variavel * n}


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
