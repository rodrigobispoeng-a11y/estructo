"""SE.1: molas do solo ao longo da estaca e do tubulão, nó a nó, para a barra discretizada no pórtico. Sem Qt.

Estaca vertical, em cada nó (a cada metro do fuste) e na ponta:
1. a carga da estaca passa ao solo primeiro pelo atrito, na proporção da resistência de cada trecho; a ponta recebe o que excede a
   resistência lateral (`padrao`, D-2796). Com os critérios do FundaCalc (`pm.Parametros`), na proporção das duas resistências;
2. o recalque da ponta sai da equação de Mindlin com o artifício de Steinbrenner nas camadas (Aoki e Lopes, 1975), somando as
   cargas de TODAS as estacas do grupo, também as dos outros blocos quando informadas;
3. no bloco rígido, a carga de cada estaca é a que deixa as cabeças num plano (o ponto fixo do ciclo reações → recalques →
   rigidezes de Iwamoto, *Alguns aspectos dos efeitos da interação solo-estrutura em edifícios de múltiplos andares com
   fundação profunda*, EESC-USP, 2000), resolvido direto porque o meio é linear, e repetido se alguma ponta entra em carga;
4. a mola do nó é a força que ele passa ao solo dividida pelo deslocamento dele: o recalque da ponta mais o encurtamento do
   fuste do nó à ponta. A barra com essas molas devolve o recalque do passo 2.

Horizontal: CRH = n_h·z pelo NSPT (`padrao`) × largura × comprimento de influência do nó; sem redução de grupo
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
from estructo.fundacoes.interacao import padrao, rasas, tabelas
from estructo.fundacoes.interacao.fonte import Fonte, dados_da_estaca, nspt
from estructo.fundacoes.interacao.perfis import Perfil

PASSO = 1.0                              # m, discretização do fuste
SEM_RESISTENCIA = "O NSPT é zero em toda a estaca: sem resistência não há como repartir a carga no solo."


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
    todas = [*pos, *(tuple(v[:2]) for v in vizinhas)]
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
    """Com os critérios do FundaCalc."""
    def reacao(z: float) -> float:
        cota = topo + z
        return fm.modulo_horizontal(fm._solo_em(cota, perfil.camadas), nspt(perfil, cota), z, par) * largura
    return [reacao((a + b) / 2.0) * (b - a) for a, b in _influencia(zs)]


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


def _atrito_primeiro(fonte: Fonte, pos, vizinhas, n: float, mx: float, my: float, abaixo: float = 0.0):
    """(cargas, recalques, flexibilidade da estaca isolada só com atrito) do bloco rígido, com a carga passada ao solo primeiro pelo atrito.
    Troca o conjunto das pontas em carga até ele fechar."""
    xs, ys = np.array(pos).T
    # o bulbo do grupo desce ao menos este múltiplo da menor largura do bloco
    fundo = 0.0 if len(pos) == 1 else fonte.ponta + fonte.par.indeslocavel_grupo * (min(np.ptp(xs), np.ptp(ys)) + fonte.res.geometria.d)
    fundo = max(fundo, fonte.ponta + abaixo if abaixo > 0.0 else 0.0)

    def matriz(calculo, eixos, base: float) -> np.ndarray:
        d = np.hypot(*(np.subtract.outer(np.array(pos)[:, i], np.array(eixos)[:, i]) for i in (0, 1)))
        return np.array(calculo(d.ravel(), fonte.cota_boca - fonte.ponta, base)).reshape(2, *d.shape)
    fl, fp = matriz(fonte.recalques, pos, fundo)
    no_atrito, na_ponta = fonte.encurtamento()
    fl[np.diag_indices(len(pos))] += no_atrito
    fp[np.diag_indices(len(pos))] += na_ponta
    externo, por_fonte = np.zeros(len(pos)), {}
    for x, y, q, *outra in vizinhas:
        if q > 0.0:
            por_fonte.setdefault(outra[0] if outra else fonte, []).append((x, y, q))
    for f, grupo in por_fonte.items():
        q = np.array([g[2] for g in grupo])
        s = f.pela_ponta(q)
        # o indeslocável do bloco vale também para o que a vizinha causa nele
        ml, mp = matriz(f.recalques_ao_longe, [g[:2] for g in grupo], max(fundo, fonte.indeslocavel) + f.cota_boca - fonte.cota_boca)
        externo += ml @ (q * (1.0 - s)) + mp @ (q * s)
    # w = fl·min(P; Rl) + fp·max(P − Rl; 0): linear enquanto não muda o conjunto das pontas em carga
    em_carga, lateral = np.zeros(len(pos), dtype=bool), fonte.lateral
    for volta in range(20 * (len(pos) + 1)):
        flex = np.where(em_carga, fp, fl)
        parcela_fixa = (fl - fp)[:, em_carga].sum(axis=1) * lateral
        cargas, recalques = cargas_no_bloco_rigido(flex, pos, n, mx, my, externo + parcela_fixa)
        trocam = np.flatnonzero((cargas > lateral * (1.0 + 1e-9)) != em_carga)     # a folga: carga igual à lateral não alterna
        if not len(trocam):
            return cargas, recalques, fl[0, 0]
        if volta > len(pos):             # uma por vez, para não alternar
            trocam = trocam[np.argmax(np.abs(cargas[trocam] - lateral))]
        em_carga[trocam] = ~em_carga[trocam]
    raise ValueError("A repartição da carga entre o fuste e a ponta não convergiu.")


def estacas_do_grupo(perfil, tipo: str, diametro: float, topo: float, comprimento: float, pos, n: float, mx: float = 0.0,
                     my: float = 0.0, *, vizinhas=(), fck: float | None = None, passo: float = PASSO,
                     par: pm.Parametros | None = None, abaixo: float = 0.0) -> list[EstacaNoGrupo]:
    """As estacas verticais iguais do bloco rígido, nas posições `pos` (m), com as molas do solo nó a nó. `perfil`: um `Perfil` ou
    [(Perfil, peso)]. `vizinhas`: [(x, y, carga em kN)] das estacas de outros blocos, iguais a estas, nos mesmos eixos, ou
    (x, y, carga, `Fonte`) quando o solo ou a estaca delas é outro. `topo`: profundidade da cabeça (m, da boca do primeiro furo).
    `abaixo`: o bulbo do grupo desce ao menos isto (m) da ponta, quando o grupo é maior que o bloco (radier estaqueado).
    A estaca que não penetra na rocha sã para no topo dela, com aviso: o fuste devolvido tem esse comprimento."""
    if n <= 0.0:
        raise ValueError("O bloco precisa de carga vertical de compressão.")
    pos = [tuple(map(float, p)) for p in pos]
    conferir_topo(topo)
    _conferir_distancias(pos, vizinhas, diametro)
    par = par or padrao.parametros(diametro)
    avisos, pedido = [], comprimento
    if isinstance(par, padrao.ParametrosInteracao):
        f = Fonte(perfil, tipo, diametro, topo, comprimento, fck=fck, par=par)
        res, perfis, total, comprimento, ea, ei = f.res, [p for p, _w in f.perfis], f.resistencia, f.comprimento, f.ea, f.ei
        if total <= 0.0:
            raise ValueError(SEM_RESISTENCIA)
        cargas, recalques, isolada = _atrito_primeiro(f, pos, vizinhas, n, mx, my, abaixo)
        na_ponta = f.pela_ponta(cargas)
        zs = dividir(comprimento, passo)
        # cada nó leva o trecho inteiro acima dele, no atrito e na horizontal
        no_atrito = np.append(0.0, np.diff([f.acumulado(z) for z in zs]))
        kh = [0.0] + [f.coeficiente_horizontal(a, b) * res.geometria.d * (b - a) for a, b in zip(zs, zs[1:])]
        if cargas.max() > total + 1e-6:
            avisos.append(f"carga de {fm._n(cargas.max(), 0)} kN numa estaca, acima da resistência de ruptura do solo, "
                          f"{fm._n(total, 0)} kN")
    else:
        if not isinstance(perfil, Perfil) or any(len(v) > 3 for v in vizinhas):
            raise ValueError("A média das sondagens e as vizinhas diferentes pedem os critérios da interação solo-estrutura.")
        res = ce.calcular(dados_da_estaca(perfil, tipo, diametro, topo, comprimento, fck), par)
        atrito, rp, total = rec.transferencia(res)
        if total <= 0.0:
            raise ValueError(SEM_RESISTENCIA)
        camadas = [calc.Camada(float(c.topo), float(c.base), c.solo) for c in perfil.camadas]
        g, encurtamento = rec.resposta_do_grupo(res, camadas, par, pos)
        flex = np.array([[g(None) + encurtamento if i == j else g(round(math.dist(p, q), 6)) for j, q in enumerate(pos)]
                         for i, p in enumerate(pos)])
        externo = [sum(c * g(round(math.dist(p, (x, y)), 6)) for x, y, c in vizinhas if c > 0.0) for p in pos]
        cargas, recalques = cargas_no_bloco_rigido(flex, pos, n, mx, my, externo)
        isolada, na_ponta, perfis, comprimento = flex[0, 0], np.full(len(pos), rp / total), [perfil], res.estaca.ponta - topo
        ea = calc.modulo_concreto(res.estrutural.fck_concreto, par) * 1000.0 * res.geometria.ac
        ei = ea / res.geometria.ac * fm._inercia(res.geometria)
        zs = dividir(comprimento, passo)
        # metade de cada trecho vizinho, para o encurtamento sair igual ao do atrito distribuído
        trecho = np.diff([rec._acumulado(atrito, topo + z) for z in zs]) / (sum(d for _a, _b, d in atrito) or 1.0)
        no_atrito = (np.append(trecho, 0.0) + np.append(0.0, trecho)) / 2.0
        kh = _molas_horizontais(perfil, topo, zs, res.geometria.d, par)
    if comprimento < pedido - 1e-6:
        avisos.insert(0, f"a estaca para na rocha sã, com {fm._n(comprimento, 2)} m de comprimento")
    curta = fm.aviso_sondagem_curta(max(c.base for p in perfis for c in p.camadas), topo + comprimento, res.geometria.d)
    if curta:
        avisos.append(curta)
    saida = []
    for p, w, s in zip(cargas, recalques, na_ponta):
        # tracionada: as molas de uma estaca só, a carga unitária
        carga, cabeca = (p, w) if p > 0.0 else (1.0, isolada)
        parcela = no_atrito * (1.0 - s)
        parcela[-1] += s
        # encurtamento do nó até a ponta, por kN de carga na cabeça
        normal = 1.0 - np.cumsum(parcela)[:-1]
        ate_a_ponta = np.append(np.cumsum((normal * np.diff(zs) / ea)[::-1])[::-1], 0.0)
        ponta = cabeca - carga * ate_a_ponta[0]
        if ponta <= 0.0:
            raise ValueError("Recalque da ponta nulo: a estaca termina no indeslocável; use a ponta presa.")
        kz = carga * parcela / (ponta + carga * ate_a_ponta)
        nos = tuple(MolaNo(float(z), float(k), float(h)) for z, k, h in zip(zs, kz, kh))
        saida.append(EstacaNoGrupo(float(p), float(w), Fuste(nos, ea, ei), tuple(avisos)))
    return saida


def tubulao(perfil: Perfil, fuste: float, base: float, topo: float, comprimento: float, *, metodo: str = rasas.BASICA,
            ecs: float = 25e6, passo: float = PASSO, par: pm.Parametros | None = None, **opcoes) -> Fuste:
    """O tubulão de fuste e base circulares (diâmetros em m) com as molas do solo. `ecs` em kPa. `opcoes`: as de
    `rasas.calcular`. Peso, sino e resistência ao atrito do fuste ficam fora."""
    if not 0.0 < fuste <= base:
        raise ValueError("A base do tubulão não pode ser menor que o fuste.")
    if comprimento <= 0.0:
        raise ValueError("Informe o comprimento do tubulão.")
    conferir_topo(topo)
    par = par or padrao.parametros(fuste)
    kv = rasas.base_circular(perfil, base, topo + comprimento, metodo, **opcoes).kv
    zs = dividir(comprimento, passo)
    if isinstance(par, padrao.ParametrosInteracao):
        kh = [0.0] + [par.coeficiente_horizontal(*tabelas.leitura(perfil.camadas, topo + (a + b) / 2.0, nspt(perfil, topo + b), tabelas.TUBULAO, tabelas.HORIZONTAL), b)
                      * fuste * (b - a) for a, b in zip(zs, zs[1:])]
    else:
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
