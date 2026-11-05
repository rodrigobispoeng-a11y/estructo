"""Coeficiente de redução das cargas variáveis por ocorrência de pavimento (C.13.1). Sem Qt.

Só o coeficiente: nenhuma carga é reduzida aqui (as cargas por pavimento ainda não existem).
Regra: NBR 6120 (edição 2019 a conferir; modelo NBR 6120:1980 2.2.1.8), DUVIDAS D-12.

Convenções e HIPÓTESES CONSERVADORAS (D-12):
- O elemento é o lance de pilar logo abaixo da ocorrência pedida (ou a fundação, se a ocorrência
  for a Fundação). Atuam sobre ele a própria ocorrência e todas as de cima.
- Ocorrências de tipo Fundação não são pisos (não contam nem reduzem).
- Pisos excluídos (tipo em `tipos_excluidos` ou pavimento em `pavimentos_excluidos`) não têm a
  carga reduzida e não contam.
- Contam só os pisos do primeiro conjunto contínuo de pisos não excluídos, a partir do elemento
  para cima; um piso excluído encerra o conjunto. Os pisos acima dele ficam sem redução. É a
  leitura conservadora de "conjuntos de pisos adjacentes de mesmo uso" (fontes secundárias da
  2019), já que o modelo ainda não guarda o uso de cada piso.
- n = número de pisos desse conjunto; percentual pela tabela do edifício
  (`estructo.normas.reducao_6120.percentual_por_pisos`), só se a redução estiver ativada.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo import TIPO_FUNDACAO, Edificio
from estructo.normas.reducao_6120 import (
    ORIGEM_DESATIVADA, ReducaoInvalida, multiplicador, percentual_por_pisos,
)


@dataclass(frozen=True)
class ReducaoOcorrencia:
    """Redução aplicável ao pilar logo abaixo de uma ocorrência (ou à fundação)."""
    pavimento_id: str
    indice: int                      # repetição (1..n) da ocorrência
    nome: str                        # nome da ocorrência (ex.: "Tipo 3")
    ativada: bool
    pisos_atuantes: tuple[str, ...]  # ocorrências que atuam sobre o elemento (sem Fundação), de baixo p/ cima
    excluidos: tuple[str, ...]       # dessas, as excluídas da redução
    contribuintes: tuple[str, ...]   # as que contam e têm a carga reduzida (primeiro conjunto contínuo)
    n_pisos: int                     # len(contribuintes)
    percentual: float                # %, 0 a 100, aplicado só às cargas dos contribuintes
    multiplicador: float             # α = 1 − percentual/100
    linha_pisos: int | None          # linha da tabela usada (pisos); None = nenhuma
    origem: str


def reducao_na_ocorrencia(edificio: Edificio, pavimento_id: str, indice: int = 1) -> ReducaoOcorrencia:
    """Pisos que contribuem e percentual de redução para o elemento sob a ocorrência `indice` do
    pavimento `pavimento_id`. ReducaoInvalida se a ocorrência não existe ou a tabela é inválida
    (só com a redução ativada)."""
    instancias = edificio.instancias()
    pos = next((k for k, i in enumerate(instancias)
                if i.pavimento_id == pavimento_id and i.indice == indice), None)
    if pos is None:
        raise ReducaoInvalida(f"ocorrência {indice!r} do pavimento {pavimento_id!r} não encontrada.")
    config = edificio.reducao_sobrecarga
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    tipos_excl = set(config.tipos_excluidos)
    pav_excl = set(config.pavimentos_excluidos)
    atuantes, excluidos, contribuintes = [], [], []
    conjunto_encerrado = False
    for inst in instancias[pos:]:
        tipo = tipos[inst.pavimento_id]
        if tipo == TIPO_FUNDACAO:
            continue
        atuantes.append(inst.nome)
        if tipo in tipos_excl or inst.pavimento_id in pav_excl:
            excluidos.append(inst.nome)
            if contribuintes:
                conjunto_encerrado = True
        elif not conjunto_encerrado:
            contribuintes.append(inst.nome)
    n = len(contribuintes)
    alvo = instancias[pos]
    if config.ativada is not True:
        percentual, linha, origem = 0.0, None, ORIGEM_DESATIVADA
    else:
        tabela = [(l.pisos, l.percentual) for l in config.tabela]
        percentual, linha = percentual_por_pisos(tabela, n)
        if linha is None:
            origem = ("tabela do edifício vazia: 0 %" if not tabela
                      else f"{n} piso(s), abaixo da primeira linha da tabela do edifício: 0 %")
        else:
            usada = next(l for l in config.tabela if l.pisos == linha)
            origem = f"{n} piso(s), linha de {linha} piso(s) da tabela do edifício: {usada.origem}"
    return ReducaoOcorrencia(pavimento_id, indice, alvo.nome, config.ativada is True, tuple(atuantes),
                             tuple(excluidos), tuple(contribuintes), n, percentual, multiplicador(percentual),
                             linha, origem)


def reducao_por_ocorrencia(edificio: Edificio) -> list[ReducaoOcorrencia]:
    """`reducao_na_ocorrencia` para todas as ocorrências, de baixo para cima (para a tela)."""
    return [reducao_na_ocorrencia(edificio, i.pavimento_id, i.indice) for i in edificio.instancias()]
