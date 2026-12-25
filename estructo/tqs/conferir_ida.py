"""T.11d: conferência do edifício montado no TQS contra o edifício de origem do Estructo. Sem Qt.

O ciclo da ida (D-657): o Estructo grava o pacote, o roteiro e os DXF de fôrmas; o Eng. Rodrigo lança os elementos no
Modelador da V22 sobre o DXF; o TQS grava o LDF de cada planta; o Estructo lê a pasta do edifício montado
(`edificio_pasta.importar`) e compara aqui. Os dois lados passam pelo mesmo `ida.pacote`, então a comparação é feita
nas unidades do Modelador (cm, tf, graus), com as mesmas convenções (centro do pilar, eixo da viga no centroide da
seção, D-590 para os lances).

Regras (D-680):
- Tolerância do item 1 da tabela de tolerâncias (coordenadas e seções): 1 mm = 0,1 cm.
- Plantas pareadas pelo nome sem acento e sem caixa; se nenhuma bater e o número for o mesmo, pela ordem de baixo para
  cima, com aviso.
- Posição absoluta (decisão do Eng. Rodrigo em 27/11/2026, D-680): nada é descontado. Se todos os pilares pareados de
  uma planta estão deslocados do mesmo vetor (folga de 1 mm), o vetor é informado uma vez, para achar a causa (DXF
  inserido fora da origem), e cada elemento continua como diferença.
- Pilar retangular com b e h trocados e ângulo 90° a mais é a mesma seção.
- Viga: b, h e o eixo (distância de cada vértice de um lado à poligonal do outro, nos dois sentidos; a ordem dos
  pontos não importa). Laje: espessura, rebaixo, o ponto interno da origem dentro do contorno do TQS e as cargas por
  área por caso (tf/m², folga 0,001).
"""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass

from estructo.geometria import poligonos as pg

TOL_CM = 0.1            # item 1 das tolerâncias: 1 mm
TOL_GRAUS = 0.01
TOL_CARGA = 1e-3        # tf/m² e tf/m
TOL_M = 1e-3            # pé-direito, m


@dataclass(frozen=True)
class Diferenca:
    planta: str             # "" quando é do edifício (pilar inteiro, plantas)
    elemento: str           # "P1", "V3", "L2", "planta"
    campo: str
    origem: str
    tqs: str

    def texto(self) -> str:
        onde = f"{self.planta}, " if self.planta else ""
        return f"{onde}{self.elemento}: {self.campo} {self.origem} no Estructo, {self.tqs} no TQS"


@dataclass
class Resultado:
    diferencas: list[Diferenca]
    avisos: list[str]
    conferidos: dict[str, int]      # "pilares", "vigas", "lajes": quantos foram pareados

    @property
    def confere(self) -> bool:
        return not self.diferencas


def _chave(nome: str) -> str:
    sem = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return "".join(sem.split()).upper()


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",")


def _xy(p) -> str:
    return f"({_n(p[0])}; {_n(p[1])})"


def parear_plantas(origem: list[dict], tqs: list[dict], avisos: list[str],
                   difs: list[Diferenca] | None = None) -> list[tuple[dict, dict]]:
    """Pares (planta da origem, planta do TQS); as que sobram são diferenças."""
    difs = [] if difs is None else difs
    por_nome = {_chave(p["nome"]): p for p in tqs}
    pares = [(o, por_nome[_chave(o["nome"])]) for o in origem if _chave(o["nome"]) in por_nome]
    if not pares and origem and len(origem) == len(tqs):
        avisos.append("nenhum nome de planta bate; plantas pareadas pela ordem de baixo para cima: "
                      + ", ".join(f"{o['nome']} = {t['nome']}" for o, t in zip(origem, tqs)))
        return list(zip(origem, tqs))
    usadas = {id(t) for _, t in pares}
    for o in origem:
        if _chave(o["nome"]) not in por_nome:
            difs.append(Diferenca(o["nome"], "planta", "planta", "existe", "não existe"))
    for t in tqs:
        if id(t) not in usadas:
            difs.append(Diferenca(t["nome"], "planta", "planta", "não existe", "existe"))
    return pares


def _por_nome(itens: list[dict]) -> dict[str, dict]:
    return {_chave(i["nome"]): i for i in itens}


def _sobras(planta: str, tipo: str, origem: dict, tqs: dict, difs: list[Diferenca]) -> list[str]:
    """Elemento de um lado só é diferença; devolve as chaves dos pareados."""
    for k in sorted(origem.keys() - tqs.keys()):
        difs.append(Diferenca(planta, origem[k]["nome"], tipo, "existe", "não existe"))
    for k in sorted(tqs.keys() - origem.keys()):
        difs.append(Diferenca(planta, tqs[k]["nome"], tipo, "não existe", "existe"))
    return sorted(origem.keys() & tqs.keys(), key=lambda k: origem[k]["nome"])


def _lances(pilar: dict, nome_planta: dict[str, str]) -> dict[str, dict]:
    """Lance por planta (chave da planta da ORIGEM, já traduzida para o par)."""
    return {nome_planta.get(_chave(lc["planta"]), _chave(lc["planta"])): lc for lc in pilar["lances"]}


def perfil(d: dict) -> str:
    """MET.21d: o nome do perfil de aço da viga ou do lance no pacote (o do TQS, se o catálogo não o tem); "" no concreto."""
    p = d.get("perfil") or {}
    return p.get("fora_do_catalogo") or p.get("nome", "")


def _mesma_secao(a: dict, b: dict) -> bool:
    if perfil(a) or perfil(b):                  # o I repete a cada 180°; o U, só na volta inteira
        volta = 180.0 if (a.get("perfil") or b["perfil"])["forma"] == "I" else 360.0
        giro = abs(a.get("angulo", 0.0) - b.get("angulo", 0.0)) % volta
        return perfil(a) == perfil(b) and min(giro, volta - giro) <= TOL_GRAUS
    if a["secao"] != b["secao"]:
        return False
    if a["secao"] == "C":
        return abs(a["b"] - b["b"]) <= TOL_CM
    if a["secao"] == "P":
        # forma pelo contorno relativo ao centro (a posição é conferida à parte, com a translação da planta)
        pa = [(x - a["centro"][0], y - a["centro"][1]) for x, y in a["poligono"]]
        pb = [(x - b["centro"][0], y - b["centro"][1]) for x, y in b["poligono"]]
        return afastamento_dos_eixos(pa + pa[:1], pb + pb[:1]) <= TOL_CM

    def ang(x):                                  # retangular: ângulo módulo 180°
        return x % 180.0

    def iguais(x, y):
        d = abs(ang(x) - ang(y))
        return min(d, 180.0 - d) <= TOL_GRAUS
    direto = abs(a["b"] - b["b"]) <= TOL_CM and abs(a["h"] - b["h"]) <= TOL_CM and iguais(a["angulo"], b["angulo"])
    trocado = (abs(a["b"] - b["h"]) <= TOL_CM and abs(a["h"] - b["b"]) <= TOL_CM
               and iguais(a["angulo"] + 90.0, b["angulo"]))
    return direto or trocado


def _secao_txt(lc: dict) -> str:
    if perfil(lc):
        return perfil(lc) + (f" a {_n(lc['angulo'])}°" if abs(lc["angulo"]) > TOL_GRAUS else "")
    if lc["secao"] == "C":
        return f"Ø{_n(lc['b'])}"
    if lc["secao"] == "P":
        return f"poligonal de {len(lc['poligono'])} vértices, área {_n(pg.area(lc['poligono']))} cm²"
    return f"{_n(lc['b'])} × {_n(lc['h'])}" + (f" a {_n(lc['angulo'])}°" if abs(lc["angulo"]) > TOL_GRAUS else "")


def translacao(pares_pilares: list[tuple[tuple[float, float], tuple[float, float]]]) -> tuple[float, float] | None:
    """O vetor (cm) comum a todos os pares (centro na origem, centro no TQS), ou None se não houver um comum ou se ele
    for menor que a tolerância."""
    if not pares_pilares:
        return None
    dx, dy = (pares_pilares[0][1][0] - pares_pilares[0][0][0], pares_pilares[0][1][1] - pares_pilares[0][0][1])
    if math.hypot(dx, dy) <= TOL_CM:
        return None
    for o, t in pares_pilares[1:]:
        if math.hypot(t[0] - o[0] - dx, t[1] - o[1] - dy) > TOL_CM:
            return None
    return (dx, dy)


def _dist_ponto_segmento(p, a, b) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    n2 = ax * ax + ay * ay
    t = 0.0 if n2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / n2))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def _dist_poligonal(p, pontos) -> float:
    if len(pontos) == 1:
        return math.dist(p, pontos[0])
    return min(_dist_ponto_segmento(p, a, b) for a, b in zip(pontos, pontos[1:]))


def afastamento_dos_eixos(a: list, b: list) -> float:
    """Maior distância (cm) de um vértice de uma poligonal à outra, nos dois sentidos (Hausdorff pelos vértices)."""
    return max(max(_dist_poligonal(p, b) for p in a), max(_dist_poligonal(p, a) for p in b))


def conferir(origem: dict, tqs: dict) -> Resultado:
    """Compara dois pacotes de ida (`ida.pacote`): o do edifício do Estructo e o do edifício lido do TQS."""
    difs: list[Diferenca] = []
    avisos: list[str] = []
    contagem = {"plantas": 0, "pilares": 0, "vigas": 0, "lajes": 0}
    pares = parear_plantas(origem["plantas"], tqs["plantas"], avisos, difs)
    contagem["plantas"] = len(pares)
    # chave da planta do TQS → chave da planta da origem (para os lances e nasce/morre dos pilares)
    traduz = {_chave(t["nome"]): _chave(o["nome"]) for o, t in pares}
    proprio = {_chave(o["nome"]): _chave(o["nome"]) for o, _ in pares}
    nome_origem = {_chave(o["nome"]): o["nome"] for o, _ in pares}
    for o, t in pares:
        if abs(o["pe_direito"] - t["pe_direito"]) > TOL_M:
            difs.append(Diferenca(o["nome"], "planta", "pé-direito (m)", _n(o["pe_direito"]), _n(t["pe_direito"])))
        if o["repeticoes"] != t["repeticoes"]:
            difs.append(Diferenca(o["nome"], "planta", "repetições", str(o["repeticoes"]), str(t["repeticoes"])))

    # pilares e a translação de cada planta
    po, pt = _por_nome(origem["pilares"]), _por_nome(tqs["pilares"])
    comuns = _sobras("", "pilar", po, pt, difs)
    contagem["pilares"] = len(comuns)
    centros: dict[str, list] = {}
    for k in comuns:
        lo, lt = _lances(po[k], proprio), _lances(pt[k], traduz)
        for kp in lo.keys() & lt.keys():
            centros.setdefault(kp, []).append((tuple(lo[kp]["centro"]), tuple(lt[kp]["centro"])))
    for kp, cs in centros.items():
        d = translacao(cs) if len(cs) >= 2 else None
        if d is not None:
            avisos.append(f"{nome_origem.get(kp, kp)}: a planta inteira no TQS está transladada de ({_n(d[0])}; "
                          f"{_n(d[1])}) cm em relação à do Estructo (DXF inserido fora da origem?); as posições são "
                          "cobradas no absoluto (D-680)")
    for k in comuns:
        a, b = po[k], pt[k]
        nome = a["nome"]
        for campo in ("nasce", "morre"):
            if _chave(a[campo]) != traduz.get(_chave(b[campo]), _chave(b[campo])):
                difs.append(Diferenca("", nome, campo, a[campo] or "—", b[campo] or "—"))
        lo, lt = _lances(a, proprio), _lances(b, traduz)
        for kp in sorted(lo.keys() - lt.keys()):
            difs.append(Diferenca(nome_origem.get(kp, kp), nome, "lance", "existe", "não existe"))
        for kp in sorted(lt.keys() - lo.keys()):
            difs.append(Diferenca(nome_origem.get(kp, kp), nome, "lance", "não existe", "existe"))
        for kp in sorted(lo.keys() & lt.keys()):
            x, y = lo[kp], lt[kp]
            planta = nome_origem.get(kp, kp)
            if not _mesma_secao(x, y):
                difs.append(Diferenca(planta, nome, "seção (cm)", _secao_txt(x), _secao_txt(y)))
            cy = tuple(y["centro"])
            if math.dist(x["centro"], cy) > TOL_CM:
                difs.append(Diferenca(planta, nome, f"centro (cm), afastado {_n(math.dist(x['centro'], cy))} cm",
                                      _xy(x["centro"]), _xy(cy)))

    for o, t in pares:
        planta = o["nome"]
        vo, vt = _por_nome(o["vigas"]), _por_nome(t["vigas"])
        comuns = _sobras(planta, "viga", vo, vt, difs)
        contagem["vigas"] += len(comuns)
        for k in comuns:
            a, b = vo[k], vt[k]
            if perfil(a) != perfil(b):
                difs.append(Diferenca(planta, a["nome"], "perfil", perfil(a) or "concreto", perfil(b) or "concreto"))
            for campo in () if perfil(a) or perfil(b) else ("b", "h"):
                if abs(a[campo] - b[campo]) > TOL_CM:
                    difs.append(Diferenca(planta, a["nome"], f"{campo} (cm)", _n(a[campo]), _n(b[campo])))
            if abs(a.get("dfs", 0.0) - b.get("dfs", 0.0)) > TOL_CM:
                difs.append(Diferenca(planta, a["nome"], "rebaixo DFS (cm)", _n(a["dfs"]), _n(b["dfs"])))
            afast = afastamento_dos_eixos(a["pontos"], b["pontos"])
            if afast > TOL_CM:
                difs.append(Diferenca(planta, a["nome"], "eixo", f"{len(a['pontos'])} pontos",
                                      f"{len(b['pontos'])} pontos, afastado até {_n(afast)} cm"))
            ca, cb = _cargas_viga(a), _cargas_viga(b)
            for caso in sorted(ca.keys() | cb.keys()):
                if abs(ca.get(caso, 0.0) - cb.get(caso, 0.0)) > TOL_CARGA:
                    difs.append(Diferenca(planta, a["nome"], f"carga linear {caso} (tf/m)",
                                          _n(ca.get(caso, 0.0), 3), _n(cb.get(caso, 0.0), 3)))
        lo, lt = _por_nome(o["lajes"]), _por_nome(t["lajes"])
        comuns = _sobras(planta, "laje", lo, lt, difs)
        contagem["lajes"] += len(comuns)
        for k in comuns:
            a, b = lo[k], lt[k]
            for campo, rotulo in (("espessura", "espessura (cm)"), ("rebaixo", "rebaixo (cm)")):
                if abs(a[campo] - b[campo]) > TOL_CM:
                    difs.append(Diferenca(planta, a["nome"], rotulo, _n(a[campo]), _n(b[campo])))
            contorno = b["contorno"]
            if pg.ponto_no_poligono(tuple(a["ponto"]), contorno) != pg.DENTRO:
                difs.append(Diferenca(planta, a["nome"], "contorno", f"com o ponto {_xy(a['ponto'])} dentro",
                                      "sem esse ponto dentro"))
            for caso in sorted(a["cargas"].keys() | b["cargas"].keys()):
                x, y = a["cargas"].get(caso, 0.0), b["cargas"].get(caso, 0.0)
                if abs(x - y) > TOL_CARGA:
                    difs.append(Diferenca(planta, a["nome"], f"carga {caso} (tf/m²)", _n(x, 3), _n(y, 3)))
    return Resultado(difs, avisos, contagem)


def _cargas_viga(v: dict) -> dict[str, float]:
    """Carga linear da viga inteira por caso (as de trecho ficam de fora: no TQS elas viram carga da planta)."""
    soma: dict[str, float] = {}
    for c in v.get("cargas", ()):
        if c.get("trecho") is None:
            soma[c["caso"]] = soma.get(c["caso"], 0.0) + c["valor"]
    return soma


def linhas(res: Resultado) -> list[tuple[str, str]]:
    """Linhas (rótulo, texto) para a janela de consulta."""
    c = res.conferidos
    saida = [("Conferidos", f"{c['plantas']} plantas, {c['pilares']} pilares, {c['vigas']} vigas, {c['lajes']} lajes"),
             ("Resultado", "o lançamento no TQS confere com o Estructo (1 mm)" if res.confere
              else f"{len(res.diferencas)} diferenças")]
    saida += [("Diferença", d.texto()) for d in res.diferencas]
    saida += [("Aviso", a) for a in res.avisos]
    return saida


def processado_no_tqs(arq_montado, pasta_tqs) -> bool:
    """O edifício foi processado no TQS depois da montagem? Mesmo com `processado: false` no tqs_edificio.json, vale o
    processamento feito à mão no TQS (1ª rodada na V26, 29/11/2026: o .bat parou, o Eng. Rodrigo definiu os
    cruzamentos e processou no TQS). Critério: algum .LDF de planta gravado depois do tqs_edificio.json e nenhum
    ERROS.TXT na raiz mais novo que o último LDF (o gerenciador grava o ERROS.TXT na raiz quando o processamento
    para)."""
    from pathlib import Path
    arq, raiz = Path(arq_montado), Path(pasta_tqs)
    try:
        desde = arq.stat().st_mtime
        ldfs = [p.stat().st_mtime for sub in raiz.iterdir() if sub.is_dir() for p in sub.glob("*.LDF")]
    except OSError:
        return False
    novos = [t for t in ldfs if t >= desde]
    if not novos:
        return False
    erros = raiz / "ERROS.TXT"
    return not (erros.is_file() and erros.stat().st_mtime >= max(novos))
