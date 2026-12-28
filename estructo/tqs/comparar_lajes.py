"""D-1884 (placar VI.10e): lajes comparadas pelo As/m CALCULADO no pico de cada laje, TQS × Estructo. Sem Qt.

Decisão do Eng. Rodrigo (11/12/2026, cartão): o consumo de aço das lajes do TQS não é realista e não é referência; o
placar compara só o As por metro calculado, positivo e negativo, nas duas direções das barras, no máximo da laje.

TQS: o máximo por planta, laje, sinal e direção das faixas de armadura (`FOR*.FAP` positivas, `FOR*.FAN` negativas),
extraído no notebook do Eng. Rodrigo para um CSV com «;» (colunas planta;laje;sinal;dir;As_cm2_m;tipo;…; rodada
«Extrair do TQS o aço calculado das lajes», 11/12/2026). Na maciça o As em cm²/m conferiu com a NBR 6118 em 108 faixas
(erro até 0,013 %, já com o As mínimo); na nervurada o valor gravado é por nervura e foi convertido pelo intereixo sem
conferência numa tela do TQS: essas linhas ficam informativas.

Estructo: `lajes.dimensionamento.Camada.as_necessaria` = max(As calculado, As mínimo) (cm²/m), o maior das camadas da
laje com face inferior (sinal «+») ou superior (sinal «−») e barras na direção (`direcao` x/y = «dir» X/Y do TQS, a
direção das barras da faixa).

Capitel da nervurada (D-4330): o negativo sobre o pilar fica na região maciça (`nervurada.DirecaoMacico`), fora das camadas da
laje. As faixas maciças das FAN do TQS sobre o capitel entram no máximo da laje; sem ele, o placar lia só o negativo da borda.

Positivo da nervurada (D-4410): também fora das camadas. O da região maciça é o `DirecaoMacico.as_necessaria` (cm²/m, barras das nervuras
mais as complementares) e só ele faz par com uma faixa maciça das FAP; o das nervuras é por nervura e fica sem par.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from estructo.lajes.dimensionamento import NEGATIVA_CONTINUIDADE
from estructo.tqs import normalizar_nome
from estructo.tqs.comparar_vigas import INFO, SEM_PAR, TOL_AS, ComparacaoViga, Hipotese, Linha, avaliar, limite

MACICA = "macica"
SINAIS = {"+": "inferior", "-": "superior"}
CAPITEL = "+ capitel"             # D-4410: o positivo da região maciça da nervurada, par só da faixa maciça do TQS


@dataclass(frozen=True)
class AsLajeTQS:
    planta: str
    laje: str
    sinal: str                    # «+» positivo, «-» negativo
    direcao: str                  # «X» ou «Y»: direção das barras da faixa
    as_cm2_m: float
    tipo: str                     # «macica», «nervura_T», «nervura_retangular»
    mk_tfm: float | None = None


def _f(t: str) -> float | None:
    t = (t or "").strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def ler_csv(texto: str) -> list[AsLajeTQS]:
    """As linhas de `lajes-As-calculado.csv` (o máximo por planta, laje, sinal e direção)."""
    saida = []
    for row in csv.DictReader(io.StringIO(texto), delimiter=";"):
        v = _f(row.get("As_cm2_m", ""))
        if v is None or row.get("sinal") not in SINAIS:
            continue
        saida.append(AsLajeTQS(row["planta"].strip(), row["laje"].strip(), row["sinal"], row["dir"].strip().upper(), v,
                               row.get("tipo", "").strip(), _f(row.get("Mk", ""))))
    return saida


def camadas_dos_capiteis(nervurada) -> list:
    """D-4330: os negativos das regiões maciças (capitéis) da nervurada, um por direção, por pilar ou por faixa."""
    saida = []
    for reg in getattr(nervurada, "regioes", ()):
        for r in reg.direcoes.values():
            saida += [c for c in (r.negativo, *(p.negativo for p in r.negativos_pilar)) if c is not None]
    return saida


def positivos_dos_capiteis(nervurada) -> dict[str, float]:
    """D-4410: direção das barras → maior As necessário (cm²/m) do positivo nas regiões maciças da nervurada."""
    saida: dict[str, float] = {}
    for reg in getattr(nervurada, "regioes", ()):
        for d, r in reg.direcoes.items():
            saida[d.upper()] = max(saida.get(d.upper(), 0.0), r.as_necessaria)
    return saida


def lajes_do_estructo(proc) -> dict[str, dict]:
    """{nome da laje: {(sinal, «X»/«Y»): cm²/m}} de um `lajes.processamento.ProcessamentoLajes`: em cada laje
    dimensionada, o maior As necessário das camadas, com as dos capitéis da nervurada, por face e direção das barras. O positivo
    das regiões maciças vai à parte, com o sinal `CAPITEL`."""
    saida: dict[str, dict] = {}
    vizinhas: list[tuple[str, tuple, float]] = []
    for lp in proc.lajes.values():
        dim = getattr(lp, "dimensionamento", None)
        if dim is None:
            continue
        item = saida.setdefault(lp.nome, {})
        for c in (*dim.camadas, *camadas_dos_capiteis(getattr(lp, "nervurada", None))):
            sinal = next((s for s, f in SINAIS.items() if f == c.face), None)
            if sinal is None:
                continue
            k = (sinal, c.direcao.upper())
            item[k] = max(item.get(k, 0.0), c.as_necessaria)
            # D-2462: o negativo de continuidade é guardado numa das duas lajes do apoio; a faixa negativa do TQS
            # entra no máximo das duas (as lajes que o eixo dela atravessa), então ele conta também para a vizinha
            apoio = getattr(getattr(lp, "painel", None), "apoios", {}).get(getattr(c, "lado", "")) \
                if getattr(c, "papel", "") == NEGATIVA_CONTINUIDADE and not getattr(c, "na_viga_de_desnivel", False) else None
            if apoio is not None and apoio.vizinha_id:
                vizinhas.append((apoio.vizinha_id, k, c.as_necessaria))
        for d, v in positivos_dos_capiteis(getattr(lp, "nervurada", None)).items():
            item[(CAPITEL, d)] = v
    nomes = {getattr(lp, "laje_id", k): lp.nome for k, lp in proc.lajes.items()}
    for vid, k, v in vizinhas:
        if vid in nomes and nomes[vid] in saida:
            item = saida[nomes[vid]]
            item[k] = max(item.get(k, 0.0), v)
    return saida


def comparar_planta(planta: str, tqs: list[AsLajeTQS], estructo: dict[str, dict] | None) -> list[ComparacaoViga]:
    """Uma comparação por laje do TQS na planta (grupo «Aço necessário», item 13); sem a planta processada no
    Estructo, as linhas ficam sem par."""
    est = {normalizar_nome(k): v for k, v in (estructo or {}).items()}
    por_laje: dict[str, list[AsLajeTQS]] = {}
    for t in tqs:
        por_laje.setdefault(t.laje, []).append(t)
    comps = []
    for laje, linhas in por_laje.items():
        nome = f"{planta} · {laje}"
        comp = ComparacaoViga(nome)
        e = est.get(normalizar_nome(laje)) if estructo is not None else None
        if e is None:
            comp.avisos.append(f"{nome}: sem a laje dimensionada no Estructo")
        for t in sorted(linhas, key=lambda x: (x.sinal != "+", x.direcao)):
            rot = f"As/m {'positivo' if t.sinal == '+' else 'negativo'} {t.direcao} (pico da laje)"
            ve = None if e is None else e.get((t.sinal, t.direcao))
            if t.sinal == "+" and t.tipo == MACICA and e is not None:
                ve = max((v for v in (ve, e.get((CAPITEL, t.direcao))) if v is not None), default=None)
            if ve is None:
                comp.linhas.append(Linha(nome, None, "Aço necessário", rot, "cm²/m", t.as_cm2_m, None, "", "",
                                         SEM_PAR if e is None else INFO, "informativo: sem par no Estructo"))
            elif t.tipo != MACICA:
                comp.linhas.append(Linha(nome, None, "Aço necessário", rot, "cm²/m", t.as_cm2_m, ve, "", "", INFO,
                                         f"informativo: {t.tipo}, cm²/nervura convertido pelo intereixo sem "
                                         "conferência no TQS (D-1884)"))
            else:
                comp.linhas.append(Linha(nome, None, "Aço necessário", rot, "cm²/m", t.as_cm2_m, ve, "", "",
                                         avaliar(ve, t.as_cm2_m, TOL_AS, 0.0),
                                         f"item 13 (±{limite(t.as_cm2_m, TOL_AS, 0.0):.2f} cm²/m)".replace(".", ",")))
        comp.hipoteses = [
            Hipotese("Referência", "Faixas de armadura do TQS (FAP/FAN), máximo da laje",
                     "Maior As necessário das camadas da laje", igual=False),
            Hipotese("Consumo", "Fora (D-1884: o consumo das lajes do TQS não é realista)", "Fora", igual=True),
        ]
        comps.append(comp)
    return comps


__all__ = ["AsLajeTQS", "comparar_planta", "lajes_do_estructo", "ler_csv"]
