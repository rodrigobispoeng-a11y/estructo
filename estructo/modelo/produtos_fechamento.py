"""Produtos de fechamento: telhas, steel deck, placas e painéis (AS.9a, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

Medidas e pesos dos catálogos dos fabricantes, com a fonte em cada produto (D-3580). A telha de aço não traz o peso no catálogo: ele sai da bobina
de 1.200 mm que a forma, espessura × 1,200 × 7.850 kg/m³ ÷ largura útil. A onda serve ao desenho; a largura, a altura e o passo são os do catálogo.
"""
from __future__ import annotations

from dataclasses import dataclass

TELHA, TERMICA, FIBROCIMENTO, DECK, WALL, CIMENTICIA, GLASROC, ISOTERMICO, OUTRO = (
    "Telha de aço", "Telha termoacústica", "Telha de fibrocimento", "Steel deck", "Painel Wall", "Placa cimentícia", "Glasroc X", "Painel isotérmico", "Outro")
NA_COBERTURA = (TELHA, TERMICA, FIBROCIMENTO, OUTRO)
NA_PAREDE = (TELHA, TERMICA, FIBROCIMENTO, ISOTERMICO, WALL, CIMENTICIA, GLASROC, OUTRO)
NA_AREA = (DECK, WALL, CIMENTICIA, GLASROC, TELHA, TERMICA, ISOTERMICO, OUTRO)
LINHAS = (TELHA, TERMICA, FIBROCIMENTO, DECK, WALL, CIMENTICIA, GLASROC, ISOTERMICO, OUTRO)
TELHAS = (TELHA, TERMICA, FIBROCIMENTO)
PELO_CATALOGO = ("Trapezoidal 35/1050", "Trapezoidal 40/1020", "Trapezoidal 100/952")      # de aço, com o vão pela carga do fabricante (D-3761)
EM_PLACAS = (WALL, CIMENTICIA, GLASROC)       # cortadas em módulos, com junta de topo; as outras correm na onda e se sobrepõem
BOBINA, ACO, NUCLEO = 1.200, 7850.0, 38.0     # m; kg/m³; kg/m³ do PIR
PRFV = 1500.0                                 # kg/m³ do poliéster com fibra de vidro da telha translúcida (D-3905)
DE_PRFV = ("0,8 mm", "1,0 mm", "1,2 mm", "1,5 mm", "2,0 mm")
POR_TELHA = 4                                 # parafusos de cada telha em cada apoio, de partida
KN = 9.80665 / 1000                           # kN por kg
ACO_CLARO, BRANCO, CINZA, AMARELO, MADEIRA = (0.80, 0.83, 0.86), (0.93, 0.94, 0.94), (0.70, 0.71, 0.70), (0.93, 0.83, 0.45), (0.78, 0.74, 0.66)
LEITOSA = (0.62, 0.86, 0.93)                  # a telha translúcida, que tem de se distinguir da de aço


@dataclass(frozen=True)
class Variante:
    """Uma espessura do produto."""
    nome: str
    e: float                                  # m, da chapa ou da placa
    peso: float                               # kg/m² de área útil
    apoio: float = 0.0                        # m, a maior distância entre apoios do catálogo; 0 = ele dá tabela por carga
    nucleo: float = 0.0                       # m, do isolante


@dataclass(frozen=True)
class Produto:
    nome: str
    linha: str
    util: float                               # m
    comprimento: float                        # m: o maior que se fornece ou, nas placas, o do módulo
    variantes: tuple[Variante, ...]
    cor: tuple[float, float, float]
    fonte: str
    altura: float = 0.0                       # m, da onda
    passo: float = 0.0
    crista: float = 0.0                       # m, o plano de cima da onda; 0 = senoide
    rampa: float = 0.0                        # m, em planta, cada lado inclinado
    concreto: float = 0.0                     # m, o que se tira da altura total da laje para dar m³ de concreto por m²
    laje_minima: float = 0.0
    isolante: str = "PIR"                     # o do núcleo da termoacústica, no nome das espessuras
    inclinacao: float = 0.05                  # a menor do catálogo; 5 % com recobrimento é a da Eternit
    borda_na_crista: bool = False             # AS.2z6: a telha começa e acaba no meio da onda alta, e não da baixa

    @property
    def em_placas(self) -> bool:
        return self.linha in EM_PLACAS

    def variante(self, nome: str) -> Variante:
        return next(v for v in self.variantes if v.nome == nome)

    def alto(self, v: Variante) -> float:
        """m, do apoio à face de cima."""
        return self.altura + (v.nucleo or v.e)

    def secao(self, v: Variante) -> list[tuple[float, float, float]]:
        """[(x, face de baixo, face de cima)] na largura útil, a partir do apoio."""
        if not self.altura:
            return [(0.0, 0.0, self.alto(v)), (self.util, 0.0, self.alto(v))]
        ondas = max(1, round(self.util / self.passo))
        p, pontos = self.util / ondas, []
        for k in range(ondas):
            x = k * p
            if not self.crista:
                pontos += [(x + p * i / 4, self.altura * y) for i, y in enumerate((0.0, 0.5, 1.0, 0.5))]
                continue
            baixo = (p - self.crista - 2 * self.rampa) / 2
            if self.borda_na_crista:
                c, r = self.crista / 2, self.rampa
                pontos += [*([(0.0, self.altura)] if k == 0 else []), (x + c, self.altura), (x + c + r, 0.0), (x + p - c - r, 0.0), (x + p - c, self.altura)]
                continue
            pontos += [*([(0.0, 0.0)] if k == 0 else []), (x + baixo, 0.0), (x + baixo + self.rampa, self.altura), (x + p - baixo - self.rampa, self.altura), (x + p - baixo, 0.0)]
        pontos.append((self.util, self.altura if self.borda_na_crista else 0.0))
        return [(x, 0.0 if v.nucleo else y, y + (v.nucleo or v.e)) for x, y in pontos]


def _mm(valor: float) -> str:
    return f"{valor:.2f} mm".replace(".", ",")


def _de_aco(util: float, *mm: float) -> tuple[Variante, ...]:
    return tuple(Variante(_mm(e), e / 1000, round(e / 1000 * BOBINA * ACO / util, 2)) for e in mm)


def _termica(util: float, *nucleos: int) -> tuple[Variante, ...]:
    """Duas chapas de 0,43 mm e o isolante, sem o que enche a onda."""
    return tuple(Variante(f"PIR {n} mm", 0.00043, round(2 * 0.00043 * BOBINA * ACO / util + n / 1000 * NUCLEO, 2), nucleo=n / 1000) for n in nucleos)


_TUPER = "Tuper, catálogo Telhas e Perfis 2021"
_NORTE, _METFORM = "norteferroeaco.com.br/produtos/telhas", "Metform, catálogo Steel Deck (AECweb)"
_ETERNIT, _KINGSPAN = "Eternit, catálogo Sistemas Construtivos 02/2022", "Kingspan Isoeste, catálogo 2019"
_ISOTELHA = "Kingspan Isoeste, Manual de Instalação da Isotelha Trapezoidal, v09"
PRODUTOS: dict[str, Produto] = {p.nome: p for p in (
    Produto("Trapezoidal 40/980", TELHA, 0.980, 12.0, _de_aco(0.980, 0.43, 0.50, 0.65, 0.80), ACO_CLARO, _NORTE, 0.040, 0.196, 0.040, 0.040),
    Produto("Trapezoidal 25/1020", TELHA, 1.020, 12.0, _de_aco(1.020, 0.43, 0.50, 0.65), ACO_CLARO, _NORTE, 0.025, 0.170, 0.030, 0.025),
    Produto("Ondulada 17/980", TELHA, 0.980, 12.0, _de_aco(0.980, 0.43, 0.50, 0.65), ACO_CLARO, _NORTE, 0.017, 0.0765),
    # BP.5 (D-3761): a escolha dos produtos segue o banco de seções do escritório; as medidas e os pesos são os dos catálogos dos fabricantes
    Produto("Trapezoidal 35/1050", TELHA, 1.050, 12.0, _de_aco(1.050, 0.43, 0.50, 0.65), ACO_CLARO, _TUPER + ", TPR 35", 0.035, 0.350, 0.030, 0.026,
            inclinacao=0.07),
    Produto("Trapezoidal 40/1020", TELHA, 1.020, 12.0, _de_aco(1.020, 0.43, 0.50, 0.65), ACO_CLARO, "Regional Telhas, RT 40/1020; Ananda, AT 40/1020", 0.040, 0.255, 0.035, 0.039),
    Produto("Trapezoidal 100/952", TELHA, 0.952, 12.0, _de_aco(0.952, 0.50, 0.65, 0.80, 0.95), ACO_CLARO, _TUPER + ", TPR 100; Regional Telhas, RT 100/952", 0.097, 0.476, 0.027, 0.076),
    Produto("Ondulada 17/995", TELHA, 0.995, 12.0, (Variante("0,43 mm", 0.00043, 4.13), Variante("0,50 mm", 0.00050, 4.81), Variante("0,65 mm", 0.00065, 6.25)),
            ACO_CLARO, "Kingspan Isoeste, OND-17 (AECweb)", 0.017, 0.0765),
    Produto("Isotelha trapezoidal 1000", TERMICA, 1.000, 12.0, _termica(1.000, 20, 30, 50), BRANCO, _ISOTELHA, 0.040, 0.500, 0.030, 0.020, borda_na_crista=True),
    Produto("Trapezoidal 40/980 dupla", TERMICA, 0.980, 12.0, _termica(0.980, 30, 50), BRANCO, "Regional Telhas, termoacústica PIR 40/980 (AECweb)", 0.040, 0.196, 0.040, 0.040),
    Produto("Isotelha EPS 1000", TERMICA, 1.000, 12.0, tuple(Variante(f"EPS {n} mm", 0.00043, kg, nucleo=n / 1000) for n, kg in ((30, 9.5), (50, 10.0), (100, 11.0))),
            BRANCO, _KINGSPAN + ", Isotelha EPS", 0.040, 0.250, 0.040, 0.030, isolante="EPS"),
    Produto("Fibrocimento ondulada 177/51", FIBROCIMENTO, 1.050, 3.66, (Variante("6 mm", 0.006, 12.7, 1.69), Variante("8 mm", 0.008, 16.9, 1.99)), CINZA,
            "Brasilit, Guia Técnico 2026", 0.051, 0.177, inclinacao=0.087),
    Produto("Fibrocimento Kalhetão 90", FIBROCIMENTO, 0.900, 9.20, (Variante("8 mm", 0.008, 20.4, 6.50),), CINZA, "Brasilit, boletim técnico Kalhetão 90, 02/2024",
            0.229, 0.900, 0.077, 0.169, inclinacao=0.09),
    Produto("MF-75", DECK, 0.820, 12.0, (Variante("0,80 mm", 0.00080, 9.37), Variante("0,95 mm", 0.00095, 11.12), Variante("1,25 mm", 0.00125, 14.63)),
            ACO_CLARO, _METFORM, 0.075, 0.274, 0.119, 0.018, 0.0375, 0.130),
    Produto("MF-50", DECK, 0.915, 12.0, (Variante("0,80 mm", 0.00080, 8.39), Variante("0,95 mm", 0.00095, 9.97), Variante("1,25 mm", 0.00125, 13.11)),
            ACO_CLARO, _METFORM, 0.050, 0.305, 0.130, 0.0225, 0.025, 0.100),
    Produto("Painel Wall 1,20 × 2,50 m", WALL, 1.200, 2.50, (Variante("23 mm", 0.023, 22.2, 0.80), Variante("40 mm", 0.040, 32.0, 1.25),
                                                              Variante("55 mm", 0.055, 37.5, 1.25)), MADEIRA, "Eternit, ficha técnica do Painel Wall"),
    Produto("Placa cimentícia 1,20 × 2,40 m", CIMENTICIA, 1.200, 2.40, (Variante("6 mm", 0.006, 10.2, 0.30), Variante("8 mm", 0.008, 13.6),
                                                                      Variante("10 mm", 0.010, 17.0, 0.40), Variante("12 mm", 0.012, 20.4)), CINZA, _ETERNIT),
    Produto("Placa cimentícia 1,20 × 3,00 m", CIMENTICIA, 1.200, 3.00, (Variante("6 mm", 0.006, 10.2, 0.30), Variante("8 mm", 0.008, 13.6),
                                                                      Variante("10 mm", 0.010, 17.0, 0.40), Variante("12 mm", 0.012, 20.4)), CINZA, _ETERNIT),
    Produto("Glasroc X 1,20 × 2,40 m", GLASROC, 1.200, 2.40, (Variante("12,5 mm", 0.0125, 10.9, 0.60),), AMARELO, "Placo, manual do sistema Glasroc X"),
    Produto("Isofachada 1100", ISOTERMICO, 1.100, 10.0, (Variante("50 mm", 0.050, 11.6, 3.35), Variante("70 mm", 0.070, 12.4, 3.90),
                                                         Variante("100 mm", 0.100, 13.7, 4.70)), BRANCO, _KINGSPAN),
)}
PRODUTO_LIVRE, ESPESSURA_LIVRE = "Medidas abaixo", "A de baixo"
_PROPRIOS: dict[str, Produto] = {}            # BP.4b: os do escritório e os do projeto aberto; só `aco.biblioteca` muda


def definir_proprios(produtos_proprios) -> None:
    _PROPRIOS.clear()
    _PROPRIOS.update({p.nome: p for p in produtos_proprios})


def produtos() -> dict[str, Produto]:
    """Os de fábrica e os próprios."""
    from estructo.modelo.perfis_metalicos import catalogo
    catalogo()                                # no processo de trabalho, é ele que traz os próprios
    return {**PRODUTOS, **_PROPRIOS}


def translucida(produto: Produto, espessura: str) -> Variante:
    """AS.9d: a telha de PRFV com a mesma onda da de aço, com o peso da folha que a forma, como na bobina."""
    e = float(espessura.split()[0].replace(",", ".")) / 1000
    return Variante(espessura, e, round(e * BOBINA * PRFV / produto.util, 2))


def diametro_do_parafuso(produto: Produto) -> float:
    """m: 10-16 na ondulada e 12-14 nas outras (D-3587)."""
    return 0.0055 if produto.crista else 0.0048


def nas_ondas(quantas: int, parafusos: int = POR_TELHA) -> list[int]:
    """As ondas baixas, de 0 a `quantas` − 1, que levam parafuso: as das pontas e as outras repartidas."""
    n = min(parafusos, quantas)
    return sorted({round(k * (quantas - 1) / max(n - 1, 1)) for k in range(n)})


def da_linha(linha: str) -> tuple[str, ...]:
    return tuple(p.nome for p in produtos().values() if p.linha == linha) or (PRODUTO_LIVRE,)


def espessuras(produto: str) -> tuple[str, ...]:
    p = produtos().get(produto)
    return tuple(v.nome for v in p.variantes) if p is not None else (ESPESSURA_LIVRE,)


def do_painel(v: dict) -> tuple[Produto, Variante]:
    """O produto dos parâmetros da macro; em «Outro», o das medidas digitadas."""
    if v["linha"] != OUTRO:
        p = produtos()[v["produto"]]
        return p, p.variante(v["espessura"])
    var = Variante(f"{v['livre_e'] * 1000:.0f} mm", v["livre_e"], v["livre_peso"] / KN)
    return Produto(f"Painel de {v['livre_util']:.2f} m".replace(".", ","), OUTRO, v["livre_util"], 12.0, (var,), CINZA, "medidas digitadas"), var
