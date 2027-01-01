"""MET.29c: ajustar sozinho o detalhe da ligação que não atende (pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

A análise por elementos finitos diz o que reprova; só isso cresce, uma medida comercial por vez, e a análise se repete até tudo passar (D-3264):
a perna da solda até um cordão só resistir mais que a chapa, a espessura da chapa, e o parafuso pelo diâmetro e depois pela classe. Os furos ficam onde
estão. A alma da ponta recortada na chapa de topo ganha uma chapa de cada lado (D-4048). O que nenhuma dessas medidas resolve, como a mesa do pilar ou a alma da viga, volta como motivo, e o detalhe de partida não muda.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_emenda_chapa as lec
from estructo.aco import ligacao_emenda_tubo as let
from estructo.aco import ligacao_emendas as le
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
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
DOS_CRITERIOS = "a chapa de nó é a do detalhe metálico: aumente nos critérios a espessura das chapas simples"
JUNTO = "acompanha o chumbador maior"
ORDEM = ("solda_mesa", "na_viga.solda", "mesas.solda", "mesas.comprimento", "solda_alma", "contra.solda", "t_chapa", "contra.t", "na_viga.t", "na_viga.nervura", "assento.t_topo", "assento.t_pe", "t_tala", "emenda.t_dentro", "emenda.divisoria", "mesas.tampa", "mesas.nervura", "enrijecedores", "reforco", "reforco_comprimento", "furos", "furos_mesa", "contra.furos", "sobra_inf", "embutimento", "placa_x", "placa_y")       # e o resto depois
ESPESSURAS = ("t_chapa", "t_tala", "enrijecedores", "reforco", "chave_t", "reforco_pilar", "mesas.tampa", "mesas.nervura",
              "contra.t", "assento.nervura", "assento.mesa_baixo", "assento.trava_t", "assento.enrijecedor", "assento.t_topo", "assento.t_pe", "emenda.t_dentro", "emenda.divisoria",
              "reforcos.t_nervura", "reforcos.atras", "reforcos.travas", "na_viga.t", "na_viga.nervura")          # com ponto, o campo de `mesas`, `contra`, `assento`, `emenda`, `reforcos` ou `na_viga`
MAIS_REFORCO, ATE_REFORCO = 50.0, 400.0                     # mm: quanto a chapa da alma recortada cresce por vez e até onde
SOLDAS = ("solda_mesa", "solda_alma", "mesas.solda", "contra.solda", "reforcos.solda", "na_viga.solda")
COM_ENRIJECEDOR = (lt.TOPO, lt.SOLDADA, lt.CHAPAS_DE_MESA, lt.ASSENTO)

NOMES = {"reforco": "Chapas na alma recortada", "reforco_comprimento": "Chapas da alma além do recorte", "t_tala": "Talas das mesas", "emenda.t_dentro": "Talas de dentro das mesas", "emenda.divisoria": "Chapa divisória", "enrijecedores": "Enrijecedores do pilar", "solda_mesa": "Perna da solda das mesas",
         "solda_alma": "Perna da solda da alma", "placa_x": "Placa na direção da alma", "placa_y": "Placa na direção das mesas", "bloco_x": "Bloco na direção da alma",
         "bloco_y": "Bloco na direção das mesas", "bloco_h": "Altura do bloco", "embutimento": "Embutimento", "argamassa": "Argamassa", "cortante": "Cortante na base",
         "chave_t": "Espessura da placa de cisalhamento", "chave_altura": "Altura da placa de cisalhamento", "sobra_inf": "Sobra de baixo da chapa",
         "largura_chapa": "Largura da chapa", "cobre": "Comprimento soldado dos tubos", "altura_chapa": "Comprimento soldado da chapa de nó", "ponta": "Do furo à ponta", "folga": "Folga", "mesas.solda": "Perna da solda da chapa na viga",
         "mesas.comprimento": "Comprimento da chapa de mesa", "mesas.tampa": "Tampa do pilar", "mesas.nervura": "Nervura da tampa", "reforco_pilar": "Reforço da alma do pilar",
         "contra.t": "Chapa de nó do contraventamento", "contra.solda": "Perna da solda da chapa de nó",
         "assento.nervura": "Nervura do assento", "assento.mesa_baixo": "Mesa de baixo do console", "assento.trava_t": "Cantoneira de trava", "assento.trava_aba": "Aba da cantoneira de trava", "assento.projecao": "Projeção do assento",
         "assento.enrijecedor": "Enrijecedores da viga", "reforcos.t_nervura": "Nervuras da base", "reforcos.atras": "Enrijecedor atrás da alma", "reforcos.travas": "Travas do pilar",
         "reforcos.solda": "Perna da solda dos reforços", "assento.t_topo": "Chapas de topo", "assento.t_pe": "Pés das vigas", "na_viga.nervura": "Nervura da chapa frontal",
         "na_viga.recuo": "Recuo das chapas de compensação", "na_viga.fora": "Da mesa do apoio à chapa frontal", "assento.sobra_topo": "Sobra da chapa de topo"}
DO_BLOCO = {"bloco_x": "o topo", "bloco_y": "o topo", "bloco_h": "a altura"}
CHAPA = {lt.BASE: "Placa de base", lt.CANTONEIRAS: "Cantoneiras", lt.TRELICA: "Chapa de nó", lt.CRUZAMENTO: "Chapa de nó", lt.CONTORNO: "Chapa de nó", lt.CANTO: "Chapa de topo", lt.EMENDA_TALAS: "Talas da alma", lt.CHAPA_SIMPLES: "Chapa simples",
         lt.CHAPAS_DE_MESA: "Chapa simples"}
DAS_EMENDAS = {let.CAIXA: {"t_tala": "Chapas da direita e da esquerda", "t_chapa": "Chapas da frente e de trás", "solda_mesa": "Perna da solda das chapas da direita e da esquerda",
                           "solda_alma": "Perna da solda das chapas da frente e de trás"},
               let.OBRA: {"t_tala": "Orelhas", "t_chapa": "Chapas de montagem", "solda_alma": "Perna da solda das orelhas", "altura_chapa": "Comprimento da orelha", "largura_chapa": "Largura da orelha"},
               "divisoria": {"t_chapa": "Cantoneiras das almas"}, lec.L_MEIO: {"t_chapa": "Chapa no meio", "t_tala": "Chapa das abas livres"}}


def _ler(p: lt.Parametros, campo: str):
    dono, _, nome = campo.rpartition(".")
    p = getattr(p, dono) if dono else p
    return getattr(p, nome) if p is not None else 0.0


def _com(p: lt.Parametros, campo: str, valor) -> lt.Parametros:
    dono, _, nome = campo.rpartition(".")
    return replace(p, **{dono: replace(getattr(p, dono), **{nome: valor})}) if dono else replace(p, **{nome: valor})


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


def ajustar(p: lt.Parametros, limite: float, vao: float, avanco=None, resultado: lm.Resultado | None = None, do_modelo=None) -> Ajuste:
    """`limite` em % e `vao` em m, os da calculadora. `resultado`: a análise já feita de `p`, para não repetir. `avanco(rodada, caso, parte)`.
    `do_modelo`: os nomes das fundações lançadas sob a base, cujo concreto não muda aqui."""
    a, n, r = _Ajustador(copy.deepcopy(p), do_modelo), 0, resultado

    def analisar(casos: dict, rigidez: bool) -> lm.Resultado:
        nonlocal n
        n += 1
        g = _ligacao(a.inteira(casos), limite, vao)
        return lm.calcular(g, (lambda c, f, n=n: avanco(n, c, f)) if avanco else None, rigidez)
    motivos = a.acertar()
    if r is None or a.mexeu:                              # as medidas construtivas já mudaram a entrada
        r = analisar(a.casos, False)
    partida = r if not a.mexeu else resultado
    # análise completa: todos os casos, e com a rigidez quando ela pede uma análise à parte
    completo, ruins = r is resultado or not _pede_rigidez(a.casos, a.casos_da_outra), {}
    while True:
        if r.ok and not motivos:
            if completo:
                return Ajuste(a.inteira(), r, True, a.mudancas(), analises=n, partida=partida)
            r, completo = analisar(a.casos, True), True
            continue
        ruins.update({c: a.casos[c] for c in _casos_que_reprovam(r)})
        try:
            motivos = motivos or a.crescer(r)
        except lm.LigacaoInvalida as erro:                  # o que cresceu não se monta com o resto do detalhe
            motivos = str(erro)
        if motivos or n >= RODADAS:
            texto = motivos or f"em {RODADAS} análises o detalhe ainda não passou"
            return Ajuste(p, r, False, a.mudancas(), texto, n, partida)
        casos = {c: v for c, v in a.casos.items() if c in ruins} or a.casos
        try:
            r = analisar(casos, False)
        except lm.LigacaoInvalida as erro:
            return Ajuste(p, r, False, a.mudancas(), str(erro), n, partida)
        completo = len(casos) == len(a.casos) and not _pede_rigidez(casos, a.casos_da_outra)


def _pede_rigidez(casos: dict, da_outra: dict) -> bool:
    """Se algum caso tem momento e cortante juntos, em qualquer das vigas: a rigidez dele sai de outra análise."""
    return any(any(v[4:6]) and any(v[1:3]) for c in casos for v in (casos[c], da_outra.get(c, ())))


def _ligacao(p: lt.Parametros, limite: float, vao: float) -> lm.Ligacao:
    g = lt.montar(p)
    g.limite, g.vao = limite / 100, vao
    return g


def _casos_que_reprovam(r: lm.Resultado) -> list[str]:
    ruins = {v.caso for v in r.verificacoes if v.caso and not v.conferencia.ok} | {c.caso for c in r.casos if c.fator < 1}
    return [c.caso for c in r.casos if c.caso in ruins]


# --- o que cresce -------------------------------------------------------------------------------------------------------
class _Ajustador:
    def __init__(self, p: lt.Parametros, do_modelo=None) -> None:
        """Com vigas dos dois lados, `lados` tem o detalhe de cada uma, e as contas de uma medida são sempre do lado `k`; se os dois detalhes são o mesmo,
        como nas ligações do projeto, há um só, e ele cresce nas duas."""
        o, self.do_modelo = p.outra, " e ".join(do_modelo or ())
        self.casos, self.casos_da_outra = p.casos, {c: o.casos.get(c, (0.0,) * (6 + len(o.diagonais) * (o.contra is not None))) for c in p.casos} if o is not None else {}
        self.vao_da_outra = o.vao if o is not None else None
        p = replace(p, outra=None)
        o = o and replace(o, casos=p.casos, tipo=p.tipo, apoio=p.apoio, pilar=p.pilar, elemento=p.elemento, outra=None, outra_espelhada=p.outra_espelhada, fim_do_pilar=p.fim_do_pilar)
        self.iguais = o is not None and replace(o, vao=p.vao) == p
        self.lados = [p] if o is None or self.iguais else [p, o]
        self.antes = copy.deepcopy(self.lados)
        self.k = 0
        self._motivos: list[dict[str, str]] = [{} for _ in self.lados]          # campo → o que reprovou
        self._feitos: list[set[str]] = [set() for _ in self.lados]              # campos já mexidos nesta rodada
        self.recusa = ""                                    # por que o chumbador seguinte não serviu

    @property
    def p(self) -> lt.Parametros:
        return self.lados[self.k]

    @p.setter
    def p(self, q: lt.Parametros) -> None:
        self.lados[self.k] = q

    @property
    def motivos(self) -> dict[str, str]:
        return self._motivos[self.k]

    @motivos.setter
    def motivos(self, v: dict[str, str]) -> None:
        self._motivos[self.k] = v

    @property
    def feitos(self) -> set[str]:
        return self._feitos[self.k]

    @feitos.setter
    def feitos(self, v: set[str]) -> None:
        self._feitos[self.k] = v

    @property
    def mexeu(self) -> bool:
        return any(self._motivos)

    def inteira(self, casos: dict | None = None, q: lt.Parametros | None = None) -> lt.Parametros:
        """A ligação toda, com `q` no lugar do detalhe do lado `k`."""
        casos = self.casos if casos is None else casos
        lados = [q if q is not None and k == self.k else x for k, x in enumerate(self.lados)]
        outra = lados[-1] if self.iguais or len(lados) > 1 else None
        return replace(lados[0], casos=casos, outra=outra and replace(outra, casos={c: self.casos_da_outra[c] for c in casos}, vao=self.vao_da_outra))

    def _montar(self, q: lt.Parametros | None = None) -> lm.Ligacao:
        return lt.montar(self.inteira(q=q))

    def mudancas(self) -> list[Mudanca]:
        return [replace(m, o_que=m.o_que + lt.OUTRO if k else m.o_que) for k, (a, b, porque) in enumerate(zip(self.antes, self.lados, self._motivos))
                for m in _mudancas(a, b, porque)]

    def _do_lado(self, v: lm.Verificacao, g: lm.Ligacao) -> int:
        """Em qual dos detalhes a medida cresce. O que é do pilar ou dos dois fica com o primeiro."""
        if len(self.lados) == 1:
            return 0
        if b := next((b for b in g.parafusos if b.nome == v.elemento), None):
            return int(lt.OUTRO in b.pecas[0])
        if s := next((s for s in g.soldas if s.nome == v.elemento), None):
            return int(lt.OUTRO in s.de)
        return int(lt.OUTRO in v.elemento)

    # --- quem manda em cada peça e em cada cordão ---------------------------------------------------------------------
    def _donos(self) -> tuple[dict[str, tuple[int, str]], dict[str, tuple[int, str]]]:
        """(peça → lado e campo da espessura, solda → lado e campo da perna), por diferença entre a ligação de agora e a que tem o campo um pouco maior ou menor."""
        g, pecas, soldas, agora = self._montar(), {}, {}, self.k
        for self.k in range(len(self.lados)):
            for campo in ESPESSURAS + SOLDAS:
                if not _ler(self.p, campo) > 0:
                    continue
                for mais in (0.1, -0.1):                    # a medida no limite de caber só diminui
                    try:
                        h = self._montar(_com(self.p, campo, _ler(self.p, campo) + mais))
                        break
                    except lm.LigacaoInvalida:
                        continue
                else:
                    continue
                for a, b in zip(g.pecas, h.pecas) if campo in ESPESSURAS else ():
                    if abs(b.t - a.t) > 1e-6:
                        pecas[a.nome] = self.k, campo
                for a, b in zip(g.soldas, h.soldas) if campo in SOLDAS else ():
                    if abs(b.garganta - a.garganta) > 1e-6:
                        soldas[a.nome] = self.k, campo
        self.k = agora
        return pecas, soldas

    # --- uma medida acima -------------------------------------------------------------------------------------------------
    def _por(self, campo: str, valor, motivo: str) -> bool:
        if self.do_modelo and campo in DO_BLOCO:
            raise lm.LigacaoInvalida(f"{DO_BLOCO[campo]} de {self.do_modelo} teria de passar a {valor:g} mm: mude a fundação no modelo")
        if "." in campo:
            self.p = _com(self.p, campo, valor)
        else:
            setattr(self.p, campo, valor)
        self.motivos.setdefault(campo, motivo)
        self.feitos.add(campo)
        if campo == "solda_mesa" and self.p.assento is not None and self.p.assento.como == ass.CHAPA and self.p.folga < (minima := RAIZ2 * valor + 2):
            self.p = ass.com_folga(self.p, 5.0 * math.ceil(minima / 5 - 1e-9))
            self._por("folga", self.p.folga, "o cordão de cima do assento tem de caber nela")
            for c in ("projecao", "trava_aba") if ass.tem_trava(self.p.assento) else ("projecao",):
                self.motivos.setdefault(f"assento.{c}", "acompanha a folga")
        if campo == "solda_mesa" and ass.com_chapas(self.p) and self.p.assento.sobra_topo < RAIZ2 * valor:
            self._por("assento.sobra_topo", 5.0 * math.ceil(RAIZ2 * valor / 5 - 1e-9), "o cordão por fora da mesa tem de caber nela")
        if campo == "na_viga.solda":                        # o cordão de cima da chapa de compensação cabe até a borda do recorte, e o da nervura, até a mesa do apoio
            onde = "na_viga.recuo" if self.p.na_viga.como == tv.COMPENSADA else "na_viga.fora"
            if _ler(self.p, onde) < RAIZ2 * valor:
                self._por(onde, 5.0 * math.ceil(RAIZ2 * valor / 5 - 1e-9), "o cordão tem de caber nele")
        if campo == "solda_mesa" and self.p.tipo == lt.CHAPAS_DE_MESA and self.p.folga < (minima := lt.ligacao_mesas().folga_minima(self.p)):
            self.p = lt.ligacao_mesas().com_folga(self.p, 5.0 * math.ceil(minima / 5 - 1e-9))
            self._por("folga", self.p.folga, "o cordão da chapa de mesa tem de caber nela")
        return True

    def _chapa(self, campo: str, motivo: str, vezes: float = 1.0) -> bool:
        """A espessura comercial seguinte, ou a que dá `vezes` a de agora."""
        if campo in self.feitos:
            return True
        t = _ler(self.p, campo)
        acima = [c for c in lt.CHAPAS_COMERCIAIS if c > t + 0.05]
        return bool(acima) and self._por(campo, next((c for c in acima if c >= vezes * t - 0.05), acima[-1]), motivo)

    def _perna(self, campo: str, precisa: float, s: lm.Solda, de: lm.Peca, motivo: str, na_borda: bool = False) -> bool:
        """A perna que resiste, até a do cordão transversal que sozinho leva o escoamento da chapa: daí em diante quem cede é ela."""
        cordao = lig.filete(0.0, 1.0, 1.0, 90.0, s.fw, lt.apoio_em_tubo(self.p) and s.na == lt._no_apoio(self.p)).rd   # kN por mm de comprimento e de garganta
        teto = RAIZ2 * 1000 * de.t * de.aco.fy / lm.GAMA_A1 / 1000 / cordao
        atual = _ler(self.p, campo) * RAIZ2
        maxima = next((x for x in PERNAS if x >= teto - 0.05), PERNAS[-1])
        if na_borda:                                        # a perna não passa da espessura da borda
            maxima = min(maxima, max(x for x in PERNAS if x <= max(lig.perna_maxima_na_borda(1000 * de.t), PERNAS[0]) + 0.05))
        if campo == "solda_mesa" and self.p.tipo == lt.TOPO and self.p.apoio == lt.VIGA:            # por fora da mesa, a perna fica na sobra da chapa
            sobras = [q for q, tirada in zip((self.p.sobra_sup, self.p.sobra_inf), lt._recortada(self.p)) if not tirada]  # noqa: SLF001
            maxima = min(maxima, max(x for x in PERNAS if x <= max(min(sobras, default=PERNAS[-1]), PERNAS[0]) + 0.05))
        nova = min(next((x for x in PERNAS if x >= precisa - 0.01), PERNAS[-1]), maxima)
        if nova <= atual + 0.05:
            return campo in self.feitos
        if campo == "na_viga.solda" or campo == "solda_mesa" and ass.com_chapas(self.p):          # a maior que ainda deixa lugar para os parafusos e as sobras
            antes = list(self.lados), dict(self.motivos), set(self.feitos)
            for perna in [x for x in reversed(PERNAS) if atual + 0.05 < x <= nova + 0.05]:
                self.p = replace(self.p)
                self._por(campo, perna / RAIZ2, motivo)
                if self._cabe(self.p):
                    return True
                self.lados, self.motivos, self.feitos = list(antes[0]), dict(antes[1]), set(antes[2])
            return campo in self.feitos
        return self._por(campo, nova / RAIZ2, motivo)

    def _mais_comprida(self, campo: str, vezes: float, motivo: str) -> bool:
        """A chapa soldada na mesa da viga, com o cordão já na perna máxima."""
        if campo != "mesas.solda":
            return False
        if "mesas.comprimento" in self.feitos:
            return True
        atual = self.p.mesas.comprimento
        return self._por("mesas.comprimento", 10.0 * math.ceil(atual * min(max(vezes, 1.1), 1.5) / 10), motivo)

    def _parafuso(self, motivo: str, so_diametro: bool = False, campo: str = "furos") -> bool:
        """`campo`: os da viga ou, com «contra.furos», os das diagonais do contraventamento; com «furos_mesa», no canto da treliça, os da chapa de nó."""
        if campo in self.feitos:
            return True
        f = _ler(self.p, campo)
        serie = METRICOS if any(abs(f.d - d) < 0.01 for d in (*METRICOS, 22.0)) else POLEGADAS
        for d in (x for x in serie if x > f.d + 0.05):
            if d <= lig.classe(f.classe).d_max and self._trocar_furos(d, f.classe, motivo, campo=campo):
                return True
        nova = None if so_diametro else CLASSES.get(f.classe)
        if nova is None or f.atrito > 0 and not nova.startswith("ASTM"):
            return False
        return self._trocar_furos(f.d, nova, motivo, False, campo)

    def _trocar_furos(self, d: float, classe: str, motivo: str, conferir: bool = True, campo: str = "furos") -> bool:
        """Na alma do apoio, o parafuso atravessa as chapas dos dois lados e muda nos dois detalhes."""
        guardados, agora = list(self.lados), self.k
        quais = range(len(self.lados)) if campo == "furos" and self.p.apoio != lt.MESA else (agora,)
        for self.k in quais:
            self.p = self._com_furos_no_contravento(d, classe) if campo == "contra.furos" else self._com_furos(d, classe, campo)
        self.k = agora
        if conferir and not self._cabe(self.p):
            self.lados = guardados
            return False
        for self.k in quais:
            for nome in ("furos", "furos_mesa") if self.p.tipo == lt.CANTO and _ler(self.p, campo).classe != guardados[self.k].furos.classe else (campo,):
                self._por(nome, _ler(self.p, nome), motivo)
        self.k = agora
        return True

    def _com_furos_no_contravento(self, d: float, classe: str) -> lt.Parametros:
        c = self.p.contra
        return replace(self.p, contra=replace(c, furos=replace(c.furos, d=d, classe=classe), ponta=max(c.ponta, 5.0 * math.ceil(1.75 * d / 5 - 1e-9)),
                                              entre_furos=max(c.entre_furos, 5.0 * math.ceil(3 * d / 5 - 1e-9))))

    def _dos_furos(self, b: lm.Parafuso) -> str:
        """No canto da treliça, os da chapa de nó têm o diâmetro deles, e a classe é uma só."""
        if self.p.tipo == lt.CANTO:
            return "furos_mesa" if lt.CHAPA_DE_NO in b.pecas else "furos"
        return "contra.furos" if self.p.tipo in (lt.CRUZAMENTO, lt.CONTORNO) or self.p.contra is not None and any(n.startswith(lt.CHAPA_DE_NO) for n in b.pecas) else "furos"

    def _redonda(self, v: lm.Verificacao, motivo: str) -> bool:
        """A chapa de ponta da barra redonda engrossa, e os cordões dela no rasgo ficam mais compridos."""
        lista = list(self.p.diagonais) if self.p.contra is not None else []
        i = next((i for i, d in enumerate(lista) if d.redonda and v.elemento.replace(lt.OUTRO, "") in (cv.solda_da_redonda(d.barra.nome), f"{d.barra.nome} chapa de ponta")), None)
        if i is None:
            return False
        if "diagonais" in self.feitos:
            return True
        q, vezes = lista[i].redonda, v.conferencia.aproveitamento
        if v.conferencia.titulo.startswith("Perna mínima"):
            q = replace(q, solda=v.conferencia.rd / math.sqrt(2))
        elif v.grupo == "Soldas":
            q = replace(q, solda_comprimento=10.0 * math.ceil(q.solda_comprimento * max(vezes, 1.05) / 10))
        else:
            acima = [t for t in lt.CHAPAS_COMERCIAIS if t > q.t + 0.05]
            if not acima:
                return False
            q = replace(q, t=acima[0])
        lista[i] = replace(lista[i], redonda=q)
        return self._por("diagonais", lista, motivo)

    def _com_furos(self, d: float, classe: str, campo: str = "furos") -> lt.Parametros:
        f, m = replace(self.p.furos, d=d, classe=classe), replace(self.p.furos_mesa, d=d, classe=classe)
        if self.p.tipo == lt.CANTO:
            f, m = (f, replace(self.p.furos_mesa, classe=classe)) if campo == "furos" else (replace(self.p.furos, classe=classe), m)
        q = replace(self.p, furos=f, furos_mesa=m)
        if q.mesas is not None:
            q = _com(q, "mesas.furos_tampa", replace(q.mesas.furos_tampa, d=d, classe=classe))
        if tv.frontal(q):                                   # a porca atrás da chapa frontal
            q = _com(q, "na_viga.fora", max(q.na_viga.fora, 5.0 * math.ceil(tv.PASSA_DA_PORCA * d / 5 - 1e-9)))
        ponta = 5.0 * math.ceil(1.75 * d / 5 - 1e-9)
        if q.tipo in (lt.EMENDA_TALAS, lt.EMENDA_L) or q.tipo == lt.EMENDA_PILAR and q.emenda.como in (le.TALAS, let.CAIXA):       # a tala acaba a 1,75·d do último furo, e o primeiro fica a isso da ponta da viga
            for nome in ("furos", "furos_mesa"):
                f = getattr(q, nome)
                if f.posicoes and (falta := ponta - min(x for x, _ in f.posicoes)) > 0:
                    q = replace(q, **{nome: replace(f, posicoes=[(x + falta, y) for x, y in f.posicoes])})
        if q.tipo == lt.EMENDA_PILAR and q.emenda.como == let.OBRA:
            q = let.com_as_bordas(q, ponta)
        if q.tipo == lt.TRELICA or q.tipo == lt.CANTO and campo == "furos_mesa":
            q = replace(q, ponta=max(q.ponta, ponta), entre_furos=max(q.entre_furos, 5.0 * math.ceil(3 * d / 5 - 1e-9)))
        return q

    def _cabe(self, q: lt.Parametros) -> bool:
        """Se a geometria se monta, sem peça que bata em outra e com as distâncias entre furos e às bordas."""
        try:
            g = self._montar(q)
            lm.malhar(g)
        except lm.LigacaoInvalida:
            return False
        return all(v.conferencia.ok for v in lm._disposicao(g) if v.grupo in ("Parafusos", "Chumbadores"))  # noqa: SLF001

    def _fila_de_baixo(self, falhas: list[lm.Verificacao], g: lm.Ligacao, motivo: str) -> bool:
        """A chapa de topo só tem fila para fora da mesa de cima, e o momento traciona a de baixo: a fila se repete embaixo."""
        p = self.p
        if p.tipo not in (lt.TOPO, lt.EMENDA_TOPO) or "furos" in self.feitos:
            return False
        meio = lt.altura_da_outra(self.inteira()) if self.k else 0.0
        z = {b.nome: float(b.centro[2]) - meio for b in g.parafusos}
        falhas = [v for v in falhas if self._do_lado(v, g) == self.k]
        fundo, topo = lt.bordas_na_chapa(p)
        fora = [q for q in p.furos.posicoes if q[1] > topo]
        if not fora or any(q[1] < fundo for q in p.furos.posicoes) or not all(z.get(v.elemento, 1.0) < 0 for v in falhas):
            return False
        q = replace(p, furos=replace(p.furos, posicoes=sorted([*p.furos.posicoes, *((y, -zz) for y, zz in fora)], key=lambda q: (q[1], q[0]))),
                    sobra_inf=max(p.sobra_inf, p.sobra_sup + topo + fundo))
        if not self._cabe(q):
            return False
        self.p = q
        return self._por("sobra_inf", q.sobra_inf, motivo) and self._por("furos", q.furos, motivo)

    # --- a base ----------------------------------------------------------------------------------------------------------
    def _chumbador(self, motivo: str) -> bool:
        if "furos" in self.feitos:
            return True
        p, a = self.p, self.p.ancoragem
        serie = anc.diametros(a.tipo, a.aco.nome) if a else tuple(bp.TABELA_18)
        for d in (x for x in serie if x > p.furos.d + 0.05):
            hef, novo = p.embutimento, None
            if a:
                if d > a.aco.d_max:
                    return False
                nrk_p = a.nrk_p
                if a.tipo == anc.PARABOLT:
                    de, para = anc.parabolts(a.aco.nome)[a.d], anc.parabolts(a.aco.nome)[d]
                    if a.nrk_p not in de.nrk_p:             # valor de outro produto: não há como adivinhar o do diâmetro seguinte
                        return False
                    nrk_p, hef = para.nrk_p[de.nrk_p.index(a.nrk_p)], max(hef, para.hef)
                elif a.tipo == anc.GANCHO:
                    hef = max(hef, 10.0 * math.ceil(25 * d / 10))
                else:
                    hef = max(hef, 10.0 * math.ceil(4 * d / 10))
                novo = replace(a, d=d, hef=hef, nrk_p=nrk_p)
                a1 = max(lig.borda_minima(d), 5.0 * math.ceil(1.75 * d / 5))
                entre = {anc.GANCHO: 4 * d, anc.QUIMICO: 6 * d}.get(a.tipo) or anc.parabolts(a.aco.nome)[d].smin
                fora = a1
            else:
                q = bp.TABELA_18[d]
                hef, a1, entre, fora = max(hef, q.h1), q.a1, q.a2, q.a1
            meia, xs = 500 * p.pilar.secao.h, sorted({abs(x) for x, _ in p.furos.posicoes})
            ys = sorted({y for _, y in p.furos.posicoes})
            mais_x = max([0.0, *(meia + fora - x for x in xs if x > meia)])
            escala = max([1.0, *(entre / (b - c) for c, b in zip(ys, ys[1:]))]) if xs and xs[-1] > meia else 1.0
            c5 = lambda v: 5.0 * math.ceil(v / 5 - 1e-6)  # noqa: E731
            if livre := rf.fora_da_travessa(p, bp.Chumbador("", np.zeros(3), (), d, hef, novo).arruela[0]):       # os de fora das travessas continuam fora
                escala = max([escala, *(livre / abs(y) for y in ys if abs(y) > p.pilar.secao.b * 500)])
            pos = [(math.copysign(c5(abs(x) + mais_x), x) if abs(x) > meia else x, math.copysign(c5(abs(y) * escala), y) if y else 0.0)
                   for x, y in p.furos.posicoes]
            novos = replace(p, furos=replace(p.furos, d=d, posicoes=pos), ancoragem=novo, embutimento=hef, bloco_h=self._bloco(p.bloco_h, hef),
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

    def _bloco(self, altura: float, hef: float) -> float:
        return altura if self.do_modelo else _bloco(altura, hef)

    def _mais_fundo(self, motivo: str) -> bool:
        p, a = self.p, self.p.ancoragem
        if "embutimento" in self.feitos:
            return True
        hef = 10.0 * math.ceil(1.2 * p.embutimento / 10)
        if a is None or a.tipo == anc.PARABOLT or a.tipo == anc.QUIMICO and hef > 20 * a.d or a.tipo == anc.GANCHO and hef > GANCHO_FUNDO * a.d:
            return False
        p.ancoragem = replace(a, hef=hef)
        if (alto := self._bloco(p.bloco_h, hef)) > p.bloco_h:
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
                if getattr(p, bloco) < getattr(p, placa) and not self.do_modelo:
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
        try:
            falta = self._construtivas("medida mínima da norma")
        except lm.LigacaoInvalida as erro:
            if not self.do_modelo:
                raise
            falta = str(erro)
        self._feitos = [set() for _ in self.lados]
        return falta

    def _construtivas(self, motivo: str) -> str:
        """Leva ao mínimo a perna, o embutimento e o bloco; devolve o que não sabe levar."""
        for passo in range(20):                              # cada um acerta uma medida
            try:
                pecas, soldas = self._donos()
                falhas = [v for v in lm._disposicao(self._montar()) if not v.conferencia.ok]  # noqa: SLF001
            except lm.LigacaoInvalida as erro:
                if passo == 0:                              # a entrada já não montava
                    raise
                return str(erro)
            if not falhas:
                return ""
            v, p = falhas[0], self.p
            c = v.conferencia
            if c.maximo and v.grupo == "Soldas" and p.tipo != lt.CANTONEIRAS:              # só a borda mais grossa recebe o cordão
                self.k, campo = pecas.get(next(s.de for s in self._montar().soldas if s.nome == v.elemento), (self.k, ""))
                grossa = next((t for t in lt.CHAPAS_COMERCIAIS if lig.perna_maxima_na_borda(t) >= c.sd - 1e-6), None)
                if not campo or grossa is None:
                    return f"{v.elemento}: a perna de {_mm(c.sd)} não cabe na borda sobreposta. Diminua-a"
                self._por(campo, grossa, "a borda tem de receber o cordão")
            elif v.elemento in soldas:
                self.k, campo = soldas[v.elemento]
                if c.maximo:
                    nova = max((x for x in PERNAS if x <= c.rd + 0.01), default=0.0)
                    minima = max(x.conferencia.rd for x in lm._disposicao(self._montar()) if x.elemento == v.elemento and not x.conferencia.maximo)  # noqa: SLF001
                    if nova >= minima - 0.01:
                        self._por(campo, nova / RAIZ2, "perna máxima na borda da aba")
                    elif not self._chapa("t_chapa", "para caber a perna mínima na borda da aba"):       # aba de 6,4 mm: a mínima é 5 e a máxima, 4,9
                        return f"{v.elemento}: a perna mínima não cabe na borda da aba. Mude a espessura dela"
                else:
                    self._por(campo, next(x for x in PERNAS if x >= c.rd - 0.01) / RAIZ2, "perna mínima do filete")
            elif c.titulo in ("Comprimento do bloco", "Largura do bloco"):
                lado = "bloco_x" if (p.bloco_x >= p.bloco_y) == (c.titulo == "Comprimento do bloco") else "bloco_y"
                self._por(lado, 50.0 * math.ceil(c.rd / 50 - 1e-6), motivo)
            elif c.titulo in ("Distância à face do bloco", "Cobrimento lateral"):
                margens = [m / 2 - max(abs(q[k] - d) for q in p.furos.posicoes) for k, (m, d) in enumerate(((p.bloco_x, p.bloco_dx), (p.bloco_y, p.bloco_dy)))]
                lado = ("bloco_x", "bloco_y")[int(np.argmin(margens))]
                self._por(lado, 50.0 * math.ceil((getattr(p, lado) + 2 * (c.rd - c.sd)) / 50 - 1e-6), motivo)
            elif c.titulo == "Altura do bloco":
                self._por("bloco_h", 50.0 * math.ceil(c.rd / 50 - 1e-6), motivo)
            elif c.titulo == "Espessura da argamassa":
                self._por("argamassa", c.rd, motivo)
            elif c.titulo in ("Embutimento no concreto", "Embutimento mínimo"):
                self._por("embutimento", 10.0 * math.ceil(c.rd / 10 - 1e-6), motivo)
                if (alto := self._bloco(p.bloco_h, p.embutimento)) > p.bloco_h:
                    self._por("bloco_h", alto, motivo)
                if p.ancoragem:
                    p.ancoragem = replace(p.ancoragem, hef=p.embutimento)
            elif c.titulo == "fck mínimo do bloco":
                return f"o chumbador de {bitola(p.furos.d)} pede bloco com fck de {c.rd:g} MPa, e o dele é de {c.sd:g} MPa"
            elif c.titulo in (pt.ESBELTEZ, pt.MAIS_GROSSO, pt.PROPORCAO):
                return f"{v.elemento}: {_minuscula(c.titulo)} fora do limite. Troque o tubo do banzo ou pilar"
            elif c.titulo == pt.RASGADO_FINO:
                return f"{v.elemento}: {_minuscula(c.titulo)} fora do limite. Troque o tubo da barra"
            elif self._da_chapa_de_no(v):
                return f"{v.elemento}: {_minuscula(c.titulo)} fora do limite, e {DOS_CRITERIOS}"
            else:
                return f"{v.elemento}: {_minuscula(c.titulo)} fora do limite. Mude a posição ou o tamanho no detalhe"
        return "as medidas mínimas da norma não fecham com este detalhe"

    # --- uma rodada --------------------------------------------------------------------------------------------------------
    def crescer(self, r: lm.Resultado) -> str:
        """Sobe o que reprovou em `r`; devolve o motivo quando não há mais o que subir."""
        self._feitos = [set() for _ in self.lados]
        self.recusa = ""
        pecas, soldas = self._donos()
        g, menor = r.ligacao, min(c.fator for c in r.casos)
        falhas = [v for v in r.verificacoes if not v.conferencia.ok and (v.conferencia.unidade != "mm" or v.conferencia.titulo == CHAVE_FINA) and v.elemento != "Ligação"]
        if menor < 1:                                       # a carga não chegou ao fim: conta também o que já estava no limite
            falhas += [v for v in r.verificacoes if v.conferencia.ok and not v.conferencia.disposicao and v.conferencia.aproveitamento >= QUASE]
            if not falhas:                                  # a chapa que dobra, antes de o pico dela chegar ao limite
                c = min(r.casos, key=lambda c: c.fator)
                falhas = [v for v in r.verificacoes if v.caso == c.caso and v.elemento == g.pecas[r.peca_do_elemento[int(np.argmax(c.deformacao))]].nome and v.conferencia.titulo == lm.DEFORMACAO]
        falhas.sort(key=lambda v: -v.conferencia.aproveitamento)
        donos_dos_furos = {b.nome: self._dos_furos(b) for b in g.parafusos}
        presos, dos_parafusos = [], [v for v in falhas if v.grupo == "Parafusos" and not v.conferencia.titulo.startswith("Pressão de contato")]
        for v in falhas:
            motivo, c = _texto(v), v.conferencia
            self.k = self._do_lado(v, g)
            if self._da_chapa_de_no(v):                      # é a da prancha: quem a muda é o critério
                feito = False
            elif self._redonda(v, motivo):
                feito = True
            elif v.grupo == "Soldas":
                if v.elemento not in soldas:
                    presos.append(v)
                    continue
                s, (self.k, campo) = next(x for x in g.soldas if x.nome == v.elemento), soldas[v.elemento]
                da_alma = s.de.startswith(lt.CHAPA_DA_ALMA)             # a colada na alma recortada
                aba = campo == "solda_alma" and (da_alma or self.p.tipo == lt.CANTONEIRAS) and lm.de_borda(g, s)
                feito = self._perna(campo, s.garganta * RAIZ2 * c.aproveitamento / min(menor, 1.0), s, g.peca(s.de), motivo, aba or campo == "mesas.solda") or \
                    self._mais_comprida(campo, c.aproveitamento, motivo) or \
                    aba and self._chapa("reforco" if da_alma else "t_chapa", motivo) or self._enrijecer(v, motivo, s.na) or \
                    s.na == lt.CHAPA_DE_NO and self._mais_soldado(v, motivo)
            elif v.grupo == "Parafusos":
                campo = donos_dos_furos[v.elemento]
                feito = self._furo(v, g, pecas, motivo) if c.titulo.startswith("Pressão de contato") else \
                    campo == "furos" and self._fila_de_baixo([q for q in dos_parafusos if donos_dos_furos[q.elemento] == campo], g, motivo) or self._parafuso(motivo, campo=campo)
            elif v.grupo == "Chumbadores":
                feito = self._mais_fundo(motivo) if c.titulo == "Arrancamento" and self.p.ancoragem and self.p.ancoragem.tipo != anc.PARABOLT else \
                    self._chumbador(motivo)
            elif v.grupo == "Concreto":
                feito = self._concreto(c, motivo)
            elif v.grupo == "Placa de cisalhamento":
                feito = self._por("chave_altura", self.p.chave_altura + 20, motivo) if c.titulo == "Cortante no concreto" else \
                    self._chapa("chave_t", motivo, c.aproveitamento)
            elif c.titulo in (pt.FLEXAO, pt.PUNCAO):
                feito = self._pe_mais_comprido(c, motivo)
            elif c.titulo in (lm.PAREDE_DO_TUBO, lm.SECAO_RASGADA):
                feito = self._mais_soldado(v, motivo)
            elif v.elemento in pecas:
                vezes = math.sqrt(c.aproveitamento) if c.titulo == lm.FLAMBAGEM else 1.0
                self.k, campo = pecas[v.elemento]
                feito = self._chapa(campo, motivo, vezes)
            else:
                feito = self._enrijecer(v, motivo) or self._reforcar(v.elemento, motivo)
            if not feito:
                presos.append(v)
        if menor < 1 and any(map(lt.pode_reforcar, self.lados)) and (nome := self._que_mais_deforma(r)).replace(lt.OUTRO, "") == f"{self.p.viga.nome} alma":     # parou nela, ainda abaixo do limite
            self.k = int(len(self.lados) > 1 and lt.OUTRO in nome)
            self._reforcar(nome, f"{nome}: cede com {100 * menor:.0f} % da carga")
        if self.p.tipo == lt.BASE and self.p.cortante == bp.CHAVE and self.p.chave_t > self.p.t_chapa:
            self._por("t_chapa", self.p.chave_t, "não pode ser mais fina que a placa de cisalhamento")
        do_bloco = [v for v in presos if v.conferencia.titulo == SO_DO_BLOCO and not v.conferencia.ok]
        if not any(self._feitos) or do_bloco:
            return self._sem_saida(do_bloco, r) if do_bloco else self._sem_saida(presos, r)
        return self._construtivas("medida mínima com o que cresceu")

    def _pe_mais_comprido(self, c: lig.Conferencia, motivo: str) -> bool:
        """A chapa mais comprida ao longo do banzo ou pilar em tubo espalha a força na parede dele, até quatro vezes a largura do tubo (D-3522)."""
        if "altura_chapa" in self.feitos:
            return True
        novo = 10.0 * math.ceil(self.p.altura_chapa * min(1.5, max(1.05, c.aproveitamento ** 0.6)) / 10 - 1e-9)
        s = self.p.pilar.secao
        if novo > pt.MAIS_LONGA * 1000 * max(s.h, s.b) or not self._cabe(replace(self.p, altura_chapa=novo)):
            return False
        return self._por("altura_chapa", novo, motivo)

    def _mais_soldado(self, v: lm.Verificacao, motivo: str) -> bool:
        """O tubo entra mais na chapa: o cordão mais comprido alivia a parede, e o Ct da seção rasgada sobe até perto de 1, sem passar da área líquida."""
        if "cobre" in self.feitos:
            return True
        c, x = v.conferencia, {q.simbolo: q.valor for q in v.conferencia.passos}
        if c.titulo == lm.SECAO_RASGADA and c.rd / x["Ct"] < c.sd:
            return False
        novo = 5.0 * math.ceil(self.p.cobre * max(1.05, c.aproveitamento) / 5 - 1e-9)
        if novo > 4 * max(1000 * d.barra.secao.h for d in self.p.diagonais) or not self._cabe(replace(self.p, cobre=novo)):
            return False
        return self._por("cobre", novo, motivo)

    def _furo(self, v: lm.Verificacao, g: lm.Ligacao, pecas: dict[str, tuple[int, str]], motivo: str) -> bool:
        """O contato no furo: cresce a chapa, quando é dela; no perfil, só o diâmetro ajuda."""
        t = next(x.valor for x in v.conferencia.passos if x.simbolo == "t")
        b = next(b for b in g.parafusos if b.nome == v.elemento)
        self.k, dela = next((pecas[n] for n in b.pecas if n in pecas and abs(1000 * g.peca(n).t - t) < 0.05), (self.k, ""))
        return self._chapa(dela, motivo, v.conferencia.aproveitamento) if dela else self._parafuso(motivo, True, self._dos_furos(b))

    def _enrijecer(self, v: lm.Verificacao, motivo: str, onde: str = "") -> bool:
        """O pilar que cede ganha enrijecedores na altura das mesas da viga, se ainda não tem."""
        p = self.p
        if p.assento is not None and (onde or v.elemento).startswith(f"{p.viga.nome} "):        # a alma da viga cede em cima do apoio
            t = lt._chapa(max(6.3, 1000 * p.viga.secao.tw))  # noqa: SLF001
            return "assento.enrijecedor" in self.feitos or p.assento.enrijecedor == 0 and self._cabe(_com(p, "assento.enrijecedor", t)) and self._por("assento.enrijecedor", t, motivo)
        if any("enrijecedores" in f for f in self._feitos):
            return True
        if not (p.tipo in COM_ENRIJECEDOR or p.apoio == lt.NA_MESA_DA_VIGA) or p.apoio == lt.VIGA or p.apoio != lt.MESA and self.casos_da_outra or not (onde or v.elemento).startswith(f"{p.pilar.nome} "):
            return False
        for self.k in sorted(range(len(self.lados)), key=lambda k: k != self.k):
            p = self.p
            t = lt._chapa(800 * p.viga.secao.tf)  # noqa: SLF001
            if p.enrijecedores == 0 and (len(self.lados) == 1 or self._cabe(replace(p, enrijecedores=t))):
                return self._por("enrijecedores", t, motivo)
        return False

    def _da_chapa_de_no(self, v: lm.Verificacao) -> bool:
        return any(v.elemento.startswith(n.nome) for n in self.p.nos)

    def _reforcar(self, nome: str, motivo: str) -> bool:
        """A alma recortada que cede ganha uma chapa de cada lado, na chapa de topo; se já tem, elas entram mais na viga (D-4048)."""
        p = self.p
        if not lt.pode_reforcar(p) or nome.replace(lt.OUTRO, "") != f"{p.viga.nome} alma":
            return False
        if self.feitos & {"reforco", "reforco_comprimento"}:
            return True
        if p.reforco > 0:
            q = replace(p, reforco_comprimento=p.reforco_comprimento + MAIS_REFORCO)
            return q.reforco_comprimento <= ATE_REFORCO + 0.05 and self._cabe(q) and self._por("reforco_comprimento", q.reforco_comprimento, motivo)
        q = lt.com_reforco(p)
        if not self._cabe(q):
            return False
        if q.solda_alma > p.solda_alma:
            self._por("solda_alma", q.solda_alma, "cordão das chapas da alma")
        return self._por("reforco", q.reforco, motivo)

    @staticmethod
    def _que_mais_deforma(r: lm.Resultado) -> str:
        """A peça, no caso que para primeiro."""
        c = min(r.casos, key=lambda c: c.fator)
        return r.ligacao.pecas[r.peca_do_elemento[int(np.argmax(c.deformacao))]].nome

    def _sem_saida(self, presos: list[lm.Verificacao], r: lm.Resultado) -> str:
        c = min(r.casos, key=lambda c: c.fator)
        presos = [v for v in presos if not v.conferencia.ok]
        if c.fator >= 1 and not presos:
            presos = [v for v in r.verificacoes if not v.conferencia.ok]
        if c.fator < 1 or not presos:                       # a análise parou: quem explica é a peça que mais deforma
            peca = r.ligacao.peca(self._que_mais_deforma(r))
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
        if self._da_chapa_de_no(v):
            fim = DOS_CRITERIOS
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
        a, b = _ler(antes, campo), _ler(depois, campo)
        if campo == "diagonais":
            for x, y in zip(a, b):
                lista += [Mudanca(f"{nome} da barra «{x.barra.nome}»", _mm(getattr(x.redonda, q)), _mm(getattr(y.redonda, q)), motivo)
                          for q, nome in (("t", "Chapa de ponta"), ("solda", "Garganta da solda no rasgo"), ("solda_comprimento", "Solda no rasgo")) if x.redonda and getattr(x.redonda, q) != getattr(y.redonda, q)]
        elif campo in ("furos", "contra.furos", "furos_mesa"):
            o_que = "Parafusos das diagonais" if campo == "contra.furos" else "Chumbadores" if antes.tipo == lt.BASE else "Parafusos" if antes.tipo != lt.CANTO else \
                "Parafusos da chapa de nó" if campo == "furos_mesa" else "Parafusos da chapa de topo"
            if (a.d, a.classe) != (b.d, b.classe):
                lista.append(Mudanca(o_que, f"{bitola(a.d)} {a.classe}", f"{bitola(b.d)} {b.classe}", motivo))
            if len(b.posicoes) != len(a.posicoes):
                lista.append(Mudanca("Quantidade de parafusos", str(len(a.posicoes)), f"{len(b.posicoes)}, com fila abaixo da mesa de baixo", motivo))
            elif a.posicoes != b.posicoes and antes.tipo not in (lt.CHAPAS_DE_MESA, lt.ASSENTO):      # nesta, os furos só acompanham a folga
                lista.append(Mudanca(f"{o_que}, do eixo", _afastamento(a.posicoes), _afastamento(b.posicoes), "distâncias mínimas do diâmetro maior"))
        elif campo == "cortante":
            lista.append(Mudanca(NOMES[campo], bp.CORTANTE[a], bp.CORTANTE[b], motivo))
        elif abs(a - b) > 1e-6:
            k = RAIZ2 if campo in SOLDAS else 1.0
            nome = _nome(antes, campo)
            lista.append(Mudanca(nome, _mm(k * a) if a else "sem", _mm(k * b), motivo))
    return lista


def _nome(p: lt.Parametros, campo: str) -> str:
    if p.emenda is not None:
        qual = p.emenda.barra if p.tipo == lt.EMENDA_L else "divisoria" if p.emenda.divisoria else p.emenda.como
        if nome := DAS_EMENDAS.get(qual, {}).get(campo):
            return nome
    if campo == "t_chapa":
        if p.emenda is not None:
            return "Chapa da emenda" if p.tipo == lt.EMENDA_L else CHAPA[lt.EMENDA_TALAS] if p.emenda.como == le.TALAS else "Chapas de topo"
        if p.tipo == lt.ASSENTO:
            return ass.ASSENTO if p.assento.como == ass.CANTONEIRA else ass.CHAPA_DO_ASSENTO
        return {lt.NO_TOPO: ass.TAMPA, lt.NA_MESA_DA_VIGA: ass.CALCO}.get(p.apoio) or CHAPA.get(p.tipo, "Chapa de topo")
    if campo in ("na_viga.t", "na_viga.solda"):
        comp = p.na_viga.como == tv.COMPENSADA
        return ("Chapas de compensação" if comp else tv.CHAPA_FRONTAL) if campo == "na_viga.t" else f"Perna da solda d{'as chapas de compensação' if comp else 'a nervura da chapa frontal'}"
    if ass.com_chapas(p) and campo in ("solda_mesa", "solda_alma", "assento.nervura"):
        return {"solda_mesa": "Perna da solda das mesas e da tampa", "solda_alma": "Perna da solda das almas e das nervuras", "assento.nervura": ass.NERVURA_DO_PE}[campo]
    if p.assento is not None:                                # as mesmas soldas têm outro lugar nestas ligações
        novo = {"solda_mesa": "Perna da solda da tampa nas mesas" if p.tipo == lt.SOBRE else "Perna da solda do assento no pilar",
                "solda_alma": "Perna da solda da alma e dos enrijecedores" if p.tipo == lt.SOBRE else "Perna da solda das nervuras, da trava e dos enrijecedores",
                "enrijecedores": "Enrijecedores da viga de apoio" if p.apoio == lt.NA_MESA_DA_VIGA else NOMES["enrijecedores"]}.get(campo)
        return novo or NOMES[campo]
    return lt.CHAPA_DE_NO if campo == "t_tala" and p.tipo == lt.CANTO else NOMES[campo]


def _afastamento(posicoes) -> str:
    x, y = (max(abs(q[k]) for q in posicoes) for k in (0, 1))
    return f"{x:g} × {y:g} mm".replace(".", ",")
