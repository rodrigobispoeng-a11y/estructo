"""Geometria da seção transversal do muro em L (item 0.4) — cálculo puro, sem Streamlit.

Convenção (murocalc/project.py): x horizontal apontando para o aterro, y vertical para cima,
origem na aresta inferior da base do lado externo (face sem aterro); `a` = comprimento da ponta
(x da face livre do fuste); alturas medidas a partir da face inferior da base. Unidades: m, m².
Todas as áreas são por metro de muro (seção transversal).

Peças de concreto (polígonos anti-horários):
- 'base'  : retângulo [0, B] x [0, h];
- 'fuste' : de y = h a y = h_muro. Face livre vertical em x = a; face do lado do aterro em
            x = a + t_base no pé e x = a + t_topo no topo (inclinada se trapezoidal).
            HIPÓTESE (docs/DUVIDAS.md D-08): no fuste trapezoidal só a face do aterro é inclinada;
- 'dente' : retângulo [position, position + width] x [-height, 0] (só se key.enabled).

Solo que pesa sobre a estrutura (para forças estabilizantes, item 4.3, e figuras):
- 'solo_talao' (só L-INT): região acima da base entre a face do aterro do fuste e x = B, até
  h_solo junto ao fuste; inclui a cunha sobre a face inclinada do fuste trapezoidal; com
  terrapleno inclinado β a superfície parte de (x_face(h_solo), h_solo) e sobe com tg β até
  x = B (Rankine com plano virtual vertical no fim do talão — Das, Princípios de Engenharia de
  Fundações, cap. de muros de arrimo). Se h_solo <= h, não há solo sobre o talão.
- 'solo_ponta': retângulo [0, a] x [h, h_frente] se h_frente > h e a > 0 (L-INT e L-EXT).
- L-EXT (divisa): não há talão, logo não há 'solo_talao'; a cunha de solo sobre a face inclinada
  do fuste trapezoidal é desprezada (a favor da segurança — D-08).
"""
import math

# ----------------------------------------------------------------------------- polígono
# Fórmula do laço (shoelace / Gauss) para área e centroide de polígono simples:
#   A  = 1/2 Σ (x_i y_{i+1} - x_{i+1} y_i)
#   x̄ = 1/(6A) Σ (x_i + x_{i+1})(x_i y_{i+1} - x_{i+1} y_i)
#   ȳ = 1/(6A) Σ (y_i + y_{i+1})(x_i y_{i+1} - x_{i+1} y_i)
# Ref.: P. Bourke, "Calculating the area and centroid of a polygon" (1988); Beer & Johnston,
# Mecânica Vetorial para Engenheiros: Estática (centroides de áreas compostas).


def area_assinada(pontos):
    """Área com sinal (> 0 se anti-horário), pela fórmula do laço."""
    n = len(pontos)
    return 0.5 * sum(pontos[i][0] * pontos[(i + 1) % n][1] - pontos[(i + 1) % n][0] * pontos[i][1]
                     for i in range(n))


def propriedades(pontos):
    """(A, x̄, ȳ) de um polígono simples anti-horário (fórmula do laço). Levanta ValueError se
    a área não for positiva (polígono degenerado ou horário)."""
    n = len(pontos)
    A = sx = sy = 0.0
    for i in range(n):
        x0, y0 = pontos[i]
        x1, y1 = pontos[(i + 1) % n]
        cr = x0 * y1 - x1 * y0
        A += cr
        sx += (x0 + x1) * cr
        sy += (y0 + y1) * cr
    A *= 0.5
    if A <= 0:
        raise ValueError('Polígono degenerado ou em sentido horário (área <= 0).')
    return A, sx / (6 * A), sy / (6 * A)


def poligono(pontos):
    """Dict {'pontos', 'area', 'xc', 'yc'} de um polígono anti-horário."""
    pts = [(float(x), float(y)) for x, y in pontos]
    A, xc, yc = propriedades(pts)
    return dict(pontos=pts, area=A, xc=xc, yc=yc)


def composto(pecas):
    """Área e centroide de figura composta: A = Σ A_i; x̄ = Σ A_i x_i / A; ȳ = Σ A_i y_i / A
    (Beer & Johnston, centroides de áreas compostas). Peças não podem se sobrepor."""
    pecas = list(pecas)
    A = sum(p['area'] for p in pecas)
    if A <= 0:
        return dict(area=0.0, xc=0.0, yc=0.0)
    return dict(area=A, xc=sum(p['area'] * p['xc'] for p in pecas) / A,
                yc=sum(p['area'] * p['yc'] for p in pecas) / A)


# ----------------------------------------------------------------------------- seção
def x_face_aterro(section, y):
    """x da face do fuste do lado do aterro na cota y (h <= y <= h_muro). Interpolação linear
    entre a + t_base (pé, y = h) e a + t_topo (topo, y = h_muro) — hipótese D-08."""
    H, tt, tb, hb, a = (section[k] for k in ('wall_height', 't_top', 't_base', 'base_height', 'a'))
    return a + tb - (tb - tt) * (y - hb) / (H - hb)


def poligonos_concreto(section):
    """{'base', 'fuste'[, 'dente']} -> polígono (ver `poligono`)."""
    H, tt, tb, hb, B, a = (section[k] for k in
                           ('wall_height', 't_top', 't_base', 'base_height', 'B', 'a'))
    out = dict(
        base=poligono([(0, 0), (B, 0), (B, hb), (0, hb)]),
        # face livre vertical (x = a); face do aterro de (a + t_base, h) a (a + t_topo, H)
        fuste=poligono([(a, hb), (a + tb, hb), (a + tt, H), (a, H)]),
    )
    key = section.get('key') or {}
    if key.get('enabled'):
        p, w, hk = key['position'], key['width'], key['height']
        out['dente'] = poligono([(p, -hk), (p + w, -hk), (p + w, 0), (p, 0)])
    return out


def poligonos_solo(section, typology, soil):
    """{'solo_talao' (só L-INT), 'solo_ponta' (se h_frente > h)} -> polígono."""
    hb, B, a, tb = (section[k] for k in ('base_height', 'B', 'a', 't_base'))
    out = {}
    hs = soil['h_soil']
    if typology == 'L-INT' and hs > hb:
        xb = a + tb                                 # face do aterro no pé do fuste
        xf = x_face_aterro(section, hs)             # face do aterro na cota do terreno
        # superfície do terrapleno: y = h_solo + (x - xf)·tg β (β = 0 → horizontal)
        y_fim = hs + (B - xf) * math.tan(math.radians(soil.get('beta') or 0.0))
        pts = [(xb, hb), (B, hb), (B, y_fim), (xf, hs)]
        out['solo_talao'] = poligono(_sem_repetidos(pts))
    hf = soil.get('h_front') or 0.0
    if hf > hb and a > 0:
        out['solo_ponta'] = poligono([(0, hb), (a, hb), (a, hf), (0, hf)])
    return out


def _sem_repetidos(pts, tol=1e-12):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= tol and abs(out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def secao(section, typology, soil):
    """Geometria completa da seção:
    {'tipologia', 'concreto': {nome: polígono}, 'concreto_total': {area, xc, yc},
     'solo': {nome: polígono}}.  Não altera as entradas."""
    concreto = poligonos_concreto(section)
    return dict(tipologia=typology, concreto=concreto,
                concreto_total=composto(concreto.values()),
                solo=poligonos_solo(section, typology, soil))


def secao_trecho(segment):
    """Atalho para um trecho validado por `project.validate`."""
    return secao(segment['section'], segment['typology'], segment['soil'])


# ----------------------------------------------------------------------------- espelhamento
def espelhar(pontos, x_eixo=0.0):
    """Reflete os pontos em torno da reta x = x_eixo (x' = 2·x_eixo - x) e inverte a ordem para
    manter o sentido anti-horário."""
    return [(2 * x_eixo - x, y) for x, y in reversed(pontos)]


def espelhar_secao(geo, x_eixo):
    """Cópia espelhada do resultado de `secao` (útil para desenhar o aterro à esquerda)."""
    concreto = {k: poligono(espelhar(p['pontos'], x_eixo)) for k, p in geo['concreto'].items()}
    return dict(tipologia=geo['tipologia'], concreto=concreto,
                concreto_total=composto(concreto.values()),
                solo={k: poligono(espelhar(p['pontos'], x_eixo)) for k, p in geo['solo'].items()})


# ----------------------------------------------------------------------------- altura do muro (UX, D-63)
TOL_ALTURA = 1e-6      # m: "solo no topo" = h_solo igual à altura antiga do muro


def acompanhar_altura(segmento, h_novo):
    """Muda a altura do muro (section.wall_height) do trecho e faz as alturas medidas da face
    inferior da base acompanharem (altera `segmento` no lugar; devolve a lista de mensagens do
    que foi ajustado, vazia se nada mudou além de h_muro). Regra de UX, não normativa (só mantém o
    projeto coerente com a geometria), aceita pelo engenheiro em 2026-10-26 — docs/DUVIDAS.md D-63:
    - h_solo no topo do muro (igual à altura antiga, ± 1 µm) acompanha a nova altura, para cima ou
      para baixo; h_solo abaixo do topo só é reduzido se passar da nova altura (limitado a ela),
      nunca aumentado — aterro mais baixo que o muro é caso legítimo e é preservado;
    - camadas do aterro (medidas do topo para baixo, soma = h_solo): a variação de h_solo vai
      para a camada do TOPO (aumenta, ou é consumida do topo para baixo — o solo é "cortado" por
      cima; camada que chega a zero sai da lista);
    - na CORTINA as camadas não dependem de h_solo (item 8.40e, D-162): não mudam;
    - nível d'água: no topo do aterro (= h_solo antigo) continua no topo; acima do novo h_solo é
      limitado a ele; abaixo não muda;
    - h_frente acima da nova altura é limitado a ela.
    Valores não ficam negativos; a validação (murocalc.project.validate) continua decidindo o
    resto (ex. folga do dreno no tardoz < h_muro)."""
    sec, so = segmento['section'], segmento['soil']
    h_antigo = sec['wall_height']
    h_novo = float(h_novo)
    sec['wall_height'] = h_novo
    msgs = []

    def f2(v):
        return f'{v:.2f}'.replace('.', ',')

    hs = so['h_soil']
    if abs(hs - h_antigo) <= TOL_ALTURA:
        hs_novo = h_novo
    else:
        hs_novo = min(hs, h_novo)
    if abs(hs_novo - hs) > TOL_ALTURA:
        so['h_soil'] = hs_novo
        msgs.append(f'h solo {f2(hs)} → {f2(hs_novo)} m')
        delta = hs_novo - hs                  # < 0: corta do topo; > 0: engrossa a camada do topo
        camadas = so.get('layers') or []
        if camadas and segmento.get('typology') != 'CORTINA':
            if delta > 0:
                camadas[0]['thickness'] = round(camadas[0]['thickness'] + delta, 9)
            else:
                falta = -delta
                while camadas and falta > TOL_ALTURA:
                    t = camadas[0]['thickness']
                    if t <= falta + TOL_ALTURA:
                        falta -= t
                        camadas.pop(0)
                    else:
                        camadas[0]['thickness'] = round(t - falta, 9)
                        falta = 0.
            so['layers'] = camadas
            msgs.append('camada do topo ajustada')
        na = so.get('water_level')
        if na is not None:
            if abs(na - hs) <= TOL_ALTURA or na > hs_novo:
                so['water_level'] = hs_novo
                msgs.append(f'NA {f2(na)} → {f2(hs_novo)} m')
    hf = so.get('h_front') or 0.
    if hf > h_novo:
        so['h_front'] = h_novo
        msgs.append(f'h frente {f2(hf)} → {f2(h_novo)} m')
    return msgs


# ----------------------------------------------------------------------------- troca de tipologia
def cm_para_baixo(v):
    """Arredonda ao centímetro para baixo (o round evita 0,6 virar 0,59 por erro de ponto flutuante)."""
    return math.floor(round(v * 100, 6)) / 100


def _secao_serve(sec, tipologia):
    """A seção guardada satisfaz a regra geométrica da tipologia (mesmas tolerâncias de
    murocalc.project.validate): L-EXT exige a + t_base = B; L-INT exige talão B − a − t_base > 0."""
    folga = sec['B'] - sec['a'] - sec['t_base']
    if tipologia == 'L-EXT':
        return abs(folga) <= 1e-6
    return folga > 1e-6


def camadas_para_muro(segmento):
    """Na volta da CORTINA ao muro (item 8.40e, D-162): as camadas da cortina vão até o pé, as do muro somam h_solo (D-29).
    Corta as camadas em h_solo, medido do topo, ou prolonga a última até ele (altera `segmento` no lugar). Devolve a lista
    de mensagens; vazia sem camadas ou com a soma já certa."""
    so = segmento['soil']
    camadas = so.get('layers') or []
    if not camadas or abs(sum(k['thickness'] for k in camadas) - so['h_soil']) <= TOL_ALTURA:
        return []
    corta = sum(k['thickness'] for k in camadas) > so['h_soil']
    out, resta = [], so['h_soil']
    for k in camadas:
        if resta <= TOL_ALTURA:
            break
        out.append(dict(k, thickness=round(min(k['thickness'], resta), 9)))
        resta -= out[-1]['thickness']
    if resta > TOL_ALTURA:
        out[-1]['thickness'] = round(out[-1]['thickness'] + resta, 9)
    so['layers'] = out
    h = f"{so['h_soil']:.2f}".replace('.', ',')
    fim = 'o perfil abaixo dele, da cortina, foi descartado e não volta' if corta else 'a última camada foi prolongada'
    return [f"{segmento.get('name', 'Trecho')}: camadas ajustadas a h solo = {h} m; {fim}"]


def _desligar_contrafortes(segmento, tipologia):
    # só o L-INT tem talão: fora dele, a opção não se aplica
    c = (segmento.get('section') or {}).get('contrafortes')
    if c and tipologia != 'L-INT':
        c['enabled'] = False


def trocar_tipologia(segmento, tipologia, predimensionar_cortina=None, comprimento=None):
    """Troca a tipologia do trecho (altera `segmento` no lugar) mantendo B e t (topo e base); só a
    posição do fuste na base muda (docs/DUVIDAS.md D-16; regra do item 1.5, movida da página Muro
    para cá no item 2.2 sem mudar o comportamento):
    - para L-EXT: a = B − t_base (sem talão, a base vai toda para o lado livre — D-05);
    - para L-INT: a ponta fica com 1/3 da base fora do fuste e o talão com 2/3, arredondado ao
      cm para baixo: a = ⌊(B − t_base)/3⌋cm (valor inicial editável); sem base fora do fuste
      (B = t_base) não há talão possível: ValueError com a mensagem (o trecho não muda).
    O dente sob o fuste (posição = a antiga) acompanha o fuste; fora do fuste mantém a posição
    (B não muda, logo continua cabendo).
    CORTINA (D-64): a seção fica guardada sem mudança. Voltando de CORTINA (item 8.20, D-109): se a
    seção guardada serve à tipologia pedida, volta sem mudança; senão, a regra acima. As camadas voltam
    a somar h_solo (`camadas_para_muro`, item 8.40e, D-162).
    Para CORTINA com o bloco `cortina` ainda de fábrica (item 8.20a, D-111;
    `project.cortina_de_fabrica`): aplica D, s, armadura, espiral, viga e tela do pré-dimensionamento
    (item 8.18, `cortina.predimensionamento.aplicar_ao_trocar`); bloco editado não muda; sem solução,
    mantém os padrões. `predimensionar_cortina` None = `project.CORTINA_PREDIM_AO_TROCAR` (True);
    False desliga (reversão da D-111). `comprimento` = comprimento real do trecho (m; item 8.22a):
    o pré-dimensionamento confere o s real L/nº de vãos (D-118); None = sem conferência.
    Devolve a lista de mensagens do que foi feito (vazia nas trocas entre muros em L)."""
    _desligar_contrafortes(segmento, tipologia)
    if tipologia == 'CORTINA':
        # cortina de estacas (Fase 8, D-64): a seção do muro fica guardada sem mudança (volta a
        # valer se o trecho voltar a ser muro em L)
        segmento['typology'] = tipologia
        # ramo da cortina: o projeto e o pré-dimensionamento são do motor da cortina (M1, 10/12/2026)
        from estructo.fundacoes.cortinas.motor import project as P
        ligar = P.CORTINA_PREDIM_AO_TROCAR if predimensionar_cortina is None else predimensionar_cortina
        c = segmento.get('cortina')
        caa = (segmento.get('materials') or {}).get('exposure_class')
        if c is not None and caa in P.COVER_MIN_SOIL:
            # item 8.37e (D-155): o cobrimento sobe ao mínimo da CAA (IV: 50 mm, Tab. 7.2) — abaixo dele
            # o bloco seria inválido de qualquer jeito; o bloco de fábrica elevado continua reconhecido
            a = c['armadura']
            a['cobrimento'] = max(a['cobrimento'], P.cobrimento_min_estaca(caa))
            c['viga']['cobrimento'] = max(P.cobrimento_viga(segmento), P.COVER_MIN_SOIL[caa])
        if not ligar or 'cortina' not in segmento:
            return []
        from estructo.fundacoes.cortinas.motor.cortina.predimensionamento import aplicar_ao_trocar
        return [aplicar_ao_trocar(segmento, comprimento=comprimento)['mensagem']]
    sec = segmento['section']
    if segmento.get('typology') == 'CORTINA' and _secao_serve(sec, tipologia):
        # volta da cortina (item 8.20, D-109): a seção guardada serve à tipologia pedida (L-EXT com
        # a + t_base = B; L-INT com talão > 0, as regras de project.validate) → volta sem mudança;
        # se não serve (ex. era L-EXT e volta como L-INT), vale a regra D-16 abaixo
        segmento['typology'] = tipologia
        return camadas_para_muro(segmento)
    a_antes, key = sec['a'], sec['key']
    livre = sec['B'] - sec['t_base']
    if tipologia == 'L-EXT':
        a = round(livre, 9)
    else:
        if livre < 0.01:
            valor = f'{max(livre, 0.):.3f}'.replace('.', ',')
            raise ValueError(f'L-INT precisa de talão sob o aterro, mas a base não passa do fuste '
                             f'(B − t base = {valor} m): aumente B antes de trocar.')
        a = cm_para_baixo(livre / 3)
    # só depois do erro acima: se a troca é recusada, o trecho não muda
    msgs = camadas_para_muro(segmento) if segmento.get('typology') == 'CORTINA' else []
    segmento['typology'] = tipologia
    sec['a'] = a
    if key['enabled'] and abs(key['position'] - a_antes) < 1e-9:
        key['position'] = round(min(sec['a'], sec['B'] - key['width']), 9)
    return msgs
