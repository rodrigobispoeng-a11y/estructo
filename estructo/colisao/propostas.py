"""Resolução assistida das colisões (P.4d, PLANEJAMENTO 12.4). Sem Qt.

Cada ocorrência (ou nó viga–pilar) recebe uma proposta específica, que o engenheiro aceita, ajusta ou recusa. A
proposta é uma diferença (barra antes → barra depois), aplicada como comando com desfazer e seguida de nova
verificação. Não há aplicação em lote sem a lista explícita do que aceitar.

Propostas por situação:
- C1 interpenetração e C2 espaçamento: deslocar a barra de bitola menor, para longe da outra, do que falta;
- C3 cobrimento: recuar a barra para dentro, do que falta;
- C5 fora do concreto: encurtar a ponta até o cobrimento do hospedeiro, medido pelo diâmetro envolvente (só ponta
  reta; no meio da barra, nenhuma);
- C4 concretagem: nenhuma automática (trocar bitola ou quantidade mantendo a área é decisão do detalhamento);
- nó viga–pilar: descer os negativos da viga que passa por baixo, com a perda em d declarada.
Os deslocamentos são arredondados para cima ao milímetro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.colisao import barra3d as b3
from estructo.colisao import ocorrencias as oc

NOMES = {"deslocar": "colisao.deslocar_barra", "recuar": "colisao.recuar_barra", "encurtar": "colisao.encurtar_ponta",
         "descer_viga": "colisao.descer_negativos", "nenhuma": "colisao.sem_proposta"}


@dataclass(frozen=True)
class Proposta:
    codigo: str                        # deslocar | recuar | encurtar | descer_viga | nenhuma
    descricao: str
    mudancas: tuple = ()               # ((barra antes, barra depois), ...)

    @property
    def comando(self) -> str:
        return NOMES[self.codigo]


def mm_acima(v: float) -> float:
    """m, arredondado para cima ao milímetro."""
    return math.ceil(v * 1000.0 - 1e-6) / 1000.0


def _br(v: float) -> str:
    return f"{v * 1000:.0f}" if abs(v * 1000 - round(v * 1000)) < 1e-6 else f"{v * 1000:.1f}".replace(".", ",")


def transladar(b: b3.Barra3D, v) -> b3.Barra3D:
    return replace(b, pontos=tuple(tuple(p[k] + v[k] for k in range(3)) for p in b.pontos))


def _dentro(p, hospedeiros) -> bool:
    return any(h.contem(p) for h in hospedeiros)


def _encurtar(b: b3.Barra3D, hospedeiros):
    pts = [tuple(float(x) for x in p) for p in b.pontos]
    if b.fechada or len(pts) < 2:
        return None
    for ponta in (-1, 0):
        if _dentro(pts[ponta], hospedeiros):
            continue
        dentro_ = pts[-2] if ponta == -1 else pts[1]
        fora = pts[ponta]
        if not _dentro(dentro_, hospedeiros):
            return None
        ints = sorted(t for h in hospedeiros for t in h.intervalos_dentro(dentro_, fora))
        t_sai = 0.0
        for t0, t1 in ints:
            if t0 <= t_sai + 1e-7:
                t_sai = max(t_sai, t1)
        comp = math.dist(dentro_, fora)
        u = tuple((fora[k] - dentro_[k]) / comp for k in range(3))
        saida = tuple(dentro_[k] + t_sai * comp * u[k] for k in range(3))
        quase = tuple(saida[k] - 1e-6 * u[k] for k in range(3))
        h = next(h for h in hospedeiros if h.contem(quase))
        recuo = mm_acima(h.cobrimento + b.diametro(True) / 2000.0)    # pelo envolvente: sem o alerta leve do C3
        novo = tuple(saida[k] - recuo * u[k] for k in range(3))
        if math.dist(dentro_, novo) <= 1e-6 or (dentro_[0] - novo[0]) * u[0] + (dentro_[1] - novo[1]) * u[1] \
                + (dentro_[2] - novo[2]) * u[2] > 0:
            return None
        pts[ponta] = novo
        return replace(b, pontos=tuple(pts)), math.dist(fora, novo)
    return None


def propor(item, barras, hospedeiros=()) -> Proposta:
    """Proposta para uma Ocorrencia ou um NoVigaPilar. A barra proposta tem de formar curva (retos que cabem as
    dobras); se não formar, a proposta vira "nenhuma" com o motivo."""
    p = _propor(item, barras, hospedeiros)
    for _, depois in p.mudancas:
        try:
            b3.curva(depois)
        except ValueError as erro:
            return Proposta("nenhuma", f"{p.descricao} Não aplicável: {erro}; resolver no desenho da barra.")
    return p


def _propor(item, barras, hospedeiros=()) -> Proposta:
    por_id = {b.id: b for b in barras}
    if isinstance(item, oc.NoVigaPilar):
        desce = mm_acima(item.descida[item.por_baixo])
        ids = sorted({i for par in item.cruzamentos for i in par if por_id[i].elemento == item.por_baixo})
        mud = tuple((por_id[i], transladar(por_id[i], (0.0, 0.0, -desce))) for i in ids)
        return Proposta("descer_viga", f"Nó {item.pilar}: {item.por_cima} por cima; descer {len(ids)} negativo(s) de "
                        f"{item.por_baixo} {_br(desce)} mm (d dos negativos de {item.por_baixo} −{_br(desce)} mm, "
                        f"necessita verificação).", mud)
    if item.classe in ("C1", "C2", "C3") and item.mover and item.direcao:
        falta = mm_acima(item.limite - item.distancia)
        b = por_id[item.mover]
        v = tuple(falta * x for x in item.direcao)
        cod = "recuar" if item.classe == "C3" else "deslocar"
        verbo = "Recuar" if cod == "recuar" else "Deslocar"
        return Proposta(cod, f"{verbo} {b.id} {_br(falta)} mm ({item.classe}).", ((b, transladar(b, v)),))
    if item.classe == "C5" and item.mover:
        r = _encurtar(por_id[item.mover], hospedeiros)
        if r:
            novo, corte = r
            return Proposta("encurtar", f"Encurtar a ponta de {item.mover} {_br(corte)} mm, até o cobrimento.",
                            ((por_id[item.mover], novo),))
        return Proposta("nenhuma", f"{item.mover}: o trecho fora do concreto não é uma ponta reta; resolver no "
                        "desenho da barra.")
    if item.classe == "C4":
        return Proposta("nenhuma", "Abrir um vão para o vibrador: trocar bitola ou quantidade mantendo a área, ou "
                        "passar barras para a 2ª camada (decisão do detalhamento).")
    return Proposta("nenhuma", "Sem proposta automática para esta ocorrência.")


def aplicar(barras, p: Proposta) -> list:
    novas = {antes.id: depois for antes, depois in p.mudancas}
    return [novas.get(b.id, b) for b in barras]


def desfazer(barras, p: Proposta) -> list:
    velhas = {antes.id: antes for antes, _ in p.mudancas}
    return [velhas.get(b.id, b) for b in barras]


def _chave(item) -> tuple:
    if isinstance(item, oc.NoVigaPilar):
        return ("NO", item.pilar) + tuple(sorted(item.elementos))
    return (item.classe,) + tuple(item.ids)


@dataclass
class SessaoColisao:
    """Menu de avisos de colisão (12.4/12.5): barras, hospedeiros, itens verificados com a proposta de cada um,
    aceitar (um ou uma lista explícita), recusar e desfazer. Cada aceite é um comando com nome estável."""
    barras: list
    hospedeiros: list = field(default_factory=list)
    contatos: tuple = ()
    recusados: set = field(default_factory=set)
    historico: list = field(default_factory=list)
    itens: list = field(default_factory=list)

    def __post_init__(self):
        self.verificar()

    def verificar(self) -> list:
        lista = oc.verificar(self.barras, self.hospedeiros, self.contatos)
        nos = oc.nos_viga_pilar(self.barras, self.hospedeiros) if self.hospedeiros else []
        # o nó explica os C1 dos seus cruzamentos dentro do pilar: mostra o nó e esconde só esses C1 (se o nó não foi
        # recusado). C3 de barra que já tem C5 sai: a proposta do C5 (encurtar) vem primeiro; a nova verificação
        # mostra o que sobrar.
        hosp = {h.id: h for h in self.hospedeiros}
        escondidos = set()
        for n in nos:
            if _chave(n) in self.recusados:
                continue
            pares = {tuple(sorted(p)) for p in n.cruzamentos}
            for o in lista:
                if o.classe == "C1" and tuple(o.ids) in pares and hosp[n.pilar].contem(o.ponto, folga=1e-6):
                    escondidos.add(id(o))
        com_c5 = {o.mover for o in lista if o.classe == "C5"}
        lista = [o for o in lista if id(o) not in escondidos and not (o.classe == "C3" and o.mover in com_c5)]
        self.itens = [(n, propor(n, self.barras, self.hospedeiros)) for n in nos] + \
                     [(o, propor(o, self.barras, self.hospedeiros)) for o in lista]
        return self.itens

    def pendentes(self, classe: str | None = None, elemento: str | None = None) -> list:
        saida = []
        for item, prop in self.itens:
            if _chave(item) in self.recusados:
                continue
            if classe and (("NO" if isinstance(item, oc.NoVigaPilar) else item.classe) != classe):
                continue
            if elemento:
                els = set(item.elementos) if isinstance(item, oc.NoVigaPilar) else \
                    {b.elemento for b in self.barras if b.id in item.ids}
                if elemento not in els:
                    continue
            saida.append((item, prop))
        return saida

    def aceitar(self, indices) -> list:
        """Aplica as propostas dos itens pendentes de índices dados (lista explícita), verifica de novo."""
        pend = self.pendentes()
        escolhidas = [pend[i][1] for i in indices]
        feitas, novas = [], list(self.barras)
        for p in escolhidas:
            if not p.mudancas:
                continue
            atuais = {b.id: b for b in novas}
            if any(atuais[a.id] != a for a, _ in p.mudancas):
                continue                      # outra proposta do mesmo lote já mexeu nessa barra
            novas = aplicar(novas, p)
            feitas.append(p)
        if not feitas:
            return []
        antigas = self.barras
        self.barras = novas
        try:
            self.verificar()
        except ValueError:                    # atômico: nada muda se o lote não verifica
            self.barras = antigas
            self.verificar()
            raise
        self.historico.append(feitas)
        return feitas

    def recusar(self, indice: int) -> None:
        self.recusados.add(_chave(self.pendentes()[indice][0]))

    def desfazer(self) -> bool:
        if not self.historico:
            return False
        for p in reversed(self.historico.pop()):
            self.barras = desfazer(self.barras, p)
        self.verificar()
        return True
