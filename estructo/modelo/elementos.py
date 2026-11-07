"""Dados de pilares e vigas (D.2K, pedidos MOD-10 e MOD-11 de 07/11/2026). Sem Qt e sem cálculo.

Só o que o usuário define no painel Propriedades: seção por planta, onde o pilar nasce e morre,
como trabalha, vínculos, detalhamento e os dados de modelo da viga. Nenhum valor aqui é resultado
de engenharia; os critérios que dependem da norma ficam "conforme critérios" (None) até o motor.

Unidades internas do ADR-0001: m, rad, MPa, kN/m (mola de translação), kN·m/rad (mola de rotação).
O pilar pertence ao edifício e tem uma seção por planta (lance) entre a planta em que nasce e a
planta em que morre. A viga pertence à planta (pavimento), como no TQS.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Any


def _novo_id() -> str:
    return str(uuid.uuid4())


FORMAS_PILAR = ("Retangular", "Em L", "Em U", "Circular", "Poligonal", "Perfil")
INSERCOES_PILAR = ("Centro", "Canto 1", "Canto 2", "Canto 3", "Canto 4")
APOIOS_PILAR = ("Fundação ou solo", "Viga", "Pilar, bloco, sapata ou tubulão", "Laje")
TRABALHO_PILAR = ("Compressão", "Tração e compressão", "Compatibilização", "Só tração (tirante)",
                  "Só compressão (escora)")
VINCULOS_PILAR = ("Conforme critérios", "Articulado contínuo", "Articulado independente", "Elástico contínuo",
                  "Elástico independente")
PILAR_PAREDE = ("Não", "Inércia à torção não calculada", "Inércia à torção aproximada", "Discretizado")
NAO_LINEARIDADE_PILAR = ("Pilar", "Parede não fissurada", "Parede fissurada")
AMBIENTES = ("Normal", "Solo")
ESCOPOS_SECAO = ("todas", "atual")    # todas as plantas com a mesma seção ou só a planta atual

ALINHAMENTOS_VIGA = ("Eixo", "Face inferior", "Face superior")
MESA_COLABORANTE = ("Padrão da norma", "Máxima", "Fixa")
TRABALHO_VIGA = ("Viga", "Tirante", "Escora")
TRANSICAO_VIGA = ("Pela geometria", "Sempre", "Nunca")
DETALHAR_VIGA = ("Sim", "Não", "Como viga de compatibilização")


@dataclass
class LancePilar:
    """Seção do pilar numa planta (lance entre esta planta e a de cima)."""
    pavimento_id: str
    b: float = 0.20        # m, dimensão na direção x local
    h: float = 0.40        # m, dimensão na direção y local


@dataclass
class Pilar:
    nome: str = "P1"
    id: str = field(default_factory=_novo_id)
    x: float = 0.0                     # m, posição em planta (ponto de inserção)
    y: float = 0.0
    angulo: float = 0.0                # rad
    forma: str = FORMAS_PILAR[0]
    insercao: str = INSERCOES_PILAR[0]
    revestimento: float = 0.0          # m
    nasce_em: str = APOIOS_PILAR[0]
    nasce_pavimento_id: str = ""       # planta em que nasce (a de baixo do primeiro lance)
    morre_pavimento_id: str = ""       # planta em que morre (a do último lance)
    lances: list[LancePilar] = field(default_factory=list)
    trabalho: str = TRABALHO_PILAR[0]
    recebe_vento: bool = True
    inclinado: bool = False
    verificar_interferencias: bool = True
    pilar_parede: str = PILAR_PAREDE[0]
    nao_linearidade: str = NAO_LINEARIDADE_PILAR[0]
    vinculo: str = VINCULOS_PILAR[0]
    mola_rotacao: float | None = None      # kN·m/rad, só nos vínculos elásticos
    mola_translacao: float | None = None   # kN/m
    folga_positiva: float = 0.0            # m (gap +)
    folga_negativa: float = 0.0            # m (gap −)
    puncao_obrigatoria: bool = False
    detalhar: bool = True
    cobrimento: float | None = None        # m; None = o do edifício
    ambiente: str = AMBIENTES[0]
    fck: float | None = None               # MPa; None = o da planta ou do edifício
    altura_fundacao: float | None = None   # m
    rebaixo_base: float = 0.0              # m
    desnivel_topo: float = 0.0             # m; positivo para baixo, como o DFS (pedido de 07/11/2026)
    simula_cortina: bool = False
    flambagem_x: float = 1.0               # coeficiente de comprimento de flambagem
    flambagem_y: float = 1.0
    pe_direito_duplo: bool = False

    def lance(self, pavimento_id: str) -> LancePilar | None:
        return next((lc for lc in self.lances if lc.pavimento_id == pavimento_id), None)


@dataclass
class Viga:
    nome: str = "V1"
    id: str = field(default_factory=_novo_id)
    alinhamento: str = ALINHAMENTOS_VIGA[0]
    b: float = 0.14                    # m
    h: float = 0.40                    # m
    # m, desnível do topo em relação ao nível do pavimento: positivo para baixo (a planta indica
    # −XX cm), negativo para cima (+XX cm), convenção do Eng. Rodrigo (07/11/2026)
    dfs: float = 0.0
    excentricidade: float = 0.0        # m
    mesa: str = MESA_COLABORANTE[0]
    mesa_largura: float | None = None  # m, só com mesa "Fixa"
    engaste_inicio: bool = False
    engaste_fim: bool = False
    sem_peso_proprio: bool = False
    trabalho: str = TRABALHO_VIGA[0]
    divisor_torcao: float | None = None    # None = o dos critérios
    divisor_flexao: float | None = None
    viga_faixa: bool = False
    transicao: str = TRANSICAO_VIGA[0]
    apoia_pilar_pelas_faces: bool = True
    independe_laje_esquerda: bool = False
    independe_laje_direita: bool = False
    temperatura: bool = False
    retracao: bool = False
    trava_pilares: bool = False
    protendida: bool = False
    cobrimento: float | None = None        # m; None = o do edifício
    ambiente: str = AMBIENTES[0]
    detalhar: str = DETALHAR_VIGA[0]
    simula_cortina: bool = False
    adaptacao_plastica: bool = False


# --- nasce / morre e seções por planta --------------------------------------------------------
def plantas_do_pilar(edificio, pilar: Pilar) -> list:
    """Plantas (pavimentos) do pilar, de baixo para cima, da que ele nasce até a que morre."""
    ordenadas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    ids = [p.id for p in ordenadas]
    if pilar.nasce_pavimento_id not in ids or pilar.morre_pavimento_id not in ids:
        return []
    i, j = ids.index(pilar.nasce_pavimento_id), ids.index(pilar.morre_pavimento_id)
    return ordenadas[i:j + 1] if i <= j else []


def sincronizar_lances(edificio, pilar: Pilar) -> None:
    """Um lance por planta entre nasce e morre. Planta nova copia a seção da planta vizinha de
    baixo (ou a primeira); lance fora do intervalo sai."""
    plantas = plantas_do_pilar(edificio, pilar)
    if not plantas:
        return          # nasce/morre inválido: as seções ficam como estão (a validação acusa)
    existentes = {lc.pavimento_id: lc for lc in pilar.lances}
    novos: list[LancePilar] = []
    anterior = pilar.lances[0] if pilar.lances else LancePilar("")
    for p in plantas:
        lc = existentes.get(p.id) or LancePilar(p.id, anterior.b, anterior.h)
        novos.append(lc)
        anterior = lc
    pilar.lances = novos


def alterar_secao(pilar: Pilar, pavimento_id: str, b: float | None = None, h: float | None = None,
                  escopo: str = "atual") -> list[str]:
    """Muda a seção do pilar na planta dada. Com escopo "todas", muda também as outras plantas
    que tinham a mesma seção da planta dada (como no TQS). Devolve as plantas alteradas."""
    if escopo not in ESCOPOS_SECAO:
        raise ValueError(f"escopo desconhecido: {escopo}")
    atual = pilar.lance(pavimento_id)
    if atual is None:
        raise KeyError(f"{pilar.nome} não passa pela planta {pavimento_id}")
    alvos = [atual] if escopo == "atual" else [lc for lc in pilar.lances if (lc.b, lc.h) == (atual.b, atual.h)]
    for lc in alvos:
        if b is not None:
            lc.b = b
        if h is not None:
            lc.h = h
    return [lc.pavimento_id for lc in alvos]


def religar_elementos(edificio, mapa_pavimentos: dict[str, str]) -> None:
    """Depois de copiar um edifício com ids de pavimento novos: ids novos para pilares e vigas e
    as referências de planta dos pilares trocadas pelo mapa (antigo → novo)."""
    for pilar in edificio.pilares:
        pilar.id = _novo_id()
        pilar.nasce_pavimento_id = mapa_pavimentos.get(pilar.nasce_pavimento_id, "")
        pilar.morre_pavimento_id = mapa_pavimentos.get(pilar.morre_pavimento_id, "")
        for lc in pilar.lances:
            lc.pavimento_id = mapa_pavimentos.get(lc.pavimento_id, "")
    for pav in edificio.pavimentos:
        for viga in pav.vigas:
            viga.id = _novo_id()


# --- leitura de arquivo ------------------------------------------------------------------------
def construir_pilar(dados: dict[str, Any], construir) -> Pilar:
    """`construir(classe, dados, caminho)` é o construtor estrito do formato (campos conhecidos)."""
    bruto = dict(dados)
    bruto["lances"] = [construir(LancePilar, lc, f"lances[{k}]") for k, lc in enumerate(bruto.get("lances", []))]
    return construir(Pilar, bruto, "pilar")


# --- validação ---------------------------------------------------------------------------------
def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def _fora_da_lista(valor: str, lista: tuple[str, ...]) -> bool:
    return valor not in lista


def validar_pilar(edificio, pilar: Pilar, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = pilar.nome or "Pilar"
    if not pilar.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Pilar sem nome."))
    for campo, lista in (("forma", FORMAS_PILAR), ("insercao", INSERCOES_PILAR), ("nasce_em", APOIOS_PILAR),
                         ("trabalho", TRABALHO_PILAR), ("vinculo", VINCULOS_PILAR), ("pilar_parede", PILAR_PAREDE),
                         ("nao_linearidade", NAO_LINEARIDADE_PILAR), ("ambiente", AMBIENTES)):
        if _fora_da_lista(getattr(pilar, campo), lista):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: opção desconhecida ({getattr(pilar, campo)})."))
    for campo in ("x", "y", "angulo", "revestimento", "folga_positiva", "folga_negativa", "rebaixo_base",
                  "desnivel_topo"):
        if not _finito(getattr(pilar, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: valor numérico inválido."))
    if _finito(pilar.revestimento) and pilar.revestimento < 0:
        p.append(Problema(ERRO, f"{base}.revestimento", f"{nome}: revestimento não pode ser negativo."))
    for campo in ("folga_positiva", "folga_negativa"):
        if _finito(getattr(pilar, campo)) and getattr(pilar, campo) < 0:
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: folga não pode ser negativa."))
    plantas = plantas_do_pilar(edificio, pilar)
    ids_pav = {pv.id for pv in edificio.pavimentos}
    if pilar.nasce_pavimento_id not in ids_pav:
        p.append(Problema(ERRO, f"{base}.nasce_pavimento_id", f"{nome}: planta em que nasce não definida."))
    if pilar.morre_pavimento_id not in ids_pav:
        p.append(Problema(ERRO, f"{base}.morre_pavimento_id", f"{nome}: planta em que morre não definida."))
    if pilar.nasce_pavimento_id in ids_pav and pilar.morre_pavimento_id in ids_pav and not plantas:
        p.append(Problema(ERRO, f"{base}.morre_pavimento_id", f"{nome}: morre abaixo da planta em que nasce."))
    ids_lances = [lc.pavimento_id for lc in pilar.lances]
    if plantas and ids_lances != [pv.id for pv in plantas]:
        p.append(Problema(ERRO, f"{base}.lances", f"{nome}: seções por planta não batem com nasce/morre."))
    for k, lc in enumerate(pilar.lances):
        if not (_positivo(lc.b) and _positivo(lc.h)):
            p.append(Problema(ERRO, f"{base}.lances[{k}]", f"{nome}: dimensões da seção devem ser maiores que zero."))
    if pilar.vinculo.startswith("Elástico"):
        for campo in ("mola_rotacao", "mola_translacao"):
            valor = getattr(pilar, campo)
            if valor is None or not _finito(valor) or valor < 0:
                p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: vínculo elástico pede mola maior ou igual a zero."))
    if pilar.cobrimento is not None and not _positivo(pilar.cobrimento):
        p.append(Problema(ERRO, f"{base}.cobrimento", f"{nome}: cobrimento deve ser maior que zero."))
    from estructo.normas.materiais_6118 import fck_em_faixa_indefinida
    if pilar.fck is not None and (not _finito(pilar.fck) or not 20.0 <= pilar.fck <= 90.0
                                  or fck_em_faixa_indefinida(pilar.fck, edificio.norma)):
        # NBR 6118 8.2.1 (C20 a C90) e DUVIDAS D-03 (perfil 2014), como no fck do edifício
        p.append(Problema(ERRO, f"{base}.fck", f"{nome}: fck fora das classes C20 a C90."))
    if pilar.altura_fundacao is not None and not _positivo(pilar.altura_fundacao):
        p.append(Problema(ERRO, f"{base}.altura_fundacao", f"{nome}: altura da fundação deve ser maior que zero."))
    for campo in ("flambagem_x", "flambagem_y"):
        if not _positivo(getattr(pilar, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: coeficiente de flambagem deve ser maior que zero."))
    if not pilar.detalhar:
        p.append(Problema(AVISO, f"{base}.detalhar", f"{nome}: marcado para não detalhar."))
    return p


def validar_viga(viga: Viga, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = viga.nome or "Viga"
    if not viga.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Viga sem nome."))
    for campo, lista in (("alinhamento", ALINHAMENTOS_VIGA), ("mesa", MESA_COLABORANTE), ("trabalho", TRABALHO_VIGA),
                         ("transicao", TRANSICAO_VIGA), ("ambiente", AMBIENTES), ("detalhar", DETALHAR_VIGA)):
        if _fora_da_lista(getattr(viga, campo), lista):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: opção desconhecida ({getattr(viga, campo)})."))
    if not (_positivo(viga.b) and _positivo(viga.h)):
        p.append(Problema(ERRO, f"{base}.secao", f"{nome}: largura e altura devem ser maiores que zero."))
    for campo in ("dfs", "excentricidade"):
        if not _finito(getattr(viga, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: valor numérico inválido."))
    if viga.mesa == "Fixa" and not (viga.mesa_largura is not None and _positivo(viga.mesa_largura)):
        p.append(Problema(ERRO, f"{base}.mesa_largura", f"{nome}: mesa colaborante fixa pede a largura."))
    for campo in ("divisor_torcao", "divisor_flexao"):
        valor = getattr(viga, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: divisor de inércia deve ser maior que zero."))
    if viga.cobrimento is not None and not _positivo(viga.cobrimento):
        p.append(Problema(ERRO, f"{base}.cobrimento", f"{nome}: cobrimento deve ser maior que zero."))
    if viga.trabalho != "Viga" and viga.protendida:
        p.append(Problema(AVISO, f"{base}.protendida", f"{nome}: protendida e trabalhando como {viga.trabalho.lower()}."))
    return p
