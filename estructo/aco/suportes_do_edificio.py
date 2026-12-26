"""MET.9l: a chapa que liga cada terça de perfil dobrado à viga ou ao banzo, com os esforços do pórtico (D-3324). Sem Qt.

A cada nó em que a terça se apoia chegam as pontas dela, a da terça seguinte, quando são biapoiadas, e as correntes presas ali. A soma é o que a
chapa leva à viga. As terças de uma macro, ou as avulsas do mesmo perfil, têm a mesma espessura de chapa: a do critério ou a menor da lista em que
todos os suportes passam, com nervura quando a chapa sozinha ficaria grossa (D-3327). As contas são as de `suporte_terca`.
A longarina por fora do pilar é o mesmo caso deitado: quem a recebe é o pilar ou o montante, e a altura dela vai da face dele para fora (MET.9q, D-3775).
"""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import chapa_entre_mesas as em
from estructo.aco import ligacoes as lg
from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import terca_continua as tc
from estructo.aco import terca_do_edificio as te
from estructo.aco import verificacao_edificio as ve
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import DIAMETROS, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.criterios.catalogo.metalicas import CHAPA_AUTOMATICA, CHAPAS_DO_SUPORTE, SEM_NERVURA, SEM_PARAFUSO
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import encosto_longarinas as enc
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf

ACO, PERNA = "ASTM A36", 0.005
MESA_SEM_CONTA = "A flexão da mesa ou da parede de quem recebe a chapa não é verificada em tubo redondo, perfil girado, U de alma para baixo ou pilar: confira à parte."
NA_EMENDA = "Na cumeeira e nas emendas a conta supõe as vigas ou os banzos soldados um no outro embaixo da chapa."
ENTRE = "O pilar está de lado para a parede: a chapa entra entre as mesas dele, até a alma, e a solda da alma fica a favor da segurança."
SOZINHA_ATE = 0.0125                              # m: mais grossa que isto, a chapa ganha nervura antes de engrossar
NERVURAS = {0.060: 0.0063, 0.080: 0.0063, 0.120: 0.008, 0.150: 0.0095}       # m: comprimento e espessura, no limite de esbeltez da NBR 8800
ENTRE_PONTAS = 0.010                             # m, entre as duas terças biapoiadas
QUEM_APOIA = ("Viga de cobertura", "Banzo")      # antes das outras barras que chegam ao nó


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
    chanfros: tuple[float, float, float] = (0.0, 0.0, 0.0)       # m, da nervura que já está no 3D: os dois do alto e o do canto das soldas
    entre: em.EntreMesas | None = None           # o pilar de lado para a parede, com a chapa soldada entre as mesas dele
    afastada: float = 0.0                        # m que a longarina fica do pilar além da folga do critério: a parede reta segue o pilar mais saliente
    rampa: tuple[float, float] = (0.0, 0.0)      # quanto quem apoia cai (m/m) na largura da terça: para as costas da alma e para o outro lado

    @property
    def largura(self) -> float:
        return st.largura_automatica(self.pontas, self.mesa)

    @property
    def costas(self) -> float:
        """m, do eixo da terça às costas da alma, onde a chapa encosta."""
        return max(c.b for q in self.pontas for c in q.perfis) / 2

    def mais_alta(self, espessura: float) -> float:
        """m a mais da solda à terça, com a alma dela fora do esquadro da viga ou na cumeeira: a borda da mesa que encosta primeiro levanta a terça,
        e o pé da chapa, nas costas da alma, fica mais embaixo (D-3325)."""
        metade = self.costas
        return max(0.0, max(0.0, *(-r * metade for r in self.rampa)) + self.rampa[0] * (metade + espessura / 2))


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
        self.nervura = f("metalicas_suporte_nervura") != SEM_NERVURA
        self.nomes = [*v._nomes, *v._nomes_locais]
        self._plantas: dict[str, list] = {}
        self._reservas: dict[int, tuple[float, float, float] | None] = {}
        self.folga_da_parede = enc.folga_das_barras(self.j.ed)

    def esforcos(self, k: int) -> np.ndarray:
        """Todas as combinações da peça e, no fim, as da sucção local, na mesma ordem em todas as peças."""
        if k not in self._esf:
            v, esf = self.v, self.v._esforcos(k)
            if k not in v._acrescimo and len(v._repetidas):
                esf = np.concatenate([esf, esf[v._repetidas] + np.tensordot(v._fatores_locais, v._em_local[k], axes=(1, 0))])
            self._esf[k] = esf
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
            if p.tipo not in ve.NAS_TELHAS or pf.perfil(p.perfil).familia not in (pf.U_DOBRADO, pf.UE_DOBRADO):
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
        forcas, nomes = self._alternadas([(p, bs[0]) for p, bs in zip(pecas, por_terca.values(), strict=True)], no, np.stack(forcas, axis=1))
        # nos eixos da primeira terça; `p` para baixo
        forcas = np.stack([-(forcas @ altura), forcas @ largura, forcas @ x], axis=2)
        mesmas = [b for b in apoios if self.j.funcao(b) == self.j.funcao(viga)]          # na cumeeira e na emenda a chapa pode cair em qualquer uma
        s, aco = (None, None) if entre else min((self._viga(b, altura) for b in mesmas), key=lambda q: math.inf if q[0] is None else q[0].tf * q[0].tw)
        mesas, faces = [self._mesa(b, altura) for b in mesmas], () if entre else tuple(dict.fromkeys(self._face(b, altura) for b in mesmas))
        if not parede and len({b.origem[0].elemento_id for b in mesmas}) > 1:
            avisos = (*avisos, NA_EMENDA)
        return _NoDeApoio(tercas, tuple(pontas), forcas, nomes, s, aco, s is not None and self._perto_da_ponta(viga, no, max(s.h, 10 * s.tf)),
                          (x, largura, altura), avisos, viga.origem[0].elemento_id, min((m for m in mesas if m), default=0.0), faces,
                          tuple(self._ate_a_ponta(mesmas, no, lado * largura) for lado in (-1, 1)),
                          self._chanfros(tercas, mesmas), entre, max(self._afastada(t, viga, altura) for t in tercas) if parede else 0.0,
                          (0.0, 0.0) if parede else self._rampa(apoios, no, largura, altura))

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

    def _chanfros(self, tercas, vigas) -> tuple[float, float, float]:
        """Os que o usuário deu à nervura na macro «Suporte de terça» deste nó: a conta os leva em consideração e não os desfaz."""
        ids, apoios = {e.id for e in tercas}, {b.origem[0].elemento_id for b in vigas}
        for x in self.j.ed.ligacoes_metalicas:
            if x.tipo in lgm.SUPORTES and x.pecas[0] in apoios and ids.intersection(x.pecas[1:]) and x.parametros.get("nervura") == lgm.COM_NERVURA:
                a, c = x.parametros.get("chanfro_x") or 0.0, x.parametros.get("canto") or 0.0
                b = x.parametros.get("chanfro_y")
                return a / 1000, (a if b is None else b) / 1000, c / 1000
        return 0.0, 0.0, 0.0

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
        """m do nó à ponta livre da viga para esse lado; infinito quando ela passa de um metro ou outra continua do nó em que ela acaba, a menos de 45°."""
        if abs(float(np.dot(self.j.direcao(vigas[0]), lado))) < 0.5:                       # apoiada no topo de um pilar
            return math.inf
        funcao, n, longe, de = self.j.funcao(vigas[0]), no, 0.0, ""
        while longe < 1.0:
            saem = [b for b in self.j.chegam[n] if b.id != de and self.j.funcao(b) == funcao and self._saida(b, n) @ lado > 0.5]
            if not saem:
                return longe
            b = max(saem, key=lambda b: float(self._saida(b, n) @ lado))
            longe += math.dist(self.j.xyz[b.no_i], self.j.xyz[b.no_j])
            n, de = self.j._na_outra_ponta(b, n), b.id
        return math.inf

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
        perfis, aco = (secao(p.perfil),), self.v._aco_do(p.perfil)
        if p.continua is not None:                                  # os furos dela já estão na conta da terça
            s = self._abscissa(p, bs[0], no)
            perfis, aco = tuple(secao(n) for a, b, n in bm.pecas_da_linha(e, p.perfil) if a - 1e-3 <= s <= b + 1e-3), None
        return st.Ponta(perfis, d.diametro, d.classe, d.no_suporte, 0.0, lado * (d.borda + ENTRE_PONTAS / 2), d.borda, aco,
                        self._reserva(self.onde[bs[0].id][0]))

    def _reserva(self, k: int) -> tuple[float, float, float] | None:
        """O maior aproveitamento da terça, sem as flechas e a esbeltez, o menor Mrd e o vão dela, para o momento que a chapa lhe devolve (D-3776).
        O de momento com cortante é uma soma de quadrados: vale a raiz, para a parcela nova poder somar."""
        if k not in self._reservas:
            p, r, self._reservas[k] = self.v.pecas[k], self.v.peca(k), None
            usos = [math.sqrt(q.aproveitamento) if q.item == "9.8.4" else q.aproveitamento for q in r.verificacoes if q.unidade != "mm" and q.nome != "Esbeltez"]
            try:
                mrd = ve._rd_mx(secao(p.perfil), self.v._aco_do(p.perfil), True, round(p.destravado, 4), 1.0).rd
            except NaoPrevisto:
                usos = []
            if usos:
                self._reservas[k] = max(usos), min([mrd, *(q.resistente for q in r.verificacoes if q.nome == ve.MX)]), p.L
        return self._reservas[k]

    def _abscissa(self, p, b, no: str) -> float:
        i = next(i for i, q in enumerate(p.barras) if q.id == b.id)
        return p.x[i] if self.j.raiz(b.no_i) == no else p.x[i + 1]

    def _alternadas(self, tercas, no: str, forcas):
        """Repete as combinações sem vento com a carga variável em vãos alternados de cada terça contínua que chega ao nó, como na conta dela.
        `tercas`: a peça e uma barra dela no nó; `forcas`: combinação × terça × 3, nos eixos globais."""
        opcoes = [[("", np.zeros(3)), *self._mudancas(p, b, no)] for p, b in tercas]
        com, partes, nomes = ve._sem_vento(self.v.ultimas), [forcas], list(self.nomes)
        for quais in itertools.islice(itertools.product(*opcoes), 1, None):
            muda = np.stack([m for _nome, m in quais])
            onde = " e ".join(dict.fromkeys(nome for nome, _m in quais if nome))
            for i, f in com.items():
                partes.append(forcas[i:i + 1] + f * muda)
                nomes.append(f"{self.nomes[i]}, {onde}")
        return np.concatenate(partes), nomes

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
        return secao(nome), self.v._aco_do(nome)


# --- dimensionamento ------------------------------------------------------------------------------------------------
def _opcoes(lista: list[float], nervura: bool) -> list[tuple[float, float]]:
    """(espessura da chapa, comprimento da nervura ou zero), na ordem em que se tentam."""
    com = [(t, c) for c in NERVURAS for t in lista] if nervura else []
    sozinhas = [(t, 0.0) for t in lista]
    if len(lista) == 1:
        return [*sozinhas, *com]
    return [q for grossa in (False, True) for grupo in (sozinhas, com) for q in grupo if (q[0] > SOZINHA_ATE + 1e-6) == grossa]


def _chapa(n: _NoDeApoio, espessura: float, folga: float, nervura: float = 0.0) -> st.Suporte:
    """`nervura`: o comprimento dela; no meio da chapa que recebe duas terças e dos dois lados da que tem uma linha só de parafusos."""
    perna, folga = max(PERNA, lg.perna_minima(espessura * 1000) / 1000), folga + n.afastada + n.mais_alta(espessura)
    altura = max(st.altura_automatica(q, folga) for q in n.pontas)
    reforco = None
    if nervura:
        t = NERVURAS[nervura]
        reforco = st.Nervura(t, nervura, altura, st.lugar_das_nervuras(n.largura, n.mesa, t) if len(n.pontas) == 1 else 0.0,
                             n.chanfros[:2], n.chanfros[2])
    return st.Suporte(buscar_aco(ACO), espessura, n.largura, altura, folga, perna, nervura=reforco)


def _verificar(n: _NoDeApoio, espessura: float, folga: float, nervura: float = 0.0) -> dict[str, Verificacao]:
    if n.entre and nervura:
        raise NaoPrevisto("a nervura não tem onde se apoiar no pilar de lado para a parede")
    chapa, forcas = _chapa(n, espessura, folga, nervura), (n.forcas[:, :, q] for q in range(3))
    atras, adiante = n.ate_a_ponta[0] - n.costas - espessura, n.ate_a_ponta[1] + n.costas
    if atras < 0:
        raise NaoPrevisto("a chapa cairia além da ponta da viga ou do banzo: prolongue-o ou vire a alma da terça para o outro lado")
    faces = [f for f in n.faces if f is not None]
    return st.verificar(chapa, n.pontas, *forcas, n.nomes, None, n.viga, n.aco_da_viga, n.na_ponta, n.mesa, faces, atras, adiante, n.entre)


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
            grupos.setdefault((chave, de_lado), _Grupo(nome + (", pilares de lado" if de_lado else ""), lgm.SUPORTE_DA_LONGARINA)).nos.append(n)
        else:
            grupos.setdefault(chave, _Grupo(nome)).nos.append(n)
    saida = []
    for g in grupos.values():
        v.checar()
        feitos = _do_grupo(g, escolha, leitor)
        saida += map(_na_parede, feitos) if g.tipo == lgm.SUPORTE_DA_LONGARINA else feitos
    return saida


def _na_parede(s):
    """O mesmo resultado, com os nomes da longarina e do pilar."""
    from dataclasses import replace
    diz = lgm.na_parede
    return replace(s, tipo=ve.SUPORTE_DA_LONGARINA, motivo=diz(s.motivo), avisos=tuple(diz(a).replace("Chapa de pé", "Chapa deitada") for a in s.avisos),
                   verificacoes=tuple(replace(q, nome=diz(q.nome), modo=diz(q.modo), passos=tuple(replace(x, simbolo=diz(x.simbolo)) for x in q.passos)) for q in s.verificacoes),
                   detalhe=replace(s.detalhe, tipo=lgm.SUPORTE_DA_LONGARINA) if s.detalhe else None)


def _do_grupo(g: _Grupo, escolha: str, leitor: _Leitor) -> list:
    lista = [t for nome, t in CHAPAS_DO_SUPORTE if escolha in (CHAPA_AUTOMATICA, nome)]
    primeira, *outras = _opcoes(lista, leitor.nervura)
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
    # o tamanho sai com a chapa que ficou: na cumeeira a altura também depende da espessura
    finais: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for n, r in zip(nos, contas, strict=True):
        s = _chapa(n, melhor[0], leitor.folga, melhor[1])
        nervuras = (s.nervura.quantas, round(s.nervura.x, 5), *n.chanfros) if s.nervura else (0, 0.0, 0.0, 0.0, 0.0)
        for lista_, x in zip(finais[(s.largura, s.altura, *nervuras)], (n, r), strict=True):
            lista_.append(x)
    saida = [_juntar(g.nome, quais, feitos, melhor, leitor, "" if melhor[1] or menor <= 1.0 and not any(any(n.chanfros) for n in quais) else barrada) for _k, (quais, feitos) in sorted(finais.items(), key=lambda q: q[0])]
    por_motivo = defaultdict(list)
    for n in sem_conta:
        por_motivo[n.motivo].append(n)
    for motivo, nos in por_motivo.items():
        saida.append(_resultado(g.nome, tuple(dict.fromkeys(e.id for n in nos for e in n.tercas)), "Chapa do suporte", len(nos), motivo=motivo))
    return saida


def _pior(contas: list[dict]) -> float:
    return max((q.aproveitamento for r in contas for q in r.values()), default=0.0)


def _lugares(nos: list[_NoDeApoio]) -> str:
    return "1 suporte" if len(nos) == 1 else f"{len(nos)} suportes"


def _juntar(nome: str, nos: list[_NoDeApoio], feitos: list[dict], opcao: tuple[float, float], leitor: _Leitor, barrada: str = ""):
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
    por_terca = f"{d.no_suporte} parafuso{'s' if d.no_suporte > 1 else ''} {d.classe} de {parafuso}" + (" em cada terça" if len(nos[0].pontas) > 1 else "")
    avisos = [f"Chapa de pé soldada na viga, com {1000 * (leitor.folga + max(x.afastada for x in nos)):.0f} mm entre a viga e a terça, filete de {1000 * s.perna:.0f} mm dos dois lados e {por_terca}.",
              f"Suporte mais solicitado: {' e '.join(e.nome for e in n.tercas)}."]
    if any(0 < x.mesa < s.largura - 1e-6 for x in nos):
        avisos.append(f"A chapa passa da mesa de quem a recebe, de {1000 * min(x.mesa for x in nos if x.mesa):.0f} mm: só essa largura entra na conta da solda.")
    if any(x.viga is None and x.entre is None for x in nos):
        avisos.append("A mesa tracionada e a alma pela NBR 8800 (5.7) só são verificadas na viga I de pé.")
    if any(None in x.faces for x in nos):
        avisos.append(MESA_SEM_CONTA)
    avisos += [barrada] if barrada else []
    avisos += dict.fromkeys(a for x in nos for a in x.avisos)
    if s.nervura is None and (com := [x for x in nos if any(x.chanfros)]):
        avisos.append(f"O cálculo ficou sem nervura: ao importar, sai a nervura com chanfro que está no 3D em {_lugares(com)}.")
    chapa = f"Chapa {mm} mm"
    if s.nervura is not None:
        medidas = f"{1000 * s.nervura.comprimento:.0f} × {1000 * s.nervura.espessura:.1f} mm".replace(".", ",")
        chapa += f" com nervura{'s' if s.nervura.x else ''} de {medidas}"
        avisos.append(f"{'Duas nervuras, uma de cada lado da chapa,' if s.nervura.x else 'Uma nervura no meio da chapa,'} do lado oposto ao da terça e na altura "
                      f"da chapa, com filete de {1000 * s.perna:.0f} mm dos dois lados.")
        a, b, c = (1000 * x for x in (*s.nervura.chanfro, s.nervura.canto))
        partes = [*([f"de {a:.0f} × {b:.0f} mm no alto"] if a else []), *([f"de {c:.0f} mm no canto das soldas"] if c else [])]
        if partes:
            avisos.append(f"Nervura com chanfro {' e '.join(partes)}, como está no 3D.")
    ids = tuple(dict.fromkeys(e.id for x in (n, *nos) for e in x.tercas))
    return _resultado(nome, ids, chapa, len(nos), tuple(verificacoes), avisos=tuple(avisos), altura=s.altura,
                      detalhe=ve.DetalheDoSuporte(s, d, leitor.folga, tuple((x.apoio, tuple(e.id for e in x.tercas)) for x in nos)))


def _resultado(nome: str, ids: tuple[str, ...], chapa: str, quantos: int, verificacoes=(), avisos=(), motivo: str = "", altura: float = 0.0,
               detalhe=None):
    return ve.SuporteVerificado(ids[0], f"Suportes de {nome}", ve.SUPORTE, chapa, ACO, altura, (0.0, 0.0), 0.0, (), verificacoes=verificacoes,
                                motivo=motivo, avisos=avisos, banzos=ids[1:], quantos=quantos, detalhe=detalhe)
