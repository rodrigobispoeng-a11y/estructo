"""FR.9b (procedimento França 9503, «avaliação prévia»; D-1244): painel de avaliação prévia do edifício na janela de
Relatórios. Antes de armar, o 9503 pede três olhares sobre o edifício inteiro:

1. os picos de esforço de cada pavimento (onde o projeto se concentra e o que conferir primeiro);
2. a taxa de aço comparada ao quantitativo preliminar (o orçamento do estudo), com a mesma base do R.5/R.6;
3. os pavimentos (ou torres) semelhantes, para reaproveitar a armação de um no outro.

Só leitura: nada é recalculado. Os picos vêm do último processamento (o mesmo que as páginas de lajes, vigas e pilares
mostram), as taxas do `estructo.consumo` (os mesmos números do Resumo de materiais, R.6) e a semelhança da geometria do
modelo. Parâmetros nos critérios «Avaliação prévia» (escritório): taxa preliminar, base, tolerância e semelhança
mínima. Sem Qt: devolve HTML para a janela única de Relatórios.

Semelhança de duas plantas (hipótese do engenheiro, D-1244): cada peça vira uma «assinatura» (viga: pontos e seção;
laje: tipo, espessura, rebaixo, contorno, cada carga por área com o seu polígono e cada parede sobre ela; pilar que passa na planta: posição, forma e seção
do lance), arredondada a 1 cm, 1 mm e 0,01 kN/m² (ou kN/m); a semelhança é o índice de Jaccard das duas listas de assinaturas,
|A ∩ B| / |A ∪ B| (Jaccard, 1912, contagem com repetição). Plantas da fundação ficam de fora; as repetições de um mesmo
pavimento já reaproveitam a armação e não entram como par.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from html import escape

FONTE = "procedimento França 9503, avaliação prévia (D-1244)"
BASES = ("kg/m³ de concreto", "kg/m² de área")


# --------------------------------------------------------------------------------------------- critérios
@dataclass(frozen=True)
class Parametros:
    taxa_preliminar: float = 0.0          # kg/m³ ou kg/m² (pela base); 0 = sem quantitativo preliminar
    base: str = BASES[0]
    tolerancia: float = 0.15              # fração: |taxa/preliminar − 1| acima disso, aviso
    semelhanca_minima: float = 0.90       # fração: pares a partir dela entram na lista


def parametros_do_projeto(projeto, edificio) -> Parametros:
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", None) or []

    def v(chave):
        return valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id).valor
    return Parametros(float(v("avaliacao_taxa_preliminar")), str(v("avaliacao_taxa_base")),
                      float(v("avaliacao_taxa_tolerancia")) / 100.0, float(v("avaliacao_semelhanca_minima")) / 100.0)


# --------------------------------------------------------------------------------------------- 1. picos
@dataclass
class Pico:
    valor: float | None = None        # kN·m/m, kN·m ou kN (valor absoluto)
    elemento: str = ""

    def considerar(self, valor, elemento: str) -> None:
        if valor is None:
            return
        v = abs(float(valor))
        if self.valor is None or v > self.valor:
            self.valor, self.elemento = v, elemento


@dataclass
class PicosPavimento:
    pavimento_id: str
    nome: str
    cota: float
    laje_md: Pico = field(default_factory=Pico)        # kN·m/m, o maior momento por metro das camadas
    viga_md: Pico = field(default_factory=Pico)        # kN·m, flexão (vão ou apoio)
    viga_vd: Pico = field(default_factory=Pico)        # kN, VSd do trecho mais solicitado (VSd/VRd2) de cada vão
    pilar_nd: Pico = field(default_factory=Pico)       # kN, o maior Nd dos lances que chegam na planta


COLUNAS_PICO = ("laje_md", "viga_md", "viga_vd", "pilar_nd")


def picos_por_pavimento(edificio, resultado) -> list[PicosPavimento]:
    """Os picos de cada pavimento no último processamento, de cima para baixo; [] sem resultado."""
    if resultado is None:
        return []
    from estructo import resultados_grupos as rgp
    from estructo import resumos_lajes_contencoes as rlc
    pavs = {p.id: PicosPavimento(p.id, p.nome, float(p.cota)) for p in edificio.pavimentos}
    for pav_id, proc in (getattr(resultado, "lajes", None) or {}).items():
        if pav_id not in pavs:
            continue
        for lp in proc.lajes.values():
            try:
                r = rlc.resumo_da_laje(lp)
            except Exception:                     # noqa: BLE001 (laje sem dimensionamento não derruba o painel)
                continue
            if r.erro:
                continue
            md = max((abs(a.md) for a in r.armaduras if a.por_metro), default=None)
            pavs[pav_id].laje_md.considerar(md, lp.nome)
    for pav_id, proc in (getattr(resultado, "vigas", None) or {}).items():
        if pav_id not in pavs:
            continue
        for vp in proc.vigas.values():
            r = rgp.resumo_da_viga(vp)
            if r.erro:
                continue
            pavs[pav_id].viga_md.considerar(max((abs(s.md) for s in r.secoes), default=None), r.nome)
            pavs[pav_id].viga_vd.considerar(max((v.vsd for v in r.vaos if v.vsd is not None), default=None), r.nome)
    pilares = getattr(getattr(resultado, "pilares", None), "pilares", None) or {}
    for p in pilares.values():
        for la in p.lances:
            pav_id = str(la.lance_id).split("#")[0]
            if pav_id not in pavs or la.erro is not None:
                continue
            try:
                nd = max(v.secao.n for v in la.resultado.escolha.resultado.verificadas)   # kN, compressão +
            except (AttributeError, ValueError):
                continue
            pavs[pav_id].pilar_nd.considerar(nd, p.nome)
    saida = [x for x in pavs.values() if any(getattr(x, c).valor is not None for c in COLUNAS_PICO)]
    return sorted(saida, key=lambda x: -x.cota)


# --------------------------------------------------------------------------------------------- 2. taxa
ATENDE, AVISO, SEM_PRELIMINAR = "Coerente", "Fora da faixa", "Sem quantitativo preliminar"
REFERENCIA = "Referência"       # por pavimento: o preliminar é do edifício e o pavimento não tem os pilares


@dataclass(frozen=True)
class Taxa:
    nome: str
    aco: float              # kg
    concreto: float         # m³
    area: float             # m²
    taxa: float | None      # na base dos parâmetros
    desvio: float | None    # taxa/preliminar − 1
    situacao: str


def _taxa(aco, concreto, area, base) -> float | None:
    divisor = concreto if base == BASES[0] else area
    return aco / divisor if aco > 0 and divisor > 0 else None


def comparar(nome, aco, concreto, area, par: Parametros) -> Taxa:
    t = _taxa(aco, concreto, area, par.base)
    if t is None or par.taxa_preliminar <= 0:
        return Taxa(nome, aco, concreto, area, t, None, SEM_PRELIMINAR)
    desvio = t / par.taxa_preliminar - 1.0
    return Taxa(nome, aco, concreto, area, t, desvio, ATENDE if abs(desvio) <= par.tolerancia + 1e-12 else AVISO)


def taxas(consumo, par: Parametros) -> tuple[list[Taxa], Taxa]:
    """(por pavimento, total do edifício). O veredito é só do edifício (o quantitativo preliminar é dele); o desvio de
    cada pavimento fica como referência. Por pavimento sem os pilares, no aço (o dos pilares é da prumada, R.6) e no
    concreto (para a taxa não cair pela metade dela); o total com eles, como no Resumo de materiais."""
    linhas = []
    for p in consumo.pavimentos:
        t = comparar(p.nome + (f" (×{p.repeticoes})" if p.repeticoes > 1 else ""), p.aco_total,
                     p.concreto_total - float(p.concreto.get("Pilares", 0.0)), p.area, par)
        linhas.append(t if t.situacao == SEM_PRELIMINAR else
                      Taxa(t.nome, t.aco, t.concreto, t.area, t.taxa, t.desvio, REFERENCIA))
    return linhas, comparar("Edifício", consumo.aco, consumo.concreto, consumo.area, par)


# --------------------------------------------------------------------------------------------- 3. semelhantes
def _r(v, casas=2) -> float:
    return round(float(v), casas) + 0.0           # + 0.0: −0,0 vira 0,0


def _pts(pts) -> tuple:
    return tuple(sorted((_r(x), _r(y)) for x, y in pts))


def assinaturas(edificio, pav) -> Counter:
    """As assinaturas das peças da planta `pav` (vigas, lajes e lances de pilar), com repetição."""
    s: Counter = Counter()
    for v in pav.vigas:
        pts = [(_r(x), _r(y)) for x, y in v.pontos]
        pts = min(tuple(pts), tuple(reversed(pts)))            # a viga desenhada ao contrário é a mesma
        s[("viga", pts, _r(v.b, 3), _r(v.h, 3), _r(v.dfs, 3))] += 1
    for la in pav.lajes:
        cargas = tuple(sorted((c.natureza, c.caso, _r(c.valor), _pts(getattr(c, "regiao", None) or ()))
                              for c in la.cargas))
        paredes = tuple(sorted((c.natureza, c.caso, _r(c.valor), _pts(c.pontos)) for c in la.cargas_lineares))
        s[("laje", la.tipo, _r(la.espessura, 3), _r(la.rebaixo, 3), _pts(la.contorno), cargas, paredes)] += 1
    for p in edificio.pilares:
        for ln in p.lances:
            if ln.pavimento_id == pav.id:
                s[("pilar", _r(p.x), _r(p.y), _r(p.angulo, 4), p.forma, _r(ln.b, 3), _r(ln.h, 3))] += 1
    return s


@dataclass(frozen=True)
class Par:
    a: str
    b: str
    semelhanca: float              # |A ∩ B| / |A ∪ B|
    iguais: int
    so_a: int
    so_b: int
    diferencas: tuple[str, ...]    # «2 vigas», «1 laje» que mudam


def semelhanca(sa: Counter, sb: Counter) -> tuple[float, int, int, int]:
    """(Jaccard com repetição, |A ∩ B|, |A − B|, |B − A|); duas plantas vazias não são semelhantes (0)."""
    inter = sum((sa & sb).values())
    uniao = sum((sa | sb).values())
    return (inter / uniao if uniao else 0.0), inter, sum((sa - sb).values()), sum((sb - sa).values())


def _contagem(c: Counter) -> tuple[str, ...]:
    nomes = {"viga": ("viga", "vigas"), "laje": ("laje", "lajes"), "pilar": ("pilar", "pilares")}
    por = Counter()
    for k, n in c.items():
        por[k[0]] += n
    return tuple(f"{por[t]} {nomes[t][0] if por[t] == 1 else nomes[t][1]}" for t in ("viga", "laje", "pilar") if por[t])


def pavimentos_semelhantes(edificio, minima: float = 0.90) -> list[Par]:
    """Os pares de plantas (fora da fundação) com semelhança ≥ `minima`, da mais para a menos semelhante."""
    pavs = [p for p in sorted(edificio.pavimentos, key=lambda p: -p.cota) if getattr(p, "tipo", "") != "Fundação"]
    sig = {p.id: assinaturas(edificio, p) for p in pavs}
    pares = []
    for i, a in enumerate(pavs):
        for b in pavs[i + 1:]:
            j, inter, so_a, so_b = semelhanca(sig[a.id], sig[b.id])
            if j >= minima - 1e-12:
                dif = (sig[a.id] - sig[b.id]) + (sig[b.id] - sig[a.id])
                pares.append(Par(a.nome, b.nome, j, inter, so_a, so_b, _contagem(dif)))
    return sorted(pares, key=lambda x: -x.semelhanca)


# --------------------------------------------------------------------------------------------- página
def pagina_avaliacao(ctx) -> str:
    from estructo import relatorios_resultados as rr
    from estructo.consumo import consumo_do_edificio
    e = ctx.edificio
    par = parametros_do_projeto(getattr(ctx, "projeto", None), e)
    n, g, u = rr._n, rr._g, rr._u
    corpo = [f"<h1>Avaliação prévia — {escape(e.nome)}</h1>",
             "<p class='sub'>Antes de armar: onde estão os picos de esforço, se a taxa de aço bate com o quantitativo "
             "preliminar e quais pavimentos podem reaproveitar a armação de outro (procedimento França 9503).</p>"]
    # ---------------------------------------------------------------- 1. picos
    corpo.append("<h2>Picos de esforço por pavimento</h2>")
    picos = picos_por_pavimento(e, ctx.resultado)
    if not picos:
        corpo.append("<p class='sub'>Sem processamento nesta sessão: rode o Processamento global para ver os picos.</p>")
    else:
        maiores = {c: max((getattr(p, c).valor or 0.0) for p in picos) for c in COLUNAS_PICO}
        grandeza = {"laje_md": "momento", "viga_md": "momento", "viga_vd": "forca", "pilar_nd": "forca"}

        def cel(p, c):
            x = getattr(p, c)
            if x.valor is None:
                return "—"
            texto = f"{g(x.valor, grandeza[c], 1)} <span style='color:{rr.COR['secundario']}'>{escape(x.elemento)}</span>"
            if maiores[c] > 0 and x.valor >= maiores[c] - 1e-9:
                texto = f"<b>{texto}</b>"
            return rr.barra(x.valor / maiores[c] if maiores[c] > 0 else None, texto, cor=rr.COR["destaque"],
                            largura_texto=110)
        linhas = [[escape(p.nome)] + [cel(p, c) for c in COLUNAS_PICO] for p in picos]
        corpo.append(rr._tabela(["Pavimento", f"Lajes: Md máx ({u('momento')}/m)", f"Vigas: Md máx ({u('momento')})",
                                 f"Vigas: Vd máx ({u('forca')})", f"Pilares: Nd máx ({u('forca')})"], linhas,
                                ["left", "center", "center", "center", "center"]))
        corpo.append(rr._notas(
            "Valores de cálculo do último processamento (envoltória de ELU): lajes, o maior momento por metro das "
            "camadas (maciças e faixas maciças; vigotas e nervuras ficam de fora, o momento delas é por peça); vigas, "
            "o maior |Md| das seções de flexão e o VSd do trecho mais solicitado (VSd/VRd2); pilares, o maior Nd dos "
            "lances que chegam na planta. A barra compara com o maior do edifício (em negrito).",
            "Conferir primeiro os picos: são os pontos que governam a armação e onde um erro de modelo aparece."))
    # ---------------------------------------------------------------- 2. taxa
    corpo.append("<h2>Taxa de aço × quantitativo preliminar</h2>")
    try:
        c = consumo_do_edificio(e)
    except Exception as erro:                       # noqa: BLE001 (a página não cai pelo consumo)
        corpo.append(f"<p style='color:{rr.COR['aviso']}'>Consumo indisponível: {escape(str(erro))}</p>")
        c = None
    if c is not None:
        corpo.append(rr.aviso_detalhes_fora(c))
        linhas_t, total = taxas(c, par)
        unidade = "kg/m³" if par.base == BASES[0] else "kg/m²"
        cor = {ATENDE: rr.COR["ok"], AVISO: rr.COR["aviso"], SEM_PRELIMINAR: rr.COR["secundario"],
               REFERENCIA: rr.COR["secundario"]}

        def linha(t, negrito=False):
            b = (lambda s: f"<b>{s}</b>") if negrito else (lambda s: s)
            desvio = "—" if t.desvio is None else f"{'+' if t.desvio >= 0 else ''}{n(100 * t.desvio, 1)} %"
            return [b(escape(t.nome)), n(t.aco, 0) if t.aco > 0 else "—", n(t.concreto, 2), n(t.area, 1),
                    b(n(t.taxa, 1)) if t.taxa is not None else "—", desvio,
                    f"<span style='color:{cor[t.situacao]}; font-weight:600'>{t.situacao}</span>"]
        prelim = (f"{n(par.taxa_preliminar, 1)} {unidade} ± {n(100 * par.tolerancia, 0)} %" if par.taxa_preliminar > 0
                  else "não informado")
        corpo.append(f"<p>Quantitativo preliminar: <b>{prelim}</b> (critérios «Avaliação prévia», na Central de "
                     "critérios).</p>")
        corpo.append(rr._tabela(["Pavimento", "Aço (kg)", "Concreto (m³)", "Área (m²)", f"Taxa ({unidade})",
                                 "Desvio", "Situação"],
                                [linha(t) for t in linhas_t] + [linha(total, True)],
                                ["left", "right", "right", "right", "right", "right", "left"]))
        corpo.append(rr._notas(
            "Aço dos detalhes já gerados, com as perdas; concreto e área do modelo (os números do Resumo de "
            "materiais). Por pavimento sem os pilares, no aço (o deles é da prumada) e no concreto; o total do "
            "edifício com eles.",
            "O quantitativo preliminar é do edifício: a situação é só a do total («Fora da faixa» pede conferir o "
            "modelo, as cargas ou o detalhamento antes de emitir; não reprova nenhum elemento). O desvio de cada "
            "pavimento é referência, para achar onde a taxa foge: ele sai abaixo do preliminar, que conta com os pilares."))
    # ---------------------------------------------------------------- 3. semelhantes
    corpo.append("<h2>Pavimentos semelhantes</h2>")
    pares = pavimentos_semelhantes(e, par.semelhanca_minima)
    if not pares:
        corpo.append(f"<p class='sub'>Nenhum par de pavimentos com semelhança de {n(100 * par.semelhanca_minima, 0)} % "
                     "ou mais (as repetições de um mesmo pavimento já usam a mesma armação).</p>")
    else:
        linhas_s = [[escape(p.a), escape(p.b),
                     rr.barra(p.semelhanca, f"{n(100 * p.semelhanca, 0)} %", cor=rr.COR["ok"] if p.semelhanca >= 1.0
                              else rr.COR["destaque"]),
                     str(p.iguais), escape(", ".join(p.diferencas)) or "nenhuma (iguais)"] for p in pares]
        corpo.append(rr._tabela(["Pavimento", "Semelhante a", "Semelhança", "Peças iguais", "Peças que mudam"],
                                linhas_s, ["left", "left", "left", "right", "left"]))
        corpo.append(rr._notas(
            "Semelhança = peças iguais / peças das duas plantas juntas (índice de Jaccard), comparando a posição e a "
            "seção das vigas, o contorno, a espessura e a carga das lajes e a seção dos pilares.",
            "Iguais (100 %): podem virar um pavimento tipo com repetição. Quase iguais: armar um e conferir as peças "
            "que mudam no outro antes de copiar a armação."))
    corpo.append(rr._notas(f"Fonte: {FONTE}. Parâmetros nos critérios «Avaliação prévia»."))
    return rr._pagina("".join(corpo))
