"""Estilos do desenho da planta de fôrmas (pedido do Eng. Rodrigo, 10/11/2026 05h11). Sem Qt.

Primeira parte da Central de estilos do modelador (plano em docs/interface/CENTRAL-ESTILOS-MODELADOR.md): os eixos de
locação, com a altura do texto e o raio da bolha em mm de papel (seguem a escala da vista, como os títulos), o tipo de
linha e a cor. Cor vazia = a cor de eixo do tema da vista (clara ou escura).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

TIPOS_LINHA = ("Traço-ponto", "Tracejada", "Contínua", "Pontilhada", "Traço-dois-pontos")
# campo: (mínimo, máximo), mm de papel
FAIXAS = {"eixo_texto_mm": (1.0, 10.0), "eixo_raio_bolha_mm": (2.0, 15.0), "eixo_espessura_mm": (0.05, 1.0)}


def _cor_valida(cor) -> bool:
    return isinstance(cor, str) and (cor == "" or (len(cor) == 7 and cor[0] == "#"
                                                   and all(c in "0123456789abcdefABCDEF" for c in cor[1:])))


@dataclass
class EstiloPlanta:
    # eixos de locação (J.3i): os valores iniciais são os do desenho até 10/11/2026
    eixo_texto_mm: float = 3.0           # altura das maiúsculas do nome dentro da bolha
    eixo_raio_bolha_mm: float = 4.0
    eixo_tipo_linha: str = "Traço-ponto"
    eixo_espessura_mm: float = 0.18      # espessura impressa da linha do eixo
    eixo_cor: str = ""                   # "#RRGGBB"; vazio = cor do tema da vista

    def validar(self) -> list[str]:
        erros = []
        for campo, (minimo, maximo) in FAIXAS.items():
            v = getattr(self, campo)
            if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                    and minimo <= v <= maximo):
                erros.append(f"{campo.replace('_', ' ')} deve estar entre {minimo:g} e {maximo:g} mm.")
        if self.eixo_tipo_linha not in TIPOS_LINHA:
            erros.append(f"tipo de linha do eixo desconhecido ({self.eixo_tipo_linha}).")
        if not _cor_valida(self.eixo_cor):
            erros.append("cor do eixo deve ser #RRGGBB ou vazia (cor do tema).")
        return erros


def construir_estilo_planta(dados) -> EstiloPlanta:
    """Leitura do arquivo: campos desconhecidos recusados; os que faltam ficam com o padrão (arquivos antigos)."""
    if not isinstance(dados, dict):
        raise TypeError("estilo_planta: esperado objeto")
    conhecidos = {f.name for f in fields(EstiloPlanta)}
    desconhecidos = set(dados) - conhecidos
    if desconhecidos:
        raise TypeError(f"estilo_planta: campos desconhecidos {sorted(desconhecidos)}")
    return EstiloPlanta(**dados)
