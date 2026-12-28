"""MET.9g: terça contínua com transpasse lançada no edifício metálico, com os esforços do pórtico (D-3320). Sem Qt.

A linha inteira é uma peça só, do primeiro ao último pórtico. As resistências, a divisão dos esforços no transpasse e os parafusos são os de
`terca_continua`, os mesmos da calculadora; os vãos, os travamentos e os esforços vêm do pórtico, que já tem a rigidez dos dois perfis no
transpasse. Só a carga variável em vãos alternados sai da viga contínua sobre apoios fixos, somada às combinações sem vento.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import terca_continua as tc
from estructo.aco.materiais import Aco, E
from estructo.aco.secoes import SecaoAco

NO_APOIO = 0.05                              # m: do meio do transpasse ao eixo da viga que apoia a terça
DESPREZIVEL = 1e-3                           # kN e kN·m
VARIAVEL = "Variável"


@dataclass(frozen=True)
class Continua:
    """O que a geometria do edifício diz da linha. Abscissas em m, do início da barra."""
    comprimento: float
    apoios: tuple[float, ...]
    travados: tuple[float, ...]                                  # fora dos apoios
    transpasses: tuple[tuple[float, float, float], ...]          # os da barra: (abscissa, para trás, para a frente)
    altura: tuple[float, float, float]                           # eixos da seção, no espaço
    largura: tuple[float, float, float]
    variavel: float                                              # kN/m, para baixo
    trechos: tuple[tuple[float, float, float], ...] = ()         # AS.9d: (de, até, kN/m) da variável a mais junto de um vão da cobertura

    @property
    def cortes(self) -> tuple[float, ...]:
        """Os apoios e as pontas livres."""
        pontas = [p for p in (0.0, self.comprimento) if min((abs(p - a) for a in self.apoios), default=math.inf) > NO_APOIO]
        return tuple(sorted((*self.apoios, *pontas)))

    def linha(self) -> tc.Linha:
        if len(self.apoios) < 3:
            raise ba.NaoPrevisto("o transpasse pede uma terça contínua sobre três apoios ou mais")
        cortes, lados, usados = self.cortes, [], set()
        for x in cortes[1:-1]:
            k = next((k for k, t in enumerate(self.transpasses) if abs(t[0] - x) <= NO_APOIO), None)
            usados.add(k)
            lados.append(self.transpasses[k][1:] if k is not None and self.apoios[0] < x < self.apoios[-1] else (0.0, 0.0))
        if len(usados - {None}) < len(self.transpasses):
            raise ba.NaoPrevisto("há transpasse fora dos apoios da terça: refaça a macro de terças")
        livres = tuple(i for i, ponta in ((0, cortes[0]), (len(cortes) - 2, cortes[-1])) if ponta not in self.apoios)
        vaos = tuple(b - a for a, b in itertools.pairwise(cortes))
        return tc.Linha(vaos, tuple(lados), (1.0,) * len(vaos), 1.0, livres)

    def dos_trechos(self) -> dict[int, float]:
        """{vão: a carga uniforme que dá nos apoios o mesmo engaste perfeito que os `trechos` nele}: qeq = 6/L³·∫q·x·(L − x)dx, a média dos momentos de engaste de cada ponta
        (Hibbeler, Structural Analysis, tabela de fixed-end moments) sobre o L²/12 da uniforme. No balanço, o momento na raiz: 2/L²·∫q·x dx."""
        saida = {}
        for i, (a, b) in enumerate(itertools.pairwise(self.cortes)):
            vao, livre_no_inicio, livre_no_fim = b - a, a not in self.apoios, b not in self.apoios
            for de, ate, q in self.trechos:
                p, r = max(de, a) - a, min(ate, b) - a
                if r <= p:
                    continue
                x1, x2 = (r * r - p * p) / 2, (r**3 - p**3) / 3
                raiz = x1 if livre_no_fim else vao * (r - p) - x1
                saida[i] = saida.get(i, 0.0) + q * (2 * raiz / vao**2 if livre_no_inicio or livre_no_fim else 6 * (vao * x1 - x2) / vao**3)
        return saida

    def por_vao(self, s: SecaoAco, extremo: SecaoAco) -> tuple[SecaoAco, ...]:
        """A seção de cada vão da linha: o balanço tem a do vão vizinho, que é o mesmo perfil."""
        emendas = sorted(t[0] for t in self.transpasses)
        peca = [sum(x < (a + b) / 2 for x in emendas) for a, b in itertools.pairwise(self.cortes)]
        return tuple(extremo if len(emendas) > 1 and k in (0, len(emendas)) else s for k in peca)

    def flambagem(self) -> tuple[tuple[float, float], ...]:
        """(KLx, KLy) de cada vão, rotulado nos apoios e, de lado, nos travamentos."""
        saida = []
        for a, b in itertools.pairwise(self.cortes):
            k = bc.K_FLAMBAGEM[bc.BIAPOIADA if a in self.apoios and b in self.apoios else bc.BALANCO]
            entre = [a, *(x for x in self.travados if a < x < b), b]
            saida.append((k * (b - a), k * max(q - p for p, q in itertools.pairwise(entre))))
        return tuple(saida)


@dataclass(frozen=True)
class Parafusos:
    diametro: float = 0.0                                        # m; zero: não verifica
    classe: str = "ASTM A307"
    na_ponta: int = 2
    no_suporte: int = 2
    borda: float = 0.04


def montar(c: Continua, s: SecaoAco, aco: Aco, parafusos: Parafusos, telha: bool = False, anexo_f: bool = False,
           extremo: SecaoAco | None = None) -> tc._Terca:
    """`telha`: segura a mesa de cima ao longo da linha; `anexo_f`: e vale o Anexo F na sucção (D-3321). `extremo`: a seção do primeiro e do último
    perfil da linha (D-3323)."""
    if not do.e_dobrada(s) or s.forma not in ("U", "Ue"):
        raise ba.NaoPrevisto("o transpasse é para terça de perfil U ou Ue dobrado")
    linha, perfis = c.linha(), c.por_vao(s, extremo or s)
    linha = replace(linha, inercias=tuple(p.ix / s.ix for p in perfis))
    minimo = tc.TRANSPASSE_MINIMO * s.h
    menor = min((min(t) for k, t in enumerate(linha.transpasses, 1) if linha.transpassa(k)), default=0.0)
    if menor < minimo - 1e-3:
        raise ba.NaoPrevisto(f"o transpasse tem de ter pelo menos 1,5 vez a altura do perfil de cada lado do apoio ({minimo * 1000:.0f} mm)")
    if parafusos.borda >= menor - 1e-6:
        raise ba.NaoPrevisto("os parafusos da ponta do transpasse estão além do apoio: diminua a distância deles até a ponta da terça nos critérios")
    if any(b - a < 0.1 * v for (a, b), v in zip(map(linha.trecho_simples, range(len(linha.vaos))), linha.vaos, strict=True)):
        raise ba.NaoPrevisto("os transpasses não cabem no vão")
    d = bc.DadosBarra(perfil=s.nome, esquema=bc.CONTINUA, numero_vaos=len(linha.vaos), vao=max(linha.vaos), parafuso_diametro=parafusos.diametro,
                      parafuso_classe=parafusos.classe, parafusos_ponta=parafusos.na_ponta, parafusos_suporte=parafusos.no_suporte,
                      parafuso_borda=parafusos.borda, mesa_contida=telha, succao_na_telha=anexo_f)
    return tc._Terca(d, perfis, aco, linha, c.travados, c.flambagem(), True)


# --- esforços -------------------------------------------------------------------------------------------------------
def em_pares(x: np.ndarray) -> np.ndarray:
    """Índices das estações, aos pares por trecho, como `Esforcos` os quer: o esforço salta nos nós."""
    i = np.flatnonzero(np.diff(x) > 1e-9)
    return np.stack([i, i + 1], axis=1).ravel()


def esforcos(x: np.ndarray, esf: np.ndarray, w: np.ndarray | None = None) -> bc.Esforcos:
    """`esf`: ponto × (N, Vy, Vz, T, My, Mz) locais do pórtico, para os sinais de `barra_carregada`: momento positivo traciona a mesa de baixo e o
    cortante é a derivada dele, com dMy/dx = Vz e dMz/dx = −Vy no pórtico."""
    zero = np.zeros(len(x))
    return bc.Esforcos(x, -esf[:, 4], -esf[:, 2], zero if w is None else w, esf[:, 5], -esf[:, 1], zero, 0.0)


def _interno(t: tc._Terca) -> SecaoAco:
    """A seção de inércia relativa 1."""
    return t.perfis[t.linha.inercias.index(1.0)]


def _tirada(c: Continua, linha: tc.Linha, nas_mesas: tc.Linha, x: np.ndarray, q: float, vaos: tuple[int, ...]) -> np.ndarray:
    """(m, v, w) nos dois eixos, por tirar `q` dos `vaos`."""
    base = tc._base_dos_vaos(linha, nas_mesas, c.travados, vaos)
    return np.array([-q * eixo[2] * np.interp(x, base.x, v) for eixo, g in ((c.altura, base.qy), (c.largura, base.qx)) for v in (g.m, g.v, g.w)])


def acrescimos(c: Continua, t: tc._Terca, x: np.ndarray, todos: bool = False) -> dict[str, bc.Esforcos]:
    """O que muda na carga variável (característica) quando ela sai dos outros vãos, na viga contínua sobre apoios fixos. `wy`, `wx`: flecha·EI do
    perfil interno. `todos`: também os arranjos espelhados da linha simétrica, para a conta de cada apoio."""
    trechos = c.dos_trechos()
    if not c.variavel and not trechos:
        return {}
    linha, s = t.linha, _interno(t)
    vaos, nas_mesas = linha.vaos, replace(linha, inercias=tuple(p.iy / s.iy for p in t.perfis))
    simetrica = not todos and not trechos and all(abs(a - b) < 1e-6 for a, b in zip((*vaos, *linha.inercias), (*reversed(vaos), *reversed(linha.inercias)), strict=True)) and len(linha.balancos) != 1 and all(
        abs(a[0] - b[1]) + abs(a[1] - b[0]) < 1e-6 for a, b in zip(linha.transpasses, reversed(linha.transpasses), strict=True))
    dentro = x.copy()
    dentro[0::2] += 1e-7
    dentro[1::2] -= 1e-7
    saida = {}
    for nome, vaos_com_q in tc.alternancias(len(vaos), simetrica).items():
        sem = tuple(i for i in range(len(vaos)) if i not in vaos_com_q)
        soma = _tirada(c, linha, nas_mesas, dentro, c.variavel, sem)
        for i in trechos.keys() & set(sem):
            soma = soma + _tirada(c, linha, nas_mesas, dentro, trechos[i], (i,))
        saida[nome] = bc.Esforcos(x, *soma, 0.0)
    return saida


# --- verificação ----------------------------------------------------------------------------------------------------
def verificar(t: tc._Terca, c: Continua, nomes: list[str], x: np.ndarray, esf: np.ndarray, com_variavel: dict[int, float]) -> tuple[bc._Pior, list[str]]:
    """`esf`: combinação × estação × 6 do pórtico. `com_variavel`: combinação sem vento → fator da carga variável, para alternar os vãos."""
    i = em_pares(x)
    x, esf, pior = x[i], esf[:, i], bc._Pior()
    malha = esforcos(x, np.zeros((len(x), 6)))
    fixos, n = tc._iguais_nas_combinacoes(t, malha), -esf[..., 0]
    casos_n = {k: tc._casos_n(t, malha, k) for k, tem in ((True, n.max() > DESPREZIVEL), (False, n.min() < -DESPREZIVEL)) if tem}
    ne, tem_my = tc._flambagem_elastica(t), np.abs(esf[..., 5]).max() > DESPREZIVEL
    alternados = acrescimos(c, t, x)
    for k, nome in enumerate(nomes):
        e = esforcos(x, esf[k])
        axiais = np.where(np.abs(n[k]) > DESPREZIVEL, n[k], 0.0)
        tc._verificar_combinacao(pior, t, e, axiais, nome, fixos, casos_n, ne, tem_my)
        for qual, mais in alternados.items() if com_variavel.get(k) else ():
            tc._verificar_combinacao(pior, t, e + mais * com_variavel[k], axiais, f"{nome}, {qual}", fixos, casos_n, ne, tem_my)
    if casos_n:
        tc._esbeltez(pior, t, True in casos_n)
    return pior, notas(t, c.variavel or bool(c.trechos))


def notas_da_telha(anexo_f: bool, motivo: str) -> list[str]:
    """`motivo`: por que o Anexo F não valeu; vazio quando valeu."""
    if not anexo_f:
        return ["A telha segura a mesa de cima (critério do edifício). Na sucção vale a flambagem lateral entre travamentos."]
    if motivo:
        return [f"A telha segura a mesa de cima (critério do edifício). Sucção sem o Anexo F: {motivo}."]
    return ["A telha segura a mesa de cima (critério do edifício). Na sucção, fora da região dos apoios, vale a maior resistência entre a "
            "flambagem lateral e o Anexo F da NBR 14762. Confira a telha, os parafusos dela e o travamento das duas mesas nos apoios (F.1)."]


def _sem_anexo_f(t: tc._Terca, i: int) -> str:
    try:
        if t.d.succao_na_telha:
            tc._sob_telha(t, i)
    except ba.NaoPrevisto as motivo:
        return str(motivo)
    return ""


def notas(t: tc._Terca, variavel: float) -> list[str]:
    def m(v: float) -> str:
        return f"{v:.2f}".replace(".", ",")
    lados = sorted({v for par in t.linha.transpasses for v in par if v})
    de_quanto = f"{m(lados[0])} m" if len(lados) == 1 else f"de {m(lados[0])} a {m(lados[-1])} m"
    texto = [f"Linha contínua com vãos de {' + '.join(m(v) for v in t.linha.vaos)} m e transpasse {de_quanto if len(lados) > 1 else 'de ' + de_quanto} "
             "para cada lado do apoio. No transpasse trabalham os dois perfis."]
    if len({p.nome for p in t.perfis}) > 1:
        texto.append(f"Vãos extremos em {t.perfis[0].nome}, com a chapa mais grossa; os outros em {_interno(t).nome}.")
    if variavel:
        texto.append("Sobrecarga em vãos alternados: só nas combinações sem vento.")
    d = t.d
    if d.mesa_contida:
        motivos = {i + 1: m for i in range(len(t.perfis)) if (m := _sem_anexo_f(t, i))}
        iguais = len(motivos) == len(t.perfis) and len(set(motivos.values())) == 1
        texto += notas_da_telha(d.succao_na_telha, next(iter(motivos.values())) if iguais else "; ".join(f"no vão {k}, {m}" for k, m in motivos.items()))
    if not d.parafuso_diametro:
        texto.append("Os parafusos do transpasse e do suporte não estão verificados.")
    return texto


def flechas(t: tc._Terca, c: Continua, nomes: list[str], x: np.ndarray, w: np.ndarray, esf: np.ndarray, com_variavel: dict[int, float],
            limite: float, fator: float) -> bc._Pior:
    """Flecha de cada vão em relação à reta entre os apoios, com a inércia efetiva do maior momento de serviço dele (9.8.5). `w`: combinação rara ×
    estação, para baixo (m); `fator`: inércia do perfil do pórtico sobre a do verificado."""
    i = em_pares(x)
    x, w, esf, pior = x[i], w[:, i] * fator, esf[:, i], bc._Pior()
    s, linha = _interno(t), t.linha
    alternados = acrescimos(c, t, x)
    for k, nome in enumerate(nomes):
        e = esforcos(x, esf[k], w[k])
        estados = [(nome, e.mx, e.wy)]
        for qual, mais in alternados.items() if com_variavel.get(k) else ():
            f = com_variavel[k]
            # para baixo: a flecha no plano da alma e a no das mesas, projetadas na vertical
            desce = f * (mais.wy * c.altura[2] / s.ix + mais.wx * c.largura[2] / s.iy) / (E * 1e3)
            estados.append((f"{nome}, {qual}", e.mx + f * mais.mx, e.wy + desce))
        for combo, mx, desce in estados:
            for v, (a, b) in enumerate(itertools.pairwise(linha.apoios)):
                dentro = (x >= a - 1e-6) & (x <= b + 1e-6)
                a1, b1 = linha.trecho_simples(v)
                m = np.where((x >= a1) & (x <= b1), mx, 0.0)
                razao = min(do.inercia_efetiva(t.perfis[v], _acima(float(np.maximum(j * m, 0.0).max())), j) for j in (1.0, -1.0)) / t.perfis[v].ix
                pa, pb = (float(np.interp(p, x, desce)) for p in (a, b))
                if v in linha.balancos:
                    pa = pb = pb if v == 0 else pa
                rel = np.where(dentro, np.abs(desce - pa - (pb - pa) * (x - a) / (b - a)), 0.0) / razao
                j, vao = int(rel.argmax()), (b - a) * (2.0 if v in linha.balancos else 1.0)
                if rel[j] > 1e-7:
                    pior(bc.Verificacao("Flecha", float(rel[j]) * 1e3, vao / limite * 1e3, "mm", float(rel[j]) * limite / vao, combo,
                                        f"vão/{vao / rel[j]:.0f}, limite vão/{limite:.0f}", float(x[j]), "Tabela B.1"))
    return pior


def _acima(m: float) -> float:
    """Arredonda para cima (kN·m), para reaproveitar a conta da seção efetiva."""
    return math.ceil(m * 20 - 1e-9) / 20
