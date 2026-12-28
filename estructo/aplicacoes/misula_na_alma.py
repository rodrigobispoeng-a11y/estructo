"""MET.25n, MET.25o e MET.25p: a viga na alma do pilar, no eixo de menor inércia dele, com mísula (D-4002), soldada direto (D-4003) ou por chapa de topo, parafusada (D-4004) ou soldada
em volta (D-4005). MET.25r: e a viga na parede do pilar de tubo retangular (D-4006), que aqui faz as vezes da alma.
MET.25s: a chapa parafusada na parede do tubo (D-4007), o tubo redondo (D-4008) e a viga de tubo ou Ue (D-4009). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

As duas mesas de fora da viga, ou a da mísula e a oposta, empurram e puxam a alma do pilar para fora do plano dela. Cada uma se confere com o enrijecedor que houver por trás, na mesma
altura, e as soldas dele no pilar; sem ele, ou se ele não basta, com a flexão e a punção da alma. A viga do outro lado da alma entra com a força dela.

Com chapa de topo, a mesa que empurra a alma o faz através da chapa, e a que puxa, pelos parafusos junto dela ou pelos filetes das bordas da chapa."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.aco.materiais import GAMA_A1, GAMA_A2
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import solda_da_misula as dm
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria.pecas_de_aco import PrismaDeAco, tangente
from estructo.modelo import perfis_metalicos as pf

DE_TUBO = "TR", "TC"
DE_VIGA = "I", "U", "TR", "Ue"   # as que têm duas mesas de través na alma do pilar
DE_FRENTE = 0.70                 # cosseno: a viga chega à alma, e não à mesa do pilar
DE_MESA_A_MESA = 0.010           # m, a folga do enrijecedor por trás em cada mesa do pilar
JUNTO_DA_FACE = 0.005            # m, do cordão à face da alma ou da mesa em que ele está
LONGE = 2.0                      # vãos da alma: a mais que isso, a outra viga não muda o mecanismo (as linhas dele acabam a 0,71 de cada mesa)
ALEM_DA_FACE = 0.15              # m, da alma à ponta da viga do outro lado: a chapa de ligação cabe no meio
ENRIJECEDOR = "o enrijecedor atrás da alma do pilar leva sozinho a força da mesa {} às mesas dele"
MESAS = "da mísula", "oposta"
DE_CIMA, DE_BAIXO = "de cima da viga", "de baixo da viga"
AS_DUAS = "os enrijecedores atrás da alma do pilar levam sozinhos a força das duas mesas da viga às mesas dele"
ESBELTO = "o enrijecedor atrás da alma é esbelto demais para levar a força da mesa às mesas do pilar"
SEM_A_NORMAL = "a flexão da alma do pilar não desconta a força normal dele"
SO_A_EFETIVA = "sem enrijecedor que baste atrás da mesa {}, só {:.0f} % da largura dela conta na solda e na chapa"
NA_MISULA = "a força da mesa da viga na alma do pilar se confere na solda da mesa da mísula"
NA_VIGA = "a força da mesa da viga na alma do pilar se confere na solda da viga"
MESA_SEM_SOLDA = "a mesa {} leva força e não está soldada na alma desta peça do pilar"
SO_I_OU_U = "a alma do pilar não foi conferida: a conta vale para a viga I, U, Ue ou de tubo retangular de alma em pé, a menos de 45° dela"
SO_NO_I = "a parede do pilar não foi conferida: a conta vale para a alma do pilar I, H ou U e para o tubo"
NO_TUBO = "a parede do pilar de tubo não foi conferida: a conta vale para a viga soldada nela ou presa por uma chapa de topo, a menos de 45° dela"
PORCA_POR_DENTRO = "a parede do pilar se conferiu com a cabeça ou a porca do parafuso encostada por dentro dela: o parafuso cego se confere pelo catálogo do fabricante"
NO_REDONDO = "a parede do pilar de tubo não foi conferida: a chapa plana parafusada no tubo redondo só encosta nele numa linha"
FORA_DO_EIXO = "a viga chega fora do eixo do pilar de tubo redondo, e a conta da parede vale para a centrada nele"
SEM_O_RECORTE = "a ponta da viga está plana e pede o recorte na curva do tubo: a solda se mediu em volta dela inteira"
SEM_O_PILAR = "a compressão do pilar, que enfraquece a parede dele, não entrou: o pórtico não tem o pilar"
OUTRA_BARRA = "outras barras se prendem na ponta da viga, e a força delas pode não estar inteira na das mesas dela"
SO_A_NORMAL = "a força normal da barra que chega por chapa {} do pilar não entrou na alma dele"
NA_CHAPA = "a força da mesa da viga na alma do pilar se confere na solda da viga com a chapa de topo"
SEM_PARAFUSO = "a mesa {} puxa a alma do pilar e não tem parafusos junto dela na chapa de topo"
NA_EMENDA = "a emenda do pilar cai na altura da chapa de topo, e a alma dele acaba no meio dos parafusos"
SO_A_ALMA = "a chapa de topo e os parafusos se conferem na calculadora de ligações, e não aqui"
SAI_ENTRE = "Alma do pilar, à flexão entre os parafusos e o enrijecedor"
NA_CHAPA_SOLDADA = "a força da mesa da viga na alma do pilar se confere na solda da chapa de topo com ele"
SEM_FILETE = "a mesa {} puxa a alma do pilar e a chapa de topo não tem solda nele junto dela"
NA_EMENDA_SOLDADA = "a emenda do pilar cai na altura da chapa de topo soldada nele"
DUAS_NA_CHAPA = "mais de uma viga se solda na mesma chapa de topo, e a força de cada uma na alma do pilar não se separa"
SAI_NA_BORDA = "Alma do pilar, à flexão entre a borda da chapa e o enrijecedor"
ESPALHA_NA_CHAPA = 2.5           # espessuras da chapa, para cada lado da mesa: a distância menor em que a força dela chega aos filetes (NBR 8800, 5.7.3)
CENTRADA = 0.05                  # do diâmetro do tubo redondo: até aí a viga conta como centrada nele
DE_OUTRA = 1.0                   # kN: a força que se despreza na barra que não é viga I nem U


@dataclass(frozen=True)
class ParedeDoTubo(PrismaDeAco):
    """O pilar de tubo retangular visto de uma parede: y sai dela, e z corre na largura dela."""
    real: object = None          # o prisma do pilar
    virada: bool = False         # a parede é a da largura b do perfil, e não a da altura h
    redondo: bool = False        # o tubo circular, no plano que o tangencia onde a viga chega (D-4008)


@dataclass(frozen=True)
class _Faixa:
    """Uma mesa de fora de uma viga na alma do pilar."""
    s: float                     # m, a altura dela no pilar
    b: float                     # m, na largura da alma
    c: float                     # m, na altura do pilar
    forca: np.ndarray            # kN por combinação, para o lado +y do pilar
    fora: float = 0.0            # m, do meio dela ao da alma
    mesa: _Faixa | None = None   # com chapa de topo, a mesa da viga em si: é na altura dela que o enrijecedor conta
    furos: tuple = ()            # ((altura no pilar, posição na largura da alma), …) dos parafusos que puxam a alma; vazio, é a mesa que chega a ela
    d: float = 0.0               # m, o diâmetro deles
    borda: tuple = ()            # (altura no pilar, largura) da borda de fora da chapa soldada que puxa a alma pelos filetes


@dataclass(frozen=True)
class _DaViga:
    """Uma mesa da própria viga na solda dela com a alma do pilar."""
    qual: int                    # 1 a de cima, −1 a de baixo, nos eixos da viga
    nome: str
    forca: np.ndarray            # kN por combinação, no eixo da viga
    efetiva: float               # da largura, a parte que leva a força
    largura: float = 0.0         # m, a que está na chapa de topo; zero, a mesa inteira
    gn: float = 1.0              # γn da NBR 16239, no pilar de tubo


@dataclass(frozen=True)
class NaAlma:
    """O que a solda direta da viga na alma do pilar tem a mais que a solda por igual (D-4003)."""
    viga: object                 # o prisma
    nomes: list[str]             # as combinações
    mesas: tuple[_DaViga, ...]   # as que são de fora
    com_misula: bool
    da_alma: tuple = ()          # ((conferência, combinação), …); vazia com mísula: saem na solda da mesa dela
    aviso: str = ""
    puxam: tuple = ()            # ((nome da mesa, o trecho de solda dela), …): na solda da chapa de topo com o pilar (D-4005)


def _apoio(pilar, chega: np.ndarray):
    """O pilar I ou U, ou a parede do de tubo em que dá a peça que chega na direção `chega`; None se não é um deles."""
    if not pilar.nome or abs(pilar.R[2, 0]) <= dm.DEITADA or (forma := pf.perfil(pilar.nome).forma) not in ("I", "U", "TR", "TC"):
        return None
    if forma not in DE_TUBO or isinstance(pilar, ParedeDoTubo):
        return pilar
    if forma == "TC":
        if (q := tangente(pilar, chega)) is None:
            return None
        return ParedeDoTubo(pilar.id, pilar.origem, q.R, q.secao, pilar.s0, pilar.s1, nome=pilar.nome, real=pilar, redondo=True)
    R, secao, virada = pilar.R, pilar.secao, abs(chega @ pilar.R[:, 2]) > abs(chega @ pilar.R[:, 1])
    if virada:
        R, secao = np.column_stack([R[:, 0], R[:, 2], -R[:, 1]]), tuple((v, -u) for u, v in secao)
    return ParedeDoTubo(pilar.id, pilar.origem, R, secao, pilar.s0, pilar.s1, nome=pilar.nome, real=pilar, virada=virada)


def _no_contato(pilar, onde: np.ndarray, chega: np.ndarray):
    """O mesmo, com a parede do tubo em que está o ponto `onde`: a peça de viés pode dar na que está de lado para ela."""
    if not pilar.nome or pf.perfil(pilar.nome).forma != "TR":        # no redondo, o plano que o tangencia
        return _apoio(pilar, chega)

    def longe(w) -> float:
        return abs(abs(float(w.local(onde)[1])) - max(q[0] for q in w.secao))
    paredes = [w for eixo in (1, 2) if (w := _apoio(pilar, pilar.R[:, eixo])) is not None]
    return min(paredes, key=longe, default=None)


def _perfil(pilar) -> pf.Perfil:
    """O perfil do pilar, com h na largura da parede em que a viga dá."""
    p = pf.perfil(pilar.nome)
    return replace(p, h=p.b, b=p.h) if isinstance(pilar, ParedeDoTubo) and pilar.virada else p


def _e_ele(x, pilar) -> bool:
    return x is (pilar.real if isinstance(pilar, ParedeDoTubo) else pilar)


def _dito(pilar, texto: str) -> str:
    if not isinstance(pilar, ParedeDoTubo):
        return texto
    return texto.replace("a alma do pilar", "a parede do pilar").replace("na alma dele", "na parede dele").replace("sem enrijecedor que baste atrás d", "a parede do tubo cede no meio d")


def chega_a_alma(pilar, m: dm.Mesa) -> bool:
    return _apoio(pilar, m.sai) is pilar and abs(m.sai @ pilar.R[:, 1]) > DE_FRENTE


def faces_da_alma(pilar) -> tuple[float, float]:
    """As duas faces da alma, no y do pilar: no U ela não passa pelo eixo dele. No tubo, as de fora das duas paredes."""
    from shapely.geometry import LineString, Polygon
    z = np.array([c[1] for c in pilar.secao])
    corte = Polygon(pilar.secao).intersection(LineString([(-9.0, (z.min() + z.max()) / 2), (9.0, (z.min() + z.max()) / 2)]))
    return corte.bounds[0], corte.bounds[2]


def _na_face(pilar, y: float) -> float:
    """m, a face da alma do lado de `y`."""
    y0, y1 = faces_da_alma(pilar)
    return y1 if y > (y0 + y1) / 2 else y0


def _de_traves(t: float, normal: np.ndarray, pilar) -> float:
    """m, na altura do pilar, da chapa de espessura `t`: na mesa inclinada, t/cos; de viés em planta, a mesma."""
    return t / abs(float(normal @ pilar.R[:, 0]))


def _altura(pilar, viga, s: float, alto: float) -> float:
    """m, no pilar, de onde a linha da viga a `alto` do eixo dela chega à face da alma. `s`: uma abscissa da viga junto do apoio."""
    da_viga = pilar.local(viga.origem + (viga.s0 + viga.s1) / 2 * viga.R[:, 0])[1]
    face = _na_face(pilar, float(da_viga))
    aqui, X = pilar.local(viga.origem + viga.R @ np.array([s, 0.0, alto])), pilar.R.T @ viga.R[:, 0]
    return float(aqui[0] + (face - aqui[1]) / X[1] * X[0])


def _com_misula(v, pilar, m: dm.Mesa):
    """(combinações, as duas faixas de fora da viga da mesa `m`); None se o pórtico não a tem."""
    if (barra := dm.da_barra(v, m, m.fundo)) is None or (lida := dm.no_apoio(v, barra)) is None:
        return None
    nomes, no_eixo = lida
    s = dm.secao_do_apoio(v, barra)
    F, X, Y, viga = dm.na_secao(v, barra, s)[1], barra.viga.R[:, 0], pilar.R[:, 1], pf.perfil(barra.viga.nome)
    faixas, lados = [], [(barra, no_eixo)]
    if (outras := dm.do_outro_lado(v, barra)):
        lados.append((outras[0], F @ X - no_eixo))
    for x, forca in lados:
        u, chapa = x.ao_longo, x.chapa
        faixas.append(_Faixa(float(pilar.local(x.fundo)[0]), float(np.ptp(chapa.faces[0] @ barra.viga.R[:, 1])), _de_traves(chapa.s1 - chapa.s0, chapa.R[:, 0], pilar),
                             forca * float(u @ Y) / float(u @ X), abs(float(pilar.local(x.fundo)[2]))))
    if not outras:
        alto = dm._oposta(v, barra, s)  # noqa: SLF001
        faixas.append(_Faixa(_altura(pilar, barra.viga, s, alto), viga.b / 1000, _de_traves(viga.tf / 1000, barra.viga.R[:, 2], pilar), (F @ X - no_eixo) * float(X @ Y),
                             faixas[0].fora))
    return nomes, faixas


def _misula_junto(v, viga, ponta: np.ndarray):
    """A mesa da mísula que chega ao apoio na mesma ponta da viga; None se não há."""
    return next((m for m in dm.mesas(v, viga) if np.linalg.norm(m.fundo - ponta) < 2 * abs(float((m.fundo - ponta) @ viga.R[:, 2])) + ALEM_DA_FACE), None)


def _das_outras(v, pilar, viga, alturas_: list[float], vao: float, dela: set) -> tuple[list[tuple], list[str]]:
    """([(combinações, as duas faixas)], avisos) das vigas que chegam à alma do pilar além de `viga`, perto das `alturas_` das mesas dela. `cd.SemConta` se a força de uma delas não
    se conhece. `dela`: as pontas das barras cuja força já está na das mesas de `viga`."""
    saida, avisos, p, vistas, no_tubo = [], [], _perfil(pilar), set(dela), isinstance(pilar, ParedeDoTubo)

    def ponta_de(no) -> np.ndarray:
        q = v.prismas[no[0]][no[1]]
        return pilar.local(q.origem + (q.s0 if no[2] == 0 else q.s1) * q.R[:, 0])
    meu_lado = float(pilar.local(viga.origem + (viga.s0 + viga.s1) / 2 * viga.R[:, 0])[1])
    # das barras que se somam, a mais perto da alma leva a força de todas
    for no in sorted((no for no in v.de if len(no) == 3 and no[2] != sm.MEIO and no[0] != pilar.id), key=lambda no: (round(abs(float(ponta_de(no)[1])), 3), str(no))):
        if no in vistas:
            continue
        q = v.prismas[no[0]][no[1]]
        ponta = q.origem + (q.s0 if no[2] == 0 else q.s1) * q.R[:, 0]
        s, y, z = pilar.local(ponta)
        if q is viga or abs(q.R[:, 0] @ pilar.R[:, 1]) < DE_FRENTE or abs(z) > p.h / 2000 or abs(y - (_na_face(pilar, y) if no_tubo else 0.0)) > ALEM_DA_FACE or not pilar.s0 - 0.5 < s < pilar.s1 + 0.5:
            continue
        do_outro = float(pilar.local(q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0])[1]) * meu_lado < 0
        if no_tubo and do_outro:
            continue                                                         # dá na outra parede, que se dobra sozinha
        com, h = _misula_junto(v, q, ponta), pf.perfil(q.nome).h / 1000
        if com is None and not min(alturas_) - LONGE * vao - h < s < max(alturas_) + LONGE * vao + h:
            continue                                                         # não muda o mecanismo da alma nas mesas desta
        if placa := _placa_na_alma(v, pilar, no):
            com = None
        onde = "do outro lado da alma" if do_outro else "na parede" if no_tubo else "na alma"
        direta = (no, pilar.id) in v.soldadas or placa is not None
        # o tubo e o Ue presos por outra chapa são barras de contraventamento, e não vigas
        if pf.perfil(q.nome).forma not in (DE_VIGA if direta else ("I", "U")) or abs(q.R[:, 1] @ pilar.R[:, 0]) > 0.3:
            # a que traz momento, ou a normal direto na alma, a empurra como uma viga; a do contraventamento chega numa chapa em pé, ao longo da alma da viga
            lida = v._da_ponta(no)  # noqa: SLF001
            momento, normal = (0.0, 0.0) if lida is None else (np.abs(lida[2]).max() / h, np.abs(lida[1] @ pilar.R[:, 1]).max())
            if lida is None and direta or momento > DE_OUTRA or direta and normal > DE_OUTRA:
                raise cd.SemConta(f"a viga {onde} do pilar não é I, U, Ue nem tubo retangular de alma em pé, e a força dela na alma não se conhece")
            if (lida is None or normal > DE_OUTRA) and (aviso := SO_A_NORMAL.format(onde)) not in avisos:
                avisos.append(aviso)
            continue
        lida = _com_chapa(v, pilar, no, q, placa, vistas) if placa else _com_misula(v, pilar, com) if com is not None else _sem_misula(v, pilar, no, q, vistas)
        if lida is None:
            raise cd.SemConta(f"a viga {onde} do pilar não está no pórtico, e a força das duas na alma não se conhece")
        vistas |= {no} if com is not None else set((_presas_na_chapa(v, pilar, no, placa) if placa else na_ponta(v, pilar, no))[0])
        saida.append(lida)
    return saida, avisos


def na_ponta(v, pilar, no) -> tuple[list[tuple], bool]:
    """(as pontas de barra cuja força entra no pilar pela da viga `no`, se há mais alguma presa nela, de fora). A diagonal soldada na viga, junto do apoio, passa por ela; se há outro
    caminho até o pilar, a estática não diz quanto."""
    linha, mesmos = v.linhas
    do_pilar = mesmos.get(linha.get(pilar.id), set()) | {pilar.id}
    vistos, fila, chega = {no}, [no], 0
    while fila:
        for u in v.de[fila.pop()]:
            chega += (u.a[0] in do_pilar) != (u.b[0] in do_pilar)
            for x in (u.a, u.b):
                if x not in vistos and x[0] not in do_pilar:
                    vistos.add(x)
                    if x != (sm.CONCRETO,) and x[-1] != sm.MEIO:
                        fila.append(x)
    barras = sorted((x for x in vistos if len(x) == 3), key=str)
    if len(barras) < 2:
        return [no], False
    preso = (sm.CONCRETO,) in vistos or any(x[-1] == sm.MEIO for x in barras) or chega > 1
    return ([no], True) if preso else (barras, False)


def _sem_misula(v, pilar, no, q, ja_contadas=frozenset()):
    """(combinações, as duas faixas) da viga soldada direto; None se o pórtico não a tem. `ja_contadas`: as pontas de barra cuja força entrou por outra viga."""
    p, s = pf.perfil(q.nome), q.s0 if no[2] == 0 else q.s1
    v0, v1 = sm.alturas(q, s)
    d = v1 - v0 - p.tf / 1000
    centro, X = q.origem + q.R @ np.array([s, 0.0, (v0 + v1) / 2]), q.R[:, 0]
    if (lida := v._somar([x for x in na_ponta(v, pilar, no)[0] if x not in ja_contadas], centro)) is None:  # noqa: SLF001
        return None
    nomes, F, M = lida
    faixas = []
    for qual in (1, -1):
        mesa = sm._Mesa(no, q, 1, qual, 0.0, centro, 0.5, qual / d, p.tf / 1000, p.b / 1000, True, True)  # noqa: SLF001
        onde = _altura(pilar, q, s, (v0 + v1) / 2 + qual * d / 2)
        faixas.append(_Faixa(onde, p.b / 1000, _de_traves(p.tf / 1000, q.R[:, 2], pilar), (0.5 * (F @ X) + mesa.do_momento(F, M, centro)) * float(X @ pilar.R[:, 1]),
                             abs(float(pilar.local(centro)[2]))))
    return nomes, faixas


# -- a viga por chapa de topo parafusada na alma (D-4004)
@dataclass(frozen=True)
class _Placa:
    """A chapa de topo de uma viga, parafusada na alma do pilar."""
    prisma: object
    furos: tuple                 # ((altura no pilar, posição na largura da alma), …)
    d: float                     # m, o menor diâmetro
    encosto: tuple = ()          # (altura de baixo, de cima, largura, o meio dela), m, do que está soldado na alma, sem parafusos

    @property
    def soldada(self) -> bool:
        return bool(self.encosto)

    def borda(self, altura: float, da_outra: float) -> float:
        """A altura da borda da chapa além da mesa em `altura`."""
        return self.encosto[1] if altura > da_outra else self.encosto[0]


@dataclass(frozen=True)
class _Trecho:
    """O que leva à alma do pilar a força que uma mesa puxa na chapa soldada: os filetes de `s0` a `s1`, na altura do pilar."""
    pilar: object
    s0: float
    s1: float
    onde: np.ndarray             # o meio da mesa na face da alma
    forca: np.ndarray            # kN por combinação, para o lado +y do pilar


def _placa_na_alma(v, pilar, no, so: str = "") -> _Placa | None:
    """A chapa soldada na ponta de barra `no`, de frente para a alma do pilar e parafusada ou soldada nela; None se não há. Com solda e parafusos, que podem ser os da chapa do outro lado, conta a
    solda, mais rígida. `so`: só olha a chapa desse id."""
    for i in sorted({x[0] for u in v.de[no] for x in (u.a, u.b) if len(x) == 2}):
        if (no, i) not in v.soldadas or so not in ("", i):
            continue
        for q in v.prismas.get(i, ()):
            if q.nome or abs(q.R[:, 0] @ pilar.R[:, 1]) < 0.95:
                continue
            (y0, y1), (linha, mesmos) = faces_da_alma(pilar), v.linhas
            do_pilar = mesmos.get(linha.get(pilar.id), set()) | {pilar.id}
            if placa := _soldada_na_alma(v, pilar, q, do_pilar):
                return placa
            if len({x for ids, _lugar, _d in v.parafusos_da[i] for x in do_pilar & set(ids)}) > 1:
                raise cd.SemConta(NA_EMENDA)
            nela = [(pilar.local(np.array(lugar, float)), d) for ids, lugar, d in v.parafusos_da[i] if pilar.id in ids]
            nela = [(p, d) for p, d in nela if y0 - ALEM_DA_FACE < p[1] < y1 + ALEM_DA_FACE and pilar.s0 < p[0] < pilar.s1]
            if nela:
                return _Placa(q, tuple(sorted((float(p[0]), float(p[2])) for p, _d in nela)), min(d for _p, d in nela))
    return None


def _soldada_na_alma(v, pilar, q, do_pilar: set) -> _Placa | None:
    cantos = [pilar.local(r.ponto(c)) for achados in v.das_soldas.values() for _u, x, y, rs, _f in achados if _e_ele(x, pilar) and y is q or x is q and _e_ele(y, pilar)
              for r in rs if _na_alma(pilar, [r]) for c in r.poligono.exterior.coords]
    if not cantos:
        return None
    if len(v.juntas[q.id] & do_pilar) > 1:
        raise cd.SemConta(NA_EMENDA_SOLDADA)
    s, _y, z = np.array(cantos).T
    return _Placa(q, (), 0.0, (float(s.min()), float(s.max()), float(np.ptp(z)), float(z.min() + z.max()) / 2))


def _presas_na_chapa(v, pilar, no, placa: _Placa) -> tuple[list[tuple], bool]:
    """(as pontas de barra cuja força entra na alma pela chapa de topo, se há mais alguma, de fora): tudo o que se prende nela, menos o pilar."""
    linha, mesmos = v.linhas
    do_pilar = mesmos.get(linha.get(pilar.id), set()) | {pilar.id}
    inicio = [x for x in v.de if x[0] == placa.prisma.id]
    vistos, fila, por_fora = set(inicio), list(inicio), False
    while fila:
        de = fila.pop()
        for u in v.de[de]:
            for x in (u.a, u.b):
                por_fora |= x[0] in do_pilar and de[0] != placa.prisma.id
                if x not in vistos and x[0] not in do_pilar:
                    vistos.add(x)
                    if x != (sm.CONCRETO,) and x[-1] != sm.MEIO:
                        fila.append(x)
    barras = sorted((x for x in vistos if len(x) == 3), key=str)
    pontas = [x for x in barras if x[-1] != sm.MEIO]
    com_ponta = {x[:2] for x in pontas}              # o meio da própria viga, onde a mísula acaba, não é outra barra
    preso = por_fora or (sm.CONCRETO,) in vistos or any(x[:2] not in com_ponta for x in barras)
    return ([no], len({x[:2] for x in barras}) > 1) if preso else (pontas, False)


def _misulas_na_placa(v, viga, placa: _Placa) -> dict:
    """{1 ou −1: a mesa da mísula de cima ou de baixo da viga} das que acabam na chapa de topo."""
    return {m.qual: m for m in dm.mesas(v, viga) if placa.prisma.id in v.juntas[m.chapa.id]}


def _com_chapa(v, pilar, no, q, placa: _Placa, ja_contadas=frozenset()):
    """(combinações, as quatro faixas da viga): cada mesa de fora a empurrar a alma, através da chapa, e os parafusos junto dela a puxá-la. Em cada combinação só uma das duas tem
    força. Sai do equilíbrio da chapa, com a força e o momento na face da alma. None se o pórtico não tem a viga."""
    p, s = pf.perfil(q.nome), q.s0 if no[2] == 0 else q.s1
    v0, v1 = sm.alturas(q, s)
    tf, tp = p.tf / 1000, placa.prisma.s1 - placa.prisma.s0
    alturas_, traves = {}, {}                        # de cada mesa, no pilar
    misulas = _misulas_na_placa(v, q, placa)
    for qual in (1, -1):
        if m := misulas.get(qual):
            aqui, u = pilar.local(m.fundo), pilar.R.T @ m.ao_longo
            alturas_[qual] = float(aqui[0] + (_na_face(pilar, float(aqui[1])) - aqui[1]) / u[1] * u[0])
            traves[qual] = _de_traves(m.chapa.s1 - m.chapa.s0, m.chapa.R[:, 0], pilar), float(np.ptp(m.chapa.faces[0] @ q.R[:, 1]))
        else:
            alturas_[qual] = _altura(pilar, q, s, (v0 + v1) / 2 + qual * (v1 - v0 - tf) / 2)
            traves[qual] = _de_traves(tf, q.R[:, 2], pilar), p.b / 1000
    y, z = pilar.local(q.origem + q.R @ np.array([s, 0.0, (v0 + v1) / 2]))[1:]
    meio = (alturas_[1] + alturas_[-1]) / 2
    centro = pilar.origem + pilar.R @ np.array([meio, _na_face(pilar, float(y)), z])
    if (lida := v._somar([x for x in _presas_na_chapa(v, pilar, no, placa)[0] if x not in ja_contadas], centro)) is None:  # noqa: SLF001
        return None
    nomes, F, M = lida
    para_fora = 1.0 if float(pilar.local(q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0])[1]) > y else -1.0
    N, momento = F @ pilar.R[:, 1], M @ pilar.R[:, 2]           # a força f a s do centro faz f·s em volta do z do pilar

    def dividir(onde: dict) -> dict:
        """kN em cada mesa, para o lado +y do pilar, com o braço entre os pontos `onde`, contados do centro."""
        return {k: (momento - onde[-k] * N) / (onde[k] - onde[-k]) for k in (1, -1)}
    nas_mesas = {k: alturas_[k] - meio for k in (1, -1)}
    puxa = {k: f * para_fora > 0 for k, f in dividir(nas_mesas).items()}
    grupos = {k: _junto_da_mesa(placa.furos, alturas_[k], alturas_[-k]) for k in (1, -1)}
    dos_furos = nas_mesas if placa.soldada else {k: float(np.mean([x[0] for x in g])) - meio if g else nas_mesas[k] for k, g in grupos.items()}
    forcas = dividir({k: np.where(puxa[k], dos_furos[k], nas_mesas[k]) for k in (1, -1)})
    nomes_ = _nomes_das_mesas(q, misulas)
    dela = pilar.local(placa.prisma.faces[0])[:, 0]
    da_chapa = placa.encosto[2] if placa.soldada else float(np.ptp(pilar.local(placa.prisma.faces[0])[:, 2]))
    faixas, dm_ = [], af.diametro_da_cabeca(placa.d)
    for k in (1, -1):
        c, b = traves[k][0], min(traves[k][1], da_chapa)                     # a chapa estreita não leva à alma as pontas da mesa
        mesa = _Faixa(alturas_[k], b, c, 0.0 * N, abs(float(z)))
        passa = max(min(tp, float(dela.max()) - alturas_[k] - c / 2, alturas_[k] - c / 2 - float(dela.min())), 0.0)       # a 45° na chapa, até a borda dela
        faixas.append(replace(mesa, c=c + 2 * passa, forca=np.where(puxa[k], 0.0, forcas[k]), mesa=mesa))
        puxando = np.where(puxa[k], forcas[k], 0.0)
        if placa.soldada:                            # os filetes das bordas a puxam mais perto das mesas do pilar que a mesa da viga: fica ela, a favor da segurança
            faixas.append(replace(mesa, forca=puxando, mesa=mesa, borda=(placa.borda(alturas_[k], alturas_[-k]), placa.encosto[2])))
            continue
        if not grupos[k]:
            if np.abs(puxando).max() >= sm.MIUDO:
                raise cd.SemConta(SEM_PARAFUSO.format(nomes_[k]))
            faixas.append(replace(mesa, mesa=mesa))
            continue
        ss, zs = np.array(grupos[k]).T
        faixas.append(_Faixa((ss.min() + ss.max()) / 2, float(np.ptp(zs)) + 0.9 * dm_, float(np.ptp(ss)) + 0.9 * dm_, puxando, abs(float(zs.min() + zs.max())) / 2, mesa,
                             tuple(grupos[k]), placa.d))
    return nomes, faixas


def _nomes_das_mesas(q, misulas: dict) -> dict[int, str]:
    em_cima = 1 if q.R[2, 2] > 0 else -1
    return {k: MESAS[0] if k in misulas and len(misulas) < 2 else DE_CIMA if k == em_cima else DE_BAIXO for k in (1, -1)}


def _junto_da_mesa(furos, dela: float, da_outra: float) -> list:
    """Os parafusos que levam a tração da mesa na altura `dela`: os de fora dela e a primeira linha para dentro, se está na metade dela."""
    lado, meio = 1.0 if dela > da_outra else -1.0, (dela + da_outra) / 2
    fora = [x for x in furos if lado * (x[0] - dela) > 0]
    dentro = [x for x in furos if lado * (x[0] - dela) <= 0 and lado * (x[0] - meio) > JUNTO_DA_FACE]
    primeira = max((lado * x[0] for x in dentro), default=0.0)
    return fora + [x for x in dentro if lado * x[0] > primeira - JUNTO_DA_FACE]


def _encostadas(x: _Faixa, y: _Faixa) -> bool:
    """As duas mesas na mesma altura: uma passa a força à outra pela alma, sem dobrá-la."""
    return abs(x.s - y.s) <= min((q if q.furos or q.mesa is None else q.mesa).c for q in (x, y)) / 2        # sem o que a chapa de topo espalha


def _mesmos_furos(x: _Faixa, y: _Faixa) -> bool:
    """Se os mesmos parafusos, ou filetes no mesmo lugar, prendem as chapas dos dois lados da alma: em alturas diferentes, a linha que só uma tem puxa a alma sozinha."""
    if len(x.borda) != len(y.borda) or any(abs(a - b) >= JUNTO_DA_FACE for a, b in zip(x.borda, y.borda)):
        return False
    return len(x.furos) == len(y.furos) and all(np.hypot(a[0] - b[0], a[1] - b[1]) < JUNTO_DA_FACE for a, b in zip(sorted(x.furos), sorted(y.furos)))


def _da_outra(x: _Faixa, o: _Faixa) -> np.ndarray:
    """A força de `o`, na altura de `x`, que conta com a dela. Os parafusos só se descontam deles mesmos: a mesa que chega ao lado deles não está no mesmo lugar da alma."""
    return o.forca if _mesmos_furos(x, o) else np.where(o.forca * x.forca > 0, o.forca, 0.0)


def _somadas(faixas: list[_Faixa], outras: list[_Faixa], vao: float) -> list[_Faixa]:
    """Cada faixa com o que as vigas do outro lado põem ali: na mesma altura, com o sinal; perto, só quando soma."""
    saida = []
    for x in faixas:
        forca = x.forca + sum((_da_outra(x, o) for o in outras if _encostadas(x, o)), 0.0 * x.forca)
        if x.mesa is not None:                       # a faixa que nesta combinação não é a que a viga carrega
            forca = np.where(np.abs(x.forca) < sm.MIUDO, 0.0, forca)
        perto = [o.forca for o in outras if not _encostadas(x, o) and abs(o.s - x.s) < vao]
        saida.append(replace(x, forca=forca + sum((np.where(o * forca > 0, o, 0.0) for o in perto), 0.0 * forca)))
    return saida


def _vizinhas(x: _Faixa, k: int, dela: list[_Faixa], outras: list[_Faixa]) -> list[tuple[str, _Faixa]]:
    """As faixas com força na combinação `k` além de `x`, opostas a ela ou iguais."""
    f, saida = x.forca[k], []
    for y in dela:
        if abs(y.forca[k]) >= sm.MIUDO:
            saida.append((af.OPOSTA if f * y.forca[k] < 0 else af.IGUAL, y))
    for o in outras:                                 # as que somam já estão em `x`
        if f * o.forca[k] < 0 and abs(o.forca[k]) >= sm.MIUDO and not _encostadas(x, o):
            saida.append((af.OPOSTA, o))
    return saida


def _da_alma(v, pilar, viga, vao: float, x: _Faixa, dela: list[_Faixa], outras: list[_Faixa], normal: np.ndarray) -> tuple[list[lig.Conferencia], int] | None:
    """As conferências da alma e a combinação que a governa. `dela`: as outras faixas da mesma viga, com a força já somada; `outras`: as das vigas do outro lado. `normal`: no tubo, a
    compressão do pilar em cada combinação, sobre fy."""
    p, (pe, topo), pior = _perfil(pilar), v.extremos(pilar), None
    da_viga = pf.perfil(viga.nome)
    por_fora = da_viga.forma not in ("I", "U")       # NBR 16239, Tabela 3; o Ue, a favor da segurança, como o tubo
    ao_lado_, em_x = _em_volta(v, pilar, viga, x.s) if isinstance(pilar, ParedeDoTubo) and pilar.redondo else (False, False)
    for k, f in enumerate(x.forca):
        if abs(f) < sm.MIUDO:
            continue
        lados: dict[bool, list] = {True: [(af.PONTA, max(topo - x.s - x.c / 2, 0.0))], False: [(af.PONTA, max(x.s - pe - x.c / 2, 0.0))]}
        perto = _vizinhas(x, k, dela, outras)
        for qual, y in perto:
            lados[y.s > x.s].append((qual, abs(y.s - x.s)))
        if x.furos:
            ao_lado = [(af.PONTA, pe), (af.PONTA, topo), *((qual, y.s) for qual, y in perto)]
            feitas = af.conferir_a_parede_nos_parafusos(float(f), vao, p.tw / 1000, list(x.furos), x.d, v.aco(pilar), tuple(ao_lado), float(normal[k])) if isinstance(pilar, ParedeDoTubo) \
                else af.conferir_nos_parafusos(float(f), vao, p.tw / 1000, list(x.furos), x.d, v.aco(pilar), tuple(ao_lado))
        elif isinstance(pilar, ParedeDoTubo) and pilar.redondo:
            feitas = af.conferir_o_redondo(float(f), p.h / 1000, p.tw / 1000, x.b, x.c, v.aco(pilar), tuple(lados[True]), tuple(lados[False]), float(normal[k]), ao_lado_,
                                           por_fora, em_x, da_viga.h / 1000)
        elif isinstance(pilar, ParedeDoTubo):
            feitas = af.conferir_a_parede(float(f), vao, p.tw / 1000, x.b, x.c, v.aco(pilar), tuple(lados[True]), tuple(lados[False]), float(normal[k]),
                                          p.b / 1000, "" if x.mesa is not None else da_viga.forma)
        else:
            feitas = af.conferir_a_alma(float(f), vao, p.tw / 1000, x.b, x.c, v.aco(pilar), tuple(lados[True]), tuple(lados[False]))
        if pior is None or _pior(feitas) > _pior(pior[0]):
            pior = feitas, k
    return pior


def _em_volta(v, pilar, viga, s: float) -> tuple[bool, bool]:
    """(se outra barra chega ao tubo redondo de lado, a mais de 45° de `viga`, se uma chega do lado oposto ao dela), perto da altura `s`."""
    de_lado, em_x, dela = False, False, float(pilar.local(viga.origem + (viga.s0 + viga.s1) / 2 * viga.R[:, 0])[1])
    for no in v.de:
        if len(no) != 3 or no[2] == sm.MEIO or no[0] == pilar.id:
            continue
        q = v.prismas[no[0]][no[1]]
        t, y, z = pilar.local(q.origem + (q.s0 if no[2] == 0 else q.s1) * q.R[:, 0])
        raio = _perfil(pilar).h / 2000
        if abs(q.R[:, 0] @ pilar.R[:, 2]) > 1 - DE_FRENTE and abs(q.R[:, 0] @ pilar.R[:, 1]) < DE_FRENTE and np.hypot(y, z) < raio + ALEM_DA_FACE and abs(t - s) < 4 * raio:
            de_lado = True
        de_frente = q is not viga and abs(q.R[:, 0] @ pilar.R[:, 1]) >= DE_FRENTE and float(pilar.local(q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0])[1]) * dela < 0
        em_x |= de_frente and np.hypot(y, z) < raio + ALEM_DA_FACE and abs(t - s) < 4 * raio
    return de_lado, bool(em_x)


def _pior(feitas) -> float:
    return max((c.aproveitamento for c in feitas if not c.disposicao), default=0.0)     # a medida mínima não escolhe a combinação


def _ate_o_enrijecedor(v, pilar, q, x: _Faixa, vao: float, dela: list[_Faixa], outras: list[_Faixa]) -> list[lig.Conferencia]:
    """A alma entre o enrijecedor `q` e os parafusos de cada lado dele, cada linha com a parte dela na força. Do lado de lá, a alma continua com as outras mesas: as linhas de dentro
    das duas podem sair juntas, entre os dois enrijecedores."""
    (pe, topo), s = v.extremos(pilar), float(sm.meio_da_chapa(pilar, q)[0])
    apoios = [(af.PONTA, pe), (af.PONTA, topo)]
    for e in (q, *(e for y in dela for e in por_tras(v, pilar, y) if e is not q)):
        onde = float(sm.meio_da_chapa(pilar, e)[0])
        apoios += [(af.APOIO, onde + lado * (e.s1 - e.s0) / 2) for lado in (1, -1)]
    piores: dict[str, lig.Conferencia] = {}
    for lado in (1, -1):
        if not (deles := [f for f in x.furos if lado * (f[0] - s) > 0]):
            continue
        for k, f in enumerate(x.forca):
            if abs(f) < sm.MIUDO:
                continue
            ao_lado = [*apoios, *((qual, z) for qual, y in _vizinhas(x, k, dela, outras) for z in {h for h, _z in y.furos} or (y.s,))]
            for c in af.conferir_nos_parafusos(float(f) * len(deles) / len(x.furos), vao, _perfil(pilar).tw / 1000, deles, x.d, v.aco(pilar), tuple(ao_lado), SAI_ENTRE):
                if c.titulo not in piores or c.aproveitamento > piores[c.titulo].aproveitamento:
                    piores[c.titulo] = c
    return list(piores.values())


def _alcance(placa: _Placa, x: _Faixa, longe: float) -> float:
    """m, do meio da mesa `x` para dentro da viga, até no máximo o meio dela, a outra mesa a `longe`: até onde os filetes dos lados da chapa soldada recebem a força dela: a linha de plastificação da chapa."""
    largura = placa.encosto[2]
    return min(x.c / 2 + max((largura * max(largura - x.b, 0.0) / 2) ** 0.5, ESPALHA_NA_CHAPA * (placa.prisma.s1 - placa.prisma.s0)), longe / 2)


def _da_borda_ao_enrijecedor(v, pilar, q, x: _Faixa, vao: float, placa: _Placa, dela: list[_Faixa]) -> list[lig.Conferencia]:
    """A alma entre o enrijecedor `q` e a borda de fora da chapa soldada, com a parte da força que entra pelo filete dela; a dos lados chega de um lado e do outro do enrijecedor."""
    (borda, largura), (pe, topo), s = x.borda, v.extremos(pilar), float(sm.meio_da_chapa(pilar, q)[0])
    parte = largura / (largura + 2 * (abs(borda - x.s) + _alcance(placa, x, max(abs(y.s - x.s) for y in dela))))
    fora = ((af.PONTA, max(topo - borda if borda > x.s else borda - pe, 0.0)),)
    P, livre = parte * float(np.abs(x.forca).max()), max(abs(borda - s) - (q.s1 - q.s0) / 2, 0.0)
    feitas = af.conferir_a_alma(P, vao, _perfil(pilar).tw / 1000, largura, 0.0, v.aco(pilar), fora, ((af.APOIO, livre),))
    return [replace(c, titulo=SAI_NA_BORDA) for c in feitas if c.item == af.PLASTIFICACAO]


def por_tras(v, pilar, x: _Faixa) -> list:
    """Os enrijecedores de través de um lado e do outro da alma, de mesa a mesa do pilar e soldados nele, na altura da mesa `x`: mais longe, a alma se dobra antes."""
    if isinstance(pilar, ParedeDoTubo):
        return []
    x = x.mesa or x
    v0, v1 = sm.alturas(pilar, x.s)
    vao = v1 - v0 - 2 * _perfil(pilar).tf / 1000
    saida = []
    for i in sorted(v.juntas[pilar.id]):
        for q in v.prismas.get(i, ()):
            if q.nome or abs(q.R[:, 0] @ pilar.R[:, 0]) < 0.95 or not sm.entre_as_mesas(pilar, q) or abs(float(sm.meio_da_chapa(pilar, q)[0]) - x.s) > min(x.c, q.s1 - q.s0) / 2:
                continue
            if np.ptp(pilar.local(q.faces[0])[:, 2]) >= vao - 2 * DE_MESA_A_MESA:
                saida.append(q)
    return saida


def _do_enrijecedor(v, pilar, q, x: _Faixa, vao: float) -> list[lig.Conferencia]:
    """A chapa por trás da alma e as soldas dela, com a força da pior combinação."""
    k = int(np.abs(x.forca).argmax())
    P, t, aco = abs(float(x.forca[k])), q.s1 - q.s0, v.aco(q)
    largura = v.largura_livre(q, pilar.R[:, 2])                          # sem furo nem recorte
    if af.esbelto(largura, t, aco):
        raise cd.SemConta(ESBELTO)
    na_alma, nas_mesas = 0.0, {1: 0.0, -1: 0.0}                          # kN que os cordões resistem
    encosto = {1: 0.0, -1: 0.0}                                          # m
    (y0, y1), (v0, v1) = faces_da_alma(pilar), sm.alturas(pilar, x.s)
    metal = 0.6 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2)                # MPa; no cordão da alma, que puxa, também a favor da segurança
    for grupos, perna, eletrodo in v.cordoes_no(pilar, q):
        g = min(grupos, key=lambda g: g.comprimento)
        por: dict[int, list] = {0: [], 1: [], -1: []}
        for c in g.cordoes:
            a, b = pilar.local(c.a), pilar.local(c.b)
            rd = metal * c.parede
            if perna is not None:
                rd = min(rd, 0.6 * cd.FW[eletrodo] * max(c.garganta(perna), 0.0) / lig.GAMA_W2)
            if y0 - JUNTO_DA_FACE < min(a[1], b[1]) and max(a[1], b[1]) < y1 + JUNTO_DA_FACE:
                # só o que está na frente da mesa que chega
                util = max(min(max(a[2], b[2]), x.b / 2) - max(min(a[2], b[2]), -x.b / 2), 0.0)
                na_alma += rd * util
            elif abs(a[2] - b[2]) < JUNTO_DA_FACE:                      # ao longo da mesa do pilar
                lado = 1 if a[2] > (v0 + v1) / 2 else -1
                nas_mesas[lado] += rd * c.comprimento
                por[lado].append((a[1], b[1]))
        for lado, ys in por.items():
            if lado and ys:
                encosto[lado] = max(encosto[lado], float(np.ptp(np.array(ys))))
    if min(na_alma, *nas_mesas.values()) <= 0:
        raise cd.SemConta("falta a solda do enrijecedor atrás da alma na alma ou numa das mesas do pilar")
    passo = lig.Passo("Força da mesa na alma", P, "kN")
    na_mesa = P * min(0.5 + x.fora / vao, 1.0)                           # a reação da mesa do pilar mais perto da viga
    return [*af.conferir_o_enrijecedor(P, vao, x.b, largura, min(largura, *encosto.values()), t, aco, x.fora),
            lig.Conferencia("Solda do enrijecedor na alma do pilar", "6.2.5", P, na_alma, "kN", passos=(passo,)),
            lig.Conferencia("Solda do enrijecedor nas mesas do pilar", "6.2.5", na_mesa, min(nas_mesas.values()), "kN", passos=(passo,))]


def _compressao(v, pilar, viga, faixas: list[_Faixa]):
    """`compressao_em`, no tubo com uma viga. O nó do pórtico, onde o momento dele salta, não fica no meio das mesas de fora com mísula nem com a viga inclinada: lê-se nele e nas duas mesas."""
    p, u = pilar.local(viga.origem), pilar.R.T @ viga.R[:, 0]
    return compressao_em(v, pilar, [min(max(float(s), pilar.s0), pilar.s1) for s in (p[0] - p[1] / u[1] * u[0], *(x.s for x in faixas))])


def compressao_em(v, pilar, onde: list[float]):
    """(combinações, a maior compressão do tubo nas alturas `onde`, para cima e para baixo, em cada uma, sobre fy); None se o pórtico não o tem."""
    X, Y, Z = pilar.R.T
    secao, fy, lados = v.secao(pilar, onde[0]), v.aco(pilar).fy * af.KN, []
    wy, wz = (secao.wy, secao.wx) if pilar.virada else (secao.wx, secao.wy)        # em volta do y e do z da parede
    for o, k in ((pilar.origem + s * X, k) for s in dict.fromkeys(onde) for k in (1, -1)):
        lida = v.ler(lp.Ponta(pilar.id, tuple(o), tuple(k * X), tuple(Y), tuple(k * Z)))
        if lida is None:
            return None
        nomes, q, _rotulada = lida
        n = (np.abs(q[:, 4]) / wy + np.abs(q[:, 5]) / wz - q[:, 0] / secao.area) / fy
        lados.append((nomes, n, n, None))
    nomes, valores = v.alinhar(lados)                                              # o lance de cima e o de baixo podem ter combinações diferentes
    return nomes, np.max([n for n, *_ in valores], axis=0)


def _no_pilar(v, pilar, viga, lida, mesas: tuple[str, ...], chapas: tuple, com_misula: bool, placa: _Placa | None = None, so: int | None = None) -> tuple:
    """(combinações, as faixas da viga nelas, [(conferência, combinação)], avisos, a parte da largura de cada mesa que leva a força). `mesas`: o nome da de cada faixa; `chapas`:
    (espessura, fy) de cada uma, vazio com chapa de topo parafusada, que espalha a força. `so`: só as conferências dessa faixa."""
    p, s = _perfil(pilar), lida[1][0].s
    v0, v1 = sm.alturas(pilar, s)
    vao = v1 - v0 - 2 * p.tf / 1000
    if isinstance(pilar, ParedeDoTubo) and pilar.redondo and max(x.fora for x in lida[1]) > CENTRADA * p.h / 1000:
        raise cd.SemConta(FORA_DO_EIXO)
    nos = [no for no in v.de if len(no) == 3 and no[2] != sm.MEIO and v.prismas[no[0]][no[1]] is viga]
    de_fora, ja = False, set()
    if nos:                                          # a ponta da viga junto do pilar
        no = min(nos, key=lambda n: abs(float(pilar.local(viga.origem + (viga.s0 if n[2] == 0 else viga.s1) * viga.R[:, 0])[1])))
        pontas, de_fora = _presas_na_chapa(v, pilar, no, placa) if placa else na_ponta(v, pilar, no)
        # com mísula, a força se lê na seção da viga: só a dela
        ja, de_fora = ({no}, de_fora or len(pontas) > 1) if com_misula else (set(pontas), de_fora)
    das_outras, avisos = _das_outras(v, pilar, viga, [f.s for f in lida[1]], vao, ja)
    todas = [lida, *das_outras]
    do_tubo = _compressao(v, pilar, viga, lida[1]) if (no_tubo := isinstance(pilar, ParedeDoTubo)) else None
    # as mesmas combinações em todas as vigas: as faixas de cada uma viajam aos pares, como «força» e «momento»; no tubo, a compressão do pilar vai junto
    nomes, valores = v.alinhar([*((n, faixas[i].forca, faixas[i + 1].forca, (k, i)) for k, (n, faixas) in enumerate(todas) for i in range(0, len(faixas), 2)),
                                *([(*do_tubo, do_tubo[1], None)] if do_tubo else [])])
    normal = valores.pop()[0] if do_tubo else np.zeros(len(nomes))
    alinhadas: list[list[_Faixa]] = [[] for _x in todas]
    for *par, (k, i) in valores:
        alinhadas[k] += [replace(f, forca=x) for f, x in zip(todas[k][1][i:i + 2], par)]
    outras = [f for fs in alinhadas[1:] for f in fs]
    faixas = _somadas(alinhadas[0], outras, vao)
    piores: dict[str, tuple] = {}                    # as duas mesas têm as mesmas verificações: fica a pior de cada
    efetivas = [1.0] * len(faixas)
    sem_a_normal = SEM_A_NORMAL if not no_tubo else "" if do_tubo else SEM_O_PILAR
    for qual, x in enumerate(faixas):
        dela = [y for y in faixas if y is not x]
        if so not in (None, qual) or (feita := _da_alma(v, pilar, viga, vao, x, dela, outras, normal)) is None:
            continue
        so_a_alma, k = feita
        escolhidas, aviso, erro = [(c, nomes[k]) for c in so_a_alma], sem_a_normal, None
        com = []
        for q in por_tras(v, pilar, x):
            try:
                com.append([*_do_enrijecedor(v, pilar, q, x, vao), *(_ate_o_enrijecedor(v, pilar, q, x, vao, dela, outras) if x.furos else
                                                                       _da_borda_ao_enrijecedor(v, pilar, q, x, vao, placa, dela) if x.borda else ())])
            except cd.SemConta as e:
                erro = e
        if com and (_pior(pelo := min(com, key=_pior)) <= max(1.0, _pior(so_a_alma))):
            escolhidas, aviso = [(c, nomes[int(np.abs(x.forca).argmax())]) for c in pelo], ENRIJECEDOR.format(mesas[qual])
        elif erro is not None and not com and _pior(so_a_alma) > 1.0:
            raise erro
        elif chapas:
            efetivas[qual] = af.largura_efetiva(vao, _parede(v, pilar, placa), x.b, v.aco(pilar).fy, *chapas[qual]) / x.b
        avisos += [a for a in dict.fromkeys((aviso, sem_a_normal if x.furos or x.borda else aviso)) if a and a not in avisos]
        for c, caso in escolhidas:
            if c.titulo not in piores or c.aproveitamento > piores[c.titulo][0].aproveitamento:
                piores[c.titulo] = c, caso
    if de_fora:
        avisos.append(OUTRA_BARRA)
    return nomes, alinhadas[0], list(piores.values()), avisos, efetivas


def _parede(v, pilar, placa: _Placa | None) -> float:
    """m, a alma do pilar ou, com a chapa soldada nela, a de mesmo momento plástico que as duas soltas uma na outra."""
    tw = _perfil(pilar).tw / 1000
    return tw if placa is None or not placa.soldada else (tw ** 2 + (placa.prisma.s1 - placa.prisma.s0) ** 2 * v.aco(placa.prisma).fy / v.aco(pilar).fy) ** 0.5


def _gama_n(v, pilar, viga) -> float:
    """γn do pilar de tubo, se o aço dele ou o da viga passa de 350 MPa."""
    return max(af.gama_n(v.aco(q).fy) for q in (pilar, viga)) if isinstance(pilar, ParedeDoTubo) else 1.0


def _da_viga(v, viga) -> tuple[float, float]:
    """(espessura da mesa, m, e fy)."""
    return pf.perfil(viga.nome).tf / 1000, v.aco(viga).fy


def conferir(v, a, b, onde: np.ndarray) -> tuple[list[tuple], str, float] | None:
    """([(conferência, combinação)], aviso, largura efetiva sobre a largura) do pilar na solda da mesa da mísula na alma dele; None se não é essa solda."""
    if (achada := dm._da_solda(v, a, b, onde)) is None or achada[1]:  # noqa: SLF001
        return None
    m, pilar = achada[0], a if a.nome else b
    if (pilar := _no_contato(pilar, onde, m.sai)) is None:
        return None
    if not chega_a_alma(pilar, m):
        return ([], _dito(pilar, SO_I_OU_U), 1.0) if isinstance(pilar, ParedeDoTubo) else None
    if (lida := _com_misula(v, pilar, m)) is None:
        return None
    viga, chapa = dm.da_barra(v, m, m.fundo).viga, m.chapa
    _nomes, _faixas, feitas, avisos, efetivas = _no_pilar(v, pilar, viga, lida, MESAS, ((chapa.s1 - chapa.s0, v.aco(chapa).fy), _da_viga(v, viga)), True)
    if efetivas[0] < 1.0:
        avisos.append(SO_A_EFETIVA.format(MESAS[0], 100 * efetivas[0]))
    if isinstance(pilar, ParedeDoTubo):              # a própria mesa da mísula (NBR 16239, Tabela 22, modo E)
        nomes, x, gn = lida[0], lida[1][0], _gama_n(v, pilar, chapa)
        k, t, aco = int(np.abs(x.forca).argmax()), chapa.s1 - chapa.s0, v.aco(chapa)
        P, conta = abs(float(x.forca[k] / (m.ao_longo @ pilar.R[:, 1]))), efetivas[0] * x.b
        feitas.append((lig.Conferencia("Mesa da mísula, na largura efetiva", af.TABELA_22, P, conta * t * aco.fy * af.KN / GAMA_A1 / gn, "kN", passos=(
            lig.Passo("Largura da mesa", 1000 * x.b, "mm"), lig.Passo("Largura efetiva", 1000 * conta, "mm"), lig.Passo("t", 1000 * t, "mm"), lig.Passo("fy", aco.fy, "MPa"),
            lig.Passo("γn", gn, ""))), nomes[k]))
    return feitas, _dito(pilar, "; ".join(avisos)), efetivas[0]


# -- a viga soldada direto na alma (D-4003)
def _direta(pilar, viga) -> bool:
    """Se a barra é uma viga de duas mesas (`DE_VIGA`) e alma em pé que chega de frente à alma do pilar."""
    return bool(viga.nome) and _apoio(pilar, viga.R[:, 0]) is pilar and pf.perfil(viga.nome).forma in DE_VIGA and abs(viga.R[2, 0]) <= dm.DEITADA and abs(viga.R[:, 0] @ pilar.R[:, 1]) > DE_FRENTE and abs(viga.R[:, 1] @ pilar.R[:, 0]) <= 0.3


def _meio(r) -> np.ndarray:
    return r.ponto(r.poligono.centroid.coords[0])


def _na_alma(pilar, rs) -> bool:
    """Se as peças se encostam na face da alma do pilar, e não nas mesas nem no topo dele."""
    y0, y1 = faces_da_alma(pilar)
    for r in rs:
        y = float(pilar.local(_meio(r))[1])
        if abs(float(r.normal @ pilar.R[:, 1])) > 0.95 and min(abs(y - y0), abs(y - y1)) < JUNTO_DA_FACE:
            return True
    return False


def _na_parede(pilar, chega, rs) -> bool:
    """Se a viga ou a chapa de topo se solda de frente num lado do pilar que não é I nem U: do tubo, do caixão ou do Ue."""
    if not pilar.nome or pf.perfil(pilar.nome).forma in ("I", "U") or abs(pilar.R[2, 0]) <= dm.DEITADA:
        return False
    return any(abs(float(r.normal @ pilar.R[:, 0])) < 0.3 and abs(float(r.normal @ chega.R[:, 0])) > DE_FRENTE for r in rs)


def _lida(v, pilar, no, viga):
    """(o que `_com_misula` ou `_sem_misula` dão, a mesa da mísula ou None)."""
    ponta = viga.origem + (viga.s0 if no[2] == 0 else viga.s1) * viga.R[:, 0]
    m = _misula_junto(v, viga, ponta)
    if m is not None and pilar.id in v.juntas[m.chapa.id]:
        return _com_misula(v, pilar, m), m
    return _sem_misula(v, pilar, no, viga), None


def _de_frente_ao_redondo(v, chapa) -> bool:
    """Se a chapa parafusada está de frente para um pilar de tubo redondo: ela só o tangencia, e os parafusos podem não o ter como peça."""
    if not v.parafusos_da[chapa.id]:
        return False
    for q in (q for qs in v.prismas.values() for q in qs if q.nome and pf.perfil(q.nome).forma == "TC"):
        if (pilar := _apoio(q, chapa.R[:, 0])) is None or abs(chapa.R[:, 0] @ pilar.R[:, 1]) < 0.95:
            continue
        s, y, z = sm.meio_da_chapa(pilar, chapa)
        raio = _perfil(pilar).h / 2000
        if pilar.s0 < s < pilar.s1 and abs(z) < raio and abs(abs(y) - raio) < chapa.s1 - chapa.s0 + JUNTO_DA_FACE:
            return True
    return False


def _da_chapa_de_topo(v, u, a, b) -> NaAlma | None:
    """A alma do pilar na solda da viga com a chapa de topo parafusada nela; None se não é essa ou se o pórtico não tem a viga."""
    for chapa, viga, no in ((a, b, u.b), (b, a, u.a)):
        if chapa.nome or not viga.nome or len(no) != 3 or no[2] == sm.MEIO:
            continue
        for i in sorted({i for ids, _lugar, _d in v.parafusos_da[chapa.id] for i in ids} | v.juntas[chapa.id]):
            for q in v.prismas.get(i, ()):
                if (pilar := _apoio(q, chapa.R[:, 0])) is None:
                    continue
                if isinstance(pilar, ParedeDoTubo) and pilar.redondo and chapa.id not in v.juntas[q.id] and any(q.id in ids for ids, _lugar, _d in v.parafusos_da[chapa.id]):
                    return NaAlma(viga, [], (), False, (), NO_REDONDO)
                if (placa := _placa_na_alma(v, pilar, no)) is None or placa.prisma is not chapa:
                    if isinstance(pilar, ParedeDoTubo) and any(q.id in ids for ids, _lugar, _d in v.parafusos_da[chapa.id]):
                        return NaAlma(viga, [], (), False, (), NO_TUBO)
                    continue
                if not _direta(pilar, viga):
                    return NaAlma(viga, [], (), False, (), _dito(pilar, SO_I_OU_U))
                if (lida := _com_chapa(v, pilar, no, viga, placa)) is None:
                    return None
                mesas = _nomes_das_mesas(viga, misulas := _misulas_na_placa(v, viga, placa))
                if placa.soldada:
                    return _na_chapa_soldada(v, pilar, viga, lida, placa, mesas, bool(misulas))
                nomes, _faixas, feitas, avisos, _e = _no_pilar(v, pilar, viga, lida, (mesas[1], mesas[1], mesas[-1], mesas[-1]), (), False, placa)
                dos_dois = [ENRIJECEDOR.format(mesas[k]) for k in (1, -1)]
                if all(x in avisos for x in dos_dois):
                    avisos = [AS_DUAS, *(x for x in avisos if x not in dos_dois)]
                if isinstance(pilar, ParedeDoTubo):
                    avisos.append(PORCA_POR_DENTRO)
                return NaAlma(viga, nomes, (), False, tuple(feitas), _dito(pilar, "; ".join([*avisos, SO_A_ALMA])))
        if _de_frente_ao_redondo(v, chapa):
            return NaAlma(viga, [], (), False, (), NO_REDONDO)
    return None


def _na_chapa_soldada(v, pilar, viga, lida, placa: _Placa, mesas: dict, com_misula: bool) -> NaAlma:
    """A solda da viga com a chapa de topo soldada na alma: a largura das mesas que conta. A alma sai na solda da chapa com o pilar; com mísula, o que cada solda leva é da D-4000."""
    if com_misula:
        return NaAlma(viga, [], (), False, (), NA_CHAPA_SOLDADA)
    nomes, faixas, _feitas, _avisos, efetivas = _no_pilar(v, pilar, viga, lida, (mesas[1], mesas[1], mesas[-1], mesas[-1]), (_da_viga(v, viga),) * 4, False, placa)
    no_y = float(viga.R[:, 0] @ pilar.R[:, 1])
    dela = tuple(_DaViga(k, mesas[k], (faixas[i].forca + faixas[i + 1].forca) / no_y, min(efetivas[i:i + 2]), faixas[i].b, _gama_n(v, pilar, viga)) for k, i in ((1, 0), (-1, 2)))
    return NaAlma(viga, nomes, dela, False, (), _dito(pilar, "; ".join([*_da_largura(dela), NA_CHAPA_SOLDADA])))


def viga_da_chapa_soldada(v, pilar, chapa) -> tuple | None:
    """(a ponta da viga, o que se mede da chapa) da chapa de topo soldada na alma do pilar; None se não é uma delas."""
    if chapa.nome or (pilar := _apoio(pilar, chapa.R[:, 0])) is None:
        return None
    nos = sorted((no for no in v.de if len(no) == 3 and no[2] != sm.MEIO and no[0] != pilar.id and (no, chapa.id) in v.soldadas), key=str)
    achadas = [(no, placa) for no in nos if (placa := _placa_na_alma(v, pilar, no, chapa.id)) and placa.soldada and placa.prisma is chapa]
    diretas = [x for x in achadas if _direta(pilar, v.prismas[x[0][0]][x[0][1]])]
    # com uma viga I ou U na chapa, o tubo e o Ue são diagonais dela
    diretas = [x for x in diretas if pf.perfil(v.prismas[x[0][0]][x[0][1]].nome).forma in ("I", "U")] or diretas
    if len({no[0] for no, _placa in diretas}) > 1:
        raise cd.SemConta(DUAS_NA_CHAPA)
    return next(iter(diretas or achadas), None)


def _da_solda_da_chapa(v, pilar, no, placa: _Placa) -> NaAlma | None:
    """A alma do pilar, a chapa e os filetes junto da mesa que puxa, na solda da chapa de topo com ele (D-4005); None se o pórtico não tem a viga."""
    viga, pilar = v.prismas[no[0]][no[1]], _apoio(pilar, placa.prisma.R[:, 0])
    if not _direta(pilar, viga):
        return NaAlma(viga, [], (), False, (), _dito(pilar, SO_I_OU_U))
    if (lida := _com_chapa(v, pilar, no, viga, placa)) is None:
        return None
    mesas = _nomes_das_mesas(viga, _misulas_na_placa(v, viga, placa))
    nomes, faixas, feitas, avisos, _e = _no_pilar(v, pilar, viga, lida, (mesas[1], mesas[1], mesas[-1], mesas[-1]), (), False, placa)
    dos_dois = [ENRIJECEDOR.format(mesas[k]) for k in (1, -1)]
    if all(x in avisos for x in dos_dois):
        avisos = [AS_DUAS, *(x for x in avisos if x not in dos_dois)]
    z = float(pilar.local(viga.origem + (viga.s0 if no[2] == 0 else viga.s1) * viga.R[:, 0])[2])
    y = _na_face(pilar, float(sm.meio_da_chapa(pilar, placa.prisma)[1]))
    largura, meio = placa.encosto[2:]
    q, puxam, das_chapas = placa.prisma, [], []
    for x, o, nome in ((faixas[1], faixas[3], mesas[1]), (faixas[3], faixas[1], mesas[-1])):
        if np.abs(x.forca).max() < sm.MIUDO:
            continue
        larga = largura + 2 * abs(z - meio)          # a mesa fora do meio da chapa: o lado mais largo dos dois
        lado, longe = 1.0 if x.s > o.s else -1.0, abs(x.s - o.s)
        if (passa := lado * (x.borda[0] - x.s)) <= 0:
            raise cd.SemConta(SEM_FILETE.format(nome))
        fora = ((af.SOLTO, max(passa - x.c / 2, 0.0)),)
        for k, f in enumerate(x.forca):              # a outra mesa puxa também, e as duas descem juntas, ou empurra, e a alma segura a chapa ali
            if abs(f) >= sm.MIUDO:
                dentro = (af.IGUAL, longe) if abs(o.forca[k]) >= sm.MIUDO else (af.SOLTO, max(longe - (x.c + o.c) / 2, 0.0))
                das_chapas += [(c, nomes[k]) for c in af.conferir_a_chapa_soldada(float(f), larga, q.s1 - q.s0, x.b, x.c, v.aco(q), fora, (dentro,))]
        ate = x.s - lado * _alcance(placa, x, longe)
        puxam.append((nome, _Trecho(pilar, min(ate, x.borda[0]), max(ate, x.borda[0]), pilar.origem + pilar.R @ np.array([x.s, y, z]), x.forca)))
    return NaAlma(viga, nomes, (), False, (*feitas, *das_chapas), _dito(pilar, "; ".join(avisos)), tuple(puxam))


def _nos_filetes(x: NaAlma, grupos: list[cd.Grupo], tipo: str, perna: float, eletrodo: str, acos: tuple) -> list[tuple]:
    """[(conferência, combinação)] dos filetes da chapa de topo junto de cada mesa que puxa, com a força inteira dela."""
    saida = []
    for nome, t in x.puxam:
        for g in grupos:
            dela = []
            for c in g.cordoes:
                a, b = (float(t.pilar.local(p)[0]) for p in (c.a, c.b))
                if abs(b - a) < 1e-6:
                    u0, u1 = (0.0, 1.0) if t.s0 - 1e-6 <= a <= t.s1 + 1e-6 else (0.0, 0.0)
                else:
                    u0, u1 = np.clip(sorted(((t.s0 - a) / (b - a), (t.s1 - a) / (b - a))), 0.0, 1.0)
                if (u1 - u0) * c.comprimento > cd.MENOR:
                    dela.append(replace(c, a=c.a + u0 * (c.b - c.a), b=c.a + u1 * (c.b - c.a)))
            if not dela:
                raise cd.SemConta(SEM_FILETE.format(nome))
            dele, F = cd.Grupo(dela, g.da_chapa), np.outer(t.forca, t.pilar.R[:, 1])
            for c, k in cd.com_as_combinacoes(dele, tipo, perna, eletrodo, acos, F, np.cross(t.onde - dele.centro, F)):
                saida.append((replace(c, passos=(lig.Passo("Força que a mesa puxa", abs(float(t.forca[k])), "kN"), *c.passos)), x.nomes[k]))
    return saida


def da_viga(v, u, a, b, rs) -> NaAlma | None:
    """A solda da ponta da viga na alma do pilar, ou na chapa de topo parafusada nela; None se não é essa ou se o pórtico não tem a viga. `u`: a união das duas; `rs`: onde
    elas se encostam."""
    for pilar, chega in ((a, b), (b, a)):
        if _na_parede(pilar, chega, rs):
            no_tubo = pf.perfil(pilar.nome).forma in DE_TUBO
            feita = _da_viga_na_alma(v, u, a, b, rs) if no_tubo else None
            return feita or NaAlma(chega, [], (), False, (), NO_TUBO if no_tubo else SO_NO_I)
    return _da_viga_na_alma(v, u, a, b, rs)


def _da_viga_na_alma(v, u, a, b, rs) -> NaAlma | None:
    if not (a.nome and b.nome):
        for pilar, chapa in ((a, b), (b, a)):
            if achada := viga_da_chapa_soldada(v, pilar, chapa):
                return _da_solda_da_chapa(v, pilar, *achada)
        return _da_chapa_de_topo(v, u, a, b)
    for pilar, viga, no in ((a, b, u.b), (b, a, u.a)):
        if len(no) != 3 or no[2] == sm.MEIO or (pilar := _no_contato(pilar, _meio(rs[0]), viga.R[:, 0])) is None or not _na_alma(pilar, rs):
            continue
        if not _direta(pilar, viga):
            return NaAlma(viga, [], (), False, (), _dito(pilar, SO_I_OU_U))
        lida, m = _lida(v, pilar, no, viga)
        if lida is None:
            return None
        no_y = float(viga.R[:, 0] @ pilar.R[:, 1])
        em_cima = 1 if viga.R[2, 2] > 0 else -1
        if m is not None:
            if dm.do_outro_lado(v, dm.da_barra(v, m, m.fundo)):
                return None                          # as duas mesas de fora são de mísulas
            quais = 0, -m.qual                       # a primeira faixa é a da mísula
        else:
            quais = 1, -1                            # a ordem de `_sem_misula`
        nomes_ = tuple(MESAS[0] if not q else DE_CIMA if q == em_cima else DE_BAIXO for q in quais)
        chapas = tuple((m.chapa.s1 - m.chapa.s0, v.aco(m.chapa).fy) if not q else _da_viga(v, viga) for q in quais)
        nomes, faixas, feitas, avisos, efetivas = _no_pilar(v, pilar, viga, lida, nomes_, chapas, m is not None)
        if all(ENRIJECEDOR.format(n) in avisos for n in nomes_) and m is None:
            avisos = [AS_DUAS, *(x for x in avisos if x not in {ENRIJECEDOR.format(n) for n in nomes_})]
        mesas = tuple(_DaViga(q, n, f.forca / no_y, e, gn=_gama_n(v, pilar, viga)) for q, n, f, e in zip(quais, nomes_, faixas, efetivas) if q)
        if m is not None:
            avisos, feitas = [x for x in avisos if x == OUTRA_BARRA], []
        if isinstance(pilar, ParedeDoTubo) and pilar.redondo and not _recortada(v, viga, no):
            avisos = [*avisos, SEM_O_RECORTE]
        return NaAlma(viga, nomes, mesas, m is not None, tuple(feitas), _dito(pilar, "; ".join([*avisos, *_da_largura(mesas)])))
    return None


def _recortada(v, viga, no) -> bool:
    """Se a ponta da viga segue a curva do tubo redondo."""
    ligada = v.ligados.get(viga.id)
    return ligada is not None and ligada.boca_em(viga.origem + (viga.s0 if no[2] == 0 else viga.s1) * viga.R[:, 0]) is not None


def _da_largura(mesas: tuple[_DaViga, ...]) -> list[str]:
    """Os avisos das mesas que não contam inteiras."""
    menores: dict[float, list[str]] = {}
    for x in mesas:
        if x.efetiva < 1.0:
            menores.setdefault(round(x.efetiva, 4), []).append(x.nome)
    return [SO_A_EFETIVA.format(" e ".join(ns), 100 * e) if len(ns) < 2 else SO_A_EFETIVA.replace("da mesa {}", "das mesas da viga").replace("dela", "delas").format(100 * e)
            for e, ns in menores.items()]


def _da_mesa(viga, c: cd.Cordao, qual: int) -> bool:
    """Se o cordão está na mesa `qual` da viga."""
    s, _y, z = viga.local((c.a + c.b) / 2)
    v0, v1 = sm.alturas(viga, float(s))
    tf = pf.perfil(viga.nome).tf / 1000
    return (z > v1 - tf - JUNTO_DA_FACE and qual > 0 or z < v0 + tf + JUNTO_DA_FACE and qual < 0) and abs(viga.R[:, 1] @ (c.b - c.a)) > 0.5 * c.comprimento


def so_o_que_conta(viga, cordoes: list[cd.Cordao], qual: int, efetiva: float) -> list[cd.Cordao]:
    """Os cordões com os da mesa `qual` sem o meio dela: a força entra na alma do pilar mais perto das mesas dele, pelas duas pontas."""
    if efetiva >= 1.0:
        return cordoes
    y = np.array([viga.local(q)[1] for c in cordoes if _da_mesa(viga, c, qual) for q in (c.a, c.b)])
    if not len(y):
        return cordoes
    meio, folga, saida = (y.min() + y.max()) / 2, np.ptp(y) * (1 - efetiva) / 2, []
    for c in cordoes:
        if not _da_mesa(viga, c, qual):
            saida.append(c)
            continue
        ya, yb = float(viga.local(c.a)[1]) - meio, float(viga.local(c.b)[1]) - meio
        for lado in (1, -1):                         # o trecho com lado·y > folga
            t = sorted(((lado * folga - ya) / (yb - ya), 1.0 if lado * (yb - ya) > 0 else 0.0))
            t0, t1 = max(t[0], 0.0), min(t[1], 1.0)
            if (lado * yb > folga or lado * ya > folga) and (t1 - t0) * c.comprimento > 1e-6:
                saida.append(replace(c, a=c.a + t0 * (c.b - c.a), b=c.a + t1 * (c.b - c.a)))
    return saida


def grupo_que_conta(x: NaAlma, g: cd.Grupo) -> cd.Grupo:
    """Os cordões da viga para a força e o momento por igual. Com mísula, a solda já se confere com a força inteira da viga, e fica como está."""
    cordoes = g.cordoes
    for m in () if x.com_misula else x.mesas:
        cordoes = so_o_que_conta(x.viga, cordoes, m.qual, m.efetiva)
    return cd.Grupo(cordoes, g.da_chapa, g.aviso)


def das_mesas(v, x: NaAlma, grupos: list[cd.Grupo], tipo: str, perna: float, eletrodo: str, acos: tuple) -> list[tuple]:
    """[(conferência, combinação)] da solda de cada mesa da viga, e da própria mesa, com a força inteira dela: a alma do pilar cede ao meio, e a da viga não a ajuda.
    Na solda da chapa de topo com o pilar, os filetes junto das mesas que puxam."""
    saida = _nos_filetes(x, grupos, tipo, perna, eletrodo, acos)
    for m in x.mesas:
        if np.abs(m.forca).max() < sm.MIUDO:
            continue
        for g in grupos:
            if not (dela := [c for c in so_o_que_conta(x.viga, g.cordoes, m.qual, m.efetiva) if _da_mesa(x.viga, c, m.qual)]):
                raise cd.SemConta(MESA_SEM_SOLDA.format(m.nome))
            F = np.outer(m.forca, x.viga.R[:, 0])
            for c, k in cd.com_as_combinacoes(cd.Grupo(dela, g.da_chapa), tipo, perna, eletrodo, acos, F, 0.0 * F):
                saida.append((replace(c, passos=(lig.Passo("Força da mesa da viga", abs(float(m.forca[k])), "kN"), *c.passos)), x.nomes[k]))
        if m.efetiva < 1.0 or m.gn > 1.0:
            k, p, aco = int(np.abs(m.forca).argmax()), pf.perfil(x.viga.nome), v.aco(x.viga)
            conta = m.efetiva * (1000 * m.largura or p.b)
            saida.append((lig.Conferencia("Mesa da viga, na largura efetiva", "5.2.2", abs(float(m.forca[k])), conta * p.tf * aco.fy / GAMA_A1 / m.gn / 1000, "kN", passos=(
                lig.Passo("Largura da mesa", p.b, "mm"), lig.Passo("Largura efetiva", conta, "mm"), lig.Passo("tf", p.tf, "mm"), lig.Passo("fy", aco.fy, "MPa"))), x.nomes[k]))
    return saida


def serve_a_alma(v, a, b) -> str:
    """Se a chapa é um enrijecedor da alma do pilar na altura de uma das mesas de fora de uma viga que chega a ela, em que solda a força se confere; vazio se não é."""
    pilar, chapa = (a, b) if a.nome else (b, a)
    if not pilar.nome or chapa.nome or pf.perfil(pilar.nome).forma not in ("I", "U"):
        return ""

    def atras(lida) -> bool:
        return lida is not None and any(any(x is chapa for x in por_tras(v, pilar, f)) for f in lida[1])
    for i in sorted(v.juntas[pilar.id]):
        for q in v.prismas.get(i, ()):
            if q.nome and any(pilar.id in v.juntas[m.chapa.id] and chega_a_alma(pilar, m) and atras(_com_misula(v, pilar, m)) for m in dm.mesas(v, q)):
                return NA_MISULA
    for no in sorted((no for no in v.de if len(no) == 3 and no[2] != sm.MEIO and (no, pilar.id) in v.soldadas), key=str):
        q = v.prismas[no[0]][no[1]]
        if _direta(pilar, q) and any(_na_alma(pilar, rs) for ach in v.das_soldas.values() for u, x, y, rs, _f in ach if no in (u.a, u.b) and (x is pilar or y is pilar)) and \
                atras(_sem_misula(v, pilar, no, q)):
            return NA_VIGA
    for no in sorted((no for no in v.de if len(no) == 3 and no[2] != sm.MEIO), key=str):
        q = v.prismas[no[0]][no[1]]
        try:
            if _direta(pilar, q) and (placa := _placa_na_alma(v, pilar, no)) and atras(_com_chapa(v, pilar, no, q, placa)):
                return NA_CHAPA_SOLDADA if placa.soldada else NA_CHAPA
        except cd.SemConta:                          # o motivo sai na solda da viga
            return NA_CHAPA
    return ""
