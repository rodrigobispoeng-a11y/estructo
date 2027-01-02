"""U.10b2i: dimensionamento dos lances dos pilares do modelo com os `EsforcoPilar` da análise (retangulares, em L e em
U), com os motores da calculadora de pilar (`calculadora.dimensionar_lance`). Sem Qt; kN, m, graus.

Para cada lance do modelo (pilar, planta; com o pavimento tipo, cada ocorrência "planta#n" do `esforcos_de_pilares`):
- seção nos eixos da calculadora: retângulo b × h, ou L e U da `secao_avulsa` (centroide na origem, onde a análise
  põe o nó do pilar, `analitico.portico`). A L do modelo (abas [(lx, ex), (ly, ey)], `geometria.solidos.poligono_abas`)
  no canto 1 é a L da `secao_avulsa` com b = lx, h = ly, esp_y = ex, esp_x = ey; nos outros cantos ela é essa L girada:
  canto 3 de 180°; cantos 2 e 4 com as abas trocadas (b = ly, h = lx, esp_y = ey, esp_x = ex), girada de +90° e
  de −90° (conferido no teste pelo contorno). A U (b = lx, h = l1, esp_x = e1, esp_y = ea,
  esp_x2 = e2, h2 = l2; U.10b2k aceita abas diferentes); circular pelo diâmetro b (U.10b2l); poligonal e perfil ficam recusados (o motivo vai
  para a Central);
- esforços passados dos eixos globais para os da seção, girada de θ = ângulo do pilar + giro da L
  (`para_eixos_da_secao`; vetor força e vetor momento giram juntos; N e T não mudam);
- comprimento do lance = cota do topo − cota da base dos esforços; ℓe = β·ℓ com β = o maior dos coeficientes de
  flambagem do pilar e ℓ por direção da seção (D-1841, critério `pilares_le_por_direcao`: o nível só trava a direção
  em que tem viga ou laje, `travamento_pilar.comprimentos_por_direcao`; sem o critério `pilares_le_entre_eixos`,
  D-2449, nunca menor que o lance). HIPÓTESE CONSERVADORA (D-304): a 15.6 dá ℓe = mín(ℓ0 + h; ℓ), e ℓ (eixo a eixo)
  é o maior dos dois; o maior β dispensa decidir qual coeficiente vale em cada direção da seção girada;
- pavimento tipo: o pilar da ocorrência n com a exceção dela (`modelo.pavimento_tipo.ler`, como o pórtico);
- fck do pilar ou o da planta do lance (`Edificio.fck_do_pavimento(..., pilares=True)`; D-3687: o mesmo do pórtico);
  cobrimento do pilar, do usuário ou da Tabela 7.2; opções da Central de critérios.
- lance com duas estações intermediárias na mesma combinação (rebaixo mais nível auxiliar, nó de escada) sai recusado
  pelos motores do lance (do lado seguro; pendência do U.10b2).

Pilar com `pilar_parede = "Discretizado"` e mais de uma lâmina (L, U, T): a seção inteira é verificada com os esforços
somados no centroide e, além dela, cada faixa de cada lâmina com os esforços da lâmina no pórtico (U.11d2, D-4530). No lance
com nó interno ou nos lances unidos, com os dos dois lados de cada nó (U.11d5, D-4640).
Pilar-parede de barra única com «Inércia à torção aproximada»: N, Mx, My e T vão às faixas (U.11d4, D-4635).

Saída: {(id do pilar, lance): ResultadoPilar ou a exceção do dimensionamento}, com o lance como no `EsforcoPilar`
(id da planta, ou "planta#n"); é a entrada do `avisos.avisos_de_pilares`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.modelo.pre_moldado import cobrimento_da_peca, fck_do_pilar, fck_final_da_peca
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.opcoes import OpcoesPilar

# canto da L do modelo → (abas trocadas, giro em graus) para chegar à L da secao_avulsa (canto 1)
_CANTOS_L = {"Canto 1": (False, 0.0), "Canto 2": (True, 90.0), "Canto 3": (False, 180.0), "Canto 4": (True, -90.0)}


class FormaNaoDimensionada(ValueError):
    """Forma de pilar que o dimensionamento do modelo ainda não cobre."""


def geometria_do_lance(pilar, lance) -> tuple[str, float, float, float, float, float]:
    """(forma da calculadora, b, h, esp_x, esp_y, giro em graus da seção da calculadora até os eixos locais do pilar)."""
    if pilar.forma == "Retangular" and not lance.poligono:
        return "retangular", lance.b, lance.h, 0.0, 0.0, 0.0
    if pilar.forma == "Em L" and lance.abas:
        (lx, ex), (ly, ey) = lance.abas[0], lance.abas[1]
        trocar, giro = _CANTOS_L[getattr(pilar, "canto_abas", "Canto 1")]
        if trocar:
            return "L", ly, lx, ex, ey, giro
        return "L", lx, ly, ey, ex, giro
    if pilar.forma == "Em U" and lance.abas:
        (lx, ea), (l1, e1) = lance.abas[0], lance.abas[1]
        return "U", lx, l1, e1, ea, 0.0                           # a aba da direita: `aba_da_direita`
    if pilar.forma == "Em T" and lance.abas:
        (lx, em), (ly, ea) = lance.abas[0], lance.abas[1]
        return "T", lx, ly, ea, em, 0.0                           # mesa em cima e alma centrada nos dois (`secao_avulsa`)
    if pilar.forma == "Circular" and not lance.poligono:
        return "circular", lance.b, lance.b, 0.0, 0.0, 0.0        # U.10b2l: diâmetro = b (`solidos.contorno_do_pilar`)
    raise FormaNaoDimensionada(f"pilar {pilar.forma.lower()} ainda não é dimensionado no modelo (U.10b2)")


def aba_da_direita(pilar, lance) -> tuple[float, float]:
    """U (U.10b2k): (esp_x2, h2) da calculadora = (e2, l2) da aba da direita do modelo; (0, 0) nas outras formas."""
    if pilar.forma == "Em U" and lance.abas:
        l2, e2 = lance.abas[2]
        return e2, l2
    return 0.0, 0.0


def para_eixos_da_secao(e: EsforcoPilar, rotacao: float) -> EsforcoPilar:
    """O mesmo esforço nos eixos da seção girada de `rotacao` graus (anti-horário) em relação aos globais: as
    componentes x, y da força e do momento passam a u, v (u = c·x + s·y, v = −s·x + c·y); N e T não mudam.
    `para_eixos_da_secao(e, θ).no_nucleo(0) == e.no_nucleo(θ)` (`contrato.EsforcoPilar.no_nucleo`)."""
    c, s = math.cos(math.radians(rotacao)), math.sin(math.radians(rotacao))
    return replace(e, Vx=c * e.Vx + s * e.Vy, Vy=-s * e.Vx + c * e.Vy, Mx=c * e.Mx + s * e.My,
                   My=-s * e.Mx + c * e.My)


def cobrimento_do_pilar(edificio, pilar) -> float:
    """m: o do pilar (ou da viga); senão o da peça pré-moldada (PRE.6d); senão o do usuário no edifício para "viga/pilar";
    senão o nominal da Tabela 7.2 pela CAA e pela edição do edifício (`normas.durabilidade_6118`, como o `modelo.blocos.cobrimento_do_bloco`)."""
    if pilar.cobrimento is not None:
        return float(pilar.cobrimento)
    tipo = "Viga" if hasattr(pilar, "secao_peca") else "Pilar"
    if fck_final_da_peca(edificio, pilar, tipo) is not None:
        return cobrimento_da_peca(edificio, tipo.lower()) / 1000.0
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get("viga/pilar")
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    c = cobrimento_nominal(edificio.caa_projeto, "viga/pilar", edificio.norma, controle_rigoroso=edificio.controle_rigoroso)
    return c.valor / 1000.0


def acrescimo_no_primeiro_lance(edificio, pilar, planta: str, indice: int, acrescimo: float) -> float:
    """FR.2a (procedimento França 9300, D-1063): o acréscimo (m) no comprimento do 1º lance do pilar que nasce em
    sapata lançada, para o ℓe (15.6) cobrir a cota da sapata descendo na obra; 0 nos outros lances e pilares."""
    if acrescimo <= 0.0:
        return 0.0
    from estructo.aplicacoes.pilares_do_modelo import fundacao_do_pilar
    from estructo.modelo.elementos import Sapata, trechos_do_pilar
    from estructo.modelo.travamento_pilar import grupos_de_trechos
    trechos = trechos_do_pilar(edificio, pilar)
    if not trechos or not isinstance(fundacao_do_pilar(edificio, pilar), Sapata):
        return 0.0
    topo = trechos[0].topo
    if planta != topo.pavimento_id:
        # D-1360: o 1º lance contínuo (nível sem travamento logo acima da fundação) guarda-se na planta de cima dele
        topo = grupos_de_trechos(edificio, pilar)[0][-1].topo
    return float(acrescimo) if (topo.pavimento_id, topo.indice) == (planta, indice) else 0.0


def com_o_desaprumo_da_peca(opcoes: OpcoesPilar, comprimento: float, menor: float) -> OpcoesPilar:
    """PRE.13 (D-2782): no pilar pré-moldado a excentricidade mínima é a maior entre a da 11.3.3.4.3 e o desaprumo H/400 do lance (NBR
    9062:2017, 5.2.3). A parcela fixa sobe até a menor dimensão da seção chegar a H/400; na outra direção sobra (CONSERVADOR)."""
    fixa, da_altura = opcoes.m1d_min_coef
    falta = comprimento / 400.0 - da_altura * menor
    return replace(opcoes, m1d_min_coef=(falta, da_altura)) if falta > fixa else opcoes


@dataclass(frozen=True)
class EntradaDoLance:
    """A entrada da calculadora de um lance do modelo: `dados` (`calculadora.DadosPilar`), o `lance` com a seção, os
    esforços de ELU nos eixos da seção e a geometria do lance."""
    dados: object
    lance: LancePilar
    esforcos: list
    geo_pilar: object
    geo_lance: object
    giro: float
    es: list                      # os esforços de ELU nos eixos globais


def entrada_do_lance(edificio, pilar, lance_id: str, esforcos: list[EsforcoPilar], *,
                     opcoes: OpcoesPilar | None = None, metodo: str | None = None,
                     cobrimento: float | None = None, restricao=None) -> EntradaDoLance:
    """R.15: a entrada do lance `lance_id` como o dimensionamento a monta; a calculadora de pilar aberta pelo elemento
    mostra a mesma."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.calculadora import DadosPilar
    from estructo.pilares.calculadora import lance_e_esforcos as _secao
    from estructo.pilares.alojamento import aceita_do_pilar, tem_escolha
    restricao = aceita_do_pilar(pilar, lance_id, restricao)       # «Escolher alojamento» do editor (23/11/2026)
    opcoes = opcoes or OpcoesPilar()
    if tem_escolha(pilar, lance_id):                              # D-4539: o arranjo que o usuário escolheu só segue a norma
        opcoes = replace(opcoes, espacamento_maximo_mm=OpcoesPilar.espacamento_maximo_mm)
    # D-1080: sem `metodo` explícito, o do critério `pilares_segunda_ordem_metodo` (rigidez κ por padrão, como o TQS)
    metodo = metodo or opcoes.metodo_segunda_ordem
    planta, _, n = lance_id.partition("#")
    acrescimo = acrescimo_no_primeiro_lance(edificio, pilar, planta, int(n) if n else 1, opcoes.acrescimo_sapata)
    pilar = pt.ler(pilar, planta, int(n) if n else 1)      # a ocorrência com a exceção dela, como o pórtico
    lance = pilar.lance(planta)
    if lance is None:
        raise ValueError(f"{pilar.nome}: sem lance na planta {planta}")
    # D-2061: o polígono do TQS que é retângulo, L, U ou T vai como a forma do modelo (só na geometria; o pilar fica)
    from estructo.pilares.poligono_equivalente import equivalente
    geo_pilar, geo_lance = equivalente(pilar, lance)
    forma, b, h, esp_x, esp_y, giro = geometria_do_lance(geo_pilar, geo_lance)
    es = [e for e in esforcos if e.estado_limite == "ELU"]
    if not es:
        raise ValueError(f"{pilar.nome}: lance sem esforços de ELU")
    cota_base = min(e.cota for e in es if e.estacao == "base")
    comprimento = max(e.cota for e in es if e.estacao == "topo") - cota_base
    if getattr(pilar, "inclinado", False) and getattr(pilar, "estiramento", None):
        # D-576: pilar inclinado; o comprimento do lance é o do eixo, ℓ = Δz · L/H (= Δz / cos α), e o de flambagem
        # vem dele (NBR 6118, 15.6: ℓe pela distância entre os eixos dos elementos que vinculam o pilar)
        comprimento *= pilar.estiramento[0]
    beta = max(pilar.flambagem_x, pilar.flambagem_y)              # D-304: hipótese conservadora (cabeçalho)
    pav = next((p for p in edificio.pavimentos if p.id == planta), None)
    if pav is None:
        raise ValueError(f"{pilar.nome}: planta {planta} inexistente no edifício")
    fck = opcoes.fck_calculo(fck_do_pilar(edificio, pilar, pav))   # D-2431
    esp_x2, h2 = aba_da_direita(geo_pilar, geo_lance)
    if fck_final_da_peca(edificio, pilar, "Pilar") is not None:
        opcoes = com_o_desaprumo_da_peca(opcoes, max([comprimento, *(e.do_lance[0] for e in es if e.do_lance)]), min(b, h))
    # D-1841: ℓ por direção da seção (travamento por direção, como o TQS); sem ele, o lance de piso a piso nas duas
    l_x = l_y = comprimento
    if opcoes.le_por_direcao and not getattr(pilar, "inclinado", False):
        from estructo.modelo.travamento_pilar import comprimentos_por_direcao
        ls = comprimentos_por_direcao(edificio, pilar, lance_id, geo_pilar.angulo + math.radians(giro), cota_base,
                                      laje_so_sem_viga=opcoes.le_viga_antes_da_laje,   # D-2432
                                      entre_eixos=opcoes.le_entre_eixos)               # D-2449
        if ls is not None:
            l_y, l_x = ls                                   # ℓe,x (Mx) desloca ao longo de y da seção
            if not opcoes.le_entre_eixos:
                l_y, l_x = max(l_y, comprimento), max(l_x, comprimento)
    d = DadosPilar(b=b, h=h, forma=forma, esp_x=esp_x or 0.15, esp_y=esp_y or 0.15, esp_x2=esp_x2, h2=h2,
                   comprimento=comprimento,
                   le_x=beta * (l_x + acrescimo), le_y=beta * (l_y + acrescimo), fck=fck,
                   le_entre_travamentos=beta <= 1.0 + 1e-9,      # D-2280: ℓe > ℓ sem balanço (β ≤ 1)
                   cobrimento=cobrimento if cobrimento is not None else cobrimento_do_pilar(edificio, pilar),
                   estribo_mm=None, metodo=metodo, opcoes=opcoes, restricao=restricao)
    secao = _secao(d)[0].secao                                    # a seção da calculadora, centroide na origem
    rotacao = math.degrees(geo_pilar.angulo) + giro
    la = LancePilar(lance_id, comprimento, cota_base, d.le_x, d.le_y, secao)
    return EntradaDoLance(d, la, [para_eixos_da_secao(e, rotacao) for e in es], geo_pilar, geo_lance, giro, es)


def dimensionar_lance_do_modelo(edificio, pilar, lance_id: str, esforcos: list[EsforcoPilar], *,
                                opcoes: OpcoesPilar | None = None, metodo: str | None = None,
                                cobrimento: float | None = None, restricao=None):
    """`calculadora.ResultadoPilar` do lance `lance_id` ("planta" ou "planta#n") com os esforços dele (ELU).
    `restricao`: filtro de arranjos da uniformização entre lances (`DadosPilar.restricao`, U.10b2n)."""
    from estructo.pilares.calculadora import dimensionar_lance
    ent = entrada_do_lance(edificio, pilar, lance_id, esforcos, opcoes=opcoes, metodo=metodo, cobrimento=cobrimento,
                           restricao=restricao)
    d, la, geo_pilar, geo_lance, giro, es = ent.dados, ent.lance, ent.geo_pilar, ent.geo_lance, ent.giro, ent.es
    comprimento, secao = d.comprimento, la.secao
    es = com_as_faixas_da_barra_unica(pilar, lance_id, es, comprimento, d.opcoes)
    # PRE.10: a dispensa da 15.9.2 depende do comprimento, e as combinações de uma etapa de montagem podem ter outro
    por_medida: dict = {}
    for e in es:
        por_medida.setdefault(e.do_lance[0] if e.do_lance else comprimento, []).append(e)
    localizados, demandas, do_portico = None, (), set()
    sem_faixas: set = set()                                           # combinações que também vão pela seção inteira
    for ell, do_grupo in sorted(por_medida.items()):                  # fica no resultado a dispensa do mais longo
        localizados = efeitos_localizados(geo_pilar, geo_lance, ell)
        por_faixa = _combinacoes_por_faixa(do_grupo, d.opcoes)
        if geo_pilar.forma == "Retangular" and localizados is not None and not localizados.pilar_parede:
            por_faixa = {}                                            # D-4535: o retângulo até 5:1 não é pilar-parede (14.4.2.4)
        if por_faixa:                                                 # U.11d3: o pilar em faixas no pórtico com as lajes
            do_portico.update(por_faixa)
            demandas += demandas_das_faixas_do_portico(geo_pilar, geo_lance, por_faixa, localizados, secao.concreto.fcd, ell, d.opcoes,
                                                       secao.concreto.fck)
            do_grupo = [e for e in do_grupo if e.combinacao not in por_faixa]
        sem_faixas.update(e.combinacao for e in do_grupo)
        if localizados is None or not do_grupo:
            continue
        por_lamina = _combinacoes_por_lamina(geo_pilar, geo_lance, do_grupo, d.opcoes)
        if not localizados.pilar_parede or localizados.dispensa:
            # U.11d2: sem efeito localizado, só as combinações com os esforços por lâmina, que a seção inteira não mostra
            do_grupo = [e for e in do_grupo if e.combinacao in por_lamina]
        if do_grupo:
            demandas += demandas_das_faixas(geo_pilar, geo_lance, do_grupo, localizados, secao.concreto.fcd, ell, d.opcoes,
                                            secao.concreto.fck)
    if demandas:
        filtro = filtro_das_faixas(geo_pilar, geo_lance, demandas, secao.concreto, giro)
        # D-4534, D-4536 e D-4635: o torsor já está nas faixas, como no TQS; a Asl não sai das barras delas nem da seção inteira
        filtro.torcao_nas_faixas = tuple(sorted(do_portico - sem_faixas))
        d = replace(d, restricao_secao=filtro)
    # G3 (12/12/2026): o resultado do lance guardado entre processamentos, pela impressão exata das entradas e do código
    # (`memoria_lances`; entrada sem pickle, como a restrição da uniformização, recalcula)
    from estructo.pilares.memoria_lances import guardado
    r = guardado("dimensionar_lance", dimensionar_lance, d, la, ent.esforcos)
    return replace(r, localizados=localizados, faixas=demandas)


def com_as_faixas_da_barra_unica(pilar, lance_id: str, esforcos, comprimento: float, opcoes) -> list:
    """U.11d4 (D-4635): os esforços do pilar-parede de barra única («Inércia à torção aproximada» no Modelo IV) com os das faixas
    (`pilar_parede.esforcos_da_barra_unica`), que seguem o caminho das faixas do pórtico do Modelo VI (D-4532). Ficam como estão
    os esforços que já trazem lâminas, o critério desligado e a seção de uma faixa só ou sem lâminas."""
    from estructo.analitico.pilar_em_faixas import OPCAO, faixas_do_lance
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.pilar_parede import esforcos_da_barra_unica
    if not opcoes.faixas_do_portico or getattr(pilar, "pilar_parede", "Não") != OPCAO:
        return esforcos
    planta, _, n = lance_id.partition("#")
    pilar = pt.ler(pilar, planta, int(n) if n else 1)
    faixas = faixas_do_lance(pilar, pilar.lance(planta), opcoes.faixa_comprimento_max, opcoes.faixa_larguras_max)
    if not faixas or len(faixas) < 2:
        return esforcos
    return [e if e.laminas else replace(e, trechos=None, laminas=esforcos_da_barra_unica(e, faixas, e.do_lance[0] if e.do_lance else comprimento))
            for e in esforcos]


def _laminas_por_combinacao(esforcos) -> dict:
    """{combinação: {"topo", "base": {lâmina: `EsforcoLamina`}, "nos": [(fração da altura, {lâmina: `EsforcoLamina`})]}} das
    combinações com todas as lâminas em todos os trechos do lance; "nos" traz as seções logo abaixo e logo acima de cada nó interno
    (U.11d5, `EsforcoPilar.trechos`). Combinação com nó interno sem os trechos (barra única, D-4635) fica de fora."""
    por: dict = {}
    for e in esforcos:
        por.setdefault(e.combinacao, {})[e.estacao] = e
    out = {}
    for comb, est in por.items():
        trechos = trechos_das_laminas(est.get("base"), est.get("topo"), "intermediaria" in est)
        if not trechos:
            continue
        pontas = [{x.lamina: x for x in xs} for trecho in trechos for xs in trecho]
        if any(set(p) != set(pontas[0]) for p in pontas):
            continue
        z0, z1 = (next(iter(p.values())).cota for p in (pontas[0], pontas[-1]))     # as das lâminas: na etapa de montagem (PRE.10) o lance é outro
        out[comb] = {"topo": pontas[-1], "base": pontas[0],
                     "nos": [((next(iter(p.values())).cota - z0) / (z1 - z0), p) for p in pontas[1:-1]]}
    return out


def trechos_das_laminas(base, topo, no_interno: bool = False) -> tuple | None:
    """U.11d5: os trechos entre nós de um lance (`EsforcoPilar.trechos`) pelos `EsforcoPilar` da base e do topo dele; None se as
    lâminas não vieram inteiras."""
    if base is None or topo is None or not base.laminas or not topo.laminas:
        return None
    return topo.trechos or (None if no_interno else ((base.laminas, topo.laminas),))


def _combinacoes_por_faixa(esforcos, opcoes) -> dict:
    """U.11d3 (D-4532): o mesmo de `_combinacoes_por_lamina` com as faixas do pórtico com as lajes (Modelo VI, D-2930),
    que trazem a geometria delas (`EsforcoLamina.faixa`)."""
    if not opcoes.faixas_do_portico:
        return {}
    return {c: est for c, est in _laminas_por_combinacao(esforcos).items()
            if all(x.faixa for por in _pontas(est) for x in por.values())}


def _pontas(est: dict) -> list:
    """As {lâmina: `EsforcoLamina`} do topo, da base e dos nós de uma combinação de `_laminas_por_combinacao`."""
    return [est["topo"], est["base"], *(p for _s, p in est["nos"])]


def demandas_das_faixas_do_portico(pilar, lance, por_faixa: dict, localizados, fcd: float, comprimento: float, opcoes,
                                   fck: float = 0.0) -> tuple:
    """U.11d3 (D-4532): as demandas de cada faixa do Modelo VI em cada combinação (`pilar_parede.demandas_da_faixa_do_portico`),
    × γn da menor espessura das lâminas (13.2.3), como em `demandas_das_faixas`. A faixa importada de uma aba mais curta que a
    espessura vem com a direção atravessada na parede: gira 90° (`pilar_parede.faixa_ao_longo_da_parede`). As opções da 2ª
    ordem são as de `demandas_das_faixas`."""
    from estructo.pilares.dimensoes import gama_n
    from estructo.pilares.laminas import laminas_do_pilar
    from estructo.pilares.pilar_parede import (
        DemandaFaixa,
        demandas_da_faixa_do_portico,
        faixa_ao_longo_da_parede,
    )
    espessuras = {lam.espessura for lam in laminas_do_pilar(pilar, lance)}

    def girar(xs):
        return {k: faixa_ao_longo_da_parede(x, espessuras) for k, x in xs.items()}
    por_faixa = {comb: {"topo": girar(est["topo"]), "base": girar(est["base"]), "nos": [(s, girar(p)) for s, p in est.get("nos", ())]}
                 for comb, est in por_faixa.items()}
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    lugares = {}
    for est in por_faixa.values():
        for k, x in est["base"].items():
            if k not in lugares:
                u, v, du, dv, w, t = x.faixa                      # dos eixos globais para os locais do pilar
                lugares[k] = tuple(round(a, 6) for a in (c * u + s * v, -s * u + c * v, c * du + s * dv, -s * du + c * dv, w, t))
    g = gama_n(min(espessuras))
    out = []
    for comb, est in por_faixa.items():
        for k, topo in est["topo"].items():
            base = est["base"][k]
            nos = [(s, p[k]) for s, p in est.get("nos", ())]
            n_qp = max((g * x.n_qp for x in (topo, base, *(x for _s, x in nos)) if x.n_qp is not None), default=None)
            out += [DemandaFaixa(comb, f) for f in demandas_da_faixa_do_portico(
                k, topo, base, lugares[k], localizados, fcd, comprimento, g, n_qp, nos, m1d_min_coef=opcoes.m1d_min_coef,
                caso_d=opcoes.caso_d, altera_mb_tqs=opcoes.altera_mb_tqs, nm1r=opcoes.esbelto_nm1r,
                fluencia_phi=opcoes.fluencia_phi, fck=fck)]
    return tuple(out)


def _combinacoes_por_lamina(pilar, lance, esforcos, opcoes) -> dict:
    """U.11d2 (D-4530): o `_laminas_por_combinacao` das combinações cujas faixas saem dos esforços de cada lâmina no pórtico: pilar
    com mais de uma lâmina. Num nó interno as lâminas se ligam de novo e o diagrama delas salta: vão os dois lados dele (U.11d5)."""
    from estructo.pilares.laminas import laminas_do_pilar
    if not opcoes.faixas_do_portico or not any(e.laminas for e in esforcos):
        return {}
    ids = {lam.id for lam in laminas_do_pilar(pilar, lance)}
    por = _laminas_por_combinacao(esforcos)
    return {c: est for c, est in por.items()
            if len(ids) > 1 and set(est["topo"]) == ids}


def demandas_das_faixas(pilar, lance, esforcos, localizados, fcd: float, comprimento: float, opcoes,
                         fck: float = 0.0) -> tuple:
    """U.11b2b2: Ni e Md,tot de cada faixa do pilar-parede em cada combinação de ELU (15.9.3,
    `pilar_parede.segunda_ordem_das_faixas`), com os esforços de topo e base nos eixos locais do pilar (núcleo, o das
    lâminas), × γn da menor espessura das lâminas (13.2.3: CONSERVADOR, o γn majora os esforços). Combinação com
    estação intermediária: αb = 1 (cargas no vão, 15.8.2; CONSERVADOR, sem decidir se há carga). O ℓe da faixa é o
    padrão conservador da D-308. D-3512: o N quase permanente do pilar (o maior das duas estações, × γn) vai às faixas
    pela área, nunca pela razão com o N de ELU, que o vento alivia; `fck` em MPa, para a fluência com λ > 90.
    U.11d2 (D-4530): com os esforços por lâmina do pórtico (`_combinacoes_por_lamina`), Ni e Myid saem da própria lâmina, e
    a faixa tracionada também é verificada."""
    from estructo.pilares.dimensoes import gama_n
    from estructo.pilares.laminas import laminas_do_pilar
    from estructo.pilares.pilar_parede import (
        DemandaFaixa,
        esforcos_das_faixas,
        esforcos_das_faixas_por_lamina,
        faixas_tracionadas,
        segunda_ordem_das_faixas,
    )
    lams = laminas_do_pilar(pilar, lance)
    g = gama_n(min(lam.espessura for lam in lams))
    rot = math.degrees(pilar.angulo)
    por_comb: dict = {}
    for e in esforcos:
        por_comb.setdefault(e.combinacao, {})[e.estacao] = e
    por_lamina = _combinacoes_por_lamina(pilar, lance, esforcos, opcoes)
    out = []
    for comb, est in por_comb.items():
        if "topo" not in est or "base" not in est:
            raise ValueError(f"{pilar.nome}: combinação {comb} sem topo ou sem base")
        faixas, internas, da_comb = [], [], por_lamina.get(comb)
        for nome in ("topo", "base"):
            if da_comb:
                faixas.append(esforcos_das_faixas_por_lamina(lams, da_comb[nome], g))
                continue
            n, mx, my = est[nome].no_nucleo(rot)
            faixas.append(esforcos_das_faixas(lams, g * n, g * mx, g * my))
        if da_comb:
            internas = [(s, esforcos_das_faixas_por_lamina(lams, p, g)) for s, p in da_comb["nos"]]
            n_qp = {lam.id: max((g * x.n_qp for x in (p[lam.id] for p in _pontas(da_comb)) if x.n_qp is not None),
                                default=None) for lam in lams}
            out += [DemandaFaixa(comb, f) for f in faixas_tracionadas(*faixas, *(fs for _s, fs in internas))]
        else:
            n_qp = max((g * est[nome].n_qp for nome in ("topo", "base") if est[nome].n_qp is not None), default=None)
        for f in segunda_ordem_das_faixas(faixas[0], faixas[1], localizados, fcd, comprimento,
                                          m1d_min_coef=opcoes.m1d_min_coef, caso_d=opcoes.caso_d,
                                          altera_mb_tqs=opcoes.altera_mb_tqs,
                                          cargas_transversais="intermediaria" in est and not da_comb,
                                          nm1r=opcoes.esbelto_nm1r, fluencia_phi=opcoes.fluencia_phi, fck=fck,
                                          n_qp=n_qp, internas=internas):
            out.append(DemandaFaixa(comb, f))
    return tuple(out)


def filtro_das_faixas(pilar, lance, demandas, concreto, giro: float):
    """U.11b2b2: (seção armada da calculadora) → motivo ou None (`pilar_parede.verificar_faixas`). As barras vão dos
    eixos da seção da calculadora para os locais do pilar (os das lâminas): os eixos da calculadora são os locais
    girados de +giro (`geometria_do_lance`), então local = R(+giro)·calculadora (a mesma passagem do contorno no
    `test_l_do_modelo_e_a_l_da_calculadora_girada`). VI.10d7: o filtro tem `previa` (`FiltroFaixas`)."""
    from estructo.pilares.laminas import laminas_do_pilar
    # U.11d3: as faixas do pórtico com as lajes trazem a geometria delas; valem também na seção sem lâminas do Estructo
    laminas = [] if all(d.faixa.lugar for d in demandas) else laminas_do_pilar(pilar, lance)
    return FiltroFaixas(laminas, demandas, concreto, giro)


def filtro_do_lance(pilar, lance_id: str, demandas, concreto) -> "FiltroFaixas":
    """PL.7: o filtro das faixas de um lance já processado (`ResultadoPilar.faixas`), com a geometria com que
    `dimensionar_lance_do_modelo` o montou."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.poligono_equivalente import equivalente
    planta, _, n = lance_id.partition("#")
    pilar = pt.ler(pilar, planta, int(n) if n else 1)
    geo_pilar, geo_lance = equivalente(pilar, pilar.lance(planta))
    return filtro_das_faixas(geo_pilar, geo_lance, demandas, concreto, geometria_do_lance(geo_pilar, geo_lance)[-1])


def _descontada(descontar, argumentos, secao):
    return descontar(secao, *argumentos)


class FiltroFaixas:
    """VI.10d7 (desempenho dos pilares-parede da OBRA-4): o filtro das faixas da 15.9.3 de um lance. Chamado com a
    seção armada, devolve o motivo da primeira faixa que não resiste (`pilar_parede.verificar_faixas`) ou None.
    `previa(secao)`: depois que uma demanda recusou um arranjo, os seguintes testam primeiro essa demanda (uma conta
    só); se ela também não passa, o arranjo é recusado pelas faixas, com o motivo dessa demanda, sem a verificação das
    seções do lance, que é a parte cara (P14 da OBRA-4: 26 arranjos passavam nas seções, ~6 s cada, e caíam na mesma
    faixa). A armadura escolhida não muda (o arranjo tem de passar nas duas); muda só o motivo registrado do arranjo
    recusado pela prévia: o da faixa no lugar do da seção quando ele falharia nas duas, e o da demanda testada, que
    pode não ser a primeira da lista a falhar (D-1267)."""

    def __init__(self, laminas, demandas, concreto, giro: float):
        self.laminas, self.demandas, self.concreto = laminas, tuple(demandas), concreto
        self._c, self._s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
        self.ultima: int | None = None            # índice da demanda que recusou o último arranjo
        self.torcao_nas_faixas: tuple = ()        # D-4536 e D-4635: combinações cujo torsor já está nas faixas (sem Asl)
        self._descontos: dict = {}                # {combinação: (seção armada) → seção sem a Asl de torção (17.7.1.2)}

    def com_torcao(self, torcao: dict, descontar) -> "FiltroFaixas":
        """D-4531 e D-4636: o mesmo filtro com a armadura de torção fora das barras das faixas, combinação a combinação: `torcao`
        {combinação: argumentos} e `descontar`(seção, *argumentos) → seção, os da verificação das seções do lance."""
        import copy
        from functools import partial
        novo = copy.copy(self)
        novo.ultima, novo._descontos = None, {c: partial(_descontada, descontar, a) for c, a in torcao.items()}
        return novo

    def _barras(self, secao):
        from estructo.concreto.secao.geometria import Barra
        c, s = self._c, self._s
        return [Barra(c * b.x - s * b.y, s * b.x + c * b.y, b.bitola_mm, b.aco) for b in secao.barras]

    def __call__(self, secao):
        from estructo.pilares.pilar_parede import primeira_falha_das_faixas
        grupos: dict = {}
        for i, d in enumerate(self.demandas):
            grupos.setdefault(d.combinacao if d.combinacao in self._descontos else None, []).append(i)
        for comb, indices in grupos.items():
            motivo, i = primeira_falha_das_faixas(self.laminas, self._barras(self._sem_a_torcao(secao, comb)),
                                                  tuple(self.demandas[k] for k in indices), self.concreto)
            if motivo is not None:
                self.ultima = indices[i]
                return motivo
        return None

    def _sem_a_torcao(self, secao, comb):
        return self._descontos[comb](secao) if comb in self._descontos else secao

    def previa(self, secao):
        """Motivo se a demanda que recusou o arranjo anterior também recusa este (o texto da faixa dessa demanda, que
        pode não ser a primeira da lista a falhar); senão None (o arranjo segue o caminho normal: seções e depois o
        filtro inteiro)."""
        from estructo.pilares.pilar_parede import motivo_da_demanda
        if self.ultima is None:
            return None
        try:
            secao = self._sem_a_torcao(secao, self.demandas[self.ultima].combinacao)
        except ValueError as erro:                             # a torção consome a barra (17.7.1.2)
            return str(erro)
        return motivo_da_demanda(self.laminas, self._barras(secao), self.demandas, self.concreto, self.ultima)


def efeitos_localizados(pilar, lance, comprimento: float):
    """U.11a2: a dispensa da 15.9.2 (`pilar_parede.dispensa_efeitos_localizados`) das lâminas do lance retangular, em
    L ou em U, com os vínculos do usuário (`Pilar.vinculos_laminas`) no lugar dos automáticos; None nas outras formas.
    A condição a) vale: os pavimentos do modelo são diafragmas rígidos no pórtico e o lance vai de piso a piso
    (HIPÓTESE, D-306 item 4)."""
    from estructo.pilares.laminas import laminas_do_pilar
    from estructo.pilares.pilar_parede import dispensa_efeitos_localizados
    if pilar.forma not in ("Retangular", "Em L", "Em U", "Em T") or getattr(lance, "poligono", None):
        return None
    vinculos = {k: tuple(v) for k, v in (getattr(pilar, "vinculos_laminas", None) or {}).items()}
    return dispensa_efeitos_localizados(laminas_do_pilar(pilar, lance), comprimento, fixado_nas_lajes=True,
                                        vinculos=vinculos)


_EDIFICIO_DO_PROCESSO = None


def _iniciar_processo(edificio, canal=None) -> None:
    global _EDIFICIO_DO_PROCESSO
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()               # prioridade ociosa (D-980), um fio de álgebra (D-560)
    _EDIFICIO_DO_PROCESSO = edificio
    if canal is not None:                         # G2: arranjos do lance nos processos sem lance
        from estructo.pilares import ajuda_arranjos
        ajuda_arranjos.definir_canal(canal)


def _dimensionar_no_processo(pilar, lance_id, esforcos, opcoes, metodo):
    """Um lance num processo de trabalho (`dimensionar_pilares` com `processos` > 1): a mesma chamada do serial."""
    try:
        return dimensionar_lance_do_modelo(_EDIFICIO_DO_PROCESSO, pilar, lance_id, esforcos, opcoes=opcoes,
                                           metodo=metodo)
    except ValueError as exc:
        return exc


def _uniformizar_no_processo(pilar, lances, esforcos, opcoes, metodo):
    """PG.13: a uniformização entre os lances de UM pilar num processo de trabalho, a mesma chamada do serial
    (`lances` [(chave, resultado)] de cima para baixo; `esforcos` e `opcoes` por chave)."""
    from estructo.pilares.uniformizacao import uniformizar

    def dimensionar(k, aceita):
        try:
            return dimensionar_lance_do_modelo(_EDIFICIO_DO_PROCESSO, pilar, k[1], esforcos[k], opcoes=opcoes[k],
                                               metodo=metodo, restricao=aceita)
        except ValueError as exc:
            return exc
    return uniformizar(lances, lambda k: opcoes[k].criterio_lances(), dimensionar)


def _pesado(pilar) -> bool:
    """O lance vai pelo método da seção poligonal (circular, em L, U, T, poligonal), bem mais demorado (PG.5)."""
    return getattr(pilar, "forma", "Retangular") != "Retangular"


def _esbeltez_aproximada(pilar, lance_id, esforcos) -> float:
    """ℓ·√12 / menor lado do lance (só para a ordem de envio aos processos; 0 quando não se lê)."""
    try:
        lance = pilar.lance(lance_id.partition("#")[0])
        cotas = [e.cota for e in esforcos]
        return (max(cotas) - min(cotas)) * math.sqrt(12.0) / min(lance.b, lance.h)
    except (AttributeError, TypeError, ValueError, ZeroDivisionError):
        return 0.0


def dimensionar_pilares(edificio, esforcos: list[EsforcoPilar], *, opcoes=None,
                        metodo: str | None = None, processos: int = 1, andamento=None) -> dict:
    """{(id do pilar, lance): ResultadoPilar ou a exceção} de todos os lances com esforços de ELU. `opcoes`:
    `OpcoesPilar` para todos, ou uma função (pilar, id da planta) → `OpcoesPilar` (critérios por elemento).
    U.10b2n: depois do lance a lance, a uniformização entre os lances de cada pilar (`uniformizacao.uniformizar`, de
    cima para baixo pela cota da base), com os critérios do lance de baixo de cada par (D-228).
    `processos` > 1: o lance a lance (a primeira passada, cada lance independente) roda em paralelo em tantos
    processos; o resultado é o mesmo do serial (as mesmas chamadas, só em outro processo). A uniformização de cada
    pilar também vai aos processos (PG.13), com os lances do pilar em ordem. Desempenho do dimensionamento do edifício-modelo.
    `andamento(feitos, total)`: chamado a cada lance pronto da primeira passada (janela de andamento do processamento
    global, 22/11/2026); a exceção que ele levantar (cancelamento) interrompe o dimensionamento."""
    from estructo.pilares.uniformizacao import uniformizar
    pilares = {p.id: p for p in edificio.pilares}
    por: dict = {}
    for e in esforcos:
        if e.pilar in pilares:
            por.setdefault((e.pilar, e.lance), []).append(e)

    def opcoes_de(pid, lance_id):
        return (opcoes(pilares[pid], lance_id.partition("#")[0]) if callable(opcoes) else opcoes) or OpcoesPilar()

    def dimensionar(pid, lance_id, restricao=None):
        try:
            return dimensionar_lance_do_modelo(edificio, pilares[pid], lance_id, por[(pid, lance_id)],
                                               opcoes=opcoes_de(pid, lance_id), metodo=metodo, restricao=restricao)
        except ValueError as exc:                                 # SemArranjo, EsbeltezExcessiva, dimensões, forma
            return exc
    chaves = sorted(por)
    uniformizados: set = set()          # PG.13: pilares já uniformizados nos processos

    def avisar(feitos):
        if andamento is not None:
            andamento(feitos, len(chaves))
    if processos > 1 and len(chaves) > 1:
        from concurrent.futures import ProcessPoolExecutor
        from estructo.processos_trabalho import limitar_fios_de_algebra
        limitar_fios_de_algebra()                 # antes de abrir os processos (D-560)
        saida, ops = {}, {}
        for k in chaves:                          # opções no processo principal; o erro delas é o resultado do lance,
            try:                                  # como no serial
                ops[k] = opcoes_de(*k)
            except ValueError as exc:
                saida[k] = exc
        from estructo.pilares import ajuda_arranjos as aj
        n_proc = min(processos, len(chaves))
        gerente, canal = aj.abrir()               # G2 (12/12/2026)
        ex = ProcessPoolExecutor(n_proc, initializer=_iniciar_processo, initargs=(edificio, canal))
        completo = False
        try:
            from concurrent.futures import FIRST_COMPLETED, wait
            # PG.5 (28/11/2026): os lances de seção não retangular (método geral pela seção poligonal, dezenas de
            # segundos cada) entram primeiro na fila, para não ficarem sozinhos no fim com os outros processos parados.
            # Só a ordem de envio muda; cada lance é a mesma chamada e o resultado vai para a mesma chave.
            # G2c (12/12/2026): depois deles, os lances mais esbeltos (λ ≈ ℓ·√12/menor lado, só para a ordem): os de
            # λ > 90 vão ao método geral do lance, arranjo a arranjo, e eram a cauda do processamento (P20 da OBRA-3)
            fila = sorted(ops.items(), key=lambda ko: (_pesado(pilares[ko[0][0]]),
                                                       _esbeltez_aproximada(pilares[ko[0][0]], ko[0][1], por[ko[0]])),
                          reverse=True)
            fut = {ex.submit(_dimensionar_no_processo, pilares[k[0]], k[1], por[k], op, metodo): k
                   for k, op in fila}
            avisar(len(saida))
            # PG.13: a uniformização de cada pilar também nos processos (os pilares são independentes entre si; os
            # lances de um pilar seguem em ordem dentro do processo, como no serial). G2a (12/12/2026): cada pilar é
            # enviado assim que os lances DELE ficam prontos, sem esperar o lance mais lento do edifício (OBRA-3: os
            # outros dois processos ficavam parados 35 s esperando o P20); a mesma chamada, com os mesmos lances.
            cotas = cota_base(por)
            faltam: dict = {}
            for k in por:
                faltam[k[0]] = faltam.get(k[0], 0) + 1
            for k in saida:                           # lances cujas opções deram erro já estão prontos
                faltam[k[0]] -= 1
            futu = []

            def enviar_uniformizacao(pid):
                lances = sorted(((k, saida[k]) for k in por if k[0] == pid), key=lambda kr: -cotas[kr[0]])
                if len(lances) > 1 and _uniformiza(lances, ops):
                    uniformizados.add(pid)
                    futu.append(ex.submit(_uniformizar_no_processo, pilares[pid], lances,
                                          {k: por[k] for k, _r in lances}, {k: ops[k] for k, _r in lances}, metodo))
            for pid, n in faltam.items():
                if n == 0:
                    enviar_uniformizacao(pid)
            # G2: processo sem lance nem uniformização vira ajudante dos arranjos do lance que ainda roda
            # (`ajuda_arranjos.ajudar`); a vaga volta assim que houver tarefa real na fila
            ajudantes: dict = {}                  # vaga → futuro do ajudante
            pendentes = set(fut)
            pend_u: set = set()

            def ajustar_ajudantes():
                vagas = n_proc - len(pendentes) - len(pend_u)
                canal[1][("vagas",)] = max(vagas, 0)
                for v in range(max(vagas, 0)):
                    if v not in ajudantes:
                        ajudantes[v] = ex.submit(aj.ajudar, v)
            while pendentes or pend_u:
                pend_u.update(f for f in futu if not f.done())
                ajustar_ajudantes()
                prontos, _ = wait(pendentes | pend_u | set(ajudantes.values()), return_when=FIRST_COMPLETED)
                for f in prontos:
                    if f in pendentes:
                        pendentes.discard(f)
                        k = fut[f]
                        saida[k] = f.result()
                        avisar(len(saida))
                        faltam[k[0]] -= 1
                        if faltam[k[0]] == 0:
                            enviar_uniformizacao(k[0])
                            pend_u.update(f for f in futu if not f.done())
                            canal[1][("vagas",)] = max(n_proc - len(pendentes) - len(pend_u), 0)
                    elif f in pend_u:
                        pend_u.discard(f)
                    else:
                        f.result()                # o ajudante só sai sem erro (os erros ficam com o dono)
                        del ajudantes[next(v for v, a in ajudantes.items() if a is f)]
            canal[1][("fim",)] = True
            for a in ajudantes.values():
                a.result()
            for f in futu:
                saida.update(f.result())
            completo = True
        finally:
            if completo:
                ex.shutdown(wait=True, cancel_futures=True)
            else:       # cancelamento ou erro fora de ValueError: sobe sem esperar a fila nem os lances em curso (ES.6)
                from estructo.processos_trabalho import encerrar_processos
                encerrar_processos(ex)
            gerente.shutdown()
        saida = {k: saida[k] for k in chaves}
    else:
        saida = {}
        avisar(0)
        for k in chaves:
            saida[k] = dimensionar(*k)
            avisar(len(saida))
    for pid, lances in _lances_por_pilar(por, saida, cota_base(por)).items():
        if len(lances) > 1 and pid not in uniformizados and opcoes_de(*lances[-1][0]).uniformizar_lances:
            saida.update(uniformizar(lances, lambda k: opcoes_de(*k).criterio_lances(),
                                     lambda k, aceita: dimensionar(*k, restricao=aceita)))
    return saida


def _mapas_de_lances(projeto, edificio, esforcos) -> dict[str, dict]:
    """{pilar: {lance que atravessa um nível sem travamento: o lance do grupo}}, só dos pilares que têm algum."""
    from estructo.modelo import travamento_pilar as tp
    pilares = {p.id: p for p in edificio.pilares}
    mapas = {pid: tp.mapa_de_lances(edificio, pilares[pid], tp.unir_ligado(projeto, edificio, pilares[pid]))
             for pid in {e.pilar for e in esforcos} if pid in pilares}
    return {pid: m for pid, m in mapas.items() if m}


def lances_unidos(projeto, edificio, esforcos) -> dict[tuple[str, str], tuple[str, str]]:
    """{(pilar, lance): (pilar, lance do grupo)} do que `unir_lances_sem_travamento` une."""
    return {(pid, lance): (pid, alvo) for pid, m in _mapas_de_lances(projeto, edificio, esforcos).items() for lance, alvo in m.items()}


def unir_lances_sem_travamento(projeto, edificio, esforcos: list[EsforcoPilar]) -> list[EsforcoPilar]:
    """EO.5 (Eng. Rodrigo, 07/12/2026, D-1360): os esforços dos lances que atravessam um nível sem viga nem laje
    (`modelo.travamento_pilar`) passam a ser de um lance só, o de cima do grupo (D-590). No lance contínuo: a base é a
    do lance de baixo e o topo é o do lance de cima; com isso o comprimento do lance, e o ℓe = β·ℓ da 15.6, vão de um
    nível travado ao outro (Superior → Cobertura da OBRA-3: 2,25 + 1,00 = 3,25 m).
    O nível sem travamento não recebe carga transversal (nenhuma viga nem laje chega nele; o peso próprio é axial): o
    momento de 1ª ordem é linear entre a base e o topo e as estações dos dois lados do nível não entram (se entrassem, o
    ruído numérico do pórtico em relação à reta ligaria a «carga no vão», αb = 1 da 15.8.2, sem carga nenhuma).
    Intermediárias que os lances já tinham (rebaixo, nível auxiliar) continuam; o motor aceita uma por combinação: a de
    maior momento resultante, CONSERVADOR (D-1361). Sem nenhum grupo, a lista volta igual."""
    mapas = _mapas_de_lances(projeto, edificio, esforcos)
    if not mapas:
        return list(esforcos)
    grupos: dict = {}
    saida = []
    for e in esforcos:
        m = mapas.get(e.pilar)
        alvo = m.get(e.lance) if m else None
        if alvo is None and not (m and e.lance in m.values()):
            saida.append(e)
            continue
        grupos.setdefault((e.pilar, alvo or e.lance, e.combinacao, e.estado_limite), []).append(e)
    for (pid, alvo, _c, _el), es in grupos.items():
        base = min((e for e in es if e.estacao == "base"), key=lambda e: e.cota)
        topo = max((e for e in es if e.estacao == "topo"), key=lambda e: e.cota)
        meio = [e for e in es if e.estacao == "intermediaria"]
        # U.11d5: no nível que não trava, as lâminas se ligam de novo: vão as pontas de cada trecho; sem todas, só a resultante
        trechos = _trechos_unidos(es)
        saida += [replace(base, lance=alvo, laminas=trechos and trechos[0][0]),
                  replace(topo, lance=alvo, laminas=trechos and trechos[-1][1], trechos=trechos)]
        if meio:
            m = max(meio, key=lambda e: (math.hypot(e.Mx, e.My), e.N))
            saida.append(replace(m, lance=alvo, estacao="intermediaria", laminas=None))
    return saida


def _trechos_unidos(esforcos) -> tuple | None:
    """U.11d5 (D-4640): o `EsforcoPilar.trechos` do lance contínuo, com os dos lances dele de baixo para cima. None quando algum deles
    não tem os esforços por lâmina inteiros ou tem outras lâminas (as faixas importadas podem mudar de um lance para o outro)."""
    def assinatura(laminas):
        return {x.lamina: x.faixa and tuple(round(v, 3) for v in x.faixa) for x in laminas}
    por: dict = {}
    for e in esforcos:
        por.setdefault(e.lance, {})[e.estacao] = e
    trechos = []
    for est in sorted(por.values(), key=lambda est: est["base"].cota):
        do_lance = trechos_das_laminas(est["base"], est.get("topo"), "intermediaria" in est)
        if not do_lance:
            return None
        # o lance contínuo na etapa de montagem (PRE.10) vem repetido em cada lance do modelo: os trechos dele entram uma vez
        trechos += [t for t in do_lance if t not in trechos]
    iguais = assinatura(trechos[0][0])
    return tuple(trechos) if all(assinatura(p) == iguais for trecho in trechos for p in trecho) else None


def cota_base(por: dict) -> dict:
    """{(pilar, lance): cota da base do lance} pelos esforços (estação "base")."""
    return {k: min((e.cota for e in es if e.estacao == "base"), default=0.0) for k, es in por.items()}


def _lances_por_pilar(por: dict, saida: dict, cota: dict) -> dict:
    """{pilar: [(chave, resultado)] de cima para baixo}, na ordem dos pilares de `por`."""
    lances: dict = {}
    for k in por:
        lances.setdefault(k[0], []).append((k, saida[k]))
    return {pid: sorted(ls, key=lambda kr: -cota[kr[0]]) for pid, ls in lances.items()}


def _uniformiza(lances, ops) -> bool:
    """Todas as opções do pilar lidas (senão o serial, que dá o erro como antes) e a uniformização ligada nas do lance
    de baixo (PG.13)."""
    return all(k in ops for k, _r in lances) and ops[lances[-1][0]].uniformizar_lances


def com_o_quase_permanente(snap, resultados, combs, esforcos: list) -> list:
    """D-3511 (VI.11g4): cada esforço de ELU com o N da combinação quase permanente na mesma estação (`EsforcoPilar.n_qp`,
    o Nsg da fluência da 15.8.4), o maior entre as quase permanentes do pórtico principal. Sem combinação quase
    permanente os esforços ficam como estavam (vale a hipótese da D-229: Nd/1,4)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.cargas import QUASE_PERMANENTE
    qp = [c for c in combs if c.finalidade == QUASE_PERMANENTE]
    if not qp:
        return esforcos
    maior: dict = {}

    def da_lamina(x):
        return x.pilar, x.lance, x.estacao, round(x.cota, 6)

    def com_n_qp(laminas):
        return tuple(replace(x, n_qp=maior.get((*da_lamina(x), x.lamina))) for x in laminas)
    for e in cm.esforcos_de_pilares(snap, resultados, qp):
        k = (e.pilar, e.lance, e.estacao, round(e.cota, 6))
        maior[k] = max(maior.get(k, 0.0), e.N)
        for x in (*(e.laminas or ()), *(x for trecho in e.trechos or () for p in trecho for x in p)):      # U.11d2, U.11d5
            kx = (*da_lamina(x), x.lamina)                 # no nó interno, o maior dos dois lados dele
            maior[kx] = max(maior.get(kx, 0.0), x.N)
    saida = []
    for e in esforcos:
        k = (e.pilar, e.lance, e.estacao, round(e.cota, 6))
        saida.append(replace(e, n_qp=maior.get(k), laminas=com_n_qp(e.laminas) if e.laminas else None,
                             trechos=e.trechos and tuple((com_n_qp(a), com_n_qp(b)) for a, b in e.trechos)))
    return saida


def processar_pilares(projeto, edificio, snap, resultados, combinacoes, segunda_ordem: dict | None = None, *,
                      metodo: str | None = None, processos: int = 1, andamento=None, extras=()) -> dict:
    """Passo dos pilares no processamento (U.10b2j): os `EsforcoPilar` das combinações de ELU do pórtico
    (`analitico.combinacoes.esforcos_de_pilares`, com a 2ª ordem global de `segunda_ordem`, S.6) e o
    `dimensionar_pilares` com as opções da Central de critérios no ponto de cada pilar (edifício, planta, elemento).
    A saída é `resultados[avisos.PILARES]` do `avisos.montar_central`. Erro da leitura dos esforços (por exemplo a
    2ª ordem global recusada, S6-SEGUNDA-ORDEM-RECUSADA) sobe para quem processa."""
    from estructo.analitico.combinacoes import esforcos_de_pilares
    from estructo.fundacoes.blocos.cargas import ELU
    elu = [c for c in combinacoes if c.finalidade == ELU]
    # D-996: `extras` são esforços de outro modelo (o pórtico com a viga de transição enrijecida) que entram na
    # envoltória do dimensionamento junto com os deste
    esforcos = esforcos_de_pilares(snap, resultados, elu, segunda_ordem) + list(extras)
    esforcos = com_o_quase_permanente(snap, resultados, combinacoes, esforcos)             # D-3511
    esforcos = unir_lances_sem_travamento(projeto, edificio, esforcos)      # EO.5, D-1360
    return processar_esforcos(projeto, edificio, esforcos, metodo=metodo, processos=processos, andamento=andamento)


def processar_esforcos(projeto, edificio, esforcos: list, *, metodo: str | None = None, processos: int = 1,
                       andamento=None) -> dict:
    """`dimensionar_pilares` com as opções da Central de critérios no ponto de cada pilar; não lê o pórtico (PG.63)."""
    from estructo.pilares.opcoes import opcoes_dos_criterios
    criterios = getattr(projeto, "criterios", ()) or ()

    def opcoes(pilar, planta):
        return opcoes_dos_criterios(criterios, edificio.norma, edificio=edificio.id, pavimento=planta,
                                    elemento=pilar.id)
    from estructo.processos_trabalho import sem_copiar_o_principal
    with sem_copiar_o_principal():                # PG.59
        return dimensionar_pilares(edificio, esforcos, opcoes=opcoes, metodo=metodo, processos=processos,
                                   andamento=andamento)
