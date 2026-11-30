"""Linhas de tirantes da cortina (item 8.47; `docs/ESPEC-8.47-tirantes.md`). Cálculo puro, sem Streamlit. Unidades: kN, m; A_s em mm², E_s em GPa, f_yk em MPa, ângulos em graus.

As linhas ficam em `cortina.linhas_tirante`; o apoio da fase cita a linha pelo número (`murocalc.project._expandir_linhas` preenche cota, rigidez e pré-carga por metro).
"""
import math

import numpy as np

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO


def forca_tirante(linha, R_h_m):
    """Força por tirante (kN) a partir da reação horizontal por metro de cortina (kN/m): T = R_h·s_t/cos α (estática)."""
    return float(R_h_m) * float(linha['s_t']) / math.cos(math.radians(float(linha['alpha'])))


def componente_vertical(linha, T):
    """Componente vertical por tirante (kN), para baixo na parede: V = T·sen α (estática)."""
    return float(T) * math.sin(math.radians(float(linha['alpha'])))


def resistencia_aco(linha, crit):
    """Força admissível no aço (kN): A_s·σadm, σadm = 0,9·f_yk/1,75 permanente ou 0,9·f_yk/1,50 provisório (NBR 5629:2018, 4.5.2.1). A em mm², f_yk em MPa."""
    fs = crit['fs_aco_permanente'] if linha['carater'] == 'permanente' else crit['fs_aco_provisoria']
    return float(linha['A_s']) * crit['aco_fator'] * float(linha['f_yk']) / fs / 1000.


def resistencia_bulbo(linha, crit):
    """Carga de trabalho admissível pelo bulbo (kN): π·D_b·L_b·q_s/FS, FS 1,75 permanente ou 1,50 provisório (NBR 5629:2018, B.2.4.1). None sem D_b ou q_s."""
    if linha.get('D_b') is None or linha.get('q_s') is None:
        return None
    fs = crit['fs_arr_permanente'] if linha['carater'] == 'permanente' else crit['fs_arr_provisoria']
    return math.pi * float(linha['D_b']) * float(linha['L_b']) * float(linha['q_s']) / fs


def recobrimento(linha):
    """Terra sobre o centro do bulbo (m): z + (L_l + L_b/2)·sen α (NBR 5629:2018, 4.5.3.3)."""
    return float(linha['z']) + (float(linha['L_l']) + float(linha['L_b']) / 2.) * math.sin(math.radians(float(linha['alpha'])))


def cargas_ensaio(linha, T):
    """Carga máxima do ensaio de recebimento (kN), NBR 5629:2018, Tab. D.1: A 1,75·Ft e B 1,40·Ft (permanente); C 1,50·Ft e D 1,20·Ft (provisório)."""
    return dict(A=1.75 * T, B=1.4 * T) if linha['carater'] == 'permanente' else dict(C=1.5 * T, D=1.2 * T)


def _ck(verificacao, estado, valor, limite, detalhe, fonte, **extra):
    return dict(verificacao=verificacao, estado=estado, valor=valor, limite=limite, detalhe=detalhe, fonte=fonte, memoria=[detalhe], **extra)


def _est(ok):
    return ATENDE if ok else NAO_ATENDE


def verificar_linha(linha, k, T, crit, z_pe, phi):
    """Verificações da linha k com a força máxima T (kN por tirante, envoltória das fases), o pé z_pe (m) e φ' (°) da cunha. Devolve dict(checks, avisos). Valores padrão em `project.new_criteria_tirantes`, editáveis."""
    nome = f'Tirante linha {k}'
    txt = lambda v, c=2: f'{v:.{c}f}'.replace('.', ',')
    ft = lambda v, c=1: f"{txt(_U.vt(v, 'forca'), _U.ct(c))} {_U.ut('forca')}"     # força por tirante (item 8.78b)
    ra, rb = resistencia_aco(linha, crit), resistencia_bulbo(linha, crit)
    Ll, a = float(linha['L_l']), math.radians(float(linha['alpha']))
    cks = [_ck(f'{nome}: aço', _est(T <= ra + 1e-9), T, ra, f'T = {ft(T)}; admissível no aço A·0,9·f_yk/FS = {ft(ra)} ({linha["carater"]})', 'NBR 5629:2018, 4.5.2.1', elemento='tirante', grupo_tirante='estrutura')]
    if rb is None:
        cks.append(_ck(f'{nome}: arrancamento', NAO_VERIFICADO, T, None, 'Não verificado: informe o diâmetro do bulbo e a aderência q_s.', 'NBR 5629:2018, B.2.4.1 e 4.5.3.1', grupo_tirante='geotecnia'))
    else:
        cks.append(_ck(f'{nome}: arrancamento', _est(T <= rb + 1e-9), T, rb, f'T = {ft(T)}; π·D·L·q_s/FS = {ft(rb)} ({linha["carater"]}); q_s informado, a confirmar em ensaio', 'NBR 5629:2018, B.2.4.1 e 4.5.3.1', grupo_tirante='geotecnia'))
    mn = crit['L_livre_rosca'] if linha['fixacao'] == 'rosca' else crit['L_livre_clavetes']
    cks.append(_ck(f'{nome}: Trecho livre', _est(Ll >= mn - 1e-9), Ll, mn, f'L_l = {txt(Ll)} m; mínimo {txt(mn)} m (fixação por {linha["fixacao"]})', 'NBR 5629:2018, B.2.7', grupo_tirante='geotecnia'))
    cks.append(_ck(f'{nome}: Início do bulbo', _est(Ll >= crit['dist_bulbo_min'] - 1e-9), Ll, crit['dist_bulbo_min'], f'Início do bulbo a {txt(Ll)} m da face; mínimo {txt(crit["dist_bulbo_min"])} m', 'NBR 5629:2018, 5.5.1 a)', grupo_tirante='geotecnia'))
    zb = float(linha['z']) + Ll * math.sin(a)
    x, lim = Ll * math.cos(a), max(float(z_pe) - zb, 0.) * math.tan(math.radians(45. - float(phi) / 2.))
    cks.append(_ck(f'{nome}: bulbo fora da cunha', _est(x >= lim - 1e-9), x, lim, f'Início do bulbo a x = {txt(x)} m; plano a 45° + φ\'/2 a partir do pé, φ\' = {txt(phi, 1)}°: x = {txt(lim)} m. Hipótese: menor φ\' do topo ao pé', 'Critério de projeto da especificação do 8.47', grupo_tirante='geotecnia'))
    av = []
    rec = recobrimento(linha)
    if rec < crit['recobrimento_aviso'] - 1e-9:
        av.append(f'{nome}: recobrimento de {txt(rec)} m sobre o centro do bulbo, abaixo de {txt(crit["recobrimento_aviso"])} m: justificar (NBR 5629:2018, 4.5.3.3).')
    ens = cargas_ensaio(linha, T)
    lim90 = .9 * float(linha['A_s']) * float(linha['f_yk']) / 1000.
    if max(ens.values()) > lim90 + 1e-9:
        av.append(f'{nome}: carga de ensaio de {ft(max(ens.values()))} acima de 90 % do escoamento do aço, {ft(lim90)} (NBR 5629:2018, Anexo D, Tab. D.1): rever a seção.')
    cks[0]['memoria'].append('Cargas máximas de ensaio de recebimento (Tab. D.1): ' + '; '.join(f'tipo {t}: {ft(v)}' for t, v in ens.items()) + '.')
    return dict(checks=cks, avisos=av)


def avisos_conjunto(linhas, crit):
    """Interferência entre bulbos (NBR 5629:2018, B.2.6): a norma manda considerar, sem número; distância de aviso nos Critérios, não normativa."""
    d, av = crit['espaco_bulbos_aviso'], []
    txt = lambda v: f'{v:.2f}'.replace('.', ',')
    centro = lambda l: (float(l['L_l']) + float(l['L_b']) / 2.)
    for k, l in enumerate(linhas):
        if float(l['s_t']) < d - 1e-9:
            av.append(f'Tirante linha {k + 1}: bulbos a {txt(float(l["s_t"]))} m entre si, abaixo de {txt(d)} m: considerar a interferência (NBR 5629:2018, B.2.6).')
        a = math.radians(float(l['alpha']))
        for j, m in enumerate(linhas[k + 1:], k + 2):
            b = math.radians(float(m['alpha']))
            xk, zk = centro(l) * math.cos(a), float(l['z']) + centro(l) * math.sin(a)
            xj, zj = centro(m) * math.cos(b), float(m['z']) + centro(m) * math.sin(b)
            dist = math.hypot(xk - xj, zk - zj)
            if dist < d - 1e-9:
                av.append(f'Tirantes linhas {k + 1} e {j}: bulbos a {txt(dist)} m entre os centros, abaixo de {txt(d)} m: considerar a interferência (NBR 5629:2018, B.2.6).')
    return av


def avisos_sequencia(linhas, fases, H):
    """Método descendente (NBR 11682:2009, 8.3 g): escavar abaixo de um nível só com os níveis superiores protendidos. Na fase, os níveis acima do mais fundo já passado têm de estar instalados."""
    av = []
    for f in fases:
        esc = float(H if f.get('cota_escavacao') is None else f['cota_escavacao'])
        passados = sorted((float(l['z']), k + 1) for k, l in enumerate(linhas) if float(l['z']) < esc - 1e-9)
        inst = {a.get('linha') for a in f.get('apoios') or ()}
        cotas = [float(a['cota']) for a in f.get('apoios') or () if a.get('cota') is not None and a.get('tipo') != 'tirante']   # laje no lugar do tirante
        falta = [k for z, k in passados if passados and z < passados[-1][0] - 1e-9 and k not in inst and not any(c <= z + 1e-9 for c in cotas)]
        if falta:
            av.append(f'Fase "{f.get("nome", "")}": escavação abaixo do nível {passados[-1][1]} sem os tirantes acima protendidos (linhas {", ".join(map(str, falta))}), NBR 11682:2009, 8.3 g.')
    return av


def verificar_trecho(segment, entradas, z_pe, phi):
    """Verificações de todas as linhas do trecho, com a força máxima por linha entre as fases (`entradas`, com `reacoes`). Devolve dict(checks, avisos)."""
    c = segment['cortina']
    linhas = c.get('linhas_tirante') or []
    crit = segment['criteria']['cortina']['tirantes']
    cks, av = [], []
    for k, l in enumerate(linhas):
        Ts = [forca_tirante(l, r['Rk_m']) for e in entradas for r in e.get('reacoes') or () if r.get('linha') == k + 1 and r.get('Rk_m') is not None]
        if not Ts:
            av.append(f'Tirante linha {k + 1}: não entra em nenhuma fase calculada; a linha não foi verificada.')
            continue
        # a força por tirante não fica abaixo da protensão: ela é aplicada na obra (D-173)
        r = verificar_linha(l, k + 1, max(Ts + [float(l['P0'])]), crit, z_pe, phi)
        cks += r['checks']
        av += r['avisos']
    av += avisos_conjunto(linhas, crit) + avisos_sequencia(linhas, P.fases_trecho(segment), float(c['H']))
    return dict(checks=cks, avisos=av)


def apoio_livre(pc, z_a, Fp, n=2000):
    """Pé pelo apoio livre com um tirante a z_a (free earth support; Das, cap. 9; Padfield & Mair, CIRIA 104): ΣM no tirante da pressão líquida, com o passivo /Fp, zera no pé; T_h = ∫p dz. Por metro.
    Devolve dict(z_pe, T_h); z_pe None sem momento no fundo ou sem solução até z_max."""
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    sup = FI._diagramas(pc, Fp)[0]
    A = FI._Acumulado(sup)

    def M(z):
        F, I = A(z)
        return I - z_a * F
    zf, zm = float(pc.z_fundo), float(pc.z_max)
    ant, Mant = zf + 1e-6, M(zf + 1e-6)
    if Mant <= 0.:
        return dict(z_pe=None, T_h=None)
    for i in range(1, n + 1):
        z = zf + (zm - zf) * i / n
        Mz = M(z)
        if Mz <= 0.:
            zp = FI._brent(M, ant, z, Mant, Mz)
            return dict(z_pe=zp, T_h=A(zp)[0])
        ant, Mant = z, Mz
    return dict(z_pe=None, T_h=None)


def _camada_em(camadas, z):
    t = 0.
    for k in camadas:
        t += float(k.get('thickness') or 0.)
        if z < t - 1e-9:
            return k
    return camadas[-1]


def _centro_bulbo(linha):
    a = math.radians(float(linha['alpha']))
    d0 = float(linha['L_l']) + float(linha['L_b']) / 2.
    return d0 * math.cos(a), float(linha['z']) + d0 * math.sin(a)


def _phi_medio(camadas, z):
    """φ' médio pela espessura, da superfície a z; a última camada se prolonga."""
    t, soma = 0., 0.
    for j, k in enumerate(camadas):
        h = math.inf if j == len(camadas) - 1 or k.get('thickness') is None else float(k['thickness'])
        b = min(t + h, z)
        if b > t:
            soma += float(k['phi']) * (b - t)
        t += h
        if t >= z:
            break
    return soma / z


def linha_incluida(li, lm, camadas):
    """A linha m conta no Kranz da linha i? Ajuda do GEO5, Internal Stability of Anchors: do centro do bulbo mais baixo, plano a 45° − φ̄/2 da vertical, φ̄ média acima dele. Conta se o de i, mais alto, fica fora da área do plano, ou se o de m, mais alto, fica dentro.
    Dentro é o lado da parede, conferido no memorial do Caso GEO5-A (`tests/test_cortina_kranz_linhas.py`); a ajuda não diz o lado."""
    xi, zi = _centro_bulbo(li)
    xm, zm = _centro_bulbo(lm)
    i_acima = zi < zm
    (xs, zs), (xb, zb) = ((xi, zi), (xm, zm)) if i_acima else ((xm, zm), (xi, zi))
    dentro = xs < xb + (zb - zs) * math.tan(math.radians(45. - _phi_medio(camadas, zb) / 2.))
    return not dentro if i_acima else dentro


def kranz(linha, camadas, q, z_t, E_A, delta, T=None, z_w=None, delta1=None, gamma_w=10., n=2000, outras=None):
    """Estabilidade interna do tirante, Kranz (1953; EAB; o plano composto de Ranke & Ostermayer fica fora): cunha entre a parede, até o pé teórico z_t, e o plano vertical no centro do bulbo; plano de ruptura reto do pé ao centro.
    Polígono, com θ > 0 quando o plano desce para o bulbo: Q·sen(θ + φ) + C·cos θ + U·sen θ − E_A1·cos δ1 + E_A·cos δ + U0 − U1 = F·cos α; Q·cos(θ + φ) − C·sen θ + U·cos θ − G − E_A1·sen δ1 + E_A·sen δ + F·sen α = 0.
    G: peso total com a sobrecarga; φ médio e C somados ao longo do plano; E_A: empuxo na parede, com δ; δ1: média de φ' pela espessura até o bulbo. Por metro; F_max = F·s_t; FS = F_max/T. Forma do polígono conferida com o memorial do Caso GEO5-A. Sem água, z_w None.
    `outras`: [(α, força por metro)] das linhas incluídas (`linha_incluida`), somadas a F nas duas equações, como no memorial do Caso GEO5-A."""
    # a última camada se prolonga (`pressoes.camadas_trecho`: sem camadas, thickness None)
    camadas = [dict(k, thickness=math.inf if j == len(camadas) - 1 or k.get('thickness') is None else float(k['thickness'])) for j, k in enumerate(camadas)]
    a = math.radians(float(linha['alpha']))
    xb, zb = _centro_bulbo(linha)
    th = math.atan2(zb - z_t, xb)
    Lp = math.hypot(xb, zb - z_t)
    C = tanphi_L = U = G = 0.
    phi_L = 0.
    zw = math.inf if z_w is None else float(z_w)
    dx = xb / n

    def peso_col(z):
        """Peso total da coluna de 0 a z."""
        p, t = 0., 0.
        for k in camadas:
            h = float(k.get('thickness') or 0.)
            b = min(t + h, z)
            if b > t:
                gs = float(k['gamma'] if k.get('gamma_sat') is None else k['gamma_sat'])
                p += float(k['gamma']) * max(min(b, zw) - t, 0.) + gs * max(b - max(t, zw), 0.)
            t += h
            if t >= z:
                break
        return p
    for i in range(n):
        x = (i + .5) * dx
        z = z_t + (zb - z_t) * x / xb
        k = _camada_em(camadas, z)
        ds = Lp / n
        C += float(k.get('c') or 0.) * ds
        phi_L += float(k['phi']) * ds
        U += gamma_w * max(z - zw, 0.) * ds
        G += peso_col(z) * dx
    G += float(q) * xb
    phi = math.radians(phi_L / Lp)
    # empuxo ativo no plano do bulbo, sem tração (Coulomb com δ1, parcela de c' de `pressoes.termo_c_ativo`)
    from estructo.fundacoes.cortinas.motor import empuxo as EM
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    d1 = _phi_medio(camadas, zb) if delta1 is None else float(delta1)
    r1 = math.radians(d1)
    E1, m = 0., 400
    for i in range(m):
        z1, z2 = zb * i / m, zb * (i + 1) / m
        zc = (z1 + z2) / 2.
        k = _camada_em(camadas, zc)
        dl = min(d1, float(k['phi']))
        Ka = EM.ka_coulomb(float(k['phi']), dl) if float(k['phi']) > 0. else 1.
        sv = float(q) + peso_col(zc) - gamma_w * max(zc - zw, 0.)
        E1 += max(Ka * sv - float(k.get('c') or 0.) * PR.termo_c_ativo(float(k['phi']), dl, 'Coulomb') / math.cos(math.radians(dl)), 0.) * (z2 - z1)
    U1 = .5 * gamma_w * max(zb - zw, 0.) ** 2
    U0 = .5 * gamma_w * max(z_t - zw, 0.) ** 2
    r = math.radians(float(delta))
    s_, c_ = math.sin(th + phi), math.cos(th + phi)
    A = C * math.cos(th) + U * math.sin(th) - E1 * math.cos(r1) + float(E_A) * math.cos(r) + U0 - U1
    B = G + E1 * math.sin(r1) - float(E_A) * math.sin(r) + C * math.sin(th) - U * math.cos(th)
    # Q·s_ + A = F·cos α + Σ Fj·cos αj; Q·c_ + F·sen α + Σ Fj·sen αj = B
    for aj, Fj in outras or ():
        A -= float(Fj) * math.cos(math.radians(float(aj)))
        B -= float(Fj) * math.sin(math.radians(float(aj)))
    Q = (B * math.cos(a) - A * math.sin(a)) / (c_ * math.cos(a) + s_ * math.sin(a))
    F = Q * s_ + A
    F /= math.cos(a)
    Fm = F * float(linha['s_t'])
    return dict(theta=th, G=G, C=C, EA1=E1, delta1=d1, phi=math.degrees(phi), Q=Q, F=F, F_max=Fm, FS=None if not T else max(Fm, 0.) / float(T), x_b=xb, z_b=zb)


def pe_teorico(elu, z_f, z_pe):
    """Pé teórico da cunha: o primeiro ponto de cortante nulo abaixo do fundo (M máximo do trecho enterrado), na viga da fase; sem troca de sinal, o pé da estaca (D-175)."""
    zs, Vs = elu['z_V'], elu['V']
    for (z1, v1), (z2, v2) in zip(zip(zs, Vs), zip(zs[1:], Vs[1:])):
        if z2 > z_f and v1 * v2 <= 0.:
            return float(z1 + (z2 - z1) * (0. if v1 == v2 else v1 / (v1 - v2)))
    return float(z_pe)


def verificar_kranz(segment, linha, k, casos):
    """Check de estabilidade interna da linha k. `casos`: [dict(fase, T, z_t, E_A, outras, q, na_contido)] das fases com a linha; q e NA da etapa (item 8.53a), `outras` = [(número, linha, T)] presentes na fase; governa o menor FS. Linhas incluídas pela regra de `linha_incluida` (D-181); o plano composto de Ranke & Ostermayer fica fora."""
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    so = segment['soil']
    cam = PR.camadas_trecho(segment)
    c = segment['cortina']
    exig = fs_kranz_exigido(linha, segment['criteria']['cortina']['talude'])
    txt = lambda v, n=2: f'{v:.{n}f}'.replace('.', ',')
    pior = None
    por_fase = {}
    for cs in casos:
        dl = float(so.get('delta') or 0.) if segment['criteria'].get('method') == 'Coulomb' else 0.      # Rankine: empuxo horizontal, δ = 0
        inc = [(m, lm, Tm) for m, lm, Tm in cs.get('outras') or () if linha_incluida(linha, lm, cam)]
        na_ = cs['na_contido'] if 'na_contido' in cs else c.get('na_contido')
        z_w = None if na_ is None else max(P.cota_topo_cortina(segment) - float(na_), 0.)
        r = kranz(linha, cam, float((cs['q'] if 'q' in cs else so.get('q')) or 0.), cs['z_t'], cs['E_A'] / math.cos(math.radians(dl)), dl, T=cs['T'], z_w=z_w, outras=[(lm['alpha'], Tm / float(lm['s_t'])) for m, lm, Tm in inc])
        r['incluidas'] = [m for m, _, _ in inc]
        if r['FS'] is not None:
            por_fase[cs['fase']] = r['FS']      # item 8.56
        if r['FS'] is not None and (pior is None or r['FS'] < pior[0]['FS']):
            pior = (r, cs)
    if pior is None:
        return None
    r, cs = pior
    fm = lambda v: txt(_U.vt(v, 'forca_m'), _U.ct(1))          # item 8.78b: forças por metro de cortina
    det = (f'FS = F_máx/T = {fm(r["F_max"])}/{fm(cs["T"])} = {txt(r["FS"])}, mínimo {txt(exig)}; fase "{cs["fase"]}", pé teórico z = {txt(cs["z_t"])} m, centro do bulbo em x = {txt(r["x_b"])} e z = {txt(r["z_b"])} m; '
           f'G = {fm(r["G"])}, C = {fm(r["C"])}, E_A1 = {fm(r["EA1"])}, E_A = {fm(cs["E_A"])} {_U.ut("forca_m")}; ' + (f'desconta as forças das linhas {", ".join(map(str, r["incluidas"]))}, regra da ajuda do GEO5, hipótese a confirmar (D-181).' if r['incluidas'] else 'sem desconto de outras linhas.'))
    return _ck(f'Tirante linha {k}: estabilidade interna (Kranz)', _est(r['FS'] >= exig - 1e-9), r['FS'], exig, det, 'Kranz (1953); EAB; FS: NBR 11682:2009, Tabela 3; NBR 5629:2018, B.2.2', grupo_tirante='geotecnia', por_fase=por_fase)


def fs_kranz_exigido(linha, crit_talude):
    """FS da estabilidade interna: Tabela 3 da NBR 11682:2009, que vale para a estabilidade interna e a externa; provisório com tirantes, NBR 5629:2018, B.2.2."""
    if linha['carater'] != 'permanente':
        return float(crit_talude['fs_provisoria_tirantes'])
    return P.fs_minimo_talude(crit_talude['nivel_vidas'], crit_talude['nivel_danos'], crit_talude['variabilidade'])


def esforcos_longarina(P_, s_t, L, n_vaos, offsets=None, m=40):
    """M e V máximos em módulo da viga contínua de n vãos iguais L com cargas pontuais P_ a cada s_t: três momentos com carga pontual (Süssekind, v. 2): M_{i−1} + 4·M_i + M_{i+1} = −ΣP·a·(L² − a²)/L² dos dois vãos, a medido do apoio extremo do vão.
    A posição do primeiro tirante não é dada: envoltória em `offsets` (padrão: 40 posições dentro de s_t e, para cada vão, a que põe carga no meio dele)."""
    n = int(n_vaos)
    Lt = n * float(L)
    M_max, V_max, Ma, Mv = 0., 0., 0., 0.
    if offsets is None:
        m_ = int(max(40, math.ceil(s_t / (L / 16.))))     # passo de no máximo L/16 ao longo de s_t
        offsets = sorted({round(s_t * i / m_, 9) for i in range(m_)} | {round(((i + .5) * L) % s_t, 9) for i in range(n)})
    for off in offsets:
        xs = []
        x = float(off)
        while x < Lt - 1e-9:
            xs.append(x)
            x += float(s_t)
        rhs = np.zeros(max(n - 1, 0))
        for x in xs:
            i = min(int(x / L), n - 1)
            a = x - i * L
            b = L - a
            if i >= 1:           # apoio à esquerda do vão i, índice i − 1 em rhs: a medido do apoio da direita
                rhs[i - 1] -= P_ * b * (L * L - b * b) / (L * L)
            if i <= n - 2:       # apoio à direita
                rhs[i] -= P_ * a * (L * L - a * a) / (L * L)
        if n > 1:
            A = 4. * np.eye(n - 1) + np.eye(n - 1, k=1) + np.eye(n - 1, k=-1)
            Mi = [0.] + list(np.linalg.solve(A, rhs)) + [0.]
        else:
            Mi = [0., 0.]
        for i in range(n):
            cargas = [(x - i * L) for x in xs if i * L - 1e-9 <= x < (i + 1) * L - 1e-9]
            V0 = (Mi[i + 1] - Mi[i]) / L + sum(P_ * (L - a) / L for a in cargas)
            pontos = sorted(set([0., L] + cargas))
            for x in pontos:
                Mx = Mi[i] + V0 * x - sum(P_ * (x - a) for a in cargas if a < x)
                Ma = max(Ma, abs(Mi[i]), abs(Mi[i + 1]))
                if 0. < x < L:
                    Mv = max(Mv, abs(Mx))
                M_max = max(M_max, abs(Mx))
            V_max = max(V_max, abs(V0), abs(V0 - P_ * len(cargas)))
    return dict(M=M_max, V=V_max, M_apoio=Ma, M_vao=Mv)


GAMMA_ACO = 7850.         # kg/m³ (NBR 6118:2026, 8.3.2: aço de armadura ativa e passiva)


D_B_DESENHO = .15      # m: só para o desenho, quando o bulbo não foi informado; o arrancamento fica Não verificado


EMBUTIMENTO_LONGARINA = 0.10    # m que a longarina entra na estaca a partir da face dela (Eng. Rodrigo, 28/11/2026, no
                                # 3D de armaduras: «a longarina entra 10 cm na estaca»; antes a face interna ia ao eixo)


def area_embutida(estacas, L, b, embutimento=None):
    """Área em planta (m²) das estacas dentro da longarina (item 8.54, D-187): a faixa vai do eixo das estacas até b para o lado escavado, de t = 0 a L. `estacas` = [(t, D)]. Integração numérica da profundidade da união dos meios círculos: cobre as pontas, que ficam meio fora de L, a lente das secantes, que conta uma vez, e a viga mais fina que o raio.
    `embutimento` (m): a face interna da longarina fica a esse tanto para dentro da face da estaca (R − embutimento do eixo), e só o segmento de círculo além dela conta; None = face interna no eixo (o item 8.54 do app)."""
    if not estacas:
        return 0.
    D_min = min(d for _, d in estacas)
    n = max(int(math.ceil(float(L) / (D_min / 400.))), 2)
    dt = float(L) / n
    zs = (np.arange(n) + .5) * dt
    prof = np.zeros(n)
    for t, d in estacas:
        r = d / 2.
        i0, i1 = max(int((t - r) / dt) - 1, 0), min(int((t + r) / dt) + 2, n)
        if i1 > i0:
            recuo = 0. if embutimento is None else max(r - float(embutimento), 0.)
            prof[i0:i1] = np.maximum(prof[i0:i1], np.sqrt(np.maximum(r * r - (zs[i0:i1] - t) ** 2, 0.)) - recuo)
    return float(np.sum(np.clip(prof, 0., float(b))) * dt)


def pecas_quantitativo(segment, L, g):
    """`pecas_linhas` com os descontos do concreto da viga de ancoragem: o que fica dentro das estacas e da vedação (D-187). `g`: `geometria_trecho`. O mesmo número no Quantitativo, no IFC e no 3D."""
    from estructo.fundacoes.cortinas.motor.cortina import detalhamento as DC
    c = segment['cortina']
    out = pecas_linhas(segment, L, estacas=[(float(q['t']), float(q.get('D') or g['D'])) for q in g['estacas']])
    Hw = DC.altura_vedacao(segment)
    if Hw <= 1e-9:
        return out
    e, R = float(c['vedacao']['espessura']), float(g['D']) / 2.
    plano = e * float(L) - (int(g['n']) - 1) * DC.area_segmento(R, e)
    arr = float(P.cota_arrasamento(segment))
    topo = float(P.cota_topo_cortina(segment))
    for lin in out['linhas']:
        lg = lin['longarina']
        if not lg:
            continue
        cota = topo - lin['z']
        dz = min(arr, cota + lg['h'] / 2.) - max(arr - Hw, cota - lg['h'] / 2.)
        # a vedação vai de −R a −R + e, com w para o solo contido, e a viga, de −R + emb − b a −R + emb
        face = -R + EMBUTIMENTO_LONGARINA
        dw = min(-R + e, face) - max(-R, face - lg['b'])
        if dz > 0. and dw > 0.:
            lg['volume_vedacao'] = max(plano, 0.) * (dw / e) * dz
            lg['volume'] = lg['volume'] - lg['volume_vedacao']
    out['longarina_volume'] = sum(x['longarina']['volume'] for x in out['linhas'] if x['longarina'])
    return out


def pecas_linhas(segment, L, estacas=None):
    """As linhas como peças no trecho de comprimento L (item 8.47i). n = menor inteiro com L/n ≤ s_t, tirantes a L/n, o primeiro a meio vão. Comprimento = livre + bulbo, sem a ponta de protensão, que depende do executor. Longarina na linha abaixo da viga, em L, entrando EMBUTIMENTO_LONGARINA na estaca a partir da face dela (Eng. Rodrigo, 28/11/2026; antes, a face interna no eixo, item 8.54, D-187): `estacas` = [(t, D)] desconta do volume o que fica dentro delas. Fôrma: a frente e as duas pontas; atrás ficam as estacas e o solo. Devolve dict(linhas, n, comprimento, massa, perfuracao, longarina_volume, longarina_forma)."""
    from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG
    linhas, z_viga = [], VG.z_arrasamento(segment)
    for k, l in enumerate(segment['cortina'].get('linhas_tirante') or ()):
        n = max(int(math.ceil(float(L) / float(l['s_t']) - 1e-9)), 1)
        Lt = float(l['L_l']) + float(l['L_b'])
        ms = float(l['A_s']) * 1e-6 * Lt * GAMMA_ACO
        lg = None
        if float(l['z']) > z_viga + 1e-3:
            s = secao_longarina(l, segment)
            bruto = float(s['b']) * float(s['h']) * float(L)
            dentro = float(s['h']) * area_embutida(estacas or (), float(L), float(s['b']), EMBUTIMENTO_LONGARINA)
            lg = dict(b=float(s['b']), h=float(s['h']), comprimento=float(L), volume_sem_desconto=bruto, volume_embutido=dentro, volume_vedacao=0., volume=bruto - dentro, forma=float(s['h']) * float(L) + 2. * float(s['b']) * float(s['h']))
        linhas.append(dict(linha=k + 1, z=float(l['z']), alpha=float(l['alpha']), n=n, espacamento=float(L) / n, L_l=float(l['L_l']), L_b=float(l['L_b']), comprimento_um=Lt, comprimento=n * Lt,
                           A_s=float(l['A_s']), D_b=float(l.get('D_b') or D_B_DESENHO), massa_um=ms, massa=n * ms, longarina=lg, posicoes=[(j + .5) * float(L) / n for j in range(n)]))
    return dict(linhas=linhas, n=sum(x['n'] for x in linhas), comprimento=sum(x['comprimento'] for x in linhas), massa=sum(x['massa'] for x in linhas), perfuracao=sum(x['comprimento'] for x in linhas),
                longarina_volume=sum(x['longarina']['volume'] for x in linhas if x['longarina']), longarina_forma=sum(x['longarina']['forma'] for x in linhas if x['longarina']))


def secao_longarina(linha, segment):
    """Seção da longarina: a informada na linha (`longarina`: b, h, c) ou, por padrão, concreto na largura da estaca (decisão do engenheiro, Q8), h 0,60 m (não normativo) e o cobrimento da viga."""
    c = segment['cortina']
    s = dict(b=float(c['D']), h=.6, c=float(c['viga']['cobrimento']))
    s.update(linha.get('longarina') or {})
    return s


def verificar_longarina(segment, linha, k, Rd_m, L, n_vaos, secao):
    """Longarina da linha k, ou a viga de coroamento se a linha está na altura dela: flexão horizontal e cortante com as cargas pontuais T·cos α = Rd_m·s_t (NBR 6118:2026, 17.2 e 17.4). Dá a armadura necessária: a seção é informada, as barras saem no detalhamento."""
    from estructo.fundacoes.cortinas.motor import dimensionamento as DM
    from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
    m = segment['materials']
    b, h, c = float(secao['b']), float(secao['h']), float(secao['c'])
    Pd = float(Rd_m) * float(linha['s_t'])
    ef = esforcos_longarina(Pd, float(linha['s_t']), float(L), n_vaos)
    d = b - c - .01 - .01
    fl = DM.flexao_simples(ef['M'], h, d, m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
    rv = CC.resistencias(h, d, 0., m['fck'], min(m['fyk'], 500.), m['gamma_c'], m['gamma_s'])
    txt = lambda v, n=2: f'{v:.{n}f}'.replace('.', ',')
    nome = f'{secao["nome"]} da linha {k}'
    ok = fl['As'] is not None and fl['ok']
    det_f = (f'P_d = {txt(_U.vt(Pd, "forca"), _U.ct(1))} {_U.ut("forca")} a cada {txt(float(linha["s_t"]))} m, vão {txt(float(L))} m: '
             f'Md = {txt(_U.vt(ef["M"], "momento"), _U.ct(1))} {_U.ut("momento")}; seção girada bw = {txt(h)} m, d = {txt(d, 3)} m: '
             + (f'As necessária por face = {txt(fl["As"] * 1e4)} cm²' if fl['As'] is not None else 'momento acima do bloco comprimido: aumentar a seção'))
    Asw = max(ef['V'] - rv['Vc'], 0.) / (.9 * d * min(m['fyk'], 500.) * 1000. / m['gamma_s']) * 1e4
    det_v = (f'VSd = {txt(_U.vt(ef["V"], "forca"), _U.ct(1))} {_U.ut("forca")}; VRd2 = {txt(_U.vt(rv["VRd2"], "forca"), _U.ct(1))} {_U.ut("forca")}; '
             f'Asw/s necessária = {txt(Asw)} cm²/m')
    return [_ck(f'{nome}: flexão horizontal', _est(ok), ef['M'], None, det_f, 'NBR 6118:2026, 17.2; três momentos', elemento='tirante', grupo_tirante='estrutura'),
            _ck(f'{nome}: cortante', _est(ef['V'] <= rv['VRd2'] + 1e-9), ef['V'], rv['VRd2'], det_v, 'NBR 6118:2026, 17.4.2.2', elemento='tirante', grupo_tirante='estrutura')]


def instalar_linha(fases, k, linha):
    """Item 8.53b (D-183): a linha entra na etapa k e segue nas seguintes; quem já a tem fica como está."""
    for f in fases[k:]:
        f.setdefault('apoios', [])
        if not any(a.get('linha') == linha for a in f['apoios']):
            f['apoios'].append(dict(tipo='tirante', linha=int(linha)))


def tirar_linha(fases, k, linha):
    """A linha sai da etapa k em diante: é a retirada na obra. Nas anteriores, fica."""
    for f in fases[k:]:
        f['apoios'] = [a for a in f.get('apoios') or [] if a.get('linha') != linha]


def linhas_da_etapa(cortina, k):
    """Números das linhas que entram na etapa k: as que ela tem, e a anterior não."""
    fs = cortina.get('fases') or []
    tem = {a.get('linha') for a in fs[k].get('apoios') or [] if a.get('linha')}
    antes = {a.get('linha') for a in fs[k - 1].get('apoios') or [] if a.get('linha')} if k else set()
    return sorted(tem - antes)


def gravar_linhas_da_etapa(cortina, k, novas, origem):
    """Grava as linhas da etapa k vindas da tabela. `novas`: as linhas; `origem`: o número de cada uma, ou None se é nova. A linha que sumiu da tabela é apagada, e as seguintes são renumeradas em todas as etapas; a nova vai para o fim e entra da etapa k em diante."""
    linhas = cortina.setdefault('linhas_tirante', [])
    fs = cortina.get('fases') or []
    for n_, l in zip(origem, novas):
        if n_ is not None:
            linhas[n_ - 1] = l
    fora = sorted(set(linhas_da_etapa(cortina, k)) - {n_ for n_ in origem if n_ is not None}, reverse=True)
    for n_ in fora:
        del linhas[n_ - 1]
        for f in fs:
            f['apoios'] = [a for a in f.get('apoios') or [] if a.get('linha') != n_]
            for a in f['apoios']:
                if a.get('linha') and a['linha'] > n_:
                    a['linha'] -= 1
    for n_, l in zip(origem, novas):
        if n_ is None:
            linhas.append(l)
            instalar_linha(fs, k, len(linhas))


def gerar_fases(segment, folga=None):
    """Fases por linha, na ordem das profundidades: escava até `folga` abaixo da linha, instala a linha, e a última fase escava até o fundo com todas (NBR 11682:2009, 8.3 g: descer só depois de protender os níveis de cima).
    Linha cuja escavação passa de H entra na fase final. Fases editáveis; os demais campos vêm dos padrões das fases novas."""
    c = segment['cortina']
    H = float(c['H'])
    linhas = c.get('linhas_tirante') or []
    if folga is None:
        folga = float(segment['criteria']['cortina']['tirantes']['folga_fase'])
    ordem = sorted(range(len(linhas)), key=lambda k: float(linhas[k]['z']))
    ap = lambda ks: [dict(tipo='tirante', linha=k + 1) for k in ks]
    fases, feitas, esc = [], [], 0.
    for k in ordem:
        alvo = round(float(linhas[k]['z']) + folga, 6)
        if alvo >= H:
            if esc < H:
                fases.append(dict(nome=f'{len(fases) + 1}: escavação até {_m(H)} m', final=False, cota_escavacao=H, apoios=ap(feitas)))
                esc = H
            feitas.append(k)
            continue
        if alvo > esc:
            fases.append(dict(nome=f'{len(fases) + 1}: escavação até {_m(alvo)} m', final=False, cota_escavacao=alvo, apoios=ap(feitas)))
            esc = alvo
        feitas.append(k)
        fases.append(dict(nome=f'Tirante {k + 1}', final=False, cota_escavacao=esc, apoios=ap(feitas)))
    fases.append(dict(nome='Final', final=True, cota_escavacao=None, apoios=ap(feitas)))
    if len(fases) > P.FASES_MAX:
        raise ValueError(f'As linhas de tirantes pedem {len(fases)} fases; o limite é {P.FASES_MAX}.')
    return fases


def _m(v):
    return f'{v:.2f}'.replace('.', ',')
