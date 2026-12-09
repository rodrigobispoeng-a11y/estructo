"""Estilos do desenho da planta de fôrmas (pedido do Eng. Rodrigo, 10/11/2026 05h11). Sem Qt.

Primeira parte da Central de estilos do modelador (plano em docs/interface/CENTRAL-ESTILOS-MODELADOR.md): os eixos de
locação, com a altura do texto e o raio da bolha em mm de papel (seguem a escala da vista, como os títulos), o tipo de
linha e a cor. Cor vazia = a cor de eixo do tema da vista (clara ou escura).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

from estructo.desenho.estilos_cota import FORMA as _COTA_FORMA

TIPOS_LINHA = ("Traço-ponto", "Tracejada", "Contínua", "Pontilhada", "Traço-dois-pontos")
# campo: (mínimo, máximo), mm de papel
FAIXAS = {"eixo_texto_mm": (1.0, 10.0), "eixo_raio_bolha_mm": (2.0, 15.0), "eixo_espessura_mm": (0.05, 1.0),
          # estilo de cota (pedido de 11/11/2026 00h31)
          "cota_texto_mm": (1.0, 10.0), "cota_simbolo_mm": (0.5, 6.0), "cota_afastamento_texto_mm": (0.0, 5.0),
          "cota_extensao_mm": (0.0, 5.0), "cota_afastamento_origem_mm": (0.0, 5.0), "cota_espessura_mm": (0.05, 1.0)}
FAIXAS_INTEIRAS = {"cota_precisao": (0, 4), "cota_precisao_angular": (0, 4)}


def _cor_valida(cor) -> bool:
    return isinstance(cor, str) and (cor == "" or (len(cor) == 7 and cor[0] == "#"
                                                   and all(c in "0123456789abcdefABCDEF" for c in cor[1:])))


@dataclass
class EstiloPlanta:
    # eixos de locação (J.3i): os valores iniciais são os do desenho até 10/11/2026
    eixo_texto_mm: float = 4.0           # altura das maiúsculas do nome na bolha (08/12/2026, cartão: 4 mm como a
    #                                      entrega do escritório, em todas as plantas; antes 3,2, a do título, 21/11)
    eixo_raio_bolha_mm: float = 8.0      # 21/11/2026 23h07: círculo de 80 cm em 1:50 (Eng. Rodrigo)
    eixo_tipo_linha: str = "Traço-ponto"
    eixo_espessura_mm: float = 0.18      # espessura impressa da linha do eixo
    eixo_cor: str = ""                   # "#RRGGBB"; vazio = cor do tema da vista
    # cotas (pedidos de 11/11/2026 00h28 a 00h32; modelo: estilo de cota dos CADs). Texto e símbolos em mm de papel:
    # seguem a escala da vista. Valores iniciais: o estilo padrão da planta de fôrmas (`desenho.estilos_cota.FORMA`, ponto
    # único dos estilos de cota, 06/12/2026: texto 2 mm, tick 1,5 mm, cm inteiro)
    cota_texto_mm: float = _COTA_FORMA.texto_mm           # altura das maiúsculas
    cota_fonte: str = "Romans"   # elementos.FONTES_DESENHO; Romans de fábrica (pedido de 11/11/2026 21h31)
    cota_negrito: bool = False
    cota_italico: bool = False
    cota_cor_texto: str = ""             # "#RRGGBB"; vazio = cor de texto do tema
    cota_cor: str = ""                   # linhas e símbolos; vazio = cor de texto do tema
    cota_espessura_mm: float = _COTA_FORMA.espessura_mm   # espessura impressa das linhas
    cota_simbolo: str = _COTA_FORMA.simbolo              # cotas.SIMBOLOS_COTA
    cota_simbolo_mm: float = _COTA_FORMA.simbolo_mm
    cota_afastamento_texto_mm: float = _COTA_FORMA.afastamento_texto_mm   # do texto à linha de cota (1 mm: Eng. Rodrigo, 23/11/2026; antes 0,8)
    cota_extensao_mm: float = _COTA_FORMA.extensao_mm     # a linha de chamada passa da linha de cota
    cota_afastamento_origem_mm: float = _COTA_FORMA.afastamento_origem_mm   # folga entre o ponto medido e a linha de chamada
    cota_unidade: str = _COTA_FORMA.unidade               # cotas.UNIDADES_COTA
    cota_precisao: int = _COTA_FORMA.precisao             # casas decimais
    cota_casa_se_fracionaria: bool = _COTA_FORMA.casa_se_fracionaria   # uma casa a mais só quando a medida pede (158,5)
    cota_precisao_angular: int = 0
    cota_simbolo_arco: str = "Antes do texto"  # cotas.SIMBOLO_ARCO

    def validar(self) -> list[str]:
        erros = []
        for campo, (minimo, maximo) in FAIXAS.items():
            v = getattr(self, campo)
            if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                    and minimo <= v <= maximo):
                erros.append(f"{campo.replace('_', ' ')} deve estar entre {minimo:g} e {maximo:g} mm.")
        for campo, (minimo, maximo) in FAIXAS_INTEIRAS.items():
            v = getattr(self, campo)
            if not (isinstance(v, int) and not isinstance(v, bool) and minimo <= v <= maximo):
                erros.append(f"{campo.replace('_', ' ')} deve ser inteiro entre {minimo} e {maximo}.")
        from estructo.desenho.cotas import SIMBOLO_ARCO, SIMBOLOS_COTA, UNIDADES_COTA
        from estructo.modelo.elementos import FONTES_DESENHO
        if self.cota_simbolo not in SIMBOLOS_COTA:
            erros.append(f"símbolo de cota desconhecido ({self.cota_simbolo}).")
        if self.cota_unidade not in UNIDADES_COTA:
            erros.append(f"unidade de cota desconhecida ({self.cota_unidade}).")
        if self.cota_simbolo_arco not in SIMBOLO_ARCO:
            erros.append(f"símbolo de arco desconhecido ({self.cota_simbolo_arco}).")
        if self.cota_fonte not in FONTES_DESENHO:
            erros.append(f"fonte de cota desconhecida ({self.cota_fonte}).")
        if not all(isinstance(getattr(self, c), bool) for c in ("cota_negrito", "cota_italico")):
            erros.append("negrito e itálico da cota devem ser sim ou não.")
        for campo in ("cota_cor", "cota_cor_texto"):
            if not _cor_valida(getattr(self, campo)):
                erros.append(f"{campo.replace('_', ' ')} deve ser #RRGGBB ou vazia (cor do tema).")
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
