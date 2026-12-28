"""Placar VI.10 (11/12/2026): γz dos casos simples de vento, TQS × Estructo. Sem Qt.

Fonte do TQS: ``ESPACIAL\\PORALF.LST``, tabela «Parâmetro de estabilidade (GamaZ) para os carregamentos simples de
vento» (Caso, Ang, CTot, M2, CHor, M1, Mig, GamaZ, Alfa, Obs; γz = 1/(1 − M2/M1·γf/γf3), legenda da própria listagem).
Obra sem vento lista a tabela vazia: o γz não se aplica e nada é comparado.

Estructo: `estabilidade.gama_z_do_caso` (cargas verticais × 1 e o vento × 1, deslocamento só do vento; NBR 6118:2023,
15.5.3, com γf/γf3 = 1,4/1,1), o mesmo número do relatório de estabilidade. Pareamento pelo ângulo do vento (direção
da resultante das forças nodais do caso, ±1°).

Tolerância: TOLERANCIAS v1, item 11 (γz: 0,01 absoluto).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from estructo.tqs import texto_de_bytes
from estructo.tqs.comparar_vigas import INFO, SEM_PAR, ComparacaoViga, Hipotese, Linha, avaliar

TOL_GAMA_Z = (0.0, 0.0, 0.01)        # item 11: 0,01 em γz (o terceiro termo é o mínimo absoluto do piso)
GRUPO = "γz"
TOL_ANGULO = 1.0                     # graus


@dataclass(frozen=True)
class GamaZTQS:
    caso: int
    angulo: float
    gama_z: float


def ler_poralf(conteudo: bytes | str) -> list[GamaZTQS]:
    """As linhas da tabela do γz dos casos simples de vento do PORALF.LST."""
    linhas = texto_de_bytes(conteudo).split("\n")
    saida = []
    dentro = False
    for ln in linhas:
        if "GamaZ) para os carregamentos simples de vento" in ln:
            dentro = True
            continue
        if not dentro:
            continue
        p = ln.split()
        if not p or set(ln.strip()) == {"="} or p[0] == "Caso":
            if saida and not p:
                break
            continue
        if not re.fullmatch(r"\d+", p[0]):
            break
        try:
            saida.append(GamaZTQS(int(p[0]), float(p[1]), float(p[7])))
        except (IndexError, ValueError):
            break
    return saida


_FAVT_PILARES = re.compile(r"\(FAVt\s*\)\s+para combina\S+ de ELU - pilares")


def multh_nas_combinacoes(conteudo: bytes | str) -> dict[int, tuple[float, float]]:
    """D-2537: {caso: (MultH, FAVt)} da tabela «(FAVt ) para combinações de ELU - pilares e fundações» do PORALF.LST.
    Vazio sem vento ou com o edifício processado por P-Δ no TQS (a tabela é então a do RM2M1)."""
    saida: dict[int, tuple[float, float]] = {}
    dentro = False
    for ln in texto_de_bytes(conteudo).split("\n"):
        if _FAVT_PILARES.search(ln):
            dentro = True
            continue
        if not dentro:
            continue
        p = ln.split()
        if not p or set(ln.strip()) == {"="} or p[0] == "Caso":
            if saida and not p:
                break
            continue
        try:
            saida[int(p[0])] = (float(p[6]), float(p[7]))
        except (IndexError, ValueError):
            break
    return saida


def angulo_do_caso(snap, caso: str) -> float | None:
    """Direção (graus, 0–360) da resultante horizontal das forças nodais do caso."""
    fs = [c.forca for c in snap.cargas_nodais if c.caso == caso]
    hx, hy = sum(f[0] for f in fs), sum(f[1] for f in fs)
    return math.degrees(math.atan2(hy, hx)) % 360.0 if math.hypot(hx, hy) > 1e-9 else None


def gamas_do_estructo(portico) -> dict[str, tuple[float | None, float | None]]:
    """{caso de vento: (ângulo, γz)} do pórtico do Estructo (`ProcessamentoPilares.portico`)."""
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import estabilidade as es
    from estructo.fundacoes.blocos import cargas as cb
    snap, resultados = portico[0], portico[1]
    # D-3789: a carga vertical do PORALF é a do caso 1 («Todas permanentes e acidentais dos pavimentos»), sem os casos próprios do usuário;
    # só aqui, na comparação: o relatório e o dimensionamento do Estructo contam a carga inteira
    verticais = [c for c in es.casos_verticais(snap) if c in resultados and c in dp.CASOS_VERTICAIS]
    saida = {}
    for k in snap.casos:
        if k.tipo == cb.VENTO and k.id in resultados:
            _g, gz, _av = es.gama_z_do_caso(snap, resultados, k.id, verticais)
            saida[k.id] = (angulo_do_caso(snap, k.id), gz)
    return saida


def _diferenca_angular(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _pares_por_angulo(tqs: list[GamaZTQS], estructo) -> dict[int, str]:
    """{id do caso do TQS: caso do Estructo} no mesmo ângulo. Com a excentricidade nos dois sentidos há dois casos por ângulo, e o PORALF não diz
    o sinal de cada um: os dois são pareados pela ordem do γz (o menor com o menor), como os momentos dos pilares «pelo valor»."""
    livres = {c: (a, g) for c, (a, g) in sorted(estructo.items()) if a is not None}
    pares: dict[int, str] = {}
    for t in tqs:
        if id(t) in pares:
            continue
        iguais = [u for u in tqs if id(u) not in pares and _diferenca_angular(u.angulo, t.angulo) <= TOL_ANGULO]
        casos = [c for c, (a, _g) in livres.items() if _diferenca_angular(a, t.angulo) <= TOL_ANGULO]
        if len(iguais) == len(casos) and all(livres[c][1] is not None for c in casos):
            iguais.sort(key=lambda u: u.gama_z)
            casos.sort(key=lambda c: livres[c][1])
        for u, c in zip(iguais, casos):
            pares[id(u)] = c
            del livres[c]
    return pares


def comparar(tqs: list[GamaZTQS], estructo: dict[str, tuple[float | None, float | None]]) -> list[ComparacaoViga]:
    """Uma comparação por caso de vento do TQS."""
    saida = []
    usados = set()
    pares = _pares_por_angulo(tqs, estructo)
    for t in tqs:
        comp = ComparacaoViga(f"Vento {t.angulo:g}° (caso {t.caso})")
        par = pares.get(id(t))
        if par is None:
            comp.linhas.append(Linha(comp.nome, None, GRUPO, "γz do caso simples", "", t.gama_z, None, "", "", SEM_PAR,
                                     "sem caso de vento do Estructo no mesmo ângulo"))
        else:
            usados.add(par)
            gz = estructo[par][1]
            if gz is None:
                comp.linhas.append(Linha(comp.nome, None, GRUPO, "γz do caso simples", "", t.gama_z, None, "", "",
                                         SEM_PAR, f"{par}: γz não calculado no Estructo (M1 nulo ou instável)"))
            else:
                comp.linhas.append(Linha(comp.nome, None, GRUPO, "γz do caso simples", "", t.gama_z, gz, "", par,
                                         avaliar(gz, t.gama_z, TOL_GAMA_Z, 0.0), "item 11 (±0,01)"))
        comp.hipoteses = [Hipotese("Fonte", "PORALF.LST, casos simples de vento", "estabilidade.gama_z_do_caso",
                                   igual=True)]
        saida.append(comp)
    for c in sorted(set(estructo) - usados):
        comp = ComparacaoViga(f"Estructo · {c}")
        comp.linhas.append(Linha(comp.nome, None, GRUPO, "γz do caso simples", "", None, estructo[c][1], "", "", INFO,
                                 "caso de vento só no Estructo"))
        saida.append(comp)
    return saida


def ler_pasta(pasta) -> list[GamaZTQS]:
    from estructo.tqs import resultados_pilares as rp
    esp = rp.arquivo(pasta, "ESPACIAL")
    arq = rp.arquivo(esp, "PORALF.LST") if esp else None
    return ler_poralf(arq.read_bytes()) if arq else []
