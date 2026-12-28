"""AS.10c: o perfil que segura a escada marinheiro (D-3810 a D-3817). Sem Qt.

As forças que a escada faz nas fixações, com quem sobe em cada degrau, vão ao pórtico em barras e somam-se à verificação da viga, da longarina ou do
pilar em que ela se prende (`NoPortico`). Junto da fixação conferem-se a alma e a mesa do perfil e a solda da travessa no pilar (`conferencias`).

Eixos como em `aco.marinheiro`: x do perfil para quem sobe, y para o lado, z para cima. Forças em kN e kN·m; medidas de ligação em mm.
"""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes_escada as le
from estructo.aco import no_de_tubos as nt
from estructo.aco import torcao_barras as tb
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import E, G, GAMA_A1, Aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import macros_marinheiro as mm
from estructo.modelo import perfis_metalicos as pf

ALINHADO = 0.9998                        # cosseno: a face do perfil está de frente para a escada
EMENDA = 0.02                            # m entre dois trechos do mesmo perfil que se continuam
SEM_FORCA, SEM_MOMENTO = 0.02, 0.01       # kN e kN·m: a peça do pórtico em que a escada faz menos que isto fica sem ela
SOMA = " com quem sobe na escada"        # no nome da combinação
NO_CORRIMAO = " com a força no corrimão"
OS_DOIS = " com quem sobe na escada e a força no corrimão"
SOMAS = (SOMA, NO_CORRIMAO, OS_DOIS)
MOVIMENTO, SOLDA_DO_BRACO = "Movimento da face que segura a escada", "Solda do braço no perfil"
FILETE_MINIMO = 40.0                     # mm: NBR 8800:2024, 6.2.6.2.3


@dataclass
class _EmServico:
    """De uma escada, sem os γ: as forças nos pontos do pórtico e, em cada braço, o torque em volta do centro de torção do perfil (AS.10g)."""
    nomes: list[str]
    casos: np.ndarray                                        # como em `NoPortico._casos`
    bracos: list[tuple]                                      # (elemento, ponto da face, do centro de torção até ela, rumo do perfil, torque por caso)


# --- força no pórtico -------------------------------------------------------------------------------------------------
class NoPortico:
    """O efeito das escadas marinheiro nas peças do pórtico: o pórtico resolvido com forças unitárias em cada ponto de fixação e a envoltória dos
    casos de cada escada, com as fixações firmes e girando. Falso sem escada presa em perfil do pórtico."""

    def __init__(self, edificio, snap, gamas: dict):
        from estructo.aco import marinheiro as am            # aqui: ela importa este módulo
        from estructo.modelo import conjuntos_metalicos as cj
        self.resolvidas: dict[str, am.Resolvida] = {}
        self._vazio(snap)
        macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.MARINHEIRO and c.base]
        if not macros:
            return
        barras, partes, em_servico = barras_do_portico(snap), [], []
        for c in macros:
            try:
                x = self.resolvidas[c.id] = am.resolvida(edificio, c, gamas)
            except am.SemConta:                              # `marinheiro.verificar` avisa
                continue
            forcas, torques, _bracos = self._forcas(x, barras, x.reacoes)
            partes.append(forcas)
            if forcas:
                self._torques.append(torques)
                forcas, _torques, bracos = self._forcas(x, barras, x.em_servico)
                em_servico.append((x.nomes, forcas, bracos))
            self.elementos |= {f.id for f in x.s.fixacoes if f.id in barras}
        self._juntar(partes)
        self.em_servico = [_EmServico(nomes, self._em_pontos(forcas), bracos) for nomes, forcas, bracos in em_servico]

    def _vazio(self, snap) -> None:
        self._pontos: list[tuple[str, float]] = []           # (barra, posição)
        self._casos: list[np.ndarray] = []                   # por escada: caso × 6·pontos
        self._torques: list[dict[str, list]] = []            # por escada: barra → [(posição, torque por caso)]
        self.elementos: set[str] = set()                     # os que a seguram
        self.somados: set[str] = set()                       # os elementos com a força da escada na verificação deles
        self.sem_torcao: dict[str, float] = {}               # nome → kN·m só da escada, nas peças em que a torção fica sem conta
        self.nas_pontas: dict[str, float] = {}               # nome da viga ou barra → kN·m que chega às ligações das pontas
        self.em_servico: list[_EmServico] = []
        self._por_peca: tuple[list, list] = [], []           # (por escada, caso × estação × 6; o pedaço de cada peça)
        self.snap = snap

    def _em_pontos(self, parte: dict[int, np.ndarray]) -> np.ndarray:
        return np.concatenate([parte.get(k, np.zeros((len(next(iter(parte.values()))), 6))) for k in range(len(self._pontos))], axis=1)

    def _juntar(self, partes) -> None:
        for parte in partes:
            if parte:
                self._casos.append(self._em_pontos(parte))
        if self._casos:
            self._resolver()

    def __bool__(self) -> bool:
        return bool(self._casos)

    def _forcas(self, x, barras, reacoes) -> tuple[dict[int, np.ndarray], dict[str, list], list[tuple]]:
        """({ponto: caso × (F, M) globais, no eixo do perfil}, {barra: [(posição, torque por caso)]}, os `bracos` de `_EmServico`)."""
        saida: dict[int, np.ndarray] = {}
        bracos: list[tuple] = []
        torques: dict[str, list] = defaultdict(list)
        giro = np.array([x.s.n, x.s.w, (0.0, 0.0, 1.0)])
        for n, (k, _lado) in x.m.presos.items():
            f = x.s.fixacoes[k]
            if f.id not in barras:
                continue
            p = x.s.ponto(*x.m.nos[n])
            F, M = -reacoes[n][:, :3] @ giro, -reacoes[n][:, 3:] @ giro
            q = x.apoios[k]                                  # o braço conta do eixo da peça, e não do eixo do pórtico, que pode estar no topo da viga
            s, _u, _v = q.local(p)
            eixo, ao_longo, largura = q.origem + s * q.R[:, 0], q.R[:, 0], q.R[:, 1]
            # a flexão conta do eixo da peça; a torção, do centro de torção, que no U fica atrás da alma (D-3813)
            no_eixo = M + np.cross(p - eixo, F)
            do_centro = p - eixo - tb.centro_de_torcao(secao(q.nome)) * largura
            torcao = (M + np.cross(do_centro, F)) @ ao_longo
            if x.com_giro and not f.travessa and secao(q.nome).forma in tb.ABERTAS:
                torcao = np.tile(torcao[len(torcao) // 2:], 2)              # a viga aberta gira com o braço: não o engasta (D-3813)
            M = no_eixo + np.outer(torcao - no_eixo @ ao_longo, ao_longo)
            i, barra = self._ponto(p, barras[f.id])
            saida[i] = saida.get(i, 0.0) + np.concatenate([F, M], axis=1)
            sinal = math.copysign(1.0, ao_longo[np.abs(ao_longo).argmax()])                       # o mesmo em toda a peça, qualquer que seja o sentido do trecho
            torques[barra].append((sinal * float(p @ ao_longo), sinal * torcao))
            bracos.append((f.id, p, do_centro, ao_longo, torcao))
        return saida, torques, bracos

    def _ponto(self, p, barras) -> tuple[int, str]:
        """O ponto do pórtico mais perto de `p` nas `barras` do elemento, e a barra dele."""
        _longe, _o, barra, t = min((*_na_reta(p, a, b), i, _posicao(p, a, b)) for i, a, b in barras)
        L = next(float(np.linalg.norm(b - a)) for i, a, b in barras if i == barra)
        ponto = (barra, min(round(t, 4), math.floor(L * 1e6) / 1e6))
        if ponto not in self._pontos:
            self._pontos.append(ponto)
        return self._pontos.index(ponto), barra

    def _a_parte(self, _n: int, _peca) -> bool:
        """Se a torção da parte `n` naquela peça tem conta própria, fora do limite (`guarda_corpo_no_portico`)."""
        return False

    def _resolver(self) -> None:
        from estructo.analitico import combinacoes as cm
        from estructo.analitico import contrato as ct
        origem = {b.id: b.origem for b in self.snap.barras}
        casos, cargas = [], []
        for i, (barra, t) in enumerate(self._pontos):
            for j in range(6):
                nome = f"{type(self).__name__} {6 * i + j}"
                um = tuple(1.0 if j == q else 0.0 for q in range(6))
                casos.append(replace(self.snap.casos[0], id=nome, descricao="força unitária na fixação", tipo="", psi=None, articulado=False))
                cargas.append(ct.CargaConcentrada(ct.id_curto("CEM", nome, barra, t), nome, barra, t, um[:3], um[3:], (replace(origem[barra][0], papel="carga"),)))
        self._local = replace(self.snap, casos=tuple(casos), cargas=(), cargas_concentradas=tuple(cargas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                              deformacoes_impostas=(), hash="")
        self._resultados = cm.resolver_casos(self._local)

    def estacoes(self, barra: str, ests: list) -> list:
        """As estações da barra com os pontos de fixação, dos dois lados da força."""
        from estructo.analitico.combinacoes import Estacao
        ts = [t for b, t in self._pontos if b == barra and ests[0].x + 1e-4 < t < ests[-1].x - 1e-4]         # na ponta, a força vai direto ao nó
        return sorted([*ests, *(Estacao(barra, t, lado) for t in ts for lado in ("esq", "dir"))], key=lambda e: (e.x, e.lado == "dir")) if ts else ests

    def por_caso(self, grupos) -> list[np.ndarray]:
        """De cada escada: caso × estação × (N, Vy, Vz, T, My, Mz)."""
        from estructo.analitico import combinacoes as cm
        preparo: dict = {}
        unitarios = np.stack([np.asarray(cm.esforcos_em_bloco(self._local, self._resultados[c.id], grupos, preparo)) for c in self._local.casos])
        return [np.tensordot(casos, unitarios, axes=(1, 0)) for casos in self._casos]

    def envoltorias(self, pecas, grupos, linhas: dict[str, str], emendadas) -> dict[int, tuple[np.ndarray, np.ndarray]]:
        """{peça: (mínimo, máximo), estação × (N, Vy, Vz, T, My, Mz)}, entre os casos, das que a escada solicita: soma das escadas, uma pessoa em cada uma. A torção é a
        maior do elemento (`torcao_barras.maior_torcao`), nos dois sentidos. `grupos`: as estações das barras de todas as peças, em ordem; `linhas`: barra → pilar das que
        fazem um só; `emendadas`: os nomes das que seguem na mesma reta sem apoio."""
        todas, saida, g = self.por_caso(grupos), {}, 0
        menos, mais = (sum(sinal * np.maximum((sinal * q).max(axis=0), 0.0) for q in todas) for sinal in (-1.0, 1.0))
        onde, inteiros = [], defaultdict(list)
        for k, p in enumerate(pecas):
            i = onde[-1].stop if onde else 0
            onde.append(slice(i, i + sum(len(e) for _b, e in grupos[g:g + len(p.barras)])))
            g += len(p.barras)
            # o pilar é um só da base ao topo; a viga e a terça se partem nos apoios
            inteiros[linhas.get(p.elemento.id, p.elemento.id) if p.tipo == "Pilar" else k].append(k)
        self._por_peca = todas, onde
        for ks in inteiros.values():
            i = np.concatenate([np.arange(onde[k].start, onde[k].stop) for k in ks])
            pontas = {0, len(i) - 1, onde[ks[0]].stop - onde[ks[0]].start - 1, len(i) - onde[ks[-1]].stop + onde[ks[-1]].start}      # a barra pode descer
            barras = [b.id for k in ks for b in pecas[k].barras]
            torcao = sum(tb.maior_torcao(q[:, i, 3], pontas, [t for b in barras for t in dela.get(b, ())]) for n, (q, dela) in enumerate(zip(todas, self._torques)) if not self._a_parte(n, pecas[ks[0]]))
            for k in ks:
                a, b, p = menos[onde[k]].copy(), mais[onde[k]].copy(), pecas[k]
                a[:, 3], b[:, 3] = -torcao, torcao
                maior = np.maximum(-a, b).max(axis=0)
                if p.elemento.id in self.elementos or maior[:3].max() > SEM_FORCA or maior[3:].max() > SEM_MOMENTO:
                    saida[k] = a, b
                    self.somados.add(p.elemento.id)
                    if torcao > SEM_MOMENTO and p.tipo != "Pilar":
                        self.nas_pontas[p.elemento.nome] = max(self.nas_pontas.get(p.elemento.nome, 0.0), torcao)
                    # na emenda de dois perfis o empenamento de um passa ao outro, e o limite de cada um deixa de valer
                    if torcao > SEM_MOMENTO and (len({pecas[q].perfil for q in ks}) > 1 or p.elemento.nome in emendadas or not tb.tem_conta(secao(p.perfil)) or pf.perfil(p.perfil).alturas):
                        self.sem_torcao[p.elemento.nome] = max(self.sem_torcao.get(p.elemento.nome, 0.0), torcao)
        return saida


    def na_peca(self, k: int) -> list[np.ndarray]:
        """De cada escada, os esforços de projeto na peça `k`: caso × estação × 6. Depois de `envoltorias`."""
        return [q[:, self._por_peca[1][k]] for q in self._por_peca[0]]

    # --- em serviço (D-3815) --------------------------------------------------------------------------------------------
    @staticmethod
    def _vaos(peca) -> list[tuple[float, float, str]]:
        """[(começo, fim, a ponta solta)] dos vãos da peça; vazio na barra curva e na que só faz parte de um vão."""
        if peca.linha or getattr(peca.elemento, "flecha", 0.0) or not peca.vaos and peca.livre == "ij":
            return []
        if peca.vaos:
            vaos = [(v.desde, v.desde + v.L, "") if v.fim is not None else (v.desde, v.desde + v.L, "j") if v.trecho[1] > v.desde + 1e-6 else (v.desde - v.L, v.desde, "i")
                    for v in peca.vaos]
        else:
            pontos = [0.0, *peca.apoios, peca.L]
            vaos = [(a, b, "i" if a == 0.0 and "i" in peca.livre else "j" if b == peca.L and "j" in peca.livre else "") for a, b in itertools.pairwise(pontos)]
        return vaos if all(a > -1e-3 and b < peca.L + 1e-3 for a, b, _s in vaos) else []

    @classmethod
    def _planos(cls, peca) -> tuple[list[tuple], list[tuple]]:
        """([(direção, vãos)], vãos do giro), vazios onde o movimento não tem conta. No pilar cada direção tem os pontos que o seguram nela; na viga e na terça a direção é
        None, com o deslocamento nas duas."""
        if peca.no_pilar is not None:
            return (list(peca.no_pilar.planos), list(peca.no_pilar.torcao)) if peca.no_pilar.torcao else ([], [])
        vaos = cls._vaos(peca) if peca.tipo != "Pilar" else []
        return ([(None, vaos)], vaos) if vaos else ([], [])

    def sem_movimento(self, pecas, ids) -> list[str]:
        """Os nomes dos elementos `ids` em que `movimentos` não tem conta."""
        return sorted({p.elemento.nome for p in pecas if p.elemento.id in ids and not self._planos(p)[0]})

    def movimentos(self, v, k: int, peca) -> list[list[tuple]]:
        """De cada escada, [(posição na peça, m por caso, vão, nomes dos casos)] nos pontos em que ela se prende na peça `k`: o quanto a face do perfil anda, de través, em
        relação à reta entre os apoios dele, em cada plano de `_planos`. Soma a flexão da peça e o giro em volta do centro de torção, com as pontas do vão seguras. `peca`: com
        o perfil que se verifica; `v`: o `Verificador`. As outras escadas da mesma peça entram com o pior caso delas."""
        planos, da_torcao = self._planos(peca)
        if not planos:
            return []
        j, (ests, xs, _b), s = v._juncoes, v._estacoes[k], secao(peca.perfil)  # noqa: SLF001
        de, rumo = np.array(j.xyz[peca.barras[0].no_i], float), np.asarray(j.direcao(peca.barras[0]), float)
        inteiro, fora = (peca.no_pilar.ids, peca.no_pilar.estacoes) if peca.no_pilar is not None else ({peca.elemento.id}, ())
        todos = [[(float((p - de) @ rumo), ident, *resto) for ident, p, *resto in q.bracos if ident in inteiro] for q in self.em_servico]
        aqui = [[(x, braco) for x, ident, braco, *_r in dela if ident == peca.elemento.id and -1e-3 <= x <= peca.L + 1e-3] for dela in todos]
        if not any(aqui):
            return []
        # com outro perfil a flecha acompanha a inércia: a de `iy` na largura e a de `ix` na altura da seção
        antes, (_x, largura, altura) = secao(v.pecas[k].perfil), np.array(j.eixos[peca.barras[0].id], float)
        muda = antes.iy / s.iy * np.outer(largura, largura) + antes.ix / s.ix * np.outer(altura, altura)
        onde = np.concatenate([xs, [t for t, _e in fora]])
        ordem = np.argsort(onde, kind="stable")
        onde = onde[ordem]
        anda = [w[:, ordem] @ muda for w in v._andam_com_a_escada(k, [*ests, *(e for _t, e in fora)])]  # noqa: SLF001
        no_vao = lambda vaos, x: min(vaos, key=lambda q: max(q[0] - x, x - q[1]))  # noqa: E731
        saida: list[list[tuple]] = []
        for n, meus in enumerate(aqui):
            saida.append([])
            for (x, braco), (direcao, vaos) in itertools.product(meus, planos):
                (a, b, solta), (c, d, sem_fim), por_escada = no_vao(vaos, x), no_vao(da_torcao, x), []
                for w, dela in zip(anda, todos):
                    em = lambda t, w=w: _entre(w, onde, t)  # noqa: E731
                    reta = em(b) if solta == "i" else em(a) if solta == "j" else em(a) + (em(b) - em(a)) * (x - a) / (b - a)
                    torques = [(t - c, float(eixo @ rumo) * m) for t, _i, _b, eixo, m in dela if c - 1e-3 <= t <= d + 1e-3]
                    teta = giro(s, d - c, torques, x - c, sem_fim) if torques else np.zeros(len(w))
                    passo = em(x) - reta + teta[:, None] * np.cross(rumo, braco)
                    por_escada.append(np.linalg.norm(passo, axis=1) if direcao is None else np.abs(passo @ direcao))
                outras = sum(float(u.max()) for i, u in enumerate(por_escada) if i != n)
                saida[-1].append((x, por_escada[n] + outras, (b - a) * (2.0 if solta else 1.0), self.em_servico[n].nomes))
        return saida


def _entre(w: np.ndarray, xs, t: float) -> np.ndarray:
    """`w`: caso × estação × 3, na abscissa `t`."""
    i = min(max(int(np.searchsorted(xs, t)), 1), len(xs) - 1)
    d = xs[i] - xs[i - 1]
    r = min(max((t - xs[i - 1]) / d, 0.0), 1.0) if d > 1e-9 else 0.0
    return w[:, i - 1] * (1 - r) + w[:, i] * r


def giro(s: SecaoAco, L: float, torques, x: float, solta: str) -> np.ndarray:
    """rad por caso, em `x`, da barra de comprimento `L` com os `torques` [(posição, kN·m por caso)]. As duas pontas seguram o giro e deixam empenar: G·J·θ é o momento da viga
    biapoiada com os torques no lugar das forças, menos a·sh((L − s)/a)·sh(x/a)/sh(L/a) de cada um (Vlasov). `solta`: a ponta livre do balanço, onde fica só a torção de
    Saint-Venant, que dá mais giro. O mesmo no tubo e nas seções sem constante de empenamento."""
    a = math.sqrt(E * s.cw / (G * s.j)) if s.forma in tb.ABERTAS and tb.tem_conta(s) else 0.0
    soma = 0.0
    for onde, t in torques:
        if solta:
            braco = min(x, onde) if solta == "j" else L - max(x, onde)
        else:
            p, q = min(x, onde), max(x, onde)
            braco = p * (L - q) / L
            if a > L / 200:                                  # abaixo disso o empenamento se apaga junto do torque
                braco -= a * math.sinh((L - q) / a) * math.sinh(p / a) / math.sinh(L / a)
        soma = soma + braco * np.asarray(t, float)
    return soma / (1e3 * G * s.j)


def barras_do_portico(snap) -> dict[str, list]:
    """{elemento: [(barra, começo, fim)]}, sem os elos rígidos."""
    from estructo.analitico.cargas import _Geometria
    geo, barras = _Geometria(snap), defaultdict(list)
    for b in snap.barras:
        if b.tipo != "elo_rigido" and b.origem:
            barras[b.origem[0].elemento_id].append((b.id, *(np.array(p, float) for p in geo.trecho(b.id)[:2])))
    return barras


def _posicao(p, a, b) -> float:
    L = float(np.linalg.norm(b - a))
    return min(max(float((p - a) @ (b - a)) / L, 0.0), L) if L > 1e-9 else 0.0


def _na_reta(p, a, b) -> tuple[float, tuple]:
    """(distância ao trecho, desempate pela geometria)."""
    L = float(np.linalg.norm(b - a))
    return round(float(np.linalg.norm(p - a - (_posicao(p, a, b) / L if L > 1e-9 else 0.0) * (b - a))), 6), tuple(np.round([*a, *b], 6).tolist())


def somar(esforcos: np.ndarray, menos: np.ndarray, mais: np.ndarray) -> np.ndarray:
    """As combinações duas vezes, com a normal da escada comprimindo e tracionando; os outros esforços crescem no sinal que já têm."""
    maior, saida = np.maximum(-menos, mais), []
    for normal in (menos[:, 0], mais[:, 0]):
        x = esforcos + np.where(esforcos < 0, -maior, maior)
        x[..., 0] = esforcos[..., 0] + normal
        saida.append(x)
    return np.concatenate(saida)


def misturar(forcas: np.ndarray, nomes: list[str]) -> tuple[np.ndarray, list[str]]:
    """`forcas`: combinação × peça do nó × …, nas três vezes de `somar`. Acrescenta as em que a escada comprime umas peças do nó e traciona outras."""
    n = len(forcas) // 3
    mistas = list(itertools.product((1, 2), repeat=forcas.shape[1]))[1:-1]
    partes = [np.stack([forcas[q * n:(q + 1) * n, j] for j, q in enumerate(quais)], axis=1) for quais in mistas]
    return np.concatenate([forcas, *partes]), [*nomes, *nomes[n:2 * n] * len(mistas)]


# --- alma e mesa do perfil --------------------------------------------------------------------------------------------
def _largura(meia: float, entre: float, pontas: tuple[float, float]) -> float:
    """mm: `meia` de cada lado da força, até a ponta da peça e o meio caminho da outra força."""
    return sum(min(meia, entre, e) for e in pontas)


def alma_de_frente(f: float, s: SecaoAco, aco: Aco, entre: float, pontas: tuple[float, float]) -> Conferencia:
    """A força perpendicular à alma leva uma faixa dela a vencer de mesa a mesa: F·h/4 ≤ ℓ·tw²/4·fy/γa1, com ℓ espalhada a 45°, como no topo da escada
    reta (D-3639)."""
    h, tw = 1000 * s.h, 1000 * s.tw
    larg = _largura(h / 2, entre, pontas)
    return Conferencia("Flexão da alma do apoio", "5.4.2", f, larg * tw * tw * aco.fy / (h * GAMA_A1) / 1e3, passos=(
        ba.Passo("faixa", larg, "mm"), ba.Passo("h", h, "mm"), ba.Passo("tw", tw, "mm"), ba.Passo("fy", aco.fy, "MPa")))


def mesa_do_u(f: float, s: SecaoAco, aco: Aco, parafuso: float, carregada: float, entre: float, pontas: tuple[float, float]) -> Conferencia:
    """A mesa do U de frente, em balanço da alma até o meio dela, onde a força chega. `parafuso`: do meio da placa a cada um, ou zero no braço soldado, de largura
    `carregada`. Cada força se espalha 1,75 vez o balanço de cada lado, como em 6.3.5.2. A parede mais fina, alma ou mesa, resiste."""
    b, t = 1000 * (s.b / 2 - s.tw), 1000 * min(s.tw, s.tf)
    larg = 2 * min(1.75 * b, parafuso) + _largura(1.75 * b, entre - parafuso, tuple(e - parafuso for e in pontas)) if parafuso else \
        _largura(carregada / 2 + 1.75 * b, entre, pontas)
    return Conferencia("Flexão da mesa do apoio", "5.4.2", f * b / 1e3, larg * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
        ba.Passo("F", f, "kN"), ba.Passo("balanço", b, "mm"), ba.Passo("faixa", larg, "mm"), ba.Passo("t", t, "mm"), ba.Passo("fy", aco.fy, "MPa")))


def na_mesa_do_i(puxa: float, aperta: float, s: SecaoAco, aco: Aco, ln: float, ponta: float, comprimento: float, flexao: bool = True) -> list[Conferencia]:
    """NBR 8800:2024, 5.7.2 a 5.7.5, com a força na linha da alma. `ln`: comprimento de atuação; `ponta`: da força à ponta da peça; `comprimento`: o destravado, a peça
    inteira. `flexao`: falso quando a mesa se confere pelos parafusos."""
    fy, tw, tf, d, bf = aco.fy, 1000 * s.tw, 1000 * s.tf, 1000 * s.h, 1000 * s.b
    k = tf + 1000 * s.raio
    maior, passos = max(puxa, aperta), (ba.Passo("tw", tw, "mm"), ba.Passo("tf", tf, "mm"), ba.Passo("ℓn", ln, "mm"), ba.Passo("fy", fy, "MPa"))
    saida = [Conferencia("Escoamento local da alma do apoio", "5.7.3", maior, 1.10 * ((5.0 if ponta > d else 2.5) * k + ln) * fy * tw / GAMA_A1 / 1e3, passos=(*passos, ba.Passo("k", k, "mm")))]
    if flexao and puxa > 0.0:
        saida.append(Conferencia("Flexão da mesa do apoio", "5.7.2", puxa, 6.25 * tf * tf * fy / GAMA_A1 * (0.5 if ponta < 10 * tf else 1.0) / 1e3, passos=passos))
    if aperta > 0.0:
        c, esbelta = ln / d, (tw / tf) ** 1.5
        fator = 0.66 * (1 + 3 * c * esbelta) if ponta >= d / 2 else 0.33 * (1 + (3 * c if c <= 0.2 else 4 * c - 0.2) * esbelta)
        saida.append(Conferencia("Enrugamento da alma do apoio", "5.7.4", aperta, fator * tw * tw * math.sqrt(E * fy * tf / tw) / GAMA_A1 / 1e3, passos=passos))
        h = 1000 * ba.altura_plana(s)
        r = (h / tw) / (comprimento / bf)
        # com a mesa livre para girar; Cr = 32E, do momento abaixo do início do escoamento: acima dele a linha da flexão da peça já reprova
        if r <= 1.70:
            saida.append(Conferencia("Flambagem lateral da alma do apoio", "5.7.5", aperta, 32 * E * tw ** 3 * tf / (GAMA_A1 * h * h) * 0.37 * r ** 3 / 1e3, passos=(
                *passos, ba.Passo("h", h, "mm"), ba.Passo("ℓ", comprimento, "mm"))))
    return saida


def ponta_da_mesa(fx: float, fy: float, my: float, s: SecaoAco, aco: Aco, alto: float) -> Conferencia:
    """A travessa soldada nas pontas das mesas do pilar, com a alma dele de frente: meia mesa em balanço da alma, `alto` mm ao longo do pilar. `fx`, a força no rumo da alma;
    `fy`, a de lado, que flete a mesa; `my`, o momento no plano dela."""
    t, b, fyd = 1000 * s.tf, 1000 * (s.b - s.tw) / 2, aco.fy / GAMA_A1
    chi = ba.fator_chi(2.1 * b * math.sqrt(12) / t * math.sqrt(aco.fy / E) / math.pi)
    soma = 1e3 * fx / (chi * t * alto * fyd) + 1e3 * fy * b / (alto * t * t / 4 * fyd) + 1e6 * my / (t * alto * alto / 4 * fyd)
    return Conferencia("Flexão da mesa do apoio", "5.5.1.2", float(soma), 1.0, "", passos=(
        ba.Passo("N", fx, "kN"), ba.Passo("força de lado", fy, "kN"), ba.Passo("M", my, "kN·m"), ba.Passo("balanço", b, "mm"), ba.Passo("tf", t, "mm"), ba.Passo("χ", chi, ""),
        ba.Passo("altura", alto, "mm")))


# --- parede do pilar em tubo ou U ---------------------------------------------------------------------------------------
def parede_do_tubo(f, m, s: SecaoAco, aco: Aco, da_travessa: Aco, de_mesa: bool, linha: float, t1: float, alto: float, ponta: float, n: float) -> list[Conferencia]:
    """Os dois filetes deitados da travessa como duas chapas de través na face do tubo (D-3814): AISC 360, 9-44, 9-43 e J10-2, com γa1, e o que a NBR 16239 pede a mais.
    `f` (kN) e `m` (kN·m) no centro da face, x para fora dela; `linha`, o comprimento de cada filete, `t1`, a espessura da travessa, `alto`, entre os filetes, e `ponta`, da
    força à ponta do pilar, em mm; `n`: tensão no pilar sobre fy."""
    b, h, t, fy = *((1000 * s.b, 1000 * s.h) if de_mesa else (1000 * s.h, 1000 * s.b)), 1000 * s.tw, aco.fy / GAMA_A1 / 1e3
    f, m = [float(q) for q in f], [float(q) for q in m]
    beta, solta = linha / b, ponta - alto / 2
    kn = min(1.0, max(1.3 - 0.4 * n / beta, 0.4))
    # em cada filete: metade da força, o binário do momento e a ponta mais puxada pelo momento de lado
    por_linha = abs(f[0]) / 2 + 1000 * abs(m[1]) / alto + 3000 * abs(m[2]) / linha
    livre = math.sqrt(1 - beta)
    perto = 0.5 if solta < b * livre else 1.0                # a charneira não se forma inteira
    face = kn * fy * t * t * (2 * t1 / b / (1 - beta) + 4 / livre) * perto
    puncao = 0.60 * fy * t * (2 * t1 + 2 * min(10 * linha * t / b, linha)) * perto
    k = 1.5 * t
    lado = 2 * fy * t * ((5.0 if solta > h else 2.5) * k + t1)
    enruga = 2 * (0.66 if solta >= h / 2 else 0.33) * t * t * math.sqrt(E * aco.fy) / GAMA_A1 / 1e3
    passos = (ba.Passo("β", beta, ""), ba.Passo("t", t, "mm"), ba.Passo("filete", linha, "mm"), ba.Passo("fy", aco.fy, "MPa"))
    # os dois filetes cedendo juntos, como o contorno de um tubo da altura da travessa
    eta = alto / b
    alta = nt.GAMA_N if max(aco.fy, da_travessa.fy) > nt.FY_CHEIO else 1.0
    base = 1.1 * kn * fy * t * t * perto / alta
    esmaga = 1.1 * fy * t * (2 * t1 + (10.0 if solta > h else 5.0) * t) / alta        # como se a travessa sempre chegasse às paredes de lado
    # a mesa da travessa só carrega perto das paredes de lado do pilar
    eficaz = min(1.0, 10 * t / b * aco.fy * t / (da_travessa.fy * t1)) * linha
    juntos = abs(f[0]) / (base * (2 * eta / (1 - beta) + 4 / livre)) + 1000 * (abs(m[1]) / alto + 3 * abs(m[2]) / linha) / (base * (1 / (2 * eta) + 2 / livre + eta / (1 - beta)))
    return [Conferencia("Flexão da parede do pilar", "AISC 360, 9-44", por_linha, face, passos=(*passos, ba.Passo("Qf", kn, ""))),
            Conferencia("Flexão da parede do pilar, os dois filetes juntos", nt.ITEM, float(juntos), 1.0, "", passos=passos),
            Conferencia("Largura eficaz da travessa na parede do pilar", "NBR 16239, Tab. 22", por_linha, da_travessa.fy * t1 * eficaz / GAMA_A1 / alta / 1e3, passos=(
                *passos, ba.Passo("bef", eficaz, "mm"), ba.Passo("t da travessa", t1, "mm"), ba.Passo("fy da travessa", da_travessa.fy, "MPa"))),
            Conferencia("Punção na parede do pilar", "AISC 360, 9-43", por_linha, puncao, passos=passos),
            Conferencia("Escoamento das paredes de lado do pilar", "AISC 360, J10-2", por_linha, lado, passos=(*passos, ba.Passo("k", k, "mm"))),
            Conferencia("Enrugamento das paredes de lado do pilar", "5.7.4", por_linha, enruga, passos=passos),
            Conferencia("Esmagamento das paredes de lado do pilar", "NBR 16239, Tab. 22", por_linha, esmaga, passos=(*passos, ba.Passo("t da travessa", t1, "mm")))]


def parede_do_u(f, m, s: SecaoAco, aco: Aco, de_mesa: bool, alto: float, ponta: float, n: float) -> Conferencia:
    """A travessa soldada na mesa do pilar em U, em balanço da alma até o meio dela, ou nas costas da alma, que vence de mesa a mesa. Cada filete leva metade da força e o
    binário do momento; o momento de lado flete a parede direto. Faixas como em `mesa_do_u` e `alma_de_frente`. A tensão do pilar sobre fy, `n`, atravessa a faixa e tira
    resistência dela: von Mises em estado plano, (1 − r²)/√(1 − 3r²/4) do momento plástico, com r = n·γa1."""
    f, m = [float(q) for q in f], [float(q) for q in m]
    cada = abs(f[0]) / 2 + 1000 * abs(m[1]) / alto
    if de_mesa:
        vao, t = 1000 * (s.b / 2 - s.tw), 1000 * min(s.tw, s.tf)
        espalha, na_parede = 1.75 * vao, cada * vao / 1e3 + abs(m[2]) / 2
    else:
        vao, t = 1000 * s.h, 1000 * s.tw
        espalha, na_parede = vao / 2, cada * vao / 4e3 + abs(m[2]) / 4
    faixa = min(espalha, alto / 2) + min(espalha, max(ponta - alto / 2, 0.0))
    r = n * GAMA_A1                                          # a faixa resiste com fy/γa1
    kn = (1 - r * r) / math.sqrt(1 - 0.75 * r * r) if r < 1.0 else 0.0
    return Conferencia("Flexão da parede do pilar", "5.4.2", na_parede, kn * faixa * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
        ba.Passo("em cada filete", cada, "kN"), ba.Passo("vão da parede", vao, "mm"), ba.Passo("faixa", faixa, "mm"), ba.Passo("t", t, "mm"), ba.Passo("tensão do pilar/fy", n, ""),
        ba.Passo("kn", kn, ""), ba.Passo("fy", aco.fy, "MPa")))


# --- solda da travessa ------------------------------------------------------------------------------------------------
def grupo_de_filetes(titulo: str, linhas, forca, momento, perna: float, fw: float) -> Conferencia:
    """Filetes num plano, tratados como linhas elásticas: `linhas` = [((y, z), (y, z))] em mm, `forca` = (x, y, z) em kN e `momento` em kN·m no centro delas, x para fora do
    plano. A maior resultante por mm entre as pontas dos filetes."""
    a, b = (np.array([q[k] for q in linhas], float) for k in (0, 1))
    comp = np.linalg.norm(b - a, axis=1)
    L, meio = float(comp.sum()), (a + b) / 2
    c = (comp[:, None] * meio).sum(axis=0) / L
    # ∫ y² ao longo de cada linha: L·(ym² + Δ²/12)
    iz, iy = (comp[:, None] * ((meio - c) ** 2 + (b - a) ** 2 / 12)).sum(axis=0)
    F, M = 1e3 * np.asarray(forca, float), 1e6 * np.asarray(momento, float)
    M = M - np.cross((0.0, *c), F)
    p = np.concatenate([a, b]) - c
    q = np.column_stack([F[0] / L + M[1] * p[:, 1] / iy - M[2] * p[:, 0] / iz, F[1] / L - M[0] * p[:, 1] / (iy + iz), F[2] / L + M[0] * p[:, 0] / (iy + iz)])
    pior = float(np.linalg.norm(q, axis=1).max())
    return le.cordao(titulo, pior, perna, fw, ba.Passo("Fx", abs(F[0]) / 1e3, "kN"), ba.Passo("V", float(np.hypot(F[1], F[2])) / 1e3, "kN"),
                     ba.Passo("M", float(np.linalg.norm(M)) / 1e6, "kN·m"), ba.Passo("comprimento", L, "mm"))


def face_plana(nome: str, de_mesa: bool, costas: bool, na_alma: bool = False) -> tuple[float, float] | None:
    """mm, do eixo do perfil, na largura (`de_mesa`) ou na altura: a parte plana da face que olha para a escada. `costas`: a da alma do U; `na_alma`: a do I e a do lado
    aberto do U, entre as mesas. None: sem face para um filete."""
    p = pf.perfil(nome)
    lado = (p.b if de_mesa else p.h) / 2
    dobra = 2 * p.tw if p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else 0.0
    if p.forma == "I" and de_mesa:
        return -lado, lado
    if p.forma == "TR":
        return 2 * p.tw - lado, lado - 2 * p.tw
    if p.forma in ("U", "Ue") and de_mesa:                   # a borda solta da mesa, sem enrijecedor, é reta até o fim
        return dobra - lado, lado - (dobra if p.forma == "Ue" else 0.0)
    if p.forma in ("U", "Ue") and costas:
        return dobra - lado, lado - dobra
    if na_alma and p.forma in ("I", "U", "Ue"):
        canto = dobra or p.tf + pf.raio_de_concordancia(p)
        return canto - lado, lado - canto
    return None


def face_do_braco(s, f, q) -> tuple[float, float] | None:
    """mm, na vertical, do eixo do braço da fixação `f` ao fim de baixo e ao de cima da face plana do perfil deitado do prisma `q`."""
    _s, para_u, para_v = (float(e @ s.n) for e in q.R.T)
    if max(abs(para_u), abs(para_v)) < ALINHADO:
        return None
    de_mesa = abs(para_v) >= ALINHADO
    sobe = float(q.R[2, 1 if de_mesa else 2])
    plana = face_plana(q.nome, de_mesa, para_u < 0, True)
    if plana is None or abs(sobe) < ALINHADO:
        return None
    aqui = 1000 * float(q.local(s.ponto(f.face, 0.0, f.z))[1 if de_mesa else 2])
    a, b = sorted(math.copysign(1.0, sobe) * (x - aqui) for x in plana)
    return a, b


def filetes_do_braco(face: tuple[float, float], braco: SecaoAco, perna: float) -> list | None:
    """As linhas de filete, em mm a partir do eixo do braço, do tubo soldado na face plana de `face[0]` a `face[1]`, na vertical: os dois lados em pé, no que a face alcança,
    e os deitados que nela cabem com a perna. None: só os em pé, e curtos demais para contar."""
    b, h = 500 * braco.b, 500 * braco.h
    de, ate = max(face[0], -h), min(face[1], h)
    deitados = [((-b, z), (b, z)) for z, cabe in ((h, face[1] >= h + perna), (-h, face[0] <= -h - perna)) if cabe]
    if ate - de < (0.0 if deitados else max(FILETE_MINIMO, 4 * perna)):
        return None
    return [*(((y, de), (y, ate)) for y in (b, -b)), *deitados]


def filetes_da_travessa(nome: str, de_mesa: bool, travessa: str, pontas: tuple[float, float], costas: bool = False) -> list | None:
    """As linhas de filete da travessa no pilar `nome`, em mm, a partir do eixo dele. `de_mesa`: a mesa, ou a face da largura, está de frente; `pontas`: as da travessa.
    `costas`: a alma do U está de frente. Na face plana, em cima e embaixo da travessa; nas pontas das mesas do I, em pé, dos dois lados de cada uma. None: sem face
    para ela."""
    p, u = pf.perfil(nome), pf.perfil(travessa)
    canto = 2 * u.tw if u.familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else 0.0
    if p.forma == "I" and not de_mesa:
        z = u.h / 2 - canto
        return [((y, -z), (y, z)) for lado in (1, -1) for y in (lado * p.h / 2, lado * (p.h / 2 - p.tf))]
    plana = face_plana(nome, de_mesa, costas)
    if plana is None:
        return None
    a, b = max(plana[0], pontas[0]), min(plana[1], pontas[1])
    return [((a, z), (b, z)) for z in (u.h / 2, -u.h / 2)] if b > a else None


def perna_na_dobra(perna: float, travessa: str) -> float:
    """mm: na dobra do U, com raio R de 10 mm ou mais, a garganta não passa de 5R/16 (Tabela 7); abaixo disso conta o filete."""
    u = pf.perfil(travessa)
    R = 2 * u.tw if u.familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else 0.0
    return min(perna, 5 * R / 16 * math.sqrt(2)) if R >= 10.0 else perna


# --- em cada fixação --------------------------------------------------------------------------------------------------
def prisma_da_fixacao(s, f, prismas) -> object | None:
    """O trecho do perfil `f.id` que passa pela fixação, com os que o continuam: o pilar vem partido nos pisos."""
    p = s.ponto(f.face, 0.0, f.z)

    def fora(q):
        t, u, v = q.local(p)
        return max(q.s0 - t, t - q.s1, 0.0) + math.hypot(u, v)
    meus = [q for q in prismas if q.id == f.id]
    if not meus:
        return None
    este = min(meus, key=fora)
    s0, s1 = este.s0, este.s1
    trechos = []
    for q in meus:
        a, b = (este.local(q.origem + t * q.R[:, 0]) for t in (q.s0, q.s1))
        if q.nome == este.nome and max(abs(x) for x in (*a[1:], *b[1:])) < 1e-3:
            trechos.append(tuple(sorted((float(a[0]), float(b[0])))))
    for a, b in sorted(trechos):                             # para cima e, na volta, para baixo
        s1 = max(s1, b) if a <= s1 + EMENDA else s1
    for a, b in sorted(trechos, reverse=True):
        s0 = min(s0, a) if b >= s0 - EMENDA else s0
    return replace(este, s0=s0, s1=s1)


def conferencias(x, k: int, aco_do_perfil, falta, solda: tuple[float, float] | None, tensao: float = 1.0):
    """A função (forças da escada nos dois lados da fixação `k`: {lado: (F, M)}) → (conferências do perfil, conferências da solda da travessa). `solda`: (perna, fw);
    `tensao`: a do pilar sobre fy."""
    s, f, q, v = x.s, x.s.fixacoes[k], x.apoios[k], x.v
    p, aco = secao(q.nome), aco_do_perfil(q.nome)
    _s, para_u, para_v = (float(e @ s.n) for e in q.R.T)
    onde = float(q.local(s.ponto(f.face, 0.0, f.z))[0])
    pontas = (1000 * (onde - q.s0), 1000 * (q.s1 - onde))
    comprimento, sem = 1000 * (q.s1 - q.s0), lambda forcas: ([], [])
    if max(abs(para_u), abs(para_v)) < ALINHADO:
        falta(f"alma e da mesa do {q.nome}, que está girado em relação à escada" + (", e da solda da travessa nele" if f.travessa and not f.parafusos else ""))
        return sem
    if p.mesas:
        falta(f"alma e da mesa do {q.nome}, que tem mesas diferentes")
        return sem
    de_mesa = abs(para_v) >= ALINHADO                        # a normal da escada segue a altura do perfil
    if not f.travessa:
        return _na_viga(x, f, p, aco, de_mesa, pontas, comprimento, q.nome, falta) or sem
    trav, da_travessa = secao(v["travessa"]), aco_do_perfil(v["travessa"])
    alto = 1000 * trav.h
    dela = tuple(1000 * (y - f.eixo) for y in mm.pontas_da_travessa(s, f, pf.perfil(v["braco"])))
    linhas = filetes_da_travessa(q.nome, de_mesa, v["travessa"], dela, para_u < 0) if not f.parafusos else None
    if not f.parafusos:
        motivo = "nele não há face plana para ela" if linhas is None else "ela passa da ponta do pilar" if min(pontas) < alto / 2 else "ela não está no modelo" if solda is None else ""
        if motivo:
            falta(f"solda da travessa no pilar ({q.nome}): {motivo}")
            linhas = None
    comprida = math.dist(*linhas[0]) if linhas else 0.0
    # a chapa de través no tubo só tem fórmula centrada na face
    if p.forma != "I" and (not linhas or p.forma == "TR" and abs(linhas[0][0][0] + linhas[0][1][0]) > 1.0):
        falta(f"parede do pilar ({q.nome}) em que a travessa se prende")
        comprida = 0.0

    def conferir(forcas):
        F = sum(a for a, _m in forcas.values())
        # no eixo do pilar, na face dele: os nós ficam a meia largura do U dela
        M = sum(m + np.cross((trav.b / 2, x.na_travessa(k, lado), 0.0), a) for lado, (a, m) in forcas.items())
        perfil, da_solda = [], []
        if linhas is not None:
            da_solda.append(grupo_de_filetes("Solda da travessa no pilar", linhas, F, M, perna_na_dobra(solda[0], v["travessa"]), solda[1]))
        if p.forma != "I":
            if comprida and p.forma == "TR":
                perfil += parede_do_tubo(F, M, p, aco, da_travessa, de_mesa, comprida, 1000 * trav.tw, alto, min(pontas), tensao)
            elif comprida:
                perfil.append(parede_do_u(F, M, p, aco, de_mesa, alto, min(pontas), tensao))
            return perfil, da_solda
        if f.parafusos:
            from estructo.aco.fabricacao import PARAFUSOS
            d = PARAFUSOS[v["diametro"]][0]
            fts = [x.tracao_da_travessa(a, m) for a, m in forcas.values()]
            b = 1000 * (p.b / 4 - p.tw / 2)
            perfil.append(le.placa_rigida("Flexão da mesa do apoio", 1000 * p.tf, b, _largura(1.75 * b, math.inf, pontas), d, max(fts), aco.fu))
            perfil += na_mesa_do_i(sum(fts), sum(fts), p, aco, 0.0, min(pontas), comprimento, False)
        elif de_mesa:                                        # as duas linhas de filete: o binário do momento e a ponta mais puxada da linha
            pela = abs(F[0]) + 1000 * abs(M[1]) / alto + 6000 * abs(M[2]) / (min(500 * p.b, dela[1]) - max(-500 * p.b, dela[0]))
            perfil += na_mesa_do_i(pela, pela, p, aco, 0.0, min(pontas), comprimento)
        else:
            entre = p.h - p.tf
            # a força vertical na ponta de cada mesa ainda flete o balanço, no plano dela, até a alma
            de_pe = abs(F[2]) / 2 + abs(M[0]) / entre
            perfil.append(ponta_da_mesa(abs(F[0]) / 2 + abs(M[2]) / entre, abs(F[1]), abs(M[1]) / 2 + de_pe * (p.b - p.tw) / 2, p, aco, alto))
        return perfil, da_solda
    return conferir


def _na_viga(x, f, p: SecaoAco, aco: Aco, de_mesa: bool, pontas, comprimento: float, nome: str, falta):
    braco, entre = secao(x.v["braco"]), 1000 * x.s.y

    def de_cada(um):
        # um braço fica mais perto de uma das pontas da peça do que o meio da escada
        perto = min(pontas) - entre
        return lambda forcas: ([c for a, _m in forcas.values() for c in um(float(a[0]), (perto, max(pontas) - entre))], [])
    if min(pontas) <= entre:
        falta(f"alma e da mesa do {nome}, que acaba junto da escada")
        return None
    if p.forma in ("I", "U", "Ue") and not de_mesa:
        if x.com_giro:                                       # medido em vigas de Vlasov engastadas: até 9 % (D-3813)
            falta(f"torção que o giro da escada impõe ao {nome}, perto de 10 % da resistência junto de ponta engastada")
        return de_cada(lambda fx, e: [alma_de_frente(abs(fx), p, aco, entre, e)])
    if p.forma in ("U", "Ue"):
        return de_cada(lambda fx, e: [mesa_do_u(abs(fx), p, aco, f.parafusos, 1000 * braco.b, entre, e)])
    if p.forma == "I":
        return de_cada(lambda fx, e: na_mesa_do_i(max(fx, 0.0), max(-fx, 0.0), p, aco, 1000 * braco.b, min(e), comprimento))
    falta(f"parede do {nome} em que o braço se solda")
    return None
