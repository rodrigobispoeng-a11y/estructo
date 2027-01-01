"""IFC.1: o que só a peça pré-moldada tem: dente na ponta, capa, laje de painéis, consolo e cálice. Sem Qt."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace
from itertools import pairwise

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.bim import edificio_ifc_geometria as gm
from estructo.bim.edificio_ifc_leitura import (
    CALICE,
    CAPA_LAJE,
    CAPA_VIGA,
    CONCRETO,
    CONSOLO,
    LAJE,
)
from estructo.modelo import alveolares as al
from estructo.modelo import consolos as cs
from estructo.modelo import elementos as el

MILIMETRO = 1e-3
FRESTA = 0.0012                      # m
ALVEOLO_CONCRETO = 0.06              # m de concreto em cima e embaixo do alvéolo suposto (D-4591)
ALVEOLO_ENTRE = 0.04                 # m entre um alvéolo suposto e o outro


# --- vigas -----------------------------------------------------------------------------------------------------------------------
def dentes(v, trechos, corpo) -> None:
    """O trecho mais baixo na ponta, com o mesmo topo do corpo, é o dente."""
    for ponta, t in (("inicio", trechos[0]), ("fim", trechos[-1])):
        if t is corpo or t.altura > corpo.altura - 0.02 or abs(max(t.topo_a, t.topo_b) - max(corpo.topo_a, corpo.topo_b)) > 0.02:
            continue
        seguidos = [x for x in trechos if abs(x.altura - t.altura) < 0.01 and min(math.dist(x.a, t.a), math.dist(x.b, t.b)) < 0.6 * corpo.comprimento]
        comprimento = sum(x.comprimento for x in seguidos if (x is t) or math.dist(x.b, t.a) < 0.01 or math.dist(t.b, x.a) < 0.01)
        setattr(v, f"dente_{ponta}_c", round(float(comprimento), 3))
        setattr(v, f"dente_{ponta}_h", round(float(t.altura), 3))


def secao_da_peca(v, trechos, corpo) -> bool:
    """A seção I, T, L ou calha da peça, com as medidas do corte. False quando o corte não é nenhuma delas."""
    from estructo.geometria import secoes_pecas as sp
    from estructo.geometria.secoes import SecaoInvalida
    if gm.cheia(corpo) >= 0.995 or corpo.secao is None:
        return True
    partes = gm._poligonos(gm.limpo(corpo.secao))
    if len(partes) != 1 or partes[0].interiors:
        return False
    x0, y0, x1, _y1 = partes[0].bounds
    p = Polygon([(x - x0, y - y0) for x, y in partes[0].exterior.coords])
    b = x1 - x0
    niveis = sorted({round(y, 4) for _x, y in p.exterior.coords})
    cordas = [(a, c, _corda(p, a + 1e-4, b), _corda(p, c - 1e-4, b)) for a, c in pairwise(niveis) if c - a > 2e-3]
    if not cordas or not all(q and r for *_z, q, r in cordas):
        return False
    largura = lambda q: sum(f - i for i, f in q)
    if len(cordas[-1][3]) == 2:                                          # duas paredes em cima: calha
        fundo = next(a for a, _c, q, _r in cordas if len(q) == 2)
        medidas = {"forma": sp.CALHA, "alma": largura(cordas[-1][3]) / 2, "hi": fundo}
    else:
        alma = min(min(largura(q), largura(r)) for *_z, q, r in cordas)
        i0, i1 = next(q for *_z, q, r in cordas for q in (q, r) if abs(largura(q) - alma) < 1e-3)[0]
        topo, fundo = largura(cordas[-1][3]), largura(cordas[0][2])
        hs, ms = _mesa([(c - a, largura(r), largura(q)) for a, c, q, r in reversed(cordas)], topo, alma)
        hi, mi = _mesa([(c - a, largura(q), largura(r)) for a, c, q, r in cordas], fundo, alma)
        centrada = abs(i0 + i1 - b) < 0.006
        tem = topo > alma + 0.005, fundo > alma + 0.005
        forma = {(True, True): sp.I, (True, False): sp.T if centrada else sp.L, (False, True): sp.T_INVERTIDO if centrada else sp.L_INVERTIDO}.get(tem)
        if forma is None:
            return False
        medidas = {"forma": forma, "alma": alma, "lado": sp.DIREITA if b - i1 < i0 else sp.ESQUERDA}
        medidas |= {"bs": topo, "hs": hs, "ms": ms} if tem[0] else {}
        medidas |= {"bi": fundo, "hi": hi, "mi": mi} if tem[1] else {}
    medidas = {k: x if isinstance(x, str) else round(float(x), 3) for k, x in medidas.items()}
    secao = sp.SecaoPeca(**medidas)
    try:
        desenho = Polygon(sp.contorno(secao, v.b, v.h))
    except SecaoInvalida:
        return False
    if desenho.symmetric_difference(p).area > 0.02 * p.area:
        return False
    v.secao_peca = secao.forma
    for campo, x in medidas.items():
        if campo != "forma":
            setattr(v, f"peca_{campo}", x)
    if secao.forma == sp.I:                                              # os blocos maciços das pontas, com o dente dentro deles
        k = next(i for i, t in enumerate(trechos) if t is corpo)
        antes, depois = (sum(t.comprimento for t in q) for q in (trechos[:k], trechos[k + 1:]))
        if min(antes, depois) > 0.02 and abs(antes - depois) < 0.05:
            v.peca_macico = round(float((antes + depois) / 2), 3)
    return True


def volume_da_peca(v, comprimento: float) -> float:
    """O volume da peça lançada, com os blocos das pontas e sem o que o dente tira."""
    from estructo.geometria import secoes_pecas as sp
    secao = sp.da_viga(v)
    corpo, ponta = sp.contorno(secao, v.b, v.h), sp.contorno(secao, v.b, v.h, ponta=True)
    if secao.forma == sp.RETANGULAR or not v.peca_macico:
        ponta = corpo
    total = sp.area(corpo) * comprimento + (sp.area(ponta) - sp.area(corpo)) * 2 * v.peca_macico
    for c, h in ((v.dente_inicio_c, v.dente_inicio_h), (v.dente_fim_c, v.dente_fim_h)):
        if c and h:
            total -= c * (sp.area(ponta) - sp.area(sp.acima_de(ponta, v.h - h)))
    return total


def _corda(p: Polygon, y: float, b: float) -> list[tuple[float, float]]:
    """Os trechos da horizontal na altura y que ficam dentro da seção."""
    g = p.intersection(LineString([(-1.0, y), (b + 1.0, y)]))
    return sorted((x.bounds[0], x.bounds[2]) for x in getattr(g, "geoms", [g]) if x.length > 1e-4)


def _mesa(faixas, mesa: float, alma: float) -> tuple[float, float]:
    """(altura da mesa, altura da mísula), da ponta da seção para o meio. `faixas`: (altura, largura do lado da ponta, largura do outro lado)."""
    reta = misula = 0.0
    for altura, de, ate in faixas:
        if abs(de - alma) < 1e-3 and abs(ate - alma) < 1e-3:
            break
        if not misula and abs(de - mesa) < 1e-3 and abs(ate - mesa) < 1e-3:
            reta += altura
        else:
            misula += altura
    return reta, misula


def _sim(medidas: dict, chave: str) -> bool:
    return str(medidas.get(chave, "")).lower() == "sim"


def _capas_e_ligacoes(m) -> None:
    capas = [(p, gm.projecao(p.vertices, p.triangulos)) for p in m.do_papel(CAPA_VIGA)]
    usadas = set()
    for pav in m.e.pavimentos:
        for v in pav.vigas:
            reta = m.de_viga[v.id]
            if not reta.pecas[0].pre:
                continue
            medidas = reta.pecas[0].medidas
            if "Solidarizado" in medidas:
                v.capa_ligacao = el.LIGACAO_PRE[3 if _sim(medidas, "Solidarizar_na_montagem") else 1 if _sim(medidas, "Solidarizado") else 2]
            area = unary_union([gm.projecao(p.vertices, p.triangulos) for p in reta.pecas])
            topo = max(max(t.topo_a, t.topo_b) for t in reta.trechos)
            em_cima = [(k, p, a) for k, (p, a) in enumerate(capas) if k not in usadas and abs(p.z[0] - topo) < 0.02
                       and a.intersection(area).area > 0.5 * min(a.area, area.area)]
            if not em_cima:
                continue
            _k, p, a = max(em_cima, key=lambda x: x[2].intersection(area).area)
            usadas.update(x[0] for x in em_cima)
            m.relatorio.usar(*(x[1] for x in em_cima))
            _c, _ang, lado, outro = gm._retangulo_minimo(a)
            v.capa_h, largura = round(p.z[1] - p.z[0], 3), round(min(lado, outro), 3)
            if abs(largura - v.b) > 0.01:
                v.capa_b = largura
            v.dfs = m.sem_zero(pav.cota - p.z[1])
            m.relatorio.criados[("Capa de viga", CONCRETO)] += 1
    for k, (p, _a) in enumerate(capas):
        if k not in usadas:
            m.relatorio.deixar(p, "capa sem viga pré-moldada embaixo")


# --- lajes ------------------------------------------------------------------------------------------------------------------------
def montar(m) -> None:
    """As lajes: os painéis, a capa e as faixas concretadas de mesmo número são uma laje só."""
    _capas_e_ligacoes(m)
    grupos = defaultdict(list)
    for p in m.do_papel(LAJE, CAPA_LAJE):
        if p.papel == LAJE and p.pre and not p.medidas and m.lido.do_tqs:
            m.relatorio.deixar(p, "objeto 3D da laje, sem dados")
        elif p.pre or p.papel == CAPA_LAJE:
            grupos[(p.planta, p.numero) if m.lido.do_tqs else (p.planta, 0)].append(p)
    areas, paineis_de, faixas_de = defaultdict(list), {}, {}
    for grupo in grupos.values():
        for pecas in ([grupo] if m.lido.do_tqs else _encostados(grupo)):
            paineis = [p for p in pecas if p.papel == LAJE and (not m.lido.do_tqs or p.medidas.get("Secao") and not p.nome.startswith("L"))]
            capas = [p for p in pecas if p.papel == CAPA_LAJE]
            if not paineis and not capas:
                for p in pecas:
                    m.relatorio.deixar(p, "faixa concretada no local sem painel nem capa")
                continue
            sombras = [gm.projecao(p.vertices, p.triangulos).buffer(0.015, join_style="mitre") for p in (capas or paineis)]
            area = unary_union(sombras).buffer(-0.015, join_style="mitre")
            dona = max(capas or paineis, key=lambda p: p.medidas.get("Carga_distribuida") or 0.0)
            pav = m.nivel_de(dona, max(p.z[1] for p in pecas))
            lista = [dona, *[p for p in (*capas, *paineis) if p is not dona]]
            areas[pav.id].append((lista, area))
            paineis_de[id(dona)] = paineis, capas
            faixas_de[id(dona)] = [p for p in pecas if all(p is not x for x in lista) and gm.projecao(p.vertices, p.triangulos).distance(area) < 0.03]
    m.lajes(areas)
    for feitas in m.pecas_da_laje.values():
        for _laje, pecas in feitas:                          # a faixa concretada entre os painéis e a viga é parte da laje
            m.relatorio.usar(*faixas_de.get(id(pecas[0]), ()))
    _paineis(m, paineis_de)


def _encostados(pecas) -> list[list]:
    """Sem o número da laje no arquivo: os painéis da mesma direção e cota que se encostam."""
    chave = {}
    for p in pecas:
        _c, ang, b, h = gm._retangulo_minimo(gm.projecao(p.vertices, p.triangulos))
        chave[id(p)] = (round(math.degrees(ang + (math.pi / 2 if h > b else 0.0)) % 180.0), round(p.z[1], 2)) if p.papel == LAJE else None
    saida = []
    for k in {c for c in chave.values() if c is not None}:
        do_plano = [p for p in pecas if chave[id(p)] == k]
        for q in gm._poligonos(unary_union([gm.projecao(p.vertices, p.triangulos).buffer(0.02, join_style="mitre") for p in do_plano])):
            dentro = [p for p in do_plano if q.contains(Point(p.vertices[:, :2].mean(0)))]
            em_cima = [p for p in pecas if p.papel == CAPA_LAJE and abs(p.z[0] - k[1]) < 0.03 and q.contains(Point(p.vertices[:, :2].mean(0)))]
            if dentro:
                saida.append(dentro + em_cima)
    return saida


def _paineis(m, paineis_de: dict) -> None:
    from estructo.modelo import comandos as cm
    supostas: dict[str, al.SecaoPainel] = {}
    sem_furo, avulsas, sem_capa = set(), [], 0
    lidas: dict = {}
    for pav in m.e.pavimentos:
        for laje, pecas in m.pecas_da_laje.get(pav.id, ()):
            paineis, capas = paineis_de.get(id(pecas[0]), ((), ()))
            if not paineis:
                continue
            painel = max(paineis, key=lambda p: np.ptp(p.vertices, axis=0).max())
            secao, lida = _secao(painel, supostas)
            if secao is None:
                avulsas.append(f"{pav.nome} {laje.nome}")
                continue
            if not lida:
                sem_furo.add(secao.nome)
            _c, ang, b, h = gm._retangulo_minimo(gm.projecao(painel.vertices, painel.triangulos))
            graus = round(math.degrees(ang + (math.pi / 2 if h > b else 0.0)) % 180.0, 3) % 180.0
            capa = round(max((p.z[1] for p in capas), default=painel.z[1]) - painel.z[1], 3)
            if 0.0 < capa < al.CAPA_MINIMA:
                m.relatorio.avisos.append(f"{pav.nome} {laje.nome}: capa de {capa * 100:.1f} cm no arquivo; lançada com 3 cm, a menor da NBR 9062")
                capa = al.CAPA_MINIMA
            capa = max(0.0, capa)
            sem_capa += capa == 0.0
            try:
                cm.aplicar(m.e, al.distribuir_nas_lajes(m.e, [laje.id], secao, capa, graus, _criterios(m, paineis, secao), lidas=lidas))
            except (cm.ComandoRecusado, ValueError) as erro:
                avulsas.append(f"{pav.nome} {laje.nome} ({erro})")
                continue
            feitos = len(laje.nervura.paineis)
            if feitos != len({p.guid for p in paineis}) and sum(x[1] is pecas for x in m.pecas_da_laje[pav.id]) == 1:
                m.relatorio.diferentes["lajes com outro número de painéis que o arquivo"].append(f"{pav.nome} {laje.nome} ({len(paineis)} no arquivo, {feitos} aqui)")
            m.relatorio.criados[("Laje de painéis", CONCRETO)] += 1
            m.relatorio.criados[("Laje", CONCRETO)] -= 1
    if sem_furo:
        m.relatorio.avisos.append(f"painéis {', '.join(sorted(sem_furo))}: o arquivo traz o painel cheio, sem os alvéolos; lançados alvéolos supostos, a "
                                  "trocar pela seção do fabricante")
    if avulsas:
        m.relatorio.avisos.append("lajes que ficaram maciças porque os painéis não couberam: " + "; ".join(avulsas[:12]))


def _criterios(m, paineis, secao) -> al.CriteriosPaineis:
    """Os do projeto. Sem painel cortado no arquivo, a sobra da largura é a faixa concretada no local, como lá."""
    from estructo.modelo.pre_moldado import _criterio
    c = al.CriteriosPaineis(**{campo: _criterio(chave, m.e, m.criterios) for campo, chave in al.CHAVES.items()})
    larguras = [min(gm._retangulo_minimo(gm.projecao(p.vertices, p.triangulos))[2:]) for p in paineis]
    return replace(c, faixa_maxima=secao.largura) if min(larguras) > secao.largura - 0.02 else c


def _secao(painel, supostas: dict):
    """(a seção do painel, se os alvéolos vieram do arquivo). D-4591: sem eles, alvéolos redondos com 6 cm de concreto em altura."""
    trechos = gm.trechos_da_viga(painel.vertices, painel.triangulos)
    if not trechos:
        return None, False
    t = max(trechos, key=lambda t: t.comprimento)
    nome = str(painel.medidas.get("Secao") or "").split("\\")[-1] or f"{t.altura * 100:.0f} × {t.largura * 100:.0f}"
    fabricante = str(painel.medidas.get("Secao") or "").split("\\")[0] if "\\" in str(painel.medidas.get("Secao") or "") else ""
    largura, altura = round(float(t.largura), 3), round(float(t.altura), 3)
    # o arquivo do TQS liga cada alvéolo ao fundo por uma fresta de 1 mm, para a seção caber numa poligonal só
    partes = gm._poligonos(t.secao.buffer(FRESTA, join_style="mitre").buffer(-FRESTA, join_style="mitre"))
    if len(partes) == 1 and len(partes[0].interiors) >= 2:
        q = partes[0]
        x0, y0, *_ = q.bounds
        anel = lambda r: [(round(x - x0, 5) + 0.0, round(y - y0, 5) + 0.0) for x, y in r.simplify(3e-4).coords[:-1]]
        s = al.SecaoPainel(nome, fabricante, anel(q.exterior), [anel(r) for r in q.interiors])
        if not al.problemas_da_secao(s):
            return s, True
    chave = f"{nome}|{largura}|{altura}"
    if chave not in supostas:
        furo = altura - ALVEOLO_CONCRETO
        quantos = int((largura - 0.04) / (furo + ALVEOLO_ENTRE)) if furo > 0.02 else 0
        supostas[chave] = al.secao_por_medidas(nome, largura, altura, quantos, furo, furo, fabricante) if quantos else None
    return supostas[chave], False


# --- consolos ---------------------------------------------------------------------------------------------------------------------
def consolos(m) -> None:
    familias: dict[tuple, cs.FamiliaConsolo] = {}
    usados: dict[str, set] = defaultdict(set)
    donos = {}                                              # no arquivo do TQS, o consolo tem o número do pilar ou da viga dele
    if m.lido.do_tqs:
        donos = {("pilar", x.peca.numero): i for i, pilha in m.lances_de.items() for x in pilha if x.peca.numero}
        donos |= {(q.planta, q.numero): i for i, reta in m.de_viga.items() for q in reta.pecas if q.numero}
    for p in m.do_papel(CONSOLO):
        pav = m.nivel_de(p, p.z[1])
        if p.planta not in m.planta_do_arquivo:
            acima = [q for q in m.e.pavimentos if q.cota > p.z[1] - 0.02]
            pav = acima[0] if acima else pav
        centro = tuple(float(x) for x in gm.projecao(p.vertices, p.triangulos).centroid.coords[0])
        alcance = float(np.ptp(p.vertices[:, :2], axis=0).max()) / 2 + 0.05
        onde = _hospedeiro(m, pav, p, centro, alcance, donos)
        lugar = None
        if onde is not None:
            provisoria = cs.FamiliaConsolo(nome="", b=0.02)
            c = cs.Consolo(familia_id=provisoria.id, **onde)
            m.e.familias_consolo.append(provisoria)
            lugar = cs.lugar(m.e, pav, c)
            m.e.familias_consolo.pop()
        if lugar is None:
            m.relatorio.deixar(p, "consolo sem pilar nem viga encostados")
            continue
        q = p.vertices[:, :2] - np.array(lugar.face)
        s, t = q @ np.array(lugar.direcao), q @ np.array([-lugar.direcao[1], lugar.direcao[0]])
        ponta = p.vertices[s > s.max() - MILIMETRO, 2]
        b, comprimento, h_ponta = (round(float(x), 3) for x in (np.ptp(t), s.max(), np.ptp(ponta)))
        h_misula = round(float(np.ptp(p.vertices[:, 2])) - h_ponta, 3)
        if min(b, comprimento, h_ponta) <= 0.02:
            m.relatorio.deixar(p, "consolo de forma não reconhecida")
            continue
        chave = b, comprimento, h_ponta, h_misula
        if chave not in familias:
            nome = str(p.medidas.get("Consolo") or "")
            nomes = {f.nome for f in familias.values()}
            nome = nome if nome and nome not in nomes else cs.nome_livre(nomes, f"{nome}-" if nome else "CS")
            familias[chave] = cs.FamiliaConsolo(nome=nome, b=b, comprimento=comprimento, h_ponta=h_ponta, h_misula=m.sem_zero(h_misula))
            m.e.familias_consolo.append(familias[chave])
        c = cs.Consolo(nome=cs.nome_livre(usados[pav.id], "C"), familia_id=familias[chave].id, rebaixo=m.sem_zero(pav.cota - p.z[1]), **onde)
        usados[pav.id].add(c.nome)
        if any(x.hospedeiro_id == c.hospedeiro_id and math.dist((x.direcao, x.afastamento, x.posicao, x.rebaixo), (c.direcao, c.afastamento, c.posicao, c.rebaixo))
               < 0.01 and x.lado == c.lado for x in pav.consolos):
            m.relatorio.deixar(p, "consolo repetido no arquivo, no mesmo lugar")
            continue
        pav.consolos.append(c)
        m.relatorio.usar(p)
        m.relatorio.criados[("Consolo", CONCRETO)] += 1


def _hospedeiro(m, pav, p, centro, alcance: float, donos: dict) -> dict | None:
    """O pilar ou a viga de onde o consolo sai. A viga apoiada nele passa por cima, e não conta."""
    for chave in (("pilar", p.numero), (p.planta, p.numero)):
        if chave in donos and (onde := cs.no_ponto(m.e, pav, centro, alcance, centrar=False, dono=donos[chave])):
            return onde
    for pilar in m.e.pilares:
        if onde := cs.no_ponto(m.e, pav, centro, alcance, centrar=False, dono=pilar.id):
            return onde
    sombra = gm.projecao(p.vertices, p.triangulos)
    for v in pav.vigas:
        reta = m.de_viga[v.id]
        if any(gm.projecao(q.vertices, q.triangulos).intersection(sombra).area > 0.3 * sombra.area for q in reta.pecas):
            continue
        if onde := cs.no_ponto(m.e, pav, centro, alcance, centrar=False, dono=v.id):
            return onde
    return None


# --- cálices ----------------------------------------------------------------------------------------------------------------------
def calices(m) -> None:
    """A parede do colarinho e o pilar embutido nele; a sapata ou o bloco entra só com a altura da base."""
    for p in m.do_papel(CALICE):
        area = Polygon(max(gm._poligonos(gm.projecao(p.vertices, p.triangulos)), key=lambda q: q.area).exterior)
        pilar = next((q for q in m.e.pilares if q.id in m.lances_de and area.contains(Point(m.lances_de[q.id][0].pe)) and m.lances_de[q.id][0].z0 < p.z[1] + 0.05), None)
        if pilar is None:
            m.relatorio.deixar(p, "cálice sem pilar dentro")
            continue
        parede = p.medidas.get("Paredes_X") or _parede(p)
        if parede:
            pilar.calice_parede = round(float(parede), 3)
        if not pilar.altura_fundacao:
            pilar.altura_fundacao = round(max(0.05, p.z[1] - m.lances_de[pilar.id][0].z0), 3)
            pilar.rebaixo_base = 0.0
        m.relatorio.criados[("Cálice", CONCRETO)] += 1
        m.relatorio.usar(p)


def _parede(p) -> float | None:
    """A menor espessura do colarinho no corte a meia altura."""
    c = gm.corte(p.vertices, p.triangulos, 2, sum(p.z) / 2)
    furos = [r for q in gm._poligonos(c) for r in q.interiors]
    return min((q.exterior.distance(r) for q in gm._poligonos(c) for r in q.interiors), default=None) if furos else None


__all__ = ["calices", "consolos", "dentes", "montar"]
