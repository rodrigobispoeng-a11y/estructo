"""BR.3: a estaca broca verificada pela reação, com a carga admissível pela sondagem (pedido do Eng. Rodrigo, 10/12/2026:
«a broca passa a ser verificada pela reação, com o FundaCalc»). Sem Qt; kN, m.

Só o tradutor: o cálculo é o do FundaCalc 1.0.1 trazido sem mudança (`fundacalc.calculo.calcular`, Aoki-Velloso,
Décourt-Quaresma e Teixeira compostos pelo critério do app, e a carga estrutural da NBR 6122:2022, tabela 4), com os
testes de oráculo dele em `tests/fundacalc`. Daqui sai:

- `capacidade`: a admissível da broca. O tipo é o critério `brocas_tipo` (escavada sem fluido). A sondagem é a lançada
  mais perto da broca em planta (D-750, `sondagens.mais_proxima`); as profundidades vêm das cotas: topo = boca do furo −
  fundo do baldrame (D-1401), ponta = boca − base da broca; topo acima da boca começa na boca (o trecho fora do solo
  não tem atrito). Sem sondagem no edifício, só a estrutural (aviso BR-02). Broca abaixo do comprimento mínimo do
  FundaCalc para o tipo (2 m na escavada sem fluido) é calculada assim mesmo e avisada (BR-03, D-1405).
- `verificar`: Nk (a maior reação de compressão na base da broca nas combinações características, como a dos blocos
  `blocos.processamento.reacao_caracteristica_maxima`) contra Padm = mín(geotécnica, estrutural) (D-1404).
- `processar`: as reações pelo pórtico resolvido (`analitico.combinacoes.acoes_na_fundacao`, 1ª ordem: as combinações
  características não têm a 2ª ordem global, D-374) e a verificação de cada broca.
- `avisos_de_brocas`: a lista da Central (origem «estacas broca»). Códigos estáveis:
  BR-01 erro: Nk acima da admissível; BR-02 aviso: sem sondagem, só a estrutural; BR-03 aviso: comprimento abaixo do
  mínimo do tipo; BR-04 erro: cálculo geotécnico recusado pelo FundaCalc (ponta abaixo do NA na escavada seca, ponta
  abaixo do furo etc.); BR-05 aviso: broca sem reação no pórtico.

A verificação é axial (D-1404): a broca é o apoio vertical do baldrame; o momento e a cortante da base do pórtico vêm do
vínculo do modelo e não entram. O detalhe continua com a armadura do FundaCalc para a Padm estrutural (BR.1), que
cobre qualquer Nk que passe aqui.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.fundacoes.estacas import broca as br
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm

ORIGEM = "estacas broca"
TOL = 1e-9


@dataclass
class VerificacaoBroca:
    pilar_id: str
    nome: str
    pavimento_id: str | None
    ponto: tuple[float, float]
    tipo: str
    diametro: float                       # m
    comprimento: float                    # m
    nk: float | None = None               # kN, maior compressão característica na base
    combinacao: str = ""
    padm_estrutural: float | None = None  # kN
    padm_geotecnica: float | None = None  # kN, None sem sondagem
    governante: str = ""
    sondagem: str | None = None
    distancia: float | None = None        # m, da broca ao furo em planta
    topo: float | None = None             # m, profundidade no furo
    ponta: float | None = None
    curta: bool = False                   # abaixo do comprimento mínimo do tipo (BR-03)
    erro: str | None = None               # cálculo recusado (BR-04)
    resultado: object = None              # calc.Resultado
    avisos: list[str] = field(default_factory=list)

    @property
    def padm(self) -> float | None:
        valores = [v for v in (self.padm_estrutural, self.padm_geotecnica) if v is not None]
        return min(valores) if valores and not self.erro else None

    @property
    def taxa(self) -> float | None:
        if self.nk is None or not self.padm:
            return None
        return max(self.nk, 0.0) / self.padm

    @property
    def atende(self) -> bool | None:
        if self.erro:
            return False
        t = self.taxa
        return None if t is None else t <= 1.0 + 1e-9


@dataclass
class ProcessamentoBrocas:
    brocas: dict[str, VerificacaoBroca]
    avisos: list[str] = field(default_factory=list)

    def ordenadas(self) -> list[VerificacaoBroca]:
        from estructo.desenho.montagem import chave_natural
        return sorted(self.brocas.values(), key=lambda v: chave_natural(v.nome))


def _tipo(edificio, pilar, criterios=()) -> str:
    return br._valor("brocas_tipo", criterios, edificio, pilar.id) or br.TIPO_PADRAO


def capacidade(edificio, pilar, criterios=(), par: pm.Parametros | None = None) -> VerificacaoBroca:
    """A admissível da broca (estrutural e, com sondagem, geotécnica). ValueError sem as plantas da broca."""
    from estructo.fundacoes.estacas import detalhe as de
    from estructo.modelo.sondagens import cota_da_boca, mais_proxima
    par = par or pm.Parametros()
    topo_z, base_z, avisos = br.extremos(edificio, pilar)
    nome_tipo = _tipo(edificio, pilar, criterios)
    if nome_tipo not in de.TIPO_DO_NOME:
        raise ValueError(f"{br.nome(pilar)}: tipo de estaca sem cálculo pelo FundaCalc: {nome_tipo}")
    tipo = de.TIPO_DO_NOME[nome_tipo]
    d = br.diametro(pilar)
    v = VerificacaoBroca(pilar.id, br.nome(pilar), pilar.nasce_pavimento_id, (float(pilar.x), float(pilar.y)),
                         nome_tipo, d, round(topo_z - base_z, 4), avisos=list(avisos))
    v.curta = v.comprimento < par.tipos[tipo].get("comp_min_m", 0.0) - TOL
    # estrutural (NBR 6122:2022, tabela 4), a mesma do detalhe (`detalhe.dimensionar`)
    estaca = calc.Estaca(tipo, round(d * 100, 6), v.comprimento)
    v.padm_estrutural = calc.estrutural(estaca, calc.geometria(estaca), par, []).padm
    v.governante = "Estrutural (NBR 6122/6118)"
    achado = mais_proxima(edificio, (pilar.x, pilar.y))
    if achado is None or not achado[0].camadas or not achado[0].nspt:
        return v
    s, dist = achado
    cota_planta = next((p.cota for p in edificio.pavimentos if s in (getattr(p, "sondagens", ()) or ())), 0.0)
    boca = cota_da_boca(s, cota_planta)
    v.sondagem, v.distancia = s.nome, round(dist, 6)
    v.topo, v.ponta = round(max(boca - topo_z, 0.0), 6), round(boca - base_z, 6)
    if v.ponta <= v.topo + TOL:
        v.erro = f"a base da broca ({base_z:.2f} m) está acima da boca do furo {s.nome} ({boca:.2f} m)"
        return v
    camadas = [calc.Camada(c.topo, c.base, c.tipo) for c in s.camadas if c.tipo]
    leituras = [calc.LeituraSPT(float(z), float(n)) for z, n in s.nspt if n is not None]
    try:
        res = calc.calcular(calc.Estaca(tipo, round(d * 100, 6), v.ponta, v.topo), camadas, leituras, par,
                            minimos=not v.curta, nivel_agua=s.nivel_agua)
        motivo = calc.trava_nivel_agua(res.estaca, s.nivel_agua, par)
        if motivo:
            raise calc.ErroEntrada(motivo)
    except (calc.ErroEntrada, ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
        v.erro = str(erro)
        return v
    v.resultado = res
    v.padm_geotecnica = res.padm_geotecnica
    v.governante = res.governante
    v.avisos += res.avisos
    return v


def verificar(edificio, pilar, nk: float | None, combinacao: str = "", criterios=(),
              par: pm.Parametros | None = None) -> VerificacaoBroca:
    v = capacidade(edificio, pilar, criterios, par)
    v.nk, v.combinacao = nk, combinacao
    return v


def reacoes_caracteristicas(edificio, snap, resultados, combs, ids, com_carga=None) -> dict[str, tuple[float, str]]:
    """{id da broca: (maior N de compressão na base, kN; combinação)} nas combinações características. `com_carga`: recebe as combinações e as ações, e
    devolve as ações a mais, da carga concentrada do piso (AS.9i3)."""
    from estructo.aco import tirantes_na_fundacao as tn
    from estructo.fundacoes.blocos import cargas as cb
    car = [c for c in combs if c.finalidade == cb.CARACTERISTICA]
    saida: dict[str, tuple[float, str]] = {}
    acoes = tn.acoes(edificio, snap, resultados, car)
    if com_carga is not None:
        acoes = {**acoes, **com_carga(car, acoes)}
    for nome_comb, por_pilar in acoes.items():
        for pid, esf in por_pilar.items():
            if pid in ids and (pid not in saida or esf.N > saida[pid][0]):
                saida[pid] = (float(esf.N), nome_comb)
    return saida


def acoes_do_portico(_projeto, edificio, portico) -> dict[str, tuple[float, str]]:
    """O que as brocas leem do pórtico: as `reacoes_caracteristicas` delas, com a carga concentrada do piso, e, no pré-moldado, a maior das etapas de
    montagem (D-3616)."""
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.aplicacoes import etapas_no_calculo as ec
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    snap, resultados, combs, _avisos = portico
    ids = {p.id for p in br.brocas(edificio)}
    saida = reacoes_caracteristicas(edificio, snap, resultados, combs, ids,
                                    lambda car, acoes: ccp.na_fundacao(edificio, snap, car, acoes, tipos_dos_casos(snap), 0.0, 0.0)[1])
    das_etapas, acoes = ec.nas_fundacoes(portico, ((cb.CARACTERISTICA,),))
    for c in das_etapas:
        for pid in ids & set(acoes[c.nome]):
            n = float(acoes[c.nome][pid].N)
            if pid not in saida or n > saida[pid][0]:
                saida[pid] = (n, c.nome)
    return saida


def processar(projeto, edificio, portico=None, par: pm.Parametros | None = None, acoes=None) -> ProcessamentoBrocas:
    """As brocas do edifício verificadas pela reação do pórtico (`portico`: a saída de `portico_resolvido` já pronta,
    a do processamento global; `acoes`, PG.64: o `acoes_do_portico` já calculado, no lugar dele)."""
    from estructo.aplicacoes import pilares_do_modelo as pdm
    brocas = br.brocas(edificio)
    proc = ProcessamentoBrocas({})
    if not brocas:
        return proc
    criterios = getattr(projeto, "criterios", ()) or ()
    if acoes is None:
        from estructo.aplicacoes import etapas_no_calculo as ec
        portico = portico if portico is not None else pdm.portico_resolvido(projeto, edificio, "sapatas", extras=ec.tem_etapas(edificio))
        acoes = acoes_do_portico(projeto, edificio, portico)
    reac = acoes
    for p in brocas:
        nk, comb = reac.get(p.id, (None, ""))
        try:
            proc.brocas[p.id] = verificar(edificio, p, nk, comb, criterios, par)
        except ValueError as erro:
            proc.avisos.append(str(erro))
    return proc


def _n(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _tf(kn: float) -> str:
    return f"{kn / pm.KN_POR_TF:.2f}".replace(".", ",") + " tf"


def avisos_da_verificacao(v: VerificacaoBroca):
    from estructo import avisos as av

    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{v.nome}: {texto}", v.pilar_id, ORIGEM, v.pavimento_id, v.ponto)

    saida = []
    if v.erro:
        saida.append(aviso("BR-04", av.ERRO, f"capacidade geotécnica não calculada pelo FundaCalc ({v.erro})."))
    elif v.atende is False:
        saida.append(aviso("BR-01", av.ERRO,
                           f"Nk = {_tf(v.nk)} ({v.combinacao}) acima da admissível {_tf(v.padm)} ({v.governante}): "
                           "aumente o diâmetro ou o comprimento da broca."))
    if v.sondagem is None and not v.erro:
        saida.append(aviso("BR-02", av.AVISO, "sem sondagem no edifício: só a carga estrutural "
                           f"({_tf(v.padm_estrutural)}) foi verificada; lance a sondagem para a geotécnica."))
    if v.curta:
        saida.append(aviso("BR-03", av.AVISO, f"comprimento {_n(v.comprimento * 100)} cm abaixo do mínimo do FundaCalc "
                           f"para {v.tipo.lower()} (2 m): calculada assim mesmo (D-1405)."))
    if v.nk is None:
        saida.append(aviso("BR-05", av.AVISO, "sem reação na base no pórtico: carga não verificada."))
    return saida


def avisos_de_brocas(projeto, edificio, resultados) -> list:
    """{id da broca: VerificacaoBroca} → a lista da Central (assinatura comum das frentes com resultado)."""
    saida = []
    for v in (resultados or {}).values():
        saida += avisos_da_verificacao(v)
    return saida
