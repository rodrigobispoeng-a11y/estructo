"""MET.9l: a chapa que liga cada terça de perfil dobrado à viga ou ao banzo, com os esforços do pórtico (D-3324). Sem Qt.

A cada nó em que a terça se apoia chegam as pontas dela, a da terça seguinte, quando são biapoiadas, e as correntes presas ali. A soma é o que a
chapa leva à viga. As terças de uma macro, ou as avulsas do mesmo perfil, têm a mesma espessura de chapa: a do critério ou a menor da lista em que
todos os suportes passam, com nervura quando a chapa sozinha ficaria grossa (D-3327). As contas são as de `suporte_terca`.
O momento que a chapa não consegue deixar na terça torce a viga, que é verificada entre os pontos em que não gira (D-3777).
A terça de perfil I não tem chapa: apoia-se na viga pela mesa de baixo, e a conta é a de `tercas_sobre_vigas` (MET.9y, D-4073).
A longarina por fora do pilar é o mesmo caso deitado: quem a recebe é o pilar ou o montante, e a altura dela vai da face dele para fora (MET.9q, D-3775).
"""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import abertura_alma as aa
from estructo.aco import calha_no_suporte as cns
from estructo.aco import chapa_entre_mesas as em
from estructo.aco import ligacoes as lg
from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import terca_continua as tc
from estructo.aco import terca_do_edificio as te
from estructo.aco import tercas_sobre_vigas as sv
from estructo.aco import torcao_do_apoio as ta
from estructo.aco import verificacao_edificio as ve
from estructo.aco.apoio_marinheiro import misturar
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import NaoPrevisto, Passo
from estructo.aco.materiais import DIAMETROS, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao, virada
from estructo.criterios.catalogo.metalicas import CHAPA_AUTOMATICA, CHAPAS_DO_SUPORTE, NERVURA_CENTRAL, NERVURA_CENTRAL_SEMPRE, SEM_NERVURA, SEM_PARAFUSO
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import encosto_longarinas as enc
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero

ACO, PERNA = "ASTM A36", 0.005
MESA_SEM_CONTA = "A flexão da mesa ou da parede de quem recebe a chapa não é verificada em tubo redondo, perfil girado, U de alma para baixo ou pilar: confira à parte."
NA_EMENDA = "Na cumeeira e nas emendas a conta supõe as vigas ou os banzos soldados um no outro embaixo da chapa."
ENTRE = "O pilar está de lado para a parede: a chapa entra entre as mesas dele, até a alma, e a solda da alma fica a favor da segurança."
ALEM_DA_PONTA_NO_TUBO = "uma das chapas do tubo cairia além da ponta da viga ou do banzo: prolongue-o"
TUBO_NA_EMENDA = "as duas chapas do tubo cairiam em vigas diferentes: afaste a terça da cumeeira ou da emenda"
SOZINHA_ATE = 0.0125                              # m: mais grossa que isto, a chapa ganha nervura antes de engrossar
NERVURAS = {0.060: 0.0063, 0.080: 0.0063, 0.120: 0.008, 0.150: 0.0095}       # m: comprimento e espessura, no limite de esbeltez da NBR 8800
TORCAO = "Torção da viga entre os apoios"
DESPREZA = 0.01                                  # do que a viga aguenta: torção abaixo disto não aparece
LONGE = 10.0                                     # m: suporte mais distante não divide a alma da viga com este
PONTA_LONGE = 5.0                                # m: a mesa mais grossa sobre a alma mais fina descarrega a torção antes disto (D-4074)
ENTRE_PONTAS = 0.010                             # m, entre as duas terças biapoiadas
QUEM_APOIA = ("Viga de cobertura", "Banzo")      # antes das outras barras que chegam ao nó


@dataclass(frozen=True)
class _Trecho:
    """O pedaço da viga em que o suporte está, entre os pontos em que ela não gira em torno do eixo (D-3777)."""
    barras: tuple[str, ...]                      # do pórtico, em ordem
    comprimento: float
    onde: float                                  # m do começo ao suporte
    solta: str                                   # "i", "j", "ij" ou "": as pontas livres para girar
    sentido: float                               # ±1: do giro que a força `a` positiva dá, em torno do sentido das barras
    centro: float                                # m, do meio da chapa ao centro de cisalhamento da viga, ao longo da terça
    ate_o_eixo: float                            # m, da face que recebe a chapa ao eixo da viga


@dataclass
class _NoDeApoio:
    tercas: list                                 # BarraMetalica, uma ou duas
    pontas: tuple[st.Ponta, ...]
    forcas: np.ndarray                           # combinação × ponta × (p, t, a) de `suporte_terca`
    nomes: list[str]
    viga: SecaoAco | None
    aco_da_viga: Aco | None
    na_ponta: bool
    eixos: tuple[np.ndarray, np.ndarray, np.ndarray]        # da terça: comprimento, largura e altura
    avisos: tuple[str, ...] = ()
    apoio: str = ""                              # o id da viga ou do banzo
    mesa: float = 0.0                            # m, a largura da face que recebe a chapa; zero: não se conhece
    faces: tuple[ms.Apoio | None, ...] = ()      # a mesa que se dobra com o momento da chapa, de cada viga que chega ao nó; None: não se conhece
    ate_a_ponta: tuple[float, float] = (math.inf, math.inf)      # m, do nó às pontas livres da viga: para as costas da alma e para o outro lado
    # m, da nervura que já está no 3D: os dois do alto (None: automáticos) e o do canto das soldas
    chanfros: tuple[float | None, float | None, float] = (None, None, 0.0)
    central: bool = False                        # uma nervura só, no meio, também com uma terça só no suporte (D-4070)
    central_no_3d: bool = False
    entre: em.EntreMesas | None = None           # o pilar de lado para a parede, com a chapa soldada entre as mesas dele
    afastada: float = 0.0                        # m que a longarina fica do pilar além da folga do critério: a parede reta segue o pilar mais saliente
    rampa: tuple[float, float] = (0.0, 0.0)      # quanto quem apoia cai (m/m) na largura da terça: para as costas da alma e para o outro lado

    em_i: bool = False                           # a terça de perfil I, apoiada pela mesa de baixo (D-4073)
    alem: float = math.inf                       # m de terça além do eixo da viga, na que chega sozinha
    furadas: dict[str, Verificacao] = field(default_factory=dict)      # a terça e a viga na seção dos furos

    trecho: _Trecho | None = None                # o da viga que o suporte torce; None: não é barra de aço que gira em torno do eixo
    vizinhas: tuple[float, float] = (math.inf, math.inf)         # m, do nó ao meio do caminho até o suporte vizinho na mesma viga, nos mesmos sentidos (D-4074)
    so_na_terca: bool = False                    # a viga não aguentou a torção: o momento da chapa fica na terça de qualquer jeito
    da_calha: np.ndarray | None = None           # combinação × ponta, kN·m em torno do eixo da terça (D-3778)

    @property
    def com_chanfro(self) -> bool:
        return any(self.chanfros)

    @property
    def costas(self) -> float:
        """m, do eixo da terça às costas da alma, onde a chapa encosta."""
        return max(c.b for q in self.pontas for c in q.perfis) / 2

    def mais_alta(self, espessura: float) -> float:
        """m a mais da solda à terça, com a alma dela fora do esquadro da viga ou na cumeeira: a borda da mesa que encosta primeiro levanta a terça,
        e o pé da chapa, nas costas da alma, fica mais embaixo (D-3325)."""
        metade, dos_lados = self.costas, self.rampa if self.tubo else self.rampa[:1]
        return max(0.0, max(0.0, *(-r * metade for r in self.rampa)) + max(dos_lados) * (metade + espessura / 2))

    @property
    def tubo(self) -> bool:
        """A terça de tubo, entre duas chapas (D-4072)."""
        return self.pontas[0].tubo


@dataclass
class _SemConta:
    """O nó em que o suporte não pôde ser verificado."""
    tercas: list
    motivo: str


@dataclass
class _Grupo:
    nome: str
    tipo: str = lgm.SUPORTE
    nos: list[_NoDeApoio | _SemConta] = field(default_factory=list)


class _Leitor:
    def __init__(self, v):
        self.v, self.j = v, v._juncoes
        self.onde: dict[str, tuple[int, int, int]] = {}              # barra → (peça, primeira e última estação)
        for k in range(len(v.pecas)):
            for i, e in enumerate(v._estacoes[k][0]):
                peca, a, _b = self.onde.get(e.barra, (k, i, i))
                self.onde[e.barra] = (peca, a, i)
        self._esf: dict[int, np.ndarray] = {}
        d, f = v._parafusos_das_tercas(), v._v
        self.parafusos, self.folga = d, f("metalicas_suporte_folga") / 1000
        nervura = f("metalicas_suporte_nervura")
        self.nervura, self.sempre, self.central = nervura != SEM_NERVURA, nervura == NERVURA_CENTRAL_SEMPRE, nervura in (NERVURA_CENTRAL, NERVURA_CENTRAL_SEMPRE)
        self.nomes = [*v._nomes, *v._nomes_locais]
        if v._da_escada:                         # as combinações vêm três vezes, como em `apoio_marinheiro.somar`
            self.nomes += [n + v.soma for n in self.nomes] * 2
        self._plantas: dict[str, list] = {}
        self._reservas: dict[int, tuple[float, float, float] | None] = {}
        self.folga_da_parede = enc.folga_das_barras(self.j.ed)
        self.calha = cns.Calha(v)

    def esforcos(self, k: int) -> np.ndarray:
        """Todas as combinações da peça e, em seguida, as da sucção local, na mesma ordem em todas as peças."""
        if k not in self._esf:
            v, esf = self.v, self.v._esforcos(k)
            partes = np.split(esf, 3) if k in v._da_escada else [esf] * (3 if v._da_escada else 1)
            if k in v._moveis:                   # a carga concentrada do piso não chega às terças
                partes = [q[:len(v._nomes) + (len(v._nomes_locais) if k in v._acrescimo else 0)] for q in partes]
            if k not in v._acrescimo and len(v._repetidas):
                local = np.tensordot(v._fatores_locais, v._em_local[k], axes=(1, 0))
                partes = [np.concatenate([q, q[v._repetidas] + local]) for q in partes]
            self._esf[k] = np.concatenate(partes)
        return self._esf[k]

    def no_no(self, b, no: str) -> np.ndarray:
        """Combinação × 3: a força que a barra faz no nó, nos eixos globais. A tração puxa o nó para dentro da barra."""
        k, i, f = self.onde[b.id]
        no_inicio = self.j.raiz(b.no_i) == no
        esf = self.esforcos(k)[:, i, :3] if no_inicio else -self.esforcos(k)[:, f, :3]
        return esf @ np.array(self.j.eixos[b.id], float)

    # --- nós --------------------------------------------------------------------------------------------------------
    def nos(self) -> list[_NoDeApoio]:
        saida, vistos = [], set()
        for p in self.v.pecas:
            if p.tipo not in ve.NAS_TELHAS or pf.perfil(p.perfil).familia not in pf.NA_CHAPA_DO_SUPORTE and not (p.tipo == "Terça" and sv.e_de_i(p.perfil)):
                continue
            for b in p.barras:
                for no in (self.j.raiz(b.no_i), self.j.raiz(b.no_j)):
                    # no canto, as longarinas das duas paredes chegam ao mesmo nó
                    chave = no, *(map(abs, np.round(self.j.direcao(b), 1)) if p.tipo == bm.LONGARINA else ())
                    if chave not in vistos and (apoios := self._apoios(no, b)):
                        vistos.add(chave)
                        saida.append(self._ler(no, apoios, b))
        return saida

    def _apoios(self, no: str, terca) -> list:
        """As vigas, os banzos e os pilares em que a terça se apoia no nó, os de cobertura primeiro."""
        ident, eixo = terca.origem[0].elemento_id, self.j.direcao(terca)
        if self.j.funcao(terca) == bm.LONGARINA:
            achados = [b for b in self.j.outras(no, ident) if self.j.funcao(b) in ("", bm.PILAR, bm.MONTANTE) and abs(self.j.direcao(b)[2]) > 0.7]
            return sorted(achados, key=lambda b: self.j.funcao(b) == bm.MONTANTE)
        achados = [b for b in self.j.outras(no, ident) if self.j.funcao(b) not in ("Terça", *bm.SECUNDARIAS, *bm.PASSAM)
                   and abs(float(np.dot(self.j.direcao(b), eixo))) < 0.87]
        return sorted(achados, key=lambda b: (self.j.funcao(b) not in QUEM_APOIA, abs(self.j.direcao(b)[2])))

    def _ler(self, no: str, apoios, uma) -> _NoDeApoio | _SemConta:
        """`uma`: a barra que levou ao nó; as outras são as da mesma função e, na parede, da mesma direção."""
        por_terca, funcao = defaultdict(list), self.j.funcao(uma)
        for b in self.j.chegam[no]:
            if self.j.funcao(b) == funcao and b.id in self.onde and (
                    funcao != bm.LONGARINA or abs(float(np.dot(self.j.direcao(b), self.j.direcao(uma)))) > 0.98):
                por_terca[b.origem[0].elemento_id].append(b)
        try:
            return self._somar(no, apoios, por_terca)
        except NaoPrevisto as motivo:
            return _SemConta([self.j.elementos[i] for i in por_terca], str(motivo))

    def _somar(self, no: str, apoios, por_terca: dict[str, list]) -> _NoDeApoio:
        if len(por_terca) > 2 or len(por_terca) == 2 and any(len(bs) > 1 for bs in por_terca.values()):
            raise NaoPrevisto("chegam mais de duas pontas de terça ao mesmo suporte")
        pecas = [self.v.pecas[self.onde[bs[0].id][0]] for bs in por_terca.values()]
        for p in pecas:
            if p.motivo:
                raise NaoPrevisto(p.motivo)
        x, largura, altura = (np.array(e, float) for e in self.j.eixos[next(iter(por_terca.values()))[0].id])
        parede = self.j.funcao(next(iter(por_terca.values()))[0]) == bm.LONGARINA
        if parede:
            sai = float(np.array(bm.deslocamento(self.j.elementos[next(iter(por_terca))])) @ altura)
            if abs(sai) < 0.01:
                raise NaoPrevisto("a longarina está no eixo do pilar: ponha as longarinas por fora dos pilares no fechamento")
            altura = altura if sai > 0 else -altura
        else:
            altura = -altura if altura[2] < 0 else altura            # a terça girada 180° para virar a alma continua em cima da viga
        viga = apoios[0]
        avisos, entre = self._na_face(viga, altura) if parede else (self._de_pe(apoios, altura), None)
        # no canto chegam também as correntes da outra parede
        correntes = sum((self.no_no(b, no) for b in self.j.chegam[no] if self.j.funcao(b) == bm.CORRENTE and b.id in self.onde
                         and not (parede and abs(float(np.dot(self.j.direcao(b), altura))) > 0.1)),
                        np.zeros((len(self.nomes), 3)))
        tercas, pontas, forcas = [], [], []
        for (ident, bs), peca in zip(por_terca.items(), pecas, strict=True):
            e = self.j.elementos[ident]
            lado = 0 if len(por_terca) == 1 else 1 if self._depois(bs[0], no, x) else -1
            tercas.append(e)
            pontas.append(self._ponta(peca, e, bs, no, lado))
            forcas.append(sum(self.no_no(b, no) for b in bs) + correntes / len(por_terca))
        forcas, nomes, de = self._alternadas([(p, bs[0]) for p, bs in zip(pecas, por_terca.values(), strict=True)], no, np.stack(forcas, axis=1))
        # nos eixos da primeira terça; `p` para baixo
        forcas = np.stack([-(forcas @ altura), forcas @ largura, forcas @ x], axis=2)
        mesmas = [b for b in apoios if self.j.funcao(b) == self.j.funcao(viga)]          # na cumeeira e na emenda a chapa pode cair em qualquer uma
        s, aco = (None, None) if entre else min((self._viga(b, altura) for b in mesmas), key=lambda q: math.inf if q[0] is None else q[0].tf * q[0].tw)
        mesas, faces = [self._mesa(b, altura) for b in mesmas], () if entre else tuple(dict.fromkeys(self._face(b, altura) for b in mesmas))
        emendadas = len({b.origem[0].elemento_id for b in mesmas}) > 1
        if emendadas and any(q.tubo for q in pontas):
            raise NaoPrevisto(TUBO_NA_EMENDA)
        if not parede and emendadas:
            avisos = (*avisos, NA_EMENDA)
        n = _NoDeApoio(tercas, tuple(pontas), forcas, nomes, s, aco, s is not None and self._perto_da_ponta(viga, no, max(s.h, 10 * s.tf)),
                          (x, largura, altura), avisos, viga.origem[0].elemento_id, min((m for m in mesas if m), default=0.0), faces,
                          tuple(self._ate_a_ponta(mesmas, no, lado * largura) for lado in (-1, 1)),
                          *self._do_3d(tercas, mesmas), entre, max(self._afastada(t, viga, altura) for t in tercas) if parede else 0.0,
                          (0.0, 0.0) if parede else self._rampa(apoios, no, largura, altura), trecho=self._trecho(viga, no, x, altura),
                          vizinhas=tuple(self._ate_a_vizinha(mesmas, no, lado * largura, bm.LONGARINA if parede else "Terça") for lado in (-1, 1)),
                          da_calha=np.stack([self.calha.no_suporte(i, secao(p.perfil), no) for i, p in zip(por_terca, pecas, strict=True)], axis=1)[de] if self.calha else None)
        em_i = {sv.e_de_i(t.perfil) for t in tercas}
        if em_i == {True, False}:
            raise NaoPrevisto("uma terça de perfil I e outra de perfil dobrado no mesmo apoio")
        if em_i == {True}:
            n.em_i = True
            sv.conferir(n, emendadas)
            if len(n.pontas) == 2 and n.pontas[0].x > n.pontas[1].x:        # a conta toma a segunda como a do lado de `x`, seja qual for o sentido do desenho
                n.pontas, n.forcas = n.pontas[::-1], n.forcas[:, ::-1]
                n.da_calha = None if n.da_calha is None else n.da_calha[:, ::-1]
            n.alem, n.avisos = self._alem(tercas, no, x), ()
            n.furadas = sv.furadas(n, self, no, mesmas)
        return n

    def _alem(self, tercas, no: str, x) -> float:
        """m de terça depois do nó, do lado em que há menos; infinito quando chegam duas."""
        if len(tercas) > 1:
            return math.inf
        onde = [float((np.array(q) - np.array(self.j.xyz[no])) @ x) for q in (tercas[0].inicio, tercas[0].fim)]
        return max(0.0, min(-min(onde), max(onde)))

    def _em_planta(self, ident: str) -> list:
        """As seções em planta do pilar ou montante."""
        if ident not in self._plantas:
            self._plantas[ident] = enc.em_planta(self.j.ed, ident)
        return self._plantas[ident]

    def _afastada(self, longarina, b, altura) -> float:
        """m, da face do pilar à longarina, com os suportes no lugar, menos a folga do critério."""
        ident, eixo = b.origem[0].elemento_id, np.array(longarina.inicio) + np.array(bm.deslocamento(longarina))
        lados = [max(float(np.dot(c, altura[:2])) for c in x.cantos) for x in self._em_planta(ident) if x.z0 - 1e-6 <= eixo[2] <= x.z1 + 1e-6]
        if not lados:
            raise NaoPrevisto("o pilar não está a prumo ou não chega à altura da longarina, e a distância entre os dois não é lida")
        vao = float(eixo[:2] @ altura[:2]) - bm.meias_medidas(longarina.perfil, 0)[1] - max(lados)
        if longarina.id not in self.folga_da_parede:                    # fora das macros, só a longarina que tem suporte se afasta
            return max(0.0, vao - self.folga)
        posta = self.folga_da_parede[longarina.id]
        return max(0.0, vao - posta + max(0.0, posta - self.folga))

    def _giro(self, b, altura) -> float | None:
        """O giro do perfil de quem apoia, visto da terça ou da longarina; None quando elas se apoiam na ponta dele."""
        if abs(float(np.dot(self.j.direcao(b), altura))) > 0.7:
            return None
        if abs(self.j.direcao(b)[2]) <= 0.7:
            return getattr(self.j.elementos.get(b.origem[0].elemento_id), "angulo", 0.0)
        _x, u, v = (np.array(e, float) for e in self.j.eixos[b.id])
        return math.atan2(float(altura @ u), float(altura @ v))

    def _na_face(self, b, altura) -> tuple[tuple[str, ...], em.EntreMesas | None]:
        """Os avisos e, no pilar I de lado para a parede, o vão entre as mesas dele, onde a chapa entra."""
        nome, giro = self.j.perfil.get(b.secao_id, ""), self._giro(b, altura)
        if not nome:
            raise NaoPrevisto("o pilar não é de perfil de aço: a chapa pede inserto ou chumbadores")
        entre = None
        if pf.perfil(nome).forma in ("I", "U", "Ue") and not st.mesa_do_apoio(nome, giro):
            entre = em.do_perfil(nome) if abs(math.sin(giro)) > 0.99 else None
            if entre is None:
                raise NaoPrevisto("a face do pilar que olha para a parede não recebe a chapa: vire o perfil")
        return (ENTRE,) if entre else (), entre

    def _do_3d(self, tercas, vigas) -> tuple[tuple[float | None, float | None, float], bool, bool]:
        """Os chanfros que o usuário deu à nervura na macro «Suporte de terça» deste nó, que a conta leva em consideração e não desfaz; se a nervura
        a calcular é a central; e se a do 3D já é."""
        ids, apoios = {e.id for e in tercas}, {b.origem[0].elemento_id for b in vigas}
        for x in self.j.ed.ligacoes_metalicas:
            if x.tipo in lgm.SUPORTES and x.pecas[0] in apoios and ids.intersection(x.pecas[1:]) and x.parametros.get("nervura") in lgm.NERVURAS:
                central = x.parametros["nervura"] == lgm.NERVURA_CENTRAL
                a, b, canto = (q / 1000 for q in lgm.chanfros_da_nervura(x.parametros))
                if lgm.chanfro_automatico(x.parametros) if central else self.central and not a:      # a que vira central ganha o chanfro dela
                    a = b = None
                return (a, b, canto), self.central or central, central
        return (None, None, 0.0), self.central, False

    def _de_pe(self, apoios, altura) -> tuple[str, ...]:
        """A chapa acompanha a alma da terça: a conta vale com a alma de pé sobre a viga. Na cumeeira, a referência é a média das duas águas."""
        viga = np.array(self.j.direcao(apoios[0]), float)
        if abs(viga[2]) > 0.7:                                      # apoiada no topo de um pilar
            return ()
        media, planta = np.zeros(3), viga[:2] / np.linalg.norm(viga[:2])
        for b in apoios:
            d = np.array(self.j.direcao(b), float)
            if self.j.funcao(b) == self.j.funcao(apoios[0]) and abs(d[:2] @ planta) > 0.98 * np.linalg.norm(d[:2]) and abs(d[2]) <= 0.7:
                media += d if d[:2] @ planta > 0 else -d
        inclinada = abs(float(media @ altura)) / float(np.linalg.norm(media))
        if inclinada > 0.5:
            raise NaoPrevisto("a alma da terça não está de pé sobre a viga")
        return ("A alma da terça não é perpendicular à viga: a conta vale com a chapa no plano da alma.",) if inclinada > 0.05 else ()

    def _perto_da_ponta(self, viga, no: str, limite: float) -> bool:
        """5.7.2 e 5.7.3 da NBR 8800: se uma das extremidades da viga fica a menos de `limite` (m) do nó. A viga acaba onde
        muda a peça, também na que segue adiante depois da emenda."""
        eixo = np.array(self.j.direcao(viga), float)
        for sentido in (eixo, -eixo):
            n, falta = no, limite
            while falta > 1e-6:
                b = next((b for b in self.j.chegam[n] if b.origem[0].elemento_id == viga.origem[0].elemento_id and self._sai(b, n, sentido)), None)
                if b is None:
                    return True
                falta -= math.dist(self.j.xyz[b.no_i], self.j.xyz[b.no_j])
                n = self.j._na_outra_ponta(b, n)
        return False

    def _ate_a_ponta(self, vigas, no: str, lado) -> float:
        """m do nó à ponta livre da viga para esse lado; infinito quando ela passa de `PONTA_LONGE` ou outra continua do nó em que ela acaba, a menos de 45°."""
        if abs(float(np.dot(self.j.direcao(vigas[0]), lado))) < 0.5:                       # apoiada no topo de um pilar
            return math.inf
        funcao, n, longe, de = self.j.funcao(vigas[0]), no, 0.0, ""
        while longe < PONTA_LONGE:
            saem = [b for b in self.j.chegam[n] if b.id != de and self.j.funcao(b) == funcao and self._saida(b, n) @ lado > 0.5]
            if not saem:
                return longe
            b = max(saem, key=lambda b: float(self._saida(b, n) @ lado))
            longe += math.dist(self.j.xyz[b.no_i], self.j.xyz[b.no_j])
            n, de = self.j._na_outra_ponta(b, n), b.id
        return math.inf

    def _ate_a_vizinha(self, vigas, no: str, lado, funcao: str) -> float:
        """m do nó ao meio do caminho até o nó seguinte, para esse lado, em que outra terça ou longarina (`funcao`) se apoia na mesma viga; infinito quando não há a
        menos de `LONGE`. Na cumeeira e na emenda segue pela outra viga, como `_ate_a_ponta`."""
        if abs(float(np.dot(self.j.direcao(vigas[0]), lado))) < 0.5:
            return math.inf
        da_viga, n, longe, de = self.j.funcao(vigas[0]), no, 0.0, ""
        while longe < LONGE:
            saem = [b for b in self.j.chegam[n] if b.id != de and self.j.funcao(b) == da_viga and self._saida(b, n) @ lado > 0.5]
            if not saem:
                return math.inf
            b = max(saem, key=lambda b: float(self._saida(b, n) @ lado))
            longe += math.dist(self.j.xyz[b.no_i], self.j.xyz[b.no_j])
            n, de = self.j._na_outra_ponta(b, n), b.id
            if any(self.j.funcao(q) == funcao for q in self.j.chegam[n]):
                return longe / 2
        return math.inf

    def _trecho(self, viga, no: str, x, altura) -> _Trecho | None:
        """A viga dos dois lados do nó, até o primeiro ponto em que ela não gira ou a ponta livre; na cumeeira e na emenda segue pela outra."""
        nome = self.j.perfil.get(viga.secao_id, "")
        if not nome or self._giro(viga, altura) is None:
            return None
        eixo = np.array(self.j.direcao(viga), float)
        atras, falta, solta_i = self._ate_nao_girar(viga, no, -eixo)
        adiante, sobra, solta_j = self._ate_nao_girar(viga, no, eixo)
        s, (_e, u, v) = secao(nome), (np.array(q, float) for q in self.j.eixos[viga.id])
        # o meio da chapa está no meio da caixa do perfil
        centro = float(((s.xg + s.x0 - s.b / 2) * u + (s.yg + s.y0 - s.h / 2) * v) @ x)
        barras, inverte = (*reversed(atras), *adiante), 1.0
        if barras and barras[0] > barras[-1]:                       # os suportes do mesmo trecho têm de contar da mesma ponta
            barras, falta, sobra, solta_i, solta_j, inverte = barras[::-1], sobra, falta, solta_j, solta_i, -1.0
        return _Trecho(barras, falta + sobra, falta, ("i" if solta_i else "") + ("j" if solta_j else ""),
                       inverte * math.copysign(1.0, float(np.cross(altura, x) @ eixo)), centro,
                       (s.b * abs(float(u @ altura)) + s.h * abs(float(v @ altura))) / 2)

    def _ate_nao_girar(self, viga, no: str, lado) -> tuple[list[str], float, bool]:
        """As barras da viga do nó para esse lado, o comprimento delas e se acabam numa ponta livre."""
        funcao, n, de, barras, longe = self.j.funcao(viga), no, "", [], 0.0
        while not self._nao_gira(viga, n):
            saem = [b for b in self.j.chegam[n] if b.id != de and b.id not in barras and self._e_viga(b, viga, funcao) and self._saida(b, n) @ lado > 0.5]
            if not saem:
                return barras, longe, True
            b = max(saem, key=lambda b: float(self._saida(b, n) @ lado))
            barras.append(b.id)
            longe += math.dist(self.j.xyz[b.no_i], self.j.xyz[b.no_j])
            lado = self._saida(b, n)
            n, de = self.j._na_outra_ponta(b, n), b.id
        return barras, longe, False

    def _e_viga(self, b, viga, funcao: str) -> bool:
        """Se a barra é da própria viga ou de outra com a mesma função."""
        return b.origem[0].elemento_id == viga.origem[0].elemento_id or self.j.funcao(b) == funcao and b.origem[0].motivo == viga.origem[0].motivo

    def _nao_gira(self, viga, no: str) -> bool:
        """Se no nó há vínculo, pilar que desce à fundação, mão-francesa que segura a viga ou, no pilar, uma viga: o que impede o giro em torno do eixo. As barras da alma
        da treliça, flexíveis para fora do plano dela, não contam."""
        if no in self.j.apoiados:
            return True
        funcao, eixo = self.j.funcao(viga), np.array(self.j.direcao(viga), float)
        for b in self.j.chegam[no]:
            if self._e_viga(b, viga, funcao):
                continue
            de_pilar = b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in self.j.de_pilar
            if abs(eixo[2]) > 0.7:
                if b.origem[0].motivo == "trecho_viga" or self.j.funcao(b) in QUEM_APOIA:
                    return True
            elif de_pilar and self.j._firme(no) or self.j.funcao(b) == bm.MAO and self.j.mao_segura(b, no):
                return True
        return False

    def uso(self, barras: tuple[str, ...]) -> tuple[float, float]:
        """O maior aproveitamento das peças a que as barras pertencem, sem as flechas e a esbeltez, e o do cortante."""
        todos, corte = 0.0, 0.0
        if any(b not in self.onde for b in barras):
            raise NaoPrevisto("a viga não foi verificada")
        for k in dict.fromkeys(self.onde[b][0] for b in barras):
            r = self.v.peca(k)
            if r.motivo:
                raise NaoPrevisto(f"{r.nome} não foi verificada")
            todos = max(todos, _uso(r.verificacoes))
            corte = max([corte, *(q.aproveitamento for q in r.verificacoes if q.nome in (ve.VX, ve.VY))])
        return todos, corte

    def _saida(self, b, no: str) -> np.ndarray:
        """A direção em que a barra sai do nó."""
        return np.array(self.j.direcao(b), float) * (1.0 if self.j.raiz(b.no_i) == no else -1.0)

    def _sai(self, b, no: str, sentido) -> bool:
        """Se a barra segue do nó nesse sentido."""
        return (1.0 if self.j.raiz(b.no_i) == no else -1.0) * float(np.dot(self.j.direcao(b), sentido)) > 0.98

    def _depois(self, b, no: str, x) -> bool:
        """Se a terça sai do nó no sentido de `x`."""
        sentido = 1.0 if self.j.raiz(b.no_i) == no else -1.0
        return sentido * float(np.dot(self.j.direcao(b), x)) > 0

    def _ponta(self, p, e, bs, no: str, lado: int) -> st.Ponta:
        d = self.parafusos
        perfis, aco, da_alma = (secao(p.perfil),), self.v._aco_do(p.perfil), None
        if p.continua is not None:                                  # os furos dela já estão na conta da terça
            s = self._abscissa(p, bs[0], no)
            perfis, aco, da_alma = tuple(secao(n) for a, b, n in bm.pecas_da_linha(e, p.perfil) if a - 1e-3 <= s <= b + 1e-3), None, aco
        return st.Ponta(perfis, d.diametro, d.classe, d.no_suporte, 0.0, lado * (d.borda + ENTRE_PONTAS / 2), d.borda, aco,
                        self._reserva(self.onde[bs[0].id][0]), aco_da_alma=da_alma)

    def _reserva(self, k: int) -> tuple[float, float, float] | None:
        """O maior aproveitamento da terça, sem as flechas e a esbeltez, o menor Mrd e o vão dela, para o momento que a chapa lhe devolve (D-3776).
        O de momento com cortante é uma soma de quadrados: vale a raiz, para a parcela nova poder somar."""
        if k not in self._reservas:
            p, r, self._reservas[k] = self.v.pecas[k], self.v.peca(k), None
            usos = [_uso(r.verificacoes)] if r.verificacoes else []
            try:
                mrd = ve._rd_mx(aa.com_menos_torcao(secao(p.perfil), p.aberturas, p.destravado), self.v._aco_do(p.perfil), pf.perfil(p.perfil).familia in pf.DOBRADOS, round(p.destravado, 4), 1.0).rd
            except NaoPrevisto:
                usos = []
            if usos:
                self._reservas[k] = usos[0], min([mrd, *(q.resistente for q in r.verificacoes if q.nome == ve.MX)]), p.L
        return self._reservas[k]

    def _abscissa(self, p, b, no: str) -> float:
        i = next(i for i, q in enumerate(p.barras) if q.id == b.id)
        return p.x[i] if self.j.raiz(b.no_i) == no else p.x[i + 1]

    def _alternadas(self, tercas, no: str, forcas):
        """Repete as combinações sem vento com a carga variável em vãos alternados de cada terça contínua que chega ao nó, como na conta dela.
        `tercas`: a peça e uma barra dela no nó; `forcas`: combinação × terça × 3, nos eixos globais. A última saída é a combinação de que cada uma vem."""
        opcoes = [[("", np.zeros(3)), *self._mudancas(p, b, no)] for p, b in tercas]
        com, nomes = ve._sem_vento(self.v.ultimas), list(self.nomes)
        if self.v._da_escada:
            forcas, nomes = misturar(forcas, nomes)
        # as repetições da escada têm a mesma calha
        sem_escada = len(self.v._nomes) + len(self.v._nomes_locais)
        partes, de = [forcas], [i % sem_escada for i in range(len(nomes))]
        for quais in itertools.islice(itertools.product(*opcoes), 1, None):
            muda = np.stack([m for _nome, m in quais])
            onde = " e ".join(dict.fromkeys(nome for nome, _m in quais if nome))
            for i, f in com.items():
                partes.append(forcas[i:i + 1] + f * muda)
                nomes.append(f"{self.nomes[i]}, {onde}")
                de.append(i)
        return np.concatenate(partes), nomes, de

    def _mudancas(self, p, b, no: str) -> list[tuple[str, np.ndarray]]:
        """O que muda na força da terça contínua no nó (eixos globais, variável característica) em cada arranjo de vãos carregados."""
        if p.continua is None:
            return []
        v = self.v
        x, s = v._estacoes[self.onde[b.id][0]][1], self._abscissa(p, b, no)
        x = x[te.em_pares(x)]
        t = te.montar(p.continua, secao(p.perfil), v._aco_do(p.perfil), te.Parafusos(), extremo=secao(v._extremo(p)))
        onde = min(t.linha.apoios, key=lambda a: abs(a - s))
        _x, largura, altura = (np.array(e, float) for e in self.j.eixos[b.id])
        return [(qual, -tc._salto(x, mais.vy, onde) * altura - tc._salto(x, mais.vx, onde) * largura)
                for qual, mais in te.acrescimos(p.continua, t, x, todos=True).items()]

    def _rampa(self, apoios, no: str, largura, altura) -> tuple[float, float]:
        """Do lado em que nenhuma viga sai do nó vale a continuação da outra."""
        quedas: dict[int, float] = {}
        for b in apoios:
            d = np.array(self.j.direcao(b), float) * (1.0 if self.j.raiz(b.no_i) == no else -1.0)
            lado = float(d @ largura)
            if self.j.funcao(b) == self.j.funcao(apoios[0]) and abs(lado) > 0.5:
                quedas.setdefault(0 if lado < 0 else 1, -float(d @ altura) / abs(lado))           # as costas do U ficam em −largura
        costas = quedas.get(0, -quedas.get(1, 0.0))
        return costas, quedas.get(1, -costas)

    def _mesa(self, b, altura) -> float:
        nome, giro = self.j.perfil.get(b.secao_id, ""), self._giro(b, altura)
        return st.mesa_do_apoio(nome, giro) if nome and giro is not None else 0.0

    def _face(self, b, altura) -> ms.Apoio | None:
        nome, giro = self.j.perfil.get(b.secao_id, ""), self._giro(b, altura)
        return ms.do_perfil(nome, giro, self.v._aco_do(nome).fy) if nome and giro is not None else None

    def _viga(self, b, altura) -> tuple[SecaoAco | None, Aco | None]:
        """A seção da viga, para a mesa e a alma dela: só a I de pé."""
        nome, giro = self.j.perfil.get(b.secao_id, ""), self._giro(b, altura)
        if not nome or giro is None or abs(math.sin(giro)) > 1e-3 or secao(nome).forma != "I":
            return None, None
        return secao(nome) if math.cos(giro) > 0 else virada(secao(nome)), self.v._aco_do(nome)


# --- dimensionamento ------------------------------------------------------------------------------------------------
def _opcoes(lista: list[float], nervura: bool, sempre: bool = False) -> list[tuple[float, float]]:
    """(espessura da chapa, comprimento da nervura ou zero), na ordem em que se tentam. `sempre`: só com nervura."""
    com = [(t, c) for c in NERVURAS for t in lista] if nervura else []
    if sempre:
        return sorted(com, key=lambda q: q[0] > SOZINHA_ATE + 1e-6)
    sozinhas = [(t, 0.0) for t in lista]
    if len(lista) == 1:
        return [*sozinhas, *com]
    return [q for grossa in (False, True) for grupo in (sozinhas, com) for q in grupo if (q[0] > SOZINHA_ATE + 1e-6) == grossa]


def _perna(espessura: float) -> float:
    return max(PERNA, lg.perna_minima(espessura * 1000) / 1000)


def _pontas(n: _NoDeApoio, nervura: float, perna: float) -> tuple[st.Ponta, ...]:
    """Com a nervura central, a terça que passa sozinha pelo suporte tem uma coluna de parafusos de cada lado dela."""
    if not (nervura and n.central and len(n.pontas) == 1):
        return n.pontas
    q, = n.pontas
    return replace(q, entre_colunas=st.colunas_automaticas(q.diametro, NERVURAS[nervura], perna)),


def _chapa(n: _NoDeApoio, espessura: float, folga: float, nervura: float = 0.0) -> st.Suporte:
    """`nervura`: o comprimento dela; no meio da chapa que recebe duas terças ou da central, e dos dois lados da que tem uma linha só de parafusos."""
    perna, folga = _perna(espessura), folga + n.afastada + n.mais_alta(espessura)
    pontas = _pontas(n, nervura, perna)
    largura, altura, reforco = st.largura_automatica(pontas, n.mesa), max(st.altura_automatica(q, folga) for q in pontas), None
    if nervura:
        t, dos_lados = NERVURAS[nervura], len(pontas) == 1 and not n.central
        cx, cy, canto = n.chanfros
        if cx is None:
            cx = cy = lgm.CHANFRO_DA_CENTRAL * nervura if n.central else 0.0
        reforco = st.Nervura(t, nervura, altura, st.lugar_das_nervuras(largura, n.mesa, t) if dos_lados else 0.0, (cx, cy), canto)
    return st.Suporte(buscar_aco(ACO), espessura, largura, altura, folga, perna, nervura=reforco)


def _verificar(n: _NoDeApoio, espessura: float, folga: float, nervura: float = 0.0) -> dict[str, Verificacao]:
    if n.entre and nervura:
        raise NaoPrevisto("a nervura não tem onde se apoiar no pilar de lado para a parede")
    chapa, forcas = _chapa(n, espessura, folga, nervura), (n.forcas[:, :, q] for q in range(3))
    atras, adiante = n.ate_a_ponta[0] - n.costas - espessura, n.ate_a_ponta[1] + n.costas
    if n.tubo:                                                      # a segunda chapa, do outro lado
        adiante -= 2 * n.costas + espessura
    if min(atras, adiante) < 0:
        raise NaoPrevisto(ALEM_DA_PONTA_NO_TUBO if n.tubo else "a chapa cairia além da ponta da viga ou do banzo: prolongue-o ou vire a alma da terça para o outro lado")
    faces = [f for f in n.faces if f is not None]
    return st.verificar(chapa, _pontas(n, nervura, chapa.perna), *forcas, n.nomes, None, n.viga, n.aco_da_viga, n.na_ponta, n.mesa, faces, atras, adiante, n.entre,
                        n.trecho is not None, n.so_na_terca, n.da_calha, n.vizinhas)


def suportes(v) -> list:
    """`v`: o `Verificador` do edifício. Um `SuporteVerificado` por macro de terças e tamanho de chapa."""
    escolha = v._v("metalicas_suporte_chapa")
    if escolha == SEM_PARAFUSO or v._v("metalicas_terca_parafuso") == SEM_PARAFUSO or not v.pecas:
        return []
    leitor, grupos = _Leitor(v), {}
    for n in leitor.nos():
        macro = cj.da_barra(leitor.j.ed, n.tercas[0].id)
        chave, nome = (macro.id, macro.nome) if macro is not None else (n.tercas[0].perfil, f"terças {n.tercas[0].perfil}")
        if leitor.j.elementos[n.tercas[0].id].funcao == bm.LONGARINA:
            de_lado = isinstance(n, _NoDeApoio) and n.entre is not None
            nome = f"longarinas do {nome}" if macro is not None else f"longarinas {n.tercas[0].perfil}"
            grupos.setdefault((chave, lgm.SUPORTE_DA_LONGARINA, de_lado), _Grupo(nome + (", pilares de lado" if de_lado else ""), lgm.SUPORTE_DA_LONGARINA)).nos.append(n)
        else:
            em_i = sv.e_de_i(n.tercas[0].perfil)
            com_calha = isinstance(n, _NoDeApoio) and n.da_calha is not None and n.da_calha.any()      # poucos: não engrossam a chapa das outras
            grupos.setdefault((chave, "I" if em_i else lgm.SUPORTE, com_calha),
                              _Grupo(nome + (", terças com calha" if com_calha else ""), lgm.SOBRE if em_i else lgm.SUPORTE)).nos.append(n)
    contas = []
    for g in grupos.values():
        v.checar()
        contas.append(_dimensionar(g, escolha, leitor))
    # a viga que não aguenta a torção devolve o momento às terças que o podem receber
    if _torcoes(contas, leitor, devolve=True):
        for i, c in enumerate(contas):
            if any(n.so_na_terca for n in c.nos):
                v.checar()
                contas[i] = _dimensionar(c.grupo, escolha, leitor)
    avisos = _torcoes(contas, leitor)
    saida = []
    for c in contas:
        feitos = _mostrar(c, leitor, avisos)
        saida += map(_na_parede, feitos) if c.grupo.tipo == lgm.SUPORTE_DA_LONGARINA else feitos
    return saida


def _uso(verificacoes) -> float:
    """O maior aproveitamento, sem as flechas e a esbeltez. O de momento com cortante é uma soma de quadrados: vale a raiz, para outra parcela poder somar."""
    return max((math.sqrt(q.aproveitamento) if q.item == "9.8.4" else q.aproveitamento for q in verificacoes if q.unidade != "mm" and q.nome != "Esbeltez"),
               default=0.0)


@dataclass
class _Conta:
    """O que se escolheu para os suportes de um grupo."""
    grupo: _Grupo
    opcao: tuple[float, float] | str             # a chapa e a nervura ou, na terça de perfil I, onde vai o enrijecedor
    nos: list[_NoDeApoio]
    contas: list[dict[str, Verificacao]]
    sem_conta: list[_SemConta]
    menor: float                                 # o maior aproveitamento
    barrada: str                                 # por que a nervura não coube


def _torcoes(contas: list[_Conta], leitor: _Leitor, devolve: bool = False) -> dict[int, str]:
    """D-3777: junta, em cada trecho de viga, os momentos que não ficaram nas terças e verifica a torção. Põe o resultado no suporte que mais torce; com
    `devolve`, marca os suportes que têm de deixar o momento na terça, e nada mais. Devolve {id do nó: por que não se verificou}; com `devolve`, os marcados."""
    trechos, avisos, combinacoes = defaultdict(list), {}, len(leitor.nomes)
    for c in contas:
        for n, r in zip(c.nos, c.contas, strict=True):
            if n.trecho is not None and (n.trecho.barras or n.trecho.solta) and st.NA_TERCA not in r:
                # a força ao longo da terça pode sair na mesa ou no eixo da viga: as combinações se repetem com os dois braços
                m = n.trecho.sentido * np.concatenate([
                    _com_a_escada(_torque(n, c.opcao, leitor, ate), leitor, n.forcas.shape[1])[:combinacoes]
                    for ate in (n.trecho.ate_o_eixo, 0.0)])
                if np.abs(m).max() > 1e-3:
                    trechos[(n.trecho.barras, n.trecho.solta)].append((n, r, m, c))
    for (barras, solta), quais in trechos.items():
        try:
            pior = _da_torcao(barras, solta, quais, leitor)
        except NaoPrevisto as motivo:
            pior = str(motivo)
        if pior is None:
            continue
        if devolve:
            for n, _r, _m, c in quais:
                if (isinstance(pior, str) or not pior.ok) and _segura(n, c.opcao):
                    n.so_na_terca = True
                    avisos[id(n)] = ""
            continue
        n, r, _m, _c = max(quais, key=lambda q: float(np.abs(q[2]).max()))
        if isinstance(pior, str):
            avisos[id(n)] = f"A torção que a chapa leva à viga não foi verificada: {pior}. Com dois parafusos ou mais em cada terça, o momento da chapa fica nela."
        else:
            r[TORCAO] = pior
    return avisos


def _torque(n: _NoDeApoio, opcao, leitor: _Leitor, ate_o_eixo: float) -> np.ndarray:
    if n.em_i:
        return sv.tv.torque(sv.montar(n, opcao, leitor), n.forcas[..., 0], n.forcas[..., 2] if ate_o_eixo else 0 * n.forcas[..., 2])
    chapa = _chapa(n, opcao[0], leitor.folga, opcao[1])
    return st.torque(chapa, _pontas(n, opcao[1], chapa.perna), n.forcas[..., 0], n.forcas[..., 2], n.trecho.centro, ate_o_eixo)


def _segura(n: _NoDeApoio, opcao) -> bool:
    """Se a terça pode ficar com o momento em torno do eixo da viga."""
    if n.em_i:
        return len(n.pontas) == 1 and n.pontas[0].reserva is not None
    return all((q.parafusos > 1 or q.entre_colunas) and q.reserva for q in _pontas(n, opcao[1], _perna(opcao[0])))


def _com_a_escada(m, leitor: _Leitor, tercas: int):
    """`m`: por combinação de `_NoDeApoio.forcas`. Com a escada, as combinações dela ficam com o maior e com o menor valor entre as três vezes e as mistas
    de `misturar`, para os suportes de um trecho se somarem no mesmo sentido."""
    if not leitor.v._da_escada:
        return m
    n = len(leitor.nomes) // 3
    dela = m[n:n * (3 + 2 ** tercas - 2)].reshape(-1, n)
    return np.concatenate([m[:n], dela.max(0), dela.min(0)])


def _da_torcao(barras: tuple[str, ...], solta: str, quais, leitor: _Leitor) -> Verificacao | None:
    """None quando a torção é desprezível."""
    if solta == "ij" or not barras:
        raise NaoPrevisto("não há onde a viga se prenda contra o giro")
    L, ids = quais[0][0].trecho.comprimento, set(barras)
    perfis = dict.fromkeys(leitor.j.perfil[b.secao_id] for b in leitor.j.snap.barras if b.id in ids)
    usa, corte = leitor.uso(barras)
    onde, momentos = [n.trecho.onde for n, _r, _m, _c in quais], np.stack([m for _n, _r, m, _c in quais], axis=1)
    piores = []
    for nome in perfis:                                             # a torção toda em cada perfil do trecho
        if pf.perfil(nome).alturas:
            raise NaoPrevisto("perfil de altura variável")
        piores.append((nome, ta.verificar(secao(nome), leitor.v._aco_do(nome), L, onde, momentos, usa, corte, solta)))
    nome, r = max(piores, key=lambda q: float(q[1].aproveitamento.max()))
    k = int(r.aproveitamento.argmax())
    if float(r.torcao.max()) < DESPREZA:
        return None
    passos = [Passo("Trecho entre os pontos que não giram", L, "m"), Passo("Aproveitamento sem a torção", usa, ""), Passo("Torção", float(r.esforcos.total[k]), "kN·m")]
    if r.trd:
        passos.append(Passo("Trd", r.trd, "kN·m"))
    else:
        passos += [Passo("Bimomento", float(r.esforcos.bimomento[k]), "kN·m²"), Passo("Tensão normal do empenamento", float(r.normal[k]), "MPa"),
                   Passo("Tensão de cisalhamento", float(r.cortante[k]), "MPa")]
    uso = float(r.aproveitamento[k])
    return Verificacao(TORCAO, uso, 1.0, "", uso, leitor.nomes[k % len(leitor.nomes)], f"Torção em {nome}", None, "8800, 5.5.2", tuple(passos))


def _na_parede(s):
    """O mesmo resultado, com os nomes da longarina e do pilar."""
    diz = lgm.na_parede
    return replace(s, tipo=ve.SUPORTE_DA_LONGARINA, motivo=diz(s.motivo), avisos=tuple(diz(a).replace("Chapa de pé", "Chapa deitada").replace("Duas chapas de pé, uma de cada lado", "Duas chapas deitadas, uma em cima e outra embaixo") for a in s.avisos),
                   verificacoes=tuple(replace(q, nome=diz(q.nome), modo=diz(q.modo), passos=tuple(replace(x, simbolo=diz(x.simbolo)) for x in q.passos)) for q in s.verificacoes),
                   detalhe=replace(s.detalhe, tipo=lgm.SUPORTE_DA_LONGARINA) if s.detalhe else None)


def _dimensionar(g: _Grupo, escolha: str, leitor: _Leitor) -> _Conta:
    if g.tipo != lgm.SOBRE:
        return _do_grupo(g, escolha, leitor)
    opcao, nos, contas, fora = sv.dimensionar([n for n in g.nos if isinstance(n, _NoDeApoio)], sv.opcoes(leitor.v._v("metalicas_terca_i_enrijecedor")), leitor)
    sem_conta = [*(n for n in g.nos if isinstance(n, _SemConta)), *(_SemConta(n.tercas, motivo) for n, motivo in fora)]
    return _Conta(g, opcao, nos, contas, sem_conta, _pior(contas), "")


def _do_grupo(g: _Grupo, escolha: str, leitor: _Leitor) -> _Conta:
    lista = [t for nome, t in CHAPAS_DO_SUPORTE if escolha in (CHAPA_AUTOMATICA, nome)]
    de_lado = any(isinstance(n, _NoDeApoio) and n.entre for n in g.nos)                   # ali a nervura não tem onde se apoiar
    tubo = any(isinstance(n, _NoDeApoio) and n.tubo for n in g.nos)                       # e ali são duas chapas, sem nervura
    opcoes = _opcoes(lista, leitor.nervura and not tubo, sempre := leitor.sempre and not de_lado and not tubo)
    if sempre:                                                      # começa da nervura em que cabe o chanfro que está no 3D
        chanfro = max((max(n.chanfros[0] or 0.0, n.chanfros[2]) for n in g.nos if isinstance(n, _NoDeApoio)), default=0.0)
        opcoes = [q for q in opcoes if q[1] >= chanfro + st.SOBRA - 1e-9] or opcoes
    primeira, *outras = opcoes
    sem_conta, nos, contas = [], [], []
    for n in g.nos:
        if isinstance(n, _NoDeApoio):
            try:
                contas.append(_verificar(n, primeira[0], leitor.folga, primeira[1]))
                nos.append(n)
            except NaoPrevisto as motivo:
                n = _SemConta(n.tercas, str(motivo))
        if isinstance(n, _SemConta):
            sem_conta.append(n)
    barrada = ""

    def contar(opcao, quais) -> list[dict] | None:
        nonlocal barrada
        saida = []
        for n in quais:
            try:
                saida.append(_verificar(n, opcao[0], leitor.folga, opcao[1]))
            except NaoPrevisto as motivo:                           # não cabe: a mais grossa ou a nervura junto da porca
                if opcao[1] and not barrada:
                    barrada = f"A nervura não coube no suporte de {' e '.join(e.nome for e in n.tercas)} e ficou fora de todos: {motivo}."
                return None
        return saida

    melhor, menor = primeira, _pior(contas)
    if menor > 1.0:
        perto = []
        critico = max(range(len(nos)), key=lambda k: _pior(contas[k:k + 1]))
        for opcao in outras:
            so_ele = contar(opcao, nos[critico:critico + 1])        # o pior de todos primeiro: se nem ele passa, os outros não precisam da conta
            if so_ele is None:
                continue
            if _pior(so_ele) > 1.0:
                perto.append((_pior(so_ele), opcao))
            elif (todos := contar(opcao, nos)) is not None:
                perto.append((_pior(todos), opcao))
                if _pior(todos) <= 1.0:
                    melhor, menor, contas = opcao, _pior(todos), todos
                    break
        else:                                                       # nenhuma passa: fica a que chega mais perto no suporte mais solicitado
            for quanto, opcao in sorted(perto, key=lambda q: q[0]):
                if quanto < menor and (todos := contar(opcao, nos)) is not None:
                    melhor, contas = opcao, todos
                    break
    return _Conta(g, melhor, nos, contas, sem_conta, menor, barrada)


def _mostrar(c: _Conta, leitor: _Leitor, sem_torcao: dict[int, str]) -> list:
    """`sem_torcao`: {id do nó: por que a torção da viga dele não se verificou}."""
    g, melhor, nos, contas, sem_conta = c.grupo, c.opcao, c.nos, c.contas, c.sem_conta
    if g.tipo == lgm.SOBRE:
        iguais: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
        for n, r in zip(nos, contas, strict=True):                  # a mesma ligação: uma terça que passa, uma que acaba ou duas, na mesma viga
            for lista_, x in zip(iguais[(len(n.pontas), n.alem > sv.SEGUE, n.viga.nome)], (n, r), strict=True):
                lista_.append(x)
        saida = [_resultado(**sv.mostrar(g.nome, melhor, quais, feitos, leitor, g.tipo, [sem_torcao[id(n)] for n in quais if id(n) in sem_torcao]))
                 for _k, (quais, feitos) in sorted(iguais.items(), key=lambda q: q[0])]
        return saida + _sem_verificar(g, sem_conta, "Apoio pela mesa de baixo")
    # o tamanho sai com a chapa que ficou: na cumeeira a altura também depende da espessura
    finais: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for n, r in zip(nos, contas, strict=True):
        s = _chapa(n, melhor[0], leitor.folga, melhor[1])
        nervuras = (s.nervura.quantas, round(s.nervura.x, 5), *s.nervura.chanfro, s.nervura.canto, n.central) if s.nervura else (0, 0.0, 0.0, 0.0, 0.0, False)
        for lista_, x in zip(finais[(s.largura, s.altura, *nervuras)], (n, r), strict=True):
            lista_.append(x)
    saida = [_juntar(g.nome, quais, feitos, melhor, leitor,
                     "" if melhor[1] or c.menor <= 1.0 and not any(n.com_chanfro for n in quais) else c.barrada,
                     [sem_torcao[id(n)] for n in quais if id(n) in sem_torcao])
             for _k, (quais, feitos) in sorted(finais.items(), key=lambda q: q[0])]
    return saida + _sem_verificar(g, sem_conta, "Chapa do suporte")


def _sem_verificar(g: _Grupo, sem_conta: list[_SemConta], o_que: str) -> list:
    por_motivo = defaultdict(list)
    for n in sem_conta:
        por_motivo[n.motivo].append(n)
    return [_resultado(g.nome, tuple(dict.fromkeys(e.id for n in nos for e in n.tercas)), o_que, len(nos), motivo=motivo) for motivo, nos in por_motivo.items()]


def _pior(contas: list[dict]) -> float:
    return max(map(st.pior_da_chapa, contas), default=0.0)


def _lugares(nos: list[_NoDeApoio]) -> str:
    return "1 suporte" if len(nos) == 1 else f"{len(nos)} suportes"


def _juntar(nome: str, nos: list[_NoDeApoio], feitos: list[dict], opcao: tuple[float, float], leitor: _Leitor, barrada: str = "", outros=()):
    pior, quem = {}, {}
    for n, r in zip(nos, feitos, strict=True):
        for chave, q in r.items():
            if chave not in pior or q.aproveitamento > pior[chave].aproveitamento:
                pior[chave], quem[chave] = q, n
    t, nervura = opcao
    s, d = _chapa(nos[0], t, leitor.folga, nervura), leitor.parafusos
    verificacoes = ve._em_ordem(pior)
    n = quem[verificacoes[0].nome] if verificacoes else nos[0]
    mm = " × ".join(f"{1000 * x:.0f}" for x in (s.largura, s.altura)) + f" × {1000 * t:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    parafuso = next(nome for nome, x in DIAMETROS if abs(x - d.diametro) < 1e-9)
    por_terca = f"{d.no_suporte} parafuso{'s' if d.no_suporte > 1 else ''} {d.classe} de {parafuso}" + (
        " em cada terça" if len(nos[0].pontas) > 1 else " de cada lado da nervura" if s.nervura and not s.nervura.x else "")
    chapas = "Duas chapas de pé, uma de cada lado do tubo, soldadas na viga" if nos[0].tubo else "Chapa de pé soldada na viga"
    avisos = [f"{chapas}, com {1000 * (leitor.folga + max(x.afastada for x in nos)):.0f} mm entre a viga e a terça, filete de {1000 * s.perna:.0f} mm dos dois lados e {por_terca}.",
              f"Suporte mais solicitado: {' e '.join(e.nome for e in n.tercas)}."]
    if any(0 < x.mesa < s.largura - 1e-6 for x in nos):
        avisos.append(f"A chapa passa da mesa de quem a recebe, de {1000 * min(x.mesa for x in nos if x.mesa):.0f} mm: só essa largura entra na conta da solda.")
    if any(x.viga is None and x.entre is None for x in nos):
        avisos.append("A mesa tracionada e a alma pela NBR 8800 (5.7) só são verificadas na viga I de pé.")
    if any(None in x.faces for x in nos):
        avisos.append(MESA_SEM_CONTA)
    if (maior := max((float(x.da_calha.max()) for x in nos if x.da_calha is not None), default=0.0)) > 0.005:
        avisos.append("A calha do beiral pesa fora da alma da terça: a chapa, os parafusos e a mesa que a recebe levam também esse momento, de até "
                      f"{formatar_numero(maior, 2)} kN·m.")
        if st.ALMA_DA_TERCA in pior and not pior[st.ALMA_DA_TERCA].ok:
            avisos.append("A alma da terça não aguenta o momento da calha no suporte, e uma chapa mais grossa não resolve. Troque o perfil dela por um tubo.")
    avisos += [barrada] if barrada else []
    avisos += dict.fromkeys(outros)
    avisos += dict.fromkeys(a for x in nos for a in x.avisos)
    if s.nervura is None and (com := [x for x in nos if x.com_chanfro]):
        avisos.append(f"O cálculo ficou sem nervura: ao importar, sai a nervura com chanfro que está no 3D em {_lugares(com)}.")
    if s.nervura is None and (com := [x for x in nos if x.central_no_3d and not x.com_chanfro]):
        avisos.append(f"O cálculo ficou sem nervura: ao importar, sai a nervura central que está no 3D em {_lugares(com)}. O critério «{NERVURA_CENTRAL_SEMPRE}» a mantém.")
    chapa = f"{'Duas chapas' if nos[0].tubo else 'Chapa'} {mm} mm"
    if s.nervura is not None:
        medidas = f"{1000 * s.nervura.comprimento:.0f} × {1000 * s.nervura.espessura:.1f} mm".replace(".", ",")
        chapa += f" com nervura{'s' if s.nervura.x else ''} de {medidas}"
        avisos.append(f"{'Duas nervuras, uma de cada lado da chapa,' if s.nervura.x else 'Uma nervura no meio da chapa,'} do lado oposto ao da terça e na altura "
                      f"da chapa, com filete de {1000 * s.perna:.0f} mm dos dois lados.")
        a, b, c = (1000 * x for x in (*s.nervura.chanfro, s.nervura.canto))
        partes = [*([f"de {a:.0f} × {b:.0f} mm no alto"] if a else []), *([f"de {c:.0f} mm no canto das soldas"] if c else [])]
        if partes:
            avisos.append(f"Nervura com chanfro {' e '.join(partes)}" + (", como está no 3D." if any(x.com_chanfro for x in nos) else "."))
    ids = tuple(dict.fromkeys(e.id for x in (n, *nos) for e in x.tercas))
    return _resultado(nome, ids, chapa, len(nos), tuple(verificacoes), avisos=tuple(avisos), altura=s.altura,
                      detalhe=ve.DetalheDoSuporte(s, d, leitor.folga, tuple((x.apoio, tuple(e.id for e in x.tercas)) for x in nos),
                                                 central=s.nervura is not None and nos[0].central))


def _resultado(nome: str, ids: tuple[str, ...], chapa: str, quantos: int, verificacoes=(), avisos=(), motivo: str = "", altura: float = 0.0,
               detalhe=None, aco: str = ACO):
    return ve.SuporteVerificado(ids[0], f"Suportes de {nome}", ve.SUPORTE, chapa, aco, altura, (0.0, 0.0), 0.0, (), verificacoes=verificacoes,
                                motivo=motivo, avisos=avisos, banzos=ids[1:], quantos=quantos, detalhe=detalhe)
