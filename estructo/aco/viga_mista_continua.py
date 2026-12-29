"""Viga mista com momento negativo nas pontas, contínua ou ligada rígida aos pilares: NBR 8800:2024, Anexo L (AS.9l3, D-4126 a D-4128). Sem Qt.

A viga é mista só na região de momento positivo, como a L.1.1.2 d permite; junto dos apoios o perfil trabalha sozinho, porque a flambagem lateral com
distorção (4.11.6) tira de quase todo perfil de viga a conta com a armadura. Unidades, sinais e itens como em `viga_mista`.

Os momentos vêm do pórtico, que usa a inércia do perfil na viga inteira. Com a laje o meio do vão fica mais rígido e puxa momento dos apoios, tanto mais
quanto mais moles eles forem. O apoio fica com o momento do pórtico, sem esse alívio, e o vão atende da ponta como no pórtico até a ponta sem momento
(`FICA`), entre as quais está o momento verdadeiro (D-4127).
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import abertura_alma as aa
from estructo.aco import barras as ba
from estructo.aco import viga_mista as vm
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, Aco
from estructo.aco.secoes import SecaoAco

FICA = (0.0, 0.25, 0.5, 0.75, 1.0)                              # a parte do momento negativo das pontas que fica com a laje
PONTA_NULA = 0.02
EXTREMO, INTERNO = 0.80, 0.70                                  # L.2.2.2 a: a região positiva sobre o vão
TENSAO_NO_APOIO, OBRA_NO_APOIO = "Tensão no perfil em serviço, no apoio", "Momento no apoio na concretagem"
FCT, WK, BARRA, CA50 = 3.0, 0.3, 10.0, 500.0                    # L.5.2: MPa, mm (agressividade II), mm, MPa


def regiao_positiva(presas: tuple[bool, bool]) -> float:
    return INTERNO if all(presas) else EXTREMO if any(presas) else 1.0


def aliviado(x, m, vao: float, fica: float) -> np.ndarray:
    """O momento com só a parte `fica` do momento negativo de cada ponta; o das cargas do vão não muda."""
    x, m = np.asarray(x), np.asarray(m)
    return m - (1 - fica) * (min(float(m[0]), 0.0) * (1 - x / vao) + min(float(m[-1]), 0.0) * x / vao)


def descida(x, m, vao: float, inercia: float) -> np.ndarray:
    """Em m, em relação à reta entre os apoios, com o diagrama `m` e uma inércia só."""
    g = np.unique(np.concatenate([x, np.linspace(0.0, vao, 201)]))
    curvatura, h = np.interp(g, x, m) / (E * 1000 * inercia), np.diff(g)
    giro = np.concatenate([[0.0], np.cumsum((curvatura[1:] + curvatura[:-1]) / 2 * h)])
    w = -np.concatenate([[0.0], np.cumsum((giro[1:] + giro[:-1]) / 2 * h)])
    return np.interp(x, g, w - w[-1] * g / vao)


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


def armadura_da_fissura(tc: float, fck: float, wk: float = WK, phi: float = BARRA) -> float:
    """mm²/m de laje sobre o apoio, em barras de `phi` mm: L.5.2.1 com k = 0,8, ks = 0,9 e kc = 1, para fissura de `wk` mm."""
    tensao = min(416 * wk ** 0.6 * math.sqrt(fck / phi), CA50)
    return 0.8 * 0.9 * FCT * tc * 1e6 / tensao


def _isostatico(x, m, vao: float) -> float:
    """O maior momento que as cargas do vão dariam nele biapoiado."""
    return float(np.max(np.asarray(m) - m[0] - (m[-1] - m[0]) * np.asarray(x) / vao))


def cb_sob_a_laje(x, m, a: float, b: float) -> float:
    """5.4.2.4: o Cb do trecho destravado de `a` a `b`, com a mesa de cima presa na laje. A carga é para baixo se o diagrama fica acima da corda."""
    ma, mb, meio = (float(np.interp(v, x, m)) for v in (a, b, (a + b) / 2))
    m1, m2, nulo = min(ma, mb), max(ma, mb), PONTA_NULA * abs(meio)
    if m1 >= -nulo:
        return 2.0                                                                  # b: só a carga para cima comprime a mesa de baixo
    if meio < (ma + mb) / 2 - 1e-3 * abs(m1):
        return 1.0                                                                  # c
    return 3.0 - 2 / 3 * m2 / m1 - 8 / 3 * meio / (m1 + min(m2, 0.0))


def _apoio_na_obra(s: SecaoAco, aco: Aco, x, m, trechos, aberturas=()) -> list[Verificacao]:
    """O momento negativo da concretagem no perfil, ainda sem a laje para prender a mesa de cima."""
    pior = None
    for a, b in trechos:
        dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
        k = int(np.where(dentro, -m, -np.inf).argmax())
        if -m[k] <= 1e-3:
            continue
        rd = ba.flexao_x(aa.no_trecho(s, aberturas, a, b), aco, b - a, min(ba.fator_cb(float(np.abs(m[dentro]).max()), *(float(np.interp(a + q * (b - a) / 4, x, m)) for q in (1, 2, 3))), 3.0))
        if pior is None or -m[k] / rd.rd > pior.aproveitamento:
            pior = Verificacao(OBRA_NO_APOIO, -float(m[k]), rd.rd, "kN·m", -float(m[k]) / rd.rd, "Concretagem", rd.modo, float(x[k]), "L.2.3.2 a", rd.passos)
    return [] if pior is None else [pior]


def verificar(s: SecaoAco, aco: Aco, laje: vm.Laje, vao: float, linhas, obra, x, nomes, momentos, nomes_raras, raras, psi2: float, limite: float,
              presas: tuple[bool, bool], trechos, travas=None, escorada: bool = False, contraflecha: float = 0.0, aberturas=()) -> vm.Resultado:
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
    pior, exigidos, maior, fluxo = None, [], None, (-1.0, [])                                          # exigidos: (o que falta de interação, mínimo, η, combinação, x)
    for nome, do_portico in zip(nomes, momentos):
        for fica in FICA:
            m = aliviado(x, do_portico, vao, fica)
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
            exigido = minimo / eta if eta > 0 else math.inf, minimo, eta, nome, float(x[k])
            if m[k] > apoiado:                                                      # senão o perfil sozinho basta, sem depender dos pinos
                exigidos.append(exigido)
            if maior is None or m[k] > maior[0]:
                maior = float(m[k]), eta, exigido
            dos_lados = [(q * cada, d) for q, d in zip(lados, (float(x[k]) - a, b - float(x[k])))]
            fluxo = max(fluxo, (max(min(c, completa) / d if d > 1e-6 else 0.0 for c, d in dos_lados), dos_lados))
    razao, nome, sd, rd_, onde, dos_pinos, regiao = pior
    r.verificacoes.append(Verificacao(vm.MOMENTO, sd, rd_, "kN·m", razao, nome, "Plastificação da seção mista", onde, "L.2.3.1.1", (
        ba.Passo("Largura efetiva", laje.b, "m", "L.2.2.2"), ba.Passo("Região de momento positivo", regiao, "m", "L.2.2.2"),
        ba.Passo("Pinos até o momento nulo", dos_pinos, "kN", "L.4.2.1"), ba.Passo("Interação completa", completa, "kN", "L.2.3.1.1.2"))))
    _falta, minimo, eta, nome, onde = max(exigidos or [maior[2]])
    r.verificacoes.append(Verificacao(vm.INTERACAO, minimo, eta, "", minimo / eta if eta > 0 else math.inf, nome, "", onde, "L.2.3.1.1.2"))
    eta = maior[1]
    r.costura, corte = vm.na_laje(s, laje, completa, fluxo[1])
    r.verificacoes.append(corte)
    if not escorada:
        r.verificacoes += vm.concretagem(s, aco, vao, obra, travas, aberturas)                 # no vão, sem contar com a continuidade: os vizinhos podem estar vazios
        m = max([q.m_permanente for q in raras] or momentos, key=lambda m: _isostatico(x, m, vao))          # o apoio leva do vão a mesma parte que no permanente
        de_obra = float(vm.biapoiada(vao, [(q.x0, q.x1, q.ultima) for q in obra], 1.0)[0].max())
        r.verificacoes += _apoio_na_obra(s, aco, x, m * de_obra / max(_isostatico(x, m, vao), 1e-9), trechos, aberturas)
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
        tensao = m0 / wa
        so_perfil, mista = w0, w0                                                   # as duas passam da flecha verdadeira
        for h, m, w in partes:
            solto = aliviado(x, m, vao, 0.0)
            tensao = tensao + solto / grandes[h][1]
            so_perfil, mista = so_perfil + w, mista + descida(x, solto, vao, grandes[h][0])
        flecha = np.minimum(so_perfil, mista)
        permanente = np.minimum(q.w_permanente, w0 + descida(x, aliviado(x, (1 - antes) * q.m_permanente, vao, 0.0), vao, grandes[curta][0]))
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
    r.notas.append(f"A laje conta só no trecho de momento positivo (L.1.1.2 d); junto dos apoios trabalha o perfil, sozinho ou com as barras da laje. Ao longo da viga, em "
                   f"cima, sobre os apoios com momento negativo, {fissura} cm²/m (CA-50, ø10) seguram a fissura em 0,3 mm (L.5.2); a prancha da laje as desenha, descontada a tela, com as "
                   "barras sobre os apoios em «Automática».")
    r.notas.append("As vigas que chegam junto dos apoios têm de segurar também a mesa de baixo do perfil, que ali é a comprimida.")
    return r
