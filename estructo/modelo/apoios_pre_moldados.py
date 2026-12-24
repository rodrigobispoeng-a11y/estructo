"""Apoio das vigas pré-moldadas (PRE.5, D-2830, D-2832 e D-2834): em que cota cada ponta assenta e como acertar a que está fora. Sem Qt.

A viga pré-moldada só assenta no topo do pilar que termina na planta ou num consolo. No topo, o fundo dela (ou do dente)
fica a altura do aparelho de apoio acima do concreto do pilar; no pilar que continua e na lateral de outra viga, ela assenta
no consolo lançado daquele lado, com a mesma regra. Também assenta na aba de um T ou L invertido e no topo de outra viga. As medidas verticais são em m abaixo do nível da planta (convenção do `dfs`).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

from estructo.modelo import consolos as cs
from estructo.modelo import pecas_pre_moldadas as pc

TOL = 1e-3                          # m; diferença de cota que ainda é encaixe
SEM_CONSOLO, FORA_DA_COTA, NA_VIGA, ABA_SEM_CALCULO = "PRE-13", "PRE-14", "PRE-16", "PRE-17"
IMPEDEM = (SEM_CONSOLO, FORA_DA_COTA)       # erro grave, como no TQS: o apoio no pilar; o apoio em outra viga é aviso (D-2834)
CORRECOES = CONSOLO, NIVEL, TOPO, MOVER, DENTE = ("Criar consolo", "Acertar o consolo", "Acertar o topo do pilar", "Mover a viga",
                                                  "Criar dente Gerber")
ALTURA_MINIMA_CONSOLO = 0.15        # m; na viga de apoio, a que sobra abaixo do aparelho para um consolo novo (D-2832)


@dataclass(frozen=True)
class Assento:
    """Uma peça num apoio. `topo` é o do consolo sob ela, o do pilar que termina na planta, o da aba ou o da outra viga;
    None = precisa de consolo."""
    viga_id: str
    viga: str
    pavimento_id: str
    pavimento: str
    apoio: str
    apoio_id: str
    fundo: float                    # da viga ou do dente, no apoio
    topo: float | None
    aparelho: float
    ponto: tuple[float, float]
    lado: str = ""                  # peça que chega ("antes") ou que sai ("depois") do apoio; vazio = as duas, ou a que passa
    ponta: str = ""                 # "inicio" ou "fim" na ponta da viga; vazio no apoio intermediário
    na_face: bool = False           # a peça para na face do apoio (ou na borda da aba), sem chegar ao topo dele
    face: float = 0.0               # face de cima da peça, sem a capa
    altura: float = 0.0             # da seção no apoio, sem o dente
    no_centro: float = 0.0          # fundo da viga no centro do apoio, sem o dente
    largura: float = 0.0            # do apoio, na direção da viga
    folga: float = 0.0
    indices: tuple[int, ...] = ()
    consolo: str = ""               # o que está sob a peça; vazio = nenhum
    consolo_id: str = ""
    saliencia: float = 0.0          # comprimento dele a partir da face, ou da aba a partir da alma
    em_viga: bool = False           # o apoio é outra viga
    aba: bool = False               # a peça assenta (ou deve assentar) na aba dela
    dente: float = 0.0              # comprimento do dente da peça neste apoio
    s_centro: float = 0.0           # m, do apoio ao longo do eixo da viga
    faces: tuple = ()               # ponto do eixo da peça em cada face em que cabe um consolo

    @property
    def desvio(self) -> float:
        """m: quanto o fundo está acima (+) ou abaixo (−) do topo do aparelho de apoio."""
        return 0.0 if self.topo is None else self.topo - self.aparelho - self.fundo

    @property
    def na_cota(self) -> bool:
        return self.topo is not None and abs(self.desvio) <= TOL

    @property
    def certo(self) -> bool:
        return self.na_cota and not self.na_face and not self.encosta

    @property
    def encosta(self) -> bool:
        """O consolo passa do dente e encosta no corpo da viga."""
        return bool(self.consolo_id) and self.dente > 0.0 and self.saliencia > self.folga + self.dente + TOL

    @property
    def chave(self) -> tuple:
        return (self.viga_id, self.apoio_id, self.indices, self.lado, self.pavimento_id)

    def mesmo(self, outro: "Assento") -> bool:
        """O mesmo apoio depois de uma mudança: a peça pode ter passado a ser uma só sobre ele, ou deixado de ser."""
        return self.chave[:3] == outro.chave[:3] and (self.lado == outro.lado or not self.lado or not outro.lado)


@dataclass(frozen=True)
class Correcao:
    nome: str                       # uma de CORRECOES
    detalhe: str
    elemento_id: str
    campos: tuple[tuple[str, object], ...]
    chave: tuple = ()               # do `Assento` que ela acerta
    criados: tuple = ()             # os consolos novos, com a família depois de cada um
    apoio: str = ""


@dataclass
class _Leitura:
    """O que `_da_viga` lê de uma viga numa leitura da planta; as correções são ensaiadas trocando a viga ou o pilar."""
    viga: object
    pav: object
    entrada: object
    recebem: dict                   # `pecas_pre_moldadas.que_recebem`
    auxiliar: float
    ids: dict
    indices: tuple[int, ...]
    vista: object                   # o edifício da repetição
    consolos: tuple                 # (consolo, família) da planta


class Conferencia:
    """Os apoios das vigas pré-moldadas do edifício, planta a planta, e o que corrige cada um. A repetição com exceção e a
    que tem pilar terminando são lidas à parte. A viga inclinada e o apoio em pilar fictício ficam de fora (D-2830)."""

    def __init__(self, edificio, criterios=()) -> None:
        from estructo.modelo.pre_moldado import e_pre_moldado
        self.edificio = edificio
        self._leituras: list[_Leitura] = []
        self._monolitico: dict[str, bool] = {}
        self._familias = {f.id: f for f in edificio.familias_consolo}       # e as que as correções criam
        self._criados: list[tuple[str, tuple]] = []                         # (pavimento, consolos novos)
        if not e_pre_moldado(edificio):
            self._por_leitura = []
            return
        self.folga = pc._criterio("pre_moldados_folga_viga", edificio, criterios)
        self.aparelho = pc._criterio("pre_moldados_altura_aparelho", edificio, criterios)
        for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
            if not any(pc._pre_moldada(v) or v.excecoes for v in pav.vigas):
                continue
            for vista, planta, terminam, indices in pc.leituras(edificio, pav):
                consolos = tuple((c, self._familias[c.familia_id]) for c in planta.consolos if c.familia_id in self._familias)
                ids = {p.nome: p.id for p in planta.vigas} | {q.nome: q.id for q in vista.pilares if not q.ficticio}
                for v, entrada, recebem, auxiliar in pc.entradas_da_planta(vista, planta, terminam):
                    if not entrada.inclinacao:
                        self._leituras.append(_Leitura(v, planta, entrada, recebem, auxiliar, ids, tuple(sorted(indices)),
                                                       vista, consolos))
        self._por_leitura = [self._ler(x) for x in self._leituras]

    @property
    def assentos(self) -> list[Assento]:
        return [a for lista in self._por_leitura for a in lista]

    @property
    def pendencias(self) -> list[Assento]:
        return [a for a in self.assentos if not a.certo]

    def _ler(self, x: _Leitura) -> list[Assento]:
        saida = []
        for do_apoio in _da_viga(x, self.folga, self.aparelho):
            dele = [self._no_consolo(x, a) for a in do_apoio]
            if len(dele) == 2 and not any(a.consolo_id for a in dele) and abs(dele[0].fundo - dele[1].fundo) <= TOL \
                    and len({(a.na_face, a.aba, a.topo, round(a.saliencia, 6)) for a in dele}) == 1:
                # as duas peças iguais no apoio: uma pendência só
                dele = [replace(dele[0], lado="", faces=dele[0].faces + dele[1].faces)]
            saida += dele
        return saida

    def _no_consolo(self, x: _Leitura, a: Assento) -> Assento:
        """O apoio com o consolo que está sob a peça, quando ela não assenta certo no topo do pilar."""
        if a.certo or not a.faces:
            return a
        achado = consolo_na_face(x.vista, x.pav, x.consolos, a.apoio_id, a.faces[0], self.folga)
        if achado is None:
            return a
        c, familia = achado
        return replace(a, topo=float(c.rebaixo), na_face=False, consolo=c.nome, consolo_id=c.id, saliencia=familia.comprimento)

    # --- ensaio ---
    def _com(self, correcao: Correcao) -> list[tuple[int, _Leitura, list[Assento]]]:
        """As leituras que a correção muda, já com ela."""
        campos, saida = dict(correcao.campos), []
        for k, x in enumerate(self._leituras):
            if correcao.nome in (CONSOLO, NIVEL):
                donos = {c.hospedeiro_id for c, _f in x.consolos if c.id == correcao.elemento_id} | {
                    c.hospedeiro_id for c, _f in correcao.criados}
                if x.pav.id != correcao.chave[4] or not any(x.ids.get(a.nome) in donos for a in x.entrada.apoios):
                    continue
                novo = replace(x, consolos=tuple((_mudado(c, campos) if c.id == correcao.elemento_id else c, f)
                                                 for c, f in x.consolos) + correcao.criados)
            else:
                # a viga que muda também pode ser o apoio de outra
                chave = next((n for n, q in x.recebem.items() if q.id == correcao.elemento_id), None)
                recebe = chave is not None and any(
                    chave in (a.nome, (pc.VIGA, a.nome)) or chave[1] in getattr(x.recebem.get(("no pilar", a.nome)), "nomes", ())
                    for a in x.entrada.apoios)
                if x.viga.id != correcao.elemento_id and not recebe:
                    continue
                novo = x
                if x.viga.id == correcao.elemento_id:
                    novo = replace(x, viga=_mudado(x.viga, campos))
                if chave is not None:
                    q = x.recebem[chave]
                    q = replace(q, viga=_mudado(q.viga, campos)) if isinstance(q, pc.VigaDeApoio) else _mudado(q, campos)
                    novo = replace(novo, recebem={**x.recebem, chave: q})
            saida.append((k, novo, self._ler(novo)))
        return saida

    def _resolve(self, assento: Assento, correcao: Correcao) -> bool:
        """A correção acerta este apoio e não estraga nenhum que está certo, nem é recusada pela validação da viga."""
        mudadas = self._com(correcao)
        antes = [a for k, _x, _l in mudadas for a in self._por_leitura[k]]
        depois = [a for _k, _x, lista in mudadas for a in lista]
        for a in (assento, *(b for b in antes if b.certo)):
            dele = [b for b in depois if a.mesmo(b)]
            if not dele or not all(b.certo for b in dele):
                return False
        return not any(x.viga.id == correcao.elemento_id and _recusada(self._leituras[k].viga, x.viga) for k, x, _l in mudadas)

    def correcoes(self, assento: Assento) -> list[Correcao]:
        """O que acerta a viga no apoio, cada correção já ensaiada."""
        if assento.certo:
            return []
        saida = []
        for grupo in self._candidatas(assento):
            boa = next((c for c in grupo if self._resolve(assento, c)), None)
            if boa is not None:
                saida.append(replace(boa, apoio=assento.apoio))
        return saida

    def _candidatas(self, a: Assento) -> tuple[list[Correcao], ...]:
        """Para cada correção, as medidas possíveis: pela seção na ponta da peça e pela do centro do apoio, que passa a valer
        quando a viga corre por cima do pilar."""
        from estructo.modelo.comandos import localizar
        x = next(x for x, lista in zip(self._leituras, self._por_leitura) if a in lista)
        viga = x.viga
        criar = [] if a.consolo_id or a.aba or a.desvio > 0 else self._consolos_novos(x, a)
        if a.topo is None:
            return (criar,)
        pilar = None if a.em_viga else next((q for q in x.recebem.values() if q.id == a.apoio_id), None)
        # a leitura da repetição com exceção já vem resolvida, sem a lista: a exceção se procura no elemento do edifício
        da_viga = localizar(self.edificio, viga.id)[3]
        fundos = list(dict.fromkeys((a.fundo, a.no_centro)))
        nivel, topo, mover, dente = [], [], [], []
        if a.consolo_id:
            r = round(a.fundo + a.aparelho, 6)
            nivel = [Correcao(NIVEL, f"o topo do {a.consolo} vai para {_nivel(r)}", a.consolo_id, (("rebaixo", r),), a.chave)]
        elif pilar is not None and not _excecao(localizar(self.edificio, pilar.id)[3], "desnivel_topo") and not self._recebe_moldada_no_local(x.pav, pilar):
            topo = [Correcao(TOPO, f"o topo do {a.apoio} vai para {_nivel(f + a.aparelho)}", pilar.id,
                             (("desnivel_topo", round(f + a.aparelho, 6)),), a.chave) for f in fundos]
        por_trecho = any("dfs" in t for t in viga.secoes_trecho or [] if isinstance(t, dict))
        if not por_trecho and not _excecao(da_viga, "dfs", "dfs_fim"):
            for f in fundos:
                d = a.topo - a.aparelho - f
                campos = [("dfs", round(float(viga.dfs) + d, 6))]
                if viga.dfs_fim is not None:
                    campos.append(("dfs_fim", round(float(viga.dfs_fim) + d, 6)))
                mover.append(Correcao(MOVER, f"a {a.viga} {'desce' if d > 0 else 'sobe'} {cm(d)}", viga.id, tuple(campos), a.chave))
        h = a.topo - a.aparelho - a.face
        tem_dente = viga.dente_inicio_c > 0.0 or viga.dente_fim_c > 0.0
        so_nas_pontas = viga.dente_so_nas_pontas or not tem_dente or all(
            b.ponta for lista in self._por_leitura for b in lista if b.viga_id == viga.id)
        if a.ponta and TOL < h < a.altura - TOL and so_nas_pontas and not _excecao(
                da_viga, "dente_inicio_c", "dente_inicio_h", "dente_fim_c", "dente_fim_h", "dente_so_nas_pontas"):
            # sobre o consolo ou a aba, o corpo da viga fica a uma folga da ponta dele, como na face do pilar
            c = math.ceil((a.saliencia if a.consolo_id or a.aba else a.largura + a.folga) * 1000 - 1e-6) / 1000
            dente = [Correcao(DENTE, f"dente de {cm(c)} de comprimento e {cm(h)} de altura na ponta da {a.viga}, {_onde(a)}; o "
                              "dimensionamento dele ainda não é feito", viga.id,
                              ((f"dente_{a.ponta}_c", c), (f"dente_{a.ponta}_h", round(h, 6)), ("dente_so_nas_pontas", True)),
                              a.chave)]
        return criar, nivel, topo, mover, dente

    def _consolos_novos(self, x: _Leitura, a: Assento) -> list[Correcao]:
        """Um consolo em cada face em que a peça precisa dele, centrado no eixo dela, com o topo no nível que falta. A família
        é a mais usada do edifício que cabe no lugar; sem nenhuma, uma nova (D-2832)."""
        if not a.faces:
            return []
        rebaixo = round(a.fundo + a.aparelho, 6)
        dona = next((v for v in x.pav.vigas if v.id == a.apoio_id), None)
        limite = None
        if dona is not None:
            from estructo.geometria.solidos import _desnivel_auxiliar
            # o consolo é um só em todas as repetições da planta: vale o fundo mais alto da viga de apoio
            limite = min(_desnivel_auxiliar(y.vista, y.pav.id, v) + float(v.dfs) + float(v.h) for y in self._leituras
                         if y.pav.id == x.pav.id for v in y.pav.vigas if v.id == dona.id) - rebaixo
            if limite < ALTURA_MINIMA_CONSOLO:
                return []
        usados = {c.nome for c, _f in x.consolos} | {c.nome for pav, pares in self._criados if pav == x.pav.id for c, _f in pares}
        lugares = []
        for ponto, direcao in a.faces:
            lugar = cs.no_ponto(x.vista, x.pav, ponto, centrar=False, dono=a.apoio_id, direcao=direcao)
            if lugar is None:
                return []
            lugares.append(lugar)
        largura = min(cs.largura_livre(x.vista, x.pav, lugar) for lugar in lugares)
        em_uso = cs.familias_em_uso(self.edificio)
        cabem = [f for f in self._familias.values() if f.b <= largura + TOL and (limite is None or f.altura <= limite + TOL)
                 and not cs.validar_familia(f, "")]
        familia = max(cabem, key=lambda f: em_uso.get(f.id, 0), default=None)
        if familia is None:
            altura = 0.40 if limite is None else min(0.40, math.floor(limite * 100 + 1e-6) / 100)
            familia = cs.FamiliaConsolo(cs.nome_livre({f.nome for f in self._familias.values()}, "CS"),
                                        b=math.floor(min(0.40, largura) * 100 + 1e-6) / 100, h_ponta=altura / 2, h_misula=altura / 2)
            if cs.validar_familia(familia, ""):
                return []
        novos = []
        for lugar in lugares:
            novos.append((cs.Consolo(cs.nome_livre(usados, "C"), familia_id=familia.id, rebaixo=rebaixo, **lugar), familia))
            usados.add(novos[-1][0].nome)
        quais = " e ".join(c.nome for c, _f in novos)
        return [Correcao(CONSOLO, f"{quais} no {a.apoio}, família {familia.nome} ({familia.titulo()} cm), com o topo do concreto "
                         f"{_nivel(rebaixo)}", "", (), a.chave, tuple(novos))]

    def _recebe_moldada_no_local(self, pav, pilar) -> bool:
        """O topo do pilar que também recebe viga moldada no local não desce sozinho: ela ficaria sem apoio."""
        from estructo.modelo.consistencia_planta import _secoes_do_lance, _trecho_toca_secao, _trechos
        if pilar.id not in self._monolitico:
            locais = [v for v in pav.vigas if not pc._pre_moldada(v)]
            secao = _secoes_do_lance(self.edificio, pav).get(pilar.id) if locais else None
            self._monolitico[pilar.id] = secao is not None and any(
                _trecho_toca_secao(p, q, secao) for v in locais for p, q in _trechos(v))
        return self._monolitico[pilar.id]

    # --- aplicar ---
    def corrigir(self, correcao: Correcao, em_todos: bool = False):
        """A `Diferenca` da correção, refeita com o modelo de agora; `em_todos`: a de mesmo nome em cada apoio que ainda a
        aceita depois das anteriores, numa ação só."""
        from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada, alterar
        primeiro = next((a for a in self.pendencias if a.chave == correcao.chave), None)
        por_elemento: dict[str, dict] = {}
        if primeiro is None or not self._aplicar(primeiro, correcao.nome, por_elemento):
            raise ComandoRecusado("o modelo mudou e esta correção não vale mais neste apoio; a lista foi refeita")
        if em_todos:
            for chave in [a.chave for a in self.pendencias]:
                a = next((x for x in self.pendencias if x.chave == chave), None)
                if a is not None:
                    self._aplicar(a, correcao.nome, por_elemento)
        novos, familias = [], {f.id for f in self.edificio.familias_consolo}
        contagem = {p.id: len(p.consolos) for p in self.edificio.pavimentos}
        for pav_id, pares in self._criados:
            for c, familia in pares:
                if familia.id not in familias:
                    novos.append(Entrada(familia.id, "FamiliaConsolo", "", len(familias), familia))
                    familias.add(familia.id)
                novos.append(Entrada(c.id, "Consolo", pav_id, contagem[pav_id], c))
                contagem[pav_id] += 1
        return Diferenca(correcao.nome, self.edificio.id, criados=tuple(novos), alterados=tuple(
            e for i, campos in por_elemento.items() for e in alterar(self.edificio, i, **campos).alterados))

    def _aplicar(self, assento: Assento, nome: str, por_elemento: dict) -> bool:
        c = next((c for c in self.correcoes(assento) if c.nome == nome), None)
        if c is None:
            return False
        for k, leitura, lista in self._com(c):
            self._leituras[k], self._por_leitura[k] = leitura, lista
        if c.criados:
            self._criados.append((assento.pavimento_id, c.criados))
            self._familias.update({f.id: f for _c, f in c.criados})
        else:
            por_elemento.setdefault(c.elemento_id, {}).update(c.campos)
        return True


def consolo_na_face(vista, pav, consolos, hospedeiro_id: str, face: tuple, folga: float) -> tuple | None:
    """(consolo, família) sob a peça que chega à `face` = (ponto do eixo, direção para fora) do hospedeiro; `consolos`: os da planta."""
    from estructo.geometria import poligonos as pg
    (px, py), (ux, uy) = face
    for c, familia in consolos:
        if c.hospedeiro_id != hospedeiro_id or familia.comprimento <= folga:
            continue
        onde = cs.lugar(_com_familia(vista, familia), pav, c)
        meio = (px + ux * familia.comprimento / 2, py + uy * familia.comprimento / 2)
        if onde is not None and pg.ponto_no_poligono(meio, onde.contorno(familia)) != pg.FORA:
            return c, familia
    return None


def _com_familia(edificio, familia):
    """O edifício com esta família na lista: a que a correção em ensaio cria ainda não está nele."""
    if any(f is familia for f in edificio.familias_consolo):
        return edificio
    novo = copy.copy(edificio)
    novo.familias_consolo = [f for f in edificio.familias_consolo if f.id != familia.id] + [familia]
    return novo


def _mudado(elemento, campos: dict):
    novo = copy.copy(elemento)
    for nome, valor in campos.items():
        setattr(novo, nome, valor)
    return novo


def _recusada(antes, depois) -> bool:
    from estructo.modelo import ERRO
    from estructo.modelo.elementos import validar_viga
    ja = {p.mensagem for p in validar_viga(antes, "")}
    return any(p.severidade == ERRO and p.mensagem not in ja for p in validar_viga(depois, ""))


def _excecao(elemento, *campos) -> bool:
    return any(set(campos) & set(x) for x in (elemento.excecoes or {}).values() if isinstance(x, dict))


def face_do_apoio(viga_eixo, entrada, a, lado: str) -> tuple:
    """((ponto, direção para fora),) do eixo da peça na face do apoio em que ela chega ou de que sai."""
    from estructo.modelo.elementos import ponto_na_viga
    if not lado:
        return ()
    s = a.s0 if lado == "antes" else a.s1
    achado = ponto_na_viga(viga_eixo, min(max(s, 0.0), entrada.comprimento))
    if achado is None:
        return ()
    (p, (ux, uy)), sinal = achado, -1.0 if lado == "antes" else 1.0
    return ((tuple(p), (ux * sinal, uy * sinal)),)


def _da_viga(x: _Leitura, folga: float, aparelho: float) -> list[list[Assento]]:
    """As peças em cada apoio da viga: a que chega e a que sai, ou a que passa."""
    from estructo.modelo.elementos import nome_exibido, ponto_na_viga
    from estructo.vigas.entrada import PILAR
    viga, pav, entrada, recebem, auxiliar, ids, indices = x.viga, x.pav, x.entrada, x.recebem, x.auxiliar, x.ids, x.indices
    entrada = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
    eixo = SimpleNamespace(pontos=list(entrada.eixo))
    vaos = pc.vaos_da_viga(viga, entrada, recebem, folga, auxiliar)
    saida, ultimo = [], len(entrada.apoios) - 1
    for k, a in enumerate(entrada.apoios):
        if a.nome not in ids:
            continue
        lados = [("antes", x1, dentes[1], q) for _p, q, _x0, x1, dentes, _f in vaos if q.apoio is a]
        lados += [("depois", x0, dentes[0], p) for p, _q, x0, _x1, dentes, _f in vaos if p.apoio is a]
        centro = min(max(a.centro, 0.0), entrada.comprimento)
        if not lados:                                   # a peça passa inteira sobre o apoio, ou ele está dentro de outro
            if not any(x0 <= a.centro <= x1 for _p, _q, x0, x1, _d, _f in vaos):
                continue
            lados = [("", centro, None, None)]
        pilar = recebem.get(a.nome) if a.tipo == PILAR else None
        aqui = pc.encontro(viga, entrada, a, recebem)
        achado = ponto_na_viga(viga, centro)
        dele = []
        for lado, s, dente, onde in lados:
            # um nada para dentro da peça: na mudança de seção vale a dela, não a do vão vizinho
            s = min(max(s + {"antes": -pc.TOL, "depois": pc.TOL}.get(lado, 0.0), 0.0), entrada.comprimento)
            face, altura = auxiliar + pc._topo(viga, entrada, s), entrada.secao(s)[1]
            ponta = "inicio" if k == 0 and a.s0 <= pc.TOL else "fim" if k == ultimo and a.s1 >= entrada.comprimento - pc.TOL else ""
            na_face = onde is not None and onde.na_face
            topo, aba = float(pilar.desnivel_topo) if pilar is not None else None, 0.0
            if aqui is not None:
                aba = aqui.abas[pc.LADOS.index(lado)] if na_face else 0.0
                if not na_face:
                    topo = aqui.topo
                elif onde.na_aba:
                    topo, na_face = aqui.aba, False
                elif face + altura / 2 < aqui.topo:         # mais por cima da outra viga que ao lado dela (D-2834)
                    topo, aba = aqui.topo, 0.0
                elif aba:
                    topo = aqui.aba
            dele.append(Assento(
                viga.id, nome_exibido(viga), pav.id, pav.nome, entrada.rotulo(a.nome), ids[a.nome],
                face + (dente[1] if dente else altura), topo, aparelho,
                tuple(achado[0]) if achado else tuple(viga.pontos[0]), lado, ponta, na_face, face, altura,
                auxiliar + pc._topo(viga, entrada, centro) + entrada.secao(centro)[1], a.largura, folga, indices,
                dente=dente[0] if dente else 0.0, s_centro=a.centro, faces=face_do_apoio(eixo, entrada, a, lado),
                em_viga=a.tipo != PILAR, aba=aba > 0.0, saliencia=aba))
        saida.append(dele)
    return saida


def assentos(edificio, criterios=()) -> list[Assento]:
    return Conferencia(edificio, criterios).assentos


def pendencias(edificio, criterios=()) -> list[Assento]:
    return Conferencia(edificio, criterios).pendencias


# --- textos -----------------------------------------------------------------------------------------
def cm(v: float) -> str:
    return f"{abs(v) * 100:.1f}".replace(".", ",") + " cm"


def _nivel(v: float) -> str:
    return "no nível da planta" if abs(v) < 5e-4 else f"{cm(v)} {'abaixo' if v > 0 else 'acima'} do nível da planta"


def _onde(a: Assento) -> str:
    """Onde a peça assenta, com a preposição."""
    da = f"da {a.apoio}" if a.em_viga else f"do {a.apoio}"
    return f"no consolo {a.consolo} {da}" if a.consolo_id else f"na aba {da}" if a.aba else f"no topo {da}"


def _peca(a: Assento) -> str:
    return {"antes": " (peça que chega)", "depois": " (peça que sai)"}[a.lado] if a.lado and not a.ponta else ""


def _codigo(a: Assento) -> str:
    return NA_VIGA if a.em_viga else SEM_CONSOLO if a.topo is None else FORA_DA_COTA


def mensagens(lista) -> list[tuple[str, str, tuple[Assento, ...]]]:
    """(código, texto, apoios) das pendências: uma linha por viga e nível no consolo que falta, uma por apoio fora da cota."""
    saida, consolos = [], {}
    for a in lista:
        if a.topo is None:
            consolos.setdefault((a.pavimento_id, a.viga_id, round(a.fundo, 3), a.em_viga), []).append(a)
        elif a.na_cota and a.na_face:
            para = f"borda da aba da {a.apoio}. O dente precisa cobrir a aba" if a.aba else \
                f"face {'da outra viga' if a.em_viga else 'do pilar'}. O dente precisa cobrir o topo {'dela' if a.em_viga else 'dele'}"
            saida.append((_codigo(a), f"{a.viga}{_peca(a)} não assenta {_onde(a)} ({a.pavimento}): ela para na {para}.", (a,)))
        elif a.na_cota and a.encosta:
            saida.append((_codigo(a), f"{a.viga}{_peca(a)} encosta {_onde(a)} ({a.pavimento}): o dente tem "
                          f"{cm(a.dente)} e o consolo, {cm(a.saliencia)}.", (a,)))
        elif not a.certo:
            lado = "acima" if a.desvio > 0 else "abaixo"
            consolo = "" if a.desvio > 0 or a.consolo_id or a.aba else f" Ou preveja um consolo, com o topo do aparelho {_nivel(a.fundo)}."
            saida.append((_codigo(a), f"{a.viga}{_peca(a)} fora da cota {_onde(a)} ({a.pavimento}): o fundo dela fica "
                          f"{cm(a.desvio)} {lado} do aparelho de apoio.{consolo}", (a,)))
    for grupo in consolos.values():
        a = grupo[0]
        onde = ", ".join(dict.fromkeys(x.apoio for x in grupo))
        saida.append((_codigo(a), f"{a.viga} sem consolo em {onde} ({a.pavimento}): o topo do aparelho de apoio deve ficar "
                      f"{_nivel(a.fundo)}.", tuple(grupo)))
    return saida


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    """(código, mensagem) para a Central: uma linha por tipo, com as vigas; os apoios e as correções ficam na consistência."""
    conferencia = Conferencia(edificio, criterios)
    lista = conferencia.pendencias
    saida = []
    for codigo, texto in ((SEM_CONSOLO, "vigas sem consolo onde o pilar continua"),
                          (FORA_DA_COTA, "vigas fora da cota ou sem assentar no pilar ou no consolo dele"),
                          (NA_VIGA, "vigas fora da cota ou sem consolo no apoio em outra viga")):
        do_tipo = [a for a in lista if _codigo(a) == codigo]
        if do_tipo:
            nomes = dict.fromkeys(f"{a.viga} ({a.pavimento})" for a in do_tipo)
            saida.append((codigo, f"{texto}: {pc._nomes(list(nomes))}. Veja os níveis em «Consistência da planta»."))
    abas = dict.fromkeys(f"{a.apoio} ({a.pavimento})" for a in conferencia.assentos if a.aba)
    if abas:
        saida.append((ABA_SEM_CALCULO, "a aba que recebe outra viga ainda não é verificada (flexão e cortante da aba, armadura de "
                      f"suspensão): {pc._nomes(list(abas))}. Dimensione à parte."))
    return saida
