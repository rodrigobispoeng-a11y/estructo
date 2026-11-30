"""Ruptura hidráulica de fundo da cortina em balanço com desnível de água (item 8.8; D-75, D-91).
Cálculo puro, sem Streamlit. Unidades: kN, m, kPa. Por metro de cortina (o FS não depende da
largura: peso e subpressão do prisma estão na mesma faixa).

Referências:
- Terzaghi, K., *Theoretical Soil Mechanics* (1943): levantamento do fundo (heave) de um prisma de
  solo de largura D/2 junto à cortina, do lado de jusante, FS = W'/U (peso submerso do prisma /
  subpressão em excesso na sua base);
- Das, B. M., *Principles of Foundation Engineering*, 7ª ed., cap. 9 (cortinas com água: percolação
  em volta do pé, ruptura hidráulica / "piping"), e o gradiente crítico i_c = γ'/γw;
- Padfield, C. J. & Mair, R. J., CIRIA Report 104 (1984): perda de carga linear ao longo do caminho
  de fluxo mais curto em volta do pé (estimativa simplificada).
FS mínimo: `criteria['cortina']['fs_hidraulica']` (padrão 2,0 — D-75; não é valor da NBR 11682).

Formulação (D-91) — z do topo do terreno contido, para baixo (D-83, D-86):
- fundo de CÁLCULO z_f = H + ΔH (sobreescavação, D-76): menor embutimento e maior desnível —
  conservador; pé z_pé da ficha ADOTADA (`ficha.ficha_trecho`, itens 8.4/8.5); D_f = z_pé − z_f;
- nível d'água do lado escavado z_e = NA informado se ACIMA do fundo de cálculo (escavação
  inundada); sem NA, ou NA abaixo do fundo: z_e = z_f (escavação drenada por bombeamento, água no
  fundo — a superfície de saída do fluxo é o fundo; conservador frente a desprezar a verificação);
- desnível Δh = z_e − z_c (z_c = NA do lado contido); a verificação só se aplica com Δh > 0 e
  z_c < z_f (NA do lado contido acima do fundo); senão "Não aplicável";
- caminho de fluxo mais curto, junto à estaca: L_c = z_pé − z_c (descendo pelo lado contido) e
  L_e = D_f (subindo pelo lado escavado); perda de carga LINEAR, Δh distribuída igualmente:
  i = Δh/(L_c + L_e) (Padfield & Mair, simplificação);
- prisma de Terzaghi (largura D_f/2, altura D_f): excesso de carga na base h_pé = i·L_e, tomado
  constante em toda a base (é o valor junto à estaca, o máximo — conservador);
  W' = γ'·D_f·D_f/2; U = γw·h_pé·D_f/2; FS = W'/U = (γ'/γw)/i = i_c/i (as duas leituras coincidem);
- γ' = MENOR γsat − γw entre as camadas atravessadas pelo prisma (z_f a z_pé; camadas da D-86, a
  última prolongada até o pé) — com perda de carga linear o gradiente é o mesmo em todas, e a mais
  leve governa (conservador frente à camada do pé ou à média do prisma, também informadas).
"""
from dataclasses import dataclass, field

from estructo.fundacoes.cortinas.motor import empuxo as E
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE = EST.ATENDE, EST.NAO_ATENDE
NAO_VERIFICADO, NAO_APLICAVEL = EST.NAO_VERIFICADO, EST.NAO_APLICAVEL
TOL = 1e-9
NOME = 'Ruptura hidráulica de fundo'
FONTE = ('Terzaghi (1943), prisma D/2 (W\'/U); Das, Principles of Foundation Engineering, 7ª ed., '
         'cap. 9 (percolação e ruptura hidráulica); Padfield & Mair, CIRIA 104 (perda de carga '
         'linear); FS dos Critérios (D-75); hipóteses D-91')


@dataclass(frozen=True)
class HidraulicaCortina:
    """Resultado da ruptura hidráulica de fundo (por metro; profundidades do topo do terreno
    contido). Campos numéricos None quando a verificação não se aplica / não foi feita."""
    estado: str
    mensagem: str
    check: dict
    z_fundo: float
    z_pe: object
    z_w_contido: object
    z_w_escavado: object         # NA informado do lado escavado (None = sem NA)
    z_saida: object = None       # nível d'água adotado do lado escavado (z_e)
    delta_h: object = None
    D_f: object = None
    L_contido: object = None
    L_escavado: object = None
    i_saida: object = None
    i_critico: object = None
    gamma_ef: object = None      # γ' adotado (menor do prisma)
    gamma_ef_pe: object = None   # γ' da camada do pé (informativo)
    gamma_ef_medio: object = None  # γ' médio do prisma (informativo)
    h_pe: object = None          # excesso de carga no pé (m)
    W: object = None             # peso submerso do prisma (kN/m)
    U: object = None             # subpressão em excesso na base do prisma (kN/m)
    FS: object = None
    FS_exigido: float = 2.
    hipoteses: tuple = field(default_factory=tuple)

    @property
    def checks(self):
        return [self.check]


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _gamma_ef_prisma(camadas, z_f, z_pe, gw):
    """(γ' mínimo, γ' da camada do pé, γ' médio) das camadas entre z_f e z_pe (D-86, D-91)."""
    perfil = PR._perfil(camadas, z_pe)
    trechos = []
    for k in perfil:
        a, b = max(k['z0'], z_f), min(k['z1'], z_pe)
        if b - a <= TOL:
            continue
        gs = k.get('gamma_sat')
        if not (gs or 0) > 0:
            raise ValueError("Ruptura hidráulica: informe γsat da camada abaixo do fundo.")
        if gs <= gw:
            raise ValueError("γsat deve ser maior que γw (γ' = γsat − γw > 0).")
        trechos.append((a, b, gs - gw))
    g_min = min(t[2] for t in trechos)
    g_med = sum((b - a) * g for a, b, g in trechos) / (z_pe - z_f)
    return g_min, trechos[-1][2], g_med


def ruptura_hidraulica(z_fundo, z_pe, z_w_contido, z_w_escavado, camadas, fs_exigido=2.,
                       gamma_w=None):
    """Ruptura hidráulica de fundo (Terzaghi; formulação e hipóteses no cabeçalho, D-91).

    z_fundo: fundo de CÁLCULO (m, do topo do terreno contido); z_pe: pé adotado (None = sem ficha
    → "Não verificado"); z_w_contido / z_w_escavado: profundidade do NA de cada lado (None = sem
    NA); camadas: as de `pressoes.pressoes` (última prolongada até o pé, D-86); fs_exigido: FS
    mínimo (Critérios, padrão 2,0 — D-75); gamma_w padrão 10 kN/m³ (D-29)."""
    if not fs_exigido >= 1:
        raise ValueError('FS da ruptura hidráulica de fundo deve ser >= 1.')
    gw = E.GAMMA_W if gamma_w is None else gamma_w
    zf = float(z_fundo)
    zc = None if z_w_contido is None else max(float(z_w_contido), 0.)
    zwe = None if z_w_escavado is None else max(float(z_w_escavado), 0.)
    hip = ["Ruptura hidráulica de fundo: perda de carga linear no caminho mais curto em volta do "
           "pé, prisma de Terzaghi D_f/2 com o excesso de carga do pé, γ' = menor das camadas do "
           "prisma, fundo de cálculo H + ΔH (D-75, D-91)."]
    base = dict(z_fundo=zf, z_pe=z_pe, z_w_contido=zc, z_w_escavado=zwe, FS_exigido=fs_exigido)

    def fim(estado, msg, valor=None, **kw):
        ck = EST._check(NOME, estado, valor, fs_exigido if estado != NAO_APLICAVEL else None,
                        msg, FONTE)
        return HidraulicaCortina(estado=estado, mensagem=msg, check=ck, hipoteses=tuple(hip),
                                 **base, **kw)

    # nível d'água do lado escavado (D-91): o NA informado só se estiver acima do fundo
    if zwe is not None and zwe < zf - TOL:
        ze = zwe
        txt_e = f'escavação inundada (NA do lado escavado a {_n(zwe)} m)'
    else:
        ze = zf
        txt_e = ('sem NA do lado escavado' if zwe is None else
                 f'NA do lado escavado abaixo do fundo ({_n(zwe)} m)')
        txt_e += ': água no fundo de cálculo (escavação drenada por bombeamento — D-91)'
        hip.append("Lado escavado sem NA acima do fundo: água considerada no fundo de cálculo "
                   "(escavação drenada por bombeamento; D-91).")
    if zc is None or zc >= zf - TOL or ze - zc <= TOL:
        if zc is None:
            msg = 'Sem NA do lado contido: não há desnível de água (D-75).'
        elif zc >= zf - TOL:
            msg = (f'NA do lado contido ({_n(zc)} m) não fica acima do fundo de cálculo '
                   f'({_n(zf)} m): sem desnível (D-75).')
        else:
            msg = (f'Sem desnível de água para o lado escavado (NA contido a {_n(zc)} m; '
                   f'{txt_e}) (D-75).')
        return fim(NAO_APLICAVEL, msg, z_saida=ze)

    dh = ze - zc
    if z_pe is None:
        msg = (f'Desnível Δh = {_n(dh)} m, mas a ficha não tem pé definido (sem equilíbrio): '
               'ruptura hidráulica não verificada.')
        return fim(NAO_VERIFICADO, msg, z_saida=ze, delta_h=dh)
    zp = float(z_pe)
    Df = zp - zf
    if Df <= TOL:
        msg = (f'Pé ({_n(zp)} m) não passa do fundo de cálculo ({_n(zf)} m): sem embutimento, '
               f'FS nulo (Δh = {_n(dh)} m).')
        return fim(NAO_ATENDE, msg, valor=0., z_saida=ze, delta_h=dh, D_f=Df, FS=0.)

    Lc, Le = zp - zc, Df
    i = dh / (Lc + Le)                                 # perda de carga linear (CIRIA 104)
    g_min, g_pe, g_med = _gamma_ef_prisma(camadas, zf, zp, gw)
    ic = g_min / gw                                    # gradiente crítico (Das; Terzaghi)
    h_pe = i * Le                                      # excesso de carga no pé
    W = g_min * Df * Df / 2                            # prisma D_f × D_f/2 (Terzaghi)
    U = gw * h_pe * Df / 2
    FS = ic / i                                        # = W'/U
    ok = FS >= fs_exigido - 1e-9
    msg = (f'Δh = {_n(dh)} m (NA contido a {_n(zc)} m; {txt_e}); caminho L = {_n(Lc)} + '
           f'{_n(Le)} = {_n(Lc + Le)} m; i = {_n(i, 3)}; γ\' = {_n(_U.vt(g_min, 'peso_especifico'), _U.ct(2))} {_U.ut('peso_especifico')} (menor do prisma; '
           f'pé {_n(_U.vt(g_pe, 'peso_especifico'), _U.ct(2))}, média {_n(_U.vt(g_med, 'peso_especifico'), _U.ct(2))}); i_c = {_n(ic, 3)}; prisma D_f = {_n(Df)} m: '
           f"W' = {_n(_U.vt(W, 'forca_m'), _U.ct(1))} {_U.ut('forca_m')}, U = {_n(_U.vt(U, 'forca_m'), _U.ct(1))} {_U.ut('forca_m')}; FS = i_c/i = W'/U = {_n(FS)} "
           f'(exigido {_n(fs_exigido)}).')
    return fim(ATENDE if ok else NAO_ATENDE, msg, valor=FS, z_saida=ze, delta_h=dh, D_f=Df,
               L_contido=Lc, L_escavado=Le, i_saida=i, i_critico=ic, gamma_ef=g_min,
               gamma_ef_pe=g_pe, gamma_ef_medio=g_med, h_pe=h_pe, W=W, U=U, FS=FS)


# ----------------------------------------------------------------------------- trecho
def hidraulica_trecho(segment, ficha=None, gamma_w=None):
    """Ruptura hidráulica de fundo de um trecho CORTINA validado: NA dos dois lados (cotas → z =
    topo − cota, D-83), fundo de cálculo H + ΔH (D-76), pé da ficha ADOTADA (`ficha`, ou
    `ficha.ficha_trecho(segment)`), camadas da D-86 e FS de `criteria['cortina']['fs_hidraulica']`."""
    if segment.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: a ruptura hidráulica de fundo da '
                         f'cortina exige a tipologia CORTINA.')
    c = segment['cortina']
    cc = segment['criteria']['cortina']
    H = c['H']
    zf = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                               cc['sobreescavacao_max'])
    topo = P.cota_topo_cortina(segment)
    zw = lambda cota: None if cota is None else topo - cota
    zc, ze = zw(c.get('na_contido')), zw(c.get('na_escavado'))
    if ficha is None and zc is not None and zc < zf - TOL:
        ficha = FI.ficha_trecho(segment)
    z_pe = None if ficha is None else ficha.z_pe
    if ficha is None and c.get('ficha_modo') == 'imposta':
        z_pe = H + c['ficha']
    return ruptura_hidraulica(zf, z_pe, zc, ze, PR.camadas_trecho(segment),
                              fs_exigido=cc['fs_hidraulica'], gamma_w=gamma_w)


def hidraulica_projeto(project, i, **kw):
    """Idem para o trecho CORTINA i de um projeto validado, com a ficha do espaçamento REAL
    (`ficha.ficha_projeto`, D-89 hip. 5)."""
    s = project['segments'][i]
    na = s.get('cortina', {}).get('na_contido')
    ficha = FI.ficha_projeto(project, i) if na is not None else None
    return hidraulica_trecho(s, ficha=ficha, **kw)
