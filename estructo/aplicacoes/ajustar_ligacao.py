"""MET.29c: ajustar sozinho o detalhe da ligação que não atende (pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

A análise por elementos finitos diz o que reprova; só isso cresce, uma medida comercial por vez, e a análise se repete até tudo passar (D-3264):
a perna da solda até um cordão só resistir mais que a chapa, a espessura da chapa, e o parafuso pelo diâmetro e depois pela classe. Os furos ficam onde
estão. O que nenhuma dessas medidas resolve, como a mesa do pilar ou a alma da viga, volta como motivo, e o detalhe de partida não muda.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.mef.nao_linear import SEM_EQUILIBRIO

RODADAS = 12                                                # análises; cada uma sobe tudo o que reprovou nela
RAIZ2 = math.sqrt(2)
PERNAS = (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 25.0)
POLEGADAS, METRICOS = (12.7, 15.9, 19.05, 22.2, 25.4), (12.0, 16.0, 20.0, 24.0)
CLASSES = {"ASTM A307": "ASTM A325", "ASTM A325": "ASTM A490", "4.6": "8.8", "4.8": "8.8", "5.6": "8.8", "5.8": "8.8", "6.8": "8.8", "8.8": "10.9"}
QUASE = 0.97                                                # uso a partir do qual o elemento segura a carga quando a análise para antes dela
GANCHO_FUNDO = 40                                           # diâmetros: mais fundo que isso, o gancho não é a solução
CHAVE_FINA = "Espessura mínima"                             # em mm, mas sai do esforço
SO_DO_BLOCO = "Ruptura da borda do concreto"                # nada na placa resolve
JUNTO = "acompanha o chumbador maior"
ORDEM = ("solda_mesa", "solda_alma", "t_chapa", "t_tala", "enrijecedores", "furos", "sobra_inf", "embutimento", "placa_x", "placa_y")       # e o resto depois
ESPESSURAS = ("t_chapa", "t_tala", "enrijecedores", "chave_t")
SOLDAS = ("solda_mesa", "solda_alma")
COM_ENRIJECEDOR = (lt.TOPO, lt.SOLDADA)

NOMES = {"t_tala": "Talas das mesas", "enrijecedores": "Enrijecedores do pilar", "solda_mesa": "Perna da solda das mesas",
         "solda_alma": "Perna da solda da alma", "placa_x": "Placa na direção da alma", "placa_y": "Placa na direção das mesas", "bloco_x": "Bloco na direção da alma",
         "bloco_y": "Bloco na direção das mesas", "bloco_h": "Altura do bloco", "embutimento": "Embutimento", "argamassa": "Argamassa", "cortante": "Cortante na base",
         "chave_t": "Espessura da placa de cisalhamento", "chave_altura": "Altura da placa de cisalhamento", "sobra_inf": "Sobra de baixo da chapa",
         "largura_chapa": "Largura da chapa", "ponta": "Do furo à ponta", "folga": "Folga"}
CHAPA = {lt.BASE: "Placa de base", lt.CANTONEIRAS: "Cantoneiras", lt.TRELICA: "Chapa de nó", lt.EMENDA_TALAS: "Talas da alma", lt.CHAPA_SIMPLES: "Chapa simples"}


@dataclass
class Mudanca:
    o_que: str
    antes: str
    depois: str
    motivo: str = ""


@dataclass
class Ajuste:
    parametros: lt.Parametros                               # o detalhe ajustado, ou o de partida quando não achou
    resultado: lm.Resultado | None                          # a análise completa do ajustado; a última, quando não achou
    ok: bool
    mudancas: list[Mudanca] = field(default_factory=list)
    motivo: str = ""                                        # por que parou sem atender
    analises: int = 0
    partida: lm.Resultado | None = None                     # a análise do detalhe de partida, quando ele chegou a ser analisado como estava


def ajustar(p: lt.Parametros, limite: float, vao: float, avanco=None, resultado: lm.Resultado | None = None) -> Ajuste:
    """`limite` em % e `vao` em m, os da calculadora. `resultado`: a análise já feita de `p`, para não repetir. `avanco(rodada, caso, parte)`."""
    a, n, r = _Ajustador(copy.deepcopy(p)), 0, resultado

    def analisar(casos: dict, rigidez: bool) -> lm.Resultado:
        nonlocal n
        n += 1
        g = _ligacao(replace(a.p, casos=casos, casos_outro=a.p.casos_outro and {c: a.p.casos_outro.get(c, (0.0,) * 6) for c in casos}), limite, vao)
        return lm.calcular(g, (lambda c, f, n=n: avanco(n, c, f)) if avanco else None, rigidez)
    motivos = a.acertar()
    if r is None or a.motivos:                              # as medidas construtivas já mudaram a entrada
        r = analisar(a.p.casos, False)
    partida = r if not a.motivos else resultado
    # análise completa: todos os casos, e com a rigidez quando ela pede uma análise à parte
    completo, ruins = r is resultado or not _pede_rigidez(a.p), {}
    while True:
        if r.ok and not motivos:
            if completo:
                return Ajuste(a.p, r, True, _mudancas(p, a.p, a.motivos), analises=n, partida=partida)
            r, completo = analisar(a.p.casos, True), True
            continue
        ruins.update({c: a.p.casos[c] for c in _casos_que_reprovam(r)})
        try:
            motivos = motivos or a.crescer(r)
        except lm.LigacaoInvalida as erro:                  # o que cresceu não se monta com o resto do detalhe
            motivos = str(erro)
        if motivos or n >= RODADAS:
            texto = motivos or f"em {RODADAS} análises o detalhe ainda não passou"
            return Ajuste(p, r, False, _mudancas(p, a.p, a.motivos), texto, n, partida)
        casos = {c: v for c, v in a.p.casos.items() if c in ruins} or a.p.casos
        try:
            r = analisar(casos, False)
        except lm.LigacaoInvalida as erro:
            return Ajuste(p, r, False, _mudancas(p, a.p, a.motivos), str(erro), n, partida)
        completo = len(casos) == len(a.p.casos) and not _pede_rigidez(a.p)


def _pede_rigidez(p: lt.Parametros) -> bool:
    """Se algum caso tem momento e cortante juntos: a rigidez dele sai de outra análise."""
    return any(any(v[4:6]) and any(v[1:3]) for v in (*p.casos.values(), *p.casos_outro.values()))


def _ligacao(p: lt.Parametros, limite: float, vao: float) -> lm.Ligacao:
    g = lt.montar(p)
    g.limite, g.vao = limite / 100, vao
    return g


def _casos_que_reprovam(r: lm.Resultado) -> list[str]:
    ruins = {v.caso for v in r.verificacoes if v.caso and not v.conferencia.ok} | {c.caso for c in r.casos if c.fator < 1}
    return [c.caso for c in r.casos if c.caso in ruins]


# --- o que cresce -------------------------------------------------------------------------------------------------------
class _Ajustador:
    def __init__(self, p: lt.Parametros) -> None:
        self.p = p
        self.motivos: dict[str, str] = {}                   # campo → o que reprovou
        self.feitos: set[str] = set()                       # campos já mexidos nesta rodada
        self.recusa = ""                                    # por que o chumbador seguinte não serviu

    # --- quem manda em cada peça e em cada cordão ---------------------------------------------------------------------
    def _donos(self) -> tuple[dict[str, str], dict[str, str]]:
        """(peça → campo da espessura, solda → campo da perna), por diferença entre a ligação de agora e a que tem o campo um pouco maior."""
        g, pecas, soldas = lt.montar(self.p), {}, {}
        for campo in ESPESSURAS:
            if getattr(self.p, campo) > 0:
                try:
                    h = lt.montar(replace(self.p, **{campo: getattr(self.p, campo) + 0.1}))
                except lm.LigacaoInvalida:
                    continue
                pecas.update({a.nome: campo for a, b in zip(g.pecas, h.pecas) if b.t - a.t > 1e-6})
        for campo in SOLDAS:
            h = lt.montar(replace(self.p, **{campo: getattr(self.p, campo) + 0.1}))
            soldas.update({a.nome: campo for a, b in zip(g.soldas, h.soldas) if b.garganta - a.garganta > 1e-6})
        return pecas, soldas

    # --- uma medida acima -------------------------------------------------------------------------------------------------
    def _por(self, campo: str, valor, motivo: str) -> bool:
        setattr(self.p, campo, valor)
        self.motivos.setdefault(campo, motivo)
        self.feitos.add(campo)
        return True

    def _chapa(self, campo: str, motivo: str, vezes: float = 1.0) -> bool:
        """A espessura comercial seguinte, ou a que dá `vezes` a de agora."""
        if campo in self.feitos:
            return True
        t = getattr(self.p, campo)
        acima = [c for c in lt.CHAPAS_COMERCIAIS if c > t + 0.05]
        return bool(acima) and self._por(campo, next((c for c in acima if c >= vezes * t - 0.05), acima[-1]), motivo)

    def _perna(self, campo: str, precisa: float, s: lm.Solda, de: lm.Peca, motivo: str) -> bool:
        """A perna que resiste, até a do cordão transversal que sozinho leva o escoamento da chapa: daí em diante quem cede é ela."""
        cordao = lig.filete(0.0, 1.0, 1.0, 90.0, s.fw).rd   # kN por mm de comprimento e de garganta
        teto = RAIZ2 * 1000 * de.t * de.aco.fy / lm.GAMA_A1 / 1000 / cordao
        atual = getattr(self.p, campo) * RAIZ2
        maxima = next((x for x in PERNAS if x >= teto - 0.05), PERNAS[-1])
        nova = min(next((x for x in PERNAS if x >= precisa - 0.01), PERNAS[-1]), maxima)
        if nova <= atual + 0.05:
            return campo in self.feitos
        return self._por(campo, nova / RAIZ2, motivo)

    def _parafuso(self, motivo: str, so_diametro: bool = False) -> bool:
        if "furos" in self.feitos:
            return True
        p, f = self.p, self.p.furos
        serie = METRICOS if any(abs(f.d - d) < 0.01 for d in (*METRICOS, 22.0)) else POLEGADAS
        for d in (x for x in serie if x > f.d + 0.05):
            if d <= lig.classe(f.classe).d_max and self._cabe(q := self._com_furos(d, f.classe)):
                self.p = q
                return self._por("furos", q.furos, motivo)
        nova = None if so_diametro else CLASSES.get(f.classe)
        if nova is None or f.atrito > 0 and not nova.startswith("ASTM"):
            return False
        self.p = self._com_furos(f.d, nova)
        return self._por("furos", self.p.furos, motivo) if self.p.furos.classe != p.furos.classe else False

    def _com_furos(self, d: float, classe: str) -> lt.Parametros:
        q = replace(self.p, furos=replace(self.p.furos, d=d, classe=classe), furos_mesa=replace(self.p.furos_mesa, d=d, classe=classe))
        ponta = 5.0 * math.ceil(1.75 * d / 5 - 1e-9)
        if q.tipo == lt.EMENDA_TALAS:                       # a tala acaba a 1,75·d do último furo, e o primeiro fica a isso da ponta da viga
            for nome in ("furos", "furos_mesa"):
                f = getattr(q, nome)
                if f.posicoes and (falta := ponta - min(x for x, _ in f.posicoes)) > 0:
                    q = replace(q, **{nome: replace(f, posicoes=[(x + falta, y) for x, y in f.posicoes])})
        if q.tipo == lt.TRELICA:
            q = replace(q, ponta=max(q.ponta, ponta), entre_furos=max(q.entre_furos, 5.0 * math.ceil(3 * d / 5 - 1e-9)))
        return q

    def _cabe(self, q: lt.Parametros) -> bool:
        """Se a geometria se monta, sem peça que bata em outra e com as distâncias entre furos e às bordas."""
        try:
            g = lt.montar(q)
            lm.malhar(g)
        except lm.LigacaoInvalida:
            return False
        return all(v.conferencia.ok for v in lm._disposicao(g) if v.grupo in ("Parafusos", "Chumbadores"))  # noqa: SLF001

    def _fila_de_baixo(self, falhas: list[lm.Verificacao], g: lm.Ligacao, motivo: str) -> bool:
        """A chapa de topo só tem fila para fora da mesa de cima, e o momento traciona a de baixo: a fila se repete embaixo."""
        p = self.p
        if p.tipo not in (lt.TOPO, lt.EMENDA_TOPO) or "furos" in self.feitos:
            return False
        z = {b.nome: float(b.centro[2]) for b in g.parafusos}
        h, fora = 500 * p.viga.secao.h, [q for q in p.furos.posicoes if q[1] > 500 * p.viga.secao.h]
        if not fora or any(q[1] < -h for q in p.furos.posicoes) or not all(z.get(v.elemento, 1.0) < 0 for v in falhas):
            return False
        q = replace(p, furos=replace(p.furos, posicoes=sorted([*p.furos.posicoes, *((y, -zz) for y, zz in fora)], key=lambda q: (q[1], q[0]))),
                    sobra_inf=max(p.sobra_inf, p.sobra_sup))
        if not self._cabe(q):
            return False
        self.p = q
        return self._por("sobra_inf", q.sobra_inf, motivo) and self._por("furos", q.furos, motivo)

    # --- a base ----------------------------------------------------------------------------------------------------------
    def _chumbador(self, motivo: str) -> bool:
        if "furos" in self.feitos:
            return True
        p, a = self.p, self.p.ancoragem
        serie = anc.DIAMETROS[a.tipo] if a else tuple(bp.TABELA_18)
        for d in (x for x in serie if x > p.furos.d + 0.05):
            hef, novo = p.embutimento, None
            if a:
                if d > a.aco.d_max:
                    return False
                nrk_p = a.nrk_p
                if a.tipo == anc.PARABOLT:
                    de, para = anc.PARABOLTS[a.d], anc.PARABOLTS[d]
                    if a.nrk_p not in de.nrk_p:             # valor de outro produto: não há como adivinhar o do diâmetro seguinte
                        return False
                    nrk_p, hef = para.nrk_p[de.nrk_p.index(a.nrk_p)], max(hef, para.hef)
                elif a.tipo == anc.GANCHO:
                    hef = max(hef, 10.0 * math.ceil(25 * d / 10))
                else:
                    hef = max(hef, 10.0 * math.ceil(4 * d / 10))
                novo = replace(a, d=d, hef=hef, nrk_p=nrk_p)
                a1 = max(lig.borda_minima(d), 5.0 * math.ceil(1.75 * d / 5))
                entre = {anc.GANCHO: 4 * d, anc.QUIMICO: 6 * d}.get(a.tipo) or anc.PARABOLTS[d].smin
                fora = a1
            else:
                q = bp.TABELA_18[d]
                hef, a1, entre, fora = max(hef, q.h1), q.a1, q.a2, q.a1
            meia, xs = 500 * p.pilar.secao.h, sorted({abs(x) for x, _ in p.furos.posicoes})
            ys = sorted({y for _, y in p.furos.posicoes})
            mais_x = max([0.0, *(meia + fora - x for x in xs if x > meia)])
            escala = max([1.0, *(entre / (b - c) for c, b in zip(ys, ys[1:]))]) if xs and xs[-1] > meia else 1.0
            c5 = lambda v: 5.0 * math.ceil(v / 5 - 1e-6)  # noqa: E731
            pos = [(math.copysign(c5(abs(x) + mais_x), x) if abs(x) > meia else x, math.copysign(c5(abs(y) * escala), y) if y else 0.0)
                   for x, y in p.furos.posicoes]
            novos = replace(p, furos=replace(p.furos, d=d, posicoes=pos), ancoragem=novo, embutimento=hef, bloco_h=_bloco(p.bloco_h, hef),
                            placa_x=max(p.placa_x, 2 * c5(max(abs(x) for x, _ in pos) + a1)), placa_y=max(p.placa_y, 2 * c5(max(abs(y) for _, y in pos) + a1)))
            guardado, motivos, feitos = self.p, dict(self.motivos), set(self.feitos)
            self.p = novos
            try:
                recusa = self._construtivas(JUNTO)
                coube = not recusa and self._cabe(self.p)
            except lm.LigacaoInvalida as erro:
                recusa, coube = str(erro), False
            if coube:
                for campo in ("furos", "embutimento", "placa_x", "placa_y", "bloco_h"):
                    if getattr(guardado, campo) != getattr(self.p, campo):
                        self._por(campo, getattr(self.p, campo), motivo if campo == "furos" else JUNTO)
                return True
            self.p, self.motivos, self.feitos, self.recusa = guardado, motivos, feitos, self.recusa or recusa
        return False

    def _mais_fundo(self, motivo: str) -> bool:
        p, a = self.p, self.p.ancoragem
        if "embutimento" in self.feitos:
            return True
        hef = 10.0 * math.ceil(1.2 * p.embutimento / 10)
        if a is None or a.tipo == anc.PARABOLT or a.tipo == anc.QUIMICO and hef > 20 * a.d or a.tipo == anc.GANCHO and hef > GANCHO_FUNDO * a.d:
            return False
        p.ancoragem = replace(a, hef=hef)
        if (alto := _bloco(p.bloco_h, hef)) > p.bloco_h:
            self._por("bloco_h", alto, "acompanha o embutimento")
        return self._por("embutimento", hef, motivo) and not self._construtivas("acompanha o embutimento")

    def _concreto(self, c: lig.Conferencia, motivo: str) -> bool:
        p = self.p
        if c.titulo == "Pressão no concreto":
            v = {x.simbolo: x.valor for x in c.passos}
            if v["σ ponderada"] > v["σ no retângulo"]:      # a placa dobra e concentra a carga: mais grossa
                return self._chapa("t_chapa", motivo)
            if "placa_x" in self.feitos:
                return True
            self._por("placa_x", p.placa_x + 50, motivo)
            self._por("placa_y", p.placa_y + 50, motivo)
            for placa, bloco in (("placa_x", "bloco_x"), ("placa_y", "bloco_y")):       # sem isso a placa sairia do bloco
                if getattr(p, bloco) < getattr(p, placa):
                    self._por(bloco, 50.0 * math.ceil(getattr(p, placa) / 50), "acompanha a placa maior")
            return not self._construtivas("acompanha a placa maior")
        if c.titulo == "Cortante por atrito":
            return self._por("cortante", bp.ARRUELAS, motivo)
        if c.titulo in ("Cone de concreto", "Aderência da resina com o cone", "Arrancamento", "Fendilhamento", "Ruptura do concreto por alavanca", "Tração com cortante no concreto"):
            return self._mais_fundo(motivo)
        return False

    # --- as medidas construtivas -------------------------------------------------------------------------------------------
    def acertar(self) -> str:
        """Antes de analisar: as medidas mínimas que a entrada não cumpre."""
        falta = self._construtivas("medida mínima da norma")
        self.feitos.clear()
        return falta

    def _construtivas(self, motivo: str) -> str:
        """Leva ao mínimo a perna, o embutimento e o bloco; devolve o que não sabe levar."""
        for _ in range(20):                                  # cada passo acerta uma medida
            _, soldas = self._donos()
            falhas = [v for v in lm._disposicao(lt.montar(self.p)) if not v.conferencia.ok]  # noqa: SLF001
            if not falhas:
                return ""
            v, p = falhas[0], self.p
            c = v.conferencia
            if v.elemento in soldas:
                self._por(soldas[v.elemento], next(x for x in PERNAS if x >= c.rd - 0.01) / RAIZ2, "perna mínima do filete")
            elif c.titulo in ("Comprimento do bloco", "Largura do bloco"):
                lado = "bloco_x" if (p.bloco_x >= p.bloco_y) == (c.titulo == "Comprimento do bloco") else "bloco_y"
                self._por(lado, 50.0 * math.ceil(c.rd / 50 - 1e-6), motivo)
            elif c.titulo in ("Distância à face do bloco", "Cobrimento lateral"):
                margens = [m / 2 - max(abs(q[k]) for q in p.furos.posicoes) for k, m in enumerate((p.bloco_x, p.bloco_y))]
                lado = ("bloco_x", "bloco_y")[int(np.argmin(margens))]
                self._por(lado, 50.0 * math.ceil((getattr(p, lado) + 2 * (c.rd - c.sd)) / 50 - 1e-6), motivo)
            elif c.titulo == "Altura do bloco":
                self._por("bloco_h", 50.0 * math.ceil(c.rd / 50 - 1e-6), motivo)
            elif c.titulo == "Espessura da argamassa":
                self._por("argamassa", c.rd, motivo)
            elif c.titulo in ("Embutimento no concreto", "Embutimento mínimo"):
                self._por("embutimento", 10.0 * math.ceil(c.rd / 10 - 1e-6), motivo)
                p.bloco_h = _bloco(p.bloco_h, p.embutimento)
                self.motivos.setdefault("bloco_h", motivo)
                if p.ancoragem:
                    p.ancoragem = replace(p.ancoragem, hef=p.embutimento)
            elif c.titulo == "fck mínimo do bloco":
                return f"o chumbador de {bitola(p.furos.d)} pede bloco com fck de {c.rd:g} MPa, e o dele é de {c.sd:g} MPa"
            else:
                return f"{v.elemento}: {_minuscula(c.titulo)} fora do limite. Mude a posição ou o tamanho no detalhe"
        return "as medidas mínimas da norma não fecham com este detalhe"

    # --- uma rodada --------------------------------------------------------------------------------------------------------
    def crescer(self, r: lm.Resultado) -> str:
        """Sobe o que reprovou em `r`; devolve o motivo quando não há mais o que subir."""
        self.feitos.clear()
        self.recusa = ""
        pecas, soldas = self._donos()
        g, menor = r.ligacao, min(c.fator for c in r.casos)
        falhas = [v for v in r.verificacoes if not v.conferencia.ok and (v.conferencia.unidade != "mm" or v.conferencia.titulo == CHAVE_FINA) and v.elemento != "Ligação"]
        if menor < 1:                                       # a carga não chegou ao fim: conta também o que já estava no limite
            falhas += [v for v in r.verificacoes if v.conferencia.ok and not v.conferencia.disposicao and v.conferencia.aproveitamento >= QUASE]
        falhas.sort(key=lambda v: -v.conferencia.aproveitamento)
        presos, dos_parafusos = [], [v for v in falhas if v.grupo == "Parafusos" and not v.conferencia.titulo.startswith("Pressão de contato")]
        for v in falhas:
            motivo, c = _texto(v), v.conferencia
            if v.grupo == "Soldas":
                s, campo = next(x for x in g.soldas if x.nome == v.elemento), soldas[v.elemento]
                feito = self._perna(campo, s.garganta * RAIZ2 * c.aproveitamento / min(menor, 1.0), s, g.peca(s.de), motivo) or \
                    self._enrijecer(v, motivo, s.na)
            elif v.grupo == "Parafusos":
                feito = self._furo(v, g, pecas, motivo) if c.titulo.startswith("Pressão de contato") else \
                    self._fila_de_baixo(dos_parafusos, g, motivo) or self._parafuso(motivo)
            elif v.grupo == "Chumbadores":
                feito = self._mais_fundo(motivo) if c.titulo == "Arrancamento" and self.p.ancoragem and self.p.ancoragem.tipo != anc.PARABOLT else \
                    self._chumbador(motivo)
            elif v.grupo == "Concreto":
                feito = self._concreto(c, motivo)
            elif v.grupo == "Placa de cisalhamento":
                feito = self._por("chave_altura", self.p.chave_altura + 20, motivo) if c.titulo == "Cortante no concreto" else \
                    self._chapa("chave_t", motivo, c.aproveitamento)
            elif v.elemento in pecas:
                vezes = math.sqrt(c.aproveitamento) if c.titulo == lm.FLAMBAGEM else 1.0
                feito = self._chapa(pecas[v.elemento], motivo, vezes)
            else:
                feito = self._enrijecer(v, motivo)
            if not feito:
                presos.append(v)
        if self.p.tipo == lt.BASE and self.p.cortante == bp.CHAVE and self.p.chave_t > self.p.t_chapa:
            self._por("t_chapa", self.p.chave_t, "não pode ser mais fina que a placa de cisalhamento")
        do_bloco = [v for v in presos if v.conferencia.titulo == SO_DO_BLOCO and not v.conferencia.ok]
        if not self.feitos or do_bloco:
            return self._sem_saida(do_bloco, r) if do_bloco else self._sem_saida(presos, r)
        return self._construtivas("medida mínima com o que cresceu")

    def _furo(self, v: lm.Verificacao, g: lm.Ligacao, pecas: dict[str, str], motivo: str) -> bool:
        """O contato no furo: cresce a chapa, quando é dela; no perfil, só o diâmetro ajuda."""
        t = next(x.valor for x in v.conferencia.passos if x.simbolo == "t")
        b = next(b for b in g.parafusos if b.nome == v.elemento)
        dela = next((pecas[n] for n in b.pecas if n in pecas and abs(1000 * g.peca(n).t - t) < 0.05), "")
        return self._chapa(dela, motivo, v.conferencia.aproveitamento) if dela else self._parafuso(motivo, True)

    def _enrijecer(self, v: lm.Verificacao, motivo: str, onde: str = "") -> bool:
        """O pilar que cede ganha enrijecedores na altura das mesas da viga, se ainda não tem."""
        p = self.p
        if "enrijecedores" in self.feitos:
            return True
        if p.tipo not in COM_ENRIJECEDOR or p.enrijecedores > 0 or not (onde or v.elemento).startswith(f"{p.pilar.nome} "):
            return False
        return self._por("enrijecedores", lt._chapa(800 * p.viga.secao.tf), motivo)  # noqa: SLF001

    def _sem_saida(self, presos: list[lm.Verificacao], r: lm.Resultado) -> str:
        c = min(r.casos, key=lambda c: c.fator)
        presos = [v for v in presos if not v.conferencia.ok]
        if c.fator >= 1 and not presos:
            presos = [v for v in r.verificacoes if not v.conferencia.ok]
        if c.fator < 1 or not presos:                       # a análise parou: quem explica é a peça que mais deforma
            peca = r.ligacao.pecas[r.peca_do_elemento[int(np.argmax(c.deformacao))]]
            parou = "a ligação perde o equilíbrio, com a maior deformação" if c.parada == SEM_EQUILIBRIO else "a deformação chega ao limite"
            if peca.grupo == lm.PERFIL or not presos:
                return (f"com {100 * c.fator:.0f} % da carga do caso «{c.caso}» {parou} em «{peca.nome}», e chapa, solda e parafuso não "
                        "resolvem: troque o perfil, reforce-o ou mude o tipo de ligação")
        # a peça do perfil explica mais que o parafuso ou a solda que chegou ao fim da série
        v = next((v for v in presos if v.grupo == "Perfis"), presos[0])
        fim = {"Perfis": "é do perfil: troque-o, reforce-o ou mude o tipo de ligação", "Soldas": "o cordão já resiste mais que a chapa: mude o tipo de ligação ou use penetração total",
               "Parafusos": "o diâmetro e a classe já são os maiores que cabem: acrescente parafusos", "Chumbadores": "não há diâmetro maior que sirva: acrescente chumbadores",
               "Chapas": "a chapa já é a mais grossa da série: mude as medidas dela", "Concreto": "depende do bloco: aumente-o ou suba o fck",
               "Placa de cisalhamento": "aumente a largura dela"}[v.grupo]
        if v.grupo == "Chumbadores" and self.recusa:
            fim = f"o diâmetro seguinte não serve: {self.recusa}"
        return f"{_texto(v)}, e {fim}"


# --- o que mudou --------------------------------------------------------------------------------------------------------
def _minuscula(t: str) -> str:
    return t[:1].lower() + t[1:]


def _bloco(altura: float, hef: float) -> float:
    """A altura do bloco que deixa 100 mm abaixo do chumbador."""
    return max(altura, 50.0 * math.ceil((hef + 100) / 50))


def _texto(v: lm.Verificacao) -> str:
    c = v.conferencia
    if c.titulo == lm.FLAMBAGEM:
        return f"{v.elemento}: flambagem com fator {c.sd:.1f}".replace(".", ",")
    if not math.isfinite(c.aproveitamento):
        return f"{v.elemento}: {_minuscula(c.titulo)}, sem resistência"
    return f"{v.elemento}: {_minuscula(c.titulo)} {100 * c.aproveitamento:.0f} %"


def _mm(v: float) -> str:
    return f"{round(v, 2):g} mm".replace(".", ",")


def bitola(d: float) -> str:
    return next((n for x, n in ((12.7, '1/2"'), (15.9, '5/8"'), (19.05, '3/4"'), (22.2, '7/8"'), (25.4, '1"'), (31.8, '1 1/4"'), (38.1, '1 1/2"'), (44.5, '1 3/4"'),
                                (50.8, '2"')) if abs(d - x) < 0.01), f"M{d:g}")


def _mudancas(antes: lt.Parametros, depois: lt.Parametros, motivos: dict[str, str]) -> list[Mudanca]:
    lista = []
    for campo, motivo in sorted(motivos.items(), key=lambda x: ORDEM.index(x[0]) if x[0] in ORDEM else len(ORDEM)):
        a, b = getattr(antes, campo), getattr(depois, campo)
        if campo == "furos":
            o_que = "Chumbadores" if antes.tipo == lt.BASE else "Parafusos"
            if (a.d, a.classe) != (b.d, b.classe):
                lista.append(Mudanca(o_que, f"{bitola(a.d)} {a.classe}", f"{bitola(b.d)} {b.classe}", motivo))
            if len(b.posicoes) != len(a.posicoes):
                lista.append(Mudanca("Quantidade de parafusos", str(len(a.posicoes)), f"{len(b.posicoes)}, com fila abaixo da mesa de baixo", motivo))
            elif a.posicoes != b.posicoes:
                lista.append(Mudanca(f"{o_que}, do eixo", _afastamento(a.posicoes), _afastamento(b.posicoes), "distâncias mínimas do diâmetro maior"))
        elif campo == "cortante":
            lista.append(Mudanca(NOMES[campo], bp.CORTANTE[a], bp.CORTANTE[b], motivo))
        elif abs(a - b) > 1e-6:
            k = RAIZ2 if campo in SOLDAS else 1.0
            nome = CHAPA.get(antes.tipo, "Chapa de topo") if campo == "t_chapa" else NOMES[campo]
            lista.append(Mudanca(nome, _mm(k * a) if a else "sem", _mm(k * b), motivo))
    return lista


def _afastamento(posicoes) -> str:
    x, y = (max(abs(q[k]) for q in posicoes) for k in (0, 1))
    return f"{x:g} × {y:g} mm".replace(".", ",")
