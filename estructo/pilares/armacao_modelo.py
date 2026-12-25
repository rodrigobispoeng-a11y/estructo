"""U.13b: armação de um pilar do modelo a partir do dimensionamento dos lances (`dimensionamento.dimensionar_pilares`),
com as regras do U.13a (`armacao.armar_pilar`). Sem Qt; m, kN, mm nas bitolas.

- lances do pilar na ordem das cotas (de baixo para cima), com as cotas da base e do topo dos `EsforcoPilar` de ELU
  de cada lance (as mesmas do dimensionamento; com o pavimento tipo, uma ocorrência "planta#n" por lance);
- nível do lance: o nome da ocorrência de pavimento (`Edificio.instancias`, "Tipo 2" no tipo) cuja cota é a do topo
  do lance (o do título da prancha, "Lances i - j"); sem ocorrência nessa cota, o id do lance;
- de cada `ResultadoPilar`: a seção b × h do lance, o arranjo (n barras de bitola única) e o estribo adotado
  (`transversal.EstriboLance`: φt e s). Seção b × h e cobrimento da ocorrência do lance (`pavimento_tipo.ler`, com
  as exceções dela, como o dimensionamento); cobrimento diferente entre lances fica recusado. Aço do estribo:
  HIPÓTESE CA-60 no φ5 (a NBR 7480 só tem φ5 em CA-60) e CA-50 nas outras bitolas (há φ6 e φ8 em CA-60: a escolha
  do aço será critério); nos dois o fywd da emenda é limitado a 435 MPa (17.4.2.2) e o dimensionamento usa
  fywk = 500, então muda só o pino de dobra do estribo;
- barras tracionadas no lance (escolhe o traspasse da 9.5.2.2 em vez da 9.5.2.3): o plano de deformação em
  equilíbrio (`concreto.secao.equilibrio`) de cada seção verificada do lance (todas as combinações de ELU e
  estações), na seção com as barras adotadas; alguma barra com ε < 0 (tração) em alguma delas → tracionadas.
  Seção sem equilíbrio (não deveria acontecer num lance que passou) conta como tracionada (CONSERVADOR). Lance com
  torção (parte das longitudinais é a Asl de torção, tracionada na treliça: 17.5.1.6 e 17.7.1.2) e lance de
  pilar-parede com as faixas da 15.9.3 (os momentos localizados das faixas não estão nas seções verificadas) contam
  como tracionados (CONSERVADOR);
- fck da armação: o menor dos lances (o traspasse cresce com o fck menor: CONSERVADOR); cobrimento da ocorrência de cada
  lance (`dimensionamento.cobrimento_do_pilar`), o mesmo em todos.
Pilar circular (U.13e3c1): D = b da ocorrência, `forma="circular"`, sem arranjo por face ((0, 0) no
`arranjos_do_modelo`).
Pilar em L e em U (U.13e3e2, D-316): os retângulos da seção da calculadora (`transversal_poligonal._caixas`, um
estribo fechado cada) e as barras do arranjo poligonal, girados para os eixos locais do pilar e com a origem no canto de baixo à
esquerda da caixa envolvente; (0, 0) no `arranjos_do_modelo`.
Ficam recusados (`ArmacaoNaoCoberta`, com o motivo): lance sem dimensionamento (a exceção dele), forma poligonal ou
outra (U.13e3), L ou U sem abas, e lances que não se encadeiam (lance do meio sem esforços).
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import replace
from itertools import pairwise

from estructo.modelo.pre_moldado import fck_do_pilar
from estructo.pilares.armacao import (
    ArmacaoNaoCoberta,
    ArmacaoPilar,
    LanceArmacao,
    armar_pilar,
)

TOL_COTA = 1e-6


# PG.25 (11/12/2026): `lances_de_armacao` roda 3× por pilar no detalhamento (lances, arranjos, armação) e cada vez
# refazia o equilíbrio de todas as seções verificadas do lance. Dentro de `tracionadas_guardadas()` a resposta fica
# guardada pelo próprio `ResultadoPilar` (mesmo objeto → mesma conta, resultado idêntico).
_TRACAO_GUARDADA: dict | None = None


@contextmanager
def tracionadas_guardadas():
    """Guarda `barras_tracionadas` por resultado enquanto durar o bloco (aninhado: vale o de fora)."""
    global _TRACAO_GUARDADA
    if _TRACAO_GUARDADA is not None:
        yield
        return
    _TRACAO_GUARDADA = {}
    try:
        yield
    finally:
        _TRACAO_GUARDADA = None


def barras_tracionadas(resultado) -> bool:
    """Alguma barra do arranjo adotado com tração (ε < 0) em alguma seção verificada do lance; torção e faixas do
    pilar-parede contam como tração (cabeçalho)."""
    memo = _TRACAO_GUARDADA
    if memo is None:
        return _barras_tracionadas(resultado)
    guardado = memo.get(id(resultado))
    if guardado is None or guardado[0] is not resultado:    # o objeto fica vivo no memo: o id não se repete
        guardado = memo[id(resultado)] = (resultado, _barras_tracionadas(resultado))
    return guardado[1]


def _tracionadas_do_lote(lote: list) -> list[bool]:
    """Processo de trabalho de `guardar_tracionadas`: a mesma conta de `barras_tracionadas`, lance a lance."""
    return [_barras_tracionadas(r) for r in lote]


def guardar_tracionadas(resultados, processos: int, minimo_secoes: int = 20000, executor=None) -> int:
    """PG.25: dentro de `tracionadas_guardadas()`, faz `barras_tracionadas` de todos os `resultados` (valores de
    `ProcessamentoPilares.resultados`) em `processos` processos de trabalho e guarda as respostas. É a mesma função,
    só em paralelo: o detalhe sai igual. Com 1 processo, sem memo ativo ou com menos de `minimo_secoes` seções a
    verificar (abrir os processos custaria mais), não faz nada e a conta fica para quando o detalhe pedir. Devolve
    quantos lances guardou."""
    memo = _TRACAO_GUARDADA
    if memo is None or processos <= 1:
        return 0
    pend = [r for r in resultados if getattr(getattr(r, "escolha", None), "resultado", None) is not None
            and memo.get(id(r), (None,))[0] is not r]
    if not pend or sum(len(r.escolha.resultado.verificadas) for r in pend) < minimo_secoes:
        return 0
    # os lances com mais seções primeiro, um lance por tarefa (os todo comprimidos verificam todas as seções)
    pend.sort(key=lambda r: -len(r.escolha.resultado.verificadas))
    if executor is not None:                 # PG.27: os processos do detalhamento, que já existem
        for r, (t,) in zip(pend, executor.map(_tracionadas_do_lote, [[r] for r in pend]), strict=True):
            memo[id(r)] = (r, t)
        return len(pend)
    from concurrent.futures import ProcessPoolExecutor
    from estructo.processos_trabalho import limitar_fios_de_algebra, preparar_processo_de_trabalho
    limitar_fios_de_algebra()
    with ProcessPoolExecutor(min(processos, len(pend)), initializer=preparar_processo_de_trabalho) as ex:
        respostas = ex.map(_tracionadas_do_lote, [[r] for r in pend])
        for r, (t,) in zip(pend, respostas, strict=True):
            memo[id(r)] = (r, t)
    return len(pend)


def _barras_tracionadas(resultado) -> bool:
    from estructo.concreto.secao.equilibrio import equilibrio
    t = getattr(resultado, "transversal", None)
    if getattr(resultado, "torcao_no_arranjo", None) or (t is not None and getattr(t, "asl_torcao", 0.0) > 0.0):
        return True                                               # CONSERVADOR (cabeçalho)
    if getattr(resultado, "faixas", ()):
        return True                                               # CONSERVADOR (cabeçalho)
    secao = resultado.escolha.secao
    for v in resultado.escolha.resultado.verificadas:
        s = v.secao
        r = equilibrio(secao, s.n, s.mx, s.my)
        if not r.convergiu:
            return True                                           # CONSERVADOR (cabeçalho)
        if any(r.plano.em(b.x, b.y) < -1e-9 for b in secao.barras):
            return True
    return False


def aco_do_estribo(phi_t_mm: float) -> str:
    return "CA-60" if abs(phi_t_mm - 5.0) < 1e-9 else "CA-50"


def _cotas(esforcos, pid: str) -> dict:
    """{lance: (cota da base, cota do topo)} pelos `EsforcoPilar` de ELU do pilar."""
    por: dict = {}
    for e in esforcos:
        if e.pilar == pid and e.estado_limite == "ELU":
            por.setdefault(e.lance, []).append(e)
    out = {}
    for lance, es in por.items():
        base = [e.cota for e in es if e.estacao == "base"]
        topo = [e.cota for e in es if e.estacao == "topo"]
        if base and topo:
            out[lance] = (min(base), max(topo))
    return out


def _ao_longo_do_eixo(edificio, pilar):
    """D-576: no pilar inclinado as cotas dos lances passam a medir ao longo do eixo, a partir da base dele:
    z' = z_base + (z − z_base) · L/H. Os comprimentos de barras e estribos saem em verdadeira grandeza (o detalhe é o
    do pilar rebatido no plano vertical do eixo). No pilar vertical, a identidade."""
    from estructo.modelo import pilar_inclinado as pi
    est = getattr(pilar, "estiramento", None)
    if not (getattr(pilar, "inclinado", False) and est):
        return lambda z: z
    nv = pi.niveis(edificio, pilar)
    zb, k = (nv[0] if nv else 0.0), est[0]
    return lambda z: zb + (z - zb) * k


def _nivel(edificio, cota_topo: float, lance_id: str) -> str:
    """Nome da ocorrência de pavimento na cota do topo (`Edificio.instancias`: "nome k" no pavimento tipo); sem
    ocorrência nessa cota, o id do lance."""
    inst = next((i for i in edificio.instancias() if abs(i.cota - cota_topo) < TOL_COTA), None)
    if inst is not None and inst.nome:
        return inst.nome
    # topo fora da cota de uma ocorrência (desnível no topo): a planta do lance pelo id ("planta" ou "planta#k",
    # D-590), nunca o id cru no desenho
    pav, _, k = str(lance_id).partition("#")
    ocorrencias = edificio.instancias_de(pav)
    if ocorrencias:
        idx = int(k) - 1 if k.isdigit() and 0 < int(k) <= len(ocorrencias) else 0
        return ocorrencias[idx].nome or lance_id
    return lance_id


def numeros_do_lance(edificio, cota_base: float, cota_topo: float) -> tuple:
    """D-1360: (nº do lance do edifício na base, nº no topo) pelas ocorrências de pavimento nas cotas
    (`Edificio.instancias`, de baixo para cima; o lance k chega à ocorrência k): o lance contínuo do Hall da OBRA-3
    (Superior → Cobertura) é o (3, 4). () sem ocorrência numa das cotas."""
    inst = edificio.instancias()
    # a ocorrência mais próxima de cada cota: o desnível de topo/base e o 1º lance nascendo abaixo da fundação não
    # tiram o lance da planta a que pertence
    if not inst:
        return ()
    i0 = min(range(len(inst)), key=lambda k: abs(inst[k].cota - cota_base))
    i1 = min(range(len(inst)), key=lambda k: abs(inst[k].cota - cota_topo))
    return () if i1 <= i0 else (i0 + 1, i1)


def _chaves(pilar, resultados: dict, cotas: dict) -> list:
    """Chaves (pilar, lance) dos resultados do pilar com esforços, de baixo para cima."""
    return sorted((k for k in resultados if k[0] == pilar.id and k[1] in cotas), key=lambda k: cotas[k[1]][0])


def arranjos_do_modelo(edificio, pilar, resultados: dict, esforcos) -> list[tuple[int, int]]:
    """(nx, ny) do arranjo adotado em cada lance, na ordem de `lances_de_armacao` (barras por face paralela a x, ao
    longo de b, e por face paralela a y, cantos incluídos; `arranjos.ArranjoRetangular`): o `arranjos` que o
    `aplicacoes.pilar_desenho.documento` pede. Valida os lances como `lances_de_armacao`."""
    lances_de_armacao(edificio, pilar, resultados, esforcos)
    cotas = _cotas(esforcos, pilar.id)
    from estructo.pilares.poligono_equivalente import forma_do_pilar
    if forma_do_pilar(pilar) in ("Circular", "Em L", "Em U", "Em T"):   # sem arranjo por face (U.13e3c1, U.13e3e2)
        return [(0, 0)] * len(_chaves(pilar, resultados, cotas))
    return [(resultados[k].escolha.arranjo.nx, resultados[k].escolha.arranjo.ny)
            for k in _chaves(pilar, resultados, cotas)]


def origem_do_lance(pilar, b: float, h: float) -> tuple[float, float]:
    """Canto de baixo à esquerda da seção b × h (m, eixos locais) em relação ao ponto de inserção do pilar, pela
    `insercao` (Centro, Canto 1 a 4; `geometria.solidos`): a referência comum dos lances na variação de seção
    (fatia 5 de pilares). Mesma inserção em todos os lances: a seção que muda cresce/encolhe a partir dela."""
    from estructo.geometria.solidos import _CANTOS
    fx, fy = _CANTOS.get(pilar.insercao, (0.0, 0.0))
    return (-(fx + 0.5) * b, -(fy + 0.5) * h)


def lances_de_armacao(edificio, pilar, resultados: dict, esforcos) -> tuple[list[LanceArmacao], float]:
    """(`LanceArmacao` de cada lance dimensionado do pilar, de baixo para cima; cobrimento, m)."""
    cotas = _cotas(esforcos, pilar.id)
    chaves = _chaves(pilar, resultados, cotas)
    if not chaves:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: nenhum lance dimensionado")
    # D-2061: o «Poligonal» do TQS que é retângulo, L, U ou T arma como essa forma
    from estructo.pilares.poligono_equivalente import equivalente, forma_do_pilar
    forma = forma_do_pilar(pilar)
    if forma not in ("Retangular", "Circular", "Em L", "Em U", "Em T"):
        raise ArmacaoNaoCoberta(f"{pilar.nome}: pilar {pilar.forma.lower()} (armação no U.13e3)")
    circular = forma == "Circular"
    poligonal = forma in ("Em L", "Em U", "Em T")
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    out = []
    for a, b in pairwise(chaves):
        if abs(cotas[a[1]][1] - cotas[b[1]][0]) > TOL_COTA:
            raise ArmacaoNaoCoberta(f"{pilar.nome}: lances {a[1]} e {b[1]} não se encadeiam (lance sem esforços?)")
    esticar = _ao_longo_do_eixo(edificio, pilar)
    for k in chaves:
        lance_id = k[1]
        r = resultados[k]
        if isinstance(r, Exception):
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem dimensionamento ({r})")
        arr = r.escolha.arranjo
        canto = getattr(arr, "bitola_canto_mm", None)      # bitola mista nos cantos (U.10b2b, U.13e3d)
        t = r.transversal
        if t is None or t.phi_t is None:
            raise ArmacaoNaoCoberta(f"{pilar.nome}, lance {lance_id}: sem estribo adotado")
        planta, _, n = lance_id.partition("#")
        ocorrencia = pt.ler(pilar, planta, int(n) if n else 1)
        geo_pilar, lance = equivalente(ocorrencia, ocorrencia.lance(planta))
        base, topo = cotas[lance_id]
        nivel = _nivel(edificio, topo, lance_id)
        numeros = numeros_do_lance(edificio, base, topo)
        base, topo = esticar(base), esticar(topo)
        if poligonal:
            out.append((replace(_lance_poligonal(geo_pilar, lance, r, nivel, base, topo, t,
                                                 cobrimento_do_pilar(edificio, ocorrencia),
                                                 giro_planta=_giro_do_poligono(ocorrencia, geo_pilar)),
                                numeros=numeros, lance_id=lance_id),
                        cobrimento_do_pilar(edificio, ocorrencia)))
            continue
        # circular: D = b (K.2e1, D-81), sem arranjo por face
        h = lance.b if circular else lance.h
        out.append((LanceArmacao(nivel, base, topo, lance.b, h, arr.n_barras,
                                 arr.bitola_mm, t.phi_t, t.s / 1000.0, tracionadas=barras_tracionadas(r),
                                 aco_estribo=aco_do_estribo(t.phi_t),
                                 arranjo=None if circular else (arr.nx, arr.ny),
                                 forma="circular" if circular else "retangular", bitola_canto_mm=canto,
                                 origem=(0.0, 0.0) if circular else origem_do_lance(geo_pilar, lance.b, h),
                                 numeros=numeros, **_grampos_do_editor(pilar, lance_id)),
                    cobrimento_do_pilar(edificio, ocorrencia)))
    cobs = {round(c, 6) for _, c in out}
    if len(cobs) > 1:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: cobrimento diferente entre os lances (U.13e)")
    return [la for la, _ in out], out[0][1]


def _grampos_do_editor(pilar, lance_id: str) -> dict:
    """Os campos do `LanceArmacao` com os grampos pedidos no editor de armaduras (`Pilar.grampos_editor`)."""
    g = (getattr(pilar, "grampos_editor", None) or {}).get(lance_id) or {}
    return {"lance_id": lance_id, "grampos_todas": bool(g.get("todas")),
            "grampos_extra": tuple((str(e[0]), *(int(k) for k in e[1:])) for e in g.get("pares", ())),
            "estribos_extra": tuple((str(e[0]), *(int(k) for k in e[1:])) for e in g.get("estribos", ()))}


def _girar(pts, giro: float) -> list:
    """Pontos girados de `giro` graus (múltiplo de 90°, anti-horário), com contas exatas nos quartos de volta."""
    k = round(giro / 90.0) % 4
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


def _giro_do_poligono(original, equivalente) -> float:
    """D-2283: graus (múltiplo de 90°) do pilar «Poligonal» reconhecido (D-2061) até a posição do polígono na planta:
    o reconhecimento põe a seção nos eixos da forma (ângulo dela até os eixos do polígono), e o detalhe mostra a
    seção como o polígono (como o retângulo, nos eixos do próprio pilar). Fora do polígono, ou giro que não é quarto de volta, 0."""
    if getattr(original, "forma", None) != "Poligonal" or getattr(equivalente, "forma", None) == "Poligonal":
        return 0.0
    g = math.degrees(float(equivalente.angulo or 0.0)) % 360.0      # o polígono é dado nos eixos do pilar
    k = round(g / 90.0)
    return 90.0 * (k % 4) if abs(g - 90.0 * k) < 1e-6 else 0.0


def _lance_poligonal(pilar, lance, r, nivel: str, base: float, topo: float, t, cobrimento: float,
                     giro_planta: float = 0.0) -> LanceArmacao:
    """U.13e3e2: `LanceArmacao` da L ou da U com os retângulos dos estribos (`caixas`) e as barras do arranjo
    (`barras_xy`), nos eixos locais do pilar (a seção da calculadora girada do `giro` do `geometria_do_lance`) e com a
    origem no canto de baixo à esquerda da caixa envolvente. `giro_planta`: quarto de volta a mais do pilar
    «Poligonal» reconhecido, para a seção sair como na planta (D-2283)."""
    from estructo.pilares.dimensionamento import (
        FormaNaoDimensionada,
        aba_da_direita,
        geometria_do_lance,
    )
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    from estructo.pilares.transversal_poligonal import _caixas
    try:
        forma, b, h, ex, ey, giro = geometria_do_lance(pilar, lance)
    except FormaNaoDimensionada as exc:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: {exc}") from exc
    giro += giro_planta
    e2, h2 = aba_da_direita(pilar, lance)
    arr = r.escolha.arranjo
    if getattr(arr, "bitola_canto_mm", None) is not None:
        raise ArmacaoNaoCoberta(f"{pilar.nome}: pilar {pilar.forma.lower()} com bitola de canto diferente")
    contorno = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=b, h=h, esp_x=ex, esp_y=ey, esp_x2=e2,
                                                   h2=h2))[0][0]
    # contorno e barras no centroide; a caixa da calculadora começa no mínimo do contorno
    x0, y0 = min(x for x, _ in contorno), min(y for _, y in contorno)
    barras = [(br.x - x0, br.y - y0) for br in arr.barras(r.escolha.secao, cobrimento=cobrimento,
                                                         estribo_mm=t.phi_t)]
    # os retângulos da torção (`transversal_poligonal._caixas`): pernas e abas até a base, um estribo fechado cada
    cantos = [_girar([(c[0], c[1]), (c[2], c[3])], giro) for c in _caixas(forma, b, h, ex, ey, e2, h2)]
    # a caixa envolvente pelos próprios retângulos: na U, h é a aba da esquerda e a da direita pode ser mais alta
    caixa = [q for p in cantos for q in p]
    gx, gy = min(x for x, _ in caixa), min(y for _, y in caixa)
    largura, altura = max(x for x, _ in caixa) - gx, max(y for _, y in caixa) - gy
    caixas = tuple((min(p[0][0], p[1][0]) - gx, min(p[0][1], p[1][1]) - gy, max(p[0][0], p[1][0]) - gx,
                    max(p[0][1], p[1][1]) - gy) for p in cantos)
    barras_xy = tuple((x - gx, y - gy) for x, y in _girar(barras, giro))
    return LanceArmacao(nivel, base, topo, largura, altura, arr.n_barras, arr.bitola_mm, t.phi_t, t.s / 1000.0,
                        tracionadas=barras_tracionadas(r), aco_estribo=aco_do_estribo(t.phi_t), arranjo=None,
                        forma=forma, caixas=caixas, barras_xy=barras_xy)


def armar_pilar_do_modelo(edificio, pilar, resultados: dict, esforcos, *, prolongamento_topo: float,
                          embutimento_arranque: float | None = None, n_phi: int | None = None,
                          engarrafamento_inclinacao: float = 0.0, **opcoes) -> ArmacaoPilar:
    """`ArmacaoPilar` do pilar do modelo com os `resultados` do `dimensionar_pilares` e os `esforcos` (ELU) que os
    geraram. `prolongamento_topo`, `embutimento_arranque` e `engarrafamento_inclinacao` (critério
    `pilares_engarrafamento_inclinacao`) e as `opcoes` (`estribos_traspasse`, D-356) como no `armacao.armar_pilar`."""
    from estructo.modelo import pavimento_tipo as pt
    lances, cobrimento = lances_de_armacao(edificio, pilar, resultados, esforcos)
    fcks = []
    for k in (k for k in resultados if k[0] == pilar.id):
        planta, _, n = k[1].partition("#")
        p = pt.ler(pilar, planta, int(n) if n else 1)
        pav = next((x for x in edificio.pavimentos if x.id == planta), None)
        if pav is not None:
            fcks.append(fck_do_pilar(edificio, p, pav))
    kw = dict(opcoes) if n_phi is None else {"n_phi": n_phi, **opcoes}
    return armar_pilar(lances, fck=min(fcks), cobrimento=cobrimento,
                       prolongamento_topo=prolongamento_topo, embutimento_arranque=embutimento_arranque,
                       engarrafamento_inclinacao=engarrafamento_inclinacao, **kw)
