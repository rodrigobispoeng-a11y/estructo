"""Viga mista com momento negativo nas pontas, contínua ou ligada rígida aos pilares: NBR 8800:2024, Anexo L (AS.9l3, D-4126 a D-4128). Sem Qt.

A viga é mista só na região de momento positivo, como a L.1.1.2 d permite; junto dos apoios o perfil trabalha sozinho, porque a flambagem lateral com
distorção (4.11.6) tira de quase todo perfil de viga a conta com a armadura. Unidades, sinais e itens como em `viga_mista`.

Os momentos vêm do pórtico, que usa a inércia do perfil na viga inteira. Com a laje o meio do vão fica mais rígido e puxa momento dos apoios: a conta
do vão baixa os momentos das pontas (`com_a_laje`), e a do apoio fica com o momento do pórtico, sem esse alívio.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import viga_mista as vm
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, Aco
from estructo.aco.secoes import SecaoAco

SEM_LAJE = 0.15                                                # do vão, junto do apoio com momento negativo: a laje fissurada (EN 1994-1-1, 5.4.2.3)
FOLGA = 0.85                                                   # D-4127: do momento negativo, para o do vão não ficar abaixo do da linha inteira
EXTREMO, INTERNO = 0.80, 0.70                                  # L.2.2.2 a: a região positiva sobre o vão
TENSAO_NO_APOIO, OBRA_NO_APOIO = "Tensão no perfil em serviço, no apoio", "Momento no apoio na concretagem"
FCT, WK, BARRA, CA50 = 3.0, 0.3, 10.0, 500.0                    # L.5.2: MPa, mm (agressividade II), mm, MPa


def regiao_positiva(presas: tuple[bool, bool]) -> float:
    return INTERNO if all(presas) else EXTREMO if any(presas) else 1.0


def _malha(x, vao: float) -> np.ndarray:
    return np.unique(np.concatenate([x, np.linspace(0.0, vao, 201), [SEM_LAJE * vao, (1 - SEM_LAJE) * vao]]))


def _descida(g: np.ndarray, m: np.ndarray, inercia: np.ndarray) -> np.ndarray:
    """Em m, em relação à reta entre os apoios; `m` e `inercia` no meio de cada pedaço da malha."""
    h = np.diff(g)
    giro = np.concatenate([[0.0], np.cumsum(m / (E * 1000 * inercia) * h)])
    w = -np.concatenate([[0.0], np.cumsum((giro[1:] + giro[:-1]) / 2 * h)])
    return w - w[-1] * g / g[-1]


def com_a_laje(x, m, vao: float, do_perfil: float, mista: float, presas: tuple[bool, bool]) -> tuple[np.ndarray, np.ndarray]:
    """(momento, acréscimo da descida) nas estações, do vão com a inércia `mista` fora das faixas junto das pontas presas, a partir do momento `m` do
    vão todo com a inércia `do_perfil`. O momento negativo de cada ponta baixa na razão dos momentos de engastamento perfeito, com e sem a laje, e mais
    `FOLGA`; o que puxa a laje para baixo na ponta fica como está."""
    g = _malha(x, vao)
    meio, h, mg = (g[1:] + g[:-1]) / 2, np.diff(g), np.interp(g, x, m)
    mu, xi = (mg[1:] + mg[:-1]) / 2, meio / vao
    inercia = np.full(len(meio), float(mista))
    if presas[0]:
        inercia[meio < SEM_LAJE * vao] = do_perfil
    if presas[1]:
        inercia[meio > (1 - SEM_LAJE) * vao] = do_perfil
    pontas = np.array([m[0], m[-1]], dtype=float)
    muda, quais = np.zeros(2), [k for k in (0, 1) if presas[k]]
    if quais:
        formas = np.array([1 - xi, xi])
        dele, isostatico = formas[quais], mu - pontas @ formas

        def engaste(i) -> np.ndarray:
            return np.linalg.solve((dele * h / i) @ dele.T, dele @ (isostatico * h / i))
        sem = engaste(np.full(len(meio), do_perfil))
        razao = np.divide(engaste(inercia), sem, out=np.ones(len(quais)), where=np.abs(sem) > 1e-9)
        for k, q in zip(quais, razao):
            if pontas[k] < 0:
                muda[k] = pontas[k] * (FOLGA * min(max(float(q), 0.0), 1.0) - 1.0)
        mu_novo = mu + muda @ formas
        m = np.asarray(m) + muda @ np.array([1 - np.asarray(x) / vao, np.asarray(x) / vao])
    else:
        mu_novo = mu
    descida = _descida(g, mu_novo, inercia) - _descida(g, mu, np.full(len(meio), do_perfil))
    return np.asarray(m), np.interp(x, g, descida)


def entre_nulos(x, m) -> tuple[float, float]:
    """A região de momento positivo em volta do maior."""
    k = int(np.argmax(m))

    def nulo(passo: int) -> float:
        i = k
        while 0 <= i + passo < len(x) and m[i + passo] > 0:
            i += passo
        j = i + passo
        return float(x[i]) if not 0 <= j < len(x) else float(x[i] + (x[j] - x[i]) * m[i] / (m[i] - m[j]))
    return nulo(-1), nulo(1)


def armadura_da_fissura(tc: float, fck: float) -> float:
    """mm²/m de laje sobre o apoio, em barras de 10 mm: L.5.2.1 com k = 0,8, ks = 0,9 e kc = 1, para fissura de 0,3 mm."""
    tensao = min(416 * WK ** 0.6 * math.sqrt(fck / BARRA), CA50)
    return 0.8 * 0.9 * FCT * tc * 1e6 / tensao


def _isostatico(x, m, vao: float) -> float:
    """O maior momento que as cargas do vão dariam nele biapoiado."""
    return float(np.max(np.asarray(m) - m[0] - (m[-1] - m[0]) * np.asarray(x) / vao))


def cb_sob_a_laje(x, m, a: float, b: float) -> float | None:
    """5.4.2.4-a: o Cb do trecho destravado de `a` a `b`, com a mesa de cima presa na laje e a carga para baixo; nada fora desse caso."""
    ma, mb, meio = (float(np.interp(v, x, m)) for v in (a, b, (a + b) / 2))
    m1, m2 = min(ma, mb), max(ma, mb)
    if m1 >= 0 or meio < (ma + mb) / 2:
        return None
    return 3.0 - 2 / 3 * m2 / m1 - 8 / 3 * meio / (m1 + min(m2, 0.0))


def _apoio_na_obra(s: SecaoAco, aco: Aco, x, m, trechos) -> list[Verificacao]:
    """O momento negativo da concretagem no perfil, ainda sem a laje para prender a mesa de cima."""
    pior = None
    for a, b in trechos:
        dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
        k = int(np.where(dentro, -m, -np.inf).argmax())
        if -m[k] <= 1e-3:
            continue
        rd = ba.flexao_x(s, aco, b - a, min(ba.fator_cb(float(np.abs(m[dentro]).max()), *(float(np.interp(a + q * (b - a) / 4, x, m)) for q in (1, 2, 3))), 3.0))
        if pior is None or -m[k] / rd.rd > pior.aproveitamento:
            pior = Verificacao(OBRA_NO_APOIO, -float(m[k]), rd.rd, "kN·m", -float(m[k]) / rd.rd, "Concretagem", rd.modo, float(x[k]), "L.2.3.2 a", rd.passos)
    return [] if pior is None else [pior]


def verificar(s: SecaoAco, aco: Aco, laje: vm.Laje, vao: float, linhas, obra, x, nomes, momentos, nomes_raras, raras, psi2: float, limite: float,
              presas: tuple[bool, bool], trechos, travas=None, escorada: bool = False, contraflecha: float = 0.0) -> vm.Resultado:
    """Os argumentos são os de `viga_mista.verificar`, com os `momentos` e os de `raras` com sinal: positivos com a laje comprimida. `presas`: as pontas
    com momento. `trechos`: os destravados do perfil. O momento negativo do uso é da verificação do perfil sozinho, fora daqui."""
    r, linhas, x = vm.Resultado(), np.sort(np.asarray(linhas, dtype=float)), np.asarray(x, dtype=float)
    cada, completa = vm.por_linha(laje), vm.interacao_completa(s, aco, laje)
    apoiado, curta, longa = ba.flexao_x(s, aco, 0.0).rd, vm.homogeneizada(s, laje, False), vm.homogeneizada(s, laje, True)
    resistencias = {0: apoiado}

    def mrd(quantas: int) -> float:
        if quantas not in resistencias:
            resistencias[quantas] = vm.plastica(s, aco, laje, quantas * cada).mrd
        return resistencias[quantas]
    pior, menor, maior = None, None, None                                           # (razão, …) do momento, da interação e do maior momento
    for nome, do_portico in zip(nomes, momentos):
        m, _w = com_a_laje(x, do_portico, vao, s.ix, curta.inercia, presas)          # interação completa: é o que mais puxa momento para o vão
        if m.max() <= 1e-3:
            continue
        a, b = entre_nulos(x, m)

        def pinos(onde: float) -> tuple[int, int]:
            de, em, ate = np.searchsorted(linhas, (a, onde - 1e-6, b + 1e-6))
            return max(int(em - de), 0), max(int(ate - np.searchsorted(linhas, onde + 1e-6)), 0)
        rd = np.array([mrd(min(pinos(v))) if a <= v <= b else apoiado for v in x])
        razao = np.maximum(m, 0.0) / rd
        i, k = int(razao.argmax()), int(m.argmax())
        if pior is None or razao[i] > pior[0]:
            pior = float(razao[i]), nome, float(m[i]), float(rd[i]), float(x[i]), min(pinos(float(x[i]))) * cada, b - a
        lados = pinos(float(x[k]))
        eta = min(min(lados) * cada / completa, 1.0)
        minimo = vm.eta_minimo(aco.fy, b - a, float(m[k] / rd[k]), vm.COM_ESCORA if escorada else vm.SEM_ESCORA)
        if menor is None or minimo * menor[1] > menor[0] * eta:
            menor = minimo, eta, nome, float(x[k])
        if maior is None or m[k] > maior[0]:
            maior = float(m[k]), eta, [(q * cada, d) for q, d in zip(lados, (float(x[k]) - a, b - float(x[k])))]
    razao, nome, sd, rd_, onde, dos_pinos, regiao = pior
    r.verificacoes.append(Verificacao(vm.MOMENTO, sd, rd_, "kN·m", razao, nome, "Plastificação da seção mista", onde, "L.2.3.1.1", (
        ba.Passo("Largura efetiva", laje.b, "m", "L.2.2.2"), ba.Passo("Região de momento positivo", regiao, "m", "L.2.2.2"),
        ba.Passo("Pinos até o momento nulo", dos_pinos, "kN", "L.4.2.1"), ba.Passo("Interação completa", completa, "kN", "L.2.3.1.1.2"))))
    minimo, eta, nome, onde = menor
    r.verificacoes.append(Verificacao(vm.INTERACAO, minimo, eta, "", minimo / eta if eta > 0 else math.inf, nome, "", onde, "L.2.3.1.1.2"))
    _m, eta, lados = maior
    r.costura, corte = vm.na_laje(s, laje, completa, lados)
    r.verificacoes.append(corte)
    if not escorada:
        r.verificacoes += vm.concretagem(s, aco, vao, obra, travas)                 # no vão, sem contar com a continuidade: os vizinhos podem estar vazios
        m = max([q.m_permanente for q in raras] or momentos, key=lambda m: _isostatico(x, m, vao))          # o apoio leva do vão a mesma parte que no permanente
        de_obra = float(vm.biapoiada(vao, [(q.x0, q.x1, q.ultima) for q in obra], 1.0)[0].max())
        r.verificacoes += _apoio_na_obra(s, aco, x, m * de_obra / max(_isostatico(x, m, vao), 1e-9), trechos)
    # serviço: a parte de antes da cura é a do permanente, com o mesmo diagrama; depois dela, a laje trabalha com a viga
    m_obra = 0.0 if escorada else float(vm.biapoiada(vao, [(q.x0, q.x1, q.aco + q.concreto) for q in obra], 1.0)[0].max())
    wa = s.ix / (s.h / 2)
    grandes = {h: (vm.inercia_efetiva(s, h.inercia, eta), wa + math.sqrt(eta) * (h.inercia / h.y_inferior - wa)) for h in (longa, curta)}
    flechas, da_obra = [], 0.0
    for nome, q in zip(nomes_raras, raras):
        antes = min(1.0, m_obra / max(_isostatico(x, q.m_permanente, vao), 1e-9))
        m0, w0 = antes * q.m_permanente, antes * q.w_permanente
        partes = [(longa, (1 - antes) * q.m_permanente + psi2 * q.m_variavel, (1 - antes) * q.w_permanente + psi2 * q.w_variavel),
                  (curta, (1 - psi2) * q.m_variavel, (1 - psi2) * q.w_variavel)]
        tensao, flecha = m0 / wa, w0
        for h, m, w in partes:
            m, mais = com_a_laje(x, m, vao, s.ix, grandes[h][0], presas)
            tensao, flecha = tensao + m / grandes[h][1], flecha + w + mais
        permanente = q.w_permanente + com_a_laje(x, (1 - antes) * q.m_permanente, vao, s.ix, grandes[curta][0], presas)[1]
        r.permanente, da_obra = max(r.permanente, float(permanente.max())), max(da_obra, float(w0.max()))
        flechas.append((flecha, permanente))
        do_apoio = np.maximum(-(q.m_permanente + q.m_variavel), 0.0) / wa / 1000
        r.guardar(vm._maior(vm.TENSAO, np.maximum(tensao, 0.0) / 1000, aco.fy, "MPa", nome, x, "L.2.3.2 b"))                                        # noqa: SLF001
        r.guardar(vm._maior(TENSAO_NO_APOIO, do_apoio, aco.fy, "MPa", nome, x, "L.1.2.3"))                                                          # noqa: SLF001
        r.guardar(vm._maior(vm.FLECHA, abs(vm.com_contraflecha(flecha, permanente, contraflecha, x, vao)) * 1000, vao / limite * 1000, "mm", nome, x,     # noqa: SLF001
                            "L.1.2.3 e Tabela B.1"))
    r.sugerida = vm.contraflecha_sugerida(vao, r.permanente if escorada else da_obra, r.permanente, lambda c: vm.atendem(flechas, c, x, vao, vao / limite))
    r.verificacoes += [v for v in (vm._atende(*q) for q in vm.disposicoes(s, laje)) if not v.ok]                                                  # noqa: SLF001
    fissura = f"{armadura_da_fissura(laje.tc, laje.fck) / 100:.1f}".replace(".", ",")
    r.notas.append(f"A laje conta só no trecho de momento positivo (L.1.1.2 d); junto dos apoios trabalha o perfil sozinho. Barras ao longo da viga, em cima, sobre os "
                   f"apoios com momento negativo: {fissura} cm²/m (CA-50, ø10) para fissura de 0,3 mm (L.5.2).")
    r.notas.append("As vigas que chegam junto dos apoios têm de segurar também a mesa de baixo do perfil, que ali é a comprimida.")
    return r
