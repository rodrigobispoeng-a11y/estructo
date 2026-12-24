"""Furo na laje maciça (L.7c4, 05/12/2026; hipóteses na D-508). Sem Qt; m na planta, cm nos trechos, cm² nas áreas.

NBR 6118:2023:
- 13.2.5.2: abertura que atravessa a laje. Os esforços já vêm da grelha com o furo (a grelha não põe barra dentro dele,
  `analitico.grelha`); a dispensa de verificação (laje armada em duas direções; furo de dimensão até lx/10; afastado
  da borda livre ao menos 1/4 do vão na direção; furos afastados entre si ao menos lx/2) é conferida e, fora dela,
  vira aviso (`dispensa`);
- a armadura interrompida pelo furo é reposta por barras de reforço equivalentes, devidamente ancoradas (13.2.5.2 e
  20.2), metade de cada lado do furo (hipótese conservadora da D-447, item 9, a mesma da treliçada).

Regra adotada (D-508):
1. Interrompida: toda barra (positiva ou negativa) cujo trecho reto atravessa o furo e cujo eixo fica a menos de um
   cobrimento c das faces dele (a barra não tem o cobrimento contra a face do furo). As barras da faixa continuam nas
   mesmas posições (`inicio` a `fim`, n barras igualmente espaçadas): as de fora do furo seguem inteiras, em duas faixas
   parciais (antes e depois do furo); as do furo viram dois tocos, cada um da ponta original (com a dobra dela) até a
   face do furo menos c. Toco com trecho reto abaixo de 10 cm sai (aviso).
2. Reforço por face (embaixo, das positivas; em cima, das negativas) e direção: As,int = Σ barras interrompidas ×
   As,φ; cada lado do furo recebe As,int/2 em barras da maior bitola interrompida, no mínimo 2, paralelas às
   interrompidas, a partir de c + φ/2 da face do furo e a cada `ESPACAMENTO_REFORCO` (5 cm, hipótese).
3. O reforço passa além de cada face do furo máx(ℓb; critério `lajes_furo_reforco_alem_da_face`, padrão 50 cm, o
   do escritório para a treliçada); ℓb pela 9.4.2.4 (boa aderência, sem a redução As,calc/As,ef: conservador).
   Barra reta, limitada à face externa da viga menos o cobrimento dela (como os positivos).

L.7c6 (06/12/2026, D-1142): o pico de momento positivo junto do furo (concentração nas faixas da grelha vizinhas às
faces, sobretudo nos cantos) não decide a bitola da camada inteira. A camada de cada direção é dimensionada pelo maior
m das faixas FORA da zona do furo (faixas cuja coordenada transversal fica a menos de `lajes_furo_zona_pico` × a
dimensão transversal do furo das faces dele e cujo pico cai a até `lajes_furo_reforco_alem_da_face` das faces na
direção das barras, isto é, dentro do comprimento do reforço). O que as faixas da zona pedem além da camada,
Σ máx(0; As(m_i) − As,ef) · b_i, vai para o reforço do lado do furo onde fica a faixa, SOMADO ao As,int/2 do item 2
(hipótese conservadora: a grelha já conta o desvio do momento das barras cortadas, e as duas parcelas se sobrepõem).

VI.11e3t (24/12/2026, D-2732): furo encostado na face da viga (`painel.lados_na_viga`). Desse lado não há laje: não há toco,
U nem barra da face; o reforço paralelo à viga vai todo do outro lado do furo; o reforço perpendicular a ela começa onde
começavam as barras cortadas; e o negativo que vem da laje vizinha termina na viga com a dobra para baixo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import painel as pn

PAPEL_REFORCO = "reforço do furo"
ESPACAMENTO_REFORCO = 0.05     # m, entre as barras de reforço de um lado do furo (hipótese D-508, item 2)
DOBRA_VIGA_CM = 15              # cm, a menor dobra de cima dentro da viga, padrão do critério `lajes_negativo_dobra_viga`
TOCO_MINIMO = 0.10             # m, trecho reto mínimo do toco que sobra entre a viga e o furo (D-508, item 1)
LADO_TEXTO_TOCO = -1.0
FRACAO_TOCO = 0.75            # onde a linha da faixa do toco cruza a barra, a partir da ponta na viga (perto do furo)
ALEM_DA_FACE = 0.50            # m, padrão do critério `lajes_furo_reforco_alem_da_face`
ZONA_PICO = 1.0                # × dimensão transversal do furo, padrão do critério `lajes_furo_zona_pico` (D-1142)
# posições que o furo não corta nesta versão (o U e as barras da borda livre, as barras contra colapso, nervuras)
_FORA = (am.PAPEL_U_BORDA_LIVRE, am.PAPEL_BORDA_LIVRE, PAPEL_REFORCO, "contra colapso progressivo")


@dataclass
class ResultadoFuros:
    interrompidas: dict = field(default_factory=dict)   # (face, direção) → [(n, φ)]
    reforcos: list = field(default_factory=list)        # PosicaoLaje do reforço
    faces: list = field(default_factory=list)           # L.7c4b: U e barras das faces do furo fora da dispensa
    avisos: list = field(default_factory=list)


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def dispensa(painel, furo, furos=()) -> list[str]:
    """13.2.5.2: os motivos (texto) que tiram o `furo` (x0, y0, x1, y1) da dispensa de verificação; [] = dispensado."""
    motivos = []
    if painel.uma_direcao:
        motivos.append("laje armada em uma direção")
    lx = painel.lx
    dx, dy = furo[2] - furo[0], furo[3] - furo[1]
    if max(dx, dy) > lx / 10 + 1e-9:
        motivos.append(f"dimensão {_br(max(dx, dy))} m > lx/10 = {_br(lx / 10, 3)} m")
    for lado, ap in painel.apoios.items():
        if not ap.livre:
            continue
        vao = painel.vao_y if lado[0] == "y" else painel.vao_x
        borda = {"x0": painel.x0, "x1": painel.x1, "y0": painel.y0, "y1": painel.y1}[lado]
        perto = min(abs(furo[0] - borda), abs(furo[2] - borda)) if lado[0] == "x" else \
            min(abs(furo[1] - borda), abs(furo[3] - borda))
        if perto < vao / 4 - 1e-9:
            motivos.append(f"a {_br(perto)} m da borda livre {lado} (< 1/4 do vão = {_br(vao / 4)} m)")
    for o in furos:
        if o == furo:
            continue
        gx = max(o[0] - furo[2], furo[0] - o[2])
        gy = max(o[1] - furo[3], furo[1] - o[3])
        dist = max(gx, gy, 0.0)
        if dist < lx / 2 - 1e-9:
            motivos.append(f"a {_br(dist)} m de outro furo (< lx/2 = {_br(lx / 2)} m)")
    return motivos


def _ue(direcao: str, p) -> float:
    return p[0] if direcao == "x" else p[1]


def _te(direcao: str, p) -> float:
    return p[1] if direcao == "x" else p[0]


def _pt(direcao: str, u: float, t: float) -> tuple:
    return (u, t) if direcao == "x" else (t, u)


def posicoes_na_faixa(faixa) -> list[float]:
    """Coordenadas transversais das barras da faixa (de `inicio` a `fim`, igualmente espaçadas)."""
    d = faixa.direcao
    t0, t1 = _te(d, faixa.inicio), _te(d, faixa.fim)
    n = faixa.quantidade
    if n <= 1:
        return [t0] * max(n, 0)
    return [t0 + k * (t1 - t0) / (n - 1) for k in range(n)]


def _faixa(direcao, a, b, ts, s, lado, chave, u_linha) -> am.Faixa:
    """Faixa parcial das barras de a a b nas coordenadas transversais `ts` (em ordem)."""
    meio = 0.5 * (ts[0] + ts[-1])
    f = am.Faixa([_pt(direcao, a, meio), _pt(direcao, b, meio)], _pt(direcao, u_linha, ts[0]),
                 _pt(direcao, u_linha, ts[-1]), len(ts), lado, direcao, chave, True)
    f.do_furo = True            # desenho: faixa de uma barra sem a largura «(0)» (`aplicacoes.laje_desenho._ferro`)
    return f


def _u_linha(pos, painel, a: float, b: float, d: str) -> float:
    """Onde a linha da distribuição cruza a barra (a mesma fração do desenho, `aplicacoes.laje_desenho._ferro`)."""
    if pos.face == dm.SUPERIOR:
        meio = 0.5 * (painel.x0 + painel.x1) if d == "x" else 0.5 * (painel.y0 + painel.y1)
        return a + 0.85 * (b - a) if abs(b - meio) < abs(a - meio) else a + 0.15 * (b - a)
    sec = d == painel.direcao_secundaria
    frac = (0.75 if sec else 0.25) if painel.uma_direcao else (0.8 if sec else 0.2)
    return a + frac * (b - a)


def _lados_do_furo(painel, d: str, na_viga) -> tuple:
    """(apoio de antes ou None, apoio de depois ou None) das vigas em que o furo encosta, na direção `d`."""
    return tuple(painel.apoios[lado] if lado in na_viga else None for lado in painel.lados_da_direcao(d))


def interromper(posicoes: list, painel, furo, cobrimento: float, painel_do_furo=None,
                dobra_viga_cm: int = DOBRA_VIGA_CM, ponta_solta: bool = False) -> tuple[list, dict, list]:
    """Item 1: corta no `furo` (x0, y0, x1, y1) as barras das `posicoes` (PosicaoLaje) que o atravessam. Devolve as
    posições novas (as de antes, com as faixas refeitas, e os tocos), as interrompidas por (face, direção) → [(n, φ,
    a, b)] (a e b: o trecho reto das barras cortadas) e os avisos. `painel_do_furo`: o da laje maciça que tem o furo (as
    posições podem ser de uma vizinha) ou da nervurada (D-2733), com as regras da D-2732; sem ele (treliçada, que trata a viga encostada
    por conta própria), as da D-508. `ponta_solta`: a barra de cima que só perde a ponta conta em parte (`_fracao_da_ponta`)."""
    pf = painel_do_furo or painel
    na_viga = pn.lados_na_viga(pf, furo) if painel_do_furo is not None else ()
    novas, cortadas, avisos = [], {}, []
    for pos in posicoes:
        if pos.papel in _FORA or pos.por_nervura or any(pos.retornos):
            novas.append(pos)
            continue
        faixas, tocos = [], []
        for f in pos.faixas:
            # posições iguais em direções diferentes dividem a marca: a direção é a da faixa
            d = f.direcao or pos.direcao
            hu0, hu1 = (furo[0], furo[2]) if d == "x" else (furo[1], furo[3])
            ht0, ht1 = (furo[1], furo[3]) if d == "x" else (furo[0], furo[2])
            a, b = sorted((_ue(d, f.eixo[0]), _ue(d, f.eixo[-1])))
            ts = posicoes_na_faixa(f)
            z = cobrimento
            dentro = [t for t in ts if ht0 - z < t < ht1 + z]
            v0, v1 = _lados_do_furo(pf, d, na_viga)
            # na viga encostada, a barra que só chega até a face (o positivo da vizinha) não entra no furo
            if not dentro or not (a < hu1 + (-1e-4 if v1 else cobrimento) and b > hu0 - (-1e-4 if v0 else cobrimento)):
                faixas.append(f)
                continue
            antes = [t for t in ts if t <= ht0 - z]
            depois = [t for t in ts if t >= ht1 + z]
            # a barra que sobra sozinha entre o furo e o fim da faixa fica junto do reforço: é cortada também e o
            # reforço a repõe (menos uma faixa de uma barra só em volta do furo; D-508, item 1)
            if len(antes) == 1 and len(ts) > 1:
                dentro, antes = antes + dentro, []
            if len(depois) == 1 and len(ts) > 1:
                dentro, depois = dentro + depois, []
            u = _u_linha(pos, painel, a, b, d)
            for grupo in (antes, depois):
                if grupo:
                    faixas.append(_faixa(d, a, b, grupo, pos.espacamento, f.lado, f.chave, u))
            # a que acaba até a face do furo só perde a ponta (o cobrimento): não há barra interrompida a repor (D-2732)
            if painel_do_furo is None or a < hu1 - 1e-3 and b > hu0 + 1e-3:
                n = len(dentro)
                if ponta_solta and pos.face == dm.SUPERIOR:
                    n *= _fracao_da_ponta(pf, d, a, b, hu0, hu1)
                cortadas.setdefault((pos.face, d), []).append((n, pos.bitola, a, b))
            # os tocos: da ponta original (com a dobra dela) até a face do furo menos c. O negativo de borda dos lados
            # x1 e y1 guarda os trechos a partir da viga, que fica em b (`aplicacoes.laje_desenho`): invertidos
            invertido = pos.papel == dm.NEGATIVA_BORDA and f.lado in ("x1", "y1")
            da, db = (pos.trechos[-1], pos.trechos[0]) if invertido else (pos.trechos[0], pos.trechos[-1])
            fim0 = hu0 - (v0.cobrimento if v0 else cobrimento)
            fim1 = hu1 + (v1.cobrimento if v1 else cobrimento)
            # D-2732: o negativo sobre a viga encostada não continua do outro lado do furo: ali a borda é livre e o momento parte de
            # zero. A barra de cima que vai até o outro apoio continua
            g0, g1 = pf.faces(d)
            de_cima = pos.face == dm.SUPERIOR
            so_na_viga = (de_cima and v0 is not None and b < g1, de_cima and v1 is not None and a > g0)
            for lo, hi, trechos, viga in ((a, fim0, [da, 0, 0], v0), (fim1, b, [0, 0, db], v1)):
                if so_na_viga[0 if hi == b else 1]:
                    continue
                if viga is not None:
                    # D-2732: o que sobra dentro da largura da viga não é toco; o que vem da vizinha ancora nela com dobra
                    if hi - lo < viga.b:
                        continue
                    trechos[2 if hi == fim0 else 0] = max(am._cm(painel.h - 2 * cobrimento), dobra_viga_cm)
                if hi - lo < TOCO_MINIMO - 1e-9:
                    if hi - lo > 0:
                        avisos.append(f"N{pos.marca}: toco de {_br(hi - lo)} m entre a ponta e o furo sai "
                                      f"(< {_br(TOCO_MINIMO)} m, D-508)")
                    continue
                trechos[1] = am._cm(hi - lo)
                if invertido:
                    trechos.reverse()
                # a linha da faixa a FRACAO_TOCO do toco a partir da viga: a chamada fica do lado da viga
                fx = _faixa(d, lo, hi, dentro, pos.espacamento, f.lado, f.chave,
                            lo + FRACAO_TOCO * (hi - lo) if lo == a else hi - FRACAO_TOCO * (hi - lo))
                t = am.PosicaoLaje(0, pos.papel, pos.face, d, pos.bitola, pos.espacamento, trechos, [fx])
                t._toco = True
                fx.toco = True
                fx.ponta_lo = lo == a       # a ponta na viga é a de coordenada menor

                tocos.append(t)
        if faixas:
            pos.faixas = faixas
            novas.append(pos)
        novas += tocos
    return _juntar_tocos(novas), cortadas, avisos


def _fracao_da_ponta(painel, d: str, a: float, b: float, hu0: float, hu1: float) -> float:
    """D-2733: a parte do aço de uma barra de cima (de `a` a `b`) a repor quando só a ponta solta dela cai no furo (`hu0` a `hu1`). O
    momento negativo cai do apoio até a ponta da barra pelo menos tão depressa quanto uma reta: o que a barra ainda resistia na face do
    furo é a parte perdida / o comprimento a partir da face do apoio. 1,0 na barra que passa do furo ou que não vem de um apoio."""
    g0, g1 = painel.faces(d)
    if a < g0 and b < hu1 and hu0 > g0 + 1e-6:
        return min((b - hu0) / (b - g0), 1.0)
    if b > g1 and a > hu0 and hu1 < g1 - 1e-6:
        return min((hu1 - a) / (g1 - a), 1.0)
    return 1.0


def _juntar_tocos(posicoes: list) -> list:
    """Os tocos do mesmo lado do furo (mesma face, direção, bitola, trechos e ponta) vindos de faixas diferentes viram
    uma faixa só, da primeira à última barra, com a quantidade somada e o maior espaçamento entre elas na chamada (as
    barras ficam onde estavam; menos chamadas em volta do furo)."""
    saida, grupos = [], {}
    for p in posicoes:
        f = p.faixas[0] if len(p.faixas) == 1 else None
        if f is None or not getattr(f, "do_furo", False) or p.papel == PAPEL_REFORCO or f.eixo[0] == f.eixo[-1]:
            saida.append(p)
            continue
        d = f.direcao
        chave = (p.papel, p.face, d, p.bitola, tuple(p.trechos), round(_ue(d, f.eixo[0]), 4),
                 round(_ue(d, f.eixo[-1]), 4))
        if chave not in grupos or not _toco(grupos[chave], p):
            grupos[chave] = p
            saida.append(p)
            continue
        g = grupos[chave]
        gf = g.faixas[0]
        ts = sorted(posicoes_na_faixa(gf) + posicoes_na_faixa(f))
        a, b = _ue(d, f.eixo[0]), _ue(d, f.eixo[-1])
        nova = _faixa(d, a, b, ts, max(g.espacamento, p.espacamento), gf.lado, gf.chave, _ue(d, gf.inicio))
        nova.quantidade = len(ts)
        nova.toco = True
        nova.ponta_lo = getattr(gf, "ponta_lo", True)
        g.faixas = [nova]
        g.espacamento = max(g.espacamento, p.espacamento)
    return saida


def _toco(g, p) -> bool:
    """`g` e `p` são tocos (faixa do furo mais curta que a barra inteira da laje)."""
    return getattr(g, "_toco", False) and getattr(p, "_toco", False)


def reforcar(cortadas: dict, painel, furo, cobrimento: float, fck: float, fyk: float = 500.0,
             alem_da_face: float = ALEM_DA_FACE, extra: dict | None = None,
             dobra_viga_cm: int = DOBRA_VIGA_CM) -> tuple[list, list]:
    """Itens 2 e 3: as posições de reforço dos dois lados do `furo` para cada (face, direção) de `cortadas`
    (`interromper`; n = 0: nenhuma cortada, só o `extra`). `extra`: (face, direção, lado −1/+1) → cm² a somar em cada
    lado (D-1142, `deficit`).
    Devolve (posições, avisos)."""
    from estructo.vigas import armacao as va
    from estructo.vigas import parametros as pm
    saida, avisos = [], []
    na_viga = pn.lados_na_viga(painel, furo)
    for (face, d), grupos in sorted(cortadas.items()):
        as_int, phi, n = _reforco(grupos)
        lb = va.lb_cm(fck, phi, fyk, True, pm.PADRAO) / 100.0
        ext = max(lb, alem_da_face)
        hu0, hu1 = (furo[0], furo[2]) if d == "x" else (furo[1], furo[3])
        ht0, ht1 = (furo[1], furo[3]) if d == "x" else (furo[0], furo[2])
        l0, l1 = painel.lados_da_direcao(d)
        e0, e1 = painel.eixos(d)
        ap0, ap1 = painel.apoios[l0], painel.apoios[l1]
        lim0, lim1 = e0 - ap0.b / 2 + ap0.cobrimento, e1 + ap1.b / 2 - ap1.cobrimento
        a, b = max(hu0 - ext, lim0), min(hu1 + ext, lim1)
        v0, v1 = _lados_do_furo(painel, d, na_viga)
        a = min(g[2] for g in grupos) if v0 else a                 # D-2732: na viga, até onde iam as cortadas
        b = max(g[3] for g in grupos) if v1 else b
        dobra = max(am._cm(painel.h - 2 * cobrimento), dobra_viga_cm) if face == dm.SUPERIOR else 0
        # dobra a ponta que acaba dentro da largura da viga encostada; a que segue para a vizinha é reta
        pernas = [dobra if v is not None and abs(u - e) < v.b / 2 else 0 for v, u, e in ((v0, a, e0), (v1, b, e1))]
        if not v0 and a > hu0 - ext + 1e-9 or not v1 and b < hu1 + ext - 1e-9:
            avisos.append(f"reforço do furo em {d} ({face}): a viga limita o comprimento além da face do furo "
                          f"({_br(min(ext if v0 else hu0 - a, ext if v1 else b - hu1))} m < {_br(ext)} m; D-508)")
        c = am._cm(b - a)
        outra = "y" if d == "x" else "x"
        f0, f1 = painel.faces(outra)
        ns = []
        encosta = dict(zip((-1.0, 1.0), _lados_do_furo(painel, outra, na_viga)))
        if all(encosta.values()):
            avisos.append(f"reforço do furo em {d} ({face}): o furo vai de viga a viga e não sobra laje ao lado dele (D-2732)")
            continue
        for sinal, base in ((-1.0, ht0 - cobrimento - phi / 2000.0), (1.0, ht1 + cobrimento + phi / 2000.0)):
            if encosta[sinal]:
                continue
            mais = (extra or {}).get((face, d, sinal), 0.0)
            if encosta[-sinal]:                     # D-2732: do lado da viga não há laje; tudo vai para este
                mais += (extra or {}).get((face, d, -sinal), 0.0) + as_int / 2.0
            n = _n_por_lado(as_int, phi, mais)
            if encosta[-sinal]:
                mais -= as_int / 2.0
            ns.append((n, mais))
            ts = sorted(base + sinal * k * ESPACAMENTO_REFORCO for k in range(n))
            if ts[0] < f0 + cobrimento - 1e-9 or ts[-1] > f1 - cobrimento + 1e-9:
                avisos.append(f"reforço do furo em {d} ({face}): as {n} barras de um lado não cabem entre o furo e "
                              "a viga (D-508)")
            fx = _faixa(d, a, b, ts, ESPACAMENTO_REFORCO, "", f"furo:{face}:{d}", 0.5 * (a + b))
            fx.lado_do_furo = sinal         # desenho: a chamada do lado de fora do furo
            # e no pedaço da barra além do furo, em cata-vento (cada quadrante em volta do furo com uma chamada só):
            # barra em x em cima do furo → à esquerda, embaixo → à direita; barra em y à direita → em cima, à esquerda
            # → embaixo
            alto = v0 is not None or v1 is None and (sinal > 0) == (d == "y")      # nunca do lado da viga encostada
            fx.fracao_chamada = ((hu1 + b) / 2 - a) / (b - a) if alto else ((a + hu0) / 2 - a) / (b - a)
            saida.append(am.PosicaoLaje(0, PAPEL_REFORCO, face, d, phi, ESPACAMENTO_REFORCO, [pernas[0], c, pernas[1]], [fx]))
        lados = f"{ns[0][0]} e {ns[1][0]}" if ns[0][0] != ns[-1][0] else f"{ns[0][0]}"
        onde = "de cada lado" if len(ns) == 2 else "do lado oposto à viga"
        mais = sum(m for _n, m in ns)
        avisos.append(f"furo {_br(furo[2] - furo[0])} × {_br(furo[3] - furo[1])} m: reforço em {d} "
                      f"({'embaixo' if face == dm.INFERIOR else 'em cima'}) de {lados} ø {phi:g} C={c + sum(pernas)} {onde}, "
                      "para " + " e ".join([f"os {_br(as_int)} cm² interrompidos (13.2.5.2, 20.2; D-508)"] * (as_int > 0)
                                           + [f"{_br(mais)} cm² do pico junto do furo (D-1142)"] * (mais > 1e-9)))
    return saida, avisos


def faces_como_borda(lp, furo, cobrimento: float, fck: float, fyk: float = 500.0,
                     retorno_h: float = 2.0) -> tuple[list, list]:
    """L.7c4b (D-1141): furo fora da dispensa da 13.2.5.2: cada face do furo é armada como borda livre (NBR 6118 20.2 e
    figura 20.1; Fusco, «Técnica de armar», figura 8.4-h, «armadura das faces das bordas livres e das aberturas»):
    - U (grampo) perpendicular à face, como o da borda livre da maciça (L.10n7b, D-507): bitola e espaçamento do
      positivo perpendicular à face, perna h − 2c, aba máx(`retorno_h`·h; ℓb) para dentro da laje, distribuído no
      comprimento da face;
    - 2 barras ao longo da face, nos cantos do U (em cima e embaixo, «2ø» do Fusco), com a bitola do U, passando
      2h + ℓb além de cada canto do furo (Fusco, figura 8.4-h), limitadas à face externa da viga menos o cobrimento.
    Devolve (posições, avisos)."""
    from estructo.concreto import ancoragem as anc
    from estructo.desenho import distribuicao as ds
    pa = lp.painel
    h, c = pa.h, cobrimento
    perna = am._cm(h - 2 * c)
    aco = "CA-60" if fyk >= 600 else "CA-50"
    saida, avisos = [], []
    na_viga = pn.lados_na_viga(pa, furo)
    for d in ("x", "y"):                                  # d: direção do U (perpendicular às faces em d)
        outra = "y" if d == "x" else "x"
        cam = next((k for k in lp.dimensionamento.camadas if k.face == dm.INFERIOR and k.direcao == d), None)
        if cam is None:
            continue
        phi, s = cam.bitola, min(cam.espacamento, 2 * h, 0.20)          # 20.1
        lb = anc.lb(fck, phi, aco) / 1000.0
        aba = am._cm(max(max(retorno_h, 2.0) * h, lb))
        hu0, hu1 = (furo[0], furo[2]) if d == "x" else (furo[1], furo[3])
        ht0, ht1 = (furo[1], furo[3]) if d == "x" else (furo[0], furo[2])
        # ao longo da face: as barras de s/2 a s/2 das pontas; a 2h + ℓb além dos cantos, as 2 barras da face
        t0, t1 = ht0 + s / 2, ht1 - s / 2
        n = ds.quantidade(max(t1 - t0, 0.0), s) if t1 > t0 + 1e-9 else 1
        if n == 1:
            t0 = t1 = 0.5 * (ht0 + ht1)
        lo_, hi_ = pa.lados_da_direcao(outra)
        eo0, eo1 = pa.eixos(outra)
        apo0, apo1 = pa.apoios[lo_], pa.apoios[hi_]
        lim0, lim1 = eo0 - apo0.b / 2 + apo0.cobrimento, eo1 + apo1.b / 2 - apo1.cobrimento
        ext = 2 * h + lb
        ca, cb = max(ht0 - ext, lim0), min(ht1 + ext, lim1)
        w0, w1 = _lados_do_furo(pa, outra, na_viga)
        if not w0 and ca > ht0 - ext + 1e-9 or not w1 and cb < ht1 + ext - 1e-9:
            avisos.append(f"barras das faces do furo em {outra}: a viga limita o comprimento além do canto do furo "
                          f"(< 2h + ℓb = {_br(ext)} m; D-1141)")

        def pt(u, v, d=d):
            return (u, v) if d == "x" else (v, u)
        livres = [face for face, viga in zip((hu0, hu1), _lados_do_furo(pa, d, na_viga)) if viga is None]
        if not livres:
            continue
        # face de coordenada menor (hu0): a laje fica do lado menor, o U termina na face como numa borda «1»
        for lado, ponta, trechos, retornos in (
                (f"{d}1", hu0 - c, [0, aba, perna], (0, aba)),
                (f"{d}0", hu1 + c, [perna, aba, 0], (aba, 0))):
            if (hu0 if lado.endswith("1") else hu1) not in livres:      # D-2732: a face é a da viga
                continue
            a, b = (ponta - aba / 100, ponta) if lado.endswith("1") else (ponta, ponta + aba / 100)
            um = 0.5 * (a + b)
            tm = 0.5 * (t0 + t1)
            fx = am.Faixa([pt(a, tm), pt(b, tm)], pt(um, t0), pt(um, t1), n, lado, d, f"furo:{lado}", parcial=True)
            fx.do_furo = True
            fx.face_do_furo = True
            saida.append(am.PosicaoLaje(0, am.PAPEL_U_BORDA_LIVRE, dm.SUPERIOR, d, phi, s, list(trechos), [fx],
                                        retornos=retornos))
            # as 2 barras da face, na linha da ponta do U (só na relação; detalhe típico «BORDA LIVRE»)
            meio = pt(ponta, 0.5 * (ca + cb))
            fb = am.Faixa([pt(ponta, ca), pt(ponta, cb)], meio, meio, 2, lado, outra, f"furo:{lado}:borda")
            fb.do_furo = True
            saida.append(am.PosicaoLaje(0, am.PAPEL_BORDA_LIVRE, dm.SUPERIOR, outra, phi, 0.0,
                                        [0, am._cm(cb - ca), 0], [fb]))
        avisos.append(f"furo {_br(furo[2] - furo[0])} × {_br(furo[3] - furo[1])} m: {'faces' if len(livres) == 2 else 'face'} {d} = "
                      f"{' e '.join(_br(v) for v in livres)} como borda livre, "
                      f"{n} U ø {phi:g} c/{round(s * 100):d} (aba {aba} cm) e 2 ø {phi:g} C={am._cm(cb - ca)} em cada "
                      "face (20.2, figura 20.1; Fusco 8.4-h; D-1141)")
    return saida, avisos


def _zona(painel, d: str, f, zona: float, alem: float):
    """(furo, lado) da zona do furo em que fica a faixa de esforços `f` (`lajes.faixas.Faixa`) das barras em `d`, ou
    None. lado: −1 antes do furo, +1 depois, 0 nas faixas que passam pelo furo (metade para cada lado). D-1142."""
    for furo in painel.furos:
        u0, u1 = (furo[0], furo[2]) if d == "x" else (furo[1], furo[3])
        t0, t1 = (furo[1], furo[3]) if d == "x" else (furo[0], furo[2])
        largura = zona * (t1 - t0)
        if not (t0 - largura + 1e-6 < f.coord < t1 + largura - 1e-6):
            continue
        if not (u0 - alem - 1e-6 <= _ue(d, f.ponto) <= u1 + alem + 1e-6):
            continue
        lado = -1.0 if f.coord <= t0 + 1e-6 else (1.0 if f.coord >= t1 - 1e-6 else 0.0)
        return furo, lado
    return None


def tirar_pico_do_furo(mom, painel, zona: float = ZONA_PICO, alem: float = ALEM_DA_FACE, pm1: float = 0.90,
                       pm2: float = 0.05, regra_demais: str = "") -> list[str]:
    """L.7c6 (D-1142): a camada positiva de cada direção deixa de ser decidida pelo pico das faixas da zona do furo
    (`_zona`): `mom.positivo` passa ao maior m de fora dela e o agrupamento %M1/%M2 é refeito com as faixas da zona
    limitadas a esse valor. As faixas originais da zona ficam em `mom.pico_do_furo` para o reforço (`deficit`).
    `zona` = 0 desliga. Devolve avisos."""
    from estructo.lajes import faixas as fx
    avisos = []
    if zona <= 0 or not painel.furos:
        return avisos
    for d in ("x", "y"):
        fs = [f for f in mom.faixas.get(d, []) if f.m > 0]
        dentro, fora = [], []
        for f in fs:
            z = _zona(painel, d, f, zona, alem)
            (fora if z is None else dentro).append((z, f))
        if not dentro or not fora:
            continue
        m_fora = max(f.m for _z, f in fora)
        if mom.positivo.get(d, 0.0) <= m_fora + 1e-9:
            continue
        pk = max((f for _z, f in fora), key=lambda f: f.m)
        mom.pico_do_furo[d] = (mom.positivo[d], [(z[0], z[1], f) for z, f in dentro])
        avisos.append(f"positivo em {d}: o pico de {_br(mom.positivo[d])} kN·m/m junto do furo não decide a camada, "
                      f"dimensionada por {_br(m_fora)} kN·m/m (fora da zona do furo); o que falta junto do furo vai "
                      "para o reforço (D-1142)")
        mom.positivo[d] = m_fora
        mom.origem[d] = pk.combinacao
        limitadas = [replace(f, m=min(f.m, m_fora)) for f in fs]
        mom.agrupamentos[d] = fx.agrupar(limitadas, pm1, pm2, regra_demais or fx.DEMAIS_MEDIA)
    return avisos


def deficit(mom, dimensionamento, furo) -> dict:
    """L.7c6 (D-1142): (face, direção, lado) → cm² que as faixas da zona do `furo` pedem além da camada positiva:
    Σ máx(0; As(m_i) − As,ef) · b_i, com As(m) pelo motor de flexão no d da camada (17.2) e As,ef = As,φ/s."""
    saida: dict = {}
    par = dimensionamento.parametros
    for d, (_pico, faixas) in mom.pico_do_furo.items():
        cam = next((c for c in dimensionamento.camadas if c.face == dm.INFERIOR and c.direcao == d), None)
        if cam is None or not cam.espacamento:
            continue
        as_ef = dm.area_barra(cam.bitola) / cam.espacamento
        for fu, lado, f in faixas:
            if fu != furo:
                continue
            falta = max(0.0, dm.as_flexao(f.m, dimensionamento.painel.h, cam.d, par.fck_flexao, par.fyk_flexao) - as_ef) * f.largura
            for sinal in ((-1.0, 1.0) if lado == 0 else (lado,)):
                k = (dm.INFERIOR, d, sinal)
                saida[k] = saida.get(k, 0.0) + falta / (2.0 if lado == 0 else 1.0)
    return saida


def _reforco(grupos) -> tuple[float, float, int]:
    """(As,int cm², φ mm, n por lado) do reforço das barras cortadas `grupos` [(n, φ, a, b)] (item 2)."""
    as_int = sum(n * dm.area_barra(phi) for n, phi, _a, _b in grupos)
    phi = max(phi for _n, phi, _a, _b in grupos)
    return as_int, phi, _n_por_lado(as_int, phi)


def _n_por_lado(as_int: float, phi: float, mais: float = 0.0) -> int:
    """Barras de um lado: As,int/2 (item 2) + o que falta do pico junto do furo (D-1142), no mínimo 2."""
    return max(2, math.ceil((as_int / 2.0 + mais) / dm.area_barra(phi) - 1e-9))


def remarcar(posicoes: list) -> list:
    """Marcas de novo, na ordem, com as posições iguais (papel, face, bitola, espaçamento e trechos) juntas."""
    saida = []
    for p in posicoes:
        igual = next((q for q in saida if (q.papel, q.face, q.bitola, q.espacamento, q.trechos, q.retornos,
                                           q.por_nervura)
                      == (p.papel, p.face, p.bitola, p.espacamento, p.trechos, p.retornos, p.por_nervura)), None)
        if igual is not None:
            igual.faixas += p.faixas
            continue
        p.marca = len(saida) + 1
        saida.append(p)
    return saida


def armar(lp, cobrimento: float, fck: float, fyk: float = 500.0, alem_da_face: float = ALEM_DA_FACE,
          outras: list | None = None, faces_borda: bool = True, retorno_h: float = 2.0,
          dobra_viga_cm: int = DOBRA_VIGA_CM) -> ResultadoFuros:
    """Os furos do painel da laje processada `lp`: barras interrompidas, tocos e reforço (no `lp.armacao`).
    `outras`: outras lajes processadas cujas posições também atravessam o furo (o negativo de continuidade que fica
    na vizinha); recebem os tocos, e o reforço fica nesta."""
    res = ResultadoFuros()
    pa = lp.painel
    mexidas = {id(lp): lp}
    for furo in pa.furos:
        motivos = dispensa(pa, furo, pa.furos)
        if motivos:
            res.avisos.append(f"furo {_br(furo[2] - furo[0])} × {_br(furo[3] - furo[1])} m fora da dispensa da "
                              f"13.2.5.2 ({'; '.join(motivos)}): os esforços vêm da grelha com o furo; faces como "
                              "borda livre (U, 20.2; D-508, D-1141)")
        alvos = [lp, *(outras or ())]
        cortadas_tudo: dict = {}
        for alvo in alvos:
            novas, cortadas, avisos = interromper(alvo.armacao.posicoes, alvo.painel, furo, cobrimento, pa, dobra_viga_cm)
            alvo.armacao.posicoes = novas
            res.avisos += avisos
            if cortadas:
                mexidas[id(alvo)] = alvo
            for k, v in cortadas.items():
                cortadas_tudo.setdefault(k, []).extend(v)
        for k, v in cortadas_tudo.items():
            res.interrompidas.setdefault(k, []).extend((n, phi) for n, phi, _a, _b in v)
        mom, dim = getattr(lp, "momentos", None), getattr(lp, "dimensionamento", None)
        extra = deficit(mom, dim, furo) if mom is not None and dim is not None else {}
        for (face, d, _lado), falta in extra.items():
            # o furo que cabe entre duas barras não corta nenhuma, mas o pico junto dele já saiu da camada
            if falta > 1e-9 and (face, d) not in cortadas_tudo:
                cam = next(c for c in dim.camadas if (c.face, c.direcao) == (face, d))
                cortadas_tudo[(face, d)] = [(0, cam.bitola, *pa.faces(d))]
        reforcos, avisos = reforcar(cortadas_tudo, pa, furo, cobrimento, fck, fyk, alem_da_face, extra, dobra_viga_cm)
        res.reforcos += reforcos
        res.avisos += avisos
        lp.armacao.posicoes += reforcos
        if motivos and faces_borda:                   # L.7c4b (D-1141)
            faces, avisos = faces_como_borda(lp, furo, cobrimento, fck, fyk, retorno_h)
            res.faces += faces
            res.avisos += avisos
            lp.armacao.posicoes += faces
    for alvo in mexidas.values():
        alvo.armacao.posicoes = remarcar(alvo.armacao.posicoes)
    return res
