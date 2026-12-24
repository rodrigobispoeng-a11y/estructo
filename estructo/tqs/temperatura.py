"""TR.3 (VI.12, D-2741): a variação de temperatura e a retração de cada pavimento, do pórtico do TQS (``ESPACIAL/FOR*.POR``).

No .POR cada caso de temperatura ou de retração traz a lista ``TEMPER n`` com uma linha por barra de viga do piso:
``7Z  25.000  15.000``, as temperaturas das faces de cima e de baixo em °C (rodada EST-TEMP-SONDA: uniforme +20 e
transversal +10 → 25 e 15; a face de cima é a primeira, pelo sinal da reação do apoio interno no RSX). A uniforme é a média
e a diferença é cima − baixo; a retração sai negativa. Cada barra vai ao pavimento da ocorrência na mesma cota. Com
valores diferentes entre as vigas do piso (variação por elemento no TQS), fica o mais frequente, com aviso. Só texto."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from estructo.tqs import texto_de_bytes
from estructo.tqs.portico_rsx import ErroPortico, ler_por

TOL_COTA = 0.02          # m
_LINHA = re.compile(r"^\s*(\d+)[XYZ]\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)")


def ler_casos(texto: str) -> list[tuple[str, dict[int, tuple[float, float]]]]:
    """[(título do caso, {barra: (face de cima, face de baixo)})] dos casos com ``TEMPER``, na ordem do .POR."""
    saida, titulo, atual, falta = [], "", None, 0
    linhas = texto.split("\n")
    for k, linha in enumerate(linhas):
        if linha.startswith("CASO"):
            titulo = re.sub(r"^\s*\d+\s+", "", linhas[k + 1]).strip() if k + 1 < len(linhas) else ""
        elif linha.startswith("TEMPER"):
            falta, atual = int(linha.split()[1]), {}
            saida.append((titulo, atual))
        elif falta:
            m = _LINHA.match(linha)
            if m:
                atual[int(m.group(1))] = (float(m.group(2)), float(m.group(3)))
            falta -= 1
    return saida


def importar(edificio, pasta) -> list[str]:
    """Grava `temperatura`, `temperatura_2` e `retracao` dos pavimentos; avisos."""
    arq = next(iter(sorted((Path(pasta) / "ESPACIAL").glob("FOR[0-9][0-9][0-9][0-9].POR"))), None)
    if arq is None:
        return []
    texto = texto_de_bytes(arq.read_bytes())
    if "\nTEMPER" not in texto:
        return []
    try:
        por = ler_por(texto)
    except ErroPortico as ex:
        return [f"temperatura e retração não lidas do ESPACIAL/{arq.name}: {ex}"]
    avisos, lidos, termicos = [], set(), 0
    cotas = [(i.cota, i.pavimento_id) for i in edificio.instancias()]
    for titulo, barras in ler_casos(texto):
        if titulo.lower().startswith("retra"):
            campo = "retracao"
        else:
            termicos += 1
            if termicos > 2:
                avisos.append(f"caso «{titulo}» do TQS fora da importação: o pavimento tem dois casos de temperatura")
                continue
            campo = "temperatura" if termicos == 1 else "temperatura_2"
        por_pav: dict[str, Counter] = {}
        for b, faces in barras.items():
            z = por.nos[por.barras[b][0]][2] if b in por.barras else None
            pav = next((p for c, p in cotas if z is not None and abs(c - z) <= TOL_COTA), None)
            if pav is not None:
                por_pav.setdefault(pav, Counter())[faces] += 1
        for pav in edificio.pavimentos:
            valores = por_pav.get(pav.id)
            if not valores:
                continue
            cima, baixo = min(valores, key=lambda f: (-valores[f], f))
            uniforme, faces = (cima + baixo) / 2.0, cima - baixo
            if campo == "retracao":
                pav.retracao = abs(uniforme)
            else:
                setattr(pav, campo, (uniforme, faces))
            lidos.add(pav.id)
            if len(valores) > 1:
                avisos.append(f"{pav.nome}: «{titulo}» com valores diferentes entre as vigas no TQS; adotado o mais "
                              f"frequente no pavimento inteiro, {uniforme:g} °C (D-2741)")
    if lidos:
        avisos.append(f"temperatura e retração lidas do ESPACIAL/{arq.name} em {len(lidos)} pavimento(s) (D-2741)")
    return avisos


__all__ = ["ler_casos", "importar"]
