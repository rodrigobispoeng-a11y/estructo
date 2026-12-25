"""As chapas de nó típicas dos contraventamentos e as pontas das barras das treliças, quando o modelo não tem a ligação delas (MET.22b). Sem Qt.

A geometria da chapa é a da macro «chapa de nó» (`geometria.ligacoes_metalicas`), com as medidas dos critérios do detalhe metálico; as ligações
entram só na cópia do edifício que a fabricação lê, nunca no modelo. As hipóteses estão nas dúvidas D-3400 e D-3401.
"""
from __future__ import annotations

import copy
import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

NO_BANZO, EM_TODOS = "Barras soldadas nos banzos", "Chapa de nó em todos os nós"
CHEGA = 0.10                     # m, da ponta da barra ao eixo do perfil que a recebe
NO_MESMO_PLANO = 0.9995          # cosseno entre os planos das chapas das duas pontas (1,8°)
PARALELAS = 0.97                 # cosseno: a barra que corre ao longo do perfil não se prende nele
NA_CHAPA = ("Banzo", "Banzo inferior", "Viga de cobertura", "Barra")         # as barras que recebem um contraventamento
ALEM = 0.005                     # m além da ponta, para o corte levar a barra até o fim
FOLGA = 0.005                    # m, de cada chapa ao plano que separa duas vizinhas
ENCOSTA = 0.0005                 # m: menos do que isso é contato, não interferência
MESMO_NO = 2                     # casas do metro que separam dois nós


@dataclass
class Tipicos:
    """O que se acrescentou ao edifício."""
    edificio: object
    ids: set = field(default_factory=set)                    # das chapas, parafusos e soldas que não estão no modelo
    chapas: int = 0
    sem_no: dict[str, str] = field(default_factory=dict)     # barra do modelo → por que a ponta ficou no eixo


def completar(edificio, r, cobertos=frozenset(), trelicas=()) -> Tipicos:
    """`r`: `fabricacao.Regras`; `cobertos`: os elementos já detalhados num arquivo; `trelicas`: [[barra]] de cada tesoura ou pilar treliçado."""
    saida = Tipicos(edificio)
    nas_trelicas = {b.id for bs in trelicas for b in bs}
    cat = pf.catalogo()
    soltas = [b for b in edificio.barras_metalicas if b.funcao in bm.PASSAM and b.id not in nas_trelicas and b.perfil in cat and b.comprimento > 2 * CHEGA]
    if not soltas and not trelicas:
        return saida
    novo = copy.copy(edificio)
    for campo in (*ps.CAMPOS, "barras_metalicas", "ligacoes_metalicas"):
        setattr(novo, campo, list(getattr(edificio, campo)))
    m = _Montagem(novo, edificio, r, cobertos, saida)
    m.contraventar(soltas)
    for bs in trelicas:
        m.da_trelica([b for b in bs if b.perfil in cat])
    m.juntar()
    if m.pares:
        saida.edificio = novo
    return saida


class _Montagem:
    def __init__(self, novo, original, r, cobertos, saida: Tipicos) -> None:
        self.e, self.r, self.cobertos, self.saida = novo, r, cobertos, saida
        self.tipo = {i: t for i, (t, _p) in ps.pecas(original).items()}
        self.funcao = {b.id: b.funcao for b in original.barras_metalicas}
        self.prismas = [q for q in pa.prismas(original, inteiras=True) if self.tipo.get(q.id) in (ps.PILAR, ps.VIGA, ps.BARRA)]
        self.de: dict[str, list] = defaultdict(list)
        for q in self.prismas:
            self.de[q.id].append(q)
        self.pares: list[tuple] = []
        self.prontas = _prontas(original)
        self.lado: dict[str, np.ndarray] = {}                # barra → para que lado da chapa ela vai

    # -- contraventamentos
    def _apoios(self, b, ponta) -> list[tuple]:
        """[(ordem, distância, prisma, normal da chapa)] dos perfis que podem receber a ponta."""
        d = _uni(np.array(b.fim) - np.array(b.inicio))
        saida = []
        for q in self.prismas:
            tipo, a = self.tipo[q.id], q.R[:, 0]
            if q.id in self.cobertos or q.id == b.id or tipo == ps.BARRA and self.funcao[q.id] not in (*NA_CHAPA, bm.PILAR) or abs(float(a @ d)) > PARALELAS:
                continue
            longe = gl._da_reta(q, np.array(ponta, float))
            if longe <= CHEGA:
                pilar = tipo == ps.PILAR or self.funcao.get(q.id) == bm.PILAR
                saida.append((0 if pilar else 1, round(longe, 3), q, _para_um_lado(np.cross(a, d))))
        return sorted(saida, key=lambda x: x[:2])

    def contraventar(self, barras) -> None:
        """Cada ponta numa chapa soldada no perfil que a recebe, com as duas chapas da barra no mesmo plano."""
        pares, das_barras = bm.pares_em_x(self.e), {b.id: b for b in self.e.barras_metalicas}
        nos: dict[tuple, list] = defaultdict(list)
        giradas = {}
        for b in barras:
            livres = [k for k in (0, 1) if k not in self.prontas.get(b.id, ())]
            if not livres:
                continue
            achados = [self._apoios(b, (b.inicio, b.fim)[k]) for k in livres]
            if not all(achados):
                self.saida.sem_no[b.nome] = "a ponta não chega ao eixo de um pilar, viga ou banzo de aço"
                continue
            escolhas = [(sum(x[0] for x in c), sum(x[1] for x in c), k, c) for k, c in enumerate(itertools.product(*achados))
                        if all(abs(float(c[0][3] @ x[3])) > NO_MESMO_PLANO for x in c)]
            if not escolhas:
                self.saida.sem_no[b.nome] = "os perfis das duas pontas não dão chapas no mesmo plano"
                continue
            c = min(escolhas, key=lambda x: x[:3])[3]
            n = c[0][3]
            if len(livres) == 2:                             # a barra já presa pelo projetista fica como ele a pôs
                outra = das_barras.get(pares.get(b.id, ""), b)
                lado = -1 if (_pe(outra), outra.id) < (_pe(b), b.id) else 1             # as duas do X, uma de cada lado da chapa
                self.lado[b.id] = lado * n
                giradas[b.id] = replace(b, angulo=_giro_na_chapa(b, n, lado))
            for k, x in zip(livres, c):
                p = (b.inicio, b.fim)[k]
                nos[x[2].id, tuple(round(v, MESMO_NO) + 0.0 for v in p), tuple(np.round(n, 2) + 0.0)].append((b, x[2]))
        self.e.barras_metalicas[:] = [giradas.get(b.id, b) for b in self.e.barras_metalicas]
        with gl.muitas(self.e, len(nos)):
            for (apoio, ponto, n), chegam in nos.items():
                bs = [b for b, _q in chegam]
                vigas = self._no_canto(apoio, np.array(ponto), np.array(n))
                motivo = ""
                for juntas in ([bs], [[b] for b in bs]) if len(bs) > 1 else ([bs],):
                    faltam = []
                    for g in juntas:
                        for v in ([vigas, []] if vigas else [[]]):
                            motivo = self._chapa(apoio, g, v, np.array(ponto), self._dividido((apoio, ponto, n), g, nos))
                            if not motivo:
                                break
                        else:
                            faltam.append((g, motivo))
                    if not faltam:
                        break
                for g, motivo in faltam:
                    self.saida.sem_no.update({b.nome: motivo for b in g})

    def _dividido(self, no: tuple, barras, nos) -> bool:
        """Outra chapa chega ao mesmo ponto do banzo, noutro plano, e as barras desta saem todas para o mesmo lado dele."""
        apoio, ponto, _n = no
        a = self.de[apoio][0].R[:, 0]
        outra = any(x != no and x[1] == ponto and abs(float(self.de[x[0]][0].R[:, 0] @ a)) > 0.9 for x in nos)
        return outra and len({float(((np.array(b.inicio) + np.array(b.fim)) / 2 - ponto) @ a) > 0 for b in barras}) == 1

    def _no_canto(self, apoio: str, p, n) -> list[str]:
        """A viga que chega ao mesmo nó no plano da chapa: a chapa se solda também nela."""
        a = self.de[apoio][0].R[:, 0]
        perto = [(gl._da_reta(q, p), q.id) for q in self.prismas if self.tipo[q.id] == ps.VIGA and q.id != apoio and q.id not in self.cobertos
                 and abs(float(q.R[:, 0] @ n)) < 0.05 and abs(float(q.R[:, 0] @ a)) < 0.3]
        return [i for d, i in sorted(perto)[:1] if d < 0.30]

    def _chapa(self, apoio: str, barras, vigas, p, dividido: bool = False) -> str:
        """Acrescenta a chapa de nó parafusada; «» ou o motivo de não caber."""
        tubo = any(pf.perfil(b.perfil).forma in ("TR", "TC") for b in barras)
        # o tubo rasgado não tem onde parafusar: solda de obra
        v = {"prender": lm.SOLDADA, "onde": ps.OBRA} if tubo else {"quantidade": self.r.parafusos_contraventamento, "diametro": self._parafuso(barras),
                                                                  "classe": self.r.classe}
        if not tubo:
            v["passo"] = 5.0 * math.ceil(3 * _diametro(v["diametro"]) / 5.0 - 1e-9)
        x = lm.LigacaoMetalica(tipo=lm.NO, pecas=[apoio, *(b.id for b in barras), *vigas],
                               parametros={**v, "espessura": self.r.t_simples, "aco": self.r.aco_chapas})
        eixo, folgas = self.de[apoio][0].R[:, 0], range(15, 215, 10) if dividido else (15,)
        # o mesmo lado nas duas pontas, também no perfil de duas faces iguais
        for lado, folga in itertools.product((lm.AUTOMATICO, lm.FRENTE, lm.ATRAS), folgas):
            try:
                x.parametros = lm.conferir(x.tipo, {**x.parametros, "lado": lado, "folga": float(folga)})
                feito = gl.gerar(self.e, x)
            except lm.LigacaoInvalida as erro:
                return str(erro)
            if (tubo or all(float(np.array(d) @ self.lado[i]) > 0 for i, _k, d in feito.desvios if i in self.lado)) and \
                    (not dividido or self._separar(feito, eixo, p)):
                break
        else:
            return "não cabe ao lado da chapa do outro painel" if dividido else "as barras não ficam do mesmo lado nas duas pontas"
        if self.tipo[apoio] == ps.PILAR and (motivo := self._acima_da_base(self.de[apoio], feito, p)):
            return motivo
        if self._vizinhas(feito):
            return "a chapa de nó bate noutra chapa"
        self.pares.append((x, feito))
        return ""

    def _vizinhas(self, feito) -> bool:
        """Uma das chapas ocuparia o lugar de outra já posta."""
        postas = [*self.e.chapas_metalicas, *(c for _x, f in self.pares for c in f.chapas.values())]
        return any(_se_atravessam(a, b) for a in feito.chapas.values() for b in postas)

    def _separar(self, feito, eixo, p) -> bool:
        """No banzo em arco e na cumeeira, as barras dos dois painéis chegam ao mesmo ponto em planos diferentes: cada chapa, com as barras dela,
        fica do seu lado do plano do nó. Falso se uma barra ainda passa dele."""
        lado = math.copysign(1.0, sum(float((np.array(a) - p) @ eixo) for _i, a, _z, _n in feito.cortes))
        for i, a, _z, _n in feito.cortes:
            b = next(b for b in self.e.barras_metalicas if b.id == i)
            _s, eu, ev = (np.array(q) for q in bm.eixos_locais(b.inicio, b.fim, b.angulo))
            meia = max(abs(u * float(eu @ eixo) + v * float(ev @ eixo)) for u, v in pf.contorno(pf.perfil(b.perfil)))
            if lado * float((np.array(a) - p) @ eixo) - meia < FOLGA:
                return False
        for c in feito.chapas.values():
            c.contorno = _aparar(c.contorno, [lado * float((np.array(c.ponto(x, y)) - p) @ eixo) - FOLGA for x, y in c.contorno])
        return True

    def _acima_da_base(self, pilar, feito, p) -> str:
        """No pé do pilar a chapa de nó para em cima da chapa de base."""
        pe = min(float(q.origem[2]) + q.s0 for q in pilar)
        limite = pe + (self.r.grout + self.r.t_base) / 1000.0
        if p[2] > pe + 1.0:
            return ""
        d = max((_diametro(g.diametro) for g in feito.parafusos.values()), default=0.0)
        if any(q[2] < limite + lg.borda_minima(d) / 1000.0 for g in feito.parafusos.values() for q in g.lugares) or \
                any(a[2] < limite for _i, a, _b, _n in feito.cortes):
            return "a ponta desce até a chapa de base: suba o nó no pilar"
        for c in feito.chapas.values():
            altura = [c.ponto(x, y)[2] - limite for x, y in c.contorno]
            if min(altura) > -1e-6:
                continue
            c.contorno = _aparar(c.contorno, altura)
        return ""

    # -- treliças
    def da_trelica(self, barras) -> None:
        """As barras da alma vão até a face do banzo, cortadas ao longo dela; onde elas se cruzariam antes disso, uma chapa de nó soldada."""
        banzos = [q for b in barras if b.funcao.startswith("Banzo") for q in self.de[b.id]]
        nos: dict[tuple, list] = defaultdict(list)
        for b in barras:
            if b.funcao.startswith("Banzo") or b.id not in self.de:
                continue
            d = _uni(np.array(b.fim) - np.array(b.inicio))
            for k, p in enumerate((b.inicio, b.fim)):
                if k in self.prontas.get(b.id, ()):
                    continue
                p = np.array(p, float)
                perto = [(round(gl._da_reta(q, p), 3), j) for j, q in enumerate(banzos) if abs(float(q.R[:, 0] @ d)) < PARALELAS]
                longe, j = min(perto, default=(math.inf, 0))
                if longe > CHEGA:
                    self.saida.sem_no[b.nome] = "a ponta não chega a um banzo"
                    continue
                q = banzos[j]
                n = _para_um_lado(np.cross(q.R[:, 0], d))
                nos[j, tuple(np.round(p, MESMO_NO) + 0.0), tuple(np.round(n, 1) + 0.0)].append(_Ponta(b, self.de[b.id][0], q, p, d if k == 0 else -d, k))
        soldadas = []
        with gl.muitas(self.e, len(nos)):
            for pontas in sorted(nos.values(), key=len, reverse=True):               # o nó com mais barras escolhe primeiro o lado da chapa
                if (self.r.no_trelica == EM_TODOS or _cruzam(pontas)) and self._chapa_soldada(pontas):
                    continue
                if _cruzam(pontas):
                    self.saida.sem_no.update({x.barra.nome: "as barras se cruzam antes do banzo e não cabe a chapa de nó" for x in pontas})
                    continue
                f = gl.Feito()
                soldadas.append((pontas, f))
                for x in pontas:
                    corte = x.p + x.face / float(x.d @ x.G) * x.d
                    f.cortar(x.barra.id, corte, x.p - ALEM * x.d, -x.G)
                self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[pontas[0].banzo.id, *(x.barra.id for x in pontas)]), f))
        # a barra encostada numa chapa só numa das pontas vai junto na outra, para não ficar torta
        de_lado = {(i, k): d for _x, f in self.pares for i, k, d in f.desvios}
        for pontas, f in soldadas:
            f.desvios += [(x.barra.id, x.k, d) for x in pontas if (d := de_lado.get((x.barra.id, 1 - x.k))) is not None]

    def _chapa_soldada(self, pontas) -> bool:
        x = lm.LigacaoMetalica(tipo=lm.NO, pecas=[pontas[0].banzo.id, *(x.barra.id for x in pontas)],
                               parametros={"prender": lm.SOLDADA, "espessura": self.r.t_simples, "aco": self.r.aco_chapas})
        for lado in (lm.AUTOMATICO, lm.FRENTE, lm.ATRAS):
            try:
                x.parametros = lm.conferir(x.tipo, {**x.parametros, "lado": lado})
                feito = gl.gerar(self.e, x)
            except lm.LigacaoInvalida:
                continue
            if self._vizinhas(feito):                        # no montante curto, a do outro banzo já ocupa o lugar
                continue
            if all(float(np.array(d) @ self.lado.get(i, d)) >= 0 for i, _k, d in feito.desvios):
                self.lado.update({i: np.array(d) for i, _k, d in feito.desvios})
                self.pares.append((x, feito))
                return True
        return False

    # -- o edifício da fabricação
    def _parafuso(self, barras) -> str:
        """O dos critérios ou, na aba estreita, o maior que respeita a borda mínima."""
        aba = min(_maior_face(b, b.angulo)[0] for b in barras)
        menores = [k for k in lm.DIAMETROS if _diametro(k) <= _diametro(self.r.parafuso) + 0.01 and lg.borda_minima(_diametro(k)) <= aba / 2 + 0.5]
        return menores[-1] if menores else self.r.parafuso

    def juntar(self) -> None:
        for x, _f in self.pares:
            x.nome = f"NT{len(self.e.ligacoes_metalicas) + 1}"
        self.saida.chapas = sum(len(f.chapas) for _x, f in self.pares)
        criados, _alterados, _apagados = lm._diferenca(self.e, self.pares)
        for e in criados:
            if e.tipo == "LigacaoMetalica":
                self.e.ligacoes_metalicas.append(e.objeto)
            else:
                getattr(self.e, lm._LISTA_DO_TIPO[e.tipo]).append(e.objeto)
                self.saida.ids.add(e.id)


@dataclass
class _Ponta:
    """A ponta de uma barra da alma num banzo. `d` entra na barra; `G` sai do banzo para o lado dela."""
    barra: object
    prisma: object
    banzo: object
    p: np.ndarray
    d: np.ndarray
    k: int                                                   # 0 no começo da barra, 1 no fim

    def __post_init__(self) -> None:
        a = self.banzo.R[:, 0]
        self.G = _uni(self.d - (self.d @ a) * a)
        # m, do eixo da barra no nó até a face do banzo
        self.face = max(float((self.banzo.origem - self.p) @ self.G + u * (self.banzo.R[:, 1] @ self.G) + v * (self.banzo.R[:, 2] @ self.G))
                        for u, v in self.banzo.secao)

    @property
    def na_face(self) -> tuple[float, float]:
        """m, ao longo do banzo: o que a barra ocupa na face dele."""
        a, sen = self.banzo.R[:, 0], float(self.d @ self.G)
        meio = self.face * float(self.d @ a) / sen
        lado = np.cross(self.d, _uni(np.cross(a, self.G)))
        ws = [(u * float(self.prisma.R[:, 1] @ lado) + v * float(self.prisma.R[:, 2] @ lado)) / sen for u, v in self.prisma.secao]
        return meio - max(map(abs, ws)), meio + max(map(abs, ws))


def _cruzam(pontas) -> bool:
    faixas = sorted((*x.na_face, tuple(np.round(x.G, 1) + 0.0)) for x in pontas)
    return any(a[2] == b[2] and a[1] > b[0] + 0.001 for k, a in enumerate(faixas) for b in faixas[k + 1:])


def _prontas(edificio) -> dict[str, set[int]]:
    """barra → as pontas que uma ligação do modelo já corta."""
    barras, saida = {b.id: b for b in edificio.barras_metalicas}, defaultdict(set)
    for x in edificio.ligacoes_metalicas:
        for i, a, z, _n in x.cortes:
            if i not in barras:
                continue
            a, z = np.array(a, float), np.array(z, float)
            for k, p in enumerate((barras[i].inicio, barras[i].fim)):
                t = min(1.0, max(0.0, float((np.array(p) - a) @ (z - a)) / max(float((z - a) @ (z - a)), 1e-12)))
                if float(np.linalg.norm(a + t * (z - a) - p)) < CHEGA:
                    saida[i].add(k)
    return saida


def _aparar(contorno, altura) -> list:
    """O contorno sem a parte de `altura` negativa (uma por vértice, linear entre eles)."""
    fica = []
    for (a, ha), (b, hb) in zip(zip(contorno, altura), zip((*contorno[1:], contorno[0]), (*altura[1:], altura[0]))):
        if ha >= 0:
            fica.append(a)
        if ha * hb < 0:
            fica.append(tuple(round(x + (y - x) * ha / (ha - hb), 7) for x, y in zip(a, b)))
    return fica


def _se_atravessam(a, b) -> bool:
    """Duas chapas planas de contorno convexo ocupam o mesmo lugar (teorema do eixo separador)."""
    pontos, lados = [], []
    for c in (a, b):
        pontos.append(np.array([c.ponto(x, y, z) for z in c.faixa for x, y in c.contorno]))
        m = len(c.contorno)
        lados.append([np.array(c.normal), *(pontos[-1][(k + 1) % m] - pontos[-1][k] for k in range(m))])
    if (pontos[0].min(0) > pontos[1].max(0)).any() or (pontos[1].min(0) > pontos[0].max(0)).any():
        return False
    eixos = [n for ls in lados for n in (ls[0], *(np.cross(ls[0], q) for q in ls[1:]))] + [np.cross(p, q) for p in lados[0] for q in lados[1]]
    eixos = np.array([e / m for e in eixos if (m := float(np.linalg.norm(e))) > 1e-6])
    pa_, pb = pontos[0] @ eixos.T, pontos[1] @ eixos.T
    return bool((np.minimum(pa_.max(0), pb.max(0)) - np.maximum(pa_.min(0), pb.min(0)) > ENCOSTA).all())


def _uni(v) -> np.ndarray:
    return np.asarray(v, float) / float(np.linalg.norm(v))


def _para_um_lado(n) -> np.ndarray:
    """A normal do plano com o sentido que não depende de quem a calculou; a da cobertura aponta para cima."""
    n = _uni(n)
    return n if next((c for c in (n[2], n[0], n[1]) if abs(c) > 1e-3), 1.0) > 0 else -n


def _diametro(nome: str) -> float:
    from estructo.aco.fabricacao import PARAFUSOS
    return PARAFUSOS[nome][0]


def _face_plana(b, angulo: float, n) -> tuple[float, float]:
    """mm: a maior face reta da seção girada, no lado de trás e no da frente da normal `n`."""
    _s, eu, ev = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, angulo))
    m = np.cross(n, _s)
    ps_ = [(1000 * (u * float(eu @ n) + v * float(ev @ n)), 1000 * (u * float(eu @ m) + v * float(ev @ m))) for u, v in pf.contorno(pf.perfil(b.perfil))]
    saida = []
    for extremo in (min(p[0] for p in ps_), max(p[0] for p in ps_)):
        saida.append(max((abs(p[1] - q[1]) for p, q in zip(ps_, (*ps_[1:], ps_[0])) if abs(p[0] - extremo) < 0.05 and abs(q[0] - extremo) < 0.05), default=0.0))
    return tuple(saida)


def _maior_face(b, angulo: float) -> tuple[float, float]:
    """(a maior face reta em qualquer das posições no esquadro, a do outro lado dela)."""
    _s, eu, ev = bm.eixos_locais(b.inicio, b.fim, angulo)
    return max(tuple(sorted(_face_plana(b, angulo, np.array(n)), reverse=True)) for n in (eu, ev))


def _pe(b) -> tuple:
    """A ponta de baixo da barra: (y, x, z)."""
    x, y, z = min((b.inicio, b.fim), key=lambda p: (round(p[2], 3), round(p[1], 3), round(p[0], 3)))
    return round(y, 3), round(x, 3), round(z, 3)


def _aba_para_cima(b, angulo: float, n) -> float:
    """mm: quanto a aba livre está acima do meio da barra, no plano da chapa; 0 na seção simétrica e na barra que não tem lado de cima."""
    s, eu, ev = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, angulo))
    m = np.cross(n, s)
    if abs(m[2]) < 0.02:
        return 0.0
    ws = [1000 * math.copysign(1.0, m[2]) * (u * float(eu @ m) + v * float(ev @ m)) for u, v in pf.contorno(pf.perfil(b.perfil))]
    return round(sum(ws) / len(ws) - (max(ws) + min(ws)) / 2, 1)


def _giro_na_chapa(b, n, lado: int) -> float:
    """O giro que encosta a maior face da barra na chapa de normal `n`, com a barra do lado `lado` dela. Entre os iguais, o da aba livre em cima,
    para os nós das duas águas saírem iguais, e o mais perto do modelo."""
    n = lado * np.asarray(n, float)
    base = bm.giro_para(b.inicio, b.fim, n)

    def chave(a: float) -> tuple:
        return -round(_face_plana(b, a, n)[0], 1), -_aba_para_cima(b, a, n), round(abs(math.remainder(a - b.angulo, 2 * math.pi)), 6)
    return min((base + k * math.pi / 2 for k in range(4)), key=chave)
