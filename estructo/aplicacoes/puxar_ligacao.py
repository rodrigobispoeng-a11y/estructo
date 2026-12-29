"""Mudar a ligação metálica no próprio desenho (MET.36, pedido do Eng. Rodrigo de 26/12/2026): as alças que se puxam, as cotas que se digitam e a
contagem de parafusos da peça clicada. Sem Qt.

Nada aqui conhece a geometria de cada macro: a alça sai de gerar a ligação outra vez com o parâmetro um pouco maior e ver que lado da chapa andou, para
onde e quanto. A macro nova só precisa dizer em `PUXAVEIS` que parâmetros se puxam. Tudo devolve parâmetros; quem os leva ao modelo é a tela, pelo
comando de sempre (`ligacoes_modelo.lancar`).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco.fabricacao import PARAFUSOS
from estructo.geometria.ligacoes_metalicas import Feito, _borda, gerar
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

PASSO = 5.0                      # mm: a alça anda de 5 em 5; o valor digitado é exato
_PROVA = 10.0                    # mm, a mudança que mostra o que o parâmetro mexe
_PARADO = 0.9                    # mm: menos que isto é arredondamento da macro
DO_FIM = "posicao_fim"           # a cota do outro lado: muda a posição, medida da outra ponta da peça
_DO_TOPO = ("largura", "sobra_cima", "sobra_baixo")
_DO_PORTICO = ("sobra_cima", "sobra_baixo", "sobra_lado")

# na ordem: quando dois mexem no mesmo lado da chapa, a alça é do primeiro
PUXAVEIS = {lm.TOPO: _DO_TOPO, lm.EMENDA_TOPO: (*_DO_TOPO, "posicao"), lm.SIMPLES: ("largura", "altura"), lm.DUAS: ("largura", "altura"), lm.TAMPA: ("sobra",), lm.CANTONEIRAS: ("altura",), lm.BASE: ("largura", "comprimento"),
            lm.TALAS: ("largura", "altura", "na_mesa", "colunas", "posicao"), lm.NO: ("largura", "altura", "quantidade", "cobre"),
            lm.ENRIJECEDORES: ("largura", "altura", "posicao"), lm.JOELHO: _DO_PORTICO, lm.CUMEEIRA: _DO_PORTICO,
            lm.MESAS: ("largura_cima", "largura_baixo", "comprimento", "largura", "altura"), lm.EM_VOLTA: ("solda_primeira", "solda_segunda"),
            lm.REFORCO: ("alem_cima", "alem_baixo")}              # a largura vai de mesa a mesa do pilar
_CHAPA_SIMPLES = (lm.SIMPLES, lm.DUAS)
NA_ALMA = (*_CHAPA_SIMPLES, lm.CANTONEIRAS)                         # as linhas se contam na altura da chapa, livre na alma
NA_ALTURA = {"sobra_cima", "sobra_baixo", "altura"}           # mudam a altura em que cabem as linhas de parafusos
CONTAGENS = {lm.TOPO: ("linhas", "colunas"), lm.EMENDA_TOPO: ("linhas", "colunas"), lm.SIMPLES: ("linhas", "colunas"), lm.DUAS: ("linhas", "colunas"), lm.CANTONEIRAS: ("linhas",), lm.JOELHO: ("linhas",),
             lm.CUMEEIRA: ("linhas",), lm.BASE: ("na_largura", "no_comprimento"), lm.NO: ("quantidade",), lm.MESAS: ("na_mesa", "linhas"),
             lm.CRUZAMENTO: ("na_primeira", "na_segunda"), lm.EM_VOLTA: ("quantidade",)}
ROTULOS = {"linhas": "Linhas", "colunas": "Colunas", "na_mesa": "Na mesa", "na_largura": "Na largura", "no_comprimento": "No comprimento",
           "quantidade": "Por barra"}


@dataclass(frozen=True)
class Alca:
    ponto: tuple                 # m, no edifício
    direcao: tuple               # unitária, para onde o valor cresce
    chave: str
    valor: float
    ganho: float                 # quanto o parâmetro cresce por mm puxado
    rotulo: str
    inteiro: bool = False

    def puxada(self, mm: float) -> float:
        """O valor com a alça `mm` adiante de onde estava."""
        v = self.valor + mm * self.ganho
        return float(round(v)) if self.inteiro else PASSO * round(v / PASSO)


@dataclass(frozen=True)
class Medida:
    a: tuple                     # m, os dois pontos medidos
    b: tuple
    fora: tuple                  # m, de a e b à linha de cota
    valor: float                 # mm
    rotulo: str
    chave: str = ""              # vazia: só informa
    indice: int = -1             # em `passos`: qual dos vãos
    vaos: tuple = ()             # os vãos de `passos`; em `posicao_fim`, o comprimento da peça
    outra: tuple = ()            # para onde afastar a cota se `fora` está de topo na vista


@dataclass(frozen=True)
class Contagem:
    chave: str
    rotulo: str
    valor: int
    opcoes: tuple                # os valores em ordem


@dataclass
class Edicao:
    """O que se pode mudar no desenho pela peça clicada."""
    peca: str                    # a chave dela na macro
    parametros: dict
    feito: Feito
    alcas: list = field(default_factory=list)
    medidas: list = field(default_factory=list)
    contagens: list = field(default_factory=list)


def feito_com(edificio, x: lm.LigacaoMetalica, parametros: dict) -> Feito:
    return gerar(edificio, replace(copy.copy(x), parametros=dict(parametros)))


def atual(tipo: str, parametros: dict, feito: Feito, chave: str) -> float | None:
    """O valor que vale: o dado ou o que a macro escolheu."""
    v = parametros.get(chave)
    if v in (None, "", 0) and next(p for p in lm.PARAMETROS[tipo] if p.chave == chave).automatico:
        v = feito.auto.get(chave)
    return float(v) if v not in (None, "") else None


def abrir(edificio, x: lm.LigacaoMetalica, parametros: dict, peca: str) -> Edicao | None:
    """As alças e as cotas da chapa ou do grupo de parafusos `peca`; None na peça que não tem nenhuma."""
    try:
        v = lm.conferir(x.tipo, parametros)
        feito = feito_com(edificio, x, v)
    except LigacaoInvalida:
        return None
    ed = completar(edificio, x, Edicao(peca, v, feito))
    return ed if ed.alcas or ed.medidas or ed.contagens else None


def completar(edificio, x: lm.LigacaoMetalica, ed: Edicao) -> Edicao:
    """As alças, as cotas e as contagens da peça de `ed`."""
    peca, feito = ed.peca, ed.feito
    if peca in feito.chapas and peca.startswith("M") and x.tipo in (*lm.DE_PORTICO, lm.VIGA_SOLDADA):
        ed.peca = da_alma = peca.replace("MM", "MA", 1)      # a mesa da mísula se mede pela alma dela
        if da_alma in feito.chapas:
            _da_misula(edificio, x, ed)
    elif peca in feito.chapas:
        quadro = _Quadro(face(feito.chapas[peca]), inclinada=_inclinada(ed))
        ed.alcas = _alcas(edificio, x, ed, quadro)
        ed.medidas = _das_alcas(ed, quadro) + _da_posicao(x, ed, quadro)
    elif peca in feito.parafusos:
        ed.medidas = _dos_parafusos(x.tipo, ed)
        ed.contagens = _contagens(x.tipo, ed)
    if peca in feito.chapas and (len(feito.parafusos) == 1 or x.tipo == lm.CANTONEIRAS and feito.parafusos) and not ed.contagens:      # puxando a chapa, veem-se as linhas mudar
        ed.contagens = _contagens(x.tipo, replace(ed, peca=next(iter(feito.parafusos))))
    return ed


# --- a cantoneira, por uma das abas ---------------------------------------------------------------------------------------
def abas(chapa) -> list:
    """MET.28j: as duas abas do pedaço de cantoneira, cada uma como chapa a prumo: a da alma da viga e a do apoio; vazia nas outras peças."""
    if not chapa.perfil or pf.perfil(chapa.perfil).forma != "L":
        return []
    n = np.array(chapa.normal)
    sobe = n if n[2] >= 0 else -n
    (x0, x1), (y0, y1) = ((min(q), max(q)) for q in zip(*chapa.contorno))
    t, meia, saida = pf.perfil(chapa.perfil).tw / 1000, chapa.espessura / 2000, []
    for u, (a, b), v, quina in ((chapa.u, (x0, x1), chapa.v, y0), (chapa.v, (y0, y1), chapa.u, x0)):
        saida.append(replace(chapa, origem=_t(np.array(chapa.origem) + (quina + t / 2) * np.array(v)), u=u, v=_t(sobe), perfil="", espessura=1000 * t,
                             contorno=[(a, -meia), (b, -meia), (b, meia), (a, meia)]))
    return saida


def face(chapa):
    """O que se puxa e se cota: a própria chapa; na cantoneira, que se vê de ponta no plano dela, a aba da alma da viga."""
    return next(iter(abas(chapa)), chapa)


def _faces(feito: Feito) -> list:
    """As das chapas todas. As abas do apoio das duas cantoneiras são uma face só: os parafusos dela ficam dos dois lados da viga."""
    saida, no_apoio = [], []
    for c in feito.chapas.values():
        da_alma, do_apoio = abas(c) or (c, None)
        saida.append(da_alma)
        if do_apoio is None:
            continue
        for k, q in enumerate(no_apoio):
            u, v, p = (np.array(do_apoio.ponto(*r)) for r in do_apoio.contorno[:3])
            if abs(q.no_plano(p)[2]) < 0.001 and abs(float(np.array(q.normal) @ np.array(do_apoio.normal))) > 0.9999:
                xs = [x for x, _y in q.contorno] + [q.no_plano(r)[0] for r in (u, v)]
                ys = [y for _x, y in q.contorno]
                no_apoio[k] = replace(q, contorno=[(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))])
                break
        else:
            no_apoio.append(do_apoio)
    return saida + no_apoio


# --- a chapa no plano dela ------------------------------------------------------------------------------------------------
class _Quadro:
    """O retângulo da chapa em mm: lado (eixo 0 ou 1, sentido −1 ou 1) → até onde vai.

    Na chapa simples inclinada com a viga, as bordas de cima e de baixo sobem `tg` por mm: a altura se conta a prumo, a partir delas."""

    def __init__(self, chapa, eixos=None, inclinada: bool = False) -> None:
        self.o, u, v = eixos or (np.array(chapa.origem), np.array(chapa.u), np.array(chapa.v))
        self.eixos = (u, v)
        base = np.array(chapa.origem)
        self.pontos = np.array([base + a * np.array(chapa.u) + b * np.array(chapa.v) for a, b in chapa.contorno])
        self.uv = np.column_stack([(self.pontos - self.o) @ e * 1000 for e in self.eixos])
        self.alto, self.tg = float(self.uv[:, 1].max()), 0.0
        if inclinada:                                        # a borda que sai do lado soldado, que não tem chanfro
            esquerda = self.uv[:, 0].min()
            self.tg = next((float((q[1] - p[1]) / (q[0] - p[0])) for p, q in zip(self.uv, np.roll(self.uv, -1, 0))
                            if min(p[0], q[0]) - esquerda < 0.1 and abs(q[0] - p[0]) > 1.0), 0.0)
            self.uv[:, 1] -= self.tg * self.uv[:, 0]
        self.min, self.max = self.uv.min(0), self.uv.max(0)
        self.centro = self.pontos.mean(0)

    def lado(self, eixo: int, sentido: int) -> float:
        return float((self.max if sentido > 0 else self.min)[eixo])

    def no_lado(self, eixo: int, sentido: int) -> np.ndarray:
        """O meio dos vértices que estão neste lado, em (u, v)."""
        nele = self.uv[np.abs(self.uv[:, eixo] - self.lado(eixo, sentido)) < 1.0]
        return (nele.min(0) + nele.max(0)) / 2

    def ponto(self, uv) -> tuple:
        return self.a_prumo(uv[0], uv[1] + self.tg * uv[0])

    def a_prumo(self, u: float, v: float) -> tuple:
        return _t(self.o + (u * self.eixos[0] + v * self.eixos[1]) / 1000)


def _inclinada(ed: Edicao) -> bool:
    return bool(ed.parametros.get("inclinada"))


LADOS = ((1, 1), (1, -1), (0, 1), (0, -1))


def _alcas(edificio, x, ed: Edicao, quadro: _Quadro) -> list[Alca]:
    vale, saida, ocupados = lm.valendo(x.tipo, ed.parametros), [], set()
    if x.tipo in lm.DE_PORTICO and not ed.peca.startswith("CH"):
        return []                                            # os enrijecedores e a tampa seguem os perfis
    for chave in PUXAVEIS.get(x.tipo, ()):
        v0 = atual(x.tipo, ed.parametros, ed.feito, chave) if chave in vale else None
        if v0 is None or chave == "posicao" and len(x.pecas) > 1:
            continue
        p = next(q for q in lm.PARAMETROS[x.tipo] if q.chave == chave)
        for prova in ((1, -1) if p.inteiro else (_PROVA, -_PROVA)):
            try:
                outro = feito_com(edificio, x, {**ed.parametros, chave: (int(v0) if p.inteiro else v0) + prova}).chapas.get(ed.peca)
            except LigacaoInvalida:
                continue
            if outro is not None:
                break
        else:
            continue
        novo = _Quadro(face(outro), (quadro.o, *quadro.eixos), _inclinada(ed))
        if chave == "posicao":
            anda = (novo.centro - quadro.centro) * 1000 / prova
            if ed.feito.corre:                               # na altura variável o meio da chapa sai do eixo, e a posição se mede nele
                anda = float(anda @ ed.feito.corre[0][2]) * ed.feito.corre[0][2]
            if np.linalg.norm(anda) > 0.09:
                saida.append(Alca(_t(quadro.centro), _t(anda / np.linalg.norm(anda)), chave, v0, 1 / float(np.linalg.norm(anda)), p.rotulo))
            continue
        for eixo, sentido in LADOS:
            anda = sentido * (novo.lado(eixo, sentido) - quadro.lado(eixo, sentido))
            if abs(anda) < _PARADO or anda * prova < 0 or (eixo, sentido) in ocupados:
                continue
            ocupados.add((eixo, sentido))
            ganho = prova / anda if p.inteiro else _redondo(prova / anda)
            saida.append(Alca(quadro.ponto(quadro.no_lado(eixo, sentido)), _t(sentido * quadro.eixos[eixo]), chave, v0, ganho, p.rotulo, p.inteiro))
        if not p.inteiro and len(dela := [a for a in saida if a.chave == chave]) == 2:
            # os dois lados andam: a medida cresce o dobro do que se puxa, também junto de um limite, em que um lado anda mais que o outro na prova
            saida[-2:] = [replace(a, ganho=2.0) for a in dela]
    return saida


def _da_misula(edificio, x, ed: Edicao) -> None:
    """A altura e o comprimento da mísula, cada um pelo canto da alma que mais anda com ele."""
    antes = _Quadro(ed.feito.chapas[ed.peca])
    for chave in ("misula_h", "misula_l"):
        v0 = atual(x.tipo, ed.parametros, ed.feito, chave)
        for prova in (_PROVA, -_PROVA):
            try:
                depois = _Quadro(feito_com(edificio, x, {**ed.parametros, chave: v0 + prova}).chapas[ed.peca])
            except (LigacaoInvalida, KeyError):
                continue
            if len(depois.pontos) == len(antes.pontos):
                break
        else:
            continue
        anda = (depois.pontos - antes.pontos) / prova * 1000
        k = int(np.argmax(np.linalg.norm(anda, axis=1)))
        d = anda[k] / np.linalg.norm(anda[k])
        ganho, ponto = _redondo(1 / float(np.linalg.norm(anda[k]))), antes.pontos[k]
        a = ponto - d * v0 / ganho / 1000
        fora = np.cross(np.cross(antes.eixos[0], antes.eixos[1]), d)
        if float(((a + ponto) / 2 - antes.centro) @ fora) < 0:
            fora = -fora
        rotulo = next(q.rotulo for q in lm.PARAMETROS[x.tipo] if q.chave == chave)
        ed.alcas.append(Alca(_t(ponto), _t(d), chave, v0, ganho, rotulo))
        ed.medidas.append(Medida(_t(a), _t(ponto), _t(fora), v0, rotulo, chave))


def _t(p) -> tuple:
    return tuple(float(c) for c in p)


def _redondo(ganho: float) -> float:
    """Sem o meio milímetro que a macro arredonda."""
    return float(round(ganho)) if abs(ganho - round(ganho)) < 0.06 and round(ganho) else ganho


def _das_alcas(ed: Edicao, quadro: _Quadro) -> list[Medida]:
    """Uma cota por parâmetro, com o que falta para fechar o lado da chapa."""
    saida, por_eixo, vistas = [], {0: [], 1: []}, set()
    for a in ed.alcas:
        if a.inteiro or a.chave == "posicao" or a.chave in vistas:
            continue
        vistas.add(a.chave)
        eixo, sentido = next((e, s) for e, s in LADOS if float(np.array(a.direcao) @ quadro.eixos[e]) * s > 0.99)
        fim = quadro.lado(eixo, sentido) + (quadro.tg * quadro.min[0] if eixo else 0.0)        # a altura se cota do lado de u menor
        por_eixo[eixo].append((*sorted((fim, fim - sentido * a.valor / a.ganho * (2 if abs(a.ganho - 2) < 0.01 else 1))), a))
    for eixo, trechos in por_eixo.items():
        trechos.sort(key=lambda t: t[:2])
        for a, b, x in trechos:
            saida.append(_cota(quadro, eixo, a, b, x.valor, x.rotulo, x.chave))
        for (_a, b, _x), (c, _d, _y) in zip(trechos, trechos[1:]):
            if c - b > 1.0:                                   # a altura do perfil
                saida.append(_cota(quadro, eixo, b, c, c - b, "Entre as sobras"))
    return saida


def _da_posicao(x, ed: Edicao, quadro: _Quadro) -> list[Medida]:
    """Do começo da peça ao enrijecedor ou à emenda, e dali ao fim, ao longo da mesa; entre os enrijecedores repetidos, o espaçamento (MET.36c)."""
    if len(x.pecas) != 1 or not ed.feito.corre:
        return []
    trechos, inicio, eixo, comprimento = min(ed.feito.corre, key=lambda r: float(np.linalg.norm(np.cross(quadro.centro - r[1], r[2]))))
    q, s = trechos[0], atual(x.tipo, ed.parametros, ed.feito, "posicao")
    borda = q.origem + float((inicio - q.origem) @ eixo) * eixo + min(c[1] for c in (*q.secao, *q.secao1)) * q.R[:, 2]
    fora, outra, fim = _t(-q.R[:, 2]), _t(-q.R[:, 1]), 1000 * comprimento

    def cota(a, b, rotulo, chave, vaos=()):
        return Medida(_t(borda + a / 1000 * eixo), _t(borda + b / 1000 * eixo), fora, b - a, rotulo, chave, vaos=vaos, outra=outra)
    ultimo, saida = s, []
    if x.tipo == lm.ENRIJECEDORES and ed.parametros["quantidade"] > 1:
        passo = float(ed.parametros["passo"])
        ultimo = s + (ed.parametros["quantidade"] - 1) * passo
        saida.append(cota(s, s + passo, "Entre os enrijecedores", "passo"))
    return [m for m in (cota(0.0, s, "Do começo da peça", "posicao"), *saida, cota(ultimo, fim, "Até o fim da peça", DO_FIM, (fim - (ultimo - s),))) if m.valor > 0.5]


def _cota(quadro: _Quadro, eixo: int, a: float, b: float, valor: float, rotulo: str, chave: str = "", indice: int = -1, vaos: tuple = ()) -> Medida:
    """Ao lado da chapa, a prumo: a que corre em v fica do lado de u menor, e a que corre em u, em cima."""
    borda = quadro.min[0] if eixo else quadro.alto
    pa, pb = ((borda, a), (borda, b)) if eixo else ((a, borda), (b, borda))
    fora = -quadro.eixos[0] if eixo else quadro.eixos[1]
    return Medida(quadro.a_prumo(*pa), quadro.a_prumo(*pb), _t(fora), float(valor), rotulo, chave, indice, vaos)


def _cota_da_borda(quadro: _Quadro, furo, sentido: int, distancia: float, rotulo: str, chave: str) -> Medida:
    """Na chapa inclinada, a borda mede-se perpendicular a ela; os pontos andam ao longo dela até sair da chapa."""
    cos = 1 / math.hypot(1.0, quadro.tg)
    ao_longo, normal = np.array((cos, quadro.tg * cos)), sentido * np.array((-quadro.tg * cos, cos))
    a, b = np.array(furo, dtype=float), np.array(furo) + distancia * normal
    anda = (max(a[0], b[0]) - quadro.min[0]) / cos * ao_longo
    return Medida(quadro.a_prumo(*(a - anda)), quadro.a_prumo(*(b - anda)), _t(-ao_longo[0] * quadro.eixos[0] - ao_longo[1] * quadro.eixos[1]), float(distancia), rotulo, chave)


# --- os parafusos ---------------------------------------------------------------------------------------------------------
_NAS_LINHAS = (lm.TOPO, lm.EMENDA_TOPO, *NA_ALMA, *lm.DE_PORTICO)


def _dos_parafusos(tipo: str, ed: Edicao) -> list[Medida]:
    chapa = chapa_dos_parafusos(ed)
    if chapa is None or tipo == lm.NO:
        return []
    q = _Quadro(chapa, inclinada=_inclinada(ed))
    furos = (np.array(ed.feito.parafusos[ed.peca].lugares) - q.o) * 1000
    niveis = [_niveis(furos @ e) for e in q.eixos]
    v, saida = ed.parametros, []
    cos = 1 / math.hypot(1.0, q.tg)
    uv = np.column_stack([furos @ e for e in q.eixos])
    da_borda = uv[:, 1] - q.tg * uv[:, 0]                    # as linhas são horizontais: o furo mais perto da borda inclinada está numa das colunas

    def valor(chave):
        return atual(tipo, v, ed.feito, chave)

    def cota(eixo, a, b, chave, rotulo, indice=-1, vaos=()):
        """Só se edita o que o parâmetro mede mesmo; o resto informa."""
        mede = chave == "passos" or chave and valor(chave) is not None and abs(valor(chave) - (b - a)) < 0.6
        saida.append(_cota(q, eixo, a, b, b - a, rotulo, chave if mede else "", indice, vaos))
    linhas = 1
    # os furos que a viga do outro lado da alma de apoio já abriu são do grupo dela: aqui faltam linhas, e a distância só informa
    faltam = tipo == lm.CANTONEIRAS and len(niveis[1]) != valor("linhas")
    if tipo in lm.DE_PORTICO and valor("gabarito") is not None and len(niveis[1]) == 2 and abs(niveis[1][1] - niveis[1][0] - valor("gabarito")) < 0.6 < len(niveis[0]):
        linhas = 0
    for eixo, xs in enumerate(niveis):
        vaos = [b - a for a, b in zip(xs, xs[1:])]
        if tipo in _NAS_LINHAS and eixo == linhas:
            # a macro conta as linhas da borda de cima para baixo
            em_cima = q.max[eixo] - xs[-1] if not q.tg else (q.max[1] - da_borda.max()) * cos
            de_cima = abs(em_cima - (valor("borda") or 0.0)) < 0.6
            ordem = tuple(round(x, 1) for x in (reversed(vaos) if de_cima else vaos))
            for k, (a, b) in enumerate(zip(xs, xs[1:])):
                cota(eixo, a, b, "" if faltam else "passos", "Entre as linhas", len(vaos) - 1 - k if de_cima else k, ordem)
            if q.tg:
                k, d = (int(da_borda.argmax()), em_cima) if de_cima else (int(da_borda.argmin()), (da_borda.min() - q.min[1]) * cos)
                saida.append(_cota_da_borda(q, uv[k], 1 if de_cima else -1, d, "Da borda ao furo", "borda" if de_cima else ""))
            else:
                cota(eixo, *((xs[-1], q.max[eixo]) if de_cima else (q.min[eixo], xs[0])), "borda", "Da borda ao furo")
        elif tipo in _NAS_LINHAS:
            meio = (len(vaos) - 1) / 2
            for k, (a, b) in enumerate(zip(xs, xs[1:])):
                cota(eixo, a, b, "entre_colunas" if tipo == lm.CANTONEIRAS else "passo_colunas" if tipo in _CHAPA_SIMPLES or k != meio else "gabarito", "Entre as colunas")
            if tipo == lm.CANTONEIRAS and not vaos:           # na aba da alma, a partir do apoio
                cota(eixo, q.min[eixo], xs[0], *(("", "Da quina ao furo") if ed.peca.startswith("PA") else ("furo_na_viga", "Do apoio ao furo")))
            if tipo in _CHAPA_SIMPLES:
                cota(eixo, xs[-1], q.max[eixo], "borda_h", "À borda, no comprimento")
        else:
            entre = {lm.BASE: ("passo_x", "passo_y")}.get(tipo, ("passo", "gabarito" if ed.peca.startswith("PM") else "passo"))[eixo]
            for a, b in zip(xs, xs[1:]):
                cota(eixo, a, b, entre, "Entre furos")
            if tipo == lm.BASE or eixo == 0:
                cota(eixo, xs[-1], q.max[eixo], "borda", "Do furo à borda")
    return [m for m in saida if m.valor > 0.5]


def chapa_dos_parafusos(ed: Edicao):
    """A chapa que os parafusos furam: a de plano mais perto deles, com a normal na direção deles."""
    g = ed.feito.parafusos.get(ed.peca)
    if g is None:
        return None
    meio, d = np.mean(g.lugares, axis=0), np.array(g.direcao)
    chapas = [c for c in _faces(ed.feito) if abs(float(np.array(c.normal) @ d)) > 0.99 and _dentro(_Quadro(c, inclinada=_inclinada(ed)), meio)]
    return min(chapas, key=lambda c: abs(float((meio - np.array(c.origem)) @ d)), default=None)


def rodas(g) -> list[list[tuple]]:
    """O sextavado de cada parafuso do grupo, no lugar dele, para a prévia."""
    d = np.array(g.direcao)
    a = np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0))
    a /= np.linalg.norm(a)
    b, raio = np.cross(d, a), 0.866 * PARAFUSOS[g.diametro][0] / 1000
    volta = [raio * (math.cos(t) * a + math.sin(t) * b) for t in (k * math.pi / 3 for k in range(6))]
    return [[_t(np.array(q) + v) for v in volta] for q in g.lugares]


def _dentro(q: _Quadro, ponto) -> bool:
    uv = [float((ponto - q.o) @ e) * 1000 for e in q.eixos]
    uv[1] -= q.tg * uv[0]
    return all(a - 1 <= c <= b + 1 for a, c, b in zip(q.min, uv, q.max))


def _niveis(xs) -> list[float]:
    saida: list[float] = []
    for x in sorted(map(float, xs)):
        if not saida or x - saida[-1] > 1.0:
            saida.append(x)
    return saida


def _contagens(tipo: str, ed: Edicao) -> list[Contagem]:
    chaves = CONTAGENS.get(tipo, ())
    if tipo == lm.TALAS:
        chaves = ("na_mesa",) if ed.peca.startswith("PM") else ("linhas", "colunas")
    vale, saida = lm.valendo(tipo, ed.parametros), []
    for chave in chaves:
        p, n = next(q for q in lm.PARAMETROS[tipo] if q.chave == chave), atual(tipo, ed.parametros, ed.feito, chave)
        if chave in vale and n is not None:
            saida.append(Contagem(chave, ROTULOS[chave], int(n), tuple(int(o) for o in p.opcoes) if p.opcoes else tuple(range(1, int(p.maximo) + 1))))
    return saida


def andada(a: Alca, valor: float) -> Alca:
    """A alça no lugar em que o valor novo a deixa."""
    mm = (valor - a.valor) / a.ganho
    return replace(a, ponto=_t(np.array(a.ponto) + mm / 1000 * np.array(a.direcao)), valor=valor)


# --- mudar ----------------------------------------------------------------------------------------------------------------
def _limitado(tipo: str, chave: str, valor: float):
    p = next(q for q in lm.PARAMETROS[tipo] if q.chave == chave)
    if p.opcoes:
        return str(int(valor))
    if p.inteiro:
        return int(min(max(valor, 1), p.maximo))
    return min(max(float(valor), p.minimo if p.minimo is not None else valor), p.maximo if p.maximo is not None else valor)


def mudar(edificio, x: lm.LigacaoMetalica, ed: Edicao, chave: str, valor: float, medida: Medida | None = None) -> Edicao:
    """A ligação com o valor novo, ainda sem alças (`completar`); `LigacaoInvalida` com o motivo do que não cabe. As linhas de parafusos acompanham a altura da chapa: as que a macro
    escolhe se refazem, e as que o usuário deu crescem ou diminuem do tanto que as da macro mudariam (D-3841)."""
    v = dict(ed.parametros)
    if chave == DO_FIM:
        chave, valor = "posicao", medida.vaos[0] - valor
        if valor < 0:
            raise LigacaoInvalida(f"a peça tem {medida.vaos[0]:.0f} mm até ali")
    if chave == "passos":
        vaos = list(medida.vaos)
        vaos[medida.indice] = float(valor)
        v.update(passos="; ".join(f"{a:g}".replace(".", ",") for a in vaos) if len(vaos) > 1 else f"{vaos[0]:g}".replace(".", ","), linhas=len(vaos) + 1)
        # sem altura dada, a chapa na alma cresce com as linhas, da borda usual; a que a macro diminuiu para caber fica
        if x.tipo not in NA_ALMA or v["altura"] is not None or ed.feito.auto["borda"] < _borda(PARAFUSOS[v["diametro"]][0]) - 0.5:
            v["borda"] = atual(x.tipo, v, ed.feito, "borda")
    else:
        v[chave] = _limitado(x.tipo, chave, valor)
        if chave == "linhas" and "passos" in v:
            v.update(passos=_espalhados(x.tipo, v, ed), borda=None if x.tipo not in NA_ALMA else v["borda"])
        elif chave in NA_ALTURA and "linhas" in v:
            return _com_as_linhas(edificio, x, ed, v)
    return _com(edificio, x, ed, v)


def _com(edificio, x, ed: Edicao, v: dict) -> Edicao:
    return Edicao(ed.peca, v, feito_com(edificio, x, v))


def _espalhados(tipo: str, v: dict, ed: Edicao) -> str:
    """Na chapa simples e na cantoneira de altura dada, as linhas se espalham nela em vez de passar da borda."""
    if tipo not in NA_ALMA or v["altura"] is None or v["linhas"] < 2:
        return ""
    borda, sobra = min(b for b in (v["borda"], ed.feito.auto.get("borda"), v["altura"] / 4) if b is not None), 0.0
    if _inclinada(ed):                                       # a altura é a prumo e a borda, perpendicular; entre as colunas a chapa sobe com a viga
        q = _Quadro(next(iter(ed.feito.chapas.values())), inclinada=True)
        us = [float((np.array(p) - q.o) @ q.eixos[0]) * 1000 for p in next(iter(ed.feito.parafusos.values())).lugares]
        borda, sobra = borda * math.hypot(1.0, q.tg), abs(q.tg) * (max(us) - min(us))
    return f"{int((v['altura'] - sobra - 2 * borda) / (v['linhas'] - 1))}"


def _com_as_linhas(edificio, x, ed: Edicao, v: dict) -> Edicao:
    com_passos = "passos" in v                               # nas talas o passo é um só, e as linhas dele se contam pela altura
    dadas = bool(v["linhas"] or com_passos and v["passos"] and (x.tipo not in NA_ALMA or ";" in v["passos"] or "*" in v["passos"]))
    if not dadas:
        return _com(edificio, x, ed, v)
    soltas = {"linhas": 0, **({"passos": ""} if com_passos else {}), **({} if x.tipo in NA_ALMA or not com_passos else {"borda": None})}
    antes = feito_com(edificio, x, {**ed.parametros, **soltas}).auto["linhas"]
    depois = feito_com(edificio, x, {**v, **soltas}).auto["linhas"]
    if antes == depois:
        try:
            return _com(edificio, x, ed, v)
        except LigacaoInvalida:                              # os furos dados não cabem mais
            pass
    n = int(atual(x.tipo, ed.parametros, ed.feito, "linhas")) + depois - antes
    novo = {**v, **soltas, "linhas": max(1, n)}
    if com_passos:
        novo["passos"] = _espalhados(x.tipo, novo, ed)
    try:
        return _com(edificio, x, ed, novo)
    except LigacaoInvalida:
        return _com(edificio, x, ed, {**v, **soltas})
