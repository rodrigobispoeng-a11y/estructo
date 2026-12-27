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
TIRANTE = "Só tração (tirante)"       # modo de trabalho do pilar (`modelo.elementos.TRABALHO_PILAR`)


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


def _area_de_base(b: ct.BarraAnalitica) -> float:
    """D-2996: o fator de área que o lance já tem sem o MULAXI (0,1 no pilar de compatibilização; 1 nos outros)."""
    return dict(b.modificadores).get("ELS", (1.0,))[0]


def _vertical(b: ct.BarraAnalitica, m: tuple, mulaxi: float) -> tuple:
    """Modificadores das verticais no VTN: área × MULAXI (e × o fator de base da D-2996); no pilar-parede com faixas (D-2080), também a inércia do
    feixe com a área × MULAXI (fIy = MULAXI·ty + oy)."""
    if b.inercia_faixas is None:
        return (mulaxi * _area_de_base(b), *m[1:])
    ty, oy, tz, oz = b.inercia_faixas[:4]          # D-2080b: o par do Iyz segue com a área (fA = m[0]) no núcleo
    return (mulaxi, mulaxi * ty + oy, mulaxi * tz + oz, m[3])


def portico_vtn(snap: ct.AnalysisSnapshot, hash_: str | None = None) -> ct.AnalysisSnapshot | None:
    """O snapshot VTN: a área das barras dos pilares × MULAXI no conjunto das verticais; None se não há VTN."""
    f = fatores(snap)
    if f is None:
        return None
    _principal, mulaxi = f
    tirante_sem = _par(snap, "portico_tirante_sem_mulaxi", 0.0) >= 0.5      # D-4080: o tirante já vem com a área × 1
    barras, mudou = [], False
    for b in snap.barras:
        if b.origem and b.origem[0].motivo in MOTIVOS_PILAR:
            fator = 1.0 if tirante_sem and b.trabalho == TIRANTE else mulaxi
            b = replace(b, modificadores=tuple((c, _vertical(b, m, fator) if c == CONJUNTO else m)
                                               for c, m in b.modificadores))
            mudou = True
        barras.append(b)
    if not mudou:
        return None
    parametros = tuple(snap.parametros) + (ct.Parametro(
        "vtn", ct.arred(mulaxi), "D-1054: verticais com a área dos pilares × MULAXI (VTN do TQS, envoltória)"),)
    return ct.com_hash(replace(snap, barras=tuple(barras), parametros=parametros), hash_)


# D-2023 (VI.10b4k, OBRA-3 R02): o hiperestático de protensão não leva o MULAXI. No CASSIM.DAT do TQSW o caso HIPER
# é «(0) não afetada por MULAXI» (e «não afetada por VT»); no FOR0001.RSX da OBRA-3 o caso 5 encurta o lance 10,50–13,95
# do P8 (19 × 30, E 2,95·10⁶ tf/m²) 0,016 mm com N 0,77 tf: EA/L × 1 (48 700 tf/m), quando os casos 1–4 andam × 10.
# Com o MULAXI o pilar vira apoio quase rígido e prende o P·e das vigas protendidas: no P8 1,47 tf no topo × TQS 0,53.
# Os nomes são os de `estructo.lajes.hiperestatico.CASO` e `CASO_ATO`, sem importar as lajes aqui.
CASOS_SEM_MULAXI = frozenset({"Hiperestático de protensão", "Hiperestático de protensão no ato"})
CRITERIO_HIPERESTATICO = "portico_hiperestatico_sem_mulaxi"


def portico_sem_mulaxi(snap: ct.AnalysisSnapshot, hash_: str | None = None) -> ct.AnalysisSnapshot | None:
    """D-2023: o snapshot com a área dos pilares (lances e lâminas) × 1 no conjunto das verticais, para o hiperestático
    de protensão; None com o critério desligado ou sem pilar com o MULAXI (nada muda). `hash_` (PG.60): o nome dele, no
    lugar do hash do conteúdo."""
    if _par(snap, CRITERIO_HIPERESTATICO, 0.0) < 0.5:
        return None
    barras, mudou = [], False
    for b in snap.barras:
        m = dict(b.modificadores).get(CONJUNTO)
        if b.origem and b.origem[0].motivo in MOTIVOS_PILAR and m is not None and abs(m[0] - _area_de_base(b)) > 1e-12:
            b = replace(b, modificadores=tuple((c, _vertical(b, mm, 1.0) if c == CONJUNTO else mm)
                                               for c, mm in b.modificadores))
            mudou = True
        barras.append(b)
    if not mudou:
        return None
    parametros = tuple(snap.parametros) + (ct.Parametro(
        "hiperestatico_sem_mulaxi", 1.0, "D-2023: hiperestático de protensão com a área dos pilares × 1 (TQS)"),)
    return ct.com_hash(replace(snap, barras=tuple(barras), parametros=parametros), hash_)


def resolver_casos(snap: ct.AnalysisSnapshot, resolver_caso, casos=None) -> dict:
    """Os casos do snapshot (todos ou `casos`) por `resolver_caso(snap, caso)`; o hiperestático de protensão das
    verticais no `portico_sem_mulaxi` (D-2023), com o hash do snapshot para a superposição. PG.60: os casos da mesma
    rigidez vão em sequência a `resolver_caso` (que guarda o que eles dividem); a saída fica na ordem do snapshot."""
    saida = {}
    for sem_mulaxi, ids in grupos_de_casos(snap, casos):
        sem = sem_mulaxi_para_resolver(snap) if sem_mulaxi else None
        for caso in ids:
            r = resolver_caso(snap if sem is None else sem, caso)
            saida[caso] = r if sem is None else replace(r, hash_snapshot=snap.hash)
    return {c.id: saida[c.id] for c in snap.casos if c.id in saida}


def grupos_de_casos(snap: ct.AnalysisSnapshot, casos=None) -> list[tuple[bool, list[str]]]:
    """[(no `portico_sem_mulaxi`?, casos da mesma rigidez)] de `resolver_casos`, na ordem em que se resolvem."""
    grupos: dict = {}
    for c in snap.casos:
        if casos is None or c.id in casos:
            grupos.setdefault((c.id in CASOS_SEM_MULAXI and c.conjunto_id == CONJUNTO, c.conjunto_id, c.articulado), []).append(c.id)
    return [(sem_mulaxi, ids) for (sem_mulaxi, _conjunto, _articulado), ids in grupos.items()]


def sem_mulaxi_para_resolver(snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot | None:
    # o nome no lugar do hash do conteúdo (PG.60: 20 s na OBRA-7), que ninguém lê: o do resultado é o do snapshot
    return portico_sem_mulaxi(snap, f"{snap.hash}-sem-mulaxi")


def casos_do_vtn(snap: ct.AnalysisSnapshot) -> list[str]:
    """Os casos que o VTN resolve de novo: os verticais, menos o hiperestático de protensão (D-2023: um caso só)."""
    return [c.id for c in snap.casos if c.conjunto_id == CONJUNTO and c.id not in CASOS_SEM_MULAXI]


def resolver_vtn(snap: ct.AnalysisSnapshot, resultados: dict, vtn: ct.AnalysisSnapshot, resolver_caso) -> dict:
    """Os casos do VTN: os verticais resolvidos de novo; os horizontais e o hiperestático de protensão (D-2023: o
    caso 5 do TQS é um só, nas combinações principais e nas do VTN) são os mesmos do pórtico principal (as barras só
    mudam no conjunto das verticais), com o hash do VTN para a superposição."""
    verticais = set(casos_do_vtn(snap))
    return {caso: resolver_caso(vtn, caso) if caso in verticais else replace(r, hash_snapshot=vtn.hash)
            for caso, r in resultados.items()}
