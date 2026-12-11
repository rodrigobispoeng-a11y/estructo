"""S.11e3g (D-1054, Eng. Rodrigo 30/11/2026): as cargas verticais em dois pórticos, como o TQS. Sem Qt; kN, m.

O pórtico do TQS (ajuda «Pórtico Espacial», multiplicadores MULAXI e MULETR; conferido no .POR da rodada R2 da ponte,
números só na pasta privada) resolve as verticais duas vezes e o dimensionamento toma a envoltória:
- casos verticais principais: as vigas de transição com a inércia × MULETR e a área dos pilares × max(MULAXI, MULETR)
  (o MULAXI fica pelo menos igual ao MULETR onde a transição é multiplicada; no .POR, × 10 em todos os pilares);
- casos «VTN»: as vigas de transição com a inércia normal e a área dos pilares × MULAXI.
Os casos horizontais (vento e desaprumo) ficam com a área × 1 nos dois, e o P-Δ (combinações de 2ª ordem) usa só o
pórtico principal.

No Estructo o pórtico principal (`portico.gerar`) já sai com a área dos pilares × max(MULAXI, MULETR) no conjunto
ELU_vertical (critério `portico_vtn` ligado); o pórtico com as vigas de transição enrijecidas é o da D-996
(`pilares_nascendo.portico_enrijecido`). Este módulo monta o VTN: o mesmo snapshot com a área dos pilares (lances e
lâminas) × MULAXI no ELU_vertical; as vigas de transição já ficam com a inércia normal no pórtico principal.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.analitico import contrato as ct

MOTIVOS_PILAR = ("lance_pilar",)      # as lâminas do pilar-parede também têm origem[0] «lance_pilar»
CONJUNTO = "ELU_vertical"


def _par(snap, chave, padrao):
    for x in snap.parametros:
        if x.chave == chave:
            return float(x.valor)
    return padrao


def fatores(snap: ct.AnalysisSnapshot) -> tuple[float, float] | None:
    """(fator da área dos pilares no pórtico principal, no VTN), ou None quando não há VTN (critério `portico_vtn`
    desligado, ou os dois fatores iguais: MULETR ≤ MULAXI)."""
    if _par(snap, "portico_vtn", 0.0) < 0.5:
        return None
    mulaxi = _par(snap, "portico_mulaxi", 1.0)
    principal = max(mulaxi, _par(snap, "portico_transicao_multiplicador", 1.0))
    if principal <= mulaxi + 1e-12:
        return None
    return principal, mulaxi


def _vertical(b: ct.BarraAnalitica, m: tuple, mulaxi: float) -> tuple:
    """Modificadores das verticais no VTN: área × MULAXI; no pilar-parede com faixas (D-2080), também a inércia do
    feixe com a área × MULAXI (fIy = MULAXI·ty + oy)."""
    if b.inercia_faixas is None:
        return (mulaxi, *m[1:])
    ty, oy, tz, oz = b.inercia_faixas[:4]          # D-2080b: o par do Iyz segue com a área (fA = m[0]) no núcleo
    return (mulaxi, mulaxi * ty + oy, mulaxi * tz + oz, m[3])


def portico_vtn(snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot | None:
    """O snapshot VTN: a área das barras dos pilares × MULAXI no conjunto das verticais; None se não há VTN."""
    f = fatores(snap)
    if f is None:
        return None
    _principal, mulaxi = f
    barras, mudou = [], False
    for b in snap.barras:
        if b.origem and b.origem[0].motivo in MOTIVOS_PILAR:
            b = replace(b, modificadores=tuple((c, _vertical(b, m, mulaxi) if c == CONJUNTO else m)
                                               for c, m in b.modificadores))
            mudou = True
        barras.append(b)
    if not mudou:
        return None
    parametros = tuple(snap.parametros) + (ct.Parametro(
        "vtn", ct.arred(mulaxi), "D-1054: verticais com a área dos pilares × MULAXI (VTN do TQS, envoltória)"),)
    return ct.com_hash(replace(snap, barras=tuple(barras), parametros=parametros))


def resolver_vtn(snap: ct.AnalysisSnapshot, resultados: dict, vtn: ct.AnalysisSnapshot, resolver_caso) -> dict:
    """Os casos do VTN: os verticais resolvidos de novo; os horizontais são os mesmos do pórtico principal (as barras
    só mudam no conjunto das verticais), com o hash do VTN para a superposição."""
    verticais = {c.id for c in snap.casos if c.conjunto_id == CONJUNTO}
    return {caso: resolver_caso(vtn, caso) if caso in verticais else replace(r, hash_snapshot=vtn.hash)
            for caso, r in resultados.items()}
