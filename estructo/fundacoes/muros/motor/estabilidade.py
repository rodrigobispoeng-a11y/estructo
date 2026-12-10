"""Estabilidade do muro em L em fundação direta — cálculo puro, sem Streamlit.

Primeira parte (item 4.3): FORÇAS VERTICAIS por metro de muro, com braço e momento em torno da
aresta externa inferior da ponta (x = 0, y = 0). As verificações (tombamento, deslizamento,
tensões na base, capacidade de carga) são do item 4.4 e usam esta lista.

Convenções (CLAUDE.md, murocalc/secao.py, murocalc/empuxo.py): x horizontal apontando para o
aterro, y vertical para cima, origem na aresta inferior da base do lado externo; forças
verticais V > 0 para baixo; M = V·x (kN·m/m), positivo = estabilizante. Unidades kN, m, kPa.

Segunda parte (item 4.4a, no fim do módulo): `verificar_tombamento_deslizamento` — FS ao
tombamento e ao deslizamento (com e sem dente, passivo opcional, subpressão descontada de ΣV).
Terceira parte (item 4.4b): `tensoes_base` — e/B, tensões na base (inteira ou parcialmente
comprimida), σmáx × σadm, com as forças desfavoráveis só no pior caso; `verificar_trecho` junta
os 4 checks (D-32).
Quarta parte (item 4.4c): `solo_fundacao`, `capacidade_carga` (Meyerhof, Das cap. 8) e
`verificar_capacidade_carga` (FS = qu/σmáx no modo 'parameters' — D-33).

Corpo livre (Das, B. M., *Principles of Foundation Engineering*, 7ª ed., cap. 8, verificação
da estabilidade de muros de flexão: peso do concreto + peso do solo acima do talão até o plano
vertical pelo fim do talão + componente vertical Pv do empuxo nesse plano; Moliterno, *Caderno
de Muros de Arrimo*; Marchetti, *Muros de Arrimo*): o corpo livre é limitado pelo MESMO plano em
que o empuxo foi calculado no item 4.1 (`empuxo.plano_empuxo`, D-28):
- L-INT (Rankine ou Coulomb): plano vertical x = B. Entram o concreto, o solo sobre o talão
  (polígono `solo_talao` de secao.py: inclui a cunha sobre a face inclinada do fuste
  trapezoidal e a cunha do terrapleno β até x = B — D-08, D-09) e Ev no ponto do 4.1.
- L-EXT Rankine: plano vertical x = B pelo pé da face do aterro. No fuste trapezoidal há solo
  entre a face inclinada e x = B (cunha da divisa) dentro do corpo livre; seu peso é real, mas
  D-08 manda desprezá-lo como estabilizante. Ele é LISTADO como "só se desfavorável" (como a
  sobrecarga), para o item 4.4 incluí-lo apenas onde piorar a verificação (D-30).
- L-EXT Coulomb: plano = reta do pé (B, 0) ao ponto da face na cota h_solo. Entre essa reta e a
  face real só há CONCRETO (a reta corta a base e o fuste), já contado nas peças de concreto:
  não existe cunha de solo no corpo livre (D-30).

Classificação de cada força (`uso`):
- USO_SEMPRE ('sempre', estabilizante=True): concreto (base, fuste, dente), solo sobre o talão
  (L-INT), componente vertical do empuxo Ev e da água Uv no plano;
- USO_DESFAVORAVEL ('so_desfavoravel', estabilizante=False): sobrecarga q sobre o talão (D-17
  RESOLVIDA PELO ENGENHEIRO: não estabiliza nem no deslizamento nem no tombamento; continua
  gerando empuxo) e a cunha de solo/sobrecarga da divisa (L-EXT Rankine trapezoidal, D-08/D-30).
  O item 4.4 as soma só nas verificações em que forem desfavoráveis (tensão na base, e/B);
- USO_DESPREZADO ('desprezado', estabilizante=False): solo sobre a ponta (D-10) — listado só
  para a memória de cálculo; nunca entra.

Água (D-30): peso TOTAL do solo — γ acima do NA de cálculo (`empuxo.na_de_calculo`, D-13) e
γsat abaixo — e concreto com γc integral (sem empuxo hidrostático); a água é considerada pelas
pressões no contorno do corpo livre: na vertical do plano de empuxo (`agua` do 4.2, já no
empuxo) e a SUBPRESSÃO na face inferior da base (`empuxo.subpressao_base`, item 4.4). É a
análise em tensões totais, coerente com o empuxo do 4.2 (efetivo + u). A alternativa "peso
submerso γ' sem subpressão" só equivale quando a água é hidrostática em todo o contorno, o que não
é o caso (subpressão linear até a ponta, sem água à frente) — e as duas juntas contariam a água
duas vezes. Com NA >= h_solo o terrapleno inteiro (inclusive a cunha de β acima de h_solo) é
saturado, como no empuxo (D-29).

Camadas (soil.layers, D-29): interfaces horizontais em y = h_solo − Σ espessuras; a parte acima
de h_solo (cunha do terrapleno β) pertence à 1ª camada; cada camada tem γ e γsat próprios.
"""
import math

from estructo.fundacoes.muros.motor import empuxo as _E
from estructo.fundacoes.muros.motor import trecho as _P
from estructo.fundacoes.muros.motor import secao as _S
from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

USO_SEMPRE = 'sempre'
USO_DESFAVORAVEL = 'so_desfavoravel'
USO_DESPREZADO = 'desprezado'

_AREA_MIN = 1e-12          # m²; pedaços menores (recorte em interface) são descartados

_DAS = 'Das, Principles of Foundation Engineering, 7ª ed., cap. 8 (estabilidade de muros de flexão)'


# ----------------------------------------------------------------------------- polígonos
def peso_poligono(pontos, gamma):
    """Peso por metro de um polígono anti-horário de peso específico γ (kN/m³):
    {area (m²), V = γ·A (kN/m), x, y (centroide, m)} — fórmula do laço (secao.propriedades;
    Beer & Johnston, centroides)."""
    A, xc, yc = _S.propriedades([(float(x), float(y)) for x, y in pontos])
    return dict(area=A, V=gamma * A, x=xc, y=yc)


def _recortar(pontos, dentro, corte):
    """Um passo de Sutherland–Hodgman (Sutherland & Hodgman, "Reentrant polygon clipping",
    Comm. ACM 17(1), 1974) contra um semiplano."""
    out = []
    n = len(pontos)
    for i in range(n):
        p, q = pontos[i], pontos[(i + 1) % n]
        if dentro(q):
            if not dentro(p):
                out.append(corte(p, q))
            out.append(q)
        elif dentro(p):
            out.append(corte(p, q))
    return out


def recortar_faixa(pontos, y_min, y_max):
    """Parte do polígono (anti-horário) dentro da faixa horizontal y_min <= y <= y_max (convexa),
    por Sutherland–Hodgman. Devolve a lista de pontos (anti-horária) ou [] se a área for nula."""
    def corte_em(yc):
        def f(p, q):
            t = (yc - p[1]) / (q[1] - p[1])
            return (p[0] + t * (q[0] - p[0]), yc)
        return f
    pts = [(float(x), float(y)) for x, y in pontos]
    if y_min > -math.inf:
        pts = _recortar(pts, lambda p: p[1] >= y_min, corte_em(y_min))
    if pts and y_max < math.inf:
        pts = _recortar(pts, lambda p: p[1] <= y_max, corte_em(y_max))
    if len(pts) < 3 or _S.area_assinada(pts) <= _AREA_MIN:
        return []
    return pts


# ----------------------------------------------------------------------------- solo
def _faixas_solo(soil, na):
    """Faixas horizontais [(y_inf, y_sup, γ, rótulo)] cobrindo toda a altura, com o peso
    específico TOTAL de cada uma (γ acima do NA, γsat abaixo — D-30).
    na: altura do NA de cálculo acima da face inferior da base (None = sem água); NA >= h_solo
    satura tudo (inclusive a cunha de β acima de h_solo, como no empuxo — D-29)."""
    hs = soil['h_soil']
    if na is None:
        y_na = -math.inf
    elif na >= hs - 1e-9:
        y_na = math.inf
    else:
        y_na = na
    layers = soil.get('layers') or []
    if layers:
        camadas, topo = [], math.inf
        y = hs
        for i, k in enumerate(layers):
            base = -math.inf if i == len(layers) - 1 else y - k['thickness']
            camadas.append((base, topo, k['gamma'], k.get('gamma_sat'), f'camada {i + 1}'))
            topo, y = base, y - k['thickness']
    else:
        camadas = [(-math.inf, math.inf, soil['gamma'], soil.get('gamma_sat'), '')]
    out = []
    for y0, y1, g, gs, rot in camadas:
        if y_na > y0:                                   # parte saturada
            out.append((y0, min(y1, y_na), gs, (rot + ' ' if rot else '') + 'abaixo do NA', True))
        if y_na < y1:                                   # parte acima do NA
            out.append((max(y0, y_na), y1, g,
                        (rot + ' ' if rot else '') + ('acima do NA' if y_na > -math.inf else ''),
                        False))
    return out


def _pesar_solo(poligono, soil, na, grupo, nome, uso, origem):
    """Peso do solo de um polígono dividido em faixas de camada/NA (uma força por pedaço)."""
    out = []
    for y0, y1, g, rot, saturado in _faixas_solo(soil, na):
        pts = recortar_faixa(poligono['pontos'], y0, y1)
        if not pts:
            continue
        if saturado and not (g or 0) > 0:
            raise ValueError("Informe γsat em Solo e cargas (da camada, se houver camadas): o solo "
                             "sobre a estrutura fica abaixo do nível d'água de cálculo.")
        p = peso_poligono(pts, g)
        rotulo = f' ({rot.strip()})' if rot.strip() else ''
        out.append(_forca(nome + rotulo, grupo, p['V'], p['x'], p['y'], uso,
                          origem + ('; γsat abaixo do NA de cálculo (D-13, D-30)' if saturado
                                    else ''),
                          area=p['area'], gamma=g))
    return out


# ----------------------------------------------------------------------------- forças
def _forca(nome, grupo, V, x, y, uso, origem, **extra):
    f = dict(nome=nome, grupo=grupo, V=V, x=x, y=y, M=V * x, uso=uso,
             estabilizante=(uso == USO_SEMPRE), origem=origem)
    f.update(extra)
    return f


_NOMES_CONCRETO = dict(base='Concreto — base', fuste='Concreto — fuste', dente='Concreto — dente')


def forcas_verticais(segment, empuxo=None):
    """Forças verticais de um trecho validado (project.validate), por metro de muro.

    `empuxo`: resultado de `empuxo.empuxo_trecho(segment)` (calculado aqui se None).
    Devolve lista de dicts {nome, grupo, V (kN/m, > 0 para baixo), x, y (m, ponto de aplicação),
    M = V·x (kN·m/m, em torno de x = 0, y = 0; estabilizante +), uso, estabilizante, origem
    [, area, gamma]}. Grupos: concreto_base, concreto_fuste, concreto_dente, solo_talao,
    sobrecarga_talao, solo_cunha_divisa, sobrecarga_cunha_divisa, solo_ponta, empuxo_vertical,
    agua_vertical. Ver o cabeçalho do módulo para as hipóteses (D-08, D-09, D-10, D-17, D-30).
    Não altera o trecho."""
    sec, so, tip = segment['section'], segment['soil'], segment['typology']
    if empuxo is None:
        empuxo = _E.empuxo_trecho(segment)
    na, _ = _E.na_de_calculo(segment)
    metodo = segment['criteria']['method']
    geo = _S.secao(sec, tip, so)
    gc = segment['materials']['concrete_weight']
    hb, B = sec['base_height'], sec['B']
    q = so.get('q') or 0.
    forcas = []

    # concreto: área de cada peça × peso específico (NBR 6118:2026, 8.2.2: 25 kN/m³), dente incluído
    for k, p in geo['concreto'].items():
        forcas.append(_forca(_NOMES_CONCRETO[k], 'concreto_' + k, p['area'] * gc, p['xc'], p['yc'],
                             USO_SEMPRE, f'{_DAS}; peso próprio = A·γc (NBR 6118:2026, 8.2.2)',
                             area=p['area'], gamma=gc))

    # item 8.51: contrafortes, peso médio por metro, no lugar do solo que ocupam (D-176)
    if (sec.get('contrafortes') or {}).get('enabled'):
        # o muro do modelo não tem contrafortes; a cortina usa este módulo (M1, 10/12/2026) e tem
        from estructo.fundacoes.cortinas.motor import contrafortes as _CF
        cf = _CF.forca_peso(segment)
        forcas.append(_forca('Contrafortes (concreto no lugar do solo)', 'concreto_contrafortes', cf['V'], cf['x'], cf['y'], USO_SEMPRE, 'Peso médio por metro: (γc − γ)·A·t/s (D-176)'))

    # largura da sobrecarga em projeção horizontal (D-28 item 4): da face do aterro do fuste na
    # cota do terreno (ou no topo da base, se o terreno estiver abaixo dele) até x = B
    x_q = _E._x_face(sec, max(so['h_soil'], hb))
    larg_q = B - x_q

    if tip == 'L-INT':
        talao = geo['solo'].get('solo_talao')
        if talao is not None:
            forcas += _pesar_solo(talao, so, na, 'solo_talao', 'Solo sobre o talão', USO_SEMPRE,
                                  f'{_DAS}; polígono até o plano vertical x = B (D-09; cunha da '
                                  f'face inclinada D-08)')
        if q > 0 and larg_q > 1e-12:
            forcas.append(_forca('Sobrecarga sobre o talão', 'sobrecarga_talao', q * larg_q,
                                 x_q + larg_q / 2., max(so['h_soil'], hb), USO_DESFAVORAVEL,
                                 'D-17 resolvida pelo engenheiro: não estabiliza (tombamento e '
                                 'deslizamento); só onde desfavorável (4.4); gera empuxo'))
    elif metodo == 'Rankine':
        # L-EXT Rankine: cunha entre a face inclinada e o plano x = B (D-08/D-30)
        cunha = _cunha_divisa(sec, so)
        if cunha is not None:
            forcas += _pesar_solo(cunha, so, na, 'solo_cunha_divisa',
                                  'Solo entre a face inclinada e a divisa', USO_DESFAVORAVEL,
                                  'D-08/D-30: dentro do corpo livre do Rankine em x = B, '
                                  'desprezado como estabilizante; só onde desfavorável (4.4)')
            if q > 0 and larg_q > 1e-12:
                forcas.append(_forca('Sobrecarga sobre a cunha da divisa',
                                     'sobrecarga_cunha_divisa', q * larg_q, x_q + larg_q / 2.,
                                     max(so['h_soil'], hb), USO_DESFAVORAVEL,
                                     'D-17/D-30: não estabiliza; só onde desfavorável (4.4)'))
    # L-EXT Coulomb: entre o plano (reta do pé à face) e a face real só há concreto (D-30)

    # solo sobre a ponta: desprezado (D-10), listado para a memória (γ do bloco Solo)
    ponta = geo['solo'].get('solo_ponta')
    if ponta is not None:
        p = peso_poligono(ponta['pontos'], so['gamma'])
        forcas.append(_forca('Solo sobre a ponta (desprezado)', 'solo_ponta', p['V'], p['x'], p['y'],
                             USO_DESPREZADO, 'D-10: pode ser escavado; não entra no cálculo',
                             area=p['area'], gamma=so['gamma']))

    # componente vertical do empuxo no plano do 4.1 (Das, cap. 8: Pv = Pa·sen β no fim do talão;
    # Coulomb na face: Pv = Pa·sen(θ + δ), Ex. 8.2)
    forcas.append(_forca('Empuxo ativo — componente vertical Ev', 'empuxo_vertical', empuxo['Ev'],
                         empuxo['x_ap'], empuxo['y_ap_secao'], USO_SEMPRE,
                         f"{_DAS}; Ev no plano de empuxo ({empuxo['plano']['descricao']}), "
                         f"ω = {empuxo['inclinacao']:.2f}° (D-28)"))
    ag = empuxo['agua']
    if ag['Uv'] > 1e-12:
        forcas.append(_forca("Água no plano de empuxo — componente vertical Uv", 'agua_vertical',
                             ag['Uv'], ag['x_ap'], ag['y_ap_secao'], USO_SEMPRE,
                             'Pressão da água normal à face inclinada (D-29)'))
    forcas += forcas_do_topo(segment)
    return forcas


def _COM_TOPO(forcas):
    """Complemento da memória quando há peças apoiadas no topo (P.6c9c2)."""
    return ', peças no topo' if any(str(f['grupo']).startswith('carga_topo') for f in forcas) else ''


def forcas_do_topo(segment):
    """Estructo, P.6c9c2: as cargas das peças apoiadas no topo do fuste do muro não integrado (`segment['cargas_topo']`:
    [{nome, N (kN/m, > 0 para baixo), M (kN·m/m, > 0 traciona a face do aterro), permanente}], as médias por metro da
    D-381; uma entrada por caso: cada variável é uma família própria nas combinações do e/B e da σ, pelo `nome`). Aplicadas na superfície média do topo, x_c = a + t_topo/2; o momento entra como binário: em
    torno da aresta da ponta, M = N·x_c − M_topo (a carga deslocada para a frente, M_topo > 0, tira braço).
    Permanente: sempre (como o peso do muro). Variável: só onde desfavorece, em duas partes separadas, a força
    vertical (N·x_c) e o binário (−M_topo): cada parte que desfavorece o tombamento ou o deslizamento (N < 0; binário
    tombador, M_topo > 0) entra sempre; a que ajuda fica só nas verificações em que desfavorece (e/B e σ, família
    própria, como a sobrecarga). Separar a força do binário é mais conservador que o físico. No tombamento, a parte
    tombadora (M em torno da ponta < 0) vai ao denominador (`verificar_tombamento_deslizamento`)."""
    sec = segment['section']
    x_c, y_c = sec['a'] + sec['t_top'] / 2., sec['wall_height']
    origem = 'Peças apoiadas no topo (muro não integrado, S.7e2/D-360; média por metro, D-381)'
    saida = []
    for c in segment.get('cargas_topo') or ():
        N, M = float(c['N']), float(c.get('M', 0.))
        if abs(N) <= 1e-12 and abs(M) <= 1e-12:
            continue
        nome = c.get('nome') or 'Carga no topo do fuste'
        if c.get('permanente', True):
            f = _forca(nome, 'carga_topo', N, x_c, y_c, USO_SEMPRE, origem, M_topo=M)
            f['M'] = N * x_c - M
            saida.append(f)
            continue
        if abs(N) > 1e-12:
            saida.append(_forca(nome, 'carga_topo_variavel', N, x_c, y_c,
                                USO_SEMPRE if N < 0 else USO_DESFAVORAVEL,
                                origem + ('; variável que desfavorece (tração): sempre' if N < 0
                                          else '; variável: só onde desfavorável (4.4)'), familia=nome))
        if abs(M) > 1e-12:
            f = _forca(nome + ' — binário da excentricidade', 'carga_topo_variavel', 0., x_c, y_c,
                       USO_SEMPRE if M > 0 else USO_DESFAVORAVEL,
                       origem + ('; binário variável tombador: sempre' if M > 0
                                 else '; binário variável estabilizante: só onde desfavorável (4.4)'), M_topo=M,
                       familia=nome)
            f['M'] = -M
            saida.append(f)
    return saida


def _cunha_divisa(section, soil):
    """Polígono do solo entre a face do aterro inclinada do fuste e o plano vertical x = B, no
    L-EXT (Rankine): de (B, h) subindo pela face até a cota do terreno e o terrapleno β até x = B
    (mesma superfície de secao.poligonos_solo / empuxo.plano_empuxo). None se não houver."""
    hb, B = section['base_height'], section['B']
    hs = soil['h_soil']
    if hs <= hb:
        return None
    xf = _S.x_face_aterro(section, min(hs, section['wall_height']))
    if B - xf <= 1e-9:
        return None
    y_fim = hs + (B - xf) * math.tan(math.radians(soil.get('beta') or 0.))
    return _S.poligono([(B, hb), (B, y_fim), (xf, hs)])


def resumo(forcas):
    """Somas por classificação: V_estab, M_estab (uso 'sempre'); V_desfav, M_desfav (só onde
    desfavorável); V_desprezado, M_desprezado; e por grupo {grupo: {V, M}}."""
    def soma(uso):
        fs = [f for f in forcas if f['uso'] == uso]
        return sum(f['V'] for f in fs), sum(f['M'] for f in fs)
    out = {}
    for chave, uso in (('estab', USO_SEMPRE), ('desfav', USO_DESFAVORAVEL),
                       ('desprezado', USO_DESPREZADO)):
        out['V_' + chave], out['M_' + chave] = soma(uso)
    grupos = {}
    for f in forcas:
        g = grupos.setdefault(f['grupo'], dict(V=0., M=0.))
        g['V'] += f['V']
        g['M'] += f['M']
    out['grupos'] = grupos
    return out


# =============================================================================================
# Item 4.4a — tombamento e deslizamento (fundação direta)
# =============================================================================================
# Referências: Das, Principles of Foundation Engineering, 7ª ed., cap. 8 (FS tombamento =
# ΣMR/ΣMO em torno da ponta; FS deslizamento = [ΣV·tg(k1·φ'2) + B·k2·c'2 + Pp]/(Pa·cos α),
# k1 = k2 = 2/3; base shear key: passivo até o fundo do dente, D1 = D + altura do dente);
# NBR 11682:2009 (FS mínimos: criteria.fs_overturning = 2,0, criteria.fs_sliding = 1,5 — D-07).
# Hipóteses (docs/DUVIDAS.md D-31):
# - solo da base: φ' e c' de `solo_fundacao` (item 4.4c, D-33): do solo de fundação no modo
#   'parameters'; do ATERRO no modo 'sigma_adm' (sem parâmetros no modelo); phi_base/c_base
#   sobrescrevem;
#   coesão na base desprezada por padrão (coesao_base=False, coerente com D-28);
# - subpressão (tensões totais, D-30) descontada de ΣV no deslizamento; no tombamento vale a
#   forma mais conservadora entre somá-la ao tombador e subtraí-la do estabilizante;
# - passivo só com soil.passive: Rankine (δ = 0, terreno horizontal), solo à frente sem água,
#   reduzido por fs_passivo = 2 (padrão). Sem dente: altura D = h_frente (medida da face
#   inferior da base, inclui a espessura da base — Das, Ex. 8.1). Com dente (`passivo_dente`):
#   'abaixo_da_base' (PADRÃO; METU CE366 P1): só entre o fundo da base e o fundo do dente,
#     Pp = Kp·(γ·h_s·h_d + ½γ·h_d²), sobrecarga = solo à frente acima do TOPO da base,
#     h_s = máx(h_frente − h, 0) (o enunciado da METU; D-38 — a espessura da base não conta);
#   'abaixo_da_base_sem_sobrecarga': idem sem a sobrecarga γ·h_s (solo à frente escavável,
#     coerente com D-10) — a mais conservadora;
#   'das' (Das, cap. 8, "base shear key"): da superfície à frente ao fundo do dente,
#     D1 = h_frente + h_d — a menos conservadora;
# - dente sem passivo: não acrescenta resistência (só o peso, já nas forças);
# - com dente, o empuxo ativo do DESLIZAMENTO é prolongado até o fundo do dente (plano x = B de
#   altura H' + h_d; mesma lógica de NA, camadas e sobrecarga — empuxo.empuxo_trecho com
#   `prolongamento`); o atrito continua tg(k1·φ') em B. O TOMBAMENTO e o Ev de ΣV usam o plano
#   do 4.1 (até y = 0): o trecho do ativo abaixo da aresta da ponta daria momento ESTABILIZANTE
#   em torno dela e um Ev maior — desprezá-los é a favor da segurança (D-31).

ATENDE, NAO_ATENDE, NAO_VERIFICADO = 'Atende', 'Não atende', 'Não verificado'
# verificação da fundação direta que não se aplica à fundação em estacas (item 6.2a, D-54): fica
# fora do pior estado (mesmo rótulo e cor cinza de interface/comum.py)
NAO_APLICAVEL = 'Não aplicável'
PASSIVO_DENTE = ('abaixo_da_base', 'abaixo_da_base_sem_sobrecarga', 'das')
_ORDEM_ESTADOS = (NAO_ATENDE, NAO_VERIFICADO, ATENDE)


def pior_estado(estados):
    """Pior estado: "Não atende" > "Não verificado" > "Atende" (lista vazia: "Atende");
    "Não aplicável" é ignorado."""
    estados = set(estados)
    return next((e for e in _ORDEM_ESTADOS if e in estados), ATENDE)


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _nt(v, grandeza, casas=2):
    """Item 8.78b: número do cálculo (kN...) no sistema dos textos, sem a unidade (cadeias de fórmula)."""
    return _n(_U.vt(v, grandeza), _U.ctg(casas, grandeza))


def kp_rankine(phi):
    """Kp = tg²(45° + φ'/2) — Rankine, terreno horizontal, δ = 0 (Das, cap. 7)."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    return math.tan(math.radians(45. + phi / 2.)) ** 2


def empuxo_passivo(gamma, phi, D, c=0., q=0., coesao=False):
    """Empuxo passivo de Rankine numa altura D (m) com sobrecarga vertical q no topo da zona
    passiva (Das, cap. 7 e Ex. 8.1): σp(z) = Kp·(q + γz) + 2c'√Kp (c' só se coesao=True);
    Pp = Kp·(q·D + ½γD²) + 2c'√Kp·D. Devolve {Kp, D, Pp, y (altura do ponto de aplicação acima
    do fundo da zona passiva)}."""
    kp = kp_rankine(phi)
    if D <= 0:
        return dict(Kp=kp, D=0., Pp=0., y=0.)
    cc = c if coesao else 0.
    p_q, p_g, p_c = kp * q * D, kp * gamma * D * D / 2., 2. * cc * math.sqrt(kp) * D
    Pp = p_q + p_g + p_c
    y = ((p_q + p_c) * D / 2. + p_g * D / 3.) / Pp if Pp > 0 else 0.
    return dict(Kp=kp, D=D, Pp=Pp, y=y)


def fs_tombamento(M_estab, M_tomb, M_sub=0.):
    """FS ao tombamento em torno da aresta externa da ponta (Das, cap. 8: ΣMR/ΣMO).
    Com subpressão (momento M_sub > 0, tombador) há duas formas usuais: somada ao tombador
    M_estab/(M_tomb + M_sub) ou subtraída do estabilizante (M_estab − M_sub)/M_tomb; vale a
    MENOR (conservadora — D-31; para FS > 1 é a forma "somada ao tombador")."""
    den = M_tomb + M_sub
    fs_s = M_estab / den if den > 0 else math.inf
    fs_d = (M_estab - M_sub) / M_tomb if M_tomb > 0 else math.inf
    forma = 'somada ao tombador' if fs_s <= fs_d else 'subtraída do estabilizante'
    return dict(FS=min(fs_s, fs_d), FS_somado=fs_s, FS_subtraido=fs_d, forma=forma)


def fs_deslizamento(V, Eh, phi, B, c=0., U=0., k1=2 / 3, k2=2 / 3, Pp=0.):
    """FS ao deslizamento (Das, cap. 8):
    FS = [(ΣV − U)·tg(k1·φ') + k2·c'·B + Pp] / ΣEh, com ΣV − U >= 0 (subpressão U — D-30)."""
    N = max(V - U, 0.)
    R_at = N * math.tan(math.radians(k1 * phi))
    R_c = k2 * c * B
    R = R_at + R_c + Pp
    return dict(FS=(R / Eh) if Eh > 0 else math.inf, N=N, R_atrito=R_at, R_coesao=R_c, Pp=Pp, R=R)


def _check(nome, estado, valor, limite, detalhe, fonte):
    return dict(verificacao=nome, estado=estado, valor=valor, limite=limite, detalhe=detalhe,
                fonte=fonte)


# Fundação em estacas (item 6.2a; D-53, D-54): o bloco é equilibrado pelo binário de estacas e
# a reação do solo sob a base é desprezada — tombamento, deslizamento, e/B e tensão/capacidade
# do solo da fundação direta NÃO se aplicam; ficam "Não aplicável" com a remissão às
# verificações das estacas (`estacas.verificar_estacas`), que decidem o estado do trecho.
_NA_ESTACAS = {
    'FS tombamento': 'Não se aplica — fundação em estacas: o momento é equilibrado pelo binário '
                     '(compressão/tração das estacas); ver as verificações das estacas.',
    'FS deslizamento': 'Não se aplica — fundação em estacas: o empuxo horizontal vai às estacas '
                       '(atrito bloco-solo e passivo desprezados); ver "Estacas — esforço '
                       'horizontal".',
    'Excentricidade e/B': 'Não se aplica — fundação em estacas: reação do solo sob a base '
                          'desprezada; ver as verificações das estacas.',
    'Tensão na base σmáx': 'Não se aplica — fundação em estacas: reação do solo sob a base '
                           'desprezada; ver as verificações das estacas.',
    'Capacidade de carga': 'Não se aplica — fundação em estacas: a capacidade é a das estacas '
                           'informada; ver as verificações das estacas.',
}
_FONTE_NA = 'NBR 6122:2022 (fundações profundas); bloco sobre estacas (D-53, D-54)'


def _check_na_estacas(nome):
    return _check(nome, NAO_APLICAVEL, None, None, _NA_ESTACAS[nome], _FONTE_NA)


_FONTE_FS = 'NBR 11682:2009 (FS mínimo, D-07); Das, Principles of Foundation Engineering, cap. 8'


# ---------------------------------------------------------------- estabilidade global (item 7.5)
# ESPECIFICACAO, Cálculo, item 2: "estabilidade global indicada como verificação externa (aviso)".
# A NBR 11682:2009 (estabilidade de encostas; estruturas de contenção) exige a verificação da
# estabilidade global do conjunto contenção + maciço, com o fator de segurança mínimo fixado pela
# norma conforme o nível de segurança da obra. O MuroCalc NÃO calcula essa ruptura geral (superfície
# que passa por baixo da base e envolve muro, aterro e terreno de fundação): ela fica sempre com o
# estado próprio "Verificação externa", com o texto de obra e a remissão normativa. Os valores do FS
# mínimo da norma não estão nas referências do projeto e não são citados (D-62, como a D-07).
# Composição (D-62): a verificação externa NÃO entra em `checks` nem em `pior_estado` — não é uma
# falha calculada nem "Não verificado" por falta de dado; vai em `externas` e aparece SEMPRE como
# pendência externa em Resultados, na memória (seção Estabilidade e Pendências) e no PDF.
VERIFICACAO_EXTERNA = 'Verificação externa'
NOME_ESTABILIDADE_GLOBAL = 'Estabilidade global — verificação externa'
FONTE_ESTABILIDADE_GLOBAL = ('NBR 11682:2009 (estabilidade global da contenção com o maciço; FS mínimo '
                             'conforme o nível de segurança da obra — D-62)')
DETALHE_ESTABILIDADE_GLOBAL = (
    'Não calculada pelo MuroCalc: verificar à parte a ruptura geral do maciço (superfície que passa '
    'por baixo do muro, envolvendo muro, aterro, terreno de fundação e lençol) por análise de '
    'estabilidade de taludes (Bishop, Spencer ou similar, em programa próprio), com o FS mínimo da '
    'NBR 11682 para o nível de segurança da obra.')


def estabilidade_global(segment) -> dict:
    """Verificação externa da estabilidade global do trecho (item 7.5; ESPECIFICACAO, Cálculo, item
    2; NBR 11682:2009). Não calcula nada: devolve o check com estado "Verificação externa", sem
    valor nem limite, e as linhas da memória em linguagem de obra. Com estacas o texto pede que a
    análise inclua as estacas; com NA informado, o nível d'água do trecho (D-62)."""
    estacas = segment['foundation']['type'] != 'direct'
    na = (segment.get('soil') or {}).get('water_level')
    agua = ("o nível d'água informado no trecho e a sua possível elevação em chuvas" if na is not None
            else "o lençol freático e a possível elevação do nível d'água em chuvas (o trecho está sem "
                 "NA informado)")
    itens = ['o muro (peso e geometria da seção)', 'o aterro e a sobrecarga',
             'as camadas do terreno de fundação']
    if estacas:
        itens.append('as estacas (com a contribuição que o projeto geotécnico admitir)')
    corpo = '; '.join(itens) + f'; e {agua}'
    feitas = ('as estacas (compressão, tração e esforço horizontal) e o bloco' if estacas else
              'tombamento, deslizamento, excentricidade e tensão/capacidade de carga na base')
    memoria = [
        'O MuroCalc não calcula a estabilidade global (ruptura geral do maciço por uma superfície '
        'que passa por baixo da base e envolve o muro, o aterro e o terreno de fundação).',
        'Verificar à parte, por análise de estabilidade de taludes por equilíbrio limite (Bishop '
        f'simplificado, Spencer ou Morgenstern-Price, em programa próprio), considerando {corpo}.',
        'Fator de segurança mínimo: o da NBR 11682:2009 para o nível de segurança da obra (risco a '
        'vidas humanas e a danos materiais e ambientais), definido pelo responsável técnico.',
        f'As verificações calculadas aqui ({feitas}) não substituem a verificação da estabilidade '
        'global; esta pendência não muda o estado delas.',
    ]
    return dict(verificacao=NOME_ESTABILIDADE_GLOBAL, estado=VERIFICACAO_EXTERNA, valor=None,
                limite=None, detalhe=DETALHE_ESTABILIDADE_GLOBAL, fonte=FONTE_ESTABILIDADE_GLOBAL,
                memoria=memoria, externa=True)


def verificar_tombamento_deslizamento(segment, forcas=None, empuxo=None, phi_base=None,
                                      c_base=None, coesao_base=False, k1=2 / 3, k2=2 / 3,
                                      gamma_passivo=None, phi_passivo=None, fs_passivo=2.,
                                      subpressao='linear', passivo_dente='abaixo_da_base'):
    """Tombamento e deslizamento de um trecho validado em fundação direta (item 4.4a).

    forcas/empuxo: de `forcas_verticais`/`empuxo.empuxo_trecho` (calculados se None).
    phi_base, c_base: solo da base (padrão: `solo_fundacao` — solo de fundação no modo
    'parameters', aterro no modo 'sigma_adm'; D-31, D-33);
    c' só entra com coesao_base=True (padrão: desprezada). k1, k2: Das (2/3).
    gamma_passivo, phi_passivo: solo à frente (padrão: `solo_fundacao` — D-33);
    fs_passivo: redutor do passivo (padrão 2,0 — D-31). subpressao: 'linear' (padrão) ou 'retangular' (D-29).
    passivo_dente: 'abaixo_da_base' (padrão), 'abaixo_da_base_sem_sobrecarga' ou 'das' (D-31).
    Com dente, o ΣEh do deslizamento vem do ativo prolongado até o fundo do dente.
    Devolve {direta, tombamento, deslizamento, subpressao, passivo, hipoteses, checks, estado};
    tombamento/deslizamento trazem FS, limite, estado e `memoria` (linhas com números)."""
    cr, so, sec = segment['criteria'], segment['soil'], segment['section']
    fs_t, fs_d = cr['fs_overturning'], cr['fs_sliding']
    if segment['foundation']['type'] != 'direct':
        checks = [_check_na_estacas('FS tombamento'), _check_na_estacas('FS deslizamento')]
        return dict(direta=False, tombamento=None, deslizamento=None, subpressao=None,
                    passivo=None, hipoteses=[], checks=checks, estado=NAO_APLICAVEL)
    if fs_passivo < 1:
        raise ValueError('O redutor do empuxo passivo deve ser >= 1.')
    if passivo_dente not in PASSIVO_DENTE:
        raise ValueError(f"passivo_dente deve ser um de: {', '.join(PASSIVO_DENTE)}.")
    if empuxo is None:
        empuxo = _E.empuxo_trecho(segment)
    if forcas is None:
        forcas = forcas_verticais(segment, empuxo)
    B = sec['B']
    sf = solo_fundacao(segment)                    # D-33: solo de fundação ou aterro (modo σadm)
    phi_b = sf['phi'] if phi_base is None else phi_base
    c_b = sf['c'] if c_base is None else c_base
    c_usado = c_b if coesao_base else 0.

    # forças estabilizantes: só USO_SEMPRE (inclui Ev e Uv); desfavoráveis e desprezadas fora
    est = [f for f in forcas if f['uso'] == USO_SEMPRE]
    V = sum(f['V'] for f in est)
    M_estab = sum(f['M'] for f in est)

    # subpressão (tensões totais, D-30): NA do plano de empuxo (o mesmo usado no empuxo)
    sp = _E.subpressao_base(B, empuxo.get('nivel_agua'), None, gamma_w=empuxo.get('gamma_w'),
                            distribuicao=subpressao)
    U, M_sub = sp['U'], sp['U'] * sp['x_ap']

    # tombamento: Eh do solo e Uh da água (empuxo['M_tomb']) + subpressão
    # P.6c9c2: a parte tombadora das peças no topo (força ou binário com M em torno da ponta < 0) vai ao denominador
    # (Das: ΣMR/ΣMO), não descontada do estabilizante (que daria o FS maior)
    M_c = sum(-f['M'] for f in est if str(f['grupo']).startswith('carga_topo') and f['M'] < 0)
    M_estab += M_c
    M_tomb = empuxo['M_tomb'] + M_c
    t = fs_tombamento(M_estab, M_tomb, M_sub)
    mem_t = [f'ΣM estab. (concreto, solo sobre o talão, Ev{_COM_TOPO(forcas)}) = {_n(_U.vt(M_estab, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} '
             f'(sobrecarga e cunhas desfavoráveis fora — D-17/D-30)'
             + (f'; parte tombadora das peças no topo no M tomb.: {_nt(M_c, 'momento_m')} {_U.ut('momento_m')}'
                if M_c > 0 else ''),
             f'M tomb. do empuxo (Eh·y + água{" + peças no topo" if M_c > 0 else ""}) = {_n(_U.vt(M_tomb, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}']
    if U > 0:
        mem_t.append(f'Subpressão U = {_n(_U.vt(U, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} em x = {_n(sp["x_ap"], 3)} m: '
                     f'M_U = {_n(_U.vt(M_sub, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} ({t["forma"]}, forma mais conservadora — D-31)')
        mem_t.append(f'FS = mín[{_nt(M_estab, 'momento_m')}/({_nt(M_tomb, 'momento_m')} + {_nt(M_sub, 'momento_m')}); '
                     f'({_nt(M_estab, 'momento_m')} − {_nt(M_sub, 'momento_m')})/{_nt(M_tomb, 'momento_m')}] = {_n(t["FS"])} '
                     f'(mín. {_n(fs_t)})')
    else:
        mem_t.append(f'FS = {_nt(M_estab, 'momento_m')}/{_nt(M_tomb, 'momento_m')} = {_n(t["FS"])} (mín. {_n(fs_t)})')
    tomb = dict(FS=t['FS'], limite=fs_t, estado=ATENDE if t['FS'] >= fs_t - 1e-9 else NAO_ATENDE,
                M_estab=M_estab, M_tomb=M_tomb, M_sub=M_sub, forma_subpressao=t['forma'],
                FS_somado=t['FS_somado'], FS_subtraido=t['FS_subtraido'], memoria=mem_t)

    # passivo (opcional; D-31)
    key = sec.get('key') or {}
    h_dente = key['height'] if key.get('enabled') else 0.
    h_f = so.get('h_front') or 0.
    pas = None
    if so.get('passive'):
        g_p = sf['gamma_front'] if gamma_passivo is None else gamma_passivo
        f_p = sf['phi_front'] if phi_passivo is None else phi_passivo
        if h_dente <= 0 or passivo_dente == 'das':
            # Das, cap. 8 (Ex. 8.1; "base shear key": D1 = D + altura do dente)
            D_p, q_p = h_f + h_dente, 0.
            forma = ('da superfície à frente ao fundo do dente (Das)' if h_dente
                     else 'da superfície à frente à face inferior da base')
        elif passivo_dente == 'abaixo_da_base':
            # METU CE366 P1 ("vertical stress starting from the top level of the base"): só
            # abaixo da base, sobrecarga = solo à frente ACIMA DO TOPO da base,
            # q = γ·máx(h_frente − h, 0) — a espessura da base não conta (D-10, D-38)
            D_p, q_p = h_dente, g_p * max(h_f - sec['base_height'], 0.)
            forma = ('entre o fundo da base e o fundo do dente, solo à frente acima do topo da '
                     'base como sobrecarga')
        else:
            D_p, q_p = h_dente, 0.
            forma = 'entre o fundo da base e o fundo do dente, sem sobrecarga'
        pas = empuxo_passivo(g_p, f_p, D_p, c=c_b, q=q_p, coesao=coesao_base)
        pas.update(gamma=g_p, phi=f_p, q=q_p, forma=forma, fs_passivo=fs_passivo,
                   c=c_b if coesao_base else 0.,                 # item 8.65: o termo 2c'√Kp, para o desenho
                   Pp_usado=pas['Pp'] / fs_passivo)
    Pp_tot = pas['Pp'] if pas else 0.
    Pp = pas['Pp_usado'] if pas else 0.

    # ativo do deslizamento: prolongado até o fundo do dente, se houver (D-31)
    emp_d = _E.empuxo_trecho(segment, prolongamento=h_dente) if h_dente > 0 else empuxo
    Eh = emp_d['total']['Eh']
    d = fs_deslizamento(V, Eh, phi_b, B, c=c_usado, U=U, k1=k1, k2=k2, Pp=Pp)
    origem_phi = sf['origem'] if phi_base is None else "φ' informado para a base"
    mem_d = [f'ΣV estab. = {_n(_U.vt(V, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; subpressão U = {_n(_U.vt(U, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; N = ΣV − U = '
             f'{_n(_U.vt(d["N"], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}',
             f"Atrito: N·tg(k1·φ') = {_nt(d['N'], 'forca_m')}·tg({_n(k1, 3)}·{_n(phi_b, 1)}°) = "
             f"{_n(_U.vt(d['R_atrito'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} ({origem_phi})",
             (f"Coesão: k2·c'·B = {_n(k2, 3)}·{_nt(c_usado, 'pressao')}·{_n(B)} = {_n(_U.vt(d['R_coesao'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"
              if coesao_base else 'Coesão na base desprezada (padrão conservador — D-28/D-31)')]
    if h_dente > 0:
        mem_d.append(f"Empuxo ativo prolongado até o fundo do dente (plano x = B, H = "
                     f"{_n(emp_d['H'], 3)} m): ΣEh = {_n(_U.vt(Eh, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (até a face inferior da "
                     f"base: {_n(_U.vt(empuxo['total']['Eh'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}) — D-31")
    if pas:
        coes = ' + 2c′·√Kp·D' if coesao_base else ''
        mem_d.append(f"Passivo (Rankine, {pas['forma']}): Kp = tg²(45° + {_n(pas['phi'], 1)}°/2)"
                     f" = {_n(pas['Kp'], 3)}; D = {_n(pas['D'])} m; sobrecarga q = "
                     f"{_n(_U.vt(pas['q'], 'pressao'), 2)} {_U.ut('pressao')}; Pp = Kp·(q·D + ½·γ·D²){coes} = {_n(_U.vt(Pp_tot, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} "
                     f"÷ {_n(fs_passivo)} = {_n(_U.vt(Pp, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}")
    else:
        mem_d.append('Empuxo passivo não considerado (chave desligada em Solo e cargas)')
    mem_d.append(f"FS = ({_nt(d['R_atrito'], 'forca_m')} + {_nt(d['R_coesao'], 'forca_m')} + {_nt(Pp, 'forca_m')})/ΣEh "
                 f"{_nt(Eh, 'forca_m')} = {_n(d['FS'])} (mín. {_n(fs_d)})")
    desl = dict(FS=d['FS'], limite=fs_d, estado=ATENDE if d['FS'] >= fs_d - 1e-9 else NAO_ATENDE,
                V=V, U=U, N=d['N'], Eh=Eh, phi_base=phi_b, c_base=c_usado, k1=k1, k2=k2,
                R_atrito=d['R_atrito'], R_coesao=d['R_coesao'], Pp=Pp, Pp_total=Pp_tot,
                D_passivo=(pas['D'] if pas else 0.), empuxo=emp_d, memoria=mem_d)

    hip = [f"Solo da base: {sf['origem']}; coesão desprezada por padrão (D-31, D-33)",
           'Subpressão descontada de ΣV (tensões totais, D-30); no tombamento, a forma mais '
           'conservadora (D-31)',
           'Sobrecarga sobre o talão e cunha da divisa não estabilizam (D-17, D-30); solo sobre a '
           'ponta desprezado (D-10)',
           f'Passivo só com a chave ligada (Rankine, dividido por {_n(fs_passivo)}); com dente, '
           f'forma "{passivo_dente}" (D-31); dente sem passivo não acrescenta resistência',
           'Com dente, ativo do deslizamento prolongado até o fundo do dente; tombamento e Ev de '
           'ΣV com o plano até a face inferior da base (D-31)']
    checks = [_check('FS tombamento', tomb['estado'], tomb['FS'], fs_t, mem_t[-1], _FONTE_FS),
              _check('FS deslizamento', desl['estado'], desl['FS'], fs_d, mem_d[-1], _FONTE_FS)]
    # item 8.50 (D-174, decisão do engenheiro): topo travado antes do reaterro: tombamento e deslizamento não se aplicam
    tv = sec.get('travamento') or {}
    if tv.get('enabled') and tv.get('sequencia', 'reaterro_apos') == 'reaterro_apos':
        texto = 'Não aplicável: topo travado antes do reaterro.'
        checks = [_check(nome, NAO_APLICAVEL, None, None, texto, 'Decisão do engenheiro (D-174)') for nome in ('FS tombamento', 'FS deslizamento')]
        # as forças seguem no resultado, para as tabelas e as tensões; sem FS nem estado
        tomb, desl = dict(tomb, FS=None, limite=None, estado=NAO_APLICAVEL, memoria=[texto]), dict(desl, FS=None, limite=None, estado=NAO_APLICAVEL, memoria=[texto])
    return dict(direta=True, tombamento=tomb, deslizamento=desl, subpressao=sp, passivo=pas,
                hipoteses=hip, checks=checks, estado=pior_estado(c['estado'] for c in checks))


# =============================================================================================
# Item 4.4b — tensões na base, base parcialmente comprimida, e/B e σadm (fundação direta)
# =============================================================================================
# Referências: Das, Principles of Foundation Engineering, 7ª ed., cap. 8 ("check for bearing
# capacity failure": e = B/2 − (ΣMR − ΣMO)/ΣV; q = ΣV/B·(1 ± 6e/B) para e <= B/6; Exemplos 8.1
# e 8.2); base parcialmente comprimida (|e| > B/6, sem tração solo-base): diagrama triangular de
# comprimento 3·(B/2 − |e|) e σmáx = 2N/[3·(B/2 − |e|)] (Bowles, Foundation Analysis and Design,
# 5ª ed., muros de arrimo/sapatas excêntricas; Moliterno, Caderno de Muros de Arrimo);
# NBR 6122:2022 (σadm sem FS adicional — D-06; e/B máximo do critério do projeto, padrão 1/6 —
# D-02; área comprimida mínima de 2/3 da base não confirmada no texto da 2019 — D-32, só aviso).
# Hipóteses (docs/DUVIDAS.md D-32):
# - N = ΣV − U (força normal EFETIVA no contato base-solo; subpressão U de `subpressao_base`,
#   D-30) e momento em torno da ponta M = ΣM_estab + ΣM_desfav(caso) − M_tomb − U·x_U; o e/B usa
#   essa resultante efetiva (U alivia o talão e desloca a resultante para a ponta: e maior);
# - comparação com σadm (padrão `sigma_comparacao='total'`): máximo, ao longo da base, da tensão
#   TOTAL de contato σ'(x) + u(x) — a mais conservadora (sem água coincide com a efetiva);
#   opção 'efetiva' compara só σ'máx;
# - forças USO_DESFAVORAVEL (sobrecarga sobre o talão/cunha, cunha de solo da divisa — D-17,
#   D-30) entram por famílias: calculam-se todas as combinações (com e sem cada família) e, para
#   cada verificação, vale o PIOR caso (maior |e|/B; maior σ de comparação), indicado na saída.

TENSAO_SIGMA = ('total', 'efetiva')
_FAMILIAS = dict(sobrecarga_talao='sobrecarga', sobrecarga_cunha_divisa='sobrecarga',
                 solo_cunha_divisa='cunha_divisa')
_ROTULO_FAMILIA = dict(sobrecarga='sobrecarga', cunha_divisa='cunha de solo da divisa')
_FONTE_E = ('Das, Principles of Foundation Engineering, cap. 8; NBR 6122:2022 '
            '(e/B máximo do critério — D-02; D-32)')
_FONTE_S = ('Das, cap. 8; Bowles; Moliterno; NBR 6122:2022 (σmáx <= σadm sem FS adicional — '
            'D-06; D-32)')


def distribuicao_tensoes(N, B, e):
    """Distribuição linear de tensões sob base rígida de largura B (m), força normal N (kN/m) e
    excentricidade e (m; e > 0 = resultante deslocada para a ponta, x = 0).
    Das, cap. 8: |e| <= B/6 → σ = N/B·(1 ± 6|e|/B) (trapezoidal); |e| > B/6 → base parcialmente
    comprimida (sem tração no contato): triângulo de comprimento c = 3·(B/2 − |e|) a partir do
    bordo do lado da resultante, σmáx = 2N/(3·(B/2 − |e|)), σmín = 0 (Bowles; Moliterno).
    N <= 0 ou |e| >= B/2: resultante fora da base (sem equilíbrio) → σmáx = inf.
    Devolve {regime ('trapezoidal'|'parcial'|'fora'), N, B, e, sigma_max, sigma_min,
    comprimento (m comprimidos), fracao_comprimida, lado_max ('ponta'|'talao')}."""
    lado = 'ponta' if e >= 0 else 'talao'
    ae = abs(e)
    base = dict(N=N, B=B, e=e, lado_max=lado)
    if N <= 0 or ae >= B / 2. - 1e-12:
        return dict(base, regime='fora', sigma_max=math.inf, sigma_min=0., comprimento=0.,
                    fracao_comprimida=0.)
    if ae <= B / 6. + 1e-12:
        return dict(base, regime='trapezoidal', sigma_max=N / B * (1. + 6. * ae / B),
                    sigma_min=N / B * (1. - 6. * ae / B), comprimento=B, fracao_comprimida=1.)
    c = 3. * (B / 2. - ae)
    return dict(base, regime='parcial', sigma_max=2. * N / c, sigma_min=0., comprimento=c,
                fracao_comprimida=c / B)


def tensao_em(dist, x):
    """σ' (kPa) na abscissa x (m, da ponta) da distribuição de `distribuicao_tensoes`."""
    B, smax, smin = dist['B'], dist['sigma_max'], dist['sigma_min']
    if dist['regime'] == 'fora' or x < -1e-12 or x > B + 1e-12:
        return 0.
    s = x if dist['lado_max'] == 'ponta' else B - x        # distância ao bordo mais carregado
    if dist['regime'] == 'trapezoidal':
        return smax + (smin - smax) * s / B
    return max(smax * (1. - s / dist['comprimento']), 0.)


def _u_em(sp, x):
    """Subpressão (kPa) em x, interpolada linearmente entre os pontos de `subpressao_base`."""
    (x0, u0), (x1, u1) = sp['pontos']
    return u0 + (u1 - u0) * (x - x0) / (x1 - x0) if x1 > x0 else u0


def tensao_total_maxima(dist, sp):
    """Máximo de σ'(x) + u(x) ao longo da base (u de `subpressao_base`, linear; sp None = sem
    água): as duas parcelas são lineares por trechos, então o máximo está nos bordos ou no fim
    da zona comprimida. Devolve (σ_total_máx, x)."""
    if dist['regime'] == 'fora':
        return math.inf, None
    B = dist['B']
    xs = {0., B}
    if dist['regime'] == 'parcial':
        c = dist['comprimento']
        xs.add(c if dist['lado_max'] == 'ponta' else B - c)
    return max(((tensao_em(dist, x) + (_u_em(sp, x) if sp else 0.), x) for x in sorted(xs)),
               key=lambda t: t[0])


def caso_tensoes(N, M_estab, M_tomb, B, sp=None, M_U=0.):
    """Um caso de carga: N efetivo (kN/m, já sem U), momentos em torno da ponta (estabilizante
    M_estab, tombador M_tomb, subpressão M_U). x_R = (M_estab − M_tomb − M_U)/N;
    e = B/2 − x_R (Das, cap. 8). Devolve a distribuição + {x_R, e_B (= |e|/B), M_liquido,
    sigma_max_efetiva, sigma_max_total (σ' + u, = efetiva sem água), x_sigma_max}."""
    M = M_estab - M_tomb - M_U
    if N > 0:
        x_R = M / N
        e = B / 2. - x_R
    else:
        x_R, e = -math.inf, math.inf
    d = distribuicao_tensoes(N, B, e)
    st, xs = tensao_total_maxima(d, sp)
    d.update(x_R=x_R, e_B=abs(e) / B, M_liquido=M, sigma_max_efetiva=d['sigma_max'],
             sigma_max_total=st, x_sigma_max=xs)
    return d


def _familias(forcas):
    """{família: [forças USO_DESFAVORAVEL]} na ordem de aparição."""
    fam = {}
    for f in forcas:
        if f['uso'] == USO_DESFAVORAVEL:
            fam.setdefault(f.get('familia') or _FAMILIAS.get(f['grupo'], f['grupo']), []).append(f)
    return fam


def _rotulo_caso(chaves):
    if not chaves:
        return 'sem forças desfavoráveis'
    return 'com ' + ' e '.join(_ROTULO_FAMILIA.get(k, k) for k in chaves)


def tensoes_base(segment, forcas=None, empuxo=None, subpressao='linear',
                 sigma_comparacao='total'):
    """Excentricidade, tensões na base e comparação com σadm (item 4.4b), fundação direta.

    forcas/empuxo: de `forcas_verticais`/`empuxo.empuxo_trecho` (calculados se None).
    subpressao: 'linear' (padrão) ou 'retangular' (D-29). sigma_comparacao: 'total' (padrão,
    máximo de σ' + u) ou 'efetiva' (σ'máx) — D-32.
    Forças `USO_DESFAVORAVEL` por família (sobrecarga; cunha de solo da divisa): todas as
    combinações em `casos` {chave: caso}; chave 'nenhuma' ou famílias unidas por '+'. Vale o pior
    caso de cada verificação (`caso_e`, `caso_sigma`).
    Sem σadm ou no modo 'parameters' do solo de fundação: tensão "Não verificado" (a
    verificação passa a ser a capacidade de carga com FS, 4.4c — D-06, D-33).
    Devolve {direta, casos, caso_e, caso_sigma, e, e_B, sigma_max, sigma_max_efetiva,
    sigma_min, U, subpressao, excentricidade, tensao, avisos, hipoteses, checks, estado}."""
    cr, so, sec = segment['criteria'], segment['soil'], segment['section']
    eb_max = cr['e_max_ratio']
    sadm = so.get('sigma_adm')
    if sigma_comparacao not in TENSAO_SIGMA:
        raise ValueError(f"sigma_comparacao deve ser um de: {', '.join(TENSAO_SIGMA)}.")
    if segment['foundation']['type'] != 'direct':
        checks = [_check_na_estacas('Excentricidade e/B'),
                  _check_na_estacas('Tensão na base σmáx')]
        return dict(direta=False, casos={}, caso_e=None, caso_sigma=None, e=None, e_B=None,
                    sigma_max=None, sigma_max_efetiva=None, sigma_min=None, U=None,
                    subpressao=None, excentricidade=None, tensao=None, avisos=[], hipoteses=[],
                    checks=checks, estado=NAO_APLICAVEL)
    if empuxo is None:
        empuxo = _E.empuxo_trecho(segment)
    if forcas is None:
        forcas = forcas_verticais(segment, empuxo)
    B = sec['B']
    est = [f for f in forcas if f['uso'] == USO_SEMPRE]
    V0, M0 = sum(f['V'] for f in est), sum(f['M'] for f in est)
    M_tomb = empuxo['M_tomb']
    # subpressão (tensões totais, D-30): NA do plano de empuxo, como no 4.4a
    sp = _E.subpressao_base(B, empuxo.get('nivel_agua'), None, gamma_w=empuxo.get('gamma_w'),
                            distribuicao=subpressao)
    U, M_U = sp['U'], sp['U'] * sp['x_ap']

    # todas as combinações das famílias desfavoráveis (D-17, D-30)
    fam = _familias(forcas)
    nomes = list(fam)
    casos = {}
    for mask in range(2 ** len(nomes)):
        chaves = [nomes[i] for i in range(len(nomes)) if mask >> i & 1]
        fs = [f for k in chaves for f in fam[k]]
        V = V0 + sum(f['V'] for f in fs)
        M = M0 + sum(f['M'] for f in fs)
        c = caso_tensoes(V - U, M, M_tomb, B, sp, M_U)
        c.update(V=V, U=U, M_estab=M, M_tomb=M_tomb, M_U=M_U, familias=chaves,
                 rotulo=_rotulo_caso(chaves))
        c['sigma_max'] = (c['sigma_max_total'] if sigma_comparacao == 'total'
                          else c['sigma_max_efetiva'])
        casos['+'.join(chaves) or 'nenhuma'] = c
    # pior caso de cada verificação (empate: o primeiro, com menos forças)
    ordem = list(casos)
    caso_e = max(ordem, key=lambda k: (casos[k]['e_B'], -ordem.index(k)))
    caso_s = max(ordem, key=lambda k: (casos[k]['sigma_max'], -ordem.index(k)))
    ce, cs = casos[caso_e], casos[caso_s]

    # e/B
    mem_e = [f'ΣV (concreto, solo sobre o talão, Ev{_COM_TOPO(forcas)}) = {_n(_U.vt(V0, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; ΣM estab. = {_nt(M0, 'momento_m')} '
             f'{_U.ut('momento_m')}; M tomb. (empuxo + água) = {_n(_U.vt(M_tomb, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}']
    if U > 0:
        mem_e.append(f'Subpressão U = {_n(_U.vt(U, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} em x = {_n(sp["x_ap"], 3)} m (M_U = {_nt(M_U, 'momento_m')} '
                     f'{_U.ut('momento_m')}): N = ΣV − U, resultante efetiva no contato (D-30, D-32)')
    for c in casos.values():
        if c['regime'] == 'fora':
            txt = 'resultante fora da base (sem equilíbrio)'
        else:
            txt = (f'x_R = {_n(c["x_R"], 3)} m; e = B/2 − x_R = {_n(c["e"], 3)} m; '
                   f'|e|/B = {_n(c["e_B"], 3)}')
        mem_e.append(f'Caso {c["rotulo"]}: N = {_n(_U.vt(c["N"], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; {txt}')
    if ce['regime'] == 'fora':
        val_e, est_e = math.inf, NAO_ATENDE
        mem_e.append('Resultante fora da base: muro instável (Não atende)')
    else:
        val_e = ce['e_B']
        est_e = ATENDE if val_e <= eb_max + 1e-9 else NAO_ATENDE
        mem_e.append(f'Pior caso ({ce["rotulo"]}): |e|/B = {_n(val_e, 3)} '
                     f'(máx. {_n(eb_max, 3)}; D-02)')
        # área comprimida mínima de 2/3·B (NBR 6122 — item a confirmar, D-32): regra
        # conservadora enquanto não confirmada; a fração comprimida 3·(1/2 − |e|/B) decresce com
        # |e|/B, logo o pior caso do e/B é também o de menor fração (equivale a |e|/B <= 5/18)
        if ce['fracao_comprimida'] < 2 / 3 - 1e-9:
            est_e = NAO_ATENDE
            mem_e.append(f'Área comprimida = {_n(ce["comprimento"], 3)} m = '
                         f'{_n(100 * ce["fracao_comprimida"], 1)} % de B: área comprimida < 2/3·B '
                         f'(NBR 6122 — item a confirmar, D-32) — Não atende')
    exc = dict(valor=val_e, limite=eb_max, estado=est_e, caso=caso_e, rotulo=ce['rotulo'],
               memoria=mem_e)

    # σmáx × σadm
    mem_s = []
    for c in casos.values():
        if c['regime'] == 'fora':
            mem_s.append(f'Caso {c["rotulo"]}: resultante fora da base')
            continue
        if c['regime'] == 'trapezoidal':
            txt = (f'base inteiramente comprimida (|e| <= B/6): σ = N/B·(1 ± 6e/B) = '
                   f'{_nt(c["sigma_max_efetiva"], 'pressao')} / {_n(_U.vt(c["sigma_min"], 'pressao'), 2)} {_U.ut('pressao')}')
        else:
            txt = (f'base parcialmente comprimida (|e| > B/6): comprimento 3·(B/2 − |e|) = '
                   f'{_n(c["comprimento"], 3)} m ({_n(100 * c["fracao_comprimida"], 1)} % de B); '
                   f'σmáx = 2N/[3·(B/2 − |e|)] = {_n(_U.vt(c["sigma_max_efetiva"], 'pressao'), 2)} {_U.ut('pressao')}, σmín = 0')
        if U > 0:
            txt += f"; tensão total σ' + u máx. = {_n(_U.vt(c['sigma_max_total'], 'pressao'), 2)} {_U.ut('pressao')}"
        mem_s.append(f'Caso {c["rotulo"]}: {txt}')
    if cs['regime'] == 'fora':
        val_s, est_s = math.inf, NAO_ATENDE
        mem_s.append('Resultante fora da base: sem equilíbrio na base (Não atende)')
    elif sadm is None or _modo_fundacao(segment) == 'parameters':
        val_s, est_s = cs['sigma_max'], NAO_VERIFICADO
        mem_s.append('Solo de fundação por parâmetros: σmáx não é comparada com σadm; a '
                     'verificação é a capacidade de carga com FS (4.4c; D-06, D-33)')
    else:
        val_s = cs['sigma_max']
        est_s = ATENDE if val_s <= sadm + 1e-9 else NAO_ATENDE
        tipo = "tensão total σ' + u" if (sigma_comparacao == 'total' and U > 0) else 'σmáx'
        mem_s.append(f'Pior caso ({cs["rotulo"]}): {tipo} = {_n(_U.vt(val_s, 'pressao'), 2)} {_U.ut('pressao')} '
                     f'{"<=" if est_s == ATENDE else ">"} σadm = {_n(_U.vt(sadm, 'pressao'), 2)} {_U.ut('pressao')} '
                     f'(sem FS adicional — D-06)')
    ten = dict(valor=val_s, limite=sadm, estado=est_s, caso=caso_s, rotulo=cs['rotulo'],
               comparacao=sigma_comparacao, memoria=mem_s)

    # avisos: área comprimida < 2/3 de B (NBR 6122, item a conferir — D-32) e divisa (estacas)
    avisos = []
    parcial = [c for c in casos.values() if c['regime'] in ('parcial', 'fora')]
    if any(c['fracao_comprimida'] < 2 / 3 - 1e-9 for c in parcial):
        avisos.append('Área comprimida da base menor que 2/3 de B em algum caso — critério usual '
                      'da NBR 6122 para fundação direta sob momento (item a conferir — D-32).')
    if segment['typology'] == 'L-EXT' and (est_e == NAO_ATENDE or parcial):
        avisos.append('Muro de divisa (L-EXT): sem solo sobre o talão a resultante tende a sair '
                      'do núcleo central (base parcialmente comprimida ou e/B acima do limite) — '
                      'considerar fundação em estacas (binário).')

    hip = ['N = ΣV − U (resultante efetiva no contato base-solo; subpressão D-30) no e/B e nas '
           'tensões (D-32)',
           ("σ comparada com σadm: máximo da tensão TOTAL de contato σ' + u (conservador — D-32)"
            if sigma_comparacao == 'total' else "σ comparada com σadm: σ'máx efetiva (D-32)"),
           'Sobrecarga e cunha da divisa só onde desfavoráveis: pior caso com e sem cada uma, por '
           'verificação (D-17, D-30)',
           'σmáx <= σadm sem FS adicional (D-06); e/B máximo do critério do projeto (D-02)']
    checks = [_check('Excentricidade e/B', est_e, val_e, eb_max, mem_e[-1], _FONTE_E),
              _check('Tensão na base σmáx', est_s, val_s, sadm, mem_s[-1], _FONTE_S)]
    return dict(direta=True, casos=casos, caso_e=caso_e, caso_sigma=caso_s, e=ce['e'],
                e_B=ce['e_B'], sigma_max=cs['sigma_max'],
                sigma_max_efetiva=cs['sigma_max_efetiva'], sigma_min=cs['sigma_min'], U=U,
                subpressao=sp, excentricidade=exc, tensao=ten, avisos=avisos, hipoteses=hip,
                checks=checks, estado=pior_estado(c['estado'] for c in checks))


# =============================================================================================
# Item 4.4c — solo de fundação e capacidade de carga com FS (fundação direta)
# =============================================================================================
# Método (UM só; Das, Principles of Foundation Engineering, 7ª ed., cap. 8, "check for bearing
# capacity failure", Ex. 8.1 — equação geral de Meyerhof do cap. 3 com largura efetiva
# B' = B − 2e de Meyerhof):
#   qu = c'·Nc·Fcd·Fci + q·Nq·Fqd·Fqi + ½·γ·B'·Nγ·Fγd·Fγi   (sapata corrida: forma = 1)
#   Nq = tg²(45° + φ'/2)·e^(π tg φ') (Reissner, 1924); Nc = (Nq − 1)·cotg φ' (Prandtl, 1921;
#   φ' = 0: π + 2); Nγ = 2(Nq + 1)·tg φ' (Vesić, 1973) — Das, cap. 3, Tab. 3.3;
#   profundidade (Hansen, 1970; Das, cap. 3): D/B' <= 1: Fqd = 1 + 2 tg φ'(1 − sen φ')²·(D/B');
#   D/B' > 1: idem com arctg(D/B') (rad); Fcd = Fqd − (1 − Fqd)/(Nc tg φ') (φ' = 0:
#   1 + 0,4·D/B' ou 0,4·arctg(D/B')); Fγd = 1;
#   inclinação (Meyerhof & Hanna, 1981; Das, cap. 3): ψ = arctg(ΣEh/N); Fci = Fqi = (1 − ψ/90°)²;
#   Fγi = (1 − ψ/φ')² (0 se ψ >= φ');
#   FS = qu/σmáx (Das, cap. 8: qu/q_toe) >= criteria.fs_bearing (3,0; NBR 11682:2009 — D-07;
#   NBR 6122:2022, fator de segurança global da capacidade de carga de fundação direta — D-33).
# Hipóteses (docs/DUVIDAS.md D-33):
# - só no modo 'parameters' (com σadm vale o 4.4b, sem FS adicional — D-06);
# - D = h_frente se o passivo estiver ligado (o usuário declara que o solo à frente existe),
#   senão D = 0 (o solo à frente pode ser escavado — D-10); q = γ_frente·D, sem água à frente
#   (D-29: o modelo não tem NA à frente);
# - NA de cálculo presente (acima ou na cota da face inferior da base): termo de Nγ com
#   γ' = γsat − γw do solo de fundação (zona de ruptura submersa); sem NA, γ;
# - c' do solo de fundação entra na capacidade (parâmetro informado para isso; Das, Ex. 8.1);
# - N, e e σmáx de cada caso do 4.4b (N = ΣV − U, forças desfavoráveis em todas as combinações);
#   ψ com ΣEh total do 4.1/4.2 (solo + água); FS = mínimo entre os casos (o caso de menor FS pode
#   não ser o de maior σmáx).


def _modo_fundacao(segment):
    return (segment.get('foundation_soil') or {}).get('mode', 'sigma_adm')


def solo_fundacao(segment):
    """Parâmetros do solo sob a base e do solo à frente usados na estabilidade (D-33):
    modo 'parameters' → os do bloco `foundation_soil` (solo à frente: gamma_front/phi_front ou,
    se None, os do solo de fundação); modo 'sigma_adm' → os do ATERRO (comportamento do 4.4a,
    D-31), pois o modelo não tem o solo de fundação. Devolve {modo, gamma, gamma_sat, phi, c,
    gamma_front, phi_front, origem}."""
    so = segment['soil']
    f = segment.get('foundation_soil') or {}
    if so.get('perfil') and f.get('gamma') is not None and f.get('phi') is not None and _modo_fundacao(segment) != 'parameters':
        # item 8.66 (revisão): com perfil de solo, a camada na cota da base é o solo de fundação também no modo σadm (D-198)
        return dict(modo='sigma_adm', gamma=f['gamma'], gamma_sat=f.get('gamma_sat'), phi=f['phi'], c=f.get('c') or 0.,
                    gamma_front=f['gamma'], phi_front=f['phi'],
                    origem="φ' e c' da camada do perfil na cota da base (item 8.66, D-198)")
    if _modo_fundacao(segment) == 'parameters':
        return dict(modo='parameters', gamma=f['gamma'], gamma_sat=f.get('gamma_sat'),
                    phi=f['phi'], c=f.get('c') or 0.,
                    gamma_front=f['gamma'] if f.get('gamma_front') is None else f['gamma_front'],
                    phi_front=f['phi'] if f.get('phi_front') is None else f['phi_front'],
                    origem="φ' e c' do solo de fundação (D-33)")
    return dict(modo='sigma_adm', gamma=so['gamma'], gamma_sat=so.get('gamma_sat'),
                phi=so['phi'], c=so.get('c') or 0., gamma_front=so['gamma'], phi_front=so['phi'],
                origem="φ' e c' do aterro (modo σadm: solo de fundação sem parâmetros — D-31, "
                       "D-33)")


def fatores_capacidade(phi):
    """(Nc, Nq, Nγ) — Reissner/Prandtl/Vesić (Das, cap. 3, Tab. 3.3). φ' = 0: (π + 2, 1, 0)."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    if phi == 0:
        return math.pi + 2., 1., 0.
    t = math.tan(math.radians(phi))
    nq = math.tan(math.radians(45. + phi / 2.)) ** 2 * math.exp(math.pi * t)
    return (nq - 1.) / t, nq, 2. * (nq + 1.) * t


def capacidade_carga(c, phi, gamma, q, D, B, e, N, H):
    """Capacidade de carga última qu (kPa) de sapata corrida sob carga excêntrica e inclinada —
    equação geral de Meyerhof como em Das, cap. 8 (ver o cabeçalho desta seção): largura efetiva
    B' = B − 2|e|; fatores de profundidade de Hansen; inclinação de Meyerhof & Hanna com
    ψ = arctg(H/N). c (kPa), φ' (graus), γ (kN/m³, do termo de Nγ), q = sobrecarga na cota da
    base (kPa), D (m), B (m), e (m), N e H (kN/m). Devolve {B_ef, Nc, Nq, Ng, Fcd, Fqd, Fgd, psi,
    Fci, Fqi, Fgi, parcela_c, parcela_q, parcela_g, qu}."""
    Bp = B - 2. * abs(e)
    if Bp <= 0 or N <= 0:
        raise ValueError('Capacidade de carga: resultante fora da base (B − 2e <= 0 ou N <= 0).')
    nc, nq, ng = fatores_capacidade(phi)
    k = D / Bp if D <= Bp else math.atan(D / Bp)
    if phi > 0:
        t, s = math.tan(math.radians(phi)), math.sin(math.radians(phi))
        fqd = 1. + 2. * t * (1. - s) ** 2 * k
        fcd = fqd - (1. - fqd) / (nc * t)
    else:
        fqd, fcd = 1., 1. + .4 * k
    fgd = 1.
    psi = math.degrees(math.atan2(H, N))
    fci = fqi = (1. - psi / 90.) ** 2
    fgi = (1. - psi / phi) ** 2 if phi > 0 and psi < phi else 0.
    pc = c * nc * fcd * fci
    pq = q * nq * fqd * fqi
    pg = .5 * gamma * Bp * ng * fgd * fgi
    return dict(B_ef=Bp, Nc=nc, Nq=nq, Ng=ng, Fcd=fcd, Fqd=fqd, Fgd=fgd, psi=psi, Fci=fci,
                Fqi=fqi, Fgi=fgi, parcela_c=pc, parcela_q=pq, parcela_g=pg, qu=pc + pq + pg)


# Item 8.73 (D-205, decisão do engenheiro de 2026-11-04): a capacidade é a MENOR entre Meyerhof/Das (acima) e o
# EN 1997-1:2004, Anexo D (D.4, condição drenada), sapata corrida (forma = 1; m = m_B = 2 com B'/L' → 0), sem
# fatores de profundidade:
#   R/A' = c'·Nc·ic + q'·Nq·iq + ½·γ'·B'·Nγ·iγ;  Nγ = 2(Nq − 1)·tg φ';
#   iq = [1 − H/(V + A'c' cotg φ')]^m;  iγ = [1 − H/(V + A'c' cotg φ')]^(m+1);  ic = iq − (1 − iq)/(Nc·tg φ');
#   φ' = 0 (D.3, não drenada): ic = ½·(1 + √(1 − H/(A'c'))), iq = 1, iγ = 0.
CAPACIDADE_ENVOLTORIA_EN = True    # False = só Meyerhof/Das (o modelo de antes do 8.73; fixture dos testes)
M_FAIXA = 2.                       # EN 1997-1, D.4: m_B = (2 + B'/L')/(1 + B'/L') → 2 na sapata corrida


def capacidade_carga_en1997(c, phi, gamma, q, B, e, N, H):
    """qu (kPa) pelo EN 1997-1:2004, Anexo D, sapata corrida, condição drenada (ver o comentário acima): B' = B − 2|e|,
    A' = B' por metro. Mesmas unidades de `capacidade_carga`. Devolve {B_ef, Nc, Nq, Ng, ic, iq, ig, parcela_c,
    parcela_q, parcela_g, qu}."""
    Bp = B - 2. * abs(e)
    if Bp <= 0 or N <= 0:
        raise ValueError('Capacidade de carga: resultante fora da base (B − 2e <= 0 ou N <= 0).')
    nc, nq, _ = fatores_capacidade(phi)
    if phi > 0:
        t = math.tan(math.radians(phi))
        ng = 2. * (nq - 1.) * t
        base = max(0., 1. - H / (N + Bp * c / t))
        iq, ig = base ** M_FAIXA, base ** (M_FAIXA + 1.)
        ic = iq - (1. - iq) / (nc * t)
    else:
        ng, iq, ig = 0., 1., 0.
        ic = .5 * (1. + math.sqrt(max(0., 1. - H / (Bp * c)))) if c > 0 else 0.
    pc, pq, pg = c * nc * ic, q * nq * iq, .5 * gamma * Bp * ng * ig
    return dict(B_ef=Bp, Nc=nc, Nq=nq, Ng=ng, ic=ic, iq=iq, ig=ig, parcela_c=pc, parcela_q=pq, parcela_g=pg,
                qu=pc + pq + pg)


def capacidade_carga_envoltoria(c, phi, gamma, q, D, B, e, N, H):
    """Item 8.73 (D-205): {das (`capacidade_carga`), en (`capacidade_carga_en1997`), qu = a menor, governa
    ('Das' | 'EN 1997')}. Com `CAPACIDADE_ENVOLTORIA_EN` False, só Das."""
    das = capacidade_carga(c, phi, gamma, q, D, B, e, N, H)
    if not CAPACIDADE_ENVOLTORIA_EN:
        return dict(das=das, en=None, qu=das['qu'], governa='Das')
    en = capacidade_carga_en1997(c, phi, gamma, q, B, e, N, H)
    g = 'EN 1997' if en['qu'] < das['qu'] else 'Das'
    return dict(das=das, en=en, qu=min(das['qu'], en['qu']), governa=g)


_FONTE_Q = ('Das, Principles of Foundation Engineering, 7ª ed., cap. 3 e 8 (Meyerhof; Hansen; '
            'Meyerhof & Hanna); EN 1997-1:2004, Anexo D (a menor das duas — D-205); NBR 11682:2009 / NBR 6122:2022 '
            '(FS — D-07, D-33)')


def verificar_capacidade_carga(segment, forcas=None, empuxo=None, subpressao='linear',
                               sigma_comparacao='total', tensoes=None):
    """Capacidade de carga com FS (item 4.4c) — só no modo 'parameters' do solo de fundação.
    Modo 'sigma_adm': "Não verificado" (D-06); estacas: "Não aplicável" (a capacidade é a das
    estacas — `estacas.verificar_estacas`, D-54). `tensoes`: resultado de
    `tensoes_base` (calculado se None, com os mesmos subpressao/sigma_comparacao).
    Devolve {estado, FS, limite, caso, casos {chave: capacidade + FS}, D, q, gamma_ng, Eh,
    memoria, hipoteses, check}."""
    cr = segment['criteria']
    lim = cr['fs_bearing']
    nome = 'Capacidade de carga'

    def nv(det, fonte):
        return dict(estado=NAO_VERIFICADO, FS=None, limite=lim, caso=None, casos={}, D=None,
                    q=None, gamma_ng=None, Eh=None, memoria=[det], hipoteses=[],
                    check=_check(nome, NAO_VERIFICADO, None, lim, det, fonte))
    if segment['foundation']['type'] != 'direct':
        return dict(estado=NAO_APLICAVEL, FS=None, limite=None, caso=None, casos={}, D=None,
                    q=None, gamma_ng=None, Eh=None, memoria=[_NA_ESTACAS[nome]], hipoteses=[],
                    check=_check_na_estacas(nome))
    if _modo_fundacao(segment) != 'parameters':
        return nv('Solo de fundação por σadm: verifica-se σmáx <= σadm sem FS adicional (D-06).',
                  _FONTE_S)
    so = segment['soil']
    sf = solo_fundacao(segment)
    if empuxo is None:
        empuxo = _E.empuxo_trecho(segment)
    if forcas is None:
        forcas = forcas_verticais(segment, empuxo)
    if tensoes is None:
        tensoes = tensoes_base(segment, forcas=forcas, empuxo=empuxo, subpressao=subpressao,
                               sigma_comparacao=sigma_comparacao)
    B = segment['section']['B']
    D = (so.get('h_front') or 0.) if so.get('passive') else 0.
    q = sf['gamma_front'] * D
    na = empuxo.get('nivel_agua')
    gw = empuxo.get('gamma_w') or _E.GAMMA_W
    if na is not None:
        if sf['gamma_sat'] is None:
            raise ValueError("Informe γsat do solo de fundação: há nível d'água de cálculo na "
                             "cota da base (termo de Nγ com γ' — D-33).")
        g_ng = sf['gamma_sat'] - gw
    else:
        g_ng = sf['gamma']
    Eh = empuxo['total']['Eh']

    casos = {}
    for k, c in tensoes['casos'].items():
        if c['regime'] == 'fora':
            casos[k] = dict(FS=0., qu=0., sigma=c['sigma_max'], rotulo=c['rotulo'], fora=True)
            continue
        env = capacidade_carga_envoltoria(sf['c'], sf['phi'], g_ng, q, D, B, c['e'], c['N'], Eh)
        r = dict(env['das'])
        r.update(qu_das=env['das']['qu'], qu_en=None if env['en'] is None else env['en']['qu'], en=env['en'],
                 qu=env['qu'], governa=env['governa'])
        r.update(FS=r['qu'] / c['sigma_max'], sigma=c['sigma_max'], rotulo=c['rotulo'],
                 fora=False)
        casos[k] = r
    ordem = list(casos)
    caso = min(ordem, key=lambda k: (casos[k]['FS'], ordem.index(k)))
    FS = casos[caso]['FS']
    estado = ATENDE if FS >= lim - 1e-9 else NAO_ATENDE

    tipo = "σ' + u" if (sigma_comparacao == 'total' and tensoes['U'] > 0) else 'σmáx'
    mem = [f"Solo de fundação: γ = {_n(_U.vt(sf['gamma'], 'peso_especifico'), _U.ct(2))} {_U.ut('peso_especifico')}, φ' = {_n(sf['phi'], 1)}°, "
           f"c' = {_n(_U.vt(sf['c'], 'pressao'), 2)} {_U.ut('pressao')}; termo de Nγ com γ = {_n(_U.vt(g_ng, 'peso_especifico'), _U.ct(2))} {_U.ut('peso_especifico')}"
           + (" (γ' = γsat − γw: NA de cálculo na cota da base — D-33)" if na is not None
              else ''),
           (f"Embutimento D = {_n(D)} m (passivo ligado: solo à frente existe), q = γ_frente·D = "
            f"{_nt(sf['gamma_front'], 'peso_especifico')}·{_n(D)} = {_n(_U.vt(q, 'pressao'), 2)} {_U.ut('pressao')}" if D > 0 else
            'Embutimento D = 0 (passivo desligado: solo à frente pode ser escavado — D-10, '
            'D-33)'),
           f'ΣEh = {_n(_U.vt(Eh, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (inclinação ψ = arctg(ΣEh/N))']
    for k, r in casos.items():
        if r['fora']:
            mem.append(f"Caso {r['rotulo']}: resultante fora da base — FS = 0")
            continue
        mem.append(f"Caso {r['rotulo']}: B' = B − 2e = {_n(r['B_ef'], 3)} m; Nc = {_n(r['Nc'])}, "
                   f"Nq = {_n(r['Nq'])}, Nγ = {_n(r['Ng'])}; Fcd = {_n(r['Fcd'], 3)}, "
                   f"Fqd = {_n(r['Fqd'], 3)}; ψ = {_n(r['psi'])}°, Fci = Fqi = {_n(r['Fci'], 3)}, "
                   f"Fγi = {_n(r['Fgi'], 3)}; qu = {_nt(r['parcela_c'], 'pressao')} + {_nt(r['parcela_q'], 'pressao')} + "
                   f"{_nt(r['parcela_g'], 'pressao')} = {_n(_U.vt(r['qu_das'], 'pressao'), 2)} {_U.ut('pressao')} (Meyerhof/Das)"
                   + ('' if r['en'] is None else
                      f"; EN 1997, Anexo D: Nγ = {_n(r['en']['Ng'])}, ic = {_n(r['en']['ic'], 3)}, "
                      f"iq = {_n(r['en']['iq'], 3)}, iγ = {_n(r['en']['ig'], 3)}; qu = "
                      f"{_nt(r['en']['parcela_c'], 'pressao')} + {_nt(r['en']['parcela_q'], 'pressao')} + {_nt(r['en']['parcela_g'], 'pressao')} = "
                      f"{_n(_U.vt(r['qu_en'], 'pressao'), 2)} {_U.ut('pressao')}; governa {r['governa']} (a menor, D-205)")
                   + f"; FS = qu/{tipo} = {_nt(r['qu'], 'pressao')}/{_nt(r['sigma'], 'pressao')} = {_n(r['FS'])}")
    mem.append(f"Pior caso ({casos[caso]['rotulo']}): FS = {_n(FS)} (mín. {_n(lim)})"
               + ('' if casos[caso].get('governa') is None else f"; qu governa {casos[caso]['governa']}"))
    hip = ["Capacidade de carga: Meyerhof com B' = B − 2e, profundidade de Hansen, inclinação de "
           'Meyerhof & Hanna (Das, cap. 8); FS = qu/σmáx, mínimo entre os casos (D-33)'
           + ('; qu = a menor entre essa e a do EN 1997-1, Anexo D (sapata corrida, sem profundidade, '
              "Nγ = 2(Nq − 1)·tg φ', inclinação com m = 2 — D-205)" if CAPACIDADE_ENVOLTORIA_EN else ''),
           "D = h_frente só com o passivo ligado; NA de cálculo → γ' no termo de Nγ (D-33)"]
    return dict(estado=estado, FS=FS, limite=lim, caso=caso, casos=casos, D=D, q=q,
                gamma_ng=g_ng, Eh=Eh, memoria=mem, hipoteses=hip,
                check=_check(nome, estado, FS, lim, mem[-1], _FONTE_Q))


def verificar_trecho(segment, subpressao='linear', sigma_comparacao='total', **kw_fs):
    """Estabilidade de um trecho (itens 4.4a, 4.4b e 4.4c): sempre 4 checks, na ordem
    ['FS tombamento', 'FS deslizamento', 'Excentricidade e/B', X] e o pior estado, com
    X = 'Tensão na base σmáx' (σmáx <= σadm, sem FS — modo 'sigma_adm', D-06) ou
    'Capacidade de carga' (FS = qu/σmáx — modo 'parameters'); o 4º check SUBSTITUI o outro
    para não contar a segurança duas vezes (D-06, D-33).
    kw_fs vai para `verificar_tombamento_deslizamento` (phi_base, passivo_dente, ...).
    Devolve {direta, forcas, empuxo, fs (4.4a), tensoes (4.4b), capacidade (4.4c), checks,
    avisos, hipoteses, estado}.

    Fundação em estacas (item 6.2a; D-54): os mesmos 4 checks com "Não aplicável" (remetem às
    estacas) seguidos das 5 verificações de `estacas.verificar_estacas` (compressão da frente e
    do tardoz, tração da frente e do tardoz, horizontal); o estado é o pior das estacas. Traz
    também `estacas` (resultado de verificar_estacas, com o binário) e o `empuxo` do trecho.

    Nos dois casos, `externas` = [estabilidade_global(segment)] (item 7.5): estado "Verificação
    externa", fora de `checks` e de `estado` (D-62)."""
    _P.exigir_muro(segment)        # trecho CORTINA: cálculo próprio (Fase 8, item 8.19)
    externas = [estabilidade_global(segment)]
    if segment['foundation']['type'] != 'direct':
        # Estructo (P.6c10, 17/11/2026): o muro em estacas veio do MuroCalc (`motor.estacas` e `motor.bloco_estacas`)
        from estructo.fundacoes.muros.motor import estacas as _EST       # import tardio: estacas → esforcos → este
        fs, ten = verificar_tombamento_deslizamento(segment), tensoes_base(segment)
        cap = verificar_capacidade_carga(segment)
        ve = _EST.verificar_estacas(segment, subpressao=subpressao)
        checks = fs['checks'] + ten['checks'] + ve['checks']
        return dict(direta=False, forcas=[], empuxo=ve['binario']['acoes']['dados']['empuxo'],
                    fs=fs, tensoes=ten, capacidade=cap, estacas=ve, checks=checks,
                    avisos=list(ve['avisos']), hipoteses=list(ve['hipoteses']),
                    externas=externas, estado=pior_estado(c['estado'] for c in checks))
    empuxo = _E.empuxo_trecho(segment)
    forcas = forcas_verticais(segment, empuxo)
    fs = verificar_tombamento_deslizamento(segment, forcas=forcas, empuxo=empuxo,
                                           subpressao=subpressao, **kw_fs)
    ten = tensoes_base(segment, forcas=forcas, empuxo=empuxo, subpressao=subpressao,
                       sigma_comparacao=sigma_comparacao)
    cap = verificar_capacidade_carga(segment, forcas=forcas, empuxo=empuxo, tensoes=ten,
                                     sigma_comparacao=sigma_comparacao)
    quarto = cap['check'] if _modo_fundacao(segment) == 'parameters' else ten['checks'][1]
    checks = fs['checks'] + [ten['checks'][0], quarto]
    return dict(direta=True, forcas=forcas, empuxo=empuxo, fs=fs, tensoes=ten, capacidade=cap,
                checks=checks, avisos=list(ten['avisos']),
                hipoteses=fs['hipoteses'] + ten['hipoteses'] + cap['hipoteses'],
                externas=externas, estado=pior_estado(c['estado'] for c in checks))
