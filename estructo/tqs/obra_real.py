"""VI.10 (pedido do Eng. Rodrigo em 30/11/2026, obras liberadas em 05/12/2026): validação por OBRAS REAIS já calculadas
no TQS. Sem Qt.

Junta, para uma obra importada pela Fase T e processada no Estructo, as comparações que a ponte já faz uma a uma
(T.12a vigas, T.12c pilares, T.12d blocos, T.12e equilíbrio) e o aço por elemento (T.5N2c, `tqs.conferencia`) num
relatório único por obra, com:
- o resumo por área e grupo (dentro, fora, informativo, sem par), pelas tolerâncias v1 aprovadas
  (`docs/validacao/TOLERANCIAS.md`); o aço por elemento entra pelo item 17 (peso total do elemento, 1 %, sem piso);
- as divergências (só elas: PLANO-VALIDACAO-INDEPENDENTE, princípio 6), da maior para a menor, cada uma com a
  classificação das categorias da 19.2 mais «critério». A classificação automática é só uma SUSPEITA pelo grupo da
  grandeza (geometria → entrada, equilíbrio → carga...) e fica marcada «a confirmar» até o engenheiro classificar;
- a estabilidade global: com casos de vento no pórtico do TQS, γz entra numa fatia própria; sem vento (obras baixas
  sem vento, como as três primeiras indicadas pelo Eng. Rodrigo em 05/12/2026) o γz e o vento NÃO SE APLICAM e o
  relatório diz isso, em vez de comparar um número que nenhum dos dois programas usa;
- a evolução: cada rodada grava o resumo em JSON; a seguinte compara com a anterior (fora antes × depois por grupo,
  divergências resolvidas e novas), que é o objetivo do item: reduzir a diferença a cada correção.

O TQS é referência de comparação, não gabarito (T.12a): uma divergência não é erro de nenhum dos lados até ser
classificada. O oráculo (os números do TQS) e as tolerâncias nunca se ajustam. Os relatórios têm dados da obra:
gravar só no material privado, nunca no repositório (CLAUDE.md).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from estructo.tqs import placar as pl
from estructo.tqs.comparar_vigas import FORA, INFO, OK, SEM_PAR, ComparacaoViga, Hipotese, Linha, avaliar, limite

AREAS = ("Equilíbrio", "Estabilidade", "Vigas", "Lajes", "Pilares", "Pórtico (VTN)", "Fundações", "Aço por elemento")

# PLANEJAMENTO 19.2 + «critério» (PLANO-VALIDACAO-INDEPENDENTE, princípio 6)
CATEGORIAS = ("entrada", "transformação", "carga", "solver", "extração", "dimensionamento", "detalhamento",
              "versão/regras", "referência incompleta", "critério")

# suspeita inicial pelo grupo da linha (a confirmar pelo engenheiro)
_SUSPEITA = {"Geometria": "entrada", "Estacas": "entrada", "Equilíbrio": "carga", "Cargas": "carga",
             "Cargas no bloco": "carga", "Esforços verticais": "carga", "Reações": "solver", "Esforços": "solver",
             "Flexão": "dimensionamento", "Cisalhamento": "dimensionamento", "Dimensionamento": "dimensionamento",
             "Armadura": "dimensionamento", "Peso de aço": "detalhamento", "Esforços verticais (VTN)": "solver",
             "γz": "solver"}

TOL_PESO = (0.01, 0.0, 0.0)          # TOLERANCIAS.md v1, item 17: peso de aço por bitola e total, 1 %, sem piso

_SITUACOES = (OK, FORA, INFO, SEM_PAR)


@dataclass(frozen=True)
class Divergencia:
    area: str
    elemento: str
    vao: int | None                  # vão da viga ou lance do pilar
    grupo: str
    grandeza: str
    unidade: str
    tqs: float | None
    estructo: float | None
    criterio: str                    # tolerância aplicada
    categoria: str                   # uma de CATEGORIAS
    confirmada: bool = False         # False: suspeita automática pelo grupo; True: classificada pelo engenheiro
    hipoteses_diferentes: tuple[str, ...] = ()

    @property
    def chave(self) -> str:
        """Identidade estável entre rodadas (para a evolução)."""
        return f"{self.area}|{self.elemento}|{self.vao if self.vao is not None else ''}|{self.grupo}|{self.grandeza}"

    @property
    def diferenca_pct(self) -> float | None:
        if self.tqs is None or self.estructo is None or abs(self.tqs) < 1e-9:
            return None
        return 100.0 * (self.estructo - self.tqs) / abs(self.tqs)


@dataclass
class ResumoGrupo:
    area: str
    grupo: str
    dentro: int = 0
    fora: int = 0
    informativo: int = 0
    sem_par: int = 0

    @property
    def comparadas(self) -> int:
        return self.dentro + self.fora

    @property
    def fracao_dentro(self) -> float | None:
        return self.dentro / self.comparadas if self.comparadas else None


@dataclass
class RelatorioObra:
    obra: str                        # rótulo da obra (o nome real só no material privado)
    data: str = ""
    versao_estructo: str = ""
    estabilidade: str = ""
    resumo: list[ResumoGrupo] = field(default_factory=list)
    divergencias: list[Divergencia] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    medidas: dict = field(default_factory=dict)  # tempos, máquina, fck adotados...
    placar: list[pl.PlacarGrandeza] = field(default_factory=list)   # faixas do Q.3f por grandeza (`tqs.placar`)
    fora_meta: list[pl.ForaDaMeta] = field(default_factory=list)
    fora_apertada: list[pl.ForaDaMeta] = field(default_factory=list)   # D-2368: dentro da meta, fora da apertada

    @property
    def fora(self) -> int:
        return sum(r.fora for r in self.resumo)

    @property
    def dentro(self) -> int:
        return sum(r.dentro for r in self.resumo)


# --- aço por elemento -----------------------------------------------------------------------------------------------
def comparacoes_do_aco(conferencias) -> list[ComparacaoViga]:
    """Uma comparação por elemento com armadura do TQS (`tqs.conferencia.Conferencia`): peso total do elemento,
    TQS (o detalhe importado) × Estructo (a armação calculada), item 17 (1 %); por bitola, informativo."""
    saida = []
    for c in conferencias:
        comp = ComparacaoViga(f"{c.tipo} {c.documento}".strip())
        t, e = c.kg_tqs, c.kg_estructo
        comp.linhas.append(Linha(comp.nome, None, "Peso de aço", "Peso total", "kgf", t, e, "", "",
                                 avaliar(e, t, TOL_PESO, 0.0), f"item 17 (±{limite(t, TOL_PESO, 0.0):.1f} kgf)"
                                 .replace(".", ",")))
        for ln in c.linhas:
            comp.linhas.append(Linha(comp.nome, None, "Peso por bitola", f"{ln.aco} ø{ln.bitola}", "kgf",
                                     ln.kg_tqs, ln.kg_estructo, "", "", INFO, "informativo (detalhes diferentes)"))
        saida.append(comp)
    return saida


# --- estabilidade ---------------------------------------------------------------------------------------------------
def tem_vento(somas) -> bool:
    """Algum caso simples de vento no pórtico do TQS (`comparar_cargas.SomaCaso`)."""
    return any("vento" in s.titulo.lower() for s in somas)


def estabilidade(somas, ler_ok: bool = True) -> str:
    if not ler_ok:
        return "sem o pórtico do TQS (FORnnnn.Lst): estabilidade não comparada"
    if not tem_vento(somas):
        return ("NÃO SE APLICA: obra sem casos de vento no pórtico do TQS (edificação baixa). γz e vento ficam para "
                "uma obra alta indicada pelo Eng. Rodrigo")
    return "obra com vento: γz e efeitos de 2ª ordem global ainda sem comparação automática (fatia própria do VI.10)"


# --- consolidação ---------------------------------------------------------------------------------------------------
def _hipoteses_diferentes(hipoteses: list[Hipotese]) -> tuple[str, ...]:
    return tuple(f"{h.item}: TQS {h.tqs} × Estructo {h.estructo}" for h in hipoteses if not h.iguais)


def consolidar(obra: str, areas: dict[str, list[ComparacaoViga]], estabilidade_texto: str = "",
               avisos=(), versao_estructo: str = "", data: str = "", medidas: dict | None = None) -> RelatorioObra:
    """O relatório da obra a partir das comparações por área (chaves de AREAS)."""
    rel = RelatorioObra(obra, data, versao_estructo, estabilidade_texto, avisos=list(avisos), medidas=dict(medidas or {}))
    resumo: dict[tuple[str, str], ResumoGrupo] = {}
    for area in AREAS:
        for comp in areas.get(area, ()):
            dif_h = _hipoteses_diferentes(comp.hipoteses)
            rel.avisos += [f"{area} · {a}" for a in comp.avisos]
            for ln in comp.linhas:
                r = resumo.setdefault((area, ln.grupo), ResumoGrupo(area, ln.grupo))
                if ln.situacao == OK:
                    r.dentro += 1
                elif ln.situacao == FORA:
                    r.fora += 1
                    cat = "critério" if dif_h and _SUSPEITA.get(ln.grupo) in ("dimensionamento", "detalhamento") \
                        else _SUSPEITA.get(ln.grupo, "referência incompleta")
                    rel.divergencias.append(Divergencia(area, comp.nome, ln.vao, ln.grupo, ln.grandeza, ln.unidade,
                                                        ln.tqs, ln.estructo, ln.criterio, cat, False, dif_h))
                elif ln.situacao == SEM_PAR:
                    r.sem_par += 1
                else:
                    r.informativo += 1
    rel.resumo = list(resumo.values())
    maiores: dict[tuple[str, str], float] = {}
    for area in AREAS:
        for comp in areas.get(area, ()):
            for ln in comp.linhas:
                if ln.tqs is not None:
                    k = (area, ln.grupo)
                    maiores[k] = max(maiores.get(k, 0.0), abs(ln.tqs))
    rel.divergencias.sort(key=lambda d: _peso_divergencia(d, maiores.get((d.area, d.grupo), 0.0)), reverse=True)
    rel.placar, rel.fora_meta, rel.fora_apertada = pl.calcular_com_apertada({a: areas.get(a, ()) for a in AREAS})
    return rel


PISO_ORDEM = 0.05                    # fração do maior |TQS| do grupo somada ao divisor da ordem (só ordena)


def _peso_divergencia(d: Divergencia, maior_do_grupo: float) -> float:
    """Ordem das divergências: |E − T| / (|T| + 5 % do maior |T| do grupo). Pela diferença relativa pura, valores
    quase nulos (viga baldrame com 0,2 kN·m) subiam ao topo com centenas de por cento e escondiam as diferenças que
    pesam; o piso do grupo, como o piso físico das tolerâncias, põe a diferença na escala do pavimento."""
    if d.tqs is None or d.estructo is None:
        return 0.0
    base = abs(d.tqs) + PISO_ORDEM * maior_do_grupo
    return abs(d.estructo - d.tqs) / base if base > 1e-12 else 0.0


# --- evolução entre rodadas -----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class EvolucaoGrupo:
    area: str
    grupo: str
    fora_antes: int | None
    fora_depois: int
    dentro_antes: int | None
    dentro_depois: int


@dataclass
class Evolucao:
    data_anterior: str
    grupos: list[EvolucaoGrupo]
    resolvidas: list[str]            # chaves que estavam fora e saíram
    novas: list[str]                 # chaves fora agora que não estavam antes

    @property
    def fora_antes(self) -> int:
        return sum(g.fora_antes or 0 for g in self.grupos)

    @property
    def fora_depois(self) -> int:
        return sum(g.fora_depois for g in self.grupos)


def evolucao(anterior: dict, atual: RelatorioObra) -> Evolucao:
    """Comparação da rodada `atual` com a anterior (o dicionário gravado por `para_dict`)."""
    antes = {(r["area"], r["grupo"]): r for r in anterior.get("resumo", ())}
    grupos = []
    vistos = set()
    for r in atual.resumo:
        a = antes.get((r.area, r.grupo))
        vistos.add((r.area, r.grupo))
        grupos.append(EvolucaoGrupo(r.area, r.grupo, a["fora"] if a else None, r.fora,
                                    a["dentro"] if a else None, r.dentro))
    for k, a in antes.items():
        if k not in vistos:                                    # o grupo sumiu da rodada nova
            grupos.append(EvolucaoGrupo(k[0], k[1], a["fora"], 0, a["dentro"], 0))
    chaves_antes = {d["chave"] for d in anterior.get("divergencias", ())}
    chaves_agora = {d.chave for d in atual.divergencias}
    return Evolucao(anterior.get("data", ""), grupos, sorted(chaves_antes - chaves_agora),
                    sorted(chaves_agora - chaves_antes))


# --- gravação -------------------------------------------------------------------------------------------------------
def para_dict(rel: RelatorioObra) -> dict:
    d = asdict(rel)
    for x, div in zip(d["divergencias"], rel.divergencias):
        x["chave"] = div.chave
    return d


def para_json(rel: RelatorioObra) -> str:
    return json.dumps(para_dict(rel), ensure_ascii=False, indent=1)


def _n(x: float | None, casas: int = 2) -> str:
    return "—" if x is None else f"{x:.{casas}f}".replace(".", ",")


def relatorio_md(rel: RelatorioObra, evol: Evolucao | None = None, maximo: int = 60) -> str:
    """Texto do relatório (Markdown), em português, com as divergências e não os acertos."""
    out = [f"# VI.10 · {rel.obra}", "",
           f"Rodada de {rel.data or '—'}, Estructo {rel.versao_estructo or '—'}. Tolerâncias v1 "
           "(docs/validacao/TOLERANCIAS.md). TQS = referência de comparação, não gabarito.", "",
           f"**Estabilidade global:** {rel.estabilidade or '—'}", "",
           f"**Total:** {rel.dentro} grandezas dentro da faixa e {rel.fora} fora.", ""]
    if rel.medidas:
        out += ["## Rodada", ""] + [f"- {k}: {v}" for k, v in rel.medidas.items()] + [""]
    out += ["## Resumo por área", "", "| Área | Grupo | Dentro | Fora | % dentro | Informativo | Sem par |",
            "|---|---|---:|---:|---:|---:|---:|"]
    for r in sorted(rel.resumo, key=lambda r: (AREAS.index(r.area) if r.area in AREAS else 99, r.grupo)):
        f = r.fracao_dentro
        out.append(f"| {r.area} | {r.grupo} | {r.dentro} | {r.fora} | {_n(100 * f, 0) if f is not None else '—'} "
                   f"| {r.informativo} | {r.sem_par} |")
    out.append("")
    out += ["## Placar (faixas do Q.3f por grandeza)", "",
            "Diferença relativa |E − T| / max(|T|, 5 % do maior |T| da grandeza na obra) (D-1881); metas D-1880.", ""]
    out += pl.tabela_md(rel.placar) + [""]
    if rel.fora_meta:
        out += [f"### Fora da meta (as {min(maximo, len(rel.fora_meta))} maiores de {len(rel.fora_meta)})", "",
                "| Grandeza | Área | Elemento | Vão/lance | Linha | TQS | Estructo | Dif. |", "|---|---|---|---:|---|---:|---:|---:|"]
        maiores_fora = sorted(rel.fora_meta, key=lambda x: -x.diferenca)[:maximo]
        for f in sorted(maiores_fora, key=lambda x: (pl.GRANDEZAS.index(x.grandeza), -x.diferenca)):
            out.append(f"| {f.grandeza} | {f.area} | {f.elemento} | {'' if f.vao is None else f.vao} | {f.linha} | "
                       f"{_n(f.tqs)} | {_n(f.estructo)} | {_n(100 * f.diferenca, 1)} % |")
        out.append("")
    if rel.fora_apertada:
        out += [f"### Dentro da meta, fora da meta apertada (D-2368; as {min(maximo, len(rel.fora_apertada))} maiores "
                f"de {len(rel.fora_apertada)})", "",
                "| Grandeza | Área | Elemento | Vão/lance | Linha | TQS | Estructo | Dif. |", "|---|---|---|---:|---|---:|---:|---:|"]
        maiores_ap = sorted(rel.fora_apertada, key=lambda x: -x.diferenca)[:maximo]
        for f in sorted(maiores_ap, key=lambda x: (pl.GRANDEZAS.index(x.grandeza), -x.diferenca)):
            out.append(f"| {f.grandeza} | {f.area} | {f.elemento} | {'' if f.vao is None else f.vao} | {f.linha} | "
                       f"{_n(f.tqs)} | {_n(f.estructo)} | {_n(100 * f.diferenca, 1)} % |")
        out.append("")
    if evol is not None:
        out += [f"## Evolução (contra a rodada de {evol.data_anterior or '—'})", "",
                f"Fora da faixa: {evol.fora_antes} → {evol.fora_depois}; {len(evol.resolvidas)} divergências "
                f"resolvidas, {len(evol.novas)} novas.", "",
                "| Área | Grupo | Fora antes | Fora agora | Dentro antes | Dentro agora |", "|---|---|---:|---:|---:|---:|"]
        for g in evol.grupos:
            if g.fora_antes != g.fora_depois or g.dentro_antes != g.dentro_depois:
                out.append(f"| {g.area} | {g.grupo} | {'—' if g.fora_antes is None else g.fora_antes} | "
                           f"{g.fora_depois} | {'—' if g.dentro_antes is None else g.dentro_antes} | {g.dentro_depois} |")
        out.append("")
    por_cat: dict[str, int] = {}
    for d in rel.divergencias:
        por_cat[d.categoria] = por_cat.get(d.categoria, 0) + 1
    out += ["## Divergências por categoria (suspeita automática, a confirmar)", ""]
    out += [f"- {c}: {por_cat[c]}" for c in CATEGORIAS if c in por_cat] or ["- nenhuma"]
    out += ["", f"## Maiores divergências (as {min(maximo, len(rel.divergencias))} primeiras de "
            f"{len(rel.divergencias)})", "",
            "| Área | Elemento | Vão/lance | Grandeza | TQS | Estructo | Dif. % | Tolerância | Categoria |",
            "|---|---|---:|---|---:|---:|---:|---|---|"]
    for d in rel.divergencias[:maximo]:
        cat = d.categoria + ("" if d.confirmada else " (a confirmar)")
        out.append(f"| {d.area} | {d.elemento} | {'' if d.vao is None else d.vao} | {d.grupo}: {d.grandeza} "
                   f"({d.unidade}) | {_n(d.tqs)} | {_n(d.estructo)} | {_n(d.diferenca_pct, 1)} | {d.criterio} | {cat} |")
    out.append("")
    if rel.avisos:
        out += ["## Avisos", ""] + [f"- {a}" for a in rel.avisos[:200]]
        if len(rel.avisos) > 200:
            out.append(f"- … mais {len(rel.avisos) - 200}")
    return "\n".join(out) + "\n"
