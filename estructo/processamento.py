"""Plano de processamento (D.2P, pedidos PRC-01 e PRC-03 de 07/11/2026). Sem Qt e sem cálculo.

Processar mostra antes o plano: o que está desatualizado, por quê e o que rodaria (PLANEJAMENTO 8.3). A execução
entra nos gates de análise (G05 em diante); aqui só se monta e se testa o plano.

- Processamento global por grupos (PRC-01): planta de fôrmas, grelhas, pórtico espacial, lajes, vigas, pilares,
  fundações, escadas, incêndio, estruturas metálicas mistas e outros; atalhos "somente esforços" e "esforços e
  armaduras".
- Processamento do pavimento (PRC-02/03): roda os elementos de uma planta com os esforços do último global,
  **exceto** quando a planta de fôrmas de qualquer pavimento mudou depois dele (ou nunca houve global): aí o
  global é obrigatório.
- "Planta de fôrmas mudou" é comparado por assinaturas gravadas a cada global: uma por planta (todos os dados da
  planta, das vigas dela e dos pilares que passam nela) e uma dos dados do edifício que entram nos esforços
  (materiais, modelo estrutural, corpos e juntas, vento, fundação, pilares existentes). Fica de fora só o que
  comprovadamente não muda esforço: nomes, ids, anotações, folhas, a opção "detalhar" e a justificativa de
  cobrimento. Hipótese conservadora (DUVIDAS D-16): o PRC-03 fala da forma, mas vínculos, materiais e o modelo
  também vencem os esforços do global (PLANEJAMENTO 8.3); o rastreio fino de dependências vem no G01.
- PRC-04: mudança no modelo torna desatualizadas todas as folhas, emitidas ou não; as emitidas passam a
  "Atualizar" (G11). O plano mostra as duas contagens.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from estructo.modelo.emissao import EMITIDA
from estructo.modelo.registro_processamento import RegistroProcessamento

GRUPOS = (
    ("formas", "Planta de fôrmas", "geometria, cargas e consistência das plantas"),
    ("grelhas", "Grelhas", "esforços das lajes e vigas em cada planta"),
    ("portico", "Pórtico espacial", "esforços globais, vento, estabilidade (γz, P-Δ)"),
    ("lajes", "Lajes", "dimensionamento e detalhamento das lajes"),
    ("vigas", "Vigas", "dimensionamento e detalhamento das vigas"),
    ("pilares", "Pilares", "dimensionamento e detalhamento dos pilares"),
    ("fundacoes", "Fundações", "sapatas, blocos e estacas"),
    ("escadas", "Escadas", "escadas e rampas"),
    ("incendio", "Incêndio", "verificação em situação de incêndio (NBR 15200)"),
    ("metalicas", "Estruturas metálicas mistas", "elementos mistos de aço e concreto"),
    ("outros", "Outros", "reservatórios, muros e demais elementos"),
)
CHAVES = tuple(c for c, _, _ in GRUPOS)
TITULO = {c: t for c, t, _ in GRUPOS}
SOMENTE_ESFORCOS = ("formas", "grelhas", "portico")
ESFORCOS_E_ARMADURAS = ("formas", "grelhas", "portico", "lajes", "vigas", "pilares", "fundacoes", "escadas")
ATALHOS = {"Somente esforços": SOMENTE_ESFORCOS, "Esforços e armaduras": ESFORCOS_E_ARMADURAS, "Tudo": CHAVES}
DO_PAVIMENTO = ("lajes", "vigas", "pilares")   # o que roda numa planta isolada, com os esforços do global

GLOBAL, PAVIMENTO = "global", "pavimento"
RODA, BLOQUEADO, FORA, SO_GLOBAL = "Roda", "Bloqueado", "Não escolhido", "Só no global"


# --- assinatura da planta de fôrmas ---------------------------------------------------------
def _resumo(dados) -> str:
    return hashlib.sha256(json.dumps(dados, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


EDIFICIO = "edificio"     # chave da assinatura dos dados do edifício (ids das plantas são uuid)
FORA_DA_ASSINATURA = {"nome", "detalhar", "anotacoes", "folhas", "processamento", "justificativa_cobrimento"}


def _sem(obj, *excluir) -> dict:
    """Dados do objeto sem o que não muda esforço (nomes, documentação) e sem as listas tratadas à parte."""
    fora = FORA_DA_ASSINATURA | set(excluir)
    return {k: v for k, v in asdict(obj).items() if k not in fora}


def assinatura_formas(edificio, pavimento) -> str:
    """Planta de fôrmas de um pavimento: a planta, as vigas dela e os pilares que passam nela (lance, nascimento ou
    morte). Muda com qualquer dado de cálculo; não muda com nomes."""
    vigas = sorted((_sem(v) for v in pavimento.vigas), key=lambda d: d["id"])
    pilares = sorted((_sem(p) for p in edificio.pilares
                      if p.lance(pavimento.id) is not None
                      or pavimento.id in (p.nasce_pavimento_id, p.morre_pavimento_id)), key=lambda d: d["id"])
    return _resumo([_sem(pavimento, "vigas"), vigas, pilares])


def assinatura_edificio(edificio) -> str:
    """Dados do edifício que entram nos esforços (materiais, modelo, corpos, juntas, vento, fundação) e o conjunto de
    pilares (um pilar sem lance em nenhuma planta também conta)."""
    dados = _sem(edificio, "pavimentos", "pilares", "id")
    for texto in ("origem_v0", "observacao"):    # textos do vento não mudam esforço
        dados["vento"].pop(texto, None)
    return _resumo([dados, sorted(p.id for p in edificio.pilares)])


def assinaturas(edificio) -> dict[str, str]:
    return {EDIFICIO: assinatura_edificio(edificio), **{p.id: assinatura_formas(edificio, p) for p in edificio.pavimentos}}


def plantas_alteradas(edificio, registro: RegistroProcessamento) -> list[str]:
    """Ids das plantas cuja forma mudou depois do último global (inclui plantas novas e removidas) e EDIFICIO
    quando mudaram os dados do edifício."""
    atuais = assinaturas(edificio)
    return sorted(k for k in set(atuais) | set(registro.formas) if atuais.get(k) != registro.formas.get(k))


def registrar_global(edificio, registro: RegistroProcessamento, revisao: int, data: str = "") -> None:
    """Grava o estado das fôrmas ao fim de um global concluído (chamado pela execução, no G05)."""
    registro.revisao, registro.data, registro.formas = revisao, data, assinaturas(edificio)


# --- plano ---------------------------------------------------------------------------------
@dataclass(frozen=True)
class ItemPlano:
    chave: str
    situacao: str      # RODA, BLOQUEADO, FORA ou SO_GLOBAL
    motivo: str

    @property
    def titulo(self) -> str:
        return TITULO[self.chave]


@dataclass(frozen=True)
class Plano:
    escopo: str
    itens: tuple[ItemPlano, ...]
    bloqueio: str = ""                    # vazio = pode rodar
    plantas_alteradas: tuple[str, ...] = ()
    folhas_desatualizadas: int = 0        # todas as folhas, emitidas ou não (PRC-04)
    folhas_a_atualizar: int = 0           # dessas, as emitidas, que passam a "Atualizar" (G11)

    @property
    def roda(self) -> list[str]:
        return [i.chave for i in self.itens if i.situacao == RODA]

    @property
    def pode_rodar(self) -> bool:
        return not self.bloqueio and bool(self.roda)


def montar_plano(edificio, registro: RegistroProcessamento, escopo: str = GLOBAL, grupos=CHAVES,
                 pavimento_id: str = "") -> Plano:
    alteradas = tuple(plantas_alteradas(edificio, registro)) if registro.existe else ()
    folhas = len(edificio.folhas) if alteradas else 0
    emitidas = sum(1 for f in edificio.folhas if f.status == EMITIDA) if alteradas else 0
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    rotulos = {**nomes, EDIFICIO: "dados do edifício"}
    if not registro.existe:
        motivo_global = "nunca processado"
    elif alteradas:
        lista = ", ".join(rotulos.get(k, "planta removida") for k in alteradas)
        motivo_global = f"modelo alterado ({lista})"
    else:
        motivo_global = "dependências ainda não rastreadas (G01): roda de novo por segurança"
    if escopo == GLOBAL:
        itens = tuple(ItemPlano(c, RODA, motivo_global) if c in grupos else ItemPlano(c, FORA, "")
                      for c in CHAVES)
        return Plano(GLOBAL, itens, "" if any(c in grupos for c in CHAVES) else "Escolha ao menos um grupo.",
                     alteradas, folhas, emitidas)
    # PRC-03: o pavimento isolado usa os esforços do global; sem global atual, fica bloqueado
    if pavimento_id not in nomes:
        bloqueio = "Escolha a planta a processar."
    elif not registro.existe:
        bloqueio = "Nunca houve processamento global: ele é obrigatório antes do processamento do pavimento."
    elif alteradas:
        bloqueio = ("O modelo (planta de fôrmas ou dados do edifício) mudou depois do último processamento "
                    "global; o global é obrigatório para atualizar os esforços.")
    else:
        bloqueio = ""
    itens = tuple(
        ItemPlano(c, SO_GLOBAL, "") if c not in DO_PAVIMENTO
        else ItemPlano(c, BLOQUEADO, "global obrigatório antes (PRC-03)") if bloqueio and c in grupos
        else ItemPlano(c, RODA, f"{nomes[pavimento_id]}, com os esforços do último global") if c in grupos
        else ItemPlano(c, FORA, "")
        for c in CHAVES)
    if not bloqueio and not any(c in grupos for c in DO_PAVIMENTO):
        bloqueio = "Escolha lajes, vigas ou pilares."
    return Plano(PAVIMENTO, itens, bloqueio, alteradas, folhas, emitidas)
