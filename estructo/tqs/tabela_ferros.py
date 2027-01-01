"""T.6: conferência das posições importadas do TQS contra a tabela de ferros do próprio TQS. Sem Qt.

O TQS grava, ao lado de cada prancha de armação, a listagem da tabela de ferros ``<prancha>_TB.LST`` (e a da última
prancha em ``TABFER.LST``), em texto: um título por elemento (``S1``, ``V201``, ``02-TERREO - ARMADURA POSITIVA``) e
uma linha por posição com o aço, o número, a bitola (mm), a quantidade e os comprimentos unitário e total (cm).
Formato conferido nas pranchas de fundações, vigas e lajes do edifício OBRA-5 (V22).

A conferência compara, posição a posição, o detalhe do Estructo com a armadura importada (`relacao_ferros.posicoes`,
o que vai para a tabela da prancha do Estructo) com a linha do TQS: aço, bitola, quantidade e comprimento unitário
(tolerância de 1 cm, o arredondamento das duas tabelas). Posição que falta de um lado também é divergência.

O TQS chama o CA-60 de «60B» e o Estructo de «60A» (D-791): a comparação traduz o nome antes. Formato aceito: aço
dois algarismos e uma letra («50A»), bitola com ponto, comprimentos inteiros; título de elemento só com algarismos não é lido. Ver
`docs/inventario/TQS-TABELA-FERROS.md`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_LINHA = re.compile(r"^\s*(\d\d[A-Z])\s+(\d+)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$")
_LINHA_VAR = re.compile(r"^\s*(\d\d[A-Z])\s+(\d+)\s+([\d.]+)\s+(\d+)\s+-*VAR-*\s+(\d+)\s*$", re.IGNORECASE)
_POSICAO = re.compile(r"^\s*\d\d[A-Z]\s")           # linha de posição, mesmo fora do formato
# cabeçalho de página, que repete no meio de um elemento: «Tabela de Ferros», «=====», «Planta <prancha> dd/mm/aa hh:mm:ss»
_CABECALHO = re.compile(r"^(TABELA DE FERROS$|=+$|PLANTA \S+\s+\d\d/\d\d/\d\d\s+\d\d:\d\d:\d\d$)")
TOLERANCIA_CM = 1
ACO_DO_TQS = {"60B": "60A"}                         # D-791: CA-60 no TQS × no Estructo


@dataclass(frozen=True)
class PosicaoTQS:
    aco: str
    pos: int
    bitola: float           # mm
    quantidade: int
    unitario: int           # cm (no comprimento variável, o médio: total / quantidade)
    total: int              # cm
    variavel: bool = False  # T.10e4: «--VAR-» na coluna do unitário (barras de comprimentos diferentes)


@dataclass(frozen=True)
class Divergencia:
    elemento: str
    pos: int | None
    mensagem: str


def ler_tabela(texto: str | bytes) -> dict[str, list[PosicaoTQS]]:
    """{elemento: [posições]} da listagem da tabela de ferros do TQS (o resumo de aço no fim é ignorado)."""
    if isinstance(texto, bytes):
        texto = texto.decode("cp1252", errors="replace")
    saida: dict[str, list[PosicaoTQS]] = {}
    atual: str | None = None
    dentro = False
    for linha in texto.splitlines():
        s = linha.strip()
        if s.startswith("ELEM"):
            dentro = True
            continue
        if _CABECALHO.match(s.upper()):
            dentro = False                          # nova página: o elemento atual continua depois do cabeçalho
            continue
        if not dentro or not s or set(s) <= {"-"} or s.startswith(("cm", "mm")):
            continue
        if "RESUMO DE A" in s.upper():
            break                                   # o resumo de aço fecha a tabela (lido por `ler_resumo`)
        m = _LINHA.match(linha)
        mv = None if m else _LINHA_VAR.match(linha)
        if m:
            if atual is not None:
                aco, pos, bit, qtd, unit, tot = m.groups()
                saida[atual].append(PosicaoTQS(aco, int(pos), float(bit), int(qtd), int(unit), int(tot)))
        elif mv:
            if atual is not None:
                aco, pos, bit, qtd, tot = mv.groups()
                saida[atual].append(PosicaoTQS(aco, int(pos), float(bit), int(qtd), round(int(tot) / max(1, int(qtd))),
                                               int(tot), variavel=True))
        elif not re.fullmatch(r"[\d.\s]+", s) and not _POSICAO.match(linha):
            # posição fora do formato (coluna a mais) não vira título: fica fora da tabela e a
            # conferência a aponta como «não está na tabela do TQS»
            atual = s
            saida.setdefault(atual, [])
    return {k: v for k, v in saida.items() if v}


def tabelas_da_pasta(pasta: str | Path) -> dict[str, list[PosicaoTQS]]:
    """Todas as tabelas ``*_TB.LST`` do edifício do TQS (raiz, plantas, VIGAS, PILAR, FUNDAC; até 3 níveis). O mesmo
    elemento em duas pranchas fica com a primeira lida, na ordem dos nomes."""
    raiz = Path(pasta)
    arquivos = sorted(p for p in raiz.glob("**/*") if p.is_file() and p.name.upper().endswith("_TB.LST")
                      and len(p.relative_to(raiz).parts) <= 3)
    saida: dict[str, list[PosicaoTQS]] = {}
    for arq in arquivos:
        for k, v in ler_tabela(arq.read_bytes()).items():
            saida.setdefault(k, v)
    for k, v in list(saida.items()):
        for nome, posicoes in _iguais(k, v).items():
            saida.setdefault(nome, posicoes)
    for nome, (titulo, v) in _dos_pilares(saida).items():
        partes = _iguais(titulo.grupo, v) if len(titulo.nomes) > 1 else {nome: v}
        if nome in partes:
            saida.setdefault(nome, partes[nome])
    return saida


# T.7b: o título do pilar leva os lances do desenho: «P1 Lances 1 - 4», «P301 Lance 5», «P102=P110 Lances 3 - 4   (X2)»
_PILAR = re.compile(r"^(?P<nomes>[^\s=()]+(?:=[^\s=()]+)*)\s+Lances?\s+(?P<ini>\d+)(?:\s*-\s*(?P<fim>\d+))?"
                    r"\s*(?P<vezes>\(\s*X\s*\d+\s*\))?$", re.IGNORECASE)


@dataclass(frozen=True)
class TituloPilar:
    nomes: tuple[str, ...]
    inicio: int             # primeiro e último lance do desenho, como o TQS numera (o lance j termina no piso j)
    fim: int
    grupo: str              # o título sem os lances: «P102=P110 (X2)»


def titulo_do_pilar(texto: str) -> TituloPilar | None:
    """O título do desenho (e da tabela de ferros) de um pilar do TQS; None quando não é de pilar."""
    m = _PILAR.match(texto.strip())
    if not m:
        return None
    ini = int(m.group("ini"))
    nomes = tuple(nome for parte in m.group("nomes").split("=") for nome in _sequencia(parte))
    return TituloPilar(nomes, ini, int(m.group("fim") or ini), f"{'='.join(nomes)} {m.group('vezes') or ''}".strip())


def _sequencia(nome: str) -> list[str]:
    """Os pilares de um grupo em sequência: «P301-P307» (OBRA-10, «Lance 6 (X7)») são sete; outro nome é ele mesmo."""
    m = re.fullmatch(r"([^\W\d]+)(\d+)-\1(\d+)", nome)
    if not m or not int(m.group(2)) < int(m.group(3)):
        return [nome]
    largura = len(m.group(2))                    # «P01-P03» são P01, P02 e P03
    return [f"{m.group(1)}{k:0{largura}d}" for k in range(int(m.group(2)), int(m.group(3)) + 1)]


def _dos_pilares(por_titulo: dict) -> dict[str, tuple[TituloPilar, object]]:
    """T.7b: {nome do pilar: (título, valor)} dos títulos de pilar. O pilar detalhado lance a lance («P1 Lance 1»,
    «P1 Lance 2»...) tem uma tabela por desenho, cada uma com a sua numeração: fica de fora daqui, para não conferir o
    pilar inteiro com a tabela de um lance; as dele se juntam em `tabela_dos_lances` (T.7c)."""
    achados: dict[str, list] = {}
    for texto, valor in por_titulo.items():
        titulo = titulo_do_pilar(texto)
        for nome in titulo.nomes if titulo else ():
            achados.setdefault(nome, []).append((titulo, valor))
    return {nome: v[0] for nome, v in achados.items() if len(v) == 1}


def tabela_dos_lances(nomes, partes: list[dict], tabelas: dict[str, list[PosicaoTQS]]) -> list[PosicaoTQS] | None:
    """T.7c: a tabela do pilar detalhado lance a lance, com a numeração corrida do detalhe junto
    (`armadura_pilares.juntar_lances`, `partes`): a posição repetida soma as quantidades dos lances. None quando falta a
    tabela de algum desenho: conferir só uma parte apontaria como erro o que não foi listado."""
    achadas: dict[tuple[int, int], list[PosicaoTQS]] = {}
    for texto, v in tabelas.items():
        titulo = titulo_do_pilar(texto)
        nome = next((n for n in nomes if titulo and n in titulo.nomes), None)
        if nome is not None:
            v = _iguais(titulo.grupo, v).get(nome) if len(titulo.nomes) > 1 else v
            if v:
                achadas.setdefault((titulo.inicio, titulo.fim), v)
    juntas: dict[int, list[PosicaoTQS]] = {}
    for parte in partes:
        linhas = achadas.get(tuple(parte["lances"]))
        if linhas is None:
            return None
        para = {int(a): int(b) for a, b in parte["n"]}
        for p in linhas:
            if p.pos not in para:
                return None                                  # posição da tabela que o desenho não trouxe: outra edição
            juntas.setdefault(para[p.pos], []).append(p)
    return [PosicaoTQS(v[0].aco, n, v[0].bitola, sum(p.quantidade for p in v), v[0].unitario, sum(p.total for p in v),
                       any(p.variavel or p.unitario != v[0].unitario for p in v)) for n, v in sorted(juntas.items())]


_IGUAIS = re.compile(r"^(?P<nomes>[^\s=()]+(?:=[^\s=()]+)+)\s*(?:\(\s*X\s*(?P<n>\d+)\s*\))?$", re.IGNORECASE)


def _iguais(titulo: str, posicoes: list[PosicaoTQS]) -> dict[str, list[PosicaoTQS]]:
    """T.10e3: elementos iguais numa linha só da tabela do TQS («B5=B6=B10=B12 (X9)», blocos da OBRA-2): a quantidade e o
    total são dos n elementos juntos (36 ø5 = 4 × 9); cada um fica com a sua parte. Quantidade que não divide por n
    deixa o grupo de fora (a conferência aponta o elemento sem tabela)."""
    m = _IGUAIS.match(titulo.strip())
    if not m:
        return {}
    nomes = m.group("nomes").split("=")
    n = int(m.group("n")) if m.group("n") else len(nomes)
    if n < 1 or any(p.quantidade % n or p.total % n for p in posicoes):
        return {}
    cada = [PosicaoTQS(p.aco, p.pos, p.bitola, p.quantidade // n, p.unitario, p.total // n, p.variavel)
            for p in posicoes]
    return {nome: list(cada) for nome in nomes}


def representantes(pasta: str | Path) -> dict[str, str]:
    """T.10e4: {elemento: o primeiro do grupo} dos elementos iguais das tabelas ``*_TB.LST`` da pasta (só a pasta,
    FUNDAC). O TQS desenha e lista o grupo «B4=B13=B15 (X3)» pelo primeiro nome: o desenho próprio dos outros (B13:
    N1 4 ø5) não é o que sai na prancha (5 ø5 do B4), e a importação segue a prancha (D-1019)."""
    saida: dict[str, str] = {}
    for arq in sorted(p for p in Path(pasta).glob("*") if p.is_file() and p.name.upper().endswith("_TB.LST")):
        for titulo in ler_tabela(arq.read_bytes()):
            m = _IGUAIS.match(titulo.strip())
            if m:
                nomes = m.group("nomes").split("=")
                for nome in nomes[1:]:
                    saida.setdefault(nome, nomes[0])
    return saida


def _bit(v: float) -> str:
    return f"{v:g}"


def c_do_estribo_aceito(bitola_mm: float, c_estructo: int, c_tqs: int) -> bool:
    """D-1010 (Eng. Rodrigo, 29/11/2026: «aceitar a diferença de C»): sem a linha da tabela (D-4523), o estribo importado do TQS usa o C do Estructo, com
    as pontas a 135° da NBR 6118 (9.4.6.1; D-524 item 1), e não o C= do TQS. A diferença confere com ressalva quando o C
    do Estructo não passa do do TQS e a diferença cabe nas duas pontas retas mínimas (2 × 5ø, 9.4.6.1), em cm."""
    dif = c_tqs - c_estructo
    return 0 <= dif <= max(TOLERANCIA_CM, 2 * 5 * bitola_mm / 10.0) + 1e-9


def aco_da_tabela(dados: dict, n: int, bitola_mm: float) -> str | None:
    """O aço da posição na tabela de ferros do TQS («50A» ou «60A», D-791), quando ela é da mesma bitola."""
    for linha in dados.get("tabela") or ():
        if int(linha[1]) == n and abs(float(linha[2]) - bitola_mm) < 1e-6:
            return ACO_DO_TQS.get(str(linha[0]), str(linha[0]))
    return None


def c_da_tabela(dados: dict, n: int, bitola_mm: float, c_estructo: int, folga: float = 0.0) -> int:
    """D-4520 (pilares) e D-4523 (vigas): o C do estribo e do grampo importados é o da tabela de ferros do próprio TQS (`armadura_tqs["tabela"]`),
    como já é o da cinta do bloco (D-528); substitui a D-524 item 1 pela regra «igual ao TQS» (Eng. Rodrigo,
    23/12/2026). Só quando a linha é da mesma bitola e a diferença cabe nas pontas (a mesma folga da D-1010, para os
    dois lados): medida lida errada continua com o C calculado e a conferência a aponta. Sem tabela, o do Estructo.
    `folga` (cm): a do estribo circular, em que o traspasse das pontas também é outro (T.7e)."""
    folga = max(folga, TOLERANCIA_CM, 2 * 5 * bitola_mm / 10.0) + 1e-9
    for linha in dados.get("tabela") or ():
        if int(linha[1]) == n and abs(float(linha[2]) - bitola_mm) < 1e-6 and not (len(linha) > 6 and linha[6]):
            return int(linha[4]) if abs(int(linha[4]) - c_estructo) <= folga else c_estructo
    return c_estructo


def comparar(elemento: str, do_estructo: list, do_tqs: list[PosicaoTQS], estribos=()) -> list[Divergencia]:
    """Divergências entre as posições do detalhe do Estructo (`ferros.Posicao`, quantidade por elemento, sem o
    multiplicador do igualado) e as da tabela do TQS do elemento. Nas marcas de `estribos`, o C do Estructo menor pela
    ponta do estribo confere com ressalva (D-1010, `c_do_estribo_aceito`)."""
    estribos = set(estribos)
    saida = []
    est = {p.marca: p for p in do_estructo}
    tqs = {p.pos: p for p in do_tqs}
    for n in sorted(set(est) | set(tqs)):
        e, t = est.get(n), tqs.get(n)
        if e is None:
            saida.append(Divergencia(elemento, n, f"N{n} ({t.quantidade} ø{_bit(t.bitola)} C={t.unitario}) está na "
                                                  "tabela do TQS e não no detalhe"))
            continue
        if t is None:
            saida.append(Divergencia(elemento, n, f"N{n} do detalhe não está na tabela do TQS"))
            continue
        qtd = e.quantidade * e.grupos
        dif = []
        if e.aco != ACO_DO_TQS.get(t.aco, t.aco):
            dif.append(f"aço {e.aco} × {t.aco}")
        if abs(e.bitola_mm - t.bitola) > 1e-6:
            dif.append(f"ø{_bit(e.bitola_mm)} × ø{_bit(t.bitola)}")
        if qtd != t.quantidade:
            dif.append(f"{qtd} × {t.quantidade} barras")
        if t.variavel:
            # comprimento variável: o total da posição (C médio × quantidade), com ± 1 cm por barra
            if abs(e.comprimento_cm * qtd - t.total) > TOLERANCIA_CM * max(1, qtd):
                dif.append(f"total {e.comprimento_cm * qtd} × {t.total} cm (C variável no TQS)")
        elif abs(e.comprimento_cm - t.unitario) > TOLERANCIA_CM and not (
                n in estribos and c_do_estribo_aceito(e.bitola_mm, e.comprimento_cm, t.unitario)):
            dif.append(f"C={e.comprimento_cm} × C={t.unitario}")
        if dif:
            saida.append(Divergencia(elemento, n, f"N{n}: " + ", ".join(dif) + " (Estructo × TQS)"))
    return saida


# --- T.6c: resumo de aço da listagem ------------------------------------------------------------------------------
_LINHA_RESUMO = re.compile(r"^\s*(\d\d[A-Z])\s+(\d+(?:\.\d+)?)\s+(\d+)\s+(\d+)\s*$")
_LINHA_ELEMENTO = re.compile(r"^\s+(\S.*?)\s{2,}(\d+)\s+(\d+)\s*$")
# D-797 (DECIDIDA pelo Eng. Rodrigo em 05/12/2026, aceite do G11T): a resolução da listagem. Elemento: o peso em kgf inteiro, 1 kgf. Prancha, por
# bitola: o peso inteiro (0,5 kgf) mais o comprimento em metro inteiro (0,5 m × massa nominal), ao menos 1 kgf
TOLERANCIA_KGF = 1.0


def tolerancia_bitola_kgf(bitola_mm: float) -> float:
    from estructo.desenho.ferros import massa_linear
    return max(TOLERANCIA_KGF, 0.5 + 0.5 * massa_linear(bitola_mm))


@dataclass(frozen=True)
class ResumoTQS:
    """O resumo de aço do fim da listagem `<prancha>_TB.LST`: por aço e bitola (comprimento em m e peso em kgf, sem
    perdas) e por elemento (peso em kgf, sem os 10 %)."""
    bitolas: tuple[tuple[str, float, int, int], ...]
    elementos: dict


def ler_resumo(texto: str | bytes) -> ResumoTQS:
    if isinstance(texto, bytes):
        texto = texto.decode("cp1252", errors="replace")
    bitolas, elementos = [], {}
    parte = ""
    for linha in texto.splitlines():
        u = linha.strip().upper()
        if u.startswith("RESUMO DE A") and "ELEMENTO" in u:
            parte = "elementos"
            continue
        if u.startswith("RESUMO DE A"):
            parte = "bitolas"
            continue
        if parte == "bitolas" and (m := _LINHA_RESUMO.match(linha)):
            aco, bit, compr, peso = m.groups()
            bitolas.append((aco, float(bit), int(compr), int(peso)))
        elif parte == "elementos" and (m := _LINHA_ELEMENTO.match(linha)) and not u.startswith(("ELEM", "TOTAL")):
            elementos[m.group(1).strip()] = int(m.group(2))
    return ResumoTQS(tuple(bitolas), elementos)


def resumos_da_pasta(pasta: str | Path) -> dict[str, dict]:
    """{elemento: {"peso": kgf, "prancha": nome da listagem, "bitolas": [[aço, ø, m, kgf]], "elementos": [nomes]}}:
    o resumo de aço de cada `*_TB.LST` do edifício, ligado aos elementos da prancha (a primeira lida, como a tabela)."""
    raiz = Path(pasta)
    arquivos = sorted(p for p in raiz.glob("**/*") if p.is_file() and p.name.upper().endswith("_TB.LST")
                      and len(p.relative_to(raiz).parts) <= 3)
    saida: dict[str, dict] = {}
    for arq in arquivos:
        r = ler_resumo(arq.read_bytes())
        prancha = arq.name[:-len("_TB.LST")]
        # T.10e4: «B1=B2=B5 99» é o peso dos três juntos; cada um fica com a sua parte e entra na lista da prancha
        # a coluna do nome no resumo corta o grupo longo («B2=…=B39» de 13 com (X13) na tabela, OBRA-2): vale o título
        # da tabela da mesma prancha que começa com esses nomes
        grupos = [m.group("nomes").split("=") for t in ler_tabela(arq.read_bytes()) if (m := _IGUAIS.match(t.strip()))]

        def _nomes(nome: str) -> list[str]:
            if not _IGUAIS.match(nome):
                return [nome]
            curto = nome.split("=")
            return next((g for g in grupos if g[:len(curto)] == curto), curto)
        partes = {nome: _nomes(nome) for nome in r.elementos}
        elementos = [x for nome in r.elementos for x in partes[nome]]
        for nome, peso in r.elementos.items():
            for x in partes[nome]:
                saida.setdefault(x, {"nome": x, "peso": peso / len(partes[nome]) if len(partes[nome]) > 1 else peso,
                                     "prancha": prancha, "bitolas": [list(b) for b in r.bitolas],
                                     "elementos": elementos})
    # T.7b: o resumo do pilar pelo nome dele («P1 Lances 1 - 4» → P1); `nome` continua o da listagem
    for nome, (titulo, r) in _dos_pilares(saida).items():
        n = len(titulo.nomes)
        saida.setdefault(nome, {**r, "peso": r["peso"] / n} if n > 1 else r)
    return saida
