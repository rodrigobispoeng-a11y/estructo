"""P.12e4: molas de uma fundação isolada (sapata ou bloco sobre 1 a 4 estacas) a partir da sondagem. Sem Qt.

Cinco molas na base da fundação (base da sapata ou arrasamento das estacas): vertical Kz, horizontais Khx e Khy e de rotação Krx (gira em torno de x) e Kry. Cada
fundação sai por dois modelos, lado a lado, e a escolha é do engenheiro.

Sapata (B ao longo de x, L ao longo de y, rígida):
- meio elástico: Steinbrenner em camadas com o deslocamento de corpo rígido imposto à base
  (`settlement.rigidez_base_rigida`), E = α·K·N de Teixeira & Godoy (1996) metro a metro da sondagem;
- Winkler: kv pela tensão admissível do NSPT médio no bulbo (`kv_nspt`), Kz = kv·B·L, Kr = kv·I da base;
- horizontal: nenhum dos dois modelos a dá. Kh = Kz × (Kh/Kz) da base rígida retangular no semiespaço elástico, Gazetas,
  *Foundation Engineering Handbook*, 2.ª ed., 1991, cap. 15, tabela 15.1 (sem o embutimento), corrigida para a camada de
  espessura finita (Kausel, 1974): D-2690.

Bloco rígido sobre estacas verticais iguais:
- vertical: matriz de flexibilidade das estacas pelo recalque de Aoki & Lopes (1975, Mindlin) com a parcela de cada
  estaca nas vizinhas (`fundacalc.recalque.recalques_do_bloco`) e o encurtamento do fuste; ao lado, a estaca com a ponta
  presa, E·A/L (D-207), sem o solo;
- horizontal e giro da cabeça: estaca no meio de Winkler, com o módulo do solo do NSPT (tabela m do FundaCalc), por
  viga em elementos finitos; sem redução de grupo (D-2691);
- as molas saem da rigidez 2 × 2 (deslocamento e giro) do conjunto em cada plano, pelo inverso da flexibilidade direta:
  Kh = 1/F(u,u) e Kr = 1/F(θ,θ), com o outro movimento livre (a mola do pórtico não tem o acoplamento).

Tudo linear: as molas valem para as cargas de serviço. Unidades: m, kN, kPa, MPa (fck, E do solo), rad.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.estacas.fundacalc import recalque as rec
from estructo.fundacoes.sapatas.sapatacalc import correlacoes, settlement

SAPATA, BLOCO = "sapata", "bloco"
FORCA, MOLA = "forca", "mola"     # kN e kN/m na memória: a tela põe na unidade do projeto
TF = 9.80665                      # kN por tf
FATOR_PROFUNDIDADE = 4.0          # base indeslocável a Df + 4B na sapata quadrada (`settlement`)
BULBO = 2.0                       # N médio do Winkler: até 2B abaixo da base
N_MIN, N_MAX = 1.0, 40.0          # limites do NSPT nas correlações


@dataclass
class DadosMolas:
    nome: str = "F1"
    tipo: str = SAPATA
    cota_apoio: float = 1.5                 # m, profundidade da base da sapata ou do arrasamento das estacas
    # sapata
    b: float = 1.50                         # m, ao longo de x
    l: float = 2.00                         # m, ao longo de y
    # bloco
    n_estacas: int = 2
    espacamento: float = 1.00               # m, entre eixos
    tipo_estaca: str = pm.HELICE
    diametro: float = 0.40                  # m (lado na quadrada)
    ponta: float = 10.0                     # m, profundidade
    fck: float | None = None                # MPa; None = o mínimo do tipo
    # sondagem
    camadas: list[ce.CamadaSolo] = field(default_factory=lambda: [ce.CamadaSolo(0.0, 4.0, "Argila arenosa"),
                                                                  ce.CamadaSolo(4.0, 15.0, "Areia argilosa")])
    spt: list[tuple[float, float]] = field(default_factory=lambda: [
        (float(z), float(n)) for z, n in enumerate((4, 6, 8, 9, 10, 12, 14, 15, 18, 20, 24, 28, 32, 36, 40), start=1)])


@dataclass(frozen=True)
class Molas:
    """kN/m nas translações, kN·m/rad nos giros; `kr_x` gira em torno de x (momento Mx), `kr_y` em torno de y."""
    modelo: str
    kz: float
    kh_x: float
    kh_y: float
    kr_x: float
    kr_y: float


@dataclass
class ResultadoMolas:
    dados: DadosMolas
    molas: list[Molas]
    memoria: list[tuple[str, float | str, str]]     # (nome, valor, FORCA ou MOLA; "" = texto já com a unidade)
    avisos: list[str] = field(default_factory=list)


def validar(d: DadosMolas) -> None:
    if d.tipo not in (SAPATA, BLOCO):
        raise ValueError("Escolha sapata ou bloco sobre estacas.")
    if d.cota_apoio < 0:
        raise ValueError("A profundidade de apoio não pode ser negativa.")
    if d.tipo == SAPATA and not min(d.b, d.l) > 0:
        raise ValueError("Informe os lados da sapata, maiores que zero.")
    if d.tipo == BLOCO:
        if d.n_estacas not in (1, 2, 3, 4):
            raise ValueError("O bloco tem de 1 a 4 estacas.")
        if d.n_estacas > 1 and d.espacamento < d.diametro - 1e-9:
            raise ValueError("O espaçamento entre eixos é menor que o diâmetro: as estacas se sobrepõem.")
    if not d.camadas:
        raise ValueError("Informe as camadas da sondagem.")
    if not d.spt:
        raise ValueError("Informe as leituras do SPT.")
    zs = [z for z, _n in d.spt]
    if any(b - a < 1e-6 for a, b in zip([0.0, *zs], zs)):
        raise ValueError("As leituras do SPT vão da mais rasa à mais funda, sem repetir a profundidade.")
    if any(n < 0 for _z, n in d.spt):
        raise ValueError("O NSPT não pode ser negativo.")
    if any(c.base <= c.topo for c in d.camadas):
        raise ValueError("Cada camada precisa da base abaixo do topo.")
    if any(abs(b.topo - a.base) > 1e-6 for a, b in zip(d.camadas, d.camadas[1:])):
        raise ValueError("Cada camada começa onde a anterior termina: há lacuna ou sobreposição na sondagem.")
    if max(z for z, _n in d.spt) <= d.cota_apoio:
        raise ValueError("A sondagem precisa passar da profundidade de apoio.")


def calcular(d: DadosMolas) -> ResultadoMolas:
    validar(d)
    return _sapata(d) if d.tipo == SAPATA else _bloco(d)


# ------------------------------------------------------------------------------------------------ sapata
def perfil_elastico(d: DadosMolas) -> tuple[list[settlement.CamadaSolo], bool]:
    """(camadas, chegou à rocha). A rocha não tem módulo pelo SPT: o perfil para no topo dela, que é o indeslocável. Uma camada por leitura do SPT (a leitura a z representa o trecho acima dela, como no FundaCalc), dividida nas
    mudanças de solo, com E = α·K·N e ν de Teixeira & Godoy (1996)."""
    saida, topo = [], 0.0
    for z, n in sorted(d.spt):
        divisas = sorted({topo, z, *(c for x in d.camadas for c in (x.topo, x.base) if topo < c < z)})
        for a, b in zip(divisas, divisas[1:]):
            solo = _solo_em((a + b) / 2.0, d.camadas)
            if solo in pm.ROCHAS:
                return saida, True
            p = correlacoes.propriedades(solo, max(N_MIN, min(n, N_MAX)))
            saida.append(settlement.CamadaSolo(a, b, p.E, p.nu, solo))
        topo = z
    return saida, False


def _solo_em(z: float, camadas) -> str:
    return next((c.solo for c in camadas if c.topo - 1e-9 <= z <= c.base + 1e-9),
                max(camadas, key=lambda c: c.base).solo)


def razao_horizontal(bx: float, by: float, nu: float) -> tuple[float, float]:
    """(Khx/Kz, Khy/Kz) da base rígida retangular na superfície do semiespaço elástico (Gazetas, 1991, tabela 15.1).
    Com 2L × 2B, L ≥ B e r = B/L: Kz = 2GL/(1 − ν)·(0,73 + 1,54·r^0,75); na direção do lado menor
    2GL/(2 − ν)·(2 + 2,5·r^0,85); na do maior, essa menos 0,2/(0,75 − ν)·G·L·(1 − r). G e L se cancelam."""
    r = min(bx, by) / max(bx, by)
    kz = 2.0 / (1.0 - nu) * (0.73 + 1.54 * r ** 0.75)
    menor = 2.0 / (2.0 - nu) * (2.0 + 2.5 * r ** 0.85)
    maior = menor - 0.2 / (0.75 - nu) * (1.0 - r)
    return (menor / kz, maior / kz) if bx <= by else (maior / kz, menor / kz)


def correcao_da_camada(bx: float, by: float, espessura: float) -> float:
    """Quanto a relação Kh/Kz cai na camada de espessura finita H: (1 + R/(2H))/(1 + 1,28·R/H), R do círculo de mesma
    área (Kausel, 1974, apud Gazetas, 1991): a base indeslocável enrijece a vertical mais que a horizontal."""
    r = math.sqrt(bx * by / math.pi) / espessura
    return (1.0 + r / 2.0) / (1.0 + 1.28 * r)


def _sapata(d: DadosMolas) -> ResultadoMolas:
    camadas, rocha = perfil_elastico(d)
    fundo = camadas[-1].base if camadas else 0.0
    if fundo <= d.cota_apoio + 1e-6:
        raise ValueError("A base fica na rocha: não há mola de solo a calcular.")
    regra = d.cota_apoio + settlement.fator_profundidade_efetivo(FATOR_PROFUNDIDADE, d.b, d.l) * min(d.b, d.l)
    limite = min(fundo, regra)
    k = settlement.rigidez_base_rigida(d.b, d.l, camadas, d.cota_apoio, limite)
    abaixo = [(min(c.base, limite) - max(c.topo, d.cota_apoio), c) for c in camadas
              if c.base > d.cota_apoio and c.topo < limite]
    esp = sum(h for h, _c in abaixo)
    nu = sum(h * c.nu for h, c in abaixo) / esp
    rx, ry = (v * correcao_da_camada(d.b, d.l, limite - d.cota_apoio) for v in razao_horizontal(d.b, d.l, nu))
    bulbo = BULBO * min(d.b, d.l)
    n, lidas = kv_nspt.n_medio([(z, max(N_MIN, min(v, N_MAX))) for z, v in d.spt], d.cota_apoio, d.cota_apoio + bulbo)
    sigma = kv_nspt.tensao_admissivel_nspt(n)
    kv = kv_nspt.kv_tabela(sigma)
    kzw = kv * d.b * d.l
    r = ResultadoMolas(d, [
        Molas("Meio elástico em camadas (Steinbrenner)", k["Kv"], rx * k["Kv"], ry * k["Kv"], k["Kx"], k["Ky"]),
        Molas("Winkler (kv do NSPT)", kzw, rx * kzw, ry * kzw, kv * d.b * d.l ** 3 / 12.0, kv * d.l * d.b ** 3 / 12.0)],
        [("E do solo abaixo da base", f"{_n(min(c.es for _h, c in abaixo), 1)} a {_n(max(c.es for _h, c in abaixo), 1)} MPa", ""),
         ("Base indeslocável", f"{_n(limite, 2)} m de profundidade", ""),
         (f"N médio até {_n(bulbo, 2)} m abaixo da base", f"{_n(n, 1)} ({lidas} leitura{'s' if lidas > 1 else ''})", ""),
         ("Tensão admissível N/5", f"{_n(sigma / kv_nspt.KGF_CM2, 2)} kgf/cm²", ""),
         ("kv do solo", f"{_n(kv / kv_nspt.KGF_CM3, 2)} kgf/cm³", ""),
         ("Kh/Kz em x e em y", f"{_n(rx, 2)} e {_n(ry, 2)}", "")])
    if fundo < regra - 1e-6 and not rocha:
        r.avisos.append(f"A sondagem termina a {_n(fundo, 2)} m e o solo influi até {_n(regra, 2)} m: abaixo dela entra como "
                        "indeslocável e a mola do meio elástico sai mais rígida que a real.")
    if kzw > 3.0 * k["Kv"]:
        r.avisos.append("O kv do NSPT não diminui com o tamanho da base: nesta sapata o Winkler dá mais de 3 vezes o meio "
                        "elástico. Prefira o modelo 1.")
    if sigma > kv_nspt.SIGMA_MAX_TABELA * kv_nspt.KGF_CM2:
        r.avisos.append("Tensão admissível acima da última linha da tabela de kv: valor extrapolado.")
    r.avisos.append("Mola horizontal pela relação da base rígida apoiada na superfície, sem contar o embutimento nem o atrito "
                    "disponível: confira o deslizamento.")
    return r


# ------------------------------------------------------------------------------------------------ bloco sobre estacas
def posicoes(n: int, s: float) -> list[tuple[float, float]]:
    """Eixos das estacas em torno do centro: 2 ao longo de x, 3 em triângulo equilátero, 4 em quadrado."""
    if n == 1:
        return [(0.0, 0.0)]
    if n == 2:
        return [(-s / 2, 0.0), (s / 2, 0.0)]
    if n == 3:
        h = s * math.sqrt(3.0) / 2.0
        return [(-s / 2, -h / 3), (s / 2, -h / 3), (0.0, 2 * h / 3)]
    return [(-s / 2, -s / 2), (s / 2, -s / 2), (s / 2, s / 2), (-s / 2, s / 2)]


def modulo_horizontal(solo: str, n: float, z: float, par: pm.Parametros) -> float:
    """Coeficiente de reação horizontal (kN/m³) na profundidade z abaixo do topo da estaca: m·z (ou m·1 m nas argilas
    médias a duras), m interpolado pelo NSPT na faixa da tabela do FundaCalc (`parametros.MOLAS_PADRAO`)."""
    faixas = [f for f in par.molas if f["solo"] == par.classe_solo(solo)]
    n = max(0.0, n)
    f = next((f for f in faixas if f["spt_max"] is None or n <= f["spt_max"] + 1e-9), faixas[-1])
    if f["spt_max"] is None:
        m = (f["m_min"] + f["m_max"]) / 2.0
    elif f["spt_max"] == f["spt_min"]:
        m = f["m_min"]
    else:
        t = min(1.0, max(0.0, (n - f["spt_min"]) / (f["spt_max"] - f["spt_min"])))
        m = f["m_min"] + t * (f["m_max"] - f["m_min"])
    return m * TF * (z if f["linear"] else 1.0)


def rigidez_cabeca(ei: float, comprimento: float, reacao, passo: float = 0.10) -> np.ndarray:
    """Rigidez 2 × 2 da cabeça (deslocamento u, giro θ = du/dz) da estaca vertical de rigidez `ei` (kN·m²) no meio de
    Winkler `reacao(z)` (kN/m por m de fuste, z a partir do topo), com a ponta livre. Viga de Euler-Bernoulli em
    elementos de dois nós, molas concentradas nos nós pela área de influência; condensada na cabeça."""
    ne = max(20, math.ceil(comprimento / passo))
    h = comprimento / ne
    k = np.zeros((2 * ne + 2, 2 * ne + 2))
    e = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                                [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    for i in range(ne):
        k[2 * i:2 * i + 4, 2 * i:2 * i + 4] += e
    for i in range(ne + 1):
        # mola do nó: o meio do trecho de influência (a cabeça e a ponta têm meio trecho)
        a, b = max(0.0, (i - 0.5) * h), min(comprimento, (i + 0.5) * h)
        k[2 * i, 2 * i] += reacao((a + b) / 2.0) * (b - a)
    flex = np.linalg.solve(k, np.eye(2 * ne + 2)[:, :2])[:2]
    return np.linalg.inv((flex + flex.T) / 2.0)


def _inercia(g: calc.Geometria) -> float:
    if g.forma == "quadrada":
        return g.d ** 4 / 12.0
    di2 = max(0.0, g.d ** 2 - 4.0 * g.ac / math.pi)          # vazada: o diâmetro interno sai da área de concreto
    return math.pi / 64.0 * (g.d ** 4 - di2 ** 2)


def _molas_do_bloco(modelo: str, flex: np.ndarray, cabeca: np.ndarray, pos) -> Molas:
    """Bloco rígido: vertical pela flexibilidade `flex` das estacas (m/kN), cabeças engastadas nele com `cabeca`."""
    n = len(pos)
    a = np.array([[1.0, x, y] for x, y in pos])
    kv = np.linalg.inv(flex)
    kz = float(a[:, 0] @ kv @ a[:, 0])

    def plano(coluna: int) -> tuple[float, float]:
        k = n * cabeca + np.array([[0.0, 0.0], [0.0, float(a[:, coluna] @ kv @ a[:, coluna])]])
        f = np.linalg.inv(k)
        return 1.0 / f[0, 0], 1.0 / f[1, 1]
    (khx, kry), (khy, krx) = plano(1), plano(2)
    return Molas(modelo, kz, khx, khy, krx, kry)


def _bloco(d: DadosMolas) -> ResultadoMolas:
    par = pm.Parametros()
    estaca = ce.DadosEstacaIsolada(nome=d.nome, tipo=d.tipo_estaca, diametro=d.diametro, ponta=d.ponta, topo=d.cota_apoio,
                                   fck=d.fck, camadas=d.camadas, spt=d.spt)
    res = ce.calcular(estaca, par)
    if rec.transferencia(res)[2] <= 0:
        raise ValueError("O NSPT é zero em toda a estaca: sem resistência não há como repartir a carga no solo.")
    camadas = [calc.Camada(float(c.topo), float(c.base), c.solo) for c in d.camadas]
    g = res.geometria
    pos = posicoes(d.n_estacas, d.espacamento)
    # coluna j da flexibilidade: carga unitária na estaca j; as outras com uma carga desprezável, porque o motor só dá o
    # recalque das estacas comprimidas
    flex = np.zeros((len(pos), len(pos)))
    for j in range(len(pos)):
        cargas = [(x, y, 1.0 if i == j else 1e-9) for i, (x, y) in enumerate(pos)]
        flex[:, j] = [ws + wp for ws, wp in rec.recalques_do_bloco(res, camadas, par, cargas)]
    flex = (flex + flex.T) / 2.0
    ecs = calc.modulo_concreto(res.estrutural.fck_concreto, par) * 1000.0
    ei = ecs * _inercia(g)
    leituras = sorted(d.spt)

    def reacao(z: float) -> float:
        cota = d.cota_apoio + z
        n = next((v for zi, v in leituras if zi >= cota - 1e-9), leituras[-1][1])
        return modulo_horizontal(_solo_em(cota, d.camadas), n, z, par) * g.d
    cabeca = rigidez_cabeca(ei, g.comprimento, reacao)
    ea_l = ecs * g.ac / g.comprimento
    r = ResultadoMolas(d, [
        _molas_do_bloco("Estacas no meio elástico (Mindlin) e Winkler", flex, cabeca, pos),
        _molas_do_bloco("Estacas com a ponta presa (E·A/L) e Winkler", np.eye(len(pos)) / ea_l, cabeca, pos)],
        [("Mola vertical de uma estaca isolada, com o solo", 1.0 / flex[0, 0], MOLA),
         ("Mola vertical E·A/L de uma estaca", ea_l, MOLA),
         ("Mola horizontal da cabeça, com o giro impedido", cabeca[0, 0], MOLA),
         ("Mola horizontal da cabeça, com o giro livre", 1.0 / np.linalg.inv(cabeca)[0, 0], MOLA),
         ("Ecs do concreto da estaca", f"{_n(ecs / 1000.0, 0)} MPa", ""),
         ("Carga admissível de uma estaca", res.padm_final, FORCA)])
    if len(pos) > 1:
        r.avisos.append("A mola horizontal não reduz as estacas próximas entre si (efeito de grupo): com espaçamento menor que "
                        "8 diâmetros na direção da força, a real pode ser menor.")
    if len(pos) == 2:
        r.avisos.append("Bloco de duas estacas: o giro em torno do eixo que passa por elas só tem a rigidez à flexão das cabeças.")
    fim, preciso = leituras[-1][0], d.ponta + 5.0 * d.diametro
    if fim < preciso - 1e-6:
        r.avisos.append(f"A sondagem termina a {_n(fim, 2)} m, perto da ponta (o ideal é passar de {_n(preciso, 2)} m): o solo "
                        "abaixo quase não entra e a mola vertical sai mais rígida que a real.")
    r.avisos.append("As molas são independentes: com força e momento juntos no mesmo sentido, o deslocamento real é maior que o "
                    "das molas somadas.")
    r.avisos.append("As molas de giro supõem as estacas sempre comprimidas; se alguma for tracionada, o bloco gira mais.")
    return r


def _n(v: float, casas: int) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, casas)
