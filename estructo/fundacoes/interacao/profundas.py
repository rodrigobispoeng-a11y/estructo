"""SE.1: molas do solo ao longo da estaca e do tubulão, nó a nó, para a barra discretizada no pórtico. Sem Qt.

Estaca vertical, em cada nó (a cada metro do fuste) e na ponta:
1. a carga da estaca passa ao solo na proporção das resistências de atrito e de ponta do método de menor carga admissível
   (`recalque.transferencia`);
2. o recalque da ponta sai da equação de Mindlin com o artifício de Steinbrenner nas camadas (Aoki e Lopes, 1975), somando as
   cargas de TODAS as estacas do grupo, também as dos outros blocos quando informadas;
3. no bloco rígido, a carga de cada estaca é a que deixa as cabeças num plano (o ponto fixo do ciclo reações → recalques →
   rigidezes de Iwamoto, *Alguns aspectos dos efeitos da interação solo-estrutura em edifícios de múltiplos andares com
   fundação profunda*, EESC-USP, 2000), resolvido direto porque o meio é linear;
4. a mola do nó é a força que ele passa ao solo dividida pelo deslocamento dele: o recalque da ponta mais o encurtamento do
   fuste do nó à ponta. A barra com essas molas devolve o recalque do passo 2.

Horizontal: CRH = m·z pelo NSPT (`molas.modulo_horizontal`) × largura × comprimento de influência do nó; sem redução de grupo
(D-2691). Tubulão: CRV só na base (`rasas.base_circular`), sem atrito no fuste, e o mesmo CRH no fuste.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.fundacoes import molas as fm
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.estacas.fundacalc import recalque as rec
from estructo.fundacoes.interacao import rasas
from estructo.fundacoes.interacao.perfis import Perfil

PASSO = 1.0                              # m, discretização do fuste


@dataclass(frozen=True)
class Fatores:
    """Multiplicadores dos coeficientes: dois modelos, de molas mínimas e de molas máximas."""
    v_min: float = 1.0
    v_max: float = 1.0
    h_min: float = 1.0
    h_max: float = 1.0


@dataclass(frozen=True)
class MolaNo:
    z: float                             # m abaixo da cabeça
    kz: float                            # kN/m
    kh: float                            # kN/m, igual em x e em y
    kr: float = 0.0                      # kN·m/rad, só na base do tubulão


@dataclass(frozen=True)
class Fuste:
    """A barra vertical com as molas do solo, da cabeça à ponta."""
    nos: tuple[MolaNo, ...]
    ea: float                            # kN
    ei: float                            # kN·m²

    def com_fatores(self, v: float, h: float) -> "Fuste":
        return replace(self, nos=tuple(MolaNo(n.z, n.kz * v, n.kh * h, n.kr * v) for n in self.nos))

    def minimo_e_maximo(self, f: Fatores) -> tuple["Fuste", "Fuste"]:
        return self.com_fatores(f.v_min, f.h_min), self.com_fatores(f.v_max, f.h_max)


@dataclass(frozen=True)
class EstacaNoGrupo:
    carga: float                         # kN, compressão positiva
    recalque: float                      # m, da cabeça
    fuste: Fuste
    avisos: tuple[str, ...] = ()


def conferir_topo(topo: float) -> None:
    if topo < 0.0:
        raise ValueError("A cabeça fica acima da boca do furo: informe a cota da cabeça abaixo do terreno.")


def _conferir_distancias(pos, vizinhas, diametro: float) -> None:
    todas = [*pos, *((x, y) for x, y, _c in vizinhas)]
    if any(math.dist(p, q) < diametro - 1e-6 for i, p in enumerate(pos) for q in todas[i + 1:]):
        raise ValueError("Há estacas sobrepostas: a distância entre os eixos é menor que o diâmetro.")


def dividir(comprimento: float, passo: float = PASSO) -> np.ndarray:
    """Profundidades (m) dos nós: a cada `passo` a partir da cabeça e na ponta (o último trecho fica entre meio e um passo e
    meio)."""
    n = max(1, math.floor(comprimento / passo + 0.5))
    return np.append(np.arange(n) * passo, comprimento)


def _influencia(zs: np.ndarray) -> list[tuple[float, float]]:
    meio = (zs[1:] + zs[:-1]) / 2.0
    return list(zip([zs[0], *meio], [*meio, zs[-1]]))


def _molas_horizontais(perfil: Perfil, topo: float, zs: np.ndarray, largura: float, par: pm.Parametros) -> list[float]:
    leituras = sorted(perfil.spt)

    def reacao(z: float) -> float:
        cota = topo + z
        n = next((v for zi, v in leituras if zi >= cota - 1e-9), leituras[-1][1])
        return fm.modulo_horizontal(fm._solo_em(cota, perfil.camadas), n, z, par) * largura
    return [reacao((a + b) / 2.0) * (b - a) for a, b in _influencia(zs)]


def dados_da_estaca(perfil: Perfil, tipo: str, diametro: float, topo: float, comprimento: float, fck: float | None):
    return ce.DadosEstacaIsolada(nome=perfil.nome, tipo=tipo, diametro=diametro, topo=topo, ponta=topo + comprimento, fck=fck,
                                 nivel_agua=perfil.nivel_agua, camadas=list(perfil.camadas), spt=list(perfil.spt))


def cargas_no_bloco_rigido(flex: np.ndarray, pos, n: float, mx: float = 0.0, my: float = 0.0,
                           externo=None) -> tuple[np.ndarray, np.ndarray]:
    """(cargas em kN, recalques em m) das estacas do bloco rígido com N (compressão positiva, kN) no ponto (0; 0) e os momentos
    `mx` = ΣP·y e `my` = ΣP·x (kN·m), pela flexibilidade `flex` (m/kN).
    `externo`: recalque (m) de cada estaca pelas cargas de outros blocos. A estaca tracionada recebe o recalque das vizinhas, mas não
    as alivia: w_i = f_ii·P_i + Σ f_ij·max(P_j; 0) + externo_i. ValueError quando as estacas não absorvem o momento."""
    a = np.array([[1.0, y, x] for x, y in pos])
    esforco = np.array([n, mx, my])
    externo = np.zeros(len(a)) if externo is None else np.asarray(externo, dtype=float)
    comprimida = np.ones(len(a), dtype=bool)
    todas_juntas = len(a) + 1            # trocas em conjunto; depois, uma estaca por vez, para não alternar
    for volta in range(20 * todas_juntas):
        f = np.where(comprimida[None, :], flex, 0.0)
        f[np.diag_indices(len(a))] = np.diag(flex)
        base = a.T @ np.linalg.solve(f, a)
        alvo = esforco + a.T @ np.linalg.solve(f, externo)
        plano = np.linalg.lstsq(base, alvo, rcond=1e-9)[0]
        if np.linalg.norm(base @ plano - alvo) > 1e-6 * max(1.0, np.linalg.norm(alvo)):
            raise ValueError("As estacas do bloco não absorvem o momento informado (estacas alinhadas ou uma só).")
        cargas = np.linalg.solve(f, a @ plano - externo)
        trocam = np.flatnonzero((cargas > 0.0) != comprimida)
        if not len(trocam):
            return cargas, a @ plano
        if volta >= todas_juntas:
            trocam = trocam[np.argmax(np.abs(cargas[trocam]))]
        comprimida[trocam] = ~comprimida[trocam]
    raise ValueError("As cargas das estacas do bloco não convergiram.")


def estacas_do_grupo(perfil: Perfil, tipo: str, diametro: float, topo: float, comprimento: float, pos, n: float, mx: float = 0.0,
                     my: float = 0.0, *, vizinhas=(), fck: float | None = None, passo: float = PASSO,
                     par: pm.Parametros | None = None) -> list[EstacaNoGrupo]:
    """As estacas verticais iguais do bloco rígido, nas posições `pos` (m), com as molas do solo nó a nó. `vizinhas`:
    [(x, y, carga em kN)] das estacas de outros blocos, iguais a estas, nos mesmos eixos. `topo`: profundidade da cabeça (m).
    A estaca que não penetra na rocha sã para no topo dela, com aviso: o fuste devolvido tem esse comprimento."""
    if n <= 0.0:
        raise ValueError("O bloco precisa de carga vertical de compressão.")
    pos = [tuple(map(float, p)) for p in pos]
    conferir_topo(topo)
    _conferir_distancias(pos, vizinhas, diametro)
    par = par or pm.Parametros()
    res = ce.calcular(dados_da_estaca(perfil, tipo, diametro, topo, comprimento, fck), par)
    atrito, rp, total = rec.transferencia(res)
    if total <= 0.0:
        raise ValueError("O NSPT é zero em toda a estaca: sem resistência não há como repartir a carga no solo.")
    camadas = [calc.Camada(float(c.topo), float(c.base), c.solo) for c in perfil.camadas]
    g, encurtamento = rec.resposta_do_grupo(res, camadas, par, pos)
    flex = np.array([[g(None) + encurtamento if i == j else g(round(math.dist(p, q), 6)) for j, q in enumerate(pos)]
                     for i, p in enumerate(pos)])
    externo = [sum(c * g(round(math.dist(p, (x, y)), 6)) for x, y, c in vizinhas if c > 0.0) for p in pos]
    cargas, recalques = cargas_no_bloco_rigido(flex, pos, n, mx, my, externo)
    geo = res.geometria
    avisos = []
    if res.estaca.ponta < topo + comprimento - 1e-6:
        comprimento = res.estaca.ponta - topo
        avisos.append(f"a estaca para na rocha sã, com {fm._n(comprimento, 2)} m de comprimento")
    curta = fm.aviso_sondagem_curta(max(c.base for c in perfil.camadas), res.estaca.ponta, geo.d)
    if curta:
        avisos.append(curta)
    ea = calc.modulo_concreto(res.estrutural.fck_concreto, par) * 1000.0 * geo.ac
    ei = ea / geo.ac * fm._inercia(geo)
    zs = dividir(comprimento, passo)
    # a parcela do atrito em cada nó: metade de cada trecho vizinho, para o encurtamento sair igual ao do atrito distribuído
    acumulado = np.array([rec._acumulado(atrito, topo + z) for z in zs]) / total
    trecho = np.diff(acumulado)
    parcela = np.concatenate((trecho, [0.0])) / 2.0 + np.concatenate(([0.0], trecho)) / 2.0
    parcela[-1] += rp / total
    kh = _molas_horizontais(perfil, topo, zs, geo.d, par)
    # encurtamento do nó até a ponta, por kN de carga na cabeça
    normal = 1.0 - np.cumsum(parcela)[:-1]
    ate_a_ponta = np.append(np.cumsum((normal * np.diff(zs) / ea)[::-1])[::-1], 0.0)
    saida = []
    for i, (p, w) in enumerate(zip(cargas, recalques)):
        # tracionada: as molas de uma estaca só, a carga unitária
        carga, cabeca = (p, w) if p > 0.0 else (1.0, flex[i, i])
        ponta = cabeca - carga * ate_a_ponta[0]
        if ponta <= 0.0:
            raise ValueError("Recalque da ponta nulo: a estaca termina no indeslocável; use a ponta presa.")
        kz = carga * parcela / (ponta + carga * ate_a_ponta)
        nos = tuple(MolaNo(float(z), float(k), float(h)) for z, k, h in zip(zs, kz, kh))
        saida.append(EstacaNoGrupo(float(p), float(w), Fuste(nos, ea, ei), tuple(avisos)))
    return saida


def tubulao(perfil: Perfil, fuste: float, base: float, topo: float, comprimento: float, *, metodo: str = rasas.RECALQUE,
            ecs: float = 25e6, passo: float = PASSO, par: pm.Parametros | None = None, **opcoes) -> Fuste:
    """O tubulão de fuste e base circulares (diâmetros em m) com as molas do solo. `ecs` em kPa. `opcoes`: as de
    `rasas.calcular`. Peso, sino e resistência ao atrito do fuste ficam fora."""
    if not 0.0 < fuste <= base:
        raise ValueError("A base do tubulão não pode ser menor que o fuste.")
    if comprimento <= 0.0:
        raise ValueError("Informe o comprimento do tubulão.")
    conferir_topo(topo)
    par = par or pm.Parametros()
    kv = rasas.base_circular(perfil, base, topo + comprimento, metodo, **opcoes).kv
    zs = dividir(comprimento, passo)
    kh = _molas_horizontais(perfil, topo, zs, fuste, par)
    nos = [MolaNo(float(z), 0.0, h) for z, h in zip(zs, kh)]
    nos[-1] = MolaNo(float(zs[-1]), kv * math.pi * base ** 2 / 4.0, kh[-1], kv * math.pi * base ** 4 / 64.0)
    return Fuste(tuple(nos), ecs * math.pi * fuste ** 2 / 4.0, ecs * math.pi * fuste ** 4 / 64.0)


def rigidez_axial(f: Fuste) -> float:
    """kN/m: a mola vertical da cabeça da barra com as molas dos nós, condensada da ponta para a cabeça."""
    k = f.nos[-1].kz
    for a, b in zip(f.nos[-2::-1], f.nos[:0:-1]):
        barra = f.ea / (b.z - a.z)
        k = a.kz + k * barra / (k + barra)
    return k
