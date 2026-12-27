"""MET.8: barras de perfil formado a frio: resistências de cálculo da NBR 14762:2010 (9.6 a 9.9 e Anexos C a F). Sem Qt.

Entrada em metros (`SecaoAco`, comprimentos) e MPa (`Aco`); saída em kN e kN·m, já dividida por γ, com as mesmas assinaturas de
`estructo.aco.barras`. Método da seção efetiva (8.4.1-b), com as forças e os momentos críticos local e distorcional tirados das faixas
finitas da própria seção em vez das tabelas (9.7.2-b permite). Na compressão ele coincide com o da resistência direta (Anexo C); na
flexão quase sempre dá menos; o outro sai nos passos da conta (D-3042).

A flexão é em torno dos eixos paralelos e perpendiculares à alma, com a rotação da linha neutra impedida, também no Z (D-3062).
A cantoneira trabalha nos eixos principais, livre para girar a linha neutra (D-3066). O caixão são dois U ou Ue soldados pelas pontas das
mesas (`caixao_dobrado`, D-3067).
Fora daqui: ângulo de enrijecedor diferente de 90°, outras barras compostas, shear lag (9.4) e o aumento de fy pelo trabalho a frio
(Anexo B), que é a favor da segurança desprezar.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, fields, replace
from functools import lru_cache

import numpy as np

from estructo.aco import caixao_dobrado as cx
from estructo.aco import faixas_finitas as ff
from estructo.aco import perfis_dobrados as pd
from estructo.aco.barras import KN, NaoPrevisto, Passo, Resistencia, _flexo_torcao, _menor_raiz, _resistencia, fator_cb, fator_chi
from estructo.aco.materiais import E, G, Aco
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.secoes import SecaoAco

__all__ = ["compressao", "contorno", "contornos", "cortante_x", "cortante_y", "designacao", "e_dobrada", "espacamento_da_solda", "fator_cb", "flexao_sob_telha", "flexao_x", "flexao_y", "forca_concentrada",
           "inercia_efetiva", "inercia_lateral", "interacao", "momento_e_cortante", "pela_designacao", "secao_dobrada", "tracao"]

GAMA, GAMA_COMPRESSAO, GAMA_CONCENTRADA = 1.10, 1.20, 1.35
GAMA_LIQUIDA, GAMA_LIGACAO = 1.35, 1.65                                    # 9.6.2-b e 9.6.2-c
ESCOAMENTO = "Início de escoamento da seção efetiva"                       # 9.8.2.1, sem a flambagem lateral
MSE, MRD = "seção efetiva", "resistência direta"
CAIXAS = (pd.CAIXA_U, pd.CAIXA_UE)
_FORMAS = (pd.U, pd.UE, pd.Z, pd.ZE, pd.CARTOLA, pd.L, *CAIXAS)
SEM_BORDA = (pd.U, pd.Z, pd.L, pd.CAIXA_U)                                # só três medidas: sem enrijecedor nem aba
_SIGLA = {pd.L: "Ld"}                                                      # na designação: «L» é a cantoneira laminada do catálogo
_FORMA = {v: k for k, v in _SIGLA.items()}


@dataclass(frozen=True)
class SecaoDobrada(SecaoAco):
    """`raio` é o externo, `enrijecedor` a medida D (na cartola, a aba). Os módulos plásticos repetem os elásticos: a norma não deixa
    plastificar. As distâncias do centroide às fibras extremas são todas positivas. No caixão `b` é a largura do conjunto; na cantoneira
    `h` é a aba vertical e `b` a horizontal."""
    acima: float = 0.0
    abaixo: float = 0.0
    direita: float = 0.0
    esquerda: float = 0.0
    giro: float = 0.0                       # rad: cantoneira nos eixos principais, para as contas de flexão
    solda_continua: bool = False            # do caixão; False: cordões intermitentes

    @property
    def b_perfil(self) -> float:
        """A mesa de um perfil, que no caixão é metade da largura."""
        return self.b / 2 if self.forma in CAIXAS else self.b

    @property
    def bordas_livres(self) -> bool:
        return self.forma in SEM_BORDA and not self.solda_continua

    @property
    def raio_interno(self) -> float:
        return self.raio - self.tw

    @property
    def almas(self) -> int:
        return 2 if self.forma in (pd.CARTOLA, *CAIXAS) else 1

    @property
    def alma_plana(self) -> float:
        return self.h - self.raio * (1 if self.forma == pd.L else 2)

    @property
    def mesa_plana(self) -> float:
        """Entre dobras ou até a ponta. No caixão com solda contínua, de alma a alma; com a intermitente, a de um perfil."""
        if self.solda_continua:
            return self.b - 2 * self.raio
        return self.b_perfil - self.raio * (1 if self.forma in SEM_BORDA else 2)

    @property
    def aba_plana(self) -> float:
        """Parte plana do enrijecedor ou da aba. Na cartola ela é medida da face interna da alma (D-3061)."""
        return self.enrijecedor - (self.raio_interno if self.forma == pd.CARTOLA else self.raio) if self.enrijecedor else 0.0


@lru_cache(maxsize=512)
def secao_dobrada(forma: str, h: float, b: float, t: float, enrijecedor: float = 0.0, raio_interno: float | None = None,
                  solda_continua: bool = False) -> SecaoDobrada:
    """Seção pelas medidas externas (m); no caixão, as de um dos dois perfis. Sem `raio_interno`, igual à espessura (D-3060)."""
    if forma not in _FORMAS:
        raise NaoPrevisto(f"seção dobrada {forma} fora do que está implementado")
    ri = t if raio_interno is None else raio_interno
    if forma in CAIXAS:
        return _caixao(forma, secao_dobrada(pd.METADE[forma], h, b, t, enrijecedor, ri), solda_continua)
    return _pela_linha(forma, h, b, t, enrijecedor, ri, 0.0)


def _pela_linha(forma: str, h: float, b: float, t: float, enrijecedor: float, ri: float, giro: float) -> SecaoDobrada:
    linha = pd.perfil_dobrado(forma, *(1000 * v for v in (h, b, t, enrijecedor, ri)), por_dobra=8).girada(giro)
    nos = np.array(linha.nos) / 1000
    p = propriedades_linha_media([tuple(map(float, v)) for v in nos], [(i, j, t) for i, j, _ in linha.paredes])
    d = np.diff(nos, axis=0)
    normais = np.column_stack([-d[:, 1], d[:, 0]]) / np.hypot(*d.T)[:, None] * t / 2
    faces = np.concatenate([nos[k:len(nos) - 1 + k] + s * normais for k in (0, 1) for s in (-1, 1)])
    x0, y0 = faces.min(axis=0)
    x1, y1 = faces.max(axis=0)
    dist = dict(acima=y1 - p.yg, abaixo=p.yg - y0, direita=x1 - p.xg, esquerda=p.xg - x0)
    dist = {k: float(v) for k, v in dist.items()}
    p = replace(p, **{f.name: float(getattr(p, f.name)) for f in fields(p) if f.name != "omega"})
    wx, wy = p.ix / max(dist["acima"], dist["abaixo"]), p.iy / max(dist["direita"], dist["esquerda"])
    ixy = 0.0 if abs(p.ixy) < 1e-9 * p.ix else p.ixy
    avx, avy = (5 / 3 * b * t, h * t * (2 if forma == pd.CARTOLA else 1)) if forma != pd.L else (5 / 6 * b * t, 5 / 6 * h * t)
    return SecaoDobrada(forma, h, b, t, t, ri + t, p.area, p.ix, p.iy, ixy, wx, wy, wx, wy, p.j, p.cw, float(p.xg - x0), float(p.yg - y0),
                        p.x0 if forma in (pd.U, pd.UE, pd.L) else 0.0, p.y0 if forma in (pd.CARTOLA, pd.L) else 0.0, avx, avy, p.i2,
                        enrijecedor, **dist, giro=giro)


def _caixao(forma: str, um: SecaoDobrada, continua: bool) -> SecaoDobrada:
    """Dois perfis iguais, com a junta no eixo y. J é o da caixa fechada também com a solda intermitente (D-3067)."""
    iy = 2 * (um.iy + um.area * (um.b - um.xg) ** 2)
    ix, h, b, t = 2 * um.ix, um.h, um.b, um.tw
    wx, wy = 2 * ix / h, iy / b
    return SecaoDobrada(forma, h, 2 * b, t, t, um.raio, 2 * um.area, ix, iy, 0.0, wx, wy, wx, wy, cx.torcao(h, b, t, um.raio), 0.0, b, h / 2,
                        0.0, 0.0, 2 * um.avx, 2 * um.avy, min(ix, iy), um.enrijecedor, rmin_componente=um.rmin, acima=h / 2, abaixo=h / 2,
                        direita=b, esquerda=b, solda_continua=continua)


@lru_cache(maxsize=256)
def nos_eixos_principais(s: SecaoDobrada) -> SecaoDobrada:
    """A cantoneira com x no eixo principal de maior inércia; nas de abas iguais, o de simetria."""
    angulo = math.atan2(-s.ixy, (s.ix - s.iy) / 2) / 2
    return _pela_linha(s.forma, s.h, s.b, s.tw, s.enrijecedor, s.raio_interno, angulo)


def _linha(s: SecaoDobrada, por_face: int = 10, por_dobra: int = 4) -> pd.LinhaMedia:
    """Linha média (mm) de um perfil aberto, nos eixos da seção."""
    linha = pd.perfil_dobrado(s.forma, *(1000 * v for v in (s.h, s.b, s.tw, s.enrijecedor, s.raio_interno)), por_face=por_face, por_dobra=por_dobra)
    return linha.girada(s.giro) if s.giro else linha


def pela_designacao(nome: str, solda_continua: bool = False) -> SecaoDobrada:
    """Seção de qualquer medida pelo nome em mm: «Ze 200 × 75 × 20 × 2,00» (altura, mesa, enrijecedor ou aba quando há, espessura).
    A cantoneira é «Ld 75 × 50 × 3,00»; o caixão, «2Ue» ou «2U» com as medidas de um perfil."""
    forma, _, medidas = nome.strip().partition(" ")
    forma = _FORMA.get(forma, "" if forma in _SIGLA else forma)
    try:
        v = [float(m.replace(",", ".")) for m in medidas.replace("x", "×").split("×")]
    except ValueError:
        v = []
    if forma not in _FORMAS or len(v) != (3 if forma in SEM_BORDA else 4) or min(v) <= 0:
        raise ValueError(f"perfil fora do catálogo e da designação dos dobrados: {nome or 'vazio'}")
    h, b, *borda, t = v
    if h <= 4 * t or b <= 4 * t or borda and (borda[0] <= 2 * t or 2 * borda[0] >= h and forma != pd.CARTOLA):
        raise ValueError(f"medidas sem sentido para um perfil dobrado: {nome}")
    s = secao_dobrada(forma, h / 1000, b / 1000, t / 1000, borda[0] / 1000 if borda else 0.0, None, solda_continua)
    return replace(s, nome=designacao(forma, h, b, borda[0] if borda else 0.0, t))


def designacao(forma: str, h: float, b: float, enrijecedor: float, t: float) -> str:
    """Nome do perfil pelas medidas em mm, como no catálogo."""
    borda = [enrijecedor] if forma not in SEM_BORDA else []
    return f"{_SIGLA.get(forma, forma)} " + " × ".join([*(f"{v:g}".replace(".", ",") for v in (h, b, *borda)), f"{t:.2f}".replace(".", ",")])


def contorno(s: SecaoAco) -> list[tuple[float, float]]:
    """Contorno da seção com as dobras (m), com o centro da caixa na origem."""
    s = _dobrada(s)
    if s.forma in CAIXAS:
        raise ValueError("o caixão tem dois contornos: use `contornos`")
    linha = _linha(s, por_face=1, por_dobra=8)
    nos = np.array(linha.nos) / 1000
    d = np.diff(nos, axis=0)
    n = np.column_stack([-d[:, 1], d[:, 0]]) / np.hypot(*d.T)[:, None]
    soma = np.vstack([n[:1], n[:-1] + n[1:], n[-1:]])
    fora = soma / (soma ** 2).sum(axis=1)[:, None] * np.array([1.0, *([2.0] * (len(nos) - 2)), 1.0])[:, None] * s.tw / 2
    pontos = np.vstack([nos + fora, (nos - fora)[::-1]])
    pontos -= (pontos.max(axis=0) + pontos.min(axis=0)) / 2
    return [(float(x), float(y)) for x, y in pontos]


def contornos(s: SecaoAco) -> list[list[tuple[float, float]]]:
    """Um contorno por perfil: dois no caixão."""
    s = _dobrada(s)
    if s.forma not in CAIXAS:
        return [contorno(s)]
    um = contorno(secao_dobrada(pd.METADE[s.forma], s.h, s.b_perfil, s.tw, s.enrijecedor, s.raio_interno))
    esquerda = [(x - s.b_perfil / 2, y) for x, y in um]
    return [esquerda, [(-x, y) for x, y in reversed(esquerda)]]


def espacamento_da_solda(s: SecaoAco, vao: float, klx: float, kly: float, comprimida: bool, tracionada: bool) -> float:
    """Maior distância (m) entre os cordões intermitentes do caixão: um sexto do vão (9.8.6); na compressão, cada perfil com até metade da
    esbeltez do conjunto (9.7.5); na tração, até 300 (9.6.3)."""
    limites = [vao / 6]
    if comprimida:
        limites.append(0.5 * max(klx / s.rx, kly / s.ry) * s.rmin_componente)
    if tracionada:
        limites.append(300.0 * s.rmin_componente)
    return min(limites)


def e_dobrada(s: SecaoAco) -> bool:
    return isinstance(s, SecaoDobrada) or s.forma == pd.UE or s.forma == pd.U and s.raio > 0


def _dobrada(s: SecaoAco) -> SecaoDobrada:
    if isinstance(s, SecaoDobrada):
        return s
    if e_dobrada(s):
        return secao_dobrada(s.forma, s.h, s.b, s.tw, s.enrijecedor, s.raio - s.tw)
    raise NaoPrevisto(f"seção {s.forma} não é formada a frio: use a NBR 8800")


def alma_plana(s: SecaoAco) -> float:
    """Parte plana da alma (m), também do perfil do catálogo."""
    return _dobrada(s).alma_plana


# --- flambagem elástica da seção -----------------------------------------------------------------------------------
_SEM_CRITICOS: ContextVar[bool] = ContextVar("sem_criticos", default=False)


@contextmanager
def limite_superior():
    """Dentro dele as resistências ignoram a flambagem local e a distorcional: são um teto barato, para descartar perfis numa busca."""
    marca = _SEM_CRITICOS.set(True)
    try:
        yield
    finally:
        _SEM_CRITICOS.reset(marca)


def criticos(s: SecaoDobrada, caso: str) -> ff.Criticos:
    return ff.Criticos(None, None) if _SEM_CRITICOS.get() else _criticos(s, caso)


CASOS = ("N", "x+", "x-", "y+", "y-")


def _chave_do_catalogo(s: SecaoDobrada) -> tuple:
    return (s.forma, *(round(1000 * v, 4) for v in (s.h, s.b, s.tw, s.enrijecedor, s.raio_interno)))


@lru_cache(maxsize=2048)
def _criticos(s: SecaoDobrada, caso: str) -> ff.Criticos:
    """MET.21g: a seção do catálogo sai da tabela pronta (`criticos_catalogo`); a de medidas livres se calcula."""
    from estructo.aco.criticos_catalogo import TABELA
    pronto = None if s.solda_continua else TABELA.get(_chave_do_catalogo(s))
    if pronto is None:
        return _calcular_criticos(s, caso)
    k = 2 * CASOS.index(caso)
    modos = []
    for texto in pronto.split(";")[k:k + 2]:
        fator, meia_onda, origem = texto.split(",", 2) if texto != "-" else (None, None, None)
        modos.append(ff.Critico(float(fator), float(meia_onda), origem) if fator else None)
    return ff.Criticos(*modos)


def _calcular_criticos(s: SecaoDobrada, caso: str) -> ff.Criticos:
    """Tensões críticas (MPa) local e distorcional na fibra mais comprimida. `caso`: "N", ou "x" ou "y" com "+" ou "-", o sinal do lado
    comprimido (+ é em cima ou à direita)."""
    if s.forma in CAIXAS:
        return cx.criticos(s.forma, *(1000 * v for v in (s.h, s.b_perfil, s.tw, s.enrijecedor, s.raio_interno)), s.solda_continua, caso)
    linha = _linha(s)
    if caso == "N":
        return ff.criticos(linha, ff.Tensao(1.0))
    p = propriedades_linha_media(linha.nos, linha.paredes)
    sinal = 1.0 if caso[1] == "+" else -1.0
    k = sinal / (1000 * _comprimida(s, caso[0], sinal))
    return ff.criticos(linha, ff.Tensao(-k * p.xg, k, 0.0) if caso[0] == "y" else ff.Tensao(-k * p.yg, 0.0, k))


def _comprimida(s: SecaoDobrada, eixo: str, sinal: float) -> float:
    if eixo == "x":
        return s.acima if sinal > 0 else s.abaixo
    return s.direita if sinal > 0 else s.esquerda


def _larguras(s: SecaoDobrada, esforco: str) -> None:
    """Tabela 4, sem contar com enrijecedor de borda adequado (Is ≥ Ia)."""
    t = s.tw
    # a alma da cartola tem uma borda na aba: é elemento com enrijecedor de borda simples, como a mesa do Ue
    if s.forma == pd.L:
        alma = 60                                                              # aba com a borda livre
    else:
        alma = 200 if esforco == "x" else 90 if s.bordas_livres else 60 if s.forma == pd.CARTOLA else 500
    mesa = 500 if s.forma == pd.CARTOLA or s.solda_continua else 60
    for nome, largura, limite in (("alma", s.alma_plana, alma), ("mesa", s.mesa_plana, mesa), ("enrijecedor ou aba", s.aba_plana, 60)):
        if largura / t > limite:
            raise NaoPrevisto(f"{nome} com b/t = {largura / t:.0f}, acima de {limite} (NBR 14762, Tabela 4)")


def _reducao(lam: float, a: float, limite: float, n: float) -> float:
    return 1.0 if lam <= limite else (1 - a / lam ** n) / lam ** n


def _fator_flexao(lam: float) -> float:
    """9.8.2.1-b, 9.8.2.2-b, 9.8.2.3 e 9.8.5-b."""
    return _reducao(lam, 0.22, 0.673, 1.0)


def _fator_local(lam: float) -> float:
    """9.7.2-b, C.3.2 e C.4.2."""
    return _reducao(lam, 0.15, 0.776, 0.8)


def _passos_critico(simbolo: str, c: ff.Critico, propriedade: float, unidade: str) -> list[Passo]:
    return [Passo(simbolo, c.fator * propriedade * KN, unidade, f"faixas finitas, {c.origem}"),
            Passo(f"meia-onda de {simbolo}", c.meia_onda, "mm")]


# --- tração -------------------------------------------------------------------------------------------------------
def tracao(s: SecaoAco, aco: Aco, area_liquida: float | None = None, ct: float = 1.0, area_fora: float | None = None) -> Resistencia:
    """9.6.2. `area_liquida` (An, com `ct`) na ligação e `area_fora` (An0) fora dela, em m²; sem elas, só o escoamento.
    Na ligação parafusada An é a da 9.6.2, já com o fator 0,9 da norma, e não a da NBR 8800."""
    modos = [("Escoamento da seção bruta", s.area * aco.fy / GAMA * KN)]
    passos = [Passo("A", s.area * 1e4, "cm²", "9.6.2-a")]
    if area_fora is not None:
        modos.append(("Ruptura da seção líquida fora da ligação", area_fora * aco.fu / GAMA_LIQUIDA * KN))
        passos.append(Passo("An0", area_fora * 1e4, "cm²", "9.6.2-b"))
    if area_liquida is not None:
        modos.append(("Ruptura da seção líquida na ligação", ct * area_liquida * aco.fu / GAMA_LIGACAO * KN))
        passos += [Passo("Ct", ct, "", "9.6.2"), Passo("Ct·An", ct * area_liquida * 1e4, "cm²", "9.6.2-c")]
    return _resistencia(modos, passos)


# --- compressão ---------------------------------------------------------------------------------------------------
def _euler(i: float, comprimento: float) -> float:
    return math.pi ** 2 * E * i / comprimento ** 2


def _nez(s: SecaoDobrada, lz: float) -> float:
    return (math.pi ** 2 * E * s.cw / lz ** 2 + G * s.j) / s.r0 ** 2


def forcas_de_flambagem(s: SecaoAco, lx: float, ly: float, lz: float) -> list[tuple[str, float]]:
    """Ne de cada modo, em MN (9.7.2.1 e 9.7.2.2)."""
    s = _dobrada(s)
    nex, ney, nez = _euler(s.ix, lx), _euler(s.iy, ly), _nez(s, lz)
    if s.forma == pd.L:
        return _flambagem_da_cantoneira(nos_eixos_principais(s), max(lx, ly), lz)
    if s.forma in CAIXAS:
        return [("Flexão em x", nex), ("Flexão em y", ney), ("Torção", nez)]
    if s.forma == pd.CARTOLA:
        return [("Flexão em x", nex), ("Flexo-torção", _flexo_torcao(ney, nez, s.y0, s.r0))]
    if s.forma in (pd.U, pd.UE):
        return [("Flexão em y", ney), ("Flexo-torção", _flexo_torcao(nex, nez, s.x0, s.r0))]
    # Z: com comprimentos diferentes, o eixo principal só flamba no menor deles; no maior a outra direção está presa (D-3062)
    return [("Flexão no eixo de menor inércia", _euler(s.i2, min(lx, ly))), ("Flexão em x", nex), ("Flexão em y", ney), ("Torção", nez)]


def _flambagem_da_cantoneira(p: SecaoDobrada, comprimento: float, lz: float) -> list[tuple[str, float]]:
    """`p` nos eixos principais. Uma contenção na direção de uma aba não segura nenhum dos dois: vale o maior comprimento (D-3066)."""
    n1, n2, nez = _euler(p.ix, comprimento), _euler(p.iy, comprimento), _nez(p, lz)
    if abs(p.h - p.b) < 1e-9:                                                                        # 9.7.2.2
        return [("Flexão no eixo de menor inércia", n2), ("Flexo-torção", _flexo_torcao(n1, nez, p.x0, p.r0))]
    return [("Flexo-torção", _menor_raiz(n1, n2, nez, p.x0, p.y0, p.r0))]                            # 9.7.2.3


def _com_excentricidade(s: SecaoDobrada, aco: Aco, centrada: Resistencia, comprimento: float, por_uma_aba: bool) -> Resistencia:
    """Cantoneira comprimida com os momentos que a norma não cita (D-3066): L/1000 no eixo de menor inércia quando a seção não é toda
    efetiva, como na AISI S100, e a força na face da aba vertical quando a ligação é só por ela. Resolve a 9.9 para N, com os momentos
    aumentados pelo efeito de segunda ordem."""
    p, n_rd, parcelas, passos = nos_eixos_principais(s), centrada.rd, [], []
    local = criticos(s, "N").local
    if local and _fator_local(math.sqrt(aco.fy / local.fator)) < 1:
        m = _flexao(p, aco, "y", 1.0, comprimento, 1.0, 1.0, MSE).rd                                 # comprime as pontas das abas
        parcelas.append(comprimento / 1000 / m)
        passos += [Passo("e = L/1000", comprimento, "mm", "AISI S100"), Passo("MRd no eixo de menor inércia", m, "kN·m", "9.8.2")]
    if por_uma_aba:
        m = _flexao_da_cantoneira(s, aco, "y", -1.0, comprimento, 1.0, MSE).rd                        # comprime a aba ligada
        parcelas.append(s.xg / m)
        passos += [Passo("e da aba ligada", s.xg * 1000, "mm", "9.9"), Passo("MRd fora do plano da aba ligada", m, "kN·m", "9.8.2")]
    if not parcelas:
        return centrada
    ne, baixo, alto = _euler(p.iy, comprimento) * KN, 0.0, n_rd
    alto = min(alto, ne * (1 - 1e-9))
    for _ in range(60):
        n = (baixo + alto) / 2
        baixo, alto = (n, alto) if n / n_rd + n * sum(parcelas) / (1 - n / ne) < 1 else (baixo, n)
    modo = f"{centrada.modo}, com a excentricidade"
    return Resistencia(baixo, modo, (*centrada.modos, (modo, baixo)), (*centrada.passos, Passo("Nc,Rd centrada", n_rd, "kN", "9.7"), *passos))


def compressao(s: SecaoAco, aco: Aco, lx: float, ly: float, lz: float | None = None, por_uma_aba: bool = False) -> Resistencia:
    """9.7, com os comprimentos (m) de flambagem por flexão em x, em y e por torção (sem ele, o maior dos dois). `por_uma_aba`: a
    cantoneira ligada nas pontas só pela aba vertical."""
    r = _compressao_centrada(s, aco, lx, ly, lz)
    s = _dobrada(s)
    return _com_excentricidade(s, aco, r, max(lx, ly), por_uma_aba) if s.forma == pd.L else r


def _compressao_centrada(s: SecaoAco, aco: Aco, lx: float, ly: float, lz: float | None) -> Resistencia:
    s = _dobrada(s)
    if min(lx, ly) <= 0:
        raise ValueError("os comprimentos de flambagem têm de ser maiores que zero")
    _larguras(s, "N")
    npl, c = s.area * aco.fy, criticos(s, "N")
    modos = []
    for nome, ne in forcas_de_flambagem(s, lx, ly, lz or max(lx, ly)):
        lam0 = math.sqrt(npl / ne)
        chi = fator_chi(lam0)
        lamp = math.sqrt(chi * aco.fy / c.local.fator) if c.local else 0.0
        modos.append((nome, chi * _fator_local(lamp) * npl / GAMA_COMPRESSAO * KN, ne, lam0, chi, lamp))
    _, _, ne, lam0, chi, lamp = min(modos, key=lambda m: m[1])
    esbeltez = max(lx, ly) / s.rmin if s.forma == pd.L else max(lx / s.rx, ly / s.ry, min(lx, ly) / s.rmin)
    passos = [Passo("L/r", esbeltez, "", "9.7.4"), Passo("A", s.area * 1e4, "cm²"), Passo("Ne", ne * KN, "kN", "9.7.2"),
              Passo("λ0", lam0, "", "9.7.2"), Passo("χ", chi, "", "9.7.2")]
    if c.local:
        passos += [*_passos_critico("Nl", c.local, s.area, "kN"), Passo("λp", lamp, "", "9.7.2-b")]
    passos.append(Passo("Aef", _fator_local(lamp) * s.area * 1e4, "cm²", "9.7.2-b"))
    modos = [m[:2] for m in modos]
    if c.distorcional:
        lam = math.sqrt(aco.fy / c.distorcional.fator)
        chi = _reducao(lam, 0.25, 0.561, 1.2)
        modos.append(("Flambagem distorcional", chi * npl / GAMA_COMPRESSAO * KN))
        passos += [*_passos_critico("Ndist", c.distorcional, s.area, "kN"), Passo("λdist", lam, "", "9.7.3"), Passo("χdist", chi, "", "9.7.3")]
    return _resistencia(modos, passos)


# --- flexão -------------------------------------------------------------------------------------------------------
def _assimetria(s: SecaoDobrada, eixo: str) -> float:
    """Parâmetro j do Anexo E (m), positivo com o centro de torção do lado negativo do eixo de simetria."""
    linha = _linha(s, por_dobra=8)
    nos = np.array(linha.nos) / 1000
    p = propriedades_linha_media([tuple(v) for v in nos], [(i, j, s.tw) for i, j, _ in linha.paredes])
    ao_longo, outro = (nos[:, 0] - p.xg, nos[:, 1] - p.yg) if eixo == "y" else (nos[:, 1] - p.yg, nos[:, 0] - p.xg)
    centro, inercia = (p.x0, p.iy) if eixo == "y" else (p.y0, p.ix)
    if centro > 0:
        ao_longo, centro = -ao_longo, -centro
    da = np.hypot(*np.diff(nos, axis=0).T) * s.tw
    xi = (np.array([-math.sqrt(0.6), 0.0, math.sqrt(0.6)]) + 1) / 2                                 # Gauss, exato para a cúbica
    u, v = (f[:-1, None] * (1 - xi) + f[1:, None] * xi for f in (ao_longo, outro))
    return float(((u ** 3 + u * v ** 2) @ np.array([5, 8, 5]) / 18 * da).sum()) / (2 * inercia) - centro


def momento_critico(s: SecaoAco, eixo: str, sinal: float, lb: float, cb: float = 1.0, cm: float = 1.0) -> float:
    """Me da flambagem lateral com torção (MN·m), com `lb` entre seções presas de lado e contra o giro (9.8.2.2 e Anexo E). `sinal` é o
    do lado comprimido. Carga no centro de torção ou em posição estabilizante."""
    s = _dobrada(s)
    da_flexao, outra = (s.ix, s.iy) if eixo == "x" else (s.iy, s.ix)
    lateral, nez = _euler(outra, lb), _nez(s, lb)
    if s.forma in CAIXAS:
        return cb * math.sqrt(lateral * G * s.j)
    if s.forma in (pd.Z, pd.ZE):
        # a 9.8.2.2 só dá a flexão no plano da alma; o valor elástico, com a linha neutra presa ao eixo, vale nos dois (D-3062)
        q = s.ixy / da_flexao
        combinada = (s.ix * s.iy - s.ixy ** 2) / (da_flexao + 2 * q * s.ixy + q ** 2 * outra)
        me = cb * s.r0 * math.sqrt(_euler(combinada, lb) * nez)
        return min(me, 0.5 * cb * s.r0 * math.sqrt(lateral * nez)) if eixo == "x" else me
    assimetrica = s.forma == pd.L and abs(s.h - s.b) > 1e-9                    # nenhum eixo de simetria: a expressão do Anexo E vale nos dois
    if not assimetrica and (s.forma == pd.CARTOLA) == (eixo == "y"):         # flexão em torno do eixo de simetria
        return cb * s.r0 * math.sqrt(lateral * nez)
    centro = s.x0 if eixo == "y" else s.y0
    cs = 1.0 if centro * sinal > 0 else -1.0
    j = _assimetria(s, eixo)
    return cs * lateral / cm * (j + cs * math.sqrt(j ** 2 + s.r0 ** 2 * nez / lateral))


def _fator_flt(lam0: float) -> float:
    return 1.0 if lam0 <= 0.6 else 1.11 * (1 - 0.278 * lam0 ** 2) if lam0 < 1.336 else 1 / lam0 ** 2


def _flexao(s: SecaoDobrada, aco: Aco, eixo: str, sinal: float, lb: float, cb: float, cm: float, metodo: str) -> Resistencia:
    if lb < 0:
        raise ValueError("distância negativa entre travamentos")
    _larguras(s, eixo)
    fy, c = aco.fy, criticos(s, eixo + ("+" if sinal > 0 else "-"))
    inercia = s.ix if eixo == "x" else s.iy
    wc = inercia / _comprimida(s, eixo, sinal)
    w = min(wc, inercia / _comprimida(s, eixo, -sinal))
    passos = [Passo("W", w * 1e6, "cm³"), Passo("Wc", wc * 1e6, "cm³")]
    chi = 1.0
    if lb > 0:
        me = momento_critico(s, eixo, sinal, lb, cb, cm)
        lam0 = math.sqrt(wc * fy / me)
        chi = _fator_flt(lam0)
        passos += [Passo("Cb" if cm == 1.0 else "Cm", cb if cm == 1.0 else cm, "", "9.8.2.2"), Passo("Me", me * KN, "kN·m", "9.8.2.2"),
                   Passo("λ0", lam0, "", "9.8.2.2"), Passo("χFLT", chi, "", "9.8.2.2")]
    ml = c.local.fator * wc if c.local else math.inf
    if c.local:
        passos += _passos_critico("Ml", c.local, wc, "kN·m")
    # seção efetiva: 9.8.2.1-b e 9.8.2.2-b
    lamp, lamp_flt = math.sqrt(w * fy / ml), math.sqrt(chi * wc * fy / ml)
    efetiva = [(ESCOAMENTO, _fator_flexao(lamp) * w * fy)]
    if lb > 0:
        efetiva.append(("Flambagem lateral com torção (FLT)", chi * _fator_flexao(lamp_flt) * wc * fy))
    passos += [Passo("λp", lamp, "", "9.8.2.1-b"), Passo("Wef", _fator_flexao(lamp) * w * 1e6, "cm³", "9.8.2.1-b")]
    # resistência direta: C.4.1 e C.4.2, com o W da fibra que escoa primeiro
    mre = w * fy
    if lb > 0:
        mre *= _fator_flt(math.sqrt(mre / me))
    direta = _fator_local(math.sqrt(mre / ml)) * mre
    if metodo == MRD:
        modos = [("Flambagem local e global (resistência direta)", direta)]
    else:
        modos = efetiva
    comum = []
    if c.distorcional:
        lam = math.sqrt(w * fy / (c.distorcional.fator * wc))
        fator = _fator_flexao(lam)
        comum = [("Flambagem distorcional", fator * w * fy)]
        passos += [*_passos_critico("Mdist", c.distorcional, wc, "kN·m"), Passo("λdist", lam, "", "9.8.2.3"),
                   Passo("χdist", fator, "", "9.8.2.3")]
    outro = min(m for _, m in ([*efetiva, *comum] if metodo == MRD else [("", direta), *comum]))
    passos.append(Passo(f"MRd pela {MSE if metodo == MRD else MRD}", outro / GAMA * KN, "kN·m", "9.8.2" if metodo == MRD else "Anexo C"))
    return _resistencia([(n, m / GAMA * KN) for n, m in [*modos, *comum]], passos)


def _flexao_da_cantoneira(s: SecaoDobrada, aco: Aco, eixo: str, sinal: float, lb: float, cb: float, metodo: str) -> Resistencia:
    """Momento num eixo paralelo a uma aba, com a seção livre: decompõe nos eixos principais e soma os dois aproveitamentos (9.9)."""
    p = nos_eixos_principais(s)
    c, sn = math.cos(p.giro), math.sin(p.giro)
    partes = ((c, sn) if eixo == "x" else (-sn, c))                                                  # em torno do maior e do menor eixo
    rs = [_flexao(p, aco, e, math.copysign(1.0, sinal * f), lb, cb if e == "x" else 1.0, 1.0, metodo) for e, f in zip("xy", partes)]
    usos = [abs(f) / r.rd for f, r in zip(partes, rs)]
    rd, manda = 1 / sum(usos), rs[int(usos[1] > usos[0])]
    passos = [Passo("Ângulo do eixo de maior inércia", math.degrees(p.giro), "°")]
    for nome, f, r in zip(("maior", "menor"), partes, rs):
        passos += [Passo(f"M no eixo de {nome} inércia / M", abs(f)), Passo(f"MRd no eixo de {nome} inércia", r.rd, "kN·m", "9.8.2")]
    return Resistencia(rd, manda.modo, ((manda.modo, rd),), (*passos, *(q for q in manda.passos if q.simbolo != f"MRd pela {MRD}")))


def _sentidos(s: SecaoDobrada, eixo: str, sinal: float | None) -> tuple[float, ...]:
    if sinal is not None:
        return (math.copysign(1.0, sinal),)
    if s.forma == pd.L:
        return (1.0, -1.0)
    simetrica = s.forma in (pd.Z, pd.ZE, *CAIXAS) or (s.forma == pd.CARTOLA) == (eixo == "y")
    return (1.0,) if simetrica else (1.0, -1.0)


def flexao_x(s: SecaoAco, aco: Aco, lb: float, cb: float = 1.0, sinal: float | None = None, metodo: str = MSE) -> Resistencia:
    """9.8.2, momento no plano da alma. `lb` (m) entre travamentos; zero, travamento contínuo. `sinal` do lado comprimido (+ em cima);
    sem ele, o pior dos dois."""
    s = _dobrada(s)
    if s.forma == pd.CARTOLA:
        cb = 1.0                                                            # o Anexo E usa Cm; a favor da segurança, 1,0
    if s.forma == pd.L:
        return min((_flexao_da_cantoneira(s, aco, "x", v, lb, cb if s.h == s.b else 1.0, metodo) for v in _sentidos(s, "x", sinal)),
                   key=lambda r: r.rd)
    return min((_flexao(s, aco, "x", v, lb, cb, 1.0, metodo) for v in _sentidos(s, "x", sinal)), key=lambda r: r.rd)


def flexao_y(s: SecaoAco, aco: Aco, lb: float, cm: float = 1.0, sinal: float | None = None, metodo: str = MSE) -> Resistencia:
    """9.8.2, momento no plano das mesas. `sinal` do lado comprimido (+ à direita, onde ficam as pontas das mesas do U)."""
    s = _dobrada(s)
    if s.forma == pd.L:
        return min((_flexao_da_cantoneira(s, aco, "y", v, lb, 1.0, metodo) for v in _sentidos(s, "y", sinal)), key=lambda r: r.rd)
    return min((_flexao(s, aco, "y", v, lb, 1.0, cm, metodo) for v in _sentidos(s, "y", sinal)), key=lambda r: r.rd)


# Tabela F.1, biapoiada: (altura máxima da alma, R do U, R do Z)
_TELHA = ((0.165, 0.70, 0.70), (0.216, 0.65, 0.65), (0.292, 0.40, 0.50))


def flexao_sob_telha(s: SecaoAco, aco: Aco, vao: float, continua: bool = False) -> Resistencia:
    """Anexo F: terça com a telha presa na mesa tracionada (sucção do vento) e a outra mesa solta. Verifica as condições de F.1 que são
    da barra (a, b, c, d, e, g, m); as da telha e dos parafusos (f, h, i, j, k, l) ficam por conta de quem usa. `continua` só com vãos
    vizinhos de relação até 1,2 (nota da Tabela F.1). Não vale em balanço nem entre o apoio e a inflexão (F.4)."""
    s = _dobrada(s)
    razoes = ((s.forma in (pd.UE, pd.ZE), "mesas com enrijecedor de borda (F.1-a)"), (s.h <= 0.292 + 1e-9, "alma até 292 mm (F.1-b)"),
              (60 <= s.h / s.tw <= 170, "bw/t entre 60 e 170 (F.1-c)"), (2.8 <= s.h / s.b <= 4.5, "bw/bf entre 2,8 e 4,5 (F.1-d)"),
              (16 <= s.mesa_plana / s.tw <= 43, "b/t da mesa entre 16 e 43 (F.1-e)"), (vao < 10, "vão menor que 10 m (F.1-g)"))
    faltam = [texto for ok, texto in razoes if not ok]
    if faltam:
        raise NaoPrevisto("o Anexo F da NBR 14762 pede " + "; ".join(faltam))
    aco = Aco(aco.nome, min(aco.fy, 410.0), aco.fu)                                                 # F.1-m
    if continua:
        r = 0.60 if s.forma == pd.UE else 0.70
    else:
        r = next(u if s.forma == pd.UE else z for limite, u, z in _TELHA if s.h <= limite + 1e-9)
    base = _flexao(s, aco, "x", 1.0, 0.0, 1.0, 1.0, MSE)
    wef = base.passo("Wef") * 1e-6
    return _resistencia([("Sucção sob a telha (Anexo F)", r * wef * aco.fy / GAMA * KN)],
                        [*base.passos[:-1], Passo("R", r, "", "Tabela F.1")])


def inercia_efetiva(s: SecaoAco, momento: float, sinal: float = 1.0) -> float:
    """9.8.5-b: Ief (m⁴) em torno de x para as flechas, com o momento de serviço `momento` (kN·m)."""
    s = _dobrada(s)
    if s.forma == pd.L:
        return _inercia_da_cantoneira(s, momento, sinal)
    c = criticos(s, "x+" if sinal > 0 else "x-").local
    if not c or not momento:
        return s.ix
    ml = c.fator * s.ix / _comprimida(s, "x", sinal)
    return s.ix * _fator_flexao(math.sqrt(abs(momento) / KN / ml))


def _inercia_da_cantoneira(s: SecaoDobrada, momento: float, sinal: float) -> float:
    """Para a flecha no plano da carga com a seção livre: (Ix·Iy − Ixy²)/Iy, reduzida pelo pior dos dois eixos principais."""
    p = nos_eixos_principais(s)
    reducao = 1.0
    for e, f in (("x", math.cos(p.giro)), ("y", math.sin(p.giro))):
        lado = math.copysign(1.0, sinal * f)
        c = criticos(p, e + ("+" if lado > 0 else "-")).local
        if c:
            ml = c.fator * (p.ix if e == "x" else p.iy) / _comprimida(p, e, lado)
            reducao = min(reducao, _fator_flexao(math.sqrt(abs(momento * f) / KN / ml)))
    return reducao * (s.ix * s.iy - s.ixy ** 2) / s.iy


def inercia_lateral(s: SecaoAco) -> float:
    """Inércia (m⁴) para a flecha no plano das mesas; na cantoneira, com a seção livre."""
    return (s.ix * s.iy - s.ixy ** 2) / s.ix if s.forma == pd.L else s.iy


# --- cortante -----------------------------------------------------------------------------------------------------
def _cortante(largura: float, t: float, quantas: int, kv: float, fy: float) -> Resistencia:
    """9.8.3."""
    esbeltez, raiz = largura / t, math.sqrt(E * kv / fy)
    if esbeltez <= 1.08 * raiz:
        modo, v = "Escoamento por cisalhamento", 0.6 * fy * largura * t
    elif esbeltez <= 1.4 * raiz:
        modo, v = "Flambagem por cisalhamento", 0.65 * t ** 2 * math.sqrt(kv * fy * E)
    else:
        modo, v = "Flambagem por cisalhamento", 0.905 * E * kv * t ** 3 / largura
    return _resistencia([(modo, quantas * v / GAMA * KN)],
                        [Passo("h/t", esbeltez, "", "9.8.3"), Passo("kv", kv, "", "9.8.3"), Passo("almas", quantas)])


def cortante_y(s: SecaoAco, aco: Aco, enrijecedores: float = math.inf) -> Resistencia:
    """9.8.3, força no plano da alma; `enrijecedores`: distância entre eles (m)."""
    s = _dobrada(s)
    a = enrijecedores / s.alma_plana
    limite = 200 if math.isinf(enrijecedores) else 300
    if s.alma_plana / s.tw > limite:
        raise NaoPrevisto(f"alma com h/t acima de {limite} (Tabela 4)")
    if s.forma == pd.L:
        return _cortante(s.alma_plana, s.tw, 1, 1.2, aco.fy)                    # aba com a borda livre (D-3062)
    return _cortante(s.alma_plana, s.tw, s.almas, 5.0 if a > 3 else 5 + 5 / a ** 2, aco.fy)


def cortante_x(s: SecaoAco, aco: Aco) -> Resistencia:
    """Força no plano das mesas. A 9.8.3 só trata da alma: as mesas seguem as mesmas expressões, com kv = 1,2 na de borda livre
    (D-3062)."""
    s = _dobrada(s)
    mesas = 1 if s.forma in (pd.CARTOLA, pd.L) else 4 if s.forma in CAIXAS and not s.solda_continua else 2
    return _cortante(s.mesa_plana, s.tw, mesas, 1.2 if s.bordas_livres else 5.0, aco.fy)


# --- força concentrada --------------------------------------------------------------------------------------------
# (α, αr, αc, αh, ri/t máximo): chave (mesa conectada, com enrijecedor de borda, duas mesas carregadas, força interna)
_U_ENRUGAMENTO = {
    (True, True, False, False): (4.6, 0.14, 0.35, 0.02, 9), (True, True, False, True): (15.8, 0.23, 0.14, 0.01, 5),
    (True, True, True, False): (8.6, 0.08, 0.12, 0.048, 12), (True, True, True, True): (23, 0.10, 0.08, 0.031, 12),
    (False, True, False, False): (4.3, 0.14, 0.35, 0.02, 5), (False, True, False, True): (15.8, 0.23, 0.14, 0.01, 5),
    (False, True, True, False): (15.8, 0.32, 0.05, 0.04, 3), (False, True, True, True): (25.9, 0.52, 0.15, 0.001, 3),
    (False, False, False, False): (4.6, 0.40, 0.60, 0.03, 2), (False, False, False, True): (14.9, 0.32, 0.10, 0.01, 1),
    (False, False, True, False): (2, 0.11, 0.37, 0.01, 1), (False, False, True, True): (14, 0.47, 0.25, 0.04, 1)}
_Z_ENRUGAMENTO = _U_ENRUGAMENTO | {
    (True, True, False, True): (15.8, 0.23, 0.14, 0.01, 5.5), (True, True, True, False): (10.3, 0.05, 0.16, 0.052, 12),
    (True, True, True, True): (25.9, 0.07, 0.07, 0.04, 12), (False, True, False, False): (5.7, 0.09, 0.02, 0.001, 5)}
_CARTOLA_ENRUGAMENTO = {
    (True, False, False): (4, 0.25, 0.68, 0.04, 5), (True, False, True): (19.5, 0.13, 0.13, 0.04, 10),
    (True, True, False): (10.3, 0.10, 0.07, 0.03, 10), (True, True, True): (11.5, 0.14, 0.22, 0.02, 10),
    (False, False, False): (4, 0.25, 0.68, 0.04, 4), (False, False, True): (19.5, 0.13, 0.13, 0.04, 4)}


def forca_concentrada(s: SecaoAco, aco: Aco, comprimento: float, interna: bool, duas_mesas: bool = False,
                      conectada: bool = False) -> Resistencia:
    """Anexo D: força ou reação que comprime a alma num `comprimento` (m) da barra, sem enrijecedor transversal, soma das almas.
    `interna`: a mais de 1,5·h da ponta, ou de 2,5·h em U e Z com mesa conectada e duas mesas carregadas; antes disso é de extremidade
    (D-3062). `duas_mesas`: há força na mesa oposta a menos de 1,5·h. `conectada`: mesa presa no apoio."""
    s = _dobrada(s)
    if s.forma == pd.L:
        raise NaoPrevisto("cantoneira apoiada pela mesa: o Anexo D da NBR 14762 não traz; ligue a aba no apoio")
    t, h, c = s.tw, s.alma_plana, max(comprimento, 0.020)
    if s.forma == pd.CARTOLA:
        tabela, chave = _CARTOLA_ENRUGAMENTO, (conectada, duas_mesas, interna)
    else:
        com_borda = s.forma in (pd.UE, pd.ZE, pd.CAIXA_UE)                               # sem enrijecedor de borda a tabela só traz mesa solta
        tabela = _Z_ENRUGAMENTO if s.forma in (pd.Z, pd.ZE) else _U_ENRUGAMENTO
        chave = (conectada and com_borda, com_borda, duas_mesas, interna)
    if chave not in tabela:
        raise NaoPrevisto("cartola solta do apoio com as duas mesas carregadas (Tabela D.4)")
    alfa, ar, ac, ah, raio_max = tabela[chave]
    c_max = 200 if s.forma == pd.CARTOLA else 210
    for nome, valor, limite in (("h/t", h / t, 200), ("c/t", c / t, c_max), ("c/h", c / h, 2), ("ri/t", s.raio_interno / t, raio_max)):
        if valor > limite * (1 + 1e-9):
            raise NaoPrevisto(f"força concentrada com {nome} = {valor:.2f}, acima de {limite} (NBR 14762, Anexo D)")
    f = (alfa * t ** 2 * aco.fy * (1 - ar * math.sqrt(s.raio_interno / t)) * (1 + ac * math.sqrt(c / t)) * (1 - ah * math.sqrt(h / t)))
    passos = [Passo("α", alfa, "", "Anexo D"), Passo("αr", ar), Passo("αc", ac), Passo("αh", ah), Passo("c", c * 1000, "mm", "D.2"),
              Passo("almas", s.almas)]
    return _resistencia([("Esmagamento da alma", s.almas * f / GAMA_CONCENTRADA * KN)], passos)


# --- esforços combinados ------------------------------------------------------------------------------------------
def interacao(n: float, n_rd: float, mx: float, mx_rd: float, my: float = 0.0, my_rd: float = math.inf) -> float:
    """9.9: aproveitamento com força axial e momentos (passa até 1,0)."""
    return abs(n) / n_rd + abs(mx) / mx_rd + abs(my) / my_rd


def momento_e_cortante(m: float, m0_rd: float, v: float, v_rd: float, enrijecida: bool = False) -> float:
    """9.8.4, na mesma seção. `m0_rd` é o de início de escoamento (9.8.2.1). Com enrijecedores transversais, a interação só conta com
    m/m0 > 0,5 e v/v_rd > 0,7."""
    a, b = abs(m) / m0_rd, abs(v) / v_rd
    if not enrijecida:
        return a ** 2 + b ** 2
    return max(a, b, (0.6 * a + b) / 1.3 if a > 0.5 and b > 0.7 else 0.0)
