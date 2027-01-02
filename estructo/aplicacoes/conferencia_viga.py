"""P.15d3a: armadura adotada × calculada da viga, pelos ferros do desenho (`conferencia_armadura`).

O detalhe da viga guarda, na criação, o As que o dimensionamento pediu em cada seção da flexão (vão e apoio), a armadura
comprimida das seções de armadura dupla e os estribos de cada faixa. Na elevação e nas barras rebatidas x é a posição ao longo
da viga, então a adotada de uma seção soma as barras da face que passam por ela no desenho.

- Cada barra conta pela fração de ℓb que tem além da seção (NBR 6118:2023, 9.4.2.4 e 9.4.2.5); a que vai até a ponta da viga,
  inteira. No vão, pelo lado mais curto.
- Traspasse: as duas peças somadas valem no máximo a maior delas, e menos quando o comprimento em comum é menor que ℓb.
- Apoio, negativo: cada lado do apoio com vão se confere em separado, e vale o menor: no degrau do topo as barras de um lado não
  servem ao outro. Armadura comprimida: nas duas faces do apoio, como `armacao.area_de_baixo_no_ponto` (D-2621).
- Estribos: em todo o trecho da faixa tem de haver um estribo do mesmo tipo com a taxa por ramo e o espaçamento máximo.

Ao longo da viga (V.8b): além das seções de maior momento, o As pedido pela envoltória decalada (18.3.2.3.1) em cada estação da
análise, nas duas faces (`_pedido_ao_longo`), contra as barras que passam ali. É o que acusa a barra encurtada ou deslocada
que ainda cobre o meio do vão. Só aparece linha no trecho que falta.

O pedido sai sempre da armação do cálculo, antes das edições gravadas na viga (`VigaProcessada.armacao_calculo`, D-4551). As pontas
nos apoios estão em `conferencia_viga_apoios` (V.8c), a altura útil das camadas desenhadas em `conferencia_viga_altura` (V.8d), a
pele em `conferencia_viga_pele` (V.8e) e a viga inclinada, desfeito o giro do desenho, em `conferencia_viga_ferros`."""
from __future__ import annotations

import math

from estructo.aplicacoes import conferencia_viga_altura as va
from estructo.aplicacoes import conferencia_viga_ferros as vf
from estructo.aplicacoes.conferencia_armadura import LinhaConferencia, _area, _arranjo, arranjo_texto, area_barra_cm2
from estructo.desenho import ferro_desenho as fdz

FOLGA_PONTA = 0.02          # m: acerto de desenho na ponta da barra
TRASPASSE_LB = 2.5
TRASPASSE_DA_BARRA = 0.8     # com mais que isso do comprimento dela em comum, a barra é reforço ao lado da outra, e não emenda
FOLGA_AO_LONGO = 0.005      # fração da As, a mesma de `armacao.FOLGA_NO_APOIO`
PASSO_AO_LONGO = 0.10       # m
PERTO_DO_DEGRAU = 1.0       # m: junto do degrau do topo ou do fundo as duas peças não se somam como traspasse
NOME_FACE = {"inferior": "embaixo", "superior": "em cima"}
NOME_PAPEL = {"": "estribos", "externo": "estribos externos", "interno": "estribos internos"}


def _intervalo(f) -> tuple[float, float]:
    xs = [p[0] for p in f.pontos]
    return min(xs), max(xs)


def _face(f, topo: float) -> str | None:
    """A face pela posição da barra rebatida: acima da elevação ou abaixo dela."""
    y = sum(p[1] for p in f.pontos) / len(f.pontos)
    return "superior" if y > topo else "inferior" if y < 0.0 else None


def _pedido_ao_longo(doc, ex: dict, res, arm, par) -> dict:
    """{face: [[s, cm², d, seção]]}: o As que o momento decalado pede em cada estação (18.3.2.3.1), pela capacidade do arranjo real
    (`armacao.capacidade`), mais o ΔAsl da torção do vão. Nunca mais que o As que o próprio detalhe do cálculo tem ali
    (D-4550): onde a conta por barra fica curta sem edição nenhuma, a referência é o que o cálculo deixou. `d` é a altura útil do
    arranjo desse As (V.8d) e `seção`, a posição em `ex["concreto"]["secoes"]`. `doc`: os ferros da armação do cálculo `arm`."""
    from types import SimpleNamespace

    from estructo.vigas import armacao as am
    ent, pv, dec = res.entrada, res.parametros, res.decalada
    cap, fator = am.capacidade(res, par), am._fator_da_altura(res)
    lb_face = am._lb_porta(res)
    lb_porta = lb_face if par.porta_na_capacidade else None
    a1, (ini, fim) = area_barra_cm2(pv.phi_long), ex["pontas"]
    duplas = _armaduras_duplas(res)
    saida = {}
    for face, ys, sinal in ((am.INFERIOR, dec.m_max, 1.0), (am.SUPERIOR, dec.m_min, -1.0)):
        barras, pontos = _barras(doc, ex, face), []
        for x, y in _a_cada_passo(am._com_os_degraus(ent, dec.x, ys)):
            m, x = sinal * y, round(float(x), 4)                # o x guardado, para a conferência medir no mesmo ponto
            if not ini - 1e-9 <= x <= fim + 1e-9:
                continue
            torcao = _delta_torcao(res, SimpleNamespace(rotulo="Vão", s=x))       # pedida também na face sem momento
            if m <= am.POSITIVO_NO_APOIO_MINIMO and torcao <= 0.0:
                continue
            partes = _partes_em(ex, barras, x)
            tem = _area_da_secao(partes)
            outros = am.outros_na_face(arm.barras, face, x, lb_porta)
            abaixada = fator is not None and any(fator(arm.barras, b, x) < 1.0 - 1e-9 for b in arm.barras
                                                 if b.face == face and b.s0 <= x <= b.s1)
            req = 0.0 if m <= am.POSITIVO_NO_APOIO_MINIMO else tem if abaixada else _area_para(lambda n: am._cap_equivalente(cap, face, n, outros, x), m, tem / a1) * a1
            # a `capacidade` não conta a As′: na mesma seção de concreto, o pedido não passa do da seção de armadura dupla
            if not abaixada and (tetos := [d for d in duplas if d[0] == face and m <= d[2] * (1.0 + 1e-6)]):
                secao = _secao_resistente(ent, x, face)
                req = min([req] + [d[3] for d in tetos if d[4] == secao])
            req, k = min(tem, req + torcao), va.indice(ex["concreto"], va.secao_em(ent, x, face))
            d = va.d_do_pedido(ex["concreto"], k, face, max(2, math.ceil(req / a1 - 1e-6)), pv.phi_long, outros)
            req = min(req, tem * va.fracao(ex, partes, face, d, k))
            pontos.append([x, round(float(req), 4), round(float(d), 3), k])
        saida[face] = pontos
    return saida


def _secao_resistente(ent, x: float, face: str) -> tuple:
    """(bw, h, mesa comprimida) em x, para saber se duas seções da viga são iguais."""
    from estructo.vigas import armacao as am
    from estructo.vigas.dimensionamento import mesa_flexao
    if face == am.INFERIOR:
        mesa = mesa_flexao(ent, x, next((a for a in ent.apoios if a.s0 - 1e-9 <= x <= a.s1 + 1e-9), None))
    else:
        mesa = ent.mesa_inf_vao(ent.vao_em(x)) if ent.mesas_inf else None
    return tuple(round(v, 4) for v in am.secao_no_ponto(ent, x)), tuple(round(v, 6) for v in mesa or ())


def _armaduras_duplas(res) -> list[tuple]:
    """[(face, s, |Md|, As, seção)] das seções com armadura dupla. Fica fora a que foi dimensionada com outra seção que a de s (o
    lado do apoio que manda, D-4451, ou o vão com a seção variável): o As dela não serve de teto."""
    from estructo.vigas import armacao as am
    from estructo.vigas.dimensionamento import secao_flexao
    ent, saida = res.entrada, []
    for sf in res.flexao:
        if sf.resultado is None or not sf.resultado.armadura_dupla:
            continue
        face = am.INFERIOR if sf.resultado.positivo else am.SUPERIOR
        secao = _secao_resistente(ent, sf.s, face)
        apoio = next((a for a in ent.apoios if a.s0 - 1e-9 <= sf.s <= a.s1 + 1e-9), None)
        calculo = tuple(round(v * 100.0, 4) for v in secao_flexao(ent, sf.s, apoio))
        if (ent.secoes or ent.desniveis) and (sf.lado_que_manda or calculo != secao[0]):
            continue
        saida.append((face, sf.s, abs(sf.md), sf.resultado.as_adotada, secao))
    return saida


def _a_cada_passo(pontos: list) -> list[tuple[float, float]]:
    """A envoltória com um ponto a cada `PASSO_AO_LONGO`, na reta entre as estações da análise (que podem passar de meio metro: a
    ponta de uma barra cairia entre duas)."""
    saida = [pontos[0]] if pontos else []
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:]):
        n = max(1, math.ceil((x1 - x0) / PASSO_AO_LONGO - 1e-6))
        saida += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(1, n + 1)]
    return saida


def adotada_ao_longo(doc, ex: dict) -> dict:
    """{face: [(s, cm²)]} da armadura desenhada, de uma ponta à outra da viga (o diagrama do editor, V.8a)."""
    doc, (ini, fim) = vf.do_desenho(doc), ex["pontas"]
    n = max(1, math.ceil((fim - ini) / PASSO_AO_LONGO))
    ss = [ini + (fim - ini) * k / n for k in range(n + 1)]
    return {face: [(s, _as_em(ex, barras, s)) for s in ss] for face in NOME_FACE for barras in (_barras(doc, ex, face),)}


def _area_para(mrd, m: float, n_max: float) -> float:
    """O menor número (equivalente) de barras com MRd ≥ m, até `n_max`; `mrd` é linear entre os inteiros."""
    antes = 0.0
    for k in range(1, math.floor(n_max + 1e-9) + 1):
        c = mrd(k)
        if c is None:
            return n_max
        if c >= m:
            return k if c <= antes else k - 1 + (m - antes) / (c - antes)
        antes = c
    c = mrd(n_max)
    resto = n_max - math.floor(n_max + 1e-9)
    return n_max if c is None or c <= max(m, antes) else n_max - resto * (c - m) / (c - antes)


def _partes_em(ex: dict, barras: list, s: float) -> list[tuple]:
    """As `_parcelas` na seção s, com a ancoragem para o lado mais curto."""
    emendas = not any(abs(s - g) <= PERTO_DO_DEGRAU for g in ex.get("degraus", ()))
    return _parcelas_em_barras(ex, barras, s, emendas=emendas, minimo=True)


def _as_em(ex: dict, barras: list, s: float) -> float:
    """cm² que trabalham na seção s."""
    return _area_da_secao(_partes_em(ex, barras, s))


def ao_longo(doc, ex: dict) -> dict:
    """{face: [(s, adotada, pedida)]} em cm², nas estações da envoltória; vazio no detalhe gravado antes da V.8b."""
    doc, saida = vf.do_desenho(doc), {}
    for face, pontos in (ex.get("envoltoria") or {}).items():
        barras, saida[face] = _barras(doc, ex, face), []
        for s, req, *altura in pontos:
            partes = _partes_em(ex, barras, s)
            tem = _area_da_secao(partes)
            # com as camadas mais altas que as do pedido, a área que trabalha; ela só aparece onde falta
            util = tem * va.fracao(ex, partes, face, *altura) if altura else tem
            saida[face].append((s, util if falta_ao_longo((s, util, req)) else tem, req))
    return saida


def falta_ao_longo(ponto) -> bool:
    """(s, adotada, pedida): falta aço na estação."""
    return ponto[1] < ponto[2] * (1.0 - FOLGA_AO_LONGO) - 1e-4


def _linhas_ao_longo(doc, ex: dict, das_secoes: list) -> list[LinhaConferencia]:
    """Uma linha por trecho em que falta aço, com o ponto de pior razão. O trecho que contém uma seção já em falta não se
    repete: a linha da seção diz o mesmo."""
    ruins = [(sec["face"], sec["s"]) for sec, ln in zip(ex["secoes"], das_secoes) if ln.atende is False]
    saida = []
    for face, pontos in ao_longo(doc, ex).items():
        trecho: list = []
        for p in [*pontos, None]:
            if p is not None and falta_ao_longo(p):
                trecho.append(p)
                continue
            if trecho:
                a, b = trecho[0][0], trecho[-1][0]
                if not any(f == face and a - PASSO_AO_LONGO - 1e-6 <= s <= b + PASSO_AO_LONGO + 1e-6 for f, s in ruins):
                    s, tem, req = min(trecho, key=lambda q: q[1] / q[2])
                    onde = f"de {a:.2f} a {b:.2f} m" if b - a > 0.005 else f"em {a:.2f} m"
                    barras = [f for f, *_r in _parcelas_em_barras(ex, _barras(doc, ex, face), s, minimo=True)]
                    saida.append(LinhaConferencia(f"trecho_{face}_{a:.2f}", f"Trecho {onde}, {NOME_FACE[face]}".replace(".", ","),
                                                  _arranjo(barras), tem, req, f"envoltória decalada, pior em {s:.2f} m".replace(".", ",")))
            trecho = []
    return saida


def exigencias(doc, res, arm, par=None, calculo=None) -> dict | None:
    """`aplicacao["exigido"]` da viga recém-desenhada com a armação `arm`; None sem seções calculadas. `calculo`: a armação antes
    das edições gravadas na viga, se houver; é dela que saem os limites do pedido (D-4551)."""
    from estructo.vigas import armacao as am
    ent, pv = res.entrada, res.parametros
    # a barra começa no cobrimento da ponta: o Md da ponta da viga se confere ali (como `armacao.descobertos`)
    ini, fim = ent.s_inicio + pv.cobrimento, ent.s_fim - pv.cobrimento
    secoes = []
    for sf in res.flexao:
        r = getattr(sf, "resultado", None)
        if r is None:
            continue
        face, outra = (am.INFERIOR, am.SUPERIOR) if r.positivo else (am.SUPERIOR, am.INFERIOR)
        s = float(min(max(sf.s, ini), fim))
        lados = _lados_do_apoio(ent, sf.rotulo)
        secoes.append({"rotulo": sf.rotulo, "s": s, "face": face, "req": float(r.as_adotada + _delta_torcao(res, sf)),
                       "lados": [lado for lado, _x in lados], "degrau": _degrau_no_apoio(ent, lados, s)})
        comp = max(r.as_comp, sf.as_comp_vao or 0.0)                       # a maior das duas, como D-2621
        if r.armadura_dupla and comp > 0:
            secoes.append({"rotulo": f"{sf.rotulo}, comprimida", "s": s, "face": outra, "req": float(comp),
                           "faces_apoio": [float(x) for _lado, x in lados]})
    if not secoes:
        return None
    estribos, outros = {}, []
    livres = list(arm.barras)
    faixas = [e for e in arm.estribos if not e.suspensao]
    pele, grampos, desenho = {}, [], vf.do_desenho(doc)
    for id_, f in desenho.lista:
        x0, x1 = _intervalo(f)
        if f.faixa is None:
            b = next((b for b in livres if arm.marca(b) == f.marca and b.qtd == f.quantidade
                      and abs(b.s0 - x0) + abs(b.s1 - x1) < 2e-3), None)
            if b is not None and b.face in NOME_FACE:
                livres.remove(b)
                continue
            if b is not None:
                livres.remove(b)
                pele[id_] = vf.alturas_proprias(b, ent, pv.cobrimento * 100.0)
            elif any(arm.marca(g) == f.marca for g in arm.grampos_ancoragem):
                grampos.append(id_)
        else:
            meio = (f.faixa[0][0] + f.faixa[1][0]) / 2
            e = next((e for e in faixas if arm.marca(e) == f.marca and abs((e.s0 + e.s1) / 2 - meio) < 2e-3
                      and e.qtd == fdz.quantidade_total(f)), None)
            ref = _referencia(res, e) if e is not None else {}
            if ref:
                faixas.remove(e)
                posicoes = max(1, math.ceil((e.s1 - e.s0) * 100 / e.s - 1e-6))
                estribos[id_] = {"rotulo": f"Vão {e.vao}", "s0": float(e.s0), "s1": float(e.s1), "papel": e.papel,
                                 "ramos": e.ramos, "por_posicao": max(1, round(e.qtd / posicoes)), **ref}
                continue
        outros.append(id_)
    lb_phi = {face: am.lb_cm(am.fck_das_barras(res.entrada, pv, face == am.SUPERIOR), 10.0, pv.fyk, face == am.INFERIOR, pv.crit) / 1000.0
              for face in NOME_FACE}                                                                               # m/mm
    ex = {"secoes": secoes, "estribos": estribos, "outros": outros, "lb_phi": lb_phi, "pontas": [float(ini), float(fim)]}
    degraus = [float(g[0]) for g in ent.degraus] + [float(g[0]) for g in am.degraus_do_fundo(ent, ini, fim)]
    if degraus:
        ex["degraus"] = degraus
    if ent.degraus:
        ex["topo"] = _trechos_do_topo(ent, pv)
    if par is not None:
        _com_a_armacao_do_calculo(ex, res, calculo or arm, par, desenho.topo, pele, grampos)
    return ex


def _com_a_armacao_do_calculo(ex: dict, res, arm, par, topo: float, pele: dict, grampos: list) -> None:
    """Completa `ex` com o pedido ao longo da viga, a altura útil, os apoios e a pele, medidos na armação do cálculo (V.8b a V.8e)."""
    from estructo.aplicacoes import conferencia_viga_apoios as vap
    from estructo.aplicacoes import conferencia_viga_pele as vpl
    ent, pv = res.entrada, res.parametros
    calculo = vf.do_calculo(arm, topo, ent, pv.cobrimento * 100.0)
    # antes de medir a armação: a barra reta que chega à ponta livre do balanço não conta inteira
    ex.update(concreto=va.dados(ent, pv, par), livres=vap.pontas_livres(ent, ex), fyk=float(pv.fyk))
    ex["envoltoria"] = _pedido_ao_longo(calculo, ex, res, arm, par)
    flexao = {sf.rotulo: sf.resultado for sf in res.flexao if sf.resultado is not None}
    for sec in ex["secoes"]:
        if sec.get("faces_apoio") or sec["rotulo"] not in flexao:
            continue
        r = flexao[sec["rotulo"]]
        largura = ent.largura_das_barras(r.sec.bw / 100.0, sec["face"] == "inferior") * 100.0
        sec["d"] = round(float(r.sec.h - r.d_linha), 3)
        sec["k"] = va.indice(ex["concreto"], (largura, r.sec.bw, r.sec.h, r.sec.bf if r.sec.hf else r.sec.bw, r.sec.hf or 0.0))
        partes = _partes_da_secao(calculo, ex, sec)
        sec["teto"] = round(_area_da_secao(partes) * va.fracao(ex, partes, sec["face"], sec["d"], sec["k"]), 4)
    ex.update(vap.exigencias(ex, res, arm, calculo), ids_grampos=grampos)
    if (da_pele := vpl.exigencias(ex, res, calculo)) is not None:
        ex["pele"] = {**da_pele, "ferros": pele}


def _lados_do_apoio(ent, rotulo: str) -> list[tuple[str, float]]:
    """[(lado com vão, face do apoio daquele lado)] do apoio do rótulo; vazio no vão."""
    if not rotulo.startswith("Apoio"):
        return []
    saida = []
    for lado, do_vao, face in (("esq", "apoio_dir", "s0"), ("dir", "apoio_esq", "s1")):
        ap = next((a for v in ent.vaos if (a := getattr(v, do_vao)) is not None and f"Apoio {a.nome}" == rotulo), None)
        if ap is not None:
            saida.append((lado, getattr(ap, face)))
    return saida


def _degrau_no_apoio(ent, lados: list, s: float) -> bool:
    """O topo da viga muda de nível no apoio: as barras de cima param nele de cada lado, sem traspasse (D-798)."""
    from estructo.vigas.armacao import DEGRAU_MINIMO
    xs = [x for _lado, x in lados] + [s]
    return bool(lados) and any(min(xs) - 0.05 <= g[0] <= max(xs) + 0.05 and abs(g[2] - g[1]) >= DEGRAU_MINIMO - 1e-9
                               for g in ent.degraus)


def _delta_torcao(res, sf) -> float:
    """ΔAsl (cm²) que a torção soma à flexão da face (17.5.1.6 b, D-408); no apoio, o maior dos vãos vizinhos, como
    `armacao.armar_viga`."""
    from estructo.vigas.armacao import ParametrosArmacao
    vaos = res.entrada.vaos
    if sf.rotulo.startswith("Apoio"):
        perto = [v for v in vaos for a in (v.apoio_esq, v.apoio_dir) if a is not None and f"Apoio {a.nome}" == sf.rotulo]
    else:
        perto = [v for v in vaos if v.s0 - 1e-6 <= sf.s <= v.s1 + 1e-6][:1]
    trechos = [t for t in res.cortante if t.vao in {v.indice for v in perto}]
    return max([0.0] + [t.torcao.asl_face(True) for t in trechos
                        if t.torcao is not None and t.tsd >= ParametrosArmacao().tsd_ruido])


def _referencia(res, e) -> dict:
    from estructo.aplicacoes.viga_desenho import _referencia_estribo
    return _referencia_estribo(res, e)


def _barras(doc, ex: dict, face: str) -> list:
    """[(id, ferro, x0, x1, ℓb)] das barras longitudinais desenhadas na face, sem a pele e os grampos de ancoragem."""
    ferros = vf.do_desenho(doc)
    if face not in ferros.barras:
        pele, grampos = ferros.especiais(ex)
        ferros.barras[face] = [(id_, f, *_intervalo(f), ex["lb_phi"][face] * f.bitola) for id_, f in ferros.lista
                               if id_ not in ex["outros"] and id_ not in ex["estribos"] and id_ not in pele and id_ not in grampos
                               and f.faixa is None and f.tipo != "estribo" and _face(f, ferros.topo) == face]
    return ferros.barras[face]


def _ancorada(dist: float, lb: float, bitola: float, minimo: bool) -> float:
    """Fração da barra com `dist` além da seção; com `minimo`, nada abaixo do ℓb,mín (9.4.2.5), como `armacao._fracao_reta`."""
    if minimo and dist < max(0.3 * lb, bitola / 100.0, 0.10) - 1e-9:
        return 0.0
    return min(1.0, max(0.0, dist / lb))


def _trechos_do_topo(ent, pv) -> dict:
    """`exigido["topo"]`, só na viga com degrau do topo: [s0, s1, topo, fundo] (cm, para baixo do topo mais alto) de cada trecho e o recuo da barra."""
    xs = [ent.s_inicio, *sorted({s for s, *_r in ent.secoes[1:]} | {s for s, _d in ent.desniveis[1:]}), ent.s_fim]
    trechos = []
    for a, b in zip(xs, xs[1:]):
        m = 0.5 * (a + b)
        trechos.append([float(a), float(b), ent.desnivel(m) * 100.0, (ent.desnivel(m) + ent.secao(m)[1]) * 100.0])
    return {"trechos": trechos, "recuo": pv.cobrimento * 100.0 + pv.phi_estribo / 10.0}


def _lb_entre(ex: dict, f, a: float, b: float, lb: float) -> float:
    """ℓb médio da barra de cima entre a e b. A que atravessa o degrau do topo fica sob o topo baixo: no trecho alto pode estar em boa
    aderência (9.3.1), e cada trecho ancora a parte dele, como `armacao._lb_porta` (D-4556). As outras, o `lb` de sempre (má aderência)."""
    topo = ex.get("topo")
    if topo is None or b - a <= 1e-6 or _face(f, 0.0) != "superior":
        return lb
    from estructo.vigas.armacao import DEGRAU_MINIMO, boa_aderencia
    x0, x1 = _intervalo(f)
    niveis = [t[2] for t in topo["trechos"] if min(x1, t[1]) - max(x0, t[0]) > FOLGA_PONTA]
    if not niveis or max(niveis) - min(niveis) < DEGRAU_MINIMO * 100.0 - 1e-6:
        return lb
    eixo, soma = max(niveis) + topo["recuo"] + f.bitola / 20.0, 0.0
    for s0, s1, cima, fundo in topo["trechos"]:
        if (parte := min(b, s1) - max(a, s0)) > 0.0:
            soma += parte / (lb * (0.7 if boa_aderencia(fundo - eixo, fundo - cima) else 1.0))           # η2 da 9.3.2.1
    return (b - a) / soma if soma > 0.0 else lb


def _presa(ex: dict, f, lado: str) -> bool:
    """A barra que chega à ponta da viga está ancorada ali: sobre o apoio ou, na ponta livre do balanço, com gancho."""
    return lado not in ex.get("livres", ()) or any(vf.gancho(f, lado, face, ex["fyk"]) for face in NOME_FACE)


def _parcelas_em_barras(ex: dict, barras: list, s: float, lado: str | None = None, emendas: bool = True, minimo: bool = False) -> list[tuple]:
    """[(ferro, cm² que trabalham na seção, barras em que eles estão)]. A fração de cada barra é a ancoragem reta além da seção sobre ℓb, no máximo 1
    (9.4.2.5), para o lado pedido ou, sem lado, para o mais curto dos dois. A barra que vai até a ponta da viga ancora no apoio
    (conferido à parte, `conferencia_viga_apoios`) ou, na ponta livre do balanço, no gancho: inteira. Na ponta livre, sem o gancho,
    conta a ancoragem reta.

    Traspasse: uma peça termina e a outra começa, com até `TRASPASSE_LB` ℓb em comum (ℓ0t = 2·ℓb com todas emendadas,
    9.5.2.2.1). Cada peça entra num par só, de preferência com outra igual ou, entre bitolas diferentes, com a de
    traspasse mais curto. O par passa pela seção a força que cada peça ancora
    dos dois lados dela, no máximo a da peça maior, nas barras da menor ou nas que a área pedir. Com quase todo o comprimento
    em comum (`TRASPASSE_DA_BARRA`) são barras lado a lado: somam, cada uma com o que ancora dos dois lados."""
    ini, fim = ex["pontas"]
    pecas = []
    for _i, f, x0, x1, lb in barras:
        if not x0 - FOLGA_PONTA <= s <= x1 + FOLGA_PONTA:
            continue
        esq = 1.0 if x0 <= ini + FOLGA_PONTA and _presa(ex, f, "esq") else _ancorada(s - x0, _lb_entre(ex, f, x0, s, lb), f.bitola, minimo)
        dir_ = 1.0 if x1 >= fim - FOLGA_PONTA and _presa(ex, f, "dir") else _ancorada(x1 - s, _lb_entre(ex, f, s, x1, lb), f.bitola, minimo)
        dois = _area([f]) * min(esq, dir_)
        pecas.append((f, x0, x1, lb, _area([f]) * {"esq": esq, "dir": dir_}[lado] if lado else dois, dois))
    pares, ao_lado = [], set()
    for i, (f, x0, x1, lb, _v, _d) in enumerate(pecas):
        for j, (g, y0, y1, lg, _w, _e) in enumerate(pecas):
            comum = x1 - y0
            if emendas and x0 + 1e-6 < y0 and x1 + 1e-6 < y1 and comum <= TRASPASSE_LB * max(lb, lg):
                if comum > TRASPASSE_DA_BARRA * min(x1 - x0, y1 - y0):
                    ao_lado |= {i, j}
                    continue
                outra = f.bitola != g.bitola
                pares.append((outra, not outra and f.quantidade != g.quantidade, comum, i, j))
    saida, usadas = [], set()
    for *_ordem, i, j in sorted(pares):
        if {i, j} & usadas:
            continue
        usadas |= {i, j}
        maior = max((pecas[i][0], pecas[j][0]), key=lambda f: _area([f]))
        a = min(_area([maior]), pecas[i][5] + pecas[j][5])
        menos = min(pecas[i][0].quantidade, pecas[j][0].quantidade)
        saida.append((maior, a, min(maior.quantidade, max(menos, math.ceil(a / area_barra_cm2(maior.bitola) - 1e-9)))))
    saida += [(p[0], p[5] if k in ao_lado else p[4], p[0].quantidade) for k, p in enumerate(pecas) if k not in usadas]
    return [p for p in saida if p[1] > 1e-3 * _area([p[0]])]


def _parcelas(*args, **kw) -> list[tuple]:
    """[(ferro, cm² que trabalham na seção)], de `_parcelas_em_barras`."""
    return [(f, a) for f, a, _n in _parcelas_em_barras(*args, **kw)]


def _partes_da_secao(doc, ex: dict, sec: dict) -> list[tuple]:
    """As `_parcelas` da seção; no apoio, as do lado (ou da face) com menos aço."""
    s, barras = sec["s"], _barras(doc, ex, sec["face"])
    if sec.get("faces_apoio"):                    # comprimida no apoio: nas duas faces dele
        opcoes = [_parcelas_em_barras(ex, barras, x) for x in sec["faces_apoio"]]
    elif sec.get("lados"):
        # no apoio extremo não há barra do outro lado para emendar
        emendas = len(sec["lados"]) == 2 and not sec.get("degrau")
        opcoes = [_parcelas_em_barras(ex, barras, s, lado, emendas) for lado in sec["lados"]]
    else:
        opcoes = [_parcelas_em_barras(ex, barras, s)]
    return min(opcoes, key=_area_da_secao)


def _area_da_secao(partes: list[tuple]) -> float:
    return sum(a for _f, a, _n in partes)


def _linha_da_secao(doc, ex: dict, i: int, sec: dict) -> LinhaConferencia:
    partes = _partes_da_secao(doc, ex, sec)
    tem, texto = _area_da_secao(partes), ""
    util = tem * va.fracao(ex, partes, sec["face"], sec.get("d"), sec.get("k"))
    if util < tem and (tem < sec["req"] or util < min(sec["req"], sec["teto"]) * (1.0 - FOLGA_AO_LONGO)):
        tem, texto = util, "área reduzida pela altura útil das camadas desenhadas"
    return LinhaConferencia(f"secao{i}", f"{sec['rotulo']}, {NOME_FACE[sec['face']]}", _arranjo([f for f, *_r in partes]), tem,
                            sec["req"], texto)


def _linha_dos_estribos(por_id: dict, ex: dict, id_: str, e: dict) -> LinhaConferencia:
    """O ponto do trecho com a menor taxa em relação ao pedido, por ramo. Valem as faixas do cálculo com o mesmo papel e
    ramos que bastem, e as cópias delas (mesma marca)."""
    varios = sum(o["rotulo"] == e["rotulo"] and o["papel"] == e["papel"] for o in ex["estribos"].values()) > 1
    trecho = f" de {e['s0']:.2f} a {e['s1']:.2f} m".replace(".", ",") if varios else ""
    nome = f"{e['rotulo']}, {NOME_PAPEL.get(e['papel'], e['papel'])}{trecho} (cm²/m por ramo)"
    vazio = 100 * max(e["por_ramo"], area_barra_cm2(e.get("bitola", 0.0)) / e["s_max"])        # sem estribo nenhum
    por_marca = {por_id[i].marca: o for i, o in ex["estribos"].items() if i in por_id}
    faixas, eixo = [], ex.get("eixo", 0)          # no pilar (`conferencia_pilar`) a faixa corre em y
    for i, f in por_id.items():
        o = ex["estribos"].get(i) or (por_marca.get(f.marca) if i not in ex["outros"] else None)
        if f.faixa is None or o is None or o["papel"] != e["papel"] or o["ramos"] < e["ramos"]:
            continue
        s, area = float(f.faixa[2]), area_barra_cm2(f.bitola)
        x0, x1 = sorted((f.faixa[0][eixo], f.faixa[1][eixo]))
        n = fdz.quantidade_total(f) / o["por_posicao"]
        taxa = area / (100 * s)
        if x1 - x0 > s:                           # menos estribos que o espaçamento diz
            # a faixa do pilar fecha com um espaço a mais que os estribos (o das pontas)
            taxa = min(taxa, area * (n + e.get("espaco_da_ponta", 0)) / (100 * (x1 - x0)))
        req = area / e["s_max"]
        if f.bitola < e.get("phi_min", 0.0):          # bitola que o cálculo recusou: não serve em espaçamento nenhum
            req = area_barra_cm2(e["phi_min"]) / min(e["s_max"], 100 * s)
        req = max(e["por_ramo"], req)
        faixas.append((x0 - s / 2 - 1e-6, x1 + s / 2 + 1e-6, taxa, req, f, i == id_))
    cortes = sorted({e["s0"], e["s1"]} | {x for fx in faixas for x in fx[:2] if e["s0"] < x < e["s1"]})
    pior = None
    for a, b in zip(cortes, cortes[1:]):
        meio = (a + b) / 2
        melhor = max((fx for fx in faixas if fx[0] <= meio <= fx[1]), key=lambda fx: (fx[2] / fx[3], fx[5]), default=None)
        if melhor is None:
            return LinhaConferencia(id_, nome, "— trecho sem estribos", 0.0, vazio)
        if pior is None or melhor[2] / melhor[3] < pior[2] / pior[3]:
            pior = melhor
    if pior is None:
        return LinhaConferencia(id_, nome, "— sem barras", 0.0, vazio)
    _a, _b, taxa, req, f, _dele = pior
    return LinhaConferencia(id_, nome, arranjo_texto(fdz.quantidade_total(f), f.bitola, float(f.faixa[2])), 100 * taxa,
                            100 * req)


def conferir(doc, ex: dict) -> list[LinhaConferencia]:
    """As seções da flexão ao longo da viga, o que falta entre elas, nos apoios e na pele e, depois, as faixas de estribos."""
    from estructo.aplicacoes import conferencia_viga_apoios as vap
    from estructo.aplicacoes import conferencia_viga_pele as vpl
    doc = vf.do_desenho(doc)
    por_id = dict(doc.lista)
    secoes = [_linha_da_secao(doc, ex, i, sec) for i, sec in enumerate(ex["secoes"])]
    return (secoes + _linhas_ao_longo(doc, ex, secoes) + vap.linhas(doc, ex) + vpl.linhas(doc, ex)
            + [_linha_dos_estribos(por_id, ex, id_, e) for id_, e in ex["estribos"].items()])
