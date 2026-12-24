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
- nó viga–pilar: descer os negativos da viga que passa por baixo, com a perda em d declarada;
- C1 de uma emenda por traspasse com as barras no mesmo eixo (pilar, P.4f): engarrafar a barra de baixo (D-389).
Os deslocamentos são arredondados para cima ao milímetro.

Engarrafamento (P.4f, D-389): duas barras retas paralelas que se sobrepõem com os eixos a menos da soma dos raios
nominais, cada uma com uma ponta dentro do trecho da outra (traspasse). A barra cuja ponta de dentro é a de cima (a do
lance de baixo, nos pilares) se desvia para dentro da seção do hospedeiro (normal interna da face mais próxima; no
canto, a bissetriz) até encostar na outra pelo lado de dentro: eixo a s = (ø1 + ø2)/2 do eixo REAL da outra (emenda
por contato, que passa a ser contato declarado), com inclinação 1:6 (INCLINACAO_ENGARRAFAMENTO, hipótese da D-389).
O desvio termina m = s + r·tg(θ/2) antes do início da outra (r o raio de dobra no eixo, θ = atan(1/6)): r·tg(θ/2) tira
a dobra arredondada e s deixa a rampa abaixo da ponta plana da outra (sem s, a rampa logo abaixo da ponta ficaria a
menos de s do disco dela). A dobra do começo não fica na altura de um estribo (desce o desvio até passar dele).
Sem hospedeiro na emenda, fica a proposta comum (deslocar).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc

NOMES = {"deslocar": "colisao.deslocar_barra", "recuar": "colisao.recuar_barra", "encurtar": "colisao.encurtar_ponta",
         "descer_viga": "colisao.descer_negativos", "engarrafar": "colisao.engarrafar_emenda",
         "nenhuma": "colisao.sem_proposta"}
INCLINACAO_ENGARRAFAMENTO = 6.0        # desvio 1:6 (comprimento : afastamento), hipótese da D-389


@dataclass(frozen=True)
class Proposta:
    codigo: str                        # deslocar | recuar | encurtar | descer_viga | engarrafar | nenhuma
    descricao: str
    mudancas: tuple = ()               # ((barra antes, barra depois), ...)
    contatos: tuple = ()               # pares (frozenset de ids) que a proposta declara em contato (emenda)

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
    if item.classe == "C1":
        e = _engarrafar(por_id[item.ids[0]], por_id[item.ids[1]], hospedeiros,
                        [b for b in barras if b.fechada and b.papel == "estribo"])
        if e is not None:
            return e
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


def _reto_final(b: b3.Barra3D):
    """O último e o primeiro trecho reto da barra aberta: [(ponta, vizinho, índice da ponta)]."""
    pts = [tuple(float(x) for x in q) for q in b.pontos]
    if b.fechada or len(pts) < 2:
        return []
    return [(pts[-1], pts[-2], len(pts) - 1), (pts[0], pts[1], 0)]


def _engarrafar(a: b3.Barra3D, b: b3.Barra3D, hospedeiros, estribos=()):
    """Proposta de engarrafamento para o C1 entre `a` e `b`, se for uma emenda no mesmo eixo; senão None."""
    if "longitudinal" not in (a.papel, b.papel) or a.papel != b.papel:
        return None
    for baixo, cima in ((a, b), (b, a)):
        for ponta, viz, i in _reto_final(baixo):
            comp = math.dist(ponta, viz)
            if comp <= 1e-9:
                continue
            u = tuple((ponta[k] - viz[k]) / comp for k in range(3))          # eixo, da barra para a ponta
            if u[2] < 0.5:                       # a ponta de dentro é a de cima (lance de baixo); vertical o bastante
                continue
            for p_c, v_c, _j in _reto_final(cima):
                lc = math.dist(p_c, v_c)
                if lc <= 1e-9:
                    continue
                uc = tuple((v_c[k] - p_c[k]) / lc for k in range(3))        # da ponta da outra para dentro dela
                if sum(u[k] * uc[k] for k in range(3)) < math.cos(math.radians(1.0)):
                    continue
                t0 = sum((p_c[k] - viz[k]) * u[k] for k in range(3))        # início da outra no eixo desta
                if not (1e-6 < t0 < comp - 1e-6) or t0 + lc <= comp + 1e-6:
                    continue                     # a outra não começa dentro do trecho reto desta ou não passa dele
                perp = [p_c[k] - (viz[k] + t0 * u[k]) for k in range(3)]
                if math.sqrt(sum(x * x for x in perp)) >= (baixo.bitola + cima.bitola) / 2000.0 - 1e-9:
                    continue                     # não é o mesmo eixo: o C1 é outro caso
                return _proposta_engarrafar(baixo, cima, i, viz, u, comp, t0, p_c, hospedeiros,
                                            _planos_de_estribo(estribos, viz, u))
    return None


def _planos_de_estribo(estribos, origem, u) -> list:
    """(t ao longo de `u` a partir de `origem`, raio de folga) dos estribos fechados perpendiculares a `u`."""
    saida = []
    for b in estribos:
        ts = [sum((float(p[k]) - origem[k]) * u[k] for k in range(3)) for p in b.pontos]
        if max(ts) - min(ts) < 1e-6:
            saida.append((sum(ts) / len(ts), b.bitola / 2000.0))
    return saida


def _para_dentro(h, p, u):
    """Direção (global, perpendicular a `u`) para dentro da seção do hospedeiro no ponto `p`: a normal interna da face
    mais próxima; perto de um canto (duas faces a menos de 1 mm da mesma distância), a soma das duas (a bissetriz).
    Assim a barra intermediária sai na perpendicular à face e não anda ao longo dela (onde estão os grampos)."""
    q = h.local(p)
    pol = list(h.contorno)
    area = sum(pol[k][0] * pol[(k + 1) % len(pol)][1] - pol[(k + 1) % len(pol)][0] * pol[k][1]
               for k in range(len(pol)))
    sinal = 1.0 if area > 0 else -1.0
    faces = []
    for k in range(len(pol)):
        a, b = pol[k], pol[(k + 1) % len(pol)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        lado = math.hypot(dx, dy)
        if lado <= 1e-12:
            continue
        nu, nv = -sinal * dy / lado, sinal * dx / lado                 # normal interna
        t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / lado ** 2))
        dist = math.hypot(q[0] - (a[0] + t * dx), q[1] - (a[1] + t * dy))
        faces.append((dist, nu, nv))
    if not faces:
        return None
    d1 = min(f[0] for f in faces)
    nu = sum(f[1] for f in faces if f[0] <= d1 + 1e-3)
    nv = sum(f[2] for f in faces if f[0] <= d1 + 1e-3)
    eu, ev, _ew = h.base
    w = [nu * eu[k] + nv * ev[k] for k in range(3)]
    ax = sum(w[k] * u[k] for k in range(3))
    w = [w[k] - ax * u[k] for k in range(3)]
    n = math.sqrt(sum(x * x for x in w))
    return tuple(x / n for x in w) if n > 1e-9 else None


def _proposta_engarrafar(baixo, cima, i, viz, u, comp, t0, p_c, hospedeiros, estribos):
    p_lap = tuple(viz[k] + t0 * u[k] for k in range(3))
    h = next((h for h in hospedeiros if h.contem(p_lap, folga=1e-6)), None)
    if h is None:
        return None                               # sem o concreto não há lado: fica a proposta comum
    w = _para_dentro(h, p_lap, u)
    if w is None:
        return None
    # a barra de baixo vai encostar na de cima pelo lado de dentro, medido do eixo REAL da de cima (bitolas ou
    # posições diferentes): alvo = eixo de cima + s·w, s = (ø1 + ø2)/2 ao milímetro de cima
    s_enc = mm_acima((baixo.bitola + cima.bitola) / 2000.0)
    perp_c = [p_c[k] - p_lap[k] for k in range(3)]
    delta = [perp_c[k] + s_enc * w[k] for k in range(3)]
    e = math.sqrt(sum(x * x for x in delta))
    if e <= 1e-9 or sum(delta[k] * w[k] for k in range(3)) <= 0.0:
        return None
    theta = math.atan(1.0 / INCLINACAO_ENGARRAFAMENTO)
    rtg = b3.raio_dobra(baixo) * math.tan(theta / 2.0)
    m = mm_acima(s_enc + rtg)
    t1 = t0 - m                                   # fim do desvio
    t_ini = t1 - INCLINACAO_ENGARRAFAMENTO * e    # começo do desvio
    # a dobra do começo não fica na altura de um estribo (o canto assentado na dobra dele encostaria na corda da dobra
    # da barra): desce o desvio inteiro até passar do estribo (D-389)
    folga = rtg + 0.002
    for _ in range(100):
        perto = [t for t, r in estribos if abs(t - t_ini) < folga + r]
        if not perto:
            break
        t_ini = min(t - folga - r for t, r in estribos if abs(t - t_ini) < folga + r)
    t1 = t_ini + INCLINACAO_ENGARRAFAMENTO * e
    if t_ini <= 1e-6:
        return Proposta("nenhuma", f"{baixo.id}: sem trecho reto para o desvio 1:6 antes da emenda com {cima.id}.")
    pts = [tuple(float(x) for x in q) for q in baixo.pontos]
    c0 = tuple(viz[k] + t_ini * u[k] for k in range(3))
    c1 = tuple(viz[k] + t1 * u[k] + delta[k] for k in range(3))
    topo = tuple(viz[k] + comp * u[k] + delta[k] for k in range(3))
    novos = pts[:-1] + [c0, c1, topo] if i == len(pts) - 1 else [topo, c1, c0] + pts[1:]
    depois = replace(baixo, pontos=tuple(novos))
    return Proposta("engarrafar", f"Engarrafar {baixo.id} na emenda com {cima.id}: desvio de {_br(mm_acima(e))} mm para "
                    f"dentro, 1:{INCLINACAO_ENGARRAFAMENTO:g}, terminando {_br(t0 - t1)} mm antes dela (D-389).",
                    ((baixo, depois),), (frozenset((baixo.id, cima.id)),))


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
    contatos_aceitos: list = field(default_factory=list)   # por aceite do histórico, os contatos que ele declarou
    # LP.8b: com `foco` (ids de barras), só os itens que tocam uma delas (a vista espacial dos cabos mostra a passiva
    # da laje, verificada no detalhe dela: entram os choques cabo × passiva, não os da passiva entre si)
    foco: frozenset = frozenset()

    def __post_init__(self):
        self.verificar()

    def verificar(self) -> list:
        prismas = hp.prismas(self.hospedeiros)
        lista = oc.verificar(self.barras, prismas, self.contatos)
        nos = oc.nos_viga_pilar(self.barras, prismas) if prismas else []
        # o nó explica os C1 dos seus cruzamentos dentro do pilar: mostra o nó e esconde só esses C1 (se o nó não foi
        # recusado). O C3 de uma barra com C5 continua na lista (resolver o C5 primeiro é escolha do engenheiro).
        hosp = {h.id: h for h in prismas}
        escondidos = set()
        for n in nos:
            if _chave(n) in self.recusados:
                continue
            pares = {tuple(sorted(p)) for p in n.cruzamentos}
            for o in lista:
                if o.classe == "C1" and tuple(o.ids) in pares and hosp[n.pilar].contem(o.ponto, folga=1e-6):
                    escondidos.add(id(o))
        lista = [o for o in lista if id(o) not in escondidos]
        if self.foco:
            lista = [o for o in lista if self.foco & set(o.ids)]
            nos = [n for n in nos if any(self.foco & set(p) for p in n.cruzamentos)]
        self.itens = [(n, propor(n, self.barras, prismas)) for n in nos] + \
                     [(o, propor(o, self.barras, prismas)) for o in lista]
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
        antigas, contatos_antes = self.barras, self.contatos
        self.barras = novas
        novos = tuple(dict.fromkeys(c for p in feitas for c in p.contatos if c not in set(self.contatos)))
        self.contatos = tuple(self.contatos) + novos
        try:
            self.verificar()
        except ValueError:                    # atômico: nada muda se o lote não verifica
            self.barras, self.contatos = antigas, contatos_antes
            self.verificar()
            raise
        self.historico.append(feitas)
        self.contatos_aceitos.append(novos)
        return feitas

    def recusar(self, indice: int) -> None:
        self.recusados.add(_chave(self.pendentes()[indice][0]))

    def desfazer(self) -> bool:
        if not self.historico:
            return False
        for p in reversed(self.historico.pop()):
            self.barras = desfazer(self.barras, p)
        tirar = set(self.contatos_aceitos.pop())           # só os que o aceite acrescentou
        self.contatos = tuple(c for c in self.contatos if c not in tirar)
        self.verificar()
        return True
