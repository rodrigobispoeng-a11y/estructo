"""Item 8.44 (pedido do Eng. Rodrigo em 01/11/2026; D-166): armadura mínima automática da estaca da cortina.

`armadura.automatica` True: n, Ø, espiral Ø e passo são a menor armadura que atende às verificações da estaca (flexão com o N real, ductilidade, mínimos e máximos da NBR 6122:2022,
Tab. 4, e da NBR 6118:2026, detalhamento, cortante e fissuração), em todas as fases. Critério de mínima: menor As da lista n × Ø; empate, menos barras (`predimensionamento.
sugerir_armadura_estaca`), percorrendo a lista inteira em ordem de As, porque wk e MRd não crescem junto com As; cada n × Ø com a espiral de menor consumo para o Vd da envoltória e, se ela falha só em flexão ou wk, as de bitola menor. Editar um campo desliga a chave; a armadura informada não muda, e a verificação avisa.
Cálculo puro, sem Streamlit."""
import copy

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC

N_TESTES = 60        # verificações completas, no máximo, por busca
FOLGA_MRD = .8       # filtro: MRd(N = 0) ≥ 0,8·Md, porque o N real da estaca aumenta o MRd e o filtro não pode cortar a mínima
FOLGA_WK = 1.15      # filtro: wk ≤ 1,15·limite com o M de serviço do trecho sem fases


def _espiral(seg, Vd, phi, par):
    c, m = seg['cortina'], seg['materials']
    return CC.sugerir_espiral(abs(Vd), c['D'], phi, c['armadura']['cobrimento'], par['fck_calc'], m['fyk'], par['gamma_c_calc'],
                              m['gamma_s'], fck_fct=par['fck_minimos'], s_execucao=SC.espacamento_livre_execucao(seg))


def _espirais(seg, Vd, k, par):
    """Espirais a testar: a de menor consumo e, depois, a de menor consumo de cada bitola menor."""
    c, m = seg['cortina'], seg['materials']
    out = [k['esp']]
    for b in sorted((b for b in CC.BITOLAS_ESPIRAL if b < k['esp']['diameter'] - 1e-9), reverse=True):
        e = CC.sugerir_espiral(abs(Vd), c['D'], k['phi'], c['armadura']['cobrimento'], par['fck_calc'], m['fyk'], par['gamma_c_calc'], m['gamma_s'],
                               bitolas=(b,), fck_fct=par['fck_minimos'], s_execucao=SC.espacamento_livre_execucao(seg))
        if e:
            out.append(e)
    return out


def candidatos(seg, Vd, par=None):
    """n × Ø possíveis da estaca, em ordem de As (empate, menos barras), cada um com a espiral de menor consumo para o Vd da envoltória:
    [{As, n, phi, esp}], com `esp` None se nenhuma espiral atende a esse Ø. Respeita a Ø máxima dos Critérios, 4 % e o espaçamento livre."""
    par = PRC.parametros_estruturais(seg) if par is None else par
    c = seg['cortina']
    D, cob = c['D'], c['armadura']['cobrimento']
    out = []
    for phi in SC.BITOLAS:
        if phi > SC.PHI_MAX_RAZAO * D * 1000. + 1e-9 or phi > SC.phi_max_sugestao(seg) + 1e-9:
            continue
        esp = _espiral(seg, Vd, phi, par)
        pt = esp['diameter'] if esp else max(5., phi / 4.)
        try:
            rs = SC.raio_barras(D, cob, pt, phi)
        except ValueError:
            continue
        A = SC.area_barra(phi)
        s_min = SC.espacamento_livre_minimo(phi, s_execucao=SC.espacamento_livre_execucao(seg))
        for n in range(SC.N_BARRAS_MIN, SC.N_BARRAS_SUGESTAO_MAX + 1):
            if n * A > SC.armadura_maxima(D) + 1e-12 or SC.espacamentos(D, n, rs, phi)['livre'] < s_min - 1e-9:
                break
            out.append(dict(As=n * A, n=n, phi=phi, esp=esp))
    return sorted(out, key=lambda k: (round(k['As'], 10), k['n']))


def _aplica(a, k, pt=None, passo=None):
    a.update(n=k['n'], diameter=k['phi'])
    a['espiral'] = (dict(diameter=k['esp']['diameter'], passo=k['esp']['passo']) if k['esp']
                    else dict(diameter=pt, passo=passo))


def resolver_trecho(project, i):
    """Devolve {project, atende, mensagem} com a armadura mínima do trecho i, sem alterar `project`: percorre a lista em ordem de As e fica
    com a primeira que passa na verificação completa. Sem nenhuma, adota a de maior MRd, com a espiral do seu Ø ou, sem ela, a de menor bitola ≥ Ø/4."""
    q = copy.deepcopy(project)
    s = q['segments'][i]
    c, m = s['cortina'], s['materials']
    a = c['armadura']
    r0 = VC.analisar_cortina(q, i)
    Md, Vd = r0['resumo'].get('Md'), r0['resumo'].get('Vd')
    if Md is None or Vd is None:
        return dict(project=q, atende=False, mensagem='Armadura automática: sem esforços para calcular (ver a ficha e as pendências).')
    par = PRC.parametros_estruturais(s)
    lista = candidatos(s, Vd, par)
    # item 8.47c: o filtro segue com N = 0: a verificação também roda sem a vertical do tirante, então esse N nunca é creditado (D-166)
    mrd = lambda k: SC.mrd_pior(c['D'], k['n'], k['phi'], a['cobrimento'], k['esp']['diameter'] if k['esp'] else max(5., k['phi'] / 4.),
                                par['fck_calc'], m['fyk'], par['gamma_c_calc'], m['gamma_s'])['MRd']
    # o M de serviço da própria análise, com o s real do trecho (D-82); com fases, sem este filtro
    M_ser = None
    if not c.get('fases'):
        M_ser = (((r0['estrutura'].get('elementos') or {}).get('estaca') or {}).get('fissuracao') or {}).get('M_ser')
    As_min = SC.RHO_MIN_PILAR * SC.area_concreto(c['D'])
    testes, interrompida = 0, False
    for k in lista:
        if k['As'] < As_min - 1e-12 or k['esp'] is None or mrd(k) < FOLGA_MRD * abs(Md):
            continue
        if M_ser is not None:
            rf = FC.verificar_fissuracao(M_ser, c['D'], k['n'], k['phi'], a['cobrimento'], k['esp']['diameter'], par['fck_fissuracao'], m['fyk'],
                                         m['exposure_class'])
            if rf['wk'] is not None and rf['wk'] > FOLGA_WK * DM.WK_LIMITE[m['exposure_class']]:
                continue
        # a espiral de menor consumo primeiro; se falha só em flexão ou wk, uma bitola menor (mais r_s) pode passar
        for esp in _espirais(s, Vd, k, par):
            if testes >= N_TESTES:
                interrompida = True
                break
            testes += 1
            _aplica(a, dict(k, esp=esp))
            try:
                falhas = VC.falhas_armadura(VC.analisar_cortina(P.validate(q), i))
            except ValueError:
                continue
            if not falhas:
                return dict(project=q, atende=True, mensagem='')
            if any(f.startswith(('Cortante', 'Espiral')) for f in falhas):
                break
        if interrompida:
            break
    if lista:
        k = max(lista, key=mrd)
        pt = max(5., k['phi'] / 4.)
        pt = min((b for b in CC.BITOLAS_ESPIRAL if b >= pt - 1e-9), default=pt)
        _aplica(a, k, pt, PD._passo_melhor_tentativa(s, pt))
    return dict(project=q, atende=False, mensagem=
                (f'Armadura automática: busca interrompida após {N_TESTES} verificações, sem armadura que atenda; ' if interrompida else
                 'Armadura automática: nenhuma armadura da lista atende; ') + 'adotada a de maior momento resistente. Rever D, fck ou apoios.')


def _sem_nome(s):
    return {k: v for k, v in s.items() if k != 'name'}


def aplicar_automatica(project, anterior=None):
    """Projeto com a armadura automática recalculada nos trechos CORTINA ligados que mudaram em relação a `anterior` (None = todos)."""
    q = project
    for i, s in enumerate(project['segments']):
        if s.get('typology') != 'CORTINA' or not s['cortina']['armadura'].get('automatica'):
            continue
        if anterior is not None and i < len(anterior['segments']) and _sem_nome(anterior['segments'][i]) == _sem_nome(s):
            continue
        r = resolver_trecho(q, i)
        q = dict(q, segments=[r['project']['segments'][i] if j == i else x for j, x in enumerate(q['segments'])])
    return P.validate(q) if q is not project else project
