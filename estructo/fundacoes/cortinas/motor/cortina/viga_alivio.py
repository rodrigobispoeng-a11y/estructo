"""Item 8.94 (pedido do Eng. Rodrigo, 14/11/2026; D-224): contribuição da viga de coroamento da cortina.

Com a caixa "Considerar contribuição da viga de coroamento" ligada no trecho, a viga trabalha como VIGA HORIZONTAL entre
dois cantos ou apoios rígidos (vão L, biapoiada ou engastada) e vira uma MOLA no topo das estacas, no eixo da viga:
- rigidez por metro de cortina (kN/m por m), da flecha no meio do vão sob carga uniforme q (Timoshenko, *Strength of
  Materials*, v. 1; tabela de flechas): biapoiada δ = 5·q·L⁴/(384·EI) → K = q/δ = 384·EI/(5·L⁴); biengastada
  δ = q·L⁴/(384·EI) → K = 384·EI/L⁴. A carga da parede sobre a viga é tomada uniforme ao longo do vão (hipótese: as
  estacas, iguais, empurram a viga por igual) e a rigidez é a do meio do vão (a menor ao longo da viga — conservador para
  o alívio da estaca);
- EI = fator·Ecs·Ib, Ib = h·b³/12 (flexão no plano HORIZONTAL: a "altura" da seção é b), Ecs pela NBR 6118:2026, 8.2.8
  (`deslocamento.modulo_elasticidade`), com o fck e o αE das estacas; fator de fissuração 0,5 por padrão (NBR 6118:2026,
  15.7.3 dá 0,4 para vigas na não linearidade física aproximada de pórticos; 0,5 é a hipótese do pedido, editável);
- mola sem pré-carga, nos dois sentidos, presente desde a primeira etapa (y_inst = 0): a viga é concretada antes da
  escavação (`apoios.viga_etapas`, apoio do tipo `TIPO`); por estaca = K × largura tributária, como os demais apoios.

Esforços da viga com a reação de cálculo q_d (kN/m) da mola (o maior |Rd por metro| entre as etapas):
biapoiada M_vão = q_d·L²/8, M_apoio = 0; biengastada M_apoio = q_d·L²/12, M_vão = q_d·L²/24; V_d = q_d·L/2
(Süssekind, *Curso de Análise Estrutural*, v. 1; Timoshenko). Flexão e cortante horizontais na seção girada pelo código
do 8.38 (`viga_coroamento._checks_carga`); a armadura da face lateral (as duas barras de canto + a pele) é dimensionada
aqui para máx(M_vão, M_apoio), igual nas duas faces (execução homogênea — hipótese do pedido).
Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; fck em MPa; Ø em mm.
"""
import math

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

TIPO = 'viga_coroamento'          # tipo do apoio automático na lista de apoios das fases
ID = 'viga_coroamento'            # identidade do apoio entre as etapas (`apoios.chave_apoio`)
ROTULO = 'Viga de coroamento (mola)'
VINCULOS = ('biapoiada', 'engastada')
FATOR_PADRAO = .5
FATOR_REFERENCIA = 1.               # rodada com a seção bruta: maior rigidez → maior reação na viga (envoltória)
BITOLAS_LATERAL = DM.BITOLAS_SUGESTAO   # 8 a 25 mm
N_LATERAL_MAX = 40
S_LATERAL_MAX = VG.S_PELE_MAX       # 20 cm entre as barras da face lateral (NBR 6118:2026, 17.3.5.2.3)
S_LATERAL_MIN = .10                 # m entre eixos: mínimo PRÁTICO da pele dimensionada (não normativo; D-224, a confirmar)
TOL = 1e-9

FONTE_K = ('K = 384·EI/(5·L⁴) biapoiada; K = 384·EI/L⁴ engastada (flecha no meio do vão sob carga uniforme — Timoshenko, '
           'Strength of Materials, v. 1); EI = fator·Ecs·Ib, Ib = h·b³/12; Ecs da NBR 6118:2026, 8.2.8 (D-224)')
FONTE_ESF = ('Biapoiada: M_vão = q·L²/8, V = q·L/2; biengastada: M_apoio = q·L²/12, M_vão = q·L²/24, V = q·L/2 '
             '(Süssekind, Curso de Análise Estrutural, v. 1); q = máx|Rd/m| da mola da viga entre as etapas (D-224)')
AVISO_ENGASTADA = ('Viga de coroamento engastada nos cantos: as barras laterais precisam ser ancoradas através do canto na '
                   'viga vizinha, e a reação q_d·L/2 = {R} entra como força axial na viga do trecho vizinho (verificar lá).')
AVISO_TORCAO = ('Contribuição da viga de coroamento: torção na viga desprezada (a carga das estacas é tomada no eixo da '
                'viga; hipótese a confirmar, D-224).')
AVISO_APOIO_NA_VIGA = ('Há apoio informado na altura da viga de coroamento ({apoios}) e a contribuição da viga está ligada: '
                       'os dois entram no modelo; conferir se o apoio informado não é a própria viga contada duas vezes. '
                       'HIPÓTESE NÃO CONSERVADORA: a carga do apoio (viga contínua entre estacas, D-154) e a da contribuição '
                       'são verificadas em separado, sem somar.')
AVISO_EIXO_ACIMA = ('Arrasamento informado acima do meio da viga: a mola da viga foi posta no topo (z = 0).')
AVISO_NAO_PASSA = ('A viga de coroamento não resiste à carga da contribuição (q_d = {q} no vão L = {L} m): aumentar b, '
                   'reduzir o vão L (apoio intermediário) ou desligar a contribuição.')
HIPOTESE = ('Contribuição da viga de coroamento (item 8.94; D-224, hipóteses a confirmar): a viga é uma viga horizontal '
            '{vinculo} de vão L = {L} m entre cantos/apoios rígidos e entra no topo das estacas como mola de rigidez '
            'K = {K} por metro de cortina, no eixo da viga (z = {z} m), desde a primeira etapa, sem pré-carga, nos dois '
            'sentidos. Esforços e deslocamentos da estaca com o EI fissurado da viga (fator {fator}); reação de cálculo '
            'na viga = a maior entre essa rodada e a com a seção bruta (fator 1,0). Mk e Vk da estaca = os da análise sem a '
            'viga × o alívio medido no mesmo modelo (viga sobre molas com a mola da viga ÷ com a mola nula); os diagramas '
            'são os da viga sobre molas. A ficha (pé) é a da análise sem a viga (equilíbrio-limite), conservadora; a '
            'mobilização do passivo é conferida com a viga.')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ============================================================================= funções puras
def rigidez_viga(b, h, fck, alpha_E, fator, L, vinculo='biapoiada'):
    """Rigidez da viga de coroamento como mola por metro de cortina (kN/m/m) — ver o cabeçalho.
    Devolve {Eci, alpha_i, Ecs (MPa), Ib (m⁴), EI (kN·m²), K (kN/m por m), L, vinculo, fator, coef (5 ou 1)}."""
    if vinculo not in VINCULOS:
        raise ValueError(f'vínculo da viga: use {" ou ".join(VINCULOS)}.')
    if not (0. < fator <= 1.):
        raise ValueError('fator de fissuração da viga deve estar em (0; 1].')
    if not (L > 0 and b > 0 and h > 0):
        raise ValueError('b, h e L da viga devem ser > 0.')
    e = DS.modulo_elasticidade(fck, alpha_E)
    Ib = h * b ** 3 / 12.
    EI = fator * e['Ecs'] * 1000. * Ib
    coef = 5. if vinculo == 'biapoiada' else 1.
    K = 384. * EI / (coef * L ** 4)
    return dict(e, Ib=Ib, EI=EI, K=K, L=float(L), vinculo=vinculo, fator=float(fator), coef=coef, b=float(b), h=float(h))


def esforcos_viga(q, L, vinculo='biapoiada'):
    """Momentos e cortante da viga sob carga uniforme q (kN/m), vão L (m). Devolve {M_vao, M_apoio, M (maior), V}."""
    if vinculo not in VINCULOS:
        raise ValueError(f'vínculo da viga: use {" ou ".join(VINCULOS)}.')
    if not L > 0:
        raise ValueError('vão da viga deve ser > 0.')
    q = abs(float(q))
    if vinculo == 'biapoiada':
        Mv, Ma = q * L * L / 8., 0.
    else:
        Mv, Ma = q * L * L / 24., q * L * L / 12.
    return dict(M_vao=Mv, M_apoio=Ma, M=max(Mv, Ma), V=q * L / 2., q=q, L=float(L), vinculo=vinculo)


def posicao_barras_laterais(h, c, phi_t_mm, long_sup, long_inf):
    """(z_inf, z_sup): eixos das barras de canto inferior e superior na face lateral (m, da face inferior)."""
    z_inf = c + phi_t_mm / 1000. + long_inf['diameter'] / 2000.
    z_sup = h - c - phi_t_mm / 1000. - long_sup['diameter'] / 2000.
    return z_inf, z_sup


def n_minimo_pele(h, c, phi_t_mm, long_sup, long_inf, s_max=S_LATERAL_MAX):
    """Menor nº de barras de pele por face para o espaçamento entre eixos ≤ s_max: (z_sup − z_inf)/(n + 1) ≤ s_max."""
    z_inf, z_sup = posicao_barras_laterais(h, c, phi_t_mm, long_sup, long_inf)
    return max(int(math.ceil((z_sup - z_inf) / s_max - 1e-9)) - 1, 0)


def dimensionar_lateral(b, h, c, phi_t_mm, long_sup, long_inf, As_nec, As_min_face, As_pele_min=0.):
    """Armadura lateral (pele por face) da viga para a flexão horizontal (D-224): as duas barras de canto da face ficam as
    de `long_sup`/`long_inf`; a pele (n Ø por face, igual nas duas) é a de MENOR área que dá As da face =
    A(Ø_sup) + A(Ø_inf) + n·A(Ø) ≥ máx(As,nec; As,mín da face) e n·A(Ø) ≥ As,pele mínima, com espaçamento entre eixos
    ≤ 20 cm quando há pele ou h > 0,60 m (17.3.5.2.3), livre ≥ máx(20 mm; Ø) (18.3.2.2) e entre eixos ≥ 10 cm (mínimo
    prático, D-224). Empate: menos barras.
    Devolve {n, diameter, As_face, As_exigida, s, ok} (ok False: nenhuma da lista atende — a maior tentada)."""
    z_inf, z_sup = posicao_barras_laterais(h, c, phi_t_mm, long_sup, long_inf)
    A_canto = VG.area_barras(1, long_sup['diameter']) + VG.area_barras(1, long_inf['diameter'])
    alvo = max(As_nec or 0., As_min_face or 0.)
    pele_obrig = h > VG.H_PELE + TOL
    n0 = n_minimo_pele(h, c, phi_t_mm, long_sup, long_inf) if pele_obrig else 0
    melhor, maior = None, None
    for phi in BITOLAS_LATERAL:
        A1 = VG.area_barras(1, phi)
        for n in range(n0, N_LATERAL_MAX + 1):
            if n > 0:
                s = (z_sup - z_inf) / (n + 1)
                if s - phi / 1000. < max(VG.S_LIVRE_MIN, phi / 1000.) - TOL:
                    break
                if s > S_LATERAL_MAX + TOL:
                    continue
                if s < S_LATERAL_MIN - TOL:
                    break
            else:
                s = z_sup - z_inf
            As_face = A_canto + n * A1
            cand = dict(n=n, diameter=phi if n else 10., As_face=As_face, As_exigida=alvo, s=s if n else None)
            if maior is None or As_face > maior['As_face']:
                maior = cand
            if As_face >= alvo - TOL and n * A1 >= As_pele_min - TOL:
                if melhor is None or (round(n * A1, 10), n) < (round(melhor['n'] * VG.area_barras(1, melhor['diameter']), 10), melhor['n']):
                    melhor = cand
                break
    if melhor is not None:
        return dict(melhor, ok=True)
    return dict(maior or dict(n=0, diameter=10., As_face=A_canto, As_exigida=alvo, s=None), ok=False)


# ============================================================================= dados do trecho
def opcoes(segment):
    """Bloco `cortina.viga.alivio` do trecho (com os padrões) ou None se desligado."""
    v = ((segment.get('cortina') or {}).get('viga') or {})
    a = v.get('alivio') or {}
    return a if a.get('ativo') else None


def vao_trecho(project, i):
    """Vão L padrão: o comprimento do trecho (entre os vértices — cantos)."""
    return float(P.comprimento_trecho(project, i))


def z_eixo(segment):
    """Profundidade do eixo da viga (m, do topo do terreno contido): meio da altura, acima do arrasamento."""
    z_arr = VG.z_arrasamento(segment)
    return max(z_arr - float(segment['cortina']['viga']['h']) / 2., 0.)


def rigidez_trecho(project, i, fator=None):
    """Rigidez da viga do trecho i com as opções do bloco `alivio` (fator None = o do bloco)."""
    from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
    seg = project['segments'][i]
    a = seg['cortina']['viga'].get('alivio') or {}
    v = seg['cortina']['viga']
    L = a.get('L') or vao_trecho(project, i)
    fck = PRC.parametros_estruturais(seg)['fck_calc']
    return rigidez_viga(float(v['b']), float(v['h']), fck, DS.ALPHA_E_PADRAO,
                        float(a.get('fator') or FATOR_PADRAO) if fator is None else float(fator), float(L),
                        a.get('vinculo') or 'biapoiada')


def apoio_mola(segment, K):
    """Apoio automático da viga para a lista `apoios` de uma fase (por metro de cortina: rigidez kN/m/m)."""
    return dict(tipo=TIPO, id=ID, cota=z_eixo(segment), rigidez=float(K), pre_carga=0.)


def eh_viga(a):
    return (a or {}).get('tipo') == TIPO


def momentos_ao_longo(q, L, vinculo='biapoiada', n=41):
    """Diagrama de M da viga (para as figuras): [(x, M)] com M > 0 tracionando a face do lado da escavação (vão) —
    biapoiada M = q·x·(L − x)/2; biengastada M = q·(6·L·x − 6·x² − L²)/12 (Süssekind, v. 1)."""
    q, L = abs(float(q)), float(L)
    out = []
    for j in range(n):
        x = L * j / (n - 1)
        M = q * x * (L - x) / 2. if vinculo == 'biapoiada' else q * (6. * L * x - 6. * x * x - L * L) / 12.
        out.append((x, M))
    return out


def precisa_lateral(seg):
    """Trecho CORTINA com a contribuição ligada e a armadura lateral automática."""
    a = opcoes(seg) if seg.get('typology') == 'CORTINA' else None
    return bool(a and a.get('lateral_auto', True))


def aplicar_lateral(project):
    """Projeto com a pele da viga dimensionada pela contribuição gravada em `cortina.viga.pele` nos trechos com a armadura
    lateral automática (para o detalhamento, o quantitativo, o DXF e o IFC saírem com ela). O mesmo objeto se nada muda."""
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    q = project
    for i, s in enumerate(project['segments']):
        if not precisa_lateral(s):
            continue
        va = VC.analisar_cortina(q, i)['resumo'].get('viga_alivio') or {}
        if not va.get('calculada'):
            continue
        pele = dict(va['pele'])
        if dict(s['cortina']['viga'].get('pele') or {}) != pele:
            if q is project:
                q = dict(project, segments=list(project['segments']))
            s2 = dict(s, cortina=dict(s['cortina'], viga=dict(s['cortina']['viga'], pele=pele)))
            q['segments'][i] = s2
    return q if q is project else P.validate(q)
