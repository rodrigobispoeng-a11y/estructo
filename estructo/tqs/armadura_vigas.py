"""T.5N2: as posições do «Ferro Inteligente» do TQS viram a armação da viga do Estructo. Sem Qt.

O desenho da viga no TQS (``<pavimento>\\VIGAS\\<projeto><índice>.DWG``, lido por `dwg_ferros`) tem a elevação com x em
cm a partir do eixo do primeiro apoio (conferido nas 10 vigas do Mod-Padrão: as faixas de estribos começam na face do
primeiro pilar, x = t/2). A armação importada guarda as posições numa forma serializável na própria viga
(`Viga.armadura_tqs`) e, no processamento, vira uma `ArmacaoViga` com os números de posição do TQS, no lugar da armação
calculada (o dimensionamento continua sendo feito, para a conferência).

Correspondência (formato em docs/inventario/TQS-DWG-FERROS.md):
- ferro reto → `BarraViga` (face de cima quando as dobras vão para baixo), trecho reto e dobras como no TQS
  (C = reto + dobras, conferido na V1 e V8);
- estribo → um `EstriboViga` por faixa, n = ⌈comprimento da faixa / espaçamento⌉ (bate com o «15 ø 5», «14 ø 5»,
  «12 ø 5», «11 ø 5» das capturas), medidas externas b − 2c e h − 2c com o cobrimento do desenho do TQS (14/35 → 9 × 30 com 2,5); o C= é o da
  tabela de ferros do TQS (D-4523), ou, sem ela, o da ponta de 135° da NBR 6118 (9.4.6.1, `gancho_estribo`; D-524);
- grampo → `GrampoAncoragem` com perna = trecho reto e largura = dobra (V8 N12: 2 × 63 + 9 = 135 = C= do TQS).
"""

from __future__ import annotations

import dataclasses
import math
import re
from pathlib import Path

from estructo.desenho import ferros as fe
from estructo.tqs.dwg_ferros import DesenhoTQS, ler_dwg_tqs
from estructo.tqs.tabela_ferros import c_da_tabela
from estructo.vigas import armacao as am

ORIGEM = "TQS"
TOL_FACE_CM = 2.0
BALANCO_MIN = 0.05      # m: a viga que começa mais que isso antes da face do primeiro apoio começa em balanço


def dados_da_viga(desenho: DesenhoTQS, arquivo: str = "") -> dict:
    """Forma serializável (só números, textos e listas) das posições lidas, para gravar em `Viga.armadura_tqs`."""
    lista = []
    faixas_da_elevacao = sorted({round(l.y1, 2) for l in desenho.linhas
                                 if abs(l.y1 - l.y2) < 1e-6 and abs(l.x2 - l.x1) > CONTORNO_MIN_CM})
    for f in desenho.ferros:
        lista.append({
            "n": f.posicao, "tipo": f.tipo, "codigo": f.codigo_tipo, "qtd": f.quantidade, "mult": f.multiplicador,
            "phi": f.bitola, "reto": f.comprimento_reto, "dobra_ini": f.dobra_inicio, "dobra_fim": f.dobra_fim,
            "ponta_ini": f.ponta_inicio, "ponta_fim": f.ponta_fim,
            "superior": f.dobras_para_baixo, "b": f.estribo_b, "h": f.estribo_h, "cobrimento": f.cobrimento,
            "grampo_reto": f.grampo_reto, "grampo_dobra": f.grampo_dobra,
            "ramos": f.estribo_ramos, "grampo_sentido": f.grampo_sentido,
            "fechado": f.estribo_fechado,
            "faixas": [[a.x1, a.x2, a.espacamento] for a in f.faixas],
            "x": f.linhas[0].x if f.linhas else None,
            "y": f.linhas[0].y if f.linhas else None,
            # pele: «2x» (uma por face) e desenhada no meio da altura; a 2ª camada (V204 N1 2 ø20) também fica longe da face
            "pele": f.tipo == "reto" and f.multiplicador >= 2 and _na_alma(f, faixas_da_elevacao),
        })
    # as linhas verticais do desenho (faces dos apoios na elevação, x em cm): acertam o x = 0 do TQS com a viga do Estructo
    faces = sorted({round(l.x1, 1) for l in desenho.linhas if abs(l.x1 - l.x2) < 1e-6 and abs(l.y1 - l.y2) > 1e-6})
    furos = _furos_da_elevacao(desenho, faixas_da_elevacao)
    if furos:
        _ferros_dos_furos(desenho, lista, furos)
    iguais = iguais_do_titulo(desenho)
    return {"origem": ORIGEM, "arquivo": arquivo, "ferros": lista, "avisos": list(desenho.avisos), "faces": faces,
            **({"furos": furos} if furos else {}), **({"iguais": iguais} if iguais else {})}


# D-1762 (OBRA-15, 17/12/2026): vigas igualadas no TQS têm o desenho do grupo com o título «VPROT304=VPROT305» (o
# primeiro nome é o da viga detalhada); os outros ficam com «detalhamento fora do projeto»
TITULO_IGUAIS = re.compile(r"^\s*([A-Z]+\d+[A-Z]?(?:\s*=\s*[A-Z]+\d+[A-Z]?)+)\s*(?:\(\s*X?\s*\d+\s*X?\s*\))?\s*$",
                           re.IGNORECASE)


def iguais_do_titulo(desenho: DesenhoTQS) -> list[str]:
    """Os nomes do título «Va=Vb=Vc» do desenho do TQS, na ordem; vazio se o desenho é de uma viga só."""
    for t in desenho.textos:
        m = TITULO_IGUAIS.match(t.texto)
        if m:
            return [n.strip().upper() for n in m.group(1).split("=")]
    return []


FURO_MIN_CM = 3.0          # X menor que isso não é furo (setas, marcas)
TITULO_MARGEM_CM = 30.0    # o desenho de um corte ou detalhe começa até isso à esquerda do título dele
DETALHE_FURO = re.compile(r"Det\.\s*(F\d+)$", re.IGNORECASE)
VER_DETALHE = re.compile(r"Ver\s+Det\.\s*(F\d+(?:\s*/\s*F\d+)*)$", re.IGNORECASE)


def _furos_da_elevacao(desenho: DesenhoTQS, faixas: list) -> list[dict]:
    """T.10e2: os furos da viga no desenho do TQS (V122 da OBRA-2, «Ver Det. F1»). Na elevação o TQS marca o furo com um
    X (duas diagonais da mesma caixa); com as quatro linhas da caixa em volta, o furo é retangular (a caixa); sem elas,
    circular, o X inscrito a 45° (diâmetro = lado × √2; V122: X de 14,2 cm → ø20, a «20» da cota do detalhe). O nome é o
    do «Ver Det. Fk» mais perto. Medidas em cm do desenho: centro (x, y), largura e altura, e do topo da viga ao topo
    do furo (a face de cima da viga é a linha horizontal longa logo acima do furo)."""
    ver = [(t, VER_DETALHE.match(t.texto.strip())) for t in desenho.textos]
    # «Ver Det. F1 / F2» (OBRA-1 V108): um texto para dois furos; os nomes vão aos furos da esquerda para a direita
    ver = [(t, [n.strip().upper() for n in m.group(1).split("/")]) for t, m in ver if m]
    if not ver:
        return []
    diag = [l for l in desenho.linhas if abs(l.x2 - l.x1) > FURO_MIN_CM and abs(l.y2 - l.y1) > FURO_MIN_CM]
    larguras = _larguras_dos_detalhes(desenho)
    furos, vistos = [], set()
    diag.sort(key=lambda l: min(l.x1, l.x2))
    for i, a in enumerate(diag):
        for b in diag[i + 1:]:
            caixa_a = (min(a.x1, a.x2), max(a.x1, a.x2), min(a.y1, a.y2), max(a.y1, a.y2))
            caixa_b = (min(b.x1, b.x2), max(b.x1, b.x2), min(b.y1, b.y2), max(b.y1, b.y2))
            if any(abs(u - v) > 0.2 for u, v in zip(caixa_a, caixa_b)):
                continue
            if ((a.x2 - a.x1) * (a.y2 - a.y1) > 0) == ((b.x2 - b.x1) * (b.y2 - b.y1) > 0):
                continue                                  # paralelas: não é um X
            x0, x1, y0, y1 = caixa_a
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            t, nomes = min(ver, key=lambda v: math.hypot(v[0].x - cx, v[0].y - cy))
            livres = [n for n in nomes if n not in vistos]
            if not livres:
                continue
            lados = sum(1 for l in desenho.linhas
                        if (abs(l.y1 - l.y2) < 1e-6 and abs(abs(l.x2 - l.x1) - (x1 - x0)) < 0.2
                            and min(abs(l.y1 - y0), abs(l.y1 - y1)) < 0.2)
                        or (abs(l.x1 - l.x2) < 1e-6 and abs(abs(l.y2 - l.y1) - (y1 - y0)) < 0.2
                            and min(abs(l.x1 - x0), abs(l.x1 - x1)) < 0.2))
            circular = lados < 4
            lx = (x1 - x0) * math.sqrt(2)
            largura, altura = ((round(lx, 1), round(lx, 1)) if circular else (round(x1 - x0, 1), round(y1 - y0, 1)))
            topo = min((y for y in faixas if y >= cy + altura / 2 - 0.2), default=None)
            if topo is None:
                continue
            # vários nomes no texto (OBRA-1 V108: F1 ø10 à direita do F2 ø5): o do detalhe com a cota da largura
            # mais perto; sem a cota, da esquerda para a direita
            nome = min(livres, key=lambda n: (abs(larguras.get(n, math.inf) - largura), livres.index(n)))
            vistos.add(nome)
            furos.append({"nome": nome, "x": round(cx, 2), "largura": largura, "altura": altura,
                          "topo": round(topo - (cy + altura / 2), 1), "circular": circular})
    return sorted(furos, key=lambda f: f["x"])


def _larguras_dos_detalhes(desenho: DesenhoTQS) -> dict[str, float]:
    """{Fk: largura do furo} pela cota «15 10 15» do «Det. Fk» (o número entre dois iguais na mesma linha, a menos de
    1,5 m do título)."""
    saida = {}
    numeros = [(t, float(t.texto.replace(",", "."))) for t in desenho.textos
               if re.fullmatch(r"\d+(?:[.,]\d+)?", t.texto.strip())]
    for t in desenho.textos:
        m = DETALHE_FURO.match(t.texto.strip())
        if not m or VER_DETALHE.match(t.texto.strip()):
            continue
        perto = [(u, v) for u, v in numeros if abs(u.x - t.x) < 150.0 and u.y < t.y]
        for u, v in sorted(perto, key=lambda x: abs(x[0].x - t.x) + abs(x[0].y - t.y)):
            lados = [(w, z) for w, z in perto if w is not u and abs(w.y - u.y) < 0.5]
            if any(a.x < u.x < b.x and za == zb for a, za in lados for b, zb in lados):
                saida[m.group(1).upper()] = v
                break
    return saida


def _ferros_dos_furos(desenho: DesenhoTQS, lista: list, furos: list) -> None:
    """Os ferros desenhados no «Det. Fk» (fora da elevação, à direita: V122 N6 e N7 ø8 C=84, N8 e N9 estribos sem faixa)
    ficam marcados com o furo (`"furo": "Fk"`) e a faixa de suspensão dos dois lados (a cota «15 20 15» do detalhe)."""
    dets = [(t, DETALHE_FURO.match(t.texto.strip())) for t in desenho.textos]
    dets = [(t, m.group(1).upper()) for t, m in dets if m and not VER_DETALHE.match(t.texto.strip())]
    nomes = {f["nome"] for f in furos}
    dets = [(t, n) for t, n in dets if n in nomes]
    if not dets:
        return
    # a elevação acaba antes do primeiro título à direita dela («Corte A», «Det. F1»; V122 da OBRA-2: Corte A em 757,
    # Det. F1 em 1106, com as barras N6 e N7 do detalhe em 1082, à esquerda do título centrado)
    titulos = [t.x for t in desenho.textos if re.match(r"(Corte|Det\.)\s", t.texto.strip(), re.IGNORECASE)
               and not VER_DETALHE.match(t.texto.strip())]
    x_elev = min(titulos) - TITULO_MARGEM_CM
    for f in lista:
        x = f.get("x")
        if x is None or x <= x_elev or (f["tipo"] == "estribo" and f["faixas"]):
            continue
        if f["tipo"] not in ("reto", "estribo"):
            continue
        t, nome = min(dets, key=lambda d: abs(d[0].x - x))
        f["furo"] = nome
    numeros = [(t, float(t.texto.replace(",", "."))) for t in desenho.textos
               if re.fullmatch(r"\d+(?:[.,]\d+)?", t.texto.strip()) and t.x > x_elev]
    for furo in furos:
        a = furo["largura"]
        for t, v in numeros:
            if abs(v - round(a)) > 0.51:
                continue
            lados = [w for u, w in numeros if u is not t and abs(u.y - t.y) < 0.5 and abs(u.x - t.x) < 100.0]
            iguais = [w for w in lados if lados.count(w) == 2]
            if iguais:
                furo["faixa"] = iguais[0]
                break


CONTORNO_MIN_CM = 40.0    # linha horizontal do desenho com mais que isso: face de cima ou de baixo da viga na elevação
ALMA_MIN_CM = 6.0         # a linha do ferro mais longe que isso das duas faces: barra no meio da altura (pele)
ALTURA_MAX_CM = 600.0


def _na_alma(f, ys: list) -> bool:
    """O ferro reto do TQS é armadura de pele (17.3.5.2.3 da NBR 6118): alguma linha dele na elevação fica no meio
    da altura da viga, entre as faces de cima e de baixo e longe das duas. O DWG não tem um campo para a pele (V201 da OBRA-5: N7 e N8 ø8 3×2 iguais aos positivos em todos os campos, só desenhados a 25, 42 e 59 cm da face de
    baixo de uma viga de 80); entravam como barras de baixo (Eng. Rodrigo, 29/11/2026)."""
    for ln in f.linhas:
        baixo = [y for y in ys if y <= ln.y]
        cima = [y for y in ys if y >= ln.y]
        if baixo and cima:
            yb, yc = max(baixo), min(cima)
            if yc - yb <= ALTURA_MAX_CM and ln.y - yb > ALMA_MIN_CM and yc - ln.y > ALMA_MIN_CM:
                return True
    return False


def bitolas_fora_da_norma(dados: dict) -> list[float]:
    """As bitolas do desenho que não são nominais de nenhum aço (NBR 7480, `ferros.BITOLAS`). O TQS desenha ø50 nas
    posições sem solução (ESTRIB.LST: «(*) não encontrada solução para a bitola selecionada», viga com a biela
    esmagada; LP.9, V1 do EST-LAJE-PROT): não é armadura que se possa conferir nem detalhar."""
    nominais = {b for bs in fe.BITOLAS.values() for b in bs}
    return sorted({float(f["phi"]) for f in dados.get("ferros", ()) if float(f["phi"]) not in nominais})


def ler_viga(caminho: str | Path) -> dict:
    """Lê o DWG de uma viga do TQS e devolve os dados para `Viga.armadura_tqs`."""
    caminho = Path(caminho)
    return dados_da_viga(ler_dwg_tqs(caminho), caminho.name)


def mapa_de_vigas(pasta_vigas: str | Path) -> dict[str, Path]:
    """Nome da viga → DWG, pela pasta VIGAS do pavimento (nomes do NOMVIG.DAT; desenhos ``<projeto>nnnn.DWG``, o
    projeto pelos 4 primeiros caracteres). Viga «V<número>» vai para o desenho com o número dela; nome sem esse formato
    (PAR1) fica com o desenho da sua ordem no NOMVIG.DAT que sobrar, depois das vigas numeradas."""
    pasta = Path(pasta_vigas)
    nomvig = pasta / "NOMVIG.DAT"
    if not nomvig.exists():
        return {}
    linhas = [ln.strip() for ln in nomvig.read_text(encoding="cp1252", errors="replace").splitlines()]
    nomes = [ln for ln in linhas[1:] if ln and not ln.startswith("@")]
    desenhos = sorted(p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and len(p.stem) == 8)
    projetos = {p.stem[:4] for p in desenhos}
    saida: dict[str, Path] = {}
    if len(projetos) != 1:
        return saida
    projeto = projetos.pop()
    por_stem = {p.stem.upper(): p for p in desenhos}
    # o desenho tem o número da viga (OBRA-5: V201 → <projeto>0201.DWG, V901 → 0901, fora da ordem do
    # NOMVIG.DAT; no Mod-Padrão V1..V10 → 0001..0010 coincide com a ordem); as numeradas primeiro, para que um nome
    # fora do formato (PAR1, ordem 1) não tome o desenho da V1
    numero = {nome: re.fullmatch(r"V(\d{1,4})", nome.upper()) for nome in nomes}
    for nome in nomes:
        if numero[nome]:
            arq = por_stem.get(f"{projeto}{int(numero[nome].group(1)):04d}".upper())
            if arq is not None and arq not in saida.values():
                saida[nome] = arq
    for k, nome in enumerate(nomes, start=1):
        if not numero[nome]:
            arq = por_stem.get(f"{projeto}{k:04d}".upper())
            if arq is not None and arq not in saida.values():
                saida[nome] = arq
    return saida


def desenho_pelo_numero(pasta_vigas: str | Path, mapa: dict[str, Path], nome: str) -> Path | None:
    """D-1692 (OBRA-9 R02, Superior): a viga «V<número>» fora do NOMVIG.DAT com o desenho ``<projeto><número>.DWG``
    que nenhuma outra tomou. As protendidas V901–V907 (VP201… no LDF) têm 00040901.DWG… na pasta VIGAS, sem nome no
    NOMVIG.DAT, e saíam «sem desenho» (D-1547 as tirava das folhas)."""
    m = re.fullmatch(r"V(\d{1,4})", nome.upper())
    pasta = Path(pasta_vigas)
    if m is None or not pasta.is_dir():
        return None
    desenhos = [p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and len(p.stem) == 8]
    projetos = {p.stem[:4] for p in desenhos}
    if len(projetos) != 1:
        return None
    alvo = f"{projetos.pop()}{int(m.group(1)):04d}".upper()
    usados = set(mapa.values())
    return next((p for p in desenhos if p.stem.upper() == alvo and p not in usados), None)


def _vao_em(entrada, s: float) -> int:
    for v in entrada.vaos:
        if v.s0 - 1e-6 <= s <= v.s1 + 1e-6:
            return v.indice
    return entrada.vaos[0].indice if entrada.vaos else 1


def _acos_da_tabela(dados: dict) -> dict[int, str]:
    """N → aço da tabela de ferros do TQS (T.6, `armadura_tqs["tabela"]`), com o «60B» do TQS como «60A» (D-791)."""
    saida = {}
    for linha in dados.get("tabela") or ():
        try:
            aco, pos = str(linha[0]).upper(), int(linha[1])
        except (IndexError, TypeError, ValueError):
            continue
        saida[pos] = "60A" if aco.startswith("60") else "50A" if aco.startswith("50") else aco
    return saida


def _aco_da_posicao(n: int, phi: float, acos_tabela: dict[int, str], padrao: str) -> str:
    """T.5N2d: aço da posição N: o da tabela de ferros do TQS, se a bitola existe nele (NBR 7480); sem ele, o
    `padrao` se a bitola for dele, senão o outro aço que a tem (ø5 → 60A, ø6,3 → 50A). Uma viga pode ter estribos de
    dois aços (OBRA-5 V204: N10 ø5 CA-60, N11 ø6,3 CA-50) e barras de CA-60 (V207 N2 ø5); um aço só por viga
    derrubava o Detalhar."""
    for aco in (acos_tabela.get(n), padrao, "50A", "60A"):
        if aco in fe.BITOLAS and phi in fe.BITOLAS[aco]:
            return aco
    return padrao


def _com_c_da_tabela(peca, dados: dict, n: int):
    """D-4523 (T.7d): o estribo (`EstriboViga` ou `PecaFuro`) com o C da tabela de ferros do TQS, como no pilar (D-4520). A forma
    b × h não muda: a diferença vai para as duas pontas."""
    dif = c_da_tabela(dados, n, peca.phi, peca.comprimento) - peca.comprimento
    return dataclasses.replace(peca, gancho=peca.gancho + dif / 2.0) if dif else peca


def _posicao_do_interno(n: int, dados: dict, avisos: list) -> int:
    """D-1768: o número do estribo interno do conjunto de 4 ramos fechado do TQS, N + 1 (o TQS pula esse número nos
    ferros do desenho e o põe na tabela). Se outro ferro do desenho já o usa, o primeiro livre depois do último."""
    usados = {int(f["n"]) for f in dados.get("ferros", [])}
    if n + 1 not in usados:
        return n + 1
    livre = max(usados) + n                        # n distinto por conjunto: dois conjuntos não dividem o número
    aviso = f"N{n}: a posição N{n + 1} do estribo interno já é de outro ferro do TQS; ficou N{livre} (D-1768)"
    if aviso not in avisos:
        avisos.append(aviso)
    return livre


TOL_ALINHAR_CM = 1.0


def origem_do_desenho(entrada, faces: list | tuple = ()) -> float:
    """s (m) do x = 0 do desenho da viga do TQS: o eixo do primeiro apoio (Mod-Padrão V1/V8; OBRA-5 V204, N1
    a −12,5 dentro do P4) ou, com a viga começando em balanço, a ponta livre (T.5N2d, D-1014: V202 da OBRA-5,
    balanço de 151 cm antes do P2: a N2 2 ø20 reto 917 a x = 160 termina a 1077 cm, a ponta da viga de 1073; a faixa N10
    0 → 157 c/12 é a do balanço)."""
    if not entrada.apoios:
        return 0.0
    if faces:
        ref = _origem_pelas_faces(entrada, faces)
        if ref is not None:
            return ref
    primeiro = min(entrada.apoios, key=lambda a: a.s0)
    if primeiro.s0 > entrada.s_inicio + BALANCO_MIN:
        return entrada.s_inicio
    return primeiro.centro


def _origem_pelas_faces(entrada, faces) -> float | None:
    """s (m) do x = 0 do TQS pelas faces dos apoios: o deslocamento que leva mais faces dos apoios do Estructo sobre as
    linhas verticais da elevação do TQS (pelo menos duas, ±1 cm). O x = 0 nem sempre é o eixo do primeiro apoio: na V207
    da OBRA-5 é a face de fora do P14 (P14 de 0 a 30), e as barras saíam 19 cm além da ponta (Eng. Rodrigo,
    29/11/2026: «os ferros da armadura longitudinal estão ultrapassando o gabarito da viga»)."""
    lados = [s * am.CM for a in entrada.apoios for s in (a.s0, a.s1)]
    ini = getattr(entrada, "s_inicio", -math.inf) * am.CM - TOL_ALINHAR_CM
    fim = getattr(entrada, "s_fim", math.inf) * am.CM + TOL_ALINHAR_CM
    # OBRA-3 R02, V315 da Cobertura (10/12/2026): com um apoio só no Estructo (P908 no fim), as duas faces do P907 do
    # TQS (x = ±2,5) também casavam com as duas do P908, e as barras saíam além da ponta da viga, depois do concreto.
    # No empate de votos, fica o deslocamento que põe mais linhas verticais do TQS dentro da viga, e então o menor
    melhor, chave = None, (1, 0, 0.0)
    for x in faces:
        for s in lados:
            d = x - s
            n = sum(1 for s2 in lados if any(abs(x2 - s2 - d) <= TOL_ALINHAR_CM for x2 in faces))
            if n <= 1:
                continue
            dentro = sum(1 for x2 in faces if ini <= x2 - d <= fim)
            k = (n, dentro, -abs(d))
            if k > chave:
                melhor, chave = d, k
    return None if melhor is None else -melhor / am.CM


def armacao_importada(entrada, dados: dict, aco: str = "50A", cobrimento_cm: float = 2.5) -> am.ArmacaoViga:
    """`ArmacaoViga` com as posições do TQS (números de posição do TQS) na viga `entrada` (`VigaEntrada`)."""
    avisos: list[str] = [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"]
    avisos += [f"TQS: {a}" for a in dados.get("avisos", [])]
    ref = origem_do_desenho(entrada, dados.get("faces") or ())
    barras, estribos, grampos, marcas = [], [], [], {}
    aco_est = None
    acos_tabela = _acos_da_tabela(dados)
    primeira_faixa = None
    vistos_grampo: dict[int, tuple[float, float, float | None]] = {}
    for f in dados.get("ferros", []):
        n, tipo, phi = int(f["n"]), f["tipo"], float(f["phi"])
        x = f.get("x")
        if f.get("furo"):
            continue                                   # peça do «Det. Fk»: vai no furo (T.10e2)
        if tipo == "reto":
            if x is None:
                avisos.append(f"N{n}: sem linha de ferro no desenho do TQS; não importado")
                continue
            s0 = ref + x / am.CM
            pele = bool(f.get("pele"))
            face = am.PELE if pele else am.SUPERIOR if f["superior"] else am.INFERIOR
            b = am.BarraViga(face, int(f["qtd"]) * max(1, int(f["mult"])),
                             phi, s0, s0 + f["reto"] / am.CM, f["dobra_ini"], f["dobra_fim"],
                             f"N{n} importado do TQS", papel=am.PELE if pele else am.PRINCIPAL,
                             ponta_e=float(f.get("ponta_ini") or 0.0) if f["dobra_ini"] else 0.0,
                             ponta_d=float(f.get("ponta_fim") or 0.0) if f["dobra_fim"] else 0.0)
            barras.append(b)
            marcas[id(b)] = n
        elif tipo == "estribo":
            aco_est = aco_est or _aco_da_posicao(n, phi, acos_tabela, "60A")
            ramos = int(f.get("ramos") or 2)
            if ramos not in (2, 4):
                avisos.append(f"N{n}: estribo de {ramos} ramos do TQS ainda não importado; ficou com 2 ramos (D-1011)")
                ramos = 2
            # 4 ramos: dois estribos iguais entrelaçados por posição (D-406, D-1011); com o «fechado» do TQS, um externo
            # fechado (a posição N) e um interno comum (a N + 1, que o desenho não tem como ferro à parte; D-1768)
            conjunto = ramos == 4 and bool(f.get("fechado"))
            por_posicao = 1 if conjunto else ramos // 2
            n_interno = _posicao_do_interno(n, dados, avisos) if conjunto else 0
            soma = 0
            for xa, xb, esp in f["faixas"]:
                x1, x2 = sorted((xa, xb))                 # faixa desenhada da direita para a esquerda (V207 N3)
                qtd = math.ceil((x2 - x1) / esp - 1e-6) if esp > 0 else 0
                soma += qtd
                s0, s1 = ref + x1 / am.CM, ref + x2 / am.CM
                primeira_faixa = s0 if primeira_faixa is None else min(primeira_faixa, s0)
                c = f.get("cobrimento") or cobrimento_cm       # o do desenho do TQS; sem ele, o do Estructo
                b_ext = f["b"] - 2 * c
                e = am.EstriboViga(_vao_em(entrada, 0.5 * (s0 + s1)), qtd * por_posicao, phi, ramos, esp,
                                   am.largura_estribo(b_ext, ramos, phi) if ramos > 2 and not conjunto else b_ext,
                                   f["h"] - 2 * c, am.gancho_estribo(phi), s0, s1, papel="externo" if conjunto else "",
                                   fechado=bool(f.get("fechado")))                  # D-1018: lado de cima sobreposto
                interno = dataclasses.replace(e, b=am.largura_estribo_interno(b_ext, ramos, phi), papel="interno",
                                              fechado=False) if conjunto else None
                e = _com_c_da_tabela(e, dados, n)
                estribos.append(e)
                marcas[id(e)] = n
                if interno is not None:
                    interno = _com_c_da_tabela(interno, dados, n_interno)
                    estribos.append(interno)
                    marcas[id(interno)] = n_interno
            if soma != int(f["qtd"]) * max(1, int(f["mult"])):
                avisos.append(f"N{n}: {soma} estribos pelas faixas e {f['qtd']} no TQS")
        elif tipo == "grampo":
            forma = (f.get("grampo_reto"), f.get("grampo_dobra"), x)
            if forma[0] is None and n in vistos_grampo:      # 2ª representação da mesma posição (D-524)
                forma = vistos_grampo[n]
                avisos.append(f"N{n}: grampo sem forma própria no TQS; considerado igual à outra representação")
            if forma[0] is None or forma[2] is None:
                avisos.append(f"N{n}: grampo sem forma legível no desenho do TQS; não importado")
                continue
            vistos_grampo[n] = forma
            perna, largura, xg = forma
            s0 = ref + xg / am.CM
            apoio = min(entrada.apoios, key=lambda a: abs(a.centro - s0)) if entrada.apoios else None
            # o sentido gravado pelo TQS (+1 no começo, −1 no fim, T.5N2d); sem ele, pelo apoio mais perto
            sentido = int(f.get("grampo_sentido") or 0) or (1 if apoio is None or s0 <= apoio.centro + 1e-6 else -1)
            # C= do TQS = 2·⌈reto⌉ + dobra (V204 N9: reto 75,5 e dobra 14 → 166, T.5N2d)
            perna_cm = math.ceil(perna - 1e-6)
            # x do TQS = a curva (na ponta da viga); `GrampoAncoragem` quer s0 < s1, com a curva em s1 no grampo do fim
            # (sentido −1): o do lado direito saía com a curva no vão e as pernas para fora da viga (Eng. Rodrigo,
            # 29/11/2026: «os grampos do lado direito da viga estão invertidos»)
            ponta = s0 + sentido * perna_cm / am.CM
            g = am.GrampoAncoragem(apoio.nome if apoio else "", int(f["qtd"]) * max(1, int(f["mult"])), phi,
                                   min(s0, ponta), max(s0, ponta), sentido, perna_cm, round(largura))
            grampos.append(g)
            marcas[id(g)] = n
        else:
            avisos.append(f"N{n}: ferro do tipo {f.get('codigo')} do TQS ainda não importado (D-524)")
    if primeira_faixa is not None and entrada.apoios:
        dif = abs(primeira_faixa - entrada.apoios[0].s1) * am.CM
        if dif > TOL_FACE_CM:
            avisos.append(f"os estribos do TQS começam a {dif:.1f} cm da face do primeiro apoio do Estructo; "
                          "confira a posição das barras (origem no eixo do primeiro apoio)")
    aco_est = aco_est or "60A"
    furos = _furos_importados(entrada, dados, cobrimento_cm, marcas, avisos)
    pecas = {id(p): p for p in (*barras, *estribos, *grampos, *(q for fa in furos for q in fa.pecas))}
    acos = {}
    for k, n in marcas.items():               # o aço de cada posição que não é o da armação (T.5N2d)
        p = pecas[k]
        proprio = _aco_da_posicao(n, p.phi, acos_tabela, aco_est if isinstance(p, am.EstriboViga) else aco)
        if proprio != (aco_est if isinstance(p, am.EstriboViga) else aco):
            acos[n] = proprio
    arm = am.ArmacaoViga(entrada.nome, barras, estribos, [], [], avisos, aco, aco_est,
                         marcas=marcas, grampos_ancoragem=grampos, origem=ORIGEM, acos=acos, furos=furos)
    return arm


def _furos_importados(entrada, dados: dict, cobrimento_cm: float, marcas: dict, avisos: list) -> list:
    """T.10e2: o reforço de cada furo com as peças do «Det. Fk» do TQS (`am.FuroArmado`, o formato do exemplo V5 do
    escritório), no furo da viga do Estructo de mesmo nome (`entrada.furos`, criado na importação):
    - barras retas: a mais alta no detalhe vai acima do furo («sup»), a mais baixa abaixo («inf»), C = o reto do TQS;
    - estribos: com a altura da viga, de suspensão; os outros, do banzo de altura mais perto (acima: do topo da viga ao
      furo; abaixo: do furo ao fundo); C da tabela do TQS, como os outros estribos importados (D-4523).
    A faixa de suspensão é a cota do detalhe («15 20 15»); sem ela, a do reforço construtivo (D-416)."""
    por_furo: dict[str, list] = {}
    for f in dados.get("ferros", []):
        if f.get("furo"):
            por_furo.setdefault(f["furo"], []).append(f)
    if not por_furo:
        return []
    saida = []
    tqs = {f["nome"]: f for f in dados.get("furos", [])}
    for furo in entrada.furos:
        ferros = por_furo.pop(furo.nome, None)
        if not ferros:
            continue
        a, hf, topo = furo.largura * am.CM, furo.altura * am.CM, furo.topo * am.CM
        bw, h = (x * am.CM for x in entrada.secao(furo.s))
        hs, hi = topo, h - topo - hf
        faixa = float(tqs.get(furo.nome, {}).get("faixa") or max(min(hs, hi), 10.0))
        retos = sorted((f for f in ferros if f["tipo"] == "reto"), key=lambda f: -(f.get("y") or 0.0))
        pecas = []
        for k, f in enumerate(retos):
            papel = "sup" if k < len(retos) / 2 else "inf"
            p = am.PecaFuro(furo.nome, papel, "barra", int(f["qtd"]) * max(1, int(f["mult"])), float(f["phi"]),
                            reto=float(f["reto"]), ancoragem=max(0.0, (float(f["reto"]) - a) / 2.0))
            pecas.append(p)
            marcas[id(p)] = int(f["n"])
        for f in (f for f in ferros if f["tipo"] == "estribo"):
            c = f.get("cobrimento") or cobrimento_cm
            phi = float(f["phi"])
            if f["h"] >= h - 1.0:
                papel = "suspensao"
            else:
                papel = min((("sup", hs), ("inf", hi)), key=lambda t: abs(t[1] - f["h"]))[0]
            p = am.PecaFuro(furo.nome, papel, "estribo", int(f["qtd"]) * max(1, int(f["mult"])), phi,
                            b=f["b"] - 2 * c, h=f["h"] - 2 * c, gancho=am.gancho_estribo(phi))
            p = _com_c_da_tabela(p, dados, int(f["n"]))
            pecas.append(p)
            marcas[id(p)] = int(f["n"])
        saida.append(am.FuroArmado(furo.nome, furo.s, a, hf, topo, furo.circular, hs, hi, faixa, tuple(pecas)))
        avisos.append(f"{furo.nome}: reforço do furo com as posições do detalhe do TQS "
                      f"({', '.join('N' + str(int(f['n'])) for f in ferros)}; T.10e2)")
    for nome, ferros in por_furo.items():
        avisos.append(f"{nome}: furo do detalhe do TQS sem o furo na viga do Estructo; "
                      f"{', '.join('N' + str(int(f['n'])) for f in ferros)} não importados (T.10e2)")
    return saida


def criar_furos(edificio, pavimento, viga) -> list[str]:
    """T.10e2: os furos do desenho do TQS (`armadura_tqs["furos"]`) viram furos da viga no modelo (`FuroViga`, na
    planta), na posição do desenho levada ao eixo da viga pela mesma origem das barras (`origem_do_desenho`), com o topo
    do furo a partir do topo da viga. Furo de mesmo nome já na viga não é duplicado."""
    from estructo.modelo import elementos as el
    from estructo.vigas import entrada as en
    dados = getattr(viga, "armadura_tqs", None) or {}
    if not dados.get("furos"):
        return []
    try:
        ent = en.entrada_da_viga(edificio, pavimento.id, viga.id)
    except Exception as erro:                    # noqa: BLE001 — a viga sem entrada fica sem o furo, com aviso
        return [f"{pavimento.nome} {viga.nome}: furos do TQS não criados ({erro})"]
    ref = origem_do_desenho(ent, dados.get("faces") or ())
    existentes = {f.nome for f in getattr(pavimento, "furos_viga", []) if f.viga_id == viga.id}
    avisos = []
    for f in dados["furos"]:
        if f["nome"] in existentes:
            continue
        furo = el.FuroViga(nome=f["nome"], viga_id=viga.id, posicao=round(ref + f["x"] / am.CM, 4),
                           formato="Circular" if f["circular"] else el.FORMATOS_FURO[0],
                           largura=f["largura"] / am.CM, altura=f["altura"] / am.CM, referencia="Topo",
                           distancia=f["topo"] / am.CM)
        pavimento.furos_viga.append(furo)
        avisos.append(f"{pavimento.nome} {viga.nome}: furo {furo.titulo()} do desenho do TQS (T.10e2)")
    return avisos

