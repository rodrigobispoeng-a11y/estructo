"""Descrição declarativa das propriedades de um objeto (B.6). Sem Qt.

O inspector monta a tela a partir desta descrição: nenhum objeto ganha tela feita à mão.
Cada propriedade diz grupo, rótulo, tipo, grandeza física (ADR-0001) e limites.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable, Sequence

TEXTO, NUMERO, ESCOLHA, CALCULADO = "texto", "numero", "escolha", "calculado"


@dataclass(frozen=True)
class Propriedade:
    chave: str
    rotulo: str
    grupo: str = "Geral"
    tipo: str = TEXTO
    grandeza: str | None = None
    opcoes: tuple[tuple[str, Any], ...] = ()
    minimo: float | None = None
    maximo: float | None = None
    minimo_inclusivo: bool = True
    casas: int = 2
    obrigatorio: bool = True
    calcular: Callable[[dict[str, Any]], str] | None = None   # só para CALCULADO
    ajuda: str = ""            # explicação curta no ícone de ajuda ao lado do rótulo
    figura: str = ""           # ilustração da ajuda (nome em estructo_ui/ajuda/, sem extensão)
    botoes: tuple[tuple[str, str, str], ...] = ()   # (ação, ícone, dica) ao lado do campo
    em_bloco: Callable[[Sequence[dict[str, Any]]], Sequence[str]] | None = None      # MT.1: `calcular` de muitos objetos numa leitura só

    def __post_init__(self) -> None:
        if self.tipo not in (TEXTO, NUMERO, ESCOLHA, CALCULADO):
            raise ValueError(f"tipo de propriedade desconhecido: {self.tipo}")
        if self.tipo == NUMERO and not self.grandeza:
            raise ValueError(f"{self.chave}: propriedade numérica precisa de grandeza")
        if self.tipo == ESCOLHA and not self.opcoes:
            raise ValueError(f"{self.chave}: escolha sem opções")
        if self.tipo == CALCULADO and self.calcular is None:
            raise ValueError(f"{self.chave}: calculado sem função")

    @property
    def editavel(self) -> bool:
        return self.tipo != CALCULADO


@dataclass(frozen=True)
class DescricaoObjeto:
    tipo: str
    icone: str
    propriedades: tuple[Propriedade, ...] = field(default_factory=tuple)

    def grupos(self) -> list[str]:
        vistos: list[str] = []
        for p in self.propriedades:
            if p.grupo not in vistos:
                vistos.append(p.grupo)
        return vistos

    def do_grupo(self, grupo: str) -> list[Propriedade]:
        return [p for p in self.propriedades if p.grupo == grupo]


class _Misto:
    def __repr__(self) -> str:
        return "VALOR_MISTO"


VALOR_MISTO = _Misto()


def valores_comuns(descricao: DescricaoObjeto, objetos: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Valor de cada propriedade numa seleção: o comum a todos ou VALOR_MISTO."""
    if not objetos:
        return {}
    resultado: dict[str, Any] = {}
    for p in descricao.propriedades:
        if p.tipo == CALCULADO:
            textos = {p.calcular(o) for o in objetos} if p.em_bloco is None else set(p.em_bloco(objetos))
            resultado[p.chave] = textos.pop() if len(textos) == 1 else VALOR_MISTO
            continue
        valores = [o.get(p.chave) for o in objetos]
        resultado[p.chave] = valores[0] if all(v == valores[0] for v in valores) else VALOR_MISTO
    return resultado


# --- IU.TM1: seleção de tipos diferentes -----------------------------------------------------------------------------
# Propriedades de mesmo nome e mesmo sentido em tipos diferentes, com rótulos próprios em cada um: chave → rótulo na
# seleção mista e os tipos em que valem juntas. Fora daqui, só é comum a propriedade de rótulo igual (a «Altura» do
# furo não é a «h1» da sapata, embora as duas se chamem `altura` no modelo).
EQUIVALENTES: dict[str, tuple[str, frozenset[str]]] = {
    "b": ("Largura b", frozenset({"Pilar", "Viga", "Viga alavanca"})),
    "h": ("Altura h", frozenset({"Pilar", "Viga", "Viga alavanca"})),
    "angulo": ("Giro da seção", frozenset({"Pilar", "Barra metálica"})),
    "espessura": ("Espessura (h)", frozenset({"Laje", "Rampa", "Escada", "Parede de concreto"})),
    "integrado": ("Integrado ao pórtico", frozenset({"Muro", "Cortina de estacas"})),
    "sobrecarga": ("q (sobrecarga no terreno)", frozenset({"Muro", "Cortina de estacas", "Piscina", "Reservatório"})),
    "tensao_admissivel": ("σadm do solo de fundação",
                          frozenset({"Muro", "Sapata", "Tubulão", "Piscina", "Reservatório"})),
    "nivel_inicio_pavimento": ("Pé: pavimento", frozenset({"Escada", "Rampa"})),
    "nivel_inicio_desnivel": ("Pé: desnível", frozenset({"Escada", "Rampa"})),
    "nivel_fim_pavimento": ("Topo: pavimento", frozenset({"Escada", "Rampa"})),
    "nivel_fim_desnivel": ("Topo: desnível", frozenset({"Escada", "Rampa"})),
}
# O que é de cada peça (o título e o lugar): nunca comum a tipos diferentes nem guardado num conjunto
DA_PECA = frozenset({"nome", "titulo", "x", "y", "vertices", "texto", "ocorrencia", "escopo", "predefinida",
                     *(f"{ponta}_{k}" for ponta in ("inicio", "fim") for k in range(3))})
# Listas que cada tipo mostra só em parte (os perfis das séries em uso na seleção): na mista, a união
_LISTAS_PARCIAIS = frozenset({"perfil"})


def descricao_comum(descricoes: Sequence[DescricaoObjeto]) -> DescricaoObjeto:
    """As propriedades que todos os tipos têm, na ordem do primeiro: mesmo tipo de dado, mesma grandeza e mesmo
    sentido, com os limites mais apertados e só as opções que servem a todos."""
    primeira, outras = descricoes[0], descricoes[1:]
    tipos = {d.tipo for d in descricoes}
    mapas = [{p.chave: p for p in d.propriedades} for d in outras]
    comuns = []
    for p in primeira.propriedades:
        irmas = [p, *(m[p.chave] for m in mapas if p.chave in m)]
        if len(irmas) != len(descricoes) or not p.editavel or (p.chave in DA_PECA and p.chave != "ocorrencia"):
            continue
        if any((q.tipo, q.grandeza) != (p.tipo, p.grandeza) for q in irmas):
            continue
        rotulo = p.rotulo
        if any(q.rotulo != rotulo for q in irmas):
            rotulo, valem = EQUIVALENTES.get(p.chave, ("", frozenset()))
            if not tipos <= valem:
                continue
        campos: dict[str, Any] = {"rotulo": rotulo, "botoes": ()}
        if len({q.ajuda for q in irmas}) > 1:
            campos.update(ajuda="", figura="")
        if p.tipo == ESCOLHA:
            if p.chave in _LISTAS_PARCIAIS:
                opcoes = tuple(dict.fromkeys(o for q in irmas for o in q.opcoes))
            else:
                dados = [[(type(d), d) for _r, d in q.opcoes] for q in irmas[1:]]
                opcoes = tuple((r, d) for r, d in p.opcoes if all((type(d), d) in x for x in dados))
            if len(opcoes) < 2:
                continue
            campos["opcoes"] = opcoes
        elif p.tipo == NUMERO:
            minimos = [q.minimo for q in irmas if q.minimo is not None]
            maximos = [q.maximo for q in irmas if q.maximo is not None]
            minimo = max(minimos) if minimos else None
            campos.update(minimo=minimo, maximo=min(maximos) if maximos else None,
                          minimo_inclusivo=all(q.minimo_inclusivo for q in irmas if q.minimo == minimo),
                          casas=max(q.casas for q in irmas), obrigatorio=any(q.obrigatorio for q in irmas))
        else:
            campos["obrigatorio"] = any(q.obrigatorio for q in irmas)
        comuns.append(replace(p, **campos))
    return DescricaoObjeto("Elementos", primeira.icone, tuple(comuns))
