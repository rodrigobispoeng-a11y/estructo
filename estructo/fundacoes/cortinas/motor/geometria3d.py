"""Sólidos 3D do muro posicionados na planta (item 3.1) — cálculo puro, sem Streamlit.

Fonte ÚNICA da geometria 3D: a vista three.js (item 3.2), o IFC (item 3.6) e o quantitativo usam
estes sólidos; nunca duas geometrias.

Coordenadas globais: X, Y = coordenadas da planta (m); Z = cota (m).

Posicionamento de cada trecho i (segmento Vi → Vi+1, murocalc/project.py), regras em
docs/DUVIDAS.md D-22:
- d = direção unitária do segmento; n = normal horizontal unitária apontando para o ATERRO
  (`fill_side` 'left' → n = (−d_y, d_x); 'right' → n = (d_y, −d_x));
- linha de referência (os vértices da planta), por tipologia (`linha_referencia`, D-22):
  L-INT → FACE LIVRE do fuste, x_ref = a (sempre vertical — D-08);
  L-EXT → FACE DO ATERRO no pé do fuste = fim da base, x_ref = B: quem desenha a divisa desenha a
  linha da divisa, e todo o concreto fica do lado livre (w <= 0), sem avançar sobre o vizinho.
  Um ponto (x, y) da seção (murocalc/secao.py: x para o aterro, y para cima a partir da face
  inferior da base) vai para
      P(t) = Vi + t·d + (x − x_ref)·n,     Z = base_level + y      (base_level: D-01)
  com t ao longo do trecho; w = x − x_ref é a distância em planta à linha de referência,
  positiva para o lado do aterro;
- cada peça da seção ('base', 'fuste', 'dente' se ligado — polígonos convexos de secao.py) é
  extrudada ao longo do trecho e cortada nas duas pontas por planos VERTICAIS:
  * vértice interno (polilinha aberta) ou qualquer vértice (fechada): plano bissetor
    (meia-esquadria) pelo vértice, de normal m = (d_ant + d_seg)/|d_ant + d_seg|. Duas retas
    paralelas aos trechos, à mesma distância do alinhamento e do mesmo lado, se encontram sobre
    esse plano; logo seções iguais com o aterro do mesmo lado se emendam sem vazio nem
    sobreposição. Como o trecho anterior fica inteiro em (P − V)·m ≤ 0 e o seguinte em
    (P − V)·m ≥ 0, trechos VIZINHOS nunca se sobrepõem, sejam as seções quais forem;
  * ponta da polilinha aberta: corte reto, m = d (perpendicular ao trecho).
  Na faixa de distância w, o trecho começa em t0(w) = −w·(n·m0)/(d·m0) e termina em
  t1(w) = L − w·(n·m1)/(d·m1) (interseção da reta P(t) com cada plano). Onde t1 < t0 (trecho
  curto num canto agudo: as esquadrias das duas pontas se cruzam) a peça é APARADA pela reta
  vertical da seção em que t1 = t0 (sem volume negativo) e um aviso é emitido;
- seções diferentes, degrau de cota: cada trecho vai até o plano bissetor com a SUA seção; as
  diferenças de altura/cota viram degrau vertical no plano, sem concreto de enchimento (D-22);
- CONCRETO DE LIGAÇÃO do canto (`ligacoes_canto`, hipótese conservadora para o quantitativo —
  D-22): quando as faixas em planta das peças vizinhas não se encontram no plano bissetor
  (aterros em lados opostos, L-INT ao lado de L-EXT, larguras diferentes do lado de dentro do
  canto), a faixa de cada peça (base e fuste) é PROLONGADA além do plano bissetor até encostar
  na faixa da mesma peça do vizinho. O prolongamento é um prisma vertical próprio
  (peca 'ligacao_base' / 'ligacao_fuste'), com a cota da peça prolongada, sem sobrepor os
  sólidos dos trechos vizinhos (as faixas de cota ocupadas por peças do vizinho que cobrem o
  prolongamento em planta são descontadas). Com seções iguais e aterro do mesmo lado o
  prolongamento é vazio (a meia-esquadria já fecha o canto).

- SOBREPOSIÇÃO de trechos NÃO vizinhos (`sobreposicoes`, D-27): as pegadas em planta dos sólidos
  de trechos que não compartilham vértice são intersectadas; sobreposição é AVISO (o volume não é
  descontado).

Representação de cada sólido (dict serializável em JSON):
  {'id': 'T1/base', 'trecho': 0, 'nome_trecho': 'T1', 'peca': 'base', 'vertice': None,
   'vertices': [[X, Y, Z], ...], 'faces': [[i, j, k, ...], ...], 'volume': m³}
As faces são polígonos PLANOS e CONVEXOS, em sentido anti-horário visto de fora (normal pela regra
da mão direita apontando para fora); `triangular` gera triângulos em leque para o three.js/IFC.

ESTACAS (item 6.3d, `estacas_projeto3d`): cilindros verticais nas estações do detalhamento
(`detalhamento.resumo_estacas`), sob a face inferior do bloco, pela mesma transformação; ficam FORA
de `geometria_projeto` (o volume da estrutura, as ligações de canto, o recorte das armaduras e o
quantitativo do concreto do bloco não mudam), e entram na vista 3D (malhas 'estaca') e no IFC
(IfcPile) a partir desta mesma função (D-59).
"""
import math

import numpy as np

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.validacao_planta import angulo_canto

PECAS = ('base', 'fuste', 'dente')
PECAS_LIGACAO = ('base', 'fuste')        # o dente não é ligado no canto (D-22)
AREA_MIN = 1e-9       # m² — abaixo disso o prolongamento em planta é ruído numérico
TOL = 1e-9            # m — arredondamento de ponto flutuante


# ----------------------------------------------------------------------------- malha
def triangular(faces):
    """Triângulos em leque de faces convexas planas (preserva a orientação)."""
    out = []
    for f in faces:
        for k in range(1, len(f) - 1):
            out.append([f[0], f[k], f[k + 1]])
    return out


def triangular_faces(vertices, faces):
    """Como `triangular`, mas faces planas NÃO convexas (as tampas do solo da vista 3D, item 8.61) por orelhas (ear
    clipping — O'Rourke, Computational Geometry in C, §1.6), projetadas no plano coordenado de maior componente da normal
    (Newell). Face convexa: o leque de sempre (mesmos triângulos)."""
    v = np.asarray(vertices, dtype=float)
    out = []
    for f in faces:
        if len(f) <= 3:
            out.append(list(f))
            continue
        p = v[f]
        nrm = np.zeros(3)
        for k in range(len(f)):
            a, b = p[k], p[(k + 1) % len(f)]
            nrm += [(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])]
        eixo = int(np.argmax(np.abs(nrm)))
        i_, j_ = (eixo + 1) % 3, (eixo + 2) % 3                    # ordem cíclica: a área projetada tem o sinal de nrm[eixo]
        q = p[:, [i_, j_]] * np.array([1., 1. if nrm[eixo] > 0 else -1.])   # anti-horário no plano projetado

        def cruz(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        n = len(f)
        if all(cruz(q[k], q[(k + 1) % n], q[(k + 2) % n]) >= -1e-12 for k in range(n)):
            out += [[f[0], f[k], f[k + 1]] for k in range(1, n - 1)]
            continue
        idx = list(range(n))
        guarda = 0
        while len(idx) > 3 and guarda < 10 * n * n:
            guarda += 1
            m = len(idx)
            for k in range(m):
                a, b, c = idx[k - 1], idx[k], idx[(k + 1) % m]
                area = cruz(q[a], q[b], q[c])
                if area < -1e-12:
                    continue
                if area <= 1e-12:                # vértice colinear: sai sem triângulo
                    idx.pop(k)
                    break
                if any(cruz(q[a], q[b], q[r]) >= -1e-12 and cruz(q[b], q[c], q[r]) >= -1e-12 and cruz(q[c], q[a], q[r]) >= -1e-12
                       for r in idx if r not in (a, b, c) and not np.allclose(q[r], q[a]) and not np.allclose(q[r], q[b])
                       and not np.allclose(q[r], q[c])):
                    continue
                out.append([f[a], f[b], f[c]])
                idx.pop(k)
                break
            else:
                break
        if len(idx) == 3 and abs(cruz(q[idx[0]], q[idx[1]], q[idx[2]])) > 1e-12:
            out.append([f[idx[0]], f[idx[1]], f[idx[2]]])
    return out


def volume_poliedro(vertices, faces):
    """Volume com sinal de um poliedro fechado de faces orientadas (> 0 se as normais apontam para
    fora). Teorema da divergência (Gauss) com F = r/3: V = 1/3 ∮ r·n dA, que, somado sobre os
    triângulos (v0, v1, v2), dá V = 1/6 Σ v0·(v1 × v2) (soma de tetraedros com vértice na origem).
    Ref.: C. Zhang e T. Chen, "Efficient feature extraction for 2D/3D objects in mesh
    representation", ICIP 2001; B. Mirtich, "Fast and accurate computation of polyhedral mass
    properties", Journal of Graphics Tools 1(2), 1996. As coordenadas são deslocadas para o
    primeiro vértice antes da soma (coordenadas de planta grandes, ex. UTM, perderiam precisão)."""
    v = np.asarray(vertices, dtype=float)
    if len(v) == 0:
        return 0.0
    v = v - v[0]
    t = np.asarray(triangular(faces), dtype=int)
    if len(t) == 0:
        return 0.0
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def verificar_malha(faces):
    """{'fechada', 'orientada', 'arestas_ruins'}. Fechada (2-variedade sem borda): toda aresta
    não orientada pertence a exatamente duas faces. Orientada de forma consistente: cada aresta
    dirigida (a, b) aparece uma única vez e a oposta (b, a) também (faces vizinhas percorrem a
    aresta comum em sentidos contrários)."""
    dirigidas = {}
    for f in faces:
        for k in range(len(f)):
            e = (f[k], f[(k + 1) % len(f)])
            dirigidas[e] = dirigidas.get(e, 0) + 1
    nao_orient = {}
    for (a, b), c in dirigidas.items():
        chave = (min(a, b), max(a, b))
        nao_orient[chave] = nao_orient.get(chave, 0) + c
    ruins = sorted(e for e, c in nao_orient.items() if c != 2)
    fechada = not ruins
    orientada = fechada and all(c == 1 and dirigidas.get((b, a)) == 1
                                for (a, b), c in dirigidas.items())
    return dict(fechada=fechada, orientada=orientada, arestas_ruins=ruins)


# ----------------------------------------------------------------------------- planta
def _vertices(project):
    return [(float(q['x']), float(q['y'])) for q in project['alignment']['vertices']]


def direcao(project, i):
    (x0, y0), (x1, y1) = P.extremidades_trecho(project, i)
    L = math.hypot(x1 - x0, y1 - y0)
    return (x1 - x0) / L, (y1 - y0) / L, L


def normal_aterro(d, lado):
    """Normal horizontal unitária para o lado do aterro (esquerda de d = rotação de +90°)."""
    return (-d[1], d[0]) if lado == 'left' else (d[1], -d[0])


def linha_referencia(segment):
    """x da seção que fica sobre a linha da planta: L-INT → a (face livre do fuste); L-EXT → B
    (face do aterro no pé do fuste = linha de divisa). Regra conservadora, D-22."""
    sec = segment['section']
    return sec['B'] if segment['typology'] == 'L-EXT' else sec['a']


def plano_canto(project, k):
    """Normal m (unitária, no sentido do percurso) do plano de corte no vértice k, ou None na
    ponta da polilinha aberta (corte reto, m = d do próprio trecho)."""
    al = project['alignment']
    n = len(al['vertices'])
    m = P.n_segments(al)
    if not al['closed'] and k in (0, n - 1):
        return None
    ant, seg = (k - 1) % m, k % m
    da, ds = direcao(project, ant), direcao(project, seg)
    sx, sy = da[0] + ds[0], da[1] + ds[1]
    s = math.hypot(sx, sy)
    if s < 1e-12:                      # 0°: trecho volta sobre o anterior (project.validate barra)
        raise ValueError(f'V{k}: trechos sobrepostos (ângulo de 0°); corrija a planta.')
    return sx / s, sy / s


def _secoes_iguais(sa, sb):
    """Mesma geometria de concreto (polígonos da seção) e mesma tipologia."""
    if sa['typology'] != sb['typology']:
        return False
    pa = S.poligonos_concreto(sa['section'])
    pb = S.poligonos_concreto(sb['section'])
    if pa.keys() != pb.keys():
        return False
    return all(len(pa[k]['pontos']) == len(pb[k]['pontos'])
               and all(abs(p[0] - q[0]) <= TOL and abs(p[1] - q[1]) <= TOL
                       for p, q in zip(pa[k]['pontos'], pb[k]['pontos'])) for k in pa)


def cantos(project):
    """Uma entrada por vértice da planta:
    {'vertice', 'tipo': 'ponta' | 'meia-esquadria', 'angulo' (canto 0–180°; None na ponta),
     'trechos': (anterior, seguinte) ou (único,), 'lados_opostos', 'secoes_iguais',
     'degrau' (|Δ base_level|, m), 'desnivel_topo' (|Δ cota do topo|, m), 'emenda_exata'}.
    emenda_exata = mesmo lado do aterro, seções iguais e mesma cota: a meia-esquadria fecha o
    canto sem vazio nem sobreposição. Nos demais casos vale a regra aproximada de D-22."""
    al = project['alignment']
    v = _vertices(project)
    n = len(v)
    m = P.n_segments(al)
    segs = project['segments']
    out = []
    for k in range(n):
        if not al['closed'] and k in (0, n - 1):
            out.append(dict(vertice=k, tipo='ponta', angulo=None, trechos=(0 if k == 0 else m - 1,),
                            lados_opostos=False, secoes_iguais=True, degrau=0.0,
                            desnivel_topo=0.0, emenda_exata=True))
            continue
        ia, ib = (k - 1) % m, k % m
        da, db = direcao(project, ia), direcao(project, ib)
        cos = max(-1., min(1., -(da[0] * db[0] + da[1] * db[1])))   # entre os trechos saindo de Vk
        ang = angulo_canto(math.degrees(math.acos(cos)))
        sa, sb = segs[ia], segs[ib]
        opostos = sa['fill_side'] != sb['fill_side']
        iguais = _secoes_iguais(sa, sb)
        degrau = abs(sa['base_level'] - sb['base_level'])
        topo = abs(sa['base_level'] + sa['section']['wall_height']
                   - sb['base_level'] - sb['section']['wall_height'])
        out.append(dict(vertice=k, tipo='meia-esquadria', angulo=ang, trechos=(ia, ib),
                        lados_opostos=opostos, secoes_iguais=iguais, degrau=degrau,
                        desnivel_topo=topo,
                        emenda_exata=not opostos and iguais and degrau <= TOL))
    return out


# ----------------------------------------------------------------------------- extrusão
def _recortar(poli, f, tol):
    """Sutherland–Hodgman de um polígono convexo [(x, y)] pelo semiplano f(x) >= 0 (f afim em x).
    Os pontos novos caem exatamente sobre f = 0."""
    out = []
    n = len(poli)
    for k in range(n):
        p, q = poli[k], poli[(k + 1) % n]
        fp, fq = f(p[0]), f(q[0])
        if fp >= -tol:
            out.append(p)
        if (fp > tol and fq < -tol) or (fp < -tol and fq > tol):
            s = fp / (fp - fq)
            out.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
    limpo = []
    for p in out:
        if not limpo or abs(p[0] - limpo[-1][0]) > tol or abs(p[1] - limpo[-1][1]) > tol:
            limpo.append(p)
    while len(limpo) > 1 and abs(limpo[0][0] - limpo[-1][0]) <= tol \
            and abs(limpo[0][1] - limpo[-1][1]) <= tol:
        limpo.pop()
    return limpo


def extrudar(poli, origem, d, nrm, a, z0, L, m0, m1):
    # a = x da seção sobre a linha de referência (linha_referencia)
    """Malha (vertices, faces, aparada) da peça de seção `poli` (anti-horário em (x, y))."""
    def k(m):        # t de corte por unidade de w: t = −w·(n·m)/(d·m)
        return (nrm[0] * m[0] + nrm[1] * m[1]) / (d[0] * m[0] + d[1] * m[1])
    k0 = k(m0) if m0 is not None else 0.0
    k1 = k(m1) if m1 is not None else 0.0

    def comprimento(x):
        return L - (x - a) * (k1 - k0)

    tol = 1e-12 * max(1.0, L)
    aparada = any(comprimento(x) < -tol for x, _ in poli)
    if aparada:
        poli = _recortar(poli, comprimento, tol)
        if len(poli) < 3 or abs(S.area_assinada(poli)) <= 1e-14:
            return None, None, True

    vertices, faces = [], []
    ini, fim = [], []
    for x, y in poli:
        w = x - a
        t0 = -w * k0
        t1 = t0 if comprimento(x) <= tol else L - w * k1
        z = z0 + y
        for t, lista in ((t0, ini), (t1, fim)):
            if lista is fim and t1 == t0:
                fim.append(ini[-1])         # aresta de comprimento nulo: vértice compartilhado
                continue
            vertices.append([origem[0] + t * d[0] + w * nrm[0],
                             origem[1] + t * d[1] + w * nrm[1], z])
            lista.append(len(vertices) - 1)
    # referencial local (t, w, y) com d, n, z: direto se n é a normal à ESQUERDA de d.
    # Ordem das faces no referencial (t, x, y) direto: tampa final = polígono anti-horário em
    # (x, y); tampa inicial invertida; lateral da aresta k→k+1 = [ini_k, ini_k+1, fim_k+1, fim_k]
    # (normal = aresta × e_t, à direita da aresta = para fora do polígono anti-horário).
    n = len(poli)
    brutas = [list(fim), list(reversed(ini))]
    for j in range(n):
        j1 = (j + 1) % n
        brutas.append([ini[j], ini[j1], fim[j1], fim[j]])
    for f in brutas:
        g = []
        for idx in f:
            if not g or g[-1] != idx:
                g.append(idx)
        while len(g) > 1 and g[0] == g[-1]:
            g.pop()
        if len(g) >= 3:
            faces.append(g)
    esquerda = (d[0] * nrm[1] - d[1] * nrm[0]) > 0          # d × n = +Z
    if not esquerda:                                         # espelho: inverte as faces
        faces = [list(reversed(f)) for f in faces]
    return vertices, faces, aparada


def solidos_trecho(project, i):
    """(sólidos, avisos) do trecho i — ver o cabeçalho do módulo."""
    s = project['segments'][i]
    al = project['alignment']
    nv = len(al['vertices'])
    d0, d1, L = direcao(project, i)
    d = (d0, d1)
    nrm = normal_aterro(d, s['fill_side'])
    (x0, y0), _ = P.extremidades_trecho(project, i)
    m0 = plano_canto(project, i)
    m1 = plano_canto(project, (i + 1) % nv)
    a = linha_referencia(s)
    z0 = float(s['base_level'])
    pecas = S.poligonos_concreto(s['section'])
    sol, avisos = [], []
    for nome in PECAS:
        if nome not in pecas:
            continue
        verts, faces, aparada = extrudar(pecas[nome]['pontos'], (x0, y0), d, nrm, a, z0, L, m0, m1)
        if aparada:
            avisos.append(f'{s["name"]}/{nome}: as meias-esquadrias das duas pontas se cruzam '
                          f'(trecho curto para o canto); a peça foi aparada onde o comprimento '
                          f'zeraria{" e ficou vazia" if verts is None else ""} — confira o detalhe.')
        if verts is None:
            continue
        vol = volume_poliedro(verts, faces)
        sol.append(dict(id=f'{s["name"]}/{nome}', trecho=i, nome_trecho=s['name'], peca=nome,
                        vertice=None, vertices=verts, faces=faces, volume=vol))
    # item 8.51: contrafortes, n = menor inteiro com L/n ≤ espaçamento, o primeiro a meio vão
    cf = s['section'].get('contrafortes') or {}
    if cf.get('enabled'):
        from estructo.fundacoes.cortinas.motor import contrafortes as CF
        g = CF.geometria(s)
        poli = CF.poligono(s['section'])
        if abs(poli[2][0] - poli[3][0]) <= 1e-9:
            poli = poli[:2] + poli[3:]
        for k, tk in enumerate(CF.posicoes(L, g['s'], s)):
            verts, faces, _ = extrudar(poli, (x0 + (tk - g['t'] / 2.) * d0, y0 + (tk - g['t'] / 2.) * d1), d, nrm, a, z0, g['t'], None, None)
            sol.append(dict(id=f'{s["name"]}/contraforte{k + 1}', trecho=i, nome_trecho=s['name'], peca='contraforte',
                            vertice=None, vertices=verts, faces=faces, volume=volume_poliedro(verts, faces)))
    return sol, avisos


# ----------------------------------------------------------------------------- ligação do canto
def _semiplano(poli, a, b, c, tol=1e-12):
    """Sutherland–Hodgman de um polígono convexo em planta pelo semiplano a·x + b·y + c >= 0."""
    out = []
    n = len(poli)
    for k in range(n):
        p, q = poli[k], poli[(k + 1) % n]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp >= -tol:
            out.append(p)
        if (fp > tol and fq < -tol) or (fp < -tol and fq > tol):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _faixas(segment):
    """{peça: (w_min, w_max, z_min, z_max)} — faixa em planta (distância à linha de referência,
    positiva para o aterro) e cotas de cada peça de concreto do trecho."""
    xr = linha_referencia(segment)
    z0 = float(segment['base_level'])
    out = {}
    for nome, pol in S.poligonos_concreto(segment['section']).items():
        xs = [p[0] for p in pol['pontos']]
        ys = [p[1] for p in pol['pontos']]
        out[nome] = (min(xs) - xr, max(xs) - xr, z0 + min(ys), z0 + max(ys))
    return out


def _prisma(poli, z0, z1):
    """Malha de prisma vertical de base convexa `poli` (planta) entre as cotas z0 < z1."""
    if S.area_assinada(poli) < 0:
        poli = list(reversed(poli))
    n = len(poli)
    vertices = [[x, y, z0] for x, y in poli] + [[x, y, z1] for x, y in poli]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    for k in range(n):
        k1 = (k + 1) % n
        faces.append([k, k1, n + k1, n + k])
    return vertices, faces


def _menos_intervalos(z0, z1, bloqueios):
    """[z0, z1] menos a união dos intervalos de `bloqueios` -> lista de intervalos."""
    livres = [(z0, z1)]
    for b0, b1 in bloqueios:
        novo = []
        for a0, a1 in livres:
            if b1 <= a0 + TOL or b0 >= a1 - TOL:
                novo.append((a0, a1))
                continue
            if b0 > a0 + TOL:
                novo.append((a0, b0))
            if b1 < a1 - TOL:
                novo.append((b1, a1))
        livres = novo
    return [(a0, a1) for a0, a1 in livres if a1 - a0 > TOL]


def ligacoes_canto(project, k, faixas=None, pecas=PECAS_LIGACAO, bloqueios_extra=None,
                   prefixo='ligacao_'):
    """Sólidos de concreto de ligação no vértice k (lista vazia nas pontas e nas emendas exatas).
    Genérica (item 3.4): `faixas(segment)` -> {peça: (w1, w2, z1, z2)} (padrão: as peças de
    concreto, `_faixas`); `pecas` = nomes ligados (None = os comuns aos dois trechos);
    `bloqueios_extra(segment)` -> mais faixas do outro trecho que bloqueiam cotas (ex. o concreto,
    quando se ligam as camadas de drenagem — murocalc/drenagem3d.py); `prefixo` do nome da peça.
    Regra (D-22, conservadora para o quantitativo): para cada peça de PECAS_LIGACAO presente nos
    dois trechos, a faixa em planta da peça do trecho anterior A (w_A entre w1 e w2) é prolongada
    ALÉM do plano bissetor ((P − V)·m >= 0) até encostar na faixa da mesma peça do trecho seguinte
    B: andando em d_A, w_B varia com taxa r = d_A·n_B; se r > 0 a faixa de B é alcançada em
    w_B = w1_B (fica w_B <= w1_B), se r < 0 em w_B = w2_B (fica w_B >= w2_B); r = 0 (trechos
    colineares) não tem encontro e não gera ligação. O mesmo para B, prolongado para trás (−d_B)
    antes do plano. Cada prolongamento é a interseção de 4 semiplanos (polígono convexo), extrudado
    nas cotas da peça prolongada, menos as cotas das peças do outro trecho cuja faixa cobre o
    prolongamento em planta (para não sobrepor sólidos)."""
    m = plano_canto(project, k)
    if m is None:
        return []
    nseg = P.n_segments(project['alignment'])
    ia, ib = (k - 1) % nseg, k % nseg
    V = _vertices(project)[k]
    segs = project['segments']
    faixas = faixas or _faixas
    dados = []
    for idx in (ia, ib):
        dx, dy, _ = direcao(project, idx)
        dados.append(((dx, dy), normal_aterro((dx, dy), segs[idx]['fill_side']), faixas(segs[idx])))
    (dA, nA, fA), (dB, nB, fB) = dados
    extra = {ia: bloqueios_extra(segs[ia]) if bloqueios_extra else {},
             ib: bloqueios_extra(segs[ib]) if bloqueios_extra else {}}
    if not fA or not fB:
        return []
    escala = sum(abs(x) for f in (fA, fB) for q in f.values() for x in q[:2]) + 1.

    def corta(poli, a, b, w):           # a·(x − Vx) + b·(y − Vy) + w >= 0
        return _semiplano(poli, a, b, w - a * V[0] - b * V[1]) if poli else poli

    saida = []
    nomes = sorted(set(fA) & set(fB)) if pecas is None else pecas
    for nome in nomes:
        if nome not in fA or nome not in fB:
            continue
        # (trecho prolongado, d no sentido do prolongamento, n e faixas próprios, n e faixas do
        #  outro, lado do plano: +1 além / −1 antes)
        casos = ((ia, dA, nA, fA, nB, fB, 1., ib), (ib, (-dB[0], -dB[1]), nB, fB, nA, fA, -1., ia))
        for idx, d, n, f, n2, f2, lado, outro in casos:
            w1, w2, z0, z1 = f[nome]
            v1, v2 = f2[nome][:2]
            r = d[0] * n2[0] + d[1] * n2[1]
            if abs(r) < 1e-9:
                continue
            R = 10. * escala / abs(r)          # caixa grande em torno de V
            poli = [(V[0] - R, V[1] - R), (V[0] + R, V[1] - R), (V[0] + R, V[1] + R),
                    (V[0] - R, V[1] + R)]
            poli = corta(poli, n[0], n[1], -w1)                  # w >= w1
            poli = corta(poli, -n[0], -n[1], w2)                 # w <= w2
            poli = corta(poli, lado * m[0], lado * m[1], 0.)     # do lado do plano do outro
            if r > 0:
                poli = corta(poli, -n2[0], -n2[1], v1)           # w_outro <= v1
            else:
                poli = corta(poli, n2[0], n2[1], -v2)            # w_outro >= v2
            if len(poli) < 3 or abs(S.area_assinada(poli)) <= AREA_MIN:
                continue
            ws = [(x - V[0]) * n2[0] + (y - V[1]) * n2[1] for x, y in poli]
            bloqueios = [(q[2], q[3]) for q in list(f2.values()) + list(extra[outro].values())
                         if min(q[1], max(ws)) - max(q[0], min(ws)) > 1e-9]
            seg = segs[idx]
            for c0, c1 in _menos_intervalos(z0, z1, bloqueios):
                verts, faces = _prisma(poli, c0, c1)
                saida.append(dict(id=f'V{k}/{seg["name"]}/{prefixo}{nome}', trecho=idx,
                                  nome_trecho=seg['name'], peca=f'{prefixo}{nome}', vertice=k,
                                  vertices=[list(v) for v in verts], faces=faces,
                                  volume=volume_poliedro(verts, faces)))
    return saida


def _continuidade_fuste(project, k):
    """Comprimento (m) comum às faces dos dois fustes no plano do canto k (medido ao longo do
    traço do plano em planta); <= 0 → os fustes só se tocam numa aresta ou nem isso."""
    m = plano_canto(project, k)
    nseg = P.n_segments(project['alignment'])
    u = (-m[1], m[0])                                   # direção do traço do plano em planta
    faixas = []
    for idx in ((k - 1) % nseg, k % nseg):
        seg = project['segments'][idx]
        dx, dy, _ = direcao(project, idx)
        n = normal_aterro((dx, dy), seg['fill_side'])
        c = u[0] * n[0] + u[1] * n[1]
        w1, w2 = _faixas(seg)['fuste'][:2]
        faixas.append(sorted((w1 / c, w2 / c)))
    (a0, a1), (b0, b1) = faixas
    return min(a1, b1) - max(a0, b0)


# ----------------------------------------------------------------------------- sobreposição
AREA_SOBREPOSICAO = 1e-6     # m² — abaixo disso as pegadas só se tocam (aresta/ponto)


def _fecho_convexo(pontos):
    """Fecho convexo anti-horário (cadeia monótona de A. M. Andrew, "Another efficient algorithm for
    convex hulls in two dimensions", Information Processing Letters 9(5), 1979)."""
    pts = sorted(set((float(x), float(y)) for x, y in pontos))
    if len(pts) <= 2:
        return pts

    def cruz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    inf, sup = [], []
    for p in pts:
        while len(inf) >= 2 and cruz(inf[-2], inf[-1], p) <= 0:
            inf.pop()
        inf.append(p)
    for p in reversed(pts):
        while len(sup) >= 2 and cruz(sup[-2], sup[-1], p) <= 0:
            sup.pop()
        sup.append(p)
    return inf[:-1] + sup[:-1]


def pegada(solido):
    """Pegada em planta de um sólido CONVEXO (todas as peças de concreto o são: extrusões de
    polígonos convexos cortadas por planos e prismas verticais de base convexa) = fecho convexo da
    projeção (X, Y) dos vértices; polígono anti-horário."""
    return _fecho_convexo((v[0], v[1]) for v in solido['vertices'])


def area_intersecao_convexos(p, q):
    """Área da interseção de dois polígonos convexos em planta (Sutherland–Hodgman de p pelos
    semiplanos das arestas de q, anti-horário; área pela fórmula do laço)."""
    if len(p) < 3 or len(q) < 3:
        return 0.0
    if S.area_assinada(q) < 0:
        q = list(reversed(q))
    poli = list(p)
    n = len(q)
    for k in range(n):
        (x0, y0), (x1, y1) = q[k], q[(k + 1) % n]
        a, b = -(y1 - y0), x1 - x0                 # à esquerda da aresta = dentro de q
        poli = _semiplano(poli, a, b, -(a * x0 + b * y0))
        if len(poli) < 3:
            return 0.0
    return abs(S.area_assinada(poli))


def trechos_vizinhos(n_trechos, fechada, i, j):
    """Trechos i e j compartilham um vértice (na fechada, o último e o primeiro também)."""
    if i == j:
        return True
    d = abs(i - j)
    return d == 1 or (fechada and d == n_trechos - 1)


def sobreposicoes(project, solidos):
    """Pares de trechos NÃO vizinhos cujas peças de concreto se sobrepõem EM PLANTA (pendência do
    D-22, regra em D-27: aviso, não erro). Os vizinhos não entram: o plano bissetor separa os
    sólidos e as ligações de canto descontam as cotas do vizinho (D-22).
    -> [{'trechos': (i, j), 'nomes': (nome_i, nome_j), 'area': maior área (m²),
         'pecas': [(id_i, id_j, área), ...]}], ordenada por (i, j)."""
    nseg = len(project['segments'])
    fechada = project['alignment']['closed']
    itens = []
    for s in solidos:
        peg = pegada(s)
        if len(peg) < 3:
            continue
        xs, ys = [p[0] for p in peg], [p[1] for p in peg]
        itens.append((min(xs), max(xs), min(ys), max(ys), s, peg))
    itens.sort(key=lambda t: t[0])
    pares = {}
    for k, (x0, x1, y0, y1, sa, pa) in enumerate(itens):       # varredura pelo x mínimo
        for xb0, xb1, yb0, yb1, sb, pb in itens[k + 1:]:
            if xb0 > x1:
                break
            if yb0 > y1 or yb1 < y0:
                continue
            i, j = sa['trecho'], sb['trecho']
            if trechos_vizinhos(nseg, fechada, i, j):
                continue
            area = area_intersecao_convexos(pa, pb)
            if area <= AREA_SOBREPOSICAO:
                continue
            if i > j:
                i, j, sa, sb = j, i, sb, sa
            pares.setdefault((i, j), []).append((sa['id'], sb['id'], area))
    segs = project['segments']
    return [dict(trechos=(i, j), nomes=(segs[i]['name'], segs[j]['name']),
                 area=max(q[2] for q in pecas), pecas=sorted(pecas))
            for (i, j), pecas in sorted(pares.items())]


def texto_sobreposicao(s):
    a = f'{s["area"]:.2f}'.replace('.', ',')
    return (f'{s["nomes"][0]} e {s["nomes"][1]} (trechos não vizinhos) se sobrepõem em planta '
            f'({a} m² na maior sobreposição de peças) — o concreto ocupa o mesmo lugar duas vezes e '
            f'o volume não é descontado; corrija a planta ou a seção (D-27).')


def geometria_projeto(project):
    """Geometria 3D do projeto (validado por project.validate; a entrada não é alterada):
    {'solidos': [...] (peças dos trechos e ligações dos cantos), 'cantos': [...] (ver `cantos`,
     com 'volume_ligacao' e 'continuidade_fuste'),
     'volumes': [{'nome', 'base', 'fuste', 'dente', 'ligacao', 'total'}, ...] por trecho (m³;
     a ligação de um canto conta no trecho cuja peça foi prolongada),
     'volume_total': m³, 'sobreposicoes': [...] (ver `sobreposicoes`, D-27),
     'avisos': [texto, ...]}."""
    solidos, avisos = [], []
    for i in range(len(project['segments'])):
        sol, av = solidos_trecho(project, i)
        solidos += sol
        avisos += av
    cs = cantos(project)
    for c in cs:
        c['volume_ligacao'] = 0.0
        c['continuidade_fuste'] = None
        if c['tipo'] != 'meia-esquadria':
            continue
        lig = ligacoes_canto(project, c['vertice'])
        solidos += lig
        c['volume_ligacao'] = sum(q['volume'] for q in lig)
        c['continuidade_fuste'] = _continuidade_fuste(project, c['vertice'])
        if c['emenda_exata']:
            continue
        ia, ib = c['trechos']
        na, nb = project['segments'][ia]['name'], project['segments'][ib]['name']
        if c['volume_ligacao'] > 0:
            v = f'{c["volume_ligacao"]:.3f}'.replace('.', ',')
            avisos.append(f'V{c["vertice"]}: concreto de ligação do canto entre {na} e {nb} '
                          f'({v} m³) incluído no volume (hipótese conservadora, D-22).')
        if c['lados_opostos']:
            avisos.append(f'V{c["vertice"]}: {na} e {nb} com aterro em lados opostos — confira o '
                          f'detalhe do canto (D-22).')
        if c['continuidade_fuste'] <= TOL:
            avisos.append(f'V{c["vertice"]}: as faces dos fustes de {na} e {nb} não se encontram '
                          f'no plano do canto (só se tocam numa aresta) — continuidade estrutural '
                          f'só pelo concreto de ligação; detalhe a definir pelo engenheiro (D-22).')
        if c['degrau'] > TOL:
            dz = f'{c["degrau"]:.2f}'.replace('.', ',')
            avisos.append(f'V{c["vertice"]}: degrau de fundação de {dz} m entre {na} e {nb} — '
                          f'degrau vertical no plano do canto, sem concreto extra (D-22).')
    volumes = []
    for i, s in enumerate(project['segments']):
        vol = {p: 0.0 for p in PECAS}
        vol['ligacao'] = 0.0
        vol['contraforte'] = 0.0
        for q in solidos:
            if q['trecho'] == i:
                vol['ligacao' if q['vertice'] is not None else q['peca']] += q['volume']
        vol['total'] = sum(vol[p] for p in PECAS) + vol['ligacao'] + vol['contraforte']
        vol['nome'] = s['name']
        volumes.append(vol)
    sob = sobreposicoes(project, solidos)
    avisos += [texto_sobreposicao(q) for q in sob]
    return dict(solidos=solidos, cantos=cs, volumes=volumes,
                volume_total=sum(v['total'] for v in volumes), sobreposicoes=sob, avisos=avisos)


# ----------------------------------------------------------------------------- estacas (6.3d)
LADOS_ESTACA = 24      # lados do prisma que representa o cilindro da estaca na malha


def raio_equivalente(r, n=LADOS_ESTACA):
    """Raio circunscrito R do polígono regular de n lados com a MESMA área do círculo de raio r:
    área do polígono = n/2 · R² · sen(2π/n) = π·r² → R = r·√(2π / (n·sen(2π/n))). Assim o volume
    da malha (prisma) é exatamente π·r²·L, o do quantitativo (D-59). Com n = 24, R = 1,00575·r
    (a malha passa 2,3 mm do círculo numa estaca Ø0,40 — só visual)."""
    return r * math.sqrt(2. * math.pi / (n * math.sin(2. * math.pi / n)))


def _cilindro(cx, cy, z0, z1, r, n=LADOS_ESTACA):
    """Malha (vertices, faces) do prisma vertical de n lados, área da seção = π·r² (raio
    equivalente), entre as cotas z0 < z1; faces orientadas para fora (`_prisma`)."""
    R = raio_equivalente(r, n)
    poli = [(cx + R * math.cos(2. * math.pi * k / n), cy + R * math.sin(2. * math.pi * k / n))
            for k in range(n)]
    return _prisma(poli, z0, z1)


def estacas_projeto3d(project, trechos=None, estacas=None):
    """Estacas dos trechos em estacas (item 6.3d), fonte ÚNICA para a vista 3D e o IFC (IfcPile).

    As estações NÃO são recalculadas: vêm de `detalhamento.resumo_estacas` — o `det['estacas']` do
    detalhamento (`trechos` = lista de `detalhamento.trecho_do_projeto`, se já calculada) ou, sem
    ela, a mesma função com as mesmas entradas de `trecho_do_projeto` (`estacas_projeto` e o trecho
    com o espaçamento real). Cada estaca da linha x (frente/tardoz) na estação t (m, a partir do
    vértice inicial) fica, pela transformação do cabeçalho (D-22), em
        (X, Y) = Vi + t·d + (x − x_ref)·n,
    do topo na face inferior do bloco (Z = base_level) à ponta (Z = base_level − comprimento)
    — sem embutimento no bloco (D-59). Volume = π·Ø²/4·comprimento (o do quantitativo, item 6.3b).
    Devolve {'estacas': [{id ('T1/EF1', 'T1/ET1', ...), trecho, nome_trecho, peca 'estaca', vertice
    None, linha ('frente' | 'tardoz'), indice (1..n na linha), t, x, centro [X, Y], z_topo, z_ponta,
    diametro, comprimento, volume, vertices, faces (prisma de LADOS_ESTACA lados com a área do
    círculo)}], 'volumes': {trecho: m³}, 'numero': {trecho: n}, 'volume_total', 'avisos'}.
    Trechos em fundação direta não geram nada."""
    from estructo.fundacoes.cortinas.motor import detalhamento as DT     # detalhamento importa este módulo (import tardio)
    segs = project['segments']
    out, vols, nums, avisos = [], {}, {}, []
    if not any((s.get('foundation') or {}).get('type') == 'piles' for s in segs):
        return dict(estacas=out, volumes=vols, numero=nums, volume_total=0., avisos=avisos)
    if trechos is None:
        estacas = estacas if estacas is not None else DT.estacas_projeto(project)
    for i, s in enumerate(segs):
        if (s.get('foundation') or {}).get('type') != 'piles':
            continue
        if trechos is not None:
            det = trechos[i]
            res = det.get('estacas') if det is not None else None
        elif estacas[i] is None:
            res = None
        else:
            res = DT.resumo_estacas(DT.segmento_com_espacamento_real(s, estacas[i]),
                                    P.comprimento_trecho(project, i), estacas[i])
        if res is None:
            avisos.append(f'{s["name"]}: estacas não desenhadas (geometria das estacas inválida).')
            continue
        comp = res['comprimento']
        if comp is None or not comp > 0:
            avisos.append(f'{s["name"]}: estacas não desenhadas no 3D/IFC — comprimento da estaca '
                          'não informado (foundation.piles.length; D-57).')
            continue
        dx, dy, _ = direcao(project, i)
        nrm = normal_aterro((dx, dy), s['fill_side'])
        (x0, y0), _ = P.extremidades_trecho(project, i)
        xr = linha_referencia(s)
        z_topo = float(s['base_level'])
        z_ponta = z_topo - float(comp)
        D = float(res['diametro'])
        vol1 = math.pi * D ** 2 / 4. * float(comp)
        for linha, sigla in (('frente', 'F'), ('tardoz', 'T')):
            r = res[linha]
            w = float(r['x']) - xr
            for k, t in enumerate(r['ts'], start=1):
                cx, cy = x0 + t * dx + w * nrm[0], y0 + t * dy + w * nrm[1]
                verts, faces = _cilindro(cx, cy, z_ponta, z_topo, D / 2.)
                out.append(dict(id=f'{s["name"]}/E{sigla}{k}', trecho=i, nome_trecho=s['name'],
                                peca='estaca', vertice=None, linha=linha, indice=k, t=float(t),
                                x=float(r['x']), centro=[cx, cy], z_topo=z_topo, z_ponta=z_ponta,
                                diametro=D, comprimento=float(comp), volume=vol1,
                                vertices=[list(v) for v in verts], faces=faces))
                vols[i] = vols.get(i, 0.) + vol1
                nums[i] = nums.get(i, 0) + 1
    return dict(estacas=out, volumes=vols, numero=nums, volume_total=sum(vols.values()),
                avisos=avisos)


def para_json(geo):
    """Cópia serializável em JSON (para o componente three.js e para o IFC), com os triângulos."""
    sol = [dict(id=s['id'], trecho=s['trecho'], nome_trecho=s['nome_trecho'], peca=s['peca'],
                vertice=s['vertice'], vertices=[[float(c) for c in v] for v in s['vertices']],
                faces=[list(map(int, f)) for f in s['faces']],
                triangulos=triangular(s['faces']), volume=float(s['volume']))
           for s in geo['solidos']]
    cs = [dict(c, trechos=list(c['trechos'])) for c in geo['cantos']]
    sob = [dict(trechos=list(q['trechos']), nomes=list(q['nomes']), area=float(q['area']),
                pecas=[[a, b, float(c)] for a, b, c in q['pecas']])
           for q in geo.get('sobreposicoes', [])]
    return dict(solidos=sol, cantos=cs, volumes=[dict(v) for v in geo['volumes']],
                volume_total=float(geo['volume_total']), sobreposicoes=sob,
                avisos=list(geo['avisos']))


# nomes antigos (privados) mantidos por compatibilidade — itens 3.2/3.3 usavam estes
_direcao = direcao
_normal_aterro = normal_aterro
_plano_canto = plano_canto
_extrudar = extrudar
