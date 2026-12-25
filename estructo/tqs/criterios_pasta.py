"""T.10o (07/12/2026, achado da 9ª rodada VI.10 na OBRA-3): o fck do edifício do TQS lido dos arquivos de TEXTO da pasta,
sem a API (`volta.json`, PB.3), que nas obras reais não roda (OpenModel do original dá access violation).

No TQS o fck é do edifício (Dados do edifício › Materiais, binário no EDIFICIO.BDE) e o TQS regrava em texto, a cada
gravação do edifício, os critérios da raiz. As listagens das plantas (RELGER, SELEC, GREFOR...) só mudam quando a planta
é reprocessada: numa obra em que o fck mudou depois (OBRA-3: C30 → C40 em vigas e lajes, só uma planta reprocessada), a
listagem da primeira planta guarda o fck antigo. Por isso a fonte das vigas e lajes é a RAIZ, não o RELGER.

Fontes (formatos levantados nas 3 obras da T.10, cp1252, valor nas 15 primeiras colunas e a descrição depois):
- vigas e lajes: `CRITESC.DAT` linha 1, «Resist concr à compressao kgf/cm2» (÷ 10 = MPa); conferido com o
  `GRELHANL.DAT` linha 1 «FCK (TF/M2)» (÷ 100 = MPa, 1 tf = 10 kN como no resto da ponte) e com o `CRESCRIT.DAT`
  linha 24, Eci = 5600·√fck em MPa (NBR 6118:2014 8.2.8, αE = 1): fck = (Eci/5600)²;
- fundações: `FUNDAC/DIMSAP.LST`/`PRESAP.LST` «fck do concreto (kgf/cm2) = 300.» (sapatas) ou `FUNDAC/BLOCO.LST`
  «fck= 300 kgf/cm2» (blocos); na OBRA-3 as sapatas seguiram em C30 com as vigas em C40;
- pilares: coluna fck do `PILAR/SELEC.LST` (o menor dos lances); sem ele, o de vigas e lajes, com aviso. Não há fck
  de pilares em texto na raiz (D-1215, hipótese).
Sem Qt. Só lê; nunca grava na pasta do TQS.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

ENCODING = "cp1252"
TOL_MPA = 0.05

_CRITESC = re.compile(r"^\s*([-\d.]+)\s+Resist\s+concr\s+\S+\s+compress", re.IGNORECASE)
_GRELHANL = re.compile(r"^\s*([-\d.]+)\s+FCK\s*\(TF/M2\)", re.IGNORECASE)
_CRESCRIT_EC = re.compile(r"^\s*([-\d.]+)\s*\$\s*M\S*dulo de elasticidade do concreto", re.IGNORECASE)
_SAPATA = re.compile(r"fck do concreto \(kgf/cm2\)\s*=\s*([\d.]+)", re.IGNORECASE)
_BLOCO = re.compile(r"^\s*fck\s*=\s*([\d.]+)\s*kgf/cm2", re.IGNORECASE)
# «FCK = 400 KGF/CM2» (ESTRIB.LST) e «fck = 400 kgf/cm2» (RELGER.LST)
_FCK_VIGAS = re.compile(r"fck\s*=\s*([\d.]+)\s*kgf/cm2", re.IGNORECASE)


@dataclass
class FckPasta:
    """fck (MPa) do edifício do TQS pelos arquivos de texto; None onde a pasta não tem a fonte. `origem_*` diz o
    arquivo (para o relatório e os avisos)."""
    vigas_lajes: float | None = None
    origem_vigas_lajes: str = ""
    pilares: float | None = None
    origem_pilares: str = ""
    fundacoes: float | None = None
    origem_fundacoes: str = ""
    avisos: list[str] = field(default_factory=list)


def _filho(pasta: Path | None, nome: str) -> Path | None:
    if pasta is None or not pasta.is_dir():
        return None
    alvo = nome.lower()
    return next((f for f in pasta.iterdir() if f.name.lower() == alvo), None)


def _linhas(arq: Path | None) -> list[str]:
    if arq is None or not arq.is_file():
        return []
    return arq.read_bytes().decode(ENCODING, errors="replace").splitlines()


def _num(t: str) -> float | None:
    try:
        v = float(t)
    except ValueError:
        return None
    return v if math.isfinite(v) and v > 0 else None


def _primeira(linhas: list[str], regex: re.Pattern, limite: int | None = None) -> float | None:
    for linha in linhas[:limite]:
        m = regex.search(linha)
        if m:
            return _num(m.group(1))
    return None


def _txt(v: float) -> str:
    return f"{v:g}"


def ler_fck(pasta: str | Path) -> FckPasta:
    raiz = Path(pasta)
    r = FckPasta()
    # vigas e lajes: CRITESC (kgf/cm²), conferido com GRELHANL (tf/m²) e CRESCRIT (Eci = 5600 √fck, MPa)
    critesc = _primeira(_linhas(_filho(raiz, "CRITESC.DAT")), _CRITESC, limite=3)
    grelha = _primeira(_linhas(_filho(raiz, "GRELHANL.DAT")), _GRELHANL, limite=3)
    eci = _primeira(_linhas(_filho(raiz, "CRESCRIT.DAT")), _CRESCRIT_EC)
    candidatos = []
    if critesc:
        candidatos.append((critesc / 10.0, "CRITESC.DAT"))
    if grelha:
        candidatos.append((grelha / 100.0, "GRELHANL.DAT"))
    if eci:
        candidatos.append((round((eci / 5600.0) ** 2, 1), "CRESCRIT.DAT (Eci = 5600√fck)"))
    if candidatos:
        r.vigas_lajes, r.origem_vigas_lajes = candidatos[0]
        divergem = [f"{o} C{_txt(v)}" for v, o in candidatos[1:] if abs(v - r.vigas_lajes) > TOL_MPA]
        if divergem:
            r.avisos.append(f"fck de vigas e lajes C{_txt(r.vigas_lajes)} pelo {r.origem_vigas_lajes}, mas "
                            f"{', '.join(divergem)}; vale o do {r.origem_vigas_lajes}")
    # fundações: sapatas (DIMSAP/PRESAP) ou blocos (BLOCO.LST)
    fundac = _filho(raiz, "FUNDAC")
    for nome, regex in (("DIMSAP.LST", _SAPATA), ("PRESAP.LST", _SAPATA), ("BLOCO.LST", _BLOCO)):
        v = _primeira(_linhas(_filho(fundac, nome)), regex)
        if v:
            r.fundacoes, r.origem_fundacoes = v / 10.0, f"FUNDAC/{nome}"
            break
    # pilares: SELEC.LST (menor fck dos lances)
    sel = _filho(_filho(raiz, "PILAR"), "SELEC.LST")
    if sel is not None:
        from estructo.tqs import resultados_pilares as rp
        fcks = sorted({la.fck_mpa for ls in rp.ler_selec(rp.ler_texto(sel)).values() for la in ls if la.fck_mpa})
        if fcks:
            r.pilares, r.origem_pilares = fcks[0], "PILAR/SELEC.LST"
            if len(fcks) > 1:
                r.avisos.append(f"pilares com fck {', '.join(f'C{_txt(v)}' for v in fcks)} no SELEC.LST; o "
                                f"Estructo usa C{_txt(fcks[0])} em todos (D-1215)")
    if r.pilares is None and r.vigas_lajes is not None:
        r.avisos.append(f"fck dos pilares não está em texto na pasta (sem PILAR/SELEC.LST): fica o de vigas e lajes "
                        f"C{_txt(r.vigas_lajes)} (D-1215, hipótese)")
    return r


def fck_vigas_das_plantas(pasta: str | Path) -> dict[str, tuple[float, str]]:
    """T.10o2 (10ª rodada VI.10, 09/12/2026): {planta: (fck MPa, arquivo)} com que o TQS dimensionou as vigas de cada
    planta, pelo `VIGAS/ESTRIB.LST` (sai completo a cada processamento das vigas) ou, sem ele, pelo `VIGAS/RELGER.LST`.
    Na OBRA-3 o edifício está em C40 (CRITESC), mas só o 02-SUPERIOR foi dimensionado em C40; as outras plantas, em C30.
    Planta sem as duas listagens fica de fora."""
    raiz = Path(pasta)
    saida: dict[str, tuple[float, str]] = {}
    if not raiz.is_dir():
        return saida
    for sub in sorted((d for d in raiz.iterdir() if d.is_dir()), key=lambda d: d.name.lower()):
        vigas = _filho(sub, "VIGAS")
        for nome in ("ESTRIB.LST", "RELGER.LST"):
            v = _primeira(_linhas(_filho(vigas, nome)), _FCK_VIGAS)
            if v:
                saida[sub.name] = (v / 10.0, f"{sub.name}/VIGAS/{nome}")
                break
    return saida


def listagens_desatualizadas(pasta: str | Path, fck_vigas_lajes: float) -> list[str]:
    """Plantas cujo RELGER.LST das vigas foi gerado com outro fck: o fck do edifício mudou depois do último
    processamento delas no TQS, e a comparação de aço com essas plantas não é com o mesmo concreto."""
    from estructo.tqs import comparar_vigas as cv
    saida = []
    for planta in cv.plantas_com_resultados(pasta):
        _e, relger, _a = cv.ler_planta(pasta, planta)
        if relger is not None and relger.fck_kgf_cm2 and abs(relger.fck_kgf_cm2 / 10.0 - fck_vigas_lajes) > TOL_MPA:
            saida.append(f"{planta}: RELGER do TQS com C{_txt(relger.fck_kgf_cm2 / 10.0)} e o edifício em "
                         f"C{_txt(fck_vigas_lajes)}: a planta não foi reprocessada no TQS depois da mudança do fck")
    return saida


__all__ = ["FckPasta", "fck_vigas_das_plantas", "ler_fck", "listagens_desatualizadas"]


# C3 (VI.10, 10/12/2026, D-1660): critérios do modelo que mudam a ligação viga–pilar, lidos dos critérios em texto da
# raiz do edifício do TQS (cp1252, valor nas 15 primeiras colunas e a descrição depois, como os do fck). A OBRA-2 tem
# «Multipl largura equiv ligacao viga-pilar» = 3 no ESPACIAL/CRITPOR.DAT (o padrão do TQS e do Estructo é 1,5) e o
# .POR dela confirma: as barras de ligação de 0,10 m têm a inércia de Leqv = mín(3·bw; Lapo) nas 255 ligações.
# (arquivo, descrição inteira sem acento e em minúsculas, chave do critério do Estructo)
CRITERIOS_MODELO = (
    ("ESPACIAL/CRITPOR.DAT", "(0) nao (1) flexibilizar ligacao viga-pilar", "portico_flexibilizar_ligacoes"),
    ("ESPACIAL/CRITPOR.DAT", "redutor de mola ligacao viga-pilar", "portico_redmol"),
    ("ESPACIAL/CRITPOR.DAT", "multipl largura equiv ligacao viga-pilar", "portico_lepmol"),
    # D-2996: a área do pilar de compatibilização no pórtico (0,1 de fábrica)
    ("ESPACIAL/CRITPOR.DAT", "multipl de area p/pilares de compatibilizacao", "portico_area_pilar_compatibilizacao"),
    ("CRITGRE.DAT", "fator de reducao de mola", "grelha_redmol"),
    ("CRITGRE.DAT", "multiplicador da largura equival de pilares", "grelha_lepmol"),
    # AT.2c (D-2295): ENGVIG, engastamento parcial das vigas na grelha (1 de fábrica; 0,9 no modelo da ponte)
    ("CRITGRE.DAT", "engastamento parcial de vigas", "grelha_engaste_parcial_vigas"),
)


@dataclass
class CriteriosModeloPasta:
    """Valores dos critérios do modelo (`CRITERIOS_MODELO`) achados na pasta: {chave: (valor, arquivo)}."""
    valores: dict[str, tuple[float | str, str]] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)


def _valor_e_descricao(linha: str) -> tuple[float | None, str]:
    """(valor, descrição normalizada) de uma linha «     3.00000         Multipl largura ...»."""
    import unicodedata
    partes = linha.strip().split(None, 1)
    if len(partes) < 2:
        return None, ""
    try:
        v = float(partes[0])
    except ValueError:
        return None, ""
    desc = "".join(c for c in unicodedata.normalize("NFD", partes[1]) if unicodedata.category(c) != "Mn").lower()
    return (v if math.isfinite(v) else None), " ".join(desc.split())


def ler_criterios_modelo(pasta: str | Path) -> CriteriosModeloPasta:
    """Os critérios de `CRITERIOS_MODELO` da pasta do edifício do TQS (só leitura). A linha é achada pela descrição
    inteira, não pela posição (a ordem muda entre versões do TQS); descrição repetida ou valor fora do intervalo do catálogo
    do Estructo fica de fora, com aviso."""
    from estructo.criterios import POR_CHAVE
    raiz = Path(pasta)
    r = CriteriosModeloPasta()
    cache: dict[str, list[tuple[float | None, str]]] = {}
    for arquivo, trecho, chave in CRITERIOS_MODELO:
        if arquivo not in cache:
            pasta_arq, _, nome = arquivo.rpartition("/")
            alvo = _filho(raiz, pasta_arq) if pasta_arq else raiz
            cache[arquivo] = [_valor_e_descricao(x) for x in _linhas(_filho(alvo, nome))]
        achados = [v for v, d in cache[arquivo] if d == trecho and v is not None]
        if not achados:
            continue
        if len(achados) > 1:
            r.avisos.append(f"{arquivo}: «{trecho}» aparece {len(achados)} vezes; fica o padrão do Estructo")
            continue
        v = achados[0]
        if not POR_CHAVE[chave].valido(v):
            r.avisos.append(f"{arquivo}: «{trecho}» = {_txt(v)} fora do intervalo do Estructo; fica o padrão")
            continue
        r.valores[chave] = (v, arquivo)
    _ler_lajeplan(raiz, r)
    _ler_nervura(raiz, r)
    _ler_grefor(raiz, r)
    _ler_gama_concreto(raiz, r)
    _ler_ins_vigas(raiz, r)
    _ler_modulo_do_portico(raiz, r)
    _ler_extensao_da_transicao(raiz, r)
    _ler_linha_na_viga_de_borda(raiz, r)
    return r


# D-2994 (VI.11h2, 25/12/2026): trecho da viga de transição que leva o MULETR. O CRITPOR do V26 traz «(0) Toda a viga (1)
# Somente tramos» (1 de fábrica); no CRITPOR copiado de versão antiga a linha falta: o V26 usa «somente tramos» (OBRA-8,
# V26.8.42) e o V22 enrijece a viga inteira (sete obras em V22.12/V22.13). Hipótese: antes do V26, viga inteira (V23 a V25
# não medidos)
_DESCRICAO_TRAMOS = "(0) toda a viga (1) somente tramos"
_RE_VERSAO_TQS = re.compile(r"\bV(\d{2})\.\d+")
VERSAO_SO_TRAMOS = 26
VERSAO_SEM_LINHA_NA_BORDA = 22     # D-2937


def _ler_extensao_da_transicao(raiz: Path, r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    so_o_vao, inteira = POR_CHAVE["portico_transicao_extensao"].opcoes
    espacial = _filho(raiz, "ESPACIAL")
    lidos = [v for v, d in map(_valor_e_descricao, _linhas(_filho(espacial, "CRITPOR.DAT"))) if d == _DESCRICAO_TRAMOS]
    if len(lidos) == 1 and lidos[0] in (0.0, 1.0):
        r.valores["portico_transicao_extensao"] = (so_o_vao if lidos[0] else inteira, "ESPACIAL/CRITPOR.DAT")
        return
    if lidos:
        r.avisos.append("CRITPOR.DAT: trecho da viga de transição repetido ou com valor desconhecido; vale o da versão do TQS")
    versao = _versao_do_tqs(raiz)
    if versao is not None:
        r.valores["portico_transicao_extensao"] = (so_o_vao if versao >= VERSAO_SO_TRAMOS else inteira, "ESPACIAL/PORFOR.LST")


def _versao_do_tqs(raiz: Path) -> int | None:
    """A versão (22, 26, …) do cabeçalho da ESPACIAL/PORFOR.LST."""
    for linha in _linhas(_filho(_filho(raiz, "ESPACIAL"), "PORFOR.LST"))[:12]:
        m = _RE_VERSAO_TQS.search(linha)
        if m:
            return int(m.group(1))
    return None


def _ler_linha_na_viga_de_borda(raiz: Path, r: CriteriosModeloPasta) -> None:
    """D-2937: na OBRA-7 (V22.13.2) a linha da nervurada que cai dentro da viga de borda não existe; na OBRA-8 (V26.8.42) existe,
    com o mesmo CRITGRE.DAT. V23 a V25 não medidos: ficam com o padrão do Estructo, que é o do V26."""
    versao = _versao_do_tqs(raiz)
    if versao is not None and versao <= VERSAO_SEM_LINHA_NA_BORDA:
        r.valores["grelha_nervurada_linha_na_viga_de_borda"] = (0.0, "ESPACIAL/PORFOR.LST")


# D-2597 (23/12/2026): «Módulo de elasticidade considerado» do ESPACIAL/PORFOR.LST: «Secante+10%» (V26) ou «Tangente» (OBRA-9,
# V22). Com o tangente, a ligação P1 do superelemento sai igual à do pórtico
_RE_MODULO_PORTICO = re.compile(r"dulo de elasticidade considerado\.*\s+(\S+)")


def _ler_modulo_do_portico(raiz: Path, r: CriteriosModeloPasta) -> None:
    for linha in _linhas(_filho(_filho(raiz, "ESPACIAL"), "PORFOR.LST")):
        m = _RE_MODULO_PORTICO.search(linha)
        if m:
            if m.group(1).lower().startswith("tangente"):
                r.valores["portico_vi_p1_modulo_tangente"] = (0.0, "ESPACIAL/PORFOR.LST")
            return


# VI.11z35 (D-2321, 19/12/2026): o espaçamento mínimo dos estribos do CAD/Vigas (eepmin, VIGAS.XML ID 139, «Espaçamento
# mínimo de estribos») fica no PRJ-0001.INS da raiz, linha 14, 2.º campo, logo depois do máximo (eepmax, ID 140): «30
# 10.0 10 0 15 15.1 ...». Conferido no notebook em 23 pastas: 10,0 com a tabela de espaçamentos padronizados de 9 valores
# (10 a 30, linha 17) e 8 com a de 10 valores; na obra-padrão o ESTRIB.LST recusa ø6,3 c/7,8 e aceita ø8 c/10,8, e na
# sonda EST-OP-TRE100C (mesmo INS) recusa ø6,3 c/9,9 e aceita ø6,3 c/10,7 e ø8 c/10,1. A linha 16 é a contagem da tabela
# (inteiro): sem ela a posição não é a esperada e fica o padrão.
_INS_LINHA_ESPACAMENTOS = 13


def _ler_ins_vigas(raiz: Path, r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    chave = "vigas_d_estribo_s_minimo"
    linhas = _linhas(_filho(raiz, "PRJ-0001.INS"))
    if len(linhas) <= _INS_LINHA_ESPACAMENTOS + 2 or not linhas[0].strip().lower().startswith("identifica"):
        return
    campos = linhas[_INS_LINHA_ESPACAMENTOS].split()
    contagem = linhas[_INS_LINHA_ESPACAMENTOS + 2].split()
    try:
        s_max, s_min = float(campos[0]), float(campos[1])
        int(contagem[0])
    except (IndexError, ValueError):
        r.avisos.append("PRJ-0001.INS: a linha dos espaçamentos dos estribos não está na posição esperada; fica o padrão")
        return
    if len(contagem) != 1 or not 0 < s_min <= s_max:
        r.avisos.append("PRJ-0001.INS: a linha dos espaçamentos dos estribos não está na posição esperada; fica o padrão")
        return
    v = s_min / 100.0
    if not POR_CHAVE[chave].valido(v):
        r.avisos.append(f"PRJ-0001.INS: espaçamento mínimo dos estribos = {_txt(s_min)} cm fora do intervalo; fica o "
                        "padrão")
        return
    r.valores[chave] = (v, "PRJ-0001.INS")
    # VI.11z38 (D-2364): o mesmo mínimo no detalhamento (`vigas_estribo_s_minimo`, D-1731): a bitola do estribo sobe
    # abaixo dele, como o CAD/Vigas do TQS da obra importada
    if POR_CHAVE["vigas_estribo_s_minimo"].valido(v):
        r.valores["vigas_estribo_s_minimo"] = (v, "PRJ-0001.INS")


# VI.11z6 (D-2328, 15/12/2026): o peso específico do concreto armado que o TQS usou no peso próprio está no CRESCRIT.DAT
# da raiz («2.500 $ Peso específico do concreto armado (2,5 tf/m³)»; obra-padrão: a barra de viga 15 × 50 do FOR0004M.GRE
# leva 0,188 tf/m = 0,15·0,50·2,5). Na obra importada o Estructo usa esse valor em kN/m³ (1 tf = 9,80665 kN, D-17, como as
# cargas importadas). Aplicado desde a D-2330 (VI.11z7): antes o ΣFZ do PP caía para −1,2 % porque o pórtico pesava as
# vigas e os pilares pelo volume sem os encontros (−6 % nas vigas), compensado pelos 25 kN/m³
_RE_GAMA = re.compile(r"^\s*([-+]?\d+(?:\.\d*)?)\s*\$\s*peso espec\S*fico do concreto armado", re.IGNORECASE)


def _ler_gama_concreto(raiz: Path, r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    from estructo.unidades import KN_POR_TF
    chave = "peso_especifico_concreto_armado"
    if chave in r.valores:
        return
    achados = [float(m.group(1)) for m in (_RE_GAMA.match(x) for x in _linhas(_filho(raiz, "CRESCRIT.DAT"))) if m]
    if not achados:
        return
    if len(achados) > 1:
        r.avisos.append(f"CRESCRIT.DAT: o peso específico do concreto armado aparece {len(achados)} vezes; fica o padrão")
        return
    v = achados[0] * KN_POR_TF
    if not POR_CHAVE[chave].valido(v):
        r.avisos.append(f"CRESCRIT.DAT: peso específico do concreto armado = {_txt(v)} kN/m³ fora do intervalo; fica o "
                        "padrão")
        return
    r.valores[chave] = (v, "CRESCRIT.DAT")


# D-2055 (VI.10f4, 12/12/2026): o redutor de mola e o multiplicador da largura equivalente que a grelha do TQS USOU estão
# no GREFOR.LST de cada planta («... 1.00 ( REDMOL)», «... 3.00 ( LEPMOL)»). No Modelo IV eles repetem o CRITGRE.DAT; no
# Modelo VI (laje no pórtico) o TQS troca pelos da ligação viga–pilar do pórtico (CRITPOR, REDMOL 1, LEPMOL 3 na OBRA-7,
# contra 4 e 1 do CRITGRE): conferido em 9 pacotes (3 em Modelo VI, 6 em Modelo IV). A listagem é a verdade; o
# CRITGRE.DAT fica só quando não há GREFOR.LST. Plantas com valores diferentes: fica o mais frequente, com aviso.
GREFOR = (("REDMOL", "grelha_redmol"), ("LEPMOL", "grelha_lepmol"))
_RE_GREFOR = re.compile(r"([-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)\s+\(\s*([A-Z]+)\s*\)\s*$")


def _ler_grefor(raiz: Path, r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    if not raiz.is_dir():
        return
    achados: dict[str, dict[float, list[str]]] = {}
    for sub in sorted(p for p in raiz.iterdir() if p.is_dir()):
        arq = _filho(sub, "GREFOR.LST")
        for linha in _linhas(arq):
            m = _RE_GREFOR.search(linha.rstrip())
            if m and m.group(2) in dict(GREFOR):
                achados.setdefault(m.group(2), {}).setdefault(float(m.group(1)), []).append(sub.name)
    for tag, chave in GREFOR:
        por_valor = achados.get(tag)
        if not por_valor:
            continue
        v, plantas = max(por_valor.items(), key=lambda kv: (len(kv[1]), -kv[0]))
        if len(por_valor) > 1:
            outros = ", ".join(f"{_txt(x)} ({len(p)})" for x, p in sorted(por_valor.items()) if x != v)
            r.avisos.append(f"GREFOR.LST: {tag} = {_txt(v)} em {len(plantas)} plantas e {outros}; fica o mais frequente")
        if not POR_CHAVE[chave].valido(v):
            r.avisos.append(f"GREFOR.LST: {tag} = {_txt(v)} fora do intervalo do Estructo; fica o anterior")
            continue
        r.valores[chave] = (v, f"{plantas[0]}/GREFOR.LST")


# D-1974 (11/12/2026): critérios da malha das lajes do edifício do TQS no LAJEPLAN.DAT da raiz (mesmo formato: valor nas
# primeiras colunas e a descrição depois). A OBRA-9 tem malha de 40 cm (linhas 30/31; as linhas 18/19 com a mesma
# descrição ficam em 0 nas obras e no padrão do TQS: vale a última ocorrência positiva), distância mínima ao contorno de
# 10 cm (linha 15) e «(0) nao plastifica (1) plastifica extremos das barras» = 0 (linha 8): no superelemento do TQS V22
# (Superior e Térreo da OBRA-9) a barra de laje que chega à face do pilar pelo G11 não tem a ponta de 0,01 m com I/40,
# que o EST-CT-D4-P2 (linha 8 = 1, TQS V26) tem (D-1083). Em cm no arquivo; aqui em m.
# (descrição sem acento e em minúsculas, chave do critério, fator do arquivo para o Estructo)
LAJEPLAN = (
    ("espacamento vertical de malha", "grelha_espacamento_macica", 0.01),
    ("distancia minima de barra a contorno (cm)", "grelha_distancia_contorno", 0.01),
    ("(0) nao plastifica (1) plastifica extremos das barras", "grelha_ponta_plastificada_pilar_g11", 1.0),
    # D-2460: capitel da laje maciça (divisor de flexão e divisões adicionais da malha dentro dele)
    ("divisor de inercia a flexao dos capiteis", "grelha_capitel_macica_divisor_flexao", 1.0),
    ("divisoes adicionais p/discret capiteis", "grelha_capitel_macica_divisoes", 1.0),
)
_HORIZONTAL = "espacamento horizontal de malha"


def _ler_lajeplan(raiz: Path, r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    linhas = [_valor_e_descricao(x) for x in _linhas(_filho(raiz, "LAJEPLAN.DAT"))]
    if not linhas:
        return
    def ultimo(desc):
        achados = [v for v, d in linhas if d == desc and v is not None and v > 0.0]
        return achados[-1] if achados else None
    for trecho, chave, fator in LAJEPLAN:
        if trecho.startswith("(0)"):
            achados = [v for v, d in linhas if d == trecho and v is not None]
            v = achados[-1] if len(achados) == 1 else None
        else:
            v = ultimo(trecho)
        if v is None:
            continue
        if chave == "grelha_espacamento_macica":
            h = ultimo(_HORIZONTAL)
            if h is not None and abs(h - v) > 1e-9:
                r.avisos.append(f"LAJEPLAN.DAT: malha {_txt(v)} × {_txt(h)} cm; o Estructo usa uma só, a menor")
                v = min(v, h)
        v = round(v * fator, 6)
        if not POR_CHAVE[chave].valido(v):
            r.avisos.append(f"LAJEPLAN.DAT: «{trecho}» = {_txt(v)} fora do intervalo do Estructo; fica o padrão")
            continue
        r.valores[chave] = (v, "LAJEPLAN.DAT")


# D-2300 (14/12/2026): a planta com nervurada ou treliçada tem a grelha gerada pelos critérios do NERVURA.DAT da raiz
# (mesmo formato do LAJEPLAN.DAT). Linha 15, «(0) Nao plastifica (1) plastifica extremos das barras»: 0 de fábrica (as
# maciças dessa planta chegam ao eixo da viga sem a ponta de 1 cm, FOR0004M.GRE do Piso 2 da obra-padrão).
_NERVURA_PLASTIFICA = "(0) nao plastifica (1) plastifica extremos das barras"


def _ler_nervura(raiz: Path, r: CriteriosModeloPasta) -> None:
    linhas = [_valor_e_descricao(x) for x in _linhas(_filho(raiz, "NERVURA.DAT"))]
    _ler_divisor_trelicada(linhas, r)
    achados = [v for v, d in linhas if d == _NERVURA_PLASTIFICA and v is not None]
    if len(achados) != 1:
        return
    if achados[0] not in (0.0, 1.0):
        r.avisos.append(f"NERVURA.DAT: «{_NERVURA_PLASTIFICA}» = {_txt(achados[0])} fora de 0/1; fica o padrão")
        return
    r.valores["grelha_nervurada_plastifica_extremos"] = (achados[0], "NERVURA.DAT")


# VI.11z33 (D-2361, 19/12/2026): as duas últimas linhas do NERVURA.DAT do TQS dão o divisor da inércia à flexão da ponta
# plastificada da treliçada («(0) Padrão (1) Divisor especial plast laje treliçada» e «Divisor especial plast laje
# treliçada»; 1 e 200 de fábrica, o «Divisor de inércia à flexão da plast. p/lajes treliçadas» do GREFOR.LST e o I/200
# do .GRE, D-2360), o mesmo nas pontas das vigotas e da faixa de borda (seções 15 e 13 do FOR0004M.GRE da obra-padrão:
# I/200 das 14 e 12). Com a chave em 0 o TQS usa o divisor «padrão», que não foi medido: fica o do Estructo, com aviso.
_NERVURA_TRELICADA_CHAVE = "(0) padrao (1) divisor especial plast laje trelicada"
_NERVURA_TRELICADA_DIVISOR = "divisor especial plast laje trelicada"
_DIVISORES_TRELICADA = ("grelha_divisor_plastificacao_trelicada", "grelha_divisor_plastificacao_borda_trelicada")


def _ler_divisor_trelicada(linhas: list[tuple[float | None, str]], r: CriteriosModeloPasta) -> None:
    from estructo.criterios import POR_CHAVE
    chave = [v for v, d in linhas if d == _NERVURA_TRELICADA_CHAVE and v is not None]
    divisor = [v for v, d in linhas if d == _NERVURA_TRELICADA_DIVISOR and v is not None]
    if len(chave) != 1 or len(divisor) != 1:
        return
    if chave[0] != 1.0:
        r.avisos.append(f"NERVURA.DAT: «{_NERVURA_TRELICADA_CHAVE}» = {_txt(chave[0])}; o divisor padrão do TQS para a "
                        "ponta da treliçada não foi medido, fica o do Estructo (D-2361)")
        return
    if not all(POR_CHAVE[nome].valido(divisor[0]) for nome in _DIVISORES_TRELICADA):
        r.avisos.append(f"NERVURA.DAT: «{_NERVURA_TRELICADA_DIVISOR}» = {_txt(divisor[0])} fora do intervalo do "
                        "Estructo; fica o padrão")
        return
    for nome in _DIVISORES_TRELICADA:
        r.valores[nome] = (divisor[0], "NERVURA.DAT")
