"""SE.1: CRV da fundação rasa (sapata, radier) e da base do tubulão, por três caminhos. Sem Qt.

- Valores padronizados: tabela pelo tipo de solo (média da faixa) ou pela tensão admissível (Morrison, 1993, a de
  `kv_nspt`). Não dependem do tamanho da base. A tensão pode ser N/5 ou a básica do solo (padrão, D-2796): a da NBR 6122:1996
  (6.2.2.5), pelo estado do solo no NSPT, corrigida nas areias pela largura e nas argilas pela área. A edição de 2022 não traz
  mais essa tabela: serve à mola, não à verificação da tensão.
- Ensaio de placa: K30 da placa de 30 cm levado à base por Terzaghi, *Evaluation of coefficients of subgrade reaction*,
  Géotechnique 5(4), 1955: argila kv = K30·(0,30/B)·(L/B + 0,5)/(1,5·L/B); areia kv = K30·((B + 0,30)/(2B))², B o menor lado.
- Recalque estimado: kv = q/w, w no centro da área flexível sobre o meio elástico em camadas (Steinbrenner, `settlement`), até o fim da
  sondagem, como a referência (D-2796), com E do NSPT por Teixeira e
  Godoy (1996), E = α·K·N, ou por Schmertmann, E = 3·K·N com o K da mesma tabela.

O CRV é um só para a base toda (sem o efeito da vizinhança entre os nós); `por_ponto` dá o do meio elástico ponto a ponto,
mais rígido nas bordas. As molas dos nós são CRV × área de influência: metade na borda e um quarto no canto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes import kv_nspt
from estructo.fundacoes import molas as fm
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import tabelas
from estructo.fundacoes.interacao.perfis import Perfil
from estructo.fundacoes.sapatas.sapatacalc import correlacoes as co
from estructo.fundacoes.sapatas.sapatacalc import settlement as st

KGF_CM3 = kv_nspt.KGF_CM3
TIPO_DE_SOLO, TENSAO, PLACA, RECALQUE = "tipo de solo", "tensão admissível", "ensaio de placa", "recalque estimado"
BASICA = "tensão básica"
METODOS = (BASICA, TIPO_DE_SOLO, TENSAO, PLACA, RECALQUE)
TEIXEIRA_GODOY, SCHMERTMANN = "Teixeira e Godoy", "Schmertmann"
ALFA_SCHMERTMANN = 3.0
FATOR_PROFUNDIDADE = fm.FATOR_PROFUNDIDADE

# kgf/cm³ (mínimo, máximo) por tipo de solo: tabela de uso corrente (Moraes, *Estruturas de fundações*, McGraw-Hill, 1976)
CRV_POR_SOLO = {
    "Turfa leve, solo pantanoso": (0.5, 1.0), "Turfa pesada, solo pantanoso": (1.0, 1.5),
    "Areia fina de praia": (1.0, 1.5), "Aterro de silte, areia e cascalho": (1.0, 2.0),
    "Argila molhada": (2.0, 3.0), "Argila úmida": (4.0, 5.0), "Argila seca": (6.0, 8.0),
    "Argila seca endurecida": (10.0, 10.0), "Silte compactado com areia e pedra": (8.0, 10.0),
    "Silte compactado com areia e muita pedra": (10.0, 12.0), "Cascalho miúdo com areia fina": (8.0, 12.0),
    "Cascalho médio com areia fina": (10.0, 12.0), "Cascalho grosso com areia grossa": (12.0, 15.0),
    "Cascalho grosso com pouca areia": (15.0, 20.0), "Cascalho grosso com pouca areia, compactado": (20.0, 25.0),
}
# K30 de Terzaghi (1955), kgf/cm³, valor proposto. Areia: (N máximo do estado, seca ou úmida, submersa); argila: (N máximo, K30).
# A argila segue as faixas de NSPT de uso corrente nos programas (rija 4,8 e dura 9,6), que ficam uma classe acima do texto de
# Terzaghi pelos nomes da NBR 6484; a tabela dele começa na rija: abaixo dela vale 2,4, com aviso (D-2791)
K30_AREIA = ((8, 1.3, 0.8), (18, 4.2, 2.6), (math.inf, 16.0, 9.6))
K30_ARGILA = ((10, 2.4), (19, 4.8), (math.inf, 9.6))
N_ARGILA_RIJA, N_ARGILA_DURA_TERZAGHI = 10.5, 30.5


# tensão básica, kgf/cm²: (N máximo do estado, σ₀). O silte segue a argila
SIGMA0_AREIA = ((18, 2.0), (40, 4.0), (math.inf, 5.0))
SIGMA0_ARGILA = ((10, 1.0), (19, 2.0), (math.inf, 3.0))
SIGMA0_ROCHA = {pm.ROCHA_ALTERADA: 15.0, pm.ROCHA_SA: 30.0}
LARGURA_MAXIMA = 10.0                 # m, da correção na areia
AREA_SEM_REDUCAO = 10.0               # m², na argila
N_FRACO_AREIA, N_FRACO_ARGILA = 8, 5  # até aqui o solo está abaixo da primeira linha da tabela da norma


@dataclass(frozen=True)
class Crv:
    kv: float                         # kN/m³
    metodo: str
    memoria: tuple[str, ...] = ()
    avisos: tuple[str, ...] = ()


def crv_do_solo(solo: str) -> float:
    """kN/m³: a média da faixa da tabela por tipo de solo."""
    a, b = CRV_POR_SOLO[solo]
    return (a + b) / 2.0 * KGF_CM3


def k30_terzaghi(granular: bool, n: float, submerso: bool = False) -> float:
    """kN/m³: K30 da placa pelo estado do solo no NSPT `n` (valores de Terzaghi, 1955; faixas da D-2791)."""
    n = math.floor(n + 0.5)
    if granular:
        return next(sub if submerso else seco for lim, seco, sub in K30_AREIA if n <= lim) * KGF_CM3
    return next(k for lim, k in K30_ARGILA if n <= lim) * KGF_CM3


def crv_da_placa(k30: float, b: float, l: float, granular: bool) -> float:
    """O K30 levado à base b × l (m), Terzaghi (1955)."""
    menor, maior = min(b, l), max(b, l)
    if granular:
        return k30 * ((menor + 0.30) / (2.0 * menor)) ** 2
    m = maior / menor
    return k30 * 0.30 / menor * (m + 0.5) / (1.5 * m)


def sigma0(solo: str, n: float) -> float:
    """kgf/cm²: a linha da tabela da tensão básica."""
    if solo in SIGMA0_ROCHA:
        return SIGMA0_ROCHA[solo]
    return next(s for lim, s in (SIGMA0_AREIA if solo.startswith("Areia") else SIGMA0_ARGILA) if math.floor(n + 0.5) <= lim)


def tensao_basica(perfil: Perfil, b: float, l: float, prof: float, tipo: str = tabelas.SAPATA) -> tuple[float, str, tuple[str, ...]]:
    """(kPa, memória, avisos) da tensão básica na base b × l (m): areia, σ₀·[1 + 1,5·(B − 2)/8], B o menor lado até 10 m; argila,
    σ₀·√(10/A) acima de 10 m². NSPT da primeira leitura na cota da base ou abaixo.
    `tipo`: a fundação de quem vale a linha fixada na camada (`tabelas`)."""
    leituras = sorted(perfil.spt)
    lido = next((v for z, v in leituras if z >= prof - 1e-9), leituras[-1][1]) if leituras else None
    solo, n = tabelas.leitura(perfil.camadas, prof + 1e-6, lido, tipo, tabelas.TENSAO)
    if solo in SIGMA0_ROCHA:
        s = sigma0(solo, 0.0)
        return s * kv_nspt.KGF_CM2, f"σ₀ = {fm._n(s, 1)} kgf/cm², {solo.lower()}", ()
    if n is None:
        raise ValueError(f"A {perfil.nome} não tem NSPT.")
    areia = solo.startswith("Areia")
    s0 = sigma0(solo, n)
    fator = 1.0 + 1.5 * (min(b, l, LARGURA_MAXIMA) - 2.0) / 8.0 if areia else min(1.0, math.sqrt(AREA_SEM_REDUCAO / (b * l)))
    avisos = () if math.floor(n + 0.5) > (N_FRACO_AREIA if areia else N_FRACO_ARGILA) else (
        f"{solo} com N = {fm._n(n, 0)}: solo fraco para a tensão básica, CRV bem maior que o do recalque estimado",)
    return s0 * fator * kv_nspt.KGF_CM2, f"σ₀ = {fm._n(s0, 1)} kgf/cm² (N = {fm._n(n, 0)}, {solo}) × {fm._n(fator, 3)}", avisos


def camadas_elasticas(perfil: Perfil, modulo: str = TEIXEIRA_GODOY, prof: float = 0.0) -> tuple[list[st.CamadaSolo], bool]:
    """(camadas com E e ν, chegou à rocha), metro a metro contado da base na profundidade `prof` até a última leitura, com o solo e o NSPT do
    fim de cada metro, como a referência (D-2796). A rocha é o indeslocável."""
    leituras = sorted(perfil.spt)
    fim = leituras[-1][0] if leituras else 0.0
    rocha = min((max(c.topo, prof) for c in perfil.camadas if c.solo in pm.ROCHAS and c.base > prof + 1e-6), default=math.inf)
    fundo, saida = min(fim, rocha), []
    if fundo <= prof + 1e-6:
        return saida, rocha <= fim
    zs = np.append(np.arange(prof, fundo - 1e-6, 1.0), fundo)
    for a, b in zip(zs, zs[1:]):
        solo = fm._solo_em(b - 1e-6, perfil.camadas)
        n = next(v for z, v in leituras if z >= b - 1e-9)
        p = co.propriedades(solo, max(fm.N_MIN, min(n, fm.N_MAX)))
        e = p.E * ALFA_SCHMERTMANN / co.ALFA_E[co.fracao_principal(solo)] if modulo == SCHMERTMANN else p.E
        saida.append(st.CamadaSolo(float(a), float(b), e, p.nu, solo))
    return saida, rocha <= fim


def no_bulbo(perfil: Perfil, prof: float, b: float, l: float) -> tuple[float, str]:
    """(N médio até 2 vezes o menor lado abaixo da base, solo na base)."""
    n, _lidas = kv_nspt.n_medio([(z, max(fm.N_MIN, min(v, fm.N_MAX))) for z, v in perfil.spt], prof,
                                prof + fm.BULBO * min(b, l))
    if n is None:
        raise ValueError(f"A {perfil.nome} não tem NSPT abaixo da base.")
    solo = fm._solo_em(prof + 1e-6, perfil.camadas)
    return n, solo


def calcular(perfil: Perfil, b: float, l: float, prof: float, metodo: str = BASICA, *, solo_tabela: str = "",
             tensao: float | None = None, k30: float | None = None, modulo: str = TEIXEIRA_GODOY, tipo: str = tabelas.SAPATA) -> Crv:
    """CRV da base retangular b × l (m) na profundidade `prof` (m, da boca do furo). `tensao` (kPa) e `k30` (kN/m³)
    informados valem no lugar dos da sondagem. ValueError com o motivo quando não dá para calcular."""
    if min(b, l) <= 0:
        raise ValueError("Informe os lados da base, maiores que zero.")
    if prof < 0.0:
        raise ValueError("A base fica acima da boca do furo.")
    if any(v is not None and v <= 0.0 for v in (tensao, k30)):
        raise ValueError("A tensão admissível e o K30 informados devem ser maiores que zero.")
    if metodo == TIPO_DE_SOLO:
        if solo_tabela not in CRV_POR_SOLO:
            raise ValueError("Escolha o tipo de solo da tabela de CRV.")
        return Crv(crv_do_solo(solo_tabela), metodo, (f"tabela por tipo de solo: {solo_tabela}",))
    if metodo == BASICA:
        sigma, memoria, avisos = tensao_basica(perfil, b, l, prof, tipo)
        return Crv(kv_nspt.kv_tabela(sigma), metodo, (memoria,), avisos)
    if metodo == TENSAO:
        avisos = []
        if tensao is None:
            n, _solo = no_bulbo(perfil, prof, b, l)
            tensao = kv_nspt.tensao_admissivel_nspt(n)
        if tensao > kv_nspt.SIGMA_MAX_TABELA * kv_nspt.KGF_CM2:
            avisos.append("tensão admissível acima da última linha da tabela: CRV extrapolado")
        return Crv(kv_nspt.kv_tabela(tensao), metodo, (f"σadm = {fm._n(tensao / kv_nspt.KGF_CM2, 2)} kgf/cm²",), tuple(avisos))
    if metodo == PLACA:
        n, solo = no_bulbo(perfil, prof, b, l)
        classe = co.classe(solo)
        if classe is None:
            raise ValueError(f"{solo}: o ensaio de placa vale para areia e argila.")
        granular, avisos = classe == co.GRANULAR, []
        if k30 is None:
            na = perfil.nivel_agua
            submerso = na is not None and na < prof + min(b, l)
            k30 = k30_terzaghi(granular, n, submerso)
            if not granular and n < N_ARGILA_RIJA:
                avisos.append("argila abaixo de rija: fora da tabela de Terzaghi (1955), K30 extrapolado")
            elif not granular and n < N_ARGILA_DURA_TERZAGHI:
                avisos.append("K30 da argila pela faixa de NSPT do critério: o dobro do que Terzaghi (1955) dá à mesma consistência")
        return Crv(crv_da_placa(k30, b, l, granular), metodo,
                   (f"K30 = {fm._n(k30 / KGF_CM3, 2)} kgf/cm³", f"N médio = {fm._n(n, 1)}, {solo}"), tuple(avisos))
    if metodo == RECALQUE:
        camadas, limite, avisos = _meio(perfil, b, l, prof, modulo)
        q = 100.0
        w = float(st.campo_recalques(np.zeros((1, 2)), b, l, q, camadas, prof, limite)[0])
        return Crv(q / w, metodo, (f"recalque no centro, base indeslocável a {fm._n(limite, 2)} m", f"E por {modulo}"), avisos)
    raise ValueError(f"Método de CRV desconhecido: {metodo}.")


def _meio(perfil: Perfil, b: float, l: float, prof: float, modulo: str):
    camadas, rocha = camadas_elasticas(perfil, modulo, prof)
    if not camadas:
        raise ValueError(f"A base fica na rocha ou abaixo do fim da {perfil.nome}: sem recalque a estimar.")
    fundo = camadas[-1].base
    regra = prof + st.fator_profundidade_efetivo(FATOR_PROFUNDIDADE, b, l) * min(b, l)
    avisos = () if rocha or fundo >= regra - 1e-6 else (
        f"a {perfil.nome} termina a {fm._n(fundo, 2)} m e o solo influi até {fm._n(regra, 2)} m: CRV maior que o real",)
    return camadas, fundo, avisos


def por_ponto(perfil: Perfil, b: float, l: float, prof: float, pontos, modulo: str = TEIXEIRA_GODOY) -> np.ndarray:
    """CRV (kN/m³) em cada ponto (x, y) da base, centrada na origem: q/w(x, y) da área flexível."""
    if any(abs(x) > b / 2.0 + 1e-6 or abs(y) > l / 2.0 + 1e-6 for x, y in pontos):
        raise ValueError("Há ponto fora da base.")
    camadas, limite, _avisos = _meio(perfil, b, l, prof, modulo)
    q = 100.0
    return q / st.campo_recalques(np.abs(np.asarray(pontos, dtype=float)), b, l, q, camadas, prof, limite)


def lado_equivalente(diametro: float) -> float:
    """O lado (m) do quadrado de mesma área do círculo."""
    return diametro * math.sqrt(math.pi) / 2.0


def base_circular(perfil: Perfil, diametro: float, prof: float, metodo: str = BASICA, **opcoes) -> Crv:
    """CRV da base circular (tubulão): a do quadrado de mesma área."""
    lado = lado_equivalente(diametro)
    return calcular(perfil, lado, lado, prof, metodo, tipo=tabelas.TUBULAO, **opcoes)


def areas_dos_nos(xs, ys) -> np.ndarray:
    """Área de influência (m²) de cada nó da malha `xs` × `ys` (coordenadas crescentes, com as bordas)."""
    def faixa(v):
        v = np.asarray(v, dtype=float)
        if len(v) < 2 or np.any(np.diff(v) <= 0):
            raise ValueError("A malha precisa de coordenadas crescentes, com as duas bordas.")
        meio = np.concatenate(([v[0]], (v[1:] + v[:-1]) / 2.0, [v[-1]]))
        return np.diff(meio)
    return np.outer(faixa(xs), faixa(ys))


def molas_dos_nos(xs, ys, kv) -> np.ndarray:
    """Mola vertical (kN/m) de cada nó: CRV (um valor ou um por nó) × área de influência."""
    return areas_dos_nos(xs, ys) * np.asarray(kv, dtype=float)
