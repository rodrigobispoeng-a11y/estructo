"""MET.29: os lugares da estrutura que recebem ligação, os esforços do pórtico em cada um e a sugestão de grupos com o mesmo detalhe. Sem Qt.

Os esforços são os da verificação dos perfis (`aco.verificacao_edificio.Verificador`), combinação por combinação, na face do apoio e nos eixos da
calculadora «Ligação metálica»: a ação do resto da viga na ligação, com X saindo do apoio, Z para cima e Y completando (D-3260).
Os grupos juntam os lugares de mesmos perfis cujos esforços ficam perto da envoltória do grupo, que é com que ele se dimensiona (D-3261).
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache
from itertools import combinations, product

import numpy as np

from estructo import criterios as cr
from estructo.aco import ligacao_canto as ct
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lmef
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_viga_inclinada as vi
from estructo.aco import ligacao_viga_u_e_tubo as ut
from estructo.aco import verificacao_edificio as ve
from estructo.aco.apoio_marinheiro import SOMAS
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import na_altura, secao
from estructo.analitico.carga_concentrada_piso import sem_a_posicao
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import nos_na_base as nb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import ligacoes_portico as gp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import banzos_na_fundacao, prumos_da_fundacao
from estructo.modelo.elementos import APOIOS_PILAR

GAMA = 1.10                      # γa1 da NBR 8800, só para medir o esforço em relação ao perfil
TORTA = 0.02                     # tangente: a viga mais inclinada que isto não é a da calculadora
PERTO = 0.02                     # m, entre os eixos das duas vigas opostas, ao longo da viga que as apoia
MESMO_NIVEL = 0.005              # m, entre as vigas dos dois lados do pilar que recebem o mesmo detalhe e a mesma conta
NO_TOPO = 1.0                    # m, da cumeeira à ponta de viga ligada a um pilar embaixo dela
EM_VOLTA_DO_NO = 1.5              # m, da face do apoio às peças do lado oposto, com o painel
MESMO_PAINEL = gp.MESMO_PAINEL    # m, entre as que dividem o painel da alma dele, em qualquer altura
SEMELHANTES = 0.30               # um lugar entra no grupo se os esforços dele não ficam mais que isto abaixo da envoltória
MIUDO = 0.05                     # diferença, em relação à resistência do perfil, que não separa ninguém
FY_BAIXO = 250.0                 # MPa: do aço mais fraco dos perfis, só para saber se a torção conta
SEM_MOMENTO = 1e-3               # kN·m na ponta da barra: abaixo disto ela é rotulada
SO_FORMA = "ASTM A572 Gr. 50"    # o aço não conta para saber se as peças cabem
MESMAS = {"altura": 2.0, "cone": 0.001, "sobe": 0.001}          # mm e m/m: diferença entre duas vigas de altura variável, ou inclinadas, que não é diferença
COMPONENTES = ("N", "Vy", "Vz", "Mx", "My", "Mz")
EM_PILAR = (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.ASSENTO)          # do mais rígido ao menos
TIPOS_DO_NO = {lgp.MESA: EM_PILAR, lgp.ALMA: EM_PILAR, lgp.VIGA: (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.TOPO),
               lgp.BASE: (lt.BASE,), lgp.EMENDA: (lt.EMENDA_TOPO, lt.EMENDA_TALAS), lgp.TRELICA: (lt.TRELICA,), lgp.CANTO: (lt.CANTO,),
               lgp.JOELHO: (lt.JOELHO,), lgp.CUMEEIRA: (lt.CUMEEIRA,)}
NO_MESMO_PONTO = 0.005           # m, entre as linhas das barras do nó de treliça e a do apoio
MESMO_ANGULO = 1.0               # graus, entre as barras de nós de treliça que recebem o mesmo detalhe
NO_NO = 1.0                      # m, do nó à linha de uma peça dele no pórtico
PERTO_DO_NO = 0.05               # m, do nó da estrutura à linha do pórtico do apoio dele
NO_CANTO = 0.35                  # m, da outra peça que chega ao mesmo lado do apoio
DE_TRELICA = ("L", "U", *lt.TUBOS, *pf.DE_COSTAS)    # as formas das barras que a calculadora prende na chapa de nó
SEGUE_ACIMA = 50.0               # mm, do topo da chapa de topo ao do apoio, que na calculadora termina nela (AS.4t)
SEGUE = 0.05                     # m: o banzo de dois perfis recebe a chapa onde passa inteiro, a mais que isto das pontas


@dataclass(frozen=True)
class Ponta:
    """Uma ocorrência da ligação: onde fica e os eixos de N, Vy e Vz na calculadora, com X do apoio para dentro da peça. `peca` é a que traz o
    esforço. Na viga U, −Y é sempre para as costas: numa das pontas dela os eixos são os de um espelho (D-3521)."""
    peca: str
    o: tuple
    X: tuple
    Y: tuple
    Z: tuple


@dataclass(frozen=True)
class BarraDoNo:
    """Uma barra do nó de treliça como a calculadora a conta (`lt.Diagonal`)."""
    perfil: str
    angulo: float                                    # graus com a perpendicular ao apoio
    vira: bool = False                               # a quina da cantoneira para baixo; o tubo retangular deitado (`lt.Diagonal`)
    atras: bool = False                              # na outra face da chapa, em relação à primeira barra de uma peça só

    @property
    def peca(self) -> str:
        """O perfil de cada peça: os dois pelas costas entram na conta como duas peças."""
        return na_calculadora(self.perfil)[0]

    @property
    def pecas(self) -> int:
        return na_calculadora(self.perfil)[1]


def na_calculadora(perfil: str) -> tuple[str, int, float]:
    """(perfil de cada peça, quantas são, mm entre as costas das duas)."""
    p = pf.perfil(perfil)
    return (pf.componente(p).nome, 2, p.folga) if p.forma in pf.DE_COSTAS else (perfil, 1, 0.0)


@dataclass(frozen=True)
class Medida:
    """Uma barra como chega à ligação. Na altura variável, `altura` é a que ela tem ali e o resto, o que a calculadora pede dela (AS.4j). `sobe`: a viga inclinada,
    como em `lt.Barra` (D-4373)."""
    perfil: str
    altura: float = 0.0                              # mm; nada = o perfil não varia
    ponta: int = 0
    comprimento: float = 0.0                         # m
    reta: str = lt.CIMA
    sobe: float = 0.0                                # m/m, positivo quando ela sobe saindo da ligação

    @classmethod
    def variavel(cls, nome: str, altura: float, cone: float, reta: str = lt.CIMA) -> Medida:
        """`cone`: m/m, quanto a altura cresce saindo da ligação. O nome sai com a maior altura primeiro, em qualquer sentido de lançamento."""
        m = pf.medidas_do_variavel(nome)
        comprimento = abs(m[1] - m[0]) / 1000 / abs(cone) if abs(cone) > 1e-9 else 1e9
        return cls(gp.canonico(nome), round(altura, 1), int(cone > 0), round(comprimento, 3), reta)

    @classmethod
    def guardada(cls, d: dict) -> Medida:
        """A de uma barra da entrada (`gd.guardar`)."""
        if not d.get("comprimento"):
            return cls(d["perfil"], sobe=d.get("sobe", 0.0))
        ponta = d.get("ponta", 0)
        return cls(d["perfil"], d.get("altura") or 1000 * na_altura(d["perfil"], float(ponta)).h, ponta, d["comprimento"], d.get("reta", lt.CIMA))

    def barra(self, nome: str, aco: str) -> lt.Barra:
        return gd.barra(nome, self.perfil, aco, self.ponta, self.comprimento, self.altura, self.reta, self.sobe)

    @property
    def h(self) -> float:
        """mm, a prumo na face do apoio"""
        return self.altura or 1000 * secao(self.perfil).h * math.hypot(1.0, self.sobe)

    @property
    def cone(self) -> float:
        return self.barra("", SO_FORMA).cone if self.altura else 0.0

    def difere(self, outra: Medida, nome: str, vezes: float = 1.0) -> str:
        """O que não é igual, com o valor daqui e o de lá; vazio quando nada. `vezes`: da tolerância."""
        if self.perfil != outra.perfil:
            return f"o perfil {nome} no nó é {self.perfil}, e o cálculo usou {outra.perfil}"
        if abs(self.sobe - outra.sobe) > vezes * MESMAS["sobe"]:
            return f"a inclinação {nome} no nó é {em_cem(self.sobe)}, e o cálculo usou {em_cem(outra.sobe)}"
        if not self.altura:
            return ""
        if abs(self.altura - outra.altura) > vezes * MESMAS["altura"]:
            return f"a altura {nome} na ligação é {self.altura:.0f} mm, e o cálculo usou {outra.altura:.0f} mm"
        if abs(self.cone - outra.cone) > vezes * MESMAS["cone"]:
            return f"a altura {nome} muda {_por_metro(self.cone)}, e o cálculo usou {_por_metro(outra.cone)}"
        return "" if self.reta == outra.reta else f"a mesa {nome} que segue reta não é a do cálculo"


def _por_metro(cone: float) -> str:
    return f"{1000 * cone:+.0f} mm por metro".replace("-", "−")


def em_cem(sobe: float) -> str:
    return f"{100 * sobe:+.1f} %".replace("-", "−").replace(".", ",") if sobe else "nenhuma"


@dataclass(frozen=True)
class Lugar:
    pecas: tuple[str, ...]
    no: str                                          # onde se liga; vazio quando a calculadora ainda não trata este encontro
    ponto: tuple                                     # m
    perfis: tuple[str, str] = ("", "")               # viga e pilar ou viga de apoio
    pontas: tuple[Ponta, ...] = ()
    motivo: str = ""                                 # por que a calculadora não trata
    desnivel: float = 0.0                            # mm, do topo da viga ao da que a apoia, para cima
    quadro: gp.No | None = field(default=None, compare=False)          # no joelho e na cumeeira, o nó como a calculadora o lê (AS.4i)
    forma: int = 0                                   # neles, na altura variável e na viga inclinada, igual nos nós de mesmos ângulos e alturas
    medidas: tuple[Medida, Medida] | tuple[()] = ()  # da viga e do apoio, quando algum tem altura variável ou a viga é inclinada
    cone_outro: float | None = None                  # na emenda, `Parametros.cone_outro`
    mesa_de_baixo: bool = False                      # a viga chega à mesa de baixo do pilar de mesas diferentes
    baixos: tuple[bool, ...] = ()                    # da que chega às duas mesas dele, em quais `pontas` é a de baixo
    barras: tuple[BarraDoNo, ...] = ()               # do nó de treliça, na ordem de `pecas[1:]` e de `pontas`
    apoio: str = ""                                  # e onde a chapa dele se solda: na mesa ou na alma
    angulo: float = 0.0                              # graus, a inclinação do banzo no canto da treliça (AS.4t); as barras dele vêm em `pecas[2:]` e `pontas[1:]`
    fim_do_pilar: float | None = None                # `Parametros.fim_do_pilar`; nada quando o pilar segue
    acima_do_no: float | None = None                 # mm, do nó de treliça ao topo do apoio que acaba acima dele; e se ele sobe até cobrir a chapa (D-4461)
    cresce: bool = False
    banzo_acaba: bool = False                        # `Parametros.banzo_acaba`: `pecas[1]`, a primeira das `barras`, é a outra metade do banzo `pecas[0]`
    concreto: cb.Concreto | None = None              # a fundação lançada sob a base (MET.20k)
    girada: bool = False                             # a base lida nos eixos do detalhe girado 180° (`girado`)

    @property
    def iguais(self) -> tuple:
        """O que tem de ser igual para dois lugares receberem o mesmo detalhe, fora o nível das vigas."""
        return self.no, self.perfis, self.apoio, self.forma, round(self.angulo), self.banzo_acaba, self.o_fim if self.barras else None, tuple((b.perfil, round(b.angulo), b.vira, b.atras) for b in self.barras)

    @property
    def o_fim(self) -> float | None:
        """O fim do apoio do nó de treliça, para comparar dois. O que passa da chapa mais que o trecho da análise fica no mesmo detalhe do que segue, que é o do que
        acaba mais baixo, de topo solto (D-4461)."""
        return None if self.fim_do_pilar is None or self.fim_do_pilar >= 1.25 * _maior_medida(self.perfis[1]) else self.fim_do_pilar

    def sobra(self, cantos) -> float | None:
        """mm, da chapa de nó com estes `cantos` (x, z) ao topo do apoio, de 5 em 5 e para baixo; nada quando ele segue."""
        if self.acima_do_no is None:
            return None
        return _sobra(self.perfis[1], self.acima_do_no - max(z for _x, z in cantos), self.cresce)

    @property
    def entre_as_duas(self) -> float:
        """mm: a chapa que cabe entre as costas dos perfis duplos do nó de treliça; zero sem elas."""
        return max((na_calculadora(q)[2] for q in (self.perfis[1], *(b.perfil for b in self.barras))), default=0.0) if self.barras else 0.0

    @property
    def calculavel(self) -> bool:
        return not self.motivo

    def embaixo(self, k: int) -> bool:
        """Se a ponta `k` chega à mesa de baixo do pilar de mesas diferentes."""
        return self.baixos[k] if self.baixos else self.mesa_de_baixo

    @property
    def virada(self) -> bool:
        """`LugarDaLigacao.virada`"""
        return bool(self.baixos) and self.baixos[0]

    def medida(self, k: int) -> Medida:
        """Da viga (0) ou do apoio (1)."""
        return self.medidas[k] if self.medidas else Medida(self.perfis[k])

    def barra(self, k: int, aco: str) -> lt.Barra | None:
        return self.medida(k).barra(("Viga", "Pilar")[k], aco) if self.perfis[k] else None

    def difere(self, outro: Lugar, vezes: float = 1.0) -> str:
        """O que as barras de altura variável ou inclinadas e a abertura do outro lado da emenda têm de diferente."""
        for k, nome in enumerate(("da viga", "do pilar" if self.no == lgp.BASE else "do apoio")):
            if self.perfis[k] and (difere := self.medida(k).difere(outro.medida(k), nome, vezes)):
                return difere
        a, b = (x.cone_outro if x.cone_outro is not None else -x.medida(0).cone for x in (self, outro))
        return f"a altura da viga do outro lado da emenda muda {_por_metro(a)}, e o cálculo usou {_por_metro(b)}" \
            if self.no == lgp.EMENDA and abs(a - b) > vezes * MESMAS["cone"] else ""


GIRO = np.array([1.0, -1.0, -1.0, 1.0, -1.0, -1.0])            # N, Vy, Vz, Mx, My e Mz nos eixos girados 180° em volta do pilar


def girado(x: Lugar) -> Lugar:
    """A base `x` nos eixos girados 180° em volta do pilar (D-3759): os esforços, as margens do concreto e o contraventamento se leem neles."""
    outro = lambda v: tuple(0.0 - c for c in v)  # noqa: E731
    (p,), c = x.pontas, x.concreto
    if c is not None:
        a, b, d, e = c.margens
        c = replace(c, margens=(b, a, e, d))
    return replace(x, pontas=(replace(p, Y=outro(p.Y), Z=outro(p.Z)),), concreto=c, girada=not x.girada)


def _gira(x: Lugar) -> bool:
    """O pilar fica o mesmo ao girar 180°: I de mesas iguais, de altura constante."""
    if x.no != lgp.BASE or x.medidas or not x.calculavel:
        return False
    p = pf.perfil(x.perfis[1])
    return p.forma == "I" and not p.mesas


def no_mesmo_giro(edificio, primeiro: Lugar, outros) -> list[Lugar]:
    """`outros`, girados os que assim ficam com o contraventamento no lugar do de `primeiro`."""
    alvo = nb.arrumacao(edificio, primeiro)
    return [girado(x) if alvo and _gira(x) and not nb.parecidas(nb.arrumacao(edificio, x), alvo) and nb.parecidas(nb.arrumacao(edificio, girado(x)), alvo) else x
            for x in outros]


def na_ligacao(todos: dict[tuple, Lugar], q: lgp.LugarDaLigacao) -> Lugar | None:
    """O lugar do modelo nos eixos do detalhe da ligação."""
    x = todos.get(tuple(q.pecas))
    return girado(x) if q.girada and x is not None and _gira(x) else x


# --- os lugares ---------------------------------------------------------------------------------------------------------
def lugares(edificio) -> list[Lugar]:
    """Os pés de pilar, as pontas de viga e barra em cada apoio e as emendas de peças alinhadas, de baixo para cima."""
    todas = {i: q for i, q in ps.pecas(edificio).items() if q[0] != ps.CHAPA}
    saida: list[Lugar] = []
    if not todas:
        return saida
    prumos = {q.id for q in prumos_da_fundacao(edificio)} | set(banzos_na_fundacao(edificio))         # a barra «Pilar», o montante e o banzo também têm base
    with gl.muitas(edificio, gl.MUITAS + 1):
        lidas = gl._LIDAS.por_id  # noqa: SLF001
        ids = [i for i in todas if lidas.get(i)]
        caixas = {i: (np.min([q.caixa[0] for q in lidas[i]], axis=0), np.max([q.caixa[1] for q in lidas[i]], axis=0)) for i in ids}
        baixo, alto = (np.array([caixas[i][k] for i in ids]).reshape(-1, 3) for k in (0, 1))
        for i in ids:
            if todas[i][0] == ps.PILAR or i in prumos:
                saida.append(_pe(edificio, i, todas))
        apoiados: list[tuple[str, np.ndarray]] = []
        no_pilar: list[Ponta] = []
        pares, dos_quadros = [], []
        vistos: set[frozenset] = set()
        de_quadro = {i for i in ids if gp.pode_ser_de_quadro(lidas[i])}
        for a, i in enumerate(ids):
            perto = np.nonzero(np.all((baixo[a] - gl.ALEM <= alto) & (baixo <= alto[a] + gl.ALEM), axis=1))[0]
            for b in perto:
                j = ids[b]
                if a == b or frozenset((i, j)) in vistos:
                    continue
                if a < b and (i in de_quadro or j in de_quadro) and (nos := gp.nos(edificio, i, j, todas)):
                    if _segue_na_linha(edificio, lidas, i, j, nos):
                        pares.append((i, j))
                        continue
                    vistos.add(frozenset((i, j)))
                    dos_quadros.append(nos)
                    continue
                if todas[i][0] != ps.PILAR and (x := _na_face(edificio, todas, i, j)) is not None:
                    saida.append(x)
                    apoiados += [(i, np.array(p.o)) for p in x.pontas] or [(i, np.array(x.ponto))]
                    no_pilar += x.pontas if todas[j][0] == ps.PILAR else ()
                if a < b and ps.PILAR not in (todas[i][0], todas[j][0]):
                    pares.append((i, j))
        saida += (quadros := _quadros(dos_quadros, saida))
        apoiados += [(x.pecas[0], np.array(x.ponto)) for x in quadros if len(x.pecas) == 2 and x.quadro.tipo == lgm.JOELHO]
        # as duas vigas que se encontram em cima de um pilar ligam-se a ele, e não uma à outra
        saida = [x for x in saida if x.quadro is None or x.quadro.tipo == lgm.JOELHO or not any(k in x.pecas and math.dist(o, x.ponto) < NO_TOPO for k, o in apoiados)]
        for i, j in pares:
            x = _emenda(edificio, i, j)
            if x is not None and not any(k in (i, j) and math.dist(o, x.ponto) < 0.6 for k, o in apoiados):
                saida.append(x)
        saida = _sem_a_que_passa(saida, lidas)
        # o nó quase simétrico troca de sentido com pouca mudança de ângulo: vale o da ligação que já o tem
        ja = {tuple(q.pecas) for y in edificio.ligacoes_projeto if y.no == lgp.TRELICA for q in y.lugares}
        nos = [v if x.pecas not in ja and x.fim_do_pilar is None and (v := _virado(x)).pecas in ja else x for x in _nos_de_trelica(edificio, todas, lidas, ids)]
        saida = [x for x in saida if not any(len(x.pecas) == 2 and set(x.pecas) <= set(q.pecas) and math.dist(x.ponto, q.ponto) < 0.6 for q in nos)]
        saida += [_sozinho(x, saida, nos) for x in nos]
    # a ponta que está num pilar não se liga também à viga que passa por ele
    saida = [x for x in saida if not (len(x.pecas) == 2 and x.pontas and not x.barras and todas[x.pecas[1]][0] != ps.PILAR and x.no != lgp.EMENDA and all(
        any(p.peca == q.peca and math.dist(p.o, q.o) < 0.6 and np.dot(p.X, q.X) > 0.9 for q in no_pilar) for p in x.pontas))]
    return sorted(_com_forma(saida), key=lambda x: (round(x.ponto[2], 2), round(x.ponto[1], 2), round(x.ponto[0], 2), x.pecas))


def _sem_a_que_passa(dos: list[Lugar], lidas) -> list[Lugar]:
    """No encontro lido nos dois sentidos, a peça que passa não se liga à que termina nela: fica só o lugar da que tem a ponta mais perto do eixo da outra."""
    def passa(x: Lugar) -> float:
        """m, da ponta da peça ao eixo do apoio."""
        o, (i, j) = np.array(x.ponto), x.pecas
        ponta = min((p for q in lidas[i] for p, _n in gl._pontas(q)), key=lambda p: math.dist(p, o))  # noqa: SLF001
        eixos = [(p, n) for q in lidas[j] for p, n in gl._pontas(q)]  # noqa: SLF001
        return min(float(np.linalg.norm(np.cross(ponta - p, n))) for p, n in eixos)

    por = {x.pecas: x for x in dos if len(x.pecas) == 2 and x.no != lgp.EMENDA}
    fora = {x.pecas for x in por.values() if (y := por.get(x.pecas[::-1])) is not None and math.dist(x.ponto, y.ponto) < 0.6 and passa(x) > passa(y) + PERTO}
    return [x for x in dos if x.pecas not in fora]


def _segue_na_linha(edificio, lidas, i: str, j: str, nos: list[gp.No]) -> bool:
    """Duas vigas na mesma linha, uma delas de altura variável, são emenda, e não cumeeira. Com perfis diferentes a cumeeira não as aceita: o motivo é o da emenda."""
    a, b = (lidas[k][0].nome for k in (i, j))
    if any(n.tipo != lgm.CUMEEIRA for n in nos) or not (pf.medidas_do_variavel(a) or pf.medidas_do_variavel(b)):
        return False
    x = _emenda(edificio, i, j)
    return x is not None and (x.calculavel or gp.canonico(a) != gp.canonico(b))


def _com_forma(dos: list[Lugar]) -> list[Lugar]:
    """Os de altura variável e os de viga inclinada com o número da forma: o mesmo nos que recebem o mesmo detalhe."""
    formas: list[Lugar] = []
    saida = []
    for x in dos:
        if x.medidas and x.calculavel:
            k = next((k for k, y in enumerate(formas, 1) if (x.no, x.perfis) == (y.no, y.perfis) and (x.mesa_de_baixo, bool(x.baixos)) == (y.mesa_de_baixo, bool(y.baixos)) and not x.difere(y, 0.5)), 0)
            if not k:
                formas.append(x)
                k = len(formas)
            x = replace(x, forma=k)
        saida.append(x)
    return saida


def _quadros(achados: list[list[gp.No]], outros: list[Lugar]) -> list[Lugar]:
    """Os joelhos e as cumeeiras (AS.4i). `outros`: os lugares das outras ligações, para saber o que mais chega ao pilar."""
    feitos: dict[tuple, dict] = {}
    formas: list[gp.Medidas | str] = []
    saida = []
    for nos in achados:
        lidos, motivo = [], ""
        for n in nos:
            n._feito = feitos.setdefault(n.forma, n._feito)  # noqa: SLF001
            try:
                m = n.medidas()
                if n.tipo == lgm.CUMEEIRA and m.angulo < m.angulo_outro - gp.IGUAIS["angulo"]:        # a primeira viga é a mais deitada, em qualquer ordem de lançamento
                    n = n.virado()
                    n._feito = feitos.setdefault(n.forma, n._feito)  # noqa: SLF001
                    m = n.medidas()
            except lgm.LigacaoInvalida as erro:
                m, motivo = None, str(erro)
            lidos.append((n, m))
        n, m = lidos[0]
        joelho = n.tipo == lgm.JOELHO
        if not motivo and any((q.a.ident, q.b.ident) != (n.a.ident, n.b.ident) or k.difere(m) for q, k in lidos[1:]):
            motivo = "o encontro das duas peças não é igual em todos os pavimentos"
        perfis = (gp.canonico(n.a.nome), gp.canonico(n.b.nome) if joelho else "")
        forma = 0
        if not motivo:
            forma = next((k for k, (p, q) in enumerate(formas, 1) if p == perfis and not m.difere(q)), 0)
            if not forma:
                formas.append((perfis, m))
                forma = len(formas)
        pontas = []
        for q, k in lidos:
            de_la = (q, q.virado()) if not joelho and k is not None and abs(k.angulo - k.angulo_outro) < gp.IGUAIS["angulo"] else (q,)
            for r in de_la:                          # na cumeeira de duas águas iguais, cada viga é uma ocorrência do mesmo detalhe
                _p, X, Z = r.fora
                pontas.append(_ponta(r.a.ident, r.esforcos_em, X, Z))
        no = lgp.JOELHO if joelho else lgp.CUMEEIRA
        saida.append(Lugar((n.a.ident, n.b.ident), "" if motivo else no, pontas[0].o, perfis, tuple(pontas), motivo, 0.0, n, forma, mesa_de_baixo=m is not None and m.mesa_de_baixo))
    # as vigas no plano do pórtico e no mesmo trecho do pilar dividem o painel da alma dele: a calculadora tem dois joelhos, um de cada lado (AS.4k)
    dele = defaultdict(list)
    for x in (*outros, *saida):
        if len(x.pecas) == 2:
            dele[x.pecas[1]].append(x)
    return [replace(x, no="", motivo=m) if not x.motivo and x.quadro.tipo == lgm.JOELHO and (m := _nao_cabe(x, dele[x.pecas[1]])) else x for x in saida]


def _nao_cabe(x: Lugar, no_pilar: list[Lugar]) -> str:
    """Por que o joelho não se calcula com o que mais chega ao mesmo trecho do pilar; vazio quando ele está só ou tem um joelho do outro lado."""
    perto = [(y, float(np.dot(_deitado(p.X), _deitado(q.X)))) for y in no_pilar if y is not x and (y.quadro is None or y.quadro.tipo == lgm.JOELHO)
             for p in x.pontas for q in y.pontas if abs(p.o[2] - q.o[2]) < MESMO_PAINEL and math.dist(p.o, q.o) < 2.0]
    perto = [(y, c) for y, c in perto if abs(c) > 0.5]
    if any(y.quadro is None or y.motivo for y, _c in perto):
        return "chega ao pilar junto com outra viga que não é de joelho: a calculadora só junta dois joelhos"
    if any(c > 0 for _y, c in perto) or len({y.pecas for y, _c in perto}) > 1:
        return "chega ao pilar com mais de duas vigas no mesmo painel da alma: a calculadora tem uma de cada lado"
    return ""


def _deitado(X) -> tuple:
    """A direção em planta."""
    d = math.hypot(X[0], X[1])
    return (X[0] / d, X[1] / d, 0.0) if d > 1e-6 else (0.0, 0.0, 0.0)


def _obra(edificio, tipo: str, pecas):
    return gl._Obra(edificio, lgm.LigacaoMetalica(tipo=tipo, pecas=list(pecas)), so_ler=True)  # noqa: SLF001


def _t(v) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in v)


def _ponta(peca: str, o, X, Z) -> Ponta:
    return Ponta(peca, _t(o), _t(X), _t(np.cross(Z, X)), _t(Z))


def _de_i(nome: str) -> bool:
    return pf.perfil(nome).forma == "I"


def _de_u(nome: str) -> bool:
    return pf.perfil(nome).forma == "U"


def _na_ponta_da_viga(i: str, x, sobe: float = 0.0) -> Ponta:
    k = math.hypot(1.0, sobe)                        # a calculadora dá os esforços da viga inclinada nos eixos dela (D-4371)
    p = _ponta(i, x.o, (x.X + sobe * x.Z) / k, (x.Z - sobe * x.X) / k)
    return replace(p, Y=_t(x.Y)) if _de_u(x.q.nome) else p


def _pe(edificio, i: str, todas) -> Lugar:
    q, pe, fora = min(_obra(edificio, lgm.BASE, [i]).pontas(i), key=lambda t: t[1][2])
    forma, invertida = pf.perfil(q.nome).forma, q.R[2, 0] < 0                        # lançada de cima para baixo
    motivo = "" if forma in lt.FORMAS_NA_BASE and fora[2] < -0.9999 else f"base de {q.nome}: a calculadora só tem perfil I, H, U ou cantoneira a prumo"
    if motivo and q.secao1:
        motivo += ". Lance o pilar a prumo e deixe a mesa de fora reta pela posição do perfil"
    if not motivo and forma == "L" and invertida:
        motivo = "a cantoneira está lançada de cima para baixo: inverta a barra para calcular a base"
    motivo = _sem_bloco(todas[i][1], pe, todas) or motivo
    alma = -q.R[:, 2] if forma == "U" and invertida else q.R[:, 2]                   # a alma do U fica do mesmo lado também na barra invertida
    meio, medidas, concreto = pe, (), None
    if q.secao1 and not motivo:
        alma, meio, medida = _pe_variavel(q, pe)
        medidas = Medida(""), medida
    if not motivo:
        concreto, motivo = cb.sob_o_pe(edificio, i, meio, alma)
    ponta = _ponta(i, meio, np.array([0.0, 0.0, 1.0]), alma)                         # N, Vy e Vz da base: para cima, nas mesas e na alma
    return Lugar((i,), "" if motivo else lgp.BASE, _t(meio), ("", medidas[1].perfil if medidas else q.nome), (ponta,), motivo, medidas=medidas, concreto=concreto)


def _pe_variavel(q, pe) -> tuple[np.ndarray, np.ndarray, Medida]:
    """(direção da alma, meio da altura do pé, medida) do pilar de altura variável a prumo. A alma aponta para a mesa que se inclina, como na calculadora: os
    dois lados do pórtico, espelhados, são a mesma base, com os esforços no mesmo sentido (D-3960)."""
    s, outra = (q.s0, q.s1) if abs(float(q.local(pe)[0]) - q.s0) < abs(float(q.local(pe)[0]) - q.s1) else (q.s1, q.s0)
    (a, b), (c, d) = gl._faces_em(q, s), gl._faces_em(q, outra)  # noqa: SLF001
    L = q.s1 - q.s0
    baixo, cima = (c - a) / L, (d - b) / L                                           # m/m, quanto cada mesa se afasta do prumo ao subir
    reta = min((abs(baixo), 0), (abs(cima), 1), (abs(baixo + cima), 2))[1]
    return (-1.0 if reta == 1 else 1.0) * q.R[:, 2], gl._meio_em(q, s), Medida.variavel(  # noqa: SLF001
        q.nome, 1000 * (b - a), cima - baixo, lt.NENHUMA if reta == 2 else lt.CIMA)


def _sem_bloco(pilar, pe, todas) -> str:
    """Por que o pé não é placa de base sobre concreto no solo; vazio quando é."""
    nasce = getattr(pilar, "nasce_em", "")            # a barra que chega à fundação não tem
    if nasce in ("Viga", "Laje"):
        return f"nasce em {nasce.lower()}: a calculadora só tem base sobre bloco de concreto"
    if nasce == APOIOS_PILAR[3] and any(t == ps.PILAR and p is not pilar and _termina_em(gl._LIDAS.por_id.get(i) or (), pe)  # noqa: SLF001
                                        for i, (t, p) in todas.items()):
        return "nasce em outro pilar: a calculadora só tem base sobre bloco de concreto"
    return ""


def _termina_em(lidas, pe) -> bool:
    return any(math.dist(p, pe) < 0.5 and n[2] > 0.9 for q in lidas for p, n in gl._pontas(q))  # noqa: SLF001


PILAR_SEGUE = 2000.0            # mm acima da viga: daí em diante o pilar conta como o que segue, porque vai a outro nível
MESMO_PILAR = 10.0              # mm: até aí as faces do pilar que nasce em cima são as do de baixo


def fim_do_pilar(dos, lado: dict | None = None, dif: DoisLados | None = None) -> float | None:
    """`Parametros.fim_do_pilar` do detalhe destes lugares, do topo da viga do lado 0. O pilar que acaba mais baixo manda: o que serve a ele serve aos outros."""
    desce = dif.desniveis if dif is not None and lado else (0.0, 0.0)
    return min((x.fim_do_pilar - (desce[lado[x.pecas]] - desce[0] if lado else 0.0) for x in dos if x.fim_do_pilar is not None), default=None)


def _de_cinco(fim: float, menor: float | None = None) -> float:
    fim = 5.0 * math.floor((fim + 0.5) / 5) + 0.0
    return fim if menor is None else max(fim, menor)


def _sobra(perfil: str, fim: float, cresce: bool) -> float:
    """A sobra do apoio acima da chapa de nó. O trecho da análise não passa de duas alturas dele: daí em diante a conta é a mesma, e a sobra fica nisso."""
    return min(_de_cinco(fim, gl.SOBRA_NO_TOPO if cresce else None), 5.0 * math.ceil(2 * _maior_medida(perfil) / 5))


def sobra_dos(lugares, p: lt.Parametros) -> float | None:
    """`Parametros.fim_do_pilar` do nó de treliça `p` nestes lugares, com a chapa de `p`: o apoio que acaba mais baixo manda."""
    if all(x.acima_do_no is None for x in lugares):
        return None
    cantos = lt.cantos_da_chapa(replace(p, fim_do_pilar=None))
    return min(s for x in lugares if (s := x.sobra(cantos)) is not None)


def _maior_medida(perfil: str) -> float:
    q = pf.perfil(perfil)
    return max(q.h, q.b)


def _ate_o_fim(e, pilar: str) -> float | None:
    """mm, do topo da viga ao fim do pilar, de 5 em 5 e para baixo; nada quando ele vai a outro nível. Sobe do lance em que a viga chega, de peça em peça,
    enquanto a de cima continua a de baixo."""
    lidas = getattr(gl._LIDAS, "por_id", None) or {}  # noqa: SLF001
    subindo = lambda q: _subindo(q, e.Z)  # noqa: E731
    nivel = float(e.o @ e.Z)
    lance = max((q for q in lidas.get(pilar, ()) if float(subindo(q)[0][0] @ e.Z) <= nivel), key=lambda q: float(subindo(q)[0][0] @ e.Z), default=None)
    if lance is None:
        return None
    alto = e.faces(0.0)[1] if e.mesas else 500 * secao(e.q.nome).h
    fim = _de_peca_em_peca(lidas, lance, e.Z, float(e.o @ e.Z) + alto / 1000)
    return None if fim is None else _de_cinco(fim)


def _subindo(q, Z) -> list:
    return sorted(gl._pontas(q), key=lambda x: float(x[0] @ Z))  # noqa: SLF001


def _de_peca_em_peca(lidas, lance, Z, nivel: float) -> float | None:
    """mm, do `nivel` (m, em Z) ao fim da coluna de que `lance` é um pedaço; nada quando ela vai a outro nível."""
    while True:
        ponta = _subindo(lance, Z)[1][0]
        fim = 1000 * (float(ponta @ Z) - nivel)
        if fim >= PILAR_SEGUE:
            return None
        # só a que sobe mais que a de agora: a peça curta, com o pé e a ponta perto do encontro, não volta à de baixo
        acima = [(z, q) for qs in lidas.values() for q in qs if (z := float(_subindo(q, Z)[1][0] @ Z)) > float(ponta @ Z) + 0.001 and _continua(lance, q, Z)]
        segue = max(acima, key=lambda x: x[0])[1] if acima else None
        if segue is None:
            return fim
        lance = segue


def _continua(q, r, sobe) -> bool:
    """Se a peça `r` começa onde o pilar `q` acaba, com as mesas e a alma no mesmo plano: é o que há atrás dos parafusos."""
    (ponta, sai), (p, desce) = (max(gl._pontas(q), key=lambda x: float(x[0] @ sobe)), min(gl._pontas(r), key=lambda x: float(x[0] @ sobe)))  # noqa: SLF001
    if math.dist(p, ponta) > 0.1 or float(sai @ desce) > -math.cos(TORTA) or abs(float(q.R[:, 2] @ r.R[:, 2])) < math.cos(TORTA):
        return False
    a, b, h = pf.perfil(q.nome), pf.perfil(r.nome), q.R[:, 2]
    faces = [sorted(float((c + v * x.R[:, 2]) @ h) for v in gl._faces_em(x, float((c - x.origem) @ x.R[:, 0]))) for x, c in ((q, ponta), (r, p))]  # noqa: SLF001
    fora = max(abs(float((p - ponta) @ q.R[:, 1])), *(abs(x - y) for x, y in zip(*faces)))
    return a.forma == b.forma and 1000 * fora <= MESMO_PILAR and b.b >= a.b - 2 * MESMO_PILAR


def _na_face(edificio, todas, i: str, j: str) -> Lugar | None:
    try:
        es = gl._encontros(_obra(edificio, lgm.TOPO, (i, j)), i, j, ler=True)  # noqa: SLF001
    except lgm.LigacaoInvalida:
        return None
    e = es[0]
    viga, apoio = e.q.nome, e.w.nome
    na_mesa = {bool(gl._extensao(x.w, x, x.X)[1] <= 1.0) for x in es}  # noqa: SLF001
    baixos = tuple(float(x.X @ x.w.R[:, 2]) < 0 for x in es) if pf.perfil(apoio).mesas else (False,)
    em_pe = {x.em_pe for x in es}
    tem_viga = _de_i(viga) or pf.perfil(viga).forma in ("T", *ut.TIPOS_DA_VIGA)
    no = lgp.VIGA if True not in em_pe else lgp.MESA if na_mesa == {True} else lgp.ALMA
    medidas, tortas = (), [abs(x.tan) for x in es]
    # a viga inclinada tem a dela na calculadora: a de perfil I de altura constante, na alma da viga de apoio (D-4373) ou no pilar a prumo (D-4376)
    sobem = [round(x.tan, 5) if abs(x.tan) > TORTA and (no != lgp.MESA or abs(float(x.w.R[2, 0])) > math.cos(TORTA)) and _de_i(viga) and _de_i(apoio) and not x.mesas else 0.0 for x in es]
    if tem_viga and not _de_u(viga) and _de_i(apoio) and (e.mesas or e.apoio is not None):
        lidas = [_da_viga(x) for x in es]
        medidas, tortas = (lidas[0][0], _do_apoio(e)), [t for _m, t in lidas]
        viga, apoio = (m.perfil for m in medidas)
    if any(sobem):
        lidas = [(Medida(viga, sobe=s), 0.0 if s else t) for s, t in zip(sobem, tortas)]
        medidas, tortas = (lidas[0][0], _do_apoio(e)), [t for _m, t in lidas]
    niveis = [_topo_do_apoio(x) - (x.h or Medida(viga, sobe=s).h) / 2 for x, s in zip(es, sobem)] if no == lgp.VIGA and tem_viga else [0.0]
    if not tem_viga:
        motivo = f"{viga}: a calculadora só tem viga de perfil I, H, U, T ou tubo"
    elif not _de_i(apoio):
        motivo = f"{'viga de apoio' if no == lgp.VIGA else 'pilar'} {apoio}: a calculadora só tem apoio de perfil I ou H"
    elif no != lgp.VIGA and True in na_mesa and e.apoio is not None:
        motivo = f"o pilar {apoio} tem altura variável: ligue a viga na mesa dele com o joelho de pórtico"
    elif len(em_pe) > 1 or len(na_mesa) > 1 or max(niveis) - min(niveis) > 1000 * MESMO_NIVEL:
        motivo = "chega a lugares diferentes do mesmo apoio"
    elif no == lgp.VIGA and na_mesa == {True}:
        motivo = "não chega à alma da viga de apoio"
    elif medidas and any((m.difere(medidas[0], "") or _do_apoio(x).difere(medidas[1], "")) for x, (m, _t) in zip(es, lidas)):
        motivo = f"as pontas da viga chegam ao apoio com {'inclinações' if any(sobem) else 'alturas'} diferentes"
    elif max(tortas) > TORTA:
        motivo = f"chega inclinada {'à viga de apoio' if no == lgp.VIGA else 'ao pilar'}"
    elif no != lgp.MESA and any(abs(float(x.w.R[:, 0] @ (x.Z if x.em_pe else x.Y))) < math.cos(TORTA) for x in es):
        motivo = "o apoio é inclinado"
    else:
        motivo = "" if (cabe := cabem(no, *(medidas or (Medida(viga), Medida(apoio))), float(round(niveis[0]))))[0] else cabe[1]
    pontas = tuple(_na_ponta_da_viga(i, x, s) for x, s in zip(es, sobem))
    de_baixo, duas = no == lgp.MESA and all(baixos), no == lgp.MESA and len(set(baixos)) > 1
    return Lugar((i, j), "" if motivo else no, _t(e.o), (viga, apoio), pontas, motivo, float(round(niveis[0])), forma=2 if duas else int(de_baixo), medidas=medidas,
                 mesa_de_baixo=de_baixo, baixos=baixos if duas else (),
                 fim_do_pilar=None if motivo or no == lgp.VIGA else min((f for x in es if (f := _ate_o_fim(x, j)) is not None), default=None))


def _topo_do_apoio(e) -> float:
    """mm, da face de cima da viga de apoio à linha da que chega; na altura variável, na seção em que ela chega."""
    if e.apoio is None:
        return gl._extensao(e.w, e, e.Z)[1]  # noqa: SLF001
    q, s = e.apoio, float(e.apoio.local(e.o)[0])
    return max(1000 * float((q.origem + s * q.R[:, 0] + v * q.R[:, 2] - e.o) @ e.Z) for v in gl._faces_em(q, s))  # noqa: SLF001


def _reta(baixo: float, cima: float) -> tuple[str, float]:
    """(a mesa que segue reta, a tangente que falta para ela ser reta), do que cada mesa sobe por metro saindo da ligação."""
    cone, erros = cima - baixo, {}
    for reta in lt.RETAS:
        q = lt.cunha(0.0, cone, reta)
        erros[reta] = abs(cima - q.sobe_cima)            # a outra mesa erra o mesmo: a diferença entre as duas é o cone
    reta = min(erros, key=erros.get)
    return reta, erros[reta]


def _da_viga(e) -> tuple[Medida, float]:
    """(a viga como a calculadora a lê, quanto ela chega torta)."""
    if not e.mesas:
        return Medida(e.q.nome), abs(e.tan)
    reta, torta = _reta(*e.mesas)
    return Medida.variavel(e.q.nome, e.h, e.mesas[1] - e.mesas[0], reta), torta


def _do_apoio(e) -> Medida:
    """O apoio na seção em que a viga chega. O sentido em que ele se abre não muda a ligação."""
    if e.apoio is None:
        return Medida(e.w.nome)
    q, s = e.apoio, float(e.apoio.local(e.o)[0])
    (a, b), (c, d), (g, h) = (gl._faces_em(q, x) for x in (s, q.s0, q.s1))  # noqa: SLF001
    return Medida.variavel(q.nome, 1000 * (b - a), -abs((h - g) - (d - c)) / (q.s1 - q.s0))


def tipos_para(no: str, viga: str, inclinada: bool = False) -> tuple[str, ...]:
    """Os tipos que a calculadora trata neste nó com esta viga, a começar pelo de partida: a de perfil U e o tubo têm os deles (D-3521 e D-4370), e a inclinada só
    tem a chapa de topo (D-4371) e, no pilar, também a soldada (D-4376)."""
    if inclinada:
        return tuple(t for t in TIPOS_DO_NO[no] if no in vi.ONDE.get(t, ()))
    forma = pf.perfil(viga).forma if no in lgp.NO_APOIO and viga else ""
    return tuple(t for t in ut.TIPOS_DA_VIGA[forma] if t in TIPOS_DO_NO[no]) if forma in ut.TIPOS_DA_VIGA else TIPOS_DO_NO[no]


@lru_cache(maxsize=4096)
def cabem(no: str, viga: Medida, apoio: Medida, desnivel: float) -> tuple[tuple[str, ...], str]:
    """(os tipos de ligação que se montam com as medidas usuais, o motivo quando nenhum serve). Na mesa do pilar todos começam, com viga I que não se inclina."""
    if no == lgp.MESA and not viga.sobe and pf.perfil(viga.perfil).forma not in ut.TIPOS_DA_VIGA:
        return TIPOS_DO_NO[no], ""
    servem, motivo = [], ""
    for tipo in tipos_para(no, viga.perfil, bool(viga.sobe)):
        try:
            p = lt.sugerir(tipo, viga.barra("Viga", SO_FORMA), apoio.barra("Pilar", SO_FORMA), apoio=no, desnivel=desnivel)
            lt.montar(replace(p, casos={"": (0.0,) * 6}))
            servem.append(tipo)
        except lmef.LigacaoInvalida as erro:
            motivo = motivo if motivo and _de_u(viga.perfil) else str(erro)                   # na U, o do tipo de partida
    return tuple(servem), motivo


pf.ao_mudar(cabem.cache_clear)


def _emenda(edificio, i: str, j: str) -> Lugar | None:
    try:
        obra = _obra(edificio, lgm.EMENDA_TOPO, (i, j))
    except lgm.LigacaoInvalida:                      # a dupla cantoneira não tem emenda
        return None
    pontas = {k: np.array([gl._meio_em(q, float(q.local(p)[0])) for q, p, _n in obra.pontas(k)]) for k in (i, j)}  # noqa: SLF001
    if np.min(np.linalg.norm(pontas[i][:, None] - pontas[j][None], axis=2)) > 0.10:
        return None
    try:
        ms = gl._emendas(obra, {"posicao": None}, gl.Feito())  # noqa: SLF001
    except lgm.LigacaoInvalida:
        return None
    if any(m.variavel for m in ms):
        return _emenda_variavel(i, j, ms)
    a, b = ms[0].a.nome, ms[0].b.nome
    motivo = "" if a == b and _de_i(a) and abs(ms[0].X[2]) < TORTA else \
        "emenda de perfis diferentes" if a != b else f"emenda de {a}: a calculadora só tem perfil I ou H na horizontal"
    return Lugar((i, j), "" if motivo else lgp.EMENDA, _t(ms[0].o), (a, ""), tuple(_ponta(j, m.o, m.X, m.Z) for m in ms), motivo)


def _emenda_variavel(i: str, j: str, ms) -> Lugar:
    """A emenda em que alguma das duas vigas tem altura variável (AS.4j): pode ser inclinada, porque a calculadora corre ao longo dela."""
    lidas = [_lados_da_emenda(m) for m in ms]
    (viga, medida, torta), (outra, da_outra, torta_outra) = lidas[0]
    p, q = pf.perfil(viga.nome), pf.perfil(outra.nome)
    cone_outro = None if abs(medida.cone + da_outra.cone) <= lt.QUEBRA_NA_TALA else round(da_outra.cone, 5)
    (a0, a1), (b0, b1) = (ms[0].retas(x)[0] for x in (viga, outra))
    motivo = ""
    if q.forma != "I" or ve.CRITERIO_DO_ACO[p.familia] != ve.CRITERIO_DO_ACO[q.familia] or max(abs(p.b - q.b), abs(p.tw - q.tw), abs(p.tf - q.tf)) > 0.05:
        motivo = "emenda de perfis diferentes"
    elif max(abs(a0 - b0), abs(a1 - b1)) > MESMAS["altura"]:
        motivo = "as duas vigas não têm a mesma altura na emenda"
    elif abs(ms[0].X[2]) > math.sin(gp.EM_PE):
        motivo = f"emenda de {medida.perfil}: a calculadora só tem a de viga"
    elif max(torta, torta_outra) > TORTA:
        motivo = "as mesas das duas vigas não seguem como na calculadora: nas duas, a mesma mesa tem de ser reta"
    elif any(m.difere(medida, "") or n.difere(da_outra, "") for (_v, m, _t), (_o, n, _s) in lidas[1:]):
        motivo = "o encontro das duas peças não é igual em todos os pavimentos"
    pontas = tuple(_ponta(j if v is m.b else i, m.o, m.X if v is m.b else -m.X, m.Z) for m, ((v, *_r), _o) in zip(ms, lidas))
    return Lugar((i, j), "" if motivo else lgp.EMENDA, _t(ms[0].o), (medida.perfil, ""), pontas, motivo, medidas=(medida, Medida("")), cone_outro=cone_outro)


def _lados_da_emenda(m) -> list[tuple]:
    """[(prisma, medida saindo da emenda, quanto a mesa reta foge da reta)] dos dois lados. O primeiro é a viga da calculadora: de altura variável e, das
    duas, a que mais se estreita, para as emendas de um lado e do outro do galpão serem o mesmo detalhe."""
    lidos = []
    for q, sentido in ((m.a, -1.0), (m.b, 1.0)):
        (baixo, cima), (tb, tc) = m.retas(q)
        lidos.append((q, cima - baixo, sentido * tb, sentido * tc))
    lidos.sort(key=lambda t: (not t[0].secao1, t[3] - t[2]))
    reta, _torta = _reta(*lidos[0][2:])
    if abs(lidos[1][3] - lidos[1][2]) > abs(lidos[0][3] - lidos[0][2]):          # quem mais se abre diz melhor qual é a reta
        reta, _torta = _reta(*lidos[1][2:])
    saida = []
    for q, h, tb, tc in lidos:
        medida = Medida.variavel(q.nome, h, tc - tb, reta) if q.secao1 else Medida(q.nome)
        saida.append((q, medida, abs(tc - lt.cunha(0.0, tc - tb, reta).sobe_cima)))
    return saida


# --- os nós de treliça (MET.29h, D-3267) --------------------------------------------------------------------------------------
def _nos_de_trelica(edificio, todas, lidas, ids) -> list[Lugar]:
    """As cantoneiras e os perfis U, simples ou duplos, e os tubos que se encontram no eixo de um perfil I, de um tubo ou de um banzo de dois perfis, do mesmo
    lado dele: uma chapa de nó para cada lado."""
    pontas = [x for i in ids if todas[i][0] == ps.BARRA for x in _pontas_da_barra(i, todas[i][1], lidas[i])]
    quebras = _onde_o_banzo_quebra(todas, pontas, [q for i in ids if todas[i][0] != ps.CHAPA for q in lidas[i]])
    apoios = [(j, q) for j in ids if todas[j][0] != ps.CHAPA for q in lidas[j] if _de_i(q.nome) or _de_tubo(q.nome) or _dupla(q.nome)]
    das_barras = [x for x in pontas if pf.perfil(x[1].nome).forma in DE_TRELICA and
                  (len(lidas[x[0]]) == na_calculadora(x[1].nome)[1] or getattr(todas[x[0]][1], "flecha", 0.0))]
    if not das_barras or not apoios:
        return []
    o, a, s0, s1 = (np.array(v) for v in zip(*((q.origem, q.R[:, 0], q.s0, q.s1) for _j, q in apoios)))
    grupos: list[tuple[str, object, np.ndarray, np.ndarray, list]] = []          # apoio, o prisma dele, o nó, para onde saem as barras e as barras
    for i, q, p, dentro in das_barras:
        s = ((p - o) * a).sum(axis=1)
        longe = np.linalg.norm(p - o - s[:, None] * a, axis=1)
        for k in np.nonzero((longe < NO_MESMO_PONTO) & (s > s0 - NO_MESMO_PONTO) & (s < s1 + NO_MESMO_PONTO))[0]:
            j, w = apoios[k]
            if j == i or _dupla(w.nome) and not s0[k] + SEGUE < s[k] < s1[k] - SEGUE:
                continue
            eixo = a[k]
            if getattr(todas[j][1], "flecha", 0.0):          # AS.4q: o perfil curvo entra pela tangente em frente ao nó
                w = gl.em_frente(todas[j][1], w, p)
                eixo = w.R[:, 0]
            X = dentro - (dentro @ eixo) * eixo
            if np.linalg.norm(X) < math.cos(math.radians(85)):
                continue                             # segue ao longo dele: é emenda ou peça dobrada
            X = X / np.linalg.norm(X)
            meu = next((g for g in grupos if g[0] == j and math.dist(g[2], p) < NO_MESMO_PONTO and g[3] @ X > math.cos(TORTA)), None)
            if meu is None:
                grupos.append((j, w, p, X, [(i, q, dentro)]))
            elif all(i != b[0] for b in meu[4]):     # no encontro de dois lances do pilar o nó está nos dois
                meu[4].append((i, q, dentro))
    cantos = [(g, c) for g in grupos if (c := _canto(edificio, todas, lidas, pontas, *g)) is not None]
    grupos = [g for g in grupos if not any(g is h or g[0] == c.pecas[1] and math.dist(g[2], h[2]) < NO_MESMO_PONTO for h, c in cantos)]
    nas_quebras = [x for dois in quebras if (x := _na_quebra_do_banzo(edificio, todas, lidas, pontas, dois, das_barras)) is not None]
    # ali quem manda é o banzo: o tubo que chega à chapa dele não recebe outra
    grupos = [g for g in grupos if not any(g[0] in x.pecas and math.dist(g[2], x.ponto) < NO_MESMO_PONTO for x in nas_quebras)]
    grupos = [g for g in grupos if not _de_tubo(g[1].nome) or not _e_barra_de_outro(g, grupos)]
    # a barra de contraventamento ou a terça, fora do plano da treliça, não é a do outro lado
    dos_dois_lados = lambda g: _dupla(g[1].nome) and any(h[0] == g[0] and math.dist(h[2], g[2]) < NO_MESMO_PONTO and h[3] @ g[3] < -0.5 for h in grupos)  # noqa: E731
    return [c for _g, c in cantos] + nas_quebras + [_no_de_trelica(edificio, todas, lidas, pontas, *g, dos_dois_lados(g)) for g in grupos]


def _onde_o_banzo_quebra(todas, pontas, eixos) -> list[tuple]:
    """Os pares de pontas de dois banzos duplos de mesmo perfil que se encontram no nó, quase na mesma reta: na cumeeira, ou onde o banzo muda de inclinação. Num nó só, o
    par com a mesma função no modelo e, entre esses, o mais perto da reta, porque as diagonais podem ter o perfil do banzo. Onde uma das peças (`eixos`) passa inteira, é a ela que a chapa se prende."""
    duplas = [x for x in pontas if _dupla(x[1].nome)]
    pares = [(a, b) for k, a in enumerate(duplas) for b in duplas[k + 1:] if a[0] != b[0] and a[1].nome == b[1].nome and math.dist(a[2], b[2]) < NO_MESMO_PONTO
             and a[3] @ b[3] < -math.sin(math.radians(lt.ANGULO_DA_METADE[0]))]
    funcao = lambda x: getattr(todas[x[0]][1], "funcao", "")  # noqa: E731
    r = []
    for a, b in sorted(pares, key=lambda q: (funcao(q[0]) != funcao(q[1]), float(q[0][3] @ q[1][3]))):
        if not any(math.dist(a[2], q[0][2]) < NO_MESMO_PONTO for q in r) and not any(_passa_por(q, a[2]) for q in eixos):
            r.append((a, b))
    return r


def _passa_por(q, no) -> bool:
    """Se a peça segue para os dois lados do nó."""
    v = np.asarray(no) - q.origem
    s = float(v @ q.R[:, 0])
    return q.s0 + NO_CANTO < s < q.s1 - NO_CANTO and float(np.linalg.norm(v - s * q.R[:, 0])) < NO_CANTO


def _na_quebra_do_banzo(edificio, todas, lidas, pontas, dois, das_barras) -> Lugar | None:
    """O nó em que as duas metades do banzo acabam, com as barras do plano delas. Nada quando não chega nenhuma: é só emenda do banzo."""
    (i, q, no, _d), (j, *_resto) = dois
    lado = q.R[:, 2] if pf.perfil(q.nome).forma == "2L" else None                         # as mesas da dupla cantoneira ficam em cima
    vistos = []
    chegam = [(k, w, d) for k, w, p, d in das_barras if k not in (i, j) and math.dist(p, no) < NO_MESMO_PONTO and abs(float(d @ q.R[:, 1])) < TORTA]
    if not chegam:
        return None
    for a, b in (dois, dois[::-1]):                          # visto de cada metade: vale uma das duas, sempre a mesma
        X = -lado if lado is not None else sum(d for _k, _w, d in chegam)
        X = X - (X @ a[3]) * a[3]
        if np.linalg.norm(X) < 1e-6:
            return None
        Z = -a[3]
        X = X / np.linalg.norm(X)
        vistos.append((a, b, X, Z, _visto_do_no(X, Z, [(b[0], b[1], b[3]), *chegam])))
    a, b, X, Z, deles = max(vistos, key=lambda x: ([round(y.angulo) for _i, y, *_ in x[4]], tuple(np.round(x[3], 6))))
    quem, vistas, erros, dirs = zip(*deles)
    meus = {a[0], *quem}
    folgas = sorted({t for n in (a[1].nome, *(y.perfil for y in vistas)) if (t := na_calculadora(n)[2])})
    sobra = [n for n, _q, p, d in pontas if n not in meus and math.dist(p, no) < NO_CANTO and d @ X > 0.3]
    comp = lambda q: 1000 * (q.s1 - q.s0)  # noqa: E731
    if abs(float(X @ a[1].R[:, 2])) < math.cos(TORTA) or quem[0] != b[0]:
        motivo = f"{a[1].nome}: as barras não chegam no plano das costas {pf.DO_PAR[pf.perfil(a[1].nome).forma][1]}, entre as duas metades do banzo"
    elif sobra:
        motivo = f"{todas[sobra[0]][1].nome} chega ao mesmo canto: a calculadora só tem a chapa de nó presa num perfil"
    elif any(erros):
        motivo = next(e for e in erros if e)
    elif len(folgas) > 1:
        motivo = f"os perfis duplos do nó pedem chapas diferentes: {' e '.join(f'{t:g}' for t in folgas)} mm".replace(".", ",")
    else:
        motivo, pe = cabe_a_trelica(a[1].nome, lt.MESA, tuple(vistas), True)
        for k, n in enumerate(quem):
            motivo = motivo.replace(f"«{k}»", f"«{todas[n][1].nome}»")
        curta = next((x[0] for x, precisa in ((a, -pe[0]), (b, pe[1])) if precisa > comp(x[1]) + 1.0), None)
        if not motivo and curta is not None:
            motivo = f"a chapa de nó passaria da ponta de {todas[curta][1].nome}"
    Y = np.cross(Z, X)
    return Lugar((a[0], *quem), "" if motivo else lgp.TRELICA, _t(no), (" e ".join(dict.fromkeys(y.perfil for y in vistas)), a[1].nome),
                 tuple(_ponta(n, no, d, np.cross(d, Y)) for n, d in zip(quem, dirs)), motivo, barras=tuple(vistas), apoio=lt.MESA, banzo_acaba=True)


def _pontas_da_barra(i: str, b, prismas) -> list[tuple]:
    """[(barra, o prisma dela, a ponta, a direção para dentro)]. No perfil curvo, a direção é a da tangente onde ele cobre a chapa (AS.4r)."""
    if not getattr(b, "flecha", 0.0):
        return [(i, q, p, -n) for q in prismas[:1] for p, n in gl._pontas(q)]  # noqa: SLF001
    pontas = bm.eixo_montado(b)
    qs = [gl.na_ponta(b, prismas[0], k) for k in (0, 1)]
    return [(i, q, np.array(p), s * q.R[:, 0]) for q, p, s in zip(qs, pontas, (1.0, -1.0))]


def _e_barra_de_outro(g, grupos) -> bool:
    """Se o tubo que serviria de apoio ao grupo é, no mesmo nó, barra de quem manda nele: o que passa inteiro, depois o maior."""
    def manda(h) -> tuple:
        o, a = h[1].origem, h[1].R[:, 0]
        p, s = pf.perfil(h[1].nome), float((h[2] - o) @ a)
        return h[1].s0 + SEGUE < s < h[1].s1 - SEGUE, max(p.h, p.b), h[0]
    return any(h[0] != g[0] and math.dist(h[2], g[2]) < NO_MESMO_PONTO and any(b[0] == g[0] for b in h[4]) and manda(h) > manda(g) for h in grupos)


def _de_tubo(nome: str) -> bool:
    return pf.perfil(nome).forma in lt.TUBOS


def _dupla(nome: str) -> bool:
    return pf.perfil(nome).forma in pf.DE_COSTAS


def _no_de_trelica(edificio, todas, lidas, pontas, j: str, w, no, X, barras, dos_dois_lados: bool = False) -> Lugar:
    """`dos_dois_lados`: chegam barras também do outro lado do banzo duplo, e a chapa entre os perfis dele seria a mesma."""
    subir = w.R[:, 0] if tuple(np.round(w.R[:, 0][::-1], 6)) > (0.0, 0.0, 0.0) else -w.R[:, 0]
    # o apoio que acaba logo acima da chapa é visto em pé; nos outros, de cabeça para baixo é o mesmo nó: vale um dos dois, sempre o mesmo
    acaba = gl.acaba_no_banzo(edificio, todas, j, w, [i for i, *_ in barras], no)
    curvo, chega_curva = getattr(todas[j][1], "flecha", 0.0), any(getattr(todas[i][1], "flecha", 0.0) for i, *_ in barras)
    em_pe = subir if subir[2] > 0 else -subir
    # o topo do apoio em pé, medido no modelo; o do que recebe o banzo curvo e não é perfil I fica como na D-4060
    acima = None if abs(float(em_pe[2])) <= gl.EM_PE or _dupla(w.nome) or curvo or chega_curva and pf.perfil(w.nome).forma != "I" else _de_peca_em_peca(lidas, w, em_pe, float(np.array(no) @ em_pe))
    sentidos = (em_pe,) if acima is not None else (subir, -subir)
    Z, deles = max(((Z, _visto_do_no(X, Z, barras)) for Z in sentidos), key=lambda x: [round(b.angulo) for _i, b, *_ in x[1]])
    quem, vistas, erros, dirs = zip(*deles)
    na_mesa, na_alma = abs(float(X @ w.R[:, 2])) > math.cos(TORTA), abs(float(X @ w.R[:, 1])) > math.cos(TORTA)
    do_apoio = pf.perfil(w.nome)
    if do_apoio.forma == "TC" or do_apoio.forma == "TR" and do_apoio.h == do_apoio.b and na_alma:         # todas as faces são iguais
        na_mesa = True
    apoio = lt.MESA if na_mesa else lt.ALMA
    no_canto = _chegam_junto(todas, lidas, pontas, no, X, {j, *(i for i, *_ in barras)})
    if getattr(todas[j][1], "flecha", 0.0) and any(math.dist(p, no) < NO_CANTO for p in bm.eixo_montado(todas[j][1])):   # o banzo curvo que acaba no pilar (D-4060)
        no_canto += [i for i, qs in lidas.items() if i in todas and todas[i][0] == ps.PILAR for q in qs if gl._da_reta(q, no) < NO_CANTO]  # noqa: SLF001
    folgas = sorted({t for q in (w.nome, *(b.perfil for b in vistas)) if (t := na_calculadora(q)[2])})
    if _dupla(w.nome) and not na_mesa:
        motivo = f"{w.nome}: as barras não chegam no plano das costas {pf.DO_PAR[pf.perfil(w.nome).forma][1]}"
    elif pf.perfil(w.nome).forma == "2L" and X @ w.R[:, 2] > 0:
        motivo = f"{w.nome}: as barras chegam pelo lado das mesas do banzo, e a calculadora as espera do outro lado"
    elif dos_dois_lados:
        motivo = f"{w.nome}: chegam barras dos dois lados do banzo, e a calculadora só tem a chapa de nó de um lado"
    elif not (na_mesa or na_alma):
        motivo = f"as barras chegam inclinadas em relação {'às faces' if _de_tubo(w.nome) else 'à alma'} do apoio"
    elif no_canto:
        motivo = f"{todas[no_canto[0]][1].nome} chega ao mesmo canto: a calculadora só tem a chapa de nó presa num perfil"
    elif any(erros):
        motivo = next(e for e in erros if e)
    elif len(folgas) > 1:
        motivo = f"os perfis duplos do nó pedem chapas diferentes: {' e '.join(f'{t:g}' for t in folgas)} mm".replace(".", ",")
    else:
        motivo, pe = cabe_a_trelica(w.nome, apoio, tuple(vistas))
        for k, i in enumerate(quem):
            motivo = motivo.replace(f"«{k}»", f"«{todas[i][1].nome}»")
        z = [1000 * float((p - no) @ Z) for q in lidas[j] if abs(float(q.R[:, 0] @ Z)) > 0.9999 for p, _n in gl._pontas(q)]  # noqa: SLF001
        if getattr(todas[j][1], "flecha", 0.0):              # as pontas do arco, medidas nele
            z = [1000 * s * (1 if Z @ w.R[:, 0] > 0 else -1) for s in (w.s0, w.s1)]
        if any(getattr(todas[i][1], "flecha", 0.0) for i in quem) and abs(float(w.R[2, 0])) > gl.EM_PE and not gl.segue_no_topo(edificio, todas, j, w):
            z += [math.copysign(1000 * gl.ALEM, Z[2]) + (max if Z[2] > 0 else min)(z)]                 # para cima, o montante ou o pilar cresce até cobrir a chapa (AS.4r)
        elif acaba:
            z.append(max(z) + 1000 * gl.ALEM)
        elif acima is not None:
            z = [min(z), acima]
        if not motivo and (pe[0] < min(z) - 1.0 or pe[1] > max(z) + 1.0):
            motivo = f"a chapa de nó passaria da ponta de {todas[j][1].nome}"
            if any(getattr(todas[i][1], "funcao", "").startswith("Banzo") for i in quem) and todas[j][0] == ps.BARRA and not _em_cima_de_barra(todas, no) and abs(float(w.R[2, 0])) > gl.EM_PE and (pe[0] < min(z) - 1.0) == (Z[2] > 0):
                motivo += ": no lugar deste montante, leve o pilar até o banzo de cima"
    perfis = " e ".join(dict.fromkeys(b.perfil for b in vistas)), w.nome
    fim = None
    if not motivo and acima is not None:
        acaba = acaba or chega_curva and not gl.segue_no_topo(edificio, todas, j, w)
        fim = _sobra(w.nome, acima - _topo_da_chapa(w.nome, apoio, tuple(vistas)), acaba)
        motivo = f"a chapa de nó passaria da ponta de {todas[j][1].nome}" if fim < 0 else cabe_a_trelica(w.nome, apoio, tuple(vistas), fim=fim)[0]
    Y = np.cross(Z, X)
    return Lugar((j, *quem), "" if motivo else lgp.TRELICA, _t(no), perfis, tuple(_ponta(i, no, d, np.cross(d, Y)) for i, d in zip(quem, dirs)), motivo,
                 barras=tuple(vistas), apoio=apoio, fim_do_pilar=None if motivo else fim, acima_do_no=acima, cresce=acaba)


def _em_cima_de_barra(todas, no) -> bool:
    """Se outra barra a prumo sobe até o nó: ali quem está embaixo não é o pilar."""
    return any(math.dist(p, no) < gl.ALEM and p[2] - q[2] > gl.EM_PE * math.dist(p, q) for t, o in todas.values() if t == ps.BARRA
               for p, q in ((o.inicio, o.fim), (o.fim, o.inicio)))


def _chegam_junto(todas, lidas, pontas, no, X, meus: set[str]) -> list[str]:
    """As outras peças que chegam ao mesmo lado do apoio, junto do nó."""
    saida = [i for i, _q, p, dentro in pontas if i not in meus and math.dist(p, no) < NO_CANTO and dentro @ X > 0.3]
    return saida + [i for i, qs in lidas.items() if i in todas and todas[i][0] == ps.VIGA and i not in meus for q in qs for p, n in gl._pontas(q)  # noqa: SLF001
                    if math.dist(p, no) < NO_CANTO and -n @ X > 0.3]


def _canto(edificio, todas, lidas, pontas, j: str, w, no, X, barras) -> Lugar | None:
    """AS.4t: o canto do banzo curvo em perfil I com o montante ou pilar `j` e as `barras` do mesmo lado: a chapa de topo e a de nó numa conta só (D-4063). None quando
    não é um canto destes."""
    banzo = next((i for i, q, p, dentro in pontas if i != j and getattr(todas[i][1], "flecha", 0.0) and _de_i(q.nome) and math.dist(p, no) < NO_MESMO_PONTO and dentro @ X > 0.3), None)
    if banzo is None or not _de_i(w.nome) or abs(float(w.R[2, 0])) < math.cos(TORTA):
        return None
    try:
        e = min(gl._encontros(_obra(edificio, lgm.TOPO, (banzo, j)), banzo, j), key=lambda e: math.dist(e.o, no))  # noqa: SLF001
    except lgm.LigacaoInvalida:
        return None
    sobe = np.array([0.0, 0.0, 1.0])
    angulo = math.copysign(math.degrees(math.atan(e.tan)), e.tan * float(e.Z @ sobe))
    quem, vistas, erros, dirs = zip(*_visto_do_no(e.X, sobe, barras))
    perfis, nome = (e.q.nome, w.nome), lambda i: todas[i][1].nome
    junto = _chegam_junto(todas, lidas, pontas, no, X, {j, banzo, *quem})
    folgas = sorted({t for b in vistas if (t := na_calculadora(b.perfil)[2])})
    alto = max(float(p[2]) for q in lidas[j] for p, _n in gl._pontas(q)) - no[2]  # noqa: SLF001
    if pf.medidas_do_variavel(w.nome) or pf.medidas_do_variavel(e.q.nome):
        motivo = "o canto da treliça não aceita perfil de altura variável"
    elif gl._extensao(e.w, e, e.X)[1] > 1.0:  # noqa: SLF001
        motivo = f"{nome(banzo)} chega à alma de {nome(j)}: gire o apoio, porque o canto da calculadora é na mesa dele"
    elif junto:
        motivo = f"{nome(junto[0])} chega ao mesmo canto: a calculadora só tem o banzo e as barras da chapa de nó"
    elif any(erros):
        motivo = next(x for x in erros if x)
    elif len(folgas) > 1:
        motivo = f"os perfis duplos do nó pedem chapas diferentes: {' e '.join(f'{t:g}' for t in folgas)} mm".replace(".", ",")
    else:
        motivo, (pe, topo) = cabe_o_canto(*perfis, round(angulo, 2), tuple(vistas))
        for k, i in enumerate(quem):
            motivo = motivo.replace(f"«{k}»", f"«{nome(i)}»")
        if not motivo and (1000 * alto > topo + SEGUE_ACIMA or gl.segue_no_topo(edificio, todas, j, max(lidas[j], key=lambda q: max(p[2] for p, _n in gl._pontas(q))))):  # noqa: SLF001
            motivo = f"{nome(j)} segue acima do canto: a calculadora só tem o apoio que termina nele"
        if not motivo and pe < 1000 * (min(float(p[2]) for q in lidas[j] for p, _n in gl._pontas(q)) - no[2]) - 1.0:  # noqa: SLF001
            motivo = f"a chapa de nó passaria da ponta de {nome(j)}"
    a = math.radians(angulo)
    u, n = math.cos(a) * e.X + math.sin(a) * sobe, math.cos(a) * sobe - math.sin(a) * e.X
    Y = np.cross(sobe, e.X)
    return Lugar((j, banzo, *quem), "" if motivo else lgp.CANTO, _t(no), perfis, (_ponta(banzo, e.o, u, n), *(_ponta(i, no, d, np.cross(d, Y)) for i, d in zip(quem, dirs))), motivo,
                 barras=tuple(vistas), apoio=lt.MESA, angulo=round(angulo, 2) + 0.0)


def _sozinho(x: Lugar, outros, nos) -> Lugar:
    """O canto com viga, banzo ou diagonal do outro lado do mesmo trecho do apoio fica para depois: as duas dividem o painel da alma dele, e a calculadora tem uma."""
    if x.no != lgp.CANTO:
        return x
    p = x.pontas[0]
    la = [q for y in outros if len(y.pecas) == 2 and y.pecas[1] == x.pecas[0] for q in y.pontas] + [q for y in nos if y is not x and y.pecas[0] == x.pecas[0] for q in y.pontas]
    if any(abs(p.o[2] - q.o[2]) < MESMO_PAINEL and math.dist(p.o, q.o) < 2.0 and np.dot(p.X, q.X) < -0.5 for q in la):
        return replace(x, no="", motivo="há outra barra do outro lado do apoio: o canto da calculadora só tem um lado")
    return x


def _virado(x: Lugar) -> Lugar:
    """O mesmo nó visto de cabeça para baixo, como o `lt.Parametros` equivalente. No banzo que acaba nele, visto da outra metade."""
    ultima = next((b.atras for b in reversed(x.barras) if b.pecas == 1), False)
    barras = [BarraDoNo(b.perfil, -b.angulo + 0.0, b.vira if (f := pf.perfil(b.perfil).forma) in lt.TUBOS else f in ("L", "2L") and not b.vira, b.pecas == 1 and b.atras != ultima) for b in reversed(x.barras)]
    pontas = tuple(Ponta(p.peca, p.o, p.X, tuple(-c for c in p.Y), tuple(-c for c in p.Z)) for p in reversed(x.pontas))
    if x.banzo_acaba:
        # a outra metade, que era a primeira, passa a apoio, e a que era apoio, a primeira: os ângulos contam dela
        a, minha, outra = x.barras[0].angulo, x.barras[0], x.pontas[0]
        d = -(math.sin(math.radians(a)) * np.array(outra.X) + math.cos(math.radians(a)) * np.array(outra.Z))          # do nó para dentro da metade de baixo
        barras = [minha, *(replace(b, angulo=round(b.angulo + a - 90, 2) + 0.0) for b in barras[:-1])]
        Y = np.array(outra.Y)
        pontas = (Ponta(x.pecas[0], outra.o, tuple(map(float, d)), tuple(-c for c in outra.Y), tuple(map(float, np.cross(d, -Y)))), *pontas[:-1])
        return replace(x, pecas=(x.pecas[1], x.pecas[0], *reversed(x.pecas[2:])), perfis=(" e ".join(dict.fromkeys(b.perfil for b in barras)), x.perfis[1]), pontas=pontas, barras=tuple(barras))
    return replace(x, pecas=(x.pecas[0], *reversed(x.pecas[1:])), perfis=(" e ".join(dict.fromkeys(b.perfil for b in barras)), x.perfis[1]), pontas=pontas, barras=tuple(barras))


def mesmas_barras(a: Lugar, b: Lugar) -> bool:
    """Se o nó de treliça é o mesmo, com os ângulos a até `MESMO_ANGULO`; nos outros, se os perfis são os mesmos."""
    sem_angulo = lambda x: (x.perfis, x.apoio, x.banzo_acaba, x.o_fim if x.barras else None, [(q.perfil, q.vira, q.atras) for q in x.barras])  # noqa: E731
    return sem_angulo(a) == sem_angulo(b) and abs(a.angulo - b.angulo) <= MESMO_ANGULO and all(abs(p.angulo - q.angulo) <= MESMO_ANGULO for p, q in zip(a.barras, b.barras))


def _visto_do_no(X, Z, barras) -> list[tuple[str, BarraDoNo, str, np.ndarray]]:
    """(barra, como a calculadora a conta, por que não a trata, direção), de cima para baixo. A calculadora põe a chapa no plano XZ."""
    Y, saida = np.cross(Z, X), []
    for i, q, d in barras:
        ang = math.degrees(math.atan2(float(d @ Z), float(d @ X)))
        n = math.cos(math.radians(ang)) * Z - math.sin(math.radians(ang)) * X
        u, v, forma = q.R[:, 1], q.R[:, 2], pf.perfil(q.nome).forma
        encosta, outro = (u, v) if abs(u @ Y) > abs(v @ Y) or forma not in ("L", "TR") else (v, u)               # a aba ou alma que fica na chapa, vista por fora, é −`encosta`
        tubo, como = forma in lt.TUBOS, {"U": "a alma encostar", "L": "a aba encostar", "TR": "duas faces do tubo ficarem paralelas"}
        erro = f"{q.nome}: o cabo de aço se prende pelos terminais dele na chapa de nó do modelo, sem calculadora" if pf.do_cabo(q.nome) else \
            f"{q.nome}: a barra redonda se prende por chapa de ponta e esticador, no contraventamento da calculadora" if forma == "R" else \
            "" if abs(encosta @ Y) > math.cos(TORTA) or forma == "TC" else \
            f"{q.nome}: gire o perfil para {como.get(forma) or f'as costas {pf.DO_PAR[forma][1]} ficarem'} {'à' if tubo else 'na'} chapa de nó"
        # a quina da cantoneira está em −v; as da dupla, em +v
        vira = forma in ("L", "2L") and (float(outro @ n) > 0) is (forma == "L")
        if forma == "TR":                                    # deitado: a altura fica perpendicular à chapa
            vira = encosta is v and abs(pf.perfil(q.nome).h - pf.perfil(q.nome).b) > 0.05
        saida.append((i, q.nome, ang, vira, None if tubo or _dupla(q.nome) else float(encosta @ Y) > 0, erro, d))
    saida.sort(key=lambda x: (-round(x[2], 1), x[1], x[0]))
    primeira = next((x[4] for x in saida if x[4] is not None), None)
    return [(i, BarraDoNo(nome, round(ang, 2) + 0.0, vira, tras not in (None, primeira)), erro, d) for i, nome, ang, vira, tras, erro, d in saida]


def diagonais(barras, nomes, aco) -> list[lt.Diagonal]:
    """As barras do nó como a calculadora as recebe. `aco(perfil)`: o nome do aço."""
    return [lt.Diagonal(gd.barra(n, b.peca, aco(b.perfil)), b.angulo, pecas=b.pecas, vira=b.vira, atras=b.atras) for n, b in zip(nomes, barras)]


def no_da_calculadora(perfil: str, apoio: str, barras, nomes, aco, banzo_acaba: bool = False, fim: float | None = None) -> lt.Parametros:
    """O nó com as medidas usuais. Com perfis duplos, a chapa é a que cabe entre as costas dos dois."""
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Banzo" if banzo_acaba else "Pilar", na_calculadora(perfil)[0], aco(perfil)), diagonais=diagonais(barras, nomes, aco), apoio=apoio, banzo_acaba=banzo_acaba)
    p.fim_do_pilar = fim
    if folga := max(na_calculadora(q)[2] for q in (perfil, *(b.perfil for b in barras))):
        p.t_chapa = folga
    if _dupla(perfil):                                       # as linhas lançadas se encontram no meio da altura do banzo, e não no centro de gravidade dele
        p.no_x = 500 * p.pilar.secao.h
    return p


@lru_cache(maxsize=4096)
def _topo_da_chapa(perfil: str, apoio: str, barras: tuple[BarraDoNo, ...]) -> float:
    """mm, do nó ao alto da chapa com as medidas usuais."""
    p = no_da_calculadora(perfil, apoio, barras, map(str, range(len(barras))), lambda _p: SO_FORMA)
    return max(z for _x, z in lt.cantos_da_chapa(p))


@lru_cache(maxsize=4096)
def cabe_a_trelica(perfil: str, apoio: str, barras: tuple[BarraDoNo, ...], banzo_acaba: bool = False, fim: float | None = None) -> tuple[str, tuple[float, float]]:
    """(por que não se monta com as medidas usuais, de onde a onde a chapa se prende ao longo do apoio, em mm do nó)."""
    try:
        p = no_da_calculadora(perfil, apoio, barras, map(str, range(len(barras))), lambda _p: SO_FORMA, banzo_acaba, fim)
        g = lt.montar(replace(p, casos={"": (0.0,) * len(barras)}))
        zs = [1000 * float(q[2]) for q in (g.soldas[0].a, g.soldas[0].b)] if not lt.banzo_parafusado(p) else lt.no_banzo_duplo(p, g)
        return "", (min(zs), max(zs))
    except lmef.LigacaoInvalida as erro:
        return str(erro), (0.0, 0.0)


def canto_da_calculadora(banzo: str, apoio: str, angulo: float, barras, nomes, aco) -> lt.Parametros:
    """O canto com as medidas usuais. Com perfis duplos, a chapa de nó é a que cabe entre as costas dos dois."""
    p = ct.sugerir(gd.barra("Banzo", banzo, aco(banzo)), gd.barra("Pilar", apoio, aco(apoio)), diagonais(barras, nomes, aco), angulo)
    p.t_tala = max(na_calculadora(b.perfil)[2] for b in barras) or p.t_tala
    return p


@lru_cache(maxsize=4096)
def cabe_o_canto(banzo: str, apoio: str, angulo: float, barras: tuple[BarraDoNo, ...]) -> tuple[str, tuple[float, float]]:
    """(por que não se monta com as medidas usuais, até onde a chapa de nó desce e a de topo sobe no apoio, em mm do nó)."""
    try:
        p = canto_da_calculadora(banzo, apoio, angulo, barras, map(str, range(len(barras))), lambda _p: SO_FORMA)
        g = lt.montar(replace(p, casos={"": (0.0,) * (ct.DO_BANZO + len(barras))}))
        z = lambda peca: 1000 * (g.peca(peca).poligonos[0][:, 2] + p.pilar.secao.h / 2 * math.tan(math.radians(angulo)))  # noqa: E731
        return "", (float(z(lt.CHAPA_DE_NO).min()), float(z(po.CHAPA_DE_TOPO).max()))
    except lmef.LigacaoInvalida as erro:
        return str(erro), (0.0, 0.0)


def opostas(dos: list[Lugar], desnivel: float = MESMO_NIVEL, todas: bool = False) -> list[tuple[tuple[Lugar, int], tuple[Lugar, int]]]:
    """Os pares de ocorrências (lugar, qual ponta) que chegam ao mesmo apoio de lados opostos, com os eixos a menos de `desnivel` um do outro (D-3262). Cada ponta
    faz par uma vez só, a começar pelas mais próximas; com `todas`, com cada uma das que estão perto. No pilar de mesas diferentes, a da mesa de cima vem antes."""
    no_apoio: dict[str, list] = defaultdict(list)
    for x in dos:
        if x.no in lgp.COM_OPOSTA:
            no_apoio[x.pecas[1]] += [(x, k) for k in range(len(x.pontas))]
    pares = []
    for pontas in no_apoio.values():
        perto = []
        for i, (x, k) in enumerate(pontas):
            p = x.pontas[k]
            for j in range(i + 1, len(pontas)):
                y, m = pontas[j]
                q = y.pontas[m]
                if x.no != y.no or sum(c * d for c, d in zip(_deitado(p.X), _deitado(q.X))) > -0.9 or \
                        x.no == lgp.VIGA and abs(sum((c - d) * e for c, d, e in zip(p.o, q.o, p.Y))) > PERTO:
                    continue
                if (dz := abs(p.o[2] - q.o[2])) < desnivel:
                    perto.append((dz, i, j))
        usadas: set[int] = set()
        for _dz, i, j in perto if todas else sorted(perto):
            if todas or not usadas & {i, j}:
                usadas |= {i, j}
                pares.append(tuple(sorted((pontas[i], pontas[j]), key=lambda q: q[0].embaixo(q[1]))))
    return pares


def opostas_da_viga(edificio, viga: str, apoio: str) -> list[DoisLados]:
    """O que `viga` e cada uma das que chegam do lado oposto do mesmo apoio têm de diferente, com `viga` primeiro; só se leem as peças perto do nó (AS.3c)."""
    todas = ps.pecas(edificio)
    with gl.lidas(edificio, ids={viga, apoio}):
        meu = _na_face(edificio, todas, viga, apoio)
    if meu is None or not meu.calculavel:
        return []
    de, ate, perto = [c - EM_VOLTA_DO_NO for c in meu.ponto], [c + EM_VOLTA_DO_NO for c in meu.ponto], [meu]
    with gl.lidas(edificio, perto=(np.array(de), np.array(ate))):
        for i, qs in gl._LIDAS.por_id.items():  # noqa: SLF001
            if i not in (viga, apoio) and todas[i][0] != ps.PILAR and any(
                    all(baixo <= b and a <= alto for baixo, alto, a, b in zip(*q.caixa, de, ate)) for q in qs):
                x = _na_face(edificio, todas, i, apoio)
                perto += [x] if x is not None else []
    return [_dois_lados(a, b) if a[0] is meu else _dois_lados(b, a) for a, b in opostas(perto, MESMO_PAINEL) if (a[0] is meu) != (b[0] is meu)]


# --- vigas opostas de perfis ou níveis diferentes (MET.29d, D-3266) -------------------------------------------------------
def iguais(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> bool:
    """Se um detalhe só serve às duas: mesmo perfil e mesmo nível. No pilar de altura variável, a conta do joelho não é a mesma vista dos dois lados."""
    return not _abre(a[0]) and (a[0].perfis, a[0].forma) == (b[0].perfis, b[0].forma) and abs(a[0].pontas[a[1]].o[2] - b[0].pontas[b[1]].o[2]) < MESMO_NIVEL


def espelhadas(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> bool:
    """`Parametros.outra_espelhada`: a segunda não é a primeira girada 180°, como nas duas vigas U com as costas do mesmo lado (D-4422)."""
    return a[0].no != lgp.JOELHO and float(np.dot(a[0].pontas[a[1]].Y, b[0].pontas[b[1]].Y)) > 0


def espelho_do_grupo(dos: list[Lugar]) -> bool:
    """Se as vigas opostas dos lugares são espelhadas; `LigacaoInvalida` quando só parte delas é."""
    achados = {espelhadas(a, b) for a, b in opostas(dos, MESMO_PAINEL)}
    if len(achados) > 1:
        raise lmef.LigacaoInvalida("em parte dos nós a viga U tem as costas do mesmo lado que a oposta, e nos outros, não: crie uma ligação para cada caso")
    return achados == {True}


def _abre(x: Lugar) -> bool:
    return x.no == lgp.JOELHO and bool(pf.medidas_do_variavel(x.perfis[1]))


def topo_da_ponta(a: tuple[Lugar, int]) -> float:
    return 1000 * a[0].pontas[a[1]].o[2] + a[0].medida(0).h / 2


@dataclass(frozen=True)
class DoisLados:
    """O que as duas vigas opostas têm de diferente: perfil e desnível, este como a calculadora o conta (`Parametros.desnivel`)."""
    perfis: tuple[str, str]
    desniveis: tuple[float, float]
    medidas: tuple[Medida, Medida] | tuple[()] = ()  # quando alguma tem altura variável ou é inclinada
    formas: tuple[int, int] = (0, 0)                 # `Lugar.forma` dos dois joelhos
    joelhos: tuple[gp.No, gp.No] | tuple[()] = field(default=(), compare=False)
    mesa_de_baixo: bool = False                      # a primeira viga chega à mesa de baixo do pilar de mesas diferentes
    espelhada: bool = False                          # `espelhadas`

    def medida(self, k: int) -> Medida:
        return self.medidas[k] if self.medidas else Medida(self.perfis[k])

    @property
    def inclinada(self) -> bool:
        return any(self.medida(k).sobe for k in (0, 1))

    def combina(self, outro: DoisLados) -> bool:
        return (self.perfis, self.formas, self.mesa_de_baixo, self.espelhada) == (outro.perfis, outro.formas, outro.mesa_de_baixo, outro.espelhada) and not any(self.medida(k).difere(outro.medida(k), "") for k in (0, 1)) and all(abs(a - b) <= 1000 * MESMO_NIVEL for a, b in zip(self.desniveis, outro.desniveis))


def _dois_lados(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> DoisLados:
    if a[0].no == lgp.JOELHO:
        joelhos = a[0].quadro, b[0].quadro
        return DoisLados((a[0].perfis[0], b[0].perfis[0]), (0.0, round(joelhos[0].desnivel(joelhos[1]), 1) + 0.0), formas=(a[0].forma, b[0].forma), joelhos=joelhos, mesa_de_baixo=a[0].mesa_de_baixo)
    na_viga = a[0].no == lgp.VIGA
    return DoisLados((a[0].perfis[0], b[0].perfis[0]), (a[0].desnivel, b[0].desnivel) if na_viga else (0.0, float(round(topo_da_ponta(a) - topo_da_ponta(b)))),
                     (a[0].medida(0), b[0].medida(0)) if any(q[0].medida(0) != Medida(q[0].perfis[0]) for q in (a, b)) else (), mesa_de_baixo=a[0].embaixo(a[1]), espelhada=espelhadas(a, b))


def lados(dos: list[Lugar], ja: dict[tuple, int] | None = None) -> tuple[dict[tuple, int], DoisLados | None]:
    """(o lado de cada lugar, o que os lados têm de diferente). Com um detalhe só, tudo é lado 0. Senão, todo lugar tem de ter a viga oposta em `dos`, e todos os
    pares têm de ser iguais entre si. O lado 0 é o da viga mais alta (no pilar de mesas diferentes, o da mesa de cima), ou o que `ja` disser. Com viga inclinada na
    alma do pilar, é o da outra quando só a partir dela a chapa de topo serve às duas (D-4376)."""
    um_so = len({x.iguais for x in dos}) == 1 and max(x.desnivel for x in dos) - min(x.desnivel for x in dos) <= 1000 * MESMO_NIVEL
    pares = opostas(dos, MESMO_PAINEL)
    espelho_do_grupo(dos)
    try:
        if um_so and all(iguais(a, b) for a, b in pares):
            return {x.pecas: 0 for x in dos}, None
        lado, dif = _dividir(dos, pares, ja or {})
        if not ja and dos[0].no == lgp.ALMA and dif.inclinada and not juntas_montam(lgp.ALMA, lt.TOPO, dos[0].medida(1), dif):
            ao_contrario = _dividir(dos, pares, {pecas: 1 - k for pecas, k in lado.items()})
            if juntas_montam(lgp.ALMA, lt.TOPO, dos[0].medida(1), ao_contrario[1]):
                return ao_contrario
        return lado, dif
    except lmef.LigacaoInvalida:
        if um_so and not _abre(dos[0]):              # mesmos perfis: o detalhe serve a todos, e a conta das duas juntas fica com o aviso
            return {x.pecas: 0 for x in dos}, None
        raise


def _de_referencia(x: Lugar) -> tuple:
    """No joelho, a conta se apoia na mesa de trás do pilar: a primeira viga é a que a tem a prumo, como no 3D."""
    return (-x.quadro.torto,) if x.no == lgp.JOELHO else ()


def _subida(x: Lugar) -> tuple:
    return (round(x.quadro.medidas().angulo, 1),) if x.no == lgp.JOELHO else ()


def _dividir(dos, pares, ja) -> tuple[dict[tuple, int], DoisLados]:
    lado: dict[tuple, int] = {}
    achados: list[DoisLados] = []
    alto = lambda q: (*_de_referencia(q[0]), not q[0].embaixo(q[1]), q[0].medida(0).altura or 1000 * secao(q[0].perfis[0]).h, q[0].perfis[0], q[0].medida(0).sobe, round(topo_da_ponta(q)), *_subida(q[0]))  # noqa: E731
    vira = None
    for a, b in pares:
        a, b = sorted((a, b), key=alto, reverse=True)
        if vira is None and (a[0].pecas in ja or b[0].pecas in ja):
            vira = ja.get(a[0].pecas, 1 - ja.get(b[0].pecas, 1)) == 1
        achados.append((a, b))
    for a, b in achados:
        for x, k in ((a[0], int(bool(vira))), (b[0], 1 - int(bool(vira)))):
            if lado.setdefault(x.pecas, k) != k:
                raise lmef.LigacaoInvalida("a mesma viga está nos dois lados, com vigas opostas diferentes")
    if len(lado) != len(dos):
        raise lmef.LigacaoInvalida("só nós do mesmo tipo e com os mesmos perfis recebem o mesmo detalhe, a não ser as duas vigas opostas de um apoio")
    tipos = [_dois_lados(b, a) if vira else _dois_lados(a, b) for a, b in achados]
    if not all(tipos[0].combina(q) for q in tipos) or len({(x.no, x.perfis[1]) for x in dos}) != 1 or \
            any(x.medida(1).difere(dos[0].medida(1), "") for x in dos):
        raise lmef.LigacaoInvalida("os pares de vigas opostas não têm todos os mesmos perfis e desníveis")
    return lado, tipos[0]


@lru_cache(maxsize=4096)
def juntas_montam(no: str, tipo: str, apoio: Medida, d: DoisLados) -> bool:
    """Se as duas vigas cabem na mesma conta, com as medidas usuais."""
    a, b, q = (x.barra(n, SO_FORMA) for n, x in (("Viga", d.medida(0)), ("Viga", d.medida(1)), ("Pilar", apoio)))
    try:
        p = replace(lt.sugerir(tipo, a, q, apoio=no, desnivel=d.desniveis[0], mesa_de_baixo=d.mesa_de_baixo), casos={"": (0.0,) * 6})
        g = lt.montar(replace(lt.sugerir_outra(p, b, d.desniveis[1]), outra_espelhada=d.espelhada))
        for x in g.parafusos:
            lmef.pontas_do_parafuso(g, x)            # a porca não pode bater na outra ligação
    except lmef.LigacaoInvalida:
        return False
    return True


def com_o_outro_joelho(p: lt.Parametros, dif: DoisLados, aco: str) -> lt.Parametros:
    """O joelho `p` com a viga do outro lado do pilar, no ângulo e no nível do modelo e com as medidas usuais dela. `aco`: o do perfil dela."""
    no, a = dif.joelhos[1], buscar_aco(aco)
    q, m = no.partida().portico, no.medidas()
    return po.sugerir_outra(p, replace(m.viga, aco=lmef.Aco(a.nome, a.fy, a.fu)), dif.desniveis[1], m.angulo - math.degrees(math.atan(p.pilar.cone)), replace(q, parafusada=p.portico.parafusada))


def _joelhos_montam(dif: DoisLados) -> bool:
    try:
        p = replace(dif.joelhos[0].partida(), casos={"": (0.0,) * 6})
        g = lt.montar(com_o_outro_joelho(p, dif, SO_FORMA))
        for x in g.parafusos:
            lmef.pontas_do_parafuso(g, x)
    except (lmef.LigacaoInvalida, lgm.LigacaoInvalida):
        return False
    return True


# --- os esforços --------------------------------------------------------------------------------------------------------
@dataclass
class Demanda:
    """Os esforços de um lugar: uma linha por combinação e ocorrência, em kN e kN·m."""
    nomes: list[str]
    valores: np.ndarray                              # n × (N, Vy, Vz, Mx, My, Mz) ou, no nó de treliça, n × a normal de cada barra
    rotulada: bool = False                           # a barra do pórtico não leva momento à ponta
    ponta: np.ndarray | None = None                  # de qual ocorrência do lugar é cada linha; nada = só há uma

    def __len__(self) -> int:
        return len(self.nomes)

    def girada(self) -> Demanda:
        """A da base nos eixos girados 180°."""
        return replace(self, valores=self.valores * GIRO + 0.0)


class Esforcos:
    """Lê do pórtico resolvido os esforços na ponta de cada peça."""

    def __init__(self, projeto, edificio, portico, checar=None) -> None:
        self.v = ve.Verificador(projeto, edificio, portico, checar)
        self.projeto, self.edificio = projeto, edificio
        self.xyz = {n.id: np.array((n.x, n.y, n.z)) for n in portico[0].nos}
        self.fora = {o.id: np.array(o.vetor) for o in portico[0].offsets}                # do nó ao eixo da barra afastada da linha lançada
        self.eixos = next(iter(portico[1].values())).eixos
        self.da_peca = defaultdict(list)
        for k, p in enumerate(self.v.pecas):
            self.da_peca[p.elemento.id].append(k)
        self._saem = defaultdict(list)                       # nó → (peça, outro nó, afastamento no nó) de cada barra que sai dele
        for p in self.v.pecas:
            for b in p.barras:
                self._saem[b.no_i].append((p.elemento.id, b.no_j, b.offset_i))
                self._saem[b.no_j].append((p.elemento.id, b.no_i, b.offset_j))
        self._prontos: dict[int, tuple[np.ndarray, list[str]]] = {}
        self._nas_posicoes: dict[tuple, tuple[list[str], np.ndarray]] = {}   # (peça, posições) → (combinações, esforços)
        self._opostas: tuple = (None, {})                    # (os lugares do edifício, lugar → as vigas que dividem o apoio com ele)

    def no_lugar(self, x: Lugar, lugares: list[Lugar] = ()) -> Demanda | None:
        """None quando o pórtico não tem a peça. `lugares`: todos os do edifício, para que as vigas dos dois lados do apoio venham com a carga concentrada
        do piso nas mesmas posições."""
        casos = self._posicoes_do_lugar(x, lugares)
        lidos = [self._reacao(p, casos) if x.no == lgp.BASE else self._na_ponta(p, casos=casos) for p in x.pontas]
        if not lidos or any(q is None for q in lidos):
            return None
        if x.no == lgp.TRELICA:
            # da outra metade do banzo que acaba no nó, também o cortante e o momento no plano da chapa
            no_plano = [(lidos[0][0], lidos[0][1][:, [k]]) for k in (2, 4)] if x.banzo_acaba else []
            return _juntas([*((nomes, v[:, :1]) for nomes, v, _r in lidos), *no_plano])
        if x.no == lgp.CANTO:                        # os seis do banzo, que é a primeira ponta, e a normal de cada barra
            return _juntas([(nomes, v if k == 0 else v[:, :1]) for k, (nomes, v, _r) in enumerate(lidos)])
        valores, rotulada = np.concatenate([q[1] for q in lidos]), x.no in lgp.NO_APOIO and all(q[2] for q in lidos)
        if rotulada:                                 # a rótula do pórtico está no eixo do apoio; a da ligação, na face dele (D-3260)
            valores[:, 4:] = 0.0                     # a torção continua: a rótula não a solta (D-4047)
        return Demanda([n for q in lidos for n in q[0]], valores, rotulada, np.repeat(np.arange(len(lidos)), [len(q[0]) for q in lidos]))

    def nas_barras(self, x: Lugar, ids) -> np.ndarray | None:
        """kN, a normal de cada barra de `ids` no pé `x` (colunas), nas combinações de `no_lugar` (linhas); tração positiva. A barra lançada um
        pouco acima do pé tem um nó só dela no pilar, e a força se lê ali. None quando o pórtico não tem uma delas."""
        p, colunas, casos = x.pontas[0], [], self._posicoes_do_lugar(x)
        total, saem = self._reacao(p, casos), self._no_pe(p)[1]
        for i in ids:
            trechos = [q[1:3] for q in saem if q[0] == i] or \
                [(self.xyz[q], self.xyz[r]) for k in self.da_peca.get(i, ()) for b in self.v.pecas[k].barras for q, r in ((b.no_i, b.no_j), (b.no_j, b.no_i))]
            if total is None or not trechos:
                return None
            perto, longe = min(trechos, key=lambda q: math.dist(q[0], p.o))
            d = (longe - perto) / np.linalg.norm(longe - perto)
            lido = self._na_ponta(replace(p, o=tuple(perto)), i, d, casos)
            if lido is None or (juntas := _mesmas_combinacoes(total[0], lido[0])) is None or len(juntas[0]) != len(total[0]):
                return None
            colunas.append(lido[1][juntas[2], :3] @ (np.array([p.X, p.Y, p.Z]) @ d))
        return np.column_stack(colunas)

    def _reacao(self, p: Ponta, casos: tuple[str, ...] = ()) -> tuple[list[str], np.ndarray, bool] | None:
        """O que chega ao pé pela peça e pelas outras barras dele, combinação por combinação: juntas são a reação da base, no eixo que a peça tem no pórtico e na cota
        da placa. A força de cada barra entra onde ela chega, com o momento da distância a esse ponto (D-3390 e D-3960)."""
        r = self._na_ponta(p, casos=casos)
        if r is None:
            return None
        eixos, (avanco, outras) = np.array([p.X, p.Y, p.Z]), self._no_pe(p)

        def levado(valores, braco):
            return valores + np.column_stack([np.zeros((len(valores), 3)), np.cross(eixos @ braco, valores[:, :3])])
        r = r[0], levado(r[1], avanco), r[2]
        for i, perto, longe, braco in outras:
            nomes, valores, _rotulada = self._na_ponta(replace(p, o=tuple(perto)), i, (longe - perto) / np.linalg.norm(longe - perto), casos)
            if (juntas := _mesmas_combinacoes(r[0], nomes)) is None:
                return None
            r = juntas[0], r[1][juntas[1]] + levado(valores, braco)[juntas[2]], False
        return r

    def _no_pe(self, p: Ponta) -> tuple[np.ndarray, list[tuple[str, np.ndarray, np.ndarray, np.ndarray]]]:
        """(o que o perfil avança para baixo do nó, as outras barras). De cada trecho delas que sai do nó do pé: peça, nó, outro nó e distância da placa ao eixo da barra
        ali; a que passa pelo pé chega dos dois lados. Contam as que o pórtico liga a esse nó, que fica na linha lançada, e não no meio da seção."""
        nada, X = np.zeros(3), np.array(p.X)
        nos = {no for k in self.da_peca.get(p.peca, ()) for b in self.v.pecas[k].barras for no in (b.no_i, b.no_j)}
        if not nos:
            return nada, []
        no = min(nos, key=lambda q: math.dist(self.xyz[q], p.o))
        fora = next(f for i, _outro, f in self._saem[no] if i == p.peca)
        pe = self.xyz[no]
        eixo = pe + self.fora.get(fora, nada)
        abaixo = float((eixo - p.o) @ X)                                                  # m, do nó à placa
        placa = eixo - abaixo * X
        saem = [(i, pe, self.xyz[c], pe + self.fora.get(f, nada) - placa) for i, c, f in self._saem[no] if i != p.peca]
        return max(abaixo, 0.0) * X, saem

    def posicoes(self, encontro) -> tuple[str, ...]:
        """As posições da carga concentrada do piso que pedem de alguma das peças de `encontro`, [(peça, ponto dela no nó)]. Quem soma ou compara os esforços
        das peças de um nó lê todas nelas: a posição que não governa uma peça ainda leva força a ela (D-4123)."""
        if not self.v._moveis:  # noqa: SLF001
            return ()
        ks = dict.fromkeys(k for i, o in encontro for k in self._pecas_em(o) if self.v.pecas[k].elemento.id == i)
        return self._que_pedem(ks)

    def _que_pedem(self, ks) -> tuple[str, ...]:
        return tuple(dict.fromkeys(c for k in ks if k in self.v._moveis for c in self.v._moveis[k][0]))  # noqa: SLF001

    def _pecas_em(self, o) -> list[int]:
        """As peças do pórtico que passam a menos de `NO_NO` do ponto."""
        k, a, d = self._linhas
        s = np.clip(np.einsum("ij,ij->i", np.asarray(o) - a, d) / np.einsum("ij,ij->i", d, d), 0.0, 1.0)
        return sorted(set(k[np.linalg.norm(np.asarray(o) - a - s[:, None] * d, axis=1) <= NO_NO].tolist()))

    @cached_property
    def _linhas(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Das barras do pórtico: a peça, o começo e o vetor até o fim, m."""
        barras = [(k, self.xyz[b.no_i], self.xyz[b.no_j]) for k, p in enumerate(self.v.pecas) for b in p.barras]
        k, a, b = (np.array(x) for x in zip(*barras))
        return k, a, b - a

    def _posicoes_do_lugar(self, x: Lugar, lugares: list[Lugar] = ()) -> tuple[str, ...]:
        if not self.v._moveis:  # noqa: SLF001
            return ()
        if x.no == lgp.BASE:                                 # as barras que chegam ao pé também entram na reação e na chapa de nó
            return self._que_pedem([k for p in x.pontas for k in self._pecas_em(p.o)])
        if self._opostas[0] is not lugares:
            self._opostas = lugares, _no_mesmo_apoio(lugares)
        return self.posicoes([(p.peca, p.o) for y in self._opostas[1].get(x.pecas, (x,)) for p in y.pontas])

    def _na_ponta(self, p: Ponta, peca: str = "", para_dentro=None, casos: tuple[str, ...] = ()) -> tuple[list[str], np.ndarray, bool] | None:
        """(combinações, esforços nos eixos de `p`, se a ponta é rotulada). `peca` e `para_dentro`: outra barra na mesma ponta e a direção dela. `casos`: as
        `posicoes` da carga concentrada em que se lê; sem elas, as que pedem da peça."""
        o, X = np.array(p.o), np.array(p.X if para_dentro is None else para_dentro)
        melhor = None
        for k in self.da_peca.get(peca or p.peca, ()):
            for b in self.v.pecas[k].barras:
                a, c = self.xyz[b.no_i], self.xyz[b.no_j]
                L = float(np.linalg.norm(c - a))
                e = (c - a) / L
                t = float((o - a) @ e)
                meio = min(max(t + 0.01 * float(np.sign(e @ X)), 0.0), L)             # o trecho para dentro da peça, na emenda de duas barras
                longe = float(np.linalg.norm(o + 0.01 * X - a - meio * e))
                if melhor is None or longe < melhor[0] - 1e-6:
                    melhor = (longe, k, b, min(max(t, 0.0), L), e)
        if melhor is None or melhor[0] > NO_NO:
            return None
        _longe, k, b, t, e = melhor
        if casos:
            if (k, casos) not in self._nas_posicoes:
                self._nas_posicoes[k, casos] = self.v.nas_ligacoes_em(k, casos)
            esforcos, nomes = self._nas_posicoes[k, casos]
        else:
            if k not in self._prontos:
                self._prontos[k] = self.v.esforcos_nas_ligacoes(k)
            esforcos, nomes = self._prontos[k]
        ests, sentido = self.v._estacoes[k][0], float(e @ X)  # noqa: SLF001
        no = na_secao(esforcos, ests, b.id, 0.0 if sentido > 0 else math.inf, sentido)
        s = no if peca else na_secao(esforcos, ests, b.id, t, sentido)            # a outra barra, sempre na ponta: o afastamento dela muda o comprimento entre nós
        rotulada = bool(np.abs(no[:, 4:]).max() < SEM_MOMENTO)
        s = s if sentido > 0 else -s
        ex, ey, ez = (np.array(v) for v in self.eixos[b.id])
        F = s[:, 0:1] * ex + s[:, 1:2] * ey + s[:, 2:3] * ez
        M = s[:, 3:4] * ex + s[:, 4:5] * ey + s[:, 5:6] * ez
        eixos = np.array([p.X, p.Y, p.Z]).T
        M = M * np.sign(np.linalg.det(eixos))                       # no espelho, o momento troca de sentido e a força não
        return list(nomes), np.column_stack([F, M]) @ np.kron(np.eye(2), eixos), rotulada

    def compressao(self, x: Lugar) -> float | None:
        """No nó de treliça, a maior tensão de compressão do apoio em tubo logo antes e logo depois do nó, entre as combinações, em parte de fy/γa1 (D-3522). None quando o
        pórtico não tem a peça."""
        o, maior, s = np.array(x.ponto), None, secao(x.perfis[1])
        fyd = 1000 * buscar_aco(aco_do_perfil(self.projeto, self.edificio, x.perfis[1])).fy / GAMA
        for k in self.da_peca.get(x.pecas[0], ()):
            for b in self.v.pecas[k].barras:
                a, c = self.xyz[b.no_i], self.xyz[b.no_j]
                L = float(np.linalg.norm(c - a))
                t = float((o - a) @ (c - a)) / L
                if not -NO_MESMO_PONTO < t < L + NO_MESMO_PONTO or np.linalg.norm(o - a - t / L * (c - a)) > PERTO_DO_NO:
                    continue
                if k not in self._prontos:
                    self._prontos[k] = self.v.esforcos_nas_ligacoes(k)
                for sentido in (lado for lado, sobra in ((1.0, L - t), (-1.0, t)) if sobra > NO_MESMO_PONTO):
                    q = na_secao(self._prontos[k][0], self.v._estacoes[k][0], b.id, min(max(t, 0.0), L), sentido)  # noqa: SLF001
                    m = np.hypot(q[:, 4], q[:, 5]) / s.wx if s.forma == "TC" else np.abs(q[:, 4]) / s.wx + np.abs(q[:, 5]) / s.wy
                    maior = max(maior or 0.0, float((m - q[:, 0] / s.area).max()) / fyd)
        return maior


def _no_mesmo_apoio(lugares: list[Lugar]) -> dict[tuple, list[Lugar]]:
    """Lugar → ele e os que dividem o apoio com ele, de um em um: a viga oposta, a oposta dela, e assim por diante. Todos eles levam as mesmas posições."""
    grupo = {x.pecas: [x] for x in lugares}
    for (a, _i), (b, _j) in opostas(lugares, MESMO_PAINEL, todas=True):
        um, outro = grupo[a.pecas], grupo[b.pecas]
        if um is not outro:
            um += outro
            grupo |= {y.pecas: um for y in outro}
    return grupo


def _juntas(lidos: list[tuple[list[str], np.ndarray]]) -> Demanda:
    """As colunas de cada um dos `lidos`, lado a lado, na mesma combinação. Das barras do nó só vem a normal: cortante e momento na ponta delas não entram
    (D-3267), fora os do banzo que acaba no nó (D-4460)."""
    das_barras = []
    for nomes, v in lidos:
        vezes, dela = Counter(), {}
        for nome, n in zip(nomes, v):
            dela[nome, vezes[nome]] = n
            vezes[nome] += 1
        das_barras.append(dela)
    todas = _emparelhadas(das_barras)
    return Demanda([n for n, _v in todas], np.array([np.concatenate(v) for _n, v in todas]))


def _mesmas_combinacoes(a: list[str], b: list[str]) -> tuple[list[str], list[int], list[int]] | None:
    """(nomes, linhas de `a`, linhas de `b`) nas combinações das duas peças. A que se repete, como no banzo com a curvatura inicial para os dois lados, casa com a de
    mesma ordem ou, se a outra peça só a tem uma vez, com essa. None quando uma delas não tem par."""
    onde = []
    for nomes in (a, b):
        vez, dela = Counter(), {}
        for k, n in enumerate(nomes):
            dela[n, vez[n]] = k
            vez[n] += 1
        onde.append(dela)
    try:
        todas = _emparelhadas(onde)
    except StopIteration:
        return None
    return [n for n, _v in todas], [v[0] for _n, v in todas], [v[1] for _n, v in todas]


def na_secao(esforcos: np.ndarray, estacoes, barra: str, t: float, para_dentro: float) -> np.ndarray:
    """(N, Vy, Vz, T, My, Mz) de cada combinação em `t` (m) da barra, entre as estações. Normal, cortante e torção variam em linha reta; o momento
    ganha a parábola que a carga distribuída pede (dMy/dx = Vz, dMz/dx = −Vy). Em cima de uma carga concentrada, vale o lado para dentro da
    peça. As estações vão de uma ponta à outra do trecho deformável; `t` além delas vale a da ponta."""
    meus = [k for k, e in enumerate(estacoes) if e.barra == barra]
    xs = np.array([estacoes[k].x for k in meus])
    t = min(max(t, xs.min()), xs.max())
    trechos = [(a, b) for a, b in zip(range(len(xs)), range(1, len(xs))) if xs[b] - xs[a] > 1e-9 and xs[a] - 1e-7 <= t <= xs[b] + 1e-7]
    a, b = (trechos[-1] if para_dentro > 0 else trechos[0]) if trechos else (0, 0)
    if a == b:
        return esforcos[:, meus[a]].copy()
    d = xs[b] - xs[a]
    r = min(max((t - xs[a]) / d, 0.0), 1.0)
    ea, eb = esforcos[:, meus[a]], esforcos[:, meus[b]]
    s = ea + r * (eb - ea)
    curva = d / 2 * r * (1.0 - r)
    s[:, 4] -= curva * (eb[:, 2] - ea[:, 2])
    s[:, 5] += curva * (eb[:, 1] - ea[:, 1])
    return s


# --- os casos de cálculo ------------------------------------------------------------------------------------------------
def resistencias(perfil: str, fy: float, base: Medida | None = None) -> np.ndarray:
    """kN e kN·m, por componente: a plastificação do perfil, só para comparar esforços. A torção usa a da flexão nas mesas. `base`: o pilar no pé, cuja altura
    não é a do meio da barra."""
    s = base.barra("Pilar", SO_FORMA).secao if base is not None and base.altura else secao(perfil)
    k = 1000 * fy / GAMA
    n, mx, mz = s.area * k, s.zx * k, s.zy * k
    return np.array([n, 0.6 * 2 * s.b * s.tf * k, 0.6 * s.h * s.tw * k, mz, mx, mz])


def normais(barras, banzo_acaba: bool = False) -> np.ndarray:
    """kN: a plastificação de cada barra (perfil, aço) do nó de treliça, só para comparar esforços. Com `banzo_acaba`, também a do cortante (kN) e do momento
    (kN·m) da primeira no plano da chapa."""
    rd = [secao(perfil).area * 1000 * buscar_aco(aco).fy / GAMA for perfil, aco in barras]
    if banzo_acaba:
        s, k = secao(barras[0][0]), 1000 * buscar_aco(barras[0][1]).fy / GAMA
        rd += [0.6 * 2 * s.h * s.tw * k, s.wx * k]
    return np.array(rd)


def resistencias_do_no(x: Lugar, aco) -> np.ndarray:
    """kN e kN·m, uma por coluna da `Demanda` do lugar. `aco(perfil)`: o nome do aço."""
    das_barras = normais([(b.perfil, aco(b.perfil)) for b in x.barras], x.banzo_acaba)
    if x.no == lgp.TRELICA:
        return das_barras
    perfil = x.perfis[x.no == lgp.BASE]
    da_barra = resistencias(perfil, buscar_aco(aco(perfil)).fy, x.medida(1) if x.no == lgp.BASE else None)
    return np.concatenate([da_barra, das_barras]) if x.no == lgp.CANTO else da_barra


def desvio(perfil: str) -> float:
    """m, do meio da chapa nas costas da viga U ao centro de gravidade dela, onde a força corre (D-3521); zero nos outros perfis. Vale até a chapa de 12,5 mm."""
    return secao(perfil).xg + 0.0125 / 2 if _de_u(perfil) else 0.0


def _no_plano_da_chapa(v: np.ndarray, fora: float) -> np.ndarray:
    """M + r × F, com r = (0, fora, 0)."""
    return v + fora * np.column_stack([0 * v[:, :3], v[:, 2], 0 * v[:, 0], -v[:, 0]])


def casos_de_calculo(demandas: dict[str, Demanda], rd: np.ndarray, minimo: float = 0.005, fora: float = 0.0, das_barras: dict[str, np.ndarray] | None = None):
    """Os casos que governam, entre todas as combinações e lugares: os extremos de cada esforço e das somas que carregam as mesas e os parafusos.
    Sai o caso que outro cobre em todos os esforços, com o mesmo sinal; na compressão, só o de mesma compressão, porque ela alivia parafusos e
    chumbadores. `fora`: o `desvio` da viga U; os casos são comparados no centro de gravidade e também no plano da chapa, onde Vz e N dão Mx e Mz que
    podem somar ou descontar dos do pórtico. `das_barras`: lugar → kN de cada barra presa na chapa de nó da base, por linha da demanda; com elas entram também os
    extremos de cada uma, e a saída é (os casos, caso → as forças nas barras)."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {} if das_barras is None else ({}, {})
    v = np.concatenate([d.valores for d in demandas.values()])
    planos = [v] + ([_no_plano_da_chapa(v, fora)] if fora else [])
    us = [_relativos(x, rd) for x in planos]
    alvos, f = [a for x, u in zip(planos, us) for a in _alvos(x, u, rd, minimo)], None
    if das_barras is not None:
        f = np.concatenate([das_barras[lugar] for lugar in demandas])
        alvos += [sinal * c / rd[2] for c in f.T for sinal in (1, -1)]
    achados = _governam(alvos, us[-1], minimo)
    if f is not None:
        achados.sort(key=lambda k: -float(np.abs(us[0][k]).sum() + np.abs(f[k]).sum() / rd[2]))
    ficam: list[int] = []
    for k in achados:
        if not any(all(_cobre(u[q], u[k], minimo) for u in us) and (f is None or _cobrem(f[q] / rd[2], f[k] / rd[2], minimo)) for q in ficam):
            ficam.append(k)
    nomes = titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam])
    casos = dict(zip(nomes, map(_caso, v[ficam])))
    return casos if f is None else (casos, dict(zip(nomes, map(_caso, f[ficam]))))


# O que a parede do tubo leva é função par e convexa de (ΣN, ΣV): módulos de somas dos dois, com pesos que dependem da chapa, do tubo e do encontro dos eixos (D-3522). O máximo dela
# está sempre num extremo do conjunto das combinações, qualquer que seja o detalhe; as direções acham esses extremos.
DIRECOES = np.array([(math.cos(t), math.sin(t)) for t in np.radians(np.arange(180.0))])


def casos_da_trelica(demandas: dict[str, Demanda], rd: np.ndarray, angulos, minimo: float = 0.005, na_parede: bool = False) -> dict[str, tuple[float, ...]]:
    """Os casos que governam no nó de treliça: a maior tração e a maior compressão de cada barra e as maiores somas ao longo do apoio e para fora dele,
    que são o que a solda leva. `na_parede`: também os extremos das duas somas juntas, que carregam a parede do apoio em tubo (`DIRECOES`). Sai o caso que outro cobre em tudo isso, com o mesmo sinal."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {}
    v = np.concatenate([d.valores for d in demandas.values()])
    a = np.radians(np.asarray(angulos, float))
    normal = v[:, :len(a)]                                    # as colunas seguintes são as do banzo que acaba no nó
    somas = np.column_stack([normal @ np.cos(a), normal @ np.sin(a)]) / float(np.max(rd))
    u = np.hstack([_relativos(v, rd), np.where(np.abs(somas) < 1e-6, 0.0, somas)])
    alvos = [s * c for c in u.T for s in (1, -1)] + [np.abs(u[:, :-2]).sum(axis=1), np.hypot(u[:, -1], u[:, -2])]
    if na_parede:
        extremos = somas / np.maximum(np.abs(somas).max(axis=0), 1e-9) @ DIRECOES.T
        alvos, u = [*alvos, *np.abs(extremos).T], np.hstack([u, extremos])
    ficam: list[int] = []
    for k in _governam(alvos, u, minimo):
        if not any(np.all((np.abs(u[k]) <= minimo) | (np.sign(u[k]) == np.sign(u[q])) & (np.abs(u[k]) <= np.abs(u[q]) + minimo)) for q in ficam):
            ficam.append(k)
    return dict(zip(titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam]), map(_caso, v[ficam])))


def casos_do_canto(demandas: dict[str, Demanda], rd: np.ndarray, angulo: float, angulos, minimo: float = 0.005) -> dict[str, tuple[float, ...]]:
    """Os casos que governam no canto da treliça: os do banzo, como em qualquer viga, a maior tração e compressão de cada barra e as maiores forças que a chapa de nó leva para o
    apoio e para o banzo, só das barras e com a do banzo junto. `rd`: as seis do banzo e a normal de cada barra. Sai o caso que outro cobre em tudo isso."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {}
    v, b = np.concatenate([d.valores for d in demandas.values()]), ct.DO_BANZO
    a, s = np.radians(np.asarray(angulos, float)), math.radians(angulo)
    x, z = v[:, b:] @ np.cos(a), v[:, b:] @ np.sin(a)                             # as barras, ao longo da perpendicular ao apoio e dele
    bx, bz = v[:, 0] * math.cos(s) - v[:, 2] * math.sin(s), v[:, 0] * math.sin(s) + v[:, 2] * math.cos(s)
    somas = np.column_stack([x, z, x * math.cos(s) + z * math.sin(s), z * math.cos(s) - x * math.sin(s), x + bx, z + bz]) / float(np.max(rd[b:]))
    u = np.hstack([_relativos(v, rd), np.where(np.abs(somas) < 1e-6, 0.0, somas)])
    alvos = _alvos(v[:, :b], u[:, :b], rd[:b], minimo) + [k * c for c in u[:, b:].T for k in (1, -1)]
    # a horizontal das barras com o momento do banzo: é o que traciona cada linha de parafusos da chapa de topo
    mesa = 2.0 * rd[4] / rd[0]                                                    # m, o braço entre as mesas
    alvos += [(k * (x + bx) / 2 + q * v[:, 4] / mesa) / rd[0] for k in (1, -1) for q in (1, -1)]
    alvos += [np.abs(u[:, :-6]).sum(axis=1), np.hypot(u[:, -6], u[:, -5]), np.hypot(u[:, -2], u[:, -1])]
    ficam: list[int] = []
    for k in _governam(alvos, u, minimo):
        if not any(_cobre(u[q, :b], u[k, :b], minimo) and np.all((np.abs(u[k, b:]) <= minimo) | (np.sign(u[k, b:]) == np.sign(u[q, b:])) & (np.abs(u[k, b:]) <= np.abs(u[q, b:]) + minimo))
                   for q in ficam):
            ficam.append(k)
    return dict(zip(titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam]), map(_caso, v[ficam])))


def casos_dos_dois_lados(demandas: dict[str, Demanda], pares, rd: np.ndarray, minimo: float = 0.005, rd_da_outra: np.ndarray | None = None,
                         do_outro_lado=(), na_alma: bool = False, trocam: bool = True, fora: tuple[float, float] = (0.0, 0.0)) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam quando há viga dos dois lados do pilar: (os da viga, os da oposta na mesma combinação). `pares`: ((lugar, ponta), (lugar,
    ponta)) opostas. Além do que carrega cada lado, entra o que carrega o painel da alma do pilar: a diferença entre os momentos, porque X de cada
    viga sai do nó e momentos iguais se equilibram (D-3262). A ponta sem par vai com a oposta descarregada.
    Com detalhes diferentes, `rd_da_outra` é a do perfil do lado 1 e `do_outro_lado`, os lugares dele, que vêm em segundo nos pares. `na_alma`: os parafusos podem
    atravessar a alma do apoio e levar os cortantes das duas. `trocam`: com o mesmo detalhe, os esforços de um lado também servem ao outro; não no pilar de mesas diferentes.
    `fora`: o `desvio` das vigas U de cada lado, como em `casos_de_calculo`."""
    trocam, rd_b = trocam and rd_da_outra is None, rd if rd_da_outra is None else rd_da_outra
    linhas: list[tuple[str, str, np.ndarray, np.ndarray]] = []
    por_ponta: dict[tuple, dict[tuple[str, int], np.ndarray]] = {}
    for lugar, d in demandas.items():
        vezes = Counter()
        for nome, v, k in zip(d.nomes, d.valores, d.ponta if d.ponta is not None else [0] * len(d)):
            por_ponta.setdefault((lugar, int(k)), {})[nome, vezes[nome, int(k)]] = v         # a peça de pilar treliçado repete as combinações
            vezes[nome, int(k)] += 1
    com_par = set()
    for a, b in pares:
        um, outro = por_ponta.get(a, {}), por_ponta.get(b, {})
        com_par |= {a, b}
        linhas += [(nome, a[0] if a[0] == b[0] else f"{a[0]} e {b[0]}", *v) for nome, v in _emparelhadas([um, outro])]
    linhas += [(nome, a[0], *((np.zeros(6), v) if a[0] in do_outro_lado else (v, np.zeros(6)))) for a, dela in por_ponta.items() if a not in com_par
               for (nome, _vez), v in dela.items()]
    if not linhas:
        return {}, {}
    va, vb = (np.array([x[k] for x in linhas]) for k in (2, 3))
    ua, ub = _relativos(va, rd), _relativos(vb, rd_b)
    na_chapa = [(_no_plano_da_chapa(va, fora[0]), _no_plano_da_chapa(vb, fora[1]))] if any(fora) else []
    planos = [(ua, ub), *((_relativos(a, rd), _relativos(b, rd_b)) for a, b in na_chapa)]
    # o painel corta com M/z de cada viga: com alturas diferentes, valem a diferença dos momentos e a das forças nas mesas
    paineis, total = ((va[:, 4] - vb[:, 4]) / max(rd[4], rd_b[4]), ua[:, 4] - ub[:, 4]), np.hstack([ua, ub])
    juntos = [s * (va[:, 2] + vb[:, 2]) / max(rd[2], rd_b[2]) for s in (1, -1)] if na_alma else []
    achados = _governam([*_alvos(va, ua, rd, minimo), *_alvos(vb, ub, rd_b, minimo), *(s * q for q in paineis for s in (1, -1)), *juntos,
                         *(q for (a, b), (x, y) in zip(na_chapa, planos[1:]) for q in (*_alvos(a, x, rd, minimo), *_alvos(b, y, rd_b, minimo)))], total, minimo)

    def cobre(q: int, k: int) -> bool:
        """Também com os lados trocados, quando o detalhe é o mesmo nos dois."""
        return any(all(_cobre(p[i][q], p[0][k], minimo) and _cobre(p[1 - i][q], p[1][k], minimo) for p in planos) and all(abs(e[k]) <= minimo or s * e[q] * e[k] > 0 and abs(e[k]) <= abs(e[q]) + minimo
                                                                                      for e in paineis)
                   for i, s in (((0, 1), (1, -1)) if trocam else ((0, 1),)))
    ficam: list[int] = []
    for k in achados:
        if not any(cobre(q, k) for q in ficam):
            ficam.append(k)
    nomes = titulos([linhas[k][0] if len(demandas) == 1 else f"{linhas[k][0]}, {linhas[k][1]}" for k in ficam])
    return dict(zip(nomes, map(_caso, va[ficam]))), dict(zip(nomes, map(_caso, vb[ficam])))


DOS_SENTIDOS = re.compile(r"(?:, (?:borda do vão (?:tracionando|comprimindo)|torção (?:positiva|negativa)|quebra com a (?:menor|maior) torção e o (?:menor|maior) momento))+$")


def _sentidos(nome: str) -> tuple[str, tuple[str, ...]]:
    """(a combinação, os sentidos da borda, da torção e da quebra que `Verificador.esforcos_nas_ligacoes` põe depois dela)."""
    achou = DOS_SENTIDOS.search(nome)
    return (nome[:achou.start()], tuple(achou[0][2:].split(", "))) if achou else (nome, ())


def _na_combinacao(dela: dict, nome: str, vez: int):
    """O que a peça tem na combinação `nome`. A que não recebe a sucção local, a carga concentrada do piso (como a peça de um nó lido sem `posicoes`) ou a força da escada
    marinheiro e do guarda-corpo, fica com o da mesma combinação sem elas; a que recebe só outra dessas forças fica com a dela; e a que não tem os dois sentidos da borda ou da torção, com o que tem."""
    base, sentidos = _sentidos(nome)
    soma = next((x for x in sorted(SOMAS, key=len, reverse=True) if base.endswith(x)), "")
    inteira = base.removesuffix(soma)
    bases = dict.fromkeys((inteira, inteira.removesuffix(ve.LOCAL), sem_a_posicao(inteira)))
    quais = [base, *(b + x for b in bases for x in SOMAS if soma), *bases]
    partes = [", ".join(("", *p)) for n in range(len(sentidos), -1, -1) for p in combinations(sentidos, n)]
    return next(dela[n + p, v] for p in partes for n in quais for v in (vez, 0) if (n + p, v) in dela)


def _emparelhadas(delas: list[dict]) -> list[tuple[str, list]]:
    """[(combinação, o que cada peça tem nela)]. A combinação de uma peça cujos dois sentidos a outra separa entra só nos da outra; a de sentidos que não são os mesmos nas
    duas, em todos os pares."""
    saida: dict[tuple, tuple[str, list]] = {}
    com_sentido = [defaultdict(list) for _dela in delas]                     # (combinação, vez) → as chaves dela, nas peças que separam os sentidos
    for dela, por in zip(delas, com_sentido):
        for q in dela:
            if (lido := _sentidos(q[0]))[1]:
                por[lido[0], q[1]].append((q, lido[1]))
    for nome, vez in dict.fromkeys(q for dela in delas for q in dela):
        base, sentidos = _sentidos(nome)
        opcoes = []
        for dela, por in zip(delas, com_sentido):
            try:
                opcoes.append([((), _na_combinacao(dela, nome, vez))])
            except StopIteration:
                sem_soma = base.removesuffix(next((x for x in sorted(SOMAS, key=len, reverse=True) if base.endswith(x)), ""))      # a outra não recebe a escada, o guarda-corpo ou a sucção local
                exatas = por.get((base, vez)) or por.get((base, 0))
                outras = exatas or next((q for b in dict.fromkeys((sem_soma, sem_soma.removesuffix(ve.LOCAL), sem_a_posicao(sem_soma))) for v in (vez, 0) if (q := por.get((b, v)))), None)
                if not outras:
                    raise
                if exatas and any(set(s) > set(sentidos) for _q, s in exatas):         # os nomes da outra já trazem este par
                    break
                opcoes.append([(s, dela[q]) for q, s in outras])
        else:
            for escolha in product(*opcoes):
                todos = tuple(dict.fromkeys((*sentidos, *(x for s, _v in escolha for x in s))))
                saida.setdefault((base, vez, frozenset(todos)), (", ".join((base, *todos)), [v for _s, v in escolha]))
    return list(saida.values())


def _relativos(v: np.ndarray, rd: np.ndarray) -> np.ndarray:
    return np.where(np.abs(v / rd) < 1e-6, 0.0, v / rd)


def _caso(v) -> tuple[float, ...]:
    return tuple(round(float(x), 3) + 0.0 for x in v)


def titulos(bases: list[str]) -> list[str]:
    """Os nomes, com (2), (3)… nos repetidos."""
    feitos: list[str] = []
    for base in bases:
        titulo, j = base, 2
        while titulo in feitos:
            titulo, j = f"{base} ({j})", j + 1
        feitos.append(titulo)
    return feitos


def _alvos(v: np.ndarray, u: np.ndarray, rd: np.ndarray, minimo: float) -> list[np.ndarray]:
    """O que cada caso carrega em uma viga: governa o maior de cada linha."""
    n, vy, vz, mx, my, mz = u.T
    alvos = [sinal * c for c in (n, vy, vz, mx, my, mz) for sinal in (1, -1)]
    alvos += [sn * n + sm * my for sn in (1, -1) for sm in (1, -1)]                                        # as mesas
    alvos += [np.abs(u).sum(axis=1), np.abs(vz) + np.maximum(my, 0), np.abs(vz) + np.maximum(-my, 0), np.abs(vz) + np.maximum(n, 0),
              np.abs(n) + np.abs(my) + np.abs(mz), n + np.abs(mz), n + np.abs(my) + np.abs(mz)]
    if np.abs(mx).max() > minimo:                    # a torção que vai para os dois lados, cada um com o maior cortante
        alvos += [np.abs(vz) + np.maximum(mx, 0), np.abs(vz) + np.maximum(-mx, 0)]
    # os chumbadores, |M|/z + N/2: com z perto de quatro vezes Mpl/Npl, em relação ao perfil fica |m| + 2n
    alvos += [2 * n + np.abs(my), 2 * n + np.abs(mz), 2 * n + np.abs(my) + np.abs(mz)]
    corte = np.hypot(v[:, 1], v[:, 2])               # kN: com pouca compressão falta atrito na base, e o parafuso não se alivia
    alvos += [corte / rd[2] + n, (corte + 0.3 * v[:, 0]) / rd[2], np.where(corte > minimo * rd[2], corte / np.maximum(-v[:, 0], 1.0), 0.0)]
    return alvos


def _governam(alvos: list[np.ndarray], u: np.ndarray, minimo: float) -> list[int]:
    achados = list(dict.fromkeys(int(a.argmax()) for a in alvos if a.max() > minimo))
    if not achados:
        achados = [int(np.abs(u).sum(axis=1).argmax())]
    return sorted(achados, key=lambda k: -float(np.abs(u[k]).sum()))


def _cobre(maior: np.ndarray, menor: np.ndarray, folga: float) -> bool:
    if maior[0] < 0 and menor[0] > maior[0] + folga:
        return False
    return _cobrem(maior, menor, folga)


def _cobrem(maior: np.ndarray, menor: np.ndarray, folga: float) -> bool:
    return bool(np.all((np.abs(menor) <= folga) | (np.sign(menor) == np.sign(maior)) & (np.abs(menor) <= np.abs(maior) + folga)))


# --- os grupos ----------------------------------------------------------------------------------------------------------
@dataclass
class Grupo:
    no: str
    tipo: str                                        # o da calculadora, de partida
    perfis: tuple[str, str]
    lugares: list[Lugar]
    demandas: list[Demanda] = field(default_factory=list)
    lados: dict[tuple, int] = field(default_factory=dict)            # peças → lado, com `diferentes`
    diferentes: DoisLados | None = None


def envoltoria(d: Demanda, rd: np.ndarray) -> np.ndarray:
    """Os doze máximos de um lugar, de cada esforço nos dois sentidos, em relação à resistência do perfil."""
    u = d.valores / rd
    return np.concatenate([np.maximum(u.max(axis=0), 0.0), np.maximum(-u.min(axis=0), 0.0)])


def agrupar(edificio, projeto, dos: list[Lugar], esforcos: Esforcos | None, tolerancia: float = SEMELHANTES) -> list[Grupo]:
    """Os lugares de mesmo tipo e mesmos perfis, juntos enquanto nenhum fica mais que `tolerancia` abaixo da envoltória do grupo. Sem pórtico, só pelos
    perfis. As vigas dos dois lados do apoio ficam sempre juntas, na mesma conta (D-3262), também com perfis ou níveis diferentes (D-3266)."""
    itens, arrumacoes, como_e = {}, [], {}            # as arrumações de contraventamento já vistas, e a de cada pé
    ja_vista = lambda x, como: next((q for perfil, q in arrumacoes if perfil == (x.perfis, x.medidas) and nb.parecidas(q, como)), None)  # noqa: E731
    for x in dos:
        if x.calculavel:
            if como := nb.arrumacao(edificio, x):
                vista = ja_vista(x, como)
                if vista is None and _gira(x) and (vista := ja_vista(x, nb.arrumacao(edificio, girado(x)))) is not None:
                    x = girado(x)                    # o pé espelhado, girado, é o mesmo (D-3759)
                if vista is None:
                    vista = como
                    arrumacoes.append(((x.perfis, x.medidas), como))
                como_e[x.pecas] = vista
            d = esforcos.no_lugar(x) if esforcos is not None else None
            rd = resistencias_do_no(x, lambda perfil: aco_do_perfil(projeto, edificio, perfil))
            itens[x.pecas] = x, d, envoltoria(d, rd) if d is not None and len(d) else np.zeros(2 * len(rd))
    familias: dict[tuple, list] = defaultdict(list)
    for bloco, lado, dif in _blocos([x for x, _d, _e in itens.values()], lambda x: tipo_de_partida(x, itens[x.pecas][1])):
        deles = [itens[x.pecas] for x in bloco]
        tipos = [tipo_de_partida(x, d) for x, d, _e in deles]
        tipo = tipo_do_par(bloco[0].no, tipos, bloco[0].medida(1), dif) if dif else mais_rigido(bloco[0].no, tipos)
        env = [np.max([e for x, _d, e in deles if lado[x.pecas] == k], axis=0) for k in ((0, 1) if dif else (0,))]
        um = next(x for x in bloco if not lado[x.pecas])
        if dif:                                             # a diferença que não muda o detalhe não separa os pares (D-4373)
            dif = next((q[4] for q in familias if q[4] and q[0] == um.no and q[4].combina(dif)), dif)
        familias[(um.no, tipo, um.iguais, um.desnivel, dif, espelho_do_grupo(bloco), None if um.barras else fim_do_pilar(bloco, lado, dif), um.concreto and (um.concreto.altura, um.concreto.fck), como_e.get(um.pecas, ()), any(d is None for _x, d, _e in deles))].append((bloco, lado, np.concatenate(env)))
    saida = []
    for (no, tipo, (_no, perfis, *_), _nivel, dif, _espelho, _fim, _concreto, _nos, _sem), blocos in familias.items():
        for juntos in _juntar([e for _b, _l, e in blocos], tolerancia):
            meus = {x.pecas: lado[x.pecas] for k in juntos for bloco, lado, _e in (blocos[k],) for x in bloco}
            deles = [q for pecas, q in itens.items() if pecas in meus]
            if deles[0][0].girada:                   # o detalhe é o do primeiro, como ele está no modelo
                deles = [(girado(x), d and d.girada(), e) for x, d, e in deles]
            saida.append(Grupo(no, tipo, perfis, [x for x, _d, _e in deles], [d for _x, d, _e in deles if d is not None], meus, dif))
    return sorted(saida, key=lambda g: (lgp.NOS.index(g.no) if g.no != lgp.BASE else -1, g.perfis, min(tuple(reversed(x.ponto)) for x in g.lugares)))


def mais_rigido(no: str, tipos) -> str:
    """O tipo que serve às duas vigas opostas: basta uma com momento para a ligação das duas começar pelo que o leva."""
    return min(tipos, key=TIPOS_DO_NO[no].index)


def tipo_do_par(no: str, tipos, apoio: Medida, dif: DoisLados) -> str:
    """O primeiro tipo, a partir do mais rígido deles, em que as duas vigas diferentes cabem juntas; vazio quando em nenhum. Com viga inclinada, que não tem ligação
    flexível, a de topo não cede a vez à soldada, que é rígida e fica à escolha (D-4376)."""
    todos, tipos = TIPOS_DO_NO[no], list(tipos)
    if no == lgp.JOELHO:
        return lt.JOELHO if _joelhos_montam(dif) else ""
    servem = todos[todos.index(mais_rigido(no, tipos)):]
    if any(map(_de_u, dif.perfis)) and set(tipos) != {lt.CHAPA_SIMPLES}:            # a que leva momento à ligação não cai na chapa simples: sem outra, fica na conta dela
        servem = [t for t in servem if t in (lt.TOPO, lt.SOLDADA)]
    return next((t for t in servem if not (t == lt.SOLDADA and dif.inclinada) and juntas_montam(no, t, apoio, dif)), "")


def _blocos(dos: list[Lugar], tipo) -> list[tuple[list[Lugar], dict[tuple, int], DoisLados | None]]:
    """Os lugares que não se separam, pelas vigas opostas: (lugares, lado de cada um, o que os lados têm de diferente)."""
    pares, onde = opostas(dos, MESMO_PAINEL), {x.pecas: k for k, x in enumerate(dos)}
    ligados = lambda quais: _ligados(len(dos), [(onde[a[0].pecas], onde[b[0].pecas]) for a, b in quais])  # noqa: E731
    mesmos = [(a, b) for a, b in pares if iguais(a, b)]
    presos, saida, feitos = {x.pecas for par in mesmos for x, _k in par}, [], set()
    for ks in ligados([par for par in pares if not iguais(*par) and not presos & {x.pecas for x, _k in par}]):
        bloco = [dos[k] for k in ks]
        if len(bloco) == 1:
            continue
        try:
            lado, dif = lados(bloco)
        except lmef.LigacaoInvalida:
            continue
        if dif is not None and tipo_do_par(bloco[0].no, map(tipo, bloco), bloco[0].medida(1), dif):
            saida.append((bloco, lado, dif))
            feitos |= set(ks)
    for ks in ligados(mesmos):
        if not feitos & set(ks):
            bloco = [dos[k] for k in ks]
            try:
                espelho_do_grupo(bloco)
                saida.append((bloco, {x.pecas: 0 for x in bloco}, None))
            except lmef.LigacaoInvalida:
                saida += [([x], {x.pecas: 0}, None) for x in bloco]
    return sorted(saida, key=lambda b: onde[b[0][0].pecas])


def _ligados(n: int, pares) -> list[list[int]]:
    bloco = list(range(n))
    for a, b in pares:
        velho, novo = bloco[b], bloco[a]
        bloco = [novo if q == velho else q for q in bloco]
    return [[k for k, q in enumerate(bloco) if q == b] for b in dict.fromkeys(bloco)]


def _juntar(envs: list[np.ndarray], tolerancia: float) -> list[list[int]]:
    """Do mais carregado para o menos: cada um entra no primeiro grupo em que todos continuam perto da envoltória."""
    grupos: list[tuple[list[int], np.ndarray, np.ndarray]] = []           # quem, o maior e o menor de cada esforço
    for k in sorted(range(len(envs)), key=lambda k: (-float(envs[k].sum()), k)):
        for g, (quem, maior, menor) in enumerate(grupos):
            alto, baixo = np.maximum(maior, envs[k]), np.minimum(menor, envs[k])
            if np.all(baixo >= (1.0 - tolerancia) * alto - MIUDO):
                grupos[g] = ([*quem, k], alto, baixo)
                break
        else:
            grupos.append(([k], envs[k], envs[k]))
    return [sorted(quem) for quem, _a, _b in grupos]


def tipo_de_partida(x: Lugar, d: Demanda | None) -> str:
    """A ponta rotulada no pórtico começa pela chapa simples na alma, menos no tubo e na viga inclinada; a que tem momento ou torção que conte, pela chapa de topo: a chapa
    simples, de um lado só da alma, quase não segura o giro (D-4047)."""
    if d is not None and d.rotulada and not (x.no in lgp.NO_APOIO and (_de_tubo(x.perfis[0]) or x.medida(0).sobe)) and not _torce(x, d):
        return lt.CHAPA_SIMPLES
    return cabem(x.no, x.medida(0), x.medida(1), x.desnivel)[0][0] if x.no in lgp.NO_APOIO else TIPOS_DO_NO[x.no][0]


def _torce(x: Lugar, d: Demanda) -> bool:
    return bool(np.abs(d.valores[:, 3]).max(initial=0.0) > MIUDO * resistencias(x.perfis[0], FY_BAIXO)[3])


def aco_do_perfil(projeto, edificio, perfil: str) -> str:
    chave = ve.CRITERIO_DO_ACO[pf.perfil(perfil).familia]
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
