"""MET.14h: joelho e cumeeira de pórtico de galpão, com mísula, em peças, parafusos e soldas de `ligacao_mef`. Sem Qt.

Tudo se monta num sistema em que a chapa de ligação fica em pé (normal X, altura Z) e, no fim, gira para a posição da obra (o pilar no eixo Z, a viga para +X).
Numa barra, `sup` e `inf` são os lados +Z e −Z desse sistema. Ângulos em graus com a horizontal, positivos quando a viga sobe saindo da ligação; medidas dos
parâmetros em mm e as do modelo em m. Hipóteses na D-3350."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import CHAPA, PERFIL, Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import ENTRE_ENRIJECEDORES, OUTRO, Barra, Parametros, X, Y, Z, _faixa, _mesas
from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf

VERTICAL, HORIZONTAL, DIAGONAL = "vertical", "horizontal", "diagonal"
CHAPAS = {VERTICAL: "Em pé, na mesa do pilar", HORIZONTAL: "Deitada, no topo do pilar, com a viga por cima", DIAGONAL: "Na diagonal do canto"}
CHAPAS_DA_CUMEEIRA = {DIAGONAL: "Na bissetriz das duas vigas", VERTICAL: "Em pé"}
NENHUMA, CORTADA, SOLDADA = "nenhuma", "cortada", "soldada"
MISULAS = {NENHUMA: "Sem mísula", CORTADA: "Cortada de um perfil", SOLDADA: "De chapas soldadas"}
EMBAIXO, EM_CIMA, DOIS_LADOS = "embaixo", "em_cima", "dois_lados"
LADOS_DA_MISULA = {EMBAIXO: "Embaixo da viga", EM_CIMA: "Em cima da viga", DOIS_LADOS: "Embaixo e em cima"}
CONTINUA, RETO, INCLINADO = "continua", "reto", "inclinado"
FINS = {RETO: "Termina reto, acima da viga", INCLINADO: "Termina na inclinação da mesa da viga", CONTINUA: "Continua para cima"}
MISULA = "Mísula"
CHAPA_DE_TOPO, CHAPA_DO_CANTO = CHAPAS_DE_LIGACAO = "Chapa de topo", "Chapa do canto"
NARIZ = 0.020                                               # m, altura da alma da mísula onde ela acaba, antes da ponta da mesa
LONGE_DO_CANTO = 0.040                                      # m, do enrijecedor diagonal aos outros
DEPOIS_DAS_PORCAS = 0.045                                   # m, da mesa ligada ao pé dele
PONTA_DA_NERVURA = 0.015                                    # m
ANGULO_MAXIMO = 60.0                                        # graus, da barra com a perpendicular à chapa
INCLINACAO_USUAL = math.degrees(math.atan(0.10))


@dataclass
class Portico:
    """O que só o joelho e a cumeeira têm; o resto (chapa, parafusos, soldas, `enrijecedores` do pilar) está em `Parametros`."""
    angulo: float = INCLINACAO_USUAL                        # da viga
    angulo_outro: float = -INCLINACAO_USUAL                 # na cumeeira, da viga do outro lado
    chapa: str = VERTICAL
    parafusada: bool = True                                 # falso: a barra é soldada na mesa da outra ou, na cumeeira, as duas numa chapa só
    misula: str = CORTADA
    misula_lado: str = EMBAIXO
    misula_h: float = 300.0                                 # junto da chapa, da face da mesa da viga à face de fora da mísula
    misula_l: float = 900.0                                 # da chapa à ponta, na perpendicular a ela
    misula_perfil: SecaoAco | None = None                   # de onde se corta; nada = o da viga
    misula_b: float = 165.0                                 # de chapas: largura da mesa e espessuras
    misula_tf: float = 9.5
    misula_tw: float = 8.0
    enrijecedor_viga: float = 0.0                           # espessura dos da alma da viga, na ponta da mísula; 0 = sem
    nervura: float = 0.0                                    # triângulo na sobra da chapa além da mesa; 0 = sem
    fim: str = RETO                                         # da barra que recebe a chapa
    sobra_pilar: float = 10.0                               # quanto ela passa da chapa, quando termina reta
    tampa: float = 9.5                                      # espessura da chapa que a fecha; 0 = sem
    diagonal: float = 0.0                                   # enrijecedor diagonal do painel da alma; 0 = sem


@dataclass
class _Chega:
    """A barra que chega à chapa, no sistema dela: o eixo passa por (xf, 0) com o ângulo `fi`, e o corte fica em x0."""
    barra: Barra
    fi: float                                               # rad, da mesa de fora (`sup`), que na altura variável é a reta
    xf: float
    x0: float
    z0: float = 0.0                                         # m, do eixo da barra em xf

    @property
    def u(self) -> np.ndarray:
        return math.cos(self.fi) * X + math.sin(self.fi) * Z

    @property
    def n(self) -> np.ndarray:
        return -math.sin(self.fi) * X + math.cos(self.fi) * Z

    def _abre(self, d: float) -> float:
        """Quanto a linha a `d` do eixo se afasta da mesa de fora por metro: na altura variável só a de dentro se inclina, e o eixo vai no meio."""
        return self.barra.cone * (1.0 if d < 0 else 0.5 if d == 0 else 0.0)

    def z(self, x: float, d: float) -> float:
        """A altura, em x, da linha a `d` do eixo."""
        k, sen, cos = self._abre(d), math.sin(self.fi), math.cos(self.fi)
        if not k:
            return self.z0 + ((x - self.xf) * sen + d) / cos
        return self.z0 + d * cos + (x - self.xf + d * sen) / (cos + k * sen) * (sen - k * cos)

    def em(self, x: float, d: float) -> np.ndarray:
        return x * X + self.z(x, d) * Z

    def ao_longo(self, a: float, d: float) -> np.ndarray:
        return self.xf * X + self.z0 * Z + a * self.u + (d - self._abre(d) * a) * self.n

    def no_centroide(self, a: float) -> np.ndarray:
        """Por onde passa a força axial, que nas mesas diferentes não é o meio da altura (D-3574)."""
        return self.ao_longo(a, 0.0) + lt._no_centroide(self.barra.secao) * self.n

    def sentido(self, d: float) -> np.ndarray:
        u = self.u - self._abre(d) * self.n
        return u / np.linalg.norm(u)


@dataclass
class _Recebe:
    """A barra que recebe a chapa: a mesa ligada fica no eixo Z e, na altura variável, quem se inclina aqui é a de fora. A altura é a do perfil em z = 0."""
    barra: Barra

    @property
    def g(self) -> float:
        """rad, da mesa de fora com a ligada."""
        return math.atan(self.barra.cone)

    def tras(self, z: float, d: float = 0.0) -> float:
        """x da face de fora, ou da linha a `d` dela para dentro."""
        return self.barra.secao.h * (0.5 - 1 / math.cos(self.g)) + d / math.cos(self.g) + z * math.tan(self.g)

    def meio(self, z: float) -> float:
        return (self.barra.secao.h / 2 + self.tras(z)) / 2

    def corte(self, z: float, x: float, d: float) -> tuple[np.ndarray, np.ndarray]:
        """Onde o plano no esquadro da mesa de fora, que passa por (x, z), corta a linha a `d` da face de fora e a vertical em x."""
        return self.ponta(lambda v: z - math.tan(self.g) * (v - x), x, d)

    def ponta(self, reta, x: float, d: float) -> tuple[np.ndarray, np.ndarray]:
        z0, k = reta(0.0), reta(1.0) - reta(0.0)
        z = (z0 + k * self.tras(0.0, d)) / (1 - k * math.tan(self.g))
        return self.tras(z, d) * X + z * Z, x * X + reta(x) * Z

    def no_meio(self, z: float, x: float) -> np.ndarray:
        """O meio da altura no corte que passa por (x, z)."""
        fora = self.corte(z, x, 0.0)[0]
        h = self.barra.secao.h / 2
        return (fora + h * X + (z - math.tan(self.g) * (h - x)) * Z) / 2

    @property
    def ate_o_centroide(self) -> np.ndarray:
        """Do meio da altura ao centroide (D-3574)."""
        return lt._no_centroide(self.barra.secao) * self.eixos[1]

    @property
    def eixos(self) -> tuple[np.ndarray, np.ndarray]:
        """(ao longo da mesa de fora, para cima; no esquadro dela, para a mesa ligada)."""
        s, c = math.sin(self.g), math.cos(self.g)
        return s * X + c * Z, c * X - s * Z


def _porta(p: Parametros) -> Barra:
    """A barra que recebe a chapa, com a mesa ligada na posição da de cima. A viga por cima do pilar liga-se pela de baixo."""
    return lt._virado(p.viga) if p.portico.chapa == HORIZONTAL else lt.pilar_de_frente(p)


def _pilar_que_chega(p: Parametros) -> Barra:
    """O pilar cortado na chapa: a mesa de cima do sistema dela é a de fora do pórtico."""
    return lt._virado(lt.pilar_de_frente(p))


def _do_lado(s: SecaoAco, k: int) -> tuple[float, float]:
    """(largura, espessura) da mesa de cima (k = 1) ou da de baixo."""
    return _mesas(s)[0 if k > 0 else 1]


def _secao_da_misula(q: Portico, viga: SecaoAco, k: int) -> tuple[float, float, float]:
    """m: largura da mesa e espessuras da mesa e da alma da mísula do lado `k`. A cortada de um perfil sai com a mesa dele que fica desse lado."""
    if q.misula == SOLDADA:
        return q.misula_b / 1000, q.misula_tf / 1000, q.misula_tw / 1000
    s = q.misula_perfil or viga
    return *_do_lado(s, k), s.tw


def _lados(q: Portico) -> tuple[int, ...]:
    return () if q.misula == NENHUMA else {EMBAIXO: (-1,), EM_CIMA: (1,), DOIS_LADOS: (-1, 1)}[q.misula_lado]


def _fora(s: SecaoAco) -> tuple[float, float, float, float]:
    """m, do eixo ao meio da mesa de cima, da de baixo e às faces de fora delas."""
    (_, ts), (_, ti) = _mesas(s)
    return s.h / 2 - ts / 2, -s.h / 2 + ti / 2, s.h / 2, -s.h / 2


def bordas(p: Parametros, c: _Chega) -> tuple[float, float]:
    """m, na chapa: as alturas de fora, embaixo e em cima, do que chega a ela, com as mísulas."""
    q, (_, _, cima, baixo) = p.portico, _fora(c.barra.secao)
    z = {1: c.z(c.x0, cima), -1: c.z(c.x0, baixo)}
    for k in _lados(q):
        z[k] += k * q.misula_h / 1000
    return z[-1], z[1]


def _meia_mesa(q: Portico, c: _Chega, k: int) -> float:
    """m, ao longo da chapa: metade da espessura da mesa da mísula, que chega inclinada, para a face de fora ficar na altura pedida."""
    meia, face = _secao_da_misula(q, c.barra.secao, k)[1] / 2, _fora(c.barra.secao)[2 if k > 0 else 3]
    x = c.x0 + q.misula_l / 1000
    return meia * math.hypot(1.0, (c.z(x, face) - c.z(c.x0, face) - k * (q.misula_h / 1000 - meia)) / (x - c.x0))


def _mesas_na_chapa(p: Parametros, c: _Chega) -> tuple[float, float]:
    """m: as alturas do meio das mesas de fora na chapa, embaixo e em cima: as da mísula, onde há."""
    q, (sup, inf, _, _) = p.portico, _fora(c.barra.secao)
    baixo, cima = bordas(p, c)
    return baixo + _meia_mesa(q, c, -1) if -1 in _lados(q) else c.z(c.x0, inf), cima - _meia_mesa(q, c, 1) if 1 in _lados(q) else c.z(c.x0, sup)


# ------------------------------------------------------------------------------------------------ peças
def _soldar(p: Parametros, g: Ligacao, nome: str, de: str, na: str, a, b, lados, garganta: float) -> None:
    """Um filete por item de `lados`: (texto, direção)."""
    if np.linalg.norm(np.subtract(b, a)) < 1e-3:
        raise LigacaoInvalida(f"não sobra comprimento para a solda «{nome}»")
    for texto, lado in lados:
        g.soldas.append(Solda(f"{nome}, {texto}" if texto else nome, de, na, a, b, lado, garganta, p.fw))


def _soldar_ponta(p: Parametros, g: Ligacao, barra: Barra, na: str, inf: np.ndarray, sup: np.ndarray, mesas: tuple[str, str], prefixo: str = "",
                  rente: str = "") -> None:
    """Em volta do I, cujas mesas de cima e de baixo chegam à peça `na` com o meio em `sup` e `inf`. A mesa `rente` à borda de `na` não leva cordão por fora."""
    s, w = barra.secao, (sup - inf) / np.linalg.norm(sup - inf)
    (bs, ts), (bi, ti) = _mesas(s)
    abre = np.linalg.norm(sup - inf) / (s.h - ts / 2 - ti / 2)                                    # o corte inclinado alonga a alma e a espessura das mesas
    for nome, meio, larg, k in ((mesas[0], sup, bs, 1), (mesas[1], inf, bi, -1)):
        peca = f"{barra.nome} {nome}"
        if nome != rente:
            _soldar(p, g, f"{prefixo}{nome}, por fora", peca, na, meio - larg / 2 * Y, meio + larg / 2 * Y, (("", k * w),), p.solda_mesa)
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            _soldar(p, g, f"{prefixo}{nome}, por dentro, {txt}", peca, na, meio + lado * (s.tw / 2 + s.raio) * Y, meio + lado * larg / 2 * Y,
                    (("", -k * w),), p.solda_mesa)
    _soldar(p, g, f"{prefixo}alma", f"{barra.nome} alma", na, inf + (ti / 2 + s.raio) * abre * w, sup - (ts / 2 + s.raio) * abre * w,
            (("esquerda", -Y), ("direita", Y)), p.solda_alma)


def _barra_que_chega(p: Parametros, g: Ligacao, c: _Chega, na: str, extremo: dict, prefixo: str = "", ate: float = -math.inf) -> None:
    """O I cortado na chapa, as mísulas, os enrijecedores da ponta delas e as nervuras. `extremo`: como a outra ponta da barra está. `ate`: x de onde acaba o que mais
    se prende nela."""
    q, s, nome = p.portico, c.barra.secao, c.barra.nome
    (bs, ts), (bi, ti) = _mesas(s)
    sup, inf, _, _ = _fora(s)
    # a mísula acaba em xm: daí para lá, uma altura e pouco de viga
    xm = c.x0 + (q.misula_l / 1000 if _lados(q) else 0.0)
    a1 = max((max(xm, ate) - c.xf) / math.cos(c.fi), max(float((c.em(c.x0, d) - c.ao_longo(0.0, 0.0)) @ c.u) for d in (sup, inf))) + max(1.1 * s.h, 0.25)
    fim_s, fim_i, ini_s, ini_i = c.ao_longo(a1, sup), c.ao_longo(a1, inf), c.em(c.x0, sup), c.em(c.x0, inf)
    mesas = ("mesa superior", "mesa inferior")
    g.pecas += [Peca(f"{nome} {mesas[0]}", [_faixa(ini_s, fim_s, k * bs / 2 * Y) for k in (1, -1)], ts, c.barra.aco, PERFIL, nome),
                Peca(f"{nome} {mesas[1]}", [_faixa(ini_i, fim_i, k * bi / 2 * Y) for k in (1, -1)], ti, c.barra.aco, PERFIL, nome),
                Peca(f"{nome} alma", [np.array([ini_i, fim_i, fim_s, ini_s])], s.tw, c.barra.aco, PERFIL, nome)]
    g.extremos.append(lm.Extremo(nome, c.no_centroide(a1), np.array([c.u, Y, c.n]), segue=not extremo.get("preso") and lt.segura_o_empenamento(p.tipo, s), **extremo))
    _soldar_ponta(p, g, c.barra, na, ini_i, ini_s, mesas, prefixo)
    for k in _lados(q):
        _misula(p, g, c, k, na, prefixo)
    if q.enrijecedor_viga > 0 and _lados(q):
        a = (xm - c.xf + _lados(q)[0] * s.h / 2 * math.sin(c.fi)) / math.cos(c.fi)
        _entre_as_mesas(p, g, f"{prefixo}Enrijecedor da viga", c.barra, q.enrijecedor_viga, c.ao_longo(a, inf + ti / 2), c.ao_longo(a, sup - ts / 2),
                        (f"{nome} {mesas[1]}", f"{nome} {mesas[0]}"), c.u)
    if q.nervura > 0:
        _nervuras(p, g, c, na, prefixo)


def _misula(p: Parametros, g: Ligacao, c: _Chega, k: int, na: str, prefixo: str) -> None:
    """A mesa da mísula, da chapa à mesa da viga, e a alma entre as duas. Na cortada de perfil as duas são uma peça de fábrica só; na de chapas, levam solda."""
    q, s = p.portico, c.barra.secao
    b, tf, tw = _secao_da_misula(q, s, k)
    h, comp, face = q.misula_h / 1000, q.misula_l / 1000, _fora(s)[2 if k > 0 else 3]
    onde = "" if len(_lados(q)) == 1 else ", em cima" if k > 0 else ", embaixo"
    if q.misula == CORTADA:
        de = q.misula_perfil or s
        if pf.medidas_do_variavel(s.nome) or pf.medidas_do_variavel(de.nome):
            raise LigacaoInvalida("com perfil de altura variável, a mísula é de chapas soldadas: não se corta de um perfil")
        if h > de.h - _do_lado(de, -k)[1] - de.raio + 1e-6:
            raise LigacaoInvalida(f"a mísula de {1000 * h:.0f} mm não sai de um {de.nome}: a altura dele sem uma mesa é de {1000 * (de.h - _do_lado(de, -k)[1] - de.raio):.0f} mm")
    if h < tf + 3 * NARIZ or comp < h / 2:
        raise LigacaoInvalida("a mísula é baixa demais" if h < tf + 3 * NARIZ else "a mísula é curta demais para a altura dela: o comprimento tem de passar da metade da altura")
    alto = h - _meia_mesa(q, c, k)
    canto, ponta = c.em(c.x0, face) + k * alto * Z, c.em(c.x0 + comp, face)
    corte = 1 - NARIZ / alto                                # onde a alma acaba
    meio, na_viga = canto + corte * (ponta - canto), c.em(c.x0 + corte * comp, face)
    t = (ponta - canto) / np.linalg.norm(ponta - canto)
    fora = k * np.array([-t[2], 0.0, t[0]])                 # da mesa da mísula, para longe da viga
    alma, mesa, da_viga = f"{prefixo}Mísula, alma{onde}", f"{prefixo}Mísula, mesa{onde}", f"{c.barra.nome} mesa {'superior' if k > 0 else 'inferior'}"
    junto = q.misula == CORTADA
    barra = f"{prefixo}{MISULA} de {(q.misula_perfil or s).nome}{onde}" if junto else ""
    aco = c.barra.aco if junto else p.aco_chapa             # a cortada é do aço da barra dela (D-3350)
    metades = lambda a, e: [_faixa(a, e, j * b / 2 * Y) for j in (1, -1)]  # noqa: E731
    g.pecas.append(Peca(mesa, [*metades(canto, meio), *metades(meio, ponta)] if junto else [_faixa(canto - b / 2 * Y, ponta - b / 2 * Y, b * Y)], tf, aco, CHAPA,
                        barra))
    pe, pm = canto, meio
    if not junto:                                           # a alma para na face de dentro da mesa
        pe, pm = canto - k * tf / 2 / abs(fora[2]) * Z, meio - tf / 2 * fora
        _soldar(p, g, f"{alma}, na mesa", alma, mesa, pe, pm, (("esquerda", -Y), ("direita", Y)), p.solda_alma)
    g.pecas.append(Peca(alma, [np.array([c.em(c.x0, face), na_viga, pm, pe])], tw, aco, CHAPA, barra))
    _soldar(p, g, f"{alma}, na viga", alma, da_viga, c.em(c.x0, face), na_viga, (("esquerda", -Y), ("direita", Y)), p.solda_alma)
    _soldar(p, g, f"{alma}, na chapa", alma, na, c.em(c.x0, face), pe - k * (tf / 2 if junto else 0.0) * Z, (("esquerda", -Y), ("direita", Y)), p.solda_alma)
    _soldar(p, g, f"{mesa}, na chapa, por fora", mesa, na, canto - b / 2 * Y, canto + b / 2 * Y, (("", k * Z),), p.solda_mesa)
    for j, txt in ((-1, "esquerda"), (1, "direita")):
        _soldar(p, g, f"{mesa}, na chapa, por dentro, {txt}", mesa, na, canto + j * tw / 2 * Y, canto + j * b / 2 * Y, (("", -k * Z),), p.solda_mesa)
    larg = min(b, _mesas(s)[0 if k > 0 else 1][0])
    _soldar(p, g, f"{mesa}, na viga", mesa, da_viga, ponta - larg / 2 * Y, ponta + larg / 2 * Y, (("", c.sentido(face)),), p.solda_mesa)


def _entre_as_mesas(p: Parametros, g: Ligacao, nome: str, barra: Barra, t: float, a: np.ndarray, c: np.ndarray, pecas: tuple[str, str], normal: np.ndarray) -> None:
    """Duas chapas, uma de cada lado da alma de `barra`, da face de dentro de uma mesa (`a`) à da outra (`c`), soldadas nelas e na alma.
    Na diagonal, os cordões param nos cantos da alma, chanfrados como os dos enrijecedores: ao longo dela, no esquadro da peça em que cada ponta chega (D-4353)."""
    s = barra.secao
    larg = (min(b for b, _ in _mesas(s)) - s.tw) / 2
    v = (c - a) / np.linalg.norm(c - a)
    q = p.chanfro / 1000 if "Diagonal" in nome else 0.0
    if q > 0.8 * larg:
        raise LigacaoInvalida(f"o chanfro de {p.chanfro:.0f} mm não deixa lugar para a solda da diagonal do painel")
    da_ponta = [q / abs(float(v @ (X if mesa.startswith(barra.nome) else Z))) * v if q else 0.0 * v for mesa in pecas]
    normal = normal - (normal @ v) * v
    normal = normal / np.linalg.norm(normal)
    faces = (("de um lado", normal), ("do outro", -normal))
    for lado, txt in ((-1, "esquerdo"), (1, "direito")):
        y0, peca = lado * s.tw / 2 * Y, f"{nome} {txt}"
        g.pecas.append(Peca(peca, [_faixa(a + y0, c + y0, lado * larg * Y)], t / 1000, p.aco_chapa))
        _soldar(p, g, f"{peca}, na alma", peca, f"{barra.nome} alma", a + y0 + da_ponta[0], c + y0 - da_ponta[1], faces, p.solda_alma)
        for ponta, mesa in ((a, pecas[0]), (c, pecas[1])):
            na_mesa = mesa.startswith(barra.nome)           # senão, no enrijecedor do mesmo lado
            _soldar(p, g, f"{peca}, {'na ' + mesa.removeprefix(barra.nome).strip() if na_mesa else 'no enrijecedor'}", peca, mesa if na_mesa else f"{mesa} {txt}", ponta + y0 + lado * q * Y, ponta + y0 + lado * larg * Y, faces, p.solda_alma)


def _nervuras(p: Parametros, g: Ligacao, c: _Chega, na: str, prefixo: str) -> None:
    """Um triângulo no plano da alma em cada sobra da chapa que não tem mísula, com os bicos cortados."""
    chapa = next(x for x in g.pecas if x.nome == na)
    alturas = [float(v[2]) for v in chapa.poligonos[0]]
    postas = 0
    for k, borda, face in ((1, max(alturas), _fora(c.barra.secao)[2]), (-1, min(alturas), _fora(c.barra.secao)[3])):
        pe = c.em(c.x0, face)
        h = k * (borda - pe[2])
        if k in _lados(p.portico) or h < 0.040:
            continue
        postas += 1
        nome = f"{prefixo}Nervura {'superior' if k > 0 else 'inferior'}"
        fim = c.em(c.x0 + h, face)
        g.pecas.append(Peca(nome, [np.array([pe, pe + k * h * Z, pe + k * h * Z + PONTA_DA_NERVURA * X, fim + k * PONTA_DA_NERVURA * Z, fim])], p.portico.nervura / 1000, p.aco_chapa))
        faces = (("esquerda", -Y), ("direita", Y))
        _soldar(p, g, f"{nome}, na chapa", nome, na, pe, pe + k * h * Z, faces, p.solda_alma)
        _soldar(p, g, f"{nome}, na viga", nome, f"{c.barra.nome} mesa {'superior' if k > 0 else 'inferior'}", pe, fim, faces, p.solda_alma)
    if not postas:
        raise LigacaoInvalida("a nervura precisa de pelo menos 40 mm de chapa além da mesa da viga: aumente a sobra da chapa ou tire a nervura")


@dataclass
class DoOutroLado:
    """A outra viga do joelho (AS.4k): `p` é a ligação dela como a de um lado só, no sistema próprio, em que a mesa ligada, que é a de trás da primeira, fica no eixo Z.
    As linhas de `r` são os eixos dele no sistema da primeira, e `lugar`, o ponto da mesa ligada em z = 0."""
    p: Parametros
    r: np.ndarray
    lugar: np.ndarray

    def leva(self, v) -> np.ndarray:
        return self.lugar + (np.asarray(v, float) - self.p.pilar.secao.h / 2 * X) @ self.r

    def traz(self, v) -> np.ndarray:
        return (np.asarray(v, float) - self.lugar) @ self.r.T + self.p.pilar.secao.h / 2 * X

    @property
    def limites(self) -> tuple[float, float]:
        """m, no sistema dela: da chapa ou, na soldada, do que chega ao pilar."""
        c = barra_na_chapa(self.p)
        return limites_da_chapa(self.p, c) if self.p.portico.parafusada else bordas(self.p, c)


def juntar(p: Parametros, outra: Parametros, desnivel: float) -> Parametros:
    """Os joelhos das duas mesas do pilar, cada um lido como de um lado só, na mesma conta. `desnivel`: mm, do topo da outra viga ao desta, para cima."""
    q = replace(outra.portico, angulo=outra.portico.angulo - math.degrees(_Recebe(p.pilar).g))
    return replace(p, desnivel=0.0, outra=replace(outra, outra=None, desnivel=desnivel, portico=q, mesa_de_baixo=False))


def e_da_outra(nome: str) -> bool:
    """Se a peça vem com a outra viga; os enrijecedores do pilar são da ligação toda."""
    return OUTRO in nome and not nome.startswith(("Enrijecedor inferior ", "Enrijecedor superior "))


def do_outro_lado(p: Parametros) -> DoOutroLado:
    """O pilar visto do outro lado: a mesa ligada é a de trás, que é a reta, e a altura dele é a que tem onde a outra viga chega. `Parametros.desnivel` conta entre os topos
    das duas vigas, cada um na face do pilar em que ela chega, com a mesa de trás a prumo; a inclinação da outra também conta daí."""
    q, porta = p.portico, _Recebe(lt.pilar_de_frente(p))
    if p.outra.portico is None:
        raise LigacaoInvalida("faltam as medidas do joelho do outro lado")
    r = replace(p.outra.portico, angulo=p.outra.portico.angulo + math.degrees(porta.g), fim=q.fim, sobra_pilar=q.sobra_pilar, tampa=q.tampa, diagonal=0.0)
    o = replace(p.outra, tipo=p.tipo, apoio=p.apoio, pilar=p.pilar, casos={c: p.outra.casos.get(c, (0.0,) * 6) for c in p.casos}, outra=None, portico=r,
                mesa_de_baixo=bool(p.pilar.secao.mesas) and not p.mesa_de_baixo)
    c, d, (cima, dentro) = barra_na_chapa(p), barra_na_chapa(o), porta.eixos
    # daqui e de lá, a altura da face de cima da viga na face do pilar, na direção da mesa de trás
    daqui, de_la = float(c.em(c.xf, _fora(c.barra.secao)[2]) @ cima), d.z(d.xf, _fora(d.barra.secao)[2])
    tras = porta.tras(0.0) * X
    lugar = tras + (daqui + (p.desnivel - o.desnivel) / 1000 - de_la - float(tras @ cima)) * cima
    o.pilar = replace(p.pilar, secao=replace(p.pilar.secao, h=p.pilar.secao.h / 2 - float(lugar[0])))
    return DoOutroLado(o, np.array([-dentro, -Y, cima]), lugar)


def _barra_portante(p: Parametros, g: Ligacao, barra: Barra, c: _Chega, chapa: tuple[float, float], la: DoOutroLado | None = None) -> tuple[lm.Extremo, ...]:
    """A barra que recebe a chapa numa das mesas, no eixo Z: ela, a chapa que a fecha, os enrijecedores e o diagonal do painel. Devolve as pontas dela, ainda
    sem dizer se estão presas. `la`: a viga da outra mesa, que também conta no comprimento dela e nos enrijecedores."""
    q, s, nome = p.portico, barra.secao, barra.nome
    (bs, ts), (bi, ti) = _mesas(s)
    r, ligada = _Recebe(barra), s.h / 2 - ts / 2
    baixo, cima = _mesas_na_chapa(p, c)
    if la is not None:                                      # o corte do pilar é no esquadro da mesa de trás
        na_ligada = lambda z: float((v := la.leva(la.p.pilar.secao.h / 2 * X + z * Z))[2] - math.tan(r.g) * (s.h / 2 - v[0]))  # noqa: E731
        chapa = min(chapa[0], na_ligada(la.limites[0])), max(chapa[1], na_ligada(la.limites[1]))
    base = min(chapa[0], baixo) - max(1.25 * s.h, 0.30)
    t = q.tampa / 1000
    if q.fim == INCLINADO:                                  # a tampa segue a mesa de cima da viga
        if 1 in _lados(q):
            raise LigacaoInvalida("com mísula em cima da viga, a ponta não pode seguir a inclinação dela: termine-a reta")
        fim = lambda x: c.z(x, _fora(c.barra.secao)[0]) - t / 2 / math.cos(c.fi)  # noqa: E731
    else:
        z1 = chapa[1] + q.sobra_pilar / 1000 if q.fim == RETO else max(chapa[1], cima) + max(1.25 * s.h, 0.30)
        fim = lambda x: z1 - math.tan(r.g) * (x - s.h / 2)  # noqa: E731
    pe, topo_ = r.corte(base, ligada, ti / 2), r.ponta(fim, ligada, ti / 2)
    p_tras, p_lig = zip(pe, topo_)
    if p_tras[1][2] - baixo < 0.05:
        raise LigacaoInvalida("a ponta da barra que recebe a chapa fica abaixo da ligação: mude o ângulo ou a sobra dela")
    mesas = lt.MESAS_DO_PILAR
    g.pecas += [Peca(f"{nome} {mesas[0]}", [_faixa(*p_lig, k * bs / 2 * Y) for k in (1, -1)], ts, barra.aco, PERFIL, nome),
                Peca(f"{nome} {mesas[1]}", [_faixa(*p_tras, k * bi / 2 * Y) for k in (1, -1)], ti, barra.aco, PERFIL, nome),
                Peca(f"{nome} alma", [np.array([p_tras[0], p_lig[0], p_lig[1], p_tras[1]])], s.tw, barra.aco, PERFIL, nome)]
    if q.fim != CONTINUA and t > 0:
        v = (p_lig[1] - p_tras[1]) / np.linalg.norm(p_lig[1] - p_tras[1])
        n = np.array([-v[2], 0.0, v[0]])
        passa = q.fim == RETO and q.sobra_pilar >= 0        # por cima da chapa de ligação; senão bateria nela
        de, ate = p_tras[1] - (ti / 2 + 0.010) / v[0] * v + t / 2 * n, p_lig[1] + (ts / 2 + 0.010 * passa) / v[0] * v + t / 2 * n
        larg = max(bs, bi) + 0.020
        g.pecas.append(Peca("Chapa de fechamento", [_faixa(de - larg / 2 * Y, ate - larg / 2 * Y, larg * Y)], t, p.aco_chapa))
        _soldar_ponta(p, g, barra, "Chapa de fechamento", p_tras[1], p_lig[1], mesas, "Ponta: ", "" if passa else mesas[0])
    fechada = q.fim == INCLINADO and t > 0 or q.fim == RETO and t > 0 and fim(ligada) - cima < lt.ENTRE_ENRIJECEDORES / 1000
    so = replace(p, pilar=barra)
    if la is not None:
        _enrijecer_os_dois_lados(so, g, r, la, fim)
    elif p.enrijecedores > 0:
        for onde, z in (("superior", cima), ("inferior", baixo)):
            if onde == "superior" and fechada:
                continue
            if z + p.enrijecedores / 2000 > min(p_lig[1][2], p_tras[1][2]) - 0.005:
                raise LigacaoInvalida("a barra que recebe a chapa termina antes do enrijecedor de cima: aumente a sobra dela, ponha a chapa de fechamento ou tire os enrijecedores")
            lt._enrijecer_a_mesa(so, g, onde, z, r.tras(z, ti) if barra.cone else None)
    if q.diagonal > 0 and la is None:
        topo = (p_tras[1][2] if fechada else cima) - LONGE_DO_CANTO
        if topo - baixo < 0.10:
            raise LigacaoInvalida("o painel da alma é baixo demais para o enrijecedor diagonal")
        if p.enrijecedores <= 0:
            raise LigacaoInvalida("o enrijecedor diagonal apoia-se no de baixo do pilar: dê espessura aos enrijecedores")
        # do enrijecedor de baixo, depois das porcas, à outra mesa, junto do canto de cima
        a, b = (s.h / 2 - ts - DEPOIS_DAS_PORCAS) * X + (baixo + p.enrijecedores / 2000) * Z, r.tras(topo, ti) * X + topo * Z
        if abs(a[0] - b[0]) < 0.27 * abs(a[2] - b[2]):      # tan 15°
            raise LigacaoInvalida("o painel da alma é alto e estreito demais para o enrijecedor diagonal: tire-o ou use uma barra mais alta")
        _entre_as_mesas(p, g, "Diagonal do painel", barra, q.diagonal, a, b, ("Enrijecedor inferior", f"{nome} {mesas[1]}"), Z)
    cima_, dentro = r.eixos
    pontas = [lm.Extremo(nome, r.no_meio(base, ligada) + r.ate_o_centroide, np.array([-cima_, -Y, dentro]), True)]
    if q.fim == CONTINUA:
        pontas.append(lm.Extremo(nome, r.no_meio(fim(ligada), ligada) + r.ate_o_centroide, np.array([cima_, Y, -dentro]), True))
    return tuple(pontas)


@dataclass
class _Par:
    """Um par de enrijecedores, um de cada lado da alma: da face de dentro da mesa de trás (`a`) à da mesa ligada (`c`)."""
    nome: str
    a: np.ndarray
    c: np.ndarray
    t: float                                                # mm

    def afasta(self, outro: "_Par") -> float:
        """m, na ponta em que os dois ficam mais perto; 0 quando se cruzam."""
        d = [float((x - y)[2]) for x, y in ((self.a, outro.a), (self.c, outro.c))]
        return 0.0 if d[0] * d[1] <= 0 else min(map(abs, d))

    def em(self, x: float) -> np.ndarray:
        return self.a + (x - self.a[0]) / (self.c[0] - self.a[0]) * (self.c - self.a)


def pares_de_enrijecedores(p: Parametros, la: DoOutroLado, fim=None) -> list[_Par]:
    """Os das duas vigas, no sistema da primeira. Os de cima e os de baixo que ficariam a menos de `ENTRE_ENRIJECEDORES` são um só, da mesa de uma viga à da outra (D-3697).
    `fim`: a reta em que o pilar acaba; junto da chapa de fechamento não há enrijecedor."""
    s, r, o = lt.pilar_de_frente(p).secao, _Recebe(lt.pilar_de_frente(p)), la.p
    (_, ts), (_, ti) = _mesas(s)
    ligada, dentro, perto = s.h / 2 - ts, r.eixos[1], ENTRE_ENRIJECEDORES / 1000
    daqui, dela = {}, {}
    for onde, z, z2 in zip(("inferior", "superior"), _mesas_na_chapa(p, barra_na_chapa(p)), _mesas_na_chapa(o, barra_na_chapa(o))):
        if p.enrijecedores > 0:
            daqui[onde] = _Par(f"Enrijecedor {onde}", r.tras(z, ti) * X + z * Z, ligada * X + z * Z, p.enrijecedores)
        if o.enrijecedores > 0:
            a = la.leva((o.pilar.secao.h / 2 - ti) * X + z2 * Z)
            dela[onde] = _Par(f"Enrijecedor {onde}", a, a + (ligada - a[0]) / dentro[0] * dentro, o.enrijecedores)
    if fim is not None:
        for v, ponta in ((daqui, "c"), (dela, "a")):
            for onde, x in list(v.items()):
                sobra = float(fim(getattr(x, ponta)[0]) - getattr(x, ponta)[2])
                if p.portico.fim == RETO and p.portico.tampa > 0 and 0 < sobra < perto:
                    del v[onde]
                elif min(fim(q[0]) - q[2] for q in (x.a, x.c)) < x.t / 2000 + 0.005:
                    raise LigacaoInvalida("a barra que recebe a chapa termina antes do enrijecedor de cima: aumente a sobra dela, ponha a chapa de fechamento ou tire os enrijecedores")
    saida = []
    for onde in ("superior", "inferior"):
        a, b = daqui.get(onde), dela.get(onde)
        if a and b and a.afasta(b) < perto:
            um = _Par(a.nome, b.a, a.c, max(a.t, b.t))
            v = um.c - um.a
            if float(v @ dentro) < math.cos(math.atan(lt.CONE_MAXIMO)) * np.linalg.norm(v):
                raise LigacaoInvalida(f"o enrijecedor {onde}, comum às duas vigas, ficaria inclinado mais de 15°: iguale as alturas das mesas ou tire os enrijecedores de um dos lados")
            saida.append(um)
            continue
        saida += [a] if a else []
        saida += [replace(b, nome=b.nome + OUTRO)] if b else []
    for k, a in enumerate(saida):
        for b in saida[k + 1:]:
            if (d := a.afasta(b)) < perto - 1e-9:
                raise LigacaoInvalida(f"os enrijecedores das duas vigas ficam a {f"{math.floor(1e4 * d) / 10:.1f}".replace(".", ",")} mm um do outro, e a solda pede {1000 * perto:.0f}: iguale as alturas das mesas ou tire os de um dos lados")
    return saida


def _enrijecer_os_dois_lados(p: Parametros, g: Ligacao, r: _Recebe, la: DoOutroLado, fim) -> None:
    s, nome = p.pilar.secao, p.pilar.nome
    pares = {x.nome: x for x in pares_de_enrijecedores(p, la, fim)}
    for x in pares.values():
        base, _s, k = x.nome.partition(OUTRO)
        for lado, txt in ((-1, "esquerdo"), (1, "direito")):
            y0 = lado * s.tw / 2 * Y
            chapa, soldas = lt._enrijecedor(replace(p, enrijecedores=x.t), f"{base} {txt}{_s}", x.a + y0, x.c + y0, lado * (min(b for b, _ in _mesas(s)) - s.tw) / 2 * Y, (
                (f"{nome} alma", "na alma"), (f"{nome} {lt.MESAS_DO_PILAR[0]}", "na mesa ligada"), (f"{nome} {lt.MESAS_DO_PILAR[1]}", "na mesa de trás")))
            g.pecas.append(chapa)
            g.soldas += soldas
    if p.portico.diagonal <= 0:
        return
    baixo, cima = (pares.get(f"Enrijecedor {onde}") for onde in ("inferior", "superior"))
    if baixo is None or cima is None:
        raise LigacaoInvalida("com viga dos dois lados, a diagonal vai do enrijecedor de baixo ao de cima desta viga: ponha os dois ou aumente a sobra do pilar")
    (_, ts), (_, ti) = _mesas(s)
    a = baixo.em(s.h / 2 - ts - DEPOIS_DAS_PORCAS) + baixo.t / 2000 * Z
    b = cima.em(r.tras(float(cima.a[2]), ti) + DEPOIS_DAS_PORCAS) - cima.t / 2000 * Z
    if b[2] - a[2] < 0.10:
        raise LigacaoInvalida("o painel da alma é baixo demais para o enrijecedor diagonal")
    if a[0] - b[0] < 0.27 * (b[2] - a[2]):                  # tan 15°
        raise LigacaoInvalida("o painel da alma é alto e estreito demais para o enrijecedor diagonal: tire-o ou use uma barra mais alta")
    _entre_as_mesas(p, g, "Diagonal do painel", p.pilar, p.portico.diagonal, a, b, (baixo.nome, cima.nome), Z)


# ------------------------------------------------------------------------------------------------ montagem
def _chapas_de_ligacao(p: Parametros, g: Ligacao, limites: tuple[float, float], largura: float, nomes: tuple[str, ...], xs: tuple[float, ...]) -> None:
    t = p.t_chapa / 1000
    for nome, x in zip(nomes, xs):
        g.pecas.append(Peca(nome, [_faixa(x * X - largura / 2 * Y + limites[0] * Z, x * X + largura / 2 * Y + limites[0] * Z, (limites[1] - limites[0]) * Z)], t, p.aco_chapa))


def angulos(p: Parametros) -> tuple[float, float, float]:
    """(rad) da barra que chega e da do outro lado com a perpendicular à chapa, e quanto o conjunto gira para a posição da obra."""
    q = p.portico
    a = math.radians(q.angulo)
    if p.tipo == lt.JOELHO and q.chapa != DIAGONAL:         # a chapa acompanha a mesa de dentro da barra que a recebe
        gira = math.atan((p.viga if q.chapa == HORIZONTAL else p.pilar).cone)
        return a - gira, 0.0, gira
    b = -math.pi / 2 if p.tipo == lt.JOELHO else math.radians(q.angulo_outro)
    if q.chapa == VERTICAL:
        return a, b, 0.0
    b1, b2, soma = p.viga, p.pilar if p.tipo == lt.JOELHO else p.viga, a + b
    fi = soma / 2
    if b1.secao.h != b2.secao.h or b1.cone != b2.cone:      # o plano passa pelos dois cantos, e as duas barras têm nele a mesma altura
        lo, hi = max(-1.5, soma - 1.5), min(1.5, soma + 1.5)
        f = lambda v: (_no_corte(b1, v) - _no_corte(b2, soma - v)) * math.cos(v) * math.cos(soma - v)  # noqa: E731
        v = np.linspace(lo, hi, 2001)
        trocas = [i for i in range(2000) if f(v[i]) * f(v[i + 1]) <= 0]
        if not trocas:
            raise LigacaoInvalida("não há diagonal que junte os cantos das duas barras: use perfis de alturas mais próximas")
        i = min(trocas, key=lambda i: abs(v[i] - fi))
        lo, hi = v[i], v[i + 1]
        for _ in range(50):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(lo) * f(m) > 0 else (lo, m)
        fi = (lo + hi) / 2
    return fi, soma - fi, a - fi


def _no_corte(b: Barra, fi: float) -> float:
    """m, a altura da barra no plano x = 0 que ela atravessa com o ângulo `fi`."""
    c, (_, _, cima, baixo) = _Chega(b, fi, 0.0, 0.0), _fora(b.secao)
    return c.z(0.0, cima) - c.z(0.0, baixo)


def outra_na_chapa(p: Parametros) -> _Chega:
    """Na cumeeira e na chapa na diagonal, a barra do outro lado, no sistema dela: o pilar ou a viga igual a esta."""
    c, fi = barra_na_chapa(p), angulos(p)[1]
    d = _Chega(_pilar_que_chega(p) if p.tipo == lt.JOELHO else replace(p.viga, nome=p.viga.nome + OUTRO), fi, 0.0, c.x0)
    if p.portico.chapa == DIAGONAL and (c.barra.cone or d.barra.cone):
        d.z0 = c.z(0.0, _fora(c.barra.secao)[2]) - d.z(0.0, _fora(d.barra.secao)[2])     # os cantos de fora no mesmo ponto
    return d


def barra_na_chapa(p: Parametros) -> _Chega:
    """A barra que chega à chapa e o lugar dela: a viga ou, com a chapa deitada no topo do pilar, o pilar."""
    q, fi = p.portico, angulos(p)[0]
    t = p.t_chapa / 1000 if q.parafusada else 0.0
    if p.tipo == lt.CUMEEIRA or q.chapa == DIAGONAL:
        return _Chega(p.viga, fi, 0.0, t if q.parafusada else p.t_chapa / 2000)
    chega, porta = _pilar_que_chega(p) if q.chapa == HORIZONTAL else p.viga, _porta(p)
    face = porta.secao.h / 2
    return _Chega(chega, fi, face, face + t)


def limites_da_chapa(p: Parametros, *barras: _Chega) -> tuple[float, float]:
    b = [bordas(p, c) for c in barras]
    return min(x for x, _ in b) - p.sobra_inf / 1000, max(x for _, x in b) + p.sobra_sup / 1000


def _conferir(p: Parametros) -> None:
    q = p.portico
    if q is None:
        raise LigacaoInvalida("faltam as medidas do joelho ou da cumeeira")
    for barra in (p.viga, p.pilar) if p.tipo == lt.JOELHO else (p.viga,):
        if barra.secao.forma != "I":
            raise LigacaoInvalida(f"a barra «{barra.nome}» tem de ser um perfil I ou H")
    if p.tipo == lt.CUMEEIRA and q.chapa == HORIZONTAL:
        raise LigacaoInvalida("na cumeeira a chapa fica em pé ou na bissetriz das duas vigas")
    if q.chapa == DIAGONAL and p.tipo == lt.JOELHO and q.misula != NENHUMA:
        raise LigacaoInvalida("com a chapa na diagonal do canto não há mísula")
    if q.chapa == HORIZONTAL and p.tipo == lt.JOELHO and q.fim == CONTINUA:
        raise LigacaoInvalida("com a chapa deitada no topo do pilar, a viga tem de terminar no joelho")
    if q.chapa == HORIZONTAL and q.misula != NENHUMA and q.misula_lado != EMBAIXO:
        raise LigacaoInvalida("com a chapa deitada, a mísula do pilar só cabe do lado de dentro do pórtico")
    if q.chapa == VERTICAL and p.tipo == lt.JOELHO and not q.parafusada and q.fim == INCLINADO:
        raise LigacaoInvalida("com a viga soldada no pilar, a ponta dele não pode acabar na mesa da viga, onde a solda se apoia: termine-a reta, acima dela, ou contínua")
    if q.nervura > 0 and not q.parafusada:
        raise LigacaoInvalida("na ligação soldada não há sobra de chapa para a nervura: tire-a")
    if max(abs(math.degrees(v)) for v in angulos(p)[:2]) > ANGULO_MAXIMO:
        raise LigacaoInvalida(f"a barra faz mais de {ANGULO_MAXIMO:.0f}° com a perpendicular à chapa: mude o ângulo ou a posição da chapa")


def _conferir_os_dois_lados(p: Parametros) -> None:
    if any(x.portico is not None and x.portico.chapa != VERTICAL for x in (p, p.outra)):
        raise LigacaoInvalida("com viga dos dois lados do pilar, a chapa de ligação fica em pé, na mesa dele, nas duas")
    if p.portico.fim == INCLINADO:
        raise LigacaoInvalida("com viga dos dois lados, a ponta do pilar não segue a mesa de uma delas: termine-a reta ou contínua")
    if p.portico.fim == RETO and p.portico.tampa > 0 and p.portico.sobra_pilar < 0:
        raise LigacaoInvalida("com viga dos dois lados, a chapa de fechamento passa por cima das duas chapas de ligação: o pilar tem de chegar pelo menos ao topo delas")


def _montar_o_outro_lado(p: Parametros, g: Ligacao, la: DoOutroLado) -> None:
    """A outra viga, com a chapa e os parafusos dela, no sistema da primeira. O pilar já está montado."""
    o, b, (ligada, tras) = la.p, Ligacao(casos=g.casos), (f"{p.pilar.nome} {m}" for m in lt.MESAS_DO_PILAR)
    try:
        _conferir(o)
        c = barra_na_chapa(o)
        _chegar(o, b, c, ligada, {"aplicacao": c.no_centroide((o.distancia or 0.0) / 1000), "esforcos": dict(o.casos)})
    except LigacaoInvalida as erro:
        raise LigacaoInvalida(f"do outro lado: {erro}") from erro
    novo = {ligada: tras, **{x.nome: f"{x.barra}{OUTRO}{x.nome.removeprefix(x.barra)}" if x.barra == o.viga.nome else x.nome + OUTRO for x in b.pecas}}
    da_viga = lambda barra: barra and barra + OUTRO  # noqa: E731
    g.pecas += [replace(x, nome=novo[x.nome], poligonos=[la.leva(v) for v in x.poligonos], barra=da_viga(x.barra)) for x in b.pecas]
    g.soldas += [replace(x, nome=f"Outro lado: {x.nome}", de=novo[x.de], na=novo[x.na], a=la.leva(x.a), b=la.leva(x.b), lado=x.lado @ la.r, media=lt._media_da_solda(o.viga))
                 for x in b.soldas]
    g.contatos += [(novo[x], novo[y]) for x, y in b.contatos]
    g.extremos += [replace(x, barra=da_viga(x.barra), origem=la.leva(x.origem), eixos=x.eixos @ la.r, aplicacao=la.leva(x.aplicacao), vao=o.vao) for x in b.extremos]
    n = len(g.parafusos)
    g.parafusos += [replace(x, nome=f"P{n + k}", centro=la.leva(x.centro), eixo=x.eixo @ la.r, pecas=tuple(novo[q] for q in x.pecas)) for k, x in enumerate(b.parafusos, 1)]


def _chegar(p: Parametros, g: Ligacao, c: _Chega, mesa: str, extremo: dict) -> None:
    """A barra que chega à mesa `mesa` da outra, com a chapa de topo e os parafusos."""
    if p.portico.parafusada:
        _chapas_de_ligacao(p, g, limites_da_chapa(p, c), _largura(p, c), (CHAPA_DE_TOPO,), (c.xf + p.t_chapa / 2000,))
        g.contatos.append((mesa, CHAPA_DE_TOPO))
        lt._parafusos(p.furos, g, np.zeros(3), Y, Z, -X, (CHAPA_DE_TOPO, mesa))
    g.encontro = (c.barra.nome, CHAPA_DE_TOPO if p.portico.parafusada else mesa)
    _barra_que_chega(p, g, c, g.encontro[1], extremo)


def _largura(p: Parametros, *barras: _Chega) -> float:
    """m, das chapas de ligação: a mesa mais larga do que chega e as sobras."""
    return max(*(b for x in barras for b, _ in _mesas(x.barra.secao)), *(_secao_da_misula(p.portico, x.barra.secao, k)[0] for x in barras for k in _lados(p.portico))) + 2 * p.sobra_lat / 1000


def montar(p: Parametros, g: Ligacao) -> None:
    _conferir(p)
    if p.outra is not None:
        _conferir_os_dois_lados(p)
    q, (fi, _, gira) = p.portico, angulos(p)
    distancia = (p.distancia or 0.0) / 1000
    c = barra_na_chapa(p)
    if p.tipo == lt.CUMEEIRA or q.chapa == DIAGONAL:
        d = outra_na_chapa(p)
        lim, t = limites_da_chapa(p, c, d), p.t_chapa / 1000
        nomes = (CHAPA_DE_TOPO, f"{CHAPA_DE_TOPO}{OUTRO}") if q.parafusada else (CHAPA_DO_CANTO,)
        _chapas_de_ligacao(p, g, lim, _largura(p, c, d), nomes, (t / 2, -t / 2) if q.parafusada else (0.0,))
        g.encontro = (c.barra.nome, nomes[0])
        _barra_que_chega(p, g, c, nomes[0], {"aplicacao": c.no_centroide(distancia), "esforcos": dict(p.casos)})
        la = Ligacao(pecas=[replace(x, poligonos=[v @ VIRA for v in x.poligonos]) for x in g.pecas if x.nome == nomes[-1]])
        _barra_que_chega(p, la, d, nomes[-1], {"preso": True}, "Outro lado: ")
        _juntar(g, la, VIRA, {nomes[-1]})
        if q.parafusada:
            g.contatos.append(nomes)
            lt._parafusos(p.furos, g, np.zeros(3), Y, Z, -X, nomes)
        _girar(g, gira)
        return
    porta = _porta(p)
    lim, mesa = limites_da_chapa(p, c), f"{porta.nome} {lt.MESAS_DO_PILAR[0]}"
    la = do_outro_lado(p) if p.outra is not None else None
    pontas = _barra_portante(p, g, porta, c, lim if q.parafusada else bordas(p, c), la)
    deitada = q.chapa == HORIZONTAL
    _chegar(p, g, c, mesa, {"preso": True} if deitada else {"aplicacao": c.no_centroide(distancia), "esforcos": dict(p.casos)})
    if not deitada:
        g.extremos += pontas
        if la is not None:
            _montar_o_outro_lado(p, g, la)
        _girar(g, gira)
        return
    # a viga passa por cima: o eixo dela é o −Z daqui, e os esforços entram sobre a face de dentro do pilar
    r, z = _Recebe(porta), c.z(c.xf, _fora(c.barra.secao)[3]) - distancia
    cima, dentro = r.eixos
    g.extremos.append(lm.Extremo(porta.nome, pontas[0].origem, np.array([-cima, -Y, -dentro]), False, r.meio(z) * X + z * Z + r.ate_o_centroide, dict(p.casos),
                                segue=lt.segura_o_empenamento(p.tipo, porta.secao)))
    _levar(g, np.array([math.sin(fi) * X - math.cos(fi) * Z, -Y, -math.cos(fi) * X - math.sin(fi) * Z]))


VIRA = np.diag([-1.0, -1.0, 1.0])


def _levar(g: Ligacao, r: np.ndarray) -> None:
    """Gira a ligação: as linhas de `r` são as posições novas de X, Y e Z."""
    for x in g.pecas:
        x.poligonos = [v @ r for v in x.poligonos]
    for x in g.soldas:
        x.a, x.b, x.lado = x.a @ r, x.b @ r, x.lado @ r
    for x in g.parafusos:
        x.centro, x.eixo = x.centro @ r, x.eixo @ r
    for x in g.extremos:
        x.origem, x.eixos = x.origem @ r, x.eixos @ r
        x.aplicacao = None if x.aplicacao is None else x.aplicacao @ r


def _girar(g: Ligacao, a: float) -> None:
    if abs(a) > 1e-9:
        _levar(g, np.array([math.cos(a) * X + math.sin(a) * Z, Y, -math.sin(a) * X + math.cos(a) * Z]))


def _juntar(g: Ligacao, la: Ligacao, r: np.ndarray, ja_ha: set[str]) -> None:
    la.pecas = [x for x in la.pecas if x.nome not in ja_ha]
    _levar(la, r)
    g.pecas += la.pecas
    g.soldas += la.soldas
    g.extremos += la.extremos


def partes_da_misula(g: Ligacao, barra: str = "") -> list[str]:
    """As mesas e almas de mísula; com `barra`, só as dela, que é uma peça cortada de um perfil."""
    return [x.nome for x in g.pecas if x.nome.removeprefix("Outro lado: ").startswith(f"{MISULA}, ") and (not barra or x.barra == barra)]


def soldas_fora_do_filete(g: Ligacao) -> list[str]:
    """As soldas cuja garganta não é a teórica do filete: o ângulo entre a peça e a face em que ela encosta sai de 60° a 120° do lado do cordão."""
    return [s.nome for s in g.soldas if not lm.FILETE_DE - 0.5 <= lm.canto(g, s).diedro <= lm.FILETE_ATE + 0.5]


# ------------------------------------------------------------------------------------------------ medidas usuais
def sugerir(tipo: str, viga: Barra, pilar: Barra | None = None, portico: Portico | None = None, mesa_de_baixo: bool = False) -> Parametros:
    """Ponto de partida: chapa, furos e soldas como na chapa de topo e, na mísula, a altura que sai do próprio perfil. Não é dimensionamento."""
    q = replace(portico) if portico else Portico(**({} if tipo == lt.JOELHO else {"angulo": -INCLINACAO_USUAL, "chapa": DIAGONAL}))
    deitada = tipo == lt.JOELHO and q.chapa == HORIZONTAL
    so = Parametros(tipo=tipo, viga=viga, pilar=pilar, portico=q, mesa_de_baixo=mesa_de_baixo and tipo == lt.JOELHO and bool(pilar.secao.mesas))
    chega, porta = _pilar_que_chega(so) if deitada else viga, _porta(so) if tipo == lt.JOELHO and q.chapa != DIAGONAL else None
    base = lt.sugerir(lt.TOPO, chega, porta) if porta else lt.sugerir(lt.EMENDA_TOPO, viga)
    p = replace(base, tipo=tipo, viga=viga, pilar=pilar if tipo == lt.JOELHO else None, apoio=lt.MESA, portico=q, distancia=None, mesa_de_baixo=so.mesa_de_baixo)
    if q.misula == CORTADA and pf.medidas_do_variavel(chega.secao.nome):
        q.misula = NENHUMA                                  # a própria barra cresce até o nó
    s, cinco = chega.secao, lambda v: 5.0 * math.floor(v / 5 + 1e-9)
    de, ks = q.misula_perfil or s, _lados(replace(q, misula=SOLDADA, misula_lado=EMBAIXO if deitada else q.misula_lado))
    mesa, grossa, outra = max(_do_lado(s, k)[0] for k in ks), max(_do_lado(s, k)[1] for k in ks), max(_do_lado(de, -k)[1] for k in ks)
    tf = max(t for _, t in _mesas(s))
    if tipo == lt.JOELHO and q.chapa == DIAGONAL:           # a mesa chega inclinada: a mesma força pede mais solda
        p.solda_mesa = max(5.0, float(round(1000 * tf))) / 2 ** 0.5
    q.misula_h = cinco(1000 * (de.h - outra - de.raio)) if q.misula == CORTADA else cinco(1000 * s.h)
    if tipo == lt.CUMEEIRA:
        q.misula_h = cinco(0.6 * q.misula_h)
    q.misula_l = 3 * q.misula_h
    q.misula_b, q.misula_tf, q.misula_tw = 1000 * mesa, lt._chapa(1000 * grossa), lt._chapa(max(1000 * s.tw, 6.3))
    if deitada:
        q.misula_lado = EMBAIXO                             # o pé da viga, no sistema da chapa, é o lado de dentro do pórtico
    if q.enrijecedor_viga:
        q.enrijecedor_viga = lt._chapa(0.8 * q.misula_tf)
    if q.nervura:
        q.nervura = lt._chapa(1000 * s.tw)
    if porta is None:
        p.enrijecedores = 0.0
    else:
        q.tampa = q.tampa and lt._chapa(max(6.3, 1000 * tf if q.fim == INCLINADO else 0.8 * 1000 * tf))
    if not q.parafusada:
        p.furos, p.sobra_sup, p.sobra_inf, p.t_chapa = replace(p.furos, posicoes=[]), 10.0, 10.0, lt._chapa(1000 * tf)
        return p
    furar(p)
    return p


def sugerir_outra(p: Parametros, viga: Barra | None = None, desnivel: float = 0.0, angulo: float | None = None, portico: Portico | None = None) -> Parametros:
    """`p` com a viga da outra mesa do pilar (AS.4k), no `angulo` dela, em graus, e com o topo `desnivel` mm abaixo do desta. A ligação dela é a mesma quando a viga, o ângulo e o
    nível são os mesmos; senão, a usual da viga, com as escolhas de `portico` ou as desta. A fila de parafusos que bateria no enrijecedor da outra sai do lugar."""
    viga, q = viga or p.viga, p.portico
    angulo, casos = q.angulo if angulo is None else angulo, {c: (0.0,) * 6 for c in p.casos}
    p = replace(p, outra=None, furos=replace(p.furos, posicoes=list(p.furos.posicoes)))
    igual = (viga.secao, viga.cone, angulo, desnivel, p.pilar.cone, portico, p.pilar.secao.mesas) == (p.viga.secao, p.viga.cone, q.angulo, p.desnivel, 0.0, None, ())
    if igual:
        o = replace(p, viga=viga, distancia=None, portico=replace(q), furos=replace(p.furos, posicoes=list(p.furos.posicoes)))
    else:
        g = math.degrees(math.atan(p.pilar.cone))
        o = sugerir(p.tipo, viga, p.pilar, replace(portico or q, angulo=angulo + g, chapa=VERTICAL, fim=q.fim, tampa=q.tampa, diagonal=0.0, sobra_pilar=q.sobra_pilar), not p.mesa_de_baixo)
        o.mesa_de_baixo = False                             # a mesa da outra é a que sobra: quem diz é `do_outro_lado`
        o.portico.angulo, o.enrijecedores = angulo, p.enrijecedores and o.enrijecedores
    o.desnivel, o.casos = desnivel, casos
    p = replace(p, outra=o)
    livrar_dos_enrijecedores(p)
    return p


def livrar_dos_enrijecedores(p: Parametros, desta: bool = True, da_outra: bool = True) -> None:
    """Muda de lugar, 5 mm de cada vez, a fila de parafusos que bateria num enrijecedor, e a chapa cresce com ela quando preciso. `desta` e `da_outra`: em que lados."""
    la = do_outro_lado(p)
    pares = pares_de_enrijecedores(p, la)
    for q, c, alturas in ((p, barra_na_chapa(p), [(1000 * float(x.c[2]), x.t) for x in pares]), (p.outra, barra_na_chapa(la.p), [(1000 * float(la.traz(x.a)[2]), x.t) for x in pares])):
        if not (da_outra if q is p.outra else desta) or not q.portico.parafusada:
            continue
        d, um = q.furos.d, replace(la.p, furos=q.furos) if q is p.outra else p
        linhas, feitas = sorted({z for _, z in q.furos.posicoes}), {}
        mesas = [1000 * z for z in _mesas_na_chapa(um, c)] + [1000 * c.z(c.x0, v) for v in _fora(c.barra.secao)[:2]]
        for z in linhas:
            outras = [feitas.get(x, x) for x in linhas if x != z]
            feitas[z] = next((v for k in range(20) for v in (z + 5 * k, z - 5 * k) if lt._livre_de(v, d, alturas) and all(abs(v - x) >= 2.7 * d for x in outras)
                              and all((v - x) * (z - x) > 0 and abs(v - x) >= min(1.5 * d, abs(z - x)) for x in mesas)), z)
        if feitas and any(k != v for k, v in feitas.items()):
            baixo, cima = (1000 * v for v in limites_da_chapa(um, c))
            borda = 5 * round(1.75 * d / 5 + 0.49)
            q.sobra_sup += max(0.0, 5 * math.ceil((max(feitas.values()) + borda - cima) / 5))
            q.sobra_inf += max(0.0, 5 * math.ceil((baixo + borda - min(feitas.values())) / 5))
            q.furos.posicoes = [(y, feitas[z]) for y, z in q.furos.posicoes]


def furar(p: Parametros) -> None:
    """As filas de parafusos e a sobra de cima, para o diâmetro, as colunas e as medidas que estão em `p`."""
    q = p.portico
    deitada = p.tipo == lt.JOELHO and q.chapa == HORIZONTAL
    porta = p.tipo == lt.JOELHO and q.chapa != DIAGONAL
    d, ys = p.furos.d, sorted({y for y, _ in p.furos.posicoes})
    borda, entre = 5 * round(1.75 * d / 5 + 0.49), 5 * round(3 * d / 5 + 0.49)
    alem = q.fim == RETO and porta and not deitada and q.chapa == VERTICAL or bool(q.nervura) or (porta and q.fim == CONTINUA)
    p.sobra_sup, p.sobra_inf = (2 * borda + 10.0) if alem else 10.0, 10.0
    p.furos = replace(p.furos, posicoes=[(y, z) for z in _filas(p, d, borda, entre, alem) for y in ys])


def _filas(p: Parametros, d: float, borda: float, entre: float, alem: bool) -> list[float]:
    """mm: duas filas junto de cada mesa de fora e, quando a chapa sobra em cima, uma além dela; fora do lugar das outras mesas e dos enrijecedores."""
    q, c = p.portico, barra_na_chapa(p)
    lados = [c]
    if p.tipo == lt.CUMEEIRA or q.chapa == DIAGONAL:
        lados.append(outra_na_chapa(p))
    ocupadas, baixo, cima = [], -math.inf, math.inf
    for x in lados:
        b, a = (1000 * v for v in _mesas_na_chapa(p, x))
        baixo, cima = max(baixo, b), min(cima, a)
        s = x.barra.secao
        ocupadas += [(1000 * x.z(x.x0, v), 1000 * t) for v, t in zip(_fora(s)[:2], (_mesas(s)[0][1], _mesas(s)[1][1]))] + [(z, 1000 * max(t for _, t in _mesas(s))) for z in (b, a)]
    tan = max(abs(math.tan(v)) for x in lados for v in (x.fi, x.fi - math.atan(x.barra.cone)))
    folga = borda + 10 + 1.6 * d * tan                      # a mesa inclinada chega mais perto do parafuso
    zs = [5 * math.floor((cima - folga) / 5), 5 * math.ceil((baixo + folga) / 5)]
    for z in (zs[0] - entre, zs[1] + entre):
        if min(abs(z - v) for v in zs) >= entre - 1e-6 and all(abs(z - o) >= 0.9 * d + t / 2 + 2 + 1.6 * d * tan for o, t in ocupadas):
            zs.append(z)
    if len(zs) > 1 and abs(zs[0] - zs[1]) < 2.7 * d:
        zs = zs[:1]
    if alem:
        zs.append(5 * round((1000 * bordas(p, c)[1] + borda + 10) / 5))
    return sorted(zs)
