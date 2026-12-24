"""Viga sobre molas COM APOIOS — fases da cortina travadas por laje, estronca ou tirante (item 8.37b;
P2.2 e P2.6 da especificação MELHORIAS_CORTINAS; D-143 q.5, D-153). Cálculo puro, sem Streamlit.
Unidades: kN, m, kPa; EI em kN·m²; rigidez dos apoios em kN/m (por estaca) — no modelo do projeto,
kN/m por metro de cortina × a largura tributária da estaca armada.

Convenções (as de `deslocamento`, item 8.17/8.35): z para baixo a partir do topo do terreno contido
(z = 0 = topo da viga de coroamento); y > 0 = deslocamento para a escavação; p > 0 empurra para a
escavação; EI·y'' = M (M > 0 traciona a face do lado CONTIDO — no balanço e sobre os apoios; no vão
entre apoios empurrado para a escavação, M < 0); V = dM/dz.

Modelo (P2.6: "viga sobre molas, reaproveitar o Winkler existente, com apoios nas cotas e molas de
solo abaixo do fundo da fase"):
- estaca = viga de Euler-Bernoulli de 0 ao pé, pontas livres (M = V = 0 nas pontas, condições
  naturais), EI da estaca armada (`deslocamento.rigidez_estaca`, D-77/D-99) ;
- MDF consistente com a energia (o de `deslocamento.viga_winkler`) em malha UNIFORME POR TRECHOS com
  os apoios nos nós: U = Σ ½·EI·κ_i²·w_i + Σ ½·k_i·y_i² + Σ ½·K_a·y_a² − Σ f_i·y_i, com a curvatura
  de três pontos em malha não uniforme κ_i = 2·[(y_{i+1} − y_i)/h_d − (y_i − y_{i−1})/h_e]/(h_e + h_d)
  e peso w_i = (h_e + h_d)/2 (em malha uniforme é exatamente a matriz 1, −4, 6, −4, 1 do 8.17);
  k_i = ∫k·N_i e f_i = ∫p·N_i exatos (`deslocamento._nodal`, funções-chapéu) — erro O(h²);
- molas do solo k(z) por camada (`deslocamento._diag_molas`: nh/kh informado, correlações do 8.35,
  D-147) só abaixo do fundo de cálculo, elastoplásticas com patamar r ≤ σp,e − σ0,e para a escavação
  (passivo pleno menos a pressão inicial em repouso do lado escavado; o lado contido mantém a pressão
  da fase, sem alívio — HIPÓTESE CONSERVADORA) — a mesma iteração de conjunto ativo do método (b);
  critério `molas_apoios` 'lineares' = sem patamar (como o MOOV; decidido pelo engenheiro em 2026-10-28);
- apoios (P2.2): laje RÍGIDA (y = 0 no nó: linha e coluna eliminadas da matriz — reação pelo resíduo
  R = f − K·y), laje com rigidez axial, estronca = mola K, tirante = mola K com PRÉ-CARGA P0 aplicada
  como força puxando a parede para o lado contido (−P0 no nó): força no tirante T = P0 + K·y
  (Hachich et al., *Fundações: teoria e prática*, cap. 13; CIRIA C580, 5.4 — modelos de "beam on
  springs" com apoios elásticos e pré-esforço);
- reação de cada apoio R > 0 = apoio comprimido pela parede (laje, estronca) ou tirante tracionado;
- carga (`deslocamento.carga_e_molas`): pressão do lado contido da fase (ativo / repouso K0 =
  1 − sen φ' / intermediário, coesão da fase — item 8.37a) acima do fundo de cálculo; ABAIXO dele as
  PRESSÕES INICIAIS dos dois lados, pressão da fase no lado contido − K0·σ'v,e do lado escavado (K0
  de Jaky, solo normalmente adensado — HIPÓTESE CONSERVADORA; parcela negativa desprezada); + água
  líquida u_c − u_e em toda a estaca; por estaca armada (larguras do item 8.6).

Análise incremental por etapas (item 8.37c; P2.7; D-153): `viga_etapas` / `analise_etapas` — as
fases na ordem da lista, cada uma com a carga total e os apoios instalados no deslocamento já
existente (laje rígida y = y_inst; mola/tirante R = P0 + K·(y − y_inst)); Ou, *Deep Excavation*,
2006, cap. 7. `analise_fase(..., etapa=…)` usa o resultado da cadeia no lugar da análise do repouso.

Verificações da fase (D-153, 8.37b):
- ELU: Mk = máx|M|, Vk = máx|V| com as cargas características; Md = γf·Mk, Vd = γf·Vk (NBR 8681:2003;
  NBR 6118:2026, Tab. 11.1; γf da fase);
- mobilização do passivo abaixo do fundo (D-153: a ficha NÃO é recalculada por
  equilíbrio-limite com apoios — o pé é o da envoltória das outras fases ou o do trecho): FS =
  E_p,disp/E_p,mob ≥ Fp dos Critérios, E_p,disp = ∫(σp,e − σ0,e) (o patamar) e E_p,mob = Σ das
  reações positivas das molas (EAB, *Empfehlungen des Arbeitskreises Baugruben*, EB 14 / DIN 4085:
  resistência passiva mobilizada ≤ disponível/γ); sem equilíbrio (mecanismo) → Não atende;
- deslocamento (P5.5): só da viga com apoios (o método (a) não se aplica), combinação frequente
  (q·ψ1), δ = máx|y| da estaca (não só o topo: com o topo travado o máximo fica no vão).
"""
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import LinAlgError, solveh_banded

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import memo as MM
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
TOL = 1e-9
R_TRACAO_DESPREZIVEL = 0.5      # kN por estaca: abaixo disso a tração da laje/estronca é resíduo numérico (13/11/2026)
ELEMENTO = 'estaca'
NOME_PASSIVO = 'Mobilização do passivo (viga sobre molas com apoios)'
# fases com apoios: δ = máx|y| ao longo da estaca, não só o topo (revisão 1 do 8.37b)
VERIFICACAO_DESLOCAMENTO = 'Deslocamento máximo da estaca (estimativa)'
ROTULO_DESLOCAMENTO = 'Deslocamento máximo da estaca'      # indicador da tela e título da memória
FONTE_DESLOCAMENTO = ('viga sobre molas com apoios por diferenças finitas (Hetényi, 1946; molas de '
                      'Winkler por camada, D-147), combinação frequente, δ = máx|y| ao longo da estaca '
                      '(MELHORIAS_CORTINAS P2.6 e P5.5; D-153); status: aviso até 3× o limite, Não '
                      'atende acima (D-147)')
FONTE = ('MELHORIAS_CORTINAS P2.2/P2.6 (item 8.37b; D-153): viga sobre molas com apoios por '
         'diferenças finitas (Hetényi, 1946; molas de Winkler por camada, D-147); passivo mobilizado ≤ '
         'disponível/Fp (EAB EB 14; DIN 4085)')
TIPOS_APOIO = ('laje', 'estronca', 'tirante')
DESCRICAO_CASO = 'viga sobre molas com apoios (passivo pleno nas molas, Fp = 1)'


def tipo_txt(tipo):
    """Nome do tipo de apoio nos textos (item 8.94: a mola automática da viga de coroamento)."""
    return 'viga de coroamento (mola)' if tipo == 'viga_coroamento' else str(tipo)


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ============================================================================= malha
def malha(L, pontos=(), h_alvo=DS.H_ALVO, n_min=DS.N_MIN, n_max=DS.N_MAX, n=None):
    """Nós do MDF de 0 a L, uniforme por trechos, com os `pontos` (apoios) como nós. Passo de
    referência h = L/n_tot (n_tot como em `viga_winkler`: ~1 cm, entre n_min e n_max elementos, ou
    `n`); pontos a menos de h/2 de outro corte (ou das pontas) são juntados a ele — o apoio fica no
    nó mais próximo (erro de posição ≤ h/2). Devolve (zs, {ponto: índice do nó})."""
    n_tot = int(n) if n is not None else int(min(max(math.ceil(L / h_alvo), n_min), n_max))
    if n_tot < 4:
        raise ValueError('Malha do MDF: ao menos 4 elementos.')
    h = L / n_tot
    cortes = [0., float(L)]
    for z in sorted({float(z) for z in pontos}):
        if not -TOL <= z <= L + TOL:
            raise ValueError(f'Apoio em z = {z:.3f} m fora da estaca (0 a {L:.3f} m).')
        if min(abs(z - c) for c in cortes) >= h / 2.:
            cortes.append(z)
    cortes.sort()
    if len(cortes) == 2:                       # sem pontos internos: a malha uniforme do 8.17
        zs = np.linspace(0., L, n_tot + 1)
    else:
        partes = [np.array([0.])]
        for a, b in zip(cortes, cortes[1:]):
            m = max(2, int(round((b - a) / h)))
            partes.append(np.linspace(a, b, m + 1)[1:])
        zs = np.concatenate(partes)
    idx = {float(z): int(np.argmin(np.abs(zs - float(z)))) for z in pontos}
    return zs, idx


def _matriz_viga(zs, EI):
    """Matriz de rigidez da viga (energia ½·EI·Σκ_i²·w_i) em banda simétrica superior (3 × N):
    ab[2] = diagonal, ab[1, j] = A[j−1, j], ab[0, j] = A[j−2, j]."""
    N = len(zs)
    hl = zs[1:-1] - zs[:-2]
    hr = zs[2:] - zs[1:-1]
    a0 = 2. / (hl * (hl + hr))
    a1 = -2. / (hl * hr)
    a2 = 2. / (hr * (hl + hr))
    c = EI * (hl + hr) / 2.
    i = np.arange(1, N - 1)
    ab = np.zeros((3, N))
    np.add.at(ab[2], i - 1, c * a0 * a0)
    np.add.at(ab[2], i, c * a1 * a1)
    np.add.at(ab[2], i + 1, c * a2 * a2)
    np.add.at(ab[1], i, c * a0 * a1)
    np.add.at(ab[1], i + 1, c * a1 * a2)
    np.add.at(ab[0], i + 1, c * a0 * a2)
    return ab, (a0, a1, a2)


def _mult_banda(ab, y):
    """A·y com A simétrica em banda superior (3 linhas)."""
    r = ab[2] * y
    r[:-1] += ab[1, 1:] * y[1:]
    r[1:] += ab[1, 1:] * y[:-1]
    r[:-2] += ab[0, 2:] * y[2:]
    r[2:] += ab[0, 2:] * y[:-2]
    return r


DESLOC_MECANISMO_ESGOTADO = 1. / 100.
DESLOC_MECANISMO = 1. / 25.         # fração de L: acima disso, sem equilíbrio de fato (não normativo; o limite de serviço é muito menor)


ITER_ATIVO = 2000      # molas dos dois lados: conjunto ativo; além disso, `_newton_convexo`
PARTIDA_NEWTON = True  # no primeiro ciclo do conjunto ativo, parte do Newton; False: só a regra do menor índice (referência de `tests/test_desempenho_cortina.py`)


def _newton_convexo(base, rig, yfix, y0, f, solo, tirantes, itmax=400, tol=1e-5):
    """Newton com busca exata (item 8.47k). K·y + solo(y) + Σ máx(P0 + K_t·(y − y_inst), 0) = f, com K simétrica positiva e `solo` monótona, é o gradiente de uma função convexa, quadrática por partes: a solução é única se existir, e a derivada direcional é monótona ao longo da direção, o que dá a busca exata (Li & Swetits, 1993, Newton para quadrática por partes).
    `solo(y)` devolve (força por nó, tangente por nó). A tangente pode ser singular num passo, com tudo no patamar, sem que falte equilíbrio: só então a direção leva uma regularização pequena; a falta de equilíbrio aparece como deslocamento sem limite. Devolve y, ou None."""
    N = len(y0)
    y = y0.copy()
    y[rig] = yfix[rig]
    livre = np.ones(N, dtype=bool)
    livre[rig] = False

    def residuo(v):
        g, tg = solo(v)
        g, tg = g.copy(), tg.copy()
        for a in tirantes:
            if a.get('travando'):
                g[a['no']] += float(a.get('pre_carga') or 0.)
                continue
            r_ = float(a.get('pre_carga') or 0.) + float(a['rigidez']) * (v[a['no']] - a['y_inst'])
            if r_ > 0.:
                g[a['no']] += r_
                tg[a['no']] += float(a['rigidez'])
        R = _mult_banda(base, v) + g - f
        R[rig] = 0.
        return R, tg

    for _ in range(itmax):
        R, tg = residuo(y)
        # o arredondamento da matriz: estaca rígida tem diagonal da ordem de 1e12 e deixa um resíduo que não cai
        if np.max(np.abs(R)) <= max(tol, min(1e-3, 1e-15 * float(np.max(base[2])) * float(np.max(np.abs(y))))):
            return y
        d = None
        for reg in (0., 1e-9 * float(np.max(base[2]))):
            ab = base.copy()
            ab[2] += tg + reg
            rhs = -R
            for r in rig:
                ab[2, r] = 1.
                ab[1, r] = 0.
                ab[0, r] = 0.
                if r + 1 < N:
                    ab[1, r + 1] = 0.
                if r + 2 < N:
                    ab[0, r + 2] = 0.
                rhs[r] = 0.
            try:
                d = solveh_banded(ab, rhs)
            except (LinAlgError, ValueError):
                d = None
            if d is not None and np.all(np.isfinite(d)) and np.max(np.abs(d)) < 1e6:
                break
            d = None
        if d is None:
            return None
        dir_ = lambda t: float(np.dot(d[livre], residuo(y + t * d)[0][livre]))
        t = 1.
        if dir_(1.) > 0.:
            a_, b_ = 0., 1.
            for _b in range(60):
                t = (a_ + b_) / 2.
                if dir_(t) > 0.:
                    b_ = t
                else:
                    a_ = t
            t = max(a_, 1e-12)
        y = y + t * d
        if np.max(np.abs(y)) > 1e3:      # nenhuma solução dentro do que uma estaca desloca
            return None
    return None


def viga_molas_apoios(L, EI, p, k, apoios=(), r_lim_pos=None, r_lim_neg=None, n=None,
                      pontos_malha=(), lados=None, memoria=None):
    """Viga de 0 a L (z para baixo), pontas livres, sobre molas k(z) (Diagrama, kN/m² por metro de
    estaca) com a carga p(z) (Diagrama, kN/m) e os `apoios` [{z, rigidez (kN/m; None = rígido),
    pre_carga (kN, tirante; puxa para o lado contido), tipo, y_inst, ...}]. Reação das molas do solo
    limitada por r_lim_pos (para y > 0) e r_lim_neg (para y < 0) (Diagramas ≥ 0; None = sem limite),
    iteração de conjunto ativo como `deslocamento.viga_winkler`.
    Item 8.37c (análise por etapas, P2.7): `y_inst` (m, padrão 0) = deslocamento da estaca no ponto
    do apoio quando ele foi instalado — o apoio só reage ao deslocamento POSTERIOR: laje rígida
    impõe y = y_inst (Δy = 0 a partir da instalação); mola/tirante R = P0 + K·(y − y_inst) (Ou,
    *Deep Excavation*, 2006, cap. 7: apoio instalado com o deslocamento já existente; o tirante é
    travado com a pré-carga P0 na posição de instalação). `pontos_malha` = cotas extras que também
    viram nós (a malha comum de todas as etapas — `viga_etapas`).
    Devolve {z, y, M, z_V, V (por elemento), Mk, z_Mmax, Vk, z_Vmax, apoios [dict do apoio + no,
    z_no, R], reacao_solo (Σ reações das molas, + para o lado contido), carga_total (∫p), mob_pos
    (Σ reações positivas abaixo das molas), disp_pos (Σ limites positivos), convergiu, mecanismo,
    iteracoes, plastificados, mensagem, n, h}."""
    if not L > 0 or not EI > 0:
        raise ValueError('L e EI devem ser > 0.')
    aps = [dict(a) for a in apoios]
    for a in aps:
        if a.get('rigidez') is not None and not a['rigidez'] > 0:
            raise ValueError('Rigidez do apoio deve ser > 0 (None = rígido).')
        if (a.get('pre_carga') or 0.) < 0:
            raise ValueError('Pré-carga do tirante deve ser >= 0.')
    zs, idx = malha(L, [a['z'] for a in aps] + [float(z) for z in pontos_malha], n=n)
    N = len(zs)
    f = DS._nodal(DS._janela(p, 0., L), zs)
    ks = np.maximum(DS._nodal(DS._janela(k, 0., L), zs), 0.)
    rp = np.full(N, np.inf) if r_lim_pos is None else np.maximum(
        DS._nodal(DS._janela(r_lim_pos, 0., L), zs), 0.)
    rn = np.full(N, np.inf) if r_lim_neg is None else np.maximum(
        DS._nodal(DS._janela(r_lim_neg, 0., L), zs), 0.)
    # D-180, opção: molas dos dois lados, a partir do repouso (Becci & Nova, 1987; CIRIA C580, 5.4): contido σc = σ0c − kc·y, entre ativo e passivo; escavado σe = σ0e + ke·y, entre ativo e passivo. `p` é só a água líquida. Com `memoria` (a etapa anterior), a reta parte do estado em que ela terminou: a deformação plástica fica, e a descarga é elástica
    if lados is not None:
        nod = {c_: np.maximum(DS._nodal(DS._janela(lados[c_], 0., L), zs), 0.) for c_ in ('sc0', 'sca', 'scp', 'kc', 'se0', 'sea', 'sep', 'ke')}
        se0_rep = nod['se0'].copy()          # repouso desta etapa, para o alívio da próxima (D-191)
        if memoria is not None:
            nod['sc0'] = memoria['sc'] + nod['kc'] * memoria['y']
            se_mem = memoria['se']
            # D-191 (opção de Critérios `alivio_escavado`, desligada por padrão até a decisão sobre o M7): ao aprofundar a escavação, a
            # pressão guardada do lado escavado perde o alívio do solo retirado, K0·Δσ'v = repouso da etapa anterior − repouso desta. Comportamento do
            # GEO5 medido nas tabelas por nó do memorial do Caso GEO5-A (docs/validacao-geo5/Caso-GEO5-A.md, PROGRESSO de 03/11/2026)
            if lados.get('alivio') and memoria.get('se0') is not None and len(memoria['se0']) == len(se_mem):
                se_mem = np.maximum(se_mem - np.maximum(memoria['se0'] - se0_rep, 0.), 0.)
            # escavação: o que estava no lado escavado não passa do novo passivo; acima do fundo, nada
            nod['se0'] = np.where(nod['ke'] > 0, np.minimum(se_mem, nod['sep']) - nod['ke'] * memoria['y'], 0.)
        lim_lados = bool(lados.get('patamar', True))
        ec, ee = np.zeros(N, dtype=int), np.zeros(N, dtype=int)
        nod['scp'] = np.maximum(nod['scp'], nod['sca'])
        nod['sep'] = np.maximum(nod['sep'], nod['sea'])
    nivel = 0        # 0: troca todos os nós de estado; ao ciclar, 1: o primeiro trecho; 2: o primeiro nó
    base, (a0, a1, a2) = _matriz_viga(zs, EI)
    rig, Kp = [], np.zeros(N)
    yfix = np.zeros(N)                     # deslocamentos impostos nos apoios rígidos (y_inst)
    tirantes = []                          # item 8.47b: só tração, K e P0 entram a cada iteração
    for a in aps:
        a['no'] = idx[float(a['z'])]
        a['z_no'] = float(zs[a['no']])
        a['y_inst'] = float(a.get('y_inst') or 0.)
        if a.get('rigidez') is None:
            if a['no'] not in rig:
                yfix[a['no']] = a['y_inst']
            rig.append(a['no'])
        elif a.get('tipo') == 'tirante':
            tirantes.append(a)
        else:
            # força do apoio sobre a estaca: −[P0 + K·(y − y_inst)] → K na diagonal e K·y_inst − P0
            Kp[a['no']] += float(a['rigidez'])
            f[a['no']] += float(a['rigidez']) * a['y_inst'] - float(a.get('pre_carga') or 0.)
    rig = sorted(set(rig))
    impostos = bool(np.any(yfix))
    base[2] += Kp
    estado = np.zeros(N, dtype=int)
    y = np.zeros(N)
    convergiu = mecanismo = False
    it = 0
    vistos = set()
    msg = ''
    frouxos = np.zeros(len(tirantes), dtype=bool)
    newton_na_partida = PARTIDA_NEWTON and lados is not None and lim_lados

    def solo_newton():
        """`solo` de `_newton_convexo` para esta viga."""
        if lados is None:
            def solo_(v):
                fe_ = ks * v
                return np.clip(fe_, -rn, rp), np.where((fe_ > rp) | (fe_ < -rn), 0., ks)
            return solo_
        la_, lp_ = (nod['sca'], nod['scp']) if lim_lados else (np.full(N, -np.inf), np.full(N, np.inf))
        ea_, ep_ = (nod['sea'], nod['sep']) if lim_lados else (np.full(N, -np.inf), np.full(N, np.inf))

        def solo_(v):
            sc_, se_ = nod['sc0'] - nod['kc'] * v, nod['se0'] + nod['ke'] * v
            return np.clip(se_, ea_, ep_) - np.clip(sc_, la_, lp_), np.where((sc_ < la_) | (sc_ > lp_), 0., nod['kc']) + np.where((se_ < ea_) | (se_ > ep_), 0., nod['ke'])
        return solo_

    def termos_tirantes():
        """Rigidez na diagonal e força no nó dos tirantes ativos: −[P0 + K·(y − y_inst)] (item 8.47b)."""
        kt, ft = np.zeros(N), np.zeros(N)
        for j, a in enumerate(tirantes):
            if a.get('travando'):      # D-173: protensão: só a força P0, sem K, até travar
                ft[a['no']] -= float(a.get('pre_carga') or 0.)
            elif not frouxos[j]:
                kt[a['no']] += float(a['rigidez'])
                ft[a['no']] += float(a['rigidez']) * a['y_inst'] - float(a.get('pre_carga') or 0.)
        return kt, ft

    for it in range(1, (DS.ITER_MAX if lados is None else ITER_ATIVO) + 1):
        el = (estado == 0) & (ks > 0) if lados is None else ((ec == 0) & (nod['kc'] > 0)) | ((ee == 0) & (nod['ke'] > 0))
        n_ap = len({a['no'] for j, a in enumerate(tirantes) if not frouxos[j] and not a.get('travando')} | {a['no'] for a in aps if a.get('tipo') != 'tirante' or a.get('rigidez') is None})
        if np.count_nonzero(el) + n_ap < 2:      # estado do caminho, não prova de falta de equilíbrio: o Newton decide
            break
        kt, ft = termos_tirantes()
        ab = base.copy()
        if lados is None:
            ab[2] += np.where(estado == 0, ks, 0.) + kt
            ff = f + ft - np.where(estado == 1, rp, 0.) + np.where(estado == -1, rn, 0.)
        else:
            ab[2] += np.where(ec == 0, nod['kc'], 0.) + np.where(ee == 0, nod['ke'], 0.) + kt
            ff = f + ft + np.where(ec == 0, nod['sc0'], np.where(ec == 1, nod['sca'], nod['scp'])) - np.where(ee == 0, nod['se0'], np.where(ee == 1, nod['sep'], nod['sea']))
        if impostos:                       # y_r = y_inst ≠ 0: a coluna vai para o segundo membro
            ff = ff - _mult_banda(ab, yfix)
        for r in rig:                      # y_r = y_inst: linha e coluna eliminadas
            ab[2, r] = 1.
            ab[1, r] = 0.
            ab[0, r] = 0.
            if r + 1 < N:
                ab[1, r + 1] = 0.
            if r + 2 < N:
                ab[0, r + 2] = 0.
            ff[r] = yfix[r]
        try:
            y = solveh_banded(ab, ff)
        except (LinAlgError, ValueError):
            y = np.zeros(N)
            break
        if not np.all(np.isfinite(y)):
            y = np.zeros(N)
            break
        fe = ks * y
        novo = estado.copy()
        novo[(estado == 0) & (fe > rp)] = 1
        novo[(estado == 0) & (fe < -rn)] = -1
        novo[(estado == 1) & (fe < rp * (1 - 1e-9))] = 0
        novo[(estado == -1) & (fe > -rn * (1 - 1e-9))] = 0
        if lados is not None and lim_lados:
            sc_, se_ = nod['sc0'] - nod['kc'] * y, nod['se0'] + nod['ke'] * y
            nc, ne = ec.copy(), ee.copy()
            # folga de 1e-6 kN no nó: a memória deixa nós exatamente no limite, e sem folga eles trocam de estado por ruído numérico
            tol_ = 1e-6
            nc[(ec == 0) & (sc_ < nod['sca'] - tol_)] = 1
            nc[(ec == 0) & (sc_ > nod['scp'] + tol_)] = -1
            nc[(ec == 1) & (sc_ > nod['sca'] + tol_)] = 0
            nc[(ec == -1) & (sc_ < nod['scp'] - tol_)] = 0
            ne[(ee == 0) & (se_ > nod['sep'] + tol_)] = 1
            ne[(ee == 0) & (se_ < nod['sea'] - tol_)] = -1
            ne[(ee == 1) & (se_ < nod['sep'] - tol_)] = 0
            ne[(ee == -1) & (se_ > nod['sea'] + tol_)] = 0
            if nivel:
                # regra do menor índice: num problema convexo de caixa (LCP com matriz P) a troca de um nó por vez não cicla (Murty, 1974)
                muda = np.flatnonzero((nc != ec) | (ne != ee))
                if muda.size:
                    i0, j0 = int(muda[0]), int(muda[0])
                    while nivel == 1 and j0 + 1 < N and (nc[j0 + 1] != ec[j0 + 1] or ne[j0 + 1] != ee[j0 + 1]):
                        j0 += 1
                    mask = np.zeros(N, dtype=bool)
                    mask[i0:j0 + 1] = True
                    nc, ne = np.where(mask, nc, ec), np.where(mask, ne, ee)
            novo = np.concatenate((nc, ne))
            estado_lados = np.concatenate((ec, ee))
        # item 8.47b: o tirante não comprime: com R < 0 sai, e volta se R passar a ser > 0
        fx = np.array([not a.get('travando') and float(a.get('pre_carga') or 0.) + float(a['rigidez']) * (y[a['no']] - a['y_inst']) < (1e-9 if frouxos[j] else -1e-9)
                       for j, a in enumerate(tirantes)], dtype=bool)
        if lados is not None and not lim_lados:
            novo, estado_lados = np.zeros(1, dtype=int), np.zeros(1, dtype=int)
        if lados is not None and lim_lados and nivel and not np.array_equal(novo, estado_lados):
            fx = frouxos        # uma troca por vez: o tirante espera o solo
        elif lados is not None and nivel and not np.array_equal(fx, frouxos):
            pr_ = int(np.flatnonzero(fx != frouxos)[0])
            fx_ = frouxos.copy()
            fx_[pr_] = fx[pr_]
            fx = fx_
        if np.array_equal(novo, estado if lados is None else estado_lados) and np.array_equal(fx, frouxos):
            convergiu = True
            break
        chave = novo.tobytes() + fx.tobytes()
        if chave in vistos:
            # no primeiro ciclo, o Newton dá o conjunto ativo; o sistema se resolve com ele, e a solução é a mesma (o problema é convexo), sem as centenas de trocas de um nó por vez. O Newton sem solução não decide aqui: segue a regra do menor índice
            if newton_na_partida:
                newton_na_partida = False
                y_n = _newton_convexo(base, rig, yfix, y, f, solo_newton(), tirantes)
                if y_n is not None:
                    sc_, se_ = nod['sc0'] - nod['kc'] * y_n, nod['se0'] + nod['ke'] * y_n
                    ec = np.where(sc_ < nod['sca'], 1, np.where(sc_ > nod['scp'], -1, 0))
                    ee = np.where(se_ > nod['sep'], 1, np.where(se_ < nod['sea'], -1, 0))
                    frouxos = np.array([not a.get('travando') and float(a.get('pre_carga') or 0.) + float(a['rigidez']) * (y_n[a['no']] - a['y_inst']) < 0. for a in tirantes], dtype=bool)
                    vistos.clear()
                    continue
            if lados is not None and nivel < 2:
                nivel += 1
                vistos.clear()
                continue
            msg = 'Iteração das molas com patamar e dos tirantes em ciclo (não convergiu).'
            break
        vistos.add(chave)
        frouxos = fx
        if lados is None:
            estado = novo
        elif lim_lados:
            ec, ee = nc, ne
    else:
        msg = 'Iteração das molas com patamar não convergiu.'
    # item 8.47k: ciclo ou limite de iterações do conjunto ativo não é falta de equilíbrio: o problema é convexo, e o Newton decide
    if not convergiu and not mecanismo:
        y_n = _newton_convexo(base, rig, yfix, y if np.all(np.isfinite(y)) else np.zeros(N), f, solo_newton(), tirantes)
        if y_n is None:
            mecanismo, msg = True, 'Não atende — mecanismo / sem equilíbrio: apoios e molas do solo insuficientes.'
        else:
            y, convergiu, msg = y_n, True, ''
            frouxos = np.array([not a.get('travando') and float(a.get('pre_carga') or 0.) + float(a['rigidez']) * (y[a['no']] - a['y_inst']) < 0. for a in tirantes], dtype=bool)
            if lados is None:
                fe_ = ks * y
                estado = np.where(fe_ > rp, 1, np.where(fe_ < -rn, -1, 0))
            elif lim_lados:
                sc_, se_ = nod['sc0'] - nod['kc'] * y, nod['se0'] + nod['ke'] * y
                ec = np.where(sc_ < nod['sca'], 1, np.where(sc_ > nod['scp'], -1, 0))
                ee = np.where(se_ > nod['sep'], 1, np.where(se_ < nod['sea'], -1, 0))
    # sem equilíbrio de fato, embora o sistema feche: o deslocamento passou de L/25, muito além de qualquer limite de serviço; ou o passivo esgotou em toda a ficha, com mais de L/100.
    # Passivo esgotado com deslocamento pequeno tem equilíbrio nos apoios: o número vale, e a mobilização do passivo já sai Não atende
    com_limite = (ks > 0) & np.isfinite(rp) if lados is None else (nod['ke'] > 0) * lim_lados
    if convergiu and np.any(com_limite):
        ymax = float(np.max(np.abs(y)))
        esgotou = bool(np.all((estado if lados is None else ee)[com_limite] == 1)) and ymax > DESLOC_MECANISMO_ESGOTADO * L
        if esgotou or ymax > DESLOC_MECANISMO * L:
            convergiu, mecanismo = False, True
            msg = ('Não atende — mecanismo / sem equilíbrio: ' + ('o passivo esgotou em todo o trecho abaixo do fundo.' if esgotou else f'deslocamento acima de L/{1. / DESLOC_MECANISMO:.0f}.'))
    # reações das molas do solo (por nó; + = empurra a estaca para o lado contido)
    rsolo = np.where(estado == 0, ks * y, np.where(estado == 1, rp, -rn))
    rsolo = np.where(np.isfinite(rsolo), rsolo, 0.)
    if lados is not None:
        sc_f = np.where(ec == 0, nod['sc0'] - nod['kc'] * y, np.where(ec == 1, nod['sca'], nod['scp']))
        se_f = np.where(ee == 0, nod['se0'] + nod['ke'] * y, np.where(ee == 1, nod['sep'], nod['sea']))
        rsolo = se_f - sc_f
    # reações dos apoios. Equilíbrio do nó: K_viga·y + K_a·(y − y_inst) + r_solo = f_p − P0 +
    # F_rígido → rígido: R = −F_rígido = −(K_viga·y + r_solo − f_p) (resíduo; y = y_inst no nó);
    # mola/tirante: R = P0 + K·(y − y_inst)
    fp = DS._nodal(DS._janela(p, 0., L), zs)
    P0 = np.zeros(N)
    for j, a in enumerate(tirantes):
        a['frouxo'] = bool(frouxos[j])
    for a in aps:
        if a.get('travando'):
            P0[a['no']] += float(a.get('pre_carga') or 0.)
        elif a.get('rigidez') is not None and not a.get('frouxo'):
            P0[a['no']] += float(a.get('pre_carga') or 0.) - float(a['rigidez']) * a['y_inst']
    base[2] += termos_tirantes()[0]
    resid = _mult_banda(base, y) + rsolo - fp + P0
    rig_vistos = set()
    for a in aps:
        if a.get('rigidez') is None:
            # dois apoios rígidos no mesmo nó: a reação vai para o primeiro
            a['R'] = 0. if a['no'] in rig_vistos else float(-resid[a['no']])
            rig_vistos.add(a['no'])
        elif a.get('frouxo'):
            a['R'] = 0.
        elif a.get('travando'):
            a['R'] = float(a.get('pre_carga') or 0.)
        else:
            a['R'] = float((a.get('pre_carga') or 0.)
                           + float(a['rigidez']) * (y[a['no']] - a['y_inst']))
    M = np.zeros(N)
    M[1:-1] = EI * (a0 * y[:-2] + a1 * y[1:-1] + a2 * y[2:])
    he = np.diff(zs)
    V = np.diff(M) / he
    zV = (zs[:-1] + zs[1:]) / 2.
    iM = int(np.argmax(np.abs(M)))
    iV = int(np.argmax(np.abs(V)))
    pos = rsolo > 0
    if lados is not None:     # mobilização: o passivo acima do repouso, do lado escavado
        mob_l = float(np.sum(np.maximum(se_f - DS._nodal(DS._janela(lados['se0'], 0., L), zs), 0.)[nod['ke'] > 0]))
        disp_l = float(np.sum(np.maximum(nod['sep'] - DS._nodal(DS._janela(lados['se0'], 0., L), zs), 0.)[nod['ke'] > 0]))
    return dict(z=zs.tolist(), y=y.tolist(), M=M.tolist(), z_V=zV.tolist(), V=V.tolist(),
                memoria=None if lados is None else dict(sc=sc_f, se=se_f, y=y.copy(), se0=se0_rep),
                Mk=float(abs(M[iM])), z_Mmax=float(zs[iM]), M_sinal=float(M[iM]),
                Vk=float(abs(V[iV])), z_Vmax=float(zV[iV]), apoios=aps,
                reacao_solo=float(np.sum(rsolo)), reacoes_solo=rsolo.tolist(),
                carga_total=float(np.sum(fp)),
                mob_pos=float(np.sum(rsolo[pos & (ks > 0)])) if lados is None else mob_l,
                disp_pos=float(np.sum(rp[(ks > 0) & np.isfinite(rp)])) if lados is None else disp_l,
                convergiu=convergiu, mecanismo=mecanismo, iteracoes=it,
                plastificados=int(np.count_nonzero(estado)) if lados is None else int(np.count_nonzero(ee == 1)), mensagem=msg, n=N - 1,
                h=float(np.max(he)))


# ============================================================================= etapas (8.37c)
# Análise INCREMENTAL por etapas (P2.7 da especificação MELHORIAS_CORTINAS; D-153, item 8.37c).
# Formulação adotada — carga TOTAL de cada fase com os apoios instalados no deslocamento existente
# (Ou, C.-Y., *Deep Excavation: Theory and Practice*, Taylor & Francis, 2006, cap. 7 — método da viga
# sobre fundação elástica por etapas, em que o apoio da etapa k reage a y − y_inst e o tirante é
# travado com a pré-carga na posição de instalação; Becci & Nova, 1987; CIRIA C580):
#   fase k: [K_viga + K_solo,k]·y_k = p_k + Σ_apoios(k) [−P0 − K·(y_k − y_inst)] ; laje rígida y = y_inst
#   com y_inst = y_{j−1} no ponto, j = a fase em que o apoio entrou.
# Com molas LINEARES e as mesmas molas nas duas fases é EXATAMENTE a soma dos incrementos
# (K·Δy = Δp com os apoios novos em Δy = 0): K·y_{k−1} = p_{k−1} e o apoio só recebe o acréscimo. Com
# o patamar (molas elastoplásticas) a carga total respeita o limite σp,e − σ0,e no deslocamento
# TOTAL — a soma de incrementos lineares o violaria — e, ao aprofundar a escavação, as molas do solo
# removido somem com a sua reação (o incremento puro deixaria nelas a reação da fase anterior).
# Molas sem memória (sem descarregamento elástico): o solo abaixo do fundo responde ao deslocamento
# total desde o repouso — hipótese do modelo de Winkler com tensões iniciais.


def chave_apoio(a):
    """Identidade do apoio entre as etapas: `id` (se houver) ou (tipo, cota). O mesmo apoio em fases
    seguidas continua instalado, com o y_inst da instalação; o que some numa fase foi removido (e,
    se voltar, é reinstalado com o deslocamento de então)."""
    if a.get('id') is not None:
        return ('id', a['id'])
    return (a.get('tipo'), round(float(a['z']), 6), a.get('linha'))


def viga_etapas(L, EI, etapas, n=None):
    """Viga sobre molas com apoios por ETAPAS (ver o bloco acima). `etapas` = [dict(p, k, apoios,
    r_lim_pos, r_lim_neg)] na ordem executiva (os argumentos de `viga_molas_apoios`; apoios com z,
    rigidez, pre_carga, tipo). Malha comum (todas as cotas de apoio são nós em todas as etapas), y_inst
    de cada apoio novo = y da etapa anterior no ponto (0 na primeira etapa).
    Devolve dict(etapas = [resultado de `viga_molas_apoios` + etapa, dy_max (máx|y_k − y_{k−1}|),
    dM_max (máx|M_k − M_{k−1}|)], convergiu, mensagem, k_falha (etapa que não convergiu ou None))."""
    pontos = sorted({float(a['z']) for e in etapas for a in e.get('apoios') or ()})
    inst, out = {}, []
    from estructo.fundacoes.cortinas.motor.cortina.memo import progresso      # item 8.58b: a tela mostra a etapa em cálculo
    aviso = progresso()
    z_ant = y_ant = M_ant = None
    mem = None                 # D-180: estado das molas dos dois lados no fim da etapa anterior
    for k, e in enumerate(etapas):
        if aviso:
            aviso(k + 1, len(etapas))
        aps, novo = [], {}
        for a in e.get('apoios') or ():
            ch = chave_apoio(a)
            if ch in inst:
                y0, k0 = inst[ch]
            else:
                y0 = 0. if y_ant is None else float(np.interp(float(a['z']), z_ant, y_ant))
                k0 = k
            novo[ch] = (y0, k0)
            aps.append(dict(a, y_inst=y0, etapa_inst=k0))
        # D-173: tirante novo: protensão com a escavação de antes, só com a força P0; trava com a força P0 no deslocamento que resulta. Depois, R = P0 + K·(y − y_trava)
        novos = [j for j, a in enumerate(aps) if a.get('tipo') == 'tirante' and a.get('rigidez') is not None and a['etapa_inst'] == k]
        if novos:
            ant = etapas[k - 1] if k else e
            trava = [dict(a, travando=True) if j in novos else a for j, a in enumerate(aps)]
            r0 = viga_molas_apoios(L, EI, ant['p'], ant['k'], apoios=trava, r_lim_pos=ant.get('r_lim_pos'), r_lim_neg=ant.get('r_lim_neg'), n=n, pontos_malha=pontos, lados=ant.get('lados'), memoria=mem)
            mem0 = r0.pop('memoria', None)
            if not r0['convergiu']:
                return dict(etapas=out + [dict(r0, etapa=k)], convergiu=False, k_falha=k, mensagem=r0['mensagem'] or 'protensão do tirante sem equilíbrio')
            for j in novos:
                y0 = float(np.interp(float(aps[j]['z']), r0['z'], r0['y']))
                aps[j]['y_inst'] = y0
                novo[chave_apoio(aps[j])] = (y0, k)
            mem = mem0 if mem0 is not None else mem
        inst = novo
        r = viga_molas_apoios(L, EI, e['p'], e['k'], apoios=aps, r_lim_pos=e.get('r_lim_pos'),
                              r_lim_neg=e.get('r_lim_neg'), n=n, pontos_malha=pontos, lados=e.get('lados'), memoria=mem)
        mem = r.pop('memoria', None)
        r['etapa'] = k
        if not r['convergiu']:
            return dict(etapas=out + [r], convergiu=False, k_falha=k,
                        mensagem=r['mensagem'] or 'viga sobre molas sem equilíbrio')
        y, M = np.asarray(r['y']), np.asarray(r['M'])
        if y_ant is None:
            r['dy_max'], r['dM_max'] = float(np.max(np.abs(y))), float(np.max(np.abs(M)))
        else:
            r['dy_max'] = float(np.max(np.abs(y - y_ant)))
            r['dM_max'] = float(np.max(np.abs(M - M_ant)))
        out.append(r)
        z_ant, y_ant, M_ant = np.asarray(r['z']), y, M
    return dict(etapas=out, convergiu=True, k_falha=None, mensagem='')


class Etapa:
    """Resultado da cadeia por etapas de UMA fase, levado no trecho derivado (`_fase['etapa']`) até
    `analise_fase`. Não é copiado por `copy.deepcopy` (os trechos derivados são copiados várias vezes
    na análise; o resultado é só leitura)."""

    def __init__(self, dados):
        self.dados = dados

    def __deepcopy__(self, memo):
        return self


def analise_etapas(segmentos, s, z_pe, EI=None, n=None, alpha_E=DS.ALPHA_E_PADRAO, patamar=None, dois_lados=None):
    # a armadura não entra: EI vem de D e fck (`deslocamento.rigidez_estaca`)
    return MM.calcular('etapas', [[MM.sem_armadura(sg) for sg in segmentos], s, z_pe, EI, n, alpha_E, patamar, dois_lados],
                       lambda: _analise_etapas(segmentos, s, z_pe, EI, n, alpha_E, patamar, dois_lados), copiar=True)


def _analise_etapas(segmentos, s, z_pe, EI=None, n=None, alpha_E=DS.ALPHA_E_PADRAO, patamar=None, dois_lados=None):
    """Cadeia por etapas das fases de um trecho CORTINA (item 8.37c; P2.7): `segmentos` = trechos
    DERIVADOS das fases na ordem da lista (`verificacao.segmento_fase`, com `_fase.apoios`; fases sem
    apoios também — na cadeia elas são a viga sobre molas SEM apoios, só para levar a deformada e os
    esforços adiante; o ELU delas continua pelo equilíbrio-limite), espaçamento de cálculo `s`, pé
    comum z_pe (a estaca é uma só). Duas cadeias por cenário de água do lado escavado (caso duplo,
    D-108): cargas características (q pleno) e combinação frequente (q·ψ1) — cada uma parte do repouso
    e segue as fases. Carga, molas e patamar de cada fase = `carga_e_molas_fase` da própria fase.
    Levanta ValueError se o pé não fica abaixo do fundo de cálculo de alguma fase.
    Devolve dict(convergiu, mensagem, EI, rigidez, patamar, rotulos (cenários), fases = [dict(nome,
    cadeias = [dict(rotulo, cen, m, elu, sv, anterior)])])."""
    from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
    from estructo.fundacoes.cortinas.motor.cortina import largura as LG
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
    if not segmentos:
        raise ValueError('Análise por etapas sem fases.')
    seg0 = segmentos[0]
    cc0 = seg0['criteria']['cortina']
    if patamar is None:
        patamar = cc0.get('molas_apoios', 'patamar') != 'lineares'
    patamar = bool(patamar)
    if dois_lados is None:
        # D-180 (decisão do engenheiro em 2026-11-02): só cortina com linhas de tirantes e molas com patamar; balanço, estronca e laje não mudam
        dois_lados = cc0.get('molas_contido', 'repouso') == 'repouso' and patamar and bool(seg0['cortina'].get('linhas_tirante'))
    rig = None
    if EI is None:
        par = PRC.parametros_estruturais(seg0)
        rig = DS.rigidez_estaca(seg0['cortina']['D'], par['fck_calc'], cc0['EI_fator'], alpha_E)
        EI = rig['EI']
    info = []
    for sg in segmentos:
        c, cc = sg['cortina'], sg['criteria']['cortina']
        nome = (sg.get('_fase') or {}).get('nome', '')
        larg = LG.larguras(c, s, cc.get('passivo_3d'))
        b = float(larg['espacamento_armadas'])
        z_f = float(c['H']) + PR.sobreescavacao(c['H'], cc['sobreescavacao'],
                                                 cc['sobreescavacao_fracao'], cc['sobreescavacao_max'])
        if z_pe <= z_f + TOL:
            raise ValueError(f'Pé da estaca (z = {z_pe:.2f} m) acima do fundo de cálculo da fase '
                             f'"{nome}" (z = {z_f:.2f} m).')
        duplo = PR.caso_duplo_trecho(sg)
        cen = tuple(duplo.get('cenarios') or ()) if duplo.get('duplo') else ()
        seg_s, _, q = FC._segmento_frequente(sg)
        info.append(dict(seg=sg, seg_s=seg_s, q=q, larg=larg, nome=nome, cen=cen,
                         apoios=_apoios_estaca((sg.get('_fase') or {}).get('apoios') or [], b)))
    rotulos = list(dict.fromkeys(c for x in info for c in x['cen'])) or [None]
    com_q = any(x['q'] > 0 for x in info)
    fases = [dict(nome=x['nome'], cadeias=[], dois_lados=dois_lados) for x in info]
    base = dict(EI=EI, rigidez=rig, patamar=patamar, rotulos=rotulos, fases=fases, dois_lados=dois_lados, mecanismo=False)
    for rot in rotulos:
        res = {}
        for comb in (('elu', 'sv') if com_q else ('elu',)):
            ms, ets = [], []
            for x in info:
                cen = rot if rot in x['cen'] else None
                m = carga_e_molas_fase(x['seg'] if comb == 'elu' else x['seg_s'], x['larg'], z_pe,
                                       cen, patamar)
                ms.append(m)
                et = dict(p=m['carga'], k=m['molas'], apoios=x['apoios'], r_lim_pos=m['lim_pos'], r_lim_neg=m['lim_neg'])
                if dois_lados:
                    dl = DS.lados_fase(x['seg'] if comb == 'elu' else x['seg_s'], x['larg'], z_pe, cen, patamar)
                    dl['alivio'] = bool(cc0.get('alivio_escavado'))      # D-191
                    et.update(p=dl['agua'], lados=dl)
                ets.append(et)
            ch = viga_etapas(z_pe, EI, ets, n=n)
            if not ch['convergiu']:
                txt = 'cargas características' if comb == 'elu' else 'combinação frequente'
                mec_ = bool(ch['etapas'][-1].get('mecanismo'))
                return dict(base, convergiu=False, mecanismo=mec_,
                            mensagem=f'fase "{info[ch["k_falha"]]["nome"]}" ({txt}): {ch["mensagem"]}' + (' Revise: aumente a ficha ou os tirantes.' if mec_ else ''))
            if dois_lados and comb == 'elu':
                # a mobilização do passivo é estado-limite: com o lado contido no ativo, não com a mola de serviço. Sem equilíbrio nesse estado, reprova, sem número
                ch0 = viga_etapas(z_pe, EI, [dict(p=mm['carga'], k=mm['molas'], apoios=x['apoios'], r_lim_pos=mm['lim_pos'], r_lim_neg=mm['lim_neg']) for mm, x in zip(ms, info)], n=n)
                if not ch0['convergiu']:
                    return dict(base, convergiu=False, mecanismo=True,
                                mensagem=f'fase "{info[ch0["k_falha"]]["nome"]}", estado-limite com o lado contido no ativo: {ch0["mensagem"] or "Não atende — mecanismo / sem equilíbrio."} Revise: aumente a ficha ou os tirantes.')
                for r_, r0_ in zip(ch['etapas'], ch0['etapas']):
                    r_['mob_pos'], r_['disp_pos'] = r0_['mob_pos'], r0_['disp_pos']
            for r in ch['etapas']:
                for a in r['apoios']:
                    a['fase_inst'] = info[a['etapa_inst']]['nome']
            res[comb] = (ms, ch['etapas'])
        if 'sv' not in res:
            res['sv'] = res['elu']
        for k, x in enumerate(info):
            fases[k]['cadeias'].append(dict(rotulo=rot, cen=rot if rot in x['cen'] else None,
                                            m=res['elu'][0][k], elu=res['elu'][1][k],
                                            sv=res['sv'][1][k],
                                            anterior=info[k - 1]['nome'] if k else None))
    return dict(base, convergiu=True, mensagem='')


# ============================================================================= esforços (ELU)
@dataclass
class CasoApoios:
    """Caso único dos esforços da fase com apoios (interface dos casos de `esforcos`, para a
    memória): característicos por estaca."""
    nome: str
    descricao: str
    Fp: float
    Mmax: float
    z_Mmax: float
    Vmax: float
    z_Vmax: float
    Mk: float
    z_pe: float


@dataclass
class EsforcosApoios:
    """Esforços da estaca na fase com apoios, com a interface de `esforcos.EsforcosCortina` que a
    flexão, o cortante, o processo executivo e a memória leem: estado, mensagem, estaca/metro (Mk,
    Md, Vk, Vd, z, M, z_caso_V, V_caso_V), z_Mmax, z_Vmax, gamma_f, casos, caso_M/caso_V,
    espacamento_armadas, hipoteses, origem (a dos Critérios — só rótulo; aqui não se aplica)."""
    estado: str
    mensagem: str
    estaca: object
    metro: object
    z_Mmax: float
    z_Vmax: float
    gamma_f: float
    casos: list
    caso_M: str
    caso_V: str
    espacamento_armadas: float
    hipoteses: tuple
    origem: str = 'B'
    opcoes: dict = field(default_factory=dict)
    z_pe: float = None
    Mk: float = None
    Vk: float = None
    Md: float = None
    Vd: float = None
    verticais: tuple = ()      # item 8.47c: (z, componente vertical do tirante por estaca, kN), característica

    def caso(self, nome):
        return next(c for c in self.casos if c.nome == nome)


def _apoios_estaca(apoios, b):
    """Apoios da fase (por metro de cortina: rigidez kN/m/m, pré-carga kN/m) → por estaca armada
    (× largura tributária b = espaçamento entre armadas; SECANTE 2·s — item 8.6, D-70)."""
    out = []
    for a in apoios:
        K = a.get('rigidez')
        out.append(dict(z=float(a['cota']), tipo=a['tipo'], cota=float(a['cota']),
                        rigidez=None if K is None else float(K) * b,
                        pre_carga=float(a.get('pre_carga') or 0.) * b,
                        rigidez_m=None if K is None else float(K),
                        pre_carga_m=float(a.get('pre_carga') or 0.), linha=a.get('linha')))
    return out


repouso_escavado = DS.repouso_escavado       # σ0,e = K0·σ'v,e (Jaky) — `deslocamento`


def carga_e_molas_fase(seg, larg, z_pe, agua=None, patamar=True):
    """Carga, molas e patamares da viga com apoios, por estaca armada (D-153, 8.37b): os de
    `deslocamento.carga_e_molas` (acima do fundo o empuxo da fase + água; abaixo, as pressões
    iniciais dos dois lados — fase contida − K0·σ'v,e; patamar σp,e − σ0,e para a escavação, sem
    alívio do lado contido). `patamar` False = molas lineares (critério `molas_apoios` 'lineares',
    como o MOOV). `lim_pos_ref` = o patamar para a escavação (sempre — para a mobilização)."""
    m = DS.carga_e_molas(seg, larg, z_pe, agua)
    return dict(m, lim_pos=m['lim_pos'] if patamar else None,
                lim_neg=m['lim_neg'] if patamar else None, lim_pos_ref=m['lim_pos'])


def _rodar(seg, larg, z_pe, EI, apoios_e, agua, n, patamar=True):
    m = carga_e_molas_fase(seg, larg, z_pe, agua, patamar)
    r = viga_molas_apoios(z_pe, EI, m['carga'], m['molas'], apoios=apoios_e,
                          r_lim_pos=m['lim_pos'], r_lim_neg=m['lim_neg'], n=n)
    return m, r


def _governante(resultados, valor):
    """Índice do resultado que governa entre os cenários de água: o primeiro sem equilíbrio ou, com todos em equilíbrio, o de
    maior `valor(resultado)`."""
    falhas = [j for j, r in enumerate(resultados) if not r['convergiu']]
    return falhas[0] if falhas else max(range(len(resultados)), key=lambda j: valor(resultados[j]))


def analise_fase(segment, s, z_pe, EI=None, n=None, alpha_E=DS.ALPHA_E_PADRAO, patamar=None,
                 etapa=None):
    """Viga sobre molas com apoios da fase de um trecho CORTINA (trecho DERIVADO da fase —
    `verificacao.segmento_fase`, com `_fase.apoios`), espaçamento de cálculo `s` (o real), pé z_pe
    (m do topo; o da envoltória das fases ou o do trecho — D-153). `EI` (kN·m² por estaca) substitui
    a rigidez da estaca (EI_fator·Ecs·Ic, `deslocamento.rigidez_estaca`); `n` = elementos de
    referência do MDF; `patamar` None = o critério `molas_apoios` dos Critérios ('patamar' →
    elastoplásticas, padrão; 'lineares' → sem limite, como o MOOV — D-153); True/False força.
    ELU com as cargas características (q pleno) nos cenários de água do lado escavado (caso duplo,
    D-108) e serviço (q·ψ1, combinação frequente), com a envoltória dos cenários: Mk e o diagrama de M do cenário
    de maior Mk, Vk e o de V do de maior Vk, a reação de cada apoio do cenário em que ela é maior em módulo, a
    mobilização do passivo do de menor FS e o deslocamento do de maior δ; um cenário sem equilíbrio reprova a fase.
    Devolve dict(elu, servico (resultados de `viga_molas_apoios`), esforcos (EsforcosApoios), Mk,
    Md, Vk, Vd, gamma_f, reacoes [por apoio: tipo, cota, Rk e Rd por estaca, Rk_m e Rd_m por metro],
    passivo (mobilização: E_disp, E_mob, FS, exigido, estado), deslocamento (δ = máx|y|, limite,
    status), EI, rigidez, larguras, z_fundo, z_pe, cenario, avisos, hipoteses, memoria, etapas
    (None = análise independente; senão dict(anterior, dy_max, dM_max) da fase na cadeia)).
    Item 8.37c (P2.7; D-153): `etapa` (ou `_fase['etapa']` do trecho, um `Etapa`) = a entrada desta
    fase em `analise_etapas` — ELU e serviço vêm da cadeia por etapas (deformada e esforços
    acumulados; apoios com o deslocamento de instalação), no lugar da análise a partir do repouso."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
    from estructo.fundacoes.cortinas.motor.cortina import largura as LG
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
    c, cc = segment['cortina'], segment['criteria']['cortina']
    fase = segment.get('_fase') or {}
    apoios = fase.get('apoios') or []
    if patamar is None:
        patamar = cc.get('molas_apoios', 'patamar') != 'lineares'
    patamar = bool(patamar)
    if not apoios:
        raise ValueError('Fase sem apoios: use o equilíbrio-limite (item 8.37a).')
    larg = LG.larguras(c, s, cc.get('passivo_3d'))
    b = float(larg['espacamento_armadas'])
    rig = None
    if EI is None:
        par = PRC.parametros_estruturais(segment)
        rig = DS.rigidez_estaca(c['D'], par['fck_calc'], cc['EI_fator'], alpha_E)
        EI = rig['EI']
    ap_e = _apoios_estaca(apoios, b)
    duplo = PR.caso_duplo_trecho(segment)
    cenarios = list(duplo.get('cenarios') or ()) if duplo.get('duplo') else [None]
    z_f = float(c['H']) + PR.sobreescavacao(c['H'], cc['sobreescavacao'],
                                             cc['sobreescavacao_fracao'], cc['sobreescavacao_max'])
    if z_pe <= z_f + TOL:
        raise ValueError(f'Pé da estaca (z = {z_pe:.2f} m) acima do fundo de cálculo da fase '
                         f'(z = {z_f:.2f} m): sem ficha para as molas do solo.')
    # item 8.37c (P2.7): resultado da cadeia por etapas desta fase (`analise_etapas`), levado no
    # trecho derivado; sem ele, a fase parte do repouso (8.37b — análise independente)
    if etapa is None:
        etapa = getattr(fase.get('etapa'), 'dados', None)
    if etapa is not None:
        runs = [(x['cen'], x['m'], x['elu']) for x in etapa['cadeias']]
        svs = [x['sv'] for x in etapa['cadeias']]
        ap_e = [dict(a) for a in etapa['cadeias'][0]['elu']['apoios']]
    else:
        runs = []
        for cen in cenarios:
            m, r = _rodar(segment, larg, z_pe, EI, ap_e, cen, n, patamar)
            runs.append((cen, m, r))
        svs = None
    # um cenário sem equilíbrio governa: a cortina tem de ficar em pé nos dois
    j_gov = _governante([r for _, _, r in runs], lambda r: r['Mk'])
    cen, m, elu = runs[j_gov]
    zf = m['z_fundo']
    gf = ES.gamma_f_trecho(segment, m['pc'])
    avisos, hip = [], []
    seg_s, psi1, q = FC._segmento_frequente(segment)
    if svs is None:
        svs = [_rodar(seg_s, larg, z_pe, EI, ap_e, x[0], n, patamar)[1] if q > 0 else x[2] for x in runs]
    sv = svs[_governante(svs, lambda r: r['Mk'])]
    sv_y = svs[_governante(svs, lambda r: float(np.max(np.abs(r['y']))))]
    # ---- esforços (característicos por estaca; Md = γf·Mk — NBR 8681:2003; NBR 6118:2026 Tab. 11.1)
    if elu['convergiu']:
        elu_V = max((r for _, _, r in runs), key=lambda r: r['Vk'])
        Mk, Vk = elu['Mk'], elu_V['Vk']
        # item 8.94 (D-224, revisão): com a contribuição da viga, Mk e Vk da estaca = os da análise sem a viga × o alívio medido
        # no MESMO modelo (mola da viga ÷ mola nula) — `verificacao._analisar_com_viga`; os diagramas ficam os da viga sobre molas
        piso = fase.get('piso') or {}
        if piso.get('Mk') is not None:
            Mk = float(piso['Mk'])
        if piso.get('Vk') is not None:
            Vk = float(piso['Vk'])
        Md, Vd = gf * Mk, gf * Vk
        Vmax = max(elu_V['V'], key=abs)
        estaca = dict(Mk=Mk, Md=Md, Vk=Vk, Vd=Vd, z=elu['z'], M=elu['M'], z_caso_V=elu_V['z_V'],
                      V_caso_V=elu_V['V'], Mmax=elu['M_sinal'], Vmax=Vmax)
        metro = {k: estaca[k] / b for k in ('Mk', 'Md', 'Vk', 'Vd')}
        caso = CasoApoios('viga_apoios', DESCRICAO_CASO, 1., elu['M_sinal'], elu['z_Mmax'],
                          Vmax, elu_V['z_Vmax'], Mk, z_pe)
        # item 8.47c: V = R_h·tg α por estaca, para baixo na parede (estática)
        linhas = c.get('linhas_tirante') or []
        verticais = tuple((a['cota'], a['R'] * math.tan(math.radians(float(linhas[a['linha'] - 1]['alpha'])))) for a in elu['apoios'] if a.get('linha') and not a.get('frouxo'))
        esf = EsforcosApoios(ATENDE, '', estaca, metro, elu['z_Mmax'], elu_V['z_Vmax'], gf, [caso],
                             caso.nome, caso.nome, b, tuple(), origem=ES.origem_trecho(segment),
                             z_pe=z_pe, Mk=Mk, Vk=Vk, Md=Md, Vd=Vd, verticais=verticais)
    else:
        elu_V = elu
        Mk = Vk = Md = Vd = None
        esf = EsforcosApoios(NAO_ATENDE, 'Viga sobre molas com apoios sem equilíbrio: '
                             + elu['mensagem'], None, None, None, None, gf, [], None, None, b,
                             tuple(), origem=ES.origem_trecho(segment), z_pe=z_pe)
    # ---- reações dos apoios (item 8.38: viga de coroamento)
    reacoes = []
    # tração desprezível (resíduo numérico, ex. laje instalada sem acréscimo de carga depois, que sai "−0,0") não gera aviso:
    # só |R| > máx(0,5 kN; 1 % do maior |R| da fase) — pedido do Eng. Rodrigo (13/11/2026): a laje é escora e fica comprimida
    por_apoio = list(zip(*(r['apoios'] for _, _, r in runs))) if elu['convergiu'] else [(a,) for a in elu['apoios']]
    R_ref = max((abs(a['R']) for g in por_apoio for a in g), default=0.) if elu['convergiu'] else 0.
    tol_tracao = max(R_TRACAO_DESPREZIVEL, 0.01 * R_ref)
    for grupo in por_apoio:
        a = max(grupo, key=lambda x: abs(x['R'] or 0.)) if elu['convergiu'] else grupo[0]
        Rk = a['R'] if elu['convergiu'] else None
        reacoes.append(dict(tipo=a['tipo'], cota=a['cota'], z_no=a['z_no'], linha=a.get('linha'),
                            rigida=a['rigidez'] is None, rigidez=a['rigidez_m'],
                            pre_carga=a['pre_carga_m'], Rk=Rk, Rd=None if Rk is None else gf * Rk,
                            Rk_m=None if Rk is None else Rk / b,
                            Rd_m=None if Rk is None else gf * Rk / b,
                            # item 8.37c: deslocamento da estaca no ponto quando o apoio entrou
                            # (0 = a partir do repouso) e a fase da instalação
                            y_inst=float(a.get('y_inst') or 0.), fase_inst=a.get('fase_inst')))
        reacoes[-1]['frouxo'] = bool(a.get('frouxo'))
        if a.get('linha') and Rk is not None:      # item 8.47h: força por tirante e componente vertical (estática), para a tela
            lin = c['linhas_tirante'][a['linha'] - 1]
            al = math.radians(float(lin['alpha']))
            reacoes[-1]['T'] = Rk / b * float(lin['s_t']) / math.cos(al)
            reacoes[-1]['V_tirante'] = reacoes[-1]['T'] * math.sin(al)
        if Rk is None:
            continue
        R_min = min(x['R'] for x in grupo)
        if any(x.get('frouxo') for x in grupo):
            avisos.append(f'Tirante em z = {_n(a["cota"])} m afrouxou nesta fase: força nula, fora do modelo (só tração, item 8.47b); '
                          'rever pré-carga e rigidez.')
        elif a['tipo'] not in ('tirante', 'viga_coroamento') and R_min < -tol_tracao:     # 8.94: a viga trabalha nos dois sentidos
            avisos.append(f'{a["tipo"].capitalize()} em z = {_n(a["cota"])} m tracionada '
                          f'({_n(_U.vt(R_min, 'forca_estaca'), _U.ct(1))} {_U.ut('forca_estaca')}): conferir se o apoio resiste à tração ou se a '
                          'ligação permite descolar (D-153).')
    # ---- mobilização do passivo (D-153: a ficha não é refeita por equilíbrio-limite com apoios)
    # EC7 DA1-C2: sem a ficha por equilíbrio-limite, vale o Fp dos Critérios sobre o passivo característico (conservador, D-164)
    exigido = float(cc['gamma_ficha'] if cc.get('seguranca', 'Fp') == 'gamma_ficha' else cc['Fp'])
    # E_p,disp = ∫(σp,e − σ0,e) de z_f ao pé (o patamar para a escavação); E_p,mob = Σ reações > 0
    passivos = [(float(mm['lim_pos_ref'].resultante(0., float(z_pe))), r['mob_pos']) for _, mm, r in runs]
    if elu['convergiu']:
        E_disp, E_mob = min(passivos, key=lambda x: x[0] / x[1] if x[1] > TOL else math.inf)
    else:
        E_disp, E_mob = passivos[j_gov]
    FS = (E_disp / E_mob) if E_mob > TOL else None
    if not elu['convergiu']:
        est_p = NAO_ATENDE
        det_p = ('Não atende: viga sobre molas com apoios sem equilíbrio — ' + elu['mensagem']
                 + ' Aumentar a ficha ou rever os apoios.')
    elif FS is None or FS >= exigido - 1e-9:
        est_p = ATENDE
        det_p = ('passivo mobilizado nulo abaixo do fundo' if FS is None else
                 f'FS = E_p,disp/E_p,mob = {_n(_U.vt(E_disp, 'forca'), _U.ct(1))}/{_n(_U.vt(E_mob, 'forca'), _U.ct(1))} = {_n(FS)} ≥ '
                 f'{_n(exigido)}')
    else:
        est_p = NAO_ATENDE
        det_p = (f'Não atende: FS = E_p,disp/E_p,mob = {_n(_U.vt(E_disp, 'forca'), _U.ct(1))}/{_n(_U.vt(E_mob, 'forca'), _U.ct(1))} = {_n(FS)} < '
                 f'{_n(exigido)} — aumentar a ficha (pé) ou rever os apoios')
    if cc.get('seguranca') == P.SEGURANCA_EC7:
        det_p += f' (EC7 DA1-C2 com apoios: Fp = {_n(exigido)} dos Critérios, hipótese conservadora)'
        avisos.append('Fase com apoios sem a verificação EC7 DA1-C2: Md = γf·Mk e Vd = γf·Vk da viga com apoios; '
                      'a ficha não é refeita (decisão do engenheiro, D-164).')
    if elu['plastificados']:
        avisos.append(f'Viga sobre molas com apoios: {elu["plastificados"]} nós das molas do solo no '
                      'patamar (passivo pleno mobilizado localmente).')
    # ---- deslocamento (P5.5): só a viga com apoios; combinação frequente; δ = máx|y|
    limite = float(cc['desloc_limite']) * float(c['H'])
    if sv_y['convergiu']:
        ys = np.abs(np.asarray(sv_y['y']))
        iy = int(np.argmax(ys))
        delta, z_delta = float(ys[iy]), float(sv_y['z'][iy])
        st = DS.status_deslocamento(delta, limite, bool(cc.get('deslocamento_nao_governa', False)))
    else:
        delta = z_delta = None
        st = dict(estado=NAO_ATENDE, aviso=False, acima_3x=False, nao_governa_aplicado=False)
    txt_ap = '; '.join(f'{tipo_txt(a["tipo"])} em z = {_n(a["cota"])} m ('
                       + ('rígida' if a['rigidez'] is None else
                          f'K = {_n(_U.vt(a["rigidez_m"], 'forca_m_m'), _U.ct(0))} {_U.ut('forca_m_m')}'
                          + (f', pré-carga {_n(_U.vt(a["pre_carga_m"], 'forca_m'), _U.ct(1))} {_U.ut('forca_m')}' if a['pre_carga_m'] else ''))
                       + ')' for a in ap_e)
    nome = fase.get('nome', '')
    molas_txt = ('molas ELASTOPLÁSTICAS, patamar r ≤ σp,e − σ0,e para a escavação (passivo pleno, Fp = 1)'
                 if patamar else
                 'molas LINEARES, sem patamar (critério "molas lineares", como o software MOOV)')
    hip.append(f'Fase com apoios "{nome}" — viga sobre molas com apoios (MELHORIAS_CORTINAS P2.6): '
               f'{txt_ap}; por estaca armada com a largura tributária {_n(b, 3)} m. Carga: empuxo da '
               f'fase ({fase.get("tipo_empuxo", "ativo")}) acima do fundo de cálculo z_f = {_n(zf)} m; '
               f'abaixo de z_f, a diferença das pressões iniciais dos dois lados (pressão da fase no lado '
               f'contido − K0·σ\'v do lado escavado, parcela negativa desprezada); + água líquida em '
               f'toda a estaca. Molas do solo abaixo de z_f até o pé z = {_n(z_pe)} m ({molas_txt}); '
               f'EI = {_n(_U.vt(EI, 'EI'), _U.ct(0))} {_U.ut('EI')}/estaca; Mk = máx|M|, Md = γf·Mk (γf = {_n(gf)}). Ficha NÃO '
               f'recalculada por equilíbrio-limite com apoios: passivo mobilizado ≤ disponível/Fp.')
    hip.append(f'Hipótese conservadora (fase "{nome}"): pressão inicial do lado escavado em repouso '
               f'com K0 = 1 − sen φ\' (Jaky) e, nas camadas com c\' > 0, mín(Jaky; ν/(1 − ν)) (D-207) — o menor K0, maior carga '
               f'líquida abaixo do fundo.')
    if len(runs) > 1:
        nomes = {'fundo': 'água no fundo da escavação', 'seco': 'lado escavado seco', 'informado': 'nível informado'}
        hip.append(f'Água do lado escavado (fase "{nome}"): calculados os cenários '
                   + ' e '.join(f'"{nomes.get(x[0], x[0])}"' for x in runs)
                   + '; valem o maior momento, o maior cortante, a maior reação de cada apoio, a menor segurança do passivo e o '
                   'maior deslocamento entre eles.' if elu['convergiu'] else
                   f'Água do lado escavado (fase "{nome}"): sem equilíbrio no cenário "{nomes.get(cen, cen)}".')
    dois = etapa is not None and bool(etapa.get('dois_lados'))
    if dois:
        hip.append(f'Fase "{nome}": esforços, força nos tirantes e deslocamento pelas molas dos dois lados, a partir do repouso, guardando a deformação plástica entre as etapas. Só a mobilização do passivo, em estado-limite, usa o lado contido no ativo, e é a esse estado que a carga descrita acima se refere.')
    elif patamar:
        hip.append(f'Hipótese conservadora (fase "{nome}"): no patamar das molas o lado contido mantém '
                   f'a pressão da fase (sem alívio até o empuxo ativo) — menor reação disponível.')
    info_et = None
    if etapa is not None:
        ant = etapa['cadeias'][j_gov].get('anterior')
        info_et = dict(anterior=ant, dy_max=elu.get('dy_max'), dM_max=elu.get('dM_max'))
        inst = '; '.join(f'{tipo_txt(r["tipo"])} em z = {_n(r["cota"])} m (instalação na fase "{r["fase_inst"]}", '
                         f'y_inst = {_n(r["y_inst"] * 1e3, 1)} mm, cargas características)' for r in reacoes)
        hip.append(f'Análise incremental por etapas (fase "{nome}"; MELHORIAS_CORTINAS P2.7): as fases '
                   f'na ordem da lista; esta parte da deformada e dos esforços da fase anterior '
                   + (f'"{ant}"' if ant else '(nenhuma: parte do repouso)')
                   + '; cada apoio só reage ao deslocamento posterior à sua instalação (laje rígida: '
                   'y = y_inst; estronca/tirante: R = P0 + K·(y − y_inst)); solução com a carga TOTAL da '
                   'fase e as molas do solo pelo deslocamento total (igual à soma dos incrementos com '
                   'molas lineares; com o patamar, o limite vale no deslocamento total) — Ou (2006), '
                   f'cap. 7. Apoios: {inst}. M, V e deslocamentos acumulados desde o início da obra.')
    mem = list(hip) + [
           f'ELU (cargas características, q pleno): Mk = {_n(_U.vt(Mk or 0., 'momento_estaca'), _U.ct(2))} {_U.ut('momento_estaca')} em z = '
           f'{_n(elu["z_Mmax"])} m; Vk = {_n(_U.vt(Vk or 0., 'forca_estaca'), _U.ct(2))} {_U.ut('forca_estaca')} em z = {_n(elu_V["z_Vmax"])} m; '
           f'{elu["n"]} elementos; {elu["plastificados"]} nós no patamar',
           'Reações dos apoios (característica por estaca; por metro ÷ ' + _n(b, 3) + ' m): '
           + '; '.join(f'{tipo_txt(r["tipo"])} z = {_n(r["cota"])} m: Rk = {_n(_U.vt(r["Rk"] or 0., 'forca'), _U.ct(1))} {_U.ut('forca')} '
                       f'({_n(_U.vt(r["Rk_m"] or 0., 'forca_m'), _U.ct(1))} {_U.ut('forca_m')}), Rd = {_n(_U.vt(r["Rd"] or 0., 'forca'), _U.ct(1))} {_U.ut('forca')}'
                       for r in reacoes)]
    return dict(elu=elu, servico=sv, esforcos=esf, Mk=Mk, Md=Md, Vk=Vk, Vd=Vd, gamma_f=gf,
                etapas=info_et, reacoes=reacoes, cenario=cen, patamar=patamar, z_fundo=zf, z_pe=float(z_pe), EI=EI, rigidez=rig,
                larguras=larg, largura_tributaria=b, molas=m['desc'], pc=m['pc'], carga=m['carga'],
                lim_pos=m['lim_pos_ref'],
                passivo=dict(E_disp=E_disp, E_mob=E_mob, FS=FS, exigido=exigido, estado=est_p,
                             detalhe=det_p),
                deslocamento=dict(delta=delta, z=z_delta, limite=limite, status=st, psi1=psi1, q=q, servico=sv_y),
                avisos=avisos, hipoteses=hip, memoria=mem)
