"""Flecha da viga pré-moldada por fases (PRE.11c, D-2929). Sem Qt.

A peça recebe sozinha o peso próprio dela, o da laje e o da capa; o que vem depois age na seção com a capa. As flechas das parcelas somam, cada uma
com a seção, o concreto e a rigidez da fase em que entra (NBR 9062:2017, 5.4.2.4), e são comparadas aos limites da tabela 8:
- peça sozinha, logo depois de montada, só com o peso dela: L/500;
- solidarizada, sem a carga variável, sem fluência: L/350;
- final, na quase permanente, com a fluência de cada parcela: L/250 até 15 m, L/300 até 20 m e L/350 acima;
- em cada etapa de montagem do edifício (PRE.10b, D-3616), sem fluência, com a carga característica dela: L/350, o de antes da carga variável.

Rigidez: a de Branson (NBR 6118, 17.3.2.1.1). Na seção com a capa, a fissuração conta a tração que a montagem deixou no fundo da peça: o momento
da montagem entra multiplicado pela razão dos módulos de resistência, Wcomposta/Wpeça. Unidades: m, kN e MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc
from estructo.geometria.secao_composta import _lados
from estructo.normas import materiais_6118 as mt
from estructo.vigas import els

SOZINHA, SOLIDARIZADA, FINAL = "peça sozinha, com o peso dela", "solidarizada, sem a carga variável", "final, com a fluência"
NA_ETAPA = "na montagem, "
DEN_SOZINHA, DEN_SOLIDARIZADA = 500, 350            # NBR 9062:2017, tabela 8
DEN_FINAL = ((15.0, 250), (20.0, 300), (math.inf, 350))
DEN_FABRICACAO = 300                                # a maior contraflecha de fabricação
PASSO_CONTRAFLECHA = 0.005                          # m
ES = 210000.0                                       # MPa
FATIAS_DA_MISULA = 20


@dataclass(frozen=True)
class DadosFlecha:
    """Os diagramas (`peca_unica.biapoiados`) já multiplicados pelo fator do módulo (D-2603), sem γf."""
    montagem: tuple                 # (x, M, V) do caso do peso próprio, na peça sozinha
    depois: tuple                   # ((das demais permanentes, de tudo o que vem depois da montagem), ...), um par por quase permanente
    n: float | None                 # largura do concreto do local na seção composta (D-2920); None: a capa não resiste
    alfa_montagem: float = 1.5      # αf do que a peça leva sozinha e das demais permanentes (D-2241); a variável tem o seu
    alfa_permanentes: float = 1.3
    alfa_variaveis: float = 0.0
    fator: float = 1.0              # D-2603, o que já multiplica os diagramas
    etapas: tuple = ()              # PRE.10b: ((nome da etapa de montagem, sem a capa solidarizada, (x, M, V) biapoiado da carga toda), ...)


@dataclass(frozen=True)
class Fase:
    nome: str
    flecha: float                   # m, para baixo
    den: int
    limite: float                   # m

    @property
    def ok(self) -> bool:
        return self.flecha <= self.limite + 1e-9


@dataclass(frozen=True)
class FlechaDaPeca:
    vao: float
    fases: tuple[Fase, ...]
    montagem: float                 # m, as imediatas de cada parcela
    permanentes: float
    variaveis: float
    alfas: tuple[float, float, float]
    ei_montagem: float              # kN·m²
    ei_final: float

    @property
    def ok(self) -> bool:
        return all(f.ok for f in self.fases)

    @property
    def contraflecha(self) -> float:
        """m, a que leva todas as fases ao limite; zero quando atendem."""
        falta = max(f.flecha - f.limite for f in self.fases)
        if falta <= 1e-9:
            return 0.0
        redonda = math.ceil(falta / PASSO_CONTRAFLECHA - 1e-6) * PASSO_CONTRAFLECHA
        return redonda if redonda <= self.vao / DEN_FABRICACAO else falta


# --- seção ------------------------------------------------------------------------------------------
def faixas(contorno, h_peca: float, capa=(), n: float = 1.0) -> list[tuple[float, float, float]]:
    """[(y0, y1, largura)] do topo para baixo, em m, com a largura do local vezes `n`; a mísula vai em fatias."""
    topo = h_peca + (capa[-1][3] - capa[0][2] if capa else 0.0)
    saida = [(topo - v1, topo - v0, n * (u1 - u0)) for u0, u1, v0, v1 in capa]
    for (de, ate), v0, v1 in _lados(contorno):
        b0, b1 = (sum(q - p for p, q in zip(us[::2], us[1::2])) for us in (de, ate))
        k = 1 if abs(b1 - b0) < 1e-9 else FATIAS_DA_MISULA
        dv = (v1 - v0) / k
        saida += [(topo - v0 - (i + 1) * dv, topo - v0 - i * dv, b0 + (b1 - b0) * (i + 0.5) / k) for i in range(k)]
    return sorted(saida)


def bruta(fs) -> tuple[float, float]:
    """(I, módulo da face de baixo), em m⁴ e m³, sem o aço."""
    area = sum(b * (y1 - y0) for y0, y1, b in fs)
    y = sum(b * (y1 - y0) * (y0 + y1) / 2.0 for y0, y1, b in fs) / area
    inercia = sum(b * (y1 - y0) ** 3 / 12.0 + b * (y1 - y0) * ((y0 + y1) / 2.0 - y) ** 2 for y0, y1, b in fs)
    return inercia, inercia / (max(f[1] for f in fs) - y)


def estadio2(fs, barras, ae: float) -> float:
    """m⁴, a inércia fissurada com o concreto tracionado desprezado. `barras`: [(profundidade m, área m²)], todas com αe."""
    def comprimidas(x):
        return [(y0, min(y1, x), b) for y0, y1, b in fs if y0 < x]

    def estatico(x):
        return (sum(b * (y1 - y0) * (x - (y0 + y1) / 2.0) for y0, y1, b in comprimidas(x)) + ae * sum(a * (x - y) for y, a in barras))
    a, c = 0.0, max(f[1] for f in fs)
    for _ in range(60):
        x = (a + c) / 2.0
        a, c = (a, x) if estatico(x) > 0.0 else (x, c)
    return (sum(b * (y1 - y0) ** 3 / 12.0 + b * (y1 - y0) * (x - (y0 + y1) / 2.0) ** 2 for y0, y1, b in comprimidas(x))
            + ae * sum(s * (y - x) ** 2 for y, s in barras))


@dataclass(frozen=True)
class SecaoDaFase:
    """O que a rigidez de uma fase precisa, em m, kN e MPa."""
    ecs: float
    ic: float
    i2: float
    mr: float                       # kN·m
    w: float                        # m³, da face de baixo

    def ei(self, ma: float) -> float:
        """kN·m² (17.3.2.1.1), com `ma` em kN·m."""
        return els.rigidez_equivalente(self.ecs * 1000.0, self.ic, min(self.i2, self.ic), self.mr, ma)


def secao_da_fase(fs, barras, fck: float, com_mesa: bool, alfa_e: float) -> SecaoDaFase:
    ecs = mt.ecs(fck, alfa_e)
    ic, w = bruta(fs)
    alfa = 1.2 if com_mesa else 1.5                                             # 17.3.1
    return SecaoDaFase(ecs, ic, estadio2(fs, barras, ES / ecs), alfa * anc.fctm(fck) * 1000.0 * w, w)


# --- deformada --------------------------------------------------------------------------------------
def flecha_ei(diagrama) -> float:
    """EI·w, em kN·m³, o maior entre os apoios, para baixo, com EI constante. `diagrama`: (x, M, V) com os apoios nas duas pontas. Trabalhos
    virtuais, por Simpson em cada trecho; o momento do meio sai dos cortantes, exato com carga uniforme."""
    xs, ms, vs = diagrama
    a, vao, trechos = xs[0], xs[-1] - xs[0], []
    for k in range(len(xs) - 1):
        dx = xs[k + 1] - xs[k]
        if dx > 1e-9:
            meio = (ms[k] + ms[k + 1]) / 2.0 + dx * (vs[k] - vs[k + 1]) / 8.0
            trechos.append((xs[k] - a, xs[k + 1] - a, ms[k], meio, ms[k + 1]))
    pontos = sorted({t[0] for t in trechos} | {vao / 2.0})

    def em(s):
        def unitario(x):
            return x * (vao - s) / vao if x <= s else s * (vao - x) / vao
        soma = 0.0
        for x0, x1, m0, mm, m1 in trechos:
            if x0 < s < x1:                                                 # o quebrado da carga unitária dentro do trecho
                def m(x, x0=x0, x1=x1, m0=m0, mm=mm, m1=m1):
                    t = (x - x0) / (x1 - x0)
                    return m0 * (1 - t) * (1 - 2 * t) + 4 * mm * t * (1 - t) + m1 * t * (2 * t - 1)
                partes = [(x0, s, m0, m((x0 + s) / 2), m(s)), (s, x1, m(s), m((s + x1) / 2), m1)]
            else:
                partes = [(x0, x1, m0, mm, m1)]
            for p, q, mp, mc, mq in partes:
                soma += (q - p) / 6.0 * (mp * unitario(p) + 4.0 * mc * unitario((p + q) / 2.0) + mq * unitario(q))
        return soma
    return max(0.0, *(em(s) for s in pontos))


def _maximo(diagrama) -> float:
    return max(0.0, *diagrama[1])


# --- a peça -----------------------------------------------------------------------------------------
def limite_final(vao: float) -> int:
    return next(den for ate, den in DEN_FINAL if vao <= ate + 1e-9)


def calcular(d, baixo, cima) -> FlechaDaPeca | None:
    """`d`: `peca_unica.DadosViga` com `flecha`; `baixo` e `cima`: os arranjos adotados. A pior das quase permanentes."""
    f = d.flecha
    if f is None:
        return None
    s, alfa_e = d.secao, els.AGREGADOS[d.agregado][0]
    com_mesa = max(s.cima[1] - s.cima[0], s.baixo[1] - s.baixo[0]) > s.bw + 1e-6

    def barras(acima):
        return [(acima + s.h - baixo.prof_cg / 100.0, baixo.area * 1e-4), (acima + cima.prof_cg / 100.0, cima.area * 1e-4)]
    da_peca = faixas(s.contorno, s.h)
    sozinha = secao_da_fase(da_peca, barras(0.0), d.fck_levantamento or d.fck, com_mesa, alfa_e)
    composta = secao_da_fase(da_peca, barras(0.0), d.fck, com_mesa, alfa_e)
    junto = d.capa is not None and f.n is not None
    if junto:
        larga = com_mesa or max(u1 - u0 for u0, u1, *_ in d.capa.faixas) > s.bw + 1e-6
        composta = secao_da_fase(faixas(s.contorno, s.h, d.capa.faixas, f.n), barras(d.acima), d.fck, larga, alfa_e)

    vao, m_montagem = d.vao, _maximo(f.montagem)
    # o que cada etapa já fissurou não volta: a rigidez da peça e a da seção com a capa são as do maior momento que passou por elas
    m_sozinha = max([m_montagem, *(_maximo(d) for _n, sem_a_capa, d in f.etapas if sem_a_capa)])
    ei_montagem = sozinha.ei(m_sozinha)
    na_montagem = flecha_ei(f.montagem) / ei_montagem
    q_peca = d.peso * f.fator
    # a peça já montada, sem a laje e a capa: a rigidez é a do momento desse peso
    so_a_peca = 5.0 * q_peca * vao ** 4 / 384.0 / sozinha.ei(q_peca * vao ** 2 / 8.0)
    ficou = m_montagem * composta.w / sozinha.w                             # a tração da montagem, como momento na seção composta
    passou = max([m_sozinha * composta.w / sozinha.w, *(ficou + _maximo(d) - m_montagem for _n, sem_a_capa, d in f.etapas if not sem_a_capa)])

    def ei_composta(m: float) -> float:
        """Com `m` (kN·m) além do da montagem, ou com o que alguma etapa já impôs."""
        return composta.ei(max(ficou + m, passou if f.etapas else 0.0))

    def da_etapa(sem_a_capa, diagrama) -> float:
        """Antes da capa, tudo na peça; depois, o peso da montagem na peça e o que passa dele na seção com a capa."""
        if sem_a_capa:
            return flecha_ei(diagrama) / sozinha.ei(_maximo(diagrama))
        a_mais = max(flecha_ei(diagrama) - flecha_ei(f.montagem), 0.0)
        return na_montagem + a_mais / ei_composta(max(_maximo(diagrama) - m_montagem, 0.0))
    das_etapas: dict[str, float] = {}
    for nome, sem_a_capa, diagrama in f.etapas:
        das_etapas[nome] = max(das_etapas.get(nome, 0.0), da_etapa(sem_a_capa, diagrama))

    def resultado(permanentes, tudo) -> FlechaDaPeca:
        perm = flecha_ei(permanentes) / ei_composta(_maximo(permanentes))
        ei_final = ei_composta(max(_maximo(permanentes), _maximo(tudo)))
        var = max(flecha_ei(tudo) / ei_final - perm, 0.0)
        alfas = (f.alfa_montagem, f.alfa_permanentes, f.alfa_variaveis)
        final = sum(w * (1.0 + a) for w, a in zip((na_montagem, perm, var), alfas))
        den = limite_final(vao)
        fases = [Fase(SOZINHA, so_a_peca, DEN_SOZINHA, vao / DEN_SOZINHA)]
        if junto:
            fases.append(Fase(SOLIDARIZADA, na_montagem + perm, DEN_SOLIDARIZADA, vao / DEN_SOLIDARIZADA))
        fases += [Fase(NA_ETAPA + nome, w, DEN_SOLIDARIZADA, vao / DEN_SOLIDARIZADA) for nome, w in das_etapas.items()]
        return FlechaDaPeca(vao, (*fases, Fase(FINAL, final, den, vao / den)), na_montagem, perm, var, alfas, ei_montagem, ei_final)
    return max((resultado(*par) for par in f.depois), key=lambda r: r.fases[-1].flecha)


def avisos(r: FlechaDaPeca | None) -> list[str]:
    if r is None or r.ok:
        return []

    def cm(v, casas=1):
        return f"{v * 100:.{casas}f}".replace(".", ",")
    ruins = "; ".join(f"{f.nome}, {cm(f.flecha, 2)} cm, maior que L/{f.den} = {cm(f.limite, 2)} cm" for f in r.fases if not f.ok)
    if r.contraflecha <= r.vao / DEN_FABRICACAO + 1e-9:
        return [f"flecha {ruins}: dê contraflecha de {cm(r.contraflecha, 2)} cm na fôrma ou aumente a altura da peça"]
    return [f"flecha {ruins}: nem a maior contraflecha de fabricação, L/{DEN_FABRICACAO} = {cm(r.vao / DEN_FABRICACAO)} cm, resolve; "
            "aumente a altura da peça"]
