"""IFC.2: as paredes de contenção do IFC viram muros de arrimo em L do Estructo. Sem Qt.

A parede é de contenção quando o arquivo diz (`edificio_ifc_leitura._CONTENCAO`) ou quando o corpo dela tem a base do muro (D-4593); as outras seguem
como pilar-parede. A seção sai do corte vertical no meio do trecho mais comprido e a linha, do corte horizontal do fuste. O IFC não diz de que lado
está a terra: o programa supõe, e o aviso manda conferir (D-4594).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from estructo.bim import edificio_ifc_geometria as gm
from estructo.bim.edificio_ifc_leitura import (
    CONCRETO,
    CONTENCAO,
    FUNDACAO,
    LAJE,
    PAREDE,
    PILAR,
    VIGA,
    Peca,
)
from estructo.modelo import muros as mu

SALTO = 0.03                # m: a mudança de largura que separa o fuste da base
EMPILHA = 0.35              # m: a laje entre a contenção de um subsolo e a do outro
AO_LADO = 5.0               # m: a faixa de cada lado em que se procura o edifício
VOLUME = 0.03
SUPOSTO = "muros sem o lado da terra no arquivo: foi suposto pela forma da seção ou pelo lado oposto ao edifício; confira o lado do aterro"
SEM_LADO = "muros em que nem a seção nem o edifício mostram o lado da terra; informe o lado do aterro"
SEM_BASE = "muros sem base reconhecida no arquivo, com a base de pré-dimensionamento; dimensione ou informe a fundação deles"
DIFERENTE = "muros com mais de 3 % de diferença de volume para o arquivo; confira a seção e a altura"
TOPO_VARIA = "muros com o topo inclinado ou em degraus no arquivo, lançados com a altura maior em todo o comprimento; divida o muro se precisar"
BASE_INCLINADA = "muros com a base de topo inclinado ou com mísula, lançados com a altura média dela"
EM_DEGRAU = "muros em que o fuste muda de espessura de uma vez, lançados com as espessuras do pé e do topo, sem o capeamento nem o console; confira"
DE_DENTRO = "paredes de dentro do edifício com a base no mesmo corpo, lançadas como pilar-parede, sem a base; lance a fundação delas"
TALVEZ = "paredes de borda no nível mais baixo, lançadas como pilar-parede; se seguram terra, troque por muro"


@dataclass
class Secao:
    """Na vertical do muro: as faces (v, para a esquerda da linha) e as cotas."""
    topo: tuple[float, float]                 # as faces do fuste em cima
    pe: tuple[float, float]                   # e no pé
    z0: float                                 # o fundo, com o dente
    z1: float
    base: tuple[float, float] | None = None   # as bordas da base
    z_base: float = 0.0                       # o topo da base
    fundo_da_base: float = 0.0
    dente: tuple[float, float] | None = None
    inclinada: bool = False                   # a base tem a face de cima inclinada ou mísula
    em_degrau: bool = False                   # o fuste muda de espessura de repente
    inicio_do_fuste: float = 0.0
    area_do_fuste: float = 0.0                # m², no corte


def _faces(secao, z: float):
    """(v0, v1) da seção na cota z; None no vão."""
    x0, _z0, x1, _z1 = secao.bounds
    fio = secao.intersection(LineString([(x0 - 1, z), (x1 + 1, z)]))
    return (fio.bounds[0], fio.bounds[2]) if not fio.is_empty and fio.length > 1e-4 else None


def ler_secao(corte) -> Secao | None:
    """O fuste, a base e o dente. Só é base o que tem mais de duas vezes e meia a espessura do fuste: o engrossamento do fuste não é (G3)."""
    corte = gm.limpo(corte)
    if corte.is_empty:
        return None
    _x0, z0, _x1, z1 = corte.bounds
    largura = lambda f: f[1] - f[0]
    amostras = [largura(f) for k in range(60) if (f := _faces(corte, z0 + (k + 0.5) / 60 * (z1 - z0))) is not None]
    fuste, maior = float(np.median(amostras)), max(amostras)
    cotas = sorted({round(z, 4) for q in gm._poligonos(corte) for _v, z in q.exterior.coords})
    cotas = [z for k, z in enumerate(cotas) if k == 0 or z - cotas[k - 1] > 2e-3]
    faixas = []                                                  # (cota de baixo, de cima, faces embaixo, faces em cima), de baixo para cima
    for baixo, alto in itertools.pairwise(cotas):
        folga = min(1e-3, (alto - baixo) / 4)
        embaixo, em_cima = _faces(corte, baixo + folga), _faces(corte, alto - folga)
        if embaixo is not None and em_cima is not None:          # None: o vão da laje entre dois subsolos
            faixas.append((baixo, alto, embaixo, em_cima))
    if not faixas:
        return None
    s = Secao(faixas[-1][3], faixas[0][2], z0, z1)
    k = 0
    if maior > 2.5 * fuste and maior - fuste > 0.30:
        while k < len(faixas) and largura(faixas[k][2]) < maior - SALTO:
            k += 1                                               # o dente
        if k == len(faixas):
            return None
        if k:
            s.dente = faixas[0][2]
        s.fundo_da_base, s.base = faixas[k][0], faixas[k][2]
        area, meio = 0.0, fuste + 0.5 * (maior - fuste)
        while k < len(faixas):                                   # a base de altura constante, a parte inclinada e a mísula
            baixo, alto, embaixo, em_cima = faixas[k]
            if largura(em_cima) < meio and (largura(embaixo) - largura(em_cima)) < 0.5 * (alto - baixo):
                break
            s.inclinada |= largura(embaixo) - largura(em_cima) > SALTO
            area += (alto - baixo) * (largura(embaixo) + largura(em_cima)) / 2
            k += 1
        if k == len(faixas):
            return None
        s.z_base = s.fundo_da_base + area / largura(s.base)      # a altura média, com o mesmo volume
        s.inicio_do_fuste = faixas[k][0]
        s.pe = faixas[k][2]
    else:
        s.inicio_do_fuste = z0
    do_fuste = faixas[k:]
    s.em_degrau = any(abs(largura(a[3]) - largura(b[2])) > SALTO for a, b in itertools.pairwise(do_fuste))
    no_pe = do_fuste[0][2]
    if s.em_degrau or largura(s.topo) > largura(no_pe) + SALTO:  # o capeamento e o console do topo não são a espessura do fuste
        s.em_degrau = True
        s.topo = next((c for _b, _a, _e, c in reversed(do_fuste) if largura(c) <= largura(no_pe) + SALTO), no_pe)
    s.area_do_fuste = sum((alto - baixo) * (largura(e) + largura(c)) / 2 for baixo, alto, e, c in do_fuste)
    return s


def _eixo(area) -> tuple[list, float] | None:
    """(polilinha do meio, espessura) do corte horizontal do fuste."""
    if any(Polygon(q).area > 0.05 for q in area.interiors):
        return None                                              # o muro que dá a volta toda
    p = Polygon(area.exterior)
    _c, ang, b, h = gm._retangulo_minimo(p)
    if p.area < 0.97 * b * h:
        return gm.eixo_do_contorno(p)
    (cx, cy), u, L = _c, (math.cos(ang), math.sin(ang)) if b >= h else (-math.sin(ang), math.cos(ang)), max(b, h) / 2
    return [(cx - u[0] * L, cy - u[1] * L), (cx + u[0] * L, cy + u[1] * L)], min(b, h)


def _corte_no_meio(pecas: list[Peca], eixo):
    """(seção, direção, v do eixo) no meio do trecho mais comprido; v cresce para a esquerda."""
    a, b = max(itertools.pairwise(eixo), key=lambda s: math.dist(*s))
    L = math.dist(a, b)
    u = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    s = (a[0] + b[0]) / 2 * u[0] + (a[1] + b[1]) / 2 * u[1]
    cortes = []
    for p in pecas:
        v = np.asarray(p.vertices, float)
        cortes.append(gm.corte(np.c_[v[:, 0] * u[0] + v[:, 1] * u[1], -v[:, 0] * u[1] + v[:, 1] * u[0], v[:, 2]], p.triangulos, 0, s + 1e-4))
    corte = cortes[0]
    for c in cortes[1:]:                                         # a sapata encostada embaixo do fuste, sem fresta
        corte = gm.limpo(unary_union([corte, c]).buffer(1e-3, join_style="mitre").buffer(-1e-3, join_style="mitre"))
    return corte, u, -a[0] * u[1] + a[1] * u[0]


def _planta_do_fuste(p: Peca) -> tuple[list, float] | None:
    """(polilinha do meio, espessura) do fuste, pelo corte horizontal mais comprido: o de cima pode pegar só a ponta do topo inclinado, e os do meio,
    a janela; o de baixo pode cair na base, que é muito mais larga."""
    z0, z1 = p.z
    achados = []
    for f in (0.97, 0.85, 0.7, 0.55, 0.4, 0.25, 0.12, 0.03):
        partes = gm._poligonos(gm.limpo(gm.corte(p.vertices, p.triangulos, 2, z0 + f * (z1 - z0))))
        if not partes:
            continue
        if len(partes) > 1:                                      # os dois lados da abertura, na mesma reta
            casco = unary_union(partes).minimum_rotated_rectangle
            lado = lambda q: min(gm._retangulo_minimo(q)[2:])
            if lado(casco) > 1.1 * max(lado(q) for q in partes):
                continue
            partes = [casco]
        if (achado := _eixo(partes[0])) is not None:
            achados.append((*achado, LineString(achado[0]).length))
    if not achados:
        return None
    fino = float(np.median([t for _e, t, _c in achados]))
    eixo, t, _c = max((a for a in achados if a[1] < 2.0 * fino), key=lambda a: round(a[2], 2))
    return eixo, t


def tem_base(p: Peca) -> bool:
    """Se o corpo da parede tem a base do muro: um fuste com pelo menos 1 m em cima de uma base em L ou em T invertido."""
    (x0, y0), (x1, y1) = p.vertices[:, :2].min(0), p.vertices[:, :2].max(0)
    z0, z1 = p.z
    if z1 - z0 < 1.0 or gm.volume(p.vertices, p.triangulos) > 0.95 * (x1 - x0) * (y1 - y0) * (z1 - z0) or (achado := _planta_do_fuste(p)) is None:
        return False
    s = ler_secao(_corte_no_meio([p], achado[0])[0])
    return s is not None and s.base is not None and s.z1 - s.inicio_do_fuste > 1.0 and s.z_base - s.fundo_da_base > 0.10


def preparar(m) -> None:
    for p in [p for p in m.do_papel(PAREDE) if tem_base(p)]:                                           # a parede de dentro, com a sapata corrida no mesmo corpo, não segura terra
        fuste = Point(_planta_do_centro(p))
        casco = _casco(m, p)
        if casco.is_empty or not casco.buffer(-1.0).contains(fuste):
            m.outro_papel[p.guid] = CONTENCAO
        else:
            m.relatorio.diferentes[DE_DENTRO].append(p.nome or "parede")


def _planta_do_centro(p: Peca) -> tuple[float, float]:
    """O centro do fuste na planta, sem a base."""
    achado = _planta_do_fuste(p)
    q = LineString(achado[0]).interpolate(0.5, normalized=True) if achado else Point(p.vertices[:, :2].mean(0))
    return q.x, q.y


def _casco(m, menos: Peca | None = None) -> Polygon:
    caixas = [box(*p.vertices[:, :2].min(0), *p.vertices[:, :2].max(0)) for p in m.do_papel(PILAR, VIGA, LAJE, PAREDE) if p is not menos]
    return unary_union(caixas).convex_hull


def _pilhas(pecas: list[Peca]) -> list[list[Peca]]:
    """A contenção de cada subsolo em cima da de baixo, do mesmo comprimento: um muro só."""
    saida: list[list[Peca]] = []
    sombra = {p.guid: gm.projecao(p.vertices, p.triangulos) for p in pecas}
    for p in sorted(pecas, key=lambda p: p.z):
        s = sombra[p.guid]
        dona = next((g for g in saida if -0.02 <= p.z[0] - g[-1].z[1] <= EMPILHA and sombra[g[-1].guid].intersection(s).area > 0.6 * max(s.area, sombra[g[-1].guid].area)), None)
        if dona is None:
            saida.append([p])
        else:
            dona.append(p)
    return saida


def criar(m) -> None:
    from estructo.bim.edificio_ifc_montagem import _natural, _nomes
    pilhas = sorted(_pilhas(m.do_papel(CONTENCAO)), key=lambda g: (_natural(g[0].nome), g[0].numero, g[0].guid))
    for pecas, (nome, _t) in zip(pilhas, _nomes([(g[0].nome, g[0].numero) for g in pilhas], "M")):
        motivo = _muro(m, pecas, nome)
        if motivo:
            for p in pecas:
                m.relatorio.deixar(p, motivo)
    _talvez_contencao(m)


def _sapata_corrida(m, pecas: list[Peca], eixo) -> Peca | None:
    """A sapata embaixo do muro todo, sem pilar em cima dela."""
    linha = LineString(eixo)
    for f in m.do_papel(FUNDACAO):
        if abs(f.z[1] - pecas[0].z[0]) > 0.10:
            continue
        area = gm.projecao(f.vertices, f.triangulos)
        if linha.intersection(area).length > 0.7 * linha.length and not any(area.contains(Point(q.vertices[:, :2].mean(0))) for q in m.do_papel(PILAR)):
            return f
    return None


def _muro(m, pecas: list[Peca], nome: str) -> str:
    plantas = [_planta_do_fuste(p) for p in pecas]
    if None in plantas:
        return "muro que dá a volta toda, curvo ou com uma planta que não é uma linha só: lance pelo comando Muro"
    achado = max(plantas, key=lambda a: LineString(a[0]).length)
    eixo, _t = achado
    corpo = list(pecas)
    corte, u, v_eixo = _corte_no_meio(corpo, eixo)
    s = ler_secao(corte)
    if s is not None and s.base is None and (sapata := _sapata_corrida(m, pecas, eixo)) is not None:
        corpo.append(sapata)
        s = ler_secao(_corte_no_meio(corpo, eixo)[0])
    if s is None:
        return "muro sem seção no meio do comprimento"
    lado, suposto = _lado_da_terra(m, s, eixo, u, corpo)
    z1 = max(p.z[1] for p in pecas)
    topos = [_topo_em(pecas, q) for q in (eixo[0], eixo[-1])]
    if max(z1 - s.z1, *(z1 - z for z in topos)) > 0.02:          # o topo inclinado ou em degraus: o muro entra com a altura maior
        m.relatorio.diferentes[TOPO_VARIA].append(nome)
    vao, s.z1 = z1 - s.z1, z1
    muro = _com_medidas(s, lado, nome)
    suposta = s.base is None
    if suposta:
        m.relatorio.diferentes[SEM_BASE].append(nome)
    pav = min(m.e.pavimentos, key=lambda p: abs(p.cota - s.z1))
    muro.dfs = m.sem_zero(pav.cota - s.z1)
    livre = s.pe[0] if lado > 0 else s.pe[1]
    referencia = livre + lado * (muro.espessura_base if muro.tipologia == "L-EXT" else 0.0)
    muro.pontos = [(round(float(x), 4), round(float(y), 4)) for x, y in mu.paralela(eixo, referencia - v_eixo)]
    muro.lado_aterro = "Esquerdo" if lado > 0 else "Direito"
    if mu.problema_da_linha(muro):
        return "muro com uma linha que o programa não aceita: lance em mais de um muro"
    (m.relatorio.diferentes[SUPOSTO if suposto else SEM_LADO]).append(nome)
    do_arquivo = sum(gm.volume(p.vertices, p.triangulos) for p in corpo)
    L = LineString(eixo).length
    lancado = (s.area_do_fuste + vao * (s.topo[1] - s.topo[0])) * L if suposta else mu.volume(muro)
    if abs(lancado - do_arquivo) > VOLUME * do_arquivo:
        m.relatorio.diferentes[DIFERENTE].append(nome)
    if s.inclinada:
        m.relatorio.diferentes[BASE_INCLINADA].append(nome)
    if s.em_degrau:
        m.relatorio.diferentes[EM_DEGRAU].append(nome)
    if len(corpo) > len(pecas):
        m.outro_papel[corpo[-1].guid] = "base do muro"
    fck = next((p.fck for p in pecas if p.fck), None)
    if fck and fck != m.e.fck:
        muro.fck = fck
    m.relatorio.usar(*corpo)
    pav.muros.append(muro)
    t = muro.espessura_topo
    linha = LineString(mu.paralela(muro.pontos, mu.deslocamento_esquerda(muro, muro.ponta + t / 2)))
    m.muros_de.setdefault(pav.id, []).append((muro, linha, t))
    m.relatorio.criados[("Muro", CONCRETO)] += 1
    return ""


def _topo_em(pecas: list[Peca], ponto) -> float:
    """O topo do concreto perto da ponta do eixo."""
    v = np.concatenate([p.vertices for p in pecas])
    perto = v[np.hypot(v[:, 0] - ponto[0], v[:, 1] - ponto[1]) < 0.60]
    return float(perto[:, 2].max()) if len(perto) else float(v[:, 2].max())


def _com_medidas(s: Secao, lado: float, nome: str) -> mu.Muro:
    muro = mu.Muro(nome=nome)
    muro.espessura_topo = round(s.topo[1] - s.topo[0], 3)
    muro.espessura_base = max(muro.espessura_topo, round(s.pe[1] - s.pe[0], 3))
    if s.base is None:
        from estructo.fundacoes.muros.motor.predimensionamento import (
            proporcoes_iniciais,
        )
        q = proporcoes_iniciais(round(s.z1 - s.z0, 3))
        muro.altura_base, muro.ponta = q["h"], q["a"]
        muro.largura_base = max(q["B"], round(q["a"] + muro.espessura_base + 0.05, 3))
        muro.altura = round(s.z1 - s.z0 + q["h"], 3)
        return muro
    muro.altura, muro.altura_base = round(s.z1 - s.fundo_da_base, 3), round(s.z_base - s.fundo_da_base, 3)
    frente, tras = (s.pe[0] - s.base[0], s.base[1] - s.pe[1]) if lado > 0 else (s.base[1] - s.pe[1], s.pe[0] - s.base[0])
    muro.largura_base = round(s.base[1] - s.base[0], 3)
    if tras < 0.02:
        muro.tipologia, muro.ponta = "L-EXT", round(muro.largura_base - muro.espessura_base, 3)
    else:
        muro.ponta = max(0.0, round(frente, 3))
    if s.dente is not None:
        a, b = s.dente
        muro.dente, muro.dente_largura, muro.dente_altura = True, round(b - a, 3), round(s.fundo_da_base - s.z0, 3)
        muro.dente_posicao = max(0.0, round(a - s.base[0] if lado > 0 else s.base[1] - b, 3))
    return muro


def _lado_da_terra(m, s: Secao, eixo, u, corpo) -> tuple[float, bool]:
    """(+1 a terra à esquerda da linha, −1 à direita; se há de onde supor). Pela ordem: a face inclinada do fuste, que é a da terra na convenção
    do programa; o lado oposto ao do edifício; o lado comprido da base."""
    inclina = [abs(s.topo[k] - s.pe[k]) > 0.01 for k in (0, 1)]
    if inclina[0] != inclina[1]:
        return (-1.0 if inclina[0] else 1.0), True
    esquerda, direita = _edificio_ao_lado(m, eixo, corpo)
    if max(esquerda, direita) > 3.0 * min(esquerda, direita) + 0.05:
        return (-1.0 if esquerda > direita else 1.0), True
    if s.base is not None:
        a, b = s.pe[0] - s.base[0], s.base[1] - s.pe[1]
        if abs(a - b) > 0.05:
            return (1.0 if b > a else -1.0), True
    return 1.0, False


def _edificio_ao_lado(m, eixo, corpo) -> tuple[float, float]:
    """O volume de concreto do edifício a até 5 m da linha, à esquerda e à direita."""
    lados = []
    for s in (AO_LADO / 2, -AO_LADO / 2):
        faixas = []
        for a, b in itertools.pairwise(eixo):
            L = math.dist(a, b)
            n = np.array([-(b[1] - a[1]), b[0] - a[0]]) / L * s
            faixas.append(LineString([np.array(a) + n, np.array(b) + n]).buffer(AO_LADO / 2 - 0.30, cap_style="flat"))
        lados.append(unary_union(faixas))
    usados, total = {p.guid for p in corpo}, [0.0, 0.0]
    for p in m.do_papel(PILAR, VIGA, LAJE, FUNDACAO):
        if p.guid in usados or not any(box(*p.vertices[:, :2].min(0), *p.vertices[:, :2].max(0)).intersects(q) for q in lados):
            continue
        sombra = gm.projecao(p.vertices, p.triangulos)
        if sombra.area > 1e-6:
            altura = gm.volume(p.vertices, p.triangulos) / sombra.area
            for k, q in enumerate(lados):
                total[k] += altura * sombra.intersection(q).area
    return total[0], total[1]


def _talvez_contencao(m) -> None:
    """A parede comprida, no nível mais baixo e na borda do edifício, que ninguém disse que é de contenção: só o aviso."""
    paredes = [p for p in m.do_papel(PAREDE) if max(gm._retangulo_minimo(Polygon(gm.multi(gm.projecao(p.vertices, p.triangulos)).convex_hull))[2:]) >= 3.0]
    if not paredes or len(m.e.pavimentos) < 2:
        return
    casco = _casco(m)
    for p in paredes:
        if p.z[0] < m.e.pavimentos[0].cota + 0.5 and Point(p.vertices[:, :2].mean(0)).distance(casco.exterior) < 0.5:
            m.relatorio.diferentes[TALVEZ].append(p.nome or "parede")


def integrar(m) -> None:
    """O muro em que nada do edifício encosta é dimensionado sozinho."""
    for pav in m.e.pavimentos:
        for muro, linha, t in m.muros_de.get(pav.id, ()):
            perto = linha.buffer(t / 2 + 0.02)
            muro.integrado = any(perto.intersects(LineString(v.pontos)) and v.dfs - 0.05 <= muro.dfs <= v.dfs + v.h + 0.05 for v in pav.vigas if not v.nivel_auxiliar) \
                or any(perto.intersects(Polygon(x.contorno)) and x.rebaixo - 0.01 <= muro.dfs <= x.rebaixo + x.espessura + 0.01 for x in pav.lajes if not x.nivel_auxiliar and not x.rampa)
