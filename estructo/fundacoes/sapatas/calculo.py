"""P.6i3d5a: cálculo completo da sapata lançada (de um pilar) por combinação: solo (P.6i3d1–d2), flexão e cortante
(P.6i3d3) e punção (P.6i3d4) nas combinações de cálculo, com a envoltória da armadura inferior. Sem Qt; kN, m, kPa.

Materiais: fck da sapata ou o das fundações do edifício; fyk da sapata ou 500 MPa (CA-50); cobrimento da sapata ou o do
edifício em contato com o solo (`modelo.blocos.cobrimento_do_bloco`). Bitola da malha inferior: `phi_mm` (padrão
10 mm, a do arranjo de partida do editor; o arranjo final sai com ela). ρ da punção = √(ρx·ρy) da armadura adotada na
combinação (SapataCalc).

Q.9g4: a associada (dois ou mais pilares) é calculada pelo motor do SapataCalc (`sapatas.motor`, ordem do Eng. Rodrigo
de 15/11/2026): flexão longitudinal e transversal com as faixas sob os pilares, armadura superior, cortante, punção
(com a conjunta), bielas, ancoragem e arranque. O solo continua o de `cargas.verificar_sapata`. O resultado fica em
`ResultadoSapata.motor` (projeto, análise, verificações estruturais e a envoltória para o detalhe).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import flexao as fx
from estructo.fundacoes.sapatas import puncao as pc

PHI_PADRAO = 10.0      # mm
ITENS_PUNCAO = ("Punção: contorno C", "Punção: contorno C′", "Punção: contorno C″",
                "Punção: busca do perímetro crítico a ≤ 2d (complementar EC2/fib)", "Punção conjunta (pilares próximos)")


@dataclass(frozen=True)
class ResultadoELU:
    combinacao: str
    flexao: fx.ResultadoFlexao | None
    puncao: pc.ResultadoPuncao | None
    motivo: str = ""             # sem contato (tração, resultante fora): sem flexão nem punção


@dataclass(frozen=True)
class ResultadoSapata:
    solo: tuple = ()                                   # sc.ResultadoSolo por combinação
    elu: tuple[ResultadoELU, ...] = ()
    armadura: dict = field(default_factory=dict)       # "x" e "y": (fx.Arranjo | None, combinação que governa)
    erro: str | None = None                            # cálculo não feito (base não retangular…)
    motor: dict | None = None                          # Q.9g4: associada pelo SapataCalc (ver `_calcular_associada`)

    def _junta(self, valores):
        valores = list(valores)
        if any(v is False for v in valores):
            return False
        if not valores or any(v is None for v in valores):
            return None
        return True

    @property
    def solo_atende(self) -> bool | None:
        # a pressão × σadm só se verifica nas características: nas de cálculo ela sai sem veredito e não conta
        return self._junta(v.atende for r in self.solo for i, v in enumerate(r.verificacoes)
                           if i == 0 or r.natureza == "característica")

    def _motor(self, itens) -> bool | None:
        return self._junta(a for _c, item, _e, a, _d, _f in self.motor["verificacoes"] if item in itens)

    @property
    def flexao_atende(self) -> bool | None:
        if self.motor is not None:
            return self._motor(("Flexão e armaduras", "Armadura superior (tração no topo)"))
        return self._junta(r.flexao.flexao_atende if r.flexao is not None else False for r in self.elu)

    @property
    def cortante_atende(self) -> bool | None:
        if self.motor is not None:
            return self._motor(("Cortante (uma direção)",))
        vs = [r.flexao.cortante_atende for r in self.elu if r.flexao is not None]
        if any(v is False for v in vs):
            return False
        return True if vs and all(v is True for v in vs) else None

    @property
    def puncao_atende(self) -> bool | None:
        if self.motor is not None:
            return self._motor(ITENS_PUNCAO)
        return self._junta(r.puncao.atende if r.puncao is not None else False for r in self.elu)


def materiais(edificio, sapata, kgf_tqs: bool = False) -> tuple[fx.Materiais, float]:
    """(materiais do cálculo, cobrimento). `kgf_tqs` (D-2430, critério `fundacoes_materiais_kgf_tqs`): fck e fyk de
    classe lidos em kgf/cm² como o TQS (C30 = 29,42 MPa, CA-50 = 490,3 MPa; `normas.materiais_6118`)."""
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.normas import materiais_6118 as pm6118
    fck = float(sapata.fck) if sapata.fck is not None else float(edificio.fck_fundacoes)
    fyk = float(sapata.fyk) if sapata.fyk is not None else 500.0
    if kgf_tqs:
        fck, fyk = pm6118.fck_kgf_tqs(fck), pm6118.fyk_kgf_tqs(fyk)
    return fx.Materiais(fck, fyk), cobrimento_do_bloco(edificio, sapata)


def kgf_tqs(flexao_tqs) -> bool:
    """D-2430: o 3º item das escolhas do TQS da sapata (`processamento.flexao_tqs` + `materiais_kgf_tqs`), se houver."""
    return len(flexao_tqs) > 2 and bool(flexao_tqs[2])


def calcular_sapata(edificio, pavimento_id: str, sapata, combinacoes, gama_c: float, gama_reaterro: float,
                    phi_mm: float = PHI_PADRAO, pelo_motor: bool = False, bitolas=None,
                    modelo_contato: str | None = None, phi_pilar_mm: float | None = None,
                    flexao_tqs: tuple[bool, bool] = (False, False)) -> ResultadoSapata:
    """`combinacoes`: `cargas.CombinacaoSapata` (esforços globais por pilar). `gama_c` e `gama_reaterro` (kN/m³) dos
    critérios. Erro de geometria: `ResultadoSapata.erro`, sem exceção. Associada: pelo motor do SapataCalc (Q.9g4).
    `pelo_motor`: a isolada também pelo motor do SapataCalc (Q.9g4b, fatia de sapatas de 19/11/2026: ordem do Eng.
    Rodrigo de 15/11/2026, a sapata usa o motor do SapataCalc); sem ele, a cadeia P.6i3d (calculadora).
    `modelo_contato` (critério `sapatas_modelo_contato`, `motor.MODELOS_CONTATO`; None = o automático): no motor, a
    flexível vai à placa sobre molas calibradas pela sondagem mais próxima.
    `phi_pilar_mm`: Ø das barras longitudinais do arranque (U.15j, do processamento dos pilares); None deixa o arranque
    NÃO VERIFICADO no motor. `flexao_tqs`: `motor.projeto` (D-2366), só no motor."""
    if len(sapata.pilares) > 1 or pelo_motor:
        # `bitolas`: as disponíveis do escritório (`ferros.bitolas_disponiveis`; otimização, item 6)
        from estructo.fundacoes.sapatas.sapatacalc import rules
        with rules.bitolas_permitidas(bitolas):
            return _calcular_associada(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro, phi_mm,
                                       modelo_contato, phi_pilar_mm, flexao_tqs)
    try:
        forma, caixa = fx.forma_e_pilar(edificio, pavimento_id, sapata)
        solo = sc.verificar_sapata(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro)
    except ValueError as erro:
        return ResultadoSapata(erro=str(erro))
    mat, cob = materiais(edificio, sapata, kgf_tqs(flexao_tqs))
    elus = []
    melhor = {"x": (None, ""), "y": (None, "")}
    for r in solo:
        if r.combinacao.finalidade != "ELU":
            continue
        nome = r.combinacao.nome
        if r.contato is None:
            elus.append(ResultadoELU(nome, None, None, r.motivo or "sem contato"))
            continue
        flex = fx.dimensionar(forma, caixa, r.contato, r.resultante.peso_proprio, mat, cob, phi_mm)
        acoes = sc.acoes_da_sapata(edificio, pavimento_id, sapata, r.combinacao.esforcos)
        e = acoes[0].esforcos if acoes else None
        taxas = []
        for s in flex.secoes:
            b = forma.L if s.eixo == "x" else forma.B
            taxas.append(s.arranjo.As / (b * s.d) if s.arranjo is not None and s.d > 0 else 0.0)
        rho = math.sqrt(max(taxas[0], 0.0) * max(taxas[1], 0.0))
        pun = (pc.verificar(forma, caixa, r.contato, r.resultante.peso_proprio, e.N, e.Mx, e.My, mat, cob, phi_mm,
                            rho, flex.rigida) if e is not None else None)
        elus.append(ResultadoELU(nome, flex, pun))
        for s in flex.secoes:
            atual = melhor[s.eixo][0]
            if s.arranjo is not None and (atual is None or s.arranjo.As > atual.As + 1e-12):
                melhor[s.eixo] = (s.arranjo, nome)
    return ResultadoSapata(tuple(solo), tuple(elus), melhor)


def _calcular_associada(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro, phi_mm,
                        modelo_contato=None, phi_pilar_mm=None, flexao_tqs=(False, False)):
    """Q.9g4: a associada pelo motor do SapataCalc; `armadura` fica vazia (o detalhe usa `motor["envoltoria"]`)."""
    from estructo.fundacoes.sapatas import motor as mt
    try:
        solo = sc.verificar_sapata(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro)
        projeto, analise, nomes = mt.calcular(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro,
                                              phi_mm, modelo_contato or mt.MODELOS_CONTATO[0], phi_pilar_mm,
                                              flexao_tqs)
    except ValueError as erro:
        return ResultadoSapata(erro=str(erro))
    elus = tuple(ResultadoELU(r["case"], None, None, str(r.get("error") or ""))
                 for r in analise.get("results") or [] if r.get("nature") == "De cálculo")
    motor = dict(projeto=projeto, analise=analise, nomes=nomes, verificacoes=mt.verificacoes_estruturais(analise),
                 modelo=str(analise.get("model") or ""), placa="Sapata flexível: placa sobre molas" in str(analise.get("model") or ""),
                 sem_molas=_sem_molas(projeto, analise), kv=_faixa_kv(analise),
                 envoltoria=mt.envoltoria(projeto, analise, nomes))
    return ResultadoSapata(tuple(solo), elus, _armadura_do_motor(motor["envoltoria"]), motor=motor)


def _faixa_kv(analise: dict) -> tuple[float, float] | None:
    """(kv mínimo, kv máximo) das molas da placa (kN/m³), nas combinações de cálculo; None fora da placa."""
    kvs = [k for r in analise.get("results") or [] if r.get("nature") == "De cálculo"
           for k in ((r.get("plate") or {}).get("kv") or [])]
    return (float(min(kvs)), float(max(kvs))) if kvs else None


def modelo_de_contato(r: ResultadoSapata) -> tuple[str, dict] | None:
    """Fatia «placa sobre molas»: ("placa", {furo, kv}) | ("rígida", {motivo}) | ("base rígida", {}) do resultado
    pelo motor (kv em kN/m³; a tela converte); None sem o motor."""
    if r.motor is None:
        return None
    if r.motor.get("placa"):
        return "placa", dict(furo=(r.motor["projeto"].get("boring") or {}).get("name", ""), kv=r.motor.get("kv"))
    if r.motor.get("sem_molas"):
        return "base rígida", dict(motivo=r.motor["sem_molas"])
    if "Sapata rígida" in (r.motor.get("modelo") or ""):
        return "rígida", {}
    return "base rígida", {}


def _sem_molas(projeto: dict, analise: dict) -> str | None:
    """Motivo (texto do Estructo) de a sapata flexível ter ficado na base rígida no automático; None se não ficou."""
    if "sem molas para a placa" not in str(analise.get("model") or ""):
        return None
    if projeto.get("boring") is None:
        return "nenhuma sondagem lançada no edifício"
    if projeto["footing"].get("depth") is None:
        return "a sapata não tem a cota de apoio Df"
    return f"a sondagem {projeto['boring'].get('name')} não dá E e ν das camadas abaixo de Df (correlações do NSPT)"


def _armadura_do_motor(env: dict) -> dict:
    """Revisão de 23/11/2026 (item 1 da fila de otimização): a malha inferior da envoltória do motor no formato de
    `ResultadoSapata.armadura` ("x"/"y": (malha com n, phi e s, combinação que governa)), para a janela «Calcular
    sapata» e a calculadora mostrarem o mesmo arranjo que vai ao detalhe. "x" = barras paralelas a x
    (`inferior_x`, convenção do SapataCalc em `aplicacoes.do_modelo`)."""
    malhas, governa = env.get("malhas") or {}, env.get("combinacoes") or {}
    return {eixo: (malhas[chave], governa.get(chave, ""))
            for eixo, chave in (("x", "inferior_x"), ("y", "inferior_y")) if chave in malhas}


@dataclass(frozen=True)
class Linha:
    """P.6i3d5b: uma linha do resumo do cálculo (a tela converte `valor` e `limite` pela `grandeza`; None = sem
    número). `atende` None: não verificado."""
    grupo: str
    combinacao: str
    item: str
    valor: float | None
    limite: float | None
    grandeza: str
    atende: bool | None
    fonte: str = ""


def linhas_do_resultado(r: ResultadoSapata) -> list[Linha]:
    """Resumo para a tela: solo por combinação (área comprimida, pressão), flexão por direção (M, As requerida e
    adotada), cortante (a pior seção) e punção (C e C′) por combinação ELU. Unidades internas."""
    saida = []
    for s in r.solo:
        for v in (s.verificacoes if s.natureza == "característica" else s.verificacoes[:1]):
            area = v.nome.lower().startswith("área")
            saida.append(Linha("Solo", s.combinacao.nome, v.nome, v.valor, v.limite,
                               "adimensional" if area else "pressao", v.atende, v.fonte or s.motivo))
    if r.motor is not None:
        for comb, item, estado, atende, detalhe, fonte in r.motor["verificacoes"]:
            grupo = ("Punção" if item.startswith("Punção") else "Cortante" if item.startswith("Cortante") else
                     "Flexão" if item in ("Flexão e armaduras", "Armadura superior (tração no topo)") else "ELU")
            saida.append(Linha(grupo, comb, item, None, None, "", atende, detalhe or estado))
        return saida
    for e in r.elu:
        f = e.flexao
        if f is None:
            saida.append(Linha("ELU", e.combinacao, "sem flexão nem punção", None, None, "", False, e.motivo))
            continue
        for s in f.secoes:
            saida.append(Linha("Flexão", e.combinacao, f"M em S1 ({s.eixo})", s.M, None, "momento", None,
                               "CEB-70"))
            ok = s.valida and s.armadura.ok and s.arranjo is not None and s.arranjo.ok
            saida.append(Linha("Flexão", e.combinacao, f"As ({s.eixo}): requerida × adotada", s.requerida,
                               s.arranjo.As if s.arranjo is not None else None, "area_secao",
                               ok if s.valida else None, "CEB-70; As,mín pela NBR 6118:2023, 17.3.5.2.1"))
        if f.cortes:
            c = max(f.cortes, key=lambda c: c.V / c.VRd1)
            saida.append(Linha("Cortante", e.combinacao, f"VSd × VRd1 ({c.eixo})", c.V, c.VRd1, "forca", c.atende,
                               "NBR 6118:2023, 19.4.1"))
        if e.puncao is not None:
            for k in (e.puncao.c, e.puncao.c1):
                if k is not None:
                    saida.append(Linha("Punção", e.combinacao, f"τSd × τRd (contorno {k.nome})", k.tau_sd, k.tau_rd,
                                       "pressao", k.atende, k.motivo or "NBR 6118:2023, 19.5"))
    return saida
