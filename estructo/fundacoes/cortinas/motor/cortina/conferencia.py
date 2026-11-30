"""Conferência da ficha (item 8.37g; decisão do engenheiro em 2026-10-30): os resultados do equilíbrio da
cortina na forma do cálculo manual dos livros (Hachich et al.; Alonso; Das, cap. 9): figuras do diagrama de
pressões por metro de cortina (área, força, braço até o ponto C, momento), totais Ea, Ep, Ma, Mp e
FS = Mp/Ma; d = z0 − H, ficha de cálculo, ×1,2 e ficha adotada; Mk, Vk e C por metro e por estaca; pressões
em kPa nos pontos-chave. Cálculo puro, sem Streamlit e só leitura: os diagramas são os de `pressoes` e
`largura`, a ficha é a de `ficha`, os esforços os de `esforcos`.

Ponto C (onde se somam os momentos):
- Blum com ficha calculada: C = z0 (ponto de rotação). ΣM(z0) = 0 com passivo/Fp ⇔ Mp/Ma = Fp;
- ficha imposta: C = pé imposto; FS = Mp/Ma é o da verificação manual ao tombamento no pé, SEM o acréscimo de
  1,2. `FS_criterio` = o FS do critério do app (`ficha.FS_obtido`; em Blum, com o ×1,2 no pé imposto);
- método completo: C = pé adotado, e o FS é informativo: o critério do método é o equilíbrio ΣH = ΣM = 0 com
  a inversão das pressões (z0, pé e R aparecem à parte).
O FS manual NÃO é o critério do trecho (o estado da ficha vem de `ficha`, com o ×1,2 em Blum, a contraforça e o γ):
por isso a conferência não diz "atende"; mostra o FS manual, o Fp exigido e o estado da ficha lado a lado.
Com ficha imposta, z0 e d são os do equilíbrio com o Fp exigido (podem passar do pé imposto: é a ficha necessária).
Item 8.40c (D-159): `fs_tg` = Fs equivalente sobre tg φ' (informativo, `fs_equivalente`).
Mp com o passivo PLENO (sem Fp) e Ma = ativo + água líquida (u_c − u_e). Por metro de cortina: nas larguras de
cálculo (`largura.por_estaca`) ÷ espaçamento entre armadas — na ESPACADA o passivo é o da largura efetiva
(Weißenbach, com muitos trechos: uma linha só, integrada). Fases com apoios: a ficha não sai desse equilíbrio
(viga sobre molas, D-153) — só os esforços por metro e por estaca.
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

TOL = 1e-9
MAX_LINHAS = 8                    # acima disso (Weißenbach) o lado vira uma linha integrada
FS_TG_FAIXA = (.3, 5.)            # faixa da busca do Fs equivalente sobre tg φ' (D-159)
PREFIXO = {'ativo': 'A', 'agua': 'W', 'passivo': 'P'}
AGUA = {'fundo': 'água no fundo de cálculo', 'seco': 'lado escavado seco', 'informado': 'NA informado'}
NOTA_APOIOS = ('Fase com apoios: a ficha não sai do equilíbrio-limite em balanço; esforços da viga sobre molas '
               'com apoios (D-153). Sem a tabela de empuxos e sem FS = Mp/Ma.')


def _unir(trechos):
    """Une trechos contíguos colineares (as quebras de `Diagrama` nem sempre mudam a reta)."""
    out = []
    for z1, z2, v1, v2 in trechos:
        if out:
            a1, a2, b1, b2 = out[-1]
            k0 = (b2 - b1) / (a2 - a1)
            k1 = (v2 - v1) / (z2 - z1)
            # (não une no zero: o corte no cruzamento de `_trechos` separa os dois sinais)
            if abs(b2 - v1) < 1e-7 and abs(k0 - k1) < 1e-7 and abs(v1) > 1e-7:
                out[-1] = (a1, z2, b1, v2)
                continue
        out.append((z1, z2, v1, v2))
    return out


def _trechos(diag, z_c):
    """Trechos do diagrama de 0 a z_c, cortados em z_c e no cruzamento de zero."""
    tr = []
    for z1, z2, v1, v2 in diag.trechos:
        if z1 >= z_c - TOL:
            break
        if z2 > z_c:
            v2 = v1 + (v2 - v1) * (z_c - z1) / (z2 - z1)
            z2 = z_c
        if v1 * v2 < 0:
            zm = z1 + (z2 - z1) * v1 / (v1 - v2)
            tr += [(z1, zm, v1, 0.), (zm, z2, 0., v2)]
        else:
            tr.append((z1, z2, v1, v2))
    return _unir(tr)


def _fig(lado, forma, z1, z2, base, forca, zc, z_c):
    braco = z_c - zc
    return dict(lado=lado, forma=forma, z1=z1, z2=z2, base=base, forca=forca, braco=braco, momento=forca * braco)


def _figuras(diag, lado, z_c):
    """Figuras (retângulo e triângulo por trecho) de um lado, com força (kN/m) e braço até C."""
    tr = [t for t in _trechos(diag, z_c) if abs(t[2]) > TOL or abs(t[3]) > TOL]
    if len(tr) > MAX_LINHAS:
        F = sum((b - a) * (p + q) / 2 for a, b, p, q in tr)
        M = sum((b - a) * ((p + q) / 2 * (z_c - (a + b) / 2) + (q - p) / 2 * (b - a) * -(1 / 6))
                for a, b, p, q in tr)
        return [dict(lado=lado, forma='integrado', z1=tr[0][0], z2=tr[-1][1], base=max(max(abs(t[2]), abs(t[3])) for t in tr),
                     forca=F, braco=M / F if abs(F) > TOL else 0., momento=M)]
    out = []
    for z1, z2, p, q in tr:
        h = z2 - z1
        menor = p if abs(p) <= abs(q) else q
        if abs(menor) > 1e-7:
            out.append(_fig(lado, 'retângulo', z1, z2, menor, menor * h, (z1 + z2) / 2, z_c))
        d = q - p
        if abs(d) > 1e-7:
            if abs(q) >= abs(p):       # maior embaixo: centroide a 2/3 do trecho
                out.append(_fig(lado, 'triângulo', z1, z2, q - menor, (q - menor) * h / 2, z1 + 2 * h / 3, z_c))
            else:
                out.append(_fig(lado, 'triângulo', z1, z2, p - menor, (p - menor) * h / 2, z1 + h / 3, z_c))
    return out


def _por_metro(pc, larg):
    """(ativo, água líquida, passivo) por metro de cortina (kPa = kN/m por metro)."""
    if larg is None:
        return pc.ativo, pc.u_contido - pc.u_escavado, pc.passivo
    e = LG.por_estaca(pc, larg)
    k = 1. / larg['espacamento_armadas']
    return e.ativo * k, (e.u_contido - e.u_escavado) * k, e.passivo * k


def _esforcos(esf, fi=None, esp=None):
    if esf is None or getattr(esf, 'estaca', None) is None:
        return []
    e, m = esf.estaca, esf.metro
    out = [dict(nome=k, rotulo=k, estaca=float(e[k]), metro=float(m[k]), unidade=u)
           for k, u in (('Mk', 'kN·m'), ('Md', 'kN·m'), ('Vk', 'kN'), ('Vd', 'kN'))]
    if fi is not None and getattr(fi, 'eq', None) is not None and esp:
        blum = fi.metodo_adotado == 'blum'
        R = float(fi.eq.C if blum else fi.eq.R)
        out.append(dict(nome='C', rotulo='C (contraforça de Blum)' if blum else 'R (abaixo de z0)',
                        estaca=R, metro=R / esp, unidade='kN'))
    return out


def _ficha_reduzida(seg, fi, g):
    """Ficha de equilíbrio-limite do método adotado com φd = atan(tg φ'/g) e c'/g em todas as camadas, dos dois lados,
    Fp = 1 e ficha calculada; o δ do passivo sai de φd (`pressoes`: mín(δ; φd/3)). Devolve `FichaAdotada`."""
    s = copy.deepcopy(seg)
    so = s['soil']
    for k in (so.get('layers') or []) + [so]:
        k['phi'] = math.degrees(math.atan(math.tan(math.radians(k['phi'])) / g))
        k['c'] = (k.get('c') or 0.) / g
    s['cortina']['ficha_modo'] = 'calculada'
    s['criteria']['cortina'].update(seguranca='Fp', Fp=1.)
    return FI.ficha_trecho(s, metodo=fi.metodo_adotado, s=fi.largura['s'] if fi.largura else None,
                           blum_informativo=False)


def fs_equivalente(seg, fi, tol=1e-3):
    """Fs equivalente sobre tg φ' (item 8.40c, D-159; informativo): o fator único g sobre tg φ' e c', dos dois lados, com
    Fp = 1, que leva o equilíbrio-limite do método adotado à ficha adotada, como o γM do EN 1997-1:2004, Anexo A
    (DA1-C2, DA3). A ficha cresce com g; raiz por bisseção (`ficha._brent`, as funções saltam nas interfaces). g < 1:
    a ficha adotada não fecha nem com os parâmetros característicos. None sem ficha adotada ou fora de FS_TG_FAIXA.
    Em g baixo, sem empuxo líquido (ficha nula) ou com Kp ilimitado (φd alto, Coulomb), a ficha fica abaixo da adotada;
    sem equilíbrio (ficha "infinita"), acima."""
    D = getattr(fi, 'D_adotada', None)
    if D is None:
        return None

    def f(g):
        try:
            r = _ficha_reduzida(seg, fi, g)
        except ValueError:                         # Coulomb passivo com Kp ilimitado (φd alto)
            return -1e6
        if r.D_necessaria is None:
            return -1e6 if r.estado == FI.NAO_VERIFICADO else 1e6
        return r.D_necessaria - D
    a, b = FS_TG_FAIXA
    fa, fb = f(a), f(b)
    if fa > 0 or fb < 0:
        return None
    return FI._brent(f, a, b, fa, fb, tol=tol)


def _fs_tg(seg, fi):
    """`fs_equivalente` sem derrubar o quadro: é só informativo (D-159)."""
    try:
        return fs_equivalente(seg, fi)
    except Exception:                  # noqa: BLE001 — informativo, nunca governa
        return None


def conferencia(base):
    """Conferência da ficha do trecho (ou fase) de `verificacao.calcular_base`. Devolve dict serializável:
    `modo` 'equilibrio' | 'apoios' | 'sem_equilibrio'; figuras [{lado, forma, z1, z2, base (kPa), forca (kN/m),
    braco (m), momento (kN·m/m), nome}], Ea, Ep, Ma, Mp, y_a, y_p, FS, FS_pe, FS_criterio, rotulo_criterio,
    exigido_criterio, Fp_exigido, gamma_ficha, estado_ficha, rotulo_eq, z_c, z0, d, f_calculo, fator,
    ficha_necessaria, ficha_adotada, z_pe, imposta, metodo, R_metro, agua_escavado, pontos, esforcos,
    nota_esforcos, nota."""
    seg, fi, esf = base['seg'], base.get('ficha'), base.get('esforcos')
    if (seg.get('_fase') or {}).get('apoios'):
        return dict(modo='apoios', figuras=[], pontos=[], esforcos=_esforcos(esf), nota=NOTA_APOIOS)
    if fi is None or fi.eq is None:
        return dict(modo='sem_equilibrio', figuras=[], pontos=[], esforcos=_esforcos(esf),
                    nota='Sem equilíbrio de ficha: conferência indisponível (ver a ficha e as pendências).')
    c, cc = seg['cortina'], seg['criteria']['cortina']
    H, eq = float(c['H']), fi.eq
    metodo = fi.metodo_adotado
    imposta = c.get('ficha_modo') == 'imposta'
    z_pe, z0 = float(fi.z_pe), float(eq.z0)
    blum_calc = metodo == 'blum' and not imposta
    z_c = z0 if blum_calc else z_pe
    z_fim = max(z_pe, float(eq.z_pe), z_c) + 1e-6
    # EC7 DA1-C2 (D-164): as figuras fecham com o equilíbrio da ficha, nos parâmetros de cálculo
    calc = getattr(fi, 'parametros_calculo', False)
    pc = PR.pressoes_trecho(FI._segmento_ec7(seg) if calc else seg, z_max=z_fim, agua_escavado=fi.agua_escavado)
    larg = fi.largura
    ativo, agua, passivo = _por_metro(pc, larg)
    figs = _figuras(ativo, 'ativo', z_c) + _figuras(agua, 'agua', z_c) + _figuras(passivo, 'passivo', z_c)
    cont = {}
    for f in figs:
        cont[f['lado']] = cont.get(f['lado'], 0) + 1
        f['nome'] = f"{PREFIXO[f['lado']]}{cont[f['lado']]}"

    def totais(z):
        fs = _figuras(ativo, 'ativo', z) + _figuras(agua, 'agua', z) + _figuras(passivo, 'passivo', z)
        Ma_ = sum(f['momento'] for f in fs if f['lado'] != 'passivo')
        Mp_ = sum(f['momento'] for f in fs if f['lado'] == 'passivo')
        return Mp_ / Ma_ if Ma_ > TOL else None
    Ea = sum(f['forca'] for f in figs if f['lado'] != 'passivo')
    Ep = sum(f['forca'] for f in figs if f['lado'] == 'passivo')
    Ma = sum(f['momento'] for f in figs if f['lado'] != 'passivo')
    Mp = sum(f['momento'] for f in figs if f['lado'] == 'passivo')
    FS = Mp / Ma if Ma > TOL else None
    modo_fp = cc['seguranca'] == 'Fp'
    ec7 = cc['seguranca'] == P.SEGURANCA_EC7      # D-164: FS da imposta com os parâmetros de cálculo, exigido 1
    Fp_ex = float(cc['Fp']) if modo_fp else (1. if ec7 else None)
    fs_pe = totais(z_pe)
    esp = larg['espacamento_armadas'] if larg else None
    R_m = None
    if metodo != 'blum':
        R_m = float(eq.R) / esp if esp else float(eq.R)

    def val(d, z, lado='abaixo'):
        return float(d.valor(z, lado))
    zf = float(pc.z_fundo)
    pontos = [dict(nome='topo', z=0., ativo=max(val(ativo, 0.), 0.), agua=val(agua, 0.), passivo=0.),
              dict(nome='fundo', z=zf, ativo_acima=val(ativo, zf, 'acima'), ativo_abaixo=val(ativo, zf, 'abaixo'),
                   agua=val(agua, zf, 'abaixo'), passivo=val(passivo, zf, 'abaixo')),
              dict(nome='pé', z=z_pe, ativo=val(ativo, z_pe, 'acima'), agua=val(agua, z_pe, 'acima'),
                   passivo=val(passivo, z_pe, 'acima'))]
    if z0 < z_pe - 1e-6:           # com ficha imposta, z0 pode passar do pé: não há pressão na estaca lá
        pontos.insert(2, dict(nome='z0', z=z0, ativo=val(ativo, z0), agua=val(agua, z0),
                              passivo=val(passivo, z0, 'acima')))
    fator = FI.FATOR_BLUM if metodo == 'blum' else None
    gamma = None if modo_fp or ec7 else float(cc['gamma_ficha'])
    origem = {'A': 'maior entre o equilíbrio com Fp e o passivo pleno', 'B': 'passivo pleno, equilíbrio-limite',
              'C': 'ações × γf com passivo pleno'}.get(cc.get('origem_Mk_Vk'), '')
    op = (getattr(esf, 'opcoes', None) or {}).get(getattr(esf, 'origem', None)) or {}
    # ficha imposta mais curta que o equilíbrio-limite: os esforços caem na opção A (D-146)
    origem_txt = (f'Mk e Vk com fallback para a opção A: {op.get("nota") or "pé adotado mais curto que o do equilíbrio-limite"}; '
                  if op.get('fallback') else f'Mk e Vk da origem {cc.get("origem_Mk_Vk")} ({origem}); ')
    rotulo_eq = 'equilíbrio com o Fp exigido' if modo_fp else 'equilíbrio com Fp = 1'
    return dict(modo='equilibrio', figuras=figs, pontos=pontos, esforcos=_esforcos(esf, fi, esp),
                Ea=Ea, Ep=Ep, Ma=Ma, Mp=Mp, y_a=Ma / Ea if abs(Ea) > TOL else None,
                y_p=Mp / Ep if abs(Ep) > TOL else None, FS=FS, FS_pe=fs_pe,
                FS_criterio=None if fi.FS_obtido is None else float(fi.FS_obtido),
                rotulo_criterio='Fp obtido' if modo_fp or ec7 else 'γ obtido',
                exigido_criterio=Fp_ex if modo_fp or ec7 else gamma,
                Fp_exigido=Fp_ex, gamma_ficha=gamma, estado_ficha=fi.estado,
                z_c=z_c, z0=z0, H=H, d=z0 - H, f_calculo=z0 - H, fator=fator,
                agua_escavado=AGUA.get(fi.agua_escavado), rotulo_eq=rotulo_eq,
                nota_esforcos=(origem_txt + ('C' if metodo == 'blum' else 'R')
                               + f' do {rotulo_eq}: não fecham entre si na conta manual.'
                               + (('' if not ec7 else ' Figuras com os parâmetros de cálculo do EC7 DA1-C2; Mk e Vk característicos; Md e Vd = máx(γf·característico; C2).'
                                   if getattr(fi, 'base_caracteristica', None) is not None else
                                   ' Figuras, Mk e Vk com os parâmetros de cálculo do EC7 DA1-C2 (sem empuxo líquido com os característicos).'
                                   if calc else ' Figuras, Mk e Vk com os parâmetros característicos, que governam a ficha (EC7 DA1-C2).'))),
                ficha_necessaria=None if fi.D_necessaria is None else float(fi.D_necessaria),
                ficha_adotada=float(fi.D_adotada), z_pe=z_pe, imposta=imposta, metodo=metodo, R_metro=R_m,
                informativo=metodo != 'blum', nota=None, fs_tg=_fs_tg(seg, fi))
