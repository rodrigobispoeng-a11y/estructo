"""D-1710 (OBRA-7): o vento do edifício lido dos critérios de carregamento do pórtico do TQS (ESPACIAL/CARRPOR.DAT, texto).

Sem a API do TQS (`tools/tqs_ponte/ler_do_tqs.py`, que traz o vento pelo `volta`), a importação de uma pasta do TQS
deixava o edifício sem vento (V0 = 0): o pórtico ficava só com o desaprumo, a regra de 30 % (D-376) não via o vento e o
γz das combinações de desaprumo parava os pilares (OBRA-7: 1,29 a 1,37 contra 1,12 a 1,16 do vento no PORALF).

O CARRPOR.DAT é um arquivo de texto com um valor por linha e o rótulo depois de «//». O caso de vento é o bloco com
«(0)Car (1)Ven ...» = 1; depois de «Versão do caso vento» vêm V0 (m/s), S1, Rugosidade (categoria 1 a 5 da NBR 6123),
S3 e Classe (0, 1 e 2 = A, B e C, conferido na OBRA-7: Classe 2 no CARRPOR e «CL=C» no PORFOR.LST da mesma rodada), e,
por caso, Coeficiente de arrasto, Ângulo (graus), (1)Definir cota, Cota de vento e, nas versões de 2020 em diante, o
valor da excentricidade; no fim, «(1) Aplicar excentricidade».

Hipóteses (D-1710): a excentricidade vale em porcentagem da dimensão perpendicular ao vento, como a do Estructo, e só
quando «Aplicar excentricidade» = 1 (com 0 o Estructo fica sem excentricidade, como o TQS); a cota de vento só com
«Definir cota» = 1. Sem a API, o vento do CARRPOR vale; com a API (`volta`), o da API substitui este.

D-3780 (EST-OP-OBLIQUA, 26/12/2026): a excentricidade lançada por caso (a que a ponte manda, e a tela do TQS por piso)
não vai no campo do caso, que fica 0 com «Aplicar excentricidade» = 0. Vai num bloco próprio do fim do arquivo, «Número
de excentricidades», com o caso de vento associado, os pisos, a porcentagem e os valores impostos.
"""
from __future__ import annotations

from pathlib import Path

CATEGORIAS = ("I", "II", "III", "IV", "V")
CLASSES = ("A", "B", "C")


def _pares(texto: str) -> list[tuple[str, str]]:
    """(valor, rótulo) de cada linha; o rótulo vem depois de «//» (vazio se não há)."""
    out = []
    for linha in texto.splitlines():
        valor, _sep, rotulo = linha.partition("//")
        out.append((valor.strip(), rotulo.strip().lower()))
    return out


def _num(v: str) -> float:
    return float(v.replace(",", "."))


CAMPOS_EXCENTRICIDADE = 11          # D-3780: os dez do arquivo e o pilar (−1) da API


def _excentricidades_por_caso(pares: list[tuple[str, str]]) -> dict[int, list[list[float]]]:
    """D-3780: {nº do caso de vento (1, 2, ...): [[piso inicial, piso final, −1, %, largura, força, S2B, S2Fr, S2P, força
    lateral, torsor]]} do bloco «Número de excentricidades», na ordem da API do TQS (que tem ainda o pilar, −1 = todos)."""
    i = next((k for k, (_v, r) in enumerate(pares) if r.startswith("número de excentricidades")
              or r.startswith("numero de excentricidades")), None)
    if i is None:
        return {}
    saida: dict[int, list[list[float]]] = {}
    atual: list[float] = []
    for v, r in pares[i + 1:]:
        if r.startswith("caso de vento associado"):
            if len(saida) and sum(map(len, saida.values())) >= int(_num(pares[i][0])):
                break
            atual = []
            saida.setdefault(int(_num(v)), []).append(atual)
        elif not saida or r.startswith("número de") or r.startswith("numero de"):
            break
        else:
            try:
                atual.append(_num(v))
            except ValueError:                             # texto depois do bloco: a lista acabou
                break
            if len(atual) == 2:
                atual.append(-1.0)
            if len(atual) == CAMPOS_EXCENTRICIDADE and sum(map(len, saida.values())) >= int(_num(pares[i][0])):
                break
    return {caso: [e for e in lista if len(e) >= 4] for caso, lista in saida.items()}


def ler_vento(conteudo: bytes | str) -> dict | None:
    """O vento do CARRPOR.DAT no formato do `volta` ({v0, s1, s3, categoria, classe, casos: [{angulo (graus), ca,
    cota_inicial, excentricidades}]}), ou None sem caso de vento com V0."""
    texto = conteudo.decode("latin-1") if isinstance(conteudo, bytes) else conteudo
    pares = _pares(texto)
    i = next((k for k, (_v, r) in enumerate(pares) if r.startswith("versão do caso vento")
              or r.startswith("versao do caso vento")), None)
    if i is None:
        return None
    n = None
    for v, r in reversed(pares[:i]):                       # «Número de casos» do bloco de vento
        if r.startswith("número de casos") or r.startswith("numero de casos"):
            n = int(_num(v))
            break
    seq = pares[i + 1:]
    try:
        v0, s1, rug, s3, classe = (_num(seq[k][0]) for k in range(5))
    except (IndexError, ValueError):
        return None
    if not v0 > 0.0:
        return None
    casos, aplicar, k = [], False, 5
    while k < len(seq) and (n is None or len(casos) < n):
        v, r = seq[k]
        if r.startswith("coeficiente de arrasto"):
            caso = {"ca": _num(v), "angulo": None, "cota_inicial": None, "excentricidade": 0.0}
            definir = False
            k += 1
            while k < len(seq) and not seq[k][1].startswith("coeficiente de arrasto"):
                v2, r2 = seq[k]
                if r2.startswith("ângulo") or r2.startswith("angulo"):
                    caso["angulo"] = _num(v2)
                elif "definir cota" in r2:
                    definir = _num(v2) == 1
                elif r2.startswith("cota de vento"):
                    caso["cota_inicial"] = _num(v2) if definir else None
                elif "valor da excentricidade" in r2:
                    caso["excentricidade"] = _num(v2)
                else:
                    break
                k += 1
            casos.append(caso)
            continue
        k += 1
    if k < len(seq) and "aplicar excentricidade" in seq[k][1]:
        aplicar = _num(seq[k][0]) == 1
    por_caso = _excentricidades_por_caso(pares)
    for i, c in enumerate(casos, start=1):
        c["impostas"] = por_caso.get(i, [])
    sem_caso = sorted(k for k in por_caso if not 1 <= k <= len(casos))
    casos = [c for c in casos if c["angulo"] is not None]
    if not casos:
        return None
    for c in casos:
        e = abs(c.pop("excentricidade"))
        # D-1710 (hipótese): com «Aplicar excentricidade», +e e −e (o Estructo considera os dois sinais, D-367)
        c["excentricidades"] = c.pop("impostas") or \
            ([[-1, -1, -1, e], [-1, -1, -1, -e]] if aplicar and e > 0.0 else [])
    return {"v0": v0, "s1": s1, "s3": s3,
            "categoria": CATEGORIAS[int(rug) - 1] if 1 <= int(rug) <= 5 else None,
            "classe": CLASSES[int(classe)] if 0 <= int(classe) <= 2 else None,
            "casos": casos, "excentricidades_sem_caso": sem_caso}


def vento_do_carrpor(pasta, edificio) -> list[str]:
    """Aplica o vento do ESPACIAL/CARRPOR.DAT ao edifício (como o `volta` faz com o da API) e devolve os avisos."""
    arq = Path(pasta) / "ESPACIAL" / "CARRPOR.DAT"
    if not arq.is_file():
        return []
    dados = ler_vento(arq.read_bytes())
    if dados is None:
        return ["vento: o CARRPOR.DAT do TQS não tem caso de vento com V0; o vento do Estructo fica como estava"]
    from estructo.tqs.volta import _vento
    avisos: list[str] = []
    _vento(edificio, dados, avisos)
    if dados["excentricidades_sem_caso"]:
        avisos.append("vento: excentricidade do TQS associada a um caso de vento que não existe (nº "
                      f"{', '.join(map(str, dados['excentricidades_sem_caso']))}); não foi importada, confira")
    v = edificio.vento
    v.origem_v0 = "lido do ESPACIAL/CARRPOR.DAT do TQS"
    angulos = ", ".join(f"{c['angulo']:g}° (Ca {c['ca']:g})" for c in dados["casos"])
    return [f"vento lido do ESPACIAL/CARRPOR.DAT do TQS (D-1710): V0 {v.v0:g} m/s, S1 {v.s1:g}, categoria "
            f"{v.categoria}, classe {v.classe}, S3 {v.s3:g}, casos {angulos}, excentricidade {v.excentricidade:g} %",
            *avisos]


def ler_coeficientes(conteudo: bytes | str) -> dict[str, dict]:
    """VI.11c (D-2235): {nome do caso: {tipo, gama_f, favoravel, gama_f_fav, psi0, psi1, psi2}} dos blocos de carga
    vertical do CARRPOR.DAT («(0)Car» = 0). `tipo`: −1 especial (TODAS), 0 permanente, 1 acidental; `favoravel`: o
    «(1) considerar GamaF favorável» do caso."""
    texto = conteudo.decode("latin-1") if isinstance(conteudo, bytes) else conteudo
    pares = _pares(texto)
    saida: dict[str, dict] = {}
    for i, (v, r) in enumerate(pares):
        if not r.startswith("(0)car") or v not in ("0", "2", "4"):     # 2 temperatura, 4 retração (TR.3)
            continue
        j = i + 1
        if j < len(pares) and pares[j][1].startswith("vers"):
            j += 1
        nome = pares[j][0] if j < len(pares) and not pares[j][1] else ""
        bloco: dict = {}
        for v2, r2 in pares[j + 1:j + 20]:
            try:
                if r2.startswith("(-1)esp"):
                    bloco["tipo"] = int(_num(v2))
                elif r2.startswith("gamaf desfav"):
                    bloco["gama_f"] = _num(v2)
                elif r2.startswith("(1) considerar gamaf"):
                    bloco["favoravel"] = _num(v2) == 1
                elif r2.startswith("gamaf favor"):
                    bloco["gama_f_fav"] = _num(v2)
                elif r2 in ("psi0", "psi1", "psi2"):
                    bloco[r2] = _num(v2)
                elif r2.startswith("(0)car"):
                    break
            except ValueError:
                continue
        if nome and "psi2" in bloco:
            saida[nome] = bloco
    return saida


def casos_proprios(conteudo: bytes | str) -> dict[int, tuple[str, str, tuple[float, float, float] | None]]:
    """D-3782: {número do caso do CAD/Formas («CARGAS CASO n» do LDF): (título, natureza, ψ0/ψ1/ψ2 ou None)} dos casos
    verticais que o usuário criou no edifício («se caso adicional» = 1, sem a cópia «VT normal»). O número vem da lista de
    casos ordenados do fim do arquivo. Com os ψ do ACID, None (os da ação variável), como no `volta`."""
    texto = conteudo.decode("latin-1") if isinstance(conteudo, bytes) else conteudo
    pares = _pares(texto)
    numeros = {pares[i - 1][0]: int(_num(v)) for i, (v, r) in enumerate(pares)
               if i and r.startswith("caso do cad/formas")}
    coeficientes = ler_coeficientes(texto)
    padrao = coeficientes.get("ACID", {})
    from estructo.modelo.casos_carga import RESERVADOS
    usados = {n.casefold() for n in RESERVADOS}
    saida: dict[int, tuple[str, str, tuple[float, float, float] | None]] = {}
    for i, (v, r) in enumerate(pares):
        if not r.startswith("(0)car") or v != "0" or i + 4 >= len(pares):
            continue
        nome, titulo, adicional, vtn = pares[i + 2][0], pares[i + 4][0], False, False
        for v2, r2 in pares[i + 5:i + 22]:
            if r2.startswith("(0)car"):
                break
            adicional |= r2.startswith("(1) se caso adicional") and v2 == "1"
            vtn |= r2.startswith("(1) se vt normal") and v2 == "1"
        c = coeficientes.get(nome)
        if not adicional or vtn or c is None or c.get("tipo") not in (0, 1) or numeros.get(nome, 0) <= 0:
            continue
        psi = None
        chaves = ("psi0", "psi1", "psi2")                   # ψ incompletos no arquivo: os da ação variável
        if c["tipo"] == 1 and all(k in c for k in chaves) and any(abs(c[k] - padrao.get(k, -1.0)) > 1e-9 for k in chaves):
            psi = (c["psi0"], c["psi1"], c["psi2"])
        titulo = titulo or nome
        if titulo.strip().casefold() in usados:             # nome reservado do Estructo ou repetido no TQS
            titulo = f"{titulo} ({nome})"
        usados.add(titulo.strip().casefold())
        saida[numeros[nome]] = (titulo, "Variável" if c["tipo"] == 1 else "Permanente", psi)
    return saida


def criterios_do_carrpor(pasta) -> dict[str, float]:
    """VI.11c (D-2235): as sobrescritas do edifício que o CARRPOR.DAT dá: ψ0/ψ1/ψ2 da ação variável (caso ACID) e, sem
    o «considerar GamaF favorável» nos permanentes (PP e PERM), γg favorável = γf (o TQS não gera a combinação com as
    permanentes favoráveis). Vazio sem o arquivo."""
    arq = Path(pasta) / "ESPACIAL" / "CARRPOR.DAT"
    if not arq.is_file():
        return {}
    try:
        casos = ler_coeficientes(arq.read_bytes())
    except OSError:
        return {}
    out: dict[str, float] = {}
    acid = casos.get("ACID")
    if acid is not None:
        out.update(psi0_variavel=acid["psi0"], psi1_variavel=acid["psi1"], psi2_variavel=acid["psi2"])
    from estructo.criterios import POR_CHAVE
    for caso, chaves in (("TEMP", {"gama_f": "gama_temperatura", "psi0": "psi0_temperatura", "psi1": "psi1_temperatura",
                                   "psi2": "psi2_temperatura"}),
                         ("RETR", {"gama_f": "gama_retracao", "gama_f_fav": "gama_retracao_favoravel"})):   # TR.3
        for lido, chave in chaves.items():
            v = casos.get(caso, {}).get(lido)
            if v is not None and abs(v - POR_CHAVE[chave].padrao) > 1e-9:
                out[chave] = v
    perm = [c for n, c in casos.items() if n in ("PP", "PERM")]
    if perm and not any(c.get("favoravel") for c in perm) and all("gama_f" in c for c in perm):
        out["gama_g_favoravel"] = max(c["gama_f"] for c in perm)
    return out
