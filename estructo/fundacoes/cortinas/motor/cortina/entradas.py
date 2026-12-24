"""Regras de coerência das entradas da cortina na tela (item 8.21; D-112). Puro, sem Streamlit.

Como `murocalc.secao.trocar_tipologia`/`acompanhar_altura` para o muro, estas funções gravam no
trecho candidato os vínculos de um campo editado na página Cortina (ou Solo e cargas, Materiais e
armadura, Critérios) ANTES da validação de `murocalc.project.validate`, para que a troca de um
campo não deixe o trecho inválido por causa de outro. São regras GEOMÉTRICAS de partida (valores
iniciais editáveis), não verificações de segurança — as verificações são as dos itens 8.3–8.19.

Valores iniciais (D-112, a confirmar pelo engenheiro; nenhum é normativo):
- troca do TIPO de cortina: s volta a um valor inicial do tipo novo (o s de um tipo não serve ao
  outro: ESPACADA exige s > D, JUSTAPOSTA s >= D, SECANTE e = (D + Dp)/2 − s > 0 e 2·s >= max(D, Dp)):
  ESPACADA s = 1,5·D (vão livre 0,5·D), ao cm para cima; JUSTAPOSTA s = D + 2 cm (a folga do
  pré-dimensionamento, D-100 hip. 3); SECANTE s = 0,75·(D + Dp)/2 ao cm para baixo (sobreposição
  de 1/4 do diâmetro médio — ex. D 0,60 → s 0,45, e 0,15 m). Esse s da secante só respeita
  2·s >= max(D, Dp) com Dp <= 3·D (1,5·(D + Dp)/2 >= Dp); com Dp > 3·D a troca é recusada pela
  validação, com a mensagem;
- D (ou Dp) maior que a largura da viga de coroamento: b = max(D, Dp) + 0,20 m (D-78; a viga
  nunca é reduzida);
- ficha passada a IMPOSTA sem comprimento guardado: a ficha calculada adotada (Resultados) ao 5 cm
  para cima; sem ficha calculada (etapa sem solução), H;
- NA do lado contido ao ligar: no topo do terreno contido (o mais desfavorável); NA do lado
  escavado ao ligar: no fundo da escavação (sem água acima do fundo, que seria favorável); NA
  ligado sem γsat: γsat = 20 kN/m³ (o mesmo valor inicial do NA do muro, D-11);
- vedação de concreto projetado ligada: fck da vedação >= classe mínima da CAA (NBR 6118:2026,
  Tab. 7.1), nunca reduzido.
"""
import math

from estructo.fundacoes.cortinas.motor import project as P

TOL = 1e-9
S_RAZAO_ESPACADA = 1.5        # s inicial = 1,5·D nas espaçadas (vão livre 0,5·D) — prática, D-112
FOLGA_JUSTAPOSTA = .02        # m, s = D + 2 cm (mesma folga do pré-dimensionamento, D-100 hip. 3)
S_RAZAO_SECANTE = .75         # s inicial = 0,75·(D + Dp)/2 nas secantes (e = 1/4 do Ø médio) — D-112
TIPOS = P.CORTINA_TIPOS
NOMES_TIPO = {'ESPACADA': 'espaçada', 'JUSTAPOSTA': 'justaposta', 'SECANTE': 'secante'}


def _cm_cima(v):
    return math.ceil(round(v * 100, 6)) / 100


def _cm_baixo(v):
    return math.floor(round(v * 100, 6)) / 100


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def diametros(cortina):
    """(D, Dp) — Dp = D fora das secantes ou sem D da primária informado."""
    D = cortina['D']
    Dp = cortina.get('D_primaria')
    return D, (D if Dp is None or cortina['tipo'] != 'SECANTE' else Dp)


def s_inicial(tipo, D, Dp=None):
    """Espaçamento eixo a eixo inicial do tipo (D-112): ESPACADA 1,5·D (cm para cima), JUSTAPOSTA
    D + 2 cm (cm para cima), SECANTE 0,75·(D + Dp)/2 (cm para baixo)."""
    if tipo not in TIPOS:
        raise ValueError(f'tipo de cortina inválido: {tipo!r} (use {", ".join(TIPOS)}).')
    if not D > 0:
        raise ValueError('D deve ser > 0.')
    Dp = D if Dp is None else Dp
    if tipo == 'ESPACADA':
        return _cm_cima(S_RAZAO_ESPACADA * D)
    if tipo == 'JUSTAPOSTA':
        return _cm_cima(D + FOLGA_JUSTAPOSTA)
    return _cm_baixo(S_RAZAO_SECANTE * (D + Dp) / 2)


def s_de(cortina, valor):
    """Espaçamento eixo a eixo a partir da grandeza entre vizinhas (ESPECIFICACAO: "s, ou a
    sobreposição e (secante) / folga (justaposta), um calculando o outro"; geometria de dois
    círculos): SECANTE s = (D + Dp)/2 − e; JUSTAPOSTA s = D + folga; ESPACADA s = D + vão livre.
    A validação de `project.validate` decide se o s resultante serve ao tipo."""
    D, Dp = diametros(cortina)
    if cortina['tipo'] == 'SECANTE':
        return round((D + Dp) / 2 - valor, 9)
    return round(D + valor, 9)


def restaurar_criterios(segment):
    """Critérios da cortina de volta aos padrões (`project.new_criteria_cortina`) e a cortina
    permanente (`provisoria` False, padrão da D-74). Altera NO LUGAR."""
    segment['criteria']['cortina'] = P.new_criteria_cortina()
    segment['cortina']['provisoria'] = False
