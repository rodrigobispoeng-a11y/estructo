"""Tipos de cobertura do plano de cobertura (D.2L, MOD-15). Só dados, sem Qt e sem distribuição.

O plano de cobertura representa uma cobertura metálica, de madeira ou de alumínio sobre a estrutura
de concreto. A distribuição da carga nas vigas ou pilares de apoio por área de influência fica para
o G05 (ROADMAP G.4), com teste de oráculo manual. Aqui não há peso de telha nem de estrutura: a
carga por área vem da biblioteca de cargas do projeto (`carga_biblioteca`) ou é informada.
"""
from __future__ import annotations

from dataclasses import dataclass

ESTRUTURAS_COBERTURA = ("Metálica", "Madeira", "Alumínio")
AGUAS_COBERTURA = (1, 2, 4)
TELHAS = ("Cerâmica", "Concreto", "Fibrocimento", "Metálica", "Metálica termoacústica", "Policarbonato",
          "Vidro", "Outra")
APOIOS_COBERTURA = ("Vigas", "Pilares", "Vigas e pilares")


@dataclass
class TipoCobertura:
    nome: str
    estrutura: str = "Metálica"
    aguas: int = 2
    telha: str = "Cerâmica"
    inclinacao: float = 30.0          # %, só geometria
    apoio: str = "Vigas"
    carga_biblioteca: str = ""        # "tabela › categoria › descrição" na biblioteca de cargas do projeto
    carga_informada: float | None = None   # kN/m², quando não vem da biblioteca

    def validar(self) -> list[str]:
        erros = []
        if not self.nome.strip():
            erros.append("Tipo de cobertura sem nome.")
        if self.estrutura not in ESTRUTURAS_COBERTURA:
            erros.append(f"{self.nome}: estrutura '{self.estrutura}' desconhecida.")
        if self.aguas not in AGUAS_COBERTURA:
            erros.append(f"{self.nome}: número de águas deve ser 1, 2 ou 4.")
        if self.telha not in TELHAS:
            erros.append(f"{self.nome}: telha '{self.telha}' desconhecida.")
        if self.apoio not in APOIOS_COBERTURA:
            erros.append(f"{self.nome}: apoio '{self.apoio}' desconhecido.")
        if not 0.0 < self.inclinacao < 1000.0:
            erros.append(f"{self.nome}: inclinação deve estar entre 0 e 1000 % (exclusive).")
        if self.carga_informada is not None and self.carga_informada < 0.0:
            erros.append(f"{self.nome}: carga informada não pode ser negativa.")
        if self.carga_informada is not None and self.carga_biblioteca:
            erros.append(f"{self.nome}: escolha a carga da biblioteca ou a informada, não as duas.")
        return erros


# --- carga de cobertura lançada em planta (22/11/2026, D-464) ---------------------------------------------------------
# Composições de telhado da NBR 6120:2019, Tabela 6: peso por m² na superfície HORIZONTAL, já com a estrutura de
# suporte (tesouras, terças, caibros e ripas). Citadas pelo número; a descrição é nossa.
FONTE_TELHADOS = "NBR 6120:2019, Tabela 6 (telhados, peso na projeção horizontal)"


@dataclass(frozen=True)
class Telhado:
    codigo: str
    descricao: str
    peso: float                       # kN/m² na projeção horizontal


TELHADOS = (
    Telhado("CER", "Telha cerâmica em geral, estrutura de madeira, inclinação ≤ 40 %", 0.7),
    Telhado("CERGC", "Telha cerâmica germânica ou colonial, estrutura de madeira, inclinação ≤ 40 %", 0.85),
    Telhado("FIBOND", "Telha de fibrocimento ondulada (até 5 mm), estrutura de madeira", 0.4),
    Telhado("ALUACO", "Telha de alumínio (até 0,8 mm), estrutura metálica de aço", 0.3),
    Telhado("ALUALU", "Telha de alumínio (até 0,8 mm), estrutura metálica de alumínio", 0.2),
    Telhado("FIBCAN", "Telha de fibrocimento canalete (8 mm), estrutura de madeira", 0.35),
)
TELHADOS_POR_CODIGO = {t.codigo: t for t in TELHADOS}


def origem_telhado(codigo: str) -> dict:
    t = TELHADOS_POR_CODIGO[codigo]
    return {"telhado": t.codigo, "peso": t.peso, "fonte": FONTE_TELHADOS}
