"""AS.5: o degrau da escada metálica e o guarda-corpo, que não são barras do pórtico (D-3632, D-3633 e D-3635).

O degrau vai de longarina a longarina, simplesmente apoiado, com a carga distribuída da macro ou com a força concentrada de 2,5 kN no meio do
vão (NBR 6120:2019, Tabela 10, nota t), as duas sem se somar. O montante é um balanço a partir do apoio e o corrimão vence o vão entre montantes,
os dois com a força horizontal da NBR 6120, Tabela 12. Os coeficientes e a flecha são os dos critérios das
metálicas."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes_escada as le
from estructo.aco import pe_topo_escada as pt
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.macros_escada import peso

CONCENTRADA = 2.5                        # kN
CRITERIOS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50, "flecha_viga": 350.0}        # os valores de partida
DA_FRENTE = 0.125                        # m: a faixa de grade, da borda para trás, que ajuda a frente com a força concentrada (D-3632)
# torção da longarina entre travessas: viga contínua de vãos iguais com os montantes na pior posição, M ≤ máx(0,19·P·L; 0,135·p·L²)
POR_MONTANTE, POR_METRO = 0.19, 0.135
DEGRAU, GUARDA_CORPO, PE_E_TOPO = "Degrau de escada", "Guarda-corpo", "Pé e topo de escada"


def degrau_de_chapa(largura: float, t: float, frente: float, aco: Aco) -> tuple[float, float, list[ba.Passo]]:
    """(I em m⁴, W em m³) do U emborcado, com a largura efetiva do piso comprimido (NBR 8800:2024, 5.3.4, parede apoiada nas duas bordas), em m."""
    livre = largura - 2 * t
    b = ba.Elemento("piso", livre, t, 1, 1.49 * math.sqrt(E / aco.fy), *ba._AA).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    mesa, alma = (b + 2 * t) * t, 2 * t * (frente - t)
    y = (mesa * t / 2 + alma * (t + frente) / 2) / (mesa + alma)                 # da face de cima
    i = (b + 2 * t) * t ** 3 / 12 + mesa * (y - t / 2) ** 2 + 2 * t * (frente - t) ** 3 / 12 + alma * ((t + frente) / 2 - y) ** 2
    w = i / max(y, frente - y)
    return i, w, [ba.Passo("bef do piso", 1000 * b, "mm", "5.3.4.2"), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def degrau_de_grade(largura: float, t: float, frente: float, grade: str) -> tuple[float, float, list[ba.Passo]]:
    """As duas frentes e as barras portantes de uma `largura` de grade, que descem juntas: cada uma leva a parte da sua rigidez."""
    h, tb, passo, _ligacao = ps.medidas_da_grade(grade)
    chapas = 2 if largura > DA_FRENTE + 1e-9 else 1                              # com a força na borda, só a da frente
    n = math.floor(largura * 1000 / passo + 1e-6)
    i = chapas * t * frente ** 3 / 12 + n * (tb / 1000) * (h / 1000) ** 3 / 12
    w = i / (max(frente, h / 1000) / 2)
    return i, w, [ba.Passo("barras portantes", n), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def _conferidas(lista, combinacao: str) -> list[Verificacao]:
    return [Verificacao(x.titulo, x.sd, x.rd, x.unidade, x.aproveitamento, combinacao, "", None, x.item, x.passos) for x in lista]


def _ponta_do_degrau(c, v, v_, chapas, grupos, barras, chave, piso, largura, vao, permanente, aco_do_perfil, faltas) -> list[Verificacao]:
    """A ligação numa ponta: a força concentrada junto da longarina, na borda da frente do piso, ou a carga distribuída."""
    longarina = next((barras[i] for k, i in c.barras.items() if k[0] == "L" and i in barras), None)
    if longarina is None:
        faltas.setdefault(("Escada metálica", "ligação do degrau; a longarina não está no modelo"), []).append(c.nome)
        return []
    s, aco, casos = secao(longarina.perfil), buscar_aco(v["aco"]), []
    lateral, grupo = chapas.get(c.criadas.get(chave + "E")), grupos.get(c.criadas.get("PE" + chave[2:]))
    furos, borda = None, 0.0
    if v["prender"] == cj.PARAFUSADO and (lateral is None or grupo is None):
        faltas.setdefault(("Escada metálica", "ligação do degrau; a chapa lateral ou os parafusos não estão no modelo"), []).append(c.nome)
        return []
    if lateral is not None and grupo is not None:
        def na_chapa(p):
            return [1000 * sum((a - b) * e for a, b, e in zip(p, lateral.origem, eixo)) for eixo in (lateral.u, lateral.v)]
        xs, ys = ([1000 * x for x in lado] for lado in zip(*lateral.contorno))
        locais = [na_chapa(p) for p in grupo.lugares]
        furos = [x - min(xs) for x, _y in locais]
        borda = min(min(x - min(xs), max(xs) - x, y - min(ys), max(ys) - y) for x, y in locais)
    for nome, forca, q in (("Concentrada de 2,5 kN", v_["gama_variavel"] * CONCENTRADA, 0.0), ("Distribuída", 0.0, v["variavel"] * largura)):
        resto = permanente + v_["gama_variavel"] * q * vao / 2
        casos += _conferidas(le.do_degrau(v, forca, resto, 1000 * largura, piso.espessura, furos, borda, (1000 * s.tw, aco_do_perfil(longarina.perfil).fu), aco), nome)
    return casos


def _do_degrau(c, chapas, grupos, barras, v_, aco_do_perfil, faltas) -> tuple | None:
    """O degrau comum da escada: o segundo, que não tem o canto recortado."""
    from estructo.modelo.macros_escada import _frente
    v = cj.conferir(cj.ESCADA, c.parametros)
    chave = next((k for k in ("DG2", "DG1") if c.criadas.get(k) in chapas), None)
    if chave is None:
        return None
    pecas = [chapas[i] for k, i in c.criadas.items() if i in chapas and (k == chave or k[:-1] == chave and k[-1] in "FTED")]
    piso = chapas[c.criadas[chave]]
    xs, ys = zip(*piso.contorno)
    t = v["espessura"] / 1000
    grade = v["degrau"] == cj.DE_GRADE
    largura, vao = max(ys) - min(ys) + (2 * t if grade else 0.0), v["largura"]
    aco, frente = buscar_aco(v["aco"]), _frente(v) / 1000
    proprio, fixa = peso(pecas) / vao, v["permanente"] * largura                # kN/m
    casos = []
    for nome, q, p in (("Distribuída", v["variavel"] * largura, 0.0), ("Concentrada de 2,5 kN", 0.0, CONCENTRADA)):
        faixa = min(DA_FRENTE, largura) if p and grade else largura
        i, w, passos = degrau_de_grade(faixa, t, frente, v["grade"]) if grade else degrau_de_chapa(largura, t, frente, aco)
        md = (v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * fixa) * vao ** 2 / 8 + v_["gama_variavel"] * (q * vao ** 2 / 8 + p * vao / 4)
        rd = w * aco.fy * 1000 / GAMA_A1
        ei = E * 1000 * i
        flecha = 1000 * (5 * (proprio + fixa + q) * vao ** 4 / 384 + p * vao ** 3 / 48) / ei
        casos.append(Verificacao("Flexão do degrau", md, rd, "kN·m", md / rd, nome, "", vao / 2, "5.4.2", (*passos, ba.Passo("fy", aco.fy, "MPa"))))
        casos.append(Verificacao("Flecha do degrau", flecha, 1000 * vao / v_["flecha_viga"], "mm", flecha * v_["flecha_viga"] / (1000 * vao), nome, "", vao / 2, "Tabela B.1"))
    casos += _ponta_do_degrau(c, v, v_, chapas, grupos, barras, chave, piso, largura, vao,
                              (v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * fixa) * vao / 2, aco_do_perfil, faltas)
    return piso, chave, vao, aco, casos


def _piores(casos: list[Verificacao]) -> tuple[Verificacao, ...]:
    """O pior caso de cada verificação, da mais à menos solicitada."""
    por: dict[str, Verificacao] = {}
    for v in casos:
        if v.nome not in por or v.aproveitamento > por[v.nome].aproveitamento:
            por[v.nome] = v
    return tuple(sorted(por.values(), key=lambda v: -v.aproveitamento))


def _do_guarda_corpo(edificio, c, barras, pecas, cortes, aco_do_perfil, gama: float, faltas: dict, portico=None) -> list[tuple]:
    """[(barra, verificações, motivo)] do pior montante, com a base dele, e do corrimão."""
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    from estructo.modelo.macros_guarda_corpo import _apoios, e_corrimao, e_montante
    v = cj.conferir(cj.GUARDA_CORPO, c.parametros)
    minhas = {k: barras[i] for k, i in c.barras.items() if i in barras}
    postes: dict[str, list] = {}
    for k, b in minhas.items():
        if e_montante(k):
            pano, _m, n = k.rpartition("M")
            postes.setdefault(pano, []).append((int(n), b))
    h, pior, vao, do_vao = v["horizontal"], None, 0.0, ""
    try:
        apoios = _apoios(c, barras.values(), edificio, edificio.conjuntos_metalicos)
    except cj.ConjuntoInvalido:                              # todos os apoios apagados: `cargas.guarda_corpos.soltos` avisa
        apoios = []
    chave_da, por_apoio, por_viga = {i: k for k, i in c.barras.items()}, {}, {}
    for pano, lista in postes.items():
        lista = [b for _n, b in sorted(lista, key=lambda x: x[0])]
        # a força é por metro de corrimão: o vão é o inclinado, entre os topos dos montantes
        vaos = [math.dist(a.fim, b.fim) for a, b in zip(lista, lista[1:])]
        for k, b in enumerate(lista):
            trechos = trechos_da_barra(b, cortes.get(b.id))
            braco = b.fim[2] - min(t.a[2] for t in trechos) if trechos else b.comprimento
            # o da ponta leva meio vão e, para o lado de fora, outro tanto ou a sobra do corrimão até o canto, a maior
            meios = [max(vaos[0] / 2, v["ponta"]), *(x / 2 for x in vaos), max(vaos[-1] / 2, v["ponta"])] if vaos else [v["ponta"]] * 2
            leva = meios[k] + meios[k + 1]
            if pior is None or leva * braco > pior[1] * pior[2]:
                pior = (b, leva, braco)
            if apoios:                                       # a base se confere em cada tipo de apoio; no concreto, onde a borda muda, em todos
                x = le.apoio_do_montante(apoios, np.array(b.inicio, float))
                tipo = (x.perfil, bool(x.lado)) if x.perfil else b.id
                if tipo not in por_apoio or leva * braco > por_apoio[tipo][1] * por_apoio[tipo][2]:
                    por_apoio[tipo] = (b, leva, braco, x)
                if x.id not in por_viga or leva * braco > por_viga[x.id][1] * por_viga[x.id][2]:
                    por_viga[x.id] = (b, leva, braco, x)
        if vaos and max(vaos) > vao:
            vao, do_vao = max(vaos), pano
    saida = []
    if pior is not None and h > 0.0:
        b, leva, braco = pior
        saida.append((b, braco, *_flexao(b.perfil, aco_do_perfil(b.perfil), gama * h * leva * braco, braco, "Flexão no pé do montante", 0.0, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("comprimento que o montante leva", leva, "m"), ba.Passo("altura da força", braco, "m")))))
        bases = []
        for b, leva, braco, x in por_apoio.values():
            feitas, falta = le.do_montante(edificio, c, v, chave_da[b.id], b, x, gama * h * leva * braco, gama * h * leva, leva, pecas, aco_do_perfil, gama)
            bases += _conferidas(feitas, "Força horizontal")
            for texto in falta:
                faltas.setdefault(("Guarda-corpo", f"base do montante; {texto}"), []).append(c.nome)
        # a torção depende do vão e da flexão de cada viga: confere-se em todas
        for b, leva, braco, x in por_viga.values() if portico is not None else ():
            feitas, falta = _torcao(edificio, c, v, chave_da[b.id], b, x, gama * h, leva, gama * h * leva * braco, pecas, barras, portico, aco_do_perfil, gama)
            bases += feitas
            for texto in falta:
                faltas.setdefault(("Guarda-corpo", texto), []).append(c.nome)
        *antes, casos, motivo = saida[-1]
        saida[-1] = (*antes, _piores([*casos, *bases]), motivo)
    corrimao = next((b for k, b in minhas.items() if e_corrimao(k) and k.rpartition("CM")[0] == do_vao), None)
    if corrimao is not None and vao > 0.0 and h > 0.0:
        saida.append((corrimao, vao, *_flexao(corrimao.perfil, aco_do_perfil(corrimao.perfil), gama * h * vao ** 2 / 8, vao, "Flexão do corrimão", vao / 2, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("vão entre montantes", vao, "m")))))
    return saida


def _na_chapa(chapa, pontos) -> list[tuple[float, float]]:
    """mm, em u e v, a partir do centro do contorno da chapa."""
    o, u, w = (np.asarray(x, float) for x in (chapa.origem, chapa.u, chapa.v))
    xs, ys = zip(*chapa.contorno)
    meio = np.array([(max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2])
    return [tuple(1000 * (np.array([(np.asarray(p, float) - o) @ u, (np.asarray(p, float) - o) @ w]) - meio)) for p in pontos]


def _lados(chapa) -> tuple[float, float]:
    xs, ys = zip(*chapa.contorno)
    return 1000 * (max(xs) - min(xs)), 1000 * (max(ys) - min(ys))


def _solda(edificio, pecas, ident) -> tuple[float, float] | None:
    from estructo.aco.conjuntos_soldados import perna_minima
    x = pecas.get(ident)
    return (x.perna or perna_minima(edificio, x.principal, x.secundarias), le.eletrodo(x.eletrodo)) if x is not None else None


def _extremas(nomes, forcas: np.ndarray, eixos: np.ndarray, do_corrimao: tuple[float, float]):
    """As combinações com a maior e a menor força em cada um dos `eixos` e a maior resultante, sem e com a força no corrimão: (de través, o
    vertical, para cima e para baixo)."""
    f = forcas @ eixos.T
    quais = {int(k) for k in (*f.argmax(axis=0), *f.argmin(axis=0), np.linalg.norm(f, axis=1).argmax(), np.linalg.norm(f[:, :2], axis=1).argmax())}
    saida = [(nomes[k], f[k]) for k in sorted(quais)]
    if any(do_corrimao):
        saida += [(f"{nomes[k]} e corrimão", f[k] + (0.0, do_corrimao[0], sinal * do_corrimao[1])) for k in sorted(quais) for sinal in (1.0, -1.0)]
    return saida


def _corrimao_da_escada(edificio, c, s, barras, gama: float) -> tuple[float, float]:
    """kN em cada ponta de uma longarina: a força no corrimão de um lado vai de través às duas, e o tombamento dela, pelos degraus, vira um
    binário vertical entre elas (D-3639)."""
    from estructo.modelo.macros_guarda_corpo import e_montante
    comp = sum(math.dist(a, b) for a, b in zip(s.nos, s.nos[1:]))
    minhas, pior = {i for k, i in c.barras.items() if k[0] == "L"}, (0.0, 0.0)
    entre = _entre_longarinas(c, barras)
    for g in edificio.conjuntos_metalicos:
        if g.tipo != cj.GUARDA_CORPO or not minhas.intersection(g.base):
            continue
        q = gama * cj.conferir(cj.GUARDA_CORPO, g.parametros)["horizontal"]
        braco = max((barras[i].fim[2] - barras[i].inicio[2] for k, i in g.barras.items() if e_montante(k) and i in barras), default=0.0)
        pior = max(pior, (q * comp / 4, q * braco / entre * comp / 2))
    return pior


def _entre_longarinas(c, barras) -> float:
    e, d = (barras.get(c.barras.get(k)) for k in ("LE1", "LD1"))
    return math.dist(e.inicio, d.inicio) if e is not None and d is not None else cj.conferir(cj.ESCADA, c.parametros)["largura"]


def _pe_e_topo(edificio, c, pecas, barras, portico, aco_do_perfil, gama: float, faltas) -> list[tuple]:
    """[(chapa, nome, verificações)] do pé e do topo: a pior das duas longarinas em cada verificação."""
    from estructo.modelo.macros_escada import resolver
    v = cj.conferir(cj.ESCADA, c.parametros)
    try:
        s = resolver(c, v, edificio)
    except cj.ConjuntoInvalido:                              # a viga do topo mudou e a escada ainda não
        faltas.setdefault(("Escada metálica", "placa do pé e da ligação do topo; aplique a macro de novo"), []).append(c.nome)
        return []
    aco, eixos = buscar_aco(v["aco"]), np.array([s.d, s.w, (0.0, 0.0, 1.0)])
    d = pt.CHUMBADORES[v["chumbador"]]
    saida, do_corrimao = {}, _corrimao_da_escada(edificio, c, s, barras, gama)

    def falta(texto):
        faltas.setdefault(("Escada metálica", texto), []).append(c.nome)
    for letra in "ED":
        barra = [barras.get(c.barras.get(f"L{letra}{k}")) for k in (1, len(s.trechos))]
        if None in barra or any(portico.no_apoio(b.id, False) is None for b in barra):
            falta("placa do pé e da ligação do topo; a longarina não está no pórtico")
            continue
        # --- o pé
        chapa, grupo, solda = pecas.get(c.criadas.get(f"PB{letra}")), pecas.get(c.criadas.get(f"CB{letra}")), _solda(edificio, pecas, c.criadas.get(f"SB{letra}"))
        p = secao(barra[0].perfil)
        rumo = (np.asarray(barra[0].fim, float) - np.asarray(barra[0].inicio, float)) / barra[0].comprimento
        if v["pe"] == cj.SEM_CHAPA:
            falta("ligação do pé, que está sem chapa")
        elif chapa is None or grupo is None or solda is None:
            falta("placa do pé; a chapa, os chumbadores ou a solda não estão no modelo")
        elif d is None:
            falta(f"placa do pé; não há dado de catálogo para chumbadores de {v['chumbador']}")
        else:
            pav = min(edificio.pavimentos, key=lambda q: abs(q.cota - float(s.O[2])))
            for nome, f in _extremas(*portico.no_apoio(barra[0].id, False), eixos, do_corrimao):
                saida.setdefault("pé", (chapa, []))[1].extend(_conferidas(pt.placa_do_pe(
                    f, _na_chapa(chapa, grupo.lugares), _lados(chapa), chapa.espessura, (1000 * p.h / float(rumo[2]), 1000 * p.b), 1000 * p.tw, *solda, d,
                    grupo.embutimento, grupo.graute, edificio.fck_do_pavimento(pav), aco), nome))
        # --- o topo
        chapa, solda, viga = pecas.get(c.criadas.get(f"CT{letra}")), _solda(edificio, pecas, c.criadas.get(f"SC{letra}")), s.apoio
        grupo = pecas.get(c.criadas.get(f"PT{letra}" if viga is not None and viga.aco else f"CC{letra}"))
        p = secao(barra[1].perfil)
        rumo = (np.asarray(barra[1].fim, float) - np.asarray(barra[1].inicio, float)) / barra[1].comprimento
        if viga is None or chapa is None or grupo is None or solda is None:
            falta("ligação do topo, que não está no modelo")
            continue
        forcas, (lx, ly) = _extremas(*portico.no_apoio(barra[1].id, True), eixos, do_corrimao), _lados(chapa)
        if viga.aco:
            perfil_da_viga = next((x.perfil for q in edificio.pavimentos for x in q.vigas if x.id == viga.id), "") or getattr(barras.get(viga.id), "perfil", "")
            sv, furos = secao(perfil_da_viga), _na_chapa(chapa, grupo.lugares)
            do_furo = lx / 2 - furos[0][0]
            for nome, f in forcas:
                saida.setdefault("topo", (chapa, []))[1].extend(_conferidas(pt.topo_no_aco(
                    f, [y + ly / 2 for _x, y in furos], ly, lx - do_furo, do_furo, do_furo + 1000 * (viga.eixo - viga.alma), chapa.espessura, grupo.diametro, *solda,
                    (1000 * p.tw, aco_do_perfil(barra[1].perfil).fu), (1000 * sv.tw, aco_do_perfil(perfil_da_viga).fy), aco), nome))
        elif d is None:
            falta(f"ligação do topo; não há dado de catálogo para chumbadores de {v['chumbador']}")
        else:
            furos = [(y, x) for x, y in _na_chapa(chapa, grupo.lugares)]
            pav, x = next((q, x) for q in edificio.pavimentos for x in q.vigas if x.id == viga.id)
            fck = edificio.fck_protendido(pav) if x.protensao != "Não" else edificio.fck_do_pavimento(pav)
            centro = np.asarray(chapa.origem, float) + ly / 2000 * np.asarray(chapa.v, float)
            sobra = min(viga.topo - centro[2], centro[2] - viga.fundo)
            pontas = min(math.dist(centro[:2], q[:2]) for q in (x.pontos[0], x.pontos[-1]))
            bloco = (2000 * float(sobra), 2000 * pontas, 2000 * (viga.eixo - viga.face))
            for nome, f in forcas:
                saida.setdefault("topo", (chapa, []))[1].extend(_conferidas(pt.topo_no_concreto(
                    f, furos, (ly, lx), chapa.espessura, 1000 * p.b, 1000 * p.h / math.hypot(rumo[0], rumo[1]), 1000 * (viga.eixo - viga.face), *solda, d,
                    grupo.embutimento, bloco, fck, aco), nome))
    return [(chapa, nome, casos) for nome, (chapa, casos) in saida.items()]


def _torcao(edificio, c, v, chave: str, montante, apoio, q: float, leva: float, m: float, pecas, barras, portico, aco_do_perfil, gama: float) -> tuple[list[Verificacao], list[str]]:
    """O que a força `q` (kN/m) no corrimão faz na mesa e na alma do apoio, com o momento `m` na base do montante; na longarina, que a devolve aos degraus, ou na viga de aço, que torce entre as seções seguras."""
    if not apoio.perfil:
        return [], ["torção que ele causa na viga de concreto"]
    s, aco = secao(apoio.perfil), aco_do_perfil(apoio.perfil)
    if s.forma not in ("I", "U", "Ue"):
        return [], [f"torção que ele causa no {apoio.perfil}"]
    braco, feitas = montante.fim[2] - montante.inicio[2], []                     # do eixo do apoio ao do corrimão
    antes, _m, k = chave.rpartition("M")
    placa = pecas.get(c.criadas.get(f"{antes}PL{k}"))
    poste = secao(montante.perfil)
    # a largura em que o momento chega à alma: a parede do montante, com 45° na placa, espalhada até a raiz da mesa
    raiz = (s.b - s.tw) / 2 if s.forma == "I" else s.b / 2 + poste.h / 2 - s.tw
    larg = 1000 * poste.b + (2 * placa.espessura if placa is not None else 0.0) + (3500 * min(raiz, poste.h / 2) if s.forma == "I" else 3500 * raiz)
    feitas += _conferidas([pt.alma_sob_a_mesa(m, larg, 1000 * leva, s, aco)], "Força horizontal")
    escada = next((x for x in edificio.conjuntos_metalicos if x.tipo == cj.ESCADA and apoio.id in x.barras.values()), None)
    if escada is not None:
        mais, falta = _nos_degraus(escada, apoio, q, leva, braco, m, pecas, barras, s, aco, portico, aco_do_perfil, gama)
        return feitas + mais, falta
    if s.forma != "I":
        return feitas, [f"torção que ele causa no {apoio.perfil}"]
    if v["piso_segura"]:
        return feitas, []
    from estructo.aco.verificacao_edificio import MX, VY
    if not portico.da_peca(apoio.id):
        return feitas, ["torção que ele causa na viga de apoio, que não está no pórtico"]
    for n in portico.da_peca(apoio.id):
        p, r = portico.pecas[n], portico.peca(n)
        plano = max((x.aproveitamento for x in r.verificacoes if x.nome == MX), default=0.0)
        corta = max((abs(x.solicitante) for x in r.verificacoes if x.nome == VY), default=0.0)
        feitas += _conferidas(pt.torcao_no_i(q, braco, max(b - a for a, b in p.trechos), s, aco, plano, corta), "Com a força no corrimão")
    return feitas, []


def _nos_degraus(c, apoio, q, leva, braco, do_montante, pecas, barras, s, aco_da_longarina, portico, aco_do_perfil, gama: float) -> tuple[list[Verificacao], list[str]]:
    """O degrau e a travessa do patamar seguram a longarina contra o giro. O mais perto do montante leva a metade do momento dele, ou a parte do
    trecho entre dois degraus, a maior (D-3639)."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.modelo.macros_escada import _frente
    v, aco = cj.conferir(cj.ESCADA, c.parametros), buscar_aco(cj.conferir(cj.ESCADA, c.parametros)["aco"])
    vao_da_alma, tw = 1000 * (s.h - 2 * s.tf), 1000 * s.tw
    chave = next((k for k in ("DG2", "DG1") if c.criadas.get(k) in pecas), None)
    if chave is None:
        return [], ["torção que ele causa na longarina, sem degraus no modelo"]
    piso, casos = pecas[c.criadas[chave]], []
    _x, largura = _lados(piso)
    m = q * braco * max(leva / 2, largura / 1000)                                # a força é por metro na inclinação e o braço, perpendicular a ela: p·braço
    frente, grade = _frente(v) / 1000, v["degrau"] == cj.DE_GRADE
    vao = v["largura"]
    _i, w, _p = degrau_de_grade(largura / 1000, v["espessura"] / 1000, frente, v["grade"]) if grade else degrau_de_chapa(largura / 1000, v["espessura"] / 1000, frente, aco)
    resto = 1.5 * (v["variavel"] + v["permanente"] + 1.0) * largura / 1000       # kN/m: o peso do degrau, a favor da segurança, como 1 kN/m²
    md = m + resto * vao ** 2 / 8
    casos.append(le.Conferencia("Flexão do degrau com o guarda-corpo", "5.4.2", md, w * aco.fy * 1000 / GAMA_A1, "kN·m", passos=(
        ba.Passo("M do guarda-corpo", m, "kN·m"), ba.Passo("M das outras cargas", md - m, "kN·m"), ba.Passo("W", w * 1e6, "cm³"))))
    lateral, grupo = pecas.get(c.criadas.get(chave + "E")), pecas.get(c.criadas.get("PE" + chave[2:]))
    fu = aco_da_longarina.fu
    if v["prender"] == cj.PARAFUSADO:
        if lateral is None or grupo is None:
            return _conferidas(casos, "Força horizontal"), []                    # o degrau já avisa
        d = PARAFUSOS[grupo.diametro][0]
        furos, (comp, alto) = _na_chapa(lateral, grupo.lugares), _lados(lateral)
        y = furos[0][1]
        fora = _fora_do_eixo(c, barras, grupo.lugares)
        casos += pt.degrau_segura(m, resto * vao / 4 + m / vao / 2, alto / 2 - abs(y), alto / 2 - y, comp / 2 - max(abs(x) for x, _y in furos), comp, lateral.espessura, max(vao_da_alma / 2 - fora, 0.0), d, vao_da_alma, tw, fu, aco)
    else:
        solda = 4 * (1000 * frente) ** 2 / 6                                     # dois filetes em cada frente
        casos.append(le.cordao("Solda do degrau com o guarda-corpo", math.hypot(1e6 * m / solda, 1000 * (resto * vao / 2 + m / vao) / (4000 * frente)),
                               le.lg.perna_minima(min(v["espessura"], tw)), le.eletrodo("E70XX"), ba.Passo("M", m, "kN·m"), ba.Passo("W da linha", solda, "mm²")))
        bordas = [np.asarray(pecas[i].origem, float) + (0.0, 0.0, frente / 2) for t in "FT" if (i := c.criadas.get(chave + t)) in pecas]
        casos.append(pt.alma_no_degrau(m, min(1.0, 0.5 + _fora_do_eixo(c, barras, bordas) / vao_da_alma), largura, tw, fu))
    casos.append(_longarina(c, q, braco, do_montante, largura / 1000, barras, s, aco_da_longarina, portico, gama))
    travessas = [barras[i] for k, i in c.barras.items() if k[0] == "T" and i in barras]
    if travessas:
        t = secao(travessas[0].perfil)
        mt = q * braco * max(leva / 2, v["vao_piso"])
        do_piso = max((abs(portico._esforcos(n)[..., 4]).max() for b in travessas for n in portico.da_peca(b.id)), default=0.0)  # noqa: SLF001
        fy = aco_do_perfil(travessas[0].perfil).fy
        casos.append(le.Conferencia("Flexão da travessa com o guarda-corpo", "5.4.2", mt + float(do_piso), t.wx * fy * 1000 / GAMA_A1, "kN·m", passos=(
            ba.Passo("M do guarda-corpo", mt, "kN·m"), ba.Passo("M do piso", float(do_piso), "kN·m"))))
        linha = 1e6 * (t.b * t.h + t.h ** 2 / 6)                                 # só o lado de fora das mesas e da alma
        casos.append(le.cordao("Solda da travessa com o guarda-corpo", 1e6 * mt / linha, le.lg.perna_minima(1000 * min(t.tw, s.tw)), le.eletrodo("E70XX"),
                               ba.Passo("M", mt, "kN·m"), ba.Passo("W da linha", linha, "mm²")))
    return _conferidas(casos, "Força horizontal"), []


def _fora_do_eixo(c, barras, pontos) -> float:
    """mm do eixo da longarina de lance ao ponto mais afastado dele, perpendicular a ela, no plano da alma."""
    lance = next((barras[i] for k, i in c.barras.items() if k.startswith("LE") and i in barras and abs(barras[i].fim[2] - barras[i].inicio[2]) > 0.05), None)
    if lance is None:
        return 0.0
    # o trecho em que o degrau está: o primeiro lance
    a = np.asarray(lance.inicio, float)
    u = (np.asarray(lance.fim, float) - a) / lance.comprimento
    normal = np.array([-u[0] * u[2], -u[1] * u[2], u[0] ** 2 + u[1] ** 2]) / math.hypot(u[0], u[1])
    return max((abs(1000 * float((np.asarray(p, float) - a) @ normal)) for p in pontos), default=0.0)


def _entre_travessas(c, barras) -> float:
    """m: o maior vão da longarina entre duas travessas seguidas do mesmo patamar, onde não há degrau que a segure."""
    por_patamar: dict[str, list] = {}
    for k, i in c.barras.items():
        if k[0] == "T" and i in barras:
            por_patamar.setdefault(k.partition(".")[0], []).append((int(k.partition(".")[2]), barras[i].inicio))
    return max((math.dist(a[1], b[1]) for x in por_patamar.values() for a, b in zip(sorted(x), sorted(x)[1:])), default=0.0)


def _longarina(c, q, braco, m, passo, barras, s, aco, portico, gama: float):
    """A longarina com o binário vertical que o tombamento põe nela, a torção entre dois degraus e a flexão do conjunto de lado."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    minhas = [barras[i] for k, i in c.barras.items() if k[:2] == "LE" and i in barras]
    comp, plano = sum(b.comprimento for b in minhas), sum(math.dist(b.inicio[:2], b.fim[:2]) for b in minhas)
    entre = _entre_longarinas(c, barras)
    mx = max((float(abs(portico._esforcos(n)[..., 4]).max()) for k, i in c.barras.items() if k[0] == "L" for n in portico.da_peca(i)), default=0.0)  # noqa: SLF001
    inclina = max((b.comprimento / max(math.dist(b.inicio[:2], b.fim[:2]), 1e-6) for b in minhas), default=1.0)
    vao = _entre_travessas(c, barras)
    return pt.longarina_com_corrimao(mx, gama * v["variavel"] * v["largura"] / 2 * plano ** 2 / 8, q * braco / entre * comp * plano / 8,
                                     max(m * passo * inclina / 8, POR_MONTANTE * m * vao, POR_METRO * q * braco * vao ** 2),
                                     q * comp ** 2 / 8 / entre, s, aco)


def _flexao(perfil: str, aco: Aco, md: float, lb: float, nome: str, x: float, passos) -> tuple[Aco, tuple[Verificacao, ...], str]:
    from estructo.modelo import perfis_metalicos as pf
    from estructo.aco import dobrados as do
    s = secao(perfil)
    try:
        r = do.flexao_x(s, aco, lb, 1.0) if pf.perfil(perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else ba.flexao_x(s, aco, lb)
    except ba.NaoPrevisto as erro:
        return aco, (), str(erro)
    return aco, (Verificacao(nome, md, r.rd, "kN·m", md / r.rd, "Força horizontal", r.modo, x, "5.4.2", (*passos, *r.passos)),), ""


def verificar(edificio, aco_do_perfil, criterios: dict | None = None, avisos: list[str] | None = None, portico=None) -> list:
    """`PerfilVerificado` do degrau de cada escada e do pior montante e do corrimão de cada guarda-corpo, com as ligações deles. `avisos` recebe o que
    fica sem conferir, para a Central. `portico`: o `Verificador`, de onde saem as forças do pé e do topo e a flexão das vigas de apoio (AS.5c)."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    from estructo.modelo.ligacoes_modelo import dos_perfis
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo in (cj.ESCADA, cj.GUARDA_CORPO, cj.MARINHEIRO)]
    if not macros:
        return []
    chapas, barras = {c.id: c for c in edificio.chapas_metalicas}, {b.id: b for b in edificio.barras_metalicas}
    v_ = {**CRITERIOS, **(criterios or {})}
    pecas = {x.id: x for x in (*edificio.chapas_metalicas, *edificio.parafusos_metalicos, *edificio.soldas_metalicas)}
    cortes, saida, faltas = dos_perfis(edificio), [], {}
    for c in macros:
        if c.tipo == cj.MARINHEIRO:                          # AS.10
            from estructo.aco import marinheiro
            saida += marinheiro.verificar(edificio, c, aco_do_perfil, v_, faltas)
            continue
        if c.tipo == cj.ESCADA:
            feito = _do_degrau(c, chapas, pecas, barras, v_, aco_do_perfil, faltas)
            if feito is not None:
                piso, chave, vao, aco, casos = feito
                saida.append(PerfilVerificado(piso.id, f"{c.nome}-{chave}", DEGRAU, piso.descricao if piso.grade else f"Chapa {piso.descricao}", aco.nome, vao, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
            if portico is not None:
                for chapa, nome, casos in _pe_e_topo(edificio, c, pecas, barras, portico, aco_do_perfil, v_["gama_variavel"], faltas):
                    saida.append(PerfilVerificado(chapa.id, f"{c.nome}-{nome}", PE_E_TOPO, f"Chapa {chapa.descricao}", chapa.aco, 0.0, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
            continue
        for b, comp, aco, casos, motivo in _do_guarda_corpo(edificio, c, barras, pecas, cortes, aco_do_perfil, v_["gama_variavel"], faltas, portico):
            saida.append(PerfilVerificado(b.id, b.nome, GUARDA_CORPO, b.perfil, aco.nome, comp, (comp, comp), comp, (), verificacoes=casos, motivo=motivo))
    if avisos is not None:
        avisos += _sem_conferir(faltas)
    return saida


def _sem_conferir(faltas: dict[tuple[str, str], list[str]]) -> list[str]:
    def nomes(lista):
        return ", ".join(sorted(dict.fromkeys(lista)))
    return [f"{peca} ({nomes(quem)}): sem verificação da {falta}." for (peca, falta), quem in faltas.items()]
