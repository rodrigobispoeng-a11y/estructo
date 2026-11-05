"""Vento por pavimento do edifício (C.12.1). Sem Qt.

Aplica as fórmulas de `estructo.normas.vento_6123` (NBR 6123:1988; edição 2023 a conferir,
DUVIDAS D-10) às instâncias de pavimento do edifício.

- z (m) = cota absoluta N.O da instância − cota do terreno (`cota_terreno_vento`, DUVIDAS D-09).
- Por instância: S2(z) (5.3.3), Vk = V0·S1·S2·S3 e q = 0,613·Vk² (4.2), q em kPa.
- Forças de arrasto por nível e por direção (HIPÓTESE CONSERVADORA, DUVIDAS D-11): os níveis
  são as cotas distintas das instâncias (a Fundação de altura zero e o pavimento na mesma cota
  formam um só nível). A faixa de influência de um nível vai do meio da distância ao nível de
  baixo até o meio da distância ao de cima (o mais baixo começa nele mesmo; o mais alto termina
  nele mesmo), recortada no terreno (z ≥ 0). Ae = largura da direção × altura da faixa. O q da
  faixa é o do topo da faixa (o maior da faixa, pois S2 cresce com z). Fa = Ca·q·Ae (kN).
  Platibanda, ático e reservatório acima do último nível não entram (D-11).

Só cálculo validado contra os oráculos manuais de `tests/test_vento_6123.py`; não é paridade
com o TQS.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo import Edificio, Vento, cota_terreno_vento
from estructo.normas.vento_6123 import (
    CASO_S1_USUARIO, ITEM_S1, VentoInvalido, fator_s1, fator_s2, fator_s3, forca_arrasto, origem, pressao_dinamica,
    velocidade_caracteristica,
)

TOLERANCIA_NIVEL = 1e-6   # m: cotas mais próximas que isso são o mesmo nível


@dataclass(frozen=True)
class VentoPavimento:
    """Resultado por instância de pavimento. Abaixo do terreno (z < 0): s2, vk e q são None."""
    pavimento_id: str
    nome: str
    indice: int
    cota: float               # m, absoluta N.O
    z: float                  # m, acima do terreno
    s2: float | None
    vk: float | None          # m/s
    q: float | None           # kPa


@dataclass(frozen=True)
class FatoresVento:
    s1: float
    origem_s1: str
    s3: float
    origem_s3: str
    cota_terreno: float       # m, absoluta
    origem_terreno: str


@dataclass(frozen=True)
class ForcaNivel:
    """Força de arrasto de um nível numa direção (HIPÓTESE CONSERVADORA da faixa, D-11)."""
    nomes: tuple[str, ...]    # instâncias nesse nível, de baixo para cima
    cota: float               # m, absoluta
    z: float                  # m, acima do terreno
    z_inferior: float         # m, base da faixa de influência (acima do terreno)
    z_superior: float         # m, topo da faixa
    altura_faixa: float       # m
    area: float               # m², Ae = largura × altura_faixa
    q: float                  # kPa, no topo da faixa
    forca: float              # kN, Fa = Ca·q·Ae


@dataclass(frozen=True)
class ForcasDirecao:
    direcao_id: str
    nome: str
    angulo: float             # rad
    ca: float
    largura: float            # m
    niveis: tuple[ForcaNivel, ...]   # de baixo para cima

    @property
    def total(self) -> float:
        """Soma das forças (kN)."""
        return sum(n.forca for n in self.niveis)


def _vento_de(edificio: Edificio) -> Vento:
    if edificio.vento is None:
        raise VentoInvalido(f"{edificio.nome or 'Edifício'}: vento não informado.")
    return edificio.vento


def fatores(edificio: Edificio) -> FatoresVento:
    """S1, S3 e cota do terreno do edifício, com as origens."""
    v = _vento_de(edificio)
    s1 = fator_s1(v.caso_s1, v.s1)
    if v.caso_s1 != CASO_S1_USUARIO:
        origem_s1 = origem(ITEM_S1[v.caso_s1])
    else:
        origem_s1 = f"usuário: {v.origens.get('s1', '').strip() or 'origem não informada'}"
    s3 = fator_s3(v.grupo_s3)
    terreno, origem_terreno = cota_terreno_vento(edificio)
    if terreno is None:
        raise VentoInvalido(f"{edificio.nome or 'Edifício'}: sem cota de terreno ({origem_terreno}).")
    return FatoresVento(s1, origem_s1, s3, origem("5.4, tabela 3"), terreno, origem_terreno)


def _q_em(z: float, v: Vento, f: FatoresVento) -> tuple[float, float, float]:
    s2 = fator_s2(z, v.categoria, v.classe)
    vk = velocidade_caracteristica(v.v0, f.s1, s2, f.s3)
    return s2, vk, pressao_dinamica(vk)


def vento_por_pavimento(edificio: Edificio) -> list[VentoPavimento]:
    """S2, Vk e q por instância de pavimento, de baixo para cima (4.2, 5.3.3).
    Levanta `VentoInvalido` se o vento não estiver informado ou tiver dado inválido."""
    v = _vento_de(edificio)
    f = fatores(edificio)
    resultado = []
    for inst in edificio.instancias():
        z = round(inst.cota - f.cota_terreno, 9)
        if z < 0:
            resultado.append(VentoPavimento(inst.pavimento_id, inst.nome, inst.indice, inst.cota, z, None, None, None))
            continue
        s2, vk, q = _q_em(z, v, f)
        resultado.append(VentoPavimento(inst.pavimento_id, inst.nome, inst.indice, inst.cota, z, s2, vk, q))
    return resultado


def _niveis(edificio: Edificio) -> list[tuple[float, tuple[str, ...]]]:
    niveis: list[tuple[float, list[str]]] = []
    for inst in edificio.instancias():
        if niveis and abs(inst.cota - niveis[-1][0]) < TOLERANCIA_NIVEL:
            niveis[-1][1].append(inst.nome)
        else:
            niveis.append((inst.cota, [inst.nome]))
    return [(c, tuple(n)) for c, n in niveis]


def forcas_arrasto(edificio: Edificio) -> list[ForcasDirecao]:
    """Forças de arrasto por nível, uma lista por direção de incidência (HIPÓTESE D-11).
    Níveis sem faixa acima do terreno (altura de faixa zero) ficam com força zero."""
    v = _vento_de(edificio)
    f = fatores(edificio)
    niveis = _niveis(edificio)
    zs = [round(c - f.cota_terreno, 9) for c, _ in niveis]
    faixas = []
    for k, (cota, nomes) in enumerate(niveis):
        baixo = zs[k] if k == 0 else (zs[k - 1] + zs[k]) / 2
        cima = zs[k] if k == len(zs) - 1 else (zs[k] + zs[k + 1]) / 2
        baixo, cima = max(baixo, 0.0), max(cima, 0.0)
        altura = cima - baixo
        q = _q_em(cima, v, f)[2] if altura > 0 else 0.0
        faixas.append((cota, nomes, zs[k], baixo, cima, altura, q))
    resultado = []
    for d in v.direcoes:
        itens = []
        for cota, nomes, z, baixo, cima, altura, q in faixas:
            area = d.largura * altura
            itens.append(ForcaNivel(nomes, cota, z, baixo, cima, altura, area, q, forca_arrasto(d.ca, q, area)))
        resultado.append(ForcasDirecao(d.id, d.nome, d.angulo, d.ca, d.largura, tuple(itens)))
    return resultado
