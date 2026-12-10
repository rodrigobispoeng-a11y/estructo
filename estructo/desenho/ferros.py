"""Chamada de barra, tabela de ferros e resumo de aço em texto puro, sem desenho (ROADMAP F.3). Sem Qt.

Formato: `docs/desenho/PADRAO-DESENHO-ARMACAO.md` 4.2 (chamada), 7.1 (tabela de ferros) e 7.2 (resumo de aço).
Massa linear nominal: NBR 7480:2022, massa por metro da barra = massa específica do aço (7850 kg/m³) × área nominal
π·ø²/4. Perdas no peso: campo explícito, zero por padrão (DUVIDAS D-06, aberta).
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

MASSA_ESPECIFICA_ACO = 7850.0     # kg/m³, NBR 7480:2022 (massa nominal das barras e fios)
ACOS = ("50A", "60A")             # CA-50 e CA-60, como o TQS escreve na tabela (7.1)
# Diâmetros nominais da NBR 7480:2022 (mm): barras CA-50 e fios CA-60.
BITOLAS = {
    "50A": (6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0),
    "60A": (2.4, 3.4, 3.8, 4.2, 4.6, 5.0, 5.5, 6.0, 6.4, 7.0, 8.0, 9.5, 10.0),
}
FACES = ("", "inf", "sup")


# a bitola num texto de ferro («ø 16», «2 N1 ø 16», «%%c12.5»): pedido do Eng. Rodrigo (24/11/2026), a edição da
# bitola pelo texto só escolhe entre as bitolas reais, nunca um valor digitado
_RE_BITOLA = __import__("re").compile(r"(ø|Ø|φ|%%[cC])(\s*)(\d+(?:[.,]\d+)?)")


def bitola_do_texto(texto: str) -> float | None:
    """A bitola (mm) escrita no texto depois do símbolo ø; None se não há."""
    m = _RE_BITOLA.search(texto or "")
    return float(m.group(3).replace(",", ".")) if m else None


def texto_com_bitola(texto: str, bitola: float) -> str:
    """O texto com a bitola trocada (o símbolo e o espaço ficam como estavam)."""
    return _RE_BITOLA.sub(lambda m: f"{m.group(1)}{m.group(2)}{float(bitola):g}", texto, count=1)


def aco_da_bitola(bitola: float, aco_atual: str = "50A") -> str:
    """O aço da bitola escolhida: o atual se ela é dele; senão o que a tem (ø 5 é fio CA-60, NBR 7480)."""
    if any(abs(b - bitola) < 1e-6 for b in BITOLAS.get(aco_atual, ())):
        return aco_atual
    return next((a for a in ACOS if any(abs(b - bitola) < 1e-6 for b in BITOLAS[a])), aco_atual)


def bitolas_disponiveis(projeto=None, norma: str = "NBR 6118:2023") -> tuple[float, ...]:
    """As bitolas do escritório (critério `bitolas_disponiveis`, NBR 7480, Central › Armações; P.8a). Sem projeto, o
    padrão do catálogo. Revisão de otimização, item 6: ponto único para todos os elementos."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", None) or ()
    return tuple(float(b) for b in cr.valor_efetivo("bitolas_disponiveis", crit, norma).valor)


def filtrar(faixa, disponiveis=None) -> tuple[float, ...]:
    """A faixa do elemento (as bitolas que ele aceita, na ordem dele) restrita às bitolas disponíveis do escritório.
    `disponiveis` None deixa a faixa como está. Faixa vazia depois do filtro: ValueError (o elemento avisa)."""
    if disponiveis is None:
        return tuple(faixa)
    disp = {round(float(b), 3) for b in disponiveis}
    saida = tuple(b for b in faixa if round(float(b), 3) in disp)
    if not saida:
        raise ValueError("nenhuma bitola da faixa do elemento está entre as bitolas disponíveis do escritório "
                         f"({', '.join(texto_bitola(b) for b in faixa)})")
    return saida


def massa_linear(bitola_mm: float) -> float:
    """kg/m da barra de bitola nominal `bitola_mm` (NBR 7480: ρ × π·ø²/4)."""
    if not (isinstance(bitola_mm, (int, float)) and not isinstance(bitola_mm, bool) and math.isfinite(bitola_mm)
            and bitola_mm > 0):
        raise ValueError("bitola inválida")
    d = bitola_mm / 1000.0
    return MASSA_ESPECIFICA_ACO * math.pi * d * d / 4.0


def texto_bitola(bitola_mm: float) -> str:
    """Bitola em mm com ponto decimal e sem zeros à direita: 10 → "10", 6.3 → "6.3", 12.5 → "12.5" (4.2)."""
    return f"{bitola_mm:.1f}".rstrip("0").rstrip(".")


class ErroPosicao(ValueError):
    """Posição inválida, com o elemento a que pertence (D5 da revisão de 10/12/2026): quem monta as folhas tira o
    detalhe pelo `elemento` e não pelo começo da mensagem. A mensagem continua «V1 N3: ...»."""

    def __init__(self, elemento: str, mensagem: str):
        super().__init__(mensagem)
        self.elemento = elemento


@dataclass(frozen=True)
class Posicao:
    elemento: str                 # "V1", "P5", "L3"
    marca: int                    # N<marca>
    aco: str                      # "50A" ou "60A"
    bitola_mm: float
    quantidade: int               # barras por grupo
    comprimento_cm: int           # comprimento total da barra, cm inteiros (4.2)
    grupos: int = 1               # quantidade como produto: 3x2 = 3 grupos de 2 barras
    espacamento_cm: int | None = None
    face: str = ""                # "", "inf" ou "sup"

    def __post_init__(self) -> None:
        if self.aco not in ACOS:
            raise ErroPosicao(self.elemento, f"{self.elemento} N{self.marca}: aço deve ser 50A ou 60A")
        if self.face not in FACES:
            raise ErroPosicao(self.elemento, f"{self.elemento} N{self.marca}: face deve ser inf, sup ou vazia")
        for nome in ("marca", "quantidade", "comprimento_cm", "grupos"):
            v = getattr(self, nome)
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise ErroPosicao(self.elemento, f"{self.elemento} N{self.marca}: {nome} deve ser inteiro positivo")
        if self.espacamento_cm is not None and (not isinstance(self.espacamento_cm, int)
                                                or isinstance(self.espacamento_cm, bool) or self.espacamento_cm < 1):
            raise ErroPosicao(self.elemento,
                              f"{self.elemento} N{self.marca}: espaçamento deve ser inteiro positivo em cm")
        massa_linear(self.bitola_mm)
        nominal = next((b for b in BITOLAS[self.aco] if abs(b - self.bitola_mm) < 1e-6), None)
        if nominal is None:
            raise ErroPosicao(self.elemento, f"{self.elemento} N{self.marca}: ø {self.bitola_mm} não é bitola nominal "
                                             f"do {self.aco} (NBR 7480)")
        object.__setattr__(self, "bitola_mm", nominal)   # 6.30000001 vira 6.3: uma linha só no resumo

    @property
    def total_barras(self) -> int:
        return self.grupos * self.quantidade

    @property
    def comprimento_total_cm(self) -> int:
        return self.total_barras * self.comprimento_cm


def campos_chamada(p: Posicao) -> list[str]:
    """Campos da chamada, na ordem fixa de 4.2; a exportação "compatível TQS" põe cada um num TEXT."""
    campos = [f"{p.grupos}x{p.quantidade}" if p.grupos > 1 else str(p.quantidade), f"N{p.marca}",
              f"ø {texto_bitola(p.bitola_mm)}"]
    if p.espacamento_cm is not None:
        campos.append(f"C/{p.espacamento_cm}")
    campos.append(f"C={p.comprimento_cm}")
    if p.face:
        campos.append(f"({p.face})")
    return campos


def chamada(p: Posicao) -> str:
    """Chamada em uma linha, campos separados por dois espaços: `19  N1  ø 6.3  C/20  C=220`."""
    return "  ".join(campos_chamada(p))


@dataclass(frozen=True)
class LinhaTabela:
    elemento: str
    aco: str
    pos: int
    bitola: str
    quantidade: int
    comprimento_unit_cm: int
    comprimento_total_cm: int


def _sem_marca_repetida(posicoes: list[Posicao]) -> None:
    vistas = set()
    for p in posicoes:
        if (p.elemento, p.marca) in vistas:
            raise ErroPosicao(p.elemento, f"{p.elemento} N{p.marca}: marca repetida no elemento")
        vistas.add((p.elemento, p.marca))


def tabela_ferros(posicoes: list[Posicao]) -> list[LinhaTabela]:
    """Tabela de ferros (7.1): AÇO | POS | BIT | QUANT | COMPR UNIT | COMPR TOTAL, por elemento e por marca."""
    _sem_marca_repetida(posicoes)
    return [LinhaTabela(p.elemento, p.aco, p.marca, texto_bitola(p.bitola_mm), p.total_barras, p.comprimento_cm,
                        p.comprimento_total_cm)
            for p in sorted(posicoes, key=lambda p: (_chave_elemento(p.elemento), p.marca))]


def _chave_elemento(nome: str):
    """V2 antes de V10: prefixo em texto e número em inteiro."""
    prefixo = nome.rstrip("0123456789")
    numero = nome[len(prefixo):]
    return (prefixo, int(numero) if numero else -1, nome)


@dataclass(frozen=True)
class LinhaResumo:
    aco: str
    bitola: str
    comprimento_m: float          # soma exata; a tela arredonda
    peso_kgf: float               # comprimento × massa linear × (1 + perdas)


@dataclass(frozen=True)
class Resumo:
    linhas: tuple[LinhaResumo, ...]
    total_por_aco: dict[str, float]
    perdas: float


# Perdas no peso do resumo: 7,5 % por padrão, decisão do Eng. Rodrigo em 08/11/2026 (DUVIDAS D-06);
# é o mesmo padrão da instalação do TQS (DESARM.DAT).
PERDAS_PADRAO = 0.075


def resumo_aco(posicoes: list[Posicao], perdas: float = PERDAS_PADRAO) -> Resumo:
    """Resumo de aço (7.2) por aço e bitola. `perdas` é fração (0,10 = 10 %), 7,5 % por padrão (D-06)."""
    if not (isinstance(perdas, (int, float)) and math.isfinite(perdas) and 0.0 <= perdas < 1.0):
        raise ValueError("perdas deve ser fração entre 0 e 1")
    _sem_marca_repetida(posicoes)
    comprimentos: dict[tuple[str, float], float] = defaultdict(float)
    for p in posicoes:
        comprimentos[(p.aco, p.bitola_mm)] += p.comprimento_total_cm / 100.0
    linhas = tuple(LinhaResumo(aco, texto_bitola(b), c, c * massa_linear(b) * (1.0 + perdas))
                   for (aco, b), c in sorted(comprimentos.items()))
    totais: dict[str, float] = {}
    for l in linhas:
        totais[l.aco] = totais.get(l.aco, 0.0) + l.peso_kgf
    return Resumo(linhas, totais, float(perdas))


def texto_resumo(r: Resumo) -> list[str]:
    """Linhas de texto do resumo, comprimento em m e peso em kgf inteiros, fechando com o total de cada aço.

    Regra de arredondamento (hipótese até conferir com uma tabela real do TQS, junto da D-06): o total de cada aço é a
    soma exata arredondada uma vez, e não a soma das linhas já arredondadas; por isso pode diferir dela em 1 kgf.
    `round` arredonda o meio para o par (NBR 5891)."""
    saida = ["AÇO  BIT (mm)  COMPR (m)  PESO (kgf)"]
    saida += [f"{l.aco}  {l.bitola}  {round(l.comprimento_m)}  {round(l.peso_kgf)}" for l in r.linhas]
    saida += [f"Peso Total {aco} = {round(peso)} kgf" for aco, peso in sorted(r.total_por_aco.items())]
    saida.append(f"Pesos com perdas de {r.perdas * 100:.1f} %".replace(".", ","))   # sempre à vista (D-06)
    return saida
