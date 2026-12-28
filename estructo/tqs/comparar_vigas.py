"""T.12a (pedido do Eng. Rodrigo em 26/11/2026): resultados de vigas do TQS × do Estructo, por viga e por vão. Sem Qt.

O TQS é a referência de comparação, mas não é gabarito: cada linha mostra os dois números, a diferença e se ela está
dentro das tolerâncias v1 aprovadas (`docs/validacao/TOLERANCIAS.md`), e cada viga leva o quadro das hipóteses dos
dois lados (modelo, estado dos esforços, nós, materiais, cobrimento, cisalhamento, medida do vão). Uma diferença que
vem de hipótese diferente aparece como tal; não vira regra geral nem «erro» de um dos lados.

Equivalência das grandezas (o que se compara com o quê):
- Esforços: o TQS dá a envoltória ELU1 dividida pelo ponderador de referência (1,4 por padrão; docs.tqs.com.br ids
  3148 e 3673) nos 13 pontos do vão; do Estructo vem a envoltória ELU da viga (`ResultadoViga.envoltoria`, já com o δ
  quando há redistribuição) dividida pelo mesmo γf. Pontos: i/12 do vão nos dois, cada um com o seu vão (TQS entre
  eixos efetivos de apoio, Estructo entre eixos dos apoios); a diferença de vão aparece numa linha própria.
- Reações: máxima e mínima entre as combinações ELU (÷ γf), pelos saltos do cortante dentro do apoio
  (`vigas.esforcos.reacao_dentro_do_apoio`, VI.10b7); com menos de duas estações nele, pelo salto no centro.
- Flexão: As do TQS (calculado, com o mínimo) × `as_adotada` (máximo entre o calculado e o mínimo) da seção do
  Estructo: positivo do vão e negativo de cada apoio (o TQS dá um negativo por lado do apoio; os dois se comparam com
  o mesmo negativo do Estructo).
- Cisalhamento: maior Vsd e maior Asw (cisalhamento + torção) do vão; o mínimo; o estribo escolhido.

Unidades internas (ADR-0001): kN, kN·m, m; As em cm² e Asw em cm²/m, como nas duas listagens. tf → kN pelo fator do
caso (D-17, 9,80665 por padrão).
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field

from estructo.tqs import normalizar_nome
from estructo.tqs.resultados_vigas import (
    PONTOS,
    Relger,
    Tev,
    VaoEsforcosTQS,
    VigaEsforcosTQS,
    ler_tev,
    vao_tev_correspondente,
)
from estructo.unidades import KN_POR_TF
from estructo.vigas.esforcos import reacao_dentro_do_apoio
from estructo.vigas.dimensionamento import valor_na_janela

GAMA_F = 1.4                         # ponderador de referência do TQS (padrão) e γf do Estructo nas vigas

# TOLERANCIAS.md v1, seção 2: (rtol, fração de max_grupo no piso físico, mínimo absoluto do piso)
TOL_REACAO = (0.01, 0.005, 0.0)      # item 5
TOL_ESFORCO = (0.02, 0.01, 0.0)      # item 8
TOL_AS = (0.03, 0.02, 0.05)          # item 13 (cm²)
TOL_ITEM = {TOL_REACAO: "item 5", TOL_ESFORCO: "item 8", TOL_AS: "item 13"}

OK, FORA, INFO, SEM_PAR = "dentro", "fora", "informativo", "sem par"


@dataclass(frozen=True)
class Linha:
    viga: str
    vao: int | None
    grupo: str                       # «Geometria», «Esforços», «Reações», «Flexão», «Cisalhamento»
    grandeza: str                    # «Mk+ máx», «As apoio esq.»...
    unidade: str
    tqs: float | None
    estructo: float | None
    texto_tqs: str = ""              # para valores não numéricos (barras, estribo)
    texto_estructo: str = ""
    situacao: str = INFO
    criterio: str = ""               # tolerância aplicada ou motivo de ser só informativo
    # D-2353 (Eng. Rodrigo, 16/12/2026): folga absoluta medida no próprio TQS (momentos de pilar: |caso 1 − soma dos
    # casos 2 a 4| do FOR*.RSX); a diferença que cabe nela não conta, no julgamento nem no placar
    folga: float = 0.0
    # TOLERANCIAS v1, seção 1: meia unidade da última casa que a listagem do TQS imprime (o «arredondamento da fonte»
    # do atol); o julgamento já o usava, o placar passa a descontá-lo também (D-2354)
    arredondamento: float = 0.0
    # D-2598: (grandeza, |T|) que entram no «maior |T| da grandeza na obra» do placar no lugar de |tqs|; vazio = |tqs|
    escalas: tuple[tuple[str, float], ...] = ()

    @property
    def diferenca(self) -> float | None:
        if self.tqs is None or self.estructo is None:
            return None
        return self.estructo - self.tqs

    @property
    def diferenca_pct(self) -> float | None:
        d = self.diferenca
        if d is None or abs(self.tqs) < 1e-9:
            return None
        return 100.0 * d / abs(self.tqs)


@dataclass(frozen=True)
class Hipotese:
    item: str
    tqs: str
    estructo: str
    igual: bool | None = None        # quando o texto difere só na unidade (fck em kgf/cm² × MPa)

    @property
    def iguais(self) -> bool:
        if self.igual is not None:
            return self.igual
        return self.tqs.strip().lower() == self.estructo.strip().lower()


def _asw_sem_suspensao(trecho) -> float:
    """cm²/m do trecho do RELGER sem a suspensão (D-2989): o «Asw[C+T]» do TQS soma o «AsSus» dos trechos junto da viga que se
    apoia (OBRA-10, V320 vão 2: 3,2 + 3,9 = 7,1), e no Estructo a suspensão é uma armadura à parte."""
    return max(trecho.asw_ct - trecho.as_suspensao, trecho.asw_min) if trecho.as_suspensao > 0.0 else trecho.asw_ct


def _asw_cisalhamento_torcao(cort) -> float:
    """Asw (cm²/cm, todos os ramos) do Estructo comparável ao «Asw[C+T]» do RELGER do TQS: a soma calculada da cortante
    e da torção, nunca abaixo da taxa mínima. Com a mínima única (CAL.5, D-1822) e torção, o `por_ramo` dos estribos é
    a soma CALCULADA e a mínima entra pelo espaçamento (`total_min`); o RELGER mostra já o maior dos dois (Piso 2 da
    obra-padrão, V6 vão 1: Asw[C] 0 + 2 × 0,5 < Aswmin 1,7 → Asw[C+T] 1,7)."""
    est = cort.estribos
    return max(cort.cortante.asw_calc, getattr(est, "por_ramo", 0.0) * getattr(est, "ramos", 0),
               getattr(est, "total_min", 0.0))


def _delta_asl_torcao(cort) -> float:
    """D-2411: ΔAsl (cm²) de cima ou de baixo do vão pela torção considerada (17.5.1.6 b: (Asl/ue)·Δu, com a mínima),
    que o RELGER do TQS soma ao As de flexão do vão e dos extremos; 0 sem torção."""
    tor = getattr(cort, "torcao", None) if cort is not None else None
    return tor.asl_face(True) if tor is not None else 0.0


def _g(x: float) -> str:
    return f"{x:g}".replace(".", ",")


@dataclass
class SerieVao:
    """Envoltórias de um vão para o gráfico sobreposto (kN, kN·m; s em fração do vão, 0 a 1)."""
    vao: int
    fracao: tuple[float, ...]
    m_min_tqs: tuple[float, ...]
    m_max_tqs: tuple[float, ...]
    v_min_tqs: tuple[float, ...]
    v_max_tqs: tuple[float, ...]
    m_min_est: tuple[float, ...] = ()
    m_max_est: tuple[float, ...] = ()
    v_min_est: tuple[float, ...] = ()
    v_max_est: tuple[float, ...] = ()


def _espelhada_de_um_apoio(vaos_tqs, reacoes, apoios, comprimento: float) -> bool:
    """D-3916 (VGESFS do TQS V25 e V26, 56 vigas de 11 obras): a viga com um apoio só sai SEMPRE com ele à direita, seguido de um
    vão curto até a ponta (0,06 a 0,23 m) com o cortante zero e o apoio repetido com reação zero. Quando ela foi lançada com o apoio
    no começo (o do Estructo na primeira metade), a lista de apoios, que é um nome só, não mostra a troca de sentido."""
    if len({normalizar_nome(r.nome) for r in reacoes}) != 1 or len(reacoes) != 2 or len(vaos_tqs) != 2 or not apoios:
        return False
    ultimo, zerada = vaos_tqs[-1], reacoes[-1]
    if any((*ultimo.q_min, *ultimo.q_max, zerada.maxima, zerada.minima)) or len(
            {normalizar_nome(a.nome) for a in apoios} | {normalizar_nome(reacoes[0].nome)}) != 1:
        return False
    return sum(a.s0 + a.s1 for a in apoios) / (2 * len(apoios)) < comprimento / 2


def _espelhar_vao(v: VaoEsforcosTQS) -> VaoEsforcosTQS:
    """D-3916: na viga de um apoio só o TQS troca a ordem dos pontos e deixa o cortante com o sinal do lançamento."""
    return VaoEsforcosTQS(v.numero, v.comprimento, v.b, v.h, *(tuple(reversed(q)) for q in (v.q_min, v.q_max, v.m_min, v.m_max)))


@dataclass
class ComparacaoViga:
    nome: str
    linhas: list[Linha] = field(default_factory=list)
    hipoteses: list[Hipotese] = field(default_factory=list)
    series: list[SerieVao] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    invertida: bool = False          # o sentido da viga no Estructo é o contrário do TQS

    @property
    def fora(self) -> int:
        return sum(1 for x in self.linhas if x.situacao == FORA)

    @property
    def dentro(self) -> int:
        return sum(1 for x in self.linhas if x.situacao == OK)


def limite(tqs: float, tol: tuple[float, float, float], max_grupo: float, arredondamento: float = 0.0) -> float:
    """TOLERANCIAS.md v1, seção 1: atol + rtol·|T|, atol = arredondamento da fonte + piso físico (fração do maior
    valor do grupo, o pavimento)."""
    rtol, frac, minimo = tol
    return arredondamento + max(frac * abs(max_grupo), minimo) + rtol * abs(tqs)


def avaliar(estructo: float, tqs: float, tol: tuple[float, float, float], max_grupo: float,
            arredondamento: float = 0.0) -> str:
    """|E − T| ≤ limite (TOLERANCIAS.md v1, seção 1)."""
    return OK if abs(estructo - tqs) <= limite(tqs, tol, max_grupo, arredondamento) + 1e-12 else FORA


def _interp(xs, ys, x: float) -> float:
    if not xs:
        return 0.0
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect.bisect_right(xs, x) - 1
    x0, x1 = xs[i], xs[i + 1]
    if x1 - x0 < 1e-12:
        return ys[i + 1]
    return ys[i] + (ys[i + 1] - ys[i]) * (x - x0) / (x1 - x0)


JUNTO_DO_NO = 0.010     # m (D-3515): até aí depois do nó da malha, o TQS no Modelo VI ainda lê a barra anterior


def _na_barra_anterior(d, x: float, nome: str) -> float | None:
    """D-3515 (Modelo VI): o esforço em x lido da barra que termina no nó logo antes, prolongada até x; None sem nó
    com salto a até `JUNTO_DO_NO` antes de x (ou no próprio x)."""
    xs = d.x
    k = bisect.bisect_right(xs, x + 1e-6) - 1
    while k > 0 and x - xs[k] <= JUNTO_DO_NO:
        if xs[k] - xs[k - 1] <= 1e-6:                      # estação repetida: o salto do nó
            no = xs[k]
            v = d.valor("v", no, "esq")
            return v if nome == "v" else d.valor("m", no, "esq") + v * max(0.0, x - no)
        k -= 1
    return None


def _no_ponto(esforco, x: float, nome: str, maior: bool, lado: str = "dir", barra_anterior: bool = False) -> float | None:
    """VI.11z18: o máximo (ou o mínimo) de «m» ou «v» entre as combinações ELU no ponto x, cada uma interpolada no
    próprio diagrama (o momento pela parábola entre as estações, D-2356); None sem diagramas. `lado`: o lado do salto
    quando há carga concentrada no próprio ponto (`_lado_do_salto`). `barra_anterior`: a leitura do Modelo VI (D-3515)."""
    from estructo.vigas.esforcos import ELU

    def ler(d):
        if barra_anterior and (v := _na_barra_anterior(d, x, nome)) is not None:
            return v
        return d.momento(x, lado) if nome == "m" else d.valor(nome, x, lado)
    diags = esforco.do_tipo(ELU) if esforco is not None else []
    if not diags:
        return None
    vals = [ler(d) for d in diags]
    return max(vals) if maior else min(vals)


def _trocar(serie, i: int, valor: float) -> tuple[float, ...]:
    saida = list(serie)
    saida[i] = valor
    return tuple(saida)


def _cortantes_na_ponta(esforco, x: float, inicio: bool, tol: float = 1e-6) -> list[float]:
    """D-3125 (OBRA-8, V514 no P21): o cortante de cada combinação ELU na ponta `x` do vão do lado do apoio, antes das cargas
    concentradas que a laje entrega à viga nesse mesmo ponto, como o TQS lê (o esforço da ponta da barra). Vazio quando não há carga na
    ponta: vale a leitura normal."""
    from estructo.vigas.esforcos import ELU
    saida = []
    for d in esforco.do_tipo(ELU):
        juntos = [i for i, s in enumerate(d.x) if abs(s - x) <= tol]
        cargas = set(d.cargas)
        if not d.v or not juntos or not any(i in cargas and i + 1 in juntos for i in juntos):
            return []
        i = juntos[-1] if inicio else juntos[0]
        if inicio and juntos[0] == 0:                      # a viga começa aqui: a primeira estação é a ponta da barra
            i = 0
        elif not inicio and juntos[-1] == len(d.x) - 1:
            i = juntos[-1]
        elif inicio:
            while i - 1 in cargas:
                i -= 1
        else:
            while i in cargas:
                i += 1
        saida.append(d.v[i])
    return saida


def _lado_do_salto(nome: str, i: int) -> str:
    """VI.11c2n (D-2422): o lado que a VGESFS do TQS lê no ponto i (0 a 12) do vão quando uma carga concentrada da
    laje cai nele (o diagrama salta). Medido na geometria especial (VI.11c, FOR0001.RSX e VGESFS do TQS V25: 48 pontos
    com salto, Piso 1, Tipo e Cobertura): o cortante é o do lado esquerdo (antes da carga) nos 30; o momento é o do
    lado de dentro do vão (o direito na 1ª metade, o esquerdo na 2ª) nos 18 (Cobertura V2 vão 3 no ponto 11: −0,92
    no TQS, −0,97 à esquerda e −1,69 à direita). O ponto do meio fica à direita, sem medida."""
    if nome == "v":
        return "esq"
    return "esq" if i > (PONTOS - 1) // 2 else "dir"


def _pontas_da_janela(x: float, a: float, b: float, delta: float) -> tuple[float, float]:
    """As pontas da janela [x − δ/2, x + δ/2] cortada no trecho [a, b], como `dimensionamento.valor_na_janela`."""
    lo, hi = max(a, x - 0.5 * delta), min(b, x + 0.5 * delta)
    if lo <= a + 1e-9:
        lo = a + 1e-6
    if hi >= b - 1e-9:
        hi = b - 1e-6
    if hi < lo:
        lo = hi = x
    return lo, hi


def _envoltoria_do_esforco(esforco, env) -> bool:
    """A envoltória do dimensionamento é a das combinações ELU do esforço (mesmas estações e valores)?"""
    from estructo.vigas.esforcos import ELU
    try:
        e = esforco.envoltoria(ELU)
    except (AttributeError, ValueError):
        return False
    return (len(e.x) == len(env.x) and all(abs(a - b) <= 1e-9 for a, b in zip(e.x, env.x))
            and all(abs(a - b) <= 1e-6 * max(1.0, abs(b)) for a, b in zip(e.m_max + e.m_min, env.m_max + env.m_min)))


def _inverter_vao(v: VaoEsforcosTQS, numero: int) -> VaoEsforcosTQS:
    """O vão visto do outro sentido: pontos ao contrário, momentos iguais, cortantes com o sinal trocado."""
    return VaoEsforcosTQS(numero, v.comprimento, v.b, v.h, tuple(-q for q in reversed(v.q_max)),
                          tuple(-q for q in reversed(v.q_min)), tuple(reversed(v.m_min)), tuple(reversed(v.m_max)))


PONTA_CURTA = 0.50        # m (D-2944): balanço de ponta que é só o trecho até o canto com a viga vizinha


def _pontas_rigidas(xs, apoio) -> tuple[float, float] | None:
    """K.3d5k2 (D-1078): com o trecho rígido da viga dentro do pilar (`grelha_trecho_rigido_vigas`), o diagrama não
    tem estações entre as pontas dos elos (face − 0,3·h) e o eixo do apoio. As pontas (esquerda, direita) dentro do
    apoio, ou None quando há estação no eixo (sem trecho rígido).

    VI.11d2e (D-2408): as pontas podem ficar um pouco FORA do apoio, até meia largura dele de cada lado. É o pilar de
    seção girada por lance: o apoio da viga vem do lance de cima (60×30 girado, 0,30 na direção da viga) e o elo
    rígido do pórtico do lance de baixo (30×70, face − 0,3·h a 0,20 do eixo), como a largura 0,70 do apoio no VGESFS
    do TQS. Antes o vão terminava no eixo e o Vk/Mk eram interpolados no meio do buraco (V7 do Piso 2 no P8: Vk 12
    contra 79 do TQS). Só no apoio interno, sem a 1ª nem a última estação do diagrama como ponta."""
    if apoio is None or not xs:
        return None
    c, tol = 0.5 * (apoio.s0 + apoio.s1), 1e-6
    i = bisect.bisect_left(xs, c - tol)
    if i < len(xs) and xs[i] <= c + tol:
        return None
    esq = xs[i - 1] if i > 0 else None
    dir_ = xs[i] if i < len(xs) else None
    # a folga só vale no apoio interno: a ponta da viga (1ª ou última estação) dentro do pilar extremo segue a VI.10b
    folga = 0.5 * (apoio.s1 - apoio.s0) if 1 < i < len(xs) - 1 else 0.0
    if esq is None or dir_ is None or esq < apoio.s0 - folga - tol or dir_ > apoio.s1 + folga + tol:
        return None
    return esq, dir_


def _trecho_eixo(vao, xs=()) -> tuple[float, float]:
    """Vão do Estructo entre eixos dos apoios (ponta livre no balanço). Com o trecho rígido da viga no pilar, entre as
    pontas dele, como os eixos efetivos de apoio do TQS (DEPEV, barras rígidas do .GRE até a face − 0,3·h)."""
    a = 0.5 * (vao.apoio_esq.s0 + vao.apoio_esq.s1) if vao.apoio_esq is not None else vao.s0
    b = 0.5 * (vao.apoio_dir.s0 + vao.apoio_dir.s1) if vao.apoio_dir is not None else vao.s1
    pa, pb = _pontas_rigidas(xs, vao.apoio_esq), _pontas_rigidas(xs, vao.apoio_dir)
    a = pa[1] if pa else _ponta_extrema(xs, vao.apoio_esq, a)
    b = pb[0] if pb else _ponta_extrema(xs, vao.apoio_dir, b)
    return a, b


def _ponta_extrema(xs, apoio, eixo: float) -> float:
    """VI.11z16: no apoio extremo o diagrama termina na ponta do trecho rígido (face − 0,3·h), do lado do vão, sem
    estação do outro lado; é o eixo efetivo do TQS (NBR 6118:2023, 14.6.2.4: a = menor de t/2 e 0,3·h). Sem essa
    ponta (estação no eixo, ou a 1ª estação do lado de fora do eixo), o eixo do pilar, como antes."""
    if apoio is None or not xs:
        return eixo
    tol = 1e-6
    if apoio.s0 - tol <= xs[0] and eixo + tol < xs[0] <= apoio.s1 + tol:      # começa no pilar, depois do eixo
        return xs[0]
    if eixo - tol > xs[-1] >= apoio.s0 - tol and xs[-1] <= apoio.s1 + tol:    # termina no pilar, antes do eixo
        return xs[-1]
    return eixo


def _sem_pontas_curtas(vaos: list, quantos: int) -> list:
    """D-2944: a viga que passa do eixo do pilar extremo até o canto com a viga vizinha (OBRA-10, V218 «14P35 15N»: 0,21 m)
    tem no Estructo um balanço a mais; o TQS não o lista e os vãos comparados pela ordem ficavam deslocados de um.
    Enquanto sobram vãos, sai o balanço de ponta de até `PONTA_CURTA`; os outros ficam."""
    vaos = list(vaos)
    while len(vaos) > quantos >= 1:
        pontas = [v for v, livre in ((vaos[0], vaos[0].apoio_esq is None), (vaos[-1], vaos[-1].apoio_dir is None))
                  if livre and v.s1 - v.s0 <= PONTA_CURTA]
        if not pontas:
            break
        vaos.remove(min(pontas, key=lambda v: v.s1 - v.s0))
    return vaos


def _sem_apoio_repetido(reacoes) -> list:
    """D-2990 (OBRA-8, VGESFS do TQS V26): a viga que termina dentro de um pilar largo é cortada em dois vãos, e o pilar sai
    duas vezes na lista (V309: «P4 17,806 14,569» e «P4 0,000 0,000»). A linha zerada não é outra reação: sem ela sair, a
    única reação do Estructo naquele pilar contava como fora da meta contra zero. Só sai a repetição zerada de um apoio que
    tem reação em outra linha da mesma viga."""
    com_reacao = {normalizar_nome(r.nome) for r in reacoes if r.maxima or r.minima}
    return [r for r in reacoes if r.maxima or r.minima or normalizar_nome(r.nome) not in com_reacao]


def _reacoes_estructo(vp, gama_f: float) -> dict[str, list[tuple[float, float]]]:
    """`reacoes_por_apoio` pelo nome normalizado do apoio, na ordem ao longo da viga, para casar com a listagem do TQS."""
    saida: dict[str, list[tuple[float, float]]] = {}
    for a, r in sorted(zip(vp.entrada.apoios, reacoes_por_apoio(vp, gama_f)), key=lambda x: x[0].s0):
        if r:
            saida.setdefault(normalizar_nome(a.nome), []).append(r)
    return saida


def _casar_reacoes(do_tqs, do_estructo: dict, invertida: bool) -> list:
    """(reação do TQS, (máx., mín.) do Estructo ou None). D-3377: o pilar em U apoia a viga em cada parede e sai uma vez por
    parede na lista; com o mesmo número de vezes nos dois lados, casa pela ordem ao longo da viga; senão, pela última."""
    nomes = [normalizar_nome(r.nome) for r in do_tqs]
    pares = []
    for i, (n, r) in enumerate(zip(nomes, do_tqs)):
        es = do_estructo.get(n) or [None]
        k = nomes[:i].count(n) if nomes.count(n) == len(es) else len(es) - 1
        pares.append((r, es[::-1][k] if invertida and nomes.count(n) == len(es) else es[k]))
    return pares


def reacoes_por_apoio(vp, gama_f: float) -> list[tuple[float, float] | None]:
    """(máxima, mínima) de cada apoio (na ordem de `entrada.apoios`; None sem diagrama), entre as combinações
    ELU ÷ γf, pelo salto do cortante: R = V(c⁺) − V(c⁻)."""
    from estructo.vigas.esforcos import ELU
    ent, esf = vp.entrada, vp.esforco
    saida = []
    diags = esf.do_tipo(ELU) if esf is not None else []
    for a in ent.apoios:
        c, eps = 0.5 * (a.s0 + a.s1), 1e-6
        vals = []
        for d in diags:
            # o eixo da viga pode começar ou terminar dentro do pilar extremo: o centro vai para a ponta do diagrama
            # e, fora dele, o cortante é zero
            cc = min(max(c, d.x[0]), d.x[-1])
            # VI.10b7 (C1b): com duas ou mais estações dentro do apoio, a soma dos saltos dentro dele (o salto da
            # viga transversal alinhada pela face do pilar fica fora do eixo; a leitura no eixo dava zero)
            r = reacao_dentro_do_apoio(d.x, d.v, a.s0, a.s1, cargas=d.cargas, no_eixo=getattr(a, "tipo", "") == "viga")
            if r is not None:
                vals.append(r / gama_f)
                continue
            pontas = _pontas_rigidas(d.x, a)
            if pontas is not None:            # K.3d5k2: o trecho rígido não leva carga, o salto é entre as pontas
                # VI.10b: no apoio extremo a ponta da viga é uma das pontas; do lado de fora da viga o cortante é zero
                dir_ = 0.0 if pontas[1] >= d.x[-1] - eps else d.valor("v", pontas[1], "dir")
                esq = 0.0 if pontas[0] <= d.x[0] + eps else d.valor("v", pontas[0], "esq")
                vals.append((dir_ - esq) / gama_f)
                continue
            i = bisect.bisect_left(d.x, cc - eps)
            if 0 < i < len(d.x) and d.x[i] > cc + eps:
                # VI.10b: sem estação no eixo nem pontas dentro do apoio (barra do pórtico que começa dentro do pilar
                # e tem a 1ª estação além da face): o salto é entre as estações vizinhas ao eixo; a ponta da viga tem
                # do lado de fora cortante zero. Antes o cortante interpolado no eixo dava R = 0.
                lo, hi = d.x[i - 1], d.x[i]
                dir_ = 0.0 if hi >= d.x[-1] - eps else d.valor("v", hi, "esq")
                esq = 0.0 if lo <= d.x[0] + eps else d.valor("v", lo, "dir")
                vals.append((dir_ - esq) / gama_f)
                continue
            dir_ = d.valor("v", cc + eps, "dir") if cc + eps <= d.x[-1] else 0.0
            esq = d.valor("v", cc - eps, "esq") if cc - eps >= d.x[0] else 0.0
            vals.append((dir_ - esq) / gama_f)
        saida.append((max(vals), min(vals)) if vals else None)
    return saida


def _texto_estribo(est) -> str:
    try:
        return f"ø{est.phi:g} c/{est.s:g} ({est.ramos} ramos)"
    except AttributeError:
        return ""


def comparar_viga(tqs: VigaEsforcosTQS, vp, relger: Relger | None = None, fator_tf_kn: float = KN_POR_TF,
                  gama_f: float = GAMA_F, maximos: dict[str, float] | None = None,
                  versao_estructo: str = "", tev: Tev | None = None, modelo_vi: bool = False) -> ComparacaoViga:
    """A viga do TQS (VGESFS e, se houver, RELGER) ao lado da viga processada do Estructo (`VigaProcessada`).
    `maximos`: max_grupo por grandeza («M», «V», «R», «As») no pavimento, para o piso das tolerâncias; sem ele, o da
    própria viga. `tev`: o PRJ-nnnn.TEV da planta, se houver (origem e combinações da envoltória do TQS, Nk).
    `modelo_vi`: o edifício no Modelo VI, com a leitura dos 13 pontos junto dos nós da malha da laje (D-3515)."""
    c = ComparacaoViga(tqs.nome)
    tv = (tev.vigas.get(tqs.nome) or tev.vigas.get(f"V{tqs.numero}")) if tev is not None else None
    rg = relger.vigas.get(tqs.nome) if relger is not None else None
    f = float(fator_tf_kn)
    if vp is None or vp.entrada is None or getattr(vp, "erro_calculo", None):     # D-1013: sem cálculo, sem comparação
        motivo = getattr(vp, "erro", None) or getattr(vp, "erro_calculo", None) or "sem viga com esse nome"
        c.avisos.append(f"{tqs.nome}: não processada no Estructo ({motivo})")
        return c
    ent = vp.entrada
    res = vp.dimensionamento
    vaos_est = sorted(ent.vaos, key=lambda v: v.indice)
    # sentido: pela ordem dos apoios (P1, P2, P3 no TQS × a ordem ao longo do eixo no Estructo)
    nomes_tqs = [normalizar_nome(r.nome) for r in tqs.reacoes]
    nomes_est = [normalizar_nome(a.nome) for a in sorted(ent.apoios, key=lambda a: a.s0)]
    vaos_tqs = list(tqs.vaos)
    if nomes_tqs and nomes_tqs != nomes_est and list(reversed(nomes_tqs)) == nomes_est:
        c.invertida = True
        n = len(vaos_tqs)
        vaos_tqs = [_inverter_vao(v, n - k) for k, v in enumerate(reversed(vaos_tqs))]
    elif _espelhada_de_um_apoio(vaos_tqs, tqs.reacoes, ent.apoios, max((v.s1 for v in vaos_est), default=0.0)):
        c.invertida = True
        vaos_tqs = [_espelhar_vao(vaos_tqs[0])]
    elif nomes_tqs and nomes_tqs != nomes_est:
        c.avisos.append(f"{tqs.nome}: apoios diferentes (TQS {', '.join(nomes_tqs)}; Estructo "
                        f"{', '.join(nomes_est) or '—'}); vãos comparados pela ordem")
    vaos_est = _sem_pontas_curtas(vaos_est, len(vaos_tqs))
    if len(vaos_tqs) != len(vaos_est):
        c.avisos.append(f"{tqs.nome}: {len(vaos_tqs)} vão(s) no TQS e {len(vaos_est)} no Estructo; só os primeiros "
                        f"{min(len(vaos_tqs), len(vaos_est))} se comparam")
    env = res.envoltoria if res is not None else None
    # D-2531: na protendida o dimensionamento guarda o momento equivalente da passiva; o Mk é o do esforço da viga. O CAD/
    # Vigas do TQS arma a viga como de concreto armado, sem o cabo: a passiva se compara com o V-PRO, não com o RELGER
    so_vpro = ""
    if env is not None and getattr(vp, "protensao", None) is not None and vp.esforco is not None:
        env = vp.esforco.envoltoria()
        so_vpro = "viga protendida: o RELGER não considera o cabo; a passiva se confere no V-PRO"
    if res is None:
        c.avisos.append(f"{tqs.nome}: sem dimensionamento no Estructo ({vp.erro or 'não dimensionada'}); "
                        "só geometria e reações")

    mx = dict(maximos or {})
    if not mx:
        mx["M"] = max((abs(x) * f for v in vaos_tqs for x in (*v.m_min, *v.m_max)), default=0.0)
        mx["V"] = max((abs(x) * f for v in vaos_tqs for x in (*v.q_min, *v.q_max)), default=0.0)
        mx["R"] = max((abs(r.maxima) * f for r in tqs.reacoes), default=0.0)
        mx["As"] = max((s.as_ or 0.0 for v in (rg.vaos if rg else []) for s in (v.esquerda, v.vao, v.direita) if s),
                       default=0.0)
    arred_f = 0.0005 * f              # meia unidade da 3ª casa em tf (VGESFS)

    outra = relger.outra_rodada if relger is not None else ""

    def lin(vao, grupo, grandeza, un, t, e, tol=None, arred=0.0, chave="", txt_t="", txt_e="", crit="", info="", escalas=()):
        if t is None or e is None:
            sit = SEM_PAR if tol is not None else INFO
        elif tol is None:
            sit = INFO
        else:
            sit = avaliar(e, t, tol, mx.get(chave, 0.0), arred)
            crit = (crit or f"TOLERÂNCIAS v1 {TOL_ITEM[tol]}") + \
                f" · limite ±{limite(t, tol, mx.get(chave, 0.0), arred):.2f}".replace(".", ",")
            if outra and grupo in ("Flexão", "Cisalhamento"):
                # D-2120: o aço e o Vsd do RELGER são de outra rodada que a VGESFS; à vista, sem contar
                sit, crit = INFO, f"{outra} · {crit}"
            elif info:
                sit, crit = INFO, f"{info} · {crit}"
        c.linhas.append(Linha(tqs.nome, vao, grupo, grandeza, un, t, e, txt_t, txt_e, sit, crit,
                              arredondamento=arred if tol is not None else 0.0, escalas=escalas))

    for k, (vt, ve) in enumerate(zip(vaos_tqs, vaos_est), start=1):
        a, b = _trecho_eixo(ve, list(env.x) if env is not None else ())
        lin(k, "Geometria", "Vão (eixo a eixo)", "m", vt.comprimento, b - a,
            crit="TQS entre eixos efetivos de apoio (DEPEV); Estructo entre eixos dos apoios ou, com o trecho rígido "
                 "da viga no pilar, entre as pontas dele")
        bh = ent.secao(0.5 * (a + b))
        lin(k, "Geometria", "b × h", "m", None, None, txt_t=f"{vt.b:.2f} × {vt.h:.2f}",
            txt_e=f"{bh[0]:.2f} × {bh[1]:.2f}")
        fr = tuple(i / (PONTOS - 1) for i in range(PONTOS))
        serie = SerieVao(k, fr, tuple(x * f for x in vt.m_min), tuple(x * f for x in vt.m_max),
                         tuple(x * f for x in vt.q_min), tuple(x * f for x in vt.q_max))
        if env is not None:
            xs = list(env.x)
            # nas pontas, o lado de dentro do vão (no eixo do apoio o cortante salta)
            pos = [a + (b - a) * t for t in fr]
            pos[0], pos[-1] = pos[0] + 1e-6, pos[-1] - 1e-6
            if getattr(getattr(res, "parametros", None), "envoltoria_janela", False):
                # D-2336: como o TEV e a VGESFS do TQS, mínimo/máximo na janela de ±Δ/2 em torno do ponto
                d = (b - a) / (PONTOS - 1)

                def _j(ys, menor):
                    return tuple(valor_na_janela(xs, ys, s, a, b, d, menor) / gama_f for s in pos)
                esf_j = vp.esforco if _envoltoria_do_esforco(vp.esforco, env) else None

                def _jm(ys, menor):
                    # D-2356: as pontas da janela pelo momento das combinações no ponto (parábola), não pela corda
                    # D-2410: só as três seções da janela (ponta, ponto, ponta), como o TEV; nada de dentro
                    if esf_j is None:
                        return _j(ys, menor)
                    saida = []
                    for i, s in enumerate(pos):
                        lo, hi = _pontas_da_janela(s, a, b, d)
                        vals = [v for v in (_no_ponto(esf_j, x, "m", not menor, _lado_do_salto("m", i))
                                            for x in (lo, min(max(s, lo), hi), hi)) if v is not None]
                        saida.append((min(vals) if menor else max(vals)) / gama_f)
                    return tuple(saida)
                serie.m_min_est, serie.m_max_est = _jm(env.m_min, True), _jm(env.m_max, False)
                serie.v_min_est, serie.v_max_est = _j(env.v_min, True), _j(env.v_max, False)
            else:
                # VI.11z18: como a VGESFS/TEV, o máximo e o mínimo das combinações no próprio ponto; a envoltória
                # interpolada entre estações fica acima do máximo onde as combinações se cruzam (é convexa)
                # (só quando a envoltória do dimensionamento é a das combinações do esforço guardado)
                esf = vp.esforco if _envoltoria_do_esforco(vp.esforco, env) else None

                def _p(ys, nome, maior):
                    return tuple((v if (v := _no_ponto(esf, s, nome, maior, _lado_do_salto(nome, i),
                                                       modelo_vi and 0 < i < PONTOS - 1)) is not None
                                  else _interp(xs, ys, s)) / gama_f for i, s in enumerate(pos))
                serie.m_min_est, serie.m_max_est = _p(env.m_min, "m", False), _p(env.m_max, "m", True)
                serie.v_min_est, serie.v_max_est = _p(env.v_min, "v", False), _p(env.v_max, "v", True)
                if esf is not None:                        # D-3125: na ponta, o cortante antes da carga aplicada junto do apoio
                    for i, x in ((0, a), (-1, b)):
                        vs = _cortantes_na_ponta(esf, x, i == 0)
                        if vs:
                            serie.v_min_est = _trocar(serie.v_min_est, i, min(vs) / gama_f)
                            serie.v_max_est = _trocar(serie.v_max_est, i, max(vs) / gama_f)
        c.series.append(serie)
        vtev = vao_tev_correspondente(tv, vt) if tv is not None else None
        if vtev is not None and vtev.series.get("NMX") and vtev.series.get("NMN"):
            # Nk do pórtico (o TEV traz, a VGESFS não): informativo, a grelha do Estructo não tem esforço normal
            lin(k, "Esforços", "Nk máx / mín (TEV)", "kN", None, None,
                txt_t=f"{max(vtev.series['NMX']) * f:.2f} / {min(vtev.series['NMN']) * f:.2f}".replace(".", ","),
                txt_e="sem esforço normal (grelha)",
                crit="TEV do TQS; tração +. Informativo")
        if serie.m_max_est and len(serie.m_max_tqs) == PONTOS:
            it = max(range(PONTOS), key=lambda i: serie.m_max_tqs[i])
            ie = max(range(PONTOS), key=lambda i: serie.m_max_est[i])
            lin(k, "Esforços", "Mk+ máx", "kN·m", serie.m_max_tqs[it], serie.m_max_est[ie], TOL_ESFORCO, arred_f, "M",
                crit=f"TOLERÂNCIAS v1 item 8 (TQS em {it}/12, Estructo em {ie}/12)")
            lin(k, "Esforços", "Mk− esq.", "kN·m", serie.m_min_tqs[0], serie.m_min_est[0], TOL_ESFORCO, arred_f, "M")
            lin(k, "Esforços", "Mk− dir.", "kN·m", serie.m_min_tqs[-1], serie.m_min_est[-1], TOL_ESFORCO, arred_f, "M")
            lin(k, "Esforços", "Vk esq.", "kN", serie.v_max_tqs[0], serie.v_max_est[0], TOL_ESFORCO, arred_f, "V")
            lin(k, "Esforços", "Vk dir.", "kN", serie.v_min_tqs[-1], serie.v_min_est[-1], TOL_ESFORCO, arred_f, "V")
            # pior ponto da envoltória de momentos (13 pontos, máx e mín)
            dif = [(abs(e - t), i, nome, t, e) for nome, ts, es in (("máx", serie.m_max_tqs, serie.m_max_est),
                                                                    ("mín", serie.m_min_tqs, serie.m_min_est))
                   for i, (t, e) in enumerate(zip(ts, es))]
            _d, i, nome, t, e = max(dif)
            # D-2598 (Eng. Rodrigo, 23/12/2026): a escala do placar é o maior |M| dos 13 pontos no TQS, nas duas
            # envoltórias, e não o do ponto pior, que muda com o Estructo
            pior = "Mk {}: maior diferença nos 13 pontos"
            lin(k, "Esforços", pior.format(nome), "kN·m", t, e, TOL_ESFORCO, arred_f, "M",
                crit=f"TOLERÂNCIAS v1 item 8 (ponto {i}/12)",
                escalas=tuple((pior.format(n_), max(abs(v) for v in s_))
                              for n_, s_ in (("máx", serie.m_max_tqs), ("mín", serie.m_min_tqs))))
        # flexão e cisalhamento (RELGER)
        vr = None
        if rg is not None:
            n_rg = (len(vaos_tqs) + 1 - k) if c.invertida and len(vaos_tqs) < len(tqs.vaos) else \
                (len(rg.vaos) + 1 - k) if c.invertida else k
            vr = next((x for x in rg.vaos if x.numero == n_rg), None)
        if res is not None and vr is not None:
            esq_t, dir_t = (vr.direita, vr.esquerda) if c.invertida else (vr.esquerda, vr.direita)
            # D-4451: o apoio sem negativo de um lado lê a seção do meio, sem a As do outro lado
            sec = {s.rotulo: getattr(s, "do_meio", None) or s for s in res.flexao}
            pos = sec.get(f"Vão {ve.indice}")
            ne = sec.get(f"Apoio {ve.apoio_esq.nome}") if ve.apoio_esq is not None else None
            nd = sec.get(f"Apoio {ve.apoio_dir.nome}") if ve.apoio_dir is not None else None
            # D-2313: com o negativo por lado, cada lado do RELGER contra o mesmo lado do Estructo (o do vão)
            lados = {s.rotulo: s for s in getattr(res, "flexao_lados", ())}
            if ve.apoio_esq is not None:
                ne = lados.get(f"Apoio {ve.apoio_esq.nome} (dir.)", ne)
            if ve.apoio_dir is not None:
                nd = lados.get(f"Apoio {ve.apoio_dir.nome} (esq.)", nd)
            # D-2411: o As do RELGER já traz o ΔAsl de torção da face de cima ou de baixo do vão (17.5.1.6 b; RELDTFPS
            # «As,max no vão após comparação com Asl nos extremos»), como o detalhe do Estructo (D-408)
            d_tor = _delta_asl_torcao(next((t for t in res.cortante if t.vao == ve.indice), None))
            for rot, st, se in (("As apoio esq. (−)", esq_t, ne), ("As vão (+)", vr.vao, pos),
                                ("As apoio dir. (−)", dir_t, nd)):
                if st is None and se is None:
                    continue
                t = st.as_ if st is not None else None
                e = se.resultado.as_adotada + d_tor if se is not None else None
                crit_as = ""
                if rot == "As vão (+)" and e is not None:
                    e, crit_as = _as_vao_com_comprimida_dos_apoios(e, ne, nd)
                lin(k, "Flexão", rot, "cm²", t, e, TOL_AS, 0.005, "As",
                    txt_t=(f"{st.regime} {st.barras}".strip() if st else ""),
                    txt_e=(f"x/d = {se.resultado.x_d:.2f}" if se is not None else ""),
                    crit=crit_as, info=so_vpro or _barras_nao_cabem(st))
            cort = next((t for t in res.cortante if t.vao == ve.indice), None)
            if vr.cisalhamento:
                vsd_t = max(x.vsd for x in vr.cisalhamento) * f
                asw_t = max(_asw_sem_suspensao(x) for x in vr.cisalhamento)
                mn_t = max(x.asw_min for x in vr.cisalhamento)
                est_t = "; ".join(f"ø{x.bitola:g} c/{x.espacamento:g} ({x.ramos} ramos)" for x in vr.cisalhamento)
            else:
                vsd_t = asw_t = mn_t = None
                est_t = ""
            if cort is not None:
                lin(k, "Cisalhamento", "Vsd máx", "kN", vsd_t, cort.vsd, TOL_ESFORCO, 0.005 * f, "V",
                    crit="TOLERÂNCIAS v1 item 8 (Vsd do TQS = 1,4 × Vk)")
                asw_e = _asw_cisalhamento_torcao(cort) * 100
                lin(k, "Cisalhamento", "Asw calc. (cis. + torção)", "cm²/m", asw_t, asw_e, TOL_AS, 0.05, "Asw",
                    info=so_vpro)
                lin(k, "Cisalhamento", "Asw mín.", "cm²/m", mn_t, cort.cortante.asw_min * 100, TOL_AS, 0.05, "Asw")
                lin(k, "Cisalhamento", "Estribo adotado", "", None, None, txt_t=est_t,
                    txt_e=_texto_estribo(cort.estribos), crit="detalhamento: critérios de cada programa")
    # reações
    for r, e in _casar_reacoes(_sem_apoio_repetido(tqs.reacoes), _reacoes_estructo(vp, gama_f), c.invertida):
        lin(None, "Reações", f"R máx {r.nome}", "kN", r.maxima * f, e[0] if e else None, TOL_REACAO, arred_f, "R")
        lin(None, "Reações", f"R mín {r.nome}", "kN", r.minima * f, e[1] if e else None, TOL_REACAO, arred_f, "R")
    c.hipoteses = hipoteses(tqs, rg, relger, vp, gama_f, f, versao_estructo, tev)
    return c


def _combinacoes_estructo(vp) -> str:
    from estructo.vigas.esforcos import ELU
    esf = getattr(vp, "esforco", None)
    nomes = [d.nome for d in esf.do_tipo(ELU)] if esf is not None else []
    if not nomes:
        return "—"
    return f"cargas verticais da grelha do pavimento, {len(nomes)} combinação(ões) ELU ({', '.join(nomes)})"


def _acoes_tqs(tev: Tev | None) -> str:
    if tev is None:
        return "sem o TEV da planta: não se sabe se a envoltória tem vento (pórtico) ou só verticais (grelha)"
    cs = tev.carregamentos
    if not cs:
        return f"{tev.origem}; carregamentos não listados no TEV"
    nums = [c.numero for c in cs]
    faixa = f"{min(nums)}–{max(nums)}" if len(nums) > 1 else str(nums[0])
    horiz = sorted({m for c in cs for m in re.findall(r"VENT\d*|DESAPR\w*", c.nome, re.IGNORECASE)})
    txt = f"{tev.origem}, {len(cs)} combinação(ões) ({faixa}): "
    txt += f"com horizontais ({', '.join(horiz)})" if horiz else "só verticais"
    if tev.gamaz:
        gz = sorted(tev.gamaz.values())
        txt += f"; GAMAZ {_g(gz[0])}–{_g(gz[-1])} nos casos {', '.join(str(n) for n in sorted(tev.gamaz))}"
    return txt


def hipoteses(tqs, rg, relger, vp, gama_f, fator, versao_estructo="", tev: Tev | None = None) -> list[Hipotese]:
    """O quadro «o que cada programa supôs» da viga. Item sem equivalente no Estructo fica «sem equivalente»."""
    res = vp.dimensionamento if vp is not None and not getattr(vp, "erro_calculo", None) else None
    par = res.parametros if res is not None else None
    v1 = rg.vaos[0] if rg is not None and rg.vaos else None
    h = [
        Hipotese("Programa", f"TQS {relger.versao}" if relger and relger.versao else "TQS",
                 f"Estructo {versao_estructo}".strip()),
        Hipotese("Modelo dos esforços",
                 f"{tev.origem} (PRJ-nnnn.TEV → VGESFS)" if tev is not None else "grelha e/ou pórtico espacial (VGESFS)",
                 "grelha do pavimento, solver próprio (sem pórtico nesta fase)",
                 (not tev.portico) if tev is not None else None),
        Hipotese("Esforços comparados", f"envoltória ELU1 ÷ {_g(gama_f)} («característicos»)",
                 f"envoltória ELU ÷ {_g(gama_f)}"),
        Hipotese("Ações na envoltória", _acoes_tqs(tev), _combinacoes_estructo(vp),
                 tev.so_verticais if tev is not None else None),
        Hipotese("Unidade de origem", f"tf, tf·m (× {_g(fator)} kN/tf)", "kN, kN·m"),
        Hipotese("Medida do vão", "entre eixos efetivos de apoio (DEPEV)", "entre eixos dos apoios"),
    ]
    if relger is not None:
        fk = relger.fck_kgf_cm2
        h.append(Hipotese("Concreto", f"fck = {_g(fk / 10)} MPa ({_g(fk)} kgf/cm²)" if fk else "—",
                          f"fck = {_g(par.fck)} MPa" if par else "—",
                          (abs(fk / 10 - par.fck) < 0.05) if (fk and par) else None))
        h.append(Hipotese("Aço", relger.aco or "—", f"CA-{par.fyk / 10:g}" if par else "—"))
    if rg is not None:
        h.append(Hipotese("Cobrimento", f"{_g(rg.cobrimento)} cm" if rg.cobrimento is not None else "—",
                          f"{_g(par.cobrimento * 100)} cm" if par else "—"))
        h.append(Hipotese("Repetições", str(rg.repeticoes) if rg.repeticoes else "—", "pelo pavimento"))
        h.append(Hipotese("Redução de V no extremo", rg.reducao_v_extremo or "—", "sem equivalente"))
        h.append(Hipotese("Fator de alternância de cargas", _g(rg.fator_alternancia)
                          if rg.fator_alternancia is not None else "—", "sem equivalente"))
    if v1 is not None:
        h.append(Hipotese("Nós da estrutura", v1.nos or "—", ("móveis" if par.nos_moveis else "fixos") if par else "—"))
        h.append(Hipotese("Redistribuição δ", f"{_g(v1.delta_e)} / {_g(v1.delta_d)}" if v1.delta_e is not None else "—",
                          _g(par.delta) if par else "—"))
        cis = v1.cisalhamento[0] if v1.cisalhamento else None
        if cis is not None:
            h.append(Hipotese("Cisalhamento", f"modelo {cis.modelo}, θ = {_g(cis.angulo)}°",
                              f"modelo {par.modelo}, θ = {_g(par.theta)}°" if par else "—"))
    return h


def comparar_pavimento(vgesfs: dict[str, VigaEsforcosTQS], proc, relger: Relger | None = None,
                       fator_tf_kn: float = KN_POR_TF, gama_f: float = GAMA_F,
                       versao_estructo: str = "", tev: Tev | None = None,
                       modelo_vi: bool = False) -> tuple[list[ComparacaoViga], list[str]]:
    """Todas as vigas do pavimento: as do TQS com a de mesmo nome no `ProcessamentoGrelha` do Estructo. O piso das
    tolerâncias usa o maior valor de cada grandeza no pavimento (TOLERANCIAS 1: grupo = o pavimento)."""
    f = float(fator_tf_kn)
    por_nome = {normalizar_nome(v.nome): v for v in (proc.vigas.values() if proc is not None else [])}
    mx = {
        "M": max((abs(x) * f for v in vgesfs.values() for vv in v.vaos for x in (*vv.m_min, *vv.m_max)), default=0.0),
        "V": max((abs(x) * f for v in vgesfs.values() for vv in v.vaos for x in (*vv.q_min, *vv.q_max)), default=0.0),
        "R": max((abs(r.maxima) * f for v in vgesfs.values() for r in v.reacoes), default=0.0),
        "As": max((s.as_ or 0.0 for v in (relger.vigas.values() if relger else []) for vv in v.vaos
                   for s in (vv.esquerda, vv.vao, vv.direita) if s), default=0.0),
        "Asw": max((_asw_sem_suspensao(x) for v in (relger.vigas.values() if relger else []) for vv in v.vaos
                    for x in vv.cisalhamento), default=0.0),
    }
    saida, usados = [], set()
    for nome, v in sorted(vgesfs.items(), key=lambda kv: kv[1].numero):
        chave = normalizar_nome(nome)
        if chave not in por_nome and f"V{v.numero}" in por_nome:
            # o LDF dá «V10 'VE1'»: o TQS lista pelo título, a importação nomeia pelo número
            chave = f"V{v.numero}"
        usados.add(chave)
        c = comparar_viga(v, por_nome.get(chave), relger, f, gama_f, mx, versao_estructo, tev, modelo_vi)
        if chave != normalizar_nome(nome):
            c.avisos.insert(0, f"{nome}: comparada com a {chave} do Estructo (mesmo número no LDF)")
        saida.append(c)
    avisos = [a for c in saida for a in c.avisos]
    if tev is not None and tev.tem_horizontal:
        avisos.insert(0, f"A envoltória do TQS vem do {tev.origem} e inclui vento; a do Estructo é só de cargas "
                         "verticais: nos apoios a diferença é esperada. Para comparar só verticais, processe as vigas "
                         "no TQS com os esforços da grelha (cópia do edifício) e aponte para ela")
    so_estructo = sorted(set(por_nome) - usados)
    if so_estructo:
        avisos.append(f"Vigas só no Estructo (sem resultado do TQS): {', '.join(so_estructo)}")
    return saida, avisos


# --- pasta do edifício do TQS (só leitura) ------------------------------------------------------------------------
def _filho(pasta, nome: str):
    from pathlib import Path
    p = Path(pasta)
    if not p.is_dir():
        return None
    return next((x for x in p.iterdir() if x.name.upper() == nome.upper()), None)


def plantas_com_resultados(pasta) -> list[str]:
    """Subpastas (plantas) do edifício do TQS que têm `VIGAS\\VGESFS.LST`, na ordem do nome."""
    from pathlib import Path
    raiz = Path(pasta)
    if not raiz.is_dir():
        return []
    saida = []
    for sub in sorted((d for d in raiz.iterdir() if d.is_dir()), key=lambda d: d.name.lower()):
        vigas = _filho(sub, "VIGAS")
        if vigas is not None and _filho(vigas, "VGESFS.LST") is not None:
            saida.append(sub.name)
    return saida


def ler_planta(pasta, planta: str) -> tuple[dict[str, VigaEsforcosTQS], Relger | None, list[str]]:
    """VGESFS (obrigatória) e RELGER (se houver) da planta. Só lê."""
    from estructo.tqs.resultados_vigas import ler_relger, ler_vgesfs
    sub = _filho(pasta, planta)
    vigas = _filho(sub, "VIGAS") if sub is not None else None
    vg = _filho(vigas, "VGESFS.LST") if vigas is not None else None
    if vg is None:
        raise ValueError(f"{planta}: sem VIGAS\\VGESFS.LST (processe as vigas da planta no TQS)")
    esforcos, avisos = ler_vgesfs(vg.read_bytes())
    rg = _filho(vigas, "RELGER.LST")
    relger = None
    if rg is not None:
        try:
            relger = ler_relger(rg.read_bytes())
        except ValueError as erro:
            avisos.append(f"{planta}: RELGER.LST não lido ({erro}); sem flexão e cisalhamento do TQS")
    else:
        avisos.append(f"{planta}: sem VIGAS\\RELGER.LST; sem flexão e cisalhamento do TQS")
    if relger is not None:
        from estructo.tqs.resultados_vigas import data_da_listagem
        d_vg = data_da_listagem(vg.read_bytes())
        if relger.data is not None and d_vg is not None and relger.data < d_vg:
            # D-2120 (hipótese): o RELGER guarda a última rodada do CAD/Vigas (D-1214); mais antigo que a VGESFS, o
            # aço dele é de outros esforços
            relger.outra_rodada = (f"RELGER de outra rodada do TQS ({relger.data:%d/%m/%Y} × VGESFS de "
                                   f"{d_vg:%d/%m/%Y}, D-2120)")
            avisos.append(f"{planta}: {relger.outra_rodada}: flexão e cisalhamento do TQS ficam informativos; "
                          "reprocesse as vigas no TQS para comparar o aço")
    return esforcos, relger, avisos


def ler_tev_planta(pasta, planta: str) -> tuple[Tev | None, list[str]]:
    """O PRJ-nnnn.TEV da planta (`<planta>\\VIGAS`), se houver. Só lê."""
    sub = _filho(pasta, planta)
    vigas = _filho(sub, "VIGAS") if sub is not None else None
    if vigas is None:
        return None, []
    arqs = sorted(p for p in vigas.iterdir() if p.is_file() and p.suffix.upper() == ".TEV")
    if not arqs:
        return None, [f"{planta}: sem VIGAS\\*.TEV; origem e combinações da envoltória do TQS desconhecidas"]
    try:
        return ler_tev(arqs[0].read_bytes()), []
    except ValueError as erro:
        return None, [f"{planta}: {arqs[0].name} não lido ({erro})"]


def linhas_csv(comparacoes: list[ComparacaoViga], planta: str = "") -> list[list[str]]:
    """Tabela para planilha (separador ;, vírgula decimal): uma linha por grandeza comparada."""
    def n(x):
        return "" if x is None else f"{x:.4f}".replace(".", ",")
    saida = [["Planta", "Viga", "Vão", "Grupo", "Grandeza", "Unidade", "TQS", "Estructo", "Diferença", "Diferença %",
              "Situação", "Critério", "TQS (texto)", "Estructo (texto)"]]
    for c in comparacoes:
        for x in c.linhas:
            saida.append([planta, x.viga, "" if x.vao is None else str(x.vao), x.grupo, x.grandeza, x.unidade,
                          n(x.tqs), n(x.estructo), n(x.diferenca), n(x.diferenca_pct), x.situacao, x.criterio,
                          x.texto_tqs, x.texto_estructo])
    return saida


def _as_vao_com_comprimida_dos_apoios(e: float, ne, nd) -> tuple[float, str]:
    """D-2443 (VI.11d2h, 22/12/2026): o «As» do meio do vão no RELGER é a armadura de baixo do vão, a maior entre a do
    M+ e a comprimida (AsL) dos negativos com armadura dupla nas duas pontas (RELDTFPS.LST: «As,max no vão após
    comparação com Asl nos extremos»; EST-OP-TRANS-16, Tipo 1, V6 15 × 50: As do M+ 6,30, Asl do P7 15,24 → 15,24).
    O Estructo põe o As′ do apoio em «Apoio …» (17.2.4.1); aqui ele entra no As de baixo do vão, como no TQS.
    D-2569 (VI.11d2s6): o RELDTFPS refaz a conta do negativo à parte do RELDTFNG; a As′ comparada é a dessa conta
    (`SecaoFlexao.as_comp_vao`), quando existe."""
    linha = []
    for s in (ne, nd):
        if s is None:
            continue
        a = getattr(s, "as_comp_vao", None)                 # D-2569: a As′ da conta própria do vão
        if a is None:
            a = s.resultado.as_comp if getattr(s.resultado, "armadura_dupla", False) else 0.0
        if a > 0.0:
            linha.append((a, s.rotulo))
    if not linha or max(linha)[0] <= e:
        return e, ""
    a, rot = max(linha)
    return a, (f"As′ de {rot} ({a:.2f} cm²) maior que o As do M+ ({e:.2f} cm²), como o TQS (RELDTFPS «As,max no "
               f"vão após comparação com Asl nos extremos», D-2443/D-2569)").replace(".", ",")


def _barras_nao_cabem(st) -> str:
    """D-2452 (VI.11d3c, 22/12/2026): com «Esp,bar» negativo as barras que o TQS escolheu não cabem na largura e ele
    refaz o d pelo CG das camadas (EST-OP-CARGAS-16B, V6 do Tipo 1, 15 × 50: 10 ø50 com CG a 25,3 cm, As+ 42,66 cm²
    contra 18,48 do Estructo com o d nominal e o mesmo Md). O As do TQS é o de um arranjo que não se executa: a linha
    fica à vista, sem contar dentro nem fora."""
    esp = getattr(st, "esp_bar", None)
    if esp is None or esp >= 0.0:
        return ""
    return (f"TQS: barras escolhidas não cabem na largura (Esp,bar = {esp:g} cm; d refeito pelo CG das camadas), "
            "informativo (D-2452)")


GRUPOS_FOLGA_VARIANTE = ("Esforços", "Reações")
# D-2493 (VI.11c3f, 22/12/2026; ligada por padrão no `validar_obra` pelo Eng. Rodrigo em 22/12/2026, desliga com
# `--sem-folga-tres-casas-aco`): a mesma folga também no aço do RELGER (flexão e cisalhamento). Na Tipo V8 da obra-padrão no P9 o .GRE em 3 casas tira 0,23 % do Mk do
# apoio e leva o arranjo de 2 ø20 para os 3 ø16 do TQS (As 6,43 → 6,23 cm², a do RELGER)
GRUPOS_FOLGA_VARIANTE_ACO = (*GRUPOS_FOLGA_VARIANTE, "Flexão", "Cisalhamento")


def com_folga_da_variante(base: list[ComparacaoViga], variante: list[ComparacaoViga], motivo: str,
                          grupos: tuple[str, ...] = GRUPOS_FOLGA_VARIANTE) -> int:
    """D-2354 (Eng. Rodrigo, 16/12/2026): a folga de cada linha de `base` é |E(variante) − E(base)|, a mesma linha
    (viga, vão, grupo, grandeza) numa rodada do Estructo com a gravação do TQS reproduzida (as cargas do .GRE com 3
    casas em tf/m, `grelha_cargas_tres_casas_tqs`). Como a D-2353, a diferença que cabe na folga não conta, no
    julgamento (somada ao limite) nem no placar. Troca as linhas em `base` (mesmas comparações); devolve quantas
    linhas ganharam folga."""
    import dataclasses
    import re
    outra = {(c.nome, ln.vao, ln.grupo, ln.grandeza): ln.estructo
             for c in variante for ln in c.linhas if ln.grupo in grupos and ln.estructo is not None}
    # «Mk máx/mín: maior diferença nos 13 pontos»: o ponto pior pode mudar entre as rodadas; a variante é lida no
    # MESMO ponto da linha da base (a série do vão)
    series = {(c.nome, s.vao): s for c in variante for s in c.series}
    n = 0
    for c in base:
        for i, ln in enumerate(c.linhas):
            if ln.grupo not in grupos or ln.estructo is None or ln.tqs is None:
                continue
            ev = outra.get((c.nome, ln.vao, ln.grupo, ln.grandeza))
            pto = re.search(r"\(ponto (\d+)/12\)", ln.criterio)
            if "maior diferença nos 13 pontos" in ln.grandeza and pto is not None:
                sv = series.get((c.nome, ln.vao))
                lista = (sv.m_max_est if "máx" in ln.grandeza else sv.m_min_est) if sv is not None else ()
                k = int(pto.group(1))
                if k < len(lista):
                    ev = lista[k]
            if ev is None:
                continue
            folga = abs(ev - ln.estructo)
            if folga <= 1e-9:
                continue
            sit, crit = ln.situacao, ln.criterio
            # vigas: «limite ±x»; pilares e pórtico (D-2427): «item 8 (±x kN·m)»
            m = re.search(r"limite ±([\d,]+)", crit) or re.search(r"\(±([\d,]+)", crit)
            if sit == FORA and m is not None:
                lim = float(m.group(1).replace(",", "."))
                if abs(ln.estructo - ln.tqs) <= lim + folga + 1e-9:
                    sit = OK
            crit = f"{crit}; folga {motivo} " + f"{folga:.2f}".replace(".", ",") + " (D-2354)"
            c.linhas[i] = dataclasses.replace(ln, situacao=sit, criterio=crit, folga=ln.folga + folga)
            n += 1
    return n
