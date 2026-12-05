"""G.17 (pedido do Eng. Rodrigo, 16/11 e 05/12/2026; PLANEJAMENTO 13.4): cotagem automática das plantas de fôrmas. Sem Qt.

Linhas de cota, de dentro para fora, abaixo da planta (cotas horizontais) e à esquerda dela (verticais), como nas plantas
de fôrmas do TQS (D-1123):
1. faces dos pilares: cadeia entre as faces dos pilares vistos da linha de cota (o da frente esconde o de trás), com o
   eixo de locação entre as faces do pilar que está fora dele (face ao eixo);
2. eixos dos pilares: cadeia entre os eixos de locação, se a planta tem eixos; senão, entre os alinhamentos dos centros
   dos pilares (pilares com o centro na mesma coordenada, a menos de `TOL_ALINHAMENTO`, são um alinhamento);
3. acumulada: do primeiro eixo (ou alinhamento) a cada um dos seguintes, no estilo da cota acumulada (21/11/2026);
4. total: entre os extremos dos pilares e das vigas;
5. aberturas (shafts e furos em laje): largura embaixo e altura à esquerda de cada uma, junto dela;
6. vigas internas (pedido do Eng. Rodrigo, 05/12/2026 17h41 Cuiabá): em cada trecho ortogonal de viga que não está no
   contorno da planta, uma cadeia de través, a 1/4 (trecho em x) ou 1/3 (em y) do trecho: vão livre até a viga paralela anterior, largura da viga e,
   se a seguinte está no contorno, o vão livre até ela. A largura fica presa às faces da viga (pontos a 1/4 ou 1/3 dos
   lados da faixa); a face da vizinha entra pelo ponto na linha da cota (refeito ao cotar de novo; D-1124).

Toda cota é linear e paramétrica (âncoras nos vértices, no centro do pilar ou nas pontas dos eixos; `cotas.
mapa_de_ancoras`): mover um pilar leva as cotas dele. Cada cota tem uma chave estável (`DesenhoPlanta.cota_auto`, feita
das âncoras), que a regeneração usa para preservar o que o usuário fez (G.17c):
- cota automática movida ou editada à mão fica travada (`cota_travada`) e «Cotar automaticamente» não a refaz;
- cota automática apagada fica lembrada no registro da planta (`CotagemPlanta.apagadas`) e não volta;
- cota que deixou de existir no modelo (pilar apagado) sai, a não ser que esteja travada.
A trava e a lembrança entram na mesma diferença do comando do usuário (`completar_diferenca`, chamada pelo `Historico`).
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from estructo.desenho import cotas as ct
from estructo.desenho.cotas import PREFIXO_COTA

ESPECIES = ("Faces dos pilares", "Eixos dos pilares", "Acumulada", "Total", "Aberturas", "Vigas internas")
TOL_ORTOGONAL = 1e-3          # m: trecho de viga com as pontas a menos disso na mesma coordenada é ortogonal
TOL_ALINHAMENTO = 0.02          # m: centros de pilar a menos disso estão no mesmo alinhamento (hipótese D-1123)
TOL_COORDENADA = 1e-4           # m: faces na mesma coordenada viram uma só
AFASTAMENTO_ABERTURA_MM = 4.0   # mm de papel da abertura até a linha de cota dela
DESCRICAO = "Cotar automaticamente"
CAMPOS_DA_TRAVA = ("pontos", "texto", "orientacao", "ancoras", "modo_cota")

Ponto = tuple[float, float]
_VERTICE = re.compile(r"n\d+(f\d+)?v\d+")


@dataclass(frozen=True)
class CotaAuto:
    chave: str
    pontos: tuple[Ponto, Ponto, Ponto]      # medido 1, medido 2, posição da linha
    orientacao: str                         # "horizontal" (mede em x) ou "vertical" (mede em y)
    ancoras: tuple[str, str]
    acumulada: bool = False
    cadeia: str = ""


# --- geração ---------------------------------------------------------------------------------------------------------
def _pilares(figuras) -> list[tuple[str, tuple[Ponto, ...]]]:
    return [(f.elemento_id, f.contornos[0]) for f in figuras if f.tipo == "Pilar" and f.camada == "ativo" and f.contornos]


def _caixa(figuras) -> tuple[float, float, float, float] | None:
    xs, ys = [], []
    for f in figuras:
        if f.tipo in ("Pilar", "Viga", "Laje") and f.camada == "ativo":
            for anel in f.contornos:
                xs += [q[0] for q in anel]
                ys += [q[1] for q in anel]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _chave(especie: str, ori: str, a: str, b: str) -> str:
    return f"{especie}|{ori}|{a}|{b}"


def _cadeia(pontos: list[tuple[float, str, Ponto]]) -> list[tuple[str, Ponto, str, Ponto]]:
    """Elos entre coordenadas vizinhas distintas (pontos: (coordenada, âncora, ponto), já ordenados)."""
    unicos = []
    for c, a, q in pontos:
        if not unicos or c - unicos[-1][0] > TOL_COORDENADA:
            unicos.append((c, a, q))
    return [(a1, q1, a2, q2) for (_c1, a1, q1), (_c2, a2, q2) in zip(unicos, unicos[1:])]


def _da_fileira_de_fora(pilares, k: int, outro: int):
    """Os pilares vistos da linha de cota (abaixo ou à esquerda da planta, D-1123): do mais perto ao mais longe, entra o
    pilar cuja faixa na direção k não encosta na de um pilar já escolhido (o da frente esconde o de trás)."""
    ordem = sorted(pilares, key=lambda t: min(q[outro] for q in t[1]))
    faixas, saida = [], []
    for ident, anel in ordem:
        a, b = min(q[k] for q in anel), max(q[k] for q in anel)
        if any(a < d - TOL_COORDENADA and b > c + TOL_COORDENADA for c, d in faixas):
            continue
        faixas.append((a, b))
        saida.append((ident, anel))
    return saida


def _alinhamentos(itens):
    """Agrupa (coordenada, ...) ordenando pela coordenada: vizinhos a menos de `TOL_ALINHAMENTO` ficam juntos."""
    grupos: list[list] = []
    for t in sorted(itens, key=lambda t: t[0]):
        if grupos and t[0] - grupos[-1][-1][0] <= TOL_ALINHAMENTO:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    return grupos


def cotas_da_planta(edificio, pavimento, metros_por_mm: float, especies=ESPECIES, afastamento_mm: float = 12.0,
                    passo_mm: float = 7.0, figuras=None) -> list[CotaAuto]:
    """As cotas automáticas da planta, na escala 1:N (`metros_por_mm` = N/1000)."""
    from estructo.modelo.elementos import eixo_visivel, orientacao_do_eixo
    if figuras is None:
        from estructo.planta import figuras_da_planta
        figuras = figuras_da_planta(edificio, pavimento.id)
    mapa = ct.mapa_de_ancoras(edificio, pavimento, figuras)
    caixa = _caixa(figuras)
    if caixa is None:
        return []
    pilares = _pilares(figuras)
    saida: list[CotaAuto] = []
    eixos = [x for x in getattr(edificio, "eixos", None) or () if len(x.pontos) == 2 and eixo_visivel(x, pavimento.id)]
    for ori, k, outro in (("horizontal", 0, 1), ("vertical", 1, 0)):
        base = caixa[outro]                          # y mínimo (cotas horizontais) ou x mínimo (verticais)
        linhas: list[tuple[str, list[tuple[str, Ponto, str, Ponto]], bool]] = []

        # eixos de locação na direção (os verticais medem em x) ou, sem eles, os alinhamentos dos centros dos pilares
        ori_eixo = "Vertical" if k == 0 else "Horizontal"
        alinhados = sorted((x for x in eixos if orientacao_do_eixo(x) == ori_eixo), key=lambda x: x.pontos[0][k])
        de_eixos = len(alinhados) >= 2
        if de_eixos:
            refs = []
            for x in alinhados:
                j = 0 if x.pontos[0][outro] <= x.pontos[1][outro] else 1      # a ponta do lado da linha de cota
                refs.append((x.pontos[j][k], f"{x.id}|n2x{j}", tuple(x.pontos[j])))
        else:
            centros = []
            for ident, anel in pilares:
                chave = f"{ident}|n{len(anel)}c"
                if chave in mapa:
                    centros.append((mapa[chave][k], chave, mapa[chave]))
            # um por alinhamento: o mais perto da linha de cota
            refs = [min(g, key=lambda t: t[2][outro]) for g in _alinhamentos(centros)]
        if "Faces dos pilares" in especies and pilares:
            # os pilares vistos da linha de cota (D-1123); as faces deles e, no pilar fora do eixo de locação, o eixo
            # também (a cota da face ao eixo, que loca o pilar excêntrico)
            faces = []
            for ident, anel in _da_fileira_de_fora(pilares, k, outro):
                n = len(anel)
                for alvo in (min, max):
                    c = alvo(q[k] for q in anel)
                    i = min((i for i, q in enumerate(anel) if abs(q[k] - c) <= TOL_COORDENADA),
                            key=lambda i: anel[i][outro])          # o vértice mais perto da linha de cota
                    faces.append((c, 0, f"{ident}|n{n}v{i}", anel[i]))
                centro = mapa.get(f"{ident}|n{n}c")
                if de_eixos and centro is not None:
                    e = min(refs, key=lambda r: abs(r[0] - centro[k]))
                    a, b = min(q[k] for q in anel), max(q[k] for q in anel)
                    perto = a - TOL_ALINHAMENTO <= e[0] <= b + TOL_ALINHAMENTO
                    if perto and abs(e[0] - centro[k]) > TOL_ALINHAMENTO:
                        faces.append((e[0], 1, e[1], e[2]))
            faces.sort(key=lambda t: (t[0], t[1]))
            linhas.append(("faces", _cadeia([(c, a, q) for c, _o, a, q in faces]), False))

        if len(refs) >= 2:
            if "Eixos dos pilares" in especies:
                linhas.append(("eixos", [(a1, q1, a2, q2) for (_c1, a1, q1), (_c2, a2, q2) in zip(refs, refs[1:])],
                               False))
            if "Acumulada" in especies:
                linhas.append(("acumulada", [(refs[0][1], refs[0][2], a, q) for _c, a, q in refs[1:]], True))

        if "Total" in especies:
            # vértices dos pilares ("n4v0") e das faixas das vigas ("n2f0v1"); fora: centros, eixos, aberturas
            extremos = [(q[k], a, q) for a, q in mapa.items() if _VERTICE.fullmatch(a.rsplit("|", 1)[-1])]
            if extremos:
                lo = min(extremos, key=lambda t: (t[0], t[2][outro]))
                hi = min((t for t in extremos if abs(t[0] - max(e[0] for e in extremos)) <= TOL_COORDENADA),
                         key=lambda t: t[2][outro])
                if hi[0] - lo[0] > TOL_COORDENADA:
                    linhas.append(("total", [(lo[1], lo[2], hi[1], hi[2])], False))

        nivel = 0
        for especie, elos, acum in linhas:
            if not elos:
                continue
            pos = base - (afastamento_mm + nivel * passo_mm) * metros_por_mm
            nivel += 1
            for a1, q1, a2, q2 in elos:
                meio = (q1[k] + q2[k]) / 2
                linha = (meio, pos) if k == 0 else (pos, meio)
                saida.append(CotaAuto(_chave(especie, ori, a1, a2), (tuple(q1), tuple(q2), linha), ori, (a1, a2),
                                      acum, "" if acum else f"auto|{especie}|{ori}"))

        if "Aberturas" in especies:
            vazios = [(ab.contorno, f"{ab.id}|n{len(ab.contorno)}a{{}}")
                      for ab in getattr(pavimento, "aberturas", None) or ()]
            vazios += [(furo, f"{laje.id}|n{len(furo)}h{j}v{{}}") for laje in pavimento.lajes
                       for j, furo in enumerate(getattr(laje, "furos", None) or ())]
            for contorno, molde in vazios:             # shafts, furos em laje e furos do contorno das lajes
                if len(contorno) < 3:
                    continue
                pts = [(float(x), float(y)) for x, y in contorno]
                c_min, c_max = min(q[k] for q in pts), max(q[k] for q in pts)
                i1 = min((i for i, q in enumerate(pts) if abs(q[k] - c_min) <= TOL_COORDENADA), key=lambda i: pts[i][outro])
                i2 = min((i for i, q in enumerate(pts) if abs(q[k] - c_max) <= TOL_COORDENADA), key=lambda i: pts[i][outro])
                lado = min(q[outro] for q in pts) - AFASTAMENTO_ABERTURA_MM * metros_por_mm
                meio = (c_min + c_max) / 2
                linha = (meio, lado) if k == 0 else (lado, meio)
                a1, a2 = molde.format(i1), molde.format(i2)
                saida.append(CotaAuto(_chave("abertura", ori, a1, a2), (pts[i1], pts[i2], linha), ori, (a1, a2)))
    if "Vigas internas" in especies:
        saida += _vigas_internas(mapa)
    return saida


def _no_lado(mapa, prefixo: str, lado: int, k: int, pos: float) -> str:
    """A âncora do ponto do lado `lado` da faixa (1/4, 1/3, 2/3 ou 3/4) que está na coordenada `pos`."""
    for j in range(1, len(ct.FRACOES_LADO) + 1):
        chave = f"{prefixo}s{lado}{j}"
        if chave in mapa and abs(mapa[chave][k] - pos) <= TOL_ORTOGONAL:
            return chave
    return ""


def _vizinhas(trechos, ident, k, pos, f0, f1):
    """(anterior, seguinte): os trechos paralelos que passam pela posição `pos` logo antes de f0 e logo depois de f1."""
    paralelas = [t for t in trechos if t[2] == k and t[0] != ident and t[4] < pos < t[5]]
    antes = max((t for t in paralelas if t[7] <= f0 + TOL_ORTOGONAL), key=lambda t: t[7], default=None)
    depois = min((t for t in paralelas if t[6] >= f1 - TOL_ORTOGONAL), key=lambda t: t[6], default=None)
    return antes, depois


def _vigas_internas(mapa) -> list[CotaAuto]:
    """Item 6 da docstring do módulo. Trechos com a faixa de 4 lados e eixo paralelo a x ou a y."""
    trechos = []          # (viga_id, prefixo da âncora, k ao longo, outro (de través), ini, fim, face_min, face_max, âncoras)
    for chave in mapa:
        ident, resto = chave.split("|", 1)
        if not resto.endswith("m0") or "f" not in resto:
            continue
        prefixo = chave[:-2]                                    # "<id>|n<N>f<i>"
        vs = [mapa.get(f"{prefixo}v{k}") for k in range(4)]
        if any(v is None for v in vs) or f"{prefixo}v4" in mapa:
            continue
        n_vig, i_tr = resto.split("f", 1)[0], int(resto.split("f", 1)[1][:-2])
        e0, e1 = mapa.get(f"{ident}|{n_vig}e{i_tr}"), mapa.get(f"{ident}|{n_vig}e{i_tr + 1}")
        if e0 is None or e1 is None:
            continue
        direcoes = [(0, 1)] if abs(e1[1] - e0[1]) <= TOL_ORTOGONAL else [(1, 0)] if abs(e1[0] - e0[0]) <= TOL_ORTOGONAL \
            else []
        for k, outro in direcoes:                               # k: direção do trecho
            faces = sorted({round(v[outro], 6) for v in vs})
            if len(faces) != 2:
                continue
            ms = {j: mapa[f"{prefixo}m{j}"] for j in range(4)}
            lados = [j for j, m in ms.items() if min(abs(m[outro] - f) for f in faces) <= TOL_ORTOGONAL
                     and abs(ms[j][outro] - ms[(j + 2) % 4][outro]) > TOL_ORTOGONAL]
            if len(lados) != 2:
                continue
            j_min = min(lados, key=lambda j: ms[j][outro])
            j_max = max(lados, key=lambda j: ms[j][outro])
            ini, fim = min(v[k] for v in vs), max(v[k] for v in vs)
            trechos.append((ident, prefixo, k, outro, ini, fim, faces[0], faces[1], (j_min, j_max), ms))
    saida = []
    for ident, prefixo, k, outro, ini, fim, f0, f1, (j_min, j_max), ms in trechos:
        # a 1/4 (trecho em x) ou a 1/3 (em y) do trecho: fora do título da laje, no meio, e as cadeias das duas direções
        # se cruzam longe dos textos (D-1124)
        pos = ini + (fim - ini) * (0.25 if k == 0 else 1 / 3)
        antes, depois = _vizinhas(trechos, ident, k, pos, f0, f1)
        if antes is None or depois is None:
            continue                                            # viga do contorno: as cotas de fora já dão
        borda = None in _vizinhas(trechos, depois[0], k, pos, depois[6], depois[7])[1:]
        ori = "horizontal" if outro == 0 else "vertical"

        def ponto(c):
            return (c, pos) if outro == 0 else (pos, c)
        a_min, a_max = _no_lado(mapa, prefixo, j_min, k, pos), _no_lado(mapa, prefixo, j_max, k, pos)
        if not a_min or not a_max:
            continue
        q_min, q_max = mapa[a_min], mapa[a_max]
        elos = [("", ponto(antes[7]), a_min, q_min, f"vao|{antes[0]}"), (a_min, q_min, a_max, q_max, "largura")]
        if borda:
            elos.append((a_max, q_max, "", ponto(depois[6]), f"vao|{depois[0]}"))
        for a1, q1, a2, q2, nome in elos:
            meio = (q1[outro] + q2[outro]) / 2
            saida.append(CotaAuto(f"viga|{ori}|{prefixo}|{nome}",
                                  (tuple(q1), tuple(q2), ponto(meio)), ori, (a1, a2),
                                  cadeia=f"auto|viga|{prefixo}"))
    return saida


# --- comando ---------------------------------------------------------------------------------------------------------
def _desenho(c: CotaAuto, nome: str):
    from estructo.modelo.elementos import DesenhoPlanta
    extra = {"modo_cota": "acumulada"} if c.acumulada else {"cadeia": c.cadeia}
    return DesenhoPlanta("Cota linear", nome, pontos=list(c.pontos), estilo="planta", orientacao=c.orientacao,
                         ancoras=list(c.ancoras), cota_auto=c.chave, **extra)


def registro_da_planta(edificio, pavimento_id: str):
    return next((c for c in getattr(edificio, "cotagens", None) or () if c.pavimento_id == pavimento_id), None)


def cotar(edificio, pavimento_ids, metros_por_mm: float, especies=ESPECIES, afastamento_mm: float = 12.0,
          passo_mm: float = 7.0):
    """«cotar_automaticamente»: (re)faz as cotas automáticas das plantas. Mantém as travadas, não devolve as apagadas,
    tira as que o modelo não tem mais; as que mudaram de lugar saem e entram de novo (a chave é a mesma). Um Ctrl+Z
    desfaz o comando inteiro."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    from estructo.modelo.elementos import CotagemPlanta
    criados, apagados = [], []
    for pav_id in pavimento_ids:
        pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
        if pav is None:
            raise ComandoRecusado("planta inexistente")
        reg = registro_da_planta(edificio, pav.id)
        if reg is None:
            reg = CotagemPlanta(pavimento_id=pav.id)
            criados.append(Entrada(reg.id, "CotagemPlanta", "", len(edificio.cotagens) + sum(
                1 for e in criados if e.tipo == "CotagemPlanta"), reg))
        lembradas = set(reg.apagadas)
        existentes = {d.cota_auto: d for d in pav.desenhos if d.cota_auto}
        desejadas = {c.chave: c for c in cotas_da_planta(edificio, pav, metros_por_mm, especies, afastamento_mm,
                                                         passo_mm)}
        sair = []
        for chave, d in existentes.items():
            if d.cota_travada:
                continue
            c = desejadas.get(chave)
            if c is None or [tuple(q) for q in d.pontos] != list(c.pontos) or list(d.ancoras) != list(c.ancoras):
                sair.append(d)
        usados = {d.nome for d in pav.desenhos if d not in sair}
        n, indice = 1, len(pav.desenhos) - len(sair)
        for chave, c in desejadas.items():
            if chave in lembradas or (chave in existentes and existentes[chave] not in sair):
                continue
            while f"{PREFIXO_COTA}{n}" in usados:
                n += 1
            usados.add(f"{PREFIXO_COTA}{n}")
            d = _desenho(c, f"{PREFIXO_COTA}{n}")
            criados.append(Entrada(d.id, "DesenhoPlanta", pav.id, indice, d))
            indice += 1
        apagados += [Entrada(d.id, "DesenhoPlanta", pav.id, pav.desenhos.index(d), d) for d in sair]
    return Diferenca(DESCRICAO, edificio.id, criados=tuple(criados), apagados=tuple(apagados))


# --- trava e lembrança (chamada pelo Historico na mesma diferença) ---------------------------------------------------
def _editada(antes, depois, so_desenho: bool) -> bool:
    """A cota foi mexida pelo usuário. Comando só de anotação: qualquer campo da trava. Comando que mexe no modelo
    (mover a cota junto com o pilar, soltar as cotas de uma viga apagada): só a posição da linha, o texto ou o modo;
    a âncora e os pontos medidos que mudam por causa do modelo não travam."""
    if so_desenho:
        return any(getattr(antes, c) != getattr(depois, c) for c in CAMPOS_DA_TRAVA)
    k = ct.MEDIDOS_COTA.get(depois.tipo, 2)
    linha = [tuple(q) for q in antes.pontos[k:]] != [tuple(q) for q in depois.pontos[k:]]
    return linha or any(getattr(antes, c) != getattr(depois, c) for c in ("texto", "orientacao", "modo_cota"))


def completar_diferenca(edificio, dif):
    """O edifício já está com `dif` aplicada. Cota automática alterada pelo usuário (pontos, texto, orientação, âncoras)
    passa a travada; cota automática apagada fora do «Cotar automaticamente» fica lembrada no registro da planta (o
    registro nasce na mesma diferença se a planta ainda não tem)."""
    from estructo.modelo.comandos import Diferenca, Entrada
    from estructo.modelo.elementos import CotagemPlanta
    from estructo.modelo.comandos import so_anotacao
    if dif.descricao.startswith(DESCRICAO):
        return dif
    so_desenho = so_anotacao(dif)
    alterados = list(dif.alterados)
    criados = list(dif.criados)
    mudou = False
    for k, e in enumerate(alterados):
        d = e.depois
        if e.tipo != "DesenhoPlanta" or not getattr(d, "cota_auto", "") or d.cota_travada:
            continue
        if not _editada(e.antes, d, so_desenho):
            continue
        obj = next((x for p in edificio.pavimentos if p.id == e.pavimento_id for x in p.desenhos if x.id == e.id), None)
        if obj is None:
            continue
        obj.cota_travada = True
        alterados[k] = Entrada(e.id, e.tipo, e.pavimento_id, antes=e.antes, depois=copy.deepcopy(obj))
        mudou = True
    recriadas = {getattr(e.objeto, "cota_auto", "") for e in dif.criados if e.tipo == "DesenhoPlanta"}
    trocadas = {getattr(e.objeto, "cota_auto", "") for e in dif.apagados if e.tipo == "DesenhoPlanta"}
    for e in dif.criados:          # cópia (copiar, matriz, colar) de cota automática é cota comum do usuário
        chave = getattr(e.objeto, "cota_auto", "") if e.tipo == "DesenhoPlanta" else ""
        if chave and chave not in trocadas:
            e.objeto.cota_auto, e.objeto.cota_travada = "", False
            mudou = True
    novas: dict[str, list[str]] = {}
    for e in dif.apagados:
        chave = getattr(e.objeto, "cota_auto", "") if e.tipo == "DesenhoPlanta" else ""
        if chave and chave not in recriadas:
            novas.setdefault(e.pavimento_id, []).append(chave)
    posicao = {e.id: i for i, e in enumerate(alterados)}
    for pav_id, chaves in novas.items():
        reg = registro_da_planta(edificio, pav_id)
        if reg is None:
            reg = CotagemPlanta(pavimento_id=pav_id, apagadas=sorted(set(chaves)))
            edificio.cotagens.append(reg)
            criados.append(Entrada(reg.id, "CotagemPlanta", "", len(edificio.cotagens) - 1, reg))
        else:
            antes = alterados[posicao[reg.id]].antes if reg.id in posicao else copy.deepcopy(reg)
            reg.apagadas = sorted(set(reg.apagadas) | set(chaves))      # setattr: o rollback guarda o valor
            entrada = Entrada(reg.id, "CotagemPlanta", "", antes=antes, depois=copy.deepcopy(reg))
            if reg.id in posicao:
                alterados[posicao[reg.id]] = entrada
            else:
                posicao[reg.id] = len(alterados)
                alterados.append(entrada)
        mudou = True
    if not mudou:
        return dif
    return Diferenca(dif.descricao, dif.edificio_id, criados=tuple(criados), alterados=tuple(alterados),
                     apagados=dif.apagados)
