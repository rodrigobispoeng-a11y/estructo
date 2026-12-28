"""AS.6d (D-3743 a D-3745): o guarda-corpo com o piso metálico. Sem Qt.

Lançado no piso, ele segue as bordas livres e as aberturas pelos eixos das vigas e do requadro que estão embaixo; lançado nas vigas, só sobe para
a face de cima do piso que passa por elas. O montante nasce sempre no aço ou no concreto, nunca na grade: o piso se recorta em volta dele.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido
from estructo.modelo.embaixo_do_piso import do_piso as embaixo_do_piso
from estructo.modelo.embaixo_do_piso import sem_as

PERTO = 0.05                     # m do piso, em planta, para o montante contar como dele
POR_FORA_DO_U = 0.25             # m, idem, do montante parafusado nas costas do U
CURTA = 0.30                     # m: a borda livre mais curta que isto não ganha guarda-corpo
JUNTO_DO_CANTO = 0.13            # m, do canto ao primeiro montante: a placa dele não encosta na do outro lado
ENTRE_AS_PLACAS = 5.0            # mm, no canto, entre a placa de um lado e a do outro
JUNTO_DA_PONTA = 0.09            # m, da ponta do aço ao montante, para a placa caber
JUNTOS = 0.25                    # m: dois montantes mais próximos que isto viram um
DA_LAJE = 0.30                   # m, do eixo da viga à borda da laje vizinha
DA_ESCADA = 0.60                 # m, da ponta da longarina à borda em que a escada chega
MESMO_LUGAR = 0.05               # m entre os eixos de dois guarda-corpos que seriam o mesmo
ENCOSTO = 0.035                  # m, do eixo do guarda-corpo que passa à ponta dos tubos do que chega nele: o tubo e o montante dele
NIVEL_VIZINHO = 0.05             # m entre as faces de cima de dois pisos por que se passa andando


# --- que piso está embaixo ----------------------------------------------------------------------------------------------------------
def o_piso(c, conjuntos):
    """O piso em que o guarda-corpo `c` foi lançado, ou None."""
    ids = set(c.base)
    return next((x for x in conjuntos if x.tipo == cj.PISO and x.id in ids), None)


def _retangulo(x):
    from shapely.geometry import Polygon
    return Polygon([p[:2] for p in x.pontos[:4]])


def _cotas(edificio, conjuntos) -> list[tuple[object, float, float]]:
    """[(piso, face de baixo, face de cima)] pelas peças que já estão no edifício."""
    from estructo.cargas.pisos_metalicos import E_PECA
    chapas, saida = {}, []
    for x in conjuntos:
        if x.tipo == cj.PISO:
            chapas = chapas or {q.id: q for q in edificio.chapas_metalicas}
            peca = next((chapas[i] for k, i in x.criadas.items() if i in chapas and E_PECA.fullmatch(k)), None)
            if peca is not None:
                meia = peca.espessura / 2000.0
                saida.append((x, peca.origem[2] - meia, peca.origem[2] + meia))
    return saida


def subir_ao_piso(linhas, edificio, conjuntos) -> None:
    """Leva a linha em que se pisa à face de cima do piso que passa pelas vigas. Os apoios em nível seguidos sobem juntos: o corrimão não faz degrau."""
    from shapely.geometry import LineString

    from estructo.modelo.macros_piso import NIVEL
    pisos = [(_retangulo(x).buffer(0.02), z0, z1) for x, z0, z1 in _cotas(edificio, conjuntos)] if edificio is not None else []
    if not pisos:
        return

    def topo(x) -> float | None:
        return float(x.a[2]) + x.alto if abs(float(x.a[2] - x.b[2])) < 1e-3 else None
    for linha in linhas:
        k = 0
        while k < len(linha):
            z = topo(linha[k])
            grupo = [linha[k]]
            while z is not None and k + len(grupo) < len(linha) and (t := topo(linha[k + len(grupo)])) is not None and abs(t - z) < 1e-3:
                grupo.append(linha[k + len(grupo)])
            sobe = max((z1 - z for x in grupo for q, z0, z1 in pisos if abs(z0 - z) <= NIVEL and LineString([x.a[:2], x.b[:2]]).intersection(q).length > 0.05),
                       default=0.0) if z is not None else 0.0
            for x in grupo if sobe else ():
                x.piso, x.sobre = x.alto + sobe, sobe
            k += len(grupo)


# --- as bordas ------------------------------------------------------------------------------------------------------------------------
def linhas(c, v: dict, edificio, conjuntos) -> tuple[list[list], list[str], list[str]]:
    """(as linhas de `macros_guarda_corpo.Apoio`, os ids das vigas e barras em que os montantes nascem, os avisos)."""
    from estructo.modelo import macros_piso as mp
    macro = o_piso(c, conjuntos)
    if macro is None or edificio is None:
        raise ConjuntoInvalido("o piso deste guarda-corpo não está mais no edifício")
    for x in conjuntos:                                      # um para as bordas e outro para as aberturas, sim; dois no mesmo lugar, não
        if x.tipo == cj.GUARDA_CORPO and x.id != c.id and o_piso(x, conjuntos) is macro:
            dele = cj.conferir(cj.GUARDA_CORPO, x.parametros)["onde"]
            if dele == v["onde"] or cj.BORDAS_E_ABERTURAS in (dele, v["onde"]):
                raise ConjuntoInvalido(f"{x.nome} já guarda este piso")
    do_piso = cj.conferir(cj.PISO, macro.parametros)
    s = mp.resolver(macro, do_piso, edificio)
    vigas = _vigas(s, macro, edificio)
    embaixo = embaixo_do_piso(s, edificio, set(c.criadas.values()))
    fora, tubos = _onde_se_passa(s, macro, edificio, conjuntos), _ja_guardado(c, s, edificio, conjuntos)
    aneis = []
    if v["onde"] != cj.SO_ABERTURAS:
        aneis.append(("a borda", [(0.0, 0.0), (s.S, 0.0), (s.S, s.T), (0.0, s.T)], 1))
    if v["onde"] != cj.SO_BORDAS:
        for k, q in enumerate(s.aberturas, 1):
            x0, y0, x1, y1 = q.bounds                        # AS.6e: na poligonal e na circular, em cima do requadro, em volta dela
            aneis.append((f"a abertura {k}", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], -1))
    saida, avisos = [], []
    for nome, cantos, dentro in aneis:
        feitas, sem = _anel(s, v, cantos, dentro, vigas, fora, tubos, embaixo)
        tubos += [(s.local(x.a), s.local(x.b)) for linha in feitas for x in linha]      # a borda e as aberturas podem dividir a viga
        saida += feitas
        if sem:
            avisos.append(f"{nome} tem {_metros(sem)} sem viga ou sem lugar para o montante: ali o guarda-corpo não foi criado" +
                          (". No piso, ponha o requadro em «Sempre»." if dentro < 0 and do_piso["requadro"] != cj.SEMPRE else "."))
    if not saida:
        raise ConjuntoInvalido(avisos[0].rstrip(".") if avisos else "o piso não tem borda livre nem abertura para guardar")
    ids = {x.id for linha in saida for x in linha if x.id}
    return saida, sorted(ids), avisos


def _metros(x: float) -> str:
    from estructo.unidades import formatar_numero
    return f"{formatar_numero(x, 2)} m"


def _vigas(s, macro, edificio) -> list[tuple]:
    """[(id, perfil, (s, t) das pontas, meia mesa, trecho que serve ao longo dela)] do que está na cota do piso."""
    from estructo.modelo import macros_piso as mp
    from estructo.modelo import requadro_piso as rp
    from estructo.modelo.macros_guarda_corpo import _sem_aco
    das_vigas = {x.id: x for p in edificio.pavimentos for x in p.vigas}
    minhas = [replace(rp.viga(s, b), id=macro.barras[b.chave]) for b in s.requadro if b.chave in macro.barras]
    todas = [x for x in (*s.todas, *minhas) if abs(x.topo - float(s.O[2])) <= mp.NIVEL]
    saida = []
    for x in todas:
        a, b = s.local(x.a), s.local(x.b)
        L = math.dist(a, b)
        falta = _sem_aco(edificio, das_vigas[x.id], np.array(x.a), np.array(x.b)) if x.id in das_vigas else (0.0, 0.0)
        if x.requadro:                                       # a mesa das pontas vai recortada
            falta = tuple(max((m for y in todas if (m := _mesa_em(s, y, p, x))), default=0.0) + rp.DA_LIGACAO for p in (a, b))
        if L - sum(falta) > 2 * JUNTO_DA_PONTA:
            saida.append((x.id, x.perfil, a, b, x.meia, (falta[0] + JUNTO_DA_PONTA, L - falta[1] - JUNTO_DA_PONTA)))
    return saida


def _mesa_em(s, y, p, x) -> float:
    """Meia mesa da viga `y` se a ponta `p` de `x` chega nela, de través."""
    from shapely.geometry import LineString, Point
    a, b = s.local(y.a), s.local(y.b)
    m, n = np.subtract(b, a), np.subtract(s.local(x.b), s.local(x.a))
    paralela = abs(m[0] * n[1] - m[1] * n[0]) < 0.1 * np.linalg.norm(m) * np.linalg.norm(n)
    return y.meia if y is not x and not paralela and LineString([a, b]).distance(Point(p)) < 0.02 else 0.0


def _onde_se_passa(s, macro, edificio, conjuntos):
    """O que interrompe o guarda-corpo, em (s, t): o piso ou a laje vizinha no mesmo nível, a chegada da escada e o pilar que segue para cima."""
    from shapely.geometry import MultiPoint, Polygon, box
    from shapely.ops import unary_union

    from estructo.geometria.solidos import solidos_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.macros_escada import escadas_retas
    z = float(s.O[2]) + s.t
    formas = [Polygon([s.local(p) for p in x.pontos[:4]]).buffer(0.03, join_style=2) for x, _z0, z1 in _cotas(edificio, conjuntos)
              if x.id != macro.id and abs(z1 - z) <= NIVEL_VIZINHO]
    por_id = {p.id: p for p in edificio.pavimentos}
    for inst in edificio.instancias():
        if abs(inst.cota - z) <= 0.20:
            for laje in por_id[inst.pavimento_id].lajes:
                q = pt.ler(laje, inst.pavimento_id, inst.indice).contorno
                if len(q) > 2:
                    formas.append(Polygon([s.local(p) for p in q]).buffer(DA_LAJE, join_style=2))
    for p in edificio.pilares:
        formas += [Polygon([s.local(x) for x in q.contorno]).buffer(0.02, join_style=2) for q in solidos_do_pilar(edificio, p)
                   if len(q.contorno) > 2 and q.z0 < z + 0.10 and q.z1 > z + 0.10]
    barras = {b.id: b for b in edificio.barras_metalicas}
    for x in escadas_retas(edificio, conjuntos):             # a em L ou em U entra lance a lance
        lados = [[p for k, i in x.barras.items() if k[:2] == lado and i in barras for p in (barras[i].inicio, barras[i].fim)] for lado in ("LE", "LD")]
        for qual in (max, min):                              # a escada que chega neste piso e a que sai dele
            pontas = [qual(ps, key=lambda p: p[2]) for ps in lados if ps]
            if len(pontas) == 2 and all(-0.60 <= p[2] - z <= 0.30 for p in pontas):
                a, b = (s.local(p) for p in pontas)
                formas.append(MultiPoint([a, b]).buffer(DA_ESCADA, cap_style=3).intersection(_entre(a, b)))
    # a barra em pé que passa pelo piso, menos o montante dos guarda-corpos
    for b in barras.values():
        if b.funcao not in bm.FORA_DO_PORTICO and math.dist(b.inicio[:2], b.fim[:2]) < 0.02 and min(b.inicio[2], b.fim[2]) < z + 0.10 < max(b.inicio[2], b.fim[2]):
            x, y = s.local(b.inicio)
            formas.append(box(x - 0.10, y - 0.10, x + 0.10, y + 0.10))
    return unary_union(formas)


def _ja_guardado(c, s, edificio, conjuntos) -> list[tuple]:
    """[(ponta, ponta)] em (s, t) dos corrimãos de outros guarda-corpos no nível deste piso: os lançados nas vigas e, dos lançados em pisos, os que vieram
    antes. A ordem é a do edifício, para refazer um não mudar o outro."""
    from estructo.modelo.macros_guarda_corpo import e_corrimao
    barras, z = {b.id: b for b in edificio.barras_metalicas}, float(s.O[2]) + s.t
    k = next((k for k, x in enumerate(conjuntos) if x.id == c.id), len(conjuntos))
    outros = [x for j, x in enumerate(conjuntos) if x.tipo == cj.GUARDA_CORPO and x.id != c.id and (j < k or not cj.no_piso(x, conjuntos))]
    tubos = [barras[i] for x in outros for k, i in x.barras.items() if i in barras and e_corrimao(k)]
    return [(s.local(b.inicio), s.local(b.fim)) for b in tubos if abs(b.inicio[2] - b.fim[2]) < 0.01 and 0.30 < b.inicio[2] - z < 3.0]


def _entre(a, b):
    """A faixa entre as duas longarinas, para os dois lados da chegada."""
    from shapely.geometry import LineString
    d = np.subtract(b, a) / math.dist(a, b)
    n = np.array([-d[1], d[0]])
    return LineString([np.add(a, b) / 2 - 2 * DA_ESCADA * n, np.add(a, b) / 2 + 2 * DA_ESCADA * n]).buffer(math.dist(a, b) / 2, cap_style=2)


def _anel(s, v: dict, cantos, dentro: int, vigas, fora, tubos, embaixo) -> tuple[list[list], float]:
    """As linhas de um contorno, no sentido anti-horário, e quantos metros dele ficaram sem viga embaixo."""
    lados, sem = [], 0.0
    n = len(cantos)
    for p, q in zip(cantos, (*cantos[1:], cantos[0])):
        lado = _Lado(np.array(p, float), np.array(q, float), dentro, vigas)
        lado.desviar(s, v, embaixo)
        lados.append(lado)
    for k, lado in enumerate(lados):                         # cada lado vai do eixo do anterior ao do seguinte
        lado.ate(lados[k - 1], lados[(k + 1) % n])
    trechos = []                                             # [(lado, de, até)], na ordem do contorno
    for lado in lados:
        livres, curtos = lado.livres(fora, tubos)
        sem += curtos
        if lado.eixo is None:
            sem += sum(b - a for a, b in livres)
            continue
        com = [x for a, b in livres for x in lado.com_viga(a, b, v)]
        sem += sum(b - a for a, b in livres) - sum(b - a for a, b in com)
        trechos.append([(lado, a, b) for a, b in com])
    lados = [x for x in lados if x.eixo is not None]
    grupos: list[list] = []
    for k, lista in enumerate(trechos):
        for lado, a, b in lista:
            seguido = grupos and grupos[-1][-1][0] is lados[k - 1] and _toca(grupos[-1][-1], (lado, a, b))
            if seguido:
                grupos[-1].append((lado, a, b))
            else:
                grupos.append([(lado, a, b)])
    if len(grupos) > 1 and _toca(grupos[-1][-1], grupos[0][0]) and grupos[-1][-1][0] is not grupos[0][0][0]:        # a linha que passa pelo canto do começo
        grupos[0] = grupos.pop() + grupos[0]
    saida = []
    for g in grupos:
        linha = [x for lado, a, b in g for x in lado.apoios(a, b, s)]
        if len(g) == 1 and not any((*linha[0].encosta, *linha[-1].encosta)) and _um_so(linha, v):
            sem += g[0][2] - g[0][1]                         # um montante sozinho não guarda nada
        else:
            saida.append(linha)
    return saida, sem if sem > 0.01 else 0.0


def _um_so(linha, v: dict) -> bool:
    from estructo.modelo.macros_guarda_corpo import _Pano
    return len(montantes(_Pano(linha, v), v)) < 2


def _toca(a, b) -> bool:
    return math.dist(a[0].ponto(a[2]), b[0].ponto(b[1])) < 1e-3


class _Lado:
    """Um lado do contorno: a reta dos eixos das vigas que correm rente a ele."""

    def __init__(self, p, q, dentro: int, vigas) -> None:
        self.p, self.q, self.dentro = p, q, dentro
        self.L = float(np.linalg.norm(q - p))
        self.d = (q - p) / self.L
        self.n = np.array([-self.d[1], self.d[0]]) * dentro            # para o lado de quem usa
        rentes = []
        for ident, perfil, a, b, meia, serve in vigas:
            (x0, y0), (x1, y1) = ((float((np.array(m) - p) @ self.d), float((np.array(m) - p) @ self.n)) for m in (a, b))
            comp = math.dist(a, b)
            if abs(y1 - y0) > 0.02 * comp or not -meia - 0.02 <= y0 <= meia + 0.02 or min(max(x0, x1), self.L) - max(min(x0, x1), 0.0) < 0.05:
                continue
            u0, u1 = sorted(x0 + (x1 - x0) * m / comp for m in serve)
            rentes.append((min(x0, x1), max(x0, x1), (y0 + y1) / 2, meia, ident, perfil, ((u0, u1),)))
        self.eixo, self.vigas = None, []
        if rentes:
            # duas vigas paralelas rentes: vale a que cobre mais; as que seguem na mesma reta entram junto
            eixo = max(rentes, key=lambda x: (round(min(x[1], self.L) - max(x[0], 0.0), 3), -abs(x[2])))[2]
            self.eixo = eixo
            self.vigas = sorted((x for x in rentes if abs(x[2] - eixo) < 0.01), key=lambda x: (x[0], x[4]))
        self.de, self.fim = 0.0, self.L
        self.encostos: list[float] = []                       # as pontas que param no guarda-corpo que passa ali

    def desviar(self, s, v: dict, embaixo) -> None:
        """Tira das vigas os trechos em que um parafuso da placa do montante cairia na ligação de uma barra que chega por baixo (D-3669), e guarda a
        distância do canto em que as placas dos dois lados não se encontram."""
        from estructo.modelo.macros_guarda_corpo import medidas_da_placa, parafusos_da_placa
        livres, self.do_canto = [], JUNTO_DO_CANTO
        for v0, v1, y, meia, ident, nome, ((u0, u1),) in self.vigas:
            trechos = ((u0, u1),)
            if v["fixacao"] == cj.COM_PLACA or not nome:
                ao_longo, _borda, larg = medidas_da_placa(v, nome)
                self.do_canto = max(self.do_canto, (ao_longo + min(larg / 2, 1000 * meia) + ENTRE_AS_PLACAS) / 1000.0)
            if nome and v["fixacao"] == cj.COM_PLACA:
                fora, passo = parafusos_da_placa(v, nome)
                d, n = (x[0] * s.d + x[1] * s.w for x in (self.d, self.n))
                faixas = embaixo.faixas(s.ponto(*self.ponto(0.0)), d, n, meia, fora, v["diametro"])
                faixas = sorted((m0 + k * passo, m1 + k * passo) for m0, m1 in faixas for k in (-1, 1))
                for m0, m1 in faixas:
                    trechos = tuple(x for a, b in trechos for x in sem_as(a, b, [(m0, m1)]))
            livres.append((v0, v1, y, meia, ident, nome, trechos))
        self.vigas = livres

    def ponto(self, x: float) -> np.ndarray:
        return self.p + x * self.d + (self.eixo or 0.0) * self.n

    def ate(self, antes: _Lado, depois: _Lado) -> None:
        """No canto, a reta dos eixos do vizinho. O vizinho é perpendicular: o afastamento dele do contorno corre ao longo deste."""
        if antes.eixo is not None:
            self.de = float((antes.p + antes.eixo * antes.n - self.p) @ self.d)
        if depois.eixo is not None:
            self.fim = float((depois.p + depois.eixo * depois.n - self.p) @ self.d)

    def livres(self, fora, tubos) -> tuple[list[tuple[float, float]], float]:
        """Os trechos por guardar, e quantos metros ficaram em pedaços curtos demais."""
        from shapely.geometry import LineString, Point
        from shapely.ops import unary_union
        eixo, faixas = LineString([self.ponto(self.de), self.ponto(self.fim)]), []
        for a, b in tubos:                                   # o que corre junto toma o lugar; no que passa de través, este encosta
            L = math.dist(a, b)
            if L > 0.01:
                junto = abs(float(np.subtract(b, a) @ self.d)) > 0.95 * L
                faixas.append(LineString([a, b]).buffer(MESMO_LUGAR if junto else ENCOSTO, cap_style=2))
        saida, curtos, tomado = [], 0.0, unary_union(faixas)
        corte = eixo.difference(fora).difference(tomado)
        for g in getattr(corte, "geoms", [corte]):
            if g.geom_type != "LineString" or g.length < 1e-6:
                continue
            x0, x1 = sorted(float((np.array(m) - self.p) @ self.d) for m in (g.coords[0], g.coords[-1]))
            if g.length < CURTA:
                curtos += g.length if g.length > 2 * MESMO_LUGAR else 0.0
                continue
            saida.append((x0, x1))
            self.encostos += [x for x in (x0, x1) if not tomado.is_empty and tomado.distance(Point(self.ponto(x))) < 1e-4]
        return sorted(saida), curtos

    def com_viga(self, de: float, ate: float, v: dict) -> list[tuple[float, float]]:
        """O trecho, partido onde a distância entre dois lugares de montante passaria de `vao_poste` por falta de viga."""
        m, vao = max(v["ponta"], self.do_canto), v["vao_poste"]
        zonas = [(max(u0, de + m), min(u1, ate - m), max(v0, de), min(v1, ate)) for v0, v1, _y, _m, _i, _p, livres in self.vigas for u0, u1 in livres]
        zonas = sorted(z for z in zonas if z[1] >= z[0])
        saida: list[list[float]] = []
        serve = de                                           # até onde já coube montante
        for u0, u1, v0, v1 in zonas:
            if saida and u0 - serve <= vao:
                saida[-1][1] = max(saida[-1][1], v1)
            else:
                saida.append([de if not saida and u0 - de <= vao else v0, v1])
            serve = max(serve, u1)
        if saida and ate - serve <= vao:
            saida[-1][1] = ate
        # partido, o trecho tem pontas novas: o que ficou sem lugar para nenhum montante sai
        return [(a, b) for a, b in saida if any(min(u1, b - m) >= max(u0, a + m) for u0, u1, _a, _b in zonas)]

    def apoios(self, de: float, ate: float, s) -> list:
        """Os apoios seguidos do trecho, com os vãos sem viga entre eles."""
        from estructo.modelo.macros_guarda_corpo import Apoio
        from estructo.modelo.perfis_metalicos import perfil
        saida, x = [], de

        def por(a, b, ident="", nome="", larg=0.0, u=()):
            alto = perfil(nome).h / 2000 if nome else 0.10
            m, n = (s.ponto(*self.ponto(k), -alto) for k in (a, b))
            saida.append(Apoio(ident, m, n, alto, alto + s.t, nome, larg, dentro=self.dentro, sobre=s.t, serve=u, do_canto=self.do_canto))
        for v0, v1, _y, meia, ident, nome, livres in self.vigas:
            a, b = max(v0, x), min(v1, ate)
            if b - a < 0.02:
                continue
            if a - x > 1e-4:
                por(x, a)
            por(a, b, ident, nome, 2 * meia, tuple((u0 - a, u1 - a) for u0, u1 in livres))
            x = b
        if ate - x > 1e-4:
            por(x, ate)
        for k, ponta in ((0, de), (-1, ate)):
            if any(abs(ponta - m) < 1e-6 for m in self.encostos):
                saida[k].encosta = (k == 0 or saida[k].encosta[0], k == -1 or saida[k].encosta[1])
        return saida


# --- os montantes ----------------------------------------------------------------------------------------------------------------------
def montantes(q, v: dict) -> list[float]:
    """Onde eles entram no pano `q`: só em cima das vigas, a `vao_poste` ou menos sempre que houver viga para isso."""
    ponta = [max(v["ponta"], x.do_canto if canto else 0.0) for canto, x in zip(q.cantos, (q.apoios[0], q.apoios[-1]))]
    zonas: list[list[float]] = []
    for x, s0 in zip(q.apoios, q.s):
        for u0, u1 in x.serve if x.id else ():
            a, b = max(s0 + u0, ponta[0]), min(s0 + u1, q.L - ponta[1])
            if b >= a - 1e-9:
                zonas.append([a, max(a, b)])
    if not zonas:
        return []
    zonas.sort()
    de, ate = zonas[0][0], max(z[1] for z in zonas)
    if ate - de < JUNTOS:
        return [(de + ate) / 2] if any(a <= (de + ate) / 2 <= b for a, b in zonas) else [de]
    melhor: tuple[float, list[float]] | None = None
    n = cj._partes(ate - de, v["vao_poste"])  # noqa: SLF001
    for k in range(n, n + 40):
        lugares: list[float] = []
        for i in range(k + 1):
            s = de + (ate - de) * i / k
            s = min((min(max(s, a), b) for a, b in zonas), key=lambda m: abs(m - s))
            if not lugares or s - lugares[-1] >= JUNTOS:
                lugares.append(s)
        if ate - lugares[-1] > 1e-6:                         # o da ponta fica; sai o que estava junto dele
            lugares[-1] = ate
        maior = max(b - a for a, b in zip(lugares, lugares[1:])) if len(lugares) > 1 else 0.0
        if melhor is None or maior < melhor[0] - 1e-6:
            melhor = (maior, lugares)
        if maior <= v["vao_poste"] + 1e-6:
            break
    return melhor[1]


# --- os dois juntos --------------------------------------------------------------------------------------------------------------------
def encosta(gc, barras: dict, piso, z0: float) -> bool:
    """Se algum montante do guarda-corpo `gc` nasce no piso, cuja face de baixo está em `z0`."""
    from shapely.geometry import Point

    from estructo.modelo.macros_guarda_corpo import e_montante
    onde = _retangulo(piso).buffer(POR_FORA_DO_U if gc.parametros.get("fixacao") == cj.NA_ALMA else PERTO)
    return any(b.inicio[2] - 0.01 <= z0 <= b.fim[2] and onde.contains(Point(b.inicio[:2])) for k, i in gc.barras.items() if e_montante(k) and (b := barras.get(i)))


def pecas_do_edificio(edificio) -> set[str]:
    """Os ids das barras e das chapas dos guarda-corpos."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO for i in (*c.barras.values(), *c.criadas.values())}


def montantes_do_edificio(edificio) -> set[str]:
    """Os ids das barras dos guarda-corpos, que nascem em cima das vigas e não ocupam nada embaixo delas."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO for i in c.barras.values()}


def rodapes(s, edificio) -> list:
    """Em (s, t), a linha de cada rodapé de guarda-corpo que corre em cima do piso `s`: ali a abertura já tem o seu."""
    from shapely.geometry import LineString
    chapas, saida = {q.id: q for q in edificio.chapas_metalicas}, []
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.GUARDA_CORPO:
            for k, i in c.criadas.items():
                if i in chapas and "RD" in k:
                    q = chapas[i]
                    pontos = [q.ponto(*p) for p in q.contorno]
                    if abs(min(p[2] for p in pontos) - float(s.O[2]) - s.t) < 0.05:
                        saida.append(LineString([s.local(p) for p in pontos[:2]]))
    return saida


def abrir_ate_a_abertura(q, aberturas, menor: float):
    """O recorte `q` em volta do montante, levado até a abertura quando sobraria entre os dois uma tira mais estreita que `menor`."""
    from shapely.affinity import translate
    from shapely.ops import nearest_points, unary_union
    for furo in aberturas:
        d = q.distance(furo)
        if 1e-6 < d < menor:
            a, b = nearest_points(q, furo)
            k = (d + 0.001) / d
            q = unary_union([q, translate(q, k * (b.x - a.x), k * (b.y - a.y))]).convex_hull
    return q


def _pontas_das_longarinas(c, antes: dict, agora: dict) -> list:
    """Dos dois lances da escada em L ou em U, nas barras de antes e de depois da mudança."""
    return [p for k, i in c.barras.items() if k[2:3] == "L" for barras in (antes, agora) if i in barras for p in (barras[i].inicio, barras[i].fim)]


def como_fica(edificio, dif):
    """O edifício com a diferença aplicada, com as macros."""
    from estructo.modelo.ligacoes_modelo import _depois
    novo = _depois(edificio, dif)
    troca, saem = {e.id: e.depois for e in dif.alterados}, {e.id for e in dif.apagados}
    novo.conjuntos_metalicos = [troca.get(c.id, c) for c in edificio.conjuntos_metalicos if c.id not in saem]
    novo.conjuntos_metalicos += [e.objeto for e in dif.criados if e.tipo == "ConjuntoMetalico"]
    return novo


def acompanhar(edificio, dif, tolera: bool = False, como_estao: bool = False, recado=None):
    """`_acompanhar` com os avisos dele na diferença; com `recado`, ficam nele, para quem chamou."""
    from estructo.modelo.edicoes_no_piso import Recado, com_os_avisos
    meu = recado if recado is not None else Recado(edificio)
    nova = _acompanhar(edificio, dif, tolera, como_estao, meu)
    return nova if recado is not None else com_os_avisos(edificio, nova, meu, dif.avisos)


def _acompanhar(edificio, dif, tolera: bool, como_estao: bool, recado):
    """`tolera`: o que não se refaz mais fica como está, em vez de recusar (ao apagar). `como_estao`: ver `conjuntos_metalicos.lancar_so`.

    A diferença com o que depende um do outro refeito na mesma ação: o guarda-corpo do piso que mudou e o piso em que mudou o guarda-corpo."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.ligacoes_modelo import _somar
    tipos = {c.tipo for c in edificio.conjuntos_metalicos} | {e.objeto.tipo for e in dif.criados if e.tipo == "ConjuntoMetalico"}
    if not {cj.PISO, cj.GUARDA_CORPO} <= tipos:
        return dif
    from shapely.geometry import Point

    def mudados(d, tipo) -> dict:
        return {e.id: (e.antes if e.antes is not None else e.objeto if e in d.apagados else None) for e in (*d.criados, *d.alterados, *d.apagados)
                if e.tipo == "ConjuntoMetalico" and (e.depois or e.objeto).tipo == tipo}

    def refazer(d, c):
        try:
            mais = cj.lancar_so(como_fica(edificio, d), c, como_estao=como_estao or c.tipo == cj.PISO, recado=recado)
        except cm.ComandoRecusado as erro:
            if tolera:
                recado.dizer(f"{c.nome} ficou como estava: {str(erro).rstrip('.')}.")
                return d
            raise cm.ComandoRecusado(f"{c.nome} não acompanha a mudança: {str(erro).rstrip('.')}. Se ele não serve mais, apague-o antes.") from None
        return cm.Diferenca(d.descricao, d.edificio_id, *_somar(edificio, d, mais.criados, mais.alterados, mais.apagados))
    antes = {b.id: b for b in edificio.barras_metalicas}
    pisos, feitos = mudados(dif, cj.PISO), set(mudados(dif, cj.GUARDA_CORPO))
    agora = como_fica(edificio, dif)
    cotas = [(x, z0) for x, z0, _z1 in _cotas(agora, agora.conjuntos_metalicos) if x.id in pisos]
    de_antes = [(x, z0) for x, z0, _z1 in _cotas(edificio, edificio.conjuntos_metalicos) if x.id in pisos]
    # o guarda-corpo do piso ao lado: a divisa deixou de ser borda livre ou voltou a ser
    ao_lado = [_retangulo(x) for x, _z0 in (*cotas, *de_antes)]
    ao_lado = {x.id for x in agora.conjuntos_metalicos if x.tipo == cj.PISO and any(_retangulo(x).distance(q) < 2 * PERTO for q in ao_lado)}
    barras = {b.id: b for b in agora.barras_metalicas}
    # a escada que chegou, mudou ou saiu abre ou fecha o guarda-corpo do piso em que ela encosta
    escadas = [Point(p[:2]) for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo == "ConjuntoMetalico"
               for x in (e.antes, e.depois, e.objeto) if x is not None and x.tipo in (cj.ESCADA, cj.ESCADA_LU)
               for p in (x.pontos if x.tipo == cj.ESCADA else _pontas_das_longarinas(x, antes, barras))]
    com_escada = {x.id for x in agora.conjuntos_metalicos if escadas and x.tipo == cj.PISO and any(_retangulo(x).distance(p) < DA_ESCADA for p in escadas)}
    # o guarda-corpo que entrou, mudou ou saiu toma ou devolve o lugar dele ao do mesmo piso
    quais = [(x, antes) for x in mudados(dif, cj.GUARDA_CORPO).values() if x is not None] + [(x, barras) for x in agora.conjuntos_metalicos if x.id in feitos]
    com_outro = {i for x, _b in quais for i in x.base}
    com_outro |= {x.id for x, z0, _z1 in (_cotas(agora, agora.conjuntos_metalicos) if quais else ()) if any(encosta(q, b, x, z0) for q, b in quais)}
    com_outro &= {x.id for x in agora.conjuntos_metalicos if x.tipo == cj.PISO}
    for c in [x for x in agora.conjuntos_metalicos if x.tipo == cj.GUARDA_CORPO and x.id not in feitos]:
        if (ao_lado | com_escada | com_outro).intersection(c.base) or any(encosta(c, barras, x, z0) for x, z0 in (*cotas, *de_antes)):
            dif = refazer(dif, c)
    dos_gc = mudados(dif, cj.GUARDA_CORPO)
    if not dos_gc:
        return dif
    agora = como_fica(edificio, dif)
    barras = {b.id: b for b in agora.barras_metalicas}
    novos = [c for c in agora.conjuntos_metalicos if c.id in dos_gc]
    velhos = [c for c in dos_gc.values() if c is not None]
    for x, z0, _z1 in _cotas(agora, agora.conjuntos_metalicos):
        if any(encosta(c, barras, x, z0) for c in novos) or any(encosta(c, antes, x, z0) for c in velhos):
            atual = next(c for c in como_fica(edificio, dif).conjuntos_metalicos if c.id == x.id)
            dif = refazer(dif, atual)
    return dif
