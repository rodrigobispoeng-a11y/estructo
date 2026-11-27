"""Secantes: sobreposição remanescente no pé com a tolerância de verticalidade (item 8.15; D-70,
D-97). Cálculo puro, sem Streamlit. Unidades: m; i adimensional (0,01 = 1 %).

Modelo geométrico (D-70; hipótese conservadora D-97):
- duas estacas vizinhas (secundária Ø D e primária Ø Dp, eixos a s na plataforma) desviam da
  vertical no pior caso i·z cada uma, em sentidos OPOSTOS; z = profundidade a partir da PLATAFORMA
  de perfuração (topo do terreno contido, `project.cota_topo_cortina`), onde a perfuração começa e
  o desvio passa a acumular (D-97). A distância entre eixos à profundidade z é s + 2·i·z e a
  sobreposição e(z) = (D + Dp)/2 − (s + 2·i·z) = e − 2·i·z (geometria: soma dos raios menos a
  distância entre centros);
- no pé (z = z_cab + L; z_cab = profundidade da cabeça/arrasamento, `project.cota_arrasamento`;
  L = comprimento da cabeça ao pé = `comprimento` da ficha adotada, itens 8.4/8.5):
  e_pe = e − 2·i·(z_cab + L) (D-70, D-97);
- profundidade em que a sobreposição se anula: z* = e/(2·i) a partir da plataforma (i > 0);
  no fundo da escavação e_fundo = e − 2·i·H;
- espessura da junta (corda comum) no pé: t_pe = corda_comum(D/2, Dp/2, s + 2·i·(z_cab + L))
  (`geometria.corda_comum`; 0 se as estacas já não se tocam);
- primária com o mesmo comprimento da secundária (o modelo não tem comprimento próprio da
  primária — D-97; NÃO conservador se na obra a primária for mais curta).

Critério (D-97, conservador): e_pe > 0 → Atende; e_pe ≤ 0 → Não atende (a D-70 pedia só aviso; a
cortina abre uma janela no pé). Não há sobreposição mínima normativa (D-70 a decidir): o limite é
estritamente 0. A espessura da junta no pé é reportada (sem limite).

JUSTAPOSTA: a folga cresce com 2·i·L — reportada como informação (check "Não aplicável" com a
folga no pé no detalhe). ESPACADA: Não aplicável.
"""
from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import geometria as G

ATENDE, NAO_ATENDE = EST.ATENDE, EST.NAO_ATENDE
NAO_VERIFICADO, NAO_APLICAVEL = EST.NAO_VERIFICADO, EST.NAO_APLICAVEL
ELEMENTO = 'estaca'
TOL = 1e-9

VERIF = 'Secante — sobreposição no pé'
FONTE = ('D-70 (sobreposição remanescente no pé e − 2·i·L, i = tolerância de verticalidade dos '
         'Critérios); D-97 (desvios opostos das duas estacas, e_pe > 0 estrito, junta no pé pela '
         'corda comum); geometria analítica dos círculos')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _check(estado, valor, limite, detalhe, memoria=None):
    return DM._check(ELEMENTO, VERIF, estado, valor, limite, detalhe, FONTE, memoria)


# ============================================================================= funções puras
def sobreposicao_pe(D, Dp, s, i, L):
    """Sobreposição das secantes ao longo da estaca com desvios opostos i·z (D-70, D-97).
    D, Dp = diâmetros da secundária e da primária (m); s = eixo a eixo na plataforma (m); i =
    tolerância de verticalidade (≥ 0); L = comprimento de desvio, da plataforma de perfuração ao pé
    (m, > 0; no trecho, z_cab + comprimento da estaca — D-97). Devolve dict:
    e (plataforma), desvio_relativo 2·i·L, d_pe = s + 2iL, e_pe = e − 2iL, z_anula = e/(2i) (None com
    i = 0 ou e ≤ 0 → 0), t_topo e t_pe (cordas comuns, m)."""
    if D <= 0 or Dp <= 0 or s <= 0:
        raise ValueError('D, Dp e s devem ser > 0.')
    if i < 0:
        raise ValueError('Tolerância de verticalidade deve ser >= 0.')
    if L <= 0:
        raise ValueError('Comprimento da estaca deve ser > 0.')
    e = G.sobreposicao(D, Dp, s)                     # (D + Dp)/2 − s
    dv = 2 * i * L                                   # afastamento relativo dos eixos no pé
    d_pe = s + dv
    return dict(D=D, Dp=Dp, s=s, i=i, L=L, e=e, desvio_relativo=dv, d_pe=d_pe, e_pe=e - dv,
                z_anula=z_anula(e, i), t_topo=_corda(D, Dp, s), t_pe=_corda(D, Dp, d_pe))


def z_anula(e, i):
    """Profundidade (da plataforma) em que a sobreposição e − 2·i·z se anula: z* = e/(2·i) (D-70);
    None com i = 0 (não se anula); 0 com e ≤ 0."""
    if e <= TOL:
        return 0.
    if i <= TOL:
        return None
    return e / (2 * i)


def _corda(D, Dp, d):
    r1, r2 = D / 2, Dp / 2
    if d <= abs(r1 - r2) + TOL:      # uma contém a outra (não ocorre nas secantes validadas)
        return min(D, Dp)
    return G.corda_comum(r1, r2, d)


def folga_pe(D, s, i, L):
    """Folga das justapostas no pé com desvios opostos: (s − D) + 2·i·L (m; D-97, informativo)."""
    return G.vao_livre(D, s) + 2 * i * L


def check_sobreposicao_pe(r, memoria=None):
    """Check "Secante — sobreposição no pé" (D-70, D-97): e_pe > 0 estrito → Atende."""
    ok = r['e_pe'] > TOL
    za = r['z_anula']
    za_txt = ('não se anula (i = 0)' if za is None
              else f'anula-se a z* = e/(2i) = {_n(za, 2)} m da plataforma')
    det = (f"e = (D + Dp)/2 − s = ({_n(r['D'])} + {_n(r['Dp'])})/2 − {_n(r['s'], 3)} = "
           f"{_n(r['e'], 3)} m na plataforma; desvios opostos da plataforma ao pé 2·i·L = "
           f"2·{_n(r['i'] * 100, 2)} %·"
           f"{_n(r['L'])} = {_n(r['desvio_relativo'], 3)} m → e_pe = {_n(r['e_pe'], 3)} m "
           f"({'> 0' if ok else '≤ 0: a cortina abre no pé'}); a sobreposição {za_txt}; junta "
           f"(corda comum) {_n(r['t_topo'], 3)} m na plataforma e {_n(r['t_pe'], 3)} m no pé (eixos a "
           f"{_n(r['d_pe'], 3)} m). Sobreposição mínima no pé sem valor normativo: limite > 0 (D-70, "
           f"a decidir; D-97).")
    return _check(ATENDE if ok else NAO_ATENDE, r['e_pe'], 0., det, memoria)


# ============================================================================= trecho
def _comprimento(segment, ficha):
    """(L da cabeça ao pé, ficha) — L None se a ficha não tem solução."""
    if ficha is None:
        from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
        ficha = FI.ficha_trecho(segment)
    L = getattr(ficha, 'comprimento', None)
    if getattr(ficha, 'D_adotada', None) is None or L is None or L <= TOL:
        return None, ficha
    return L, ficha


def verificar_secante(segment, s=None, ficha=None):
    """Sobreposição no pé de um trecho CORTINA validado (item 8.15; D-70, D-97). `s` = eixo a eixo
    (None = o informado, ≥ o real — conservador; `secante_projeto` usa o real); `ficha` = ficha
    adotada já calculada (None = `ficha.ficha_trecho(segment)`). Profundidades z medidas da
    PLATAFORMA de perfuração (topo do terreno contido; D-97). Devolve {estado, checks, avisos, tipo,
    s, i, e, z_anula (da plataforma), cota_anula, z_cabeca, L (cabeça → pé), L_desvio (plataforma →
    pé = z_cabeca + L), e_pe, e_pe_cabeca (alternativa a decidir, desvio só da cabeça; informativo),
    e_fundo (z = H), t_topo, t_pe, d_pe, folga, folga_pe}."""
    if segment.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: a sobreposição das secantes exige a '
                         f'tipologia CORTINA.')
    c = segment['cortina']
    tipo = c['tipo']
    i = segment['criteria']['cortina']['tolerancia_verticalidade']
    s = c['s'] if s is None else s
    D, Dp = G.diametros(c)
    topo = P.cota_topo_cortina(segment)
    z_cab = topo - P.cota_arrasamento(segment)
    H = c['H']
    out = dict(tipo=tipo, s=s, i=i, z_cabeca=z_cab, e=None, z_anula=None, cota_anula=None, L=None,
               L_desvio=None, e_pe=None, e_pe_cabeca=None, e_fundo=None, t_topo=None, t_pe=None,
               d_pe=None, folga=None, folga_pe=None, avisos=[])
    if tipo == 'ESPACADA':
        ck = _check(NAO_APLICAVEL, None, None, 'Só se aplica às secantes (ESPACADA: estacas com vão '
                    'livre, sem sobreposição).')
        return dict(out, estado=NAO_APLICAVEL, checks=[ck])

    L, ficha = _comprimento(segment, ficha)
    Ld = None if L is None else z_cab + L          # da plataforma ao pé (D-97)
    if tipo == 'JUSTAPOSTA':
        out['folga'] = G.vao_livre(D, s)
        if L is None:
            det = (f'Justaposta: folga s − D = {_n(out["folga"], 3)} m na plataforma; folga no pé '
                   f'não calculada (ficha sem solução). Informativo (D-97).')
        else:
            out.update(L=L, L_desvio=Ld, folga_pe=folga_pe(D, s, i, Ld))
            det = (f'Justaposta (informativo, sem limite normativo — D-97): folga s − D = '
                   f'{_n(out["folga"], 3)} m na plataforma e (s − D) + 2·i·(z_cab + L) = '
                   f'{_n(out["folga"], 3)} + 2·{_n(i * 100, 2)} %·{_n(Ld)} = '
                   f'{_n(out["folga_pe"], 3)} m no pé com desvios opostos de verticalidade.')
        return dict(out, estado=NAO_APLICAVEL, checks=[_check(NAO_APLICAVEL, out['folga_pe'], None, det)])

    # SECANTE — z da plataforma (topo do terreno contido; D-97)
    e = G.sobreposicao(D, Dp, s)
    za = z_anula(e, i)
    out.update(e=e, z_anula=za, t_topo=_corda(D, Dp, s),
               cota_anula=None if za is None else topo - za,
               e_fundo=e - 2 * i * H)                   # fundo da escavação de projeto (z = H)
    if L is None:
        msg = getattr(ficha, 'mensagem', '') or ''
        det = (f'Sobreposição no pé não verificada: a ficha não tem solução, o comprimento da estaca '
               f'não está definido. e = {_n(e, 3)} m na plataforma; ' +
               ('não se anula (i = 0).' if za is None
                else f'anula-se a z* = {_n(za)} m da plataforma (cota {_n(out["cota_anula"])}).')
               + (f' Ficha: {msg}' if msg else ''))
        return dict(out, estado=NAO_VERIFICADO, checks=[_check(NAO_VERIFICADO, None, 0., det)])

    r = sobreposicao_pe(D, Dp, s, i, Ld)
    out.update(L=L, L_desvio=Ld, e_pe=r['e_pe'], t_pe=r['t_pe'], d_pe=r['d_pe'],
               e_pe_cabeca=e - 2 * i * L)
    mem = [f'Desvio acumulado desde a plataforma de perfuração (topo do terreno contido, cota '
           f'{_n(topo)}; D-97): cabeça no arrasamento a z_cab = {_n(z_cab)} m; L = {_n(L)} m (ficha '
           f'adotada) da cabeça ao pé → z_pé = z_cab + L = {_n(Ld)} m; i = {_n(i * 100, 2)} % '
           f'(Critérios, D-70).',
           f'No fundo da escavação (z = H = {_n(H)} m): e = {_n(e, 3)} − 2·i·{_n(H)} = '
           f'{_n(out["e_fundo"], 3)} m.',
           f'Alternativa a decidir (desvio só a partir da cabeça, D-97): e − 2·i·L = '
           f'{_n(out["e_pe_cabeca"], 3)} m (informativo).']
    ck = check_sobreposicao_pe(r, mem)
    if ck['estado'] == NAO_ATENDE:
        out['avisos'].append(
            f'{segment.get("name", "")}: sobreposição das secantes anula-se a {_n(za)} m da '
            f'plataforma (cota {_n(out["cota_anula"])}), acima do pé (z = {_n(Ld)} m): reduzir s, '
            f'aumentar D/Dp, reduzir a tolerância de verticalidade (executora) ou o comprimento '
            f'(D-70, D-97).')
    return dict(out, estado=ck['estado'], checks=[ck])


def secante_projeto(project, i, ficha=None):
    """`verificar_secante` do trecho CORTINA i com o espaçamento REAL (`geometria_trecho`; D-82)."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: não é CORTINA.')
    return verificar_secante(seg, s=G.geometria_trecho(project, i)['s'], ficha=ficha)
