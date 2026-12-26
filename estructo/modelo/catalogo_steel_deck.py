"""O que o dimensionamento da laje de steel deck pede do fabricante (AS.9f, D-3676). Sem Qt.

De fábrica só há o que se achou publicado, com a fonte em cada linha; o que falta fica vazio, e a verificação que depende dele sai «não verificado».
O usuário completa com o catálogo que tem em mãos, na tela ou por arquivo; isso fica no projeto (`Edificio.catalogo_steel_deck`) e não no programa.
"""
from __future__ import annotations

import csv
import io
import math
from dataclasses import asdict, dataclass, fields, replace

from estructo.modelo import produtos_fechamento as pr
from estructo.unidades import KN_POR_TF

TOL = 1e-6


@dataclass(frozen=True)
class DadosDeck:
    """Por metro de largura. Zero (ou k vazio) = não informado."""
    t: float = 0.0                            # mm, sem o zinco
    fy: float = 0.0                           # MPa
    area: float = 0.0                         # mm²/m
    inercia: float = 0.0                      # mm⁴/m
    modulo: float = 0.0                       # mm³/m
    cg: float = 0.0                           # mm, da face de baixo ao centro da fôrma
    reacao_externa: float = 0.0               # kN/m
    reacao_interna: float = 0.0               # kN/m
    m: float = 0.0                            # MPa
    k: float = 0.0                            # MPa
    gama_sl: float = 1.25
    fonte: str = ""
    tabela: tuple[tuple[float, float, float], ...] = ()      # (altura da laje em m, vão em m, sobrecarga em kN/m²), da menor altura e vão ao maior


CAMPOS = (("t", "Espessura sem o zinco", "mm", 2), ("fy", "fy", "MPa", 0), ("area", "Área", "mm²/m", 0), ("inercia", "Inércia", "mm⁴/m", 0),
          ("modulo", "Módulo resistente", "mm³/m", 0), ("cg", "Centro da fôrma", "mm", 2), ("reacao_externa", "Reação máxima na ponta", "kN/m", 2),
          ("reacao_interna", "Reação máxima no apoio interno", "kN/m", 2), ("m", "m", "MPa", 4), ("k", "k", "MPa", 5), ("gama_sl", "γsl", "", 2))
_AEE = "Metform, tabela transcrita em TCC, UniEVANGÉLICA 2018, Tabela 5"
_UFMG_A, _UFMG_B = "Metform, tabela transcrita em monografia, UFMG, Tabela 1", "Ensaios, dissertação UFMG, Tabela 3.2"
DE_FABRICA: dict[tuple[str, str], DadosDeck] = {
    ("MF-75", "0,80 mm"): DadosDeck(0.76, 280, 1112, 1_017_138, 22_710, 37.49, 6.76, 21.01, fonte=_AEE),
    ("MF-75", "0,95 mm"): DadosDeck(0.91, 280, 1332, 1_254_749, 28_788, 37.57, 8.90, 29.70, fonte=_AEE),
    ("MF-75", "1,25 mm"): DadosDeck(1.21, 280, 1771, 1_666_741, 40_599, 37.72, 14.62, 49.53, fonte=_AEE),
    ("MF-50", "0,80 mm"): DadosDeck(0.76, 280, 997, 449_419, 14_599, 26.13, 4.95, 14.67, fonte=_UFMG_A),
    ("MF-50", "0,95 mm"): DadosDeck(0.91, 280),
    ("MF-50", "1,25 mm"): DadosDeck(1.21, 280, 1587, 786_502, 27_791, 26.36, fonte=_UFMG_B),
}


def chave(produto: str, espessura: str) -> str:
    return f"{produto} | {espessura}"


def dos_dicionarios(d: dict) -> DadosDeck:
    """`ValueError` com o motivo."""
    conhecidos = {f.name for f in fields(DadosDeck)}
    if not isinstance(d, dict) or set(d) - conhecidos:
        raise ValueError("dados do fabricante com campo desconhecido")
    x = DadosDeck(**{**d, "tabela": tuple(sorted(tuple(map(float, p)) for p in d.get("tabela", ())))})
    for nome, rotulo, _u, _c in CAMPOS:
        v = getattr(x, nome)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 and nome != "k":
            raise ValueError(f"{rotulo}: valor inválido")
    if x.gama_sl < 1.0:
        raise ValueError("γsl: use 1,0 ou mais")
    if any(len(p) != 3 or not all(map(math.isfinite, p)) or min(p[:2]) <= 0 or p[2] < 0 for p in x.tabela):
        raise ValueError("tabela de cargas com altura, vão ou sobrecarga inválida")
    if len({p[:2] for p in x.tabela}) < len(x.tabela):
        raise ValueError("tabela de cargas com altura e vão repetidos")
    if any(a[0] == b[0] and b[2] > a[2] for a, b in zip(x.tabela, x.tabela[1:])):
        raise ValueError("na tabela de cargas, a sobrecarga não pode crescer com o vão")
    return x


def de_partida(produto: str, espessura: str) -> DadosDeck:
    """Os da biblioteca: os de fábrica ou os do produto do escritório (BP.4b)."""
    p = pr.produtos().get(produto)
    if deck := getattr(p, "deck", ()):
        k = next((k for k, v in enumerate(p.variantes) if v.nome == espessura), None)
        return DadosDeck(**dict(zip((c for c, _r, _u, _k in CAMPOS), deck[k])), fonte=p.fonte) if k is not None else DadosDeck()
    return DE_FABRICA.get((produto, espessura), DadosDeck())


def dados(edificio, produto: str, espessura: str) -> DadosDeck:
    do_projeto = (getattr(edificio, "catalogo_steel_deck", None) or {}).get(chave(produto, espessura))
    return dos_dicionarios(do_projeto) if do_projeto is not None else de_partida(produto, espessura)


def com_mudanca(edificio, produto: str, espessura: str, novo: DadosDeck | None) -> dict:
    """O catálogo do projeto com `novo` nessa chapa; igual ao de fábrica (ou None), a chapa sai do projeto."""
    atual = dict(getattr(edificio, "catalogo_steel_deck", None) or {})
    atual.pop(chave(produto, espessura), None)
    if novo is not None and novo != de_partida(produto, espessura):
        x = asdict(novo)
        x["tabela"] = [list(p) for p in novo.tabela]
        dos_dicionarios(x)
        atual[chave(produto, espessura)] = x
    return atual


def sobrecarga_da_tabela(d: DadosDeck, altura: float, vao: float) -> float | None:
    """kN/m² da tabela do fabricante, sem interpolar: a altura tabelada igual ou logo abaixo e o vão igual ou logo acima. None fora dela."""
    alturas = [a for a, _v, _q in d.tabela if a <= altura + TOL]
    return next((q for a, v, q in d.tabela if a == max(alturas) and v >= vao - TOL), None) if alturas else None


# --- arquivo --------------------------------------------------------------------------------------------------------
COLUNAS = ("fôrma", "espessura", "altura da laje (mm)", "vão (m)", "sobrecarga", "unidade", "fonte")
UNIDADES = {"kn/m²": 1.0, "kn/m2": 1.0, "kgf/m²": KN_POR_TF / 1000, "kgf/m2": KN_POR_TF / 1000}


def _numero(texto: str, coluna: str, linha: int) -> float:
    from estructo.modelo.tabelas_alveolares import _numero as numero
    return numero(texto, coluna, linha)


def tabelas_do_csv(texto: str) -> dict[tuple[str, str], tuple[tuple, str]]:
    """{(fôrma, espessura): (tabela, fonte)} do CSV com `;` e vírgula decimal; `ValueError` com a linha do primeiro erro."""
    linhas = list(csv.reader(io.StringIO(texto.lstrip("\ufeff"), newline=None), delimiter=";"))
    cabecalho = [c.strip().casefold() for c in linhas[0]] if linhas else []
    if faltam := [c for c in COLUNAS[:-1] if c not in cabecalho]:
        raise ValueError(f"falta a coluna «{faltam[0]}» na primeira linha")
    saida: dict[tuple[str, str], tuple[dict, str]] = {}
    for n, celulas in enumerate(linhas[1:], 2):
        if not any(c.strip() for c in celulas):
            continue
        d = {**dict.fromkeys(COLUNAS, ""), **dict(zip(cabecalho, (c.strip() for c in celulas)))}
        ident = d["fôrma"], d["espessura"]
        if ident[0] not in pr.da_linha(pr.DECK) or ident[1] not in pr.espessuras(ident[0]):
            raise ValueError(f"linha {n}: a fôrma «{ident[0]}» de «{ident[1]}» não está entre os produtos")
        fator = UNIDADES.get(d["unidade"].casefold())
        if fator is None:
            raise ValueError(f"linha {n}: unidade «{d['unidade']}» desconhecida; use kN/m² ou kgf/m²")
        altura, vao, q = (_numero(d[c], c, n) for c in COLUNAS[2:5])
        pontos, _fonte = saida.setdefault(ident, ({}, d["fonte"]))
        if pontos.setdefault((round(altura / 1000, 6), vao), q * fator) != q * fator:
            raise ValueError(f"linha {n}: altura e vão repetidos com outra sobrecarga")
    if not saida:
        raise ValueError("o arquivo não tem nenhuma linha de tabela")
    return {k: (tuple(sorted((a, v, q) for (a, v), q in pontos.items())), fonte) for k, (pontos, fonte) in saida.items()}


def importar(edificio, texto: str) -> dict:
    """O catálogo do projeto com as tabelas do CSV nas chapas dele."""
    from types import SimpleNamespace
    atual = SimpleNamespace(catalogo_steel_deck=dict(getattr(edificio, "catalogo_steel_deck", None) or {}))
    for (produto, espessura), (tabela, fonte) in tabelas_do_csv(texto).items():
        d = dados(atual, produto, espessura)
        fontes = [x for x in (d.fonte.partition("; tabela: ")[0], f"tabela: {fonte}" if fonte else "") if x]
        atual.catalogo_steel_deck = com_mudanca(atual, produto, espessura, replace(d, tabela=tabela, fonte="; ".join(fontes)))
    return atual.catalogo_steel_deck
