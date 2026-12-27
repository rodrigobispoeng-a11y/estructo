"""MET.29: os lugares da estrutura que recebem ligação, os esforços do pórtico em cada um e a sugestão de grupos com o mesmo detalhe. Sem Qt.

Os esforços são os da verificação dos perfis (`aco.verificacao_edificio.Verificador`), combinação por combinação, na face do apoio e nos eixos da
calculadora «Ligação metálica»: a ação do resto da viga na ligação, com X saindo do apoio, Z para cima e Y completando (D-3260).
Os grupos juntam os lugares de mesmos perfis cujos esforços ficam perto da envoltória do grupo, que é com que ele se dimensiona (D-3261).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

from estructo import criterios as cr
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lmef
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import na_altura, secao
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import ligacoes_portico as gp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.elementos import APOIOS_PILAR

GAMA = 1.10                      # γa1 da NBR 8800, só para medir o esforço em relação ao perfil
NO_PE = 0.02                     # m, do pé da barra ao nível da base: a mesma distância em que o pórtico a apoia
TORTA = 0.02                     # tangente: a viga mais inclinada que isto não é a da calculadora
PERTO = 0.02                     # m, entre os eixos das duas vigas opostas, ao longo da viga que as apoia
MESMO_NIVEL = 0.005              # m, entre as vigas dos dois lados do pilar que recebem o mesmo detalhe e a mesma conta
NO_TOPO = 1.0                    # m, da cumeeira à ponta de viga ligada a um pilar embaixo dela
PERTO_DO_NO = 1.5                # m, da face do apoio às peças do lado oposto, com o painel
MESMO_PAINEL = gp.MESMO_PAINEL    # m, entre as que dividem o painel da alma dele, em qualquer altura
SEMELHANTES = 0.30               # um lugar entra no grupo se os esforços dele não ficam mais que isto abaixo da envoltória
MIUDO = 0.05                     # diferença, em relação à resistência do perfil, que não separa ninguém
SEM_MOMENTO = 1e-3               # kN·m na ponta da barra: abaixo disto ela é rotulada
SO_FORMA = "ASTM A572 Gr. 50"    # o aço não conta para saber se as peças cabem
MESMAS = {"altura": 2.0, "cone": 0.001}          # mm e m/m: diferença entre duas vigas de altura variável que não é diferença
COMPONENTES = ("N", "Vy", "Vz", "Mx", "My", "Mz")
EM_PILAR = (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS)          # do mais rígido ao menos
TIPOS_DO_NO = {lgp.MESA: EM_PILAR, lgp.ALMA: EM_PILAR, lgp.VIGA: (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.TOPO),
               lgp.BASE: (lt.BASE,), lgp.EMENDA: (lt.EMENDA_TOPO, lt.EMENDA_TALAS), lgp.JOELHO: (lt.JOELHO,), lgp.CUMEEIRA: (lt.CUMEEIRA,)}


@dataclass(frozen=True)
class Ponta:
    """Uma ocorrência da ligação: onde fica e os eixos de N, Vy e Vz na calculadora, com X do apoio para dentro da peça. `peca` é a que traz o
    esforço."""
    peca: str
    o: tuple
    X: tuple
    Y: tuple
    Z: tuple


@dataclass(frozen=True)
class Medida:
    """Uma barra como chega à ligação. Na altura variável, `altura` é a que ela tem ali e o resto, o que a calculadora pede dela (AS.4j)."""
    perfil: str
    altura: float = 0.0                              # mm; nada = o perfil não varia
    ponta: int = 0
    comprimento: float = 0.0                         # m
    reta: str = lt.CIMA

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
            return cls(d["perfil"])
        ponta = d.get("ponta", 0)
        return cls(d["perfil"], d.get("altura") or 1000 * na_altura(d["perfil"], float(ponta)).h, ponta, d["comprimento"], d.get("reta", lt.CIMA))

    def barra(self, nome: str, aco: str) -> lt.Barra:
        return gd.barra(nome, self.perfil, aco, self.ponta, self.comprimento, self.altura, self.reta)

    @property
    def h(self) -> float:
        """mm"""
        return self.altura or 1000 * secao(self.perfil).h

    @property
    def cone(self) -> float:
        return self.barra("", SO_FORMA).cone if self.altura else 0.0

    def difere(self, outra: Medida, nome: str, vezes: float = 1.0) -> str:
        """O que não é igual, com o valor daqui e o de lá; vazio quando nada. `vezes`: da tolerância."""
        if self.perfil != outra.perfil:
            return f"o perfil {nome} no nó é {self.perfil}, e o cálculo usou {outra.perfil}"
        if not self.altura:
            return ""
        if abs(self.altura - outra.altura) > vezes * MESMAS["altura"]:
            return f"a altura {nome} na ligação é {self.altura:.0f} mm, e o cálculo usou {outra.altura:.0f} mm"
        if abs(self.cone - outra.cone) > vezes * MESMAS["cone"]:
            return f"a altura {nome} muda {_por_metro(self.cone)}, e o cálculo usou {_por_metro(outra.cone)}"
        return "" if self.reta == outra.reta else f"a mesa {nome} que segue reta não é a do cálculo"


def _por_metro(cone: float) -> str:
    return f"{1000 * cone:+.0f} mm por metro".replace("-", "−")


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
    forma: int = 0                                   # neles e na altura variável, igual nos nós de mesmos ângulos e alturas
    medidas: tuple[Medida, Medida] | tuple[()] = ()  # da viga e do apoio, quando algum tem altura variável
    cone_outro: float | None = None                  # na emenda, `Parametros.cone_outro`
    mesa_de_baixo: bool = False                      # a viga chega à mesa de baixo do pilar de mesas diferentes
    baixos: tuple[bool, ...] = ()                    # da que chega às duas mesas dele, em quais `pontas` é a de baixo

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
        """O que as barras de altura variável e a abertura do outro lado da emenda têm de diferente."""
        for k, nome in enumerate(("da viga", "do pilar" if self.no == lgp.BASE else "do apoio")):
            if self.perfis[k] and (difere := self.medida(k).difere(outro.medida(k), nome, vezes)):
                return difere
        a, b = (x.cone_outro if x.cone_outro is not None else -x.medida(0).cone for x in (self, outro))
        return f"a altura da viga do outro lado da emenda muda {_por_metro(a)}, e o cálculo usou {_por_metro(b)}" \
            if self.no == lgp.EMENDA and abs(a - b) > vezes * MESMAS["cone"] else ""


# --- os lugares ---------------------------------------------------------------------------------------------------------
def lugares(edificio) -> list[Lugar]:
    """Os pés de pilar, as pontas de viga e barra em cada apoio e as emendas de peças alinhadas, de baixo para cima."""
    todas = {i: q for i, q in ps.pecas(edificio).items() if q[0] != ps.CHAPA}
    saida: list[Lugar] = []
    if not todas:
        return saida
    prumos = _barras_na_base(edificio)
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
    # a ponta que está num pilar não se liga também à viga que passa por ele
    saida = [x for x in saida if not (len(x.pecas) == 2 and x.pontas and todas[x.pecas[1]][0] != ps.PILAR and x.no != lgp.EMENDA and all(
        any(p.peca == q.peca and math.dist(p.o, q.o) < 0.6 and np.dot(p.X, q.X) > 0.9 for q in no_pilar) for p in x.pontas))]
    return sorted(_com_forma(saida), key=lambda x: (round(x.ponto[2], 2), round(x.ponto[1], 2), round(x.ponto[0], 2), x.pecas))


def _segue_na_linha(edificio, lidas, i: str, j: str, nos: list[gp.No]) -> bool:
    """Duas vigas na mesma linha, uma delas de altura variável, são emenda, e não cumeeira. Com perfis diferentes a cumeeira não as aceita: o motivo é o da emenda."""
    a, b = (lidas[k][0].nome for k in (i, j))
    if any(n.tipo != lgm.CUMEEIRA for n in nos) or not (pf.medidas_do_variavel(a) or pf.medidas_do_variavel(b)):
        return False
    x = _emenda(edificio, i, j)
    return x is not None and (x.calculavel or gp.canonico(a) != gp.canonico(b))


def _com_forma(dos: list[Lugar]) -> list[Lugar]:
    """Os de altura variável com o número da forma: o mesmo nos que recebem o mesmo detalhe."""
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
    return gl._Obra(edificio, lgm.LigacaoMetalica(tipo=tipo, pecas=list(pecas)))  # noqa: SLF001


def _t(v) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in v)


def _ponta(peca: str, o, X, Z) -> Ponta:
    return Ponta(peca, _t(o), _t(X), _t(np.cross(Z, X)), _t(Z))


def _de_i(nome: str) -> bool:
    return pf.perfil(nome).forma == "I"


def _barras_na_base(edificio) -> set[str]:
    """As barras «Pilar» com o pé no nível mais baixo do edifício (AS.4l)."""
    barras = [b for b in edificio.barras_metalicas if b.funcao == bm.PILAR]
    cotas = [i.cota for i in edificio.instancias()] if barras else []
    return {b.id for b in barras if abs(min(b.inicio[2], b.fim[2]) - min(cotas)) <= NO_PE} if cotas else set()


def _pe(edificio, i: str, todas) -> Lugar:
    q, pe, fora = min(((q, p, n) for q in _obra(edificio, lgm.BASE, [i]).de[i] for p, n in gl._pontas(q)), key=lambda t: t[1][2])  # noqa: SLF001
    motivo = "" if _de_i(q.nome) and fora[2] < -0.9999 else f"base de {q.nome}: a calculadora só tem perfil I ou H a prumo"
    if motivo and q.secao1:
        motivo += ". Lance o pilar a prumo e deixe a mesa de fora reta pela posição do perfil"
    motivo = _sem_bloco(todas[i][1], pe, todas) or motivo
    alma, meio, medidas = q.R[:, 2], pe, ()
    if q.secao1 and not motivo:
        alma, meio, medida = _pe_variavel(q, pe)
        medidas = Medida(""), medida
    ponta = _ponta(i, meio, np.array([0.0, 0.0, 1.0]), alma)                         # N, Vy e Vz da base: para cima, nas mesas e na alma
    return Lugar((i,), "" if motivo else lgp.BASE, _t(meio), ("", medidas[1].perfil if medidas else q.nome), (ponta,), motivo, medidas=medidas)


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
    tem_viga = _de_i(viga) or pf.perfil(viga).forma == "T"
    no = lgp.VIGA if True not in em_pe else lgp.MESA if na_mesa == {True} else lgp.ALMA
    niveis = [_topo_do_apoio(x) - (x.h or 1000 * secao(viga).h) / 2 for x in es] if no == lgp.VIGA and tem_viga else [0.0]
    medidas, tortas = (), [abs(x.tan) for x in es]
    if tem_viga and _de_i(apoio) and (e.mesas or e.apoio is not None):
        lidas = [_da_viga(x) for x in es]
        medidas, tortas = (lidas[0][0], _do_apoio(e)), [t for _m, t in lidas]
        viga, apoio = (m.perfil for m in medidas)
    if not tem_viga:
        motivo = f"{viga}: a calculadora só tem viga de perfil I, H ou T"
    elif not _de_i(apoio):
        motivo = f"{'viga de apoio' if no == lgp.VIGA else 'pilar'} {apoio}: a calculadora só tem apoio de perfil I ou H"
    elif no != lgp.VIGA and True in na_mesa and e.apoio is not None:
        motivo = f"o pilar {apoio} tem altura variável: ligue a viga na mesa dele com o joelho de pórtico"
    elif len(em_pe) > 1 or len(na_mesa) > 1 or max(niveis) - min(niveis) > 1000 * MESMO_NIVEL:
        motivo = "chega a lugares diferentes do mesmo apoio"
    elif no == lgp.VIGA and na_mesa == {True}:
        motivo = "não chega à alma da viga de apoio"
    elif medidas and any((m.difere(medidas[0], "") or _do_apoio(x).difere(medidas[1], "")) for x, (m, _t) in zip(es, lidas)):
        motivo = "as pontas da viga chegam ao apoio com alturas diferentes"
    elif max(tortas) > TORTA:
        motivo = f"chega inclinada {'à viga de apoio' if no == lgp.VIGA else 'ao pilar'}"
    elif no != lgp.MESA and any(abs(float(x.w.R[:, 0] @ (x.Z if x.em_pe else x.Y))) < math.cos(TORTA) for x in es):
        motivo = "o apoio é inclinado"
    else:
        motivo = "" if (cabe := cabem(no, *(medidas or (Medida(viga), Medida(apoio))), float(round(niveis[0]))))[0] else cabe[1]
    pontas = tuple(_ponta(i, x.o, x.X, x.Z) for x in es)
    de_baixo, duas = no == lgp.MESA and all(baixos), no == lgp.MESA and len(set(baixos)) > 1
    return Lugar((i, j), "" if motivo else no, _t(e.o), (viga, apoio), pontas, motivo, float(round(niveis[0])), forma=2 if duas else int(de_baixo), medidas=medidas,
                 mesa_de_baixo=de_baixo, baixos=baixos if duas else ())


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


@lru_cache(maxsize=4096)
def cabem(no: str, viga: Medida, apoio: Medida, desnivel: float) -> tuple[tuple[str, ...], str]:
    """(os tipos de ligação que se montam com as medidas usuais, o motivo quando nenhum serve). Na mesa do pilar todos começam."""
    if no == lgp.MESA:
        return TIPOS_DO_NO[no], ""
    servem, motivo = [], ""
    for tipo in TIPOS_DO_NO[no]:
        try:
            p = lt.sugerir(tipo, viga.barra("Viga", SO_FORMA), apoio.barra("Pilar", SO_FORMA), apoio=no, desnivel=desnivel)
            lt.montar(replace(p, casos={"": (0.0,) * 6}))
            servem.append(tipo)
        except lmef.LigacaoInvalida as erro:
            motivo = str(erro)
    return tuple(servem), motivo


pf.ao_mudar(cabem.cache_clear)


def _emenda(edificio, i: str, j: str) -> Lugar | None:
    try:
        obra = _obra(edificio, lgm.EMENDA_TOPO, (i, j))
    except lgm.LigacaoInvalida:                      # a dupla cantoneira não tem emenda
        return None
    pontas = {k: np.array([gl._meio_em(q, float(q.local(p)[0])) for q in obra.de[k] for p, _n in gl._pontas(q)]) for k in (i, j)}  # noqa: SLF001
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
    de, ate, perto = [c - PERTO_DO_NO for c in meu.ponto], [c + PERTO_DO_NO for c in meu.ponto], [meu]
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


def _abre(x: Lugar) -> bool:
    return x.no == lgp.JOELHO and bool(pf.medidas_do_variavel(x.perfis[1]))


def _topo(a: tuple[Lugar, int]) -> float:
    return 1000 * a[0].pontas[a[1]].o[2] + a[0].medida(0).h / 2


@dataclass(frozen=True)
class DoisLados:
    """O que as duas vigas opostas têm de diferente: perfil e desnível, este como a calculadora o conta (`Parametros.desnivel`)."""
    perfis: tuple[str, str]
    desniveis: tuple[float, float]
    medidas: tuple[Medida, Medida] | tuple[()] = ()  # quando alguma tem altura variável
    formas: tuple[int, int] = (0, 0)                 # `Lugar.forma` dos dois joelhos
    joelhos: tuple[gp.No, gp.No] | tuple[()] = field(default=(), compare=False)
    mesa_de_baixo: bool = False                      # a primeira viga chega à mesa de baixo do pilar de mesas diferentes

    def medida(self, k: int) -> Medida:
        return self.medidas[k] if self.medidas else Medida(self.perfis[k])

    def combina(self, outro: DoisLados) -> bool:
        return (self.perfis, self.formas, self.mesa_de_baixo) == (outro.perfis, outro.formas, outro.mesa_de_baixo) and not any(self.medida(k).difere(outro.medida(k), "") for k in (0, 1)) and all(abs(a - b) <= 1000 * MESMO_NIVEL for a, b in zip(self.desniveis, outro.desniveis))


def _dois_lados(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> DoisLados:
    if a[0].no == lgp.JOELHO:
        joelhos = a[0].quadro, b[0].quadro
        return DoisLados((a[0].perfis[0], b[0].perfis[0]), (0.0, round(joelhos[0].desnivel(joelhos[1]), 1) + 0.0), formas=(a[0].forma, b[0].forma), joelhos=joelhos, mesa_de_baixo=a[0].mesa_de_baixo)
    na_viga = a[0].no == lgp.VIGA
    return DoisLados((a[0].perfis[0], b[0].perfis[0]), (a[0].desnivel, b[0].desnivel) if na_viga else (0.0, float(round(_topo(a) - _topo(b)))),
                     (a[0].medida(0), b[0].medida(0)) if a[0].medida(0).altura or b[0].medida(0).altura else (), mesa_de_baixo=a[0].embaixo(a[1]))


def lados(dos: list[Lugar], ja: dict[tuple, int] | None = None) -> tuple[dict[tuple, int], DoisLados | None]:
    """(o lado de cada lugar, o que os lados têm de diferente). Com um detalhe só, tudo é lado 0. Senão, todo lugar tem de ter a viga oposta em `dos`, e todos os
    pares têm de ser iguais entre si. O lado 0 é o da viga mais alta (no
    pilar de mesas diferentes, o da mesa de cima), ou o que `ja` disser."""
    um_so = len({(x.no, x.perfis, x.forma) for x in dos}) == 1 and max(x.desnivel for x in dos) - min(x.desnivel for x in dos) <= 1000 * MESMO_NIVEL
    pares = opostas(dos, MESMO_PAINEL)
    try:
        if um_so and all(iguais(a, b) for a, b in pares):
            return {x.pecas: 0 for x in dos}, None
        return _dividir(dos, pares, ja or {})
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
    alto = lambda q: (*_de_referencia(q[0]), not q[0].embaixo(q[1]), q[0].medida(0).h, q[0].perfis[0], round(_topo(q)), *_subida(q[0]))  # noqa: E731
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
        g = lt.montar(lt.sugerir_outra(p, b, d.desniveis[1]))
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
    valores: np.ndarray                              # n × (N, Vy, Vz, Mx, My, Mz)
    rotulada: bool = False                           # a barra do pórtico não leva momento à ponta
    ponta: np.ndarray | None = None                  # de qual ocorrência do lugar é cada linha; nada = só há uma

    def __len__(self) -> int:
        return len(self.nomes)


class Esforcos:
    """Lê do pórtico resolvido os esforços na ponta de cada peça."""

    def __init__(self, projeto, edificio, portico, checar=None) -> None:
        self.v = ve.Verificador(projeto, edificio, portico, checar)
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
        self._prontos: dict[int, np.ndarray] = {}

    def no_lugar(self, x: Lugar) -> Demanda | None:
        """None quando o pórtico não tem a peça."""
        lidos = [self._reacao(p) if x.no == lgp.BASE else self._na_ponta(p) for p in x.pontas]
        if not lidos or any(q is None for q in lidos):
            return None
        valores, rotulada = np.concatenate([q[1] for q in lidos]), x.no in lgp.NO_APOIO and all(q[2] for q in lidos)
        if rotulada:                                 # a rótula do pórtico está no eixo do apoio; a da ligação, na face dele (D-3260)
            valores[:, 3:] = 0.0
        return Demanda([n for q in lidos for n in q[0]], valores, rotulada, np.repeat(np.arange(len(lidos)), [len(q[0]) for q in lidos]))

    def _reacao(self, p: Ponta) -> tuple[list[str], np.ndarray, bool] | None:
        """O que chega ao pé pela peça e pelas outras barras dele, combinação por combinação: juntas são a reação da base, no eixo que a peça tem no pórtico e na cota
        da placa. A força de cada barra entra onde ela chega, com o momento da distância a esse ponto (D-3390 e D-3960)."""
        r = self._na_ponta(p)
        if r is None:
            return None
        eixos, (avanco, outras) = np.array([p.X, p.Y, p.Z]), self._no_pe(p)

        def levado(valores, braco):
            return valores + np.column_stack([np.zeros((len(valores), 3)), np.cross(eixos @ braco, valores[:, :3])])
        r = r[0], levado(r[1], avanco), r[2]
        for i, perto, longe, braco in outras:
            nomes, valores, _rotulada = self._na_ponta(replace(p, o=tuple(perto)), i, (longe - perto) / np.linalg.norm(longe - perto))
            if (linhas := _mesmas_combinacoes(r[0], nomes)) is None:
                return None
            r = r[0], r[1] + levado(valores, braco)[linhas], False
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

    def _na_ponta(self, p: Ponta, peca: str = "", para_dentro=None) -> tuple[list[str], np.ndarray, bool] | None:
        """(combinações, esforços nos eixos de `p`, se a ponta é rotulada). `peca` e `para_dentro`: outra barra na mesma ponta e a direção dela."""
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
        if melhor is None or melhor[0] > 1.0:
            return None
        _longe, k, b, t, e = melhor
        if k not in self._prontos:
            self._prontos[k] = self.v._esforcos(k)  # noqa: SLF001
        ests, sentido = self.v._estacoes[k][0], float(e @ X)  # noqa: SLF001
        no = na_secao(self._prontos[k], ests, b.id, 0.0 if sentido > 0 else math.inf, sentido)
        s = no if peca else na_secao(self._prontos[k], ests, b.id, t, sentido)            # a outra barra, sempre na ponta: o afastamento dela muda o comprimento entre nós
        rotulada = bool(np.abs(no[:, 3:]).max() < SEM_MOMENTO)
        s = s if sentido > 0 else -s
        ex, ey, ez = (np.array(v) for v in self.eixos[b.id])
        F = s[:, 0:1] * ex + s[:, 1:2] * ey + s[:, 2:3] * ez
        M = s[:, 3:4] * ex + s[:, 4:5] * ey + s[:, 5:6] * ez
        return list(self.v._nomes_da(k)), np.column_stack([F, M]) @ np.kron(np.eye(2), np.array([p.X, p.Y, p.Z]).T), rotulada  # noqa: SLF001


def _mesmas_combinacoes(de: list[str], em: list[str]) -> list[int] | None:
    """A linha de `em` de cada combinação de `de`. A que se repete, como no banzo com a curvatura inicial para os dois lados, casa com a de mesma ordem ou, se a
    outra barra só a tem uma vez, com essa."""
    onde, vez, saida = defaultdict(list), Counter(), []
    for k, n in enumerate(em):
        onde[n].append(k)
    for n in de:
        if not onde[n]:
            return None
        saida.append(onde[n][min(vez[n], len(onde[n]) - 1)])
        vez[n] += 1
    return saida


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


def casos_de_calculo(demandas: dict[str, Demanda], rd: np.ndarray, minimo: float = 0.005) -> dict[str, tuple[float, ...]]:
    """Os casos que governam, entre todas as combinações e lugares: os extremos de cada esforço e das somas que carregam as mesas e os parafusos.
    Sai o caso que outro cobre em todos os esforços, com o mesmo sinal; na compressão, só o de mesma compressão, porque ela alivia parafusos e
    chumbadores."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {}
    v = np.concatenate([d.valores for d in demandas.values()])
    u = _relativos(v, rd)
    achados = _governam(_alvos(v, u, rd, minimo), u, minimo)
    ficam: list[int] = []
    for k in achados:
        if not any(_cobre(u[q], u[k], minimo) for q in ficam):
            ficam.append(k)
    return dict(zip(titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam]), map(_caso, v[ficam])))


def casos_dos_dois_lados(demandas: dict[str, Demanda], pares, rd: np.ndarray, minimo: float = 0.005, rd_da_outra: np.ndarray | None = None,
                         do_outro_lado=(), na_alma: bool = False, trocam: bool = True) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam quando há viga dos dois lados do pilar: (os da viga, os da oposta na mesma combinação). `pares`: ((lugar, ponta), (lugar,
    ponta)) opostas. Além do que carrega cada lado, entra o que carrega o painel da alma do pilar: a diferença entre os momentos, porque X de cada
    viga sai do nó e momentos iguais se equilibram (D-3262). A ponta sem par vai com a oposta descarregada.
    Com detalhes diferentes, `rd_da_outra` é a do perfil do lado 1 e `do_outro_lado`, os lugares dele, que vêm em segundo nos pares. `na_alma`: os parafusos podem
    atravessar a alma do apoio e levar os cortantes das duas. `trocam`: com o mesmo detalhe, os esforços de um lado também servem ao outro; não no pilar de mesas diferentes."""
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
        linhas += [(q[0], a[0] if a[0] == b[0] else f"{a[0]} e {b[0]}", _na_combinacao(um, *q), _na_combinacao(outro, *q)) for q in {**um, **outro}]
    linhas += [(nome, a[0], *((np.zeros(6), v) if a[0] in do_outro_lado else (v, np.zeros(6)))) for a, dela in por_ponta.items() if a not in com_par
               for (nome, _vez), v in dela.items()]
    if not linhas:
        return {}, {}
    va, vb = (np.array([x[k] for x in linhas]) for k in (2, 3))
    ua, ub = _relativos(va, rd), _relativos(vb, rd_b)
    # o painel corta com M/z de cada viga: com alturas diferentes, valem a diferença dos momentos e a das forças nas mesas
    paineis, total = ((va[:, 4] - vb[:, 4]) / max(rd[4], rd_b[4]), ua[:, 4] - ub[:, 4]), np.hstack([ua, ub])
    juntos = [s * (va[:, 2] + vb[:, 2]) / max(rd[2], rd_b[2]) for s in (1, -1)] if na_alma else []
    achados = _governam([*_alvos(va, ua, rd, minimo), *_alvos(vb, ub, rd_b, minimo), *(s * q for q in paineis for s in (1, -1)), *juntos], total, minimo)

    def cobre(q: int, k: int) -> bool:
        """Também com os lados trocados, quando o detalhe é o mesmo nos dois."""
        return any(_cobre(x[q], ua[k], minimo) and _cobre(y[q], ub[k], minimo) and all(abs(e[k]) <= minimo or s * e[q] * e[k] > 0 and abs(e[k]) <= abs(e[q]) + minimo
                                                                                      for e in paineis)
                   for x, y, s in (((ua, ub, 1), (ub, ua, -1)) if trocam else ((ua, ub, 1),)))
    ficam: list[int] = []
    for k in achados:
        if not any(cobre(q, k) for q in ficam):
            ficam.append(k)
    nomes = titulos([linhas[k][0] if len(demandas) == 1 else f"{linhas[k][0]}, {linhas[k][1]}" for k in ficam])
    return dict(zip(nomes, map(_caso, va[ficam]))), dict(zip(nomes, map(_caso, vb[ficam])))


def _na_combinacao(dela: dict, nome: str, vez: int) -> np.ndarray:
    """Os esforços na combinação `nome`; a peça que não recebe a sucção local fica com os da mesma combinação sem ela."""
    base = nome.removesuffix(ve.LOCAL)
    return next(dela[q] for q in ((nome, vez), (nome, 0), (base, vez), (base, 0)) if q in dela)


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
    itens = {}
    for x in dos:
        if x.calculavel:
            d = esforcos.no_lugar(x) if esforcos is not None else None
            perfil = x.perfis[x.no == lgp.BASE]
            rd = resistencias(perfil, buscar_aco(aco_do_perfil(projeto, edificio, perfil)).fy, x.medida(1) if x.no == lgp.BASE else None)
            itens[x.pecas] = x, d, envoltoria(d, rd) if d is not None and len(d) else np.zeros(12)
    familias: dict[tuple, list] = defaultdict(list)
    for bloco, lado, dif in _blocos([x for x, _d, _e in itens.values()], lambda x: tipo_de_partida(x, itens[x.pecas][1])):
        deles = [itens[x.pecas] for x in bloco]
        tipos = [tipo_de_partida(x, d) for x, d, _e in deles]
        tipo = tipo_do_par(bloco[0].no, tipos, bloco[0].medida(1), dif) if dif else mais_rigido(bloco[0].no, tipos)
        env = [np.max([e for x, _d, e in deles if lado[x.pecas] == k], axis=0) for k in ((0, 1) if dif else (0,))]
        um = next(x for x in bloco if not lado[x.pecas])
        familias[(um.no, tipo, um.perfis, um.desnivel, um.forma, dif, any(d is None for _x, d, _e in deles))].append((bloco, lado, np.concatenate(env)))
    saida = []
    for (no, tipo, perfis, _nivel, _forma, dif, _sem), blocos in familias.items():
        for juntos in _juntar([e for _b, _l, e in blocos], tolerancia):
            meus = {x.pecas: lado[x.pecas] for k in juntos for bloco, lado, _e in (blocos[k],) for x in bloco}
            deles = [q for pecas, q in itens.items() if pecas in meus]
            saida.append(Grupo(no, tipo, perfis, [x for x, _d, _e in deles], [d for _x, d, _e in deles if d is not None], meus, dif))
    return sorted(saida, key=lambda g: (lgp.NOS.index(g.no) if g.no != lgp.BASE else -1, g.perfis, min(tuple(reversed(x.ponto)) for x in g.lugares)))


def mais_rigido(no: str, tipos) -> str:
    """O tipo que serve às duas vigas opostas: basta uma com momento para a ligação das duas começar pelo que o leva."""
    return min(tipos, key=TIPOS_DO_NO[no].index)


def tipo_do_par(no: str, tipos, apoio: Medida, dif: DoisLados) -> str:
    """O primeiro tipo, a partir do mais rígido deles, em que as duas vigas diferentes cabem juntas; vazio quando em nenhum."""
    todos = TIPOS_DO_NO[no]
    if no == lgp.JOELHO:
        return lt.JOELHO if _joelhos_montam(dif) else ""
    return next((t for t in todos[todos.index(mais_rigido(no, tipos)):] if juntas_montam(no, t, apoio, dif)), "")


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
            saida.append(([dos[k] for k in ks], {dos[k].pecas: 0 for k in ks}, None))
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
    """A ponta rotulada no pórtico começa pela chapa simples na alma; a que tem momento, pela chapa de topo."""
    if d is not None and d.rotulada:
        return lt.CHAPA_SIMPLES
    return cabem(x.no, x.medida(0), x.medida(1), x.desnivel)[0][0] if x.no in lgp.NO_APOIO else TIPOS_DO_NO[x.no][0]


def aco_do_perfil(projeto, edificio, perfil: str) -> str:
    chave = ve.CRITERIO_DO_ACO[pf.perfil(perfil).familia]
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
