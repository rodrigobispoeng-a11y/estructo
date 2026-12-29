"""Macro do guarda-corpo sobre vigas e longarinas (AS.5, D-3634 e D-3635): montantes, corrimão, travessas ou balaústres e rodapé. Sem Qt.

As peças acompanham a linha em que se pisa: as bordas dos degraus na escada da macro, a face de cima da viga nas outras. As barras têm a
função «Guarda-corpo» e ficam fora do pórtico; o peso delas chega ao apoio em `analitico.barras_soltas`, e a força no corrimão se verifica em
`aco.escadas`.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import guarda_corpo_na_central as gn
from estructo.modelo import macros_escada_giro as eg
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import ALEM, CORTE, Z, _acima, _chumbar, cota_de_chegada, escadas_retas, falta_no_topo, piso_nas_longarinas
from estructo.modelo.perfis_metalicos import catalogo, perfil

JUNTO = 0.05                             # m entre as pontas de dois apoios seguidos
ATE_O_CANTO = 0.10                       # m, no máximo, da ponta do apoio ao cruzamento do eixo dele com o do seguinte
CHUMBADOR_RENTE = "chumbador_rente"      # nas medidas, só durante o lançamento: ver `_ao_chumbador`
ENTRE_AS_PLACAS = 0.005                  # m, das placas dos dois lados de um canto
MESMA_RETA = math.cos(math.radians(1.0))
BALAUSTRE = (0.025, 6.35)                # m e mm: a barra chata em pé
SOBRE_O_PISO = 0.010                     # m, do piso ao rodapé
EM_VOLTA_DA_PLACA = 5.0                  # mm, do recorte do rodapé à placa do montante e à solda em cima dela
DENTE = 20.0                             # mm: a sobra do rodapé mais estreita que isto, entre dois recortes ou até a ponta, sai com eles
LONGE_DA_PONTA = 0.09                    # m, do fim do aço ao montante, para a placa caber
LONGE_DO_JOELHO = 0.12                   # m, do montante à dobra do apoio
LONGE_DA_DOBRA = 0.06                    # m, do montante à dobra dos tubos: mais perto, o pedaço de tubo até ela não chega a existir
ENTRE_FILAS = 200.0                      # mm, no máximo, entre as filas de parafusos do montante na alma do U
ENTRE_PLACAS = 0.16                      # m, entre dois montantes: as placas não se encontram
LIVRE_DO_CORRIMAO = 0.040                # m, do montante ao corrimão mais baixo (NBR 9050, 6.9)
FORA_DA_MESA = 0.005                     # m, o que o montante pode sobrar para fora da mesa do apoio
ALEM_DO_POSTE = 0.05                     # m, em planta
ALTURA_DO_SEGUNDO = 0.70                 # m, a outra altura do corrimão da escada (NBR 9050, 6.9)
ALTURA_DO_SUPORTE, HASTE_DO_SUPORTE, CHAPA_DO_SUPORTE = 45.0, 25.0, 6.35                 # mm, do L que segura o corrimão mais baixo
ALTURA_DA_DE_BAIXO = 0.05                # m, do rodapé (ou do piso) ao eixo da travessa de baixo dos balaústres


@dataclass
class Apoio:
    """Um trecho reto em que os montantes nascem."""
    id: str
    a: np.ndarray                        # no eixo da peça
    b: np.ndarray
    alto: float                          # m, na vertical, do eixo à face de cima
    piso: float                          # do eixo à linha em que se pisa
    perfil: str = ""                     # vazio: concreto
    largura: float = 0.0
    faltam: tuple[float, float] = (0.0, 0.0)                     # m sem aço em cada ponta do eixo
    lado: int = 0                        # de quem usa: 1 à esquerda, −1 à direita, 0 o do painel
    dentro: int = 0                      # AS.6d: idem, no piso metálico
    sobre: float = 0.0                   # m de piso metálico em cima do apoio
    serve: tuple[tuple[float, float], ...] | None = None         # no piso, os trechos em que cabe montante, em m a partir de `a`
    do_canto: float = 0.0                # idem, m do canto em planta ao montante
    encosta: tuple[bool, bool] = (False, False)                  # no piso, a ponta que vai até o guarda-corpo que passa ali
    chega: float | None = None           # na longarina de cima da escada, a cota do piso em que ela chega
    costas: int = 0                      # as do U, com o montante na alma: 1 à esquerda, −1 à direita
    sem_mesa: tuple[tuple[float, float], ...] = ()               # AS.6j: os trechos em que não cabe montante, em m a partir de `a`: ali a mesa está recortada
    na_ponta: object = None              # AS.11f: na escada de longarina central, `guarda_corpo_na_central.NaPonta`

    @property
    def virado(self) -> Apoio:
        return replace(self, a=self.b, b=self.a, faltam=self.faltam[::-1], lado=-self.lado, dentro=-self.dentro, encosta=self.encosta[::-1],
                       costas=-self.costas, sem_mesa=tuple((self.comprimento - y, self.comprimento - x) for x, y in reversed(self.sem_mesa)))

    @property
    def comprimento(self) -> float:
        """m em planta."""
        return float(np.linalg.norm((self.b - self.a)[:2]))

    @property
    def rumo(self) -> np.ndarray:
        d = (self.b - self.a) * (1.0, 1.0, 0.0)
        return d / np.linalg.norm(d)


# --- os apoios ------------------------------------------------------------------------------------------------------
def e_montante(chave: str) -> bool:
    """Das barras da macro: `M1`, `B2.M3`, e também `CM1`, o montante da linha C. O corrimão é `CM`, `CCM` ou `CCM.2`."""
    return chave.rpartition("M")[2].isdigit()


def e_corrimao(chave: str) -> bool:
    antes, m, depois = chave.rpartition("CM")
    return bool(m) and (not depois or depois[0] == ".")


def ids_dos_apoios(c, conjuntos, edificio=None) -> set[str]:
    """Os escolhidos; uma longarina da escada traz as outras do mesmo lado."""
    ids = set(c.base)
    for x in escadas_retas(edificio, conjuntos):
        lados = {k[:2] for k, i in x.barras.items() if i in ids and k[0] == "L"}
        ids |= {i for k, i in x.barras.items() if k[:2] in lados}
    return ids


def _apoios(c, barras, edificio, conjuntos) -> list[Apoio]:
    ids, saida = ids_dos_apoios(c, conjuntos, edificio), []
    if (central := gn.escada_de(ids, conjuntos)) is not None:
        if edificio is None or ids - set(central.barras.values()):
            raise ConjuntoInvalido("a escada de longarina central leva um guarda-corpo só dela: lance o das outras peças à parte")
        return gn.apoios(central, cj.conferir(cj.GUARDA_CORPO, c.parametros), edificio)
    pisos, lados, faltas, chegam = {}, {}, {}, {}
    for x in escadas_retas(edificio, conjuntos):
        if ids.intersection(x.barras.values()):
            pisos.update(piso_nas_longarinas(x, edificio))
            faltas.update(falta_no_topo(x, edificio))
            chegam.update(cota_de_chegada(x, edificio))
            lados.update({i: -1 if k[1] == "E" else 1 for k, i in x.barras.items()})             # o lado de dentro
    no_patamar = eg.piso_sobre_as_vigas(conjuntos)
    lados.update(eg.lado_do_piso(conjuntos, barras))
    for b in barras:
        if b.id not in ids or b.funcao in bm.FORA_DO_PORTICO or b.perfil not in catalogo():
            continue
        plano = math.dist(b.inicio[:2], b.fim[:2])
        if plano < 0.7 * b.comprimento:
            continue                                         # pilar, montante: o guarda-corpo corre na horizontal ou na escada
        alto = perfil(b.perfil).h / 2000 * b.comprimento / plano + no_patamar.get(b.id, 0.0)
        saida.append(Apoio(b.id, np.array(b.inicio, float), np.array(b.fim, float), alto, pisos.get(b.id, alto), b.perfil, perfil(b.perfil).b / 1000,
                           (0.0, faltas.get(b.id, 0.0)), lados.get(b.id, 0), chega=chegam.get(b.id)))
    if edificio is not None:
        from estructo.geometria.solidos import solidos_da_viga
        for pav in edificio.pavimentos:
            for v in pav.vigas:
                for q in solidos_da_viga(edificio, v, pav.id) if v.id in ids else ():
                    p = np.array(q.contorno, float)
                    if q.ocorrencia == 1 and len(p) == 4:
                        meio = (q.z0 + q.z1) / 2
                        a, b = ((p[i] + p[j]) / 2 for i, j in ((0, 3), (1, 2)))
                        alto = (q.z1 - q.z0) / 2
                        saida.append(Apoio(v.id, np.array([*a, meio]), np.array([*b, meio]), alto, alto, v.perfil or "", float(np.linalg.norm(p[0] - p[3])),
                                           _sem_aco(edificio, v, a, b)))
    if cj.conferir(cj.GUARDA_CORPO, c.parametros)["fixacao"] == cj.NA_ALMA:
        for x in saida:
            x.costas = _costas(edificio, x)
    elif edificio is not None and edificio.ligacoes_metalicas:
        _marcar_recortes(saida, cj.conferir(cj.GUARDA_CORPO, c.parametros), edificio)
    if not saida:
        raise ConjuntoInvalido("escolha as vigas ou as longarinas em que o guarda-corpo se apoia")
    return saida


def _marcar_recortes(apoios: list[Apoio], v: dict, edificio) -> None:
    """Onde a ligação cortou a ponta da viga ou recortou a mesa de cima dela não há aço embaixo do montante (AS.6j, D-4437): os parafusos da placa ficam à
    borda mínima da NBR 8800, 6.3.11, do corte, e o montante soldado inteiro em cima da mesa."""
    from estructo.modelo.embaixo_do_piso import Embaixo
    for x in apoios:
        if not x.perfil or abs(float(x.b[2] - x.a[2])) > 1e-3:
            continue
        topo = float(x.a[2]) + x.alto
        cantos = np.array([x.a[:2], x.b[:2]])
        n = np.array([-x.rumo[1], x.rumo[0]])
        faixas = Embaixo((), (), (), topo, (*cantos.min(axis=0), *cantos.max(axis=0)), edificio.ligacoes_metalicas).faixas(x.a, x.rumo, n, x.largura / 2, 0.0, v["diametro"])
        com_placa = v["fixacao"] == cj.COM_PLACA and perfil(x.perfil).forma in ("I", "U", "Ue")
        alcance = parafusos_da_placa(v, x.perfil)[1] if com_placa else perfil(v["montante"]).b / 2000
        x.sem_mesa = tuple((m0 - alcance, m1 + alcance) for m0, m1 in faixas)


def _costas(edificio, x: Apoio) -> int:
    """De que lado do eixo está a alma do U, onde o montante se parafusa por fora (D-3728)."""
    from estructo.geometria.pecas_de_aco import prismas
    if not x.perfil or perfil(x.perfil).forma not in ("U", "Ue"):
        raise ConjuntoInvalido("o montante só vai na alma de um perfil U: nas outras peças use a placa ou a solda em cima")
    if x.lado:
        raise ConjuntoInvalido("na escada os degraus e as travessas do patamar ocupam as costas do U: use a placa ou a solda em cima")
    if abs(float(x.b[2] - x.a[2])) > 0.01 * float(np.linalg.norm(x.b - x.a)):
        raise ConjuntoInvalido("o montante na alma do U pede uma viga em nível")
    meio, w = (x.a + x.b) / 2, np.array([-x.rumo[1], x.rumo[0], 0.0])
    onde = [t for q in (prismas(edificio, {x.id}, inteiras=True) if edificio is not None else ()) for t in q.trechos(meio, w)]
    if not onde:
        raise ConjuntoInvalido(f"não achei a alma do {x.perfil}: ela tem de estar em pé")
    return 1 if sum(onde[0]) > 0.0 else -1


def _sem_aco(edificio, viga, a, b) -> tuple[float, float]:
    """m do contorno da viga em cada ponta em que o perfil não chega, por causa da ligação no pilar."""
    if not viga.perfil:
        return 0.0, 0.0
    from estructo.geometria.pecas_de_aco import prismas
    d, L = (b - a) / np.linalg.norm(b - a), float(np.linalg.norm(b - a))
    # a menor cota em cada face do prisma: nas pontas oblíquas vale a mesa que acaba primeiro
    s = [sorted(float((q[:2] - a) @ d) for q in f) for x in prismas(edificio, {viga.id}) for f in x.faces[:2]]
    s = [x for x in s if -0.05 < x[0] and x[-1] < L + 0.05]
    return (max(0.0, min(x[-1] for x in s)), max(0.0, L - max(x[0] for x in s))) if s else (0.0, 0.0)


def _linhas(apoios: list[Apoio]) -> list[list[Apoio]]:
    """Os apoios que seguem um ao outro, ponta com ponta."""
    livres, saida = list(apoios), []
    while livres:
        linha = [livres.pop(0)]
        achou = True
        while achou:
            achou = False
            for x in livres:
                for y in (x, x.virado):
                    if np.linalg.norm(y.a - linha[-1].b) <= JUNTO:
                        linha.append(y)
                    elif np.linalg.norm(y.b - linha[0].a) <= JUNTO:
                        linha.insert(0, y)
                    else:
                        continue
                    livres.remove(x)
                    achou = True
                    break
                if achou:
                    break
        saida.append(linha)
    return saida


def _fechar_cantos(grupos: list[list[Apoio]], volta: bool) -> None:
    """Leva as pontas dos apoios de dois panos ao cruzamento das linhas deles: a viga que passa do canto ou para antes dele, e a de concreto, que vai até a
    face da outra, desencontravam os tubos, o rodapé e as placas (AS.11p). A inclinação de cada um não muda. A linha do pano é a do primeiro apoio."""
    n = len(grupos)
    for i in range(n if volta else n - 1):
        um, outro = grupos[i], grupos[(i + 1) % n]
        x, y, d, e = um[-1], outro[0], um[0].rumo, outro[0].rumo
        seno = float(d[0] * e[1] - d[1] * e[0])
        if x.na_ponta is not None or x.serve is not None or abs(seno) < 1e-3:
            continue
        w = y.a - um[0].a
        canto = um[0].a + float(w[0] * e[1] - w[1] * e[0]) / seno * d
        alem, antes = float((canto - x.b)[:2] @ d[:2]), float((canto - y.a)[:2] @ e[:2])         # m a mais no fim de x e a menos no começo de y
        if not 1e-6 < max(abs(alem), abs(antes)) <= ATE_O_CANTO:
            continue
        ao_longo = [(q.b - q.a) / float((q.b - q.a) @ g) for q, g in ((x, d), (y, e))]
        um[-1] = replace(x, b=x.b + alem * ao_longo[0], faltam=(x.faltam[0], max(0.0, x.faltam[1] + alem)))
        y = outro[0]
        outro[0] = replace(y, a=y.a + antes * ao_longo[1], faltam=(max(0.0, y.faltam[0] - antes), y.faltam[1]),
                           sem_mesa=tuple((de - antes, ate - antes) for de, ate in y.sem_mesa))             # o recorte não anda com a ponta


# --- um pano: os apoios da linha que seguem no mesmo rumo em planta ------------------------------------------------------
class _Pano:
    def __init__(self, apoios: list[Apoio], v: dict) -> None:
        self.apoios, self.d = apoios, apoios[0].rumo
        self.w = np.array([-self.d[1], self.d[0], 0.0])
        self.y = 0.0 if apoios[0].na_ponta else v["desvio"]  # m, do eixo do apoio à linha dos montantes, para a esquerda
        lado = apoios[0].lado or apoios[0].dentro or (1 if v["lado"] == "À esquerda" else -1)
        if apoios[0].costas:
            if len({(x.costas, x.largura) for x in apoios}) > 1:
                raise ConjuntoInvalido("as vigas seguidas têm de ter as costas do U na mesma linha")
            lado = -apoios[0].costas
            self.y = apoios[0].costas * (apoios[0].largura / 2 + (v["t_placa"] + perfil(v["montante"]).h / 2) / 1000)
        self.O = apoios[0].a + self.y * self.w
        self.de, self.ate = 0.0, 0.0                         # onde a linha dobra em planta: m a menos no começo e a mais no fim, com o afastamento
        self.do_canto = [0.0, 0.0]                           # m, do canto em planta ao montante, em cada ponta
        self.lado = lado
        s = [0.0]
        for x in apoios:
            s.append(float((x.b - apoios[0].a) @ self.d))
        self.s, self.L = s, s[-1]
        retas = [self._reta(x, x.piso) for x in apoios]
        self.quebras = [0.0]                                 # onde a linha do piso muda de inclinação
        self.retas = [retas[0]]
        for (z0, m0), (z1, m1), junta in zip(retas, retas[1:], s[1:]):
            if abs(m1 - m0) < 1e-6 and abs(z1 - z0) < 1e-6:
                continue
            x = (z0 - z1) / (m1 - m0) if abs(m1 - m0) > 1e-3 else junta
            self.quebras.append(min(max(x, self.quebras[-1] + 1e-3), self.L - 1e-3) if abs(x - junta) < 1.0 else junta)
            self.retas.append((z1, m1))
        self.quebras.append(self.L)
        self.cantos = (False, False)                         # se o pano dobra em cada ponta
        self.comecos: dict[str, str] = {}                    # {corrida: tubo} do canto do começo

    def _reta(self, x: Apoio, acima: float) -> tuple[float, float]:
        """(cota em s = 0, inclinação)."""
        s0, s1 = (float((p - self.apoios[0].a) @ self.d) for p in (x.a, x.b))
        m = float(x.b[2] - x.a[2]) / (s1 - s0)
        return float(x.a[2]) + acima - m * s0, m

    def ponto(self, s: float, y: float, z: float) -> np.ndarray:
        """`z` é a cota; y, para a esquerda."""
        return np.array([*(self.O + s * self.d + y * self.w)[:2], z])

    def trecho(self, s: float) -> tuple[float, float]:
        k = next((k for k, q in enumerate(self.quebras[1:]) if s <= q + 1e-9), len(self.retas) - 1)
        return self.retas[k]

    def piso(self, s: float) -> float:
        z, m = self.trecho(s)
        return z + m * s

    def pedacos(self, s0: float, s1: float) -> list[tuple[float, float, tuple[float, float]]]:
        """[(de, até, reta)] do trecho pedido, partido onde a inclinação muda."""
        cortes = [s0, *(q for q in self.quebras[1:-1] if s0 + 0.02 < q < s1 - 0.02), s1]
        return [(a, b, self.trecho((a + b) / 2)) for a, b in zip(cortes, cortes[1:])]

    def apoio(self, s: float) -> tuple[Apoio, float, float]:
        """(apoio em s, cota da face de cima dele, inclinação)."""
        k = next((k for k, q in enumerate(self.s[1:]) if s <= q + 1e-9), len(self.apoios) - 1)
        x = self.apoios[k]
        z, m = self._reta(x, x.alto)
        return x, z + m * s, m

    def montantes(self, v: dict) -> list[float]:
        if self.apoios[0].serve is not None:
            from estructo.modelo.guarda_corpo_no_piso import montantes
            return montantes(self, v)
        if self.apoios[0].na_ponta is not None:
            return gn.no_pano(self, v)
        faltam = self.apoios[0].faltam[0], self.apoios[-1].faltam[1]
        joelhos = [(q, LONGE_DA_DOBRA) for q, a, b in zip(self.quebras[1:], self.retas, self.retas[1:]) if abs(a[1] - b[1]) > 1e-6]
        joelhos += [(junta, LONGE_DO_JOELHO) for a, b, junta in zip(self.apoios, self.apoios[1:], self.s[1:]) if abs(self._reta(a, 0.0)[1] - self._reta(b, 0.0)[1]) > 1e-6]
        joelhos = [(j - longe, j + longe) for j, longe in joelhos]
        recortes = [(s0 + de, s0 + ate) for x, s0 in zip(self.apoios, self.s) for de, ate in x.sem_mesa]

        def juntas(faixas) -> list:
            """As faixas em que não cabe montante, juntas as que se tocam."""
            saida = []
            for de, ate in sorted(faixas):
                if saida and de < saida[-1][1]:
                    saida[-1][1] = max(saida[-1][1], ate)
                else:
                    saida.append([de, ate])
            return saida
        # a ponta pedida, a menor em que a placa cabe ou, no pano mais curto que as duas, o meio; na viga curta toda recortada, como se não houvesse recorte
        for das_pontas, proibidas in ((p, juntas(faixas)) for faixas in ([*joelhos, *recortes], *([joelhos] if recortes else ())) for p in ([max(v["ponta"], x + LONGE_DA_PONTA if x else 0.0) for x in faltam], [x + LONGE_DA_PONTA for x in faltam], [self.L / 2] * 2)):
            ponta, fim = das_pontas
            ponta, fim = max(ponta, self.de + LONGE_DA_PONTA if self.de > 0 else 0.0), max(fim, LONGE_DA_PONTA - self.ate if self.ate < 0 else 0.0)
            if das_pontas != [self.L / 2] * 2:               # no pano que não tem lugar para as placas dos dois cantos, o do meio fica
                ponta, fim = max(ponta, self.do_canto[0]), max(fim, self.do_canto[1])
            livres = self._livres(ponta, self.L - fim, proibidas)
            if livres:
                break
        else:
            raise ConjuntoInvalido(f"um trecho de {100 * self.L:.0f} cm muda de inclinação e não tem lugar para um montante: tire a peça curta dos apoios")
        vao = self.L - ponta - fim

        # onde o apoio muda de inclinação o montante e a placa não assentam: ele vai para o lado mais próximo
        def assenta(s):
            return min((min(max(s, a), b) for a, b in livres), key=lambda q: abs(q - s))
        if vao < ENTRE_PLACAS:
            return [assenta(self.L / 2)]
        # o vão que conta é o do corrimão, que na escada é inclinado; se afastar do joelho alargar um vão além do pedido, entra mais um montante
        limite = max(v["vao_escada" if self.apoios[0].lado else "vao_poste"], *(self.na_inclinacao(max(0.0, de), min(self.L, ate)) for de, ate in proibidas), 0.0)
        n = cj._partes(vao, limite)  # noqa: SLF001
        while True:
            saida = _separados(sorted({assenta(ponta + vao * k / n) for k in range(n + 1)}))
            if len(saida) == 1:
                return [assenta(self.L / 2)]
            if n >= 1000 or all(self.na_inclinacao(a, b) <= limite + 1e-6 for a, b in zip(saida, saida[1:])):
                return saida
            n += 1

    @staticmethod
    def _livres(de: float, ate: float, proibidas) -> list[tuple[float, float]]:
        """O que sobra de `de` a `ate` fora das faixas proibidas."""
        saida = []
        for a, b in (*proibidas, (math.inf, math.inf)):
            if de > ate + 1e-6:
                break
            if min(a, ate) >= de - 1e-6:
                saida.append((de, max(de, min(a, ate))))
            de = max(de, b)
        return saida

    def na_inclinacao(self, s0: float, s1: float) -> float:
        """m do corrimão de s0 a s1."""
        return sum((min(b, s1) - max(a, s0)) * math.hypot(1.0, m) for a, b, (_z, m) in zip(self.quebras, self.quebras[1:], self.retas) if b > s0 and a < s1)


def _separados(onde: list[float]) -> list[float]:
    """Sem os montantes que ficariam com a placa em cima da do vizinho: sai o de dentro."""
    saida = onde[:1]
    for s in onde[1:]:
        if s - saida[-1] >= ENTRE_PLACAS - 1e-6:
            saida.append(s)
        elif s == onde[-1] and len(saida) > 1:
            saida[-1] = s
    return saida


def _fundo_do_tubo(pedacos, s: float, acima: float, d: float) -> tuple[int, float]:
    """(pedaço, cota de baixo) em s da corrida de tubos de diâmetro `d` com o eixo a `acima` do piso; junto da esquadria pode valer o vizinho."""
    k = next((k for k, (_a, b, _r) in enumerate(pedacos) if s <= b + 1e-9), len(pedacos) - 1)
    cota = [z + m * s + acima - d / 2 * math.hypot(1.0, m) for _a, _b, (z, m) in pedacos]
    qual = k
    for x in (k - 1, k + 1):
        if 0 <= x < len(cota):
            sobe = (pedacos[x][2][1] - pedacos[k][2][1]) * (x - k) > 0           # a inclinação cresce para a frente: vale o mais alto
            if (cota[x] > cota[qual]) if sobe else (cota[x] < cota[qual]):
                qual = x
    return qual, cota[qual]


def _panos(linha: list[Apoio], v: dict) -> list[_Pano]:
    saida, atual = [], [linha[0]]
    for x in linha[1:]:
        if float(x.rumo @ atual[-1].rumo) > MESMA_RETA:
            atual.append(x)
        else:
            saida.append(atual)
            atual = [x]
    saida.append(atual)
    _fechar_cantos(saida, len(saida) > 2 and bool(np.linalg.norm(linha[-1].b - linha[0].a) <= JUNTO))
    return [_Pano(p, v) for p in saida]


# --- a macro --------------------------------------------------------------------------------------------------------
def guarda_corpo(c, v: dict, barras, edificio, conjuntos=()) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    if perfil(v["montante"]).forma not in ("TC", "TR", "U", "Ue", "I", "L"):
        raise ConjuntoInvalido("Montantes: escolha outro perfil")
    if any(perfil(v[k]).forma not in ("TC", "TR") for k in ("corrimao", "travessa")):
        raise ConjuntoInvalido("o corrimão e as travessas são tubos")
    saida = _Barras()
    saida.feito = Feito()
    saida.feito.de_fora = set()
    from estructo.modelo import guarda_corpo_no_piso as np_
    if cj.no_piso(c, conjuntos):                             # AS.6d
        if v["fixacao"] == cj.NA_ALMA:
            raise ConjuntoInvalido("lançado no piso, o montante fica em cima da viga: use a placa ou a solda, ou lance o guarda-corpo nas vigas U")
        linhas, vigas, saida.avisos = np_.linhas(c, v, edificio, conjuntos)
        saida.base = [np_.o_piso(c, conjuntos).id, *vigas]
        v = {**v, "desvio": 0.0}
    else:
        if (central := gn.escada_de(ids_dos_apoios(c, conjuntos, edificio), conjuntos)) is not None and len(gn.guarda_corpos_da(central, conjuntos, c)) > 1:
            raise ConjuntoInvalido("esta escada já tem guarda-corpo: mude o dela em «Na longarina central», para um lado ou os dois")
        linhas = _linhas(_apoios(c, barras, edificio, conjuntos))
        np_.subir_ao_piso(linhas, edificio, conjuntos)
    if any(not x.perfil and medidas_da_placa(v, "")[2] / 1000 + 2 * abs(v["desvio"]) > x.largura + 1e-6 for linha in linhas for x in linha):
        v = {**v, CHUMBADOR_RENTE: True}
    total, das_pontas = 0.0, []
    try:
        for i, linha in enumerate(linhas):
            letra = (chr(65 + i) if i < 26 else f"Z{i}") if len(linhas) > 1 else ""
            panos = _panos(linha, v)
            for a, b in zip(panos, panos[1:]):
                a.ate, b.de = _encontro(a, b, a.y, b.y)
                a.do_canto[1] = b.do_canto[0] = _longe_do_canto(a, b, v)
            volta = len(panos) > 2 and np.linalg.norm(linha[-1].b - linha[0].a) <= JUNTO             # a linha que fecha não tem ponta
            if volta:
                panos[-1].ate, panos[0].de = _encontro(panos[-1], panos[0], panos[-1].y, panos[0].y)
                panos[-1].do_canto[1] = panos[0].do_canto[0] = _longe_do_canto(panos[-1], panos[0], v)
            chegou: dict[str, str] = {}
            for j, pano in enumerate(panos):
                nome = letra + (f"{j + 1}." if len(panos) > 1 else "")
                chegou = _pano(saida, pano, v, nome, panos[j - 1] if j or volta else None, panos[(j + 1) % len(panos)] if j + 1 < len(panos) or volta else None, chegou)
                total += pano.L
                if pano.apoios[0].na_ponta is not None:
                    das_pontas.append((nome, pano))
            for base, tubo in chegou.items() if volta else ():
                if base in panos[0].comecos and math.dist(saida[tubo].fim, saida[panos[0].comecos[base]].inicio) < 0.002:
                    saida.feito.soldar(f"{letra}1.SX{base}", tubo, [panos[0].comecos[base]], {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        gn.nervuras(saida, das_pontas, v)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    from estructo.unidades import formatar_numero
    postes = sum(map(e_montante, saida))
    saida.resumo = f"{formatar_numero(total, 2)} m em planta, {postes} montantes."
    return saida


def _pano(saida: _Barras, q: _Pano, v: dict, nome: str, antes: _Pano | None, depois: _Pano | None, chegou: dict[str, str]) -> dict[str, str]:
    """`antes` e `depois`: os panos vizinhos, quando a linha dobra em planta; ali os tubos vão em esquadria e soldados na obra. `chegou` são as
    pontas do pano de antes ({corrida: tubo}); devolve as deste."""
    f = saida.feito
    q.cantos = (antes is not None, depois is not None)
    postes = q.montantes(v)
    if not postes:
        raise ConjuntoInvalido("um trecho não tem viga em que caiba o montante")
    maior = max((b - a for a, b in zip(postes, postes[1:])), default=0.0)
    if q.apoios[0].serve is not None and maior > v["vao_poste"] + 0.001:
        from estructo.unidades import formatar_numero
        saida.avisos.append(f"sem viga no meio, {formatar_numero(maior, 2)} m entre dois montantes de {nome.rstrip('.') or 'um trecho'}.")
    topo, poste, fino = (perfil(v[k]) for k in ("corrimao", "montante", "travessa"))
    d_topo, meio_poste, d_fino = topo.h / 1000, poste.b / 2000, fino.h / 1000
    meio_poste_h = poste.h / 2000
    eixo_do_topo = v["altura"] - d_topo / 2
    if v["altura"] - d_topo < v["rodape"] / 1000 + 0.10:
        raise ConjuntoInvalido("o guarda-corpo é baixo demais para o rodapé")
    inteiras = (antes is not None or q.apoios[0].encosta[0], depois is not None or q.apoios[-1].encosta[1])
    s0 = q.de if inteiras[0] else postes[0] - meio_poste
    s1 = q.L + q.ate if inteiras[1] else postes[-1] + meio_poste

    def barra(chave, a, b, qual, altura=None):
        saida.por(nome + chave, a, b, v[qual], bm.GUARDA_CORPO, (False, False), altura)
        return nome + chave if nome + chave in saida else ""

    pares: dict[str, list[str]] = {}                          # peça → as que se soldam nela
    chega, feitos = {}, {}

    def esquadria_em_planta(ch, ponta, n, vizinho):
        """No canto, o plano que divide o ângulo entre os dois panos."""
        junto = (q.d + vizinho.d) / np.linalg.norm(q.d + vizinho.d)
        u = (np.array(saida[ch].fim) - np.array(saida[ch].inicio)) / saida[ch].comprimento
        f.cortar(ch, ponta - n * CORTE * u, ponta + n * ALEM * u, n * junto)

    def corrida(chave, de, ate, acima, qual, da_ponta, na_ponta, y=0.0, q=q, cantos=None):
        """Os tubos paralelos ao piso de `de` a `ate`, com esquadria onde a inclinação muda; as pontas param a tantos metros do eixo do montante.
        `cantos`: quais pontas vão até a dobra em planta; sem ele, as que chegam às do pano."""
        pedacos, feitas = q.pedacos(de, ate), []
        for k, (a, b, (z, m)) in enumerate(pedacos):
            A, B = q.ponto(a, y, z + m * a + acima), q.ponto(b, y, z + m * b + acima)
            ch = barra(f"{chave}{'.' + str(k + 1) if len(pedacos) > 1 else ''}", A, B, qual)
            if not ch:
                continue
            u = (B - A) / np.linalg.norm(B - A)
            if feitas:
                pares.setdefault(feitas[-1], []).append(ch)
            for ponta, n, vizinho, recuo in ((A, -1.0, k - 1, da_ponta), (B, 1.0, k + 1, na_ponta)):
                if 0 <= vizinho < len(pedacos):
                    m2 = pedacos[vizinho][2][1]
                    if abs(m2 - m) > 1e-6:
                        outro = (q.d + m2 * Z) / math.hypot(1.0, m2)
                        esquadria = (u + outro) / np.linalg.norm(u + outro)
                        f.cortar(ch, ponta - n * CORTE * u, ponta + n * ALEM * u, n * esquadria)
                elif recuo > 0:
                    f.cortar(ch, ponta - n * recuo * math.hypot(1.0, m) * u, ponta + n * ALEM * u, n * q.d)
            feitos[ch] = (a, b)
            feitas.append(ch)
        base = chave.partition(".")[0]
        no_comeco, no_fim = cantos or (de == s0, ate == s1)
        if feitas and antes is not None and no_comeco:
            esquadria_em_planta(feitas[0], np.array(saida[feitas[0]].inicio), -1.0, antes)
            q.comecos[base] = feitas[0]
            if base in chegou and math.dist(saida[chegou[base]].fim, saida[feitas[0]].inicio) < 0.002:
                f.soldar(f"{nome}SX{base}", chegou[base], [feitas[0]], {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        if feitas and depois is not None and no_fim:
            esquadria_em_planta(feitas[-1], np.array(saida[feitas[-1]].fim), 1.0, depois)
            chega[base] = feitas[-1]
        return feitas

    def tubo_em(chaves, s):
        return next((ch for ch in chaves if s <= feitos[ch][1] + 1e-6), chaves[-1])
    de_cima = corrida("CM", s0, s1, eixo_do_topo, "corrimao", 0.0, 0.0)
    if not de_cima:
        raise ConjuntoInvalido("um trecho é curto demais para o guarda-corpo")
    do_apoio: dict[str, list[str]] = {}
    placas = []                                              # as que o rodapé pode encontrar
    for k, s in enumerate(postes, 1):
        x, z_apoio, m_apoio = q.apoio(s)
        z, m = q.trecho(s)
        alto = z + m * s + eixo_do_topo
        if x.costas:
            pares.setdefault(tubo_em(de_cima, s), []).append(_na_alma(saida, f, q, v, nome, k, s, x, z_apoio, z + m * s + eixo_do_topo, d_topo, barra))
            continue
        if x.na_ponta is not None:
            pares.setdefault(tubo_em(de_cima, s), []).append(gn.montante(saida, f, q, v, nome, k, s, alto, d_topo, barra))
            continue
        if abs(v["desvio"]) + meio_poste_h > x.largura / 2 + FORA_DA_MESA:
            raise ConjuntoInvalido("o montante não assenta no apoio: diminua o afastamento do eixo ou o perfil dele")
        chapa = not x.perfil or v["fixacao"] == cj.COM_PLACA
        t = v["t_placa"] / 1000 if chapa else 0.0
        cos = 1.0 / math.hypot(1.0, m_apoio)
        pe = z_apoio + (t / cos)
        if alto - pe < 0.20:
            raise ConjuntoInvalido("o apoio está alto demais para esta altura de guarda-corpo")
        ch = barra(f"M{k}", q.ponto(s, 0.0, float(z_apoio - x.alto)), q.ponto(s, 0.0, alto), "montante", q.w)
        normal, da_barra = (cos * (Z - m_apoio * q.d)), (Z - m * q.d) / math.hypot(1.0, m)
        f.cortar(ch, q.ponto(s, 0.0, pe), q.ponto(s, 0.0, pe - ALEM - x.alto), -normal)
        fim = alto - d_topo / 2 * math.hypot(1.0, m)
        f.cortar(ch, q.ponto(s, 0.0, fim), q.ponto(s, 0.0, fim + ALEM), da_barra)
        pares.setdefault(tubo_em(de_cima, s), []).append(ch)
        if chapa:
            _placa(f, q, v, nome, k, s, x, pe, normal, cos * (q.d + m_apoio * Z), poste, ch)
            placas.append((s, pe, m_apoio, x))
        else:
            do_apoio.setdefault(x.id, []).append(ch)
    for k, (ident, ms) in enumerate(do_apoio.items(), 1):
        f.de_fora.add(ident)
        f.soldar(f"{nome}SA{k}", ident, ms, {"perna": v["perna"], "lados": ps.CONTORNO}, ps.OBRA)
    if v["corrimao_baixo"] == cj.NA_ESCADA and any(x.lado for x in q.apoios):
        _corrimao_baixo(f, q, v, nome, postes, meio_poste_h, d_topo, corrida, pares, antes, depois)
    embaixo = v["rodape"] / 1000 + (SOBRE_O_PISO if v["rodape"] else 0.0)
    vaos = list(zip(postes, postes[1:]))
    if v["fechar"] == cj.TRAVESSAS_:
        livre = eixo_do_topo - d_topo / 2 - embaixo
        n = max(0, math.ceil((livre - v["livre"]) / (v["livre"] + d_fino) - 1e-6))
        passo = (livre - n * d_fino) / (n + 1)
        alturas = [embaixo + (j + 1) * passo + (j + 0.5) * d_fino for j in range(n)]
    else:
        alturas = [embaixo + ALTURA_DA_DE_BAIXO] if v["fechar"] == cj.BALAUSTRES else []
    de_baixo: dict[int, list[str]] = {}
    for j, h in enumerate(alturas, 1):
        for k, (a, b) in enumerate(vaos, 1):
            tubos = corrida(f"T{j}.{k}", a, b, h, "travessa", meio_poste, meio_poste)
            if tubos:
                pares.setdefault(f"{nome}M{k}", []).append(tubos[0])
                pares.setdefault(f"{nome}M{k + 1}", []).append(tubos[-1])
            de_baixo[k] = tubos
        for k, (a, b, perto) in enumerate(((s0, postes[0], inteiras[0]), (postes[-1], s1, inteiras[1]))):               # até a dobra em planta
            if perto and b - a > 0.03:
                tubos = corrida(f"T{j}.{'PU'[k]}", a, b, h, "travessa", meio_poste if k else 0.0, 0.0 if k else meio_poste)
                if tubos:
                    pares.setdefault(f"{nome}M{len(postes) if k else 1}", []).append(tubos[0 if k else -1])
    if v["fechar"] == cj.BALAUSTRES:
        larg, t = BALAUSTRE
        for k, (a, b) in enumerate(vaos, 1):
            vao = b - a - 2 * meio_poste
            n = max(0, math.ceil((vao - v["livre"]) / (v["livre"] + larg) - 1e-6))
            for j in range(n):
                s = a + meio_poste + (j + 1) * (vao - n * larg) / (n + 1) + (j + 0.5) * larg
                z, m = q.trecho(s)
                folga = math.hypot(1.0, m) / 2
                y0, y1 = (z + m * s + alturas[0] + d_fino * folga, z + m * s + eixo_do_topo - d_topo * folga)
                e = larg / 2
                f.chapa(f"{nome}BL{k}.{j + 1}", q.ponto(s, 0.0, 0.0), q.d, Z,
                        [(1000 * p, 1000 * (y + m * p)) for p, y in ((-e, y0), (e, y0), (e, y1), (-e, y1))], t, v["aco"])
                pares.setdefault(tubo_em(de_cima, s), []).append(f"{nome}BL{k}.{j + 1}")
                if de_baixo.get(k):
                    pares.setdefault(tubo_em(de_baixo[k], s), []).append(f"{nome}BL{k}.{j + 1}")
    if v["rodape"]:
        t = v["t_rodape"]
        y = _lado_do_rodape(q, v) * q.lado * (meio_poste_h + t / 2000)

        def dele(p):
            return p.y + y / q.lado * p.lado

        de = _encontro(antes, q, dele(antes), dele(q))[1] + _no_canto(antes, q, t / 1000)[1] if antes else s0
        ate = q.L + _encontro(q, depois, dele(q), dele(depois))[0] + _no_canto(q, depois, t / 1000)[0] if depois else s1
        pedacos = q.pedacos(de, ate)
        for k, (a, b, (z, m)) in enumerate(pedacos, 1):
            # no patamar o apoio pode passar do piso: a chapa sobe com ele, ou não há chapa onde o próprio apoio faz de rodapé
            passa, h = max(0.0, q.apoio((a + b) / 2)[1] - q.piso((a + b) / 2)), v["rodape"] / 1000
            if passa >= h:
                continue
            baixo = passa + SOBRE_O_PISO
            contorno = [(1000 * x, 1000 * (m * x + o)) for x, o in ((0.0, baixo), (b - a, baixo), (b - a, baixo + h), (0.0, baixo + h))]
            contorno = _acima_dos_apoios(contorno, q, a, z + m * a)
            if not contorno:
                continue
            f.chapa(f"{nome}RD{k}", q.ponto(a, y, z + m * a), q.d, Z, _sem_as_placas(contorno, placas, v, a, z + m * a, 1000 * abs(y) - t / 2), t, v["aco"])
            for i, s in enumerate(postes, 1):
                if a - 1e-6 <= s <= b + 1e-6:
                    pares.setdefault(f"{nome}M{i}", []).append(f"{nome}RD{k}")
    for k, (principal, presas) in enumerate(pares.items(), 1):
        f.soldar(f"{nome}SG{k}", principal, presas, {"perna": 0.0, "lados": ps.CONTORNO})
    return chega


def _alem_da_escada(q: _Pano, de: float, ate: float, alem: float, antes: bool, depois: bool) -> tuple[_Pano, float, float]:
    """A linha do piso com o trecho em nível que o corrimão mais baixo tem onde a escada acaba, e as novas pontas dele. No pé ele desce até o fim da
    longarina; no topo sobe até a altura do piso de cima. `antes` e `depois`: se o pano acaba ali."""
    linha = copy.copy(q)
    quebras, retas = q.quebras[1:-1], list(q.retas)
    inicio, fim = 0.0, q.L
    for livre, x, sinal in ((antes, q.apoios[0], -1.0), (depois, q.apoios[-1], 1.0)):
        if not livre or not x.lado or alem <= 0.0:
            continue
        z, m = retas[0 if sinal < 0 else -1]
        nivel = 0.0 if sinal < 0 else q.L
        if m * sinal > 1e-6 and x.chega is not None:                             # sobe para fora
            nivel = sinal * max(sinal * (de if sinal < 0 else ate), sinal * (x.chega - z) / m)
        em_nivel = [(z + m * nivel, 0.0)] if abs(m) > 1e-6 else []
        if sinal < 0:
            quebras, retas, de = [nivel] * len(em_nivel) + quebras, em_nivel + retas, nivel - alem
            inicio = de
        else:
            quebras, retas, ate = quebras + [nivel] * len(em_nivel), retas + em_nivel, nivel + alem
            fim = ate
    linha.quebras, linha.retas = [inicio, *quebras, fim], retas
    return linha, de, ate


def _corrimao_baixo(f, q: _Pano, v: dict, nome: str, postes, meio_poste: float, d: float, corrida, pares: dict, antes: _Pano | None, depois: _Pano | None) -> None:
    """O corrimão da escada (NBR 9050, 6.9; NBR 9077), do lado de dentro: um tubo igual ao de cima em cada altura, com um suporte em L de chapa em cada
    montante. Passa `ALEM_DO_POSTE` do primeiro e do último; onde a escada acaba segue em nível, e no canto em planta encontra o do outro lado (AS.11p)."""
    y = q.lado * (meio_poste + LIVRE_DO_CORRIMAO + d / 2)
    if v["altura_baixo"] > v["altura"] - d:
        raise ConjuntoInvalido("o corrimão mais baixo ficou no de cima: baixe a altura dele")
    if v["corrimao_70"] and v["altura_baixo"] < ALTURA_DO_SEGUNDO + 2 * d:
        raise ConjuntoInvalido("os dois corrimãos mais baixos se tocam: suba o primeiro ou tire o de 0,70 m")
    de, ate = max(postes[0] - ALEM_DO_POSTE, 0.002), min(postes[-1] + ALEM_DO_POSTE, q.L - 0.002)
    cantos = tuple(p is not None and p.lado == q.lado and any(x.lado for x in p.apoios) for p in (antes, depois))
    if cantos[0]:
        de = _encontro(antes, q, antes.y + y, q.y + y)[1]
    if cantos[1]:
        ate = q.L + _encontro(q, depois, q.y + y, depois.y + y)[0]
    linha, de, ate = _alem_da_escada(q, de, ate, v["alem"], antes is None, depois is None)
    pedacos = linha.pedacos(de, ate)
    borda, eixo, meia, H = 1000 * meio_poste, 1000 * abs(y), HASTE_DO_SUPORTE / 2, ALTURA_DO_SUPORTE
    for tubo, suporte, altura in (("CI", "CS", v["altura_baixo"]), *((("CJ", "CU", ALTURA_DO_SEGUNDO),) if v["corrimao_70"] else ())):
        corrida(tubo, de, ate, altura - d / 2, "corrimao", 0.0, 0.0, y, linha, cantos)
        for k, s in enumerate(postes, 1):
            qual, embaixo = _fundo_do_tubo(pedacos, s, altura - d / 2, d)
            f.chapa(f"{nome}{suporte}{k}", q.ponto(s, 0.0, embaixo), q.lado * q.w, Z,
                    [(borda, -H), (eixo + meia, -H), (eixo + meia, 0.0), (eixo - meia, 0.0), (eixo - meia, HASTE_DO_SUPORTE - H), (borda, HASTE_DO_SUPORTE - H)],
                    CHAPA_DO_SUPORTE, v["aco"])
            pares.setdefault(f"{nome}M{k}", []).append(f"{nome}{suporte}{k}")
            pares.setdefault(f"{nome}{tubo}{'.' + str(qual + 1) if len(pedacos) > 1 else ''}", []).append(f"{nome}{suporte}{k}")


def _acima_dos_apoios(contorno: list, q: _Pano, s0: float, z0: float) -> list:
    """mm, a partir do ponto (s0, z0) da linha do piso: o contorno do rodapé, cortado onde o apoio sobe até ele. Perto do joelho da escada a longarina do
    patamar passa da linha dos degraus (AS.11p). A tira com menos de `DENTE` em cima do apoio sai; vazio quando não sobra nada."""
    from shapely.geometry import Polygon
    chapa = Polygon(contorno)
    esquerda, embaixo, direita, _topo = chapa.bounds
    retas = [q._reta(x, x.alto) for x in q.apoios]  # noqa: SLF001
    lugares = [[a, b] for a, b in zip(q.s, q.s[1:])]
    for k, (um, outro) in enumerate(zip(retas, retas[1:])):
        if outro[1] - um[1] > 1e-3:                          # no joelho que sobe, o de cima começa onde as faces se cruzam, antes ou depois da junta
            junta = min(max((um[0] - outro[0]) / (outro[1] - um[1]), q.s[k + 1] - LONGE_DO_JOELHO), q.s[k + 1] + LONGE_DO_JOELHO)
            lugares[k][1], lugares[k + 1][0] = max(junta, q.s[k + 1]), min(junta, q.s[k + 1])
    lugares[0][0], lugares[-1][1] = -math.inf, math.inf
    cortou = False
    for (z, m), (a, b) in zip(retas, lugares):
        a, b = max(esquerda, 1000 * (a - s0)), min(direita, 1000 * (b - s0))
        if b - a < 1.0:
            continue
        za, zb = (1000 * (z + m * s0 - z0 + SOBRE_O_PISO) + m * p - 0.1 for p in (a, b))
        corte = Polygon([(a, min(embaixo, za, zb) - 10.0), (b, min(embaixo, za, zb) - 10.0), (b, zb), (a, za)])
        if chapa.intersection(corte).area > 1.0:
            chapa, cortou = chapa.difference(corte), True
    if not cortou:
        return contorno
    # o que é mais estreito que `DENTE` some ao encolher e não volta ao crescer
    chapa = chapa.buffer(-DENTE / 2, join_style="mitre", mitre_limit=20.0).buffer(DENTE / 2, join_style="mitre", mitre_limit=20.0)
    chapa = max(getattr(chapa, "geoms", [chapa]), key=lambda g: g.area)
    return [(float(p), float(o)) for p, o in chapa.simplify(0.05).exterior.coords[:-1]]


def _sem_as_placas(contorno: list, placas, v: dict, s0: float, z0: float, perto: float) -> list:
    """mm, a partir do ponto (s0, z0) da linha do piso: o contorno do rodapé com um recorte embaixo em cada placa de montante que sobe até ele (AS.11n).
    `placas`: [(s, cota da face de cima, inclinação, apoio)], de um lado para o outro; `perto`: mm, do meio da placa à face do rodapé."""
    from shapely.geometry import Polygon, box
    chapa = inteira = Polygon(contorno)
    esquerda, _z, direita, _topo = chapa.bounds
    antes = esquerda                                         # onde acaba o último recorte: daí ao seguinte, ou à ponta, não fica um dente estreito
    for s, pe, m, x in placas:
        ao_longo, _borda, larg = medidas_da_placa(v, x.perfil)
        if perto >= larg / 2:
            continue
        cos = 1.0 / math.hypot(1.0, m)
        meio, alto = 1000 * (s - s0), 1000 * (pe - z0)

        def ate(a, b, cima, meio=meio, alto=alto, m=m):
            z = [alto + cima + m * (p - meio) for p in (a, b)]
            baixo = min(chapa.bounds[1], *z) - 10.0
            return Polygon([(a, baixo), (b, baixo), (b, z[1]), (a, z[0])])
        desce = v["t_placa"] * abs(m) * cos                  # a quina de baixo da placa inclinada passa da de cima
        a, b = (meio + lado * (ao_longo * cos + (desce if lado * m > 0 else 0.0)) for lado in (-1, 1))
        if chapa.intersection(ate(a, b, v["perna"] / cos)).area < 1.0:
            continue
        a, b = a - EM_VOLTA_DA_PLACA, b + EM_VOLTA_DA_PLACA
        a, b = antes if a - antes < DENTE else a, direita if direita - b < DENTE else b
        corte, antes = ate(a, b, (v["perna"] + EM_VOLTA_DA_PLACA) / cos), b
        chapa = chapa.difference(corte)
        em_cima = inteira.intersection(box(a, _z, b, inteira.bounds[3])).difference(corte)
        if chapa.geom_type != "Polygon" or em_cima.area < DENTE * (b - a):
            raise ConjuntoInvalido(f"a placa do montante corta o rodapé quase inteiro, com menos de {DENTE:.0f} mm em cima dela: aumente a altura dele ou diminua a espessura da placa")
    if chapa is inteira:
        return contorno
    # sem os pontos repetidos e os do meio de um lado reto, que sobram onde dois recortes se juntam
    return [(float(p), float(q)) for p, q in chapa.simplify(0.05).exterior.coords[:-1]]


def _encontro(a: _Pano, b: _Pano, ya: float, yb: float) -> tuple[float, float]:
    """m, da dobra dos apoios ao encontro das linhas `ya` à esquerda de `a` e `yb` à esquerda de `b`: ao longo de cada uma. Com o mesmo afastamento,
    y·tan(θ/2) a menos em cada lado de uma dobra à esquerda."""
    seno, cos = float(a.d[0] * b.d[1] - a.d[1] * b.d[0]), float(a.d @ b.d)
    if abs(seno) < 1e-6:                                     # a linha que fecha no meio de um lado
        return 0.0, 0.0
    return (ya * cos - yb) / seno, (ya - yb * cos) / seno


def _longe_do_canto(a: _Pano, b: _Pano, v: dict) -> float:
    """m, do canto ao montante, para que a placa de um lado não encontre a do outro nem o rodapé dele: cada uma fica do seu lado da bissetriz (AS.11p).
    Sem placa em cima do apoio, valem só os suportes do corrimão mais baixo. O piso metálico e a longarina central têm a regra deles."""
    if v["fixacao"] == cj.NA_ALMA:
        return 0.0
    cos = float(a.d @ b.d)
    if cos < -0.99:
        return 0.0
    tangente, saida = math.sqrt(max(0.0, 1 - cos) / (1 + cos)), 0.0                              # tan(θ/2)
    for q, x in ((a, a.apoios[-1]), (b, b.apoios[0])):
        if x.serve is None and x.na_ponta is None and (not x.perfil or v["fixacao"] == cj.COM_PLACA):
            ao_longo, _borda, larg = medidas_da_placa(v, x.perfil)
            saida = max(saida, (ao_longo + larg / 2 * tangente) / 1000 + abs(q.y) * tangente + ENTRE_AS_PLACAS / 2)
        if v["corrimao_baixo"] == cj.NA_ESCADA and x.lado and q.lado * float(a.d[0] * b.d[1] - a.d[1] * b.d[0]) > 0.0:
            # do lado de dentro do canto, os suportes do corrimão mais baixo
            y = perfil(v["montante"]).h / 2 + 1000 * LIVRE_DO_CORRIMAO + (perfil(v["corrimao"]).h + HASTE_DO_SUPORTE) / 2
            saida = max(saida, (y * tangente + CHAPA_DO_SUPORTE / 2) / 1000 + abs(q.y) * tangente + ENTRE_AS_PLACAS / 2)
    return saida


def _no_canto(a: _Pano, b: _Pano, t: float) -> tuple[float, float]:
    """m além do encontro dos eixos em que acaba a chapa de espessura `t` que chega, e em que começa a que sai: as duas com a ponta em esquadro, uma
    encosta na outra sem entrar nela (AS.6g). Em 90° a que chega vai até a face de fora da que sai, e a que sai começa na face da que chega."""
    seno, cos = abs(float(a.d[0] * b.d[1] - a.d[1] * b.d[0])), float(a.d @ b.d)
    if seno < 1e-6:
        return 0.0, 0.0
    quina = t / 2 * seno / (1 + cos)                         # t/2 · tan(θ/2), até a quina de fora
    encosta = quina * (1 + 2 * cos)
    return (quina, encosta) if cos >= 0 else (encosta, quina)


def _na_mesa(x: Apoio, v: dict) -> bool:
    return bool(x.perfil) and v["fixacao"] == cj.COM_PLACA and perfil(x.perfil).forma == "I"


def _lado_do_rodape(q: _Pano, v: dict) -> int:
    """1 para o lado de quem usa. Na placa sobre a mesa do I os parafusos ficam desse lado, onde a placa quer levantar, e o rodapé passa para o outro; no
    piso, os grampos dele também estão desse lado."""
    return -1 if any(_na_mesa(x, v) or x.sobre and not x.costas for x in q.apoios) else 1


def _na_alma(saida: _Barras, f, q: _Pano, v: dict, nome: str, k: int, s: float, x: Apoio, z_apoio: float, alto: float, d_topo: float, barra) -> str:
    """O montante por fora da viga U: soldado numa placa em pé, com quatro parafusos nas costas dela (D-3728). Devolve a chave dele."""
    from estructo.aco.fabricacao import PARAFUSOS
    p, poste, t = perfil(x.perfil), perfil(v["montante"]), v["t_placa"]
    if poste.forma != "TR":
        raise ConjuntoInvalido("na alma do U o montante é um tubo quadrado ou retangular, que encosta na placa")
    d, _furo, porca = PARAFUSOS[v["diametro"]]
    borda = max(25.0, _acima(1.75 * d))
    fila = min(ENTRE_FILAS / 2, 5.0 * math.floor((p.h / 2 - 2 * p.tf - 0.6 * porca - 5.0) / 5.0))               # a porca livre da mesa e do raio dela
    if fila < 1.5 * d:
        raise ConjuntoInvalido(f"a alma do {x.perfil} é baixa para duas filas de parafusos")
    meia, coluna = min(fila + borda, p.h / 2), _acima(poste.b / 2 + d + 10.0)
    z = float(z_apoio) - x.alto
    ch = barra(f"M{k}", q.ponto(s, 0.0, z - meia / 1000), q.ponto(s, 0.0, alto), "montante", q.w)
    _z, m = q.trecho(s)
    fim = alto - d_topo / 2 * math.hypot(1.0, m)
    f.cortar(ch, q.ponto(s, 0.0, fim), q.ponto(s, 0.0, fim + ALEM), (Z - m * q.d) / math.hypot(1.0, m))
    fora = x.costas * q.w                                                       # da alma para o montante
    centro = q.ponto(s, 0.0, z) - (poste.h + t) / 2000 * fora
    larg = coluna + borda
    f.chapa(f"{nome}PL{k}", centro, q.d, Z, [(-larg, -meia), (larg, -meia), (larg, meia), (-larg, meia)], t, v["aco"])
    f.soldar(f"{nome}SM{k}", ch, [f"{nome}PL{k}"], {"perna": v["perna"], "lados": ps.DOIS_LADOS})
    f.parafusar(f"{nome}PM{k}", [centro + (i * coluna * q.d + j * fila * Z + t / 2 * fora) / 1000 for i in (-1, 1) for j in (-1, 1)], -fora,
                {"diametro": v["diametro"], "classe": "ASTM A325"})
    return ch


def medidas_da_placa(v: dict, do_apoio: str) -> tuple[float, float, float]:
    """mm: (meio comprimento ao longo do apoio, do furo à borda, largura) da placa do montante no perfil `do_apoio`; vazio é a viga de concreto."""
    from estructo.aco.fabricacao import PARAFUSOS
    poste, d = perfil(v["montante"]), PARAFUSOS[v["diametro"]][0]
    borda = max(25.0, _acima(1.75 * d))
    larg = max(_acima(poste.h), 5.0 * math.floor(perfil(do_apoio).b / 5.0)) if do_apoio else \
        2 * max(_acima(poste.h / 2 + d + 10.0) + borda, _acima(_ao_chumbador(v) + 1.75 * d))
    return _acima(poste.b / 2 + d + 10.0) + borda, borda, larg


def _ao_chumbador(v: dict) -> float:
    """mm, do meio do montante ao chumbador, para o lado: com o rodapé rente ao montante, a chave tem de girar entre os dois (AS.11p).
    `CHUMBADOR_RENTE` em `v`: a viga é estreita para isso, e ele fica no lugar mínimo."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    d, meio = PARAFUSOS[v["diametro"]][0], perfil(v["montante"]).h / 2
    return max(_acima(meio + d + 10.0), math.ceil(meio + v["t_rodape"] + raio_da_chave(d)) if v["rodape"] and not v.get(CHUMBADOR_RENTE) else 0.0)


def parafusos_da_placa(v: dict, do_apoio: str) -> tuple[float, float]:
    """m: (do eixo do apoio aos dois parafusos, para o lado de quem usa ou, no U sem piso em cima, para o outro; do montante a cada um)."""
    p, (ao_longo, borda, _larg) = perfil(do_apoio), medidas_da_placa(v, do_apoio)
    return p.b / 4000 if p.forma == "I" else _longe_do_rodape(v, p) / 1000, (ao_longo - borda) / 1000         # no I, ao lado da alma


def _longe_do_rodape(v: dict, p) -> float:
    """mm: na mesa do U, quanto o parafuso sai do meio dela para o lado que não tem o rodapé, para a chave girar (D-4431). Zero onde a borda não deixa."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    d = PARAFUSOS[v["diametro"]][0]
    falta = math.ceil(raio_da_chave(d) - perfil(v["montante"]).h / 2 - 1e-6) if v["rodape"] else 0
    do_meio, meia_placa = falta + 1000 * abs(v["desvio"]), 5.0 * math.floor(p.b / 5.0) / 2
    cabe = min(p.b / 2 - do_meio, meia_placa - falta) >= borda_minima(d) and do_meio + d <= p.b / 2 - p.tw
    return float(falta) if falta > 0 and cabe else 0.0


def _placa(f, q: _Pano, v: dict, nome: str, k: int, s: float, x: Apoio, pe: float, normal, rumo, poste, ch: str) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    t, d = v["t_placa"], PARAFUSOS[v["diametro"]][0]
    centro = q.ponto(s, 0.0, pe) - t / 2000 * normal
    ao_longo, borda, larg = medidas_da_placa(v, x.perfil)
    if x.perfil:
        p = perfil(x.perfil)
        if p.forma not in ("I", "U", "Ue"):
            raise ConjuntoInvalido("no tubo o montante vai soldado: não há como apertar o parafuso por dentro")
        fora = 1000 * parafusos_da_placa(v, x.perfil)[0] * -_lado_do_rodape(q, v)
        if (p.b / 2 - abs(fora) if p.forma == "I" else p.b / 2 - p.tw) < d:
            raise ConjuntoInvalido(f"a mesa do {x.perfil} é estreita para o parafuso")
        no_perfil = abs(1000 * v["desvio"] + q.lado * fora)                      # do meio da mesa
        if no_perfil + d > p.b / 2 or p.forma == "I" and no_perfil - p.tw / 2 < d or p.forma != "I" and no_perfil + d > p.b / 2 - p.tw:
            raise ConjuntoInvalido("com esse afastamento do eixo o parafuso não cabe na mesa do apoio")
        furos = [(i * (ao_longo - borda), q.lado * fora) for i in (-1, 1)]
    else:
        if larg / 1000 + 2 * abs(v["desvio"]) > x.largura + 1e-6:
            raise ConjuntoInvalido("a viga de concreto é estreita para a placa do montante")
        furos = [(i * (ao_longo - borda), j * _ao_chumbador(v)) for i in (-1, 1) for j in (-1, 1)]
    f.chapa(f"{nome}PL{k}", centro, rumo, q.w, [(-ao_longo, -larg / 2), (ao_longo, -larg / 2), (ao_longo, larg / 2), (-ao_longo, larg / 2)], t, v["aco"])
    f.soldar(f"{nome}SM{k}", ch, [f"{nome}PL{k}"], {"perna": v["perna"], "lados": ps.CONTORNO})
    lugares = [centro + (i * rumo + j * q.w + t / 2 * normal) / 1000 for i, j in furos]
    if x.perfil:
        f.parafusar(f"{nome}PM{k}", lugares, -normal, {"diametro": v["diametro"], "classe": "ASTM A325"})
    else:
        _chumbar(f, f"{nome}PM{k}", lugares, -normal, {"chumbador": v["diametro"]})
