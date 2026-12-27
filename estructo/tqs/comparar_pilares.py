"""T.12c (27/11/2026): resultados de pilares do TQS × do Estructo, por pilar e por lance. Sem Qt.

Mesma regra da T.12a (vigas): o TQS é referência de comparação, não gabarito. Cada linha mostra os dois valores, a
diferença e a situação pelas tolerâncias v1 aprovadas (`docs/validacao/TOLERANCIAS.md`); cada pilar leva o quadro
das hipóteses dos dois lados.

Equivalência das grandezas (o que se compara com o quê):
- Lances: numerados de baixo para cima nos dois (TQS: L. 1 nasce na fundação; Estructo: os lances do processamento
  em ordem de cota, cada um guardado na planta a que chega, D-590). Pareamento pela ordem; número de lances
  diferente vira aviso.
- Seção: menor e maior dimensão (o TQS lista B × H; o Estructo b × h no sistema do pilar), item 1.
- Força normal só das cargas verticais: TQS `CARPIL.LST` (caso 1 do pórtico espacial, todas as permanentes e
  acidentais juntas, característico) × Estructo pórtico com PP + Permanente + Variável (fator 1, característico), no
  topo e no pé do lance, item 8 (piso físico = 1 % do maior N do edifício). É a única comparação de esforço sem
  vento nem combinação no meio: separa o efeito do modelo de cargas e de rigidez do resto.
- Momentos do caso 1 cobrados (decisão do Eng. Rodrigo em 27/11/2026, D-655 item 3): o TQS lista My e Mz nos eixos
  locais da barra do pórtico; o Estructo, Mx e My no sistema global. Sem a correspondência de eixos conferida, o par
  de cada lance é comparado pelo valor: o maior |M| das pontas do TQS com o maior do Estructo, o menor com o menor,
  item 8 (piso físico = 1 % do maior |M| do edifício no TQS). O sinal não entra (valores absolutos). Pilar girado fora
  de 0°/90° pode trocar a distribuição entre os eixos: a diferença aparece e deve ser lida com o ângulo.
- Dimensionamento (TQS-Pilar `SELEC.LST` e `LISPIL.LST`): armadura adotada (número de barras e bitola) e estribo
  (bitola e espaçamento), item 15 (discretos: iguais ou divergência; informativos quando o aço necessário do lance bate,
  D-2445); As adotada, ASnec do TQS, λ e o esforço de
  cálculo que selecionou a armadura no TQS (nota A da LISPIL: o primeiro que pediu aquela armadura, não o maior),
  informativos.

Unidades internas (ADR-0001): kN, kN·m, m; As em cm². tf → kN pelo fator do caso (D-17).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from estructo.tqs import normalizar_nome
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import (FORA, INFO, OK, SEM_PAR, TOL_AS, ComparacaoViga, Hipotese, Linha, avaliar,
                                        limite)
from estructo.unidades import KN_POR_TF

TOL_SECAO_CM = 0.1                    # item 1: 1 mm
TOL_ESFORCO = (0.02, 0.01, 0.0)       # item 8
CASOS_VERTICAIS = ("PP", "Permanente", "Variável")   # o caso 1 do TQS: permanentes e acidentais dos pavimentos
ARRED_N_TF = 0.005                    # CARPIL imprime N com 2 casas (tf)
ARRED_M_TF = 0.005                    # e os momentos também com 2 casas (tf·m)
GIRO_MINIMO = 1e-6                    # |cos θ · sen θ| do eixo y local: abaixo disso a seção está alinhada (D-2367)


@dataclass(frozen=True)
class NormalLance:
    """N característico só das verticais no topo e no pé de um lance do Estructo (kN, compressão positiva)."""
    lance_id: str
    cota_base: float
    cota_topo: float
    n_topo: float
    n_base: float
    m_maior: float = 0.0             # kN·m, maior |Mx| ou |My| (global; D-2301: principais c/ Iyz), verticais
    m_menor: float = 0.0             # kN·m, o maior |M| do outro eixo


def combinacao_verticais(casos) -> object:
    """A combinação característica PP + Permanente + Variável (fator 1) dos casos do pórtico que existem."""
    from estructo.analitico.combinacoes import CombinacaoAnalise
    from estructo.fundacoes.blocos import cargas as cb
    ids = [getattr(c, "id", c) for c in casos]
    parcelas = tuple((c, 1.0) for c in CASOS_VERTICAIS if c in ids)
    if not parcelas:
        raise ValueError("o pórtico do Estructo não tem os casos de cargas verticais (PP, Permanente, Variável)")
    return CombinacaoAnalise("Verticais (G + Q)", cb.CARACTERISTICA, parcelas, "T.12c: caso 1 do TQS")


def normais_verticais(portico, vtn: bool = False) -> dict[str, list[NormalLance]]:
    """{pilar_id: [lances de baixo para cima]} com o N das verticais (característico) no topo e no pé de cada lance,
    a partir do pórtico guardado no processamento (`ProcessamentoPilares.portico`).
    VI.11d (D-2237): com viga de transição, o caso 1 do TQS (PP+PERM+ACID) é o do pórtico principal com a transição
    × MULETR (D-1846); o par dele no Estructo é o pórtico enrijecido (`portico.enrijecido`, D-996), não o elástico.
    `vtn`: o par dos casos «- VTN» do TQS (transição com a inércia normal e a área dos pilares × MULAXI) é o VTN do
    Estructo (`portico.vtn`, D-1054); sem ele, o elástico."""
    from estructo.analitico import combinacoes as cm
    snap, resultados, _combs, _av = portico
    outro = getattr(portico, "vtn" if vtn else "enrijecido", None)
    if outro is not None:
        snap, resultados = outro
    comb = combinacao_verticais(snap.casos)
    por_lance: dict[tuple[str, str], dict[str, tuple[float, float, float, float]]] = {}
    for e in cm.esforcos_de_pilares(snap, resultados, [comb]):
        if e.estacao in ("base", "topo"):
            por_lance.setdefault((e.pilar, e.lance), {})[e.estacao] = (e.cota, e.N, e.Mx, e.My)
    saida: dict[str, list[NormalLance]] = {}
    principais = _eixos_principais(snap, resultados)
    for (pilar, lance), est in por_lance.items():
        if "base" in est and "topo" in est:
            u = principais.get((pilar, lance))
            pontas = [(est[k][2], est[k][3]) if u is None else
                      (est[k][2] * u[0][0] + est[k][3] * u[0][1], est[k][2] * u[1][0] + est[k][3] * u[1][1])
                      for k in ("base", "topo")]
            mx = max(abs(m[0]) for m in pontas)
            my = max(abs(m[1]) for m in pontas)
            saida.setdefault(pilar, []).append(NormalLance(lance, est["base"][0], est["topo"][0], est["topo"][1],
                                                           est["base"][1], max(mx, my), min(mx, my)))
    for ls in saida.values():
        ls.sort(key=lambda x: x.cota_base)
    return saida


def _eixos_principais(snap, resultados) -> dict[tuple[str, str], tuple[tuple[float, float], tuple[float, float]]]:
    """VI.11h (D-2301): (pilar, lance) → (u1, u2), as direções em planta dos eixos principais da seção do lance com
    produto de inércia (pilar em L ou U assimétrico, seção poligonal com Iyz ≠ 0 nos eixos locais). O TQS dá os
    momentos do pilar poligonal nos eixos principais da seção: no .POR, o ponto de referência da barra do P1 (L 40×40
    da obra-padrão) fica na diagonal, e a «maior dimensão» do pilar na comparação é 40·√2 = 56,6 cm; a CARPIL e o RSX
    dão um eixo com quase todo o momento e o outro pequeno. O Estructo calcula com o tensor inteiro (o núcleo gira a
    barra aos eixos principais, `solver.snapshot.principais`) e dava os momentos nos eixos globais x e y; para comparar
    com o TQS, o momento das pontas é projetado em u1 = y·cos θ + z·sen θ e u2 = −y·sen θ + z·cos θ (y e z locais da
    barra, θ dos eixos principais: Gere e Goodno, *Mecânica dos Materiais*, 7.ª ed., 12.8 e 12.9). Lance discretizado
    em lâminas ou seção sem Iyz: fora (eixos globais, como antes).
    VI.11c (D-2367): o retângulo GIRADO em planta (sem Iyz, eixos locais fora de x e y globais) também entra, com
    θ = 0 (os eixos da seção já são os principais): a CARPIL do TQS dá o pilar girado nos eixos da seção (P2 a 30° e
    P11 a 60° do modelo de geometria especial: os dois momentos do TQS são as projeções do único momento global do
    Estructo)."""
    from estructo.analitico.combinacoes import _barras_de_pilar, _lamina_da_barra
    from estructo.analitico.pilar_em_faixas import tensor_das_faixas
    from estructo.analitico.solver.snapshot import _com_iyz, principais
    eixos = getattr(next(iter(resultados.values()), None), "eixos", None) if resultados else None
    if not eixos:
        return {}
    secoes = {s.id: s for s in snap.secoes}
    saida = {}
    for chave, bs in _barras_de_pilar(snap).items():
        b = bs[0]
        s = secoes.get(b.secao_id)
        faixas = tensor_das_faixas(snap, bs)
        if faixas is not None:                           # D-2930: o tensor da seção nos eixos globais (y ↔ x, z ↔ y)
            if abs(faixas[2]) > 1e-6 * max(faixas[:2]):
                teta = principais(*faixas)[0]
                saida[chave] = ((math.cos(teta), math.sin(teta)), (-math.sin(teta), math.cos(teta)))
            continue
        if s is None or b.id not in eixos or any(_lamina_da_barra(x) for x in bs):
            continue
        _x, y, z = eixos[b.id]
        if _com_iyz(s):
            teta = principais(s.iy, s.iz, s.iyz)[0]
        elif abs(y[0] * y[1]) > GIRO_MINIMO:          # seção girada em planta: os eixos locais
            teta = 0.0
        else:
            continue
        c, sn = math.cos(teta), math.sin(teta)
        saida[chave] = ((c * y[0] + sn * z[0], c * y[1] + sn * z[1]), (-sn * y[0] + c * z[0], -sn * y[1] + c * z[1]))
    return saida


@dataclass(frozen=True)
class LanceEstructo:
    """O que a comparação usa de um lance do Estructo (montado do processamento; os testes montam à mão)."""
    numero: int
    nivel: str
    b_cm: float
    h_cm: float
    n_topo: float | None = None      # kN, verticais característicos
    n_base: float | None = None
    armadura: str = ""               # «6 ø10»
    n_barras: int | None = None
    bitola_mm: float | None = None
    as_cm2: float | None = None
    estribo: str = ""                # «ø5 c/12»
    nd_max: float | None = None      # kN, ELU
    ok: bool | None = None
    situacao: str = ""
    m_maior: float | None = None     # kN·m, verticais característicos, maior |M| das pontas (um dos eixos)
    m_menor: float | None = None     # kN·m, o do outro eixo
    piso: int | None = None          # VI.10e (D-1882): nº do piso do edifício no topo do lance, como o L.n do TQS
    # D-1885: o esforço de cálculo da seção governante (kN, kN·m) e a esbeltez por direção (x, y), para ler lado a lado
    # com a LISPIL (FNd, Mxd, Myd, λ)
    nd_gov: float | None = None
    mxd_gov: float | None = None
    myd_gov: float | None = None
    le_m: tuple[float, float] | None = None
    lam: tuple[float, float] | None = None
    # VI.11b (D-2233): o As NECESSÁRIO contínuo do arranjo escolhido, máx(As,mín; As,calc) (`pilares.as_necessario`),
    # cm²; o par do «As nec.» da ASFOCS. None: fica o As do arranjo (as_cm2)
    as_nec_cm2: float | None = None
    # D-2453: a `arranjos.Escolha` do lance (seção e seções verificadas), para o As necessário no arranjo do TQS
    escolha: object = field(default=None, compare=False, repr=False)
    # VI.11g4 (D-3510): bitola (mm) → As (cm²) do menor arranjo do lance só com essa bitola, ou None; ver `na_bitola_de`
    na_bitola: object = field(default=None, compare=False, repr=False)


def _esforco_e_esbeltez(res) -> dict:
    """D-1885: Nd, Mxd e Myd da seção governante e, por direção (x, y), o ℓe e o maior λ das seções com 2ª ordem."""
    kw = {}
    try:
        g = res.governante().secao
        kw.update(nd_gov=float(g.n), mxd_gov=float(g.mx), myd_gov=float(g.my))
    except (ValueError, AttributeError):
        pass
    le, lam = [None, None], [None, None]
    for v in getattr(res, "verificadas", ()):
        for i, d in enumerate(getattr(v.secao, "direcoes", ())[:2]):
            eb = d.esbeltez
            if eb is None:
                continue
            le[i] = float(eb.le)
            lam[i] = max(float(eb.lam), lam[i] or 0.0)
    if None not in le:
        kw["le_m"] = (le[0], le[1])
    if None not in lam:
        kw["lam"] = (lam[0], lam[1])
    return kw


def _as_nec(escolha) -> dict:
    """VI.11b (D-2233): {"as_nec_cm2": máx(As,mín; As,calc)} do arranjo escolhido, ou {} se a conta não sai."""
    from estructo.pilares.as_necessario import as_necessario
    try:
        return {"as_nec_cm2": float(as_necessario(escolha).as_nec * 1e4)}
    except (ValueError, AttributeError, TypeError):
        return {}


def piso_do_topo(cota_topo: float, cotas_pisos: list[float], tol: float = 0.05) -> int | None:
    """VI.10e (D-1882): o TQS numera o lance pelo piso do edifício a que ele chega (L.1 = o primeiro piso acima da
    fundação, que é o piso 0), e não pela ordem dos lances do pilar (o P12 da OBRA-7 começa no L.3). `cotas_pisos`: as
    cotas de todos os pisos do edifício (plantas e repetições), em qualquer ordem; None se o topo não cai num piso."""
    cotas = sorted(set(round(c, 3) for c in cotas_pisos))
    unicas: list[float] = []
    for c in cotas:
        if not unicas or c - unicas[-1] > 0.01:
            unicas.append(c)
    for i, c in enumerate(unicas):
        if abs(c - cota_topo) <= tol:
            return i
    return None


def cotas_dos_pisos(edificio) -> list[float]:
    """m: a cota de cada ocorrência de cada planta do edifício (`niveis.cota_da_planta`)."""
    from estructo.modelo import niveis
    return [niveis.cota_da_planta(edificio, p.id, i) for p in edificio.pavimentos
            for i in range(1, niveis.repeticoes(p) + 1)]


def _txt(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def lances_do_estructo(proc, normais: dict[str, list[NormalLance]] | None = None,
                       cotas_pisos: list[float] | None = None, na_bitola=None) -> dict[str, list[LanceEstructo]]:
    """{nome do pilar: [LanceEstructo de baixo para cima]} do `ProcessamentoPilares`. Com `cotas_pisos`
    (`cotas_dos_pisos(edificio)`), cada lance ganha o piso do topo e a comparação pareia pelo piso (D-1882). `na_bitola`:
    (pilar, lance processado, bitola) → As do lance com essa bitola (`na_bitola_de`)."""
    normais = normais if normais is not None else (normais_verticais(proc.portico) if proc.portico else {})
    saida = {}
    for p in proc.pilares.values():
        ns = {n.lance_id: n for n in normais.get(p.pilar_id, [])}
        lances = []
        for k, la in enumerate(sorted(p.lances, key=lambda x: x.cota_base), start=1):
            n = ns.get(la.lance_id)
            kw = {}
            r = la.resultado
            if la.erro is None and r is not None:
                arr = r.escolha.arranjo
                t = r.transversal
                vs = r.escolha.resultado.verificadas
                kw = dict(armadura=f"{arr.n_barras} ø{_txt(arr.bitola_mm)}", n_barras=int(arr.n_barras),
                          bitola_mm=float(arr.bitola_mm), as_cm2=float(arr.area * 1e4),
                          estribo=(f"ø{_txt(t.phi_t)} c/{_txt(t.s / 10)}" if t is not None and t.phi_t is not None
                                   else ""),
                          nd_max=float(max(v.secao.n for v in vs)) if vs else None, ok=bool(r.ok),
                          situacao="atende" if r.ok else "não atende")
                kw.update(_esforco_e_esbeltez(r.escolha.resultado))
                kw.update(_as_nec(r.escolha))
                kw["escolha"] = r.escolha
                if na_bitola is not None:
                    kw["na_bitola"] = lambda phi, pid=p.pilar_id, la=la: na_bitola(pid, la, phi)
            else:
                kw = dict(ok=False, situacao=f"erro: {la.erro}")
            piso = (piso_do_topo(float(la.cota_topo), cotas_pisos) if cotas_pisos
                    and getattr(la, "cota_topo", None) is not None else None)
            lances.append(LanceEstructo(k, la.nivel, la.b * 100, la.h * 100,
                                        n.n_topo if n else None, n.n_base if n else None,
                                        m_maior=n.m_maior if n else None, m_menor=n.m_menor if n else None,
                                        piso=piso, **kw))
        saida[p.nome] = lances
    return saida


def na_bitola_de(projeto, edificio):
    """VI.11g4: (id do pilar, `LanceProcessado`, bitola em mm) → As (cm²) do menor arranjo do lance só com essa bitola, com os mesmos
    esforços e critérios do processamento; None se nenhum passa. É o par do lance que o TQS dimensiona pelo N-M-1/r (λ > 90), sem
    «As nec.» na ASFOCS: as barras de cada um, na mesma bitola (a escolha da bitola é outra conta, D-2445). Lance isolado: sem a
    uniformização entre lances e com o método de 2ª ordem dos critérios."""
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import opcoes_dos_criterios
    pilares = {p.id: p for p in edificio.pilares}

    def conta(pilar_id, la, bitola):
        ops = opcoes_dos_criterios(getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                                   pavimento=la.lance_id.partition("#")[0], elemento=pilar_id)
        try:
            r = dimensionar_lance_do_modelo(edificio, pilares[pilar_id], la.lance_id, la.esforcos,
                                            opcoes=replace(ops, bitolas=(float(bitola),)))
        except ValueError:                     # `SemArranjo` ou lance recusado
            return None
        return float(r.escolha.arranjo.area * 1e4)
    return conta


TOL_LADO_CM = 0.5                     # D-2453: lado do TQS × lado do Estructo para achar a face H


def faces_do_arranjo_tqs(b_tqs: float, h_tqs: float, arranjo: tuple[int, int, int], b_cm: float, h_cm: float,
                         quadrada: str = "eixos") -> list[tuple[int, int]]:
    """D-2453: o arranjo da LISPIL (Nb, NbH, NbB; NbH barras em cada face de lado H, cantos incluídos, e NbB
    intermediárias em cada face de lado B) nas faces do lance do Estructo, b (em x) × h (em y), como (nx, ny) do
    `arranjos.ArranjoRetangular`. A face de lado H é a do lado do Estructo com o mesmo comprimento. Na seção quadrada,
    VI.11d3c6 (D-2456): as faces de lado H paralelas a x, (NbH, NbB + 2), medido no EST-OP-CARGAS-16B (TQS V25): nos 7
    lances quadrados de arranjo assimétrico essa orientação bate com o ASFOCS (−5,2 a +0,8 %; P11 L6 6 ø16 3/0: 8,76 ×
    8,8; P15 L3 10 ø25 3/2: 42,42 × 43,4) e a outra não (10,76; 38,83). A D-2453 ficava com o MAIOR das duas
    orientações (errava o P11 L6); `quadrada="maior"` volta a ela. [] se o arranjo não fecha (2·NbH + 2·NbB ≠ Nb) ou
    os lados não casam."""
    nb, nbh, nbb = arranjo
    if nbh < 2 or nbb < 0 or 2 * nbh + 2 * nbb != nb:
        return []
    direta = abs(h_cm - h_tqs) <= TOL_LADO_CM and abs(b_cm - b_tqs) <= TOL_LADO_CM
    girada = abs(b_cm - h_tqs) <= TOL_LADO_CM and abs(h_cm - b_tqs) <= TOL_LADO_CM
    out = []
    if direta and not (girada and quadrada != "maior"):
        out.append((nbb + 2, nbh))            # faces de lado H paralelas a y
    if girada:
        out.append((nbh, nbb + 2))            # faces de lado H paralelas a x (na quadrada, D-2456)
    return list(dict.fromkeys(out))


def _acrescimo_do_estribo(e: LanceEstructo, li) -> float:
    """mm: o estribo do arranjo do TQS (BITE da LISPIL) menos o do arranjo do Estructo («ø6,3 c/20»); 0 se falta um dos
    dois. O recuo das barras muda com ele: no pilar de 20 cm da EST-OP-CAR, ø8 no lugar de ø6,3 pede 8 % mais aço."""
    m = re.match(r"\s*(?:\d+\s*)?ø\s*(\d+(?:,\d+)?)", e.estribo or "")
    bite = getattr(li, "estribo_mm", None)
    return 0.0 if m is None or not bite else bite - float(m.group(1).replace(",", "."))


def as_nec_no_arranjo_tqs(e: LanceEstructo | None, li) -> float | None:
    """D-2453: o As necessário do Estructo (cm², máx(As,mín; As,calc)) com as seções do lance dele e as barras na
    distribuição do arranjo escolhido pelo TQS (a linha do «L.» da LISPIL), ou None se falta dado ou a seção não é
    retangular."""
    if e is None or e.escolha is None or li is None or not li.arranjo or not li.bitolas or li.b_cm is None \
            or li.h_cm is None:
        return None
    from estructo.pilares.as_necessario import as_necessario_no_arranjo
    vals = []
    for nx, ny in faces_do_arranjo_tqs(li.b_cm, li.h_cm, li.arranjo, e.b_cm, e.h_cm):
        try:
            r = as_necessario_no_arranjo(e.escolha, nx, ny, li.bitolas[0][0],
                                         acrescimo_estribo_mm=_acrescimo_do_estribo(e, li))
        except (ValueError, AttributeError, TypeError):
            r = None
        if r is not None:
            vals.append(r.as_nec * 1e4)
    return max(vals) if vals else None


def _armadura_tqs(s: rp.LanceSelec | None) -> str:
    if s is None or not s.dimensionado or s.n_ferros is None:
        return "não dimensionado" if s is not None else ""
    return f"{s.n_ferros} ø{_txt(s.bitola_mm)}"


def _estribo_tqs(s: rp.LanceSelec | None) -> str:
    if s is None or s.estribo_mm is None:
        return ""
    return f"ø{_txt(s.estribo_mm)} c/{_txt(s.s_cm)}"


def _as_nec_asfocs(li) -> float | None:
    """D-1885: o As nec. da ASFOCS da bitola escolhida pelo TQS (a 1ª da LISPIL); sem ela, o menor do lance."""
    tab = getattr(li, "as_nec_asfocs", None) if li is not None else None
    if not tab:
        return None
    if li.bitolas:
        for bit, nec in tab.items():
            if abs(bit - li.bitolas[0][0]) < 1e-6:
                return nec
    return min(tab.values())


def _esforcos_de_calculo(lin, k, li, e, fator_tf_kn: float) -> None:
    """D-1885: Nd, Md (pelo valor, maior com maior, como o D-655) e λ (o maior das direções), lado a lado com a
    LISPIL, e o ℓe do Estructo; informativos (a LISPIL dá o esforço que PEDIU a armadura, nota A, não o maior)."""
    nd_t = li.nd_tf * fator_tf_kn if li is not None and li.nd_tf is not None else None
    nd_e = e.nd_gov if e is not None else None
    if nd_t is not None or nd_e is not None:
        lin(k, "Esforços de cálculo", "Nd da seção que dimensiona", "kN", nd_t, nd_e, INFO,
            "informativo: LISPIL FNd (nota A) × seção governante do Estructo")
    mt = (sorted((abs(li.mxd_tfcm), abs(li.myd_tfcm)), reverse=True)
          if li is not None and li.mxd_tfcm is not None and li.myd_tfcm is not None else None)
    me = (sorted((abs(e.mxd_gov), abs(e.myd_gov)), reverse=True)
          if e is not None and e.mxd_gov is not None and e.myd_gov is not None else None)
    for i, rot in enumerate(("Md, eixo de maior momento", "Md, eixo de menor momento")):
        t = mt[i] * fator_tf_kn / 100.0 if mt else None
        v = me[i] if me else None
        if t is not None or v is not None:
            lin(k, "Esforços de cálculo", rot, "kN·m", t, v, INFO, "informativo, pareado pelo valor")
    lam_e = max(e.lam) if e is not None and e.lam else None
    lam_t = li.lambda_ if li is not None else None
    if lam_t is not None or lam_e is not None:
        lin(k, "Esforços de cálculo", "λ (maior)", "", lam_t, lam_e, INFO, "informativo")
    if e is not None and e.le_m:
        lin(k, "Esforços de cálculo", "ℓe x / ℓe y (Estructo)", "m", None, None, INFO, "informativo",
            "", f"{e.le_m[0]:.2f} / {e.le_m[1]:.2f}".replace(".", ","))


ESCOLHA_INFORMATIVA = "informativo: escolha do detalhamento, com o aço necessário igual (D-2445)"


def _escolha_de_barras_informativa(linhas: list[Linha], inicio: int, s: rp.LanceSelec | None,
                                   e: LanceEstructo | None) -> None:
    """D-2445 (Eng. Rodrigo, 22/12/2026, cartão «Não, só informar»): com o aço necessário do lance dentro da tolerância,
    as barras diferentes das do TQS são escolha do detalhamento e ficam informativas; o estribo também, se só acompanha
    a bitola longitudinal. Continuam fora: barras com o aço necessário fora ou sem par, e estribo diferente com a mesma
    bitola longitudinal (aí a regra do estribo é que é outra). `linhas[inicio:]` são as do lance."""
    do_lance = range(inicio, len(linhas))
    nec = [linhas[i].situacao for i in do_lance if linhas[i].grupo == "Aço necessário" and linhas[i].situacao != INFO]
    if s is None or e is None or not nec or any(x != OK for x in nec):
        return
    outra_bitola = abs((s.bitola_mm or 0.0) - (e.bitola_mm or 0.0)) > 1e-6
    for i in do_lance:
        x = linhas[i]
        if x.situacao == FORA and (x.grandeza == "Armadura longitudinal" or (x.grandeza == "Estribo" and outra_bitola)):
            linhas[i] = replace(x, situacao=INFO, criterio=ESCOLHA_INFORMATIVA)


def comparar_pilar(nome: str, selec: list[rp.LanceSelec], lispil: list[rp.LanceLispil], carpil: list[rp.PisoCarpil],
                   est: list[LanceEstructo] | None, n_max_grupo: float, fator_tf_kn: float = KN_POR_TF,
                   versao_estructo: str = "", m_max_grupo: float = 0.0,
                   folgas: dict | None = None) -> ComparacaoViga:
    """Comparação de um pilar, lance a lance. `n_max_grupo` e `m_max_grupo`: o maior N e o maior |M| das verticais do
    TQS no edifício (kN, kN·m), pisos físicos do item 8. `folgas` (D-2353): {(pilar, lance do Estructo): (folga do |M|
    maior, do |M| menor)} em kN·m, a diferença do próprio TQS entre o caso 1 e a soma dos casos 2 a 4
    (`portico_rsx.folgas_da_pasta`)."""
    comp = ComparacaoViga(nome)
    sel = {s.numero: s for s in selec}
    lis = {x.numero: x for x in lispil}
    car = {c.piso: c for c in carpil}
    n_tqs = max([*sel, *lis, *car], default=0)
    est = est or []
    # D-1882: pelo piso quando todos os lances do Estructo têm o piso do topo (o L.n do TQS é o nº do piso); senão,
    # pela ordem, de baixo para cima (como antes)
    por_piso = bool(est) and all(e.piso is not None for e in est) and len({e.piso for e in est}) == len(est)
    if por_piso:
        par = {e.piso: e for e in est}
        chaves = sorted(set(par) | {*sel, *lis, *car})
    else:
        par = {k: e for k, e in enumerate(est, start=1)}
        chaves = list(range(1, max(n_tqs, len(est)) + 1))
    if not est:
        comp.avisos.append(f"{nome}: sem par no processamento do Estructo")
    elif not por_piso and len(est) != n_tqs:
        comp.avisos.append(f"{nome}: {n_tqs} lance(s) no TQS e {len(est)} no Estructo; pareados de baixo para cima")
    elif por_piso and set(par) != {*sel, *lis, *car}:
        so_t = sorted({*sel, *lis, *car} - set(par))
        so_e = sorted(set(par) - {*sel, *lis, *car})
        comp.avisos.append(f"{nome}: pareado pelo piso; " + "; ".join(
            x for x in (f"só no TQS L.{', L.'.join(map(str, so_t))}" if so_t else "",
                        f"só no Estructo piso {', '.join(map(str, so_e))}" if so_e else "") if x))
    arred = ARRED_N_TF * fator_tf_kn

    def lin(k, grupo, grandeza, un, t, e, situacao=INFO, criterio="", txt_t="", txt_e="", folga=0.0, arred_=0.0):
        comp.linhas.append(Linha(nome, k, grupo, grandeza, un, t, e, txt_t, txt_e, situacao, criterio, folga, arred_))

    for k in chaves:
        s, li, c = sel.get(k), lis.get(k), car.get(k)
        e = par.get(k)
        if s is None and li is None and c is None:
            lin(k, "Geometria", "Lance", "", None, None, SEM_PAR, "só no Estructo", txt_e=e.nivel if e else "")
            if e is not None:      # D-1882: o lance sem par no TQS guarda os dados do Estructo
                for rot, v in (("N topo (G + Q)", e.n_topo), ("N pé (G + Q)", e.n_base)):
                    if v is not None:
                        lin(k, "Esforços verticais", rot, "kN", None, v, SEM_PAR, "só no Estructo")
                if e.armadura or e.situacao:
                    lin(k, "Dimensionamento", "Armadura longitudinal", "", None, None, SEM_PAR, "só no Estructo",
                        "", e.armadura or e.situacao)
            continue
        # seção: menor e maior dimensão
        bt = (s.b_cm, s.h_cm) if s is not None and s.b_cm is not None else (li.b_cm, li.h_cm) if li else (None, None)
        titulo = s.titulo if s is not None else ""
        lin(k, "Geometria", "Lance (título no TQS / nível no Estructo)", "", None, None, INFO, "",
            titulo, e.nivel if e else "")
        if bt[0] is not None:
            tq = sorted(bt)
            es = sorted((e.b_cm, e.h_cm)) if e is not None else (None, None)
            for i, rot in enumerate(("Seção: menor dimensão", "Seção: maior dimensão")):
                sit, crit = INFO, ""
                if es[i] is not None:
                    sit = OK if abs(es[i] - tq[i]) <= TOL_SECAO_CM + 1e-9 else FORA
                    crit = "item 1 (±1 mm)"
                lin(k, "Geometria", rot, "cm", tq[i], es[i], sit, crit)
        # N só das verticais
        if c is not None:
            for rot, t_tf, e_kn in (("N topo (G + Q)", c.n_topo, e.n_topo if e else None),
                                    ("N pé (G + Q)", c.n_base, e.n_base if e else None)):
                t = t_tf * fator_tf_kn
                if e_kn is None:
                    lin(k, "Esforços verticais", rot, "kN", t, None, SEM_PAR if e is None else INFO,
                        "" if e is None else "sem o pórtico guardado no processamento")
                    continue
                lin(k, "Esforços verticais", rot, "kN", t, e_kn, avaliar(e_kn, t, TOL_ESFORCO, n_max_grupo, arred),
                    f"item 8 (±{limite(t, TOL_ESFORCO, n_max_grupo, arred):.2f} kN)".replace(".", ","), arred_=arred)
            if c.n_apoio is not None:
                lin(k, "Esforços verticais", "N no apoio, com o baldrame (TQS)", "kN", c.n_apoio * fator_tf_kn, None,
                    INFO, "barra sem peso do TQS entre o pé do pilar e a fundação")
            # D-655 item 3 (decidido em 27/11/2026): momentos cobrados pelo valor, maior com maior
            mt = sorted((c.my_max * fator_tf_kn, c.mz_max * fator_tf_kn), reverse=True)
            me = (e.m_maior, e.m_menor) if e is not None else (None, None)
            arred_m = ARRED_M_TF * fator_tf_kn
            fl = (folgas or {}).get((nome, e.numero), (0.0, 0.0)) if e is not None else (0.0, 0.0)
            for rot, t, e_kn, folga in (("|M| máx, eixo de maior momento (G + Q)", mt[0], me[0], fl[0]),
                                        ("|M| máx, eixo de menor momento (G + Q)", mt[1], me[1], fl[1])):
                if e_kn is None:
                    lin(k, "Esforços verticais", rot, "kN·m", t, None, SEM_PAR if e is None else INFO,
                        "" if e is None else "sem o pórtico guardado no processamento")
                    continue
                lin(k, "Esforços verticais", rot, "kN·m", t, e_kn,
                    avaliar(e_kn, t, TOL_ESFORCO, m_max_grupo, arred_m + folga),
                    f"item 8 (±{limite(t, TOL_ESFORCO, m_max_grupo, arred_m + folga):.2f} kN·m), pareado pelo valor"
                    .replace(".", ",", 1) + (f"; folga do TQS caso 1 × soma {folga:.2f} (D-2353)".replace(".", ",")
                                             if folga else ""), folga=folga, arred_=arred_m)
        # dimensionamento
        i_dim = len(comp.linhas)
        arm_t, arm_e = _armadura_tqs(s), (e.armadura if e is not None else "")
        if arm_t or arm_e:
            sit = INFO
            if arm_t and arm_e and s is not None and s.dimensionado:
                sit = OK if (s.n_ferros == e.n_barras and abs((s.bitola_mm or 0) - (e.bitola_mm or 0)) < 1e-6) else FORA
            lin(k, "Dimensionamento", "Armadura longitudinal", "", None, None, sit,
                "item 15 (igual)" if sit != INFO else "", arm_t, arm_e or (e.situacao if e else ""))
        as_t = li.bitolas[0][1] if li is not None and li.bitolas else (s.as_cm2 if s is not None else None)
        if as_t is not None or (e is not None and e.as_cm2 is not None):
            lin(k, "Dimensionamento", "As adotada", "cm²", as_t, e.as_cm2 if e else None, INFO, "informativo")
        if li is not None and li.as_nec_cm2 is not None:
            lin(k, "Dimensionamento", "ASnec (TQS, bitola escolhida)", "cm²", li.as_nec_cm2, None, INFO,
                "informativo: o TQS dimensiona por verificação")
        # D-1883 (Eng. Rodrigo, 11/12/2026): o aço do placar é o NECESSÁRIO calculado pelo TQS, nunca o da SELEC/
        # detalhamento, que tem edição à mão (aço crescente de cima para baixo na prumada). TQS: o AS das Nb barras
        # DIMENSIONADAS da LISPIL (bitola escolhida; o ASnec, menor e contínuo, segue informativo); Estructo: o As do
        # arranjo dimensionado. Os dois são arranjos dimensionados por verificação, antes do detalhamento.
        nec_lis = li.bitolas[0][1] if li is not None and li.bitolas else None
        # D-1885 (coordenador, 12/12/2026): a coluna AS da LISPIL é o aço EFETIVO do arranjo; o necessário de verdade é
        # o «As nec.» da ASFOCS, por lance e bitola (o da bitola escolhida pelo TQS; sem ela, o menor). Sem ASFOCS,
        # fica o AS das Nb da LISPIL (D-1883), com o nome dizendo qual é.
        # A ASFOCS não repete o lance igual ao de baixo: aí vale o ASnec da LISPIL (o mesmo número, 2 casas), que só
        # falta no pilar-parede.
        nec_asf = _as_nec_asfocs(li)
        if nec_asf is None and li is not None and li.as_nec_cm2 is not None:
            nec_asf, fonte = li.as_nec_cm2, "LISPIL ASnec"
        else:
            fonte = "ASFOCS"
        if nec_lis is not None and nec_asf is not None:
            lin(k, "Dimensionamento", "AS das Nb barras dimensionadas (TQS LISPIL)", "cm²", nec_lis, None, INFO,
                "informativo: aço efetivo do arranjo do TQS")
        # VI.11b (D-2233): do lado do Estructo, o As necessário contínuo (máx(As,mín; As,calc) do arranjo escolhido),
        # o par do «As nec.» do TQS; sem ele (lance não dimensionado pelo Estructo nesta versão), o As do arranjo
        # o As do arranjo (TQS LISPIL, Nb) continua com o do arranjo do Estructo
        usa_nec = nec_asf is not None and e is not None and e.as_nec_cm2 is not None
        nec_e = e.as_nec_cm2 if usa_nec else (e.as_cm2 if e is not None else None)
        lado_e = "As nec. (Estructo, máx(As,mín; As,calc))" if usa_nec else "As dimensionada (Estructo)"
        # D-2453 (22/12/2026, cargas especiais VI.11d3c): o «As nec.» do TQS é o do arranjo que o TQS escolheu, e o
        # necessário muda com a distribuição das barras (P10 L9: 12 ø16 com 5 barras em cada face de 50 cm pedem
        # 21,5 cm²; o arranjo do Estructo, com mais barras nas faces de 30 cm, 16,3). O par justo é o necessário do
        # Estructo NA DISTRIBUIÇÃO DO TQS; o do arranjo do próprio Estructo fica informativo
        nec_dist = as_nec_no_arranjo_tqs(e, li) if usa_nec else None
        if nec_dist is not None:
            lin(k, "Aço necessário", f"As nec. (TQS {fonte}) × {lado_e}, no arranjo do Estructo", "cm²", nec_asf,
                nec_e, INFO, "informativo: a distribuição das barras do Estructo é outra (D-2453)")
            nec_e, lado_e = nec_dist, "As nec. (Estructo, no arranjo do TQS)"
        nec_t, rot = ((nec_asf, f"As nec. (TQS {fonte}) × {lado_e}") if nec_asf is not None else
                      (nec_lis, f"As dimensionada (TQS LISPIL, Nb) × {lado_e}"))
        if nec_asf is None and nec_t is not None and nec_e is not None and e.na_bitola is not None and \
                e.lam is not None and max(e.lam) > 90.0 and abs(li.bitolas[0][0] - (e.bitola_mm or 0.0)) > 1e-6:
            igual = e.na_bitola(li.bitolas[0][0])                # VI.11g4: a mesma bitola dos dois lados
            if igual is not None:
                lin(k, "Aço necessário", rot, "cm²", nec_t, nec_e, INFO,
                    "informativo: a bitola escolhida pelo Estructo é outra (D-2445)")
                nec_e, rot = igual, rot + ", na bitola do TQS"
            else:
                rot += " (sem arranjo do Estructo na bitola do TQS)"
        if nec_t is not None and nec_e is not None:
            lin(k, "Aço necessário", rot, "cm²", nec_t,
                nec_e, avaliar(nec_e, nec_t, TOL_AS, 0.0),
                f"item 13 (±{limite(nec_t, TOL_AS, 0.0):.2f} cm²)".replace(".", ","))
        if li is not None or (e is not None and e.nd_gov is not None):
            _esforcos_de_calculo(lin, k, li, e, fator_tf_kn)
        est_t, est_e = _estribo_tqs(s), (e.estribo if e is not None else "")
        if est_t or est_e:
            sit = OK if est_t and est_e and est_t == est_e else (FORA if est_t and est_e else INFO)
            lin(k, "Dimensionamento", "Estribo", "", None, None, sit, "item 15 (igual)" if sit != INFO else "",
                est_t, est_e)
        _escolha_de_barras_informativa(comp.linhas, i_dim, s, e)
        if li is not None and li.lambda_ is not None:
            lin(k, "Dimensionamento", "λ (TQS)", "", li.lambda_, None, INFO,
                f"λ1 = {_txt(li.lambda_lim)}" if li.lambda_lim is not None else "")
        if li is not None and li.nd_tf is not None:
            lin(k, "Dimensionamento", "Nd que selecionou a armadura (TQS) × Nd máx (Estructo)", "kN",
                li.nd_tf * fator_tf_kn, e.nd_max if e else None, INFO,
                f"TQS: caso {li.caso}, combinação {li.combinacao} (nota A: não é necessariamente o maior)")
        elif li is not None and li.observacao:
            lin(k, "Dimensionamento", "Observação do TQS", "", None, None, INFO, "", li.observacao,
                e.situacao if e else "")
        if s is not None and not s.dimensionado:
            comp.avisos.append(f"{nome}, lance {k}: o TQS não dimensionou (LANCE SEM DIM)")
        if e is not None and e.ok is False:
            comp.avisos.append(f"{nome}, lance {k}: Estructo {e.situacao}")
    comp.hipoteses = hipoteses(selec, lispil, versao_estructo)
    return comp


def hipoteses(selec, lispil, versao_estructo: str = "", fck_estructo: str = "", cob_estructo: str = "") -> list[Hipotese]:
    s0 = next((s for s in selec if s.fck_mpa is not None), None)
    c0 = next((x.criterios for x in lispil if x.criterios is not None), None)
    metodos = sorted({s.metodo for s in selec if s.metodo})
    out = [
        Hipotese("Esforços comparados", "Pórtico espacial, caso 1 (todas as verticais), característico (CARPIL)",
                 "Pórtico espacial, PP + Permanente + Variável, característico"),
        Hipotese("Esforços do dimensionamento", "Combinações do TQS-Pilar (pórtico com vento quando houver)",
                 "Combinações ELU dos critérios do projeto (pórtico do Estructo)", igual=False),
        Hipotese("2ª ordem local", ", ".join(metodos) or "—",
                 "15.8.3 (pilar-padrão ou método geral, conforme λ), 15.9.3 no pilar-parede", igual=False),
    ]
    if s0 is not None:
        out.append(Hipotese("fck", f"{_txt(s0.fck_mpa)} MPa", fck_estructo or "do pilar / pavimento",
                            igual=None if fck_estructo else False))
        out.append(Hipotese("Cobrimento", f"{_txt(s0.cobrimento_cm)} cm", cob_estructo or "do pilar (classe de agressividade)",
                            igual=None if cob_estructo else False))
    if c0 is not None:
        out.append(Hipotese("γc / γs", f"{_txt(c0.gama_c)} / {_txt(c0.gama_s)}", "1,4 / 1,15"))
        out.append(Hipotese("As mín / máx", f"{_txt(c0.as_min_pct)} % / {_txt(c0.as_max_pct)} %",
                            "17.3.5.3: máx(0,15·Nd/fyd; 0,4 %·Ac) / 8 % (com traspasse)", igual=False))
        if c0.gama_n:
            out.append(Hipotese("γ adicional (GmapN GmapM GmavN Gmavm)", " ".join(_txt(x) for x in c0.gama_n),
                                "γn da 13.2.3 pela menor dimensão", igual=False))
    out.append(Hipotese("Versão", "TQS-Pilar (versão no cabeçalho da SELEC)", f"Estructo {versao_estructo}".strip(),
                        igual=False))
    return out


def ler_pilares(pasta) -> tuple[dict, dict, dict, list[str]]:
    """(selec, lispil, carpil, avisos) da pasta do edifício do TQS; arquivo que falta vira aviso."""
    avisos = []
    saida = []
    for partes, leitor in ((("PILAR", "SELEC.LST"), rp.ler_selec), (("PILAR", "LISPIL.LST"), rp.ler_lispil),
                           (("ESPACIAL", "CARPIL.LST"), rp.ler_carpil)):
        arq = rp.arquivo(pasta, *partes)
        if arq is None:
            avisos.append("\\".join(partes) + " não encontrado na pasta do TQS")
            saida.append({})
            continue
        try:
            saida.append(leitor(rp.ler_texto(arq)))
        except (OSError, ValueError) as erro:
            avisos.append(f"{arq.name} não lido ({erro})")
            saida.append({})
    # D-1885: a LISPIL da raiz da PILAR é a do último processamento (pode ter um pilar só): os pilares que faltam vêm
    # das subpastas de cada pilar; e o As nec. de cada lance e bitola vem da ASFOCS de cada pilar
    lispil = saida[1]
    for arq in rp.arquivos_dos_pilares(pasta, "LISPIL.LST"):     # a da raiz já está lida: setdefault a mantém
        try:
            for nome, lances in rp.ler_lispil(rp.ler_texto(arq)).items():
                lispil.setdefault(nome, lances)
        except (OSError, ValueError) as erro:
            avisos.append(f"{arq.parent.name}\\{arq.name} não lido ({erro})")
    if lispil and "PILAR\\LISPIL.LST não encontrado na pasta do TQS" in avisos:
        avisos.remove("PILAR\\LISPIL.LST não encontrado na pasta do TQS")
    asfocs: dict[str, dict[int, dict[float, float]]] = {}
    for arq in reversed(rp.arquivos_dos_pilares(pasta, "ASFOCS.LST")):      # a da subpasta do pilar prevalece
        try:
            asfocs.update(rp.ler_asfocs(rp.ler_texto(arq)))
        except (OSError, ValueError) as erro:
            avisos.append(f"{arq.parent.name}\\{arq.name} não lido ({erro})")
    for nome, lances in lispil.items():
        for la in lances:
            la.as_nec_asfocs = dict(asfocs.get(nome, {}).get(la.numero, {}))
    if not saida[0] and not lispil:
        raise ValueError("a pasta não tem resultados de pilares do TQS (PILAR\\SELEC.LST e LISPIL.LST): processe os "
                         "pilares no TQS")
    return saida[0], lispil, saida[2], avisos


def comparar_edificio(selec: dict, lispil: dict, carpil: dict, estructo: dict[str, list[LanceEstructo]],
                      fator_tf_kn: float = KN_POR_TF, versao_estructo: str = "",
                      folgas: dict | None = None) -> tuple[list[ComparacaoViga], list[str]]:
    """Comparação de todos os pilares do TQS (pela SELEC, LISPIL ou CARPIL) com os do Estructo, pelo nome."""
    from estructo.desenho.montagem import chave_natural
    est = {normalizar_nome(k): v for k, v in estructo.items()}
    nomes = sorted(set(selec) | set(lispil) | set(carpil), key=chave_natural)
    n_max = max((c.n_base * fator_tf_kn for ps in carpil.values() for c in ps), default=0.0)
    m_max = max((max(c.my_max, c.mz_max) * fator_tf_kn for ps in carpil.values() for c in ps), default=0.0)
    comps = [comparar_pilar(n, selec.get(n, []), lispil.get(n, []), carpil.get(n, []), est.get(normalizar_nome(n)),
                            n_max, fator_tf_kn, versao_estructo, m_max,
                            {(n, k): v for (p, k), v in (folgas or {}).items() if normalizar_nome(p) == normalizar_nome(n)})
             for n in nomes]
    tqs = {normalizar_nome(n) for n in nomes}
    so_estructo = sorted((k for k in estructo if normalizar_nome(k) not in tqs), key=chave_natural)
    avisos = [f"Pilares só no Estructo: {', '.join(so_estructo)}"] if so_estructo else []
    if not carpil:
        avisos.append("Sem ESPACIAL\\CARPIL.LST: o N das verticais não é comparado")
    return comps, avisos


__all__ = ["CASOS_VERTICAIS", "LanceEstructo", "NormalLance", "comparar_edificio", "comparar_pilar",
           "combinacao_verticais", "cotas_dos_pisos", "hipoteses", "lances_do_estructo", "ler_pilares", "normais_verticais",
           "piso_do_topo"]
