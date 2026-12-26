"""P.6c8b: flexão, cortante, fissuração e ancoragem do muro lançado no modelo, e o arranjo das armaduras, pelo motor do
MuroCalc (`motor.armadura_auto_muro.aplicar` e `motor.dimensionamento.dimensionar_trecho`). Sem Qt; kN, m, MPa.

Fluxo (D-270: a armadura sai do dimensionamento, não do modelador):
1. em cada etapa construtiva, o trecho da estabilidade (`estabilidade.trecho_do_muro`, com a mesma hipótese de
   drenagem, D-279) recebe os materiais do Estructo e as cinco posições automáticas; o pré-dimensionamento do app
   (`aplicar`, item 8.59 dele: menor peso com homogeneização) escolhe Ø e espaçamento de cada posição;
2. a envoltória das etapas: em cada posição, o arranjo de maior área por metro (empate: o da etapa mais adiantada);
3. com a envoltória, `dimensionar_trecho` em cada etapa dá as verificações (flexão, cortante, fissuração, x/d,
   mínimos, detalhamento e ancoragem do fuste na base), e o resultado vira o `modelo.muros.ArranjoMuro`. O estribo do
   dente, que o app deixa para o usuário informar, sai de `estribo_do_dente`.

Materiais: fck do muro ou o das fundações do edifício; CA-50 (fyk = 500 MPa, como o app, item 8.61 dele); γc e γs
dos critérios; CAA do edifício; cobrimento na face do solo o do muro, senão o maior entre o do edifício em contato
com o solo (`modelo.blocos.cobrimento_do_bloco`, NBR 6118, tabela 7.2) e 45 mm (tabela 7.2, nota das peças junto aos
elementos de fundação, `durabilidade_6118.COBRIMENTO_MINIMO_PILAR_FUNDACAO`; o padrão do app, item 8.61 dele, decisão
do Eng. Rodrigo de 03/11/2026); na face livre o da tabela 7.2 para viga/pilar pela CAA
(o mesmo critério do `new_materials` do app: 30 mm na CAA II). Emenda do fuste: a do app (contínua até a base).

Bitolas: as candidatas do app (`predimensionamento.BITOLAS_PRINCIPAL` e `..._SECUNDARIA`, 6,3 a 25 mm) restritas às
`bitolas_disponiveis` do escritório (`predimensionamento.bitolas_permitidas`); posição sem nenhuma candidata que atenda
(o `sem_opcao` do app) e Ø fora da lista viram aviso.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros.motor import armadura_auto_muro as aam
from estructo.fundacoes.muros.motor import bloco_estacas as be
from estructo.fundacoes.muros.motor import dimensionamento as md
from estructo.fundacoes.muros.motor import predimensionamento as pd
from estructo.fundacoes.muros.motor import trecho as mt
from estructo.fundacoes.muros.motor.armadura import area_por_metro
from estructo.fundacoes.muros.motor.trecho import REINFORCEMENT_POSITIONS

ATENDE, NAO_ATENDE, NAO_VERIFICADO = es.ATENDE, es.NAO_ATENDE, es.NAO_VERIFICADO
FYK_PADRAO = 500.0                       # MPa, CA-50 (o app fixa o CA-50, item 8.61 dele)
POSICOES = dict(stem_soil="fuste_aterro", stem_free="fuste_livre", base_top="base_superior",
                base_bottom="base_inferior", distribution="distribuicao")
ROTULOS = {"fuste_aterro": "fuste, face do aterro", "fuste_livre": "fuste, face livre",       # P.6c8d1: avisos
           "base_superior": "base, face superior", "base_inferior": "base, face inferior",
           "distribuicao": "distribuição", "dente": "dente"}


@dataclass(frozen=True)
class EtapaDimensionada:
    etapa: str
    checks: tuple                  # os checks do motor (dict: elemento, verificacao, estado, valor, limite, memoria…)
    estado: str
    avisos: tuple[str, ...] = ()
    trecho: dict = field(repr=False, compare=False, default_factory=dict)


@dataclass(frozen=True)
class ResultadoDimensionamento:
    arranjo: object | None = None                  # `modelo.muros.ArranjoMuro` (envoltória das etapas)
    etapas: tuple[EtapaDimensionada, ...] = ()
    avisos: tuple[str, ...] = ()
    erro: str | None = None
    hipoteses: tuple[str, ...] = es.HIPOTESES

    @property
    def estado(self) -> str:
        if self.erro is not None:
            return NAO_VERIFICADO
        return es.me.pior_estado(e.estado for e in self.etapas)


def _materiais(edificio, muro, projeto) -> dict:
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.normas.durabilidade_6118 import COBRIMENTO_MINIMO_PILAR_FUNDACAO, cobrimento_nominal
    solo = (float(muro.cobrimento) if muro.cobrimento is not None
            else max(cobrimento_do_bloco(edificio, muro), COBRIMENTO_MINIMO_PILAR_FUNDACAO / 1000.0))
    fck = float(muro.fck) if muro.fck is not None else float(edificio.fck_fundacoes)
    livre = cobrimento_nominal(edificio.caa_projeto, "viga/pilar", edificio.norma,
                               controle_rigoroso=edificio.controle_rigoroso).valor / 1000.0
    return dict(fck=fck, fyk=FYK_PADRAO, exposure_class=edificio.caa_projeto, cover_soil=solo,
                cover_free=livre, gamma_c=es._criterio(projeto, edificio, muro, "gama_c"),
                gamma_s=es._criterio(projeto, edificio, muro, "gama_s"))


def _mm(phi: float) -> str:
    """Ø em mm como na prancha: 6,3 e 10 (sem ",0")."""
    return f"{float(phi):g}".replace(".", ",")


def _area(barra: dict) -> float:
    return area_por_metro(barra["diameter"], barra["spacing"])


def _envoltoria(arranjos: list[dict]) -> dict:
    """Em cada posição, o arranjo de maior área por metro; empate: o da etapa mais adiantada (a última). Com estacas
    (P.6c10), também o estribo do bloco."""
    out = {}
    for pos in REINFORCEMENT_POSITIONS + tuple(p for p in ("bloco_estribo",) if all(r.get(p) for r in arranjos)):
        out[pos] = dict(max(reversed(arranjos), key=lambda r: _area(r[pos]))[pos])
    return out


BITOLAS_ESTRIBO_DENTE = (6.3, 8.0, 10.0, 12.5, 16.0)


def estribo_do_dente(trechos: list[dict], disponiveis=()) -> tuple[dict | None, bool]:
    """(Ø e s do estribo fechado do dente, atende): a menor área por metro que atende à «Flexão do dente» do motor em todas
    as etapas (console sob o passivo, D-35 do MuroCalc), com os limites de laje das outras posições (Ø ≤ largura/8 e
    s ≤ mín(20 cm; 2·largura), NBR 6118:2023, 20.1) e as bitolas do escritório. O mesmo espaçamento do U de baixo, com
    o qual o estribo intercala, vale até 10 % de área a mais (a folga de homogeneização da D-192 do MuroCalc). Primeiro as
    bitolas em que o ramo ancora na altura da base (9.4.2.5, α = 0,7 com cobrimento ≥ 3Ø); sem nenhuma, todas. Nada
    atende: a de maior área. Sem dente: (None, True)."""
    key = trechos[0]["section"].get("key") or {}
    if not key.get("enabled"):
        return None, True
    from estructo.fundacoes.muros.motor import ancoragem as an
    largura = float(key["width"])
    with pd.bitolas_permitidas(disponiveis or BITOLAS_ESTRIBO_DENTE):
        cands = pd.candidatos_barra(largura, BITOLAS_ESTRIBO_DENTE, min(md.S_MAX_PRINCIPAL, 2.0 * largura))
    if not cands:
        return None, False

    def ancora(phi_mm: float, s: dict) -> bool:
        m, r = s["materials"], s["reinforcement"]
        phi = phi_mm / 1000.0
        reto = (float(s["section"]["base_height"]) - m["cover_soil"]
                - (r["base_top"]["diameter"] + r["distribution"]["diameter"]) / 1000.0 - phi
                - an.pino_estribo(phi_mm, m["fyk"]) / 2.0)
        lb = an.lb_basico(phi_mm, m["fck"], m["fyk"], m["gamma_c"], m["gamma_s"])
        return an.lb_necessario(lb, phi_mm, an.alfa_gancho(m["cover_soil"], phi_mm)) <= reto + 1e-9

    def atende(c: dict) -> bool:
        for s in trechos:
            checks: list = []
            md._dente(dict(s, reinforcement=dict(s["reinforcement"], key=c)), checks, [])
            if any(k["verificacao"] == "Flexão do dente" and k["estado"] != ATENDE for k in checks):
                return False
        return True

    s_base = float(trechos[0]["reinforcement"]["base_bottom"]["spacing"])
    cands = [dict(diameter=c["diameter"], spacing=c["spacing"]) for c in cands]
    ancoradas = {b for b in BITOLAS_ESTRIBO_DENTE if all(ancora(b, s) for s in trechos)}
    bons = [c for c in cands if atende(c)]
    if not bons:
        return max(cands, key=_area), False
    return min([c for c in bons if c["diameter"] in ancoradas] or bons,
               key=lambda c: (_area(c) * (1.0 if abs(c["spacing"] - s_base) < 1e-9 else 1.10), c["diameter"])), True


def _aviso_do_dente(ok: bool) -> tuple[str, ...]:
    return () if ok else ("dente: nenhuma bitola disponível atende; ficou a maior (ver as verificações)",)


def _arranjo_do_modelo(r: dict, bloco: dict | None = None):
    from estructo.modelo import muros as mu
    kw = {campo: mu.BarrasMuro(float(r[pos]["diameter"]), float(r[pos]["spacing"])) for pos, campo in POSICOES.items()}
    dente = r.get("key")
    extra = {}
    if bloco is not None:                  # P.6c10: bloco sobre estacas (`arranjo_do_bloco`)
        extra = dict(estribo_bloco=mu.BarrasMuro(float(bloco["estribo"][0]), float(bloco["estribo"][1])),
                     feixe_estaca=int(bloco["n"]))
        if bloco.get("corrida"):
            extra["corrida_bloco"] = mu.BarrasMuro(*bloco["corrida"])
    return mu.ArranjoMuro(**kw, dente=mu.BarrasMuro(float(dente["diameter"]), float(dente["spacing"]))
                          if dente else None, **extra)


# ------------------------------------------------------------------------------- bloco sobre estacas (P.6c10)

BITOLAS_ESTRIBO_BLOCO = (6.3, 8.0, 10.0, 12.5)   # `armadura_auto_muro.BITOLAS_ESTRIBO` do app (sem o Ø5, CA-60)
PASSO_ESTRIBO = 0.025                            # m: espaçamento múltiplo de 2,5 cm
ESP_MIN_ESTRIBO = 0.10                           # m: `bloco_estacas.ESP_MIN_PRATICO` do app (item 8.67, D-199)


def _a1(phi_mm: float) -> float:
    import math
    return math.pi * (phi_mm / 1000.0) ** 2 / 4.0


def arranjo_do_bloco(dims: list[dict], s_estacas: float, phi_inf: float, phi_sup: float,
                     estribo: tuple[float, float], disponiveis=()) -> dict:
    """Arranjo do bloco no formato do escritório (Eng. Rodrigo, 17/11/2026): os U de baixo e de cima só sobre as
    estacas (feixe de n barras) e, entre um conjunto de estacas e outro, o estribo fechado. `dims`: os resultados de
    `motor.dimensionamento.dimensionar_trecho` das etapas.

    - Feixe (regra do `detalhamento._plano_feixe` do MuroCalc, item 6.3b, D-57; NBR 6118:2023, 22.7.4.1.1): em cada
      face, n = ⌈As,calc·s/As1⌉ ≥ 1, com As,calc o tirante (bloco rígido) ou a flexão (flexível) da face, sem o piso
      de As,mín, o maior dos consoles e das etapas, e s o espaçamento das estacas. O n do arranjo é o maior das duas
      faces (os U de baixo e de cima com o mesmo número de barras, como no desenho do escritório; a favor da
      segurança na face menos solicitada).
    - Entre as faixas (o mesmo detalhamento do app, item 8.67/8.71, D-199): bloco rígido, 1/5 do tirante por metro
      (22.7.4.1.3); flexível, a As,mín de laje das faces. No arranjo do escritório quem dá essa armadura são os ramos
      horizontais do estribo (um por face): As1,e/s_e ≥ As,malha. O estribo do cortante (`estribo`, Ø e s do
      pré-dimensionamento do app) só desce o espaçamento (múltiplo de 2,5 cm, ≥ 10 cm) ou sobe a bitola até atender.
    Devolve {n, estribo: (Ø, s), n_inf, n_sup, as_malha, rigido}."""
    import math
    calc = {"inferior": 0.0, "superior": 0.0}
    malha, rigido = 0.0, False
    for r in dims:
        el = r.get("elementos") or {}
        rig = bool(((el.get("bloco") or {}).get("classificacao") or {}).get("rigido"))
        rigido = rigido or rig
        faces = [f for c in ("ponta", "talão") for f in ((el.get(c) or {}).get("faces") or {}).items()]
        for face, f in faces:
            calc[face] = max(calc[face], float(f.get("As_calc") or 0.0))
        if rig:
            malha = max(malha, max((float(f.get("As_calc") or 0.0) for _k, f in faces), default=0.0) / 5.0)
        else:
            malha = max(malha, max((float(f.get("As_min") or 0.0) for _k, f in faces), default=0.0))
    n_inf = max(1, math.ceil(calc["inferior"] * s_estacas / _a1(phi_inf) - 1e-9))
    n_sup = max(1, math.ceil(calc["superior"] * s_estacas / _a1(phi_sup) - 1e-9))
    phi_e, s_e = float(estribo[0]), float(estribo[1])
    if malha > 0.0 and _a1(phi_e) / s_e < malha - 1e-12:
        cands = [b for b in BITOLAS_ESTRIBO_BLOCO if b >= phi_e - 1e-9 and (not disponiveis or b in disponiveis)]
        for b in cands or [phi_e]:
            s_max = math.floor(_a1(b) / malha / PASSO_ESTRIBO + 1e-9) * PASSO_ESTRIBO
            if s_max >= ESP_MIN_ESTRIBO - 1e-9:
                phi_e, s_e = b, min(s_e, s_max)
                break
        else:
            phi_e, s_e = (cands or [phi_e])[-1], ESP_MIN_ESTRIBO
    return dict(n=max(n_inf, n_sup), n_inf=n_inf, n_sup=n_sup, estribo=(phi_e, s_e), as_malha=malha, rigido=rigido)


PASSO_CORRIDA = 0.01                             # m: espaçamento das corridas em cm inteiro, para baixo


def corrida_do_bloco(dims: list[dict]) -> tuple[float, float] | None:
    """(Ø, s) das barras corridas da base do bloco, iguais nas duas faces e nas duas linhas de estacas: a viga
    longitudinal do motor (`bloco_estacas`, D-57) não conta a distribuição da base e pede, na faixa de cada linha, barras
    próprias por face. O maior Ø das linhas e etapas e o menor espaçamento (cm inteiro) que dá, em todas, a área por metro
    da corrida adotada no motor (a do momento e a do ρ1 do cortante). None sem viga longitudinal calculada."""
    import math
    linhas = [v for r in dims for v in ((r.get("elementos") or {}).get("bloco") or {}).get("longitudinal", ())
              if v.get("n_barras_corrida")]
    if not linhas:
        return None
    phi = max(float(v["phi_corrida"]) for v in linhas)
    area = max(_a1(float(v["phi_corrida"])) / v["passo_corrida"] if v.get("passo_corrida")
               else float(v["As_fornecida_total"]) / float(v["b"]) for v in linhas)
    s = math.floor(_a1(phi) / area / PASSO_CORRIDA + 1e-9) * PASSO_CORRIDA
    return phi, min(max(round(s, 3), PASSO_CORRIDA), be.S_MAX_CORRIDA)


def _bitolas_do_escritorio(projeto) -> tuple[float, ...]:
    from estructo.desenho import ferros
    return ferros.bitolas_disponiveis(projeto, "")


ETAPA_GLOBAL = "Modelo global (envoltória das etapas)"


def dimensionar_muro(edificio, muro, projeto=None, drenagem_eficaz: bool | None = None,
                     esforcos_globais: dict | None = None, cargas_topo=None) -> ResultadoDimensionamento:
    """Arranjo (envoltória das etapas) e verificações estruturais do muro em cada etapa; erro de dado no
    `ResultadoDimensionamento.erro`, sem exceção. `esforcos_globais` ({nome do motor: listas}, de
    `integrado.esforcos_globais_do_muro`): o muro integrado, com os esforços do modelo global (P.6c9b). `cargas_topo`:
    as peças apoiadas no topo do muro não integrado (P.6c9c, `cargas_topo.para_o_motor`), só na última etapa."""
    from estructo.modelo import muros as mu
    if esforcos_globais is not None:
        return _dimensionar_integrado(edificio, muro, projeto, drenagem_eficaz, esforcos_globais)
    disponiveis = _bitolas_do_escritorio(projeto)
    try:
        mat = _materiais(edificio, muro, projeto)
        trechos, arranjos, sem_opcao = [], [], set()
        etapas = mu.etapas_efetivas(edificio, muro)
        for i, etapa in enumerate(etapas):
            s = es.trecho_do_muro(edificio, muro, etapa, projeto, drenagem_eficaz,
                                  cargas_topo if i == len(etapas) - 1 else None)
            s["materials"].update(mat)
            mt.validar_trecho(s)              # materiais do Estructo nas regras do app (domínio, tabelas 7.1 e 7.2)
            estacas = s["foundation"]["type"] == "piles"
            s["armadura_auto"] = {p: True for p in REINFORCEMENT_POSITIONS} | {"bloco_estribo": estacas}
            with pd.bitolas_permitidas(disponiveis), be.corridas_enxutas(disponiveis):
                q, rel = aam.aplicar(dict(segments=[s]))
            sem_opcao.update(POSICOES.get(p, p) for _i, p in rel["sem_opcao"])
            trechos.append((etapa, s))
            arranjos.append(q["segments"][0]["reinforcement"])
        env = _envoltoria(arranjos)
        saida, dims = [], []
        for _etapa, s in trechos:
            s["reinforcement"].update({p: dict(v) for p, v in env.items()})
        dente, dente_ok = estribo_do_dente([s for _e, s in trechos], disponiveis)
        if dente is not None:
            env["key"] = dente
        for etapa, s in trechos:
            s["reinforcement"]["key"] = dente
            s["armadura_auto"] = {p: False for p in s["armadura_auto"]}
            with be.corridas_enxutas(disponiveis):
                r = md.dimensionar_trecho(s)
            dims.append(r)
            saida.append(EtapaDimensionada(etapa.nome, tuple(r["checks"]), r["estado"], tuple(r.get("avisos", ())), s))
        bloco = None
        if "bloco_estribo" in env:
            bloco = arranjo_do_bloco(dims, float(muro.estacas.espacamento), env["base_bottom"]["diameter"],
                                     env["base_top"]["diameter"],
                                     (env["bloco_estribo"]["diameter"], env["bloco_estribo"]["spacing"]), disponiveis)
            bloco["corrida"] = corrida_do_bloco(dims)
    except ValueError as erro:
        return ResultadoDimensionamento(erro=str(erro))
    avisos = tuple(f"{ROTULOS.get(p, p)}: nenhuma bitola disponível atende; ficou a maior (ver as verificações)"
                   for p in sorted(sem_opcao))
    avisos += tuple(f"{ROTULOS[POSICOES[p]]}: Ø {_mm(env[p]['diameter'])} mm fora das bitolas disponíveis do "
                   "escritório"
                   for p in REINFORCEMENT_POSITIONS if env[p]["diameter"] not in disponiveis)
    avisos += _aviso_do_dente(dente_ok)
    hip = es.hipoteses(muro, drenagem_eficaz) + ((es.CARGAS_TOPO,) if cargas_topo else ())
    if bloco is not None:
        hip += (HIPOTESE_BLOCO,)
        if env["bloco_estribo"].get("ramos", 2) > 2:
            avisos += (f"estribo do bloco: o cortante pede {env['bloco_estribo']['ramos']} ramos; o desenho só tem o "
                       "estribo de 2 ramos (ver as verificações)",)
    return ResultadoDimensionamento(_arranjo_do_modelo(env, bloco), tuple(saida), avisos, hipoteses=hip)


HIPOTESE_BLOCO = ("bloco sobre estacas no arranjo do escritório: U de baixo e de cima só sobre as estacas (feixe de n "
                  "barras pelo tirante/flexão da face, n = ⌈As,calc·s/As1⌉) e, entre os conjuntos de estacas, o estribo "
                  "fechado, cujos ramos horizontais dão a armadura entre as faixas (1/5 do tirante no bloco rígido, "
                  "As,mín no flexível); ao longo do muro, as corridas da viga longitudinal sobre as estacas; as verificações do motor são as do MuroCalc com a malha uniforme da base")


def _dimensionar_integrado(edificio, muro, projeto, drenagem_eficaz, porcomb) -> ResultadoDimensionamento:
    """P.6c9b: o muro integrado (D-270) com os esforços do modelo global no lugar dos do console isolado, na seção da
    obra pronta (a última etapa): a armadura automática e as verificações do motor rodam dentro de
    `motor.dimensionamento.esforcos_externos`, que entrega a envoltória do global e das etapas
    (`integrado.esforcos_do_trecho`, refeita a cada Ø, porque o d muda). Uma "etapa" só, a envoltória."""
    from estructo.fundacoes.muros import integrado as ig
    from estructo.modelo import muros as mu
    disponiveis = _bitolas_do_escritorio(projeto)
    try:
        mat = _materiais(edificio, muro, projeto)
        etapa = mu.etapas_efetivas(edificio, muro)[-1]
        s = es.trecho_do_muro(edificio, muro, etapa, projeto, drenagem_eficaz)
        s["materials"].update(mat)
        mt.validar_trecho(s)
        s["armadura_auto"] = {p: True for p in REINFORCEMENT_POSITIONS} | {"bloco_estribo": False}
        with md.esforcos_externos(lambda seg: ig.esforcos_do_trecho(seg, porcomb)):
            with pd.bitolas_permitidas(disponiveis):
                q, rel = aam.aplicar(dict(segments=[s]))
            env = {p: dict(q["segments"][0]["reinforcement"][p]) for p in REINFORCEMENT_POSITIONS}
            s["reinforcement"].update(env)
            dente, dente_ok = estribo_do_dente([s], disponiveis)
            if dente is not None:
                env["key"] = s["reinforcement"]["key"] = dente
            s["armadura_auto"] = {p: False for p in s["armadura_auto"]}
            r = md.dimensionar_trecho(s)
    except ValueError as erro:
        return ResultadoDimensionamento(erro=str(erro))
    sem_opcao = sorted(POSICOES.get(p, p) for _i, p in rel["sem_opcao"])
    avisos = tuple(f"{ROTULOS.get(p, p)}: nenhuma bitola disponível atende; ficou a maior (ver as verificações)"
                   for p in sem_opcao)
    avisos += tuple(f"{ROTULOS[POSICOES[p]]}: Ø {_mm(env[p]['diameter'])} mm fora das bitolas disponíveis do "
                   "escritório"
                   for p in REINFORCEMENT_POSITIONS if env[p]["diameter"] not in disponiveis)
    avisos += _aviso_do_dente(dente_ok)
    etapa_dim = EtapaDimensionada(ETAPA_GLOBAL, tuple(r["checks"]), r["estado"], tuple(r.get("avisos", ())), s)
    return ResultadoDimensionamento(_arranjo_do_modelo(env), (etapa_dim,), avisos,
                                    hipoteses=es.hipoteses_do_integrado(muro, drenagem_eficaz) + (ig.HIPOTESE,))
