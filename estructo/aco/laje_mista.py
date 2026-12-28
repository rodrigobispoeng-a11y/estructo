"""Laje mista com fôrma de aço incorporada (steel deck), AS.9f (D-3677 e D-3678): NBR 8800:2024, Anexo N, e a fôrma pela NBR 14762:2010. Sem Qt.

Tudo por metro de largura, em kN e m; tensões em MPa. Na concretagem a fôrma trabalha sozinha, contínua nos apoios e nas escoras (N.2, N.4.1); depois
da cura, cada vão da laje é simplesmente apoiado (N.3). O que depende de dado que o catálogo não tem sai em `sem_verificar`, com o motivo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache, partial

import numpy as np

from estructo.aco.materiais import E, GAMA_A1
from estructo.modelo.catalogo_steel_deck import DadosDeck, sobrecarga_da_tabela
from estructo.modelo.produtos_fechamento import Produto
from estructo.normas import materiais_6118 as mt

GAMA_C = 1.4
# Tabela 1 da NBR 8800:2024. Construção: peso do aço 1,15; o concreto fresco é variável (N.4.3), 1,30. Uso: aço 1,25, concreto moldado no local
# 1,35, elementos construtivos em geral 1,50, variáveis 1,50
OBRA_ACO, OBRA_VARIAVEL = 1.15, 1.30
USO_ACO, USO_CONCRETO, USO_REVESTIMENTO, USO_VARIAVEL = 1.25, 1.35, 1.50, 1.50
SOBRECARGA_DE_OBRA, LINHA_DE_OBRA = 1.0, 2.2        # kN/m² e kN/m (N.4.1.3)
PARTES = 32                                         # elementos por vão na viga contínua
CONCRETAGEM, SERVICO = "Concretagem", "Em serviço"
BALANCO_CURTO = 0.30                                # m


@dataclass(frozen=True)
class Item:
    fase: str
    nome: str
    solicitante: float
    limite: float
    unidade: str
    norma: str

    @property
    def aproveitamento(self) -> float:
        return self.solicitante / self.limite if self.limite > 0 else math.inf

    @property
    def ok(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-6

    @property
    def quanto(self) -> str:
        """O que não atende nunca aparece como «100 %»."""
        if not math.isfinite(self.aproveitamento):
            return "fora da tabela" if self.norma == "Catálogo" else "não passa"
        return f"{100 * self.aproveitamento:.0f} %" if self.ok else f"{math.ceil(100 * self.aproveitamento):d} %"


@dataclass
class Laje:
    """Uma chapa sobre os apoios dela e a laje que ela carrega."""
    itens: list[Item] = field(default_factory=list)
    sem_verificar: list[str] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)
    vaos: tuple[float, ...] = ()                # m, sem as escoras
    distribuicao: object = None                 # as barras que a carga concentrada pede (AS.9i)


# --- a fôrma contínua -----------------------------------------------------------------------------------------------
class _Continua:
    """Viga de inércia constante sobre apoios simples, resolvida para a carga de 1 kN/m em cada vão e de 1 kN em cada nó. Elemento de Euler e
    Bernoulli com as cargas equivalentes exatas: momentos, reações e flechas nos nós são os da solução analítica."""

    def __init__(self, comprimento: float, apoios, ei: float) -> None:
        marcas = sorted({0.0, comprimento, *apoios})
        marcas = [x for i, x in enumerate(marcas) if i == 0 or x - marcas[i - 1] > 1e-6]
        self.vaos = list(zip(marcas, marcas[1:]))
        self.x = np.concatenate([[0.0], *(np.linspace(a, b, PARTES + 1)[1:] for a, b in self.vaos)])
        self.apoios = [int(np.argmin(abs(self.x - a))) for a in apoios]
        n, h = len(self.x), np.diff(self.x)
        k = np.zeros((2 * n, 2 * n))
        f = np.zeros((2 * n, len(self.vaos) + n))
        for i, c in enumerate(h):
            g = slice(2 * i, 2 * i + 4)
            k[g, g] += ei / c ** 3 * np.array([[12, 6 * c, -12, 6 * c], [6 * c, 4 * c * c, -6 * c, 2 * c * c], [-12, -6 * c, 12, -6 * c],
                                               [6 * c, 2 * c * c, -6 * c, 4 * c * c]])
            f[g, i // PARTES] -= np.array([c / 2, c * c / 12, c / 2, -c * c / 12])
        f[2 * np.arange(n), len(self.vaos) + np.arange(n)] -= 1.0
        livres = np.setdiff1d(np.arange(2 * n), 2 * np.array(self.apoios))
        d = np.zeros_like(f)
        d[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
        r = (k @ d - f)[2 * np.array(self.apoios)]                    # nos apoios
        self.reacoes = r[:, :len(self.vaos)]
        self.flechas = -d[::2, :len(self.vaos)]
        # momento e cortante por equilíbrio do lado esquerdo; o cortante de cada lado do nó
        dx = np.maximum(self.x[:, None] - self.x[None, :], 0.0)
        momento = dx[:, self.apoios] @ r
        cortante = np.array([(self.x[:, None] > self.x[self.apoios] - 1e-9 * (lado == 1)) @ self.reacoes for lado in (0, 1)])
        for j, (a, b) in enumerate(self.vaos):
            carregado = np.clip(self.x - a, 0.0, b - a)
            momento[:, j] -= carregado * (np.maximum(self.x - a, 0.0) - carregado / 2)
            cortante[:, :, j] -= carregado
        momento[:, len(self.vaos):] -= dx
        self.momento, self.linha, self.cortante = momento[:, :len(self.vaos)], momento[:, len(self.vaos):], cortante


@lru_cache(maxsize=128)
def _continua(comprimento: float, apoios: tuple[float, ...], ei: float) -> _Continua:
    """As chapas iguais se repetem pelas faixas, pelos andares e a cada mudança na tela."""
    return _Continua(comprimento, apoios, ei)


def _alma(produto: Produto, d: DadosDeck) -> float:
    """kN/m: força cortante resistente das almas da fôrma, no plano vertical (NBR 14762:2010, 9.8.3), sem contar as mossas."""
    h, t = math.hypot(produto.altura, produto.rampa) * 1000, d.t
    kv, esbeltez = 5.0, h / t
    if esbeltez <= 1.08 * math.sqrt(E * kv / d.fy):
        v = 0.6 * d.fy * h * t
    elif esbeltez <= 1.4 * math.sqrt(E * kv / d.fy):
        v = 0.65 * t * t * math.sqrt(kv * d.fy * E)
    else:
        v = 0.905 * E * kv * t ** 3 / h
    return v / GAMA_A1 / 1000 * (2 / produto.passo) * produto.altura * 1000 / h


def concretagem(produto: Produto, d: DadosDeck, comprimento: float, apoios, escoras: int, g_chapa: float, g_concreto: float,
                gama: float = 25.0) -> tuple[list[Item], list[str], list[str]]:
    """(verificações, o que faltou, notas) da fôrma na concretagem. `apoios` em m a partir da ponta da chapa; cargas em kN/m²."""
    fase, itens, faltou, notas = CONCRETAGEM, [], [], []
    if not (d.fy and d.modulo and d.inercia):
        return [], ["a fôrma na concretagem: falta no catálogo o fy, o módulo resistente ou a inércia dela"], []
    todos = [x for a, b in zip(apoios, apoios[1:]) for x in np.linspace(a, b, escoras + 2)[:-1]] + [apoios[-1]]
    v = _continua(round(float(comprimento), 6), tuple(round(float(x), 6) for x in todos), E * 1000 * d.inercia * 1e-12)
    limites = np.array([b - a if a >= todos[0] - 1e-6 and b <= todos[-1] + 1e-6 else 2 * (b - a) for a, b in v.vaos])      # no balanço, o dobro

    def flecha(q: float) -> tuple[float, int]:
        """(m, vão) da que mais se aproxima do limite; todos os vãos concretados."""
        w = abs(v.flechas.sum(axis=1)) * q
        no_vao = [w[i * PARTES:(i + 1) * PARTES + 1].max() for i in range(len(v.vaos))]
        i = max(range(len(no_vao)), key=lambda i: no_vao[i] / min(limites[i] / 180, 0.020))
        return no_vao[i], i
    w = abs(v.flechas.sum(axis=1)) * (g_chapa + g_concreto)
    if any(w[i * PARTES:(i + 1) * PARTES + 1].max() > lim / 250 for i, lim in enumerate(limites)):       # N.4.1.4
        g_concreto += gama * 0.7 * w.max()
        notas.append(f"Empoçamento: o peso do concreto cresce {gama * 0.7 * w.max():.2f} kN/m² na concretagem (N.4.1.4).".replace(".", ",", 1))
    qa, qc, qs = OBRA_ACO * g_chapa, OBRA_VARIAVEL * g_concreto, OBRA_VARIAVEL * SOBRECARGA_DE_OBRA

    def pior(r, sinal: float):
        """A chapa em todos os vãos e o concreto (e a gente em cima dele) só nos que pioram: a sequência de concretagem (N.4.1.2)."""
        so_os_que_pioram = np.maximum(sinal * r, 0.0).sum(axis=-1)
        return sinal * r.sum(axis=-1) * qa + so_os_que_pioram * qc, so_os_que_pioram * qs
    mpos, mneg = (base + np.maximum(gente, OBRA_VARIAVEL * LINHA_DE_OBRA * np.maximum(sinal * v.linha, 0.0).max(axis=1))
                  for sinal in (1.0, -1.0) for base, gente in [pior(v.momento, sinal)])
    m = np.maximum(mpos, mneg)
    mrd = d.modulo * 1e-9 * d.fy * 1000 / GAMA_A1
    itens.append(Item(fase, "Momento positivo na fôrma", float(mpos.max()), mrd, "kN·m/m", "N.2.1.1"))
    if mneg.max() > 1e-6:
        itens.append(Item(fase, "Momento negativo na fôrma", float(mneg.max()), mrd, "kN·m/m", "N.2.1.1"))
    cortante = np.maximum(sum(pior(v.cortante, 1.0)), sum(pior(v.cortante, -1.0))).max(axis=0)
    if d.t:
        vrd = _alma(produto, d)
        itens.append(Item(fase, "Força cortante na fôrma", float(cortante.max()), vrd, "kN/m", "NBR 14762, 9.8.3"))
        itens.append(Item(fase, "Momento com cortante na fôrma", float(((m / mrd) ** 2 + (cortante / vrd) ** 2).max()), 1.0, "", "NBR 14762, 9.8.4"))
    else:
        faltou.append("a força cortante na fôrma: falta no catálogo a espessura sem o zinco")
    reacoes = sum(pior(v.reacoes, 1.0))
    na_ponta = [k for k, a in enumerate(v.apoios) if a in (v.apoios[0], v.apoios[-1])]
    for nome, limite, valores in (("Reação na ponta da fôrma", d.reacao_externa, [reacoes[k] for k in na_ponta]),
                                  ("Reação no apoio interno da fôrma", d.reacao_interna, [r for k, r in enumerate(reacoes) if k not in na_ponta])):
        if valores and limite:
            itens.append(Item(fase, nome, float(max(valores)), limite, "kN/m", "NBR 14762, Anexo D"))
        elif valores:
            faltou.append(f"a {nome[0].lower() + nome[1:]}: falta no catálogo a reação máxima")
    x, i = flecha(g_chapa + g_concreto)
    itens.append(Item(fase, "Flecha da fôrma", x * 1000, min(limites[i] / 180, 0.020) * 1000, "mm", "N.2.2"))
    return itens, faltou, notas


# --- a laje mista ---------------------------------------------------------------------------------------------------
def fragilidade(fck: float) -> float:
    """ηc (NBR 6118:2023, 17.2.2)."""
    return min(1.0, (40.0 / fck) ** (1 / 3))


def nervura(produto: Produto, ht: float) -> tuple[float, float]:
    """(largura de baixo, área Av da Figura N.5 entre os prolongamentos das almas), em m e m² por nervura."""
    baixo = produto.passo - produto.crista - 2 * produto.rampa
    k = 2 * produto.rampa / produto.altura                    # quanto a largura cresce por metro de altura
    cheia = min(ht, (produto.passo - baixo) / k) if k else ht                        # daí para cima a nervura vizinha já começou
    return baixo, baixo * cheia + k * cheia ** 2 / 2 + produto.passo * (ht - cheia)


def inercia_mista(produto: Produto, d: DadosDeck, ht: float, fck: float) -> float:
    """m⁴/m, em aço: a média da seção fissurada e da não fissurada, com o módulo do concreto pela metade para a fluência (EN 1994-1-1:2004, 9.8.2(5)
    e 5.4.2.2(11)); Ecs pela NBR 6118:2023, 8.2.8, com agregado de granito."""
    n = 2 * E / mt.ecs(fck)
    a, i, df, tc = d.area * 1e-6, d.inercia * 1e-12, ht - d.cg / 1000, ht - produto.altura
    baixo, _av = nervura(produto, ht)
    bm = (baixo + produto.rampa) / produto.passo              # largura média das nervuras em 1 m
    x = (math.sqrt((n * a) ** 2 + 2 * n * a * df) - n * a)                           # fissurada, com a linha neutra acima da fôrma
    if x > tc:                                                # senão, só o concreto acima dela conta
        x = (tc * tc / 2 + n * a * df) / (tc + n * a)
        fissurada = (tc ** 3 / 12 + tc * (x - tc / 2) ** 2) / n + a * (df - x) ** 2 + i
    else:
        fissurada = x ** 3 / (3 * n) + a * (df - x) ** 2 + i
    return (fissurada + inercia_sem_fissura(produto, d, ht, n)) / 2


def inercia_sem_fissura(produto: Produto, d: DadosDeck, ht: float, n: float) -> float:
    """m⁴/m, em aço: a laje inteira com a fôrma; `n`: a razão entre os módulos do aço e do concreto."""
    a, i, df, tc, hf = d.area * 1e-6, d.inercia * 1e-12, ht - d.cg / 1000, ht - produto.altura, produto.altura
    bm = (nervura(produto, ht)[0] + produto.rampa) / produto.passo
    y = (tc * tc / 2 + bm * hf * (tc + hf / 2) + n * a * df) / (tc + bm * hf + n * a)
    return (tc ** 3 / 12 + tc * (y - tc / 2) ** 2 + bm * hf ** 3 / 12 + bm * hf * (tc + hf / 2 - y) ** 2) / n + a * (df - y) ** 2 + i


def momento_resistente(produto: Produto, d: DadosDeck, ht: float, fck: float) -> float | None:
    """kN·m/m (N.3.1.1.2), com a linha neutra acima da fôrma; None quando ela cai na fôrma."""
    npa = d.area * d.fy / GAMA_A1 / 1000                      # kN/m
    a = npa / (0.85 * fragilidade(fck) * fck * 1000 / GAMA_C)
    return npa * (ht - d.cg / 1000 - a / 2) if a <= ht - produto.altura else None


def cisalhamento_longitudinal(d: DadosDeck, ht: float, vao: float) -> float:
    """kN/m (N.3.1.2.1), com o vão de cisalhamento da carga distribuída, L/4."""
    df = ht * 1000 - d.cg
    return max(0.0, 1000 * df / d.gama_sl * (d.m * d.area / (1000 * vao * 1000 / 4) + d.k) / 1000)


def cortante_vertical(produto: Produto, ht: float, fck: float) -> float:
    """kN/m (N.3.1.3), a favor da segurança: sem armadura longitudinal (ρ = 0, kv = 1) e sem somar a parte da fôrma."""
    _baixo, av = nervura(produto, ht)
    por_metro = av / produto.passo * 1e6                      # mm²/m
    tau = 0.25 * 0.7 * mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO) / GAMA_C * fragilidade(fck)
    return min(tau * 1.2, 0.285 * math.sqrt(fck)) * por_metro / 1000


def em_servico(produto: Produto, d: DadosDeck, vao: float, ht: float, fck: float, g_chapa: float, g_concreto: float, revestimento: float,
               sobrecarga: float) -> tuple[list[Item], list[str]]:
    fase, itens, faltou = SERVICO, [], []
    q = USO_ACO * g_chapa + USO_CONCRETO * g_concreto + USO_REVESTIMENTO * revestimento + USO_VARIAVEL * sobrecarga
    v = q * vao / 2
    if d.area and d.fy and d.cg:
        if (mrd := momento_resistente(produto, d, ht, fck)) is None:
            faltou.append("o momento da laje: a linha neutra cai dentro da fôrma; aumente a laje ou o fck")
        else:
            itens.append(Item(fase, "Momento positivo", q * vao ** 2 / 8, mrd, "kN·m/m", "N.3.1.1"))
        if d.inercia:
            w = 5 * sobrecarga * vao ** 4 / (384 * E * 1000 * inercia_mista(produto, d, ht, fck))
            itens.append(Item(fase, "Flecha da sobrecarga", w * 1000, vao / 350 * 1000, "mm", "N.3.2.2"))
    else:
        faltou.append("o momento da laje: falta no catálogo a área, o centro ou o fy da fôrma")
    pela_tabela = sobrecarga_da_tabela(d, ht, vao)
    if d.m and d.area and d.cg:
        itens.append(Item(fase, "Cisalhamento longitudinal", v, cisalhamento_longitudinal(d, ht, vao), "kN/m", "N.3.1.2"))
    elif d.tabela and pela_tabela is None:
        itens.append(Item(fase, "Sobrecarga da tabela do fabricante", revestimento + sobrecarga, 0.0, "kN/m²", "Catálogo"))
    elif not d.tabela:
        faltou.append("o cisalhamento longitudinal: faltam no catálogo m e k de ensaio ou a tabela de cargas do fabricante")
    if pela_tabela is not None:
        itens.append(Item(fase, "Sobrecarga da tabela do fabricante", revestimento + sobrecarga, pela_tabela, "kN/m²", "Catálogo"))
    itens.append(Item(fase, "Força cortante vertical", v, cortante_vertical(produto, ht, fck), "kN/m", "N.3.1.3"))
    return itens, faltou


def verificar(produto: Produto, d: DadosDeck, comprimento: float, apoios, ht: float, fck: float, g_chapa: float, g_concreto: float, revestimento: float,
              sobrecarga: float, escoras: int = 0, gama: float = 25.0, balanco=None, carga=None,
              meias_mesas=(0.0, 0.0)) -> Laje:
    """Uma chapa de `comprimento` metros sobre `apoios` (m, da ponta dela). `carga`: a `carga_concentrada_deck.Carga` em qualquer ponto dos vãos e
    dos balanços; `meias_mesas`: m do eixo à ponta da mesa da primeira e da última viga."""
    apoios = sorted(apoios)
    laje = Laje(vaos=tuple(b - a for a, b in zip(apoios, apoios[1:])))
    tc = ht - produto.altura
    if tc < 0.05 - 1e-9:                                      # N.5 a
        laje.itens.append(Item(SERVICO, "Concreto sobre a fôrma (mínimo)", 50.0, max(tc, 0.0) * 1000, "mm", "N.5"))
    itens, faltou, laje.notas = concretagem(produto, d, comprimento, apoios, escoras, g_chapa, g_concreto, gama)
    laje.itens += itens
    laje.sem_verificar += faltou
    piores: dict[str, Item] = {}
    for vao in sorted(set(laje.vaos)):
        itens, faltou = em_servico(produto, d, vao, ht, fck, g_chapa, g_concreto, revestimento, sobrecarga)
        laje.sem_verificar += [x for x in faltou if x not in laje.sem_verificar]
        for x in itens:
            if x.nome not in piores or x.aproveitamento > piores[x.nome].aproveitamento:
                piores[x.nome] = x
        if carga is not None:
            _com_a_carga(laje, piores, produto, d, carga, vao, ht, fck, g_chapa, g_concreto, revestimento, sobrecarga)
    for ponta, vao, mesa in ((apoios[0], laje.vaos[0], meias_mesas[0]), (comprimento - apoios[-1], laje.vaos[-1], meias_mesas[1])):
        if ponta > BALANCO_CURTO + 1e-6:
            onde = f"o balanço de {ponta:.2f} m em serviço".replace(".", ",")
            try:
                r = balanco(ponta, vao) if balanco else None
            except ValueError as erro:
                r, onde = None, f"{onde}: {erro}"
            if r is None:
                laje.sem_verificar.append(f"{onde}: sem a armadura negativa")
                continue
            itens = [Item(SERVICO, "Momento negativo no balanço", r.md, r.mrd, "kN·m/m", "NBR 6118, 17.2.2"),
                     Item(SERVICO, "Força cortante no balanço", r.vd, r.vrd, "kN/m", "N.3.1.3"),
                     Item(SERVICO, "Flecha do balanço", r.flecha * 1000, r.limite * 1000, "mm", "N.3.2.2")]
            for x in itens:
                if x.nome not in piores or x.aproveitamento > piores[x.nome].aproveitamento:
                    piores[x.nome] = x
            laje.sem_verificar += [f"{onde}: {t}" for t in r.avisos]
            laje.notas.append(f"No {onde[2:]}, a armadura negativa conta "
                              f"{'só a carga por área' if carga is None else 'a carga por área e a concentrada'}; parede ou guarda-corpo na ponta não entra.")
        elif carga is not None and ponta - min(carga.ao_longo, ponta) / 2 - mesa > ht - d.cg / 1000:              # mais perto, ela desce direto na viga
            laje.sem_verificar.append(f"a carga concentrada na ponta de {100 * ponta:.0f} cm além da viga, sem armadura negativa".replace(".", ","))
    laje.itens += piores.values()
    if tc > 0:                                                # N.3.2.1.2
        laje.notas.append(f"Tela de retração com pelo menos {1000 * tc:.0f} mm²/m em cada direção (N.3.2.1.2); a adotada está na prancha.")
    return laje


def _meia_mesa(edificio, a) -> float:
    from estructo.modelo.vigas_mistas import meia_mesa
    peca = a.peca(edificio)[0]
    return meia_mesa(edificio, a) if peca.perfil else peca.b / 2 if hasattr(peca, "b") else 0.0


def _com_a_carga(laje: Laje, piores: dict, produto: Produto, d: DadosDeck, carga, vao: float, *dados) -> None:
    """AS.9i: as verificações do vão com a carga concentrada e as barras de distribuição do vão que pede mais."""
    from estructo.aco import carga_concentrada_deck as cc
    itens, faltou, barras = cc.verificar(produto, d, carga, vao, *dados)
    laje.sem_verificar += [x for x in faltou if x not in laje.sem_verificar]
    if barras.phi and (laje.distribuicao is None or barras.area > laje.distribuicao.area):
        laje.distribuicao = barras
    for x in itens:
        if (x.fase, x.nome) not in piores or x.aproveitamento > piores[x.fase, x.nome].aproveitamento:
            piores[x.fase, x.nome] = x


# --- as do edifício -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class DoEdificio:
    """A pior situação de cada verificação numa área de steel deck."""
    id: str
    nome: str
    produto: str
    espessura: str
    altura: float
    escoras: int
    itens: tuple[Item, ...]                   # das mais às menos solicitadas, a concretagem primeiro
    sem_verificar: tuple[str, ...]
    notas: tuple[str, ...]
    maior_vao: float
    fonte: str
    distribuicao: object = None

    @property
    def pior(self) -> Item | None:
        return max(self.itens, key=lambda x: x.aproveitamento, default=None)

    @property
    def situacao(self) -> str:
        return "Não atende" if any(not x.ok for x in self.itens) else "Não verificada" if self.sem_verificar else "Atende"


def avisos(projeto, edificio) -> list[tuple[str, bool, str]]:
    """(id da macro, se é erro, texto) para a Central."""
    from estructo.unidades import formatar_numero as num
    saida = []
    for r in resultados(projeto, edificio):
        onde = f"{r.nome} ({r.produto}, {r.espessura}, laje de {num(100 * r.altura, 1)} cm)"
        if reprovadas := [x for x in r.itens if not x.ok]:
            pior = max(reprovadas, key=lambda x: x.aproveitamento)
            quanto = f" com {pior.quanto}" if math.isfinite(pior.aproveitamento) else f" {pior.quanto}"
            mais = f"; e mais {len(reprovadas) - 1} verificação(ões)" if len(reprovadas) > 1 else ""
            saida.append((r.id, True, f"{onde}: {pior.nome[0].lower() + pior.nome[1:]}{quanto}{mais}."))
        if r.sem_verificar:
            saida.append((r.id, False, f"{onde} sem verificar: {'; '.join(r.sem_verificar)}."))
    return saida


def resultados(projeto, edificio) -> list[DoEdificio]:
    """Com o peso do concreto dos critérios do projeto."""
    from estructo.cargas.somatorios import peso_especifico
    return do_edificio(edificio, peso_especifico(projeto, edificio)) if projeto is not None else do_edificio(edificio)


def _sem_repetir(textos) -> tuple[str, ...]:
    return tuple(dict.fromkeys(textos))


def do_edificio(edificio, gama: float = 25.0) -> list[DoEdificio]:
    from estructo.aco import armadura_laje_mista as al
    from estructo.aco import carga_concentrada_deck as cc
    from estructo.aco import vibracao_piso as vp
    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import catalogo_steel_deck as ct
    from estructo.modelo import fechamentos as fc
    from estructo.modelo import produtos_fechamento as pr
    saida = []
    for c, v, faces in csd.horizontais(edificio):
        produto, variante = pr.do_painel(v)
        if produto.linha != pr.DECK:
            continue
        q, lajes, faltou = csd.por_area(v, gama), [], []
        carga = cc.dos_valores(v)
        try:
            d = ct.dados(edificio, produto.nome, variante.nome)
        except ValueError as erro:
            d, faltou = DadosDeck(), [f"os dados do fabricante gravados no projeto ({erro})"]
        maximo, meia = min(v["comprimento"] or produto.comprimento, produto.comprimento), v["recobrimento"] / 2
        for face in faces:
            comprimento = float(face.s[-1])
            fiadas = fc.fiadas(0.0, comprimento, face.apoios, maximo, v["recobrimento"])
            for faixa in csd.faixas(face):
                apoios = [faixa.s0 + x for x in faixa.posicoes]
                for s0, s1 in fiadas:
                    s0, s1 = max(s0, faixa.s0), min(s1, faixa.s1)            # AS.9s: a chapa acaba na borda do vão com requadro
                    if s1 - s0 <= v["recobrimento"] + 1e-9:
                        continue
                    pontas = [x for x, borda in ((s0 + meia, s0 <= faixa.s0 + 1e-9), (s1 - meia, s1 >= faixa.s1 - 1e-9)) if not borda]
                    dela = [a - s0 for a in apoios if s0 - 1e-9 <= a <= s1 + 1e-9]
                    if any(min((abs(x - a) for a in apoios), default=1.0) > fc.NA_LINHA for x in pontas):
                        faltou.append("a chapa com emenda fora dos apoios")
                    elif len(dela) < 2:
                        faltou.append("a chapa com menos de dois apoios")
                    else:
                        lajes.append(verificar(produto, d, s1 - s0, dela, v["laje"], v["fck"], q.chapa, q.concreto, q.revestimento, q.sobrecarga,
                                               v["escoras"], gama, partial(al.do_balanco, edificio, v, gama=gama), carga,
                                               tuple(_meia_mesa(edificio, a) if carga is not None else 0.0 for a in (faixa.apoios[0], faixa.apoios[-1]))))
        piores: dict[tuple, Item] = {}
        for x in (x for laje in lajes for x in laje.itens):
            if (x.fase, x.nome) not in piores or x.aproveitamento > piores[x.fase, x.nome].aproveitamento:
                piores[x.fase, x.nome] = x
        barras = max((laje.distribuicao for laje in lajes if laje.distribuicao is not None), key=lambda b: b.area, default=None)
        da_carga = [cc.nota(carga, barras, [x for x in piores.values() if x.fase == cc.FASE])] if carga is not None and lajes else []
        concreto = sorted({a.nome for face in faces for a in (*face.donos, *face.paralelas) if not a.peca(edificio)[0].perfil}) if carga is not None else []
        faltou += [f"a carga concentrada em {', '.join(concreto)}: a viga de concreto não a recebe"] if concreto else []
        vibra = vp.do_edificio(edificio, v, faces, q, d)
        saida.append(DoEdificio(
            c.id, c.nome, produto.nome, variante.nome, v["laje"], v["escoras"], tuple(sorted(piores.values(), key=lambda x: ((CONCRETAGEM, SERVICO, cc.FASE).index(x.fase), -x.aproveitamento))) + tuple(vibra.itens),
            _sem_repetir([*faltou, *(t for laje in lajes for t in laje.sem_verificar), *vibra.sem_verificar]), _sem_repetir([*da_carga, *(t for laje in lajes for t in laje.notas), *vibra.notas]),
            max((x for laje in lajes for x in laje.vaos), default=0.0), d.fonte, barras))
    return saida
