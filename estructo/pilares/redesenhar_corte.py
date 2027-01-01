"""T.7i: o corte do pilar acompanha a quantidade de barras mudada na elevação. Sem Qt.

Quando a edição do ferro longitudinal deixa o corte do lance com outro número de barras, as barras e os grampos do corte se
redesenham na mesma ação (um desfazer só). O contorno, as cotas, o estribo e o croqui dele não mudam.

Regras (D-4524):
- seção retangular: as barras continuam simétricas, uma em cada canto e as outras igualmente espaçadas nas faces, com o
  espaçamento livre da NBR 6118, 18.4.2.2: o maior entre 20 mm, a bitola e 1,2 vez o agregado de 19 mm. A face que só tem as
  barras de canto, a até 20 cm uma da outra, continua assim enquanto as novas couberem nas outras duas; fora disso, fica o arranjo
  que guarda a proporção entre os espaçamentos das duas direções;
- seção circular: barras iguais no círculo, a primeira em +x, pelo menos 6 (18.4.2.2);
- grampos: as barras sem a proteção do estribo (18.2.4, `transversal.barras_sem_protecao`); o lance que tinha mais do que isso fica
  com grampo em toda barra que não é de canto.

O que não dá para redesenhar (quantidade ímpar, barras que não cabem numa camada, seções em L, U, T, estribo interno, grampo
inclinado ou escolhido à mão, barra engarrafada) fica como estava, e a conferência do editor diz o motivo.
"""
from __future__ import annotations

import copy
import logging
import math
import re
from types import SimpleNamespace

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.pilares import editor_secao as es

AGREGADO_MM = 19.0             # o mesmo dos arranjos do dimensionamento (`arranjos`)
FACE_SO_COM_CANTOS = 0.20      # m: até aqui a face com as duas barras de canto não recebe outras
TOL = 1e-6
FORA_DO_ESPERADO = "o desenho do lance não está como o detalhe o fez"


class NaoRedesenha(ValueError):
    """O corte fica como está; a mensagem diz por quê."""


# --------------------------------------------------------------------------------------------------- arranjo novo
def livre_minimo(phi_mm: float) -> float:
    """Espaçamento livre mínimo (m) entre as barras longitudinais do pilar (18.4.2.2)."""
    return max(20.0, phi_mm, 1.2 * AGREGADO_MM) / 1000.0


def arranjo_novo(n: int, antes: tuple[int, int], larguras: tuple[float, float], phi_mm: float, lado_menor: float) -> tuple[int, int]:
    """(nx, ny) das `n` barras, com os cantos contados nas duas faces. `larguras` (m): entre os eixos das barras de canto em x e em y;
    `lado_menor` (m): o da seção, para o espaçamento máximo entre eixos (18.4.2.2: 40 cm e 2 vezes o lado menor)."""
    if n < 4:
        raise NaoRedesenha("a seção retangular pede pelo menos 4 barras, uma em cada canto")
    if n % 2:
        raise NaoRedesenha("com quantidade ímpar as faces opostas ficariam diferentes")
    minimo = livre_minimo(phi_mm) + phi_mm / 1000.0

    def passos(nx, ny):
        return larguras[0] / (nx - 1), larguras[1] / (ny - 1)
    cabem = [(nx, n // 2 + 2 - nx) for nx in range(2, n // 2 + 1)]
    cabem = [a for a in cabem if min(passos(*a)) >= minimo - TOL]
    if not cabem:
        raise NaoRedesenha("as barras não cabem numa camada com o espaçamento mínimo (NBR 6118, 18.4.2.2)")
    maximo = min(0.40, 2 * lado_menor)
    folgados = [a for a in cabem if max(passos(*a)) <= maximo + TOL]
    if not folgados:                                   # poucas barras: o menor dos espaçamentos máximos
        menor = min(max(passos(*a)) for a in cabem)
        folgados = [a for a in cabem if max(passos(*a)) <= menor + TOL]
    for k in (0, 1):
        if antes[k] == 2 < antes[1 - k] and larguras[k] <= FACE_SO_COM_CANTOS + TOL:
            so_cantos = [a for a in folgados if a[k] == 2]
            if so_cantos:
                return so_cantos[0]
    sx, sy = passos(*antes)
    alvo = math.log(sx / sy)
    comprida = 0 if larguras[0] >= larguras[1] - TOL else 1

    def nota(a):
        px, py = passos(*a)
        return round(abs(math.log(px / py) - alvo), 9), -a[comprida]
    return min(folgados, key=nota)


# ------------------------------------------------------------------------------------------------ o lance no desenho
class _Corte:
    """O corte de um lance no documento de trabalho: as barras, a seção, o estribo e os grampos."""

    def __init__(self, doc, lance: str):
        from estructo.aplicacoes import pilar_detalhe as pdt
        from estructo.desenho.pecas_do_ferro import lances_das_pecas
        self.doc, self.lance, self.pdt = doc, lance, pdt
        self.ap = doc.aplicacao
        self.mapa = {k: v for k, v in self.ap["barras_secao"].items() if v.get("lance") == lance}
        por_id = {o.id: o for o in doc.objetos}
        self.barras = {k: por_id[k] for k in self.mapa if k in por_id}
        ajuste = es.ajuste_da_secao(doc, lance)
        if ajuste is None or not all("x" in v for v in self.mapa.values()):
            raise NaoRedesenha("o corte não tem barras que sirvam de referência")
        if any(o.primitiva is None or o.primitiva.tipo != "Círculo" for o in self.barras.values()):
            raise NaoRedesenha("o lance tem barra engarrafada no corte")
        self.ajuste, self.k = ajuste, ajuste[1]
        if any(math.dist(o.primitiva.pontos[0], es.para_documento(ajuste, (self.mapa[k]["dx"], self.mapa[k]["dy"]))) > 0.002 * self.k
               for k, o in self.barras.items()):
            raise NaoRedesenha("há barras do corte mudadas de lugar à mão")
        self.info = next(iter(self.mapa.values()))
        self.base, self.topo = self.info["base"], self.info["topo"]
        # as peças do lance: as gravadas pelo detalhe; no lance isolado, o desenho inteiro
        ids = [la["lance"] for la in self.ap.get("lances") or ()]
        pecas = lances_das_pecas(doc)
        self.indice = ids.index(lance) if pecas and lance in ids else None
        if pecas and self.indice is None:
            raise NaoRedesenha("o desenho não diz quais peças são do lance")
        self.pecas = [o for o in doc.objetos if self.indice is None or pecas.get(o.id) == self.indice]
        self._secao()
        self._estribo()

    def _secao(self) -> None:
        o = self.ajuste[0]
        for peca in self.doc.objetos:
            a = peca.anotacao
            if peca.nivel != self.pdt.N_PILAR or a is None or a.tipo != "Hachura":
                continue
            xs, ys = [p[0] for p in a.pontos], [p[1] for p in a.pontos]
            if math.dist(o, ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)) < 0.01 * self.k:
                self.circular = self.info["nx"] == 0 and len(a.pontos) > 8
                self.B, self.H = (max(xs) - min(xs)) / self.k, (max(ys) - min(ys)) / self.k
                if self.circular or (len(a.pontos) == 4 and self.info["nx"] >= 2):
                    return
        raise NaoRedesenha("só as seções retangulares e as circulares se redesenham")

    def _estribo(self) -> None:
        estribos = [o for o in self.pecas if o.ferro is not None and o.ferro.tipo == "estribo"]
        if len(estribos) != 1 or not estribos[0].ferro.faixa:
            raise NaoRedesenha("o lance tem estribos internos" if len(estribos) > 1 else "o lance não tem o estribo desenhado")
        self.estribo = estribos[0]
        self.phi_t = float(self.estribo.ferro.bitola)
        self.tg = self.pdt.R_BARRA * float(self.ap["escala_secao"]) / 100.0
        if self.circular:
            self.c = self.B / 2 - math.hypot(self.info["dx"], self.info["dy"]) - self.tg
        else:
            self.c = self.B / 2 - max(abs(v["dx"]) for v in self.mapa.values()) - self.tg

    # ---------------------------------------------------------------------------------------------- peças do desenho
    def peca_nova(self, o) -> None:
        self.doc.objetos.append(o)
        self.pecas.append(o)
        self.ap["objetos"].append(o.id)
        if self.indice is not None and (o.conjunto or o.ferro is not None):
            self.ap["pecas_dos_lances"][self.indice].append(o.id)

    def apagar(self, objetos) -> None:
        fora = {o.id for o in objetos}
        self.doc.objetos[:] = [o for o in self.doc.objetos if o.id not in fora]
        self.pecas = [o for o in self.pecas if o.id not in fora]
        self.ap["objetos"] = [k for k in self.ap["objetos"] if k not in fora]
        self.ap["pecas_dos_lances"] = [[k for k in ids if k not in fora] for ids in self.ap.get("pecas_dos_lances") or ()]

    def prancheta(self):
        """Um `_Det` com a origem no canto da seção, como no gerador."""
        return self.pdt._Det(int(self.ap["escala"]), int(self.ap["escala_secao"]), None)

    def colar(self, d) -> None:
        ox, oy = self.ajuste[0]
        self.pdt._mover(d.objetos, ox - self.k * self.B / 2, oy - self.k * self.H / 2)
        for o in d.objetos:
            self.peca_nova(o)


def _tracos(corte: _Corte, circulo) -> list:
    return _tracos_de(corte.doc, circulo)


def _tracos_de(doc, circulo) -> list:
    """As linhas do preenchimento (●) do símbolo."""
    c, r = circulo.primitiva.pontos[0], circulo.primitiva.raio * 1.01
    return [o for o in doc.objetos if o.nivel == circulo.nivel and o.primitiva is not None and o.primitiva.tipo == "Linha"
            and all(math.dist(p, c) <= r for p in o.primitiva.pontos)]


# ------------------------------------------------------------------------------------------------------------ barras
def _quantidades(corte: _Corte, n: int, editado: str, delta: int, ferros) -> dict:
    """Barras de cada conjunto («N1») no corte novo: as da elevação ou, se elas não fecham com as `n` (ferro em corte acrescentado à
    mão), as de antes com a diferença na posição editada."""
    antes: dict = {}
    for o in corte.barras.values():
        antes[o.conjunto] = antes.get(o.conjunto, 0) + 1
    if len(antes) == 1:
        return {next(iter(antes)): n}
    na_elevacao: dict = {}
    for o in ferros:
        nome = f"N{o.ferro.marca}"
        na_elevacao[nome] = na_elevacao.get(nome, 0) + int(o.ferro.quantidade)
    if set(na_elevacao) == set(antes) and sum(na_elevacao.values()) == n:
        return {k: q for k, q in na_elevacao.items() if q}
    if editado not in antes:
        raise NaoRedesenha("a posição editada não está no corte")
    novo = {**antes, editado: antes[editado] + delta}
    if min(novo.values()) < 0 or sum(novo.values()) != n:
        raise NaoRedesenha("as quantidades das posições do lance não somam as barras do corte")
    return {k: q for k, q in novo.items() if q}


def _donos(pontos, antigas, quantidades: dict) -> list:
    """O conjunto de cada ponto novo: o da barra antiga mais perto que ainda tem barras a colocar."""
    falta = dict(quantidades)
    pares = sorted((round(min(math.dist(p, q) for q, c in antigas if c == conj), 9), i, conj)
                   for i, p in enumerate(pontos) for conj in falta)
    saida: list = [None] * len(pontos)
    for _dist, i, conj in pares:
        if saida[i] is None and falta[conj]:
            saida[i] = conj
            falta[conj] -= 1
    return saida


def _eixos_reais(corte: _Corte, desenho, bitolas) -> list[tuple[float, float]]:
    """O eixo de cada barra (m, do centro da seção), dado o símbolo dela no desenho: encostada no estribo, como no gerador. Na retangular
    valem a maior bitola das barras de canto e a maior das outras."""
    def recuo(phi):
        return corte.c + (corte.phi_t + phi / 2) / 1000.0
    if corte.circular:
        raios = [(corte.B / 2 - recuo(f)) / math.hypot(*p) for p, f in zip(desenho, bitolas)]
        return [(r * x, r * y) for r, (x, y) in zip(raios, desenho)]
    mx, my = corte.B / 2 - corte.c - corte.tg, corte.H / 2 - corte.c - corte.tg       # as tangentes, no desenho
    lados = [(abs(abs(x) - mx) < 1e-4, abs(abs(y) - my) < 1e-4) for x, y in desenho]
    phi_c = max((f for f, (a, b) in zip(bitolas, lados) if a and b), default=max(bitolas))
    phi_m = max((f for f, (a, b) in zip(bitolas, lados) if not (a and b)), default=phi_c)
    saida = []
    for (x, y), (na_x, na_y) in zip(desenho, lados):
        r = recuo(phi_c if na_x and na_y else phi_m)
        xr = math.copysign(corte.B / 2 - r, x) if na_x else x * (corte.B / 2 - recuo(phi_c)) / mx
        yr = math.copysign(corte.H / 2 - r, y) if na_y else y * (corte.H / 2 - recuo(phi_c)) / my
        saida.append((xr, yr))
    return saida


def _ferros_do_corte(doc, lance: str) -> list:
    vinculos = doc.aplicacao["barras_do_corte"].get(lance) or {}
    return [o for o in doc.objetos if o.id in vinculos and o.ferro is not None]


def _acertar_marcas(doc) -> None:
    """Os textos, as barras do corte e as outras peças com a N que o ferro delas tem hoje. O objeto do ferro guarda no `conjunto` a N com
    que foi desenhado; «Renumerar» troca só a marca do ferro, e o desenho continuava com a antiga. Vale lance a lance."""
    from estructo.desenho.pecas_do_ferro import lances_agrupados, lances_das_pecas
    grupo = lances_agrupados(doc)             # T.7l: o estribo e o grampo do grupo são um ferro só, no primeiro lance
    lances = {k: grupo.get(i, i) for k, i in lances_das_pecas(doc).items()}
    marcas: dict = {}
    for o in doc.objetos:
        chaves = cd.chaves_do_conjunto(o)
        if o.ferro is not None and o.ferro.marca and len(chaves) == 1:
            (k,) = chaves
            if _SO_MARCA.match(k):
                marcas.setdefault((lances.get(o.id), k), set()).add(int(o.ferro.marca))
    mapas: dict = {}
    for (lance, k), novas in marcas.items():
        if len(novas) == 1 and (n := next(iter(novas))) != int(_SO_MARCA.match(k).group(1)):
            mapas.setdefault(lance, {})[k] = n
    for o in doc.objetos:
        mapa = mapas.get(lances.get(o.id))
        chaves = (o.conjunto or "").split("|")
        if not mapa or not mapa.keys() & set(chaves):
            continue
        if o.anotacao is not None and o.anotacao.texto:
            no_texto = {int(_SO_MARCA.match(k).group(1)): mapa[k] for k in chaves if k in mapa}
            o.anotacao.texto = cd._MARCA_NO_TEXTO.sub(lambda m, d=no_texto: f"N{d.get(int(m.group(1)), int(m.group(1)))}", o.anotacao.texto)
        o.conjunto = cd.chave_conjunto(*(f"N{mapa[k]}{_SO_MARCA.match(k).group(2)}" if k in mapa else k for k in chaves))


def acompanhar_renumeracao(doc, dif):
    """A diferença do «Renumerar» com os textos e o corte do detalhe do pilar na numeração nova, na mesma ação."""
    if dif.vazia or doc.tipo != "armadura_pilar" or not isinstance(doc.aplicacao, dict):
        return dif
    novo = _trabalho(doc)
    cd.aplicar(novo, dif)
    _acertar_marcas(novo)
    return _diferenca(doc, novo, dif)


def _ligar_aos_ferros(doc, lance: str) -> float:
    """As barras do corte com a posição (N) e a bitola do ferro delas na elevação. A barra que muda de bitola numa posição repetida nos
    lances ganha N nova (`comandos_documento._posicao_nova_se_repetida`), e o corte ficava com a antiga.
    Devolve a bitola de canto que o corte tinha, ou 0 se ela não mudou ou se o lance não tem grampos para refazer."""
    _acertar_marcas(doc)
    ferros = _ferros_do_corte(doc, lance)
    mapa = {k: v for k, v in doc.aplicacao["barras_secao"].items() if v.get("lance") == lance}
    barras = {o.id: o for o in doc.objetos if o.id in mapa}
    no_corte: dict = {}
    for o in barras.values():
        no_corte[o.conjunto] = no_corte.get(o.conjunto, 0) + 1
    na_elevacao: dict = {}
    for o in ferros:
        na_elevacao[f"N{o.ferro.marca}"] = na_elevacao.get(f"N{o.ferro.marca}", 0) + int(o.ferro.quantidade)
    sem_ferro = [c for c in no_corte if c not in na_elevacao]
    sem_barra = [c for c in na_elevacao if c not in no_corte]
    novo_nome: dict = {}
    for c in sem_ferro:
        iguais = [e for e in sem_barra if na_elevacao[e] == no_corte[c]]
        if len(sem_ferro) == len(sem_barra) == 1:
            iguais = sem_barra
        if len(iguais) != 1 or iguais[0] in novo_nome.values():
            raise NaoRedesenha(f"não há na elevação um ferro que corresponda às barras {c} do corte")
        novo_nome[c] = iguais[0]
    por_raio = {k: _tracos_de(doc, o) for k, o in barras.items() if o.conjunto in novo_nome and o.primitiva.tipo == "Círculo"}
    for k, o in barras.items():
        if o.conjunto in novo_nome:
            for p in (o, *por_raio.get(k, ())):
                p.conjunto = novo_nome[no] if (no := p.conjunto) in novo_nome else no
    bitolas = {f"N{o.ferro.marca}": float(o.ferro.bitola) for o in ferros}
    mudou = [k for k, o in barras.items() if abs(float(mapa[k]["phi"]) - bitolas[o.conjunto]) > TOL]
    if not mudou:
        return 0.0
    antiga = _phi_de_canto(mapa.values()) if next(iter(mapa.values()))["nx"] >= 2 else 0.0
    for k in mudou:
        mapa[k]["phi"] = bitolas[barras[k].conjunto]
    try:
        corte = _Corte(doc, lance)
    except NaoRedesenha:          # seção que o corte não redesenha (L, U, T): vale a bitola nova, na posição desenhada
        return 0.0
    vivos = [mapa[k] for k in corte.barras]
    for v, (x, y) in zip(vivos, _eixos_reais(corte, [(v["dx"], v["dy"]) for v in vivos], [v["phi"] for v in vivos])):
        v["x"], v["y"] = x, y
    return 0.0 if corte.circular else antiga


def _grampos_da_bitola(doc, lance: str, antiga: float) -> None:
    """A bitola muda a distância da barra ao canto, e com ela quem precisa de grampo (18.2.4)."""
    corte = _Corte(doc, lance)
    arranjo = corte.info["nx"], corte.info["ny"]
    depois = _eixos_do_arranjo(corte, *arranjo, _phi_de_canto([v for v in corte.ap["barras_secao"].values() if v.get("lance") == lance]))
    if _abscissas(*depois, corte.phi_t, False) != _abscissas(*_eixos_do_arranjo(corte, *arranjo, antiga), corte.phi_t, False):
        if _la_do_lance(corte).get("grampos_lidos") is not None:
            raise NaoRedesenha("os grampos do lance são os do desenho importado")
        _grampos(corte, arranjo, depois)
        _marcar_grampos(doc, lance, False)          # só refazer os grampos tira o aviso


def grampos_a_conferir(doc) -> list[tuple[str, str, int, int, tuple]]:
    """[(lance, nível dele, grampos por camada, os da 18.2.4, ids das barras)] dos lances em que a bitola mudou, os grampos não puderam
    se refazer (escolhidos à mão, inclinados, travados, importados) e são menos do que a norma pede com a bitola nova."""
    if not _tem_vinculo(doc):
        return []
    saida = []
    for lance in doc.aplicacao.get("grampos_a_conferir") or ():
        try:
            corte = _Corte(doc, lance)
        except (NaoRedesenha, ValueError, KeyError, IndexError, StopIteration):
            continue
        mapa = [v for v in corte.ap["barras_secao"].values() if v.get("lance") == lance]
        em_x, em_y = _abscissas(*_eixos_do_arranjo(corte, corte.info["nx"], corte.info["ny"], _phi_de_canto(mapa)), corte.phi_t, False)
        tem = sum(int(o.ferro.grupos or 1) for o in corte.pecas if o.ferro is not None and o.ferro.tipo == "grampo")
        if tem < len(em_x) + len(em_y):
            saida.append((lance, corte.info["nivel"], tem, len(em_x) + len(em_y), tuple(doc.aplicacao["barras_do_corte"][lance])))
    return saida


def _marcar_grampos(doc, lance: str, conferir: bool) -> None:
    lances = [x for x in doc.aplicacao.get("grampos_a_conferir") or () if x != lance]
    if conferir:
        lances.append(lance)
    if lances or "grampos_a_conferir" in doc.aplicacao:
        doc.aplicacao["grampos_a_conferir"] = lances


def _la_do_lance(corte: _Corte) -> dict:
    """O lance nos dados do cálculo ou da leitura."""
    dados = corte.ap.get("dados") or {}
    return next((x for x in dados.get("lances") or () if (x.get("lance_id") or x.get("nivel")) == corte.lance), {})


def _barras(corte: _Corte, n: int, editado: str, delta: int, ferros) -> None:
    """Põe as barras novas no corte e no mapa dele."""
    B, H = corte.B, corte.H
    antigas = [((v["dx"], v["dy"]), corte.barras[k].conjunto) for k, v in corte.mapa.items() if k in corte.barras]
    quantidades = _quantidades(corte, n, editado, delta, ferros)
    bitolas = {f"N{o.ferro.marca}": float(o.ferro.bitola) for o in ferros}
    phi_de = {c: bitolas[c] for c in quantidades}
    phi_max = max(phi_de.values())
    if corte.circular:
        if n < 6:
            raise NaoRedesenha("a seção circular pede pelo menos 6 barras (NBR 6118, 18.4.2.2)")
        r = B / 2 - corte.c - corte.tg
        r_real = B / 2 - corte.c - (corte.phi_t + phi_max / 2) / 1000.0
        if 2 * r_real * math.sin(math.pi / n) < livre_minimo(phi_max) + phi_max / 1000.0 - TOL:
            raise NaoRedesenha("as barras não cabem numa camada com o espaçamento mínimo (NBR 6118, 18.4.2.2)")
        u = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
        desenho, indices, nx, ny = [(r * a, r * b) for a, b in u], [(-1, -1)] * n, 0, 0
        donos = _donos(desenho, antigas, quantidades)
    else:
        recuo = 2 * (corte.c + (corte.phi_t + phi_max / 2) / 1000.0)
        nx, ny = arranjo_novo(n, (corte.info["nx"], corte.info["ny"]), (B - recuo, H - recuo), phi_max, min(B, H))
        cantos, meios, xs, ys = corte.pdt._pontos_barras(B, H, nx, ny, corte.c, corte.phi_t, phi_max, phi_max, corte.tg)
        canto = cantos + meios
        desenho = [(x - B / 2, y - H / 2) for x, y in canto]
        donos = _donos(desenho, antigas, quantidades)
        indices = [(corte.pdt._indice_na_face(x, xs), corte.pdt._indice_na_face(y, ys)) for x, y in canto]
    reais = _eixos_reais(corte, desenho, [phi_de[c] for c in donos])
    livres = {c: [k for k, o in corte.barras.items() if o.conjunto == c] for c in {c for _p, c in antigas}}
    modelo = {c: (corte.barras[ids[0]], _tracos(corte, corte.barras[ids[0]])) for c, ids in livres.items()}
    modelo = copy.deepcopy(modelo)
    tracos = {k: _tracos(corte, o) for k, o in corte.barras.items()}
    novo_mapa = {}
    for i, conj in enumerate(donos):
        ids = livres[conj]
        alvo = es.para_documento(corte.ajuste, desenho[i])
        if ids:                                       # a barra antiga mais perto anda até o lugar novo
            k = min(ids, key=lambda j: math.dist(corte.barras[j].primitiva.pontos[0], alvo))
            ids.remove(k)
            circulo, linhas = corte.barras[k], tracos[k]
        else:
            circulo, linhas = copy.deepcopy(modelo[conj])
            for o in (circulo, *linhas):
                o.id = dd._novo_id()
                corte.peca_nova(o)
        p = circulo.primitiva.pontos[0]
        corte.pdt._mover((circulo, *linhas), alvo[0] - p[0], alvo[1] - p[1])
        novo_mapa[circulo.id] = {**corte.info, "i": indices[i][0], "j": indices[i][1], "nx": nx, "ny": ny, "x": reais[i][0],
                                 "y": reais[i][1], "dx": desenho[i][0], "dy": desenho[i][1], "phi": phi_de[conj]}
    sobram = [k for ids in livres.values() for k in ids]
    corte.apagar([o for k in sobram for o in (corte.barras[k], *tracos[k])])
    # o mapa do lance no lugar do antigo, na ordem dos lances
    saida: dict = {}
    for k, v in corte.ap["barras_secao"].items():
        if k not in corte.mapa:
            saida[k] = v
        elif novo_mapa:
            saida.update(novo_mapa)
            novo_mapa = {}
    corte.ap["barras_secao"] = saida


# ----------------------------------------------------------------------------------------------------------- grampos
def _eixos_do_arranjo(corte: _Corte, nx: int, ny: int, phi: float):
    """(pontos tangentes ao estribo no desenho, pontos dos eixos reais, xs, ys do desenho), do canto da seção, na mesma ordem."""
    args = corte.B, corte.H, nx, ny, corte.c, corte.phi_t, phi, phi
    a, b, xs, ys = corte.pdt._pontos_barras(*args, corte.tg)
    c, d, _xs, _ys = corte.pdt._pontos_barras(*args)
    return a + b, c + d, xs, ys


def _abscissas(pontos, eixos, xs, ys, phi_t: float, todas: bool) -> tuple[list, list]:
    """Abscissas dos grampos em pé e ordenadas dos deitados, no desenho. Quem precisa de grampo sai dos eixos reais (18.2.4, 20 vezes a
    bitola do estribo a partir do canto), como na armação; o símbolo no papel fica alguns milímetros fora deles."""
    from estructo.pilares.transversal import barras_sem_protecao
    sem = range(len(pontos)) if todas else barras_sem_protecao([SimpleNamespace(x=x, y=y) for x, y in eixos], phi_t_mm=phi_t)
    return (sorted({round(pontos[i][0], 9) for i in sem if xs[0] + TOL < pontos[i][0] < xs[-1] - TOL}),
            sorted({round(pontos[i][1], 9) for i in sem if ys[0] + TOL < pontos[i][1] < ys[-1] - TOL}))


def _palavras_em_linhas(textos, pdt, m: float) -> list[list]:
    """Os textos agrupados nas linhas em que foram escritos (`_Det.palavras`): cada palavra começa onde a anterior acabou."""
    def depois_de(o):
        a = o.anotacao
        passo = pdt.avanco(a.texto, float(a.altura_texto) / 10.0) * m
        fim = (a.pontos[0][0] + passo * math.cos(a.angulo), a.pontos[0][1] + passo * math.sin(a.angulo))
        return next((x for x in textos if x is not o and abs(x.anotacao.angulo - a.angulo) < TOL
                     and math.dist(fim, x.anotacao.pontos[0]) < 0.05 * m), None)
    segue = {o.id: depois_de(o) for o in textos}
    com_anterior = {x.id for x in segue.values() if x is not None}
    linhas = []
    for o in textos:
        if o.id in com_anterior:
            continue
        linha = []
        while o is not None and o not in linha:
            linha.append(o)
            o = segue[o.id]
        linhas.append(linha)
    return linhas


def _escrever(corte: _Corte, linha: list, palavras: list[str], inicio, conjunto: str | None = None) -> None:
    """A linha de textos com outras palavras a partir de `inicio` (m), criando e apagando textos conforme o número delas."""
    m = float(corte.ap["escala"]) / 100.0
    x, y = inicio
    modelo = copy.deepcopy(linha[0])
    for i, w in enumerate(palavras):
        if i < len(linha):
            o = linha[i]
        else:
            o = copy.deepcopy(modelo)
            o.id = dd._novo_id()
            corte.peca_nova(o)
        a = o.anotacao
        a.texto, a.pontos = w, [(x, y)]
        if conjunto is not None:
            o.conjunto = conjunto
        passo = corte.pdt.avanco(w, float(a.altura_texto) / 10.0) * m
        x, y = x + passo * math.cos(a.angulo), y + passo * math.sin(a.angulo)
    corte.apagar(linha[len(palavras):])


_SO_MARCA = re.compile(r"^N(\d+)(|~.*)$")
_COM_VEZES = re.compile(r"^(?:\d+[xX])?(\d+)$")
_GRAMPO_NA_FAIXA = re.compile(r"^(?:\d+X)?N(\d+)$")


def _faixas(corte: _Corte, depois: dict) -> None:
    """O texto da faixa («N2 4XN3») com os grupos novos, no lance e, se ela já os dizia, no trecho da fundação.
    `depois`: {marca: grampos por camada}. Sem estribo interno no lance, toda outra posição do texto é de grampo, mesmo a que já foi apagada."""
    pdt, m = corte.pdt, float(corte.ap["escala"]) / 100.0
    f = corte.estribo.ferro
    n_est = f"N{f.marca}"
    depois = dict(sorted(depois.items()))
    conj_depois = cd.chave_conjunto(n_est, *(f"N{k}" for k in depois))
    textos = [o for o in corte.pecas if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.nivel == pdt.N_TEXTOS
              and n_est in cd.chaves_do_conjunto(o) and abs(o.anotacao.angulo - math.pi / 2) < TOL]
    linhas = _palavras_em_linhas(textos, pdt, m)
    fundacao_com_grampo = bool(((corte.ap.get("dados") or {}).get("armacao") or {}).get("grampos_fundacao"))
    nomes_g = [f"{g}XN{k}" if g > 1 else f"N{k}" for k, g in depois.items()]
    todas = [[o.anotacao.texto for o in li] for li in linhas]

    def do_lance(li) -> bool:
        centro = li[0].anotacao.pontos[0][1] + pdt.comprimento_linha([o.anotacao.texto for o in li]) * m / 2
        return corte.base < centro < corte.topo

    def de_grampo(w) -> bool:
        return bool(mm := _GRAMPO_NA_FAIXA.match(w)) and int(mm.group(1)) != f.marca
    com_grampo = {do_lance(li) for li, palavras in zip(linhas, todas) if any(map(de_grampo, palavras))}
    for li, palavras, no_lance in [(li, p, do_lance(li)) for li, p in zip(linhas, todas)]:
        if not any(map(_GRAMPO_NA_FAIXA.match, palavras)):
            continue
        if not no_lance and not fundacao_com_grampo:
            continue
        mantem = [w for w in palavras if not de_grampo(w)]
        if mantem == palavras and no_lance in com_grampo:
            continue                                      # a linha só do estribo, no lance curto (2XN19 numa, 12XN20 na outra)
        novas = mantem + nomes_g
        x, y = li[0].anotacao.pontos[0]
        if novas == palavras:
            continue
        if not novas:
            corte.apagar(li)
            continue
        centro = y + pdt.comprimento_linha(palavras) * m / 2
        metade = pdt.comprimento_linha(novas) * m / 2
        if no_lance:
            livre = pdt.FOLGA_FAIXA_NIVEL * m
            if 2 * metade <= corte.topo - corte.base - 2 * livre:
                centro = min(max(centro, corte.base + livre + metade), corte.topo - livre - metade)
            elif len(novas) > 1 and mantem:
                # não cabe entre os níveis: o estribo na segunda linha, como no gerador (T.7c)
                nova = copy.deepcopy(li[0])
                nova.id = dd._novo_id()
                corte.peca_nova(nova)
                meio = (corte.base + corte.topo) / 2 + pdt.FAIXA_CENTRO * m
                _escrever(corte, [nova], mantem, (x - pdt.FAIXA_LINHA * m, meio - pdt.comprimento_linha(mantem) * m / 2), conj_depois)
                novas, centro = nomes_g, meio
                metade = pdt.comprimento_linha(novas) * m / 2
        _escrever(corte, li, novas, (x, centro - metade), conj_depois)
    for o in textos:
        if o in corte.pecas and (do_lance([o]) or fundacao_com_grampo):
            o.conjunto = conj_depois


def _grampos(corte: _Corte, antes: tuple[int, int], novo) -> None:
    """Refaz os grampos do lance. `antes`: o arranjo (nx, ny) que estava no corte; `novo`: os `_eixos_do_arranjo` das barras novas."""
    pdt, doc = corte.pdt, corte.doc
    ferros = [o for o in corte.pecas if o.ferro is not None and o.ferro.tipo == "grampo"]
    travadas = set((doc.tqs_editor or {}).get("travadas") or ())
    if any(o.ferro.marca in travadas for o in ferros):
        raise NaoRedesenha("os grampos do lance estão travados")
    marcas = {o.ferro.marca for o in ferros}
    n_est = f"N{corte.estribo.ferro.marca}"
    na_secao = [o for o in corte.pecas if o.nivel == pdt.N_NA_SECAO and o.conjunto and n_est not in cd.chaves_do_conjunto(o)]
    if any(o.primitiva is not None and o.primitiva.tipo == "Polilinha" for o in na_secao):
        raise NaoRedesenha("o lance tem grampo inclinado")
    W, Hs = corte.B - 2 * corte.c, corte.H - 2 * corte.c
    quadrada = abs(W - Hs) <= 1e-6

    def em_pe(o) -> bool:
        larguras = [float(t) for t in (round(Hs * 100.0, 1), round(W * 100.0, 1))]
        medida = max(math.dist(a, b) for a, b in zip(o.ferro.pontos, o.ferro.pontos[1:])) / corte.k * 100.0
        return abs(medida - larguras[0]) <= abs(medida - larguras[1])
    # quantos a norma pedia antes, com qualquer bitola: a da barra pode ter mudado depois de o grampo ser desenhado
    calculado = max(len(x) + len(y) for x, y in (
        _abscissas(*_eixos_do_arranjo(corte, *antes, phi), corte.phi_t, False) for phi in (10.0, 12.5, 16.0, 20.0, 25.0, 32.0, 40.0)))
    grupos = {o.ferro.marca: int(o.ferro.grupos or 1) for o in ferros}
    tem = sum(grupos.values())
    dados = corte.ap.get("dados") or {}
    la = _la_do_lance(corte)
    if la.get("grampos_extra"):
        raise NaoRedesenha("o lance tem grampos escolhidos à mão")
    # com mais grampos do que a norma pede, um em toda barra: o redesenho nunca fica com menos proteção do que havia
    todas = bool(la.get("grampos_todas")) or tem > calculado or any(
        p.get("em_toda_barra") for p in (dados.get("armacao") or {}).get("posicoes") or ())
    em_x, em_y = _abscissas(*novo, corte.phi_t, todas)
    xs, ys = novo[2], novo[3]
    precisa = {True: len(em_x) + len(em_y)} if quadrada else {True: len(em_x), False: len(em_y)}
    atuais: dict = {}
    for o in ferros:
        chave = True if quadrada else em_pe(o)
        if chave in atuais:
            raise NaoRedesenha("o lance tem mais de uma posição de grampo no mesmo sentido")
        atuais[chave] = o
    depois: dict = {}
    # os da seção se redesenham; do grampo cujo ferro foi apagado à mão saem também as sobras do croqui
    sobras = {k for o in na_secao for k in cd.chaves_do_conjunto(o)} - {f"N{k}" for k in marcas}
    sobras -= {f"N{o.ferro.marca}" for o in corte.pecas if o.ferro is not None}
    corte.apagar([*na_secao, *(o for o in corte.pecas if o.conjunto in sobras and o.ferro is None and o.id not in corte.ap["barras_secao"])])
    for chave, o in list(atuais.items()):
        g = precisa.get(chave, 0)
        if g:
            _grupos_do_grampo(corte, o, g)
            depois[o.ferro.marca] = g
        else:
            nome = f"N{o.ferro.marca}"
            corte.apagar([p for p in corte.pecas if p.conjunto == nome or p is o])
            del atuais[chave]
    for chave, g in precisa.items():
        if g and chave not in atuais:
            marca = _grampo_novo(corte, chave, Hs if chave else W, g)
            depois[marca] = g
    if em_x or em_y:
        d = corte.prancheta()
        r, perna = d.sec(pdt.raio_dobra_cm(corte.phi_t) / 100.0), d.sec(0.05)
        with d.no_conjunto(*(f"N{k}" for k in sorted(depois))):
            for v in em_x:
                pdt._grampo_na_secao(d, "h", d.sec(v), d.sec(ys[0]), d.sec(ys[-1]), r, perna)
            for v in em_y:
                pdt._grampo_na_secao(d, "v", d.sec(v), d.sec(xs[0]), d.sec(xs[-1]), r, perna)
        corte.colar(d)
    _faixas(corte, depois)


def _grupos_do_grampo(corte: _Corte, o, g: int) -> None:
    """A quantidade por camada no ferro e na chamada do croqui («4x31 N3 ø 5»)."""
    pdt, m, f = corte.pdt, float(corte.ap["escala"]) / 100.0, o.ferro
    f.grupos = f.quantidade = g
    nome = f"N{f.marca}"
    textos = [p for p in corte.pecas if p.conjunto == nome and p.anotacao is not None and p.anotacao.tipo == "Texto"
              and p.nivel == pdt.N_TEXTOS_ARMACAO]
    for li in _palavras_em_linhas(textos, pdt, m):
        palavras = [p.anotacao.texto for p in li]
        if len(palavras) < 2 or palavras[1] != nome or not (q := _COM_VEZES.match(palavras[0])):
            continue
        palavras[0] = pdt._vezes(g, int(q.group(1)))
        _escrever(corte, li, palavras, li[0].anotacao.pontos[0])


def _grampo_novo(corte: _Corte, em_pe: bool, largura: float, g: int) -> int:
    """Posição nova de grampo no lance, com a bitola e a faixa do estribo: o croqui em pé à direita da seção, ou deitado abaixo do
    grupo se houver lugar. Devolve a marca."""
    from estructo.desenho.ferramentas_ferro import marca_automatica
    from estructo.pilares.armacao import _comprimento_grampo_cm
    pdt, doc, est = corte.pdt, corte.doc, corte.estribo.ferro
    m = float(corte.ap["escala"]) / 100.0
    armacao = (corte.ap.get("dados") or {}).get("armacao") or {}
    fundo, topo, s, q = est.faixa[0], est.faixa[1], float(est.faixa[2]), int(est.faixa[3])
    if fundo[1] < corte.base - TOL and not armacao.get("grampos_fundacao"):
        fundo, q = (fundo[0], corte.base), q - int(armacao.get("estribos_fundacao") or 0)
    p = SimpleNamespace(medidas_cm=(round(largura * 100.0, 1),), bitola_mm=corte.phi_t, numero=0,
                        comprimento_cm=_comprimento_grampo_cm(largura, corte.phi_t, est.aco))
    s_txt = pdt.texto_bitola(s * 100.0)

    def croqui(numero: int, deitado_em: float | None, x_g: float = 0.0):
        d = corte.prancheta()
        r, perna = d.sec(pdt.raio_dobra_cm(corte.phi_t) / 100.0), d.sec(0.05)
        p.numero = numero
        with d.no_conjunto(f"N{numero}"):
            if deitado_em is None:
                pdt.croqui_grampo_em_pe(d, x_g, d.sec(corte.H) / 2, p, g, q, est.aco, s_txt, r, perna)
            else:
                pdt.croqui_grampo_deitado(d, d.sec(corte.c), deitado_em, p, g, q, est.aco, s_txt, r, perna)
        return d
    ox, oy = corte.ajuste[0]
    canto = (ox - corte.k * corte.B / 2, oy - corte.k * corte.H / 2)
    niveis = [min(q_[0] for q_ in o.primitiva.pontos) for o in doc.objetos if o.nivel == pdt.N_INDICACAO and o.primitiva is not None
              and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 2]
    x_nivel = min(niveis, default=math.inf)

    def caixa(o):
        return pdt.caixa_de([o], m)
    # o grupo da seção: o que começa à esquerda das linhas dos níveis (a legenda pode passar delas no lance isolado), na altura do lance
    fora = {pdt.N_INDICACAO}
    grupo = [(o, caixa(o)) for o in doc.objetos if o.nivel not in fora and not (o.ferro is not None and not o.ferro.esquematico)]
    grupo = [(o, c) for o, c in grupo if c[0] < x_nivel - TOL and corte.base - TOL <= (c[1] + c[3]) / 2 <= corte.topo + TOL]
    marca = marca_automatica(doc, next(o.ferro for o in croqui(0, None).objetos if o.ferro is not None))
    if not em_pe:
        d = croqui(marca, (min((c[1] for _o, c in grupo), default=canto[1]) - canto[1]) / m)
        c = pdt.caixa_de(d.objetos, m)
        c = (c[0] + canto[0], c[1] + canto[1], c[2] + canto[0], c[3] + canto[1])
        ocupado = [caixa(o) for o in doc.objetos if o.nivel != pdt.N_INDICACAO]
        livre = all(k[2] < c[0] or k[0] > c[2] or k[3] < c[1] - 0.1 * m or k[1] > c[3] for k in ocupado)
        if livre:
            return _por_croqui(corte, d, marca, fundo, topo, s, q)
    alto = pdt.caixa_de(croqui(marca, None).objetos, m)            # à direita do que está na altura dele, como no gerador
    direita = max((c[2] for _o, c in grupo if c[3] > alto[1] + canto[1] and c[1] < alto[3] + canto[1]), default=ox)
    direita = max(direita, ox + corte.k * corte.B / 2)        # no lance baixo, a seção passa da altura dele
    x_g = (direita - canto[0]) / m + pdt.GRAMPO_AFAST
    d = croqui(marca, None, x_g)
    sobra = x_nivel - (pdt.caixa_de(d.objetos, m)[2] + canto[0] + 0.3 * m)
    if sobra < 0 and x_nivel < math.inf:
        do_grupo = {o.id for o, _c in grupo}
        trocas = {a.id: b for a, b in es._afastar_a_direita(doc, x_nivel - 0.05 * m, -sobra)}
        for o in doc.objetos:
            if (novo := trocas.get(o.id)) is None:
                continue
            if o.id not in do_grupo:
                o.primitiva, o.anotacao, o.ferro = novo.primitiva, novo.anotacao, novo.ferro
            elif o.ferro is not None:                      # o croqui fica; a faixa dele, na elevação, anda
                o.ferro.faixa = novo.ferro.faixa
        x_f = corte.estribo.ferro.faixa[0][0]              # a faixa do estribo andou junto
        fundo, topo = (x_f, fundo[1]), (x_f, topo[1])
    return _por_croqui(corte, d, marca, fundo, topo, s, q)


def _por_croqui(corte: _Corte, d, marca: int, fundo, topo, s: float, q: int) -> int:
    corte.colar(d)
    f = next(o.ferro for o in d.objetos if o.ferro is not None)
    f.faixa = [tuple(fundo), tuple(topo), s, q]
    return marca


# ------------------------------------------------------------------------------------------------------- o redesenho
def _phi_de_canto(barras) -> float:
    return max(float(v["phi"]) for v in barras if v["i"] in (0, v["nx"] - 1) and v["j"] in (0, v["ny"] - 1))


def _redesenhar(doc, lance: str, q: int, no_corte: int, editado, delta: int) -> None:
    """Redesenha o corte do `lance` no documento de trabalho, com `q` barras na elevação. Recusa com `NaoRedesenha`."""
    _ligar_aos_ferros(doc, lance)
    corte = _Corte(doc, lance)
    do_usuario = no_corte - len(corte.barras)
    n = q - do_usuario
    if n < 1:
        raise NaoRedesenha("o lance ficou sem barras")
    ferros = _ferros_do_corte(doc, lance)
    _barras(corte, n, editado, delta, ferros)
    if not corte.circular:
        novo = [v for v in doc.aplicacao["barras_secao"].values() if v["lance"] == lance]
        _grampos(corte, (corte.info["nx"], corte.info["ny"]), _eixos_do_arranjo(corte, novo[0]["nx"], novo[0]["ny"], _phi_de_canto(novo)))
    from estructo.pilares.verificar_secao import lances_que_nao_batem
    if {o.id for o in _ferros_do_corte(doc, lance)} != {o.id for o in ferros} or any(
            x[0] == lance for x in lances_que_nao_batem(doc, corte.pdt.N_BARRA_CORTE)):
        raise NaoRedesenha(FORA_DO_ESPERADO)
    _marcar_grampos(doc, lance, False)


def _tentar(acao, *args) -> str:
    """O motivo de o corte não se redesenhar; "" quando a `acao` passou. Um desenho fora do esperado nunca barra a edição do ferro:
    o corte fica como está, com o aviso."""
    try:
        acao(*args)
    except NaoRedesenha as motivo:
        return str(motivo)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, ZeroDivisionError, StopIteration):
        logging.getLogger(__name__).exception("corte do pilar não redesenhado")
        return FORA_DO_ESPERADO
    return ""


def _longitudinal(f) -> bool:
    return f is not None and f.uso != "estribo" and f.tipo not in ("estribo", "grampo")


def _trabalho(doc):
    """Cópia do documento para mexer: objetos e aplicação próprios (sem duplicar os dados do cálculo)."""
    novo = copy.copy(doc)
    novo.objetos = copy.deepcopy(doc.objetos)
    dados = doc.aplicacao.get("dados")
    novo.aplicacao = copy.deepcopy({k: v for k, v in doc.aplicacao.items() if k != "dados"})
    if dados is not None:
        novo.aplicacao["dados"] = dados
    return novo


def _armadura(f) -> tuple:
    from estructo.desenho.ferro_desenho import faixa_de
    fx = faixa_de(f) if f.faixa else None
    return f.marca, f.bitola, f.aco, f.quantidade, f.comprimento_cm, *((int(fx.quantidade), round(float(fx.espacamento), 5)) if fx else ())


def recusar_no_grupo(doc, dif) -> None:
    """T.7l: a seção agrupada só vale enquanto a armadura dos lances dela é igual; mudar um ferro dela é recusado, com o motivo."""
    from estructo.desenho.pecas_do_ferro import lances_agrupados, lances_das_pecas
    if doc.tipo != "armadura_pilar" or not (grupo := lances_agrupados(doc)):
        return
    lances = lances_das_pecas(doc)
    if any(lances.get(e.id) in grupo and e.antes is not None and e.depois is not None and e.antes.ferro is not None
           and e.depois.ferro is not None and _armadura(e.antes.ferro) != _armadura(e.depois.ferro) for e in dif.alterados):
        raise cd.ComandoRecusado("esta seção vale para vários lances de armadura igual; para mudar um ferro, gere o detalhe com as "
                                 "seções repetidas em todos os lances (Critérios, «Pilares: detalhamento»)")


def secoes_que_nao_valem(doc) -> list[tuple[int, int, tuple]]:
    """T.7l: [(primeiro lance, último, ids das barras)] das seções agrupadas em que as barras dos lances deixaram de ser iguais (apagadas,
    quebradas, juntadas)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    saida = []
    for a, b in ap.get("secoes_agrupadas") or ():
        por_lance = [[o for o in doc.objetos if o.id in ids and _longitudinal(o.ferro) and o.ferro.tipo != "generico"]
                     for ids in (set(x) for x in ap["pecas_dos_lances"][a:b + 1])]
        if len({tuple(sorted((int(o.ferro.marca or 0), int(o.ferro.quantidade), float(o.ferro.bitola),
                              round(sum(math.dist(p, q) for p, q in zip(o.ferro.pontos, o.ferro.pontos[1:])), 2)) for o in os))
                for os in por_lance}) > 1:
            saida.append((a, b, tuple(o.id for os in por_lance for o in os)))
    return saida


def _tem_vinculo(doc) -> bool:
    return doc.tipo == "armadura_pilar" and isinstance(doc.aplicacao, dict) and bool(doc.aplicacao.get("barras_do_corte"))


def acompanhar_ferro(doc, dif):
    """A diferença da edição do ferro mais o redesenho do corte dos lances em que a quantidade dele mudou. Quando só a
    bitola muda, as barras do corte ficam onde estão, com a posição e a bitola novas (é delas o «Verificar seção»), e os grampos seguem a
    18.2.4."""
    from estructo.aplicacoes.pilar_detalhe import N_BARRA_CORTE
    from estructo.pilares.verificar_secao import lances_que_nao_batem
    recusar_no_grupo(doc, dif)
    if not _tem_vinculo(doc):
        return dif
    mudou = {e.id: e for e in dif.alterados if _longitudinal(e.antes.ferro) and _longitudinal(e.depois.ferro) and any(
        getattr(e.antes.ferro, c) != getattr(e.depois.ferro, c) for c in ("quantidade", "bitola", "marca"))}
    if not mudou:
        return dif
    novo = _trabalho(doc)
    cd.aplicar(novo, dif)
    feito = False
    for lance, do_corte in novo.aplicacao["barras_do_corte"].items():
        if mudou.keys() & do_corte.keys():
            tentativa, antiga = _trabalho(novo), []
            if _tentar(lambda d, x, a=antiga: a.append(_ligar_aos_ferros(d, x)), tentativa, lance):
                continue
            novo, feito = tentativa, True          # a N e a bitola valem mesmo quando os grampos não se refazem
            if antiga[0]:
                tentativa = _trabalho(novo)
                if _tentar(_grampos_da_bitola, tentativa, lance, antiga[0]):
                    _marcar_grampos(novo, lance, True)
                else:
                    novo = tentativa
    for lance, _nivel, q, n, ids in lances_que_nao_batem(novo, N_BARRA_CORTE):
        e = next((mudou[k] for k in ids if k in mudou), None)
        if e is None or not n:
            continue
        tentativa = _trabalho(novo)
        if _tentar(_redesenhar, tentativa, lance, q, n, f"N{e.depois.ferro.marca}",
                   int(e.depois.ferro.quantidade) - int(e.antes.ferro.quantidade)):
            continue
        novo, feito = tentativa, True
    return _diferenca(doc, novo, dif) if feito else dif


def por_que_nao(doc, lance: str) -> str:
    """O motivo de o corte do lance não se redesenhar com as barras da elevação; "" se dá para redesenhar."""
    from estructo.aplicacoes.pilar_detalhe import N_BARRA_CORTE
    from estructo.pilares.verificar_secao import lances_que_nao_batem
    for x, _nivel, q, n, ids in lances_que_nao_batem(doc, N_BARRA_CORTE):
        if x != lance or not n:
            continue
        ferro = next((o.ferro for o in doc.objetos if o.id in ids and o.ferro is not None), None)
        return _tentar(_redesenhar, _trabalho(doc), lance, q, n, f"N{ferro.marca}" if ferro else "", q - n)
    return ""


def _diferenca(doc, novo, dif):
    """`dif` refeita com tudo o que mudou de `doc` para `novo`, numa ação só."""
    antes, depois = {o.id: (i, o) for i, o in enumerate(doc.objetos)}, {o.id: (i, o) for i, o in enumerate(novo.objetos)}
    E = cd.EntradaDocumento
    props = [p for p in dif.propriedades if p[0] != "aplicacao"]
    return cd.DiferencaDocumento(
        dif.descricao, dif.documento_id,
        criados=tuple(E(k, indice=i, objeto=o) for k, (i, o) in depois.items() if k not in antes),
        alterados=tuple(E(k, antes=copy.deepcopy(o), depois=depois[k][1]) for k, (_i, o) in antes.items()
                        if k in depois and depois[k][1] != o),
        apagados=tuple(E(k, indice=i, objeto=copy.deepcopy(o)) for k, (i, o) in antes.items() if k not in depois),
        propriedades=(*props, ("aplicacao", copy.deepcopy(doc.aplicacao), novo.aplicacao)))
