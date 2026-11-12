"""S.2b: leitura do `AnalysisSnapshot` (contrato do modelo analítico, H.4c) para o núcleo do solver (S.2a, ADR-0009).

Sem Qt. Um caso de carga do snapshot por chamada; o conjunto de rigidez é o do caso (`CasoAnalise.conjunto_id`).

- Materiais: Ecs = αi · Eci (NBR 6118:2023 8.2.8; `normas.materiais_6118.modulo_secante`), em kN/m², e
  Gc = Ecs / 2,4 (NBR 6118:2023 8.2.9). O snapshot só leva o fck: o agregado é argumento, com o padrão do modelo
  (granito ou gnaisse, αE = 1,0), hipótese registrada em DUVIDAS D-183.
- Modificadores do conjunto do caso: A·fA, Iy·fIy, Iz·fIz, J·fJ (contrato, `BarraAnalitica.modificadores`).
- Eixos locais: o z local de cada barra sai de `vista.eixos_locais`, que lê o v_ref como o gerador o gravou (no pilar
  e no elo vertical, a direção de b = y local; D-92). O núcleo recebe esse z como v_ref (ADR-0009, seção D), então a
  troca do v_ref no gerador do pilar (portico.py) não muda o resultado: muda só a vista e este adaptador juntos.
- Offsets rígidos pelo vetor global; liberações locais; vínculos (restrições e molas numéricas, kN/m e kN·m/rad);
  graus de liberdade inativos (grelha: só UZ, RX e RY); cargas uniformes do caso no trecho deformável.
- Tabela de capacidades (`CAPACIDADES`): o que o núcleo ainda não resolve bloqueia com diagnóstico, nunca é ignorado
  em silêncio (ADR-0009, seção C).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.analitico import contrato as ct
from estructo.analitico import vista
from estructo.analitico.solver import nucleo as nu
from estructo.normas import materiais_6118 as m6118

G_SOBRE_E = 1.0 / 2.4                 # Gc = Ecs / 2,4, NBR 6118:2023 8.2.9
MPA_KN_M2 = 1000.0                    # 1 MPa = 1000 kN/m² (ADR-0001)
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
    "secao_iyz": ("bloqueia", "seção com produto de inércia nos eixos locais (pilar poligonal assimétrico): falta girar "
                  "os eixos para os principais"),
    "vinculo_restricoes": ("resolve", "GL globais presos"),
    "vinculo_molas": ("resolve", "molas numéricas por GL global"),
    "vinculo_molas_a_conferir": ("aviso", "molas de unidade a conferir (P18, D-18) entram como kN/m e kN·m/rad"),
    "vinculo_mola_regra": ("bloqueia", "molas G7 e G11 (pilar fictício): falta a regra de rigidez (D-183)"),
    "barra_mola_ligacao": ("bloqueia", "flexibilização viga–pilar P1/P2: falta a regra de rigidez (D-183)"),
    "diafragma": ("bloqueia", "diafragma rígido mestre–escravo: restrição ainda não montada no núcleo"),
    "elo_rigido": ("bloqueia", "elo rígido (mudança de seção do pilar, encontro de vigas, laje até o pilar): restrição "
                   "rígida ainda não montada no núcleo (ADR-0009, seção D)"),
    "gl_inativos": ("resolve", "grelha: UZ, RX e RY"),
    "carga_barra": ("resolve", "uniforme global no trecho deformável"),
}


class Bloqueado(Exception):
    """O snapshot pede algo que o solver ainda não resolve (ou está bloqueado pelo gerador)."""

    def __init__(self, diagnosticos: list[ct.Diagnostico]) -> None:
        self.diagnosticos = diagnosticos
        super().__init__("; ".join(f"{d.codigo}: {d.mensagem}" for d in diagnosticos))


@dataclass(frozen=True)
class ResultadoSnapshot:
    hash_snapshot: str
    caso: str
    conjunto: str
    metodo: str
    modulos: dict[str, tuple[float, float]]                  # material → (E, G) em kN/m²
    deslocamentos: dict[str, tuple[float, ...]]              # nó → (UX, UY, UZ, RX, RY, RZ) globais, m e rad
    reacoes: dict[str, tuple[float, ...]]                    # nó com vínculo → força do apoio na estrutura, kN e kN·m
    esforcos: dict[str, tuple[float, ...]]                   # barra → 12 forças locais nas pontas do trecho deformável
    eixos: dict[str, tuple[tuple[float, float, float], ...]]  # barra → (x, y, z) locais usados
    avisos: tuple[ct.Diagnostico, ...]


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
    for c in snap.cargas:
        if c.caso == caso and c.barra_id not in barras:
            erros.append(_erro("S2-CARGA", f"carga {c.id} em barra inexistente ({c.barra_id})"))
    vistos: set[str] = set()
    for v in snap.vinculos:
        if v.no in vistos or v.no not in nos:
            erros.append(_erro("S2-VINCULO", f"vínculo {v.id}: nó {v.no} repetido ou inexistente"))
        vistos.add(v.no)
    for b in snap.barras:
        def elemento() -> str:
            return b.origem[0].elemento_id if b.origem else ""
        if b.tipo == "elo_rigido":
            erros.append(_erro("S2-ELO", f"barra {b.id}: {CAPACIDADES['elo_rigido'][1]}", elemento()))
            continue
        if b.formulacao != "euler_bernoulli":
            erros.append(_erro("S2-FORMULACAO", f"barra {b.id}: formulação {b.formulacao!r} "
                               f"({CAPACIDADES['barra_timoshenko'][1]})", elemento()))
        if b.mola_i is not None or b.mola_j is not None:
            erros.append(_erro("S2-MOLA-LIGACAO", f"barra {b.id}: {CAPACIDADES['barra_mola_ligacao'][1]}", elemento()))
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
        elif abs(s.iyz) > IYZ_RELATIVO * max(abs(s.iy), abs(s.iz)) and not _flexao_restrita(b, nos):
            erros.append(_erro("S2-SECAO-IYZ", f"barra {b.id}: {CAPACIDADES['secao_iyz'][1]}", elemento()))
    for v in snap.vinculos:
        if v.mola_regra is not None:
            erros.append(_erro("S2-MOLA-REGRA", f"vínculo {v.id}: {CAPACIDADES['vinculo_mola_regra'][1]}",
                               v.origem[0].elemento_id if v.origem else ""))
        elif v.molas and v.a_conferir:
            avisos.append(ct.Diagnostico("aviso", "S2-MOLA-A-CONFERIR", f"vínculo {v.id}: "
                                         f"{CAPACIDADES['vinculo_molas_a_conferir'][1]} ({v.unidade_molas})",
                                         v.origem[0].elemento_id if v.origem else ""))
    if snap.diafragmas:
        erros.append(_erro("S2-DIAFRAGMA", f"{len(snap.diafragmas)} diafragma(s): {CAPACIDADES['diafragma'][1]}"))
    return erros, avisos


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


def modulos(fck: float, agregado: str = m6118.AGREGADO_PADRAO) -> tuple[float, float]:
    """(Ecs, Gc) em kN/m²: NBR 6118:2023 8.2.8 e 8.2.9."""
    e = m6118.modulo_secante(fck, agregado) * MPA_KN_M2
    return e, e * G_SOBRE_E


def resolver_snapshot(snap: ct.AnalysisSnapshot, caso: str, *, agregado: str = m6118.AGREGADO_PADRAO,
                      metodo: str = "auto") -> ResultadoSnapshot:
    """Resolve um caso do snapshot. `Bloqueado` com os diagnósticos se a tabela de capacidades não permite;
    `nucleo.Mecanismo` se a estrutura é hipostática."""
    erros, avisos = capacidades(snap, caso)
    if erros:
        raise Bloqueado(erros)
    conjunto = next(c.conjunto_id for c in snap.casos if c.id == caso)
    indice = {n.id: k for k, n in enumerate(snap.nos)}
    pontos = [(n.x, n.y, n.z) for n in snap.nos]
    secoes = {s.id: s for s in snap.secoes}
    mods = {m.id: modulos(m.fck, agregado) for m in snap.materiais}
    offsets = {o.id: o.vetor for o in snap.offsets}
    q: dict[str, list[float]] = {}
    for c in snap.cargas:
        if c.caso == caso:
            acc = q.setdefault(c.barra_id, [0.0, 0.0, 0.0])
            for k in range(3):
                acc[k] += c.q[k]
    elementos, eixos = [], {}
    for b in snap.barras:
        oi = offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0)
        oj = offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0)
        pi, pj = pontos[indice[b.no_i]], pontos[indice[b.no_j]]
        a = tuple(pi[k] + oi[k] for k in range(3))
        c = tuple(pj[k] + oj[k] for k in range(3))
        x, y, z = vista.eixos_locais(b, a, c)
        if x == (0.0, 0.0, 0.0):
            raise Bloqueado([_erro("S2-BARRA-NULA", f"barra {b.id} sem comprimento deformável")])
        eixos[b.id] = (x, y, z)
        s = secoes[b.secao_id]
        fa, fiy, fiz, fj = dict(b.modificadores)[conjunto]
        e, g = mods[b.material_id]
        elementos.append(nu.Elemento(indice[b.no_i], indice[b.no_j], e, g, s.area * fa, s.iy * fiy, s.iz * fiz,
                                     s.j * fj, v_ref=z, lib_i=tuple(b.liberacoes_i), lib_j=tuple(b.liberacoes_j),
                                     offset_i=tuple(oi), offset_j=tuple(oj), q=tuple(q.get(b.id, (0.0, 0.0, 0.0)))))
    restricoes, molas = {}, {}
    for v in snap.vinculos:
        k = indice[v.no]
        restricoes[k] = tuple(bool(r) for r in v.restricoes)
        if v.molas:
            ks = [0.0] * 6
            for gl, valor in v.molas:
                ks[ct.GLS.index(gl)] += float(valor)
            molas[k] = tuple(ks)
    ativos = {indice[n.id]: tuple(n.gl_ativos) for n in snap.nos if not all(n.gl_ativos)}
    r = nu.resolver(nu.Problema(pontos, elementos, restricoes, {}, molas, ativos), metodo)
    vinculados = {v.no for v in snap.vinculos}
    return ResultadoSnapshot(
        snap.hash, caso, conjunto, r.metodo, mods,
        {n.id: r.deslocamentos[k] for k, n in enumerate(snap.nos)},
        {n.id: r.reacoes[k] for k, n in enumerate(snap.nos) if n.id in vinculados},
        {b.id: r.esforcos[k] for k, b in enumerate(snap.barras)},
        eixos, tuple(avisos))
