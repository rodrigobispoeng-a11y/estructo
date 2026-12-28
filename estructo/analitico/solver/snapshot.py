"""S.2b: leitura do `AnalysisSnapshot` (contrato do modelo analítico, H.4c) para o núcleo do solver (S.2a, ADR-0009).

Sem Qt. Um caso de carga do snapshot por chamada; o conjunto de rigidez é o do caso (`CasoAnalise.conjunto_id`).

- Materiais: Ecs = αi · Eci (NBR 6118:2023 8.2.8; `normas.materiais_6118.modulo_secante`), em kN/m², e
  Gc = Ecs / 2,4 (NBR 6118:2023 8.2.9). O snapshot só leva o fck: o agregado é argumento, com o padrão do modelo
  (granito ou gnaisse, αE = 1,0), hipótese registrada em DUVIDAS D-183.
- Modificadores do conjunto do caso: A·fA, Iy·fIy, Iz·fIz, J·fJ (contrato, `BarraAnalitica.modificadores`).
- Eixos locais: o z local de cada barra sai de `vista.eixos_locais` (v_ref = referência do z local em todas as barras,
  ADR-0009, seção D; no pilar, a direção de h; D-92) e vai ao núcleo como v_ref; vista e solver usam a mesma conta.
- Offsets rígidos pelo vetor global; liberações locais; vínculos (restrições e molas numéricas, kN/m e kN·m/rad);
  graus de liberdade inativos (grelha: só UZ, RX e RY); cargas uniformes e concentradas do caso no trecho deformável.
- S.2b2: elo rígido e diafragma como ligações mestre–escravo do núcleo (`nucleo.Ligacao`). Os elos ligados entre si
  formam um corpo rígido com uma raiz (o nó com vínculo; senão o nó escravo de diafragma; senão o menor ID) e os
  outros nós seguem a raiz nos 6 GL. Diafragma: os escravos seguem o mestre em UX, UY e RZ; o mestre, sem rigidez
  própria e sem barra, fica só com esses GL ativos. Escravo do diafragma que é nó não raiz de um elo sai do diafragma
  (a raiz, no mesmo diafragma, já leva o corpo rígido). Bloqueiam: elo com dois nós apoiados, elo com nós em
  diafragmas diferentes ou com apoio e diafragma, nó escravo de dois diafragmas, mestre com barra, vínculo ou elo.
- Tabela de capacidades (`CAPACIDADES`): o que o núcleo ainda não resolve bloqueia com diagnóstico, nunca é ignorado
  em silêncio (ADR-0009, seção C).
"""
from __future__ import annotations

import math
import pickle
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import articulacao, vista
from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver.tabela import compactar
from estructo.normas import materiais_6118 as m6118

G_SOBRE_E = 1.0 / 2.4                 # Gc = Ecs / 2,4, NBR 6118:2023 8.2.9
MPA_KN_M2 = 1000.0                    # 1 MPa = 1000 kN/m² (ADR-0001)
NU_CONCRETO = 0.2                     # coeficiente de Poisson, NBR 6118:2023 8.2.9 (coerente com G = E/2,4)
CONJUNTO_VERTICAL = "ELU_vertical"   # D-2080b: o conjunto em que o feixe de faixas do pilar-parede vale
IYZ_RELATIVO = 1e-9                   # |Iyz| / max(Iy, Iz) acima disso: eixos locais não principais

# recurso do snapshot → (estado, nota). "resolve": entra no cálculo; "aviso": entra com aviso; "bloqueia": sem resultado.
CAPACIDADES: dict[str, tuple[str, str]] = {
    "barra_euler_bernoulli": ("resolve", "pórtico espacial sem cortante, 12 GL (MGZ cap. 4)"),
    "barra_timoshenko": ("bloqueia", "deformação por cortante (D-181)"),
    "liberacoes": ("resolve", "condensação estática"),
    "offset_rigido": ("resolve", "u_ponta = u_nó + θ × o"),
    "offset_flexivel": ("bloqueia", "offset não rígido sem regra no contrato"),
    "modificadores": ("resolve", "fA, fIy, fIz e fJ do conjunto do caso"),
    "secao_principal": ("resolve", "Iyz nulo nos eixos locais"),
    "secao_iyz_grelha": ("resolve", "Iyz de barra de grelha com UX, UY e RZ inativos nas duas pontas: flexão restrita, "
                         "só Iy entra"),
    "secao_iyz": ("resolve", "seção com produto de inércia nos eixos locais (pilar poligonal assimétrico): o núcleo "
                  "usa os eixos principais e os esforços voltam aos eixos locais da barra"),
    "secao_iyz_assimetrica": ("bloqueia", "seção com Iyz e liberação só em y ou só em z, ou modificadores de inércia "
                              "diferentes em y e z (não se giram para os eixos principais)"),
    "secao_iyz_viga_t": ("aviso", "viga T de borda (D-53): Iyz desprezado, flexão nos eixos locais da barra (a laje ao "
                         "lado impede a flecha lateral; hipótese da D-385, a conferir no CT-C)"),
    "vinculo_restricoes": ("resolve", "GL globais presos"),
    "vinculo_molas": ("resolve", "molas numéricas por GL global"),
    "vinculo_molas_a_conferir": ("aviso", "molas de unidade a conferir (P18, D-18) entram como kN/m e kN·m/rad"),
    "vinculo_mola_regra": ("bloqueia", "mola de pilar fictício sem fórmula conferida (G11 sem barra entrando no pilar; G7 "
                           "com o eixo da viga fora do pilar, seção variando ou sem lance abaixo; D-183, D-375)"),
    "vinculo_mola_medida": ("aviso", "molas G7 e do centroide com G11 desligado pela fórmula medida no Mod-Padrão "
                            "(E do material × coeficiente; hipótese medida, D-183, a confirmar no CT-D1)"),
    "barra_mola_ligacao": ("bloqueia", "flexibilização viga–pilar P1/P2 sem o trecho flexível medido (S.3f, D-188)"),
    "diafragma": ("resolve", "mestre–escravo em UX, UY e RZ (MODELO-ANALITICO 6.2, Q3 (a))"),
    "elo_rigido": ("resolve", "corpo rígido nos 6 GL (mudança de seção do pilar, encontro de vigas, laje até o pilar)"),
    "elo_com_liberacao_offset_ou_carga": ("bloqueia", "elo rígido com liberação, offset ou carga: sem regra no "
                                          "contrato"),
    "elo_conflito": ("bloqueia", "elo rígido com dois nós apoiados, ou ligando nós de diafragmas diferentes"),
    "gl_inativos": ("resolve", "grelha: UZ, RX e RY"),
    "carga_barra": ("resolve", "uniforme global no trecho deformável"),
    "carga_concentrada": ("resolve", "força e momento globais num ponto do trecho deformável (S.3a)"),
    "engastamento_barra": ("resolve", "momento interno constante da barra engastada: curvatura livre imposta, "
                           "hiperestático de protensão (LP.4)"),
    "deformacao_imposta": ("resolve", "deformação axial e curvatura livres da temperatura e da retração (TR.1)"),
    "casca": ("resolve", "casca plana de 4 nós, MITC4 + membrana com drilling (S.7b0, ADR-0012); apoio elástico de "
              "Winkler consistente (S.7b2)"),
    "carga_superficie": ("resolve", "pressão bilinear na normal e carga global uniforme por área (S.7b1)"),
    "casca_invalida": ("bloqueia", "casca empenada, não convexa, degenerada, com nó repetido ou espessura inválida"),
    "casca_gl_inativo": ("bloqueia", "casca em nó com GL inativo (grelha) ou em nó mestre de diafragma"),
}


def elo_elastico(b) -> bool:
    """D-2419: o elo rígido com seção e material é a barra RIGID do TQS (10·E, seção 1 × 1 m): entra como elemento
    elástico, não como corpo rígido (a grelha com `grelha_elo_elastico_tqs`). Os outros módulos seguem vendo o elo."""
    return b.tipo == "elo_rigido" and bool(b.secao_id) and bool(b.material_id)


class Bloqueado(Exception):
    """O snapshot pede algo que o solver ainda não resolve (ou está bloqueado pelo gerador)."""

    def __init__(self, diagnosticos: list[ct.Diagnostico]) -> None:
        self.diagnosticos = diagnosticos
        super().__init__("; ".join(f"{d.codigo}: {d.mensagem}" for d in diagnosticos))

    def __reduce__(self):
        # Volta inteira de um processo de trabalho (07/12/2026): sem isto o pickle refazia a exceção só com a mensagem,
        # o __init__ falhava no processo principal e o ProcessPoolExecutor dava o pool por quebrado («terminated
        # abruptly»): uma grelha bloqueada derrubava o pórtico e tudo o que dependia dele.
        return (type(self), (self.diagnosticos,))


@dataclass(frozen=True)
class ResultadoSnapshot:
    hash_snapshot: str
    caso: str
    conjunto: str
    metodo: str
    modulos: dict[str, tuple[float, float]]                  # material → (E, G) em kN/m²
    deslocamentos: dict[str, tuple[float, ...]]              # nó → (UX, UY, UZ, RX, RY, RZ) globais, m e rad
    reacoes: dict[str, tuple[float, ...]]                    # nó com vínculo → força do apoio na estrutura, kN e kN·m
    esforcos: dict[str, tuple[float, ...]]                   # barra → 12 forças locais nas pontas (elo rígido não tem)
    eixos: dict[str, tuple[tuple[float, float, float], ...]]  # barra → (x, y, z) locais usados
    avisos: tuple[ct.Diagnostico, ...]
    # S.4b: barra → 12 GL locais das pontas do trecho deformável (com os liberados, recuperados da condensação)
    locais: dict[str, tuple[float, ...]] = field(default_factory=dict)
    # S.7b1: casca → esforços por metro no centro, nos eixos locais (`casca.ESFORCOS`: nx, ny, nxy, mx, my, mxy, qx, qy
    # e, S.7b2, solo_x, solo_y, solo_z do apoio elástico)
    cascas: dict[str, tuple[float, ...]] = field(default_factory=dict)
    eixos_cascas: dict[str, tuple[tuple[float, float, float], ...]] = field(default_factory=dict)   # casca → e1, e2, e3
    # S.11e2: barra → força normal da matriz geométrica P-Δ com que o caso foi resolvido (`resolver_snapshot(normais=)`);
    # `combinacoes.esforcos_na_estacao` usa para pôr o binário N·Δ ao longo da barra
    normais: dict[str, float] = field(default_factory=dict)

    def completo(self) -> "ResultadoSnapshot":
        """RR.33: o próprio resultado (o mesmo nome do `ResultadoParcial.completo`)."""
        return self

    def __post_init__(self):
        # PG.57 (23/12/2026): os dicionários grandes de tuplas ficam em matriz (`tabela.Tabela`), com as mesmas chaves e
        # as mesmas tuplas bit a bit quando lidas: o pórtico da OBRA-7 (27 resultados de 110 mil barras) ocupava 5 vezes
        # mais. Também é o que viaja no pickle (PG.55: tupla a tupla, voltar do processo de trabalho passava de 14 GB)
        for c in _COMPACTAVEIS:
            d = getattr(self, c)
            t = compactar(d)
            if t is not d:
                object.__setattr__(self, c, t)


_CAMPOS_RESULTADO = tuple(f for f in ResultadoSnapshot.__dataclass_fields__)
_COMPACTAVEIS = ("deslocamentos", "reacoes", "esforcos", "locais", "cascas")


class MecanismoLocalizado(nu.Mecanismo):
    """K.2e4 (seção 10 do PLANEJAMENTO: mecanismo por rótulas, liberações ou falta de vínculo): o `Mecanismo` do núcleo
    com os GL traduzidos para o snapshot. `locais` = ((nó, GL, elementos de origem do nó), ...); nó interno do trecho
    P1 (só o núcleo o vê) aparece como "interno". A mensagem lista até 8."""

    def __init__(self, snap: ct.AnalysisSnapshot, erro: nu.Mecanismo) -> None:
        locais = []
        for g in erro.gls:
            k, c = divmod(g, 6)
            nos = _nos_em_ordem(snap)                  # A2: a ordem dos nós no problema
            if k < len(nos):
                n = nos[k]
                locais.append((n.id, ct.GLS[c], tuple(sorted({o.elemento_id for o in n.origem}))))
            else:
                locais.append(("interno", ct.GLS[c], ()))
        self.locais = tuple(locais)
        texto = str(erro)
        if locais:
            itens = [f"nó {n} {gl}" + (f" ({', '.join(els)})" if els else "") for n, gl, els in locais[:8]]
            texto += "; GL sem rigidez: " + "; ".join(itens) + ("…" if len(locais) > 8 else "")
        super().__init__(texto, erro.gls)

    def __reduce__(self):                    # ver Bloqueado.__reduce__ (OBRA-11, 07/12/2026): o snapshot não viaja
        return (_mecanismo_localizado, (str(self), self.gls, self.locais))


def _mecanismo_localizado(texto: str, gls: tuple, locais: tuple) -> MecanismoLocalizado:
    """O `MecanismoLocalizado` refeito do pickle, com a mensagem e os locais já traduzidos."""
    e = MecanismoLocalizado.__new__(MecanismoLocalizado)
    nu.Mecanismo.__init__(e, texto, gls)
    e.locais = locais
    return e


def _erro(codigo: str, mensagem: str, elemento: str = "") -> ct.Diagnostico:
    return ct.Diagnostico("erro", codigo, mensagem, elemento)


def capacidades(snap: ct.AnalysisSnapshot, caso: str) -> tuple[list[ct.Diagnostico], list[ct.Diagnostico]]:
    """(erros, avisos) do snapshot para o caso, pela tabela `CAPACIDADES`."""
    erros = []
    if snap.versao_esquema != ct.VERSAO_ESQUEMA:
        erros.append(_erro("S2-ESQUEMA", f"versão do esquema {snap.versao_esquema}, o solver lê a {ct.VERSAO_ESQUEMA}"))
    erros += [_erro("S2-SNAPSHOT", f"snapshot bloqueado pelo gerador: {d.codigo}", d.elemento_id) for d in snap.erros]
    avisos: list[ct.Diagnostico] = [d for d in snap.diagnosticos if d.gravidade != "erro"]   # os do gerador seguem
    casos = {c.id: c for c in snap.casos}
    if caso not in casos:
        erros.append(_erro("S2-CASO", f"caso {caso!r} não está no snapshot ({', '.join(casos) or 'nenhum caso'})"))
        return erros, avisos
    conjunto = casos[caso].conjunto_id
    secoes = {s.id: s for s in snap.secoes}
    materiais = {m.id for m in snap.materiais}
    offsets = {o.id: o for o in snap.offsets}
    nos = {n.id: n for n in snap.nos}
    barras = {b.id for b in snap.barras}
    por_id = {b.id: b for b in snap.barras}
    for c in snap.cargas:
        if c.caso == caso and c.barra_id not in barras:
            erros.append(_erro("S2-CARGA", f"carga {c.id} em barra inexistente ({c.barra_id})"))
        elif c.caso == caso and c.trecho is not None:
            a, b = c.trecho
            if not (0.0 <= a < b <= _comprimento(snap, por_id[c.barra_id], offsets) + 1e-9):
                erros.append(_erro("S2-CARGA", f"carga {c.id}: trecho ({a:g}; {b:g}) fora do trecho deformável da "
                                   f"barra {c.barra_id}"))
    for c in snap.cargas_concentradas:
        if c.caso != caso:
            continue
        b = por_id.get(c.barra_id)
        if b is None or b.tipo == "elo_rigido":
            erros.append(_erro("S2-CARGA", f"carga concentrada {c.id} em barra inexistente ou em elo rígido "
                               f"({c.barra_id})"))
        elif not 0.0 <= c.posicao <= _comprimento(snap, b, offsets) + 1e-9:
            erros.append(_erro("S2-CARGA", f"carga concentrada {c.id} fora do trecho deformável da barra {b.id}"))
    for c in snap.engastamentos:                          # LP.4
        b = por_id.get(c.barra_id)
        if c.caso == caso and (b is None or b.tipo == "elo_rigido"):
            erros.append(_erro("S2-CARGA", f"engastamento {c.id} em barra inexistente ou em elo rígido "
                               f"({c.barra_id})"))
    for c in snap.deformacoes_impostas:                   # TR.1
        b = por_id.get(c.barra_id)
        if c.caso == caso and (b is None or b.tipo == "elo_rigido"):
            erros.append(_erro("S2-CARGA", f"deformação imposta {c.id} em barra inexistente ou em elo rígido "
                               f"({c.barra_id})"))
    for c in snap.cargas_nodais:                          # S.7d
        if c.caso == caso and c.no not in nos:
            erros.append(_erro("S2-CARGA", f"carga nodal {c.id} em nó inexistente ({c.no})"))
    # PG.28 (11/12/2026): as barras com carga numa conta só (antes, cada elo rígido varria todas as cargas: 26 % do
    # pórtico da OBRA-7); a mesma pergunta, o mesmo erro
    com_carga = {c.barra_id for c in snap.cargas}
    vistos: set[str] = set()
    for v in snap.vinculos:
        if v.no in vistos or v.no not in nos:
            erros.append(_erro("S2-VINCULO", f"vínculo {v.id}: nó {v.no} repetido ou inexistente"))
        vistos.add(v.no)
    for b in snap.barras:
        def elemento() -> str:
            return b.origem[0].elemento_id if b.origem else ""
        if b.tipo == "elo_rigido" and not elo_elastico(b):
            if any(b.liberacoes_i) or any(b.liberacoes_j) or b.offset_i or b.offset_j \
                    or b.id in com_carga:
                erros.append(_erro("S2-ELO", f"barra {b.id}: {CAPACIDADES['elo_com_liberacao_offset_ou_carga'][1]}",
                                   elemento()))
            continue
        if b.formulacao != "euler_bernoulli":
            erros.append(_erro("S2-FORMULACAO", f"barra {b.id}: formulação {b.formulacao!r} "
                               f"({CAPACIDADES['barra_timoshenko'][1]})", elemento()))
        molas_b = [m for m in (b.mola_i, b.mola_j) if m is not None]
        if any(not _trecho_p1(m) for m in molas_b):
            erros.append(_erro("S2-MOLA-LIGACAO", f"barra {b.id}: {CAPACIDADES['barra_mola_ligacao'][1]}", elemento()))
        elif molas_b and sum(m.comprimento for m in molas_b) >= _comprimento(snap, b, offsets) - 1e-9:
            erros.append(_erro("S2-MOLA-LIGACAO", f"barra {b.id}: trechos flexíveis P1 maiores que o trecho "
                               "deformável", elemento()))
        for o, no in ((b.offset_i, b.no_i), (b.offset_j, b.no_j)):
            if o is None:
                continue
            if o not in offsets or offsets[o].no_analitico != no:
                erros.append(_erro("S2-OFFSET", f"barra {b.id}: offset {o} inexistente ou de outro nó", elemento()))
            elif not offsets[o].rigido:
                erros.append(_erro("S2-OFFSET", f"barra {b.id}: {CAPACIDADES['offset_flexivel'][1]}", elemento()))
        if conjunto not in dict(b.modificadores):
            erros.append(_erro("S2-CONJUNTO", f"barra {b.id} sem modificadores do conjunto {conjunto!r}", elemento()))
        if b.material_id not in materiais:
            erros.append(_erro("S2-MATERIAL", f"barra {b.id}: material {b.material_id!r} ausente", elemento()))
        s = secoes.get(b.secao_id)
        if s is None:
            erros.append(_erro("S2-SECAO", f"barra {b.id}: seção {b.secao_id!r} ausente", elemento()))
        elif _com_iyz(s) and not _flexao_restrita(b, nos) and _viga_t(s):
            # viga T de borda (D-53): girar faria a carga vertical dar flecha lateral, o que o TQS não mostra. Hipótese
            # adotada (D-385, recomendação seguida pela ordem de não parar; a conferir no CT-C): a mesa só existe com
            # a laje ao lado, que trava o deslocamento lateral da viga no plano dela, então a flexão fica nos eixos
            # locais e o Iyz não entra (flexão com o deslocamento lateral impedido, Boresi e Schmidt, 6.ª ed., cap. 7)
            avisos.append(ct.Diagnostico("aviso", "S2-SECAO-IYZ-T",
                                         f"barra {b.id}: {CAPACIDADES['secao_iyz_viga_t'][1]}", elemento()))
        elif _com_iyz(s) and not _flexao_restrita(b, nos) and not _giravel(b, conjunto) \
                and not _feixe_com_produto(b, conjunto):
            erros.append(_erro("S2-SECAO-IYZ", f"barra {b.id}: {CAPACIDADES['secao_iyz_assimetrica'][1]}", elemento()))
    for v in snap.vinculos:
        if v.mola_regra is not None and v.mola_regra.coeficientes:
            if v.mola_regra.material_id not in materiais:
                erros.append(_erro("S2-MATERIAL", f"vínculo {v.id}: material {v.mola_regra.material_id!r} da mola "
                                   "ausente"))
            avisos.append(ct.Diagnostico("aviso", "S2-MOLA-MEDIDA", f"vínculo {v.id}: "
                                         f"{CAPACIDADES['vinculo_mola_medida'][1]}",
                                         v.origem[0].elemento_id if v.origem else ""))
        elif v.mola_regra is not None:
            erros.append(_erro("S2-MOLA-REGRA", f"vínculo {v.id}: {CAPACIDADES['vinculo_mola_regra'][1]}",
                               v.origem[0].elemento_id if v.origem else ""))
        elif v.molas and v.a_conferir:
            avisos.append(ct.Diagnostico("aviso", "S2-MOLA-A-CONFERIR", f"vínculo {v.id}: "
                                         f"{CAPACIDADES['vinculo_molas_a_conferir'][1]} ({v.unidade_molas})",
                                         v.origem[0].elemento_id if v.origem else ""))
    try:
        _ligacoes(snap)
    except _Conflito as c:
        erros.append(_erro(c.codigo, str(c)))
    erros += _capacidades_cascas(snap, caso, conjunto, nos, materiais)
    return erros, avisos


def _capacidades_cascas(snap, caso, conjunto, nos, materiais) -> list[ct.Diagnostico]:
    """S.7b1: cascas e cargas de superfície do caso."""
    erros = []
    ids = {c.id for c in snap.cascas}
    mestres = {d.mestre for d in snap.diafragmas}
    if len(ids) < len(snap.cascas):
        erros.append(_erro("S7-CASCA", "cascas com id repetido (a carga por casca_id iria para mais de uma)"))
    for c in snap.cascas:
        el = c.origem[0].elemento_id if c.origem else ""
        if len(c.nos) != 4 or len(set(c.nos)) != 4 or any(n not in nos for n in c.nos):
            erros.append(_erro("S7-CASCA", f"casca {c.id}: nós inexistentes ou repetidos "
                               f"({CAPACIDADES['casca_invalida'][1]})", el))
            continue
        if any(not all(nos[n].gl_ativos) or n in mestres for n in c.nos):
            erros.append(_erro("S7-CASCA-GL", f"casca {c.id}: {CAPACIDADES['casca_gl_inativo'][1]}", el))
        if c.material_id not in materiais:
            erros.append(_erro("S2-MATERIAL", f"casca {c.id}: material {c.material_id!r} ausente", el))
            continue
        if conjunto not in dict(c.modificadores):
            erros.append(_erro("S2-CONJUNTO", f"casca {c.id} sem modificadores do conjunto {conjunto!r}", el))
            continue
        fm, ff = dict(c.modificadores)[conjunto]
        try:                                      # geometria e dados pelo próprio elemento (E unitário basta)
            cs.local(cs.Casca((0, 1, 2, 3), 1.0, NU_CONCRETO, c.espessura, f_membrana=fm, f_flexao=ff,
                               kh=c.apoio_elastico[0], kv=c.apoio_elastico[1]),
                      [(nos[n].x, nos[n].y, nos[n].z) for n in c.nos])
        except ValueError as e:
            erros.append(_erro("S7-CASCA", f"casca {c.id}: {e}", el))
    for g in snap.cargas_de_superficie:
        if g.caso == caso and (g.casca_id not in ids or len(g.pressao) != 4 or len(g.q) != 3):
            erros.append(_erro("S7-CARGA", f"carga de superfície {g.id}: casca inexistente ({g.casca_id}) ou "
                               "valores fora do formato (4 pressões nos nós, vetor global de 3)"))
    return erros


def _gauss(parciais, x0: float, x1: float) -> tuple:
    """S.3e (D-184): cargas uniformes parciais (a, b, q) recortadas em [x0, x1] e trocadas por 3 forças nos pontos de
    Gauss-Legendre de cada pedaço. As forças de engastamento da carga concentrada do núcleo são polinômios de grau ≤ 3
    na posição dentro de um elemento prismático, e a regra de 3 pontos é exata até o grau 5 (Abramowitz & Stegun,
    25.4.29): o resultado é exato. Por isso o recorte vem antes, nos cortes do trecho P1 (S.3f), onde a inércia muda."""
    saida = []
    for a, b, q in parciais:
        lo, hi = max(a, x0), min(b, x1)
        if hi - lo <= 0.0:
            continue
        meia = (hi - lo) / 2
        for xi, w in GAUSS_3:
            saida.append((lo + meia * (1.0 + xi), tuple(w * meia * v for v in q), (0.0, 0.0, 0.0)))
    return tuple(saida)


def _propriedades_ligacao_p1(mola: ct.MolaLigacao, base: dict) -> dict:
    """S.13d2 (D-997): propriedades da barra única de ligação P1, do nó do pilar ao nó da viga. Ponto único para a
    rigidez da ligação: a flexão vertical (iy local) é a do P1; área, flexão lateral (iz) e torção (jt) são as da viga.
    D-188 (decisão de 29/11/2026): no TQS a ligação é perpendicular à viga e a rotação vertical da viga passa pela
    torção dela, G·J/L com J = fator·I; aqui a ligação está ao longo da viga, então a mesma rigidez entra como
    E·I_ef/L, I_ef = fator·I·G/E. Fator 0: I_ef = I (hipótese 2 antiga)."""
    iy = mola.inercia
    if mola.fator_torcao > 0.0:
        iy = mola.fator_torcao * mola.inercia * base["g"] / base["e"]
    return dict(base, iy=iy, q=(0.0, 0.0, 0.0), imposta=None)


# VI.10b3n (D-1935): flexão e axial da ligação P1 perpendicular = × a inércia vertical / área da viga (no TQS, o material
# RIGID tem E × 10 e I = 1,2·10⁻⁵ m⁴, no .POR da OBRA-2); num trecho de 0,10 m isso já é rígido (com × 10, o pórtico
# simétrico do teste da fatia de pilar ganhava 10⁻⁴ kN·m fora do plano; com × 100, 10⁻⁵), e × 1000 sobre a inércia
# lateral de 10 m⁴ deu pivô quase nulo na OBRA-2
RIGIDEZ_P1_PERPENDICULAR = 100.0
# D-2594 (VI.11b2c6, FOR0001.POR/.RSX do TQS V26, EST-OP-PROTENDIDAS-19V): a flexão da ligação no plano do piso (eixo vertical)
# é a da seção 1 × 1 m do material RIGID (E × 10): I = 10 × 1/12 m⁴ com o E da viga. Pelos giros dos nós, 0,08333 m⁴ em
# mediana e quartis das barras RIGID com |M| ≥ 1 tf·m. Com 100 × Iy da viga (≈ 0,25) o piso girava a mais no plano
INERCIA_P1_NO_PLANO = 10.0 / 12.0


def _propriedades_ligacao_p1_perpendicular(mola: ct.MolaLigacao, base: dict, iy_viga: float, n: tuple) -> dict:
    """VI.10b3n (D-1935; FOR0001.POR/.RSX do TQS V26, OBRA-2 Modelo IV): a ligação P1 do TQS é um trecho de
    `comprimento` m PERPENDICULAR à viga, na horizontal (barras 508 do P19 e 542 do P23, material RIGID, seção do tipo
    7), e a rotação vertical da viga passa pela TORÇÃO dele. A mesma rigidez da `_propriedades_ligacao_p1`
    (k = E·I_ef/L) entra como G·J/L, J = I_ef·E/G; flexão vertical, corte e axial do trecho são
    rígidos; no plano do piso, a seção do TQS (D-2594). Ao longo da viga
    (D-997), o cortante da viga (a reação no pilar) também fletia o trecho P1: giro extra R·L²/(2·E·I_ef) do nó da viga
    sempre para o lado da barra que cria a ligação, momento espúrio nos pilares e deriva sob cargas verticais (Cobertura
    da OBRA-2: leste uy 0,06 × TQS 0,52 mm). O trecho sai para o lado e a viga volta ao ponto da ligação pelo offset
    rígido: a reação não ganha excentricidade."""
    ief = _propriedades_ligacao_p1(mola, base)["iy"]
    rigida = RIGIDEZ_P1_PERPENDICULAR * max(iy_viga, ief)
    # só importa junto da viga com a inércia de diafragma (10 m⁴); na viga só com a alma (Modelo VI, viga sem laje) os dois
    # valores já são rígidos, e o maior só tira precisão da solução
    no_plano = INERCIA_P1_NO_PLANO if base["iz"] > INERCIA_P1_NO_PLANO else rigida
    return dict(base, a=RIGIDEZ_P1_PERPENDICULAR * max(base["a"], 1e-3), iy=rigida, iz=no_plano,
                jt=ief * base["e"] / base["g"], v_ref=(0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0),
                q=(0.0, 0.0, 0.0), imposta=None)


def _perpendicular_horizontal(t: tuple) -> tuple[float, float, float] | None:
    """Direção horizontal perpendicular ao eixo t da viga (t × z, normalizado); None se a viga é vertical."""
    n = (t[1], -t[0], 0.0)
    m = math.hypot(n[0], n[1])
    return None if m < 1e-9 else (n[0] / m, n[1] / m, 0.0)


def _trecho_p1(m: ct.MolaLigacao) -> bool:
    """Mola de ligação com o trecho flexível P1 medido (S.3f): o solver a modela como trecho de barra."""
    return m.comprimento > 0.0 and m.inercia > 0.0


def _comprimento(snap: ct.AnalysisSnapshot, b: ct.BarraAnalitica, offsets: dict[str, ct.Offset]) -> float:
    """Comprimento do trecho deformável (entre os offsets)."""
    pontas = []
    for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
        n = snap.no(no)
        o = offsets[off].vetor if off in offsets else (0.0, 0.0, 0.0)
        pontas.append((n.x + o[0], n.y + o[1], n.z + o[2]))
    return sum((pontas[1][k] - pontas[0][k]) ** 2 for k in range(3)) ** 0.5


class _Conflito(Exception):
    def __init__(self, codigo: str, mensagem: str) -> None:
        self.codigo = codigo
        super().__init__(mensagem)

    def __reduce__(self):                    # ver Bloqueado.__reduce__
        return (type(self), (self.codigo, self.args[0] if self.args else ""))


def _ligacoes(snap: ct.AnalysisSnapshot) -> tuple[list[tuple[str, str, tuple[bool, ...]]], dict[str, tuple[bool, ...]]]:
    """(mestre, escravo, GL) dos elos e dos diafragmas, e os GL ativos dos mestres de diafragma."""
    nos = {n.id for n in snap.nos}
    pai: dict[str, str] = {}

    def raiz(a: str) -> str:
        while pai.get(a, a) != a:
            a = pai[a]
        return a

    for b in snap.barras:
        if b.tipo == "elo_rigido" and not elo_elastico(b):
            for n in (b.no_i, b.no_j):
                pai.setdefault(n, n)
            ra, rb = raiz(b.no_i), raiz(b.no_j)
            if ra != rb:
                pai[max(ra, rb)] = min(ra, rb)
    grupos: dict[str, list[str]] = {}
    for n in pai:
        grupos.setdefault(raiz(n), []).append(n)
    apoiados = {v.no for v in snap.vinculos}
    diafragma_de: dict[str, str] = {}
    mestres: set[str] = set()
    for d in snap.diafragmas:
        if d.mestre not in nos or any(e not in nos for e in d.escravos):
            raise _Conflito("S2-DIAFRAGMA", f"diafragma {d.id} com nó inexistente")
        if d.mestre in mestres:
            raise _Conflito("S2-DIAFRAGMA", f"nó {d.mestre} mestre de dois diafragmas")
        mestres.add(d.mestre)
        for e in d.escravos:
            if e in diafragma_de:
                raise _Conflito("S2-DIAFRAGMA", f"nó {e} escravo de dois diafragmas")
            diafragma_de[e] = d.id
    nas_barras = {n for b in snap.barras for n in (b.no_i, b.no_j)}
    for m in sorted(mestres):
        if m in nas_barras or m in apoiados or m in diafragma_de:
            raise _Conflito("S2-DIAFRAGMA", f"mestre {m} com barra, vínculo ou escravo de outro diafragma (o mestre "
                            "não tem rigidez própria)")
    lig: list[tuple[str, str, tuple[bool, ...]]] = []
    raiz_de: dict[str, str] = {}
    for membros in grupos.values():
        com_apoio = sorted(m for m in membros if m in apoiados)
        diafs = {diafragma_de[m] for m in membros if m in diafragma_de}
        if len(com_apoio) > 1:
            raise _Conflito("S2-ELO-APOIO", f"elo rígido entre nós apoiados ({', '.join(com_apoio)}): "
                            f"{CAPACIDADES['elo_conflito'][1]}")
        if len(diafs) > 1 or (diafs and com_apoio):
            raise _Conflito("S2-ELO-DIAFRAGMA", f"elo rígido de {min(membros)} com nós em diafragmas diferentes ou "
                            f"com apoio e diafragma: {CAPACIDADES['elo_conflito'][1]}")
        no_diafragma = sorted(m for m in membros if m in diafragma_de)
        r = com_apoio[0] if com_apoio else (no_diafragma[0] if no_diafragma else min(membros))
        for m in sorted(membros):
            raiz_de[m] = r
            if m != r:
                lig.append((r, m, ct.TODOS_GL))
    ativos: dict[str, tuple[bool, ...]] = {}
    for d in snap.diafragmas:
        gl = tuple(g in d.gl for g in ct.GLS)
        ativos[d.mestre] = gl
        for e in sorted(d.escravos):
            if raiz_de.get(e, e) == e:            # o não raiz de um elo já segue a raiz, que está neste diafragma
                lig.append((d.mestre, e, gl))
    return lig, ativos


def _viga_t(s: ct.SecaoAnalitica) -> bool:
    """Seção T de viga com mesa colaborante (D-53): o Iyz não entra (D-385)."""
    return s.forma == "T"


def _com_iyz(s: ct.SecaoAnalitica) -> bool:
    return abs(s.iyz) > IYZ_RELATIVO * max(abs(s.iy), abs(s.iz))


def _giravel(b: ct.BarraAnalitica, conjunto: str) -> bool:
    """Liberações iguais em y e z nas duas pontas e o mesmo modificador em Iy e Iz: girar os eixos não muda nada disso."""
    mods = dict(b.modificadores).get(conjunto)
    simetricas = all(lib[1] == lib[2] and lib[4] == lib[5] for lib in (b.liberacoes_i, b.liberacoes_j))
    return simetricas and (mods is None or mods[1] == mods[2])


def _feixe_com_produto(b: ct.BarraAnalitica, conjunto: str) -> bool:
    """D-2080b: pilar-parede com o tensor de inércia do feixe de faixas nas verticais (Iy, Iz e Iyz com fatores
    próprios, `BarraAnalitica.inercia_faixas` com o par do Iyz) e liberações iguais em y e z: o tensor inteiro é
    conhecido, então os eixos principais dele se acham como os da seção (e os modificadores diferentes não atrapalham)."""
    if conjunto != CONJUNTO_VERTICAL or b.inercia_faixas is None or len(b.inercia_faixas) < 6:
        return False
    return all(lib[1] == lib[2] and lib[4] == lib[5] for lib in (b.liberacoes_i, b.liberacoes_j))


def inercias(b: ct.BarraAnalitica, s: ct.SecaoAnalitica, conjunto: str) -> tuple[float, float, float]:
    """(Iy, Iz, Iyz) da barra no conjunto, nos eixos locais: a seção × modificadores; no pilar-parede com o feixe de
    faixas (D-2080b), o Iyz das verticais × (fA·tyz + oyz), o produto de inércia do próprio feixe (eixo paralelo em
    forma tensorial, I = fA·Σ A·d·dᵀ + f·Σ Iₖ; Pilkey, *Analysis and Design of Elastic Beams*, 2002, seção 1.3)."""
    fa, fiy, fiz, _fj = dict(b.modificadores)[conjunto]
    fiyz = fiy
    if _feixe_com_produto(b, conjunto):
        tyz, oyz = b.inercia_faixas[4:6]
        fiyz = fa * tyz + oyz
    return s.iy * fiy, s.iz * fiz, s.iyz * fiyz


def principais(iy: float, iz: float, iyz: float) -> tuple[float, float, float]:
    """(θ, Iy1, Iz1): eixos principais girados de θ em torno do x local, do y para o z (y1 = y cos θ + z sen θ,
    z1 = −y sen θ + z cos θ), com Iy = ∫z² dA, Iz = ∫y² dA, Iyz = ∫yz dA. tan 2θ = −2 Iyz / (Iy − Iz) e
    Iy1 = (Iy + Iz)/2 + (Iy − Iz)/2 · cos 2θ − Iyz · sen 2θ, Iz1 = Iy + Iz − Iy1 (Gere e Goodno, *Mecânica dos
    Materiais*, 7.ª ed., seções 12.8 e 12.9, transformação e eixos principais dos momentos de inércia)."""
    teta = 0.5 * math.atan2(-2.0 * iyz, iy - iz)
    iy1 = (iy + iz) / 2 + (iy - iz) / 2 * math.cos(2 * teta) - iyz * math.sin(2 * teta)
    return teta, iy1, iy + iz - iy1


def _flexao_restrita(b: ct.BarraAnalitica, nos: dict[str, ct.NoAnalitico]) -> bool:
    """Barra horizontal de grelha (z local vertical) com UX, UY e RZ inativos nas duas pontas: o deslocamento lateral
    e o giro em torno do z local estão impedidos, então a flexão é restrita ao plano vertical e a rigidez é a de Iy em
    torno do y local; Iz e Iyz não entram (flexão assimétrica com o deslocamento lateral impedido: Boresi & Schmidt,
    *Advanced Mechanics of Materials*, 6.ª ed., cap. 7)."""
    ni, nj = nos[b.no_i], nos[b.no_j]
    if any(n.gl_ativos[k] for n in (ni, nj) for k in (0, 1, 5)):
        return False
    _x, _y, z = vista.eixos_locais(b, (ni.x, ni.y, ni.z), (nj.x, nj.y, nj.z))
    return abs(abs(z[2]) - 1.0) < 1e-9


def _aos_locais(esforcos: tuple[float, ...], giro) -> tuple[float, ...]:
    """Esforços nos eixos principais (x, y1, z1) → eixos locais da barra (x, y, z): y = c·y1 − s·z1, z = s·y1 + c·z1."""
    if giro is None:
        return tuple(esforcos)
    c, s = giro
    saida = list(esforcos)
    for k in range(0, 12, 3):
        a, b = esforcos[k + 1], esforcos[k + 2]
        saida[k + 1], saida[k + 2] = c * a - s * b, s * a + c * b
    return tuple(saida)


GAUSS_3 = ((-math.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0), (math.sqrt(0.6), 5.0 / 9.0))


def modulos(fck: float, agregado: str = m6118.AGREGADO_PADRAO) -> tuple[float, float]:
    """(Ecs, Gc) em kN/m²: NBR 6118:2023 8.2.8 e 8.2.9."""
    e = m6118.modulo_secante(fck, agregado) * MPA_KN_M2
    return e, e * G_SOBRE_E


def modulos_do_material(m: ct.MaterialAnalitico, agregado: str = m6118.AGREGADO_PADRAO) -> tuple[float, float]:
    """(E, G) em kN/m² do material do snapshot, sem o fator do pórtico: os próprios (aço, MET.20b2) ou os do concreto."""
    return (m.e_proprio * MPA_KN_M2, m.g_proprio * MPA_KN_M2) if m.e_proprio else modulos(m.fck, agregado)


@dataclass
class _Montado:
    problema: nu.Problema
    conjunto: str
    mods: dict
    partes: dict
    eixos: dict
    girados: dict
    barras: list
    avisos: tuple
    nos: tuple = ()                 # A2: os nós do snapshot na ordem do problema (`_nos_em_ordem`)


@dataclass(frozen=True)
class _RegistroBarra:
    """FL.1: o que `_montar` usou de uma barra e não depende dos modificadores dela (pontas físicas, eixos, nós e
    offsets das pontas no problema, cargas no trecho) e as ligações P1 que ela criou (índice do elemento, nó do pilar,
    nó da viga, braço, mola, direção perpendicular): com outros modificadores, os elementos dela se refazem com as
    mesmas contas, sem montar o problema de novo."""
    a: tuple
    c: tuple
    y: tuple
    z: tuple
    pontas: tuple
    pont: tuple
    engaste: tuple
    engaste_j: tuple | None
    criadas: tuple


def _impostas(snap: ct.AnalysisSnapshot, caso: str) -> dict:
    """TR.1: {barra: (ε0, curvatura livre)} do caso, somadas pelo conteúdo (A2). Na barra com os deslocamentos no plano
    fora do modelo (grelha), ε0 não encontra restrição e não dá esforço: fica 0."""
    soma: dict[str, tuple] = {}
    if not snap.deformacoes_impostas:
        return soma
    sem_plano = {n.id for n in snap.nos if not (n.gl_ativos[0] and n.gl_ativos[1])}
    livres = {b.id for b in snap.barras if b.no_i in sem_plano or b.no_j in sem_plano}
    for c in sorted((c for c in snap.deformacoes_impostas if c.caso == caso), key=ct.chave_de_carga):
        e, k = soma.get(c.barra_id, (0.0, (0.0, 0.0, 0.0)))
        soma[c.barra_id] = (0.0 if c.barra_id in livres else e + c.eps, tuple(k[i] + c.curvatura[i] for i in range(3)))
    return soma


def _propriedades_da_barra(b, s, conjunto: str, mods: dict, q: dict, nos_por_id: dict, y: tuple, z: tuple,
                           impostas: dict):
    """(Iy, propriedades comuns do elemento, (cos, sen) do giro para os eixos principais ou None) da barra `b` no
    conjunto: a seção × modificadores (`inercias`) e os eixos principais quando a seção tem Iyz (S.2b2b-3)."""
    fa, _fiy, _fiz, fj = dict(b.modificadores)[conjunto]
    e, g = mods[b.material_id]
    iy, iz, iyz = inercias(b, s, conjunto)
    v_ref, girado = z, None
    if _com_iyz(s) and not _flexao_restrita(b, nos_por_id) and not _viga_t(s):   # eixos principais (S.2b2b-3)
        teta, iy, iz = principais(iy, iz, iyz)
        c_, s_ = math.cos(teta), math.sin(teta)
        v_ref = tuple(-s_ * y[k] + c_ * z[k] for k in range(3))
        girado = (c_, s_)
    base = dict(e=e, g=g, a=s.area * fa, iz=iz, jt=s.j * fj, v_ref=v_ref, q=tuple(q.get(b.id, (0.0, 0.0, 0.0))))
    if b.id in impostas:                                # TR.1
        base["imposta"] = impostas[b.id]
    return iy, base, girado


def _elemento_da_ligacao_p1(no_pilar: int, no_viga: int, braco: tuple, mola, n_p1, base: dict,
                            iy: float) -> nu.Elemento:
    """A barra da ligação P1 (S.13d2) com as propriedades da barra que a cria: perpendicular à viga (D-1935) quando há
    a direção `n_p1`, senão ao longo dela (D-997)."""
    props = _propriedades_ligacao_p1_perpendicular(mola, base, iy, n_p1) if n_p1 is not None else \
        _propriedades_ligacao_p1(mola, base)
    return nu.Elemento(no_pilar, no_viga, offset_i=braco, **props)


# L.6m2 (28/11/2026, desempenho da grelha não linear): os eixos locais só dependem do v_ref e das pontas; na grelha de
# Branson a mesma barra volta em cada iteração com outra inércia. Guardados pelos bytes exatos da entrada (o mesmo float
# bit a bit, com o sinal do zero), com a mesma conta de `vista.eixos_locais`.
_MEMORIA_EIXOS: dict = {}
MEMORIA_EIXOS_MAX = 20000


def _eixos_locais(b, a, c):
    chave = pickle.dumps((b.v_ref, a, c), protocol=pickle.HIGHEST_PROTOCOL)
    e = _MEMORIA_EIXOS.get(chave)
    if e is None:
        e = vista.eixos_locais(b, a, c)
        # PG.55 (13/12/2026): o limite acompanha o maior problema montado (o mesmo de `nucleo._limite`, PG.29). Com o
        # fixo de 20 mil, o pórtico da OBRA-7 (110 mil barras) recomeçava a memória a cada caso, e cada caso guardava
        # tuplas próprias dos mesmos eixos no resultado (~50 MB por caso, 27 casos nos três pórticos)
        if len(_MEMORIA_EIXOS) >= nu._limite(MEMORIA_EIXOS_MAX):
            _MEMORIA_EIXOS.clear()
        _MEMORIA_EIXOS[chave] = e
    return e


def soltar_memoria_eixos() -> None:
    """PG.55: depois do pórtico, a memória dos eixos volta ao limite fixo (a mesma regra de
    `nucleo.soltar_memorias_grandes`). Só memória: nada muda nas contas."""
    if len(_MEMORIA_EIXOS) > MEMORIA_EIXOS_MAX:
        _MEMORIA_EIXOS.clear()


def _fixidez_valida(fx) -> bool:
    return len(fx) >= 2 and 0.0 < fx[0] < 1.0 and fx[1] > 0.0


def _mola_da_fixidez(fx, e: float, iy: float) -> float:
    """D-2010 (VI.10d8h, OBRA-4, FOR0001.POR/.RSX do TQS V26): engaste parcial na ponta (`fixidez_i`/`fixidez_j` =
    (f, L)) como mola de giro na flexão vertical K = f/(1 − f)·3·E·Iy/L, o fator de fixidez de Monforton e Wu
    (r = 1/(1 + 3EI/(K·L)), *Matrix analysis of semi-rigidly connected frames*, J. Struct. Div. ASCE 89 (ST6), 1963;
    também McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., seção 13.3). Medido na V312 da OBRA-4 no
    P9 («ARE ENG 0.50», vão 4,10 m): K = 3·E·I/L = 2 824 tf·m/rad (giro da seção × giro do nó no .RSX). 0 = sem mola."""
    fx = tuple(fx or ())
    if not _fixidez_valida(fx):
        return 0.0
    return fx[0] / (1.0 - fx[0]) * 3.0 * e * iy / fx[1]


def _com_fixidez(b, pontos, ponta_i, ponta_j, a, c, iy, pont, engaste, engaste_j, base) -> list:
    """O elemento do trecho deformável da barra `b` entre (nó, offset) das pontas, com a mola de giro do engaste
    parcial (D-2010, `_mola_da_fixidez`) condensada dentro do elemento (`nucleo.Elemento.mola_giro`)."""
    mola = (_mola_da_fixidez(getattr(b, "fixidez_i", ()), base["e"], iy),
            _mola_da_fixidez(getattr(b, "fixidez_j", ()), base["e"], iy))
    extra = {"mola_giro": mola} if any(mola) else {}
    lib_i, lib_j = list(b.liberacoes_i), list(b.liberacoes_j)
    art_i, art_j = getattr(b, "articulacao_i", ()), getattr(b, "articulacao_j", ())
    if art_i or art_j:
        # AT.1 (D-2290): articulação em trecho, liberações (fator 0) e molas em série (0 < f < 1) nas pontas
        molas_ponta = []
        for art, em_j in ((art_i, False), (art_j, True)):
            libs, molas = articulacao.molas_e_liberacoes(tuple(art), em_j, base["e"], base["g"], iy, base["iz"],
                                                         base["jt"])
            for gl in libs:
                (lib_j if em_j else lib_i)[gl - (6 if em_j else 0)] = True
            molas_ponta += molas
        if molas_ponta:
            extra["molas_ponta"] = tuple(molas_ponta)
    return [nu.Elemento(ponta_i[0], ponta_j[0], iy=iy, lib_i=tuple(lib_i), lib_j=tuple(lib_j),
                        offset_i=ponta_i[1], offset_j=ponta_j[1], pontuais=pont, engaste=engaste,
                        engaste_j=engaste_j, **extra, **base)]


def _ordem_geometrica(b, pontos, indice, offsets) -> tuple:
    """VI.10b5 (achado C9, D-1226): chave de ordem da barra pela geometria (pontas do trecho, em ordem); o id só separa
    barras sobrepostas. Ver `_montar`."""
    oi = offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0)
    oj = offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0)
    pi, pj = pontos[indice[b.no_i]], pontos[indice[b.no_j]]
    a = (round(pi[0] + oi[0], 6), round(pi[1] + oi[1], 6), round(pi[2] + oi[2], 6))
    c = (round(pj[0] + oj[0], 6), round(pj[1] + oj[1], 6), round(pj[2] + oj[2], 6))
    return ((c, a) if c < a else (a, c), b.id)


FOLGA_VIGAS_ALINHADAS = 0.01                # m, ao longo do eixo (HIPÓTESE entre 5 e 35 mm, D-4454)


def _mesmo_ponto_no_eixo(a, b, t) -> bool:
    """D-1970 e D-4454: as pontas de duas vigas alinhadas (braços a e b, eixo t) no mesmo ponto do pilar: até 1 mm para o lado e até 1 cm
    ao longo do eixo. No TQS (FOR*MSE.GRE), a 5 mm dividem o nó e a P1; a 35 e 50 mm cada viga tem a sua."""
    ao_longo = sum((b[k] - a[k]) * t[k] for k in range(3))
    return abs(ao_longo) <= FOLGA_VIGAS_ALINHADAS + 1e-9 and math.dist(a, [b[k] - ao_longo * t[k] for k in range(3)]) <= 1e-3


def _lados_das_ligacoes(barras, pontos, indice, offsets) -> dict:
    """D-1550: (nó do pilar, viga, ocorrência) → pontos físicos dos lados, quando um trecho da viga tem as duas pontas
    ligadas ao mesmo pilar (viga que atravessa as duas abas de um U ou núcleo, sem nó no meio). Com o braço rígido do
    lado do pilar, o nó único da ligação deixava esse trecho com as duas pontas no mesmo nó (sem rigidez) e o pórtico em
    mecanismo (OBRA-7, 10/12/2026); cada lado ganha o seu nó, como as duas ligações do TQS (D-1421)."""
    lados: dict = {}
    for chave, pontas in _voltas_ao_pilar(barras):
        for b, em_i in pontas:
            no, off = (b.no_i, b.offset_i) if em_i else (b.no_j, b.offset_j)
            o = offsets[off] if off else (0.0, 0.0, 0.0)
            p = pontos[indice[no]]
            fisico = tuple(p[k] + o[k] for k in range(3))
            pts = lados.setdefault(chave, [])
            if all(math.dist(fisico, q) > 1e-6 for q in pts):
                pts.append(fisico)
    return lados


def _voltas_ao_pilar(barras) -> list:
    """[((nó do pilar, viga, ocorrência), ((barra, a ponta no pilar é a i?), idem))]: os trechos da viga que saem de um pilar e voltam
    a ele. D-3377 (EST-OP-NUCLEO, V5 na porta do núcleo em U): o trecho pode ter nós no meio, os das linhas da laje no Modelo VI ou os de
    uma viga que se apoia nele; antes só a barra única contava, e as duas paredes dividiam uma ligação no centro do pilar."""
    da_viga: dict = {}
    no_pilar: dict = {}
    for b in barras:
        if b.tipo != "portico":
            continue
        org = b.origem[0] if b.origem else None
        viga = (org.elemento_id if org else b.id, org.ocorrencia if org else 0)
        molas = tuple(m is not None and bool(m.comprimento) for m in (b.mola_i, b.mola_j))
        da_viga.setdefault(viga, []).append((b, molas))
        for no, tem, em_i in ((b.no_i, molas[0], True), (b.no_j, molas[1], False)):
            if tem:
                no_pilar.setdefault((no, *viga), []).append((b, em_i))
    voltas = []
    for chave, pontas in no_pilar.items():
        if len(pontas) < 2:
            continue
        vizinhas: dict = {}
        for b, molas in da_viga[chave[1:]]:
            for no, tem, em_i in ((b.no_i, molas[0], True), (b.no_j, molas[1], False)):
                if not tem:
                    vizinhas.setdefault(no, []).append((b, em_i))
        vistas: set = set()
        for b, em_i in pontas:
            if (b.id, em_i) in vistas:
                continue
            atual, sai_por_i = b, not em_i               # anda pela viga até uma ponta com ligação ou o fim dela
            while True:
                mola = atual.mola_i if sai_por_i else atual.mola_j
                no = atual.no_i if sai_por_i else atual.no_j
                if mola is not None and mola.comprimento:
                    if no == chave[0]:
                        voltas.append((chave, ((b, em_i), (atual, sai_por_i))))
                        vistas.add((atual.id, sai_por_i))
                    break
                seguintes = [x for x in vizinhas.get(no, ()) if x[0].id != atual.id]
                if len(seguintes) != 1:
                    break
                atual, sai_por_i = seguintes[0][0], not seguintes[0][1]
    return voltas


def _chave_p1(b, no: str, sentido: float, a: tuple, c: tuple, lados_p1: dict) -> tuple:
    """S.13d2/D-1550: a chave da ligação P1 de uma ponta de barra (nó do pilar, viga, ocorrência[, lado])."""
    org = b.origem[0] if b.origem else None
    chave = (no, org.elemento_id if org else b.id, org.ocorrencia if org else 0)
    if chave in lados_p1:
        fisico = a if sentido > 0 else c
        chave = chave + (min(range(len(lados_p1[chave])), key=lambda k: math.dist(fisico, lados_p1[chave][k])),)
    return chave


def _ligacoes_de_viga_continua(barras, pontos, indice, offsets, lados_p1, excentrica_fica: bool = True) -> set:
    """D-1938: chaves das ligações P1 divididas pelas duas barras da mesma viga, dos dois lados do pilar (sentidos
    opostos ao longo do eixo): a viga atravessa o pilar. Viga que termina no pilar (uma ponta só) fica fora.

    D-2045 (OBRA-9, P12 da Superior, .RSX do TQS V22 caso VTN): a V211 passa ao lado do P12 e liga no cruzamento com a
    V205, 13 cm antes da projeção do centro (D-2042, barras 520/521 com offset (0,08; −0,13) no nó do pilar). O braço
    ao longo da viga aponta para dentro do vão numa barra e para trás na outra: não é o trecho rígido até a face. Com o
    braço do lado da viga a excentricidade da carga passava pela P1 e o P12 levava 16,5 × TQS 23,5 kN·m; com o braço
    do lado do pilar, 23,0. `excentrica_fica` = critério `portico_p1_braco_excentrico_no_pilar`."""
    sentidos: dict = {}
    fora: set = set()
    for b in barras:
        li = b.mola_i.comprimento if b.mola_i is not None else 0.0
        lj = b.mola_j.comprimento if b.mola_j is not None else 0.0
        if not li and not lj:
            continue
        oi = offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0)
        oj = offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0)
        pi, pj = pontos[indice[b.no_i]], pontos[indice[b.no_j]]
        a = tuple(pi[k] + oi[k] for k in range(3))
        c = tuple(pj[k] + oj[k] for k in range(3))
        L = math.dist(a, c)
        if L <= 0.0:
            continue
        tx = tuple((c[k] - a[k]) / L for k in range(3))
        for no, lm, sentido, o in ((b.no_i, li, 1.0, oi), (b.no_j, lj, -1.0, oj)):
            if lm:
                chave = _chave_p1(b, no, sentido, a, c, lados_p1)
                t = tuple(sentido * x for x in tx)
                sentidos.setdefault(chave, []).append(t)
                if len(chave) > 3:           # D-3377: viga que cruza duas paredes do pilar: cada nó fica no eixo da parede dele
                    fora.add(chave)
                # D-2045: braço ao longo da viga para TRÁS da barra (o ponto da ligação deslocado ao longo do eixo, D-2042,
                # e não o trecho rígido até a face): a ligação fica com o braço do lado do pilar
                if sum(o[k] * t[k] for k in range(3)) < -1e-6 and excentrica_fica:
                    fora.add(chave)
    return {ch for ch, ts in sentidos.items()
            if ch not in fora and any(sum(u[k] * v[k] for k in range(3)) < -0.99 for u in ts for v in ts)}


def _nos_em_ordem(snap: ct.AnalysisSnapshot) -> tuple:
    """A2 (revisão do código, 10/12/2026; lição do VI.10b5, D-1226): os nós na ordem da geometria, não na do id. O id
    do nó de apoio da grelha leva o id do pilar e da viga (UUID, muda a cada importação), e a ordem dos nós decide a
    numeração dos GL, a permutação da fatoração e, com ela, o último dígito da solução. Chave: coordenadas (6 casas) e,
    para nós coincidentes (apoios independentes, G7/G11), as outras pontas das barras e os nós das cascas que chegam
    neles; o id só separa nós com tudo isso igual. Guardada na instância, como o `_indice` das combinações."""
    ordem = snap.__dict__.get("_nos_em_ordem")
    if ordem is not None:
        return ordem
    xyz = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
    vizinhos: dict = {}
    for b in snap.barras:
        vizinhos.setdefault(b.no_i, []).append((0, b.tipo, xyz.get(b.no_j)))
        vizinhos.setdefault(b.no_j, []).append((0, b.tipo, xyz.get(b.no_i)))
    for c in snap.cascas:
        outros = tuple(sorted(xyz.get(n) for n in c.nos))
        for n in c.nos:
            vizinhos.setdefault(n, []).append((1, "casca", outros))
    ordem = tuple(sorted(snap.nos, key=lambda n: (xyz[n.id], tuple(sorted(vizinhos.get(n.id, ()))), n.id)))
    object.__setattr__(snap, "_nos_em_ordem", ordem)
    return ordem


def _cascas_em_ordem(snap: ct.AnalysisSnapshot) -> tuple:
    """A2: as cascas na ordem da geometria (coordenadas dos nós), não na do id (que leva o do muro): a ordem decide a
    soma das rigidezes na montagem."""
    ordem = snap.__dict__.get("_cascas_em_ordem")
    if ordem is None:
        xyz = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
        ordem = tuple(sorted(snap.cascas, key=lambda c: (tuple(sorted(xyz[n] for n in c.nos)),
                                                         tuple(xyz[n] for n in c.nos), c.id)))
        object.__setattr__(snap, "_cascas_em_ordem", ordem)
    return ordem


def _nodais(snap: ct.AnalysisSnapshot, caso: str, indice: dict) -> dict:
    """S.7d: as cargas nodais do caso, somadas por nó (índice do núcleo → 6 componentes)."""
    nodais: dict[int, list[float]] = {}
    for c in sorted((c for c in snap.cargas_nodais if c.caso == caso), key=ct.chave_de_carga):
        acc = nodais.setdefault(indice[c.no], [0.0] * 6)
        for k, v in enumerate((*c.forca, *c.momento)):
            acc[k] += v
    return {k: tuple(v) for k, v in nodais.items()}


def _cargas_uniformes(snap: ct.AnalysisSnapshot, caso: str, com_parciais: bool = False):
    """{barra: [qx, qy, qz]} das cargas uniformes da barra inteira no caso, somadas pelo conteúdo (A2); com
    `com_parciais`, também {barra: [(a, b, q)]} das parciais (S.3e)."""
    q: dict[str, list[float]] = {}
    parciais: dict[str, list] = {}
    for c in sorted((c for c in snap.cargas if c.caso == caso), key=ct.chave_de_carga):    # A2: soma pelo conteúdo
        if c.trecho is None:
            acc = q.setdefault(c.barra_id, [0.0, 0.0, 0.0])
            for k in range(3):
                acc[k] += c.q[k]
            continue
        parciais.setdefault(c.barra_id, []).append((c.trecho[0], c.trecho[1], tuple(c.q)))
    return (q, parciais) if com_parciais else q


def cargas_das_barras(snap: ct.AnalysisSnapshot, caso: str) -> tuple:
    """As cargas das barras no caso, por barra: (uniformes, parciais, concentradas, curvatura livre, a da ponta j)."""
    q, parciais = _cargas_uniformes(snap, caso, com_parciais=True)
    pontuais: dict[str, list] = {}
    for c in sorted((c for c in snap.cargas_concentradas if c.caso == caso), key=ct.chave_de_carga):
        pontuais.setdefault(c.barra_id, []).append((c.posicao, tuple(c.forca), tuple(c.momento)))
    engastes: dict[str, list[float]] = {}               # LP.4: curvatura livre (hiperestático de protensão)
    engastes_j: dict[str, list[float]] = {}             # LP.4c: a ponta j quando varia linear ao longo da barra
    for c in sorted((c for c in snap.engastamentos if c.caso == caso), key=ct.chave_de_carga):
        acc = engastes.setdefault(c.barra_id, [0.0, 0.0, 0.0])
        acc_j = engastes_j.setdefault(c.barra_id, [0.0, 0.0, 0.0])
        mj = c.momento if getattr(c, "momento_j", None) is None else c.momento_j
        for k in range(3):
            acc[k] += c.momento[k]
            acc_j[k] += mj[k]
    return q, parciais, pontuais, engastes, engastes_j


def cargas_da_barra(bid: str, parciais: dict, pontuais: dict, engastes: dict, engastes_j: dict) -> tuple:
    """(concentradas, com as parciais nos pontos de Gauss; curvatura livre; a da ponta j ou None) do elemento da barra."""
    engaste = tuple(engastes.get(bid, (0.0, 0.0, 0.0)))
    engaste_j = tuple(engastes_j[bid]) if bid in engastes_j and engastes_j[bid] != engastes[bid] else None
    return tuple(pontuais.get(bid, ())) + _gauss(parciais.get(bid, ()), 0.0, math.inf), engaste, engaste_j


def _montar(snap: ct.AnalysisSnapshot, caso: str, agregado: str, registro: dict | None = None) -> _Montado:
    """O `nucleo.Problema` de um caso do snapshot (rigidez do conjunto do caso e as cargas dele), com o que a leitura
    dos resultados precisa. `Bloqueado` se a tabela de capacidades não permite. `registro` (FL.1): recebe, por barra,
    o que refaz os elementos dela com outros modificadores (`ResolucaoComTrocas`)."""
    erros, avisos = capacidades(snap, caso)
    if erros:
        raise Bloqueado(erros)
    conjunto, articulado = next((c.conjunto_id, c.articulado) for c in snap.casos if c.id == caso)
    if articulado:                                      # PRE.6a (ADR-0022): as pontas que giram livres neste caso
        snap = articulacao.no_caso_articulado(snap)
    nos_ordem = _nos_em_ordem(snap)
    indice = {n.id: k for k, n in enumerate(nos_ordem)}
    pontos = [(n.x, n.y, n.z) for n in nos_ordem]
    secoes = {s.id: s for s in snap.secoes}
    mods = {m.id: tuple(m.fator_e * x for x in modulos_do_material(m, agregado)) for m in snap.materiais}   # D-261
    offsets = {o.id: o.vetor for o in snap.offsets}
    q, parciais, pontuais, engastes, engastes_j = cargas_das_barras(snap, caso)
    impostas = _impostas(snap, caso)
    elementos, eixos, girados, partes = [], {}, {}, {}
    nos_por_id = {n.id: n for n in snap.nos}
    # VI.10b5 (achado C9, D-1226): as barras na ordem da geometria, não na do id (que leva o UUID do elemento e muda a
    # cada importação). A ordem decide quem cria a ligação P1 do apoio intermediário (S.13d2: o nó próprio da viga fica
    # do lado da barra que chega primeiro, com a mola e a seção dela); pela ordem dos ids, a mesma obra mudava de
    # resultado de uma rodada para outra
    barras = sorted((b for b in snap.barras if b.tipo != "elo_rigido" or elo_elastico(b)),  # o elo vira ligação
                    key=lambda b: _ordem_geometrica(b, pontos, indice, offsets))
    ligacoes_p1: dict = {}           # S.13d2: (nó do pilar, viga, ocorrência) → (nó da viga, L, eixo, braço D-1550)
    # D-1970: vigas diferentes alinhadas dos dois lados do pilar, no mesmo ponto, dividem a ligação P1 (como a viga
    # contínua da D-997); critério `portico_p1_vigas_alinhadas`, já resolvido pelo modelo no snapshot
    alinhadas_p1 = any(x.chave == "portico_p1_vigas_alinhadas" and float(x.valor) >= 0.5 for x in snap.parametros)
    # VI.10b3n (D-1935): ligação P1 perpendicular à viga, pela torção, como o TQS; critério `portico_p1_perpendicular`
    # (padrão 1; 0 volta ao trecho ao longo da viga da D-997). Sem o parâmetro no snapshot: ao longo (snapshots antigos)
    perpendicular_p1 = any(x.chave == "portico_p1_perpendicular" and float(x.valor) >= 0.5 for x in snap.parametros)
    lados_p1 = _lados_das_ligacoes(barras, pontos, indice, offsets)
    # VI.10b3o2 (D-1938): viga contínua pelo pilar (as duas barras da mesma viga dividem a ligação) com a P1
    # perpendicular: o braço AO LONGO da viga fica do lado da viga, como no .POR do TQS; critério
    # `portico_p1_braco_viga_continua` (padrão 1; 0 = braço inteiro do lado do pilar, D-1550)
    braco_continua = perpendicular_p1 and any(x.chave == "portico_p1_braco_viga_continua" and float(x.valor) >= 0.5
                                              for x in snap.parametros)
    excentrica = any(x.chave == "portico_p1_braco_excentrico_no_pilar" and float(x.valor) >= 0.5 for x in snap.parametros)
    continuas_p1 = _ligacoes_de_viga_continua(barras, pontos, indice, offsets, lados_p1, excentrica) \
        if braco_continua else set()
    for b in barras:
        oi = offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0)
        oj = offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0)
        pi, pj = pontos[indice[b.no_i]], pontos[indice[b.no_j]]
        a = tuple(pi[k] + oi[k] for k in range(3))
        c = tuple(pj[k] + oj[k] for k in range(3))
        x, y, z = _eixos_locais(b, a, c)
        if x == (0.0, 0.0, 0.0):
            raise Bloqueado([_erro("S2-BARRA-NULA", f"barra {b.id} sem comprimento deformável")])
        eixos[b.id] = (x, y, z)
        iy, base, girado = _propriedades_da_barra(b, secoes[b.secao_id], conjunto, mods, q, nos_por_id, y, z,
                                                  impostas)
        if girado is not None:
            girados[b.id] = girado
        pont, engaste, engaste_j = cargas_da_barra(b.id, parciais, pontuais, engastes, engastes_j)
        li = b.mola_i.comprimento if b.mola_i is not None else 0.0
        lj = b.mola_j.comprimento if b.mola_j is not None else 0.0
        if not li and not lj:
            pontas = [(indice[b.no_i], tuple(oi)), (indice[b.no_j], tuple(oj))]
            els = _com_fixidez(b, pontos, pontas[0], pontas[1], a, c, iy, pont, engaste, engaste_j, base)
            partes[b.id] = (len(elementos), len(elementos) + len(els) - 1)
            elementos.extend(els)
            if registro is not None:
                registro[b.id] = _RegistroBarra(a, c, y, z, tuple(pontas), pont, engaste, engaste_j, ())
            continue
        # S.13d2 (D-997, decisão do Eng. Rodrigo em 29/11/2026; .POR do TQS V26 lido no S.11b e rodada FRONTEIRA): a
        # ligação P1 é UMA barra de `comprimento` m entre o nó do pilar e um nó próprio da viga, ao longo do eixo da viga,
        # com a inércia P1 na flexão vertical; a viga é contínua no nó dela. As barras da mesma viga dos dois lados de
        # um apoio intermediário dividem a ligação (antes, D-188, cada lado tinha o seu trecho flexível em série, e a
        # continuidade da viga passava por dois trechos flexíveis). O trecho deformável da viga não muda: o nó da viga
        # fica a `comprimento` do nó do pilar e o offset da ponta é recontado para a ponta física continuar a mesma.
        L = math.dist(a, c)
        tx = tuple((c[k] - a[k]) / L for k in range(3))
        pontas = []
        criadas = []                     # FL.1: as ligações P1 que esta barra cria (as propriedades vêm dela)
        for no, o, mola, lm, sentido in ((b.no_i, oi, b.mola_i, li, 1.0), (b.no_j, oj, b.mola_j, lj, -1.0)):
            if not lm:
                pontas.append((indice[no], tuple(o)))
                continue
            org = b.origem[0] if b.origem else None
            chave = (no, org.elemento_id if org else b.id, org.ocorrencia if org else 0)
            if chave in lados_p1:            # D-1550: viga que entra duas vezes no mesmo pilar (abas do U): um nó por lado
                fisico = a if sentido > 0 else c
                chave = chave + (min(range(len(lados_p1[chave])),
                                     key=lambda k: math.dist(fisico, lados_p1[chave][k])),)
            if chave not in ligacoes_p1 and alinhadas_p1:
                # D-1970: outra viga alinhada, do outro lado do mesmo pilar, já criou a ligação no mesmo ponto
                t = tuple(sentido * x for x in tx)
                for ch, (_k, _l, t0, braco0) in ligacoes_p1.items():
                    if ch[0] == no and sum(t0[k] * t[k] for k in range(3)) < -0.9999 and _mesmo_ponto_no_eixo(braco0, o, t):
                        chave = ch
                        break
            if chave not in ligacoes_p1:
                # do nó do pilar para dentro da barra que cria a ligação (a outra barra da mesma viga, do outro lado do
                # apoio, liga no mesmo nó da viga pelo offset recontado)
                # D-1550 (VI.10d8, .POR da OBRA-4): no TQS o trecho rígido fica do lado do PILAR (centro do pilar →
                # ponto da ligação → 0,10 m flexível → nó da viga). O braço rígido é o offset da ponta da barra que
                # cria a ligação e entra como offset da própria ligação; assim o giro de um pilar largo (núcleo,
                # pilar-parede) vira deslocamento vertical da ponta da viga, como no TQS. Antes o braço ficava do
                # lado da viga, depois da ligação, e o acoplamento pelo giro se perdia (pórtico mais flexível)
                t = tuple(sentido * x for x in tx)
                p = pontos[indice[no]]
                braco = tuple(o)
                k_viga = len(pontos)
                n_p1 = _perpendicular_horizontal(t) if perpendicular_p1 else None
                if n_p1 is not None:
                    # VI.10b3n (D-1935): o nó da viga sai `lm` m para o lado, na horizontal; a viga volta ao ponto
                    # da ligação pelo offset rígido (barras 508/509 do P19 no .POR da OBRA-2)
                    desvio = tuple(lm * n_p1[k] for k in range(3))
                    if chave in continuas_p1:
                        # D-1938 (barra 396 do P9 da OBRA-2: nó 363 da viga na projeção do centro do pilar, barras
                        # 395/397 com offsets −0,085/+0,085): na viga contínua o nó da viga fica na projeção do
                        # centro do pilar no eixo dela; o braço ao longo da viga é offset de cada barra e gira com o
                        # nó da viga, não com o pilar. Só a parte do braço fora do eixo da viga fica do lado do pilar
                        ao_longo = sum(braco[k] * t[k] for k in range(3))
                        braco = tuple(braco[k] - ao_longo * t[k] for k in range(3))
                else:
                    # D-997 (hipótese 2 da D-188 mantida): só a flexão vertical é a do P1; área, flexão lateral e
                    # torção da ligação são as da viga (×10 nelas mudou o N do P7 da FRONTEIRA em menos de 0,1 tf)
                    desvio = tuple(lm * t[k] for k in range(3))
                pontos.append(tuple(p[k] + braco[k] + desvio[k] for k in range(3)))
                ligacoes_p1[chave] = (k_viga, desvio, t, braco)
                criadas.append((len(elementos), indice[no], k_viga, braco, mola, n_p1))
                elementos.append(_elemento_da_ligacao_p1(indice[no], k_viga, braco, mola, n_p1, base, iy))
            k_viga, desvio0, t, braco = ligacoes_p1[chave]
            pontas.append((k_viga, tuple(o[k] - braco[k] - desvio0[k] for k in range(3))))
        els = _com_fixidez(b, pontos, pontas[0], pontas[1], a, c, iy, pont, engaste, engaste_j, base)
        partes[b.id] = (len(elementos), len(elementos) + len(els) - 1)
        elementos.extend(els)
        if registro is not None:
            registro[b.id] = _RegistroBarra(a, c, y, z, tuple(pontas), pont, engaste, engaste_j, tuple(criadas))
    restricoes, molas, acopladas, entre_nos = {}, {}, {}, []
    for v in snap.vinculos:
        k = indice[v.no]
        restricoes[k] = tuple(bool(r) for r in v.restricoes)
        ks = [0.0] * 6
        for gl, valor in v.molas:
            ks[ct.GLS.index(gl)] += float(valor)
        termos = [(ct.GLS.index(a), ct.GLS.index(b), float(valor)) for a, b, valor in v.acopladas]      # SE.3b
        entre_nos += [(6 * k + ct.GLS.index(a), 6 * indice[outro] + ct.GLS.index(b), float(valor)) for a, outro, b, valor in v.entre_nos]
        if v.mola_regra is not None and v.mola_regra.coeficientes:     # D-183: k = E × coeficiente
            e_mola = mods[v.mola_regra.material_id][0]
            for a, b, coef in v.mola_regra.coeficientes:
                ia, ib = ct.GLS.index(a), ct.GLS.index(b)
                if ia == ib:
                    ks[ia] += e_mola * coef
                else:
                    termos.append((ia, ib, e_mola * coef))
        if termos:
            acopladas[k] = tuple(termos)
        if any(ks):
            molas[k] = tuple(ks)
    ativos = {indice[n.id]: tuple(n.gl_ativos) for n in nos_ordem if not all(n.gl_ativos)}
    pares, mestres = _ligacoes(snap)
    for m, gl in mestres.items():
        base = ativos.get(indice[m], ct.TODOS_GL)
        ativos[indice[m]] = tuple(a and g for a, g in zip(base, gl))
    ligacoes = [nu.Ligacao(indice[m], indice[e], gl) for m, e, gl in pares]
    pressoes: dict[str, list[float]] = {}
    globais: dict[str, list[float]] = {}
    for g in sorted((g for g in snap.cargas_de_superficie if g.caso == caso), key=ct.chave_de_carga):
        acc = pressoes.setdefault(g.casca_id, [0.0] * 4)
        for k in range(4):
            acc[k] += g.pressao[k]
        acc = globais.setdefault(g.casca_id, [0.0] * 3)
        for k in range(3):
            acc[k] += g.q[k]
    cascas = []
    for c in _cascas_em_ordem(snap):
        fm, ff = dict(c.modificadores)[conjunto]
        cascas.append(cs.Casca(tuple(indice[n] for n in c.nos), mods[c.material_id][0], NU_CONCRETO, c.espessura,
                               tuple(pressoes.get(c.id, (0.0,) * 4)), tuple(globais.get(c.id, (0.0,) * 3)), fm, ff,
                               *c.apoio_elastico))
    problema = nu.Problema(pontos, elementos, restricoes, _nodais(snap, caso, indice), molas, ativos,
                           ligacoes, acopladas, cascas, molas_entre_nos=tuple(entre_nos))
    return _Montado(problema, conjunto, mods, partes, eixos, girados, barras, tuple(avisos), nos_ordem)


def _com_momento_imposto(problema, r, barras, partes):
    """AT.2c (D-2295): 2.ª passada do engastamento parcial por momento imposto da grelha do TQS V26 (rodada AT.2b,
    EST-ART-E10/E05/F05: M = f·M_el em cada ponta de viga no pilar). Da 1.ª passada (`r`, elástica) sai o momento
    M_el da ponta (flexão em torno do y local, GL 4 na ponta i e 10 na j); a ponta fica rotulada nesse GL, a barra
    recebe f·M_el como momento concentrado na ponta do trecho deformável (o mesmo que a ponta recebia do nó) e o nó
    recebe −f·M_el (par autoequilibrado). Com f = 1 o resultado é o elástico; com f = 0, a rótula. Devolve o problema
    da 2.ª passada e {(elemento, GL local): f·M_el} para o esforço da ponta."""
    els = list(problema.elementos)
    cargas = dict(problema.cargas)
    impostos: dict[tuple[int, int], float] = {}
    for b in barras:
        for ponta, campo in ((0, b.momento_imposto_i), (1, b.momento_imposto_j)):
            if not campo or b.id not in partes:
                continue
            f = min(max(float(campo[0]), 0.0), 1.0)
            k = partes[b.id][ponta]
            el = els[k]
            L, rot, *_resto = nu._geometria(el, problema.nos)
            m_loc = np.zeros(3)
            m_loc[1] = f * float(r.esforcos[k][4 + 6 * ponta])
            impostos[(k, 4 + 6 * ponta)] = float(m_loc[1])
            m_glob = tuple(float(x) for x in np.ascontiguousarray(rot[0:3, 0:3]).T @ m_loc)
            lib = list(el.lib_j if ponta else el.lib_i)
            lib[4] = True
            no = el.j if ponta else el.i
            el = replace(el, pontuais=el.pontuais + ((L if ponta else 0.0, (0.0, 0.0, 0.0), m_glob),),
                         **{"lib_j" if ponta else "lib_i": tuple(lib)})
            els[k] = el
            atual = list(cargas.get(no, (0.0,) * 6))
            for g in range(3):
                atual[3 + g] -= m_glob[g]
            cargas[no] = tuple(atual)
    return replace(problema, elementos=els, cargas=cargas), impostos


def resolver_snapshot(snap: ct.AnalysisSnapshot, caso: str, *, agregado: str = m6118.AGREGADO_PADRAO,
                      metodo: str = "auto", normais: dict[str, float] | None = None) -> ResultadoSnapshot:
    """Resolve um caso do snapshot. `Bloqueado` com os diagnósticos se a tabela de capacidades não permite;
    `nucleo.Mecanismo` se a estrutura é hipostática. `normais`: força normal por barra (kN, tração positiva) para a
    matriz geométrica P-Δ (S.11e, ADR-0015; `p_delta`), a mesma em todos os trechos da barra."""
    m = _montar(snap, caso, agregado)
    if normais:
        # S.11e3f (D-1053): matriz geométrica consistente ou «corda» pelo critério levado no snapshot (sem o parâmetro,
        # snapshot antigo: a «corda» do ADR-0015)
        consistente = any(x.chave == "p_delta_matriz_consistente" and float(x.valor) >= 0.5 for x in snap.parametros)
        els = m.problema.elementos
        for bid, n in normais.items():
            if bid in m.partes and n:
                a, b = m.partes[bid]
                for k in range(a, b + 1):
                    els[k] = replace(els[k], n_geo=float(n), kg_consistente=consistente)
    return _resolver_montado(snap, snap.hash, caso, m, metodo, normais)


def _resolver_montado(snap, hash_: str, caso: str, m: _Montado, metodo: str, normais=None,
                      dados: list | None = None, parcial: bool = False, guardadas: tuple | None = None):
    """O resto do `resolver_snapshot` com o problema montado: resolve e lê os resultados por barra, nó e casca.
    `dados` (FL.1): os `_Dados` dos elementos de `m.problema`, já feitos (`nucleo.dados_dos_elementos`).
    `parcial` (RR.33, só com `dados`): um `ResultadoParcial`, só com os esforços das barras lidos.
    `guardadas` (RR.34, só com `dados`): as duas `nucleo.MontagemGuardada` (1.ª e 2.ª passada do momento imposto)."""
    partes, barras = m.partes, m.barras
    try:
        # sem `dados`, a chamada de antes (testes trocam o `nu.resolver` por um de dois argumentos)
        if dados is None:
            r = nu.resolver(m.problema, metodo)
        else:
            # RR.33: a 1.ª passada do momento imposto só dá os esforços das pontas; os nós se leem no fim
            r = nu.resolver_parcial(m.problema, metodo, dados, guardadas[0] if guardadas else None)
        if any(b.momento_imposto_i or b.momento_imposto_j for b in barras):
            problema2, impostos = _com_momento_imposto(m.problema, r, barras, partes)
            if dados is None:
                r = nu.resolver(problema2, metodo)
            else:
                # RR.31 (16/12/2026): na 2.ª passada só os elementos das pontas com momento imposto mudam (rótula no
                # GL 4/10 e o momento na ponta); os outros reaproveitam os `_Dados` da 1.ª, que são os mesmos (as
                # mesmas contas de `nucleo._dados_do_elemento`)
                dados2 = list(dados)
                for k in {k for k, _gl in impostos}:
                    el = problema2.elementos[k]
                    dados2[k] = nu._Dados(el, problema2.nos, nu._rigidez_do_elemento(el, problema2.nos))
                r = nu.resolver_parcial(problema2, metodo, dados2, guardadas[1] if guardadas else None)
            # a ponta rotulada devolve 0 no GL liberado; o momento da seção da ponta é o imposto
            # RR.37: com `dados`, os esforços da 2.ª passada (`nucleo.Esforcos`) trocam no lugar, sem virar tuplas
            esforcos = list(r.esforcos) if dados is None else r.esforcos
            for (k, gl), valor in impostos.items():
                e = list(esforcos[k])
                e[gl] += valor
                esforcos[k] = tuple(e)
            if dados is None:
                r = replace(r, esforcos=esforcos)
            else:
                r.esforcos = esforcos
    except nu.Mecanismo as erro:
        raise MecanismoLocalizado(snap, erro) from erro
    if parcial:
        return ResultadoParcial(snap, hash_, caso, m, r, normais)
    return _ler_resultado(snap, hash_, caso, m, r if dados is None else r.resultado(), normais)


def _esforcos_das_barras(m: _Montado, esforcos) -> dict:
    partes, girados = m.partes, m.girados
    return {b.id: _aos_locais(esforcos[partes[b.id][0]][:6] + esforcos[partes[b.id][1]][6:], girados.get(b.id))
            for b in m.barras}


def _ler_resultado(snap, hash_: str, caso: str, m: _Montado, r, normais) -> ResultadoSnapshot:
    partes, girados, barras = m.partes, m.girados, m.barras
    vinculados = {v.no for v in snap.vinculos}
    return ResultadoSnapshot(
        hash_, caso, m.conjunto, r.metodo, m.mods,
        {n.id: r.deslocamentos[k] for k, n in enumerate(m.nos)},
        {n.id: r.reacoes[k] for k, n in enumerate(m.nos) if n.id in vinculados},
        _esforcos_das_barras(m, r.esforcos),
        m.eixos, tuple(m.avisos),
        {b.id: _aos_locais(r.deslocamentos_locais[partes[b.id][0]][:6] + r.deslocamentos_locais[partes[b.id][1]][6:],
                           girados.get(b.id)) for b in barras},
        {c.id: tuple(float(e[k]) for k in cs.ESFORCOS) for c, e in zip(_cascas_em_ordem(snap), r.cascas)},
        {c.id: tuple(tuple(e["eixos"][3 * k:3 * k + 3]) for k in range(3))
         for c, e in zip(_cascas_em_ordem(snap), r.cascas)},
        {b: float(n) for b, n in (normais or {}).items() if n and b in m.partes})


class ResultadoParcial:
    """RR.33 (16/12/2026, desempenho das flechas do processamento global): o resultado de uma iteração da grelha não
    linear com só o que a iteração lê (caso, módulos, eixos e os esforços das barras, os mesmos do `ResultadoSnapshot`);
    `completo()` dá o `ResultadoSnapshot` inteiro, o mesmo do `_resolver_montado` sem `parcial`. Nas iterações que não
    são a última, os deslocamentos dos nós e os locais das barras não se leem."""

    def __init__(self, snap, hash_, caso, m, r, normais) -> None:
        self._args = (snap, hash_, caso, m, r, normais)
        self.caso, self.modulos, self.eixos = caso, m.mods, m.eixos
        self._esforcos = None

    @property
    def esforcos(self) -> dict:
        """Os esforços das barras (os de `ResultadoSnapshot.esforcos`), feitos na 1.ª leitura (RR.37)."""
        if self._esforcos is None:
            _snap, _h, _c, m, r, _n = self._args
            self._esforcos = _esforcos_das_barras(m, r.esforcos)
        return self._esforcos

    def ponta_i(self, ids) -> tuple[np.ndarray, np.ndarray]:
        """RR.37 (16/12/2026, flechas do processamento global): (Fz, My) na ponta i das barras `ids`, os mesmos
        números de `esforcos[b][2]` e `esforcos[b][4]` (eixos locais, com o giro de `_aos_locais` nas mesmas contas),
        lidos direto da pilha dos esforços do núcleo, sem as tuplas de todos os elementos."""
        _snap, _h, _c, m, r, _n = self._args
        es = r.esforcos
        if self._esforcos is not None or not isinstance(es, nu.Esforcos):
            f = self.esforcos
            return (np.array([f[b][2] for b in ids], dtype=float), np.array([f[b][4] for b in ids], dtype=float))
        partes, girados = m.partes, m.girados
        ks = np.array([partes[b][0] for b in ids], dtype=np.intp)
        fz, my = es.componente(ks, 2), es.componente(ks, 4)
        com_giro = [(i, girados[b]) for i, b in enumerate(ids) if girados.get(b) is not None]
        if com_giro:
            pos = np.array([i for i, _g in com_giro], dtype=np.intp)
            c = np.array([g[0] for _i, g in com_giro], dtype=float)
            s = np.array([g[1] for _i, g in com_giro], dtype=float)
            e1, e2 = es.componente(ks[pos], 1), fz[pos]
            e4, e5 = my[pos], es.componente(ks[pos], 5)
            fz[pos] = s * e1 + c * e2                          # `_aos_locais`: z = s·y1 + c·z1 (k = 0)
            my[pos] = c * e4 - s * e5                          # y = c·y1 − s·z1 (k = 3)
        return fz, my

    def completo(self) -> "ResultadoSnapshot":
        snap, hash_, caso, m, r, normais = self._args
        return _ler_resultado(snap, hash_, caso, m, r.resultado(), normais)


class ResolucaoComTrocas:
    """FL.1 (15/12/2026, desempenho das flechas do processamento global): `resolver_snapshot` de um caso do mesmo
    snapshot várias vezes, cada vez com algumas barras trocadas por outras iguais a não ser pelos modificadores (a
    grelha não linear de Branson, `els_grelha`, muda só o fator de Iy das barras fissuradas a cada iteração). O
    problema é montado uma vez; a cada chamada só os elementos das barras cujos modificadores mudaram (e as ligações P1
    que elas criam) se refazem, com as mesmas contas de `_montar` (`_propriedades_da_barra`, `_com_fixidez`,
    `_elemento_da_ligacao_p1`), e o núcleo reaproveita a rigidez dos outros elementos (`nucleo.resolver` com `dados`).
    O resultado é o mesmo, bit a bit, de `resolver_snapshot(replace(snap, barras=…, hash=""), caso)`; nos casos em que
    a troca pode mudar as recusas da tabela de capacidades (seção com Iyz que gira para os eixos principais), a chamada
    volta ao `resolver_snapshot` inteiro. RR.31: com momento imposto (AT.2c), a 2.ª passada também reaproveita os
    elementos e refaz só os das pontas com o momento (`_resolver_montado`). RR.34: a montagem e a redução guardam a
    estrutura entre as chamadas (`nucleo.MontagemGuardada`), com o mesmo resultado."""

    def __init__(self, snap: ct.AnalysisSnapshot, caso: str, *, agregado: str = m6118.AGREGADO_PADRAO,
                 metodo: str = "auto", guardadas: tuple | None = None) -> None:
        """`guardadas` (RR.34): as `nucleo.MontagemGuardada` de outra resolução com a mesma estrutura (as etapas da
        grelha não linear), para não refazer a estrutura; sem elas, novas."""
        self.snap, self.caso, self.agregado, self.metodo = snap, caso, agregado, metodo
        self._m: _Montado | None = None
        self._dados: list | None = None
        self._registro: dict = {}
        self._usadas: dict = {}                 # id → a barra com que os elementos dela estão montados
        # RR.34: a estrutura da montagem e da redução, uma por passada (a 2.ª é a do momento imposto)
        self._guardadas = guardadas or (nu.MontagemGuardada(), nu.MontagemGuardada())

    def _inteiro(self, barras: tuple) -> ResultadoSnapshot:
        return resolver_snapshot(replace(self.snap, barras=barras, hash=""), self.caso, agregado=self.agregado,
                                 metodo=self.metodo)

    def resolver(self, trocadas: Mapping[str, ct.BarraAnalitica], parcial: bool = False):
        """`parcial` (RR.33): pode devolver um `ResultadoParcial` (só os esforços das barras; `completo()` dá o
        `ResultadoSnapshot`, o mesmo); o caminho inteiro devolve o `ResultadoSnapshot`, que também tem `completo()`."""
        barras = tuple(trocadas.get(b.id, b) for b in self.snap.barras)
        if self._m is None:
            sk = replace(self.snap, barras=barras, hash="")
            registro: dict = {}
            m = _montar(sk, self.caso, self.agregado, registro)
            self._m, self._registro = m, registro
            self._dados = nu.dados_dos_elementos(m.problema)
            self._usadas = {b.id: b for b in barras}
            self._secoes = {s.id: s for s in sk.secoes}
            self._nos_por_id = {n.id: n for n in sk.nos}
            self._q = _cargas_uniformes(sk, self.caso)
            self._impostas = _impostas(sk, self.caso)
            return _resolver_montado(sk, "", self.caso, m, self.metodo, dados=self._dados, parcial=parcial,
                                     guardadas=self._guardadas)
        m = self._m
        mudadas = [b for b in barras if (b.tipo != "elo_rigido" or elo_elastico(b)) and b is not self._usadas[b.id]
                   and b.modificadores != self._usadas[b.id].modificadores]
        for b in mudadas:
            s = self._secoes[b.secao_id]
            # seção com Iyz girável (não T, flexão livre): o modificador decide a recusa S2-SECAO-IYZ (`capacidades`)
            if (_com_iyz(s) and not _viga_t(s) and not _flexao_restrita(b, self._nos_por_id)) \
                    or b.id not in self._registro:
                return self._inteiro(barras)
        elementos = list(m.problema.elementos)
        girados = dict(m.girados)
        dados = list(self._dados)
        for b in mudadas:
            r = self._registro[b.id]
            iy, base, girado = _propriedades_da_barra(b, self._secoes[b.secao_id], m.conjunto, m.mods, self._q,
                                                      self._nos_por_id, r.y, r.z, self._impostas)
            if girado is not None:
                girados[b.id] = girado
            else:
                girados.pop(b.id, None)
            els = _com_fixidez(b, m.problema.nos, r.pontas[0], r.pontas[1], r.a, r.c, iy, r.pont, r.engaste,
                               r.engaste_j, base)
            ini, fim = m.partes[b.id]
            if len(els) != fim - ini + 1:
                return self._inteiro(barras)
            trocar = list(zip(range(ini, fim + 1), els))
            trocar += [(k, _elemento_da_ligacao_p1(no_p, no_v, braco, mola, n_p1, base, iy))
                       for k, no_p, no_v, braco, mola, n_p1 in r.criadas]
            for k, el in trocar:
                # direto, sem a memória dos elementos: a chave (pickle do elemento) custava mais que a conta, e o
                # elemento com o fator novo quase nunca volta; RR.35: geometria e cargas locais do elemento trocado
                dados[k] = nu.dados_trocando_rigidez(el, elementos[k], dados[k], m.problema.nos)
                elementos[k] = el
        for b in mudadas:
            self._usadas[b.id] = b
        m = replace(m, problema=replace(m.problema, elementos=elementos), girados=girados,
                    barras=[self._usadas[b.id] for b in m.barras])
        self._m, self._dados = m, dados
        return _resolver_montado(replace(self.snap, barras=barras, hash=""), "", self.caso, m, self.metodo,
                                 dados=dados, parcial=parcial, guardadas=self._guardadas)


def deslocamentos_varios(snap: ct.AnalysisSnapshot, casos, nos, *, agregado: str = m6118.AGREGADO_PADRAO,
                         metodo: str = "auto") -> list[dict]:
    """RR.15: para cada caso, {nó: 6 deslocamentos globais} dos `nos`, os mesmos do
    `resolver_snapshot(snap, caso).deslocamentos`. Casos só com cargas nodais e do mesmo conjunto de rigidez (os
    casos unitários da mola da laje, IP.2c) montam e reduzem a rigidez uma vez; os outros vão caso a caso."""
    casos = list(casos)
    cargas_de_barra = {c.caso for g in (snap.cargas, snap.cargas_concentradas, snap.engastamentos,
                                        snap.deformacoes_impostas, snap.cargas_de_superficie) for c in g}
    conjuntos = {(c.conjunto_id, c.articulado) for c in snap.casos if c.id in casos}
    if len(casos) < 2 or cargas_de_barra & set(casos) or len(conjuntos) != 1 or len(
            {c.id for c in snap.casos} & set(casos)) != len(set(casos)):
        return [{n: r.deslocamentos[n] for n in nos}
                for r in (resolver_snapshot(snap, c, agregado=agregado, metodo=metodo) for c in casos)]
    m = _montar(snap, casos[0], agregado)
    if any(b.momento_imposto_i or b.momento_imposto_j for b in m.barras):
        return [{n: r.deslocamentos[n] for n in nos}
                for r in (resolver_snapshot(snap, c, agregado=agregado, metodo=metodo) for c in casos)]
    for caso in casos[1:]:                      # as mesmas recusas do resolver_snapshot de cada caso
        erros, _avisos = capacidades(snap, caso)
        if erros:
            raise Bloqueado(erros)
    indice = {n.id: k for k, n in enumerate(m.nos)}
    problemas = [m.problema] + [replace(m.problema, cargas=_nodais(snap, c, indice)) for c in casos[1:]]
    try:
        us = nu.deslocamentos_varios(problemas, metodo)
    except nu.Mecanismo as erro:
        raise MecanismoLocalizado(snap, erro) from erro
    return [{n: tuple(u[6 * indice[n]:6 * indice[n] + 6]) for n in nos} for u in us]


@dataclass(frozen=True)
class ResultadoModal:
    hash_snapshot: str
    caso: str
    conjunto: str
    metodo: str
    frequencias: tuple[float, ...]                         # Hz, crescentes
    formas: tuple[dict[str, tuple[float, ...]], ...]       # por modo: nó → 6 GL globais, normalizadas pela massa
    massa: float                                           # t, |Fz|/g de todas as cargas do caso
    avisos: tuple = ()
    # DIN.1, só com a massa concentrada nos nós: (id, (x, y, z), massa em t) de cada nó do núcleo; o interno do trecho P1,
    # que o snapshot não tem, entra como "#k", também nas formas
    massas: tuple[tuple[str, tuple[float, float, float], float], ...] | None = None


def modos_snapshot(snap: ct.AnalysisSnapshot, caso: str, n_modos: int, *, agregado: str = m6118.AGREGADO_PADRAO,
                   denso_ate: int = nu.LIMITE_MODOS, concentrada: bool = False) -> ResultadoModal:
    """S.10: modos de vibração de um caso do snapshot, com a rigidez do conjunto do caso e a massa das cargas dele
    (`nucleo.modos`; `concentrada`: nos nós, para os modos do edifício). `Bloqueado` como o `resolver_snapshot`; `MecanismoLocalizado` com estrutura hipostática."""
    m = _montar(snap, caso, agregado)
    if m.problema.cascas and not concentrada:
        raise Bloqueado([_erro("S10-MODAL-CASCA", "análise modal ainda sem massa de casca (S.10)")])
    try:
        r = nu.modos(m.problema, n_modos, denso_ate, concentrada)
    except nu.Mecanismo as erro:
        raise MecanismoLocalizado(snap, erro) from erro
    avisos = tuple(m.avisos)
    if not r.frequencias:
        avisos += (ct.Diagnostico("aviso", "S10-SEM-MASSA",
                                  f"caso {caso}: sem carga vertical nos GL livres, nenhum modo com massa", ""),)
    ids = [n.id for n in m.nos]
    massas = None
    if r.massas is not None:
        ids += [f"#{k}" for k in range(len(ids), len(m.problema.nos))]
        massas = tuple((i, tuple(m.problema.nos[k]), float(r.massas[k])) for k, i in enumerate(ids))
    formas = tuple({i: tuple(float(x) for x in f[6 * k:6 * k + 6]) for k, i in enumerate(ids)} for f in r.formas)
    return ResultadoModal(snap.hash, caso, m.conjunto, r.metodo, r.frequencias, formas, r.massa, avisos, massas)

