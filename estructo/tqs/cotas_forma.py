"""T.10 (aceite G11T, cotas da fôrma importada): as cotas da fôrma do TQS levadas para a planta do Estructo. Sem Qt.

A fôrma do TQS (`FOR<nnnn>.DXF`, ou o `FOR<nnnn>.DWG` nativo com a cotagem associativa decifrada em `formas_dwg`) traz
as cotas que o engenheiro deixou na planta. Na importação, cada uma vira uma cota do Estructo («Cota linear» horizontal
ou vertical; «Cota alinhada» quando o TQS cota fora de esquadro ao longo dos próprios pontos), no estilo de cota da
planta de fôrmas (`estilos_cota.FORMA`, G.19, `estilo="planta"`), com a linha de cota onde o TQS a pôs. É a mesma
conferência da `formas_dxf._cotas`: só entra a cota cujos dois pontos medidos caem numa face, centro ou eixo do Estructo
(até 1 mm, D-798); a que não cai fica de fora, com aviso (o Estructo não desenharia o que ela mede).

Cada ponto medido que cai num vértice do Estructo (até `cotas.TOL_ANCORA`) fica amarrado a ele (cota paramétrica,
`cotas.mapa_de_ancoras`): mover o pilar leva a cota. Os elos de uma mesma corrente do TQS (mesma direção e mesma linha)
formam uma cadeia (`DesenhoPlanta.cadeia`), como as cotas contínuas do Estructo. O texto é a medida (vazio): a cota
acompanha o modelo.
"""
from __future__ import annotations

import math
from pathlib import Path

from estructo.desenho import cotas as ct

TOL_DIRECAO = 1e-3      # seno do ângulo: medida em x ou em y (cota linear)
TOL_LINHA = 1e-3        # m: elos com a linha de cota na mesma posição (até 1 mm) são a mesma corrente
PREFIXO_CADEIA = "tqs"


def _tipo_e_orientacao(cota) -> tuple[str, str] | None:
    """«Cota linear» horizontal/vertical pela direção da medida; «Cota alinhada» quando a medida é a distância entre
    os pontos (o TQS cota ao longo deles); None se não é nenhuma das duas (fica de fora, com aviso)."""
    dx, dy = cota.direcao
    if abs(dy) <= TOL_DIRECAO:
        return "Cota linear", "horizontal"
    if abs(dx) <= TOL_DIRECAO:
        return "Cota linear", "vertical"
    if abs(math.dist(cota.a, cota.b) - cota.valor) <= 1e-3:
        return "Cota alinhada", ""
    return None


def _dist_segmento(p, seg) -> float:
    (a, b) = seg
    vx, vy = b[0] - a[0], b[1] - a[1]
    c2 = vx * vx + vy * vy
    t = 0.0 if c2 <= 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / c2))
    return math.dist(p, (a[0] + t * vx, a[1] + t * vy))


def _posicao_da_linha(cota) -> tuple[float, float]:
    """Um ponto da linha de cota: o meio dela (DWG e DXF); sem ele, o texto (que fica junto da linha)."""
    return tuple(cota.linha) if cota.linha is not None else tuple(cota.posicao)


AFASTAMENTO_CHAMADA = 0.20   # m: até onde o ponto medido pode ficar além da ponta da face (D-1335, hipótese)


def _face_ao_lado(p, d, coords, tol: float) -> bool:
    """OBRA-3 R02 (09/12/2026, folha 010): a fôrma do TQS do Térreo (FOR0003.DWG) cota o P24 14/40 e o P25 com o
    ponto medido 14,5 cm abaixo da face de baixo deles, no prolongamento da face (o TQS afasta a origem da linha de
    chamada do elemento): na mesma coordenada da face (até `tol`) e fora dela de lado, a até `AFASTAMENTO_CHAMADA`.
    Só faces de elementos (não centros nem eixos, que pegariam o P2 deslocado no centro da S7 de `_referencia`)."""
    n = (-d[1], d[0])
    c, lat = p[0] * d[0] + p[1] * d[1], p[0] * n[0] + p[1] * n[1]
    for x in coords:
        if x[3].startswith(("centro", "eixo")) or x[1] == x[2]:
            continue
        if abs(x[0] - c) <= tol and x[1] - AFASTAMENTO_CHAMADA <= lat <= x[2] + AFASTAMENTO_CHAMADA \
                and abs(x[4] - x[5]) <= tol:
            return True
    return False


def cotas_da_forma(edificio, pavimento, formas, tol: float | None = None):
    """(desenhos, avisos): as `DesenhoPlanta` das cotas da fôrma do TQS que se refazem no Estructo, prontas para entrar
    em `pavimento.desenhos`, e os avisos das que ficam de fora."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.planta import figuras_da_planta
    from estructo.tqs import formas_dxf as fd
    tol = fd.TOLERANCIA_M if tol is None else tol
    if not formas.cotas:
        return [], []
    figs = figuras_da_planta(edificio, pavimento.id)
    mapa = ct.mapa_de_ancoras(edificio, pavimento, figs)
    linhas = fd._linhas_de_referencia(edificio, pavimento, figs)
    usados = {d.nome for d in pavimento.desenhos}
    desenhos, fora, sem_tipo = [], [], []
    correntes: dict[tuple, str] = {}
    n = 0
    for cota in formas.cotas:
        tipo = _tipo_e_orientacao(cota)
        if tipo is None:
            sem_tipo.append(cota)
            continue
        if tipo[0] == "Cota alinhada":         # fora de esquadro: o ponto sobre uma linha do Estructo (canto, face)
            ok = all(any(_dist_segmento(q, seg) <= tol for _r, seg in linhas) for q in (cota.a, cota.b))
        else:
            coords = fd._coordenadas(linhas, cota.direcao)
            ok = all(fd._referencia(q, cota.direcao, coords, tol)[0] or _face_ao_lado(q, cota.direcao, coords, tol)
                     for q in (cota.a, cota.b))
        if not ok:
            fora.append(cota)
            continue
        tipo, orientacao = tipo
        pos = _posicao_da_linha(cota)
        # a corrente: mesma direção e mesma linha (coordenada lateral do ponto da linha)
        d = cota.direcao
        lateral = -pos[0] * d[1] + pos[1] * d[0]
        chave = (round(d[0], 3), round(d[1], 3), round(lateral / TOL_LINHA))
        cadeia = correntes.setdefault(chave, f"{PREFIXO_CADEIA}{len(correntes) + 1}")
        n += 1
        while f"{ct.PREFIXO_COTA}{n}" in usados:
            n += 1
        nome = f"{ct.PREFIXO_COTA}{n}"
        usados.add(nome)
        ancoras = [ct.ancora_no_ponto(mapa, q) for q in (cota.a, cota.b)] + [""]
        desenhos.append(DesenhoPlanta(tipo, nome, pontos=[tuple(cota.a), tuple(cota.b), pos], estilo="planta",
                                      orientacao=orientacao, ancoras=ancoras if any(ancoras) else [],
                                      cadeia=cadeia))
    # a corrente de um elo só não é cadeia
    contagem: dict[str, int] = {}
    for d in desenhos:
        contagem[d.cadeia] = contagem.get(d.cadeia, 0) + 1
    for d in desenhos:
        if contagem[d.cadeia] == 1:
            d.cadeia = ""
    avisos = []
    if fora:
        avisos.append(f"{pavimento.nome}: {len(fora)} cota(s) da fôrma do TQS medem de um ponto sem face, centro nem "
                      f"eixo do Estructo e não foram trazidas: "
                      + ", ".join(f"{c.texto} em ({c.posicao[0]:.2f}; {c.posicao[1]:.2f}) m" for c in fora[:10])
                      + (" …" if len(fora) > 10 else ""))
    if sem_tipo:
        avisos.append(f"{pavimento.nome}: {len(sem_tipo)} cota(s) da fôrma do TQS medem numa direção oblíqua que não "
                      "é a dos próprios pontos e não foram trazidas: "
                      + ", ".join(f"{c.texto} em ({c.posicao[0]:.2f}; {c.posicao[1]:.2f}) m" for c in sem_tipo[:10]))
    return desenhos, avisos


TOL_EIXO = 1e-3        # m: o mesmo eixo em duas plantas (pontas a até 1 mm da mesma reta)


def _orientacao_do_eixo(a, b) -> str:
    from estructo.modelo.elementos import TOL_ORIENTACAO_EIXO
    if abs(a[1] - b[1]) <= TOL_ORIENTACAO_EIXO:
        return "Horizontal"
    if abs(a[0] - b[0]) <= TOL_ORIENTACAO_EIXO:
        return "Vertical"
    return "Inclinado"


def _mesma_reta(seg, outro) -> bool:
    (a, b), (c, d) = seg, outro
    comp = math.dist(a, b)
    if comp <= 1e-9:
        return False
    return all(abs((q[0] - a[0]) * (b[1] - a[1]) - (q[1] - a[1]) * (b[0] - a[0])) / comp <= TOL_EIXO for q in (c, d))


def importar_eixos(edificio, formas_por_pav: dict) -> list[str]:
    """Os eixos de locação das fôrmas do TQS (camadas EIXOS e TITEIXOS), quando o edifício não tem eixos (o LDF não
    os traz e as cotas da fundação medem até eles: FOR0002 do edifício de conferência, 39 cotas). Um eixo por nome,
    com as pontas da primeira planta (de baixo para cima) que o desenha; nas plantas cuja fôrma não o desenha ele fica
    oculto (`Eixo.ocultos`). O mesmo nome numa reta diferente vira outro eixo, com aviso. Eixos da mesma direção formam
    um grupo (mover um move a malha, como os eixos criados juntos no Estructo)."""
    from estructo.modelo.elementos import Eixo
    if getattr(edificio, "eixos", None):
        return []
    avisos: list[str] = []
    novos: list[tuple[Eixo, tuple]] = []
    vistos: dict[str, set[str]] = {}
    pavs = sorted((p for p in edificio.pavimentos if p.id in formas_por_pav), key=lambda p: p.cota)
    for pav in pavs:
        for nome, seg in formas_por_pav[pav.id].eixos:
            if math.dist(*seg) <= 1e-9:
                continue
            existente = next((e for e, s in novos if e.nome == (nome or "?") and _mesma_reta(s, seg)), None)
            if existente is None:
                if nome and any(e.nome == nome for e, _s in novos):
                    avisos.append(f"{pav.nome}: eixo {nome} da fôrma do TQS em outra posição que na planta de baixo; "
                                  "importado como outro eixo")
                existente = Eixo(nome or "?", pontos=[tuple(seg[0]), tuple(seg[1])],
                                 orientacao=_orientacao_do_eixo(*seg))
                novos.append((existente, seg))
            else:                                   # a mesma reta mais comprida noutra planta: o eixo cobre as duas
                a, b = existente.pontos
                u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
                ts = [0.0, math.dist(a, b)] + [(q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1] for q in seg]
                existente.pontos = [(a[0] + min(ts) * u[0], a[1] + min(ts) * u[1]),
                                    (a[0] + max(ts) * u[0], a[1] + max(ts) * u[1])]
            vistos.setdefault(existente.id, set()).add(pav.id)
    for e, _s in novos:
        e.ocultos = [p.id for p in edificio.pavimentos if p.id not in vistos.get(e.id, set())]
        e.grupo = f"tqs-{e.orientacao.lower()}" if e.orientacao != "Inclinado" else ""
    edificio.eixos = [e for e, _s in novos]
    if novos:
        avisos.append(f"{len(novos)} eixo(s) de locação trazidos das fôrmas do TQS: "
                      + ", ".join(e.nome for e, _s in novos))
    return avisos


def importar_cotas(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS: os eixos (se o edifício não tem) e as cotas da fôrma de cada planta
    (`pastas`: id do pavimento → pasta da planta) entram no edifício e nos desenhos do pavimento. Planta sem fôrma ou
    com fôrma ilegível: nada entra, com aviso no 2º caso."""
    from estructo.tqs import formas_dxf as fd
    avisos: list[str] = []
    formas_por_pav: dict = {}
    arquivos: dict = {}
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir():
            continue
        arq, _mais = fd.arquivo_de_formas(Path(pasta))
        if arq is None:
            continue
        try:
            formas = fd.ler_formas(arq)
        except Exception as erro:  # noqa: BLE001 - fôrma ilegível: a planta fica sem as cotas do TQS, as outras seguem
            avisos.append(f"{pav.nome}: cotas da fôrma do TQS não lidas ({arq.name}: {type(erro).__name__}: {erro})")
            continue
        formas_por_pav[pav.id], arquivos[pav.id] = formas, arq
    avisos += importar_eixos(edificio, formas_por_pav)
    for pav in edificio.pavimentos:
        if pav.id not in formas_por_pav:
            continue
        formas, arq = formas_por_pav[pav.id], arquivos[pav.id]
        desenhos, mais_avisos = cotas_da_forma(edificio, pav, formas)
        pav.desenhos.extend(desenhos)
        avisos += mais_avisos
        if desenhos:
            avisos.append(f"{pav.nome}: {len(desenhos)} cota(s) da fôrma do TQS ({arq.name}) trazidas para a planta")
    return avisos
