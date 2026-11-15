"""P.6c8b: flexão, cortante, fissuração e ancoragem do muro lançado no modelo, e o arranjo das armaduras, pelo motor do
MuroCalc (`motor.armadura_auto_muro.aplicar` e `motor.dimensionamento.dimensionar_trecho`). Sem Qt; kN, m, MPa.

Fluxo (D-270: a armadura sai do dimensionamento, não do modelador):
1. em cada etapa construtiva, o trecho da estabilidade (`estabilidade.trecho_do_muro`, com a mesma hipótese de
   drenagem, D-279) recebe os materiais do Estructo e as cinco posições automáticas; o pré-dimensionamento do app
   (`aplicar`, item 8.59 dele: menor peso com homogeneização) escolhe Ø e espaçamento de cada posição;
2. a envoltória das etapas: em cada posição, o arranjo de maior área por metro (empate: o da etapa mais adiantada);
3. com a envoltória, `dimensionar_trecho` em cada etapa dá as verificações (flexão, cortante, fissuração, x/d,
   mínimos, detalhamento e ancoragem do fuste na base), e o resultado vira o `modelo.muros.ArranjoMuro`.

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
           "distribuicao": "distribuição"}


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
    livre = cobrimento_nominal(edificio.caa, "viga/pilar", edificio.norma,
                               controle_rigoroso=edificio.controle_rigoroso).valor / 1000.0
    return dict(fck=fck, fyk=FYK_PADRAO, exposure_class=edificio.caa, cover_soil=solo,
                cover_free=livre, gamma_c=es._criterio(projeto, edificio, muro, "gama_c"),
                gamma_s=es._criterio(projeto, edificio, muro, "gama_s"))


def _mm(phi: float) -> str:
    """Ø em mm como na prancha: 6,3 e 10 (sem ",0")."""
    return f"{float(phi):g}".replace(".", ",")


def _area(barra: dict) -> float:
    return area_por_metro(barra["diameter"], barra["spacing"])


def _envoltoria(arranjos: list[dict]) -> dict:
    """Em cada posição, o arranjo de maior área por metro; empate: o da etapa mais adiantada (a última)."""
    out = {}
    for pos in REINFORCEMENT_POSITIONS:
        out[pos] = dict(max(reversed(arranjos), key=lambda r: _area(r[pos]))[pos])
    return out


def _arranjo_do_modelo(r: dict):
    from estructo.modelo import muros as mu
    kw = {campo: mu.BarrasMuro(float(r[pos]["diameter"]), float(r[pos]["spacing"])) for pos, campo in POSICOES.items()}
    dente = r.get("key")
    return mu.ArranjoMuro(**kw, dente=mu.BarrasMuro(float(dente["diameter"]), float(dente["spacing"]))
                          if dente else None)


def _bitolas_do_escritorio(projeto) -> tuple[float, ...]:
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", None) or []
    return tuple(float(b) for b in cr.valor_efetivo("bitolas_disponiveis", crit, "").valor)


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
            s["armadura_auto"] = {p: True for p in REINFORCEMENT_POSITIONS} | {"bloco_estribo": False}
            with pd.bitolas_permitidas(disponiveis):
                q, rel = aam.aplicar(dict(segments=[s]))
            sem_opcao.update(POSICOES.get(p, p) for _i, p in rel["sem_opcao"])
            trechos.append((etapa, s))
            arranjos.append(q["segments"][0]["reinforcement"])
        env = _envoltoria(arranjos)
        saida = []
        for etapa, s in trechos:
            s["reinforcement"].update({p: dict(env[p]) for p in REINFORCEMENT_POSITIONS})
            s["armadura_auto"] = {p: False for p in s["armadura_auto"]}
            r = md.dimensionar_trecho(s)
            saida.append(EtapaDimensionada(etapa.nome, tuple(r["checks"]), r["estado"], tuple(r.get("avisos", ())), s))
    except ValueError as erro:
        return ResultadoDimensionamento(erro=str(erro))
    avisos = tuple(f"{ROTULOS.get(p, p)}: nenhuma bitola disponível atende; ficou a maior (ver as verificações)"
                   for p in sorted(sem_opcao))
    avisos += tuple(f"{ROTULOS[POSICOES[p]]}: Ø {_mm(env[p]['diameter'])} mm fora das bitolas disponíveis do "
                   "escritório"
                   for p in REINFORCEMENT_POSITIONS if env[p]["diameter"] not in disponiveis)
    return ResultadoDimensionamento(_arranjo_do_modelo(env), tuple(saida), avisos,
                                    hipoteses=es.hipoteses(muro, drenagem_eficaz)
                                    + ((es.CARGAS_TOPO,) if cargas_topo else ()))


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
    etapa_dim = EtapaDimensionada(ETAPA_GLOBAL, tuple(r["checks"]), r["estado"], tuple(r.get("avisos", ())), s)
    return ResultadoDimensionamento(_arranjo_do_modelo(env), (etapa_dim,), avisos,
                                    hipoteses=tuple(h for h in es.hipoteses(muro, drenagem_eficaz)
                                                    if not h.startswith("muro isolado")) + (ig.HIPOTESE,))
