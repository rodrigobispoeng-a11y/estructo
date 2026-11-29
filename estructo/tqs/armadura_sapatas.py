"""T.5N3e: as posições do «Ferro Inteligente» do desenho da sapata do TQS viram a armação da sapata do Estructo. Sem Qt.

O TQS desenha cada sapata em ``<edifício>\\FUNDAC\\<projeto>S<nnn>.DWG`` (lido por `dwg_ferros`, formato em
docs/inventario/TQS-DWG-FERROS.md), com ``nnn`` o número da sapata em ``NOMSAPF.DAT`` (mesmo formato do NOMBLOF.DAT
dos blocos). A armação importada fica na sapata (`Sapata.armadura_tqs`, a forma serializável dos blocos) e, no
detalhamento, entra no `SapataDados` (`tqs`): as malhas inferiores saem com a bitola, a quantidade e o espaçamento do
TQS, a camada de baixo do TQS e o cobrimento do desenho; depois do detalhamento do Estructo, cada posição recebe o
número, a reta e a perna do TQS (`aplicar`), com aviso quando o Estructo daria outra medida.

Conferido no edifício Guilherme-Anna (V22, 27 sapatas) contra a listagem DIMSAP.LST do mesmo edifício (oráculo
independente do desenho: «Armaduras Detalhadas» nf, bit, esp por direção) e contra a planta FOR0002.DXF:
- cada sapata tem dois retos com as dobras para cima, um por direção; a direção da barra é a perpendicular à faixa de
  distribuição na planta do desenho (faixa vertical: barras paralelas a x);
- a reta é o lado menos 2c (S1: 100 − 2·3 = 94 e 105 − 2·3 = 99); a perna de baixo é h0 − 2c (30 − 6 = 24) e a de
  cima 2ø menor (22), a regra do Estructo (D-423): a camada de baixo é a de perna maior;
- o campo «cobrimento» do registro é a altura da barra (3 na de baixo, 3 + 2ø = 5 na de cima): o cobrimento lateral
  vem do lado e da reta.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from estructo.tqs.armadura_blocos import dados_do_bloco, mapa_por_nomes
from estructo.tqs.dwg_ferros import ler_dwg_tqs

ORIGEM = "TQS"


def mapa_de_sapatas(pasta_fundac: str | Path) -> dict[str, Path]:
    """Nome da sapata → DWG, pelo NOMSAPF.DAT e os desenhos ``<projeto>S<nnn>.DWG``."""
    return mapa_por_nomes(pasta_fundac, "NOMSAPF.DAT", "S")


def ler_sapata(caminho: str | Path) -> dict:
    caminho = Path(caminho)
    return dados_do_bloco(ler_dwg_tqs(caminho), caminho.name)


def direcao(f: dict) -> str:
    """Eixo a que as barras do ferro são paralelas, pela faixa de distribuição do desenho (perpendicular a ela)."""
    faixas = f.get("faixas") or []
    if not faixas:
        return ""
    x1, y1, x2, y2 = faixas[0]
    return "x" if abs(x2 - x1) < abs(y2 - y1) else "y"


def inferiores(dados: dict) -> dict[str, dict]:
    """{"x": ferro, "y": ferro}: os retos de baixo (dobras para cima) por direção; os outros ficam de fora."""
    saida: dict[str, dict] = {}
    for f in sorted(dados.get("ferros", []), key=lambda f: f["n"]):
        d = direcao(f)
        if f["codigo"] == 0 and not f["superior"] and not f.get("variaveis") and d and d not in saida:
            saida[d] = f
    return saida


def malhas_do_tqs(dados: dict, B: float, L: float):
    """(malhas, camada externa, cobrimento em m, avisos) do desenho da sapata de lados `B` (x) e `L` (y), em m.
    ValueError quando o desenho não tem as duas malhas de baixo."""
    from estructo.aplicacoes.sapata import Malha
    inf = inferiores(dados)
    if set(inf) != {"x", "y"}:
        raise ValueError("desenho da sapata do TQS sem as malhas de baixo nas duas direções; fica a do Estructo")
    externa = max(("x", "y"), key=lambda d: (round(max(inf[d]["dobra_ini"], inf[d]["dobra_fim"]), 3), d == "x"))
    lado = {"x": 100 * B, "y": 100 * L}
    cob = (lado[externa] - inf[externa]["reto"]) / 2.0
    for d, f in inf.items():
        if f["reto"] >= lado[d]:
            raise ValueError(f"N{f['n']}: reta de {f['reto']:g} cm do TQS não cabe no lado de {lado[d]:g} cm (desenho "
                             "fora do sistema local da sapata?); fica a armação do Estructo")
    malhas = {}
    for d, f in inf.items():
        # o espaçamento do TQS é o do rótulo (S5: 9 barras «c/13» em 110 − 2·3 − 1 = 103 cm, a 12,9 de fato); as
        # barras ficam distribuídas na largura útil da faixa, sem passar do cobrimento
        n = int(f["qtd"]) * max(1, int(f["mult"]))
        util = lado["y" if d == "x" else "x"] - 2 * cob - float(f["phi"]) / 10.0
        esp = float(f.get("esp") or 0.0)
        if n > 1:
            esp = min(esp, util / (n - 1)) if esp > 0 else util / (n - 1)
        malhas[f"inferior_{d}"] = Malha(float(f["phi"]), n, esp / 100.0)
    avisos = []
    for d, f in inf.items():
        c = (lado[d] - f["reto"]) / 2.0
        if abs(c - cob) > 0.51:
            avisos.append(f"N{f['n']}: cobrimento lateral de {c:g} cm no TQS, diferente do da outra direção "
                          f"({cob:g} cm); vale {cob:g}")
    usados = [id(f) for f in inf.values()]
    avisos += [f"N{f['n']}: ferro do tipo {f['codigo']} do TQS na sapata ainda não importado"
               for f in dados.get("ferros", []) if id(f) not in usados]
    return malhas, externa, round(cob, 3) / 100.0, avisos


def importavel(dados: dict, B: float | None = None, L: float | None = None) -> bool:
    """O desenho tem o arranjo importado (as duas malhas de baixo, cabendo nos lados quando dados)."""
    if B is None or L is None:
        return set(inferiores(dados)) == {"x", "y"}
    try:
        malhas_do_tqs(dados, B, L)
    except ValueError:
        return False
    return True


def aplicar(arm, dados: dict):
    """A `ArmacaoSapata` do Estructo com os números, as retas e as pernas das posições do TQS (malhas de baixo)."""
    inf = inferiores(dados)
    avisos = [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"]
    avisos += [f"TQS: {a}" for a in dados.get("avisos", [])]
    try:                                               # ferros do desenho que ficaram de fora, cobrimentos diferentes
        avisos += malhas_do_tqs(dados, arm.dados.B, arm.dados.L)[3]
    except ValueError as erro:
        avisos.append(str(erro))
    posicoes = []
    for p in arm.posicoes:
        f = inf.get(p.direcao) if p.face == "inferior" else None
        if f is None:
            posicoes.append(p)
            continue
        reta, perna = round(f["reto"]), round(max(f["dobra_ini"], f["dobra_fim"]))
        if f["dobra_ini"] != f["dobra_fim"]:
            avisos.append(f"N{f['n']}: dobras diferentes no TQS ({f['dobra_ini']:g} e {f['dobra_fim']:g}); "
                          f"desenhada a maior")
        if (reta, perna) != (p.reta, p.perna):
            avisos.append(f"N{f['n']}: o Estructo daria {p.perna}+{p.reta}+{p.perna}; vale a do TQS "
                          f"{perna}+{reta}+{perna}")
        posicoes.append(replace(p, nome=f"N{int(f['n'])}", reta=reta, perna=perna,
                                espacamento=float(f.get("esp") or p.espacamento),
                                origem=f"{p.origem} (importada do TQS)"))
    posicoes.sort(key=lambda p: int(p.nome[1:]) if p.nome[1:].isdigit() else 999)
    # a hipótese da D-382 só vale se sobrou posição do Estructo (malha superior ou estribos)
    do_estructo = any(p.face != "inferior" for p in posicoes) or bool(arm.estribos)
    restos = [a for a in arm.avisos if do_estructo or not a.startswith("Hipótese da D-382")]
    return replace(arm, posicoes=posicoes, avisos=avisos + restos)
