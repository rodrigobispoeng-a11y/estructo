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
  «12 ø 5», «11 ø 5» das capturas), medidas externas b − 2c e h − 2c com o cobrimento do desenho do TQS (14/35 → 9 × 30 com 2,5); ponta de 135° pela
  NBR 6118 (9.4.6.1, `gancho_estribo`), já que a fórmula do C= do TQS não foi conferida (D-524);
- grampo → `GrampoAncoragem` com perna = trecho reto e largura = dobra (V8 N12: 2 × 63 + 9 = 135 = C= do TQS).
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from estructo.desenho import ferros as fe
from estructo.tqs.dwg_ferros import DesenhoTQS, ler_dwg_tqs
from estructo.vigas import armacao as am

ORIGEM = "TQS"
TOL_FACE_CM = 2.0
BALANCO_MIN = 0.05      # m: a viga que começa mais que isso antes da face do primeiro apoio começa em balanço


def dados_da_viga(desenho: DesenhoTQS, arquivo: str = "") -> dict:
    """Forma serializável (só números, textos e listas) das posições lidas, para gravar em `Viga.armadura_tqs`."""
    lista = []
    for f in desenho.ferros:
        lista.append({
            "n": f.posicao, "tipo": f.tipo, "codigo": f.codigo_tipo, "qtd": f.quantidade, "mult": f.multiplicador,
            "phi": f.bitola, "reto": f.comprimento_reto, "dobra_ini": f.dobra_inicio, "dobra_fim": f.dobra_fim,
            "ponta_ini": f.ponta_inicio, "ponta_fim": f.ponta_fim,
            "superior": f.dobras_para_baixo, "b": f.estribo_b, "h": f.estribo_h, "cobrimento": f.cobrimento,
            "grampo_reto": f.grampo_reto, "grampo_dobra": f.grampo_dobra,
            "ramos": f.estribo_ramos, "grampo_sentido": f.grampo_sentido,
            "faixas": [[a.x1, a.x2, a.espacamento] for a in f.faixas],
            "x": f.linhas[0].x if f.linhas else None,
        })
    return {"origem": ORIGEM, "arquivo": arquivo, "ferros": lista, "avisos": list(desenho.avisos)}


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
    # o desenho tem o número da viga (Guilherme-Anna: V201 → <projeto>0201.DWG, V901 → 0901, fora da ordem do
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
    dois aços (Guilherme-Anna V204: N10 ø5 CA-60, N11 ø6,3 CA-50) e barras de CA-60 (V207 N2 ø5); um aço só por viga
    derrubava o Detalhar."""
    for aco in (acos_tabela.get(n), padrao, "50A", "60A"):
        if aco in fe.BITOLAS and phi in fe.BITOLAS[aco]:
            return aco
    return padrao


def origem_do_desenho(entrada) -> float:
    """s (m) do x = 0 do desenho da viga do TQS: o eixo do primeiro apoio (Mod-Padrão V1/V8; Guilherme-Anna V204, N1
    a −12,5 dentro do P4) ou, com a viga começando em balanço, a ponta livre (T.5N2d, D-1014: V202 do Guilherme-Anna,
    balanço de 151 cm antes do P2: a N2 2 ø20 reto 917 a x = 160 termina a 1077 cm, a ponta da viga de 1073; a faixa N10
    0 → 157 c/12 é a do balanço)."""
    if not entrada.apoios:
        return 0.0
    primeiro = min(entrada.apoios, key=lambda a: a.s0)
    if primeiro.s0 > entrada.s_inicio + BALANCO_MIN:
        return entrada.s_inicio
    return entrada.apoios[0].centro


def armacao_importada(entrada, dados: dict, aco: str = "50A", cobrimento_cm: float = 2.5) -> am.ArmacaoViga:
    """`ArmacaoViga` com as posições do TQS (números de posição do TQS) na viga `entrada` (`VigaEntrada`)."""
    avisos: list[str] = [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"]
    avisos += [f"TQS: {a}" for a in dados.get("avisos", [])]
    ref = origem_do_desenho(entrada)
    barras, estribos, grampos, marcas = [], [], [], {}
    aco_est = None
    acos_tabela = _acos_da_tabela(dados)
    primeira_faixa = None
    vistos_grampo: dict[int, tuple[float, float, float | None]] = {}
    for f in dados.get("ferros", []):
        n, tipo, phi = int(f["n"]), f["tipo"], float(f["phi"])
        x = f.get("x")
        if tipo == "reto":
            if x is None:
                avisos.append(f"N{n}: sem linha de ferro no desenho do TQS; não importado")
                continue
            s0 = ref + x / am.CM
            b = am.BarraViga(am.SUPERIOR if f["superior"] else am.INFERIOR, int(f["qtd"]) * max(1, int(f["mult"])),
                             phi, s0, s0 + f["reto"] / am.CM, f["dobra_ini"], f["dobra_fim"],
                             f"N{n} importado do TQS", papel=am.PRINCIPAL,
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
            por_posicao = ramos // 2          # 4 ramos: dois estribos iguais entrelaçados por posição (D-406, D-1011)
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
                                   am.largura_estribo(b_ext, ramos, phi) if ramos > 2 else b_ext, f["h"] - 2 * c,
                                   am.gancho_estribo(phi), s0, s1)
                estribos.append(e)
                marcas[id(e)] = n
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
            g = am.GrampoAncoragem(apoio.nome if apoio else "", int(f["qtd"]) * max(1, int(f["mult"])), phi,
                                   s0, s0 + sentido * perna_cm / am.CM, sentido, perna_cm, round(largura))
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
    pecas = {id(p): p for p in (*barras, *estribos, *grampos)}
    acos = {}
    for k, n in marcas.items():               # o aço de cada posição que não é o da armação (T.5N2d)
        p = pecas[k]
        proprio = _aco_da_posicao(n, p.phi, acos_tabela, aco_est if isinstance(p, am.EstriboViga) else aco)
        if proprio != (aco_est if isinstance(p, am.EstriboViga) else aco):
            acos[n] = proprio
    arm = am.ArmacaoViga(entrada.nome, barras, estribos, [], [], avisos, aco, aco_est,
                         marcas=marcas, grampos_ancoragem=grampos, origem=ORIGEM, acos=acos)
    return arm
