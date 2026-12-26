"""P.17f (Geotecnia › Sondagem e Perfil do solo; D-392 item 13, entrega própria confirmada pelo Eng. Rodrigo em 15/11/2026):
sondagem SPT como elemento da planta e o perfil do solo entre sondagens. Sem Qt e sem cálculo de capacidade de carga.

O furo segue o formato do SapataCalc e do FundaCalc (`fundacoes/sapatas/sapatacalc/sondagem.py`, `para_dict` e
`validar_sondagem`, porte do FundaCalc), para que a capacidade de carga das estacas e das sapatas leia o mesmo dado:
- `nspt`: [(z, N)] com z em m de profundidade a partir da boca, N o NSPT nos 30 cm finais (NBR 6484), None = metro sem
  leitura; a leitura a z metros representa o intervalo [z, z + 1) (convenção do FundaCalc);
- `camadas`: topo e base em profundidade (m), contíguas, com a descrição do boletim e o tipo de Aoki-Velloso (ou rocha);
- `nivel_agua`: profundidade do NA (m) ou None; `seco` = o boletim declara o furo seco.

Em planta o furo é um ponto (`x`, `y`). A cota da boca (`cota_boca`, m, absoluta) é a do terreno no furo; None = a cota
da planta onde a sondagem foi lançada (hipótese D-457: a sondagem é lançada na planta do térreo ou da fundação).

Perfil do solo (`perfil`): as sondagens na ordem de uma linha em planta, cada uma com as cotas absolutas das camadas e do
NA e a distância acumulada ao longo da linha (a projeção de cada furo na linha). Os furos ficam lado a lado, sem ligar
as camadas entre eles (decisão do Eng. Rodrigo, 22/11/2026, D-457). Não interpola NSPT.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from estructo.fundacoes.sapatas.sapatacalc import sondagem as sd

TIPOS_CAMADA = tuple(sd.TIPOS_CAMADA)
MAX_LEITURAS, MAX_CAMADAS = sd.MAX_LEITURAS, sd.MAX_CAMADAS


def _novo_id() -> str:
    from estructo.modelo.ids import novo_id_curto
    return novo_id_curto()


@dataclass
class CamadaSolo:
    topo: float                     # m de profundidade a partir da boca
    base: float
    descricao: str = ""
    tipo: str | None = None         # um de TIPOS_CAMADA (Aoki-Velloso ou rocha); None = não classificado
    linhas: dict[str, str] = field(default_factory=dict)   # SE.7b: {"tipo.grandeza": linha} de `interacao.tabelas`; a que falta segue o NSPT


@dataclass
class Sondagem:
    nome: str = "SP-01"
    id: str = field(default_factory=_novo_id)
    x: float = 0.0
    y: float = 0.0
    cota_boca: float | None = None  # m, absoluta; None = a cota da planta
    nspt: list[tuple[float, float | None]] = field(default_factory=list)
    camadas: list[CamadaSolo] = field(default_factory=list)
    nivel_agua: float | None = None   # m de profundidade; None = não encontrado
    seco: bool = False
    fonte: str = ""                 # laudo de origem (empresa, data, folha)
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3 (não usado: a sondagem não se repete)


def para_dicionario(s: Sondagem) -> dict:
    """O furo no formato do SapataCalc e do FundaCalc (`sondagem.para_dict`)."""
    return {"name": s.nome,
            "nspt": [[z, n] for z, n in s.nspt],
            "layers": [{"top": c.topo, "bottom": c.base, "description": c.descricao, "type": c.tipo}
                       for c in s.camadas],
            "water_depth": s.nivel_agua, "dry": s.seco, "source": s.fonte}


def do_laudo(lido, nome: str | None = None) -> dict[str, Any]:
    """Os campos da sondagem a partir de um furo lido do laudo em PDF (`sondagem.ler_laudo`, leitor do FundaCalc)."""
    d = sd.para_dict(lido)
    return {"nome": nome or d["name"], "nspt": [(float(z), n) for z, n in d["nspt"]],
            "camadas": [CamadaSolo(c["top"], c["bottom"], c["description"], c["type"]) for c in d["layers"]],
            "nivel_agua": d["water_depth"], "seco": d["dry"], "fonte": d["source"]}


def profundidade(s: Sondagem) -> float:
    """m: a maior profundidade do furo (a última camada ou a última leitura + 1, a que vier mais funda)."""
    fundo = max((c.base for c in s.camadas), default=0.0)
    if s.nspt:
        fundo = max(fundo, float(s.nspt[-1][0]) + 1.0)
    return fundo


def cota_da_boca(s: Sondagem, cota_planta: float) -> float:
    return float(s.cota_boca) if s.cota_boca is not None else float(cota_planta)


def da_fundacao(edificio, elemento) -> tuple[Sondagem, Any] | None:
    """(furo, pavimento dele) escolhido na fundação (`sondagem`); None quando ela segue um critério ou o furo não está mais no edifício."""
    return next(((s, pav) for pav in edificio.pavimentos for s in getattr(pav, "sondagens", ()) or () if s.id == getattr(elemento, "sondagem", "")), None)


def mais_proxima(edificio, ponto) -> tuple[Sondagem, float] | None:
    """(furo, distância em planta, m) da sondagem lançada mais próxima do ponto (x, y) da planta, em qualquer pavimento
    (D-750, hipótese: o furo mais próximo representa o solo sob a fundação; no empate, o primeiro na ordem dos
    pavimentos e do lançamento). None sem sondagem no edifício."""
    melhor = None
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sondagens", ()) or ():
            dist = math.hypot(s.x - ponto[0], s.y - ponto[1])
            if melhor is None or dist < melhor[1] - 1e-9:
                melhor = (s, dist)
    return melhor


# ------------------------------------------------------------------------------------------------- arquivo


def construir_sondagem(dados: dict[str, Any], construir) -> Sondagem:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict):
        if isinstance(bruto.get("camadas"), list):
            from estructo.fundacoes.interacao.tabelas import separadas      # as escolhas gravadas antes da SE.7e
            bruto["camadas"] = [{**c, "linhas": separadas(c["linhas"])} if isinstance(c, dict) and isinstance(c.get("linhas"), dict) and c["linhas"] else c
                                for c in bruto["camadas"]]
            bruto["camadas"] = [construir(CamadaSolo, c, f"camadas[{i}]") if isinstance(c, dict) else c
                                for i, c in enumerate(bruto["camadas"])]
        if isinstance(bruto.get("nspt"), list):
            bruto["nspt"] = [tuple(x) if isinstance(x, list) else x for x in bruto["nspt"]]
    return construir(Sondagem, bruto, "sondagem")


# ------------------------------------------------------------------------------------------------- validação


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validar_sondagem(s: Sondagem, base: str) -> list:
    """Posição e cota numéricas; o furo pelas regras do SapataCalc e do FundaCalc (`sondagem.validar_sondagem`:
    profundidades crescentes, camadas contíguas, tipos conhecidos, NA e furo seco coerentes)."""
    from estructo.modelo import ERRO, Problema
    nome = s.nome or "Sondagem"
    p: list = []
    if not (_finito(s.x) and _finito(s.y)):
        p.append(Problema(ERRO, f"{base}.x", f"{nome}: posição em planta inválida."))
    if s.cota_boca is not None and not _finito(s.cota_boca):
        p.append(Problema(ERRO, f"{base}.cota_boca", f"{nome}: cota da boca inválida (ou vazia = a da planta)."))
    if not isinstance(s.nspt, list) or not isinstance(s.camadas, list) or not all(
            isinstance(c, CamadaSolo) for c in s.camadas):
        p.append(Problema(ERRO, f"{base}.camadas", f"{nome}: leituras e camadas devem ser listas."))
        return p
    try:
        sd.validar_sondagem(para_dicionario(s))
    except ValueError as erro:
        texto = str(erro).replace("boring.", "").replace("boring", "furo")
        p.append(Problema(ERRO, f"{base}.camadas", f"{nome}: {texto}"))
    for i, c in enumerate(s.camadas):
        if c.linhas == {}:
            continue
        from estructo.fundacoes.interacao.tabelas import LINHAS
        if not isinstance(c.linhas, dict) or any(v not in LINHAS.get(g, ()) for g, v in c.linhas.items()):
            p.append(Problema(ERRO, f"{base}.camadas[{i}].linhas", f"{nome}: linha da tabela de coeficientes desconhecida na camada {i + 1}."))
    return p


def validar_escolhas(edificio, base: str) -> list:
    """SE.7b: aviso das fundações com uma sondagem escolhida que não está mais no edifício."""
    com_escolha = []
    for k, pav in enumerate(edificio.pavimentos):
        grupos = [(f"{lista}[{j}]", x) for lista in ("blocos", "sapatas", "tubuloes") for j, x in enumerate(getattr(pav, lista, ()) or ())]
        grupos += [(f"lajes[{j}].estacas[{i}]", x) for j, laje in enumerate(pav.lajes) for i, x in enumerate(getattr(laje, "estacas", ()) or ())]
        com_escolha += [(f"{base}.pavimentos[{k}].{onde}.sondagem", x) for onde, x in grupos if getattr(x, "sondagem", "")]
    if not com_escolha:
        return []
    from estructo.fundacoes.interacao.perfis import CRITERIOS
    from estructo.modelo import AVISO, Problema
    furos = {s.id for pav in edificio.pavimentos for s in getattr(pav, "sondagens", ()) or ()} | {*CRITERIOS}
    return [Problema(AVISO, caminho, f"{x.nome}: a sondagem escolhida não existe mais no edifício; escolha outra na janela da interação solo-estrutura.")
            for caminho, x in com_escolha if x.sondagem not in furos]


# ------------------------------------------------------------------------------------------------- perfil do solo


@dataclass
class ColunaPerfil:
    sondagem_id: str
    nome: str
    distancia: float                # m ao longo da linha do perfil (projeção do furo)
    afastamento: float              # m do furo à linha (perpendicular), para o aviso
    cota_boca: float
    camadas: list[tuple[float, float, str, str | None]]   # (cota do topo, cota da base, descrição, tipo)
    nspt: list[tuple[float, float | None]]               # (cota, N)
    cota_na: float | None


def perfil(sondagens: list[Sondagem], cota_planta: float,
           linha: tuple[tuple[float, float], tuple[float, float]] | None = None) -> dict[str, Any]:
    """O perfil do solo pelas sondagens, na ordem da linha (de a para b). Sem linha: a reta do primeiro ao último furo
    na ordem dada. Devolve {"colunas": [ColunaPerfil], "comprimento"}; os furos não se ligam (D-457)."""
    if len(sondagens) < 2:
        raise ValueError("o perfil precisa de duas sondagens ou mais")
    a, b = linha if linha is not None else ((sondagens[0].x, sondagens[0].y), (sondagens[-1].x, sondagens[-1].y))
    comp = math.hypot(b[0] - a[0], b[1] - a[1])
    if comp <= 1e-9:
        raise ValueError("a linha do perfil precisa de dois pontos diferentes")
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    colunas = []
    for s in sondagens:
        dx, dy = s.x - a[0], s.y - a[1]
        boca = cota_da_boca(s, cota_planta)
        colunas.append(ColunaPerfil(
            s.id, s.nome, dx * ux + dy * uy, abs(-dx * uy + dy * ux), boca,
            [(boca - c.topo, boca - c.base, c.descricao, c.tipo) for c in s.camadas],
            [(boca - float(z), n) for z, n in s.nspt],
            None if s.nivel_agua is None else boca - float(s.nivel_agua)))
    colunas.sort(key=lambda c: c.distancia)
    return {"colunas": colunas, "comprimento": comp}

