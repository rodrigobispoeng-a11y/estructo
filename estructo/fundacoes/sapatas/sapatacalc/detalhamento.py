"""Bielas e tirantes, pressão de contato do pilar, ancoragem das armaduras e arranque dos pilares
(NBR 6118:2026, 21.2.1, 22.3, 22.6.3 e 22.6.4; 9.3 e 9.4). Funções puras, em kN, m e kPa;
áreas de aço em m².

Modelo de bielas (Lebelle, 1936, apud Bastos, 2019, 1.6.6), escrito por equilíbrio em cada
direção para aceitar momentos: metade da sapata de cada lado do centroide do pilar; a reação
líquida dessa metade, F, aplicada no seu centro de pressões x_R, sobe pela biela até o nó sob a
parcela da carga do pilar desse lado (centroide x_n). Com braço d, o tirante é T = F·|x_R − x_n|/d
e a inclinação da biela é tg θ = d/|x_R − x_n|. Para carga centrada e pressão uniforme resulta a
expressão clássica T = P·(A − ap)/(8d).
"""
from math import inf
from . import rules

EPS = 1e-9


def tirante(F, x_reacao, x_no, d):
    """Tirante e biela de uma metade. Devolve dict com tg θ real e T. Com tg θ > 2 (22.3.1), o
    braço horizontal é tomado como d/2 (T maior, a favor da segurança)."""
    dx = abs(x_reacao-x_no)
    tg = d/dx if dx > EPS else inf
    dx_calc = max(dx, d/rules.TG_BIELA[1])
    return dict(F=F, x_reacao=x_reacao, x_no=x_no, dx=dx, tg=tg, T=max(F, 0.)*dx_calc/d,
                limitado=dx < d/rules.TG_BIELA[1])


def pressao_linear(N, largura, e):
    """(α, β, t0, t1): q(t) = α + β·t (kN/m, t a partir do centro) só de compressão em [t0, t1], com resultante N em e.
    Até |e| = b/6, o trapézio N/b + 12·N·e·t/b³ na largura toda; daí em diante a ponta levanta e fica o triângulo de
    comprimento 3·(b/2 − |e|) junto à borda carregada, com q = 2·N/[3·(b/2 − |e|)] nela (o solo não traciona)."""
    if abs(e) <= largura/6:
        return N/largura, 12*N*e/largura**3, -largura/2, largura/2
    c = max(3*(largura/2-abs(e)), 1e-6*largura)      # resultante na borda ou fora dela: carga na borda
    sinal = 1 if e > 0 else -1
    borda, pe = sinal*largura/2, sinal*(largura/2-c)
    beta = sinal*2*N/c**2
    return -beta*pe, beta, min(pe, borda), max(pe, borda)


def resultante_linear(N, largura, e, a0, a1):
    """Força e centro de pressões de `pressao_linear` em [a0, a1] (t a partir do centro)."""
    al, be, t0, t1 = pressao_linear(N, largura, e)
    r0, r1 = max(a0, t0), min(a1, t1)
    if r1 <= r0:
        return 0., (a0+a1)/2
    # integrais em u = t − r0, onde q = q0 + β·u: sem perda de algarismos no triângulo curto
    q0, u = al+be*r0, r1-r0
    F = q0*u+be*u**2/2
    S = q0*u**2/2+be*u**3/3
    return F, (r0+S/F if abs(F) > EPS else (a0+a1)/2)


def tensoes_nos(Nd, area_pilar, area_contato, tg_min, mat):
    """Nó superior (CCC, sob o pilar) e nó inferior (CTT, junto ao tirante): σ = Nd/(A·sen²θ)
    (Bastos, 2019, eq. 1.34), comparadas a fcd1 e fcd2 (22.3.2)."""
    sen2 = 1. if tg_min == inf else tg_min**2/(1+tg_min**2)
    av2 = rules.alfa_v2(mat.fck)
    return dict(sen2=sen2,
                sigma_sup=Nd/(area_pilar*sen2), fcd1=rules.FCD1*av2*mat.fcd,
                sigma_inf=Nd/(area_contato*sen2), fcd2=rules.FCD2*av2*mat.fcd)


def pressao_contato(Nd, pilar, B, L, mat, h=None, Mx=0., My=0.):
    """21.2.1 (NBR 6118:2026, p. 177): FRd = Ac0·fcd·√(Ac1/Ac0) ≤ 3,3·fcd·Ac0, com Ac1 «de mesma
    forma e mesmo centro de gravidade que Ac0, inscrita na área Ac2» (a base, no mesmo plano de
    Ac0) e, com Ac0 retangular, «a proporção a ser considerada entre os lados não pode ser maior
    que 2»: os lados considerados são a0 = mín(ap; 2·bp) e b0 = mín(bp; 2·ap), e Ac1 é o
    homotético desse retângulo, inscrito na base. A NBR não diz o que vale para o restante da
    área do pilar; aqui FRd = máx(Ac0·fcd; FRd do retângulo a0 × b0), isto é, sem aumento para a
    parte que excede a proporção 2 (a expressão com Ac1 = Ac0 dá Ac0·fcd). Ac0 não retangular
    (equivalente) entra pela área real, na proporção do retângulo equivalente.

    `h` não é usado: o EC2:2004, 6.7(3), limita Ac1 pela altura (a1 ≤ ap + h), mas a NBR não
    (divergência registrada, limite não aplicado). Com Mx ou My (carga não uniforme), 21.2.1 manda
    reduzir os valores, sem dar o método: `nao_uniforme` = True e o aviso fica no texto, sem
    redução inventada. Fretagem (Leonhardt): Rst = 0,25·Nd·(1 − a0/a1) em cada direção, com o
    espraiamento limitado à altura da sapata, a1 ≤ a0 + h (0.7.20, auditoria EST-06: além disso a
    tração transversal é a da malha inferior, o tirante de Blévot, e não pede armadura no topo)."""
    p = pilar
    a0, b0 = min(p.bx, 2*p.by), min(p.by, 2*p.bx)
    k = max(min(2*min(B/2-p.x, p.x+B/2)/a0, 2*min(L/2-p.y, p.y+L/2)/b0), 1.)
    a1, b1 = k*a0, k*b0
    forma = p.area/(p.bx*p.by)
    ac0 = p.area
    ac0_ef = a0*b0*forma
    ac1 = a1*b1*forma
    frd = max(ac0*mat.fcd, min(ac0_ef*mat.fcd*(ac1/ac0_ef)**.5, 3.3*mat.fcd*ac0_ef))
    a1f, b1f = (a1, b1) if h is None else (min(a1, a0+h), min(b1, b0+h))
    rst_x = .25*max(Nd, 0.)*(1-a0/a1f)
    rst_y = .25*max(Nd, 0.)*(1-b0/b1f)
    # fretagem só quando a pressão no pilar passa de fcd ou o FRd adotado conta com Ac1 > Ac0 (0.7.26)
    fretagem = max(Nd, 0.)/ac0 > mat.fcd*(1+1e-9) or frd > ac0*mat.fcd*(1+1e-9)
    return dict(Nd=Nd, Ac0=ac0, Ac0_ef=ac0_ef, a0=a0, b0=b0, Ac1=ac1, a1=a1, b1=b1, FRd=frd,
                sigma_c=max(Nd, 0.)/ac0, fcd=mat.fcd, fretagem=fretagem,
                frd_ac0=frd <= ac0*mat.fcd*(1+1e-9),
                ok=Nd <= frd+1e-9, proporcao_limitada=a0 < p.bx-1e-12 or b0 < p.by-1e-12,
                nao_uniforme=abs(Mx) > 1e-6 or abs(My) > 1e-6,
                Rst_x=rst_x, Rst_y=rst_y, As_fret_x=rst_x/mat.fyd, As_fret_y=rst_y/mat.fyd, a1_fret=a1f, b1_fret=b1f)


def ancoragem_flexao(c, h, cover, phi_mm, mat, razao, z_barra, h_borda=None):
    """Ancoragem das barras da malha junto à borda (CEB-70; Bastos, 2019, 1.6.5.2 e Exemplo 1),
    leitura que governa o estado: com c > h, ℓb conta a partir da seção a h da face do pilar até
    a ponta da perna vertical (disponível (c − h − cobrimento) + (h − 2·cobrimento)); com c ≤ h,
    da face do pilar, (c − cobrimento) + (h − 2·cobrimento); α = 1 e a perna contada no comprimento. Na
    trapezoidal a perna fica na borda, com h_borda = h0.

    Também: (i) o gancho a 90° (9.4.2.3, Tabela 9.1) — a perna h_borda − 2c deve comportar a
    ponta reta de 8Ø mais a curva (8Ø + D/2 + Ø); falha → ok False; (ii) uma verificação só
    informativa (`estrita`): α = 0,7 com gancho (9.4.2.5: cobrimento normal ao plano do gancho
    ≥ 3Ø; senão α = 1) e ℓb,nec contado só no trecho reto até o início do gancho, sem a perna (da
    seção a h da face se c > h, da face do pilar se c ≤ h, até c + Ø + D/2 da borda). Essa medida
    é interpretação de literatura, não texto da NBR: a 9.4.2.5 não diz de onde nem até onde se mede
    ℓb,nec com gancho. η1 pela Tabela 8.2; fyk fora de CA-25/50/60 → ok None (não verificado).
    CA-25 (barras lisas): gancho semicircular obrigatório (9.4.2.1 a) e 9.4.2.3); o gancho a 90°
    detalhado não se aplica → ok None (não verificado), com o motivo."""
    e1 = rules.eta1(mat.fyk)
    perna = (h if h_borda is None else h_borda)-2*cover
    # trecho reto horizontal até a borda (menos o cobrimento) + perna vertical (0.7.26: com c ≤ h
    # mede-se da face do pilar, como a regra declarada; antes contava só a perna)
    reto_h = (c-h if c > h else c)-cover
    disp = reto_h+perna
    regra = ('c > h: da seção a h da face até a ponta da perna vertical' if c > h else
             'c ≤ h: da face do pilar até a ponta da perna vertical')
    if e1 is None:
        return dict(c=c, perna=perna, reto=reto_h, disponivel=disp, regra=regra, ok=None, eta1=None, lb_nec=None,
                    motivo=f'fyk = {mat.fyk:g} MPa fora de CA-25, CA-50 e CA-60: η1 (9.3.2.1) e o pino '
                           'dos ganchos (Tabela 9.1) indefinidos')
    if rules.barra_lisa(mat.fyk):
        return dict(c=c, perna=perna, reto=reto_h, disponivel=disp, regra=regra, ok=None, eta1=None, lb_nec=None,
                    motivo='CA-25 (barras lisas): ancoragem obrigatoriamente com gancho (9.4.2.1 a)) e, '
                           'nas barras lisas, gancho semicircular (9.4.2.3); o gancho a 90° detalhado pelo '
                           'SapataCalc não é permitido, e a ancoragem e o gancho não são verificados')
    boa = rules.boa_aderencia(z_barra, h)
    fb = rules.fbd(mat.fck, mat.gamma_c, phi_mm, boa, e1)
    lb = rules.lb_basico(phi_mm, mat.fyd/1000, fb)
    r = min(max(razao, 0.), 1.)
    nec = rules.lb_necessario(lb, phi_mm, 1., r)
    D = rules.pino_gancho(phi_mm, mat.fyk)
    perna_min = rules.perna_minima_gancho(phi_mm, mat.fyk)
    ok_gancho = None if perna_min is None else perna >= perna_min-1e-9
    phi = phi_mm/1000
    alfa_e = .7 if cover >= 3*phi-1e-12 else 1.
    estrita = None
    if D is not None:
        reto = (c-h if c > h else c)-cover-phi-D/2
        nec_e = rules.lb_necessario(lb, phi_mm, alfa_e, r)
        estrita = dict(alfa=alfa_e, lb_nec=nec_e, reto=reto, ok=nec_e <= reto+1e-9,
                       inicio='seção a h da face' if c > h else 'face do pilar')
    ok_lb = nec <= disp+1e-9
    return dict(c=c, fbd=fb, boa=boa, lb=lb, alfa=1., eta1=e1, razao=razao, lb_nec=nec, disponivel=disp,
                regra=regra, ok_lb=ok_lb, perna=perna, reto=reto_h, perna_min=perna_min, D=D, ok_gancho=ok_gancho,
                ok=None if ok_gancho is None else (ok_lb and ok_gancho), estrita=estrita)


def arranque(phi_mm, d, mat):
    """Arranque do pilar (22.6.4.1.2): barras comprimidas, retas (α = 1; ganchos não contam na
    compressão, 9.4.2.1), boa aderência (verticais), As,calc/As,ef = 1 (a favor da segurança).
    η1 pela categoria do aço (o mesmo aço da sapata); None se indefinido."""
    e1 = rules.eta1(mat.fyk)
    if e1 is None:
        return None
    fb = rules.fbd(mat.fck, mat.gamma_c, phi_mm, True, e1)
    lb = rules.lb_basico(phi_mm, mat.fyd/1000, fb)
    nec = rules.lb_necessario(lb, phi_mm, 1., 1.)
    return dict(phi=phi_mm, fbd=fb, lb=lb, lb_nec=nec, disponivel=d, ok=nec <= d+1e-9)
