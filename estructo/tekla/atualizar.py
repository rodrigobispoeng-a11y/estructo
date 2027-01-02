"""O que mudou no modelo do Tekla vira uma alteração do edifício aberto (TK.2, D-3211), que o Desfazer reverte. Sem Qt.

A comparação é entre dois edifícios lidos do mesmo jeito: o do modelo do Tekla e o que o Tekla devolveria se tudo estivesse como no
Estructo. Assim, o que a passagem pelo Tekla não guarda (cargas, tipo da laje, critérios) não aparece como mudança e fica como está.

- Elemento enviado pelo Estructo: a marca gravada na peça diz de que lado ele mudou. Só no Tekla: vem. Nos dois: fica o do Estructo, listado.
- Elemento feito no Tekla: reconhecido pela peça (`vinculo`), mesmo movida, e na primeira vez pelo lugar; vale o que está no Tekla.
- Elemento novo no Tekla entra. O apagado no Tekla é listado, e só sai daqui se a pessoa marcar (D-3214).
- Pavimento repetido: a mudança vem se estiver em todas as repetições.
- Armaduras enviadas: a mudança entra no detalhe (`receber_armaduras`).
"""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field, fields, replace

from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon

from estructo.geometria.solidos import COMPRIMENTO_ESTACA_VISTA
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pilar_inclinado
from estructo.modelo import sapatas as sp
from estructo.modelo.barras_metalicas import transpasses_na_nova_posicao
from estructo.modelo.blocos import contorno_na_planta, estacas_na_planta, para_local
from estructo.modelo.elementos import sincronizar_perfil
from estructo.modelo.perfis_metalicos import perfil
from estructo.tekla import atualizar_componentes, atualizar_ligacoes, curvas, receber_armaduras
from estructo.tekla.casar import _Lugar, no_mesmo_lugar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.marca import iguais, marca
from estructo.tekla.receber import TOL_NIVEL, ler_modelo
from estructo.tekla.receber_fundacoes import CHANFRO
from estructo.tekla.simular import leitura
from estructo.tekla.vinculo import _marca_do_modelo, chave_da_peca, guardar, ligada, pecas_do_modelo

TOL = 0.0015              # m
NA_CORDA = 0.30                  # m: das pontas da barra do Tekla às da curva
PREFIXOS = {"Pilar": "P", "Viga": "V", "Laje": "L", "BarraMetalica": "B", "Sapata": "S", "BlocoEstacas": "B", "Tubulao": "T", "VigaAlavanca": "VA",
            "Escada": "E"}
FUNDACOES = {"Sapata": "sapatas", "BlocoEstacas": "blocos", "Tubulao": "tubuloes", "VigaAlavanca": "vigas_alavanca"}     # nesta ordem ao criar
POR_PAVIMENTO = ("Viga", "Laje", "Escada")                    # os que se comparam em cada ocorrência do pavimento
SEM_MARCA = ["", ""]                                # difere de qualquer peça: a mudança que não veio aparece de novo da próxima vez
ORDEM = ("Resultado", "Muda", "Confira", "Nova", "Cria", "Apagado no Tekla", "Conflito", "Não veio", "Só no Tekla", "Não estão no Tekla")
ROTULO = {"Pilar": "pilar", "Viga": "viga", "Laje": "laje", "BarraMetalica": "barra", "Sapata": "sapata", "BlocoEstacas": "bloco",
          "Tubulao": "tubulão", "VigaAlavanca": "viga-alavanca", "Escada": "escada"}


@dataclass
class Atualizacao:
    diferenca: cmd.Diferenca
    linhas: list[tuple[str, str]] = field(default_factory=list)
    conflitos: int = 0
    apagados: dict[int, str] = field(default_factory=dict)      # linha de `linhas` → elemento apagado no Tekla, para a pessoa marcar
    plano: _Plano | None = field(default=None, repr=False)
    resumo: str = ""

    def com_apagados(self, ids=()) -> cmd.Diferenca:
        """A alteração, apagando também estes elementos."""
        return self.plano.com_apagados(self.diferenca, list(ids))

    def registro(self, ids=()) -> dict:
        """O `ponte_tekla` do edifício depois de aplicada a alteração."""
        return self.plano.registro(set(ids))


@dataclass
class _Item:
    """Um elemento lido: o tipo, o objeto montado e o pavimento em que está (None no pilar e na barra)."""
    tipo: str
    obj: object
    cota: float | None
    chave: tuple | None                 # (elemento, ocorrência) do Estructo; None no feito no Tekla
    pecas: list

    @property
    def ligado(self) -> set[tuple]:
        """Os elementos daqui a que a peça feita no Tekla já foi ligada: (elemento, ocorrência)."""
        achados = {chave_da_peca(i)[:2] for p in self.pecas for i in p.dados.get("vinculo") or ()}
        return achados if self.tipo in POR_PAVIMENTO else {(c, "") for c, _o in achados}


def _itens(r) -> list[_Item]:
    saida = []

    def por(tipo, obj, cota):
        pecas = r.origem[obj.id]
        p = pecas[0]
        saida.append(_Item(tipo, obj, cota, (p.elemento, p.ocorrencia if tipo in POR_PAVIMENTO else "") if p.elemento else None, pecas))
    for x in r.e.pilares:
        por("Pilar", x, None)
    for pav in r.e.pavimentos:
        for x in pav.vigas:
            por("Viga", x, pav.cota)
        for x in pav.lajes:
            por("Laje", x, pav.cota)
        for x in pav.escadas:
            por("Escada", x, pav.cota)
        for tipo, lista in FUNDACOES.items():
            for x in getattr(pav, lista):
                por(tipo, x, None)
    for x in r.e.barras_metalicas:
        por("BarraMetalica", x, None)
    return saida


class _Plano:
    def __init__(self, edificio, lido: dict, catalogo, criterios):
        self.e = edificio
        self.envio = edificio_para_tekla(edificio, catalogo, criterios)
        agora = {d["id"]: d for d in self.envio["pecas"]}
        self.lido = lido
        self.conhecidas = pecas_do_modelo(edificio.ponte_tekla, lido)
        self.no_modelo = {p.get("guid") for p in lido["pecas"]}
        self.tekla = ler_modelo(lido, pecas=self.conhecidas, fundacoes={
            x.id: tipo for pav in edificio.pavimentos for tipo, lista in FUNDACOES.items() for x in getattr(pav, lista)},
            chapas=[(c, lm.da_peca(edificio, c.id) is not None) for c in edificio.chapas_metalicas],
            ligacoes=edificio.ligacoes_metalicas, componentes=atualizar_componentes.conhecidos(edificio) if self.conhecidas else ())
        self.sem_catalogo = edificio_para_tekla(edificio)
        self.simulado = leitura(self.sem_catalogo)
        self.daqui = ler_modelo(self.simulado)
        self.agora = agora
        self.niveis = {round(i.cota, 3): i for i in edificio.instancias()}
        self.linhas: list[tuple[str, str]] = []
        self.conflitos = 0
        self.alterados: dict[str, cmd.Entrada] = {}
        self.criados: list[cmd.Entrada] = []
        self.mudancas: dict = {}               # (tipo, id, campo) → {cota: (valor, texto antes, texto depois)}
        self.vigas_novas: dict[str, str] = {}  # viga lida do Tekla → viga do edifício
        self.pilares_daqui: dict[str, str] = {}     # pilar (ou sapata) lido do Tekla → o do edifício
        self.pendentes: set[str] = set()       # elementos com mudança que não veio
        self.nascidos: list[tuple] = []        # (item do Tekla, id do elemento criado, pavimento)
        self.componentes: list[atualizar_componentes.Par] = []      # os do Tekla que são ligações daqui
        self.ligacoes_novas: list[tuple] = []  # (componente, id da ligação criada, a ligação lida)
        self.apagados: list[tuple[str, str]] = []
        self.sumidas: list = []                # as ligações apagadas inteiras no Tekla, também as que saem com a viga
        self.guids: dict[str, dict[str, str]] = {}    # elemento → {guid: id gravado}
        for g, d in self.conhecidas.items():
            for i in d["ids"]:
                self.guids.setdefault(chave_da_peca(i)[0], {})[g] = i

    def daqui_do_lido(self, ident: str) -> str:
        """O elemento daqui de um elemento lido do Tekla; vazio se ele não entrou."""
        return next((m.chave[0] for m, ts in self.juntas if any(t.obj.id == ident for t in ts)),
                    next((novo for t, novo, _o in self.nascidos if t.obj.id == ident), ""))

    # --- pares ------------------------------------------------------------------------------------------------------
    def _nivel(self, cota: float | None):
        """A ocorrência de pavimento do edifício nesta cota."""
        if cota is None:
            return None
        c = min(self.niveis, key=lambda q: abs(q - cota))
        return self.niveis[c] if abs(c - cota) <= TOL_NIVEL else None

    def parear(self) -> None:
        meus = _itens(self.daqui)
        livres = {id(m): m for m in meus}
        por_chave = {}
        for m in meus:
            por_chave.setdefault((m.tipo, m.chave), []).append(m)
        self.pares, novos = [], []
        itens = _itens(self.tekla)
        for t in itens:
            m = next((q for q in por_chave.get((t.tipo, t.chave), ()) if t.chave and id(q) in livres), None)
            if m is not None:
                del livres[id(m)]
                self.pares.append((m, t))
        feitos = {id(t) for _m, t in self.pares}
        for t in itens:                                            # a peça feita no Tekla, já ligada e que saiu do lugar
            candidatos = [q for q in livres.values() if q.tipo == t.tipo and q.chave in t.ligado] if id(t) not in feitos else []
            if candidatos and all(_juntos(q, t) < 0.5 for q in candidatos):
                m = max(candidatos, key=lambda q: _semelhanca(q, t))
                del livres[id(m)]
                feitos.add(id(t))
                self.pares.append((m, t))
        self.juntas = [(m, [t]) for m, t in self.pares]            # todas as peças de cada elemento, para o registro
        soltos = [t for t in itens if id(t) not in feitos]
        grupos: dict[int, list[_Item]] = {}
        for t in soltos:
            m = max((q for q in livres.values() if q.tipo == t.tipo), key=lambda q: (_juntos(q, t) >= 0.5, q.chave in t.ligado, _semelhanca(q, t)),
                    default=None)
            if m is not None and _juntos(m, t) >= 0.5:
                grupos.setdefault(id(m), []).append(t)
                if t.tipo == "Viga":
                    self.vigas_novas[t.obj.id] = m.chave[0]
            else:
                novos.append(t)
        self.em_partes: set[int] = set()       # um elemento daqui em várias peças do Tekla, ou o contrário: só a seção se compara
        for k, m in list(livres.items()):
            grupo = grupos.get(k) or [t for t in soltos if t.tipo == m.tipo and _juntos(m, t) >= 0.5][:1]
            if not grupo:
                continue
            if len(grupo) > 1 or k not in grupos:
                self.em_partes.add(k)
            del livres[k]
            self.pares.append((m, grupo[0]))
            self.juntas.append((m, grupo))
        # a viga-alavanca, a sapata e o que mais a volta não traz já estão aqui: a peça do Tekla no lugar delas não é nova
        trazidas = {p.dados["id"] for m in meus for p in m.pecas}
        demais = [_Lugar(d) for d in self.simulado["pecas"] if d["id"] not in trazidas]
        novos = [t for t in novos if not demais or not all(any(_Lugar(p.dados).junto(q) for q in demais) for p in t.pecas)]
        for m in [q for q in livres.values() if q.tipo == "VigaAlavanca"]:      # sem marca nem nome dela, chega como viga comum
            mesma = [t for t in novos if t.tipo == "Viga" and all(_Lugar(p.dados).junto(_Lugar(m.pecas[0].dados)) for p in t.pecas)]
            if mesma:
                del livres[id(m)]
                novos = [t for t in novos if t not in mesma]
        daqui = {m.chave[0] for m in meus}
        outro = [t for t in novos if t.chave and any(m.chave[0] == t.chave[0] and m.tipo != t.tipo for m in meus)]
        for t in outro:                                            # a sapata que ganhou estacas, o bloco que as perdeu
            m = next(m for m in meus if m.chave[0] == t.chave[0])
            livres.pop(id(m), None)
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{ROTULO[m.tipo]} {m.obj.nome}: no Tekla virou {ROTULO[t.tipo]}; mude aqui se for o caso"))
        novos = [t for t in novos if t not in outro]
        for curva, aqui, la in ((True, "é curvo", "reta"), (False, "é reto", "curva")):       # ao se curvar, a peça de antes fica no Tekla
            sobras = {id(t): b for t in novos if t.tipo in ("BarraMetalica", "Viga") for b in self.e.barras_metalicas
                      if bool(b.flecha) == curva and self._ficou_la(t, b)}
            if sobras:
                nomes = ", ".join(sorted({b.nome for b in sobras.values()}))
                self.linhas.append(("Só no Tekla", f"{nomes}: aqui o perfil {aqui}; a barra {la} continua lá e não volta"))
                novos = [t for t in novos if id(t) not in sobras]
        saiu = [t for t in novos if self._ja_foi_daqui(t, daqui)]
        if saiu:
            self.linhas.append(("Só no Tekla", f"{', '.join(sorted({self._onde(t) for t in saiu}))}: apagado aqui depois de ligado ao Tekla, e continua "
                                               "lá; não volta"))
        self.novos, self.faltam = [t for t in novos if t not in saiu], list(livres.values())
        for m, t in self.pares:
            if t.tipo in ("Pilar", "Sapata"):
                self.pilares_daqui[t.obj.id] = m.chave[0]
            if t.tipo == "Viga":
                self.vigas_novas[t.obj.id] = m.chave[0]

    @staticmethod
    def _ficou_la(t: _Item, b) -> bool:
        """A barra do Tekla é a `b` de antes de se curvar, ou de se endireitar: pela marca, pelo vínculo, pela identificação que ela tinha ou, a reta,
        por estar na corda."""
        if bool(getattr(t.obj, "flecha", 0.0)) == bool(b.flecha):
            return False
        if any(chave_da_peca(p.dados.get("id_alheio") or "")[0] == b.id for p in t.pecas):
            return True
        if t.chave or t.ligado:
            return (t.chave or ("",))[0] == b.id or any(c == b.id for c, _o in t.ligado)
        return bool(b.flecha) and t.tipo == "BarraMetalica" and any(
            math.dist(t.obj.inicio, p) < NA_CORDA and math.dist(t.obj.fim, q) < NA_CORDA for p, q in ((b.inicio, b.fim), (b.fim, b.inicio)))

    def _ja_foi_daqui(self, t: _Item, daqui: set[str]) -> bool:
        """O elemento que este edifício já teve e apagou. O de um nível que não existe mais aqui também."""
        if t.chave:
            return any(p.dados.get("guid") in self.conhecidas for p in t.pecas)
        return bool(t.ligado) and not any(c in daqui for c, _o in t.ligado)

    # --- quem mudou -------------------------------------------------------------------------------------------------
    def _lados(self, m: _Item, t: _Item) -> tuple[bool, bool]:
        """(mudou no Tekla, mudou no Estructo). A peça sem marca foi feita no Tekla, ou é de outra obra: vale o Tekla."""
        if (t.chave != m.chave and m.chave not in t.ligado) or not all(p.dados.get("base") for p in t.pecas):
            return True, False
        la = any(not iguais(marca(p.dados), p.dados["base"]) for p in t.pecas)
        if not t.chave:
            return la, False
        if m.tipo == "BlocoEstacas" and self._sumidas(m):          # uma estaca apagada muda o bloco
            la = True
        lidas = {p.dados["id"]: p.dados["base"] for p in t.pecas}
        minhas = {p.dados["id"] for p in m.pecas} - set(self._sumidas(m).values())
        aqui = lidas.keys() != minhas or any(not iguais(self.agora[i]["base"], b) for i, b in lidas.items())
        return la, aqui

    def comparar(self) -> None:
        for m, t in self.pares:
            la, aqui = self._lados(m, t)
            if not la:
                continue
            campos = list(COMPARA[t.tipo](self, m, t))
            if id(m) in self.em_partes:
                campos = [q for q in campos if q[0] in ("secao", "perfil", "poligono", "espessura")]
            if not campos:
                continue
            if aqui:
                self.conflitos += 1
                self.pendentes.add(m.chave[0])
                self.linhas.append(("Conflito", f"{self._onde(m)}: mudou no Tekla ({'; '.join(f'{q[3]} {q[5]}' for q in campos)}) e também no "
                                                "Estructo depois do envio; fica o do Estructo"))
                continue
            for campo, cota, valor, titulo, antes, depois in campos:
                self.mudancas.setdefault((t.tipo, m.chave[0], campo), {})[cota] = (valor, titulo, antes, depois)

    def _onde(self, item: _Item) -> str:
        nivel = self._nivel(item.cota)
        return f"{item.obj.nome}{f' ({nivel.nome})' if nivel else ''}"

    def _pilar(self, m: _Item, t: _Item):
        a, b = m.obj, t.obj
        niveis = [(titulo, *(self._cota(e, getattr(x, campo)) for e, x in ((self.daqui.e, a), (self.tekla.e, b)))) for campo, titulo in (
            ("nasce_pavimento_id", "nível em que nasce"), ("morre_pavimento_id", "nível em que morre"))]
        niveis = [q for q in niveis if abs(q[1] - q[2]) > TOL_NIVEL]
        if niveis and (a.inclinado or b.inclinado):                # a base e o topo lidos são os de outros níveis: não se comparam com os daqui
            self.linhas.append(("Não veio", f"{a.nome}: a posição e a inclinação, porque no Tekla o pilar nasce ou morre em outro nível"))
        else:
            if math.dist((a.x, a.y), (b.x, b.y)) > TOL:
                yield "posicao", None, (round(b.x - a.x, 6), round(b.y - a.y, 6)), "posição", _xy(a.x, a.y), _xy(b.x, b.y)
            yield from self._inclinacao(m, t)
        cruzado = False
        redondo = a.forma == b.forma == "Circular"
        if a.forma == b.forma == "Retangular":
            giro = math.remainder(b.angulo - a.angulo, math.pi)
            aco = any(q.perfil for q in (*a.lances, *b.lances))
            if aco:
                giro = math.remainder(b.angulo - a.angulo, 2 * math.pi)
            cruzado = not aco and abs(abs(giro) - math.pi / 2) < 0.01
            if not cruzado and abs(giro) > 0.002:
                yield "angulo", None, b.angulo, "giro", f"{math.degrees(a.angulo):.1f}°", f"{math.degrees(b.angulo):.1f}°"
        elif a.forma != b.forma:
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{a.nome}: no Tekla a seção é {b.forma.lower()} e aqui é {a.forma.lower()}; mude aqui se for o caso"))
            return
        la = {self._cota(self.tekla.e, q.pavimento_id): q for q in b.lances}
        for q in a.lances:
            c = self._cota(self.daqui.e, q.pavimento_id)
            r = la.get(min(la, key=lambda z: abs(z - c))) if la else None
            if r is None or min(abs(z - c) for z in la) > TOL_NIVEL:
                continue
            if q.perfil or r.perfil:
                if q.perfil != r.perfil and r.perfil:
                    yield "perfil", c, r.perfil, "perfil", q.perfil or _bh(q.b, q.h), r.perfil
            elif a.forma == "Poligonal":
                if Polygon(q.poligono).symmetric_difference(Polygon(r.poligono)).area > 0.01 * Polygon(q.poligono).area:
                    yield "poligono", c, (r.b, r.h, r.poligono), "seção", _bh(q.b, q.h), _bh(r.b, r.h)
            else:
                rb, rh = (r.h, r.b) if cruzado else (r.b, r.h)
                if abs(q.b - rb) > TOL or abs(q.h - rh) > TOL:
                    yield "secao", c, (round(rb, 4), round(rh, 4)), "seção", _bh(q.b, q.h) if not redondo else _bh(q.b), (
                        _bh(rb, rh) if not redondo else _bh(rb))
        for titulo, p, q in niveis:
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{a.nome}: {titulo} no Tekla é {_cota(q)} e aqui é {_cota(p)}; mude aqui se for o caso"))

    def _inclinacao(self, m: _Item, t: _Item):
        """O topo do pilar em relação à base e, no eixo quebrado, o de cada lance. As peças dão o eixo dos centros, e o pilar guarda o do ponto de
        inserção: vem o quanto o topo andou de uma leitura para a outra, somado ao que o pilar tem."""
        a, b = m.obj, t.obj

        def topos(e, x):
            if not x.eixo_por_lance:
                return {}
            return {round(self._cota(e, q.pavimento_id), 3): (q.dx_topo, q.dy_topo) for q in x.lances}
        p, q = topos(self.daqui.e, a), topos(self.tekla.e, b)
        iguais = p.keys() == q.keys() and all(math.dist(p[c], q[c]) <= TOL for c in p)
        d, e = ((x.topo_dx, x.topo_dy) if x.inclinado else (0.0, 0.0) for x in (a, b))
        if iguais and math.dist(d, e) <= TOL:
            return
        x = cmd.localizar(self.e, m.chave[0])[3]
        meu = (x.topo_dx, x.topo_dy) if x.inclinado else (0.0, 0.0)
        # posto a prumo, não sobra inclinação nenhuma
        topo = tuple(round(i + k - j, 6) for i, j, k in zip(meu, d, e)) if b.inclinado else (0.0, 0.0)
        lances = {}
        for c, v in q.items():
            nivel = self._nivel(c)
            if nivel is None or nivel.pavimento_id in lances:
                self.pendentes.add(m.chave[0])
                self.linhas.append(("Não veio", f"{a.nome}: no Tekla o eixo muda de inclinação dentro de um pavimento que se repete; mude aqui se for o caso"))
                return
            antes, lido = pilar_inclinado.deslocamento_em(self.e, x, c), pilar_inclinado.deslocamento_em(self.daqui.e, a, c)
            lances[nivel.pavimento_id] = tuple(round(i + k - j, 6) for i, j, k in zip(antes, lido, v))
        yield "inclinacao", None, (topo, lances), "topo em relação à base", _xy(*meu), _xy(*topo) + (", com o eixo quebrado nos níveis" if q else "")

    @staticmethod
    def _cota(e, pav_id: str) -> float:
        return next(p.cota for p in e.pavimentos if p.id == pav_id)

    def _viga(self, m: _Item, t: _Item):
        a, b, c = m.obj, t.obj, m.cota
        pontos, dfs, fim = [tuple(q) for q in b.pontos], b.dfs, b.dfs_fim
        if math.dist(a.pontos[0], pontos[0]) + math.dist(a.pontos[-1], pontos[-1]) > math.dist(a.pontos[0], pontos[-1]) + math.dist(
                a.pontos[-1], pontos[0]):
            pontos.reverse()                                       # lançada no Tekla no outro sentido
            if fim is not None:
                dfs, fim = fim, dfs
        if len(pontos) != len(a.pontos) or any(math.dist(p, q) > TOL for p, q in zip(a.pontos, pontos)):
            # com as pontas cortadas pelas ligações, a peça não vai de eixo a eixo: vem o quanto cada ponto andou
            real = cmd.localizar(self.e, m.chave[0])[3].pontos
            if len(pontos) == len(a.pontos) == len(real):
                pontos = [tuple(round(i + k - j, 6) for i, j, k in zip(*q)) for q in zip(real, a.pontos, pontos)]
            yield "pontos", c, pontos, "traçado", _linha(real), _linha(pontos)
        if a.perfil or b.perfil:
            if a.perfil != b.perfil and b.perfil:
                yield "perfil", c, b.perfil, "perfil", a.perfil or _bh(a.b, a.h), b.perfil
        elif abs(a.b - b.b) > TOL or abs(a.h - b.h) > TOL:
            yield "secao", c, (b.b, b.h), "seção", _bh(a.b, a.h), _bh(b.b, b.h)
        if abs(a.dfs - dfs) > TOL or abs((a.dfs if a.dfs_fim is None else a.dfs_fim) - (dfs if fim is None else fim)) > TOL:
            yield "dfs", c, (dfs, fim), "rebaixo", f"{a.dfs * 100:.1f} cm", f"{dfs * 100:.1f} cm"

    def _laje(self, m: _Item, t: _Item):
        a, b, c = m.obj, t.obj, m.cota
        if abs(a.espessura - b.espessura) > TOL:
            yield "espessura", c, b.espessura, "espessura", f"{a.espessura * 100:g} cm", f"{b.espessura * 100:g} cm"
        if abs(a.rebaixo - b.rebaixo) > TOL:
            yield "rebaixo", c, b.rebaixo, "rebaixo", f"{a.rebaixo * 100:.1f} cm", f"{b.rebaixo * 100:.1f} cm"
        p, q = Polygon(a.contorno), Polygon(b.contorno)
        if p.symmetric_difference(q).area > max(0.005 * p.area, 0.02):
            yield "contorno", c, (list(b.contorno), [self.vigas_novas.get(v, "") for v in b.vigas_contorno]), "contorno", _m2(p.area), _m2(q.area)
        novos, saem = ([f for f in x if not any(_mesmo_furo(f, g) for g in y)] for x, y in ((b.furos, a.furos), (a.furos, b.furos)))
        if novos or saem:
            yield "furos", c, (novos, saem), "furos", str(len(a.furos)), str(len(b.furos))

    def _barra(self, m: _Item, t: _Item):
        a, b = m.obj, t.obj
        if a.flecha or b.flecha:
            yield from self._curva(m, t)
            return
        a0, a1 = bm.eixo_montado(a)                        # MET.32: no Tekla está o perfil; `_por` acha a linha com a posição que a barra tem
        invertida = math.dist(a0, b.inicio) > math.dist(a0, b.fim)
        p, q = (b.fim, b.inicio) if invertida else (b.inicio, b.fim)
        if a.perfil != b.perfil:                           # antes das pontas: a linha sai do perfil novo
            yield "perfil", None, b.perfil, "perfil", a.perfil, b.perfil
        if math.dist(a0, p) > TOL or math.dist(a1, q) > TOL:
            real = bm.eixo_montado(cmd.localizar(self.e, m.chave[0])[3])      # com as pontas cortadas pelas ligações, vem o quanto cada uma andou
            novas = tuple(tuple(round(i + k - j, 6) for i, j, k in zip(*r)) for r in zip(real, (a0, a1), (p, q)))
            yield "pontas", None, novas, "posição", _linha(real), _linha(novas)
        if not invertida and abs(math.remainder(a.angulo - b.angulo, 2 * math.pi)) > 0.002 and math.dist(a0, p) + math.dist(a1, q) <= 2 * TOL:
            yield "angulo", None, b.angulo, "giro", f"{math.degrees(a.angulo):.1f}°", f"{math.degrees(b.angulo):.1f}°"

    def _curva(self, m: _Item, t: _Item):
        """AS.4m: a barra curva dos dois lados, ou só de um. A linha, a curva e o giro vêm juntos, na posição que a barra tem aqui."""
        a, b = m.obj, t.obj
        tres, meus = _tres_pontos(b), _tres_pontos(a)
        k = curvas.quarto(b) if b.flecha else None
        if curvas.no_outro_rumo(meus, tres):                               # lançada no Tekla no outro sentido
            outro = curvas.no_outro_sentido(perfil(b.perfil), k) if b.flecha else None
            if outro is not None or not b.flecha:
                tres, k = tres[::-1], outro
        mudou = any(math.dist(p, q) > TOL for p, q in zip(meus, tres))
        # o I de cabeça para baixo é o mesmo: fica o quarto que a barra tem
        girou = bool(a.flecha and b.flecha) and curvas.quarto(replace(a, perfil=b.perfil)) != k
        novo = copy.deepcopy(cmd.localizar(self.e, m.chave[0])[3])
        # AS.4u: a peça para no corte das ligações; a barra daqui segue de eixo a eixo
        lidos, tres = tres, curvas.com_as_pontas(_tres_pontos(novo), meus, tres)
        valor = (tres, b, curvas.quarto_real(a) if a.flecha and b.flecha and not girou else k)
        novo.perfil = b.perfil
        # com o perfil encostado na linha, a seção nova o tira do lugar
        mudou = mudou or bool(novo.flecha) and a.perfil != b.perfil and any(math.dist(p, q) > TOL for p, q in zip(_tres_pontos(novo), tres))
        if mudou or girou:
            self._por(novo, "arco", valor, a.nome)
        if erro := bm.erro_da_curva(novo):
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{a.nome}: {erro.rstrip('.')}; mude aqui se for o caso"))
            return
        if a.perfil != b.perfil:
            yield "perfil", None, b.perfil, "perfil", a.perfil, b.perfil
        if mudou:
            yield "arco", None, valor, "posição e curva", _da_curva(meus, a), _da_curva(lidos, b)
        elif girou:
            yield "arco", None, valor, "giro", f"{math.degrees(a.angulo):.1f}°", f"{math.degrees(b.angulo):.1f}°"

    def _escada(self, m: _Item, t: _Item):
        a, b = m.obj, t.obj
        if math.dist(a.pontos[0], b.pontos[0]) > 2 * TOL:
            yield "pe", m.cota, tuple(b.pontos[0]), "posição do pé", _xy(*a.pontos[0]), _xy(*b.pontos[0])
        u, v = (math.atan2(x.pontos[1][1] - x.pontos[0][1], x.pontos[1][0] - x.pontos[0][0]) for x in (a, b))
        if abs(giro := math.remainder(v - u, 2 * math.pi)) > 0.004:
            yield "partida", m.cota, giro, "direção em que parte", f"{math.degrees(u):.1f}°", f"{math.degrees(v):.1f}°"
        if a.giro != b.giro:
            yield "giro", m.cota, b.giro, "giro", a.giro.lower(), b.giro.lower()
        for campo, titulo, tol in (("raio", "raio", 0.004), ("largura", "largura", 0.004), ("espessura", "espessura", 0.004), ("piso", "piso", 0.002),
                                   ("espelho", "espelho", 0.001)):
            p, q = getattr(a, campo), getattr(b, campo)
            if abs(p - q) > tol:
                yield campo, m.cota, q, titulo, f"{p * 100:.1f} cm", f"{q * 100:.1f} cm"
        p, q = (a.desnivel_inicio, a.desnivel_fim), (b.desnivel_inicio, b.desnivel_fim)
        if math.dist(p, q) > 2 * TOL:
            yield "desniveis", m.cota, q, "pé e topo abaixo do nível", " e ".join(f"{v * 100:.1f}" for v in p), " e ".join(f"{v * 100:.1f}" for v in q) + " cm"

    def _fundacao(self, m: _Item, t: _Item):
        a, b = m.obj, t.obj
        p, q = _planta(m), _planta(t)
        if p.symmetric_difference(q).area > 0.004 * p.area or p.centroid.distance(q.centroid) > TOL:
            (c, d), (f, g) = ((k.centroid.x, k.centroid.y) for k in (p, q)), (_lados(k) for k in (p, q))
            if f == g and abs(p.area - q.area) < 0.004 * p.area:
                yield "planta", None, (a, b), "posição", _xy(*c), _xy(*d)
            else:
                yield "planta", None, (a, b), "base", _bh(*f), _bh(*g)
        if m.tipo == "BlocoEstacas" and _estacas(a, p) != _estacas(b, q):
            yield "estacas", None, (a, b), "estacas", _das_estacas(a), _das_estacas(b)
        medidas = {"Sapata": (("altura", "altura"), ("altura_borda", "altura na borda")), "BlocoEstacas": (("altura", "altura"),),
                   "Tubulao": (("comprimento", "comprimento"), ("altura_base", "altura do alargamento"), ("rodape", "rodapé"))}[m.tipo]
        if m.tipo == "Tubulao":
            medidas = (*medidas, ("fuste", "fuste"), ("base", "base"))
        for campo, titulo in (*medidas, ("desnivel_topo", "desnível do topo")):
            v, w = getattr(a, campo), getattr(b, campo)
            if campo == "altura_borda" and a.pilares and not b.pilares and abs(a.altura - b.altura) < 2 * TOL and abs(p.area - q.area) < 0.004 * p.area:
                continue                                           # longe do pilar, a volta não acha o topo do chanfro
            if abs(v - w) > 2 * TOL and not (m.tipo == "Tubulao" and campo in ("altura_base", "rodape") and b.base - b.fuste < 0.005):
                yield campo, None, w, titulo, f"{v * 100:g} cm", f"{w * 100:g} cm"

    def _alavanca(self, m: _Item, t: _Item):
        a, b = m.obj, t.obj
        if abs(a.b - b.b) > TOL or abs(a.h - b.h) > TOL:
            yield "secao", None, (b.b, b.h), "seção", _bh(a.b, a.h), _bh(b.b, b.h)
        if abs(a.desnivel_topo - b.desnivel_topo) > 2 * TOL:
            yield "desnivel_topo", None, b.desnivel_topo, "desnível do topo", f"{a.desnivel_topo * 100:g} cm", f"{b.desnivel_topo * 100:g} cm"

    # --- a alteração do edifício ------------------------------------------------------------------------------------
    def aplicar(self) -> None:
        for (tipo, ident, campo), cotas in self.mudancas.items():
            _tipo, pav_id, _k, obj = cmd.localizar(self.e, ident)
            grupos: dict[str, dict] = {}
            for c, v in cotas.items():
                grupos.setdefault(pav_id if c is None else self._nivel(c).pavimento_id, {})[c] = v
            for pav, vindas in grupos.items():
                valor, titulo, antes, depois = next(iter(vindas.values()))
                onde = obj.nome
                if None not in vindas:
                    todas = {c for c, i in self.niveis.items() if i.pavimento_id == pav}
                    onde += f" ({next(p.nome for p in self.e.pavimentos if p.id == pav)})"
                    if len(todas) > 1 and (len(vindas) < len(todas) or any(v[3] != depois for v in vindas.values())):
                        nomes = ", ".join(self._nivel(c).nome for c in sorted(vindas))
                        self.pendentes.add(ident)
                        self.linhas.append(("Não veio", f"{onde}: {titulo} {antes} → {depois} só em {nomes}. O pavimento se repete, e a mudança "
                                                        "não está igual em todos; separe o pavimento aqui antes"))
                        continue
                novo = self._depois(ident, tipo, pav_id, obj)
                if tipo == "Pilar" and pav:
                    novo = next(q for q in novo.lances if q.pavimento_id == pav)
                self._por(novo, campo, valor, onde)
                self.linhas.append(("Muda", f"{onde}: {titulo} {antes} → {depois}"))

    def _depois(self, ident, tipo, pav_id, obj):
        if ident not in self.alterados:
            self.alterados[ident] = cmd.Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=copy.deepcopy(obj))
        return self.alterados[ident].depois

    def _por(self, x, campo: str, valor, onde: str) -> None:
        if campo == "posicao":
            x.x, x.y = x.x + valor[0], x.y + valor[1]              # x e y são os do ponto de inserção, e a peça dá o meio da seção
        elif campo == "inclinacao":
            (x.topo_dx, x.topo_dy), lances = valor
            x.inclinado, x.eixo_por_lance = math.hypot(x.topo_dx, x.topo_dy) > TOL or bool(lances), bool(lances)
            for q in x.lances:
                q.dx_topo, q.dy_topo = lances.get(q.pavimento_id, (0.0, 0.0))
            pilar_inclinado.atualizar(self.e, x)
        elif campo == "pe":
            d = [q - p for p, q in zip(x.pontos[0], valor)]
            x.pontos = [(round(p[0] + d[0], 6), round(p[1] + d[1], 6)) for p in x.pontos]
        elif campo == "partida":
            (px, py), (qx, qy) = x.pontos
            c, s = math.cos(valor), math.sin(valor)
            x.pontos = [(px, py), (round(px + (qx - px) * c - (qy - py) * s, 6), round(py + (qx - px) * s + (qy - py) * c, 6))]
        elif campo == "desniveis":
            x.desnivel_inicio, x.desnivel_fim = valor
            x.nivel_inicio = x.nivel_fim = None                    # vinculados, os níveis mandariam nos desníveis
        elif campo == "secao":
            x.b, x.h = valor
        elif campo == "perfil":
            x.perfil = valor
            sincronizar_perfil(x)
            if isinstance(x, bm.BarraMetalica) and (extremos := bm.do_tirante(valor)):               # MET.39
                for c, v in extremos.items():
                    setattr(x, c, v)
                x.funcao = x.funcao if x.funcao in bm.FLEXIVEIS else bm.PASSAM[0]
        elif campo == "poligono":
            x.b, x.h, x.poligono = valor
        elif campo == "dfs":
            x.dfs, x.dfs_fim = valor
        elif campo == "pontas":
            inicio, fim = bm.linha_de(x, *valor)
            x.transpasses = transpasses_na_nova_posicao(x, inicio, fim)    # MET.9i
            x.inicio, x.fim = inicio, fim
        elif campo == "arco":
            tres, lida, k = valor
            if lida.flecha:
                curvas.por_no_arco(x, curvas.por_tres_pontos(*tres), k)
            else:
                x.flecha, x.curva_para, x.angulo = 0.0, bm.ACIMA, bm.giro_para(tres[0], tres[2], bm.eixos_locais(lida.inicio, lida.fim, lida.angulo)[2])
                x.inicio, x.fim = bm.linha_de(x, tres[0], tres[2])
        elif campo == "contorno":
            x.contorno = valor[0]
            x.vigas_contorno = [v for v in valor[1] if v]
        elif campo == "furos":
            novos, saem = valor
            x.furos = [*(f for f in x.furos if not any(_mesmo_furo(f, g) for g in saem)), *novos]
            if len([f for f in saem if any(_mesmo_furo(f, g) for g in x.furos)]):
                self.linhas.append(("Não veio", f"{onde}: um furo apagado no Tekla é uma abertura aqui; apague-a aqui"))
        elif campo == "planta":
            _levar_a_planta(x, *valor)
        elif campo == "estacas":
            _levar_as_estacas(x, *valor)
        else:
            setattr(x, campo, valor)
            if campo == "altura" and getattr(x, "altura_automatica", False):
                x.altura_automatica = False
            if campo == "altura" and hasattr(x, "altura_borda"):   # a borda nunca passa da altura; a dela vem em seguida
                x.altura_borda = min(x.altura_borda, valor)

    # --- novos no Tekla ---------------------------------------------------------------------------------------------
    def criar(self) -> None:
        por_pav: dict = {}
        for t in self.novos:
            if t.tipo in ("Pilar", "BarraMetalica"):
                self._criar_no_edificio(t)
                continue
            if t.tipo in FUNDACOES:
                continue
            nivel = self._nivel(t.cota)
            if nivel is None:
                self.linhas.append(("Não veio", f"{ROTULO[t.tipo]} {t.obj.nome}: está na cota {_cota(t.cota)}, sem pavimento aqui"))
                continue
            por_pav.setdefault((t.tipo, nivel.pavimento_id, _identidade(t)), []).append((t, nivel))
        for (tipo, pav_id, _i), vindos in sorted(por_pav.items(), key=lambda q: q[0][0] != "Viga"):
            pav = next(p for p in self.e.pavimentos if p.id == pav_id)
            t = vindos[0][0]
            todas = [i for i in self.niveis.values() if i.pavimento_id == pav_id]
            if len(vindos) < len(todas):
                self.linhas.append(("Não veio", f"{ROTULO[tipo]} {t.obj.nome}: feita só em {', '.join(n.nome for _t, n in vindos)}, e o pavimento "
                                                f"{pav.nome} se repete; separe o pavimento aqui antes"))
                continue
            novo = copy.deepcopy(t.obj)
            lista = {"Viga": pav.vigas, "Laje": pav.lajes, "Escada": pav.escadas}[tipo]
            novo.nome = self._nome(tipo, novo.nome, [x.nome for x in lista], pav_id)
            if tipo == "Viga":
                self.vigas_novas.update({v.obj.id: novo.id for v, _n in vindos})
            self.nascidos += [(v, novo.id, f"{pav_id}:{n.indice}") for v, n in vindos]
            if tipo == "Laje":
                novo.vigas_contorno = [self.vigas_novas[v] for v in novo.vigas_contorno if v in self.vigas_novas]
            self._entrada(tipo, pav, lista, novo)

        for t in sorted((q for q in self.novos if q.tipo in FUNDACOES), key=lambda q: list(FUNDACOES).index(q.tipo)):
            self._criar_fundacao(t)

    def _criar_fundacao(self, t: _Item) -> None:
        cota = next(p.cota for p in self.tekla.e.pavimentos if t.obj in getattr(p, FUNDACOES[t.tipo]))
        nivel, novo = self._nivel(cota), copy.deepcopy(t.obj)
        nome = f"{ROTULO[t.tipo]} {novo.nome}"
        if nivel is None:
            self.linhas.append(("Não veio", f"{nome}: está na cota {_cota(cota)}, sem pavimento aqui"))
            return
        pav = next(p for p in self.e.pavimentos if p.id == nivel.pavimento_id)
        if t.tipo == "VigaAlavanca":
            novo.sapata_divisa, novo.equilibrio = (self.pilares_daqui.get(i, "") for i in (novo.sapata_divisa, novo.equilibrio))
            existe = next((s for s in pav.sapatas if s.id == novo.sapata_divisa), None)
            if not novo.sapata_divisa or not novo.equilibrio or existe is not None and existe.tipo != "Divisa":
                self.linhas.append(("Não veio", f"{nome}: aqui ela precisa de uma sapata de divisa; mude o tipo da sapata antes"))
                return
        else:
            nascem = {p.id for p in self.e.pilares if p.nasce_pavimento_id == pav.id} | {
                c.id for c in self.criados if c.tipo == "Pilar" and c.objeto.nasce_pavimento_id == pav.id}
            novo.pilares = [k for i in novo.pilares if (k := self.pilares_daqui.get(i)) in nascem and sp.fundacao_do_pilar(pav, k) is None]
        lista = getattr(pav, FUNDACOES[t.tipo])
        if t.tipo == "Sapata" and not novo.pilares:
            self._chanfro_da_copia(novo, t, nome)
        novo.nome = self._nome(t.tipo, novo.nome, [x.nome for x in lista], pav.id)
        self.pilares_daqui[t.obj.id] = novo.id
        self.nascidos.append((t, novo.id, f"{pav.id}:1"))
        self._entrada(t.tipo, pav, lista, novo)

    def _chanfro_da_copia(self, novo, t: _Item, nome: str) -> None:
        """Sem pilar, a peça não diz onde é o topo do chanfro: a cópia, feita no Tekla, de uma sapata daqui usa o da original."""
        d = t.pecas[0].dados
        volume = float(d.get("volume") or 0.0) / 1e9
        if not volume or volume >= CHANFRO * Polygon(novo.contorno).area * novo.altura:
            return
        ident = chave_da_peca(d.get("id_alheio") or "")[0]
        for pav in self.e.pavimentos:
            for s in pav.sapatas:
                topo = sp.plataforma(self.e, pav.id, s) if s.id == ident else None
                a, b = ((max(q[k] for q in x.contorno) - min(q[k] for q in x.contorno) for k in (0, 1)) for x in (s, novo))
                if topo is None or any(abs(p - q) > TOL for p, q in zip(a, b)) or abs(s.altura - novo.altura) > TOL or (
                        abs(math.remainder(s.angulo - novo.angulo, 2 * math.pi)) > 1e-3):
                    continue
                du, dv = (min(q[k] for q in s.contorno) - min(q[k] for q in novo.contorno) for k in (0, 1))
                novo.altura_borda, novo.plataforma_solta = s.altura_borda, (topo[0] - du, topo[1] - du, topo[2] - dv, topo[3] - dv)
                return
        self.linhas.append(("Não veio", f"{nome}: o chanfro; sem pilar em cima, ela entra reta, com {novo.altura * 100:.0f} cm. Acerte a altura da borda aqui"))

    def _criar_no_edificio(self, t: _Item) -> None:
        novo = copy.deepcopy(t.obj)
        if t.tipo == "Pilar":
            lances = []
            pontas = [self._nivel(self._cota(self.tekla.e, i)) for i in (novo.nasce_pavimento_id, novo.morre_pavimento_id)]
            for q in novo.lances:
                nivel = self._nivel(self._cota(self.tekla.e, q.pavimento_id))
                if nivel is not None and nivel.pavimento_id not in {r.pavimento_id for r in lances}:
                    q.pavimento_id = nivel.pavimento_id
                    lances.append(q)
            if None in pontas or not lances:
                self.linhas.append(("Não veio", f"pilar {novo.nome}: nasce ou morre num nível que não existe aqui"))
                return
            novo.nasce_pavimento_id, novo.morre_pavimento_id = (n.pavimento_id for n in pontas)
            novo.lances = lances
            if novo.inclinado:
                pilar_inclinado.atualizar(self.e, novo)
        self.nascidos.append((t, novo.id, ""))
        lista = self.e.pilares if t.tipo == "Pilar" else self.e.barras_metalicas
        novo.nome = self._nome(t.tipo, novo.nome, [x.nome for x in lista], "")
        self.pilares_daqui[t.obj.id] = novo.id
        self._entrada(t.tipo, None, lista, novo)

    def _nome(self, tipo: str, nome: str, usados: list[str], pav_id: str) -> str:
        usados = {*usados, *(c.objeto.nome for c in self.criados if c.tipo == tipo and c.pavimento_id == pav_id)}
        k = 1
        while nome in usados:
            nome, k = f"{PREFIXOS[tipo]}{k}", k + 1
        return nome

    def _entrada(self, tipo: str, pav, lista, novo) -> None:
        pav_id = pav.id if pav is not None else ""
        ja = sum(c.tipo == tipo and c.pavimento_id == pav_id for c in self.criados)
        self.criados.append(cmd.Entrada(novo.id, tipo, pav_id, len(lista) + ja, novo))
        self.linhas.append(("Cria", f"{ROTULO[tipo]} {novo.nome}{f' ({pav.nome})' if pav is not None else ''}"))

    # --- o que falta no Tekla ---------------------------------------------------------------------------------------
    def _sumidas(self, m: _Item) -> dict[str, str]:
        """As peças do elemento que o modelo já teve e não tem mais: {guid: identificação}."""
        dela = {g: i for g, i in self.guids.get(m.chave[0], {}).items() if m.tipo not in POR_PAVIMENTO or chave_da_peca(i)[1] == m.chave[1]}
        minhas = {p.dados["id"] for p in m.pecas}
        return {g: i for g, i in dela.items() if g not in self.no_modelo and (i in minhas or self.conhecidas[g].get("marca") is not None)}

    def ausentes(self) -> None:
        for m, t in self.pares:
            n = len(self._sumidas(m)) if m.tipo != "BlocoEstacas" else 0
            if n and any(p.dados.get("guid") in self.guids.get(m.chave[0], {}) for p in t.pecas):
                self.linhas.append(("Não veio", f"{self._onde(m)}: {n} das peças foi apagada no Tekla e as outras continuam lá; mude aqui se for o caso"
                                    if n == 1 else f"{self._onde(m)}: {n} das peças foram apagadas no Tekla e as outras continuam lá; mude aqui se for "
                                                   "o caso"))
        for m in [q for q in self.faltam if q.tipo == "Escada" and q.chave[0] in self.tekla.quebradas]:
            self.faltam.remove(m)
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{self._onde(m)}: no Tekla a escada tem placas a menos ou fora do lugar; mude aqui se for o caso"))
        for m in [q for q in self.faltam if q.tipo == "BarraMetalica" and q.chave[0] in self.tekla.recusadas]:
            self.faltam.remove(m)
            self.pendentes.add(m.chave[0])
            self.linhas.append(("Não veio", f"{m.obj.nome}: {self.tekla.recusadas[m.chave[0]]}; mude aqui se for o caso"))
        sumiram = [m for m in self.faltam if self._sumidas(m)]
        por_elemento: dict[str, list[_Item]] = {}
        for m in sumiram:
            por_elemento.setdefault(m.chave[0], []).append(m)
        for ident, vindos in por_elemento.items():
            m = vindos[0]
            restam = any(q.chave[0] == ident for q, _t in self.pares) or any(q.chave[0] == ident for q in self.faltam if q not in sumiram)
            _tipo, pav_id, _k, obj = cmd.localizar(self.e, ident)
            onde = f"{ROTULO[m.tipo]} {obj.nome}" + (f" ({next(p.nome for p in self.e.pavimentos if p.id == pav_id)})" if pav_id else "")
            if restam:
                self.linhas.append(("Não veio", f"{onde}: apagado no Tekla só em {', '.join(self._nivel(q.cota).nome for q in vindos)}, e o pavimento se "
                                                "repete; separe o pavimento aqui antes"))
                continue
            com_ele = [x.objeto.nome for x in cmd.apagar(self.e, [ident], propagar=True).apagados if x.id != ident and getattr(x.objeto, "nome", "")]
            self.apagados.append((ident, onde + (f" e o que está nele: {', '.join(com_ele)}" if com_ele else "")))
        nomes = sorted({self._onde(m) if m.tipo in POR_PAVIMENTO else m.obj.nome for m in self.faltam if m not in sumiram})
        if nomes:
            mais = f" e mais {len(nomes) - 20}" if len(nomes) > 20 else ""
            self.linhas.append(("Não estão no Tekla", ", ".join(nomes[:20]) + mais + ". São novos aqui, ou o modelo aberto ainda não os recebeu; "
                                                                                    "ficam como estão"))

    def com_apagados(self, dif: cmd.Diferenca, ids: list[str]) -> cmd.Diferenca:
        if not ids:
            return dif
        corte = cmd.apagar(self.e, ids, propagar=True)
        saem = {x.id for x in corte.apagados}
        alterados = {x.id: x for x in dif.alterados if x.id not in saem}
        for x in corte.alterados:
            if x.id not in alterados:
                alterados[x.id] = x
                continue
            depois = copy.deepcopy(alterados[x.id].depois)         # a mudança que veio do Tekla mais a referência que sai
            for f in fields(x.antes):
                if getattr(x.antes, f.name) != getattr(x.depois, f.name):
                    atual, sai = getattr(depois, f.name), getattr(x.antes, f.name)
                    fica = getattr(x.depois, f.name)
                    setattr(depois, f.name, [q for q in atual if q in fica or q not in sai] if isinstance(atual, list) else fica)
            alterados[x.id] = cmd.Entrada(x.id, x.tipo, x.pavimento_id, antes=x.antes, depois=depois)
        # o que uma ligação mudada ganhou sai com ela
        delas = {i for x in dif.alterados if x.tipo == "LigacaoMetalica" and x.id in saem for i in x.depois.criadas.values()}
        delas |= {i for p in self.componentes if p.ligacao is not None and p.ligacao.id in saem for i in p.criados}
        criados = tuple(x for x in copy.deepcopy(dif.criados) if x.id not in delas)
        for x in criados:
            if x.tipo == "Laje":
                x.objeto.vigas_contorno = [v for v in x.objeto.vigas_contorno if v not in saem]
        return cmd.Diferenca(dif.descricao, dif.edificio_id, criados=criados, alterados=tuple(alterados.values()),
                              apagados=(*(x for x in dif.apagados if x.id not in saem), *corte.apagados))

    def registro(self, apagados: set[str]) -> dict:
        apagados = apagados | {i for x in self.e.ligacoes_metalicas if x.id in apagados for i in x.criadas.values()}
        atual, saida, feitas = _marca_do_modelo(self.lido), dict(self.conhecidas), {}
        elementos = [(ident, f"{ident}:{oc or ':1'}", t) for (m, ts) in self.juntas for ident, oc in (m.chave,) for t in ts]
        elementos += [(ident, f"{ident}:{oc or ':1'}", t) for t, ident, oc in self.nascidos]
        for ident, chave, t in elementos:
            for p in t.pecas:
                g, d = p.dados.get("guid"), p.dados
                if not g:
                    continue
                if d.get("id") and chave_da_peca(d["id"])[0] == ident:
                    saida.setdefault(g, {"ids": [d["id"]], "envio": atual, "marca": None})
                    continue
                antes = self.conhecidas.get(g)
                nova = ligada([], d) if ident not in self.pendentes else {**(antes or {"envio": "", "marca": SEM_MARCA}), "ids": []}
                feitas.setdefault(g, nova)["ids"].append(chave)
        saida.update(feitas)
        saida = {g: d for g, d in saida.items() if not {chave_da_peca(i)[0] for i in d["ids"]} <= apagados}
        guardado = self.e.ponte_tekla if self.conhecidas else {}
        novo = guardar(guardado, saida)
        if atual and atual not in novo["envios"]:
            novo["envios"].append(atual)
        novo.pop("componentes", None)
        if componentes := atualizar_componentes.registros(self, apagados):
            novo["componentes"] = componentes
        return novo if saida else self.e.ponte_tekla


COMPARA = {"Pilar": _Plano._pilar, "Escada": _Plano._escada, "Viga": _Plano._viga, "Laje": _Plano._laje, "BarraMetalica": _Plano._barra,
           "Sapata": _Plano._fundacao, "BlocoEstacas": _Plano._fundacao, "Tubulao": _Plano._fundacao, "VigaAlavanca": _Plano._alavanca}


def _planta(m: _Item) -> Polygon:
    if m.tipo == "Tubulao":
        return Point(m.obj.origem).buffer(m.obj.base / 2)
    return Polygon(contorno_na_planta(m.obj))


def _lados(p: Polygon) -> tuple[float, float]:
    """Os lados do retângulo que envolve a base, em m, do menor ao maior, ao meio centímetro."""
    c = list(p.minimum_rotated_rectangle.exterior.coords)
    return tuple(sorted(round(math.dist(a, b) * 200) / 200 for a, b in zip(c, c[1:3])))


def _estacas(bloco, planta: Polygon) -> set:
    """As estacas pela posição a partir do centro da base: o bloco movido inteiro não as muda."""
    c = planta.centroid
    return {(round((q[0] - c.x) / 0.005), round((q[1] - c.y) / 0.005), round(s.diametro, 3), _comprimento(s)) for s, q in estacas_na_planta(bloco)}


def _comprimento(estaca) -> float | None:
    """A estaca sem comprimento vai ao Tekla como um toco, só para a vista."""
    c = estaca.comprimento
    return None if c is None or c <= COMPRIMENTO_ESTACA_VISTA + 1e-3 else round(c, 2)


def _das_estacas(bloco) -> str:
    return " + ".join(f"{n} Ø{d * 100:g}{f' × {c:g} m' if c else ''}" for (d, c), n in Counter((s.diametro, _comprimento(s)) for s in bloco.estacas).items())


def _levar_a_planta(x, a, b) -> None:
    """`x` (o do edifício) recebe a base de `b` (do Tekla); `a` é o próprio `x` lido como do Tekla: a diferença entre os dois é a mudança."""
    if not hasattr(x, "contorno"):                                         # o tubulão
        x.origem = (round(x.origem[0] + b.origem[0] - a.origem[0], 6), round(x.origem[1] + b.origem[1] - a.origem[1], 6))
        return
    p, q = (Polygon(contorno_na_planta(k)) for k in (a, b))
    dx, dy = q.centroid.x - p.centroid.x, q.centroid.y - p.centroid.y
    x.origem = (round(x.origem[0] + dx, 6), round(x.origem[1] + dy, 6))
    if translate(p, dx, dy).symmetric_difference(q).area <= 0.004 * p.area:
        return
    giro = math.remainder(b.angulo - a.angulo, math.pi / 2)
    if abs(giro) > 0.002:
        x.angulo += giro
    x.contorno = [(round(u, 6), round(v, 6)) for u, v in (para_local(x, k) for k in contorno_na_planta(b))]
    if hasattr(x, "arranjo"):
        x.arranjo, x.forma_contorno = "", ""


def _levar_as_estacas(x, a, b) -> None:
    """As estacas do Tekla no bloco `x`, já na base nova; a que continua perto de onde estava guarda as rigidezes e as cargas admissíveis."""
    p, q = (Polygon(contorno_na_planta(k)).centroid for k in (a, b))
    livres = [(s, (c[0] + q.x - p.x, c[1] + q.y - p.y)) for s, c in estacas_na_planta(x)]
    novas = []
    for s, c in estacas_na_planta(b):
        perto = min(livres, key=lambda k: math.dist(k[1], c), default=None)
        u, v = (round(k, 4) + 0.0 for k in para_local(x, c))
        if perto is not None and math.dist(perto[1], c) <= 2 * s.diametro:
            livres.remove(perto)
            d = perto[0].diametro if abs(perto[0].diametro - s.diametro) < TOL else s.diametro
            novas.append(replace(perto[0], x=u, y=v, diametro=d, comprimento=_comprimento(s), **({} if d == perto[0].diametro else {"secao": None})))
        else:
            novas.append(replace(s, x=u, y=v, comprimento=_comprimento(s)))
    x.estacas = [replace(s, id=f"E{k}") for k, s in enumerate(novas, start=1)]
    x.arranjo, x.espacamento_d = "", None


def _juntos(m: _Item, t: _Item) -> float:
    """O quanto o elemento do Tekla ocupa o lugar do daqui, de 0 a 1."""
    a, b = m.obj, t.obj
    if m.tipo == "VigaAlavanca":
        p, q = m.pecas[0].linha, t.pecas[0].linha
        return float(no_mesmo_lugar(p[0], p[-1], q[0], q[-1]))
    if m.tipo in FUNDACOES:
        p, q = _planta(m), _planta(t)
        return p.intersection(q).area / max(min(p.area, q.area), 1e-6)
    if m.tipo == "BarraMetalica":
        if a.flecha or b.flecha:
            return float(bool(a.flecha and b.flecha) and curvas.no_mesmo_lugar(_tres_pontos(a), _tres_pontos(b)))
        return float(no_mesmo_lugar(*bm.eixo_montado(a), b.inicio, b.fim))
    if m.tipo == "Escada":
        return float(abs(m.cota - t.cota) <= TOL_NIVEL and math.dist(a.pontos[0], b.pontos[0]) <= 0.10)
    if m.tipo == "Pilar":
        p, q = m.pecas, t.pecas
        z = min(p[-1].z1, q[-1].z1) - max(p[0].z0, q[0].z0)
        junto = math.dist((a.x, a.y), (b.x, b.y)) <= 0.10
        return z / max(min(p[-1].z1 - p[0].z0, q[-1].z1 - q[0].z0), 1e-6) if junto else 0.0
    if abs(m.cota - t.cota) > TOL_NIVEL:
        return 0.0
    if m.tipo == "Viga":
        p, q = LineString(a.pontos), LineString(b.pontos)
        return p.intersection(q.buffer(0.10, cap_style="flat")).length / max(min(p.length, q.length), 1e-6)
    p, q = Polygon(a.contorno), Polygon(b.contorno)
    return p.intersection(q).area / max(min(p.area, q.area), 1e-6)


def _semelhanca(m: _Item, t: _Item) -> tuple:
    """Para escolher entre os que estão no mesmo lugar (placas empilhadas, vigas que se emendam): o de tamanho e seção mais próximos."""
    junto = _juntos(m, t)
    if junto < 0.5 or m.tipo not in ("Viga", "Laje"):
        return junto >= 0.5, junto, 0.0
    if m.tipo == "Viga":
        a, b = (LineString(q.obj.pontos).length for q in (m, t))
        secao = abs(m.obj.h - t.obj.h) + abs(m.obj.b - t.obj.b)
    else:
        a, b = (Polygon(q.obj.contorno).area for q in (m, t))
        secao = abs(m.obj.espessura - t.obj.espessura)
    return True, round(junto * min(a, b) / max(a, b), 2), -secao


def _identidade(t: _Item) -> tuple:
    x = t.obj
    if t.tipo == "Viga":
        return tuple(sorted((round(p[0], 2), round(p[1], 2)) for p in x.pontos)), round(x.b, 3), round(x.h, 3), round(x.dfs, 2), x.perfil
    if t.tipo == "Escada":
        return tuple(round(v, 2) for p in x.pontos for v in p), round(x.raio, 2), round(x.largura, 2), round(x.desnivel_inicio, 2)
    c = Polygon(x.contorno)
    return round(c.centroid.x, 2), round(c.centroid.y, 2), round(c.area, 1), round(x.espessura, 3), round(x.rebaixo, 2)


def _mesmo_furo(f, g) -> bool:
    p, q = Polygon(f), Polygon(g)
    return p.symmetric_difference(q).area <= 0.02 * max(p.area, q.area)


def _bh(*medidas) -> str:
    return "×".join(f"{round(v * 100, 1):g}" for v in medidas)


def _m2(v: float) -> str:
    return f"{v:.2f} m²".replace(".", ",")


def _cota(v: float) -> str:
    return f"{v:+.2f} m".replace(".", ",")


def _xy(*p) -> str:
    return "(" + "; ".join(f"{v:.2f}".replace(".", ",") for v in p) + ")"


def _tres_pontos(b) -> tuple:
    if b.flecha:
        return curvas.pontos(bm.arco_montado(b))
    p, q = bm.eixo_montado(b)
    return p, tuple((i + j) / 2 for i, j in zip(p, q)), q


def _da_curva(tres, b) -> str:
    raio = f"R = {bm.arco_montado(b).raio:.2f} m".replace(".", ",") if b.flecha else "reta"
    return f"{_linha(tres)}, {raio}"


def _linha(pontos) -> str:
    return f"{_xy(*pontos[0])} a {_xy(*pontos[-1])}"


def planejar(edificio, lido: dict, catalogo: dict | None = None, criterios=None) -> Atualizacao:
    """A alteração do `edificio` pelo que mudou no modelo lido do Tekla (`PonteTekla ler`)."""
    p = _Plano(edificio, lido, catalogo, criterios)
    p.parear()
    p.comparar()
    p.aplicar()
    p.criar()
    p.ausentes()
    atualizar_ligacoes.comparar(p, p.envio)
    alterados = [x for x in p.alterados.values() if x.antes != x.depois]
    if any(x.tipo in ("Pilar", "Sapata") for x in alterados):       # como ao mover: a sapata que não cobre mais o pilar se solta dele
        alterados = cmd._soltar_sapatas_dos_pilares(edificio, alterados)
        for x in alterados:
            if x.tipo == "Sapata" and x.antes.pilares and not x.depois.pilares:
                p.linhas.append(("Muda", f"{x.depois.nome}: não fica mais sob o pilar e se solta dele"))
    armaduras = receber_armaduras.receber(edificio, lido, p.sem_catalogo, catalogo, p.conhecidas)
    p.linhas += armaduras.linhas
    p.conflitos += armaduras.conflitos
    alterados = (*alterados, *armaduras.documentos)
    from estructo.modelo.pre_moldado import nascer_no_local
    nascer_no_local(edificio, (c.objeto for c in p.criados))
    dif = cmd.Diferenca("Atualizar pelo Tekla", edificio.id, criados=tuple(p.criados), alterados=alterados)
    dif = atualizar_componentes.aplicar(p, dif)
    detalhes = len(armaduras.documentos)
    resumo = f"{len(dif.alterados) - detalhes} elemento(s) alterado(s), {len(dif.criados)} criado(s), {p.conflitos} conflito(s)"
    if detalhes:
        resumo += f", {detalhes} detalhe(s) com a armadura do Tekla"
    curto = resumo
    if p.apagados:
        resumo += f", {len(p.apagados)} apagado(s) no Tekla: marque na lista os que saem daqui também"
    elif dif.vazia and not p.conflitos:
        ficou = any(r == "Não veio" for r, _t in armaduras.linhas)
        resumo = "nada do que mudou no Tekla pode vir" if ficou else "nada mudou no Tekla"
    linhas = [("Resultado", resumo, ""), *((*q, "") for q in p.linhas), *(("Apagado no Tekla", texto, i) for i, texto in p.apagados)]
    linhas.sort(key=lambda q: ORDEM.index(q[0]))
    return Atualizacao(dif, [q[:2] for q in linhas], p.conflitos, {k: q[2] for k, q in enumerate(linhas) if q[2]}, p, curto)
