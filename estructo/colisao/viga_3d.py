"""P.4e3d2 (frente «Detalhe de armadura em 3D», 23/11/2026): a armação da viga de concreto armado no 3D. Sem Qt.

`modelo(res, arm)` monta, quando o detalhe é gerado (`viga_desenho.documento`), um dicionário serializável (cm) com as
barras no lugar real, guardado em `doc.aplicacao["modelo_3d"]`; `barras(modelo)` o transforma nas `Barra3D`, no
concreto e nos pares em contato esperado. Sistema 3D (m): X ao longo da viga a partir da ponta (s − s_início, o zero do 3D dos cabos), Y na largura a partir
da face esquerda, Z para cima a partir do fundo da seção mais alta (topo alinhado, D-411).

Regras:
- longitudinais: a posição na seção vem do corte no meio da própria barra (`armacao.cortes` com cortes pedidos nesses
  pontos), o mesmo arranjo do desenho; ponta com gancho a 90°: perna para dentro da viga (para cima nas de baixo, para
  baixo nas de cima), com o comprimento externo da peça;
- barras no mesmo alinhamento (emendas, porta-estribos e principais que se sobrepõem) engarrafam: a menor bitola corre
  encostada na maior pelo trecho comum, para dentro da seção (`realista.engarrafar`, pedido de 23/11/2026, D-550);
- pele: n por face, igualmente espaçadas entre as camadas extremas, encostadas nos estribos;
- estribos: retângulos no plano yz nas posições da faixa (de s0 a s1, `posicoes` camadas), 2, 4 ou 6 ramos (D-406),
  fechado de torção com o lado de cima sobreposto, aberto em U (D-407) e em C (D-413); ganchos de 135° em cima à
  esquerda (o croqui do desenho; à direita no fechado de torção), com defasagem (`realista`); os estribos de uma mesma
  camada (4 e 6 ramos, peças em C) afastados um envolvente em X para não ocuparem o mesmo lugar;
- dobradas de suspensão pela polilinha do desenho; o que ainda não entra (grampos, furos, pilares que nascem) fica em
  `avisos`.
"""
from __future__ import annotations

import dataclasses
import math

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import realista as rl

VERSAO = 1


def _cm(v_m: float) -> float:
    return round(v_m * 100.0, 4)


def modelo(res, arm) -> dict:
    """Dicionário serializável (cm) com as peças da viga no lugar real."""
    from estructo.vigas import armacao as am
    ent, par = res.entrada, res.parametros
    c = par.cobrimento * 100.0
    H = max([ent.h] + [h for _s, _b, h in ent.secoes]) * 100.0

    def fundo(s_m):                                   # z do fundo da seção em s (topo alinhado, D-411)
        return H - ent.secao(s_m)[1] * 100.0

    longas = [b for b in arm.barras if b.face in (am.INFERIOR, am.SUPERIOR)]
    meios = [round(0.5 * (b.s0 + b.s1), 6) for b in longas]
    peles = [b for b in arm.barras if b.face == am.PELE]
    meios_e = [round(0.5 * (e.s0 + e.s1), 6) for e in arm.estribos]
    extras = tuple((m, f"3D{k}") for k, m in enumerate(meios + [round(0.5 * (b.s0 + b.s1), 6) for b in peles]
                                                         + meios_e))
    ent2 = dataclasses.replace(ent, cortes_extras=tuple(getattr(ent, "cortes_extras", ()) or ()) + extras)
    res2 = dataclasses.replace(res, entrada=ent2)
    cortes = {round(cc.s, 6): cc for cc in am.cortes(arm, res2) if cc.secao == am.CORTE_PEDIDO}
    pecas, avisos = [], []
    usados: dict = {}                                   # (s do corte, marca) → posições já dadas a outra peça
    for b, m in zip(longas, meios):
        corte = cortes.get(m)
        marca = arm.marca(b)
        pos = [q for q in (corte.barras if corte else ()) if q.marca == marca]
        ja = usados.setdefault((m, marca), 0)
        pos = pos[ja:ja + b.qtd]
        usados[(m, marca)] = ja + b.qtd
        if len(pos) < b.qtd:
            avisos.append(f"N{marca}: {b.qtd - len(pos)} barra(s) sem posição no corte em s = {m:.2f} m; fora do 3D")
        cima = b.face == am.SUPERIOR
        z0 = fundo(m)
        xs_face = [q.x for q in (corte.barras if corte else ()) if (q.y > 0.5 * corte.h) == cima]
        est = _estribo_em(arm, m)
        verts = _vertices(corte, est.ramos if est else 2, cima) if corte else []
        for k, q in enumerate(pos):
            # lado do engarrafamento (D-550): para dentro da seção; no canto, na diagonal (entre as pontas dos ganchos)
            dy = 1.0 if abs(q.x - min(xs_face)) < 1e-6 else -1.0 if abs(q.x - max(xs_face)) < 1e-6 else 0.0
            y, z = q.x, z0 + q.y
            phi = b.phi / 10.0
            if est is not None and verts:
                # barras dos vértices assentadas na dobra do estribo (D-383/D-384, D-550): k para dentro; as demais
                # camadas da face sobem (ou descem) o mesmo k do canto, para manter o espaçamento do arranjo
                kz = _k_vertice(verts[0][2], est, arm)
                z += kz if not cima else -kz
                if any(abs(q.x - vx) < 1e-6 and abs(q.y - vy) < 1e-6 for vx, vy, _f in verts):
                    y += dy * _k_vertice(q.phi, est, arm)
            pts = []
            sinal = -1.0 if cima else 1.0               # a perna entra na viga
            xa, xb = _cm(b.s0), _cm(b.s1)
            if b.gancho_e:
                xa += phi / 2.0
                pts.append((xa, y, z + sinal * (b.gancho_e - phi / 2.0)))
            pts.append((xa, y, z))
            if b.gancho_d:
                xb -= phi / 2.0
            pts.append((xb, y, z))
            if b.gancho_d:
                pts.append((xb, y, z + sinal * (b.gancho_d - phi / 2.0)))
            pecas.append({"id": f"N{marca}:{b.face}:{len(pecas)}", "marca": marca, "pontos": pts, "phi": b.phi,
                          "aco": arm.aco, "uso": "longitudinal", "papel": "longitudinal",
                          "lado": [0.0, dy, -1.0 if cima else 1.0]})
    _recuar_das_pernas(pecas)
    # pele: n por face, igualmente espaçadas entre a última barra de baixo e a primeira de cima do corte (V.7)
    from estructo.desenho.barra import pino_minimo
    for b in peles:
        marca = arm.marca(b)
        n = max(1, b.qtd // 2)
        m = round(0.5 * (b.s0 + b.s1), 6)
        bw, h = (v * 100.0 for v in ent.secao(m))
        z0 = fundo(m)
        t = par.phi_estribo / 10.0
        corte = cortes.get(m)
        baixo = [q.y + q.phi / 20.0 for q in (corte.barras if corte else ()) if q.y < 0.5 * h]
        cima_ = [q.y - q.phi / 20.0 for q in (corte.barras if corte else ()) if q.y >= 0.5 * h]
        lo = max(baixo) if baixo else c + t
        hi = min(cima_) if cima_ else h - c - t
        # a pele termina antes das pernas dos ganchos das longitudinais que caem dentro dela (pontas da viga)
        xa, xb = _entre_pernas(pecas, _cm(b.s0), _cm(b.s1), b.phi)
        for lado, y in ((1.0, c + t + b.phi / 20.0), (-1.0, bw - c - t - b.phi / 20.0)):
            for k in range(n):
                z = z0 + lo + (hi - lo) * (k + 1) / (n + 1)
                pecas.append({"id": f"N{marca}:pele:{len(pecas)}", "marca": marca,
                              "pontos": [(xa, y, z), (xb, y, z)], "phi": b.phi, "aco": arm.aco,
                              "uso": "longitudinal", "papel": "longitudinal", "lado": [0.0, lado, 0.0]})
    # estribos: pino D = máx(mínimo da Tabela 9.2; ø da maior longitudinal): a dobra abraça a barra do canto (com
    # ø > D o estribo não fecha em volta dela; hipótese D-550)
    phi_l = max([b.phi for b in arm.barras if b.face in (am.INFERIOR, am.SUPERIOR)] or [0.0])
    for e in arm.estribos:
        marca = arm.marca(e)
        n = e.posicoes
        t = e.phi / 10.0
        if n <= 0:
            continue
        # nas pontas da viga o estribo fica com o cobrimento até a face (eixo a c + øt/2 dela)
        x0 = max(_cm(e.s0), _cm(ent.s_inicio) + c + t / 2.0)
        x1 = min(_cm(e.s1), _cm(ent.s_fim) - c - t / 2.0)
        x0, x1 = _entre_pernas(pecas, x0, x1, e.phi, fora_da_dobra=True)        # e por dentro das pernas dos ganchos
        xs = [x0 + (x1 - x0) * (k / (n - 1) if n > 1 else 0.5) for k in range(n)]
        corte_e = cortes.get(round(0.5 * (e.s0 + e.s1), 6))
        verts = _vertices(corte_e, e.ramos, False) if corte_e else []
        for x in xs:
            bw, h = (v * 100.0 for v in ent.secao(x / 100.0))
            z1 = fundo(x / 100.0) + h - c - t / 2.0                # eixo do lado de cima
            z0 = z1 - (e.h - t)
            for k, (ya, yb) in enumerate(_ramos(e, c, t, bw, verts, arm)):
                # peças da mesma camada lado a lado em X (os internos do 6R depois do externo)
                dx = 2.0 * (k + (1 if e.papel == "interno" else 0)) * b3.diametro_envolvente(e.phi) / 10.0
                dx *= 1.0 if x < 50.0 * (ent.s_inicio + ent.s_fim) else -1.0
                p = _estribo(e, marca, x + dx, ya, yb, z0, z1, arm.aco_estribo, len(pecas))
                p["pino"] = pino_estribo(e.phi, arm.aco_estribo, phi_l)
                p["sentido"] = 1.0 if x < 50.0 * (ent.s_inicio + ent.s_fim) else -1.0
                pecas.append(p)
    for d in [*arm.dobradas_cortante, *arm.dobradas]:
        avisos.append(f"N{arm.marca(d)}: barra dobrada ainda fora do 3D")
    for g in [*arm.grampos, *arm.grampos_ancoragem]:
        avisos.append(f"N{arm.marca(g)}: grampo ainda fora do 3D")
    if arm.furos:
        avisos.append("reforço dos furos ainda fora do 3D")
    if abs(getattr(ent, "inclinacao", 0.0)) > 1e-9:
        avisos.append("viga inclinada: o 3D mostra a viga na horizontal")
    trechos = sorted({ent.s_inicio, ent.s_fim} | {s for s, _b, _h in ent.secoes if ent.s_inicio < s < ent.s_fim})
    concreto = []
    for a, bb in zip(trechos, trechos[1:]):
        bw, h = (v * 100.0 for v in ent.secao(0.5 * (a + bb)))
        concreto.append({"x0": _cm(a), "x1": _cm(bb), "bw": bw, "z0": H - h, "z1": H, "cobrimento": c})
    apoios = [{"nome": a.nome, "x0": _cm(a.s0), "x1": _cm(a.s1)} for a in ent.apoios]
    # X a partir da ponta da viga (face externa do primeiro apoio), o mesmo zero do 3D dos cabos (W.8)
    x0 = _cm(ent.s_inicio)
    for p in pecas:
        p["pontos"] = [(q[0] - x0, q[1], q[2]) for q in p["pontos"]]
    for cc in concreto + apoios:
        cc["x0"], cc["x1"] = cc["x0"] - x0, cc["x1"] - x0
    return {"versao": VERSAO, "pecas": pecas, "concreto": concreto, "avisos": avisos, "origem_s": x0, "apoios": apoios,
            "altura": H}


FOLGA_NO = 0.30          # m: a caixa do nó passa a face do apoio de cada lado (o trecho das ancoragens e ganchos)


def nos(m: dict) -> list:
    """(nome, mínimo, máximo) m das caixas dos nós (apoios) para o modo «Nós» da janela 3D."""
    bw = max((cc["bw"] for cc in m["concreto"]), default=0.0) / 100.0
    h = m.get("altura", max((cc["z1"] for cc in m["concreto"]), default=0.0)) / 100.0
    return [(a["nome"], (a["x0"] / 100.0 - FOLGA_NO, -0.05, -0.05), (a["x1"] / 100.0 + FOLGA_NO, bw + 0.05, h + 0.05))
            for a in m.get("apoios", ())]


def _raio_dobra_cm(p) -> float:
    """cm: raio no eixo da dobra do gancho da longitudinal, D/2 + ø/2 (pino da Tabela 9.2 da NBR 6118:2023)."""
    from estructo.desenho.barra import pino_minimo
    aco = p["aco"] if p["aco"] in ("50A", "60A") else "50A"
    return ((pino_minimo(p["phi"], aco) or 5.0 * p["phi"]) / 2.0 + p["phi"] / 2.0) / 10.0


def _recuar_das_pernas(pecas) -> None:
    """A barra reta que passa pela perna vertical do gancho de outra barra no mesmo plano (2ª camada contra o gancho
    da 1ª, nas pontas da viga) termina antes da perna, com a folga dos envolventes."""
    for p in pecas:
        if p["uso"] != "longitudinal" or len(p["pontos"]) != 2:
            continue
        (xa, y, z), (xb, _y, _z) = p["pontos"]
        a, b = min(xa, xb), max(xa, xb)
        for o in pecas:
            if o is p or o["uso"] != "longitudinal" or len(o["pontos"]) < 3:
                continue
            folga = 1.15 * (p["phi"] + o["phi"]) / 20.0
            pts = o["pontos"]
            for perna, base in ((pts[0], pts[1]), (pts[-1], pts[-2])):
                if abs(perna[0] - base[0]) > 1e-6 or abs(perna[1] - y) >= folga:
                    continue
                if not min(perna[2], base[2]) - folga <= z <= max(perna[2], base[2]) + folga:
                    continue
                f = folga
                if abs(z - base[2]) < _raio_dobra_cm(o) + folga:     # na altura da dobra: antes do começo dela
                    f += _raio_dobra_cm(o)
                if a - 1e-6 <= perna[0] <= a + 15.0:
                    a = max(a, perna[0] + f)
                elif b - 15.0 <= perna[0] <= b + 1e-6:
                    b = min(b, perna[0] - f)
        p["pontos"] = [(a, y, z), (b, y, z)] if xa <= xb else [(b, y, z), (a, y, z)]


def _entre_pernas(pecas, xa: float, xb: float, phi: float, alcance: float = 15.0,
                  fora_da_dobra: bool = False) -> tuple[float, float]:
    """(xa, xb) cm recuados para dentro das pernas verticais dos ganchos das longitudinais que ficam até `alcance` cm
    das pontas, com a folga dos diâmetros envolventes (a peça passa por dentro do gancho). `fora_da_dobra`: também
    antes do começo da dobra do gancho (raio no eixo D/2 + ø/2, pino da Tabela 9.2), onde a barra ainda está no canto
    do estribo."""
    from estructo.desenho.barra import pino_minimo
    a0, b0 = xa, xb
    for p in pecas:
        if p["uso"] != "longitudinal" or len(p["pontos"]) < 3:
            continue
        folga = 1.15 * (p["phi"] + phi) / 20.0
        if fora_da_dobra:
            aco = p["aco"] if p["aco"] in ("50A", "60A") else "50A"
            folga += ((pino_minimo(p["phi"], aco) or 5.0 * p["phi"]) / 2.0 + p["phi"] / 2.0) / 10.0
        pts = p["pontos"]
        for perna, base in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            if abs(perna[0] - base[0]) > 1e-6:                 # não é perna vertical
                continue
            if a0 - 1e-6 <= perna[0] <= a0 + alcance:
                xa = max(xa, perna[0] + folga)
            if b0 - alcance <= perna[0] <= b0 + 1e-6:
                xb = min(xb, perna[0] - folga)
    return xa, xb


def pino_estribo(phi_t: float, aco: str, phi_l: float) -> float:
    """mm: pino do estribo no 3D, máx(mínimo da Tabela 9.2 da NBR 6118:2023; ø da maior longitudinal) (D-550)."""
    from estructo.desenho.barra import pino_minimo
    return max(pino_minimo(phi_t, aco, "estribo") or 3.0 * phi_t, phi_l)


def _estribo_em(arm, m: float):
    """O estribo da cortante em s = m (o mais próximo, se m cai num apoio sem estribo)."""
    est = [e for e in arm.estribos if not e.suspensao and e.papel != "interno"] or list(arm.estribos)
    if not est:
        return None
    return min(est, key=lambda e: 0.0 if e.s0 - 1e-6 <= m <= e.s1 + 1e-6 else min(abs(m - e.s0), abs(m - e.s1)))


def _vertices(corte, ramos: int, cima: bool) -> list[tuple[float, float, float]]:
    """(x, y, ø mm) das barras da 1ª camada da face que ficam nos vértices dos estribos: os dois cantos e, com 4 ou 6
    ramos, as dos ramos internos (D-412: barra em cada vértice; o arranjo as põe nos ramos igualmente espaçados)."""
    face = [q for q in corte.barras if (q.y > 0.5 * corte.h) == cima]
    if not face:
        return []
    borda = max(q.y for q in face) if cima else min(q.y for q in face)
    camada = sorted((q for q in face if abs(q.y - borda) < 1e-6), key=lambda q: q.x)
    if len(camada) < 2:
        return [(q.x, q.y, q.phi) for q in camada]
    x0, x1 = camada[0].x, camada[-1].x
    alvos = [x0 + (x1 - x0) * i / (ramos - 1) for i in range(max(2, ramos))] if ramos > 2 else [x0, x1]
    saida = []
    for a in alvos:
        q = min(camada, key=lambda q: abs(q.x - a))
        if (q.x, q.y, q.phi) not in saida:
            saida.append((q.x, q.y, q.phi))
    return saida


def _k_vertice(phi_mm: float, e, arm) -> float:
    """cm: quanto a barra do vértice entra, em cada direção, para assentar na dobra do estribo. Raio no eixo da dobra
    r = D/2 + øt/2 (D = `pino_estribo`); folga g = r − øt/2 − ø/2 entre a barra e o arco; tangente ao arco, a barra
    fica a g/√2 do centro da dobra em cada direção, isto é, a k = g·(1 − 1/√2) além da posição encostada nos dois
    ramos retos. Com ø ≥ D, k = 0."""
    phi_l = max([b.phi for b in arm.barras if b.face in ("inferior", "superior")] or [0.0])
    t = e.phi / 10.0
    r = pino_estribo(e.phi, arm.aco_estribo, phi_l) / 20.0 + t / 2.0
    g = max(0.0, r - t / 2.0 - phi_mm / 20.0)
    return g * (1.0 - 1.0 / math.sqrt(2.0))


def _ramos(e, c: float, t: float, bw: float, verts=(), arm=None) -> list[tuple[float, float]]:
    """(y esquerdo, y direito) do eixo de cada peça da camada de estribos (D-406): 2 ramos uma; 4 ramos duas iguais
    entrelaçadas (ramos 1–3 e 2–4); 6 ramos o externo (1–6) e os internos (2–4 e 3–5); em C, uma posição (as duas
    peças saem de `_barra_estribo`). Os ramos internos encostam por fora nas barras dos vértices (`verts`), com o
    assento na dobra; sem barras bastantes, igualmente espaçados."""
    ya, yb = c + t / 2.0, bw - c - t / 2.0
    if e.em_c or e.ramos <= 2 or e.papel == "externo":
        return [(ya, yb)]
    if len(verts) == e.ramos and arm is not None:
        esq = [ya] + [vx - (vf / 20.0 + t / 2.0 + _k_vertice(vf, e, arm)) for vx, _vy, vf in verts[1:]]
        dir_ = [vx + (vf / 20.0 + t / 2.0 + _k_vertice(vf, e, arm)) for vx, _vy, vf in verts[:-1]] + [yb]
    else:
        rs = [ya + (yb - ya) * i / (e.ramos - 1) for i in range(e.ramos)]
        esq, dir_ = rs, rs
    if e.papel == "interno":
        return [(esq[1], dir_[3]), (esq[2], dir_[4])]
    meio = e.ramos // 2
    return [(esq[i], dir_[i + meio]) for i in range(e.ramos - meio)]


def _estribo(e, marca, x, ya, yb, z0, z1, aco, k) -> dict:
    tipo = "c" if e.em_c else "aberto" if e.aberto else "fechado" if e.fechado else "normal"
    return {"id": f"N{marca}:estribo:{k}", "marca": marca, "phi": e.phi, "aco": aco, "uso": "estribo",
            "papel": "estribo", "tipo": tipo,
            # cantos anti-horários vistos de +X: fundo esquerdo, fundo direito, topo direito, topo esquerdo
            "pontos": [(x, ya, z0), (x, yb, z0), (x, yb, z1), (x, ya, z1)]}


def _barra_estribo(p: dict) -> list:
    pts = tuple(tuple(v / 100.0 for v in q) for q in p["pontos"])
    base = b3.Barra3D(p["id"], pts, bitola=p["phi"], aco=p["aco"], uso="estribo", fechada=True, papel="estribo",
                      marca=p["marca"], elemento="viga", pino=p.get("pino"))
    tipo = p.get("tipo", "normal")
    if tipo == "normal":                            # gancho em cima à esquerda (croqui do desenho)
        return [rl.estribo_com_ganchos(base, canto=3, sentido=p.get("sentido", 1.0))]
    if tipo == "fechado":                           # torção: o lado de cima sobreposto, do canto de cima à direita ao da esquerda
        return [rl.estribo_com_ganchos(base, canto=2, voltas_extra=1, sentido=p.get("sentido", 1.0))]
    r = b3.raio_dobra(base)
    perna = r * math.tan(math.radians(67.5)) + rl.ponta_135(p["phi"])
    (fe, fd, td, te) = pts
    if tipo == "aberto":                            # U aberto em cima, pontas a 135° para dentro e para baixo (D-407)
        s2 = math.sqrt(0.5)
        # o vértice do 135° a √2·r acima do canto: o centro da dobra é o mesmo do canto do estribo fechado, e a
        # barra de cima fica abraçada pelo gancho
        ve = (te[0], te[1], te[2] + math.sqrt(2.0) * r)
        vd_ = (td[0], td[1], td[2] + math.sqrt(2.0) * r)
        ponta_e = (ve[0], ve[1] + perna * s2, ve[2] - perna * s2)
        ponta_d = (vd_[0], vd_[1] - perna * s2, vd_[2] - perna * s2)
        return [b3.Barra3D(p["id"], (ponta_e, ve, fe, fd, vd_, ponta_d), bitola=p["phi"], aco=p["aco"], uso="estribo",
                           papel="estribo", marca=p["marca"], elemento="viga", pino=p.get("pino"))]
    # em C (D-413): duas peças opostas sobrepostas, cada uma com lado de cima, perna e lado de baixo, sem gancho
    d = b3.diametro_envolvente(p["phi"]) / 1000.0
    larg = 0.8 * (fd[1] - fe[1])
    c1 = b3.Barra3D(p["id"], ((te[0], te[1] + larg, te[2]), te, fe, (fe[0], fe[1] + larg, fe[2])), bitola=p["phi"],
                    aco=p["aco"], uso="estribo", papel="estribo", marca=p["marca"], elemento="viga")
    c2 = b3.Barra3D(p["id"] + "b", ((td[0] + d, td[1] - larg, td[2]), (td[0] + d, td[1], td[2]),
                                    (fd[0] + d, fd[1], fd[2]), (fd[0] + d, fd[1] - larg, fd[2])),
                    bitola=p["phi"], aco=p["aco"], uso="estribo", papel="estribo", marca=p["marca"], elemento="viga")
    return [c1, c2]


def barras(m: dict) -> tuple[list, list, set]:
    """(barras, hospedeiros, contatos) do modelo da viga."""
    longas, estribos = [], []
    lados = {}
    for p in m["pecas"]:
        if p["uso"] == "estribo":
            estribos += _barra_estribo(p)
            continue
        pts = tuple(tuple(v / 100.0 for v in q) for q in p["pontos"])
        b = b3.Barra3D(p["id"], pts, bitola=p["phi"], aco=p["aco"], uso="longitudinal", papel="longitudinal",
                       marca=p["marca"], elemento="viga")
        lados[b.id] = tuple(p.get("lado", (0.0, 0.0, 1.0)))
        longas.append(b)
    # engarrafamento: só os trechos retos (a barra com gancho entra pelo trecho reto)
    retas, ganchos = [], {}
    for b in longas:
        if len(b.pontos) > 2:
            i = 1 if abs(b.pontos[0][2] - b.pontos[1][2]) > 1e-9 else 0
            j = len(b.pontos) - 2 if abs(b.pontos[-1][2] - b.pontos[-2][2]) > 1e-9 else len(b.pontos) - 1
            ganchos[b.id] = (b.pontos[:i], b.pontos[j + 1:])
            b = dataclasses.replace(b, pontos=(b.pontos[i], b.pontos[j]))
        retas.append(b)
    orig = {b.id: (b.pontos[0], b.pontos[-1]) for b in retas}
    retas, contatos = rl.engarrafar(retas, lambda b: lados[b.id])
    longas = []
    for b in retas:
        if b.id in ganchos:
            a, z = ganchos[b.id]
            # a perna do gancho acompanha o deslocamento da ponta do trecho reto
            o0 = [b.pontos[0][q] - orig[b.id][0][q] for q in range(3)]
            o1 = [b.pontos[-1][q] - orig[b.id][1][q] for q in range(3)]
            a = tuple(tuple(p[q] + o0[q] for q in range(3)) for p in a)
            z = tuple(tuple(p[q] + o1[q] for q in range(3)) for p in z)
            b = dataclasses.replace(b, pontos=a + tuple(b.pontos) + z)
        longas.append(b)
    hosp = []
    for k, cc in enumerate(m["concreto"]):
        bw, z0, z1 = cc["bw"] / 100.0, cc["z0"] / 100.0, cc["z1"] / 100.0
        hosp.append(hp.Prisma(f"viga{k}" if k else "viga", ((0.0, z0), (bw, z0), (bw, z1), (0.0, z1)),
                              (cc["x1"] - cc["x0"]) / 100.0, origem=(cc["x0"] / 100.0, 0.0, 0.0),
                              eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=cc["cobrimento"] / 100.0,
                              papel="viga"))
    return longas + estribos, hosp, contatos
