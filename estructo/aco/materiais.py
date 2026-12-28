"""Aços estruturais e constantes da NBR 8800:2024 (4.6.2.9 e Anexo A) e chapas para dobrados da NBR 14762:2010 (Tabela 1).
Tensões em MPa, peso específico em kN/m³."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

E, G, NI = 200_000.0, 77_000.0, 0.3
PESO_ESPECIFICO, MASSA_ESPECIFICA = 77.0, 7850.0        # kN/m³, kg/m³
GAMA_A1, GAMA_A2 = 1.10, 1.35                           # combinações normais, escoamento e ruptura


@dataclass(frozen=True)
class Aco:
    nome: str
    fy: float
    fu: float


@dataclass(frozen=True)
class AcoAliviado(Aco):
    """O do tubo laminado a quente, ou tratado para alívio de tensões: flamba menos (NBR 16239:2013, 5.2). Só o critério da obra o cria (D-4420)."""


def aliviado(a: Aco) -> Aco:
    return AcoAliviado(a.nome, a.fy, a.fu)


def sem_alivio(a: Aco) -> Aco:
    """O aço da barra dobrada a frio depois de pronta."""
    return Aco(a.nome, a.fy, a.fu)


# fu é o menor valor da faixa. Os limites de espessura de cada produto ficam por conta de quem escolhe o aço.
ACOS = tuple(Aco(*a) for a in (
    ("ASTM A572 Gr. 50", 345, 450), ("ASTM A992", 345, 450), ("ASTM A36", 250, 400), ("ASTM A572 Gr. 42", 290, 415),
    ("ASTM A572 Gr. 55", 380, 485), ("ASTM A572 Gr. 60", 415, 520), ("ASTM A572 Gr. 65", 450, 550), ("ASTM A588", 345, 485),
    ("ASTM A913 Gr. 50", 345, 450), ("ASTM A913 Gr. 60", 415, 520), ("ASTM A913 Gr. 65", 450, 550),
    ("ASTM A500 Gr. A", 230, 310), ("ASTM A500 Gr. B", 290, 400),
    ("NBR 7007 MR 250", 250, 400), ("NBR 7007 AR 350", 350, 450), ("NBR 7007 AR 350 COR", 350, 485), ("NBR 7007 AR 415", 415, 520),
    ("NBR 6648 CG-26", 255, 410), ("NBR 6648 CG-28", 275, 440),
    ("NBR 6649/6650 CF-26", 260, 400), ("NBR 6649/6650 CF-28", 280, 440), ("NBR 6650 CF-30", 300, 490),
    ("NBR 5008 CGR 400", 250, 380), ("NBR 5008 CGR 500", 370, 490),
    ("NBR 8261 B circular", 290, 400), ("NBR 8261 C circular", 317, 427),
    ("NBR 8261 B quadrado e retangular", 317, 400), ("NBR 8261 C quadrado e retangular", 345, 427),
    # os que a NBR 14762 acrescenta
    ("NBR 5920/5921 CFR 400", 250, 380), ("NBR 5920/5921 CFR 500 a frio", 310, 450),
    ("NBR 5004 F-32/Q-32", 310, 410), ("NBR 5004 F-35/Q-35", 340, 450), ("NBR 5004 Q-40", 380, 480), ("NBR 5004 Q-42", 410, 520),
    ("NBR 5004 Q-45", 450, 550), ("NBR 7008 ZAR 250", 250, 360), ("NBR 7008 ZAR 280", 280, 380), ("NBR 7008 ZAR 320", 320, 390),
    ("NBR 7008 ZAR 345", 345, 430), ("NBR 7008 ZAR 400", 400, 450)))
_POR_NOME = {a.nome: a for a in ACOS}
# MET.39c: a classe dos arames do cabo; fora das listas dos outros perfis. Quem a usa é a carga de ruptura do cabo, e não fy e fu
DOS_CABOS = {f"NBR ISO 2408 6×19 AACI {r}": Aco(f"NBR ISO 2408 6×19 AACI {r}", r, r) for r in (1770, 1960)}
_PROPRIOS: dict[str, Aco] = {}                              # BP.1: os do escritório e os do projeto; só `aco.biblioteca` muda


def definir_proprios(proprios) -> None:
    _PROPRIOS.clear()
    _PROPRIOS.update({a.nome: a for a in proprios if a.nome not in _POR_NOME})


def acos() -> tuple[Aco, ...]:
    """Os das normas e os próprios."""
    return (*ACOS, *_PROPRIOS.values())


class NomesDosAcos(Sequence):
    """Os nomes, sempre os de agora: as opções de um critério ou de um parâmetro são montadas ao importar o módulo.
    `de_fabrica`: os nomes das normas que cabem ali; vazio, todos."""

    def __init__(self, de_fabrica: tuple[str, ...] = ()) -> None:
        self.de_fabrica = tuple(de_fabrica) or tuple(_POR_NOME)

    def _nomes(self) -> tuple[str, ...]:
        return (*self.de_fabrica, *_PROPRIOS)

    def __len__(self) -> int:
        return len(self._nomes())

    def __getitem__(self, k):
        return self._nomes()[k]


PARAFUSOS, ELETRODOS, CHUMBADORES = "parafusos", "eletrodos", "chumbadores"
_MEIOS_PROPRIOS: dict[str, tuple[str, ...]] = {}            # BP.4: os nomes por grupo; só `aco.meios_proprios` muda


def definir_nomes_dos_meios(nomes: dict[str, tuple[str, ...]]) -> None:
    _MEIOS_PROPRIOS.clear()
    _MEIOS_PROPRIOS.update(nomes)


class NomesDosMeios(Sequence):
    """Como `NomesDosAcos`, para os parafusos, os eletrodos ou os chumbadores: os de fábrica que cabem ali e os próprios de agora."""

    def __init__(self, grupo: str, de_fabrica: tuple[str, ...]) -> None:
        self.grupo, self.de_fabrica = grupo, tuple(de_fabrica)

    def _nomes(self) -> tuple[str, ...]:
        return (*self.de_fabrica, *_MEIOS_PROPRIOS.get(self.grupo, ()))

    def __len__(self) -> int:
        return len(self._nomes())

    def __getitem__(self, k):
        return self._nomes()[k]


def aco(nome: str) -> Aco:
    a = _POR_NOME.get(nome) or DOS_CABOS.get(nome) or _PROPRIOS.get(nome)
    if a is None:
        from estructo.modelo import perfis_metalicos
        perfis_metalicos.catalogo()                         # no processo de trabalho, é ele que traz os próprios
        a = _PROPRIOS.get(nome)
    if a is None:
        raise ValueError(f"aço fora da lista: {nome or 'vazio'}")
    return a


# Parafusos das terças de perfil dobrado (`parafusos_transpasse`). NBR 14762, Tabela 16: diâmetros (m) e fub (MPa); o A307 abaixo de 1/2" tem outra resistência
CLASSES = {"ASTM A307": (0.0063, 0.102, 415.0), "ASTM A325": (0.0126, 0.0255, 825.0), "ISO 4.6": (0.006, 0.036, 400.0),
           "ISO 8.8": (0.006, 0.036, 800.0), "ISO 10.9": (0.006, 0.036, 1000.0)}
DIAMETROS = (("M10", 0.010), ("M12", 0.012), ('1/2"', 0.0127), ("M16", 0.016), ('5/8"', 0.0159))
