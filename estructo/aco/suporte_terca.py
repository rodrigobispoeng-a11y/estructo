"""MET.9j: chapa do suporte da terça, a que se solda na mesa de cima da viga ou do banzo e recebe a alma da terça parafusada. Sem Qt.

A chapa fica de pé, perpendicular ao eixo da viga, com a largura ao longo da terça; a terça não encosta na viga (`folga`). Com nervura, uma chapa
no plano da alma da viga segura a primeira por trás, entre os parafusos das duas terças, ou duas a seguram pelos lados, com uma linha só de parafusos no
meio (D-3327); a terça de tubo fica entre duas chapas iguais, sem nervura (D-4072); a nervura do meio também serve à terça contínua, com uma coluna de parafusos de cada lado dela (D-4070). Verificam-se a chapa na solda e da nervura aos
parafusos, a solda, os parafusos, os furos e, na
viga I, a mesa e a alma. Hipóteses na D-3322; o momento no plano da chapa, nas D-3776 e D-3777.

Medidas em m, forças em kN, tensões em MPa. Forças da terça no suporte: `p` perpendicular à viga, para baixo positiva; `t` ao longo da viga;
`a` ao longo da terça.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import ligacoes as lg
from estructo.aco import chapa_entre_mesas as em
from estructo.aco import mesa_do_suporte as ms
from estructo.aco import parafusos_transpasse as pt
from estructo.aco.barra_carregada import Verificacao, _Pior
from estructo.aco.barras import KN, NaoPrevisto, Passo
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, E
from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf

K_BALANCO = 2.1                             # a chapa solta em cima, a favor da segurança
GARGANTA = math.sqrt(0.5)
LARGURA_MINIMA = 0.10                       # m, da chapa
CANTO_MAXIMO = 0.030                        # m: até aqui a nervura ainda apoia na mesa junto da alma da viga (D-3329)
SOBRA = 0.010                               # m que ficam retos em cada lado da nervura chanfrada
DA_BORDA = 0.010                            # m, da borda da chapa à nervura do lado: o lugar do filete de fora
CHAPA, ATE_O_PARAFUSO = "Chapa do suporte", "Chapa entre a nervura e os parafusos"
ENTRE_AS_MESAS = "Chapa entre as mesas do pilar"
NO_CHANFRO = "Chapa e nervura no chanfro"
SOLDA, SOLDA_NERVURA, NERVURA = "Solda do suporte", "Solda da nervura", "Nervura do suporte"
PARAFUSOS, FUROS, FUROS_DA_TERCA = "Parafusos na chapa do suporte", "Furos da chapa do suporte", "Furos da terça no suporte"
MESA, ALMA = "Mesa da viga no suporte", "Alma da viga no suporte"
FACE = "Flexão da mesa sob o suporte"
LONGE_DAS_VIZINHAS = (math.inf, math.inf)                   # nenhum outro suporte divide a viga com este
NA_TERCA = "Flexão da terça no suporte"
ALMA_DA_TERCA = "Alma da terça no suporte"


@dataclass(frozen=True)
class Nervura:
    espessura: float
    comprimento: float                      # da face da chapa para trás, na solda
    altura: float
    x: float = 0.0                          # do meio da chapa ao meio de cada uma das duas; zero: uma só, no meio
    chanfro: tuple[float, float] = (0.0, 0.0)            # no canto de cima, do lado de fora: na horizontal e na vertical
    canto: float = 0.0                      # no pé, junto da chapa, para as soldas não se cruzarem

    @property
    def quantas(self) -> int:
        return 2 if self.x else 1

    @property
    def lugares(self) -> tuple[float, ...]:
        return (-self.x, self.x) if self.x else (0.0,)


@dataclass(frozen=True)
class Suporte:
    aco: Aco
    espessura: float
    largura: float
    altura: float
    folga: float = 0.010                    # da mesa da viga à mesa de baixo da terça
    perna: float = 0.005                    # do filete, dos dois lados
    eletrodo: str = "E70"
    nervura: Nervura | None = None


@dataclass(frozen=True)
class Ponta:
    """Cada linha vertical de parafusos: a única da terça contínua ou a de cada terça biapoiada que chega ao suporte."""
    perfis: tuple[SecaoAco, ...]            # os que os parafusos atravessam
    diametro: float
    classe: str
    parafusos: int = 2
    entre: float = 0.0                      # m entre centros; zero: automático
    x: float = 0.0                          # do meio da chapa, ao longo da terça
    borda: float = 0.04                     # do furo à ponta da terça
    aco: Aco | None = None                  # do perfil, para os furos dele; None: já conferidos (transpasse)
    reserva: tuple[float, float, float] | None = None       # da terça: aproveitamento, Mrd (kN·m) e vão (m); None: não recebe o momento da chapa
    entre_colunas: float = 0.0              # m; maior que zero: os parafusos se repetem em duas colunas, com a nervura entre elas (D-4070)
    aco_da_alma: Aco | None = None          # o do perfil quando os furos já foram conferidos, para a flexão da alma com a calha

    @property
    def h(self) -> float:
        return self.perfis[0].h

    @property
    def tubo(self) -> bool:
        """Duas chapas, uma de cada lado do tubo, com os parafusos atravessando as duas e o tubo (D-4072)."""
        return self.perfis[0].forma == "TR"

    @property
    def colunas(self) -> tuple[float, ...]:
        """Do meio da chapa a cada coluna de parafusos."""
        return (self.x - self.entre_colunas / 2, self.x + self.entre_colunas / 2) if self.entre_colunas else (self.x,)

    @property
    def longe(self) -> float:
        return max(map(abs, self.colunas))

    @property
    def passo(self) -> float:
        if self.parafusos == 1:
            return 0.0
        return self.entre or pt.distancia_automatica(self.diametro, self.parafusos, min(map(alma_plana, self.perfis)))


def alma_plana(s: SecaoAco) -> float:
    """m, da alma entre os cantos; no tubo, com o raio de fora de pelo menos duas espessuras."""
    return s.h - 2 * max(s.raio, 2 * s.tw) if s.forma == "TR" else do.alma_plana(s)


def largura_automatica(pontas: Sequence[Ponta], mesa: float = 0.0) -> float:
    """Da chapa (m), de 10 em 10 mm: duas vezes o diâmetro do furo à borda lateral, no mínimo a borda da NBR 8800. `mesa`: a largura da viga que a
    recebe; a chapa que passaria dela encosta os furos na borda mínima, de 5 em 5 mm (D-3326)."""
    minima = max(lg.borda_minima(q.diametro * 1000) / 1000 + q.longe for q in pontas)
    largura = max(LARGURA_MINIMA, math.ceil(200 * max(minima, max(2 * q.diametro + q.longe for q in pontas)) - 1e-6) / 100)
    if mesa and largura > mesa:
        largura = max(min(largura, math.floor(200 * mesa + 1e-6) / 200), math.ceil(400 * minima - 1e-6) / 200)
    return largura


def colunas_automaticas(diametro: float, nervura: float, perna: float) -> float:
    """m entre as duas colunas, com a nervura e os filetes dela no meio e um diâmetro e meio de cada filete ao parafuso, de 10 em 10 mm."""
    return math.ceil(200 * (nervura / 2 + perna + 1.5 * diametro) - 1e-6) / 100


def lugar_das_nervuras(largura: float, mesa: float, espessura: float) -> float:
    """Do meio da chapa (m) ao meio de cada uma das duas nervuras, dentro da mesa que recebe a chapa."""
    return (min(largura, mesa) if mesa else largura) / 2 - DA_BORDA - espessura / 2


def mesa_do_apoio(perfil: str, angulo: float) -> float:
    """Largura (m) da face de cima de quem recebe a chapa, girado de `angulo` em torno do eixo; zero quando ela não é plana ou não se conhece."""
    p = pf.perfil(perfil)
    if p.forma not in ("I", "U", "Ue", "TR"):
        return 0.0
    seno = math.sin(angulo)
    deitado = seno < -0.99 or seno > 0.99 and p.forma == "TR"                              # o U de alma para baixo só tem as bordas das mesas em cima
    if p.forma == "I" and abs(seno) < 0.1:
        return pf.mesas_do_i(p)[0 if math.cos(angulo) > 0 else 1][0] / 1000
    return p.b / 1000 if abs(seno) < 0.1 else p.h / 1000 if deitado and p.forma != "I" else 0.0


def altura_automatica(ponta: Ponta, folga: float) -> float:
    """Do pé ao alto da chapa: duas vezes o diâmetro acima do último furo, no mínimo a borda da NBR 8800, de 5 em 5 mm."""
    acima = max(2 * ponta.diametro, lg.borda_minima(ponta.diametro * 1000) / 1000)
    return math.ceil((folga + ponta.h / 2 + (ponta.parafusos - 1) * ponta.passo / 2 + acima) * 200 - 1e-6) / 200


def _alturas(s: Suporte, q: Ponta) -> np.ndarray:
    """De cada parafuso, a partir da solda, de baixo para cima."""
    return s.folga + q.h / 2 + (np.arange(q.parafusos) - (q.parafusos - 1) / 2) * q.passo


def conferir(s: Suporte, pontas: Sequence[Ponta]) -> None:
    """Furos dentro da chapa, com as distâncias mínimas da NBR 8800 (6.3.9 e 6.3.11), perna do filete e esbeltez da nervura."""
    if min(s.espessura, s.largura, s.altura, s.perna) <= 0 or s.folga < 0:
        raise NaoPrevisto("as medidas da chapa do suporte têm de ser maiores que zero")
    for q in pontas:
        try:
            pt.conferir_furos(q.diametro, q.parafusos, q.passo, q.borda, min(map(alma_plana, q.perfis)))
        except ValueError as motivo:
            raise NaoPrevisto(str(motivo)) from None
        d, borda = q.diametro, lg.borda_minima(q.diametro * 1000) / 1000
        baixo, alto = (s.folga + q.h / 2 + k * (q.parafusos - 1) * q.passo / 2 for k in (-1, 1))
        if q.parafusos > 1 and q.passo < 2.7 * d - 1e-6:
            raise NaoPrevisto(f"os parafusos do suporte pedem {2700 * d:.0f} mm entre centros")
        if s.altura - alto < borda - 1e-6 or baixo < borda + s.perna - 1e-6:
            raise NaoPrevisto(f"a chapa do suporte tem de passar pelo menos {borda * 1000:.0f} mm dos furos, em cima e embaixo")
        if s.largura / 2 - q.longe < borda - 1e-6:
            raise NaoPrevisto(f"a chapa do suporte pede pelo menos {borda * 1000:.0f} mm do furo à borda lateral")
    if len(pontas) > 1 and any(q.entre_colunas for q in pontas):
        raise NaoPrevisto("as duas colunas de parafusos são da terça que passa sozinha pelo suporte")
    if any(0 < q.entre_colunas < 2.7 * q.diametro - 1e-6 for q in pontas):
        raise NaoPrevisto(f"as colunas de parafusos do suporte pedem {2700 * pontas[0].diametro:.0f} mm entre centros")
    if any(q.tubo for q in pontas):
        if any(len(q.perfis) > 1 for q in pontas):
            raise NaoPrevisto("a terça de tubo não leva transpasse")
        if len({(q.perfis[0].forma, q.perfis[0].b) for q in pontas}) > 1:
            raise NaoPrevisto("as duas terças do suporte têm de ter a mesma largura, para as duas chapas encostarem nelas")
        if s.nervura is not None:
            raise NaoPrevisto("a terça de tubo leva duas chapas, uma de cada lado, sem nervura")
    x = sorted(q.x for q in pontas)
    if any(b - a < 2.7 * max(q.diametro for q in pontas) - 1e-6 for a, b in itertools.pairwise(x)):
        raise NaoPrevisto("os furos das duas terças estão perto demais na chapa do suporte")
    if len(pontas) > 1 and (x[0] * x[-1] > 0 or any(abs(q.x) < q.borda - 1e-6 for q in pontas)):
        raise NaoPrevisto("as duas terças se cruzam no suporte: afaste os furos do meio da chapa")
    minima = lg.perna_minima(s.espessura * 1000) / 1000
    if s.perna < minima - 1e-6:
        raise NaoPrevisto(f"o filete do suporte tem de ter pelo menos {minima * 1000:.0f} mm de perna")
    n = s.nervura
    if n is not None:
        if min(n.espessura, n.comprimento) <= 0 or not 0 < n.altura <= s.altura + 1e-9:
            raise NaoPrevisto("a nervura do suporte tem medida inválida")
        if min(*n.chanfro, n.canto) < 0 or (n.chanfro[0] > 0) != (n.chanfro[1] > 0) \
                or n.canto > CANTO_MAXIMO + 1e-9 or max(n.chanfro[0], n.canto) > n.comprimento - SOBRA + 1e-9 or n.chanfro[1] + n.canto > n.altura - SOBRA + 1e-9:
            raise NaoPrevisto("o chanfro da nervura do suporte não cabe nela")
        limite = 0.56 * math.sqrt(E / s.aco.fy)                                    # borda livre, Tabela F.1
        if min(n.comprimento, n.altura) / n.espessura > limite:
            raise NaoPrevisto(f"a nervura do suporte é esbelta demais: até {limite:.1f} vezes a espessura".replace(".", ","))
        if any(n.altura < max(_alturas(s, q)) - 1e-6 for q in pontas):
            raise NaoPrevisto("a nervura do suporte tem de chegar pelo menos ao último furo")
        if n.x and (n.x < 0 or len(pontas) > 1 or pontas[0].x or pontas[0].entre_colunas):
            raise NaoPrevisto("com duas nervuras, os parafusos do suporte ficam numa linha só, no meio da chapa")
        if n.x + n.espessura / 2 > s.largura / 2 + 1e-6:
            raise NaoPrevisto("as nervuras do suporte passam da chapa")
        if any(abs(abs(x) - n.x) < n.espessura / 2 + s.perna + q.diametro - 1e-6 for q in pontas for x in q.colunas):
            raise NaoPrevisto("a nervura do suporte não deixa lugar para a porca: "
                              + ("alargue a chapa" if n.x else "afaste os furos do meio da chapa ou tire a nervura"))


@dataclass(frozen=True)
class _Base:
    """Chapa e nervura na solda; `y` do meio da espessura da chapa para trás."""
    area: float
    yg: float
    ix: float                               # em torno do eixo paralelo à largura
    iy: float
    y: tuple[float, float]                  # as fibras extremas


def _base(s: Suporte, de: float = 0.0, ate: float | None = None) -> _Base:
    """`de` e `ate`: o trecho da nervura que existe na altura da seção, da face da chapa para trás; vazio: no pé, sem o canto das soldas."""
    t, b, n = s.espessura, s.largura, s.nervura
    if n is None:
        return _Base(b * t, 0.0, b * t ** 3 / 12, t * b ** 3 / 12, (-t / 2, t / 2))
    de, ate = (n.canto, n.comprimento) if ate is None else (de, ate)
    c = ate - de
    a1, a2, y2 = b * t, n.quantas * n.espessura * c, t / 2 + (de + ate) / 2
    yg = a2 * y2 / (a1 + a2)
    ix = b * t ** 3 / 12 + a1 * yg ** 2 + n.quantas * n.espessura * c ** 3 / 12 + a2 * (y2 - yg) ** 2
    iy = t * b ** 3 / 12 + n.quantas * c * n.espessura ** 3 / 12 + a2 * n.x ** 2
    return _Base(a1 + a2, yg, ix, iy, (-t / 2, t / 2 + ate))


def _filetes(s: Suporte) -> list[tuple[float, float, float, float]]:
    """(x0, y0, x1, y1) de cada cordão na mesa da viga, no pé dele."""
    t, b, n = s.espessura / 2, s.largura / 2, s.nervura
    if n is None:
        return [(-b, -t, b, -t), (-b, t, b, t)]
    e = n.espessura / 2
    faces = [x + lado * e for x in n.lugares for lado in (-1, 1)]
    atras = [-b, *faces, b]                                                                  # entre as nervuras a chapa tem o filete dela
    return [(-b, -t, b, -t), *((x0, t, x1, t) for x0, x1 in zip(atras[::2], atras[1::2], strict=True)), *((x, t + n.canto, x, t + n.comprimento) for x in faces)]


def _na_solda(s: Suporte, p, mx, my, vt, va) -> np.ndarray:
    """Força por metro de cordão (kN/m) no ponto mais solicitado, pela teoria elástica; `mx` em torno do meio da chapa."""
    linhas = np.array(_filetes(s))
    x0, y0, x1, y1 = linhas.T
    comp = np.hypot(x1 - x0, y1 - y0)
    total = comp.sum()
    yg = float((comp * (y0 + y1) / 2).sum() / total)
    ix = float((comp * ((y0 + y1) / 2 - yg) ** 2 + comp * (y1 - y0) ** 2 / 12).sum())
    iy = float((comp * ((x0 + x1) / 2) ** 2 + comp * (x1 - x0) ** 2 / 12).sum())
    y = max(abs(y - yg) for y in (*y0, *y1))
    normal = np.abs(p) / total + (np.abs(mx) + np.abs(p) * yg) * y / ix + np.abs(my) * s.largura / 2 / iy
    return np.sqrt(normal ** 2 + (vt / total) ** 2 + (va / total) ** 2)


def torque(s: Suporte, pontas: Sequence[Ponta], p, a, centro: float, ate_o_eixo: float = 0.0) -> np.ndarray:
    """kN·m que o suporte leva à viga em torno do eixo dela, por combinação, positivo no sentido que leva `a` a tombar a chapa. `centro`: m, do meio da
    chapa ao centro de cisalhamento da viga, ao longo da terça; `ate_o_eixo`: m, da face que recebe a chapa ao eixo da viga (D-3777)."""
    x, z = np.array([q.x for q in pontas]), np.array([s.folga + q.h / 2 + ate_o_eixo for q in pontas])
    return (np.asarray(p, float) * (x - centro)).sum(axis=1) + (np.asarray(a, float) * z).sum(axis=1)


def verificar(s: Suporte, pontas: Sequence[Ponta], p, t, a, nomes: Sequence[str], onde: float | None = None,
              viga: SecaoAco | None = None, aco_da_viga: Aco | None = None, na_ponta: bool = False, mesa: float = 0.0,
              faces: Sequence[ms.Apoio] = (), atras: float = math.inf, adiante: float = math.inf,
              entre: em.EntreMesas | None = None, gira: bool | None = None, so_na_terca: bool = False,
              da_calha=None, vizinhas: tuple[float, float] = LONGE_DAS_VIZINHAS) -> dict[str, Verificacao]:
    """O pior caso de cada verificação. `p`, `t`, `a`: combinação × ponta. `viga`: a que recebe a chapa, para a mesa e a alma dela, só I;
    `na_ponta`: a chapa está perto da extremidade da viga; `mesa`: a largura de quem recebe a chapa, sem a viga I (D-3326);
    `faces`: as mesas ou paredes que se dobram com o momento da chapa, a de cada viga que chega ao suporte (D-3328); `atras` e `adiante`: da chapa às
    pontas livres da viga, para o lado da nervura e para o da terça; `entre`: a chapa vai até a alma do pilar de lado, soldada nas mesas dele (D-3775);
    `gira`: quem recebe a chapa é barra de aço que gira em torno do eixo; vazio: quando há `faces`;
    `da_calha`: combinação × ponta, kN·m em torno do eixo da terça, do peso da calha presa fora da alma dela (D-3778);
    `vizinhas`: até o meio do caminho aos suportes vizinhos na mesma viga, nos sentidos de `atras` e `adiante` (D-4074).

    O momento no plano da chapa fica na terça, muito mais rígida que a viga à torção, pelo binário dos parafusos. Se ela ou os parafusos não o aguentam,
    fica na mesa e torce a viga, a não ser com `so_na_terca` (D-3777)."""
    dados = s, pontas, p, t, a, nomes, onde, viga, aco_da_viga, na_ponta, mesa, faces, atras, adiante, entre, da_calha, vizinhas
    if not (bool(faces) if gira is None else gira) or not all((q.parafusos > 1 or q.entre_colunas) and q.reserva for q in pontas):
        return _contar(*dados, na_mesa=True)
    da_terca = _contar(*dados, na_mesa=False)
    if so_na_terca or pior_da_chapa(da_terca) <= 1.0:
        return da_terca
    da_mesa = _contar(*dados, na_mesa=True)
    return da_mesa if pior_da_chapa(da_mesa) < pior_da_chapa(da_terca) - 1e-9 else da_terca


def pior_da_chapa(conta: dict[str, Verificacao]) -> float:
    """O maior aproveitamento que a chapa e quem segura o momento dela mudam: a alma da terça com a calha é a mesma em qualquer chapa."""
    return max((q.aproveitamento for q in conta.values() if q.nome != ALMA_DA_TERCA), default=0.0)


def _contar(s: Suporte, pontas: Sequence[Ponta], p, t, a, nomes: Sequence[str], onde, viga, aco_da_viga, na_ponta, mesa, faces, atras, adiante, entre,
            da_calha, vizinhas, na_mesa: bool) -> dict[str, Verificacao]:
    """`na_mesa`: o momento no plano da chapa fica na mesa da viga; senão, volta para a terça."""
    conferir(s, pontas)
    if entre is not None:
        if s.nervura is not None:
            raise NaoPrevisto("a nervura não tem onde se apoiar no pilar de lado para a parede")
        mesa = entre.largura
    # as contas são as de uma chapa; no tubo cada uma leva metade das forças e do momento da calha, e a viga e a terça recebem a soma das duas
    chapas = 2 if pontas[0].tubo else 1
    p, t, a, calha = (np.asarray(v, float).reshape(len(nomes), len(pontas)) / chapas for v in (p, t, a, np.zeros((len(nomes), len(pontas))) if da_calha is None else da_calha))
    calha = np.abs(calha)
    pior, fy, inteira = _Pior(), s.aco.fy, s
    mesa = viga.b if viga is not None else mesa
    if mesa and mesa < s.largura:                                                          # só a largura sobre a mesa está soldada (D-3326)
        s = replace(s, largura=mesa)
        if s.nervura is not None and s.nervura.x + s.nervura.espessura / 2 > mesa / 2 + 1e-6:
            raise NaoPrevisto("as nervuras do suporte passam da mesa de quem recebe a chapa")

    def anotar(nome: str, sd, rd: float, unidade: str, item: str, modo: str = "", passos=lambda k: ()) -> None:
        sd = np.asarray(sd)
        k = int(sd.argmax())
        if sd[k] > 1e-9:
            pior(Verificacao(nome, float(sd[k]), rd, unidade, float(sd[k]) / rd, nomes[k], modo, onde, item, tuple(passos(k))))

    # os esforços na solda: a força ao longo da viga entra pela mesa de cima da terça, a da telha; a normal, no plano da alma dela
    braco_t = np.array([s.folga + q.h for q in pontas])
    braco_a = np.array([s.folga + q.h / 2 for q in pontas])
    ev = np.array([(s.espessura + sum(c.tw for c in q.perfis)) / 2 for q in pontas])
    x = np.array([q.x for q in pontas])
    normal, vt, va = p.sum(axis=1), np.abs(t.sum(axis=1)), np.abs(a.sum(axis=1))
    excentrico = np.abs((p * ev).sum(axis=1)) + calha.sum(axis=1)                          # a calha pode pesar para qualquer dos lados da chapa
    my = np.abs((p * x).sum(axis=1)) + np.abs((a * braco_a).sum(axis=1))

    mx = np.abs((t * braco_t).sum(axis=1)) + excentrico                                    # o que dobra a chapa, na solda
    # a mesa segura por uma alma só, a do U, recebe a força na alma, fora do meio da chapa (D-3777)
    fora = [abs(f.almas[0]) if len(f.almas) == 1 else 0.0 for f in faces]
    da_alma = np.abs(normal) * max(fora, default=0.0)
    # com a chapa segura pela terça, esse momento passa por ela: junto dos parafusos soma-se ao outro; na solda, fica um ou o outro
    na_chapa, no_pe = (my, my) if na_mesa else (my + da_alma, np.maximum(my, da_alma))
    livre = max(s.folga + q.h / 2 - (q.parafusos - 1) * q.passo / 2 for q in pontas)       # da solda ao primeiro parafuso

    def chapa_sozinha() -> None:
        """5.5.1.2 na chapa sozinha: plastifica na espessura e fica elástica na largura."""
        area, w, w_forte = s.largura * s.espessura, s.largura * s.espessura ** 2 / 4, s.espessura * s.largura ** 2 / 6
        ne = math.pi ** 2 * E * s.largura * s.espessura ** 3 / 12 / (K_BALANCO * livre) ** 2 * KN
        nt = area * fy / GAMA_A1 * KN
        nc = ba.fator_chi(math.sqrt(area * fy * KN / ne)) * nt
        comprimida, tracionada = np.maximum(normal, 0.0), np.maximum(-normal, 0.0)
        if comprimida.max() >= ne:
            k = int(comprimida.argmax())
            pior(Verificacao(CHAPA, float(comprimida[k]), ne, "kN", math.inf, nomes[k], "Flambagem elástica da chapa", onde, "8800, C.2.2"))
            return
        b1 = 1.0 / (1.0 - comprimida / ne)
        mrd, mrd_forte = w * fy / GAMA_A1 * KN, w_forte * fy / GAMA_A1 * KN
        m, n = b1 * mx, np.maximum(comprimida / nc, tracionada / nt)
        momentos = m / mrd + na_chapa / mrd_forte
        total = np.where(n >= 0.2, n + 8 / 9 * momentos, n / 2 + momentos)
        anotar(CHAPA, total, 1.0, "", "8800, 5.5.1.2", "Flexão da chapa com a força da terça", lambda k: (
            Passo("Força perpendicular à viga", float(normal[k]), "kN"), Passo("Força ao longo da viga", float(vt[k]), "kN"),
            Passo("Força ao longo da terça", float(va[k]), "kN"), Passo("M fora do plano", float(m[k]), "kN·m"), Passo("Mrd fora do plano", mrd, "kN·m"),
            Passo("M no plano", float(na_chapa[k]), "kN·m"), Passo("Mrd no plano", mrd_forte, "kN·m"), Passo("Nc,rd", nc, "kN"), Passo("Nt,rd", nt, "kN")))

    perna, fw = s.perna, lg.fw_do_eletrodo(s.eletrodo)
    solda_rd = 0.6 * fw * GARGANTA * perna / lg.GAMA_W2 * KN                                 # kN/m, θ = 0
    if s.nervura is None:
        chapa_sozinha()
    else:
        n, g = s.nervura, _base(s)
        m = mx + np.abs(normal) * g.yg
        tensao = (np.abs(normal) / g.area + m * max(abs(v - g.yg) for v in g.y) / g.ix + na_chapa * s.largura / 2 / g.iy) / KN
        anotar(CHAPA, tensao, fy / GAMA_A1, "MPa", "8800, 5.5.2.3", "Tensão normal na chapa com nervura", lambda k: (
            Passo("Força perpendicular à viga", float(normal[k]), "kN"), Passo("M fora do plano", float(m[k]), "kN·m"),
            Passo("M no plano", float(na_chapa[k]), "kN·m"), Passo("Área", g.area * 1e4, "cm²"), Passo("Ix", g.ix * 1e8, "cm⁴")))
        # a nervura equilibra o momento com uma força a dois terços do comprimento, que chega a ela pela solda na chapa
        na_nervura = mx / (2 * n.comprimento / 3) / (n.altura - n.canto) / n.quantas                     # kN/m, em cada uma
        anotar(SOLDA_NERVURA, na_nervura / 2, solda_rd, "kN/m", "8800, 6.2.5", "Metal da solda")
        anotar(NERVURA, na_nervura, 0.6 * n.espessura * fy / GAMA_A1 * KN, "kN/m", "8800, 5.4.3", "Cisalhamento junto da solda")
        _no_chanfro(s, pontas, t, normal, excentrico, na_chapa, anotar)
        for j, q in enumerate(pontas):
            _ate_o_parafuso(s, q, t[:, j], calha[:, j], anotar)
    anotar("Cortante na chapa do suporte", np.hypot(vt, va), 0.6 * s.largura * s.espessura * fy / GAMA_A1 * KN, "kN", "8800, 5.4.3")
    if entre is not None:
        usada, trd, mrd = em.na_chapa(entre, s.espessura, fy / GAMA_A1 * KN, mx, vt)
        anotar(ENTRE_AS_MESAS, usada, 1.0, "", "8800, 5.4.2 e 5.5.2", "Torção e flexão até as soldas", lambda k: (
            Passo("M fora do plano", float(mx[k]), "kN·m"), Passo("Força ao longo do pilar", float(vt[k]), "kN"), Passo("Trd em cada lado", trd, "kN·m"),
            Passo("Mrd de mesa a mesa", mrd, "kN·m")))
        q = em.na_solda(entre, mx, my, normal, vt, va)
        anotar("Chapa junto da solda das mesas", 2 * q, 0.6 * s.espessura * fy / GAMA_A1 * KN, "kN/m", "8800, 5.4.3")
        anotar(SOLDA, q, solda_rd, "kN/m", "8800, 6.2.5", "Metal da solda", lambda k: (
            Passo("Cordão em cada mesa", entre.solda * 1000, "mm"), Passo("Perna", perna * 1000, "mm"), Passo("M fora do plano", float(mx[k]), "kN·m"),
            Passo("M no plano", float(my[k]), "kN·m")))
    else:
        anotar(SOLDA, _na_solda(s, normal, mx, no_pe, vt, va), solda_rd, "kN/m", "8800, 6.2.5", "Metal da solda", lambda k: (
            Passo("Perna", perna * 1000, "mm"), Passo("Força perpendicular à viga", float(normal[k]), "kN"), Passo("M fora do plano", float(mx[k]), "kN·m"),
            Passo("M no plano", float(no_pe[k]), "kN·m"), Passo("fw", fw, "MPa")))
    na_terca = np.zeros((len(nomes), len(pontas)))
    if not na_mesa:
        rigidez = np.array([1 / q.reserva[2] for q in pontas])                              # duas terças o dividem pela rigidez, 3EI/L
        na_terca = np.outer(my + da_alma, rigidez / rigidez.sum()) * chapas
    for f, e in zip(faces, fora, strict=True):
        entre_chapas = pontas[0].perfis[0].b if chapas > 1 else 0.0
        mrd, mrd_no_plano, nrd, quantas = _da_face(f, s, atras, adiante, vizinhas, entre_chapas)
        governa = mrd_no_plano < _da_face(f, s, atras, adiante, LONGE_DAS_VIZINHAS, entre_chapas)[1] - 1e-9
        perto = (Passo("Do suporte ao meio do caminho até o vizinho mais próximo", min(vizinhas), "m"),) if governa else ()
        no_plano = my + np.abs(normal) * e if na_mesa else np.zeros(len(nomes))
        # a soma das frações fica a favor da segurança: a região das forças que a mesa resiste é convexa
        anotar(FACE, quantas * (mx / mrd + no_plano / mrd_no_plano + np.abs(normal) / nrd), 1.0, "", "8800, 5.7.3 e charneiras plásticas", "Dobra em volta da chapa",
               lambda k, mrd=mrd, no_plano=no_plano, mrd_no_plano=mrd_no_plano, nrd=nrd, quantas=quantas, perto=perto: (
                   Passo("M fora do plano", quantas * float(mx[k]), "kN·m"), Passo("Mrd da mesa", mrd, "kN·m"),
                   Passo("M no plano", quantas * float(no_plano[k]), "kN·m"), Passo("Mrd da mesa no plano", mrd_no_plano, "kN·m"),
                   Passo("Força perpendicular à viga", quantas * float(normal[k]), "kN"), Passo("Nrd da mesa", nrd, "kN"), *perto))
    _tracao_liquida(inteira, pontas, normal, anotar)
    for j, q in enumerate(pontas):
        _parafusos(inteira, q, p[:, j], t[:, j], a[:, j], na_terca[:, j] / chapas, calha[:, j], anotar)
        _alma_da_terca(q, calha[:, j], anotar)
        if na_terca.any():
            (usado, mrd, _vao), nela = q.reserva, na_terca[:, j]
            anotar(NA_TERCA, usado + nela / mrd, 1.0, "", "D-3777", "Momento da chapa somado ao da terça", lambda k: (
                Passo("Aproveitamento da terça", usado, ""), Passo("M da chapa na terça", float(nela[k]), "kN·m"), Passo("Mrd da terça", mrd, "kN·m")))
    if viga is not None and viga.forma == "I" and aco_da_viga is not None:
        _na_viga(viga, aco_da_viga, chapas * normal, s, na_ponta, anotar)
    return pior.itens


def _da_face(face: ms.Apoio, s: Suporte, atras: float, adiante: float, vizinhas: tuple[float, float], tubo: float = 0.0) -> tuple[float, float, float, int]:
    """Mrd fora do plano da chapa e no plano dela (kN·m), Nrd (kN) da mesa ou parede e quantas chapas as dividem. `tubo`: m, a largura do que fica entre
    duas chapas; longe uma da outra, cada uma tem o seu pedaço da mesa, que entre elas só torce até o meio do caminho (D-4072).
    `vizinhas` vem do eixo da terça, e a chapa de fora está mais perto delas."""
    n, frente = s.nervura, s.espessura + 2 * s.perna
    comprimento = min(n.comprimento, max(atras, 0.0)) if n else 0.0                        # só o que tem viga embaixo
    na_borda = min(atras - comprimento, adiante) < face.largura
    mrd, nrd = ms.resistencias(face, s.largura, frente, n.lugares if n else (), comprimento, na_borda)
    if tubo and ms.separadas(face, s.largura, frente, tubo + s.espessura):
        return mrd, ms.no_plano(face, s.largura, frente, min(atras, adiante), tubo / 2, (max(0.0, min(vizinhas) - (tubo + s.espessura) / 2), math.inf)), nrd, 1
    return mrd, ms.no_plano(face, s.largura, frente, atras, adiante, vizinhas), nrd, 2 if tubo else 1


def _no_chanfro(s: Suporte, pontas: Sequence[Ponta], t, normal, excentrico, my, anotar) -> None:
    """A chapa com o que resta da nervura em cada altura do chanfro de cima, até o último parafuso: acima dele a força da terça já saiu da chapa."""
    n = s.nervura
    de, ate = n.altura - n.chanfro[1], min(n.altura, max(float(_alturas(s, q)[-1]) for q in pontas))
    if not n.chanfro[1] or ate <= de:
        return
    for z in np.linspace(de, ate, 9)[1:]:
        g = _base(s, 0.0, n.comprimento - n.chanfro[0] * (z - de) / n.chanfro[1])
        braco = np.array([s.folga + q.h - z for q in pontas])
        m = np.abs((t * braco).sum(axis=1)) + excentrico + np.abs(normal) * g.yg
        tensao = (np.abs(normal) / g.area + m * max(abs(v - g.yg) for v in g.y) / g.ix + my * s.largura / 2 / g.iy) / KN
        anotar(NO_CHANFRO, tensao, s.aco.fy / GAMA_A1, "MPa", "8800, 5.5.2.3", "Tensão normal na chapa com a nervura chanfrada", lambda k, z=z, m=m: (
            Passo("Altura acima da solda", float(z) * 1000, "mm"), Passo("M fora do plano", float(m[k]), "kN·m")))


def _tracao_liquida(s: Suporte, pontas: Sequence[Ponta], normal, anotar) -> None:
    """5.2.2 na linha de furos, quando a terça puxa a chapa para cima."""
    furos = sum(len(q.colunas) * (pt.furo_padrao(q.diametro) + 0.002) for q in pontas)                          # 5.2.4.1
    rd = (s.largura - furos) * s.espessura * s.aco.fu / GAMA_A2 * KN
    anotar("Tração na linha de furos", np.maximum(-normal, 0.0), rd, "kN", "8800, 5.2.2", "Ruptura da seção líquida")


def _tracao(s: Suporte, q: Ponta, t, calha) -> np.ndarray:
    """No parafuso mais puxado (kN), pela força ao longo da viga, que entra pela mesa de cima e gira o grupo, e pelo momento da calha.
    Com um parafuso só, a calha pode empurrar o alto da terça contra a chapa, que acima dele é curta: vale o menor dos dois braços (D-3778)."""
    n = q.parafusos
    y = (np.arange(n) - (n - 1) / 2) * q.passo
    # com um parafuso só, a alma apoia na chapa meia altura dela abaixo dele
    if n == 1:
        apoio = min(map(alma_plana, q.perfis)) / 2
        pela_volta, da_calha = 1 / apoio, 1 / min(apoio, s.altura - float(_alturas(s, q)[0]))
    else:
        pela_volta = da_calha = y.max() / float((y ** 2).sum())
    return (np.abs(t) * (1 / n + q.h / 2 * pela_volta) + calha * da_calha) / len(q.colunas)


def _alma_da_terca(q: Ponta, calha, anotar) -> None:
    """O momento da calha chega às mesas da terça como um binário de forças de lado, e a alma o leva dobrando-se da mesa ao parafuso mais perto dela, numa faixa que se abre a 45°
    para cada lado do furo sem passar da ponta da terça (D-3778)."""
    aco = q.aco or q.aco_da_alma
    if aco is None or q.tubo or not calha.any():                                              # no tubo, as mesas empurram direto as duas chapas
        return
    braco = q.h / 2 - (q.parafusos - 1) * q.passo / 2
    faixa, na_mesa = braco + min(braco, q.borda), calha / (q.h - q.perfis[0].tw)
    mrd = faixa * sum(c.tw ** 2 for c in q.perfis) / 4 * aco.fy / GAMA_A1 * KN
    anotar(ALMA_DA_TERCA, na_mesa * braco, mrd, "kN·m", "8800, 5.4.2", "Flexão da alma com o momento da calha", lambda k: (
        Passo("Momento da calha", float(calha[k]), "kN·m"), Passo("Força em cada mesa", float(na_mesa[k]), "kN"), Passo("Braço até o parafuso", braco * 1000, "mm"),
        Passo("Faixa", faixa * 1000, "mm")))


def _ate_o_parafuso(s: Suporte, q: Ponta, t, calha, anotar) -> None:
    """A chapa em balanço da face da nervura ao parafuso mais puxado, ou apoiada nas duas, com ele no meio, numa faixa que se abre a 45° até a
    nervura, sem passar do meio do caminho até o parafuso vizinho nem do alto dela."""
    n = s.nervura
    braco, z = abs(q.longe - n.x) - n.espessura / 2, _alturas(s, q)
    faixa = min(braco, s.nervura.altura - z[-1]) + min(braco, q.passo / 2 if q.parafusos > 1 else z[0])
    tracao, mrd = _tracao(s, q, t, calha), faixa * s.espessura ** 2 / 4 * s.aco.fy / GAMA_A1 * KN
    anotar(ATE_O_PARAFUSO, tracao * braco / n.quantas, mrd, "kN·m", "8800, 5.4.2", "Flexão da chapa com a tração do parafuso", lambda k: (
        Passo("Tração no parafuso", float(tracao[k]), "kN"), Passo("Braço até a nervura", braco * 1000, "mm"), Passo("Faixa", faixa * 1000, "mm")))


def _parafusos(s: Suporte, q: Ponta, p, t, a, m, calha, anotar) -> None:
    """Corte pela força no plano da alma e pelo binário de `m`, o momento que a chapa devolve à terça, e tração pela força ao longo da viga
    e pelo momento da calha."""
    n, passo, d = q.parafusos, q.passo, q.diametro
    y = (np.arange(n) - (n - 1) / 2) * passo
    c, meia = len(q.colunas), q.entre_colunas / 2
    polar = c * float((y ** 2).sum()) + n * c * meia ** 2
    pelo_binario = m / polar if polar else 0.0                                               # kN/m, no mais afastado dos dois lados
    corte = np.hypot(np.abs(p) / (n * c) + pelo_binario * meia, np.abs(a) / (n * c) + pelo_binario * y.max())
    tracao = _tracao(s, q, t, calha)
    r_corte = pt.corte(d, q.classe)
    r_tracao = 0.75 * math.pi * d ** 2 / 4 * pt.fub(q.classe, d) / pt.GAMA_PARAFUSO * KN     # 14762, 10.3.6
    anotar(PARAFUSOS, (corte / r_corte.rd) ** 2 + (tracao / r_tracao) ** 2, 1.0, "", "14762, 10.3.8", "Tração e corte no parafuso", lambda k: (
        *((Passo("M da chapa na terça", float(m[k]), "kN·m"),) if m[k] else ()),
        *((Passo("Momento da calha", float(calha[k]), "kN·m"),) if calha[k] else ()), Passo("Corte em cada parafuso", float(corte[k]), "kN"), Passo("Fv,rd", r_corte.rd, "kN"), Passo("Tração no parafuso", float(tracao[k]), "kN"),
        Passo("Ft,rd", r_tracao, "kN"), *r_corte.passos))
    acima = s.altura - (s.folga + q.h / 2 + (n - 1) * passo / 2)
    ao_lado = [q.entre_colunas - pt.furo_padrao(d) / 2] if c > 1 else []
    e = min(acima, s.largura / 2 - q.longe, *([passo - pt.furo_padrao(d) / 2] if n > 1 else []), *ao_lado)
    r = pt.furo(d, s.espessura, s.aco.fu, e, min(s.espessura, *(c.tw for c in q.perfis)))
    anotar(FUROS, corte, r.rd, "kN", "14762, 10.3.4 e 10.3.5", r.modo, lambda k: r.passos)
    if q.aco is not None:
        e = min([passo - pt.furo_padrao(d) / 2] if n > 1 else [min(map(alma_plana, q.perfis)) / 2])
        e = min(e, q.borda, *ao_lado) if max(np.abs(a).max(), np.abs(m).max()) > 1e-6 else e
        na_terca = pt.furo(d, sum(c.tw for c in q.perfis), q.aco.fu, e, min(s.espessura, *(c.tw for c in q.perfis)))
        anotar(FUROS_DA_TERCA, corte, na_terca.rd, "kN", "14762, 10.3.4 e 10.3.5", na_terca.modo, lambda k: na_terca.passos)


def _na_viga(viga: SecaoAco, aco: Aco, normal, s: Suporte, na_ponta: bool, anotar) -> None:
    """5.7.2 (a terça puxa a mesa) e 5.7.3 (alma), com a força na largura da chapa ao longo da viga."""
    metade = 0.5 if na_ponta else 1.0
    if s.largura >= 0.15 * viga.b:
        anotar(MESA, np.maximum(-normal, 0.0), 6.25 * viga.tf ** 2 * aco.fy / GAMA_A1 * KN * metade, "kN", "8800, 5.7.2", "Flexão local da mesa")
    # sem o raio da concordância; as duas nervuras ficam fora da alma e não espalham a força nela
    k, ln = viga.tf, s.espessura + 2 * s.perna + (s.nervura.comprimento if s.nervura and not s.nervura.x else 0.0)
    anotar(ALMA, np.abs(normal), 1.10 * (5 * k * metade + ln) * aco.fy * viga.tw / GAMA_A1 * KN, "kN", "8800, 5.7.3", "Escoamento local da alma")
