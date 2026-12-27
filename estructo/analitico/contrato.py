"""Contrato do modelo analítico (`AnalysisSnapshot`), docs/analise/MODELO-ANALITICO.md (H.4c, aprovada em 09/11/2026).

Dado puro, sem Qt e sem solver: o gerador entrega, o solver (G04) recebe. Unidades do ADR-0001 (m, kN, rad; MPa só
nos materiais). IDs estáveis derivados da origem ou da posição (seção 9), nunca de contador; hash SHA-256 do JSON
canônico sem as revisões dos elementos (o mesmo conteúdo físico em revisões diferentes dá o mesmo hash).
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import json
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Callable

VERSAO_ESQUEMA = 9       # 2: cargas nas barras (K.4b2), diafragma (K.2d); 3: cargas concentradas (S.3a); 4: mola G7 (S.2b2b-4);
                         # 5: fator do módulo no material (D-261); 6: carga distribuída parcial (S.3e, D-184);
                         # 7: trecho flexível da ligação viga–pilar (S.3f, P1); 8: cascas e cargas de superfície (S.7b1);
                         # 9: apoio elástico da casca (S.7b2)
GLS = ("UX", "UY", "UZ", "RX", "RY", "RZ")
TODOS_GL = (True,) * 6
CASAS = 9                 # arredondamento no JSON canônico e nos IDs (nm em m)


def id_curto(prefixo: str, *partes: Any) -> str:
    """ID estável: prefixo + 12 hexadecimais do SHA-256 das partes (seção 9)."""
    texto = json.dumps(partes, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))
    return prefixo + hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


def id_da_nervura(largura, bw_inferior, bw_superior, h, capa, intereixo, retangulo: bool = False,
                  inercia: float = 0.0) -> str:
    """O id da seção `T_nervura`; `retangulo`: a da nervurada unidirecional do TQS (bw × h, D-2550), que o id distingue
    da T de mesmas medidas; `inercia` (m⁴): a da tabela do fabricante, quando não é a das medidas (D-3894)."""
    return id_curto("S", "T_nervura", *(arred(x) for x in (largura, bw_inferior, bw_superior, h, capa, intereixo)),
                    *(("bw x h",) if retangulo else ()), *((f"I {inercia:.6e}",) if inercia else ()))


def arred(v: float) -> float:
    r = round(float(v), CASAS)
    return 0.0 if r == 0 else r


BASE_TRELICADO = "base_trelicado"               # motivo da 2ª origem do apoio do banzo: o pilar metálico da fundação (D-3146, D-3430)


@dataclass(frozen=True)
class OrigemAnalitica:
    """De onde veio o objeto (seção 8): elemento físico, trecho ao longo dele, ocorrência e regra do gerador."""
    elemento_id: str
    elemento_revisao: int
    papel: str                                   # "barra" | "trecho_rigido" | "apoio" | "no" | "carga"
    intervalo: tuple[float, float] | None        # m: pelo eixo (viga) ou a partir da base do lance (pilar)
    # casca do muro (S.7c): (y0, y1) do fundo da base no fuste; (x0, x1) da face livre da ponta na base
    ocorrencia: int
    sentido: int
    motivo: str


@dataclass(frozen=True)
class NoAnalitico:
    id: str
    x: float
    y: float
    z: float
    gl_ativos: tuple[bool, ...]
    corpo: str
    planta_id: str
    ocorrencia: int
    origem: tuple[OrigemAnalitica, ...]


@dataclass(frozen=True)
class Offset:
    """Trecho rígido entre o nó analítico e o começo do trecho deformável da barra (seção 5)."""
    id: str
    no_analitico: str
    vetor: tuple[float, float, float]            # m, global
    base: str                                    # "eixo_pilar" | "face_pilar" | "altura_viga"
    ponto_fisico: tuple[float, float, float]
    motivo: str
    rigido: bool = True


@dataclass(frozen=True)
class SecaoAnalitica:
    id: str
    forma: str
    area: float
    iy: float                                    # m⁴, em torno do y local
    iz: float                                    # m⁴, em torno do z local
    iyz: float
    angulo_principal: float                      # rad
    j: float
    j_aproximado: bool
    dimensoes: tuple[tuple[str, float], ...]
    fonte: str = "formula_fechada"


@dataclass(frozen=True)
class MaterialAnalitico:
    id: str
    fck: float                                   # MPa
    nota: str = "E e G pela NBR 6118, item 8.2.8, com o solver (G04)"
    # D-261 (CT-D1-0, PORFOR.LST "Secante+10%"): E = fator × Ecs; o pórtico do TQS usa 1,1 × o E da grelha
    fator_e: float = 1.0
    # MET.20b2: E e G próprios em MPa (aço); 0 = os do concreto de resistência fck
    e_proprio: float = 0.0
    g_proprio: float = 0.0


@dataclass(frozen=True)
class MolaLigacao:
    """Ligação viga–pilar flexibilizada (P1 a P3). A rigidez (4EI/L do pilar equivalente) sai com o módulo do material,
    no G04; o snapshot guarda a regra e os parâmetros, a conferir no CT-C1."""
    regra: str
    lepmol: float
    redmol: float                                # divisor da mola de rotação
    a_conferir: bool = True
    redmol_z: float | None = None                # divisor da mola em Z (G11); None = Z preso pela restrição
    # S.2b2b-4 (D-183, hipótese medida no Mod-Padrão): rigidez = E do material × coeficiente, por par de GL globais
    # (a, b, coef; a = b na diagonal, a ≠ b acoplado e simétrico), coef em m³ (rotação) ou m (translação). Vazio: a
    # regra ainda não tem fórmula e o solver bloqueia.
    coeficientes: tuple[tuple[str, str, float], ...] = ()
    material_id: str = ""
    # S.3f (P1, CT-D1 D1-0 e D1-1, TQS V26): na ponta da barra de viga, trecho de `comprimento` m com a inércia à flexão
    # vertical `inercia` (m⁴, já com o E_grelha/E_pórtico). Zero: sem fórmula (o solver bloqueia a mola da barra).
    comprimento: float = 0.0
    inercia: float = 0.0
    # D-188 (29/11/2026): J/I da ligação do TQS; > 0: a flexão vertical da ligação usa I·fator·G/E (a torção da
    # ligação perpendicular do TQS); 0: I (hipótese 2 antiga). Fora do hash quando zero.
    fator_torcao: float = 0.0
    # GR.11 (19/12/2026): as medidas do pilar fictício de cada mola G11 do apoio elástico da laje, para o desenho da
    # grelha (o «ELA» e o trecho rígido «S1M2» do GRE####.DWG do TQS): (tx, ty, b, d, H, divisor da rotação no texto,
    # divisor em Z), t = direção da face para dentro do pilar. Derivadas dos mesmos dados dos coeficientes: fora do
    # texto canônico e do hash (`_FORA_DO_HASH`). D-3875: no canto de duas faces, também separam a mola somada nas ligações do Modelo VI.
    medidas_g11: tuple[tuple[float, ...], ...] = ()


@dataclass(frozen=True)
class BarraAnalitica:
    id: str
    tipo: str                                    # "portico" | "grelha_viga" | "grelha_laje" | "elo_rigido"
    no_i: str
    no_j: str
    v_ref: tuple[float, float, float]
    secao_id: str
    material_id: str
    formulacao: str
    liberacoes_i: tuple[bool, ...]               # GL locais (UX, UY, UZ, RX, RY, RZ) liberados
    liberacoes_j: tuple[bool, ...]
    mola_i: MolaLigacao | None
    mola_j: MolaLigacao | None
    offset_i: str | None
    offset_j: str | None
    modificadores: tuple[tuple[str, tuple[float, float, float, float]], ...]   # conjunto → (fA, fIy, fIz, fJ)
    trabalho: str
    origem: tuple[OrigemAnalitica, ...]
    largura_tributaria: float | None = None      # m, só nas barras de laje da grelha (seção 7)
    # D-2010 (VI.10d8h, OBRA-4, FOR0001.POR/.RSX do TQS V26): engaste parcial na ponta da viga («ARE/ARD ENG f» do
    # LDF), (f, L): mola de giro na flexão vertical K = f/(1 − f)·3·E·I/L, com I a da barra no conjunto e L o vão
    # deformável da viga (fator de fixidez de Monforton e Wu). Vazio: ponta contínua. Fora do hash quando vazio.
    fixidez_i: tuple[float, ...] = ()
    fixidez_j: tuple[float, ...] = ()
    # AT.1 (D-2290, «Articular um trecho» do TQS): (f_flexão, f_flexão_lateral, f_torção, f_translação, vão) da ponta,
    # cada fator de 0 (articulado) a 1 (engastado); ver `estructo.analitico.articulacao`. Vazio: ponta contínua, fora
    # do hash
    articulacao_i: tuple[float, ...] = ()
    articulacao_j: tuple[float, ...] = ()
    # AT.2c (D-2295, grelha do TQS V26): (f,) = engastamento parcial por MOMENTO IMPOSTO na ponta, M = f·M_el na flexão
    # em torno do y local, com M_el o da estrutura elástica; o solver resolve em duas passadas
    # (`snapshot.resolver_snapshot`). Vazio: ponta contínua, fora do hash
    momento_imposto_i: tuple[float, ...] = ()
    momento_imposto_j: tuple[float, ...] = ()
    # PRE.6a (ADR-0022): ponta que gira livre só nos casos `CasoAnalise.articulado` (o peso próprio da viga pré-moldada, que
    # entra antes da solidarização); nos outros casos vale o engaste acima. Falso: fora do hash
    rotula_caso_i: bool = False
    rotula_caso_j: bool = False
    # PRE.6j (D-2975): os 6 GL liberados na ponta nos casos `articulado`, no lugar das liberações e do engaste dela (a viga solidarizada só
    # assenta no consolo no peso próprio; depois vai até o pilar). Vazio: a ponta de sempre, fora do hash
    liberacoes_caso_i: tuple[bool, ...] = ()
    liberacoes_caso_j: tuple[bool, ...] = ()
    # D-2080: (ty, oy, tz, oz) do pilar-parede com torção aproximada: nas verticais fIy = fA·ty + oy, fIz = fA·tz + oz;
    # com Iyz na seção (D-2080b), também (tyz, oyz): Iyz das verticais × (fA·tyz + oyz)
    inercia_faixas: tuple[float, ...] | None = None


@dataclass(frozen=True)
class Vinculo:
    id: str
    no: str
    restricoes: tuple[bool, ...]                 # GL globais presos
    molas: tuple[tuple[str, float], ...]         # GL global → rigidez
    unidade_molas: str
    a_conferir: bool
    origem: tuple[OrigemAnalitica, ...]
    mola_regra: MolaLigacao | None = None        # mola de rigidez a calcular com o material no G04 (G7, G11)
    # SE.3b: termos cruzados (GL a, GL b, rigidez), a ≠ b, simétricos, na unidade de `molas`; vazio fica fora do hash
    acopladas: tuple[tuple[str, str, float], ...] = ()
    # SE.3f: termos com outro nó da mesma fundação (GL deste, nó, GL dele, rigidez), simétricos, só num dos dois vínculos; idem fora do hash
    entre_nos: tuple[tuple[str, str, str, float], ...] = ()


@dataclass(frozen=True)
class ConjuntoRigidez:
    id: str
    regras: str


@dataclass(frozen=True)
class DiafragmaRigido:
    """Restrição cinemática da planta (seção 6.2, Q3 (a)): os escravos seguem o mestre em UX, UY e RZ (globais). O
    mestre é um nó sem massa nem rigidez, no centroide das lajes da planta; não vincula a flexão vertical."""
    id: str
    mestre: str
    escravos: tuple[str, ...]
    gl: tuple[str, ...]
    planta_id: str
    ocorrencia: int
    corpo: str
    origem: tuple[OrigemAnalitica, ...]


@dataclass(frozen=True)
class CasoAnalise:
    """Caso de carga do snapshot (seção 4.1): os casos do somatório (K.4a), cada um num conjunto de rigidez."""
    id: str                                      # "PP" | "Permanente" | "Variável" | o nome do caso do usuário
    conjunto_id: str
    descricao: str = ""
    # D-469: tipo da ação nas combinações (`fundacoes.blocos.cargas`: permanente, variável…) e (ψ0, ψ1, ψ2) do caso do
    # usuário; vazios nos casos fixos (o tipo vem de `combinacoes.TIPO_DO_CASO`), fora do hash quando vazios
    tipo: str = ""
    psi: tuple[float, float, float] | None = None
    articulado: bool = False                     # PRE.6a: resolvido com as pontas `rotula_caso_*` articuladas


@dataclass(frozen=True)
class CargaBarra:
    """Carga distribuída uniforme no trecho deformável da barra (entre os offsets), em kN/m, vetor global (seção 7;
    K.4b2). A origem (papel "carga") diz de que elemento e de que parcela veio."""
    id: str
    caso: str
    barra_id: str
    q: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]
    # S.3e (D-184): (a, b) em m, medidos do início do trecho deformável ao longo dele; None = a barra inteira
    trecho: tuple[float, float] | None = None


@dataclass(frozen=True)
class CargaConcentrada:
    """Força e momento concentrados na barra, vetores globais (kN, kN·m), à distância `posicao` (m) do início do trecho
    deformável, medida ao longo dele (S.3a; a transferência da grelha ao pórtico, ANA-02, entra por aqui)."""
    id: str
    caso: str
    barra_id: str
    posicao: float
    forca: tuple[float, float, float]
    momento: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]


@dataclass(frozen=True)
class CascaAnalitica:
    """S.7b1 (ADR-0012): casca plana de 4 nós e 6 GL por nó (muro integrado, escada, pilar-parede). Os nós em ordem
    anti-horária em torno da normal local (e3 = (x3 − x1) × (x4 − x2)); espessura em m; o material dá o E (NBR 6118
    8.2.8) e ν = 0,2 (8.2.9). Modificadores por conjunto de rigidez: (f_membrana, f_flexao)."""
    id: str
    nos: tuple[str, str, str, str]
    espessura: float
    material_id: str
    modificadores: tuple[tuple[str, tuple[float, float]], ...]
    origem: tuple[OrigemAnalitica, ...]
    trabalho: str = "parede"
    apoio_elastico: tuple[float, float] = (0.0, 0.0)     # S.7b2: (kh, kv) de Winkler, kN/m³ (base do muro no solo)


@dataclass(frozen=True)
class CargaNodal:
    """S.7d: força e momento aplicados no nó, vetores globais (kN, kN·m). Hoje: a reação da laje apoiada no muro
    integrado, levada da grelha ao nó do topo do muro no pórtico (`transferencia`), onde não há barra."""
    id: str
    caso: str
    no: str
    forca: tuple[float, float, float]
    momento: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]


@dataclass(frozen=True)
class EngastamentoBarra:
    """LP.4 (lajes protendidas): momento interno constante da barra com as pontas engastadas, vetor global (kN·m), na
    convenção dos esforços nas estações (ação da parte da frente sobre a de trás). É a curvatura livre κ0 = −c/EI
    imposta ao trecho deformável: o hiperestático de protensão pelo método do TQS (SP/TQS, docs.tqs.com.br 3234: em
    cada elemento o cabo é reto, com P e e constantes; o caso leva «FORCAS» nos nós e «ENGAST» nas barras). O solver
    soma às pontas as forças de engastamento (momentos c e −c, sem cortante) e o equilíbrio dá o momento da barra
    M(x) = c + (parte dos deslocamentos dos nós), linear: com c = −M1 = −P·e (M1 isostático), M(x) é o hiperestático
    (Lin & Burns, *Design of Prestressed Concrete Structures*, 3ª ed., cap. 10; Leonhardt, *Construções de concreto*,
    v. 5, cap. 8). Sem cortante na barra, os deslocamentos dentro dela são a interpolação de Hermite dos nós (com a
    curvatura livre constante a deformação do engastamento é nula), exatos."""
    id: str
    caso: str
    barra_id: str
    momento: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]
    # LP.4c: o momento na ponta j quando P·e varia linear ao longo da barra (o «ENGAST» do TQS, My nas pontas e o
    # cortante −(My_i + My_j)/L); None = constante, o `momento` nas duas pontas
    momento_j: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class DeformacaoImposta:
    """TR.1 (VI.12): deformação livre imposta ao trecho deformável da barra pela variação de temperatura ou pela retração
    (NBR 6118:2023, 11.3.3.1, 11.4.2.1 e 11.4.2.2). `eps`: deformação axial ε0 = α·ΔT, alongamento positivo (a retração
    entra negativa). `curvatura`: vetor global da curvatura livre dθ/dx (1/m); no gradiente linear ΔT entre as faces
    afastadas de h, o módulo é α·ΔT/h e a face mais quente fica convexa. O solver soma as forças de engastamento perfeito
    N0 = −E·A·ε0 e M0 = −E·I·κ0 com a rigidez da barra no conjunto do caso (com os modificadores), e o equilíbrio dá o
    esforço final: nulo na barra livre (McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 5.4;
    Timoshenko e Gere, *Mecânica dos Sólidos*, efeitos térmicos)."""
    id: str
    caso: str
    barra_id: str
    eps: float
    curvatura: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]


@dataclass(frozen=True)
class CargaSuperficie:
    """S.7b1: carga por área na casca, kN/m². `pressao`: valores nos 4 nós (ordem da casca), na normal local +e3,
    variação bilinear (empuxo); `q`: vetor global uniforme (peso próprio, revestimento)."""
    id: str
    caso: str
    casca_id: str
    pressao: tuple[float, float, float, float]
    q: tuple[float, float, float]
    origem: tuple[OrigemAnalitica, ...]


def chave_de_carga(c) -> tuple:
    """A2 (revisão do código, 10/12/2026; lição do VI.10b5, D-1226): ordem das cargas do snapshot pelo que elas são
    (barra, nó ou casca, depois o conteúdo), não pelo id, que leva o id do elemento (UUID) e muda a cada importação.
    A ordem decide a soma das cargas da mesma barra; cargas de conteúdo igual somam igual em qualquer ordem, e o id só
    as separa no texto canônico."""
    if isinstance(c, CargaBarra):
        return (c.barra_id, c.caso, c.trecho is not None, c.trecho or (0.0, 0.0), c.q, c.id)
    if isinstance(c, CargaConcentrada):
        return (c.barra_id, c.caso, c.posicao, c.forca, c.momento, c.id)
    if isinstance(c, CargaNodal):
        return (c.no, c.caso, c.forca, c.momento, c.id)
    if isinstance(c, CargaSuperficie):
        return (c.casca_id, c.caso, c.pressao, c.q, c.id)
    if isinstance(c, DeformacaoImposta):
        return (c.barra_id, c.caso, c.eps, c.curvatura, c.id)
    mj = getattr(c, "momento_j", None)
    return (c.barra_id, c.caso, c.momento, mj is None, mj or (0.0, 0.0, 0.0), c.id)


def ordem_de_cargas(snap) -> Callable[[Any], tuple]:
    """A2: chave de ordem das cargas de `snap` pela geometria do que as recebe (pontas da barra e tipo, nó ou nós da
    casca, 6 casas) e depois `chave_de_carga`: a soma de todas as cargas do snapshot (γz, balanços, resultantes) fica
    na mesma ordem com quaisquer ids. Para a tupla de cargas do snapshot montado; carga de barra que não está no
    snapshot vai para o fim, pela `chave_de_carga`."""
    xyz = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
    nada = (1e300, 1e300, 1e300)
    barra = {b.id: (tuple(sorted((xyz.get(b.no_i, nada), xyz.get(b.no_j, nada)))), b.tipo) for b in snap.barras}
    casca = {c.id: tuple(sorted(xyz.get(n, nada) for n in c.nos)) for c in snap.cascas}

    def chave(c) -> tuple:
        k = chave_de_carga(c)
        if isinstance(c, CargaNodal):
            g = ((xyz.get(c.no, nada),), "")
        elif isinstance(c, CargaSuperficie):
            g = (casca.get(c.casca_id, (nada,)), "")
        else:
            g = barra.get(c.barra_id, ((nada,), ""))
        return (g, k)
    return chave


COTA_DA_BASE = "gama_z_cota_da_base"          # D-3090: chave do parâmetro com a cota do pavimento mais baixo


@dataclass(frozen=True)
class Parametro:
    chave: str
    valor: Any
    fonte: str


@dataclass(frozen=True)
class Diagnostico:
    gravidade: str                               # "erro" (bloqueia) | "aviso"
    codigo: str
    mensagem: str
    elemento_id: str = ""


@dataclass(frozen=True)
class AnalysisSnapshot:
    versao_esquema: int
    revisao_origem: int
    hash_origem: str
    estrategia: str
    gerador: str
    parametros: tuple[Parametro, ...]
    nos: tuple[NoAnalitico, ...]
    barras: tuple[BarraAnalitica, ...]
    secoes: tuple[SecaoAnalitica, ...]
    materiais: tuple[MaterialAnalitico, ...]
    offsets: tuple[Offset, ...]
    vinculos: tuple[Vinculo, ...]
    conjuntos_rigidez: tuple[ConjuntoRigidez, ...]
    diagnosticos: tuple[Diagnostico, ...]
    casos: tuple[CasoAnalise, ...] = ()
    cargas: tuple[CargaBarra, ...] = ()
    diafragmas: tuple[DiafragmaRigido, ...] = ()
    cargas_concentradas: tuple[CargaConcentrada, ...] = ()
    cascas: tuple[CascaAnalitica, ...] = ()                  # S.7b1
    cargas_de_superficie: tuple[CargaSuperficie, ...] = ()
    hash: str = field(default="")
    cargas_nodais: tuple[CargaNodal, ...] = ()               # S.7d (depois do hash: chamadas posicionais antigas)
    engastamentos: tuple[EngastamentoBarra, ...] = ()        # LP.4: hiperestático de protensão (curvatura livre)
    deformacoes_impostas: tuple[DeformacaoImposta, ...] = ()     # TR.1: temperatura e retração

    @property
    def erros(self) -> list[Diagnostico]:
        return [d for d in self.diagnosticos if d.gravidade == "erro"]

    @property
    def bloqueado(self) -> bool:
        return bool(self.erros)

    def __getstate__(self):
        """PG.58: só os campos vão no pickle. Os índices e as contas guardados na instância (`_indice_nos`,
        `_indice_combinacoes`, `_geometria_gz`...) quem recebe refaz quando precisa; no pórtico da OBRA-7 eram perto
        da metade da memória de cada cópia."""
        return {c: self.__dict__[c] for c in self.__dataclass_fields__}

    def soltar_indices(self) -> None:
        """PG.65: esquece os índices e as contas guardados na instância (os que o `__getstate__` deixa de fora); quem
        precisar os refaz iguais. No pórtico da OBRA-7 a 2ª ordem dos pilares deixava perto de 1 GB em cada um dos três."""
        for c in [c for c in self.__dict__ if c not in self.__dataclass_fields__]:
            del self.__dict__[c]

    def no(self, ident: str) -> NoAnalitico:
        # índice por id guardado na própria instância, fora dos campos (não entra no hash, no asdict nem na igualdade);
        # 22/11/2026, travamento ao dimensionar: a busca linear em cada estação de cada barra custava minutos
        indice = self.__dict__.get("_indice_nos")
        if indice is None:
            indice = {}
            for n in self.nos:
                indice.setdefault(n.id, n)             # o primeiro com o id, como a busca linear
            object.__setattr__(self, "_indice_nos", indice)
        if ident in indice:
            return indice[ident]
        return next(n for n in self.nos if n.id == ident)

    def offset(self, ident: str | None) -> Offset | None:
        return None if ident is None else next(o for o in self.offsets if o.id == ident)

    def barras_de(self, elemento_id: str) -> list[BarraAnalitica]:
        return [b for b in self.barras if any(o.elemento_id == elemento_id for o in b.origem)]


def _canonico(valor: Any) -> Any:
    if isinstance(valor, float):
        return arred(valor)
    if isinstance(valor, dict):
        return {k: _canonico(v) for k, v in valor.items() if k not in _FORA_DO_HASH and (v or k not in _SO_COM_VALOR)}
    if isinstance(valor, (list, tuple)):
        return [_canonico(v) for v in valor]
    return valor


_CAMPOS: dict = {}


# chaves que não entram no texto canônico: a revisão do elemento e, GR.11, as medidas do G11 (os coeficientes, derivados delas, entram)
_FORA_DO_HASH = frozenset({"elemento_revisao", "medidas_g11"})
_SO_COM_VALOR = frozenset({"acopladas", "entre_nos", "e_proprio", "g_proprio"})         # SE.3b e SE.3f: vazio não entra, e o hash dos modelos sem eles não muda


def _canonico_direto(valor: Any) -> Any:
    """`_canonico(asdict(valor))` numa passada só (PG.16, 29/11/2026: o hash do modelo era 28 s do pórtico do edifício
    de teste do TQS). Mesmo resultado: dataclass vira dict dos campos na ordem de `fields`, lista e tupla viram lista,
    float arredondado, dict sem a chave `elemento_revisao`; o resto passa como está (o `asdict` só o copiava)."""
    if isinstance(valor, float):
        return arred(valor)
    tipo = type(valor)
    nomes = _CAMPOS.get(tipo)
    if nomes is None and hasattr(tipo, "__dataclass_fields__") and not isinstance(valor, type):
        from dataclasses import fields
        nomes = _CAMPOS[tipo] = tuple(f.name for f in fields(valor))
    if nomes is not None:
        return {k: _canonico_direto(getattr(valor, k)) for k in nomes
                if k not in _FORA_DO_HASH and (k not in _SO_COM_VALOR or getattr(valor, k))}
    if isinstance(valor, dict):
        return {_canonico_chave(k): _canonico_direto(v) for k, v in valor.items()
                if k not in _FORA_DO_HASH and (v or k not in _SO_COM_VALOR)}
    if isinstance(valor, (list, tuple)):
        return [_canonico_direto(v) for v in valor]
    return valor


def _canonico_chave(k: Any) -> Any:
    # a chave de um dict: `asdict` a converte (dataclass vira dict, o que o json recusaria) e `_canonico` não a toca
    return asdict(k) if hasattr(type(k), "__dataclass_fields__") else k


# IU.F14 (05/12/2026): o texto de cada tupla de elementos guardado. `replace(snapshot, casos=...)` (desaprumo, vento,
# casos do pórtico, grelhas) reaproveita as mesmas tuplas de nós, barras, cascas...; os elementos são dataclasses
# congeladas, então o pedaço de texto de uma tupla não muda. O texto inteiro é o mesmo de antes: o `json.dumps` de um
# dict com `sort_keys` e separadores compactos é «{"chave":valor,...}» com as chaves em ordem, e cada valor é o
# `json.dumps` do pedaço com os mesmos parâmetros (teste contra `_texto_canonico_original`).
_PEDACOS: dict = {}                  # (campo, id da tupla) → (tupla, texto), do mais antigo ao mais novo
_PEDACOS_MAXIMO = 64
# PG.57 (23/12/2026): e no máximo estes bytes de texto. No pórtico da OBRA-7 os 64 pedaços eram 0,8 GB e ainda seguravam
# as tuplas de barras e cargas dos passos já passados; o mais antigo sai, o que não cabe sozinho não se guarda (refaz).
_PEDACOS_BYTES = 128 << 20
_FORA_DO_TEXTO = ("hash", "revisao_origem")
_CAMPOS_SNAPSHOT: tuple = ()


def _json(dados) -> str:
    return json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


# PG.30 (11/12/2026): o texto de cada elemento congelado de uma tupla grande guardado pela identidade dele. O pórtico
# enrijecido, o VTN, a transferência e as grelhas trocam poucos elementos de tuplas com dezenas de milhares (OBRA-7: 96
# mil barras) e o hash refazia o texto de todos. O texto da lista é o mesmo: com os separadores compactos, o
# `json.dumps` de uma lista é «[» + os textos dos itens separados por vírgula + «]».
_ITENS: dict = {}                    # (campo, id do item) → (item, texto)
_ITENS_MAXIMO = 400000


@contextlib.contextmanager
def textos_ampliados(itens: int):
    """RR.22 (15/12/2026): dentro do bloco, a memória dos textos dos itens (`_ITENS`) guarda até `itens` (se for mais
    que o limite de fora); ao sair, volta ao limite e se apaga se passou dele. Na transferência ao pórtico as grelhas
    da OBRA-7 se re-hasheiam a cada passo e a memória enchia e se apagava no meio (655 mil textos refeitos contra 85
    mil reaproveitados). Só memória: o texto guardado é o mesmo (pela identidade do item congelado).
    PG.57: os pedaços (`_PEDACOS`) também ficam sem o limite em bytes no bloco e voltam a ele na saída."""
    global _ITENS_MAXIMO, _PEDACOS_BYTES
    antes, bytes_antes = _ITENS_MAXIMO, _PEDACOS_BYTES
    _ITENS_MAXIMO, _PEDACOS_BYTES = max(antes, int(itens)), 1 << 40
    try:
        yield
    finally:
        _ITENS_MAXIMO, _PEDACOS_BYTES = antes, bytes_antes
        _aparar_pedacos()
        if len(_ITENS) > _ITENS_MAXIMO:
            _ITENS.clear()


def _congelado(item) -> bool:
    params = getattr(type(item), "__dataclass_params__", None)
    return params is not None and params.frozen


def _sem_fixidez(d) -> None:
    """D-2010: barra sem engaste parcial, o mesmo texto (e hash) de antes."""
    if isinstance(d, dict):
        for k in ("fixidez_i", "fixidez_j", "articulacao_i", "articulacao_j", "momento_imposto_i",
                  "momento_imposto_j", "rotula_caso_i", "rotula_caso_j", "liberacoes_caso_i", "liberacoes_caso_j"):
            if not d.get(k, True):
                d.pop(k, None)


def _ajustar(nome: str, d) -> None:
    if nome == "barras":                          # D-188: ligação sem o fator de torção, o mesmo texto de antes
        if d.get("inercia_faixas") is None:       # D-2080: barra sem faixas, o mesmo texto de antes
            d.pop("inercia_faixas", None)
        for m in (d.get("mola_i"), d.get("mola_j")):
            if isinstance(m, dict) and not m.get("fator_torcao"):
                m.pop("fator_torcao", None)
        _sem_fixidez(d)
    elif nome == "casos":                         # D-469: caso sem tipo nem ψ próprios, o mesmo texto de antes
        if not d.get("tipo"):
            d.pop("tipo", None)
        if d.get("psi") is None:
            d.pop("psi", None)
        if not d.get("articulado"):
            d.pop("articulado", None)


# PG.60 (24/12/2026): o texto do item escrito direto, sem montar os dicionários de `_canonico_direto` e passá-los ao
# `json` (o hash era 62 % da montagem do pórtico da OBRA-7: 1,1 milhão de itens). O mesmo texto do `_json`: as chaves em
# ordem, o float pelo `float.__repr__` do arredondado, a string pelo mesmo escape do `json`; tipo que não é destes vai
# por `_json(_canonico_direto(...))`, como antes (teste contra `_texto_canonico_original`).
_escapar = json.encoder.encode_basestring              # o do `ensure_ascii=False`
_PARTES: dict = {}                                     # tipo → [(«"campo":», campo)] em ordem de chave
# campos fora do texto quando vazios (`_ajustar` e `_sem_fixidez`): os da barra e o da ligação dela
_VAZIOS_FORA = frozenset({"fixidez_i", "fixidez_j", "articulacao_i", "articulacao_j", "momento_imposto_i",
                          "momento_imposto_j", "rotula_caso_i", "rotula_caso_j", "liberacoes_caso_i", "liberacoes_caso_j"})
_VAZIOS = frozenset({"null", "false", "0", "0.0", "[]", "{}", '""'})
_FIXOS = {None: "null", True: "true", False: "false"}


def _texto_direto(valor: Any) -> str:
    """`_json(_canonico_direto(valor))`."""
    tipo = type(valor)
    if tipo is float:
        r = round(valor, CASAS)
        if r - r != 0.0:                               # inf ou nan: o `json` recusa
            raise ValueError(f"Out of range float values are not JSON compliant: {r!r}")
        return "0.0" if r == 0 else repr(r)
    if tipo is str:
        return _escapar(valor)
    if tipo is tuple:
        return "[" + ",".join([_texto_direto(v) for v in valor]) + "]"
    if tipo is bool or valor is None:
        return _FIXOS[valor]
    if tipo is int:
        return repr(valor)
    partes = _PARTES.get(tipo)
    if partes is None:
        if not (hasattr(tipo, "__dataclass_fields__") and not isinstance(valor, type)):
            return _json(_canonico_direto(valor))
        from dataclasses import fields
        partes = _PARTES[tipo] = [(_json(f.name) + ":", f.name) for f in sorted(fields(valor), key=lambda f: f.name)
                                  if f.name not in _FORA_DO_HASH]
    return "{" + ",".join([c + _texto_direto(getattr(valor, nome)) for c, nome in partes]) + "}"


def _texto_da_barra(b) -> str:
    """`_texto_direto` da barra com o que `_ajustar` tira dela."""
    saida = []
    for nome in _campos_da_barra():
        v = getattr(b, nome)
        if v is None and nome == "inercia_faixas":     # D-2080
            continue
        if nome in ("mola_i", "mola_j") and v is not None:
            t = _texto_da_mola(v)
        else:
            t = _texto_direto(v)
            if nome in _VAZIOS_FORA and t in _VAZIOS:  # D-2010, D-2290, D-2295
                continue
        saida.append(f'"{nome}":{t}')
    return "{" + ",".join(saida) + "}"


def _texto_da_mola(m) -> str:
    """D-188: a ligação sem o fator de torção fica sem o campo."""
    saida = []
    for nome in sorted(MolaLigacao.__dataclass_fields__):
        if nome in _FORA_DO_HASH:
            continue
        t = _texto_direto(getattr(m, nome))
        if nome != "fator_torcao" or t not in _VAZIOS:
            saida.append(f'"{nome}":{t}')
    return "{" + ",".join(saida) + "}"


@functools.cache
def _campos_da_barra() -> tuple[str, ...]:
    return tuple(sorted(n for n in BarraAnalitica.__dataclass_fields__ if n not in _FORA_DO_HASH))


def _texto_novo(nome: str, item) -> str:
    """O texto de um item de uma tupla do snapshot, com os ajustes do campo (`_ajustar`)."""
    if nome == "barras" and type(item) is BarraAnalitica and \
            {type(item.mola_i), type(item.mola_j)} <= {MolaLigacao, type(None)}:
        return _texto_da_barra(item)
    if nome in ("barras", "casos"):
        dados = _canonico_direto(item)
        if isinstance(dados, dict):
            _ajustar(nome, dados)
        return _json(dados)
    return _texto_direto(item)


def _texto_do_item(nome: str, item) -> str:
    chave = (nome, id(item))
    guardado = _ITENS.get(chave)
    if guardado is not None and guardado[0] is item:
        return guardado[1]
    texto = _texto_novo(nome, item)
    if len(_ITENS) >= _ITENS_MAXIMO:
        _ITENS.clear()
    _ITENS[chave] = (item, texto)
    return texto


def _guardar_pedaco(chave: tuple, valor: tuple, texto: str | bytes) -> None:
    _PEDACOS.pop(chave, None)
    if len(texto) > _PEDACOS_BYTES:
        return
    _PEDACOS[chave] = (valor, texto)
    _aparar_pedacos()


def _aparar_pedacos() -> None:
    total = sum(len(t) for _v, t in list(_PEDACOS.values()))
    while _PEDACOS and (len(_PEDACOS) > _PEDACOS_MAXIMO or total > _PEDACOS_BYTES):
        total -= len(_PEDACOS.pop(next(iter(_PEDACOS)))[1])


def _pedaco(nome: str, valor) -> str | bytes:
    chave = (nome, id(valor))
    guardado = _PEDACOS.get(chave) if type(valor) is tuple else None
    if guardado is not None and guardado[0] is valor:
        return guardado[1]
    if type(valor) is tuple and len(valor) > 8 and all(_congelado(v) for v in valor):
        # PG.57: em UTF-8 (um acento num texto do Python faz o texto inteiro ocupar 2 bytes por letra)
        texto = ("[" + ",".join(_texto_do_item(nome, v) for v in valor) + "]").encode("utf-8")
        _guardar_pedaco(chave, valor, texto)
        return texto
    dados = _canonico_direto(valor)
    if nome == "barras":
        for b in dados or ():                     # D-188: ligação sem o fator de torção, o mesmo texto de antes
            if b.get("inercia_faixas") is None:   # D-2080: barra sem faixas, o mesmo texto de antes
                b.pop("inercia_faixas", None)
            for m in (b.get("mola_i"), b.get("mola_j")):
                if isinstance(m, dict) and not m.get("fator_torcao"):
                    m.pop("fator_torcao", None)
            _sem_fixidez(b)
    elif nome == "casos":
        for c in dados or ():                     # D-469: caso sem tipo nem ψ próprios, o mesmo texto de antes
            if not c.get("tipo"):
                c.pop("tipo", None)
            if c.get("psi") is None:
                c.pop("psi", None)
            if not c.get("articulado"):
                c.pop("articulado", None)
    texto = _json(dados)
    if type(valor) is tuple and len(valor) > 8:   # tupla pequena: refazer custa menos que guardar
        _guardar_pedaco(chave, valor, texto)
    return texto


def texto_canonico(snapshot: AnalysisSnapshot) -> str:
    """JSON canônico sem o hash, sem a revisão de origem e sem as revisões dos elementos (seção 9)."""
    return "".join(p.decode("utf-8") if isinstance(p, bytes) else p for p in _partes_do_texto(snapshot))


def _partes_do_texto(snapshot: AnalysisSnapshot):
    """Os pedaços, em ordem, do `texto_canonico` (`str` ou, das tuplas grandes, os bytes UTF-8 guardados)."""
    global _CAMPOS_SNAPSHOT
    if type(snapshot) is not AnalysisSnapshot:
        yield _texto_canonico_direto(snapshot)
        return
    if not _CAMPOS_SNAPSHOT:
        from dataclasses import fields
        _CAMPOS_SNAPSHOT = tuple(sorted(f.name for f in fields(AnalysisSnapshot) if f.name not in _FORA_DO_TEXTO))
    virgula = "{"
    for nome in _CAMPOS_SNAPSHOT:
        valor = getattr(snapshot, nome)
        if nome in ("cargas_nodais", "engastamentos", "deformacoes_impostas") and not valor:
            continue                              # S.7d: sem carga nodal, o mesmo texto (e hash) de antes
        yield f"{virgula}{_json(nome)}:"
        yield _pedaco(nome, valor)
        virgula = ","
    yield "}"


def _texto_canonico_direto(snapshot) -> str:
    """O texto do PG.16 numa passada, sem os pedaços guardados."""
    dados = _canonico_direto(snapshot)
    dados.pop("hash", None)
    dados.pop("revisao_origem", None)
    if not dados.get("cargas_nodais"):           # S.7d: sem carga nodal, o mesmo texto (e hash) de antes
        dados.pop("cargas_nodais", None)
    if not dados.get("engastamentos"):           # LP.4: sem engastamento, o mesmo texto (e hash) de antes
        dados.pop("engastamentos", None)
    if not dados.get("deformacoes_impostas"):    # TR.1: sem deformação imposta, o mesmo texto (e hash) de antes
        dados.pop("deformacoes_impostas", None)
    for b in dados.get("barras", ()):             # D-188: ligação sem o fator de torção, o mesmo texto de antes
        if b.get("inercia_faixas") is None:       # D-2080: barra sem faixas, o mesmo texto de antes
            b.pop("inercia_faixas", None)
        for m in (b.get("mola_i"), b.get("mola_j")):
            if isinstance(m, dict) and not m.get("fator_torcao"):
                m.pop("fator_torcao", None)
        _sem_fixidez(b)
    for c in dados.get("casos", ()):              # D-469: caso sem tipo nem ψ próprios, o mesmo texto (e hash) de antes
        if not c.get("tipo"):
            c.pop("tipo", None)
        if c.get("psi") is None:
            c.pop("psi", None)
        if not c.get("articulado"):
            c.pop("articulado", None)
    return json.dumps(dados, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _texto_canonico_original(snapshot: AnalysisSnapshot) -> str:
    """A conta de antes do PG.16 (conferência nos testes)."""
    dados = asdict(snapshot)
    dados.pop("hash", None)
    dados.pop("revisao_origem", None)
    if not dados.get("cargas_nodais"):           # S.7d: sem carga nodal, o mesmo texto (e hash) de antes
        dados.pop("cargas_nodais", None)
    if not dados.get("engastamentos"):           # LP.4: sem engastamento, o mesmo texto (e hash) de antes
        dados.pop("engastamentos", None)
    if not dados.get("deformacoes_impostas"):    # TR.1: sem deformação imposta, o mesmo texto (e hash) de antes
        dados.pop("deformacoes_impostas", None)
    for b in dados.get("barras", ()):             # D-188: ligação sem o fator de torção, o mesmo texto de antes
        if b.get("inercia_faixas") is None:       # D-2080: barra sem faixas, o mesmo texto de antes
            b.pop("inercia_faixas", None)
        for m in (b.get("mola_i"), b.get("mola_j")):
            if isinstance(m, dict) and not m.get("fator_torcao"):
                m.pop("fator_torcao", None)
        _sem_fixidez(b)
    for c in dados.get("casos", ()):              # D-469: caso sem tipo nem ψ próprios, o mesmo texto (e hash) de antes
        if not c.get("tipo"):
            c.pop("tipo", None)
        if c.get("psi") is None:
            c.pop("psi", None)
        if not c.get("articulado"):
            c.pop("articulado", None)
    return json.dumps(_canonico(dados), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def com_hash(snapshot: AnalysisSnapshot, conhecido: str | None = None) -> AnalysisSnapshot:
    """O snapshot com o hash do conteúdo; `conhecido` (PG.58): o hash dele, já calculado em outro processo."""
    if conhecido:
        return replace(snapshot, hash=conhecido)
    # PG.57: pedaço a pedaço, o mesmo hash do texto inteiro sem juntá-lo (pórtico da OBRA-7: centenas de MB)
    h = hashlib.sha256()
    for parte in _partes_do_texto(snapshot):
        h.update(parte if isinstance(parte, bytes) else parte.encode("utf-8"))
    return replace(snapshot, hash=h.hexdigest())

