"""PRE.6c: rigidez da ligação viga-pilar pré-moldada no momento negativo (NBR 9062:2017, 5.1.2.6 a 5.1.2.10) e o fator de engaste f do
pórtico (ADR-0022; D-2783 e D-2924). Sem Qt.

Unidades: kN e m na entrada e na saída (ADR-0001); φ em mm, fck e fyk em MPa, áreas em cm².

  Rsec = k·As·Es·d²/Led       k e Led da tipologia (5.1.2.10); φ equivalente ponderado pela área das barras (D-2924)
  αR = 1/[1 + 3·(EI)sec/(Rsec·Lef)]       (EI)sec = 0,5·Eci·I, viga de concreto armado (Anexo A); Lef entre os centros de giro
  αR < 0,15 articulada; até 0,85 semirrígida; de 0,85 em diante rígida
  My,lim = 0,9·As·fyk·d; MSd,rig (engaste perfeito) ≤ My,lim na semirrígida (5.1.2.9) e ≤ 0,85·My,lim na rígida (5.1.2.8)
  f = 1/[1 + 3·(EI)barra/(Rsec·L)]        (EI)barra = Ecs·I, a da barra do pórtico; L de eixo a eixo dos apoios (D-2783)
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields

from estructo.normas import materiais_6118 as m6118

ARTICULADA, SEMIRRIGIDA, RIGIDA = "articulada", "semirrígida", "rígida"
ALFA_ARTICULADA, ALFA_RIGIDA = 0.15, 0.85
REDUCAO_VIGA = 0.5                    # (EI)sec/(Eci·Ic) da viga de concreto armado (NBR 9062:2017, Anexo A)
LIMITE_RIGIDA = 0.85                  # MSd,rig/My,lim (5.1.2.8 c))
DENTRO_MINIMO = 0.5                   # parte da armadura que atravessa o pilar (5.1.2.9 h))
ES = 210000.0                         # MPa


@dataclass(frozen=True)
class Tipologia:
    nome: str
    k: float                          # 0: rígida por definição, com αR = 0,85
    n_bainha: float                   # φ no comprimento de deformação, com bainha
    n_luva: float                     # com luva; igual ao da bainha onde a tipologia só tem um dos dois
    com_la: bool = True


TIPOLOGIAS = {
    1: Tipologia("Bainha corrugada, apoio em almofada ou graute com chumbador", 0.75, 25.0, 25.0),
    2: Tipologia("Bainha corrugada, apoio em chapa soldada", 1.00, 20.0, 20.0),
    3: Tipologia("Luva rosqueada, apoio em almofada ou graute com chumbador", 0.75, 30.0, 30.0),
    4: Tipologia("Luva rosqueada, apoio em chapa soldada", 0.0, 0.0, 0.0),
    5: Tipologia("Luva rosqueada, dispositivo parafusado no pilar", 0.85, 30.0, 30.0),
    6: Tipologia("Consolo metálico embutido, bainha ou luva", 0.75, 25.0, 30.0, com_la=False)}


@dataclass(frozen=True)
class DadosLigacao:
    nome: str = "V1"
    tipologia: int = 1
    luva: bool = False                # só na tipologia 6
    n_dentro: int = 4                 # barras de cima que atravessam o pilar
    phi_dentro: float = 20.0
    n_fora: int = 0                   # as que passam ao lado dele, na capa
    phi_fora: float = 16.0
    b: float = 0.30                   # m
    h: float = 0.60                   # m, com a capa
    d_linha: float = 0.05             # m, da face de cima ao centro das barras
    inercia: float = 0.0              # m⁴; 0 = b·h³/12
    fck: float = 40.0                 # da viga
    vao: float = 8.0                  # m, de eixo a eixo dos apoios
    lef: float = 7.30                 # m, entre os centros de giro
    la: float = 0.15                  # m, da face do pilar ao centro de giro no consolo
    msd_rig: float = 0.0              # kN·m, de cálculo, com engaste perfeito; 0 = pela carga
    qd: float = 0.0                   # kN/m, carga de cálculo que chega depois da solidarização
    fyk: float = 500.0


@dataclass(frozen=True)
class ResultadoLigacao:
    dados: DadosLigacao
    area: float                       # cm²
    phi_eq: float                     # mm
    d: float                          # m
    led: float                        # m; 0 na tipologia 4
    rsec: float                       # kN·m/rad; na tipologia 4, a que corresponde a αR = 0,85
    ei_sec: float                     # kN·m²
    ei_barra: float
    alfa_r: float
    classe: str
    fator: float
    my_lim: float                     # kN·m
    momento: float                    # kN·m, MSd,rig em uso
    parte_dentro: float               # fração da armadura que atravessa o pilar
    avisos: tuple[str, ...]

    @property
    def limite_momento(self) -> float:
        return self.my_lim * (LIMITE_RIGIDA if self.classe == RIGIDA else 1.0)

    @property
    def verificada(self) -> bool:
        """Há momento para comparar; a articulada não transmite nenhum."""
        return self.momento > 0.0 or self.classe == ARTICULADA

    @property
    def armadura_ok(self) -> bool:
        return self.parte_dentro >= DENTRO_MINIMO - 1e-9

    @property
    def momento_ok(self) -> bool:
        return self.momento <= self.limite_momento + 1e-9

    @property
    def ok(self) -> bool:
        return self.classe == ARTICULADA or (self.verificada and self.momento_ok and self.armadura_ok)


def area_da_barra(phi: float) -> float:
    return math.pi * phi ** 2 / 400.0                                           # cm²


def classificar(alfa_r: float) -> str:
    if alfa_r < ALFA_ARTICULADA:
        return ARTICULADA
    return SEMIRRIGIDA if alfa_r < ALFA_RIGIDA - 1e-9 else RIGIDA


def _razao(fck: float, lef_sobre_vao: float) -> float:
    """[(E·I)barra/(EI)sec]·(Lef/L), com a mesma inércia nas duas (D-2783)."""
    return m6118.alfa_i(fck) / REDUCAO_VIGA * lef_sobre_vao


def fator_do_alfa(alfa_r: float, fck: float, lef_sobre_vao: float) -> float:
    return 0.0 if alfa_r <= 0.0 else 1.0 / (1.0 + (1.0 / alfa_r - 1.0) * _razao(fck, lef_sobre_vao))


def alfa_do_fator(fator: float, fck: float, lef_sobre_vao: float) -> float:
    return 0.0 if fator <= 0.0 else 1.0 / (1.0 + (1.0 / fator - 1.0) / _razao(fck, lef_sobre_vao))


def _validar(d: DadosLigacao) -> None:
    if d.tipologia not in TIPOLOGIAS:
        raise ValueError(f"tipologia de ligação desconhecida: {d.tipologia}")
    if min(d.n_dentro, d.phi_dentro) <= 0:
        raise ValueError("sem barras de cima atravessando o pilar não há engaste: a ligação é articulada")
    if d.n_fora < 0 or (d.n_fora and d.phi_fora <= 0):
        raise ValueError("informe a quantidade e a bitola das barras ao lado do pilar")
    if min(d.fck, d.fyk) <= 0:
        raise ValueError("informe o fck da viga e o fyk das barras")
    if min(d.b, d.h) <= 0 or not 0 < d.d_linha < d.h or d.inercia < 0:
        raise ValueError("informe a seção da viga; a altura útil é maior que zero e menor que a altura")
    if min(d.vao, d.lef) <= 0:
        raise ValueError("informe o vão entre eixos e o vão entre os centros de giro")
    if d.la < 0 or min(d.msd_rig, d.qd) < 0:
        raise ValueError("a distância La, o momento e a carga entram sem sinal")


def calcular(d: DadosLigacao) -> ResultadoLigacao:
    _validar(d)
    tipo = TIPOLOGIAS[d.tipologia]
    dentro, fora = d.n_dentro * area_da_barra(d.phi_dentro), d.n_fora * area_da_barra(d.phi_fora)
    area = dentro + fora
    phi = (dentro * d.phi_dentro + fora * d.phi_fora) / area
    util = d.h - d.d_linha
    inercia = d.inercia or d.b * d.h ** 3 / 12.0
    eci = m6118.modulo_tangente_inicial(d.fck) * 1000.0                          # kN/m²
    ei_sec, ei_barra = REDUCAO_VIGA * eci * inercia, m6118.alfa_i(d.fck) * eci * inercia
    if tipo.k > 0:
        led = (tipo.n_luva if d.luva else tipo.n_bainha) * phi / 1000.0 + (d.la if tipo.com_la else 0.0)
        rsec = tipo.k * area * 1e-4 * ES * 1000.0 * util ** 2 / led
        alfa = 1.0 / (1.0 + 3.0 * ei_sec / (rsec * d.lef))
    else:
        led, alfa = 0.0, ALFA_RIGIDA
        rsec = 3.0 * ei_sec / d.lef * alfa / (1.0 - alfa)
    classe = classificar(alfa)
    fator = 0.0 if classe == ARTICULADA else fator_do_alfa(alfa, d.fck, d.lef / d.vao)
    my_lim = 0.9 * area * 1e-4 * d.fyk * 1000.0 * util
    momento = d.msd_rig or d.qd * d.lef ** 2 / 12.0
    return ResultadoLigacao(d, area, phi, util, led, rsec, ei_sec, ei_barra, alfa, classe, fator, my_lim, momento,
                            dentro / area, tuple(_avisos(d, dentro / area, classe, momento)))


def _avisos(d: DadosLigacao, parte_dentro: float, classe: str, momento: float) -> list[str]:
    saida = []
    if classe == ARTICULADA:
        saida.append("αR abaixo de 0,15: a ligação é articulada e o fator f vale 0 (NBR 9062, 5.1.2.7).")
    elif momento <= 0:
        saida.append("Ligação não verificada: informe o momento de engaste perfeito, ou a carga que chega depois da solidarização.")
    elif not d.msd_rig:
        saida.append("Momento de engaste pela carga distribuída, qd·Lef²/12: não conta o vento nem as cargas concentradas.")
    if parte_dentro < DENTRO_MINIMO - 1e-9:
        saida.append("Menos de 50 % da armadura de cima atravessa o pilar (NBR 9062, 5.1.2.9 h).")
    if d.tipologia == 4:
        saida.append("Tipologia rígida por definição, com αR = 0,85, se a chapa soldada e a junta atenderem ao 5.1.2.8 da NBR 9062.")
    return saida


def para_dicionario(d: DadosLigacao) -> dict:
    """Os dados como ficam guardados na ponta da viga (`Viga.articulacoes`)."""
    return asdict(d)


def de_dicionario(dados: dict) -> DadosLigacao:
    nomes = {f.name for f in fields(DadosLigacao)}
    return DadosLigacao(**{k: v for k, v in dados.items() if k in nomes})
