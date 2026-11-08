"""Plano de processamento (D.2P, pedidos PRC-01 e PRC-03 de 07/11/2026). Sem Qt e sem cálculo.

Processar mostra antes o plano: o que está desatualizado, por quê e o que rodaria (PLANEJAMENTO 8.3). A execução
entra nos gates de análise (G05 em diante); aqui só se monta e se testa o plano.

- Processamento global por grupos (PRC-01): planta de fôrmas, grelhas, pórtico espacial, lajes, vigas, pilares,
  fundações, escadas, incêndio, estruturas metálicas mistas e outros; atalhos "somente esforços" e "esforços e
  armaduras".
- Processamento do pavimento (PRC-02/03): roda os elementos de uma planta com os esforços do último global,
  **exceto** quando a planta de fôrmas de qualquer pavimento mudou depois dele (ou nunca houve global): aí o
  global é obrigatório.
- "Planta de fôrmas mudou" é comparado pela assinatura da geometria (cotas e alturas das plantas, posição e seção
  dos pilares, seção e posição das vigas), gravada a cada global. Nomes não entram; qualquer outro dado geométrico
  entra (hipótese conservadora até o rastreio de dependências do G01).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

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


def assinatura_formas(edificio, pavimento) -> str:
    """Geometria da planta de fôrmas de um pavimento: a própria planta, as vigas dela e os pilares que têm lance
    nela (ou nascem e morrem nela). Muda quando a forma muda; não muda com nomes."""
    vigas = sorted((v.id, v.alinhamento, v.b, v.h, v.dfs, v.excentricidade) for v in pavimento.vigas)
    pilares = []
    for p in edificio.pilares:
        lance = p.lance(pavimento.id)
        if lance is None and pavimento.id not in (p.nasce_pavimento_id, p.morre_pavimento_id):
            continue
        pilares.append((p.id, p.x, p.y, p.angulo, p.forma, p.insercao, p.revestimento, p.nasce_em,
                        p.nasce_pavimento_id, p.morre_pavimento_id, p.desnivel_topo, p.rebaixo_base,
                        (lance.b, lance.h) if lance else None))
    return _resumo([pavimento.cota, pavimento.altura, pavimento.repeticoes, pavimento.tipo, vigas, sorted(pilares)])


def assinaturas(edificio) -> dict[str, str]:
    return {p.id: assinatura_formas(edificio, p) for p in edificio.pavimentos}


def plantas_alteradas(edificio, registro: RegistroProcessamento) -> list[str]:
    """Ids das plantas cuja forma mudou depois do último global (inclui plantas novas e removidas)."""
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
    folhas_a_atualizar: int = 0           # folhas emitidas que passam a "Atualizar" (PRC-04, G11)

    @property
    def roda(self) -> list[str]:
        return [i.chave for i in self.itens if i.situacao == RODA]

    @property
    def pode_rodar(self) -> bool:
        return not self.bloqueio and bool(self.roda)


def montar_plano(edificio, registro: RegistroProcessamento, escopo: str = GLOBAL, grupos=CHAVES,
                 pavimento_id: str = "") -> Plano:
    alteradas = tuple(plantas_alteradas(edificio, registro)) if registro.existe else ()
    folhas = sum(1 for f in edificio.folhas if f.status == EMITIDA) if alteradas else 0
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    if not registro.existe:
        motivo_global = "nunca processado"
    elif alteradas:
        lista = ", ".join(nomes.get(k, "planta removida") for k in alteradas)
        motivo_global = f"planta de fôrmas alterada ({lista})"
    else:
        motivo_global = "dependências ainda não rastreadas (G01): roda de novo por segurança"
    if escopo == GLOBAL:
        itens = tuple(ItemPlano(c, RODA, motivo_global) if c in grupos else ItemPlano(c, FORA, "")
                      for c in CHAVES)
        return Plano(GLOBAL, itens, "" if any(c in grupos for c in CHAVES) else "Escolha ao menos um grupo.",
                     alteradas, folhas)
    # PRC-03: o pavimento isolado usa os esforços do global; sem global atual, fica bloqueado
    if pavimento_id not in nomes:
        bloqueio = "Escolha a planta a processar."
    elif not registro.existe:
        bloqueio = "Nunca houve processamento global: ele é obrigatório antes do processamento do pavimento."
    elif alteradas:
        bloqueio = ("A planta de fôrmas mudou depois do último processamento global; o global é obrigatório "
                    "para atualizar os esforços.")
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
    return Plano(PAVIMENTO, itens, bloqueio, alteradas, folhas)
