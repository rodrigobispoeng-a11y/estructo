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
  (materiais, modelo estrutural, corpos e juntas, vento, fundação, pilares existentes, nomes) e dos critérios
  do projeto. Decisão do Eng. Rodrigo em 08/11/2026 (DUVIDAS D-16): qualquer alteração que possa mudar as
  considerações dos esforços obriga o global, inclusive o nome do edifício, pavimentos novos, pilares novos e
  critérios. Fica de fora só a documentação (anotações, folhas) e o próprio registro do processamento.
- SF.7 (23/12/2026): o fim do global grava o registro (`execucao_global.registrar`), com os grupos processados por
  inteiro.
- G.9 (23/12/2026): o pavimento isolado processa e detalha as lajes, as vigas e os pilares dele com os esforços do global.
- PRC-04: mudança no modelo torna desatualizadas todas as folhas, emitidas ou não; as emitidas passam a
  "Atualizar" (G11). O plano mostra as duas contagens.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import asdict, dataclass

from estructo.modelo.emissao import ATUALIZAR, EMITIDA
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
    ("metalicas", "Estruturas metálicas", "verificação dos perfis de aço (NBR 8800 e NBR 14762)"),
    ("outros", "Outros", "reservatórios, muros e demais elementos"),
)
CHAVES = tuple(c for c, _, _ in GRUPOS)
TITULO = {c: t for c, t, _ in GRUPOS}
SOMENTE_ESFORCOS = ("formas", "grelhas", "portico")
ESFORCOS_E_ARMADURAS = ("formas", "grelhas", "portico", "lajes", "vigas", "pilares", "fundacoes", "escadas")
ATALHOS = {"Somente esforços": SOMENTE_ESFORCOS, "Esforços e armaduras": ESFORCOS_E_ARMADURAS, "Tudo": CHAVES}
DO_PAVIMENTO = ("lajes", "vigas", "pilares")   # o que roda numa planta isolada, com os esforços do global

SEM_EXECUCAO = ("outros",)   # grupos do plano que o global ainda não calcula

METALICAS = "metalicas"   # MET.21: com os esforços do pórtico; refeita a cada global
INCENDIO = "incendio"     # INC.3: lê o TRRF do projeto, fora das assinaturas do edifício; refeita a cada global

GLOBAL, PAVIMENTO = "global", "pavimento"
RODA, BLOQUEADO, FORA, SO_GLOBAL = "Roda", "Bloqueado", "Não escolhido", "Só no global"


# --- assinatura da planta de fôrmas ---------------------------------------------------------
def _resumo(dados) -> str:
    return hashlib.sha256(json.dumps(dados, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


EDIFICIO = "edificio"     # chave da assinatura dos dados do edifício (ids das plantas são uuid)
FORA_DA_ASSINATURA = {"anotacoes", "modelos_ifc", "vistas_salvas", "grupos_3d", "caixas_corte", "vistas_trabalho", "vistas_desenho", "conjuntos_metalicos", "catalogo_steel_deck", "detalhamentos_metalicos", "chapas_metalicas", "parafusos_metalicos", "soldas_metalicas", "ligacoes_metalicas", "ligacoes_projeto", "numeracao_metalica", "organizacao_metalica", "casos_ignorados", "folhas", "documentos", "vistas_folha", "processamento", "cortes", "desenhos", "eixos", "grupos_titulos", "cotagens", "perfis_cabos",
                      "esquema_plotagem", "config_dwg", "estilos_anotacao", "variante_de", "variante",
                      "estilos_plotagem", "hachuras", "ponte_tekla", "armaduras_guardadas"}   # só documentação e desenho (D-16)
# Campos de desenho guardados nos elementos (posição de título movida no grip, J.1g): também ficam fora das
# assinaturas do modelo (D-16) e do hash das revisões; as duas usam este mesmo conjunto.
CAMPOS_DE_DESENHO = {"deslocamento_titulo", "deslocamento_dimensao", "marcas_nivel", "cortes", "desenhos",
                     "deslocamento_titulo_nascimento",     # 21/11/2026 23h37: título junto do rótulo da fundação
                     "chamada",
                     "sigla",        # EO.5: a sigla do pavimento no código da folha
                     "grupo_perfil",  # MET.21h: só organiza a edição; o que o grupo muda está nas próprias peças
                     "volumetria"}   # volumetria (N.1, PLANEJAMENTO 15.4): sólidos sem caráter estrutural, fora do cálculo
# chamada: a linha até o título do furo em viga (J.3b)    # cortes (J.1c); desenhos: textos e símbolos (J.3h)


def sem_desenho(dados: dict) -> dict:
    """Dados de um elemento sem os campos de desenho, também nas exceções do pavimento-tipo."""
    # PRE.4: a marca «moldada no local», a seção e o dente da peça no padrão saem, para as assinaturas e os hashes já
    # gravados continuarem valendo
    from estructo.modelo.elementos import VIGA_PECA
    dados = {k: v for k, v in dados.items()
             if k not in CAMPOS_DE_DESENHO and not (k == "moldada_no_local" and v is False)
             and not (k in VIGA_PECA and v == VIGA_PECA[k])
             and not (k in ("calice_interface", "calice_parede") and not v)       # PRE.14
             and not (k in ("perfil", "regiao") and v == "")      # MET.20b e PRE.9
             and not (k in ("cargas_3d", "flambagem", "semirrigidas") and not v)     # MET.35, MET.35d e MET.43
             and not (k == "bordas_livres" and not v)             # D-4284
             and not (k == "contraflecha" and not v)              # AS.9l
             and not (k == "consolos" and not v)}                 # P.12e1c: a planta sem consolo, como antes dele
    if isinstance(dados.get("lances"), list):                      # MET.20b: o lance de concreto, como antes do perfil
        dados["lances"] = [{k: v for k, v in x.items() if k not in ("perfil", "flambagem") or v} if isinstance(x, dict) else x
                           for x in dados["lances"]]
    if isinstance(dados.get("excecoes"), dict):
        dados["excecoes"] = {k: ({c: x for c, x in v.items() if c not in CAMPOS_DE_DESENHO} if isinstance(v, dict) else v)
                             for k, v in dados["excecoes"].items()}
    return dados


def _sem(obj, *excluir) -> dict:
    """Dados do objeto sem a documentação e sem as listas tratadas à parte. GD.10b (14/12/2026): só os campos que
    ficam passam pelo `asdict` (o do edifício inteiro copiava os documentos e as folhas para depois tirá-los: ~1 s na
    OBRA-3); o mesmo dicionário de antes."""
    fora = FORA_DA_ASSINATURA | set(excluir)
    interno = getattr(dataclasses, "_asdict_inner", None)
    if interno is None or not dataclasses.is_dataclass(obj) or isinstance(obj, type):
        return sem_desenho({k: v for k, v in asdict(obj).items() if k not in fora})
    return sem_desenho({f.name: interno(getattr(obj, f.name), dict) for f in dataclasses.fields(obj)
                        if f.name not in fora})


def assinatura_formas(edificio, pavimento, fora=()) -> str:
    """Planta de fôrmas de um pavimento: a planta, as vigas dela e os pilares que passam nela (lance, nascimento ou
    morte). Muda com qualquer dado, inclusive nomes (D-16). `fora`: campos do pavimento (listas) tomados como vazios
    (`FORA_DA_ANALISE` em `assinaturas_da_analise`): a planta sem eles tem a mesma assinatura das duas formas."""
    vigas = sorted((_sem(v) for v in pavimento.vigas), key=lambda d: d["id"])
    pilares = sorted((_sem(p) for p in edificio.pilares
                      if p.lance(pavimento.id) is not None
                      or pavimento.id in (p.nasce_pavimento_id, p.morre_pavimento_id)), key=lambda d: d["id"])
    planta = _sem(pavimento, "vigas", *fora)
    for campo in fora:
        if hasattr(pavimento, campo) and campo != "consolos":
            planta[campo] = []
    if "consolos" in fora:
        planta.pop("consolos", None)
    elif planta.get("consolos"):                         # P.12e1c: com as medidas, que ficam na família do edifício
        from estructo.modelo.consolos import sem_pino_padrao
        usadas = {c["familia_id"] for c in planta["consolos"]}
        planta["consolos"] = [[{k: v for k, v in c.items() if k != "revisao"} for c in planta["consolos"]],
                              [sem_pino_padrao(asdict(f)) for f in edificio.familias_consolo if f.id in usadas]]
    for lista in ("lajes", "aberturas", "furos_viga"):   # revisão J.1j M1: o título da laje (grip) também é só desenho
        if isinstance(planta.get(lista), list):
            planta[lista] = [sem_desenho(x) if isinstance(x, dict) else x for x in planta[lista]]
    if isinstance(planta.get("furos_viga"), list):      # J.3b: a contagem de revisões do furo não é conteúdo
        planta["furos_viga"] = [{k: v for k, v in x.items() if k != "revisao"} if isinstance(x, dict) else x
                                for x in planta["furos_viga"]]
    if edificio.conjuntos_metalicos:       # AS.9f: só quando há, para as gravadas valerem
        from estructo.modelo.cargas_steel_deck import assinatura
        if do_deck := assinatura(edificio, pavimento.id):
            planta["cargas_steel_deck"] = do_deck
    return _resumo([planta, vigas, pilares])


def sem_opcoes_de_desenho(edificio):
    """SF.5: o edifício com as opções da planta de cargas (`planta_cargas`: casos escolhidos, escala) no padrão: são da
    tabela desenhada, e trocá-las não muda esforço nenhum. Cópia rasa só quando há o que tirar; vazias, e não fora, para
    as assinaturas já gravadas continuarem valendo."""
    if not getattr(edificio, "planta_cargas", None):
        return edificio
    import copy
    leve = copy.copy(edificio)
    leve.planta_cargas = {}
    return leve


def assinatura_edificio(edificio, criterios=()) -> str:
    """Dados do edifício (materiais, modelo, corpos, juntas, vento, fundação, nome), o conjunto de pilares (um pilar
    sem lance em nenhuma planta também conta) e os critérios do projeto (D-16)."""
    from estructo.modelo.pre_moldado import criterios_lidos, sem_dados_inativos
    dados = sem_dados_inativos(_sem(sem_opcoes_de_desenho(edificio), "pavimentos", "pilares", "familias_consolo", "id"))
    if edificio.conjuntos_metalicos:                       # AS.9f: a laje de steel deck nas barras metálicas
        from estructo.modelo.cargas_steel_deck import assinatura
        if do_deck := assinatura(edificio):
            dados["cargas_steel_deck"] = do_deck
        from estructo.modelo.cargas_da_calha import assinatura as das_calhas
        if calhas := das_calhas(edificio):                 # AS.9p
            dados["cargas_da_calha"] = calhas
        from estructo.modelo.vigas_mistas import assinatura as das_mistas
        if mistas := das_mistas(edificio):                 # AS.9g
            dados["vigas_mistas"] = mistas
    crit = sorted((asdict(c) for c in criterios_lidos(edificio, criterios)), key=lambda d: d["id"])
    from estructo.cargas.guarda_corpos import lidas_pelo_calculo
    macros = lidas_pelo_calculo(edificio)                                # AS.5: só a escada e o guarda-corpo de aço
    return _resumo([dados, sorted(p.id for p in edificio.pilares), crit, *([macros] if macros else [])])


def assinaturas(edificio, criterios=()) -> dict[str, str]:
    return {EDIFICIO: assinatura_edificio(edificio, criterios),
            **{p.id: assinatura_formas(edificio, p) for p in edificio.pavimentos}}


# RR.12 (15/12/2026, pedido do Eng. Rodrigo: «casos em que ainda seja pedido atualização de grelha, esforços, etc, mesmo
# com processamento global feito ... sem mudanças no modelador»): campos do pavimento que a grelha, o pórtico e as vigas
# não leem. Os cabos em planta das lajes protendidas (`cabos_laje`, LP.5) saem do «Gerar detalhamento» (GD.2), depois
# do global; só o desenho dos cabos e a punção (D-1236, colapso progressivo) os leem. A grelha e o pórtico tomam a
# protensão das RPUs, que continuam nas assinaturas. Medido na OBRA-3: o Gerar só acrescenta cabos_laje (02-SUPERIOR e
# 03-COBERTURA), e a planta de cargas resolvia 5 grelhas (49 s) e o visualizador o pórtico (18 s) logo depois dele, o
# processamento do pavimento ficava bloqueado («global obrigatório», PRC-03) e o 2º global refazia tudo. A punção
# fica a favor da segurança até o pavimento ser processado de novo: sem os cabos, σcp = 0 (já o padrão, D-2240) e o
# colapso progressivo sem a ajuda deles (19.5.4).
# FA.3 (Eng. Rodrigo, 17/12/2026 8h40 Cuiabá: «por que recalcular a grelha para inserir um simples furo em viga?»): o
# furo em viga (J.3b) só entra na verificação da viga (13.2.5.1, `vigas.entrada`, no processamento do pavimento); nem a
# grelha nem o pórtico o leem (oráculo em tests/test_furo_viga_fora_da_analise_fa3.py).
# P.12e1c: o consolo lançado ainda não entra na grelha nem no pórtico (PRE.6); muda a fôrma e o detalhamento.
FORA_DA_ANALISE = ("cabos_laje", "furos_viga", "consolos")


def assinaturas_da_analise(edificio, criterios=()) -> dict[str, str]:
    """As `assinaturas` sem os campos que a grelha, o pórtico e as vigas não leem (`FORA_DA_ANALISE`): servem às
    grelhas e ao pórtico guardados do último global (iguais = o mesmo resultado), ao plano do global (plantas
    alteradas, PRC-03), às memórias guardadas com o projeto (D-1040) e ao aviso da RPU mudada depois do global
    (D-1990). Os cabos contam como lista vazia: a planta sem cabos tem a mesma assinatura das `assinaturas`."""
    return {EDIFICIO: assinatura_edificio(edificio, criterios),
            **{p.id: assinatura_formas(edificio, p, FORA_DA_ANALISE) for p in edificio.pavimentos}}


def plantas_alteradas(edificio, registro: RegistroProcessamento, criterios=(),
                      da_analise: dict | None = None) -> list[str]:
    """Ids das plantas cuja forma mudou depois do último global (inclui plantas novas e removidas) e EDIFICIO
    quando mudaram os dados do edifício ou os critérios. RR.12: pelas assinaturas da análise (os cabos em planta que o
    «Gerar detalhamento» gera não pedem o global de novo nem bloqueiam o processamento do pavimento: os esforços não
    mudam com eles; a punção do pavimento, que os lê, se refaz no processamento dele). O registro gravado antes do
    RR.12 tem as assinaturas completas, iguais às da análise nas plantas que ainda não tinham cabos."""
    atuais = da_analise or assinaturas_da_analise(edificio, criterios)
    diferentes = [k for k in set(atuais) | set(registro.formas) if atuais.get(k) != registro.formas.get(k)]
    if diferentes:
        # FA.3: o registro gravado antes de um campo entrar em FORA_DA_ANALISE (o furo em viga) tem a assinatura
        # completa da planta; igual à completa de agora, a planta não mudou
        completas = {p.id: assinatura_formas(edificio, p) for p in edificio.pavimentos if p.id in diferentes}
        diferentes = [k for k in diferentes if k not in completas or completas[k] != registro.formas.get(k)]
    return sorted(diferentes)


def assinatura_do_detalhamento(edificio, criterios=(), da_analise: dict | None = None) -> str:
    """SF.7: o modelo que o dimensionamento e o detalhamento leem: o da análise mais o furo em viga (13.2.5.1), que não
    pede outra grelha (FA.3) mas muda a viga. Os cabos em planta ficam fora: o «Gerar detalhamento» os acrescenta
    depois do global. `da_analise`: as `assinaturas_da_analise` já calculadas."""
    partes = dict(da_analise or assinaturas_da_analise(edificio, criterios))
    fora = tuple(c for c in FORA_DA_ANALISE if c not in ("furos_viga", "consolos"))
    for p in edificio.pavimentos:
        if p.furos_viga or p.consolos:
            partes[p.id] = assinatura_formas(edificio, p, fora)
    return _resumo(partes)


def registrar_global(edificio, registro: RegistroProcessamento, revisao: int, data: str = "", criterios=(),
                     grupos=CHAVES, refazer=(), da_analise: dict | None = None) -> bool:
    """Grava o estado das fôrmas ao fim de um global concluído. `grupos`: os processados por inteiro (SF.7);
    `refazer`: os que falharam nesta rodada. Os outros ficam com a assinatura que tinham. Devolve se o registro mudou
    (fora a data e a revisão)."""
    formas = dict(da_analise or assinaturas_da_analise(edificio, criterios))
    detalhada = assinatura_do_detalhamento(edificio, criterios, formas)
    feitos = {c: s for c, s in registro.grupos.items() if c not in refazer} | {c: detalhada for c in grupos}
    mudou = not registro.existe or registro.formas != formas or registro.grupos != feitos
    registro.revisao, registro.data, registro.formas, registro.grupos = revisao, data, formas, feitos
    return mudou


def esquecer_detalhamento(registro: RegistroProcessamento) -> bool:
    """SF.7: os detalhes do global saíram ou voltaram atrás (limpeza, Ctrl+Z): só os esforços continuam em dia."""
    antes = registro.grupos
    registro.grupos = {c: s for c, s in antes.items() if c in SOMENTE_ESFORCOS}
    return registro.grupos != antes


def grupos_em_dia(edificio, registro: RegistroProcessamento, criterios=(), da_analise: dict | None = None) -> set[str]:
    """SF.7: os grupos processados por inteiro com o modelo de agora."""
    if not registro.existe or not registro.grupos:
        return set()
    atual = assinatura_do_detalhamento(edificio, criterios, da_analise)
    return {c for c, s in registro.grupos.items() if s == atual}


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
                 pavimento_id: str = "", criterios=(), da_analise: dict | None = None, trrf: int | None = None) -> Plano:
    """`da_analise`: as `assinaturas_da_analise` do modelo de agora já calculadas (a janela, modal, as faz uma vez).
    `trrf`: o tempo a verificar em incêndio (`execucao_global.trrf_do_projeto`); 0 avisa que o passo não roda."""
    if registro.existe and da_analise is None:
        da_analise = assinaturas_da_analise(edificio, criterios)
    alteradas = tuple(plantas_alteradas(edificio, registro, criterios, da_analise)) if registro.existe else ()
    folhas = len(edificio.folhas) if alteradas else 0
    # emitidas que passam (ou já passaram, pela invalidação do H.4b) a "Atualizar"
    emitidas = sum(1 for f in edificio.folhas if f.status in (EMITIDA, ATUALIZAR)) if alteradas else 0
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    rotulos = {**nomes, EDIFICIO: "dados do edifício"}
    em_dia = grupos_em_dia(edificio, registro, criterios, da_analise) if escopo == GLOBAL and not alteradas else set()
    if not registro.existe:
        motivo_global = "nunca processado"
    elif alteradas:
        lista = ", ".join(rotulos.get(k, "planta removida") for k in alteradas)
        motivo_global = f"modelo alterado ({lista})"
    else:
        motivo_global = ""

    from estructo.modelo.barras_de_aco import barras_do_edificio
    tem_aco = bool(barras_do_edificio(edificio))

    def motivo(chave: str) -> str:
        if chave == INCENDIO and trrf == 0:
            return "sem TRRF a verificar (Projeto › Incêndio)"
        if motivo_global:
            return motivo_global
        if chave == METALICAS and not tem_aco:
            return "sem barra em perfil de aço"
        if chave in SEM_EXECUCAO:
            return "ainda sem execução"
        if chave in (INCENDIO, METALICAS):
            return "refeita a cada processamento"
        if chave in em_dia:
            return "em dia" + (f" (processado em {registro.data})" if registro.data else "")
        return "falta o detalhamento com o modelo de agora"

    if escopo == GLOBAL:
        itens = tuple(ItemPlano(c, RODA, motivo(c)) if c in grupos else ItemPlano(c, FORA, "")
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
        else ItemPlano(c, RODA, f"{nomes[pavimento_id]}, com os esforços do último global"
                       + ("; os que passam por ele, na prumada inteira" if c == "pilares" else "")) if c in grupos
        else ItemPlano(c, FORA, "")
        for c in CHAVES)
    if not bloqueio and not any(c in grupos for c in DO_PAVIMENTO):
        bloqueio = "Escolha lajes, vigas ou pilares."
    return Plano(PAVIMENTO, itens, bloqueio, alteradas, folhas, emitidas)
