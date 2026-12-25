"""Detalhamento das armaduras: posições N1, N2… por trecho, tabela de aço e resumo por bitola
(item 5.1) — cálculo puro, sem Streamlit.

As posições saem do resultado do dimensionamento (Ø e espaçamento do modelo, ancoragem e cortes
do item 4.7); nada é digitado à mão. As decisões de convenção estão em docs/DUVIDAS.md (D-41).

Coordenadas da seção (as de murocalc/secao.py): x horizontal para o aterro, y para cima, origem
na aresta inferior externa da base; t = distância ao longo do trecho a partir do vértice inicial
(linha de referência da planta, D-22). Unidades: m, mm (Ø), kg; a tabela mostra cm.

CONVENÇÕES (cada uma citada na posição ou em D-41)
- Barra = polilinha do EIXO da barra, com raio de dobramento pelo eixo r = D/2 + Ø/2, D = pino da
  Tab. 9.1 da NBR 6118:2026 (`ancoragem.pino_dobramento`). Em cada dobra de ângulo θ a polilinha
  perde a tangente T = r·tan(θ/2) de cada lado e ganha o arco r·θ.
- Comprimento de corte unitário = Σ trechos retos (entre tangentes) + Σ arcos pelo eixo; cada
  trecho reto é arredondado PARA CIMA em cm inteiro (`arred`, como `armacao.arred` do SapataCalc,
  que arredonda cada medida de peça para cima) e o total também. O SapataCalc soma as dimensões
  externas das pernas (perna + reta + perna, sem tirar a curva): comprimento maior que o do eixo;
  aqui vale o do eixo (pedido do item 5.1), com a diferença registrada em D-41.
- Quantidade ao longo do trecho: n = ⌊(L − e0 − e1)/s⌋ + 1, primeiro eixo a e0 do vértice
  inicial; e = c + Ø/2 numa PONTA livre (c = cobrimento da face lateral) e e = s/2 num CANTO (a
  outra barra do trecho vizinho completa o espaçamento s). Mesma regra do SapataCalc
  (`_coords_malha`: primeira barra a c + Ø/2 da borda, espaçadas s).
- Cantos: L_ef = L + p0 + p1 (face mais longa, `prolongamentos_trecho`) para quantidade e
  comprimento; a colocação é limitada ao concreto (D-41); aço do canto não quantificado (pendência).
- Barras longitudinais (distribuição): comprimento da linha = L − e0 − e1, com e = c numa ponta e
  e = −ℓ0t/2 num canto (cada trecho avança metade do traspasse para dentro do vizinho); barras
  de 12 m (BARRA_COMERCIAL, como o SapataCalc) com emenda por traspasse ℓ0t em linhas mais
  longas.
- Fundação em estacas (item 6.3b, D-57): a malha da base fica entre as faixas das estacas; sobre
  cada estaca, feixe em U (esforço por estaca, NBR 6118:2026 22.7.4); estribo fechado e corridas
  "C=COR" da viga longitudinal; camadas de fora para dentro: cobrimento, estribo, armadura
  transversal, corrida.
- Massa: kg/m da Tabela 1 da NBR 7480:2007 (`MASSA_LINEAR`), sem perdas; o +10 % é opcional
  (`perda`), prática de obra — nem a norma nem o SapataCalc o aplicam.
- Numeração: N1… por trecho, na ordem fixa por elemento (ORDEM_PAPEIS); sem unificar posições
  iguais de trechos diferentes (como o SapataCalc, uma numeração por sapata); o consolidado do
  projeto soma por (aço, Ø).
"""
import math


# NBR 7480:2007, Tabela 1 — massa linear nominal (kg/m) das barras (Ø nominal em mm)
MASSA_LINEAR = {5.: .154, 6.3: .245, 8.: .395, 10.: .617, 12.5: .963, 16.: 1.578, 20.: 2.466,
                22.: 2.984, 25.: 3.853, 32.: 6.313, 40.: 9.865}
DENSIDADE_ACO = 7850.            # kg/m³ (NBR 7480: massa nominal = 7850·π·Ø²/4)
BARRA_COMERCIAL = 12.            # m (comprimento comercial das barras; como o SapataCalc)
ACOS = {250.: 'CA-25', 500.: 'CA-50', 600.: 'CA-60'}
_TOL = 1e-9


# ============================================================================= básicos
def arred(x):
    """Medida de peça: para cima, em cm inteiros (com tolerância) — `armacao.arred` do SapataCalc.
    Entrada e saída em m."""
    if not math.isfinite(x):
        raise ValueError(f'medida de peça não finita: {x}')
    return math.ceil(x * 100. - 1e-6) / 100.


def massa_linear(phi_mm):
    """kg/m da NBR 7480:2007 (Tabela 1); Ø fora da tabela: 7850·π·Ø²/4."""
    for k, v in MASSA_LINEAR.items():
        if abs(k - phi_mm) < 1e-6:
            return v
    return DENSIDADE_ACO * math.pi * (phi_mm / 1000.) ** 2 / 4.


def categoria_aco(fyk):
    return next((n for f, n in ACOS.items() if abs(fyk - f) < 1e-6), f'fyk {fyk:g}')


def _bitola(phi):
    return f'{phi:g}'.replace('.', ',')


def _br(v, casas=1):
    """Número em pt-BR (vírgula decimal) para os textos."""
    return f'{v:.{casas}f}'.replace('.', ',')


def _cm(v):
    return round(v * 100., 4)


def perfil(cantos, raios):
    """Barra a partir da polilinha do EIXO (vértices `cantos`, na interseção dos trechos retos) e
    do raio do eixo de cada vértice interior. Devolve {segmentos, comprimento_exato,
    pontos (cantos)}; `segmentos` alterna 'reta' (comprimento entre tangentes, extremos p0/p1) e
    'dobra' (ângulo de desvio θ, raio, arco = r·θ). Tangente da dobra: T = r·tan(θ/2)."""
    pts = [(float(x), float(y)) for x, y in cantos]
    n = len(pts)
    if len(raios) != max(n - 2, 0):
        raise ValueError('um raio por vértice interior')
    un, trim, arc, ang = [], [0.] * n, [0.] * n, [0.] * n
    for i in range(n - 1):
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        d = math.hypot(dx, dy)
        if d < _TOL:
            raise ValueError('vértices repetidos na barra')
        un.append((dx / d, dy / d, d))
    for i in range(1, n - 1):
        u, v = un[i - 1], un[i]
        th = math.acos(max(-1., min(1., u[0] * v[0] + u[1] * v[1])))
        ang[i], trim[i], arc[i] = th, raios[i - 1] * math.tan(th / 2.), raios[i - 1] * th
    segs = []
    for i in range(n - 1):
        ux, uy, d = un[i]
        c = d - trim[i] - trim[i + 1]
        if c < -1e-9:
            raise ValueError('a dobra não cabe no trecho reto (tangentes se cruzam)')
        segs.append(dict(tipo='reta', comprimento=max(c, 0.),
                         p0=(pts[i][0] + ux * trim[i], pts[i][1] + uy * trim[i]),
                         p1=(pts[i + 1][0] - ux * trim[i + 1], pts[i + 1][1] - uy * trim[i + 1])))
        if i + 1 < n - 1:
            segs.append(dict(tipo='dobra', angulo=math.degrees(ang[i + 1]),
                             raio_eixo=raios[i], comprimento=arc[i + 1], vertice=pts[i + 1]))
    return dict(segmentos=segs, pontos=pts,
                comprimento_exato=sum(s['comprimento'] for s in segs))


def comprimento_corte(segs):
    """Comprimento de corte (m): Σ retos arredondados para cima em cm + Σ arcos, tudo arredondado
    para cima em cm (convenção do módulo)."""
    return arred(sum(arred(s['comprimento']) for s in segs if s['tipo'] == 'reta')
                 + sum(s['comprimento'] for s in segs if s['tipo'] == 'dobra'))


def _estacoes(L, ext, s, c, phi_mm):
    """Posições t (m) dos eixos das barras ao longo do trecho: n = ⌊(L − e0 − e1)/s⌋ + 1; e = c +
    Ø/2 numa ponta e s/2 num canto. Devolve (ts, avisos)."""
    e = [(c + phi_mm / 2000.) if x == 'ponta' else s / 2. for x in ext]
    vao = L - e[0] - e[1]
    if vao < -_TOL:
        return [L / 2.], [f'trecho de {_br(L, 3)} m curto demais para o espaçamento/cobrimentos: '
                          'uma barra a meio do trecho']
    n = int(math.floor(vao / s + 1e-9)) + 1
    return [e[0] + k * s for k in range(n)], []


# ============================================================================= trecho


def agrupar_por_n(posicoes):
    """Uma posição por N (a primeira colocação), com a quantidade, o comprimento total e a massa somados."""
    out, idx = [], {}
    for p in posicoes:
        if p['N'] in idx:
            q = idx[p['N']]
            q['quantidade'] += p['quantidade']
            for c in ('comprimento_total', 'massa'):
                if c in q:
                    q[c] += p[c]
            if p['descricao'] not in q['descricao']:
                q['descricao'] += '; ' + p['descricao']
            q['colocacoes'] = q.get('colocacoes', 1) + 1
        else:
            idx[p['N']] = q = dict(p)
            out.append(q)
    for q in out:
        if q.get('colocacoes'):
            # feixe em várias camadas: "2x7x6 N4 Ø8 C=156" (camadas × barras por feixe × feixes)
            q['rotulo'] = (f"{q['colocacoes']}x" if 'feixe' in q else '') + rotulo(q)
    return out


POR_QUANTIDADE = ('cf_barra', 'cf_viga_superior', 'cf_viga_inferior', 'bloco_corrida')


def rotulo(p):
    """Chamada da posição como nas pranchas: "67 N1 Ø10 C/15 C=306" (C em cm); feixe sobre as
    estacas (item 6.3b): "13x6 N6 Ø10 C=208" (barras por feixe × número de feixes, D-57)."""
    if 'feixe' in p:
        fx = p['feixe']
        return (f"{fx['barras_por_feixe']}x{fx['feixes']} {p['N']} Ø{_bitola(p['phi'])} "
                f"C={_br(_cm(p['comprimento']), 0)}")
    if 'faixas_c' in p:                       # item 8.68: C variável por faixa, a tabela de comprimentos vai junto
        return f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C/{_br(p['espacamento'] * 100, 0)} C=VAR"
    if p.get('papel', '').startswith(POR_QUANTIDADE):
        # item 8.67: barras contadas (contraforte, viga de ancoragem, corridas do bloco): "18 N16 Ø16 C=359", sem "C/" — o
        # "espaçamento" delas é a distância entre barras na seção, não um passo ao longo do muro
        return f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C={_br(_cm(p['comprimento']), 0)}"
    # item 8.60: o espaçamento padronizado de 12,5 cm aparece como 12,5 (antes, 12); os demais, arredondados ao cm como sempre
    esp = p['espacamento'] * 100
    meio = abs(esp * 2 - round(esp * 2)) < 1e-6 and abs(esp - round(esp)) > 1e-6
    esp_txt = f"{esp:.1f}".replace('.', ',') if meio else str(int(round(esp)))
    return (f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C/{esp_txt}"
            f" C={_br(_cm(p['comprimento']), 0)}")


# ============================================================================= tabelas
def tabela_aco(det, perda=0.):
    """Tabela de aço do trecho: linhas {N, elemento, descricao, aco, phi, quantidade, unit_cm,
    total_cm, forma, rotulo} e resumo por (aço, Ø) {aco, phi, comprimento (m), massa (kg),
    massa_com_perda}. `perda` (fração, ex.: PERDA_USUAL) só afeta `massa_com_perda`."""
    linhas = [dict(N=p['N'], id=p['id'], elemento=p['elemento'], descricao=p['descricao'],
                   face=p['face'], aco=p['aco'], phi=p['phi'], quantidade=p['quantidade'],
                   corrida=p['colocacao']['tipo'] == 'linhas',
                   unit_cm=_cm(p['comprimento']), total_cm=_cm(p['comprimento_total']),
                   forma=p['forma']['tipo'], rotulo=p['rotulo'],
                   faixas_c=[dict(n=v['n'], unit_cm=_cm(v['C'])) for v in p.get('faixas_c') or []])
              for p in agrupar_por_n(det['posicoes'])]
    resumo = resumo_bitolas(det['posicoes'], perda)
    return dict(tabela=linhas, resumo=resumo, massa=sum(r['massa'] for r in resumo),
                comprimento_total=sum(r['comprimento'] for r in resumo),
                perda=perda)


def resumo_bitolas(posicoes, perda=0.):
    acc = {}
    for p in posicoes:
        k = (p['aco'], p['phi'])
        c, m = acc.get(k, (0., 0.))
        acc[k] = (c + p['comprimento_total'], m + p['massa'])
    return [dict(aco=a, phi=f, comprimento=c, massa=m, massa_com_perda=m * (1. + perda),
                 massa_linear=massa_linear(f))
            for (a, f), (c, m) in sorted(acc.items(), key=lambda kv: (kv[0][0], kv[0][1]))]
