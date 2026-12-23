"""Placar geral Estructo × TQS (VI.10, pedido do Eng. Rodrigo em 10/12/2026): as faixas do Q.3f por grandeza. Sem Qt.

O relatório de cada obra (`obra_real`) julga cada linha pelas tolerâncias v1 (`docs/validacao/TOLERANCIAS.md`, dentro
ou fora). O placar soma, por grandeza, quantas linhas caem em cada faixa de diferença do Q.3f (aprovadas pelo Eng.
Rodrigo em 14/11/2026: 1 %, 5 % e 10 %) e quantas ficam dentro da META da grandeza:

| Grandeza | O que entra (área · grupo do relatório) | Meta |
|---|---|---|
| Equilíbrio | Equilíbrio · Equilíbrio (ΣFZ das reações por caso) | 1 % |
| Reações | Vigas · Reações; Fundações · Cargas (carga do pilar no bloco) | 5 % |
| Esforços | Vigas · Esforços; Pilares · Esforços verticais; Pórtico (VTN) · Esforços verticais (VTN) | 5 % |
| Aço necessário | Vigas · Flexão (As calculada); Vigas · Cisalhamento, só «Asw calc.»; Pilares · Aço necessário (As nec. da ASFOCS por lance e bitola; sem ela, o ASnec da LISPIL); Fundações · Aço necessário (blocos: Prin.X/Y calculado da BLOCO.LST; sapatas: As,det calculado da DIMSAP); Lajes · Aço necessário (As/m calculado no pico de cada laje maciça, faixas FAP/FAN do TQS) | 10 % |
| γz | Estabilidade · γz (casos simples de vento) | 1 % |

As metas são as da D-1880 (decidida pelo Eng. Rodrigo em 11/12/2026); as faixas são as do Q.3f e não mudam.
D-1883 (Eng. Rodrigo, 11/12/2026): o aço do placar é o NECESSÁRIO calculado pelo TQS nas listagens, nunca o detalhado
(o detalhamento entregue tem edição à mão: pilares com aço crescente de baixo para cima na prumada etc.); vale para
lajes, vigas, pilares, sapatas e blocos. O peso detalhado (Aço por elemento · Peso de aço) fica só nas tolerâncias v1.
Vigas, pilares, sapatas, blocos e lajes (D-1884) têm o As necessário dos dois lados. Nas lajes o consumo do TQS não
é referência (Eng. Rodrigo, 11/12/2026: não é realista): entra só o As/m calculado no pico de cada laje maciça, das
faixas do TQS extraídas no notebook (`--lajes-tqs` do tools/validar_obra.py).

Diferença relativa de uma linha (D-1881, hipótese): |E − T| / max(|T|, 5 % do maior |T| da mesma grandeza na obra).
O piso de 5 % é o mesmo que já ordena as divergências (`obra_real.PISO_ORDEM`): sem ele, um momento de 0,2 kN·m num
ponto de inflexão caía na faixa > 10 % com qualquer diferença de arredondamento (TOLERANCIAS v1, seção 1, piso físico).
Linhas sem par, informativas e sem valor numérico dos dois lados não entram.
"""
from __future__ import annotations

from dataclasses import dataclass, field

FAIXAS = (0.01, 0.05, 0.10)                                   # Q.3f, 14/11/2026
ROTULOS = ("≤ 1 %", "1–5 %", "5–10 %", "> 10 %")
PISO = 0.05                                                   # D-1881

# D-1880 (proposta): meta de cada grandeza, uma das faixas do Q.3f
METAS = {"Equilíbrio": 0.01, "Reações": 0.05, "Esforços": 0.05, "Aço necessário": 0.10, "γz": 0.01}
GRANDEZAS = tuple(METAS)
# D-2368 (Eng. Rodrigo, 20/12/2026: «se atingir as metas, tente metas mais avançadas»): metas apertadas, só informativas
# ao lado das da D-1880 (que não mudam): esforços e reações a 2 %, aço a 5 %
METAS_APERTADAS = {"Equilíbrio": 0.01, "Reações": 0.02, "Esforços": 0.02, "Aço necessário": 0.05, "γz": 0.01}

_MAPA = {("Equilíbrio", "Equilíbrio"): "Equilíbrio",
         ("Vigas", "Reações"): "Reações",
         ("Fundações", "Cargas"): "Reações",
         ("Vigas", "Esforços"): "Esforços",
         ("Pilares", "Esforços verticais"): "Esforços",
         ("Pórtico (VTN)", "Esforços verticais (VTN)"): "Esforços",
         ("Vigas", "Flexão"): "Aço necessário",                     # D-1883: As calculada (RELGER)
         ("Pilares", "Aço necessário"): "Aço necessário",            # D-1885: As nec. da ASFOCS (ou ASnec LISPIL)
         ("Fundações", "Aço necessário"): "Aço necessário",          # D-1884: Prin. (BLOCO.LST), As,det (DIMSAP)
         ("Lajes", "Aço necessário"): "Aço necessário",              # D-1884: As/m calculado no pico (FAP/FAN)
         ("Estabilidade", "γz"): "γz"}
# D-1883: no grupo Cisalhamento só a armadura calculada entra (Vsd é esforço; Asw mín. e estribo adotado não)
_MAPA_LINHA = {("Vigas", "Cisalhamento", "Asw calc. (cis. + torção)"): "Aço necessário"}


def grandeza(area: str, grupo: str, nome: str = "") -> str | None:
    """A grandeza do placar de uma linha do relatório, ou None (fica só nas tolerâncias v1)."""
    return _MAPA_LINHA.get((area, grupo, nome)) or _MAPA.get((area, grupo))


def faixa(diferenca_relativa: float) -> int:
    """Índice da faixa do Q.3f (0: ≤ 1 %, 1: 1–5 %, 2: 5–10 %, 3: > 10 %)."""
    for k, lim in enumerate(FAIXAS):
        if diferenca_relativa <= lim + 1e-12:
            return k
    return len(FAIXAS)


def escalas_da_linha(ln) -> tuple[tuple[str, float], ...]:
    """(grandeza, |T|) que a linha dá ao «maior |T| da grandeza na obra» (D-1881). D-2598: em «Mk: maior diferença nos 13
    pontos», o maior dos 13 pontos no TQS de cada envoltória (`Linha.escalas`); nas outras, o |T| da linha."""
    return tuple(getattr(ln, "escalas", ()) or ()) or ((ln.grandeza, abs(ln.tqs)),)


def diferenca_relativa(estructo: float, tqs: float, maior: float, folga: float = 0.0) -> float:
    """D-1881: |E − T| / max(|T|, PISO·maior); 0 quando os dois são nulos. D-2353: a `folga` absoluta medida no próprio
    TQS sai da diferença antes (max(|E − T| − folga, 0)); D-2354: o arredondamento da listagem entra na folga."""
    base = max(abs(tqs), PISO * abs(maior))
    d = max(abs(estructo - tqs) - abs(folga), 0.0)
    if base <= 1e-12:
        return 0.0 if d <= 1e-12 else float("inf")
    return d / base


@dataclass
class PlacarGrandeza:
    grandeza: str
    meta: float
    faixas: list[int] = field(default_factory=lambda: [0, 0, 0, 0])
    dentro_apertada: int | None = None     # D-2368: linhas dentro da meta apertada (None: placar antigo, sem a conta)

    @property
    def n(self) -> int:
        return sum(self.faixas)

    @property
    def dentro_meta(self) -> int:
        return sum(q for k, q in enumerate(self.faixas) if k == 0 or FAIXAS[k - 1] < self.meta - 1e-12)

    @property
    def fora_meta(self) -> int:
        return self.n - self.dentro_meta

    @property
    def fracao(self) -> float | None:
        return self.dentro_meta / self.n if self.n else None


@dataclass(frozen=True)
class ForaDaMeta:
    grandeza: str
    area: str
    elemento: str
    vao: int | None
    linha: str                     # «grupo: grandeza (unidade)»
    tqs: float
    estructo: float
    diferenca: float               # relativa (D-1881)


def calcular(areas: dict) -> tuple[list[PlacarGrandeza], list[ForaDaMeta]]:
    """O placar de uma obra a partir das comparações por área (as mesmas de `obra_real.consolidar`)."""
    placar, fora, _ap = calcular_com_apertada(areas)
    return placar, fora


def calcular_com_apertada(areas: dict) -> tuple[list[PlacarGrandeza], list[ForaDaMeta], list[ForaDaMeta]]:
    """`calcular` e mais as linhas dentro da meta (D-1880) mas fora da meta apertada (D-2368), para a fila de fechar
    as apertadas sem rodar diagnóstico à parte."""
    linhas = []
    maiores: dict[tuple[str, str, str], float] = {}
    for area, comps in areas.items():
        for comp in comps:
            for ln in comp.linhas:
                g = grandeza(area, ln.grupo, ln.grandeza)
                if g is None or ln.tqs is None or ln.estructo is None or ln.situacao not in ("dentro", "fora"):
                    continue
                k = (area, ln.grupo, ln.grandeza)
                for nome_g, v in escalas_da_linha(ln):
                    kg = (area, ln.grupo, nome_g)
                    maiores[kg] = max(maiores.get(kg, 0.0), v)
                linhas.append((g, area, comp.nome, ln, k))
    placar = {g: PlacarGrandeza(g, METAS[g], dentro_apertada=0) for g in GRANDEZAS}
    fora, fora_ap = [], []
    for g, area, nome, ln, k in linhas:
        dr = diferenca_relativa(ln.estructo, ln.tqs, maiores[k],
                                abs(getattr(ln, "folga", 0.0)) + abs(getattr(ln, "arredondamento", 0.0)))
        f = faixa(dr)
        placar[g].faixas[f] += 1
        if dr <= METAS_APERTADAS[g] + 1e-12:
            placar[g].dentro_apertada = (placar[g].dentro_apertada or 0) + 1
        if dr > METAS_APERTADAS[g] + 1e-12:
            item = ForaDaMeta(g, area, nome, ln.vao, f"{ln.grupo}: {ln.grandeza} ({ln.unidade})".replace(" ()", ""),
                              float(ln.tqs), float(ln.estructo), dr)
            (fora if dr > METAS[g] + 1e-12 else fora_ap).append(item)
    def ordem(x: ForaDaMeta) -> tuple[int, float]:
        return GRANDEZAS.index(x.grandeza), -x.diferenca

    fora.sort(key=ordem)
    fora_ap.sort(key=ordem)
    return list(placar.values()), fora, fora_ap


def _pct(x: float | None, casas: int = 0) -> str:
    return "—" if x is None else f"{100 * x:.{casas}f} %".replace(".", ",")


def tabela_md(placar: list[PlacarGrandeza]) -> list[str]:
    """Linhas Markdown da tabela do placar de uma obra."""
    out = ["| Grandeza | Meta | " + " | ".join(ROTULOS) + " | Comparadas | Dentro da meta | Meta apertada | Dentro dela |",
           "|---|---:|" + "---:|" * len(ROTULOS) + "---:|---:|---:|---:|"]
    for p in placar:
        ap = METAS_APERTADAS.get(p.grandeza)
        if not p.n:
            out.append(f"| {p.grandeza} | {_pct(p.meta)} | " + " | ".join("—" for _ in ROTULOS) +
                       f" | 0 | não se aplica | {_pct(ap)} | — |")
            continue
        dentro_ap = "—" if p.dentro_apertada is None else \
            f"{p.dentro_apertada} ({_pct(p.dentro_apertada / p.n)})"
        out.append(f"| {p.grandeza} | {_pct(p.meta)} | " + " | ".join(str(q) for q in p.faixas) +
                   f" | {p.n} | {p.dentro_meta} ({_pct(p.fracao)}) | {_pct(ap)} | {dentro_ap} |")
    return out


def de_dict(d: dict) -> PlacarGrandeza:
    return PlacarGrandeza(d["grandeza"], d["meta"], list(d["faixas"]), d.get("dentro_apertada"))
