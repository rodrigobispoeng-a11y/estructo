"""Faixa típica do escritório (sugestão aceita em 28/11/2026, «apresente mais sugestões»): os índices de consumo dos
projetos já feitos ficam numa base (arquivo JSON na pasta de bibliotecas do escritório) e o edifício atual aparece numa
régua com o mínimo, a média e o máximo da sua tipologia.

O engenheiro escolhe o que entra na base («Guardar na base do escritório» na comparação de edifícios); nada é
guardado sozinho. Um edifício guardado de novo (mesmo nome e mesma origem) substitui o registro anterior.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from html import escape
from pathlib import Path

NOME_ARQUIVO = "indices-escritorio.json"
VERSAO = 1
# índices guardados e mostrados na régua: (rótulo, chave, casas)
INDICES = (("Espessura média (cm)", "espessura", 1), ("Taxa de fôrmas (m²/m²)", "taxa_forma", 2),
           ("Taxa de aço (kg/m²)", "aco_por_area", 1), ("Taxa de aço (kg/m³)", "aco_por_volume", 1))
SEM_TIPOLOGIA = "Sem tipologia"


@dataclass(frozen=True)
class Faixa:
    minimo: float
    media: float
    maximo: float
    n: int


def registro(indices, data: str) -> dict:
    """O registro de um edifício na base (só números e textos: o JSON não guarda o modelo)."""
    valores = {chave: getattr(indices, chave) for _r, chave, _c in INDICES}
    return {"nome": indices.nome, "origem": indices.origem, "tipologia": indices.uso or SEM_TIPOLOGIA, "data": data,
            "area": indices.area, "indices": {k: v for k, v in valores.items() if v is not None}}


def ler(caminho: str | os.PathLike) -> list[dict]:
    """Registros da base; arquivo ausente ou ilegível = base vazia."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    regs = dados.get("registros", []) if isinstance(dados, dict) else []
    return [r for r in regs if isinstance(r, dict) and isinstance(r.get("indices"), dict)]


def guardar(caminho: str | os.PathLike, novos: list[dict]) -> list[dict]:
    """Acrescenta (ou substitui, pela chave nome + origem) os registros e grava; devolve a base inteira."""
    regs = ler(caminho)
    chaves = {(r["nome"], r["origem"]) for r in novos}
    regs = [r for r in regs if (r.get("nome"), r.get("origem")) not in chaves] + list(novos)
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    temporario = Path(str(caminho) + ".tmp")
    temporario.write_text(json.dumps({"versao": VERSAO, "registros": regs}, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    os.replace(temporario, caminho)
    return regs


def faixa(regs: list[dict], tipologia: str, chave: str, excluir: tuple[str, str] | None = None) -> Faixa | None:
    """Mínimo, média e máximo do índice entre os registros da tipologia (sem o próprio edifício, se `excluir`)."""
    vals = [float(r["indices"][chave]) for r in regs
            if r.get("tipologia") == tipologia and chave in r["indices"]
            and (excluir is None or (r.get("nome"), r.get("origem")) != excluir)]
    if not vals:
        return None
    return Faixa(min(vals), sum(vals) / len(vals), max(vals), len(vals))


def posicao(valor: float, f: Faixa) -> str:
    if valor > f.maximo:
        return "acima da faixa"
    if valor < f.minimo:
        return "abaixo da faixa"
    return "dentro da faixa"


def regua(valor: float | None, f: Faixa, largura: int = 260) -> str:
    """Régua (`regua:<largura>/<mín>/<média>/<máx>/<valor>/<fim da escala>`, desenhada pela janela): faixa em cinza
    do mínimo ao máximo, traço da média, losango do edifício."""
    if valor is None:
        return "—"
    fim = max(f.maximo, valor) * 1.15 or 1.0
    return (f'<img src="regua:{largura}/{f.minimo:.4f}/{f.media:.4f}/{f.maximo:.4f}/{valor:.4f}/{fim:.4f}" '
            f'width="{largura}" height="16">')


def faixa_html(indices, regs: list[dict], caminho: str = "") -> str:
    """Seção «Faixa típica do escritório» do edifício (Resumo estrutural e comparação)."""
    from estructo import relatorios_resultados as rr
    tip = indices.uso or SEM_TIPOLOGIA
    saida = [f"<h3>Faixa típica do escritório — {escape(tip)}</h3>"]
    linhas = []
    for rot, chave, casas in INDICES:
        f = faixa(regs, tip, chave, excluir=(indices.nome, indices.origem))
        v = getattr(indices, chave)
        if f is None:
            continue
        cor = rr.COR["aviso"] if v is not None and v > f.maximo else rr.COR["ok"] if v is not None and v < f.minimo \
            else rr.COR["secundario"]
        linhas.append([rot, regua(v, f), rr._n(v, casas),
                       f"{rr._n(f.minimo, casas)} · {rr._n(f.media, casas)} · {rr._n(f.maximo, casas)}",
                       f"<span style='color:{cor}'>{posicao(v, f)}</span>" if v is not None else "sem detalhe"])
    if not linhas:
        saida.append(f"<p class='sub'>A base do escritório ainda não tem edifícios da tipologia «{escape(tip)}». Na "
                     "comparação de edifícios, «Guardar na base do escritório» acrescenta os escolhidos.</p>")
        return "".join(saida)
    n = max(f.n for _r, c, _k in INDICES if (f := faixa(regs, tip, c, excluir=(indices.nome, indices.origem))))
    saida.append(rr._tabela(["Índice", "Régua (faixa, média e este edifício)", "Este", "Mín · média · máx",
                             "Posição"], linhas, ["left", "left", "right", "right", "left"]))
    saida.append(rr._notas(f"Faixa de {n} edifício(s) da mesma tipologia na base do escritório"
                           + (f" ({escape(caminho)})" if caminho else "") + "; cinza = do mínimo ao máximo, traço = "
                           "média, losango = este edifício."))
    return "".join(saida)
