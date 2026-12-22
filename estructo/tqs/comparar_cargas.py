"""T.12e (27/11/2026): somatório das reações por caso, TQS × Estructo (equilíbrio global). Sem Qt.

Fonte do TQS: `ESPACIAL\\FORnnnn.Lst` do pórtico espacial (Módulo Pórtico Espacial, «REACOES DOS APOIOS (Tf m)
NC. n <título>», «SOMA REACOES FX= FY= FZ=»), um bloco por caso simples (NC) e por combinação (CB); o cabeçalho
do bloco se repete na troca de página. Só os casos simples entram aqui.

Equivalência (TOLERANCIAS v1, item 4: soma das reações por caso, 0,1 %, sem piso; é equilíbrio puro e tem de bater
com a soma das cargas nos dois programas):
- «Peso Próprio» ↔ caso «PP» do Estructo;
- «Cargas permanentes» ↔ «Permanente»; «Cargas acidentais» ↔ «Variável»; «Cargas acidentais - Reduzidas» ↔
  «Variável reduzida» (D-2450);
- «Todas permanentes e acidentais…» (caso 1) ↔ PP + Permanente + Variável;
- os demais (vento, desaprumo…) ficam informativos com o ΣFX, ΣFY e ΣFZ do TQS; quando o Estructo tem um caso de
  mesmo nome, ele aparece ao lado, sem tolerância (direção e convenção do vento ainda não conferidas).

Estructo: soma das reações dos apoios e molas do pórtico (`ResultadoSnapshot.reacoes`, força do apoio na estrutura,
kN) do caso. tf → kN pelo fator do caso (D-17).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import INFO, SEM_PAR, ComparacaoViga, Hipotese, Linha, avaliar, limite
from estructo.unidades import KN_POR_TF

TOL_SOMA = (0.001, 0.0, 0.0)          # item 4
ARRED_TF = 0.005                      # FOR*.Lst imprime 2 casas (tf)
# D-2450 (VI.11d3): «Cargas acidentais - Reduzidas» (ACID_R, redutor de sobrecarga por piso) é o caso «Variável
# reduzida» do Estructo (D-2079), não a «Variável»: vem antes de «acidentais»
PARES = (("peso pr", ("PP",)), ("todas", ("PP", "Permanente", "Variável")),
         ("permanentes", ("Permanente",)), ("reduzidas", ("Variável reduzida",)), ("acidentais", ("Variável",)))


@dataclass(frozen=True)
class SomaCaso:
    numero: int
    titulo: str
    fx: float                        # tf
    fy: float
    fz: float


_CAB = re.compile(r"REACOES DOS APOIOS \(Tf m\)\s+(NC|CB)\.\s*(\d+)\s+(.*?)\s*-{3,}")
_SOMA = re.compile(r"SOMA REACOES\s+FX=\s*(-?[\d.]+)\s+FY=\s*(-?[\d.]+)\s+FZ=\s*(-?[\d.]+)")


def ler_somas(texto: str) -> list[SomaCaso]:
    """Os casos simples (NC) com a soma das reações, na ordem do arquivo."""
    saida: dict[int, SomaCaso] = {}
    atual = None
    for linha in texto.splitlines():
        m = _CAB.search(linha)
        if m:
            atual = (int(m.group(2)), m.group(3).strip()) if m.group(1) == "NC" else None
            continue
        s = _SOMA.search(linha)
        if s and atual is not None:
            saida[atual[0]] = SomaCaso(atual[0], atual[1], *(float(x) for x in s.groups()))
    return [saida[k] for k in sorted(saida)]


def casos_do_estructo(titulo: str) -> tuple[str, ...] | None:
    t = titulo.lower()
    return next((casos for chave, casos in PARES if chave in t), None)


def somas_do_estructo(portico) -> dict[str, tuple[float, float, float]]:
    """{caso: (ΣFX, ΣFY, ΣFZ)} em kN das reações do pórtico do Estructo."""
    _snap, resultados, _c, _a = portico
    saida = {}
    for caso, r in resultados.items():
        tot = [0.0, 0.0, 0.0]
        for v in r.reacoes.values():
            for k in range(3):
                tot[k] += v[k]
        saida[caso] = tuple(tot)
    return saida


def comparar(somas: list[SomaCaso], estructo: dict[str, tuple[float, float, float]] | None,
             fator: float = KN_POR_TF) -> list[ComparacaoViga]:
    """Uma comparação por caso do TQS, mais uma linha para cada caso do Estructo sem par."""
    usados: set[str] = set()
    saida = []
    for s in somas:
        comp = ComparacaoViga(f"NC {s.numero} · {s.titulo}")
        casos = casos_do_estructo(s.titulo)

        def lin(grandeza, t, e, sit=INFO, crit="", txt_e=""):
            comp.linhas.append(Linha(comp.nome, None, "Equilíbrio", grandeza, "kN", t, e, "", txt_e, sit, crit))

        if casos is not None:
            ok = estructo is not None and all(c in estructo for c in casos)
            t = s.fz * fator
            if ok:
                usados.update(casos)
                e = sum(estructo[c][2] for c in casos)
                arred = ARRED_TF * fator
                lin("ΣFZ das reações", t, e, avaliar(e, t, TOL_SOMA, 0.0, arred),
                    f"item 4 (±{limite(t, TOL_SOMA, 0.0, arred):.2f} kN)".replace(".", ","), " + ".join(casos))
            else:
                faltam = [c for c in casos if estructo is None or c not in estructo]
                lin("ΣFZ das reações", t, None, SEM_PAR, f"sem o caso {', '.join(faltam)} no Estructo")
            for nome, v in (("ΣFX das reações", s.fx), ("ΣFY das reações", s.fy)):
                lin(nome, v * fator, None, INFO, "informativo: cargas verticais (≈ 0)")
        else:
            par = next((c for c in (estructo or {}) if c.lower() == s.titulo.lower()), None)
            if par:
                usados.add(par)
            for k, (nome, v) in enumerate((("ΣFX das reações", s.fx), ("ΣFY das reações", s.fy),
                                           ("ΣFZ das reações", s.fz))):
                lin(nome, v * fator, estructo[par][k] if par else None, INFO,
                    "informativo: direção e convenção a conferir" if par else "sem caso de mesmo nome no Estructo")
            comp.avisos.append(f"{s.titulo}: caso horizontal ou sem equivalente fixo; só informativo")
        comp.hipoteses = [
            Hipotese("Fonte", "Pórtico espacial: soma das reações dos apoios (FOR*.Lst)",
                     "Pórtico espacial: soma das reações de apoios e molas", igual=False),
            Hipotese("Caso", s.titulo, " + ".join(casos) if casos else "—", igual=casos is not None),
        ]
        saida.append(comp)
    for c in sorted(set(estructo or {}) - usados):
        comp = ComparacaoViga(f"Estructo · {c}")
        comp.linhas.append(Linha(comp.nome, None, "Equilíbrio", "ΣFZ das reações", "kN", None, estructo[c][2], "", "",
                                 SEM_PAR, "caso só no Estructo"))
        saida.append(comp)
    return saida


def ler_pasta(pasta) -> tuple[list[SomaCaso], list[str]]:
    esp = rp.arquivo(pasta, "ESPACIAL")
    arqs = sorted(p for p in esp.iterdir() if re.fullmatch(r"FOR\d+\.LST", p.name.upper())) if esp else []
    if not arqs:
        raise ValueError("a pasta não tem ESPACIAL\\FORnnnn.Lst: processe o pórtico espacial no TQS")
    avisos = [f"vários pórticos ({', '.join(a.name for a in arqs)}): usado {arqs[0].name}"] if len(arqs) > 1 else []
    return ler_somas(rp.ler_texto(arqs[0])), avisos


def tem_resultados(pasta) -> bool:
    esp = rp.arquivo(pasta, "ESPACIAL") if pasta else None
    return bool(esp) and any(re.fullmatch(r"FOR\d+\.LST", p.name.upper()) for p in esp.iterdir())


__all__ = ["SomaCaso", "casos_do_estructo", "comparar", "ler_pasta", "ler_somas", "somas_do_estructo",
           "tem_resultados"]
