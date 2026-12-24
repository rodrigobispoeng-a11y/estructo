"""Onde cai uma carga lançada num ponto da planta (frente de cargas, 22/11/2026, pedido do Eng. Rodrigo; D-466).

Regra de bloqueio: a carga pontual só se lança na projeção de um elemento estrutural da planta que a recebe (pilar,
viga ou laje, D-461); nunca sobre furo de laje (vazio) ou abertura, nem diretamente sobre fundação (sapata ou bloco:
a carga chega à fundação pelo pilar). A carga de cobertura é a exceção (D-464: pode passar da estrutura, como um
beiral, e vai ao apoio mais próximo). Sem Qt.
"""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg

PERMITIDOS = ("Pilar", "Viga", "Laje")


def _dentro(ponto, contorno) -> bool:
    pts = [tuple(map(float, q)) for q in contorno or ()]
    return len(pts) >= 3 and pg.ponto_no_poligono(ponto, pts) == pg.DENTRO


def _contornos_dos_pilares(edificio, pav):
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import lance_no_nivel
    for pilar in edificio.pilares:
        lance = lance_no_nivel(edificio, pilar, pav.id)          # o que sobe ou, se morre aqui, o que chega
        if lance is None:
            continue
        try:
            yield pilar, list(contorno_do_pilar(pilar, lance))
        except (TypeError, ValueError, IndexError):
            continue


class ContornosDosPilares:
    """I4 (11/12/2026, desempenho): os contornos de `_contornos_dos_pilares` guardados à medida que saem, para várias
    cargas do mesmo pavimento (a validação refazia os 143 pilares do OBRA-7 para cada carga pontual). Percorrer de
    novo devolve os mesmos itens, na mesma ordem, e um erro no meio sobe de novo no mesmo ponto: o mesmo de chamar o
    gerador a cada vez."""

    def __init__(self, edificio, pav) -> None:
        self._gerador = _contornos_dos_pilares(edificio, pav)
        self._itens: list = []
        self._erro: BaseException | None = None
        self._fim = False
        self._pav = pav
        self._vazios: list | None = None

    def vazios(self) -> list:
        """MS.4 (11/12/2026, modelador sem travar): as aberturas e os furos das lajes do pavimento, na ordem de
        `onde_cai`, com a caixa de cada um, uma vez para todas as cargas (a laje nervurada tem centenas de furos). O
        ponto fora da caixa não está DENTRO do contorno: a mesma resposta de `_dentro` sem percorrer os lados."""
        if self._vazios is None:
            saida = []
            for a in getattr(self._pav, "aberturas", ()):
                saida.append((a.id, f"sobre a abertura {a.nome}", a.contorno))
            for laje in self._pav.lajes:
                for furo in laje.furos or ():
                    saida.append((laje.id, f"sobre um furo (vazio) da laje {laje.nome}", furo))
            self._vazios = []
            for ident, motivo, contorno in saida:
                pts = [tuple(map(float, q)) for q in contorno or ()]
                if len(pts) < 3:
                    continue
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                self._vazios.append((min(xs), min(ys), max(xs), max(ys), ident, motivo, pts))
        return self._vazios

    def __iter__(self):
        i = 0
        while True:
            if i < len(self._itens):
                yield self._itens[i]
                i += 1
                continue
            if self._erro is not None:
                raise self._erro
            if self._fim:
                return
            try:
                item = next(self._gerador)
            except StopIteration:
                self._fim = True
                return
            except Exception as erro:  # noqa: BLE001 (guardado e repetido no mesmo ponto)
                self._erro = erro
                raise
            self._itens.append(item)


# MS.5b (12/12/2026, modelador sem travar): o contorno de cada pilar no nível da planta só lê o próprio pilar e os campos
# simples das plantas (ocorrências e lances); fica guardado por esses valores. Lugar: (planta, pilar); valor: (contorno,
# caixa) ou None (sem lance no nível ou contorno que não sai), ou a falha de `lance_no_nivel`, que sobe no mesmo ponto
# em que subia no gerador.
_MEMO_CONTORNOS = None


def contornos_pelo_valor(edificio, pav) -> list:
    """[(pilar, contorno, caixa) ou a falha guardada], na ordem de `_contornos_dos_pilares`, com os mesmos itens."""
    global _MEMO_CONTORNOS
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.assinaturas import MemoPeloValor, assinatura, escalares_das_plantas
    from estructo.modelo.elementos import lance_no_nivel
    if _MEMO_CONTORNOS is None:
        _MEMO_CONTORNOS = MemoPeloValor()
    memo = _MEMO_CONTORNOS
    plantas = escalares_das_plantas(edificio)
    saida: list = []
    for pilar in edificio.pilares:
        lugar, chave = (pav.id, pilar.id), (assinatura(pilar), plantas)
        achou, valor = memo.achar(lugar, chave)
        if not achou:
            try:
                lance = lance_no_nivel(edificio, pilar, pav.id)
            except Exception as erro:  # noqa: BLE001 (guardada e repetida no mesmo ponto, como o gerador)
                valor = erro
            else:
                valor = None
                if lance is not None:
                    try:
                        contorno = list(contorno_do_pilar(pilar, lance))
                    except (TypeError, ValueError, IndexError):
                        contorno = None
                    if contorno is not None:
                        try:
                            xs, ys = [float(q[0]) for q in contorno], [float(q[1]) for q in contorno]
                            caixa = (min(xs), min(ys), max(xs), max(ys)) if xs else None
                        except (TypeError, ValueError, IndexError):
                            caixa = None
                        valor = (contorno, caixa)
            memo.guardar(lugar, chave, valor)
        if isinstance(valor, Exception):
            saida.append(valor)
            break                               # o gerador para na falha
        if valor is not None:
            saida.append((pilar, valor[0], valor[1]))
    return saida


def no_pilar(ponto, contornos: list) -> bool:
    """O ponto em algum pilar de `contornos_pelo_valor` (a parte do meio de `onde_cai`); a falha guardada sobe aqui. A
    caixa a mais de 2·TOL do ponto: o ponto está FORA do contorno (a mesma regra de `ponto_no_poligono`, PG.23)."""
    x, y = ponto
    f = 2.0 * pg.TOL
    for item in contornos:
        if isinstance(item, Exception):
            raise item
        _pilar, contorno, caixa = item
        if len(contorno) < 3:
            continue
        if caixa is not None and not (caixa[0] - f <= x <= caixa[2] + f and caixa[1] - f <= y <= caixa[3] + f):
            continue
        if pg.ponto_no_poligono(ponto, contorno) != pg.FORA:
            return True
    return False


def onde_cai(edificio, pav, ponto, contornos=None) -> tuple[str, str, str]:
    """(tipo, id, motivo): tipo em PERMITIDOS quando pode; senão "" e o motivo do bloqueio. `contornos`: um
    `ContornosDosPilares` do mesmo pavimento, para várias chamadas seguidas (I4)."""
    ponto = (float(ponto[0]), float(ponto[1]))
    achado = sobre_vazio(pav, ponto, contornos)
    if achado is not None:
        return achado
    for pilar, contorno in (contornos if contornos is not None else _contornos_dos_pilares(edificio, pav)):
        if len(contorno) >= 3 and pg.ponto_no_poligono(ponto, contorno) != pg.FORA:
            return "Pilar", pilar.id, ""
    return fora_dos_pilares(pav, ponto)


def sobre_vazio(pav, ponto, contornos=None) -> tuple[str, str, str] | None:
    """A primeira parte de `onde_cai` (antes dos pilares): o vazio (abertura ou furo de laje) sob o ponto; None se não
    há. Só lê a planta (MS.5b, 12/12/2026: a validação guarda pelo valor dela)."""
    x, y = ponto
    if isinstance(contornos, ContornosDosPilares) and contornos._pav is pav:
        for x0, y0, x1, y1, ident, motivo, pts in contornos.vazios():
            if x0 <= x <= x1 and y0 <= y <= y1 and pg.ponto_no_poligono(ponto, pts) == pg.DENTRO:
                return "", ident, motivo
        return None
    for a in getattr(pav, "aberturas", ()):
        if _dentro(ponto, a.contorno):
            return "", a.id, f"sobre a abertura {a.nome}"
    for laje in pav.lajes:
        for furo in laje.furos or ():
            if _dentro(ponto, furo):
                return "", laje.id, f"sobre um furo (vazio) da laje {laje.nome}"
    return None


def fora_dos_pilares(pav, ponto) -> tuple[str, str, str]:
    """A última parte de `onde_cai` (o ponto fora dos vazios e dos pilares): viga, fundação, laje ou fora. Só lê a
    planta (MS.5b)."""
    from estructo.modelo import blocos as bl
    from estructo.modelo import sapatas as sp
    for viga in pav.vigas:
        pts = [tuple(map(float, q)) for q in viga.pontos]
        if any(pg.distancia_ponto_segmento(ponto, a, b) <= float(viga.b) / 2 + pg.TOL for a, b in zip(pts, pts[1:])):
            return "Viga", viga.id, ""
    for f in getattr(pav, "sapatas", ()):
        try:
            if _dentro(ponto, sp.contorno_na_planta(f)):
                return "", f.id, f"diretamente sobre a fundação {f.nome} (a carga chega a ela pelo pilar)"
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    for f in getattr(pav, "tubuloes", ()):
        try:
            if math.dist(ponto, f.origem) <= float(f.fuste) / 2.0:
                return "", f.id, f"diretamente sobre a fundação {f.nome} (a carga chega a ela pelo pilar)"
        except (TypeError, ValueError):
            continue
    for f in getattr(pav, "blocos", ()):
        try:
            if _dentro(ponto, bl.contorno_na_planta(f)):
                return "", f.id, f"diretamente sobre a fundação {f.nome} (a carga chega a ela pelo pilar)"
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    for laje in pav.lajes:
        if len(laje.contorno) >= 3 and pg.ponto_no_poligono(ponto, [tuple(map(float, q)) for q in laje.contorno]) \
                != pg.FORA:
            return "Laje", laje.id, ""
    return "", "", "fora da projeção de pilar, viga ou laje desta planta"


def linha_sobre_vazio(pav, pontos, passo: float = 0.05) -> str:
    """D-466/D-467: motivo do bloqueio se a polilinha passa por dentro de uma abertura ou de um furo de laje; "" se não.
    Confere pontos a cada `passo` (m) e os vértices (a borda do vazio não bloqueia)."""
    import math
    vazios = [(f"a abertura {a.nome}", a.contorno) for a in getattr(pav, "aberturas", ())]
    vazios += [(f"um furo da laje {lj.nome}", f) for lj in pav.lajes for f in (lj.furos or ())]
    pts = [tuple(map(float, q)) for q in pontos]
    amostras = list(pts)
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a, b) / passo))
        amostras += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n)]
    for nome, contorno in vazios:
        if any(_dentro(q, contorno) for q in amostras):
            return f"passa sobre {nome}"
    return ""


MENSAGEM_RESERVATORIO_FORA = "a carga deve estar contida inteiramente na laje"


def reservatorio_na_laje(pav, centro, diametro: float, n: int = 72) -> tuple[str, str]:
    """(id da laje, motivo): o círculo do reservatório (centro e diâmetro, m) tem de estar contido inteiramente numa
    laje da planta, fora de furo e de abertura (pedido do Eng. Rodrigo, 23/11/2026 10h33). Confere o centro e `n`
    pontos do contorno do círculo; a borda da laje não bloqueia. Sem laje: ("", MENSAGEM_RESERVATORIO_FORA)."""
    import math
    cx, cy, r = float(centro[0]), float(centro[1]), max(float(diametro), 0.0) / 2
    amostras = [(cx, cy)] + [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                             for i in range(n)]
    vazios = [a.contorno for a in getattr(pav, "aberturas", ())]
    for laje in pav.lajes:
        contorno = [tuple(map(float, q)) for q in laje.contorno]
        if len(contorno) < 3:
            continue
        if all(pg.ponto_no_poligono(q, contorno) != pg.FORA for q in amostras) and not any(
                _dentro(q, v) for v in [*vazios, *(laje.furos or ())] for q in amostras):
            return laje.id, ""
    return "", MENSAGEM_RESERVATORIO_FORA
