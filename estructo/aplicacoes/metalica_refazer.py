"""Refazer do modelo o desenho da peça metálica, mantendo o que foi editado à mão (MET.30b, 25/12/2026). Sem Qt.

O desenho novo sai do modelo de agora. Por cima dele voltam:

- o que se desenhou à mão (cotas, marcas, soldas, textos, linhas): cada ponto vai para onde foi a chapa, o furo ou a ponta do perfil em que ele
  estava, e o que está fora da peça mantém a distância no papel;
- o que se mudou no que a folha gerou (apagar uma cota, trocar um texto, mover uma chamada): repetido na cota ou na chamada correspondente;
- as vistas, os cortes e os detalhes criados no editor, desenhados de novo com a peça de agora, as vistas movidas e a escala escolhida.

O que não tem mais lugar (a chapa saiu do modelo) fica onde estava e entra nos avisos. Para saber o que foi editado, o documento guarda em
`aplicacao["originais"]` só os objetos gerados que alguém mudou, como a folha os fez (`originais`)."""
from __future__ import annotations

import copy
import dataclasses
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np

from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_propriedades as mp
from estructo.aplicacoes import metalica_vistas_da_peca as vp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import projecao_metalica as pj
from estructo.desenho import simbolos_metalica as sm

DESCRICAO = "Refazer do modelo"
PERTO = 1.0                                                 # mm da peça: o ponto está na chapa, no furo ou na ponta do perfil
MESMO_CORTE = 600.0                                         # mm: até onde o plano de um corte gerado pode ter andado
MESMO_LUGAR_MM = 25.0                                       # mm de papel: até onde se procura o objeto correspondente


# --- o que foi editado no que a folha gerou -------------------------------------------------------------------------------
def gerados(doc) -> set[str]:
    a = doc.aplicacao or {}
    return set(a.get("objetos") or ()) | {i for c in a.get("criadas") or () for i in c["objetos"]}


def iguais(a, b, folga: float = 2e-6) -> bool:
    """O mesmo objeto, a menos do arredondamento."""
    if a == b:
        return True
    return a is not None and b is not None and _parecidos(pj.para_dict(a), pj.para_dict(b), folga)


def _parecidos(a, b, folga: float) -> bool:
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_parecidos(v, b[k], folga) for k, v in a.items() if k != "id")
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_parecidos(x, y, folga) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= folga
    return a == b


def _base_de(doc) -> dict:
    """{id: objeto como a folha o fez}, do documento guardado."""
    base = {o.id: o for o in doc.objetos if o.id in gerados(doc)}
    return base | {o.id: o for o in pj.de_dicts((doc.aplicacao or {}).get("originais") or ())}


def _com_a_base(doc, base: dict):
    """O documento sem as edições: os objetos gerados como a folha os fez."""
    copia = copy.copy(doc)
    ids = gerados(doc)
    copia.objetos = [o for o in doc.objetos if o.id not in ids] + [base[i] for i in ids if i in base]
    return copia


def base_do_desenho(antes, acoes=()) -> dict:
    """{id: objeto como a folha o fez}, no lugar e na escala em que ele estaria sem edição. `acoes`: as diferenças feitas no editor desde
    `antes`, na ordem."""
    base, doc = _base_de(antes), copy.copy(antes)
    doc.objetos, doc.niveis, doc.aplicacao = list(antes.objetos), list(antes.niveis), copy.deepcopy(antes.aplicacao)
    for dif in acoes:
        campos = {c: (x, y) for c, x, y in dif.propriedades}
        if "escala" in campos:                               # os textos gerados andam com a escala: isso não é edição
            base |= {e.id: e.depois for e in ms.com_a_edicao(_com_a_base(doc, base), campos["escala"][1]).alterados if e.id in base}
        velhas = {v["nome"]: v for v in pj.projecoes(doc)}
        do_objeto = pj.vista_do_objeto(doc) if "aplicacao" in campos else {}
        era = copy.copy(doc)
        cd.aplicar(doc, dif)
        if "aplicacao" not in campos:
            continue
        for v in pj.projecoes(doc):                          # «Mover vista» também não é
            w = velhas.get(v["nome"])
            if w is not None and not v["nome"].startswith(pj.CRIADA) and abs(v["k"] - w["k"]) > 1e-9:      # nem a escala dela (MET.30d)
                base |= mp.levar_gerados(era, w, v, [base[i] for i, nome in do_objeto.items() if nome == v["nome"] and i in base], doc.aplicacao)
                continue
            dx, dy = (0.0, 0.0) if w is None else (v["o"][0] - w["o"][0], v["o"][1] - w["o"][1])
            if (dx or dy) and dif.alterados:
                base |= {i: pj.deslocado(base[i], dx, dy) for i, nome in do_objeto.items() if nome == v["nome"] and i in base}
        ids = gerados(doc)
        base |= {e.id: e.objeto for e in dif.criados if e.id in ids}
        base |= {o.id: o for o in pj.de_dicts(doc.aplicacao.get("originais") or ()) if o.id not in base or any(e.id == o.id for e in dif.criados)}
        base = {i: o for i, o in base.items() if i in ids}
    return base


def originais(antes, depois, acoes=None) -> list[dict]:
    """O que vai em `aplicacao["originais"]` de `depois`."""
    if acoes is None:
        acoes = [cd.DiferencaDocumento(propriedades=(("escala", antes.escala, depois.escala),))] if antes.escala != depois.escala else []
    base, atual, ids = base_do_desenho(antes, acoes), {o.id: o for o in depois.objetos}, gerados(depois)
    return [pj.para_dict(o) for i, o in base.items() if i in ids and not iguais(o, atual.get(i))]


# --- para onde foi cada parte da peça ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Marco:
    """Uma borda de chapa, a ponta do perfil ou um furo: onde estava e onde está (mm)."""
    antes: np.ndarray                                       # (n, 3): os cantos da borda ou o centro do furo
    depois: np.ndarray | None                               # None: saiu do modelo
    raio: float = 0.0
    parte: int = 0


class Ancoras:
    def __init__(self, velhas: dict, novas: dict) -> None:
        self.nomes: dict[str, str] = {}                     # marca da chapa antes → agora
        self.sairam: list[str] = []
        self.entraram: list[str] = []
        a, b = velhas["corpos"], novas["corpos"]
        self.par = _pares(a, b)
        self.marcos: list[_Marco] = []
        for k, c in enumerate(a):
            lo, hi = np.array(c[2:5], float), np.array(c[5:8], float)
            n = self.par.get(k)
            if n is None:
                self.sairam.append(c[0] or c[1])
            else:
                self.nomes.setdefault(c[0], b[n][0])
            novo = None if n is None else (np.array(b[n][2:5], float), np.array(b[n][5:8], float))
            self.marcos.append(_Marco(_cantos(lo, hi), None if novo is None else _cantos(*novo), parte=k))
        self.entraram = [b[n][0] or b[n][1] for n in range(len(b)) if n not in self.par.values()]
        furos = defaultdict(list)
        for f in novas["furos"]:
            furos[f[0]].append(f)
        for k in range(len(a)):
            meus = [f for f in velhas["furos"] if f[0] == k]
            for f, g in _furos_iguais(meus, furos.get(self.par.get(k), []) if k in self.par else [], a[k], b[self.par[k]] if k in self.par else None):
                self.marcos.append(_Marco(np.array([f[1:4]], float), None if g is None else np.array([g[1:4]], float), f[4] / 2.0, k))
        ca, cb = velhas.get("cantos") or [], novas.get("cantos") or []
        if len(ca) == len(cb):
            self.marcos += [_Marco(np.array([x], float), np.array([y], float)) for x, y in zip(ca, cb)]
        self.mudou = velhas != novas

    def ao_longo(self, v: dict, q: tuple[float, float], n: int) -> tuple[float, bool]:
        """(a coordenada nova de q na direção n da vista, a parte dela saiu do modelo). q em mm ao longo de `direita` e `cima`."""
        eixos = np.column_stack([v["direita"], v["cima"]]).astype(float)
        melhor = None
        for m in self.marcos:
            p = m.antes @ eixos
            lo, hi = p.min(0), p.max(0)
            tamanho = float(np.prod(hi - lo + 1.0))
            if m.raio:                                       # o centro ou a borda do furo
                d = math.hypot(q[0] - p[0][0], q[1] - p[0][1])
                junto = d <= m.raio + PERTO or abs(q[n] - p[0][n]) <= PERTO
                candidatos = [(float(p[0][n]), 0.0 if d <= m.raio + PERTO else abs(q[1 - n] - p[0][1 - n]) if junto else d, junto, None)]
            else:
                lado = max(lo[1 - n] - q[1 - n], q[1 - n] - hi[1 - n], 0.0)
                candidatos = [(float(e), float(math.hypot(q[n] - e, lado)) if abs(q[n] - e) > PERTO else lado, abs(q[n] - e) <= PERTO, borda)
                              for borda, e in ((0, lo[n]), (1, hi[n]))]
            for e, d, junto, borda in candidatos:
                chave = (not junto, round(d, 1), tamanho)
                if melhor is None or chave < melhor[0]:
                    melhor = (chave, m, e, borda)
        if melhor is None:
            return q[n], False
        _c, m, e, borda = melhor
        if m.depois is None:                                 # a parte saiu: pelo perfil, que continua
            perfil = self.marcos[0]
            if perfil is m or perfil.depois is None:
                return q[n], True
            p, r = (perfil.antes @ eixos)[:, n], (perfil.depois @ eixos)[:, n]
            return q[n] + (float(r.min() - p.min()) if abs(q[n] - p.min()) <= abs(q[n] - p.max()) else float(r.max() - p.max())), True
        r = (m.depois @ eixos)[:, n]
        novo = float(r[0]) if borda is None else float(r.min() if borda == 0 else r.max())
        return q[n] + novo - e, False


def _cantos(lo, hi) -> np.ndarray:
    return np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def _pares(a, b) -> dict[int, int]:
    """{parte de antes: a de agora}: o mesmo tipo, de preferência a mesma marca, a que menos andou e menos mudou de tamanho."""
    from scipy.optimize import linear_sum_assignment
    if not a or not b:
        return {}
    custo = np.full((len(a), len(b)), 1e6)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            if x[1] != y[1] or (i == 0) != (j == 0):         # o perfil da peça é o primeiro
                continue
            p, q = np.array(x[2:8], float), np.array(y[2:8], float)
            anda, muda = float(np.abs((p[:3] + p[3:] - q[:3] - q[3:]) / 2).sum()), float(np.abs((p[3:] - p[:3]) - (q[3:] - q[:3])).sum())
            if i == 0 or x[0] == y[0] or muda < 0.5 * float((p[3:] - p[:3]).sum()):
                custo[i, j] = anda + 2.0 * muda + (0.0 if x[0] == y[0] else 300.0)
    return {int(i): int(j) for i, j in zip(*linear_sum_assignment(custo)) if custo[i, j] < 1e6}


def _furos_iguais(velhos, novos, dono, dono_novo) -> list:
    """[(furo de antes, o de agora ou None)] da mesma parte, pelo lugar dentro dela."""
    if not novos or dono_novo is None:
        return [(f, None) for f in velhos]
    from scipy.optimize import linear_sum_assignment

    def no_dono(f, c) -> np.ndarray:                          # do canto mais perto, para a chapa que cresceu
        p, lo, hi = np.array(f[1:4], float), np.array(c[2:5], float), np.array(c[5:8], float)
        return np.concatenate([p - lo, hi - p])
    custo = np.array([[float(np.minimum(*np.abs(no_dono(f, dono) - no_dono(g, dono_novo)).reshape(2, 3)).sum()) + 0.1 * float(np.abs(np.array(f[1:4]) - g[1:4]).sum())
                       + 5.0 * abs(f[4] - g[4]) for g in novos] for f in velhos]) if velhos else np.zeros((0, len(novos)))
    achados = {int(i): int(j) for i, j in zip(*linear_sum_assignment(custo))} if velhos else {}
    return [(f, novos[achados[k]] if k in achados else None) for k, f in enumerate(velhos)]


# --- de um desenho ao outro ---------------------------------------------------------------------------------------------------
@dataclass
class _Mapa:
    """Leva os pontos do desenho editado ao refeito."""
    velho: object                                           # o documento editado
    ancoras: Ancoras
    novas: dict[str, dict]                                  # nome da vista no editado → projeção no refeito
    fator: float = 1.0                                      # da escala do refeito sobre a do editado
    perdidos: set = field(default_factory=set)              # vistas que saíram

    def vista(self, p) -> dict | None:
        vs = pj.projecoes(self.velho)
        return min(vs, key=lambda v: (pj.longe(v["caixa"], p), (v["caixa"][2] - v["caixa"][0]) * (v["caixa"][3] - v["caixa"][1])), default=None)

    def leva(self, p, v: dict | None = None) -> tuple[tuple[float, float], bool]:
        """(o ponto no refeito, se a parte em que ele estava saiu do modelo). Fora do contorno da vista, a distância no papel."""
        v = v or self.vista(p)
        w = self.novas.get(v["nome"]) if v else None
        if w is None:
            return tuple(p), v is not None
        dentro = [min(max(p[n], v["caixa"][n]), v["caixa"][n + 2]) for n in (0, 1)]
        q, saiu = pj.na_vista(v, dentro), False
        novo = []
        for n in (0, 1):
            x, s = self.ancoras.ao_longo(v, q, n)
            novo.append(x)
            saiu |= s
        r = pj.no_desenho(w, *novo)
        return (r[0] + (p[0] - dentro[0]) * self.fator, r[1] + (p[1] - dentro[1]) * self.fator), saiu

    def desvio(self, p, v: dict | None = None) -> tuple[float, float]:
        q, _saiu = self.leva(p, v)
        return q[0] - p[0], q[1] - p[1]


def _pontos(o) -> list:
    return list((o.primitiva or o.anotacao).pontos)


def _centro(o) -> tuple[float, float]:
    c = dd.caixa_objeto(o)
    if c is not None:
        return (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    pts = _pontos(o)
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


@dataclass
class _Mao:
    """O desenhado à mão, levado ao desenho refeito."""
    mapa: _Mapa
    novo: object                                            # o documento refeito, já com as vistas criadas
    avisos: list = field(default_factory=list)
    _linhas: dict = field(default_factory=dict)             # cadeia → quanto a linha de cota andou
    _grupos: dict = field(default_factory=dict)             # conjunto → [(centro, desvio)]

    def objeto(self, o):
        if o.anotacao is not None:
            novo = self._anotacao(copy.deepcopy(o))
        elif o.primitiva is not None:
            novo = pj.deslocado(o, *self._do_grupo(o)) if o.conjunto else self._primitiva(copy.deepcopy(o))
        else:
            novo = pj.deslocado(o, *self.mapa.desvio(_centro(o)))
        return novo

    def _leva(self, p, o, v=None):
        q, saiu = self.mapa.leva(p, v)
        if saiu:
            self.avisos.append(f"{_nome(o)}: a parte em que estava saiu do modelo")
        return q

    def _primitiva(self, o):
        q = o.primitiva
        v = self.mapa.vista(_centro(o))
        q.pontos = [self._leva(p, o, v) for p in q.pontos]
        return o

    def _do_grupo(self, o) -> tuple[float, float]:
        """As partes vizinhas de um símbolo (a ponta de uma marca de corte) andam juntas, sem se deformar."""
        c, longe = _centro(o), 15.0 * self.mapa.velho.escala / 1000.0
        for q, d in self._grupos.setdefault(o.conjunto, []):
            if math.dist(q, c) <= longe:
                return d
        d = self.mapa.desvio(c)
        self._grupos[o.conjunto].append((c, d))
        return d

    def _anotacao(self, o):
        d = o.anotacao
        if d.tipo in ("Cota linear", "Cota alinhada") and len(d.pontos) == 3:
            return self._cota(o)
        if o.conjunto and d.tipo != "Hachura" or d.tipo == "Hachura" and o.conjunto:
            novo = pj.deslocado(o, *self._do_grupo(o))
            if o.conjunto.startswith(cm.MARCA):              # a chamada da folha copiada
                novo.anotacao.texto = self.mapa.ancoras.nomes.get(d.texto, d.texto)
            return novo
        if d.tipo.startswith("Cota") or d.tipo == "Hachura":
            v = self.mapa.vista(_centro(o))
            pts = [self._leva(p, o, v) for p in d.pontos]
            if d.tipo.startswith("Cota"):                    # o último é o lugar do texto: a mesma distância do que ele mede
                a, b = d.pontos[-2], d.pontos[-1]
                pts[-1] = (pts[-2][0] + (b[0] - a[0]) * self.mapa.fator, pts[-2][1] + (b[1] - a[1]) * self.mapa.fator)
            texto = self._furos_marcados(d, pts)
            d.pontos, d.texto = pts, texto
            return o
        if d.tipo in ("Marca", "Solda", "Texto") and len(d.pontos) > 1:
            a = d.pontos[0]
            q = self._leva(a, o)
            self._dados_da_peca(d, a, q)
            outras = [self._leva(p, o) for p in d.pontos[1:sm.setas(d)]] if d.conteudo else []
            resto = [(q[0] + (x - a[0]) * self.mapa.fator, q[1] + (y - a[1]) * self.mapa.fator) for x, y in d.pontos[1 + len(outras):]]
            d.pontos = [q, *outras, *resto]
            return o
        dona = ((self.mapa.velho.aplicacao or {}).get("textos_das_vistas") or {}).get(o.id)
        return pj.deslocado(o, *self.mapa.desvio(_centro(o), next((v for v in pj.projecoes(self.mapa.velho) if v["nome"] == dona), None)))

    def _cota(self, o):
        d = o.anotacao
        a, b, linha = d.pontos
        v = self.mapa.vista(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        p, q = self._leva(a, o, v), self._leva(b, o, v)
        chave = d.cadeia or o.id
        if chave not in self._linhas:
            n = self._normal(d)
            meio = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            fora = (linha[0] - meio[0]) * n[0] + (linha[1] - meio[1]) * n[1]
            z = (meio[0] + n[0] * fora, meio[1] + n[1] * fora)
            self._linhas[chave] = self.mapa.desvio(z, v)
        dx, dy = self._linhas[chave]
        d.pontos = [p, q, (linha[0] + dx, linha[1] + dy)]
        if d.tipo == "Cota alinhada":                        # a linha continua paralela ao que ela mede
            n = self._normal(d)
            fora = (d.pontos[2][0] - q[0]) * n[0] + (d.pontos[2][1] - q[1]) * n[1]
            d.pontos[2] = (q[0] + n[0] * fora, q[1] + n[1] * fora)
        return o

    @staticmethod
    def _normal(d) -> tuple[float, float]:
        from estructo.desenho import cotas as ct
        if d.tipo == "Cota linear":
            return (0.0, 1.0) if (d.orientacao or ct.orientacao_linear(*d.pontos[:3])) == "horizontal" else (1.0, 0.0)
        (x0, y0), (x1, y1) = d.pontos[:2]
        n = math.hypot(x1 - x0, y1 - y0) or 1.0
        return -(y1 - y0) / n, (x1 - x0) / n

    def _dados_da_peca(self, d, antes, depois) -> None:
        """A marca, a nota associativa e a solda que saíram da peça apontada dizem o que ela é agora."""
        from estructo.desenho import ferramentas_metalica as fm
        folga = 1.0 * self.novo.escala / 1000.0
        x, y = fm.peca_no_ponto(self.mapa.velho, antes, folga), fm.peca_no_ponto(self.novo, depois, folga)
        if d.tipo == "Solda":
            setas = {k: v for k, v in d.conteudo.items() if k == "setas"}
            if x and y and y.get("solda") and {k: v for k, v in d.conteudo.items() if k != "setas"} == x.get("solda"):
                d.conteudo = {**copy.deepcopy(y["solda"]), **setas}
            return
        if d.conteudo.get("origem") != "peca":
            return
        if modelo := d.conteudo.get("modelo"):               # MET.30c: a tag que ainda diz o que leu da peça lê de novo
            era, agora = fm.lida_no_ponto(self.mapa.velho, d, antes), fm.pecas_no_ponto(self.novo, depois)
            try:
                if era is not None and (agora or era[0] < 0):
                    d.texto = fm.texto_associado(self.novo, modelo, fm.da_folha(self.novo) if era[0] < 0 else agora[min(era[0], len(agora) - 1)])
                    return
            except cd.ComandoRecusado:                       # desenho de antes dos dados: troca o que der, como abaixo
                pass
        pares = [(fm.texto_associado(self.mapa.velho, f"<{c}>", x or {}), fm.texto_associado(self.novo, f"<{c}>", y or {})) for c in ("solda", "peso", "conjunto")]
        if x and y:
            pares.append((x["marca"], y["marca"]))
        for a, b in pares:
            if a and b and a != b:
                d.texto = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", lambda _m, b=b: b, d.texto)

    def _furos_marcados(self, d, pontos) -> str:
        """«6ø21» conta de novo os furos, se era essa a conta."""
        from estructo.desenho import ferramentas_metalica as fm
        if d.tipo not in ("Cota de raio", "Cota de diâmetro") or not re.fullmatch(r"\d+ø[\d,]+", d.texto or ""):
            return d.texto
        marca = fm.MarcaDeFuros()
        try:
            c, r, _o = fm._circulo_perto(self.mapa.velho, tuple(d.pontos[0]), 1e-4)
            if marca._texto(self.mapa.velho, c, r) != d.texto:
                return d.texto
            c, r, _o = fm._circulo_perto(self.novo, tuple(pontos[0]), 1e-3)
        except cd.ComandoRecusado:
            return d.texto
        return marca._texto(self.novo, c, r)

    def acumuladas(self, objetos) -> list | None:
        """A cota acumulada feita no editor, com os números de agora; None se o grupo não é uma."""
        from estructo.desenho import ferramentas_metalica as fm
        linhas = [o.primitiva.pontos for o in objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
        textos = [o.anotacao for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        if len(linhas) < 3 or len(textos) != len(linhas) - 1:
            return None
        medidos = [cm.ponto_medido(tuple(q[0]), tuple(q[1]), self.mapa.velho.escala / 1000.0) for q in linhas[1:]]
        zero = next((k for k, t in enumerate(textos) if t.texto == "0"), None)
        if zero is None or any(not re.fullmatch(r"[\d,]+", t.texto) for t in textos):
            return None
        deitada = abs(linhas[0][0][1] - linhas[0][1][1]) < 1e-9
        meio = tuple((a + b) / 2 for a, b in zip(*linhas[0]))
        v = self.mapa.vista(tuple(sum(p[n] for p in medidos) / len(medidos) for n in (0, 1)))
        f = fm.CotaAcumulada(objetos[0].nivel, altura=textos[0].altura_texto)
        f.pontos = [self._leva(p, objetos[0], v) for p in [medidos[zero], *(p for k, p in enumerate(medidos) if k != zero)]]
        f.direcao_fixa = (1.0, 0.0) if deitada else (0.0, 1.0)
        f._direcao = lambda _posicao: f.direcao_fixa
        try:
            return f._objetos(self.novo, self.mapa.leva(meio, v)[0])
        except cd.ComandoRecusado:
            return None


def _nome_da_vista(doc, v: dict) -> str:
    """Como o engenheiro a conhece: «corte B-B» ou, nas vistas da folha, de que lado se olha."""
    if v["nome"].startswith(pj.CRIADA):
        return next((c["titulo"].lower() for c in pj.criadas(doc) if pj.CRIADA + c["id"] == v["nome"]), "vista criada")
    if v["nome"].startswith("corte "):
        return "corte {0}-{0}".format(v["nome"][len("corte "):])
    para = np.cross(np.array(v["direita"], float), np.array(v["cima"], float))
    olhares = vp.olhares(vp.Peca("", SimpleNamespace(vertical=v["eixo"] == "y")))
    return next((f"vista «{n}»" for n, q in olhares.items() if float(q @ para) > 0.99), f"vista «{v['nome']}»")


def _nome(o) -> str:
    d = o.anotacao
    if d is None:
        return "linha desenhada à mão"
    return f"«{d.texto}»".replace("\n", " ") if d.texto else d.tipo.lower()


# --- a edição do que a folha gerou ----------------------------------------------------------------------------------------------
@dataclass
class _Unidade:
    """Uma corrente de cotas, uma chamada ou um objeto solto da folha."""
    vista: str
    prefixo: str
    objetos: list

    @property
    def textos(self) -> tuple:
        return tuple(sorted(o.anotacao.texto for o in self.objetos if o.anotacao is not None and o.anotacao.texto))

    @property
    def caixa(self):
        cs = [c for o in self.objetos if (c := dd.caixa_objeto(o)) is not None]
        return (min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs)) if cs else (0.0, 0.0, 0.0, 0.0)


def _unidades(doc, objetos) -> list[_Unidade]:
    vista, saida = pj.vista_do_objeto(doc), {}
    for o in objetos:
        grupo = o.conjunto or o.id
        saida.setdefault((vista.get(o.id, ""), grupo), []).append(o)
    return [_Unidade(v, g.split(" ")[0] if g.startswith((cm.COTA, cm.ACUMULADAS, cm.MARCA)) else "", os) for (v, g), os in saida.items()]


def _da_corrente(u: _Unidade, escala: int):
    """(deitada, linha, posições medidas) da corrente gerada, em m do documento."""
    c = cm._dos_tracos(dd.DocumentoDesenho(tipo="x", nome="x", escala=escala), u.objetos, [o.id for o in u.objetos])
    if c is None:
        return None
    k = 0 if abs(c.direcao[0]) > 0.5 else 1
    return k == 0, c.posicao[1 - k], [p[k] for p in c.pontos]


class _Edicoes:
    """Repete no desenho refeito o que se mudou no que a folha tinha gerado."""

    def __init__(self, base, editado, novo, mapa: _Mapa) -> None:
        self.base, self.novo, self.mapa = base, novo, mapa
        self.atual = {o.id: o for o in editado.objetos}
        ids = gerados(editado)
        self.velhas = _unidades(editado, [o for i, o in base.items() if i in ids])
        self.novas = _unidades(novo, [o for o in novo.objetos if o.id in gerados(novo)])
        self.escala = editado.escala
        self.usadas: set[int] = set()
        self.saida: dict[str, object | None] = {}            # id do refeito → objeto trocado, ou None (apagado)
        self.feitas, self.sem_lugar, self.avisos = 0, [], []
        self.nomes = {v["nome"]: w["nome"] for v in pj.projecoes(editado) if (w := mapa.novas.get(v["nome"])) is not None} | {"": ""}

    def repetir(self) -> None:
        for nome in {u.vista for u in self.velhas if u.vista} - {u.vista for u in self.velhas if any(o.id in self.atual for o in u.objetos)}:
            if nome in self.nomes:                           # a vista inteira foi apagada: a nova também sai, com o que ela tiver a mais
                self.saida |= {o.id: None for n in self.novas if n.vista == self.nomes[nome] for o in n.objetos}
                self.feitas += 1
            self.velhas = [u for u in self.velhas if u.vista != nome]
        for u in self.velhas:
            if all(o.id in self.atual and iguais(o, self.atual[o.id]) for o in u.objetos):
                continue
            par = self._par(u)
            if par is None:
                self.sem_lugar.append(self._descreve(u))
                continue
            self._repetir(u, par)

    def _descreve(self, u: _Unidade) -> str:
        nome = {cm.COTA: "corrente de cotas", cm.ACUMULADAS: "cota acumulada"}.get(u.prefixo) or (f"«{' '.join(u.textos)}»" if u.textos else "linha da peça")
        v = next((v for v in pj.projecoes(self.mapa.velho) if v["nome"] == u.vista), None)
        return nome + (f" ({_nome_da_vista(self.mapa.velho, v)})" if v else "")

    def _par(self, u: _Unidade) -> _Unidade | None:
        destino = self.nomes.get(u.vista)
        if destino is None:
            return None
        mm = self.novo.escala / 1000.0
        melhor = None
        for k, n in enumerate(self.novas):
            if k in self.usadas or n.vista != destino or n.prefixo != u.prefixo:
                continue
            c = self._custo(u, n, mm)
            if c is not None and c < MESMO_LUGAR_MM and (melhor is None or c < melhor[0]):
                melhor = (c, k)
        if melhor is None:
            return None
        self.usadas.add(melhor[1])
        return self.novas[melhor[1]]

    def _custo(self, u: _Unidade, n: _Unidade, mm: float) -> float | None:
        """Quão longe (mm de papel) a unidade nova está da antiga levada ao desenho refeito."""
        v = next((v for v in pj.projecoes(self.mapa.velho) if v["nome"] == u.vista), None)
        if u.prefixo in (cm.COTA, cm.ACUMULADAS):
            a, b = (_da_corrente(u, self.escala), _da_corrente(n, self.novo.escala)) if u.prefixo == cm.COTA else (_das_acumuladas(u), _das_acumuladas(n))
            if a is None or b is None or a[0] != b[0]:
                return None
            k = 1 if a[0] else 0
            w = self.mapa.novas[u.vista] if v else None
            if w is None:
                return abs(a[1] - b[1]) / mm
            fora = [min((x[1] - c[k], x[1] - c[k + 2]), key=abs) for x, c in ((a, v["caixa"]), (b, w["caixa"]))]
            q = [self.mapa.leva((x, a[1]) if a[0] else (a[1], x), v)[0][0 if a[0] else 1] for x in a[2]]
            perdidas = sum(min(abs(x - y) for y in b[2]) > 1.5 * mm for x in q) / len(q)
            return abs(fora[0] * self.mapa.fator - fora[1]) / mm + 12.0 * perdidas
        if u.prefixo == cm.MARCA:
            if self._trocar(u.textos) != n.textos and u.textos != n.textos:
                return None
            a, b = _alvo(u), _alvo(n)
            return min(math.dist(self.mapa.leva(a, v)[0], b) / mm, MESMO_LUGAR_MM - 1.0)      # a chapa pode ter andado muito
        a, b = u.objetos[0], n.objetos[0]
        if a.nivel != b.nivel or (a.primitiva is None) != (b.primitiva is None):
            return None
        if a.primitiva is None:
            if a.anotacao.tipo != b.anotacao.tipo:
                return None
            mesmo = ms.sem_a_escala(a.anotacao.texto) == ms.sem_a_escala(b.anotacao.texto)
            if not v:                                        # o cabeçalho e as notas andam com o tamanho do desenho
                return math.dist(_pontos(a)[0], _pontos(b)[0]) / mm * (0.02 if mesmo else 0.2) + (0.0 if mesmo else 8.0)
            return math.dist(self.mapa.leva(_pontos(a)[0], v)[0], _pontos(b)[0]) / mm + (0.0 if mesmo else 8.0)
        p, q = a.primitiva, b.primitiva
        if p.tipo != q.tipo or len(p.pontos) != len(q.pontos) or abs(p.raio - q.raio) > 2e-3:
            return None
        levados = [self.mapa.leva(x, v)[0] if v else x for x in p.pontos]
        d = min(max(math.dist(x, y) for x, y in zip(levados, z)) for z in (q.pontos, q.pontos[::-1])) / mm
        return d if d <= 2.0 else None

    def _trocar(self, textos) -> tuple:
        return tuple(sorted(re.sub(r"[A-Za-z]+\d+", lambda m: self.mapa.ancoras.nomes.get(m.group(0), m.group(0)), t) for t in textos))

    def _repetir(self, u: _Unidade, n: _Unidade) -> None:
        atuais = [self.atual.get(o.id) for o in u.objetos]
        if all(e is None for e in atuais):
            for o in n.objetos:
                self.saida[o.id] = None
            self.feitas += 1
            self._pontos_novos(u, n)
            return
        d = _translacao(u.objetos, atuais)
        if d is not None:
            for o in n.objetos:
                self.saida[o.id] = pj.deslocado(o, d[0] * self.mapa.fator, d[1] * self.mapa.fator)
            self.feitas += 1
            return
        v = next((v for v in pj.projecoes(self.mapa.velho) if v["nome"] == u.vista), None)
        livres = list(n.objetos)
        for b, e in zip(u.objetos, atuais):
            if e is not None and iguais(b, e):
                continue
            iguais_ = [o for o in livres if o.nivel == b.nivel and (o.primitiva is None) == (b.primitiva is None)
                       and len(_pontos(o)) == len(_pontos(b)) and (o.primitiva or o.anotacao).tipo == (b.primitiva or b.anotacao).tipo]
            if not iguais_:
                self.sem_lugar.append(_nome(b))
                continue
            alvo = self.mapa.leva(_pontos(b)[0], v)[0] if v else _pontos(b)[0]
            par = min(iguais_, key=lambda o: (o.anotacao is not None and o.anotacao.texto != b.anotacao.texto, math.dist(_pontos(o)[0], alvo)))
            livres.remove(par)
            self.saida[par.id] = None if e is None else self._com_a_mudanca(b, e, par)
            self.feitas += 1

    def _com_a_mudanca(self, b, e, n):
        """O objeto do refeito com o que mudou de `b` para `e`."""
        novo = copy.deepcopy(n)
        for campo in ("nivel", "conjunto"):
            if getattr(b, campo) != getattr(e, campo):
                setattr(novo, campo, getattr(e, campo))
        x, y, z = (o.primitiva or o.anotacao for o in (b, e, novo))
        if n.conjunto.startswith((cm.COTA, cm.ACUMULADAS)) and b.anotacao is not None and x.texto not in (y.texto, z.texto):
            self.avisos.append(f"a cota escrita à mão «{y.texto}» ficou: a folha dizia {x.texto} e agora diz {z.texto}")
        for campo in vars(y):
            if campo not in ("pontos", "id") and getattr(x, campo) != getattr(y, campo):
                setattr(z, campo, copy.deepcopy(getattr(y, campo)))
        if len(x.pontos) == len(y.pontos):
            f = self.mapa.fator
            z.pontos = [(r[0] + (q[0] - p[0]) * f, r[1] + (q[1] - p[1]) * f) for p, q, r in zip(x.pontos, y.pontos, z.pontos)]
        else:
            z.pontos = [self.mapa.leva(q)[0] for q in y.pontos]
        return novo

    def _pontos_novos(self, u: _Unidade, n: _Unidade) -> None:
        """A corrente que se trocou por outra à mão: se a peça ganhou chapa ou furo nela, a da mão não tem o ponto."""
        if u.prefixo != cm.COTA:
            return
        a, b = _da_corrente(u, self.escala), _da_corrente(n, self.novo.escala)
        v = next((v for v in pj.projecoes(self.mapa.velho) if v["nome"] == u.vista), None)
        if a is None or b is None or v is None:
            return
        levados = [self.mapa.leva((x, a[1]) if a[0] else (a[1], x), v)[0][0 if a[0] else 1] for x in a[2]]
        novos = sum(min(abs(x - y) for y in levados) > 1.0e-3 for x in b[2])
        if novos:
            self.avisos.append(f"a peça ganhou {novos} ponto{'s' if novos > 1 else ''} que a cota editada à mão não tem ({_nome_da_vista(self.mapa.velho, v)})")


def _das_acumuladas(u: _Unidade):
    c = u.caixa
    deitada = c[2] - c[0] >= c[3] - c[1]
    k = 0 if deitada else 1
    return deitada, (c[1 - k] + c[3 - k]) / 2, [_centro(o)[k] for o in u.objetos if o.anotacao is not None] or [c[k]]


def _alvo(u: _Unidade) -> tuple[float, float]:
    """A ponta da seta da chamada gerada."""
    linhas = [o.primitiva.pontos for o in u.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    return tuple(linhas[-1][-1]) if linhas else _centro(u.objetos[0])


def _translacao(antes, depois) -> tuple[float, float] | None:
    if any(e is None for e in depois):
        return None
    (x0, y0), (x1, y1) = _pontos(antes[0])[0], _pontos(depois[0])[0]
    d = x1 - x0, y1 - y0
    return d if all(iguais(pj.deslocado(o, *d), e, 5e-6) for o, e in zip(antes, depois)) else None


# --- o refazer ------------------------------------------------------------------------------------------------------------------
@dataclass
class Refeito:
    diferenca: cd.DiferencaDocumento
    avisos: list = field(default_factory=list)              # o que o engenheiro precisa olhar
    mantidas: int = 0                                       # edições levadas ao desenho refeito
    mudou: bool = False                                     # a peça mudou no modelo desde o desenho
    igual: bool = False                                     # o desenho sai como já estava: não há o que refazer


def refazer(edificio, criterios, doc, base: dict | None = None, trocas: dict | None = None,
            interrupcao: tuple | None = None) -> Refeito:
    """A diferença que põe no documento a peça de agora com as edições dele. `base`: {id: objeto gerado, antes da edição}; None: a do próprio
    documento (`aplicacao["originais"]`). `trocas` (MET.30d): {id da vista criada: campos novos da definição dela}.
    `interrupcao` (MET.30e): (vão, mm de papel; quanto da peça aparece, mm dela) da peça comprida; None: a que o desenho já tem."""
    from estructo.aplicacoes import metalica_desenho as md
    vp._exigir_peca(doc)
    base = dict(_base_de(doc) if base is None else base)
    sem_edicao = {o.id for o in doc.objetos if iguais(o, base.get(o.id))}
    editado = copy.deepcopy(doc)
    com_ela = copy.copy(doc)
    if interrupcao is not None:
        com_ela.aplicacao = {k: v for k, v in doc.aplicacao.items() if k != "interrupcao"}
        if tuple(interrupcao) != (mj.VAO_MM, 0.0):
            com_ela.aplicacao["interrupcao"] = list(interrupcao)
    novo, peca = md.desenho_da_peca(edificio, criterios, com_ela)
    a = editado.aplicacao
    escala, gerada = editado.escala, int(a.get("escala_gerada") or editado.escala)
    if escala != gerada:                                     # compara na escala em que a folha saiu; a escolhida volta no fim
        base |= {e.id: e.depois for e in ms.com_a_edicao(_com_a_base(editado, base), gerada).alterados if e.id in base}
        cd.aplicar(editado, ms.com_a_edicao(editado, gerada))
        editado.objetos = [base[o.id] if o.id in sem_edicao else o for o in editado.objetos]
    fator = novo.escala / gerada
    ancoras = Ancoras(a["ancoras"], novo.aplicacao["ancoras"])
    ids = gerados(editado)
    mapa = _Mapa(editado, ancoras, {}, fator)
    avisos: list[str] = []
    _casar_vistas(mapa, novo)
    for nome, (k, *_da_folha) in (a.get("ampliadas") or {}).items():                  # MET.30d: a vista na escala escolhida, qualquer que seja a do desenho
        w = mapa.novas.get(nome)
        if w is not None:
            mapa.novas[nome] = mp.ampliar(novo, w["nome"], k * fator)
    for nome, (dx, dy) in (a.get("deslocadas") or {}).items():
        w = mapa.novas.get(nome)
        if w is not None:
            cd.aplicar(novo, pj.mover_vista(novo, w["nome"], dx * fator, dy * fator))
            mapa.novas[nome] = next(v for v in pj.projecoes(novo) if v["nome"] == w["nome"])
    # as vistas criadas, na ordem (um corte pode ter saído de outra)
    circulos: dict[str, float] = {}
    detalhes, vivos = [], {o.id for o in editado.objetos}
    for c in a.get("criadas") or ():
        nome, pedida = pj.CRIADA + c["id"], (trocas or {}).get(c["id"], {})
        c = {**c, **pedida}
        if not any(i in vivos for i in c["objetos"]):        # a vista inteira foi apagada
            continue
        velha = next(v for v in pj.projecoes(editado) if v["nome"] == nome)
        meio = ((velha["caixa"][0] + velha["caixa"][2]) / 2, (velha["caixa"][1] + velha["caixa"][3]) / 2)
        dx, dy = _desvio_da_vista(mapa, editado, meio)
        try:
            if c["tipo"] == vp.DETALHE:
                mae, dela = mapa.novas.get(c["mae"]), next((v for v in pj.projecoes(editado) if v["nome"] == c["mae"]), None)
                r = mae["k"] / dela["k"] if mae and dela and c["mae"].startswith(pj.CRIADA) else 1.0
                if abs(r - 1.0) > 1e-9:                      # MET.30d: a vista de onde ele sai mudou de escala: a mesma região, na escala dele
                    c = {**c, "raio": c["raio"] * r, "k": c["k"] / r}
                    circulos |= dict.fromkeys(c["marcas"], r)
                detalhes.append((c, (meio[0] + dx, meio[1] + dy)))
                _projetar_detalhe(mapa, c, detalhes[-1][1])
                continue
            nova = _definicao(mapa, novo, peca, c)
            nova, feita = _na_escala(novo, peca, nova, escala / pedida["escala"] if "escala" in pedida else velha["k"], gerada, escala)
        except cd.ComandoRecusado as erro:
            avisos.append(f"{c['titulo']}: não dá mais para desenhar ({erro})")
            continue
        o = velha["o"]
        feita = feita.movida(o[0] + dx, o[1] + dy)
        novo.objetos += feita.objetos
        novo.aplicacao = vp.acrescentada(novo.aplicacao, {**nova, "objetos": [x.id for x in feita.objetos]}, feita)
        mapa.novas[nome] = feita.projecao
    # o que se desenhou à mão
    mao = _Mao(mapa, novo)
    if ancoras.mudou:
        _soltar_copias(editado, ids)
    a_mao, dos_grupos = [o for o in editado.objetos if o.id not in ids], defaultdict(list)
    for o in a_mao:
        if o.conjunto.startswith(cm.ACUMULADAS):
            dos_grupos[o.conjunto].append(o)
    refeitos = {g: mao.acumuladas(os) for g, os in dos_grupos.items()}
    levados: list = []
    for o in a_mao:
        if refeitos.get(o.conjunto) is not None:
            levados += refeitos.pop(o.conjunto)
            refeitos[o.conjunto] = []
        else:
            levados.append(mao.objeto(o))
    for o in levados:
        if o.id in circulos and o.primitiva is not None and o.primitiva.raio:
            o.primitiva.raio *= circulos[o.id]
    for c, lugar in detalhes:                                # por último: a região ampliada leva as linhas feitas à mão nela
        _refazer_detalhe(mapa, novo, levados, c, lugar, avisos)
    edicoes = _Edicoes(base, editado, novo, mapa)
    edicoes.repetir()
    feitos = []
    for o in novo.objetos:
        x = edicoes.saida.get(o.id, o)
        if x is not None:
            x.id = o.id
            feitos.append(x)
    como_a_folha_fez = {i: next(o for o in novo.objetos if o.id == i) for i in edicoes.saida}
    niveis = copy.deepcopy(novo.niveis)
    doc_niveis = {n.numero: n for n in editado.niveis}
    niveis = [copy.deepcopy(doc_niveis.pop(n.numero, n)) for n in niveis] + [copy.deepcopy(n) for n in doc_niveis.values()]
    saida = copy.copy(novo)
    saida.id, saida.objetos, saida.niveis = doc.id, [*feitos, *levados], niveis
    saida.aplicacao = {**novo.aplicacao, **({"deslocadas": {mapa.novas[n]["nome"]: [x * fator, y * fator] for n, (x, y) in a["deslocadas"].items() if n in mapa.novas}}
                                            if a.get("deslocadas") else {})}
    if a.get("textos_das_vistas"):
        saida.aplicacao["textos_das_vistas"] = {i: mapa.novas[n]["nome"] if n in mapa.novas else n for i, n in a["textos_das_vistas"].items()}
    if a.get("passos_devidos"):                              # o lugar guardado diz se ainda vale
        saida.aplicacao["passos_devidos"] = {mapa.novas[n]["nome"] if n in mapa.novas else n: list(x) for n, x in a["passos_devidos"].items()}
    if escala != gerada:
        antes = _com_a_base(saida, {o.id: o for o in novo.objetos})
        como_a_folha_fez |= {e.id: e.depois for e in ms.com_a_edicao(antes, escala).alterados if e.id in como_a_folha_fez}
        cd.aplicar(saida, ms.com_a_edicao(saida, escala))
    saida.aplicacao.pop("originais", None)
    saida.aplicacao = pj.sem_as_apagadas(saida.aplicacao, saida.objetos) or saida.aplicacao
    if como_a_folha_fez:
        saida.aplicacao["originais"] = [pj.para_dict(o) for o in como_a_folha_fez.values()]
    if interrupcao is not None and novo.escala != gerada:
        avisos.insert(0, f"com essa interrupção a peça só cabe na folha em 1:{novo.escala} (era 1:{gerada})")
    if interrupcao is not None and interrupcao[1] != mj.INTEIRA:
        aparece, comprimento = pj.mostrado(novo)
        if comprimento - aparece < 0.1:
            avisos.insert(0, "com essas medidas a peça sai inteira, sem interrupção")
        elif interrupcao[1] and abs(aparece - interrupcao[1]) > 1.0:
            avisos.insert(0, f"aparecem {aparece:.0f} mm da peça, e não os {interrupcao[1]:.0f} pedidos")
    if ancoras.sairam:
        avisos.insert(0, "saiu do modelo: " + _contados(ancoras.sairam))
    if ancoras.mudou and vp._folha_do(doc) == vp.CHAPAS and not a.get("elementos") and _medidas(a["ancoras"]) != _medidas(novo.aplicacao["ancoras"]):
        avisos.insert(0, f"a marca {a['marca']} agora é de uma chapa de outras medidas: veja se ainda é a mesma")
    if novo.aplicacao.get("marca") != a.get("marca"):
        avisos.insert(0, f"a marca da peça agora é {novo.aplicacao['marca']}: veja se já há outro desenho dela")
    if edicoes.sem_lugar:
        avisos.append("edição sem correspondente no desenho novo: " + _contados(edicoes.sem_lugar))
    for v in pj.projecoes(editado):
        if v["nome"] not in mapa.novas and not v["nome"].startswith(pj.CRIADA) and not v.get("apagada"):
            a_mao_nela = set(pj.da_vista(editado, v["nome"])) - ids
            avisos.append(f"{_nome_da_vista(editado, v)} não sai mais" + (": o que estava nela à mão ficou no lugar" if a_mao_nela else ""))
    avisos += dict.fromkeys([*edicoes.avisos, *mao.avisos])
    igual = not ancoras.mudou and mesmo_desenho(doc, saida)
    return Refeito(_diferenca(doc, saida), avisos, edicoes.feitas + len(a_mao), ancoras.mudou, igual)


def _medidas(ancoras: dict) -> list:
    return [[round(q - p, 1) for p, q in zip(c[2:5], c[5:8])] for c in ancoras["corpos"]]


def mesmo_desenho(a, b) -> bool:
    """Os mesmos objetos, em qualquer ordem, sem olhar os ids nem os nomes de grupo, a menos do arredondamento."""
    if len(a.objetos) != len(b.objetos):
        return False

    def lugar(o) -> tuple[int, int]:
        x, y = _pontos(o)[0]
        return math.floor(x / 1e-3), math.floor(y / 1e-3)
    livres = defaultdict(list)
    for o in b.objetos:
        livres[lugar(o)].append(o)
    for o in a.objetos:
        i, j = lugar(o)
        achado = next(((c, k) for di in (0, -1, 1) for dj in (0, -1, 1) for c in ((i + di, j + dj),) for k, x in enumerate(livres.get(c, ())) if _so_ids(o, x)), None)
        if achado is None:
            return False
        livres[achado[0]].pop(achado[1])
    return True


def _so_ids(a, b) -> bool:
    return a.nivel == b.nivel and iguais(dataclasses.replace(a, conjunto=""), dataclasses.replace(b, conjunto=""), 5e-6)


def _soltar_copias(doc, ids: set[str]) -> None:
    """A corrente da folha copiada à mão vira cota editável, que mede de novo; o número escrito ficaria o da peça de antes."""
    for grupo in {o.conjunto for o in doc.objetos if o.id not in ids and o.conjunto.startswith(cm.COTA)}:
        c = cm.corrente_de(doc, next(o.id for o in doc.objetos if o.conjunto == grupo and o.id not in ids))
        if c is not None and not ids.intersection(c.ids):
            cd.aplicar(doc, cm.refazer(doc, [c], c.pontos))


def _contados(nomes) -> str:
    return ", ".join(f"{n}× {x}" if n > 1 else x for x, n in ((x, nomes.count(x)) for x in dict.fromkeys(nomes)))


def _diferenca(doc, novo) -> cd.DiferencaDocumento:
    """O que se gerou sai e entra de novo; o que é da mão se altera no lugar, com o mesmo id."""
    novos, atuais = {o.id: o for o in novo.objetos}, {o.id: o for o in doc.objetos}
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id not in novos)
    alterados = tuple(cd.EntradaDocumento(i, antes=copy.deepcopy(o), depois=novos[i]) for i, o in atuais.items() if i in novos and novos[i] != o)
    criados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(novo.objetos) if o.id not in atuais)
    campos = tuple((c, copy.deepcopy(getattr(doc, c)), copy.deepcopy(getattr(novo, c))) for c in ("niveis", "escala", "aplicacao") if getattr(doc, c) != getattr(novo, c))
    return cd.DiferencaDocumento(DESCRICAO, doc.id, criados=criados, alterados=alterados, apagados=apagados, propriedades=campos)


def _casar_vistas(mapa: _Mapa, novo) -> None:
    """As vistas geradas pelo nome; os cortes gerados, pelo lugar na peça, porque as letras mudam quando entra outro."""
    novas = pj.projecoes(novo)
    por_nome = {v["nome"]: v for v in novas if "plano" not in v}
    cortes, usados = [v for v in novas if "plano" in v], set()
    for v in pj.projecoes(mapa.velho):
        if v["nome"].startswith(pj.CRIADA):
            continue
        if "plano" not in v:
            if v["nome"] in por_nome:
                mapa.novas[v["nome"]] = por_nome[v["nome"]]
            continue
        s, _saiu = mapa.ancoras.ao_longo({"direita": [1.0, 0.0, 0.0], "cima": [0.0, 0.0, 1.0]}, (float(v["plano"]), 0.0), 0)
        livres = [w for w in cortes if w["nome"] not in usados and w["sentido"] == v["sentido"] and abs(w["plano"] - s) <= MESMO_CORTE]
        if livres:
            w = min(livres, key=lambda w: abs(w["plano"] - s))
            usados.add(w["nome"])
            mapa.novas[v["nome"]] = w


def _desvio_da_vista(mapa: _Mapa, editado, meio) -> tuple[float, float]:
    """A vista criada mantém a distância à vista gerada mais perto."""
    vs = [v for v in pj.projecoes(editado) if v["nome"] in mapa.novas and not v["nome"].startswith(pj.CRIADA)]
    if not vs:
        return 0.0, 0.0
    return mapa.desvio(meio, min(vs, key=lambda v: pj.longe(v["caixa"], meio)))


def _definicao(mapa: _Mapa, novo, peca, c: dict) -> dict:
    """A definição da vista com a peça de agora: o corte, pela linha dele levada à vista mãe refeita."""
    c = copy.deepcopy(c)
    if c["tipo"] != vp.CORTE:
        return c
    mae = next((v for v in pj.projecoes(mapa.velho) if v["nome"] == c["mae"]), None)
    if mae is None or c["mae"] not in mapa.novas:            # apagada: o plano anda com a peça
        return {**c, **_plano_levado(mapa.ancoras, c)}
    linha = [mapa.leva(q, mae)[0] for q in c["linha"]]
    d = vp.corte_pela_linha(novo, peca, *linha, c["letra"], c["escala"], c["ve"], c["cotas"], c["ocultas"])
    return {**c, **{k: d[k] for k in ("para", "ponto", "limites", "mae", "linha")}}


def _na_escala(novo, peca, c: dict, k: float, gerada: int, escala: int) -> tuple[dict, vp.Desenhada]:
    """A vista criada, desenhada na escala que o desenho tinha quando ela foi feita e posta na do refeito: a ampliação `k`, o traço e a
    distância das cotas são os que se veem."""
    feita_em = int(c.get("escala_doc") or gerada)
    if feita_em == gerada == escala:                         # sem escala escolhida, vale a da folha de agora
        if c["tipo"] == vp.CORTE and c["escala"] == feita_em:                        # MET.30d: o corte acompanha a escala dos da folha
            c = {**c, "escala": int(novo.escala)}
        return {**c, "escala_doc": novo.escala}, vp.desenhar(peca, c, novo.escala)
    c = {**c, "escala": pj.escala_inteira(feita_em / k), "escala_doc": feita_em}
    feita, so_ela = vp.desenhar(peca, c, feita_em), copy.copy(novo)
    so_ela.escala, so_ela.objetos = feita_em, feita.objetos
    so_ela.aplicacao = {"criadas": [{**c, "objetos": [o.id for o in feita.objetos]}], "projecoes": [feita.projecao]}
    cd.aplicar(so_ela, ms.com_a_edicao(so_ela, novo.escala))
    return so_ela.aplicacao["criadas"][0], vp.Desenhada(so_ela.objetos, feita.projecao, feita.pecas)


def _plano_levado(ancoras: Ancoras, c: dict) -> dict:
    para, ponto = np.array(c["para"], float), np.array(c["ponto"], float)
    limites = copy.deepcopy(c.get("limites"))
    ao_longo = np.array(limites[0], float) if limites else np.cross(para, [0.0, 0.0, 1.0] if abs(para[2]) < 0.9 else [1.0, 0.0, 0.0])
    ao_longo /= np.linalg.norm(ao_longo)
    v = {"direita": ao_longo, "cima": para}
    meio, fundo = (limites[1] + limites[2]) / 2 if limites else float(ponto @ ao_longo), float(ponto @ para)
    novo, _saiu = ancoras.ao_longo(v, (meio, fundo), 1)
    if limites:
        limites[1:] = [round(ancoras.ao_longo(v, (x, fundo), 0)[0], 1) for x in limites[1:]]
    return {"ponto": vp._lista(ponto + para * (novo - fundo), 1), "limites": limites}


def _projetar_detalhe(mapa: _Mapa, c: dict, lugar) -> None:
    from estructo.desenho.ferramentas_metalica import projecao_do_detalhe
    centro = mapa.leva(c["centro"][0])[0]
    mapa.novas[pj.CRIADA + c["id"]] = projecao_do_detalhe(mapa.novas.get(c["mae"]), c["id"], centro, c["raio"], lugar, c["k"])


def _refazer_detalhe(mapa: _Mapa, novo, levados, c: dict, lugar, avisos) -> None:
    from estructo.desenho import ferramentas_metalica as fm
    antes = novo.objetos
    novo.objetos = [*antes, *levados]
    try:
        dif = fm.vista_de_detalhe(novo, mapa.leva(c["centro"][0])[0], c["raio"], lugar, c["k"], fm.VistaDeDetalhe(fm.N_CORTE), refeita=c)
    except cd.ComandoRecusado as erro:
        avisos.append(f"{c['titulo']}: não dá mais para desenhar ({erro})")
        novo.objetos = antes
        return
    novo.objetos = [*antes, *(e.objeto for e in dif.criados)]
    novo.aplicacao = dif.propriedades[0][2]
