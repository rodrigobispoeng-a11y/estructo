"""As cotas dos desenhos de estrutura metálica (MET.30, 25/12/2026): medidas em mm e verdadeiras, correntes editáveis. Sem Qt.

A vista de uma peça comprida interrompe o trecho liso, e há vistas noutra escala (a seção da dobra, o detalhe ampliado): a distância desenhada
não é a da peça. O documento guarda em `aplicacao["vistas"]` como cada vista leva o desenho à peça, e a cota escrita à mão sai por aí:
{"nome", "caixa": [x0, y0, x1, y1] (m do documento), "k": ampliação sobre a escala do documento, "eixo": «x», «y» ou «», "passos":
[[coordenada do documento, mm da peça], ...]}. Fora de uma vista, vale a escala do documento.

Uma corrente é o conjunto de cotas da mesma `cadeia` (as desenhadas no editor) ou o grupo de traços e textos que a folha gerou
(`ObjetoDesenho.conjunto` com o prefixo COTA). `corrente_de` lê as duas do que está desenhado, então mover não perde nada.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.cotas import TIPOS_COTA
from estructo.modelo.elementos import DesenhoPlanta

Ponto = tuple[float, float]

APLICACAO = "estrutura_metalica"
COTA, ACUMULADAS, MARCA = "COTA", "ACUM", "MARCA"          # prefixos de `conjunto` do que a folha gera em grupo
MODO = "metalica"                                          # `DesenhoPlanta.modo_cota` das cotas do editor
PERTO_DA_VISTA_MM = 3.0                                    # mm de papel em volta da caixa da vista
FILAS_DE_COTA_MM = 60.0                                     # mm de papel: até onde vão as filas de cotas de uma vista
JUNTO = 5e-5                                               # m do documento: o mesmo ponto da corrente


FOLGA_DA_CHAMADA_MM = 1.0                                  # mm de papel entre o desenho e o começo da linha de chamada (a mesma folga do #2472, aprovada pelo Eng. Rodrigo)


def comeco_da_chamada(peca: Ponto, fim: Ponto, mm: float) -> Ponto:
    """MET.37 (Rodrigo, 26/12/2026: «Ajuste a linha de cota para interromper antes de encontrar o desenho»): de onde sai a linha de chamada que vai
    do ponto medido `peca` até `fim`. A linha curta perde no máximo a metade. `mm`: m do documento por mm de papel."""
    n = math.dist(peca, fim)
    if n < 1e-12:
        return tuple(peca)
    k = min(FOLGA_DA_CHAMADA_MM * mm / n, 0.5)
    return peca[0] + (fim[0] - peca[0]) * k, peca[1] + (fim[1] - peca[1]) * k


def ponto_medido(comeco: Ponto, fim: Ponto, mm: float) -> Ponto:
    """O inverso: o ponto da peça de onde a linha de chamada desenhada saiu."""
    n = math.dist(comeco, fim)
    if n < 1e-12:
        return tuple(comeco)
    k = min(FOLGA_DA_CHAMADA_MM * mm / n, 1.0)
    return comeco[0] + (comeco[0] - fim[0]) * k, comeco[1] + (comeco[1] - fim[1]) * k


def da_metalica(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == APLICACAO


# --- a medida verdadeira ------------------------------------------------------------------------------------------------
def vista_no_ponto(doc, p: Ponto) -> dict | None:
    """A menor vista em que o ponto cai."""
    m = PERTO_DA_VISTA_MM * doc.escala / 1000.0
    achadas = [v for v in (doc.aplicacao or {}).get("vistas") or () if v["caixa"][0] - m <= p[0] <= v["caixa"][2] + m and v["caixa"][1] - m <= p[1] <= v["caixa"][3] + m]
    return min(achadas, key=lambda v: (v["caixa"][2] - v["caixa"][0]) * (v["caixa"][3] - v["caixa"][1]), default=None)


def _pelos_passos(passos, c: float, por_metro: float) -> float:
    """mm da peça na coordenada c; antes do primeiro passo e depois do último, na escala da vista."""
    if c <= passos[0][0]:
        return passos[0][1] + (c - passos[0][0]) * por_metro
    for (a, sa), (b, sb) in zip(passos, passos[1:]):
        if c <= b:
            return sa + (sb - sa) * (c - a) / (b - a) if b - a > 1e-12 else sb
    return passos[-1][1] + (c - passos[-1][0]) * por_metro


def na_peca(vista: dict | None, p: Ponto) -> Ponto:
    """O ponto do documento em mm da peça (a origem é qualquer: só as diferenças valem)."""
    por_metro = 1000.0 / float((vista or {}).get("k") or 1.0)
    x, y = p[0] * por_metro, p[1] * por_metro
    passos = (vista or {}).get("passos") or ()
    if len(passos) >= 2:
        if vista["eixo"] == "x":
            x = _pelos_passos(passos, p[0], por_metro)
        else:
            y = _pelos_passos(passos, p[1], por_metro)
    return x, y


def _vista_dos(doc, pontos) -> dict | None:
    """A vista dos pontos medidos: a do meio deles ou a do primeiro que cair numa; fora de todas (o pé da corrente entre duas filas de
    cotas), a mais perto."""
    n = len(pontos)
    meio = (sum(q[0] for q in pontos) / n, sum(q[1] for q in pontos) / n)
    achada = next((v for q in (meio, *pontos) if (v := vista_no_ponto(doc, q)) is not None), None)
    if achada is not None:
        return achada

    def longe(v) -> float:
        x0, y0, x1, y1 = v["caixa"]
        return math.hypot(max(x0 - meio[0], meio[0] - x1, 0.0), max(y0 - meio[1], meio[1] - y1, 0.0))
    perto = min((doc.aplicacao or {}).get("vistas") or (), key=longe, default=None)
    return perto if perto is not None and longe(perto) <= FILAS_DE_COTA_MM * doc.escala / 1000.0 else None


def distancia(doc, a: Ponto, b: Ponto, orientacao: str = "") -> float:
    """mm na peça entre dois pontos do documento; `orientacao` «horizontal» ou «vertical» mede só nessa direção."""
    v = _vista_dos(doc, (a, b))
    p, q = na_peca(v, a), na_peca(v, b)
    return abs(q[0] - p[0]) if orientacao == "horizontal" else abs(q[1] - p[1]) if orientacao == "vertical" else math.dist(p, q)


def escrever(mm: float) -> str:
    """Sem casas; com uma, quando a medida tem meio milímetro: 300 e 87,5."""
    v = math.floor(abs(mm) * 10 + 0.5 + 1e-6) / 10
    return f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ",")


def medida(doc, d) -> str:
    """O texto da medida de uma cota: em mm na peça, ou em graus."""
    from estructo.desenho import cotas as ct
    if d.tipo == "Cota linear":
        return escrever(distancia(doc, d.pontos[0], d.pontos[1], d.orientacao or ct.orientacao_linear(*d.pontos[:3])))
    if d.tipo == "Cota alinhada":
        return escrever(distancia(doc, d.pontos[0], d.pontos[1]))
    g = ct.geometria(d.tipo, d.pontos, ct.ParametrosCota(), lambda v: v * doc.escala / 1000.0)
    if g is None:
        return "?"
    if d.tipo == "Cota angular":
        return ct.numero(round(g.valor, 1), 0 if abs(g.valor - round(g.valor)) < 0.05 else 1) + "°"
    mm = g.valor * 1000.0 / float((_vista_dos(doc, d.pontos[:-1]) or {}).get("k") or 1.0)
    return {"Cota de raio": "R", "Cota de diâmetro": "Ø"}.get(d.tipo, "⌒") + escrever(mm)


def texto_da_cota(doc, d) -> str:
    """O que a cota escreve: o texto próprio («<>» é a medida) ou a medida verdadeira."""
    if d.tipo not in TIPOS_COTA:
        return d.texto
    if d.texto and "<>" not in d.texto:
        return d.texto
    return (d.texto or "<>").replace("<>", medida(doc, d))


# --- o traço ------------------------------------------------------------------------------------------------------------
TIQUE_MM, ALEM_MM, PASSA_MM, DO_TEXTO_MM, OUTRA_FILA_MM = 0.8, 1.0, 1.2, 0.5, 3.6        # os da corrente que a folha gera


def _vizinhas(doc, d) -> list:
    """As cotas da mesma cadeia, na ordem do desenho."""
    if not d.cadeia:
        return [d]
    return [x.anotacao for x in doc.objetos if x.anotacao is not None and x.anotacao.cadeia == d.cadeia] or [d]


def _reta(d) -> tuple[Ponto, Ponto, Ponto] | None:
    """(ponta, ponta, direção) da linha de cota, da esquerda para a direita ou de baixo para cima."""
    from estructo.desenho.cotas import orientacao_linear
    a, b, pos = (tuple(map(float, q)) for q in d.pontos)
    if d.tipo == "Cota linear":
        u = (1.0, 0.0) if (d.orientacao or orientacao_linear(a, b, pos)) == "horizontal" else (0.0, 1.0)
    else:
        n = math.dist(a, b)
        if n < 1e-9:
            return None
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    n = (-u[1], u[0])
    w = _esc(pos, n)
    p, q = ((u[0] * _esc(z, u) + n[0] * w, u[1] * _esc(z, u) + n[1] * w) for z in (a, b))
    if (q[0] - p[0], q[1] - p[1]) < (-1e-9, 0.0) if abs(q[0] - p[0]) > 1e-9 else q[1] < p[1]:
        p, q = q, p
    m = math.dist(p, q)
    return None if m < 1e-9 else (p, q, ((q[0] - p[0]) / m, (q[1] - p[1]) / m))


def _aperta(doc, d) -> bool:
    """O número não cabe entre as linhas de chamada."""
    from estructo.desenho.fonte_romans import largura_do_texto
    r = _reta(d)
    return r is not None and largura_do_texto(texto_da_cota(doc, d), d.altura_texto) * doc.escala / 1000.0 > math.dist(r[0], r[1]) - 0.2 * doc.escala / 1000.0


def partes_da_cota(doc, d):
    """A cota de fabricação como a folha desenha as dela (`simbolos_metalica.Partes`), a mesma na tela e no DXF."""
    from estructo.desenho import cotas as ct
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.desenho.simbolos_metalica import Partes
    p, mm, h = Partes(), doc.escala / 1000.0, float(d.altura_texto)
    texto = texto_da_cota(doc, d)

    def tique(q: Ponto) -> None:
        p.linhas.append([(q[0] - TIQUE_MM * mm, q[1] - TIQUE_MM * mm), (q[0] + TIQUE_MM * mm, q[1] + TIQUE_MM * mm)])
    if d.tipo in ("Cota linear", "Cota alinhada"):
        r = _reta(d)
        if r is None:
            return p
        a, b, u = r
        n = (-u[1], u[0]) if abs(u[0]) > 1e-9 else (-1.0, 0.0)
        p.linhas.append([(a[0] - u[0] * ALEM_MM * mm, a[1] - u[1] * ALEM_MM * mm), (b[0] + u[0] * ALEM_MM * mm, b[1] + u[1] * ALEM_MM * mm)])
        for q in (a, b):
            tique(q)
        for q in d.pontos[:2]:                               # a linha de chamada sai do ponto medido e passa da de cota
            pe = min((a, b), key=lambda z: abs(_esc(z, u) - _esc(q, u)))
            e = math.dist(q, pe)
            s = ((pe[0] - q[0]) / e, (pe[1] - q[1]) / e) if e > 1e-9 else n
            fim = pe[0] + s[0] * PASSA_MM * mm, pe[1] + s[1] * PASSA_MM * mm
            p.linhas.append([comeco_da_chamada(tuple(q), fim, mm), fim])
        angulo = math.atan2(u[1], u[0])
        m, fora = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), DO_TEXTO_MM * mm
        if _aperta(doc, d):
            w = largura_do_texto(texto, h) * mm
            corrente = sorted(_vizinhas(doc, d), key=lambda x: _esc((_reta(x) or r)[0], u))
            k = next((i for i, x in enumerate(corrente) if x is d or x.id == d.id), 0)
            seguidas = 0
            while k >= seguidas and _aperta(doc, corrente[k - seguidas]) and seguidas < 40:
                seguidas += 1
            anda = (0.5 * w + 0.5 * mm) * (-1 if seguidas % 2 else 1)
            novo = (m[0] + u[0] * anda, m[1] + u[1] * anda)
            alto = OUTRA_FILA_MM * mm
            p.linhas.append([m, (novo[0] + n[0] * alto, novo[1] + n[1] * alto)])
            m, fora = novo, alto + fora
        p.textos.append((texto, (m[0] + n[0] * fora, m[1] + n[1] * fora), h, "centro", angulo))
        return p
    g = ct.geometria(d.tipo, d.pontos, ct.ParametrosCota(), lambda v: v * mm)
    if g is None:
        return p
    p.linhas += [[tuple(a), tuple(b)] for a, b in g.linhas]
    for c, raio, inicio, varredura in g.arcos:
        passos = max(6, int(abs(varredura) / 6))
        p.linhas.append([(c[0] + raio * math.cos(math.radians(inicio + varredura * k / passos)), c[1] + raio * math.sin(math.radians(inicio + varredura * k / passos)))
                         for k in range(passos + 1)])
    for q, graus in g.simbolos:
        if d.tipo in ("Cota de raio", "Cota de diâmetro"):   # a seta cheia encosta no arco
            u = (math.cos(math.radians(graus)), math.sin(math.radians(graus)))
            base = (q[0] - u[0] * 1.8 * mm, q[1] - u[1] * 1.8 * mm)
            p.cheios.append([tuple(q), (base[0] - u[1] * 0.5 * mm, base[1] + u[0] * 0.5 * mm), (base[0] + u[1] * 0.5 * mm, base[1] - u[0] * 0.5 * mm)])
        else:
            tique(q)
    p.textos.append((texto, tuple(g.ponto_texto), h, "centro", math.radians(g.angulo_texto)))
    return p


def partes(doc, d):
    """O que se desenha da anotação própria da metálica (solda, marca e cota de fabricação), ou None se ela é das comuns."""
    from estructo.desenho import simbolos_metalica as sm
    if d.tipo in ("Solda", "Marca"):
        return sm.partes(d, doc.escala / 1000.0)
    return partes_da_cota(doc, d) if d.tipo in TIPOS_COTA and d.modo_cota == MODO else None


# --- correntes ----------------------------------------------------------------------------------------------------------
@dataclass
class Corrente:
    ids: list[str]                                          # os objetos que ela é hoje
    pontos: list[Ponto]                                     # medidos, na ordem da direção
    direcao: Ponto                                          # unitária
    posicao: Ponto                                          # um ponto da linha de cota
    nivel: int
    textos: dict = field(default_factory=dict)              # (k) → o texto próprio do trecho k


def _esc(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1]


def ordenar(pontos, direcao: Ponto) -> list[Ponto]:
    """Pela direção, sem os que caem no mesmo lugar dela."""
    saida: list[Ponto] = []
    for q in sorted(((float(x), float(y)) for x, y in pontos), key=lambda q: _esc(q, direcao)):
        if not saida or _esc(q, direcao) - _esc(saida[-1], direcao) > JUNTO:
            saida.append(q)
    return saida


def trechos(pontos, direcao: Ponto, posicao: Ponto, nivel: int, textos: dict | None = None, altura: float = 2.0) -> list[dd.ObjetoDesenho]:
    """As cotas da corrente, uma por trecho, com a mesma cadeia."""
    pts, cadeia, saida = ordenar(pontos, direcao), uuid.uuid4().hex, []
    if len(pts) < 2:
        raise cd.ComandoRecusado("a cota precisa de dois pontos separados na direção dela")
    n = (-direcao[1], direcao[0])
    linha = _esc(posicao, n)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        comum = {"texto": (textos or {}).get(k, ""), "cadeia": cadeia, "altura_texto": altura, "modo_cota": MODO}
        if min(abs(direcao[0]), abs(direcao[1])) < 1e-9:
            saida.append(DesenhoPlanta(tipo="Cota linear", pontos=[a, b, posicao], orientacao="horizontal" if abs(direcao[1]) < 1e-9 else "vertical", **comum))
            continue
        base = min((_esc(a, n), _esc(b, n)), key=lambda v: abs(linha - v))      # os dois no pé do mais perto da linha
        p, q = ((direcao[0] * _esc(z, direcao) + n[0] * base, direcao[1] * _esc(z, direcao) + n[1] * base) for z in (a, b))
        saida.append(DesenhoPlanta(tipo="Cota alinhada", pontos=[p, q, (q[0] + n[0] * (linha - base), q[1] + n[1] * (linha - base))], **comum))
    return [dd.ObjetoDesenho(nivel=nivel, anotacao=x) for x in saida]


def grupo_de(doc, ident: str) -> list[str]:
    """Os ids que se escolhem juntos: a corrente desenhada no editor, ou o grupo que a folha gerou (corrente, chamada)."""
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None:
        return []
    if o.anotacao is not None and o.anotacao.tipo in TIPOS_COTA and o.anotacao.cadeia:
        return [x.id for x in doc.objetos if x.anotacao is not None and x.anotacao.cadeia == o.anotacao.cadeia]
    if o.conjunto:
        return [x.id for x in doc.objetos if x.conjunto == o.conjunto]
    return [ident]


def corrente_de(doc, ident: str) -> Corrente | None:
    """A corrente de cotas a que o objeto pertence, lida do desenho."""
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None:
        return None
    ids = grupo_de(doc, ident)
    objetos = [x for x in doc.objetos if x.id in set(ids)]
    if o.anotacao is not None and o.anotacao.tipo in ("Cota linear", "Cota alinhada"):
        return _das_cotas(objetos, ids)
    return _dos_tracos(doc, objetos, ids) if o.conjunto.startswith(COTA) else None


def _das_cotas(objetos, ids) -> Corrente | None:
    from estructo.desenho import cotas as ct
    d = objetos[0].anotacao
    if d.tipo == "Cota linear":
        direcao = (1.0, 0.0) if (d.orientacao or ct.orientacao_linear(*d.pontos[:3])) == "horizontal" else (0.0, 1.0)
    else:
        n = math.dist(*d.pontos[:2])
        direcao = ((d.pontos[1][0] - d.pontos[0][0]) / n, (d.pontos[1][1] - d.pontos[0][1]) / n)
        if direcao[0] < -1e-9 or abs(direcao[0]) <= 1e-9 and direcao[1] < 0:
            direcao = (-direcao[0], -direcao[1])
    pontos = ordenar([tuple(q) for x in objetos for q in x.anotacao.pontos[:2]], direcao)
    textos = {}
    for x in objetos:
        if x.anotacao.texto.strip() and not _so_numero(x.anotacao.texto):          # o número que a folha escreveu volta a ser a medida
            de = min(_esc(q, direcao) for q in x.anotacao.pontos[:2])
            textos[min(range(len(pontos)), key=lambda k: abs(_esc(pontos[k], direcao) - de))] = x.anotacao.texto
    return Corrente(ids, pontos, direcao, tuple(d.pontos[2]), objetos[0].nivel, textos)


def _so_numero(texto: str) -> bool:
    return texto.strip().replace(".", "").replace(",", "", 1).isdigit()


def _dos_tracos(doc, objetos, ids) -> Corrente | None:
    """A corrente da folha: os tiques a 45° dizem onde estão os pontos e a linha; as linhas de chamada, de onde saem."""
    mm = doc.escala / 1000.0
    retas = [x.primitiva.pontos for x in objetos if x.primitiva is not None and x.primitiva.tipo == "Linha"]
    tiques = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in retas
              if abs(abs(b[0] - a[0]) - 1.6 * mm) < 1e-3 * mm and abs(abs(b[1] - a[1]) - 1.6 * mm) < 1e-3 * mm]
    if len(tiques) < 2:
        return None
    deitada = abs(tiques[0][1] - tiques[-1][1]) < JUNTO
    k = 0 if deitada else 1
    pontos = []
    for t in tiques:
        de_pe = [q for a, b in retas if abs(a[1 - k] - b[1 - k]) > JUNTO and abs(a[k] - b[k]) < JUNTO and abs(a[k] - t[k]) < JUNTO
                 for q in (ponto_medido(a, b, mm), ponto_medido(b, a, mm))]
        longe = max(de_pe, key=lambda q: abs(q[1 - k] - t[1 - k]), default=t)
        pontos.append(tuple(longe) if abs(longe[1 - k] - t[1 - k]) > 1.3 * mm else t)
    direcao = (1.0, 0.0) if deitada else (0.0, 1.0)
    nivel = next(x.nivel for x in objetos)
    return Corrente(ids, ordenar(pontos, direcao), direcao, tiques[0], nivel)


def refazer(doc, correntes, pontos, posicao: Ponto | None = None, descricao: str = "Cota", altura: float = 0.0) -> cd.DiferencaDocumento:
    """As correntes dadas viram uma só com os pontos dados, na linha da primeira (ou em `posicao`), num passo só de desfazer."""
    c = correntes[0]
    ids = {i for x in correntes for i in x.ids}
    alturas = [x.anotacao.altura_texto for x in doc.objetos if x.id in ids and x.anotacao is not None]
    novos = trechos(pontos, c.direcao, posicao or c.posicao, c.nivel, c.textos if len(correntes) == 1 and len(pontos) == len(c.pontos) else None,
                    altura or (alturas[0] if alturas else 2.0))
    saem = cd.apagar(doc, ids)
    n = len(doc.objetos) - len(saem.apagados)
    return cd.DiferencaDocumento(descricao, doc.id, apagados=saem.apagados, criados=tuple(cd.EntradaDocumento(x.id, n + i, x) for i, x in enumerate(novos)))


def com_o_ponto(doc, ident: str, ponto: Ponto) -> cd.DiferencaDocumento:
    """Mais um ponto na corrente."""
    c = _exigir(doc, ident)
    novos = ordenar([*c.pontos, ponto], c.direcao)
    if len(novos) == len(c.pontos):
        raise cd.ComandoRecusado("a cota já tem esse ponto")
    return refazer(doc, [c], novos, descricao="Adicionar ponto à cota")


def sem_o_ponto(doc, ident: str, ponto: Ponto) -> cd.DiferencaDocumento:
    """A corrente sem o ponto mais perto do dado; com dois pontos só, ela não se desfaz."""
    c = _exigir(doc, ident)
    if len(c.pontos) < 3:
        raise cd.ComandoRecusado("a cota tem só dois pontos; para tirá-la, use Apagar")
    k = min(range(len(c.pontos)), key=lambda i: abs(_esc(c.pontos[i], c.direcao) - _esc(ponto, c.direcao)))
    return refazer(doc, [c], [q for i, q in enumerate(c.pontos) if i != k], descricao="Remover ponto da cota")


def combinar(doc, ident: str, outra: str) -> cd.DiferencaDocumento:
    """A segunda corrente entra na linha da primeira."""
    a, b = _exigir(doc, ident), _exigir(doc, outra)
    if set(a.ids) & set(b.ids):
        raise cd.ComandoRecusado("escolha outra corrente de cotas")
    if abs(_esc(a.direcao, b.direcao)) < 0.9999:
        raise cd.ComandoRecusado("as duas correntes precisam estar na mesma direção")
    return refazer(doc, [a, b], [*a.pontos, *b.pontos], descricao="Combinar cotas")


def mover_linha(doc, ident: str, posicao: Ponto) -> cd.DiferencaDocumento:
    """A linha de cota vai para `posicao`; os pontos medidos ficam."""
    c = _exigir(doc, ident)
    return refazer(doc, [c], c.pontos, posicao, "Mover linha de cota")


def trecho_de(doc, ident: str) -> int:
    """Qual trecho da corrente o objeto escreve (o do número ou da cota clicada)."""
    c, o = _exigir(doc, ident), next(x for x in doc.objetos if x.id == ident)
    pts = o.anotacao.pontos[:2] if o.anotacao is not None else o.primitiva.pontos[:2]
    if len(pts) == 1:                                       # o número da folha: o ponto dele é o começo da base
        from estructo.desenho.fonte_romans import largura_do_texto
        w = largura_do_texto(o.anotacao.texto, o.anotacao.altura_texto) * doc.escala / 2000.0
        pts = [(pts[0][0] + w * math.cos(o.anotacao.angulo), pts[0][1] + w * math.sin(o.anotacao.angulo))]
    s = sum(_esc(q, c.direcao) for q in pts) / len(pts)
    return min(range(len(c.pontos) - 1), key=lambda k: abs(s - (_esc(c.pontos[k], c.direcao) + _esc(c.pontos[k + 1], c.direcao)) / 2))


def com_o_texto(doc, ident: str, k: int, texto: str, altura: float = 0.0) -> cd.DiferencaDocumento:
    """O texto próprio do trecho k (vazio, volta a medida) e a altura dos textos da corrente (0 deixa a de hoje)."""
    c = _exigir(doc, ident)
    c.textos = {i: t for i, t in {**c.textos, k: texto.strip()}.items() if t}
    return refazer(doc, [c], c.pontos, descricao="Propriedades da cota", altura=altura)


def _exigir(doc, ident: str) -> Corrente:
    c = corrente_de(doc, ident) if ident else None
    if c is None:
        raise cd.ComandoRecusado("clique numa cota reta ou numa corrente de cotas")
    return c
