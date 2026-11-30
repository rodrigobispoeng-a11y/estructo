"""Caixas de corte salvas da vista 3D (pedido do Eng. Rodrigo de 28/11/2026: «caixas de cortes na vista 3D, de forma
livre»; a opção recomendada «As duas», adotada pela regra de não parar). Sem Qt.

Cada caixa tem nome e o corte no formato de `estado_vista` (tipo «caixa», alinhada ou livre, com `eixos`). Ligar a
caixa na vista 3D aplica o corte e o manipulador para editar; `na_prancha` põe a região da caixa como detalhe
ampliado na folha «Perspectivas da estrutura». Fica no edifício (`Edificio.caixas_corte`), fora da assinatura do
processamento (não muda cálculo).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id
from estructo.modelo.estado_vista import estado_do_arquivo, validar_corte

NOME_BASE = "Caixa"


@dataclass
class CaixaSalva:
    nome: str = ""
    corte: dict = field(default_factory=dict)         # estado_vista: {"tipo": "caixa", "minimo", "maximo"[, "eixos"]}
    na_prancha: bool = True                           # vira detalhe na folha «Perspectivas da estrutura»
    id: str = field(default_factory=_novo_id)


def validar_caixa(c: CaixaSalva) -> list[str]:
    nome = c.nome.strip() if isinstance(c.nome, str) and c.nome.strip() else "Caixa de corte"
    erros = []
    if not isinstance(c.nome, str) or not c.nome.strip():
        erros.append("Caixa de corte sem nome.")
    if not isinstance(c.id, str):
        erros.append(f"{nome}: identificador inválido.")
    if not isinstance(c.na_prancha, bool):
        erros.append(f"{nome}: «na prancha» inválido.")
    if not isinstance(c.corte, dict) or c.corte.get("tipo") != "caixa":
        erros.append(f"{nome}: o corte não é uma caixa.")
    else:
        erros += [f"{nome}: {e}" for e in validar_corte(c.corte)]
    return erros


def validar_caixas(caixas: list[CaixaSalva]) -> list[str]:
    erros = [e for c in caixas for e in validar_caixa(c)]
    vistos: set[str] = set()
    for c in caixas:
        chave = c.nome.strip().casefold() if isinstance(c.nome, str) else ""
        if chave and chave in vistos:
            erros.append(f"Duas caixas de corte com o nome {c.nome.strip()}.")
        vistos.add(chave)
    return erros


def construir_caixa(dados: dict, construir) -> CaixaSalva:
    """Caixa lida do arquivo (`construir(classe, dados, campo)` acusa campos desconhecidos)."""
    dados = dict(dados)
    corte = dados.pop("corte", {}) or {}
    c = construir(CaixaSalva, dados, "")
    c.corte = estado_do_arquivo({"corte": corte}).get("corte", {}) if corte else {}
    if isinstance(c.corte.get("eixos"), list):
        c.corte["eixos"] = [tuple(e) if isinstance(e, list) else e for e in c.corte["eixos"]]
    return c


def recorte_da_caixa(corte: dict) -> tuple:
    """A caixa no formato do recorte das perspectivas (`perspectivas_detalhes.recortar_regiao`): 6 números
    (x0, y0, z0, x1, y1, z1) alinhada; 15 com os eixos (mínimo, máximo e u, v, w) livre."""
    base = tuple(float(v) for v in corte["minimo"]) + tuple(float(v) for v in corte["maximo"])
    eixos = corte.get("eixos")
    if not eixos:
        return base
    return base + tuple(float(v) for e in eixos for v in e)
