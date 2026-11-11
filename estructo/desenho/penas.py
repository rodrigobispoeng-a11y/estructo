"""Tabela de penas da visualização de plotagem (pedido do Eng. Rodrigo, 11/11/2026: Ctrl+P mostra a planta de fôrmas
como sai impressa, fundo branco, sem grade, linhas, hachuras e textos na cor da pena de cada elemento). Sem Qt.

Arquivo JSON `{"penas": {"<elemento>": {"cor": "#RRGGBB", "espessura_mm": 0.35}}}`, uma pena por elemento do desenho
(as chaves de `ELEMENTOS`). O formato é hipótese até o arquivo de penas do escritório (DUVIDAS D-62); a espessura fica
guardada para a emissão em PDF/DWG, a visualização usa a cor.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

ELEMENTOS = ("Pilar", "Viga", "Laje", "Bordo", "Abertura", "vizinho", "eixo", "texto", "titulo", "nivel", "dim_pilar",
             "hachura", "hachura_clara", "morre", "apoio", "apoio_circulo", "furo_viga", "marcador")
ARQUIVO_PADRAO = Path(__file__).parent / "dados" / "penas-plotagem-padrao.json"
ESPESSURA_MM = (0.05, 2.0)


class ArquivoPenasInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Pena:
    cor: str
    espessura_mm: float


def _cor_valida(cor) -> bool:
    return isinstance(cor, str) and len(cor) == 7 and cor[0] == "#" and all(c in "0123456789abcdefABCDEF"
                                                                            for c in cor[1:])


def ler(texto: str) -> dict[str, Pena]:
    """As penas do texto JSON; ArquivoPenasInvalido com todos os problemas. Elemento ausente fica com a pena padrão."""
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ArquivoPenasInvalido(f"arquivo de penas não é JSON válido (linha {erro.lineno})") from None
    penas = dados.get("penas") if isinstance(dados, dict) else None
    if not isinstance(penas, dict):
        raise ArquivoPenasInvalido('arquivo de penas sem o bloco "penas"')
    erros, saida = [], {}
    for chave, valor in penas.items():
        if chave not in ELEMENTOS:
            erros.append(f"{chave}: elemento do desenho desconhecido")
            continue
        cor = valor.get("cor") if isinstance(valor, dict) else None
        esp = valor.get("espessura_mm") if isinstance(valor, dict) else None
        if not _cor_valida(cor):
            erros.append(f"{chave}: cor inválida ({cor!r}; use #RRGGBB)")
        ok_esp = (isinstance(esp, (int, float)) and not isinstance(esp, bool) and math.isfinite(esp)
                  and ESPESSURA_MM[0] <= esp <= ESPESSURA_MM[1])
        if not ok_esp:
            erros.append(f"{chave}: espessura fora de {ESPESSURA_MM[0]:g} a {ESPESSURA_MM[1]:g} mm ({esp!r})")
        if _cor_valida(cor) and ok_esp:
            saida[chave] = Pena(cor.upper(), float(esp))
    if erros:
        raise ArquivoPenasInvalido("; ".join(erros))
    return saida


def padrao() -> dict[str, Pena]:
    return ler(ARQUIVO_PADRAO.read_text(encoding="utf-8"))


def abrir(caminho: str | Path | None = None) -> dict[str, Pena]:
    """A tabela completa: a padrão com o que o arquivo do usuário (se houver) define por cima."""
    tabela = padrao()
    if caminho:
        tabela.update(ler(Path(caminho).read_text(encoding="utf-8")))
    return tabela
