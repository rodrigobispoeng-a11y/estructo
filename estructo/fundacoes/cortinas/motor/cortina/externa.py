"""Estabilidade global e ruptura de fundo em argila da cortina como VERIFICAÇÃO EXTERNA (item 8.9;
ESPECIFICACAO, Cálculo da cortina, item 11; padrão D-62; D-81; limitações da D-91). Puro, sem
Streamlit.

Não calcula nada: devolve o aviso no MESMO formato de `estabilidade.estabilidade_global` (estado
próprio "Verificação externa", sem valor nem limite, `externa=True`), que fica fora de `checks`, de
`pior_estado` e das contagens (D-62). Sempre presente para trecho CORTINA, mesmo com dado faltando:
lê o trecho com `.get` e nunca chama ficha/pressões (que podem falhar).

Base normativa e bibliográfica citada no texto (sem valores numéricos de FS — D-62, como a D-07):
- NBR 11682:2009 — estabilidade de encostas e estruturas de contenção: estabilidade global do
  conjunto contenção + maciço, FS mínimo conforme o nível de segurança da obra;
- NBR 9061:1985 — segurança de escavação a céu aberto (escavação, fases de obra);
- Bjerrum, L. & Eide, O. (1956), "Stability of strutted excavations in clay", Géotechnique 6(1):
  ruptura de fundo (levantamento do fundo) em argila mole, análise não drenada (cu) — fora da v1,
  que usa só parâmetros drenados c', φ' (D-81);
- limitações da ruptura hidráulica simplificada do item 8.8 (D-91, "Limitações"): escavação estreita
  com duas paredes, camada pouco permeável no fundo, anisotropia → rede de fluxo, ábacos de Marsland
  (1953) / Gaba et al., CIRIA C580 (2003).
"""
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

TOL = 1e-9
NOME = 'Estabilidade global e ruptura de fundo — verificação externa'
FONTE = ('NBR 11682:2009 (estabilidade global da contenção com o maciço; FS mínimo conforme o nível '
         'de segurança da obra); NBR 9061 (segurança de escavação a céu aberto); Bjerrum-Eide (1956) '
         '(ruptura de fundo em argila mole, análise não drenada)')
DETALHE = (
    'Não calculadas pelo MuroCalc: verificar à parte a estabilidade global do conjunto cortina + '
    'maciço (superfície de ruptura que passa abaixo do pé das estacas) por análise de estabilidade '
    'de taludes (Bishop, Spencer ou similar, em programa próprio), com o FS mínimo da NBR 11682 para '
    'o nível de segurança da obra, e a segurança da escavação pela NBR 9061; e, em argila mole, a '
    'ruptura de fundo (Bjerrum-Eide) em análise não drenada (cu) — a v1 usa só parâmetros drenados '
    "(c', φ').")


def _num(v):
    """float(v) ou None (dado ausente ou inválido)."""
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _z_fundo_calculo(segment):
    """Fundo de CÁLCULO z_f = H + ΔH (D-76; mesma regra da ruptura hidráulica, item 8.8), em m
    do topo do terreno contido; None se faltar dado."""
    try:
        H = float(segment['cortina']['H'])
        cc = segment['criteria']['cortina']
        return H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                                     cc['sobreescavacao_max'])
    except (KeyError, TypeError, ValueError):
        return None


def _na_contido_acima_do_fundo(segment):
    """True se o NA do lado contido fica acima do fundo de cálculo (condição de aplicabilidade da
    ruptura hidráulica, D-91 item 4). NA informado mas fundo/cotas indisponíveis → True
    (conservador: as limitações são listadas)."""
    c = segment.get('cortina') or {}
    if c.get('na_contido') is None:
        return False
    na = _num(c.get('na_contido'))
    zf = _z_fundo_calculo(segment)
    base, H = _num(segment.get('base_level')), _num(c.get('H'))
    if na is None or zf is None or base is None or H is None:
        return True
    zc = max(base + H - na, 0.)                     # z = topo − cota (D-83)
    return zc < zf - TOL


def estabilidade_externa_cortina(segment) -> dict:
    """Verificação externa da estabilidade global e da ruptura de fundo de um trecho CORTINA
    (item 8.9; NBR 11682:2009; NBR 9061; Bjerrum-Eide; D-62, D-81, D-91). Não calcula nada:
    devolve o dict no formato de `estabilidade.estabilidade_global` (estado "Verificação
    externa", valor e limite None, `externa=True`), com as linhas da memória em linguagem de obra.
    Com NA do lado contido acima do fundo de cálculo, acrescenta as limitações da ruptura
    hidráulica simplificada do item 8.8."""
    if (segment or {}).get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {(segment or {}).get("name", "")}: a verificação externa da '
                         'cortina exige a tipologia CORTINA.')
    c = segment.get('cortina') or {}
    tem_na = c.get('na_contido') is not None or c.get('na_escavado') is not None
    agua = ("o nível d'água informado no trecho (dos dois lados da cortina) e a sua possível "
            "elevação em chuvas" if tem_na else
            "o lençol freático e a possível elevação do nível d'água em chuvas (o trecho está sem "
            "NA informado)")
    corpo = ('a cortina (estacas com a ficha adotada, com a contribuição que o projeto geotécnico '
             'admitir); o terreno contido e a sobrecarga; a escavação (fundo, sobreescavação e '
             'fases de obra); as camadas do terreno até abaixo do pé das estacas; e ' + agua)
    memoria = [
        'O MuroCalc não calcula a estabilidade global do conjunto cortina + maciço (ruptura geral '
        'por uma superfície que passa abaixo do pé das estacas e envolve a cortina, o terreno '
        'contido e o terreno abaixo do fundo da escavação).',
        'Verificar à parte, por análise de estabilidade de taludes por equilíbrio limite (Bishop '
        f'simplificado, Spencer ou Morgenstern-Price, em programa próprio), considerando {corpo}.',
        'Fator de segurança mínimo: o da NBR 11682:2009 para o nível de segurança da obra (risco a '
        'vidas humanas e a danos materiais e ambientais), definido pelo responsável técnico; a '
        'escavação e as suas fases seguem também a NBR 9061 (segurança de escavação a céu aberto).',
        'Ruptura de fundo em argila mole (levantamento do fundo da escavação, Bjerrum-Eide) não '
        "calculada: a v1 usa só parâmetros drenados (c', φ'); a análise não drenada (resistência "
        'não drenada cu) não é feita. Com argila mole ou média no fundo ou abaixo do pé, verificar '
        'à parte a ruptura de fundo e a estabilidade global em condição não drenada.',
    ]
    if _na_contido_acima_do_fundo(segment):
        memoria.append(
            'Ruptura hidráulica de fundo: o cálculo do MuroCalc (perda de carga linear em volta do '
            'pé, cortina isolada em escavação larga e solo homogêneo) fica contra a segurança em '
            'escavação estreita com duas paredes (largura menor que cerca de duas vezes o '
            'embutimento abaixo do fundo, fluxo convergente), com camada pouco permeável no fundo do '
            'lado escavado (subpressão presa) e com anisotropia (permeabilidade horizontal maior que '
            'a vertical). Nesses casos, verificar à parte por rede de fluxo ou pelos ábacos de '
            'Marsland / CIRIA C580; o fator de segurança calculado incide sobre o gradiente médio, '
            'e os critérios pelo gradiente de saída local pedem fatores maiores.')
    memoria.append(
        'As verificações calculadas aqui (ficha, esforços e ruptura hidráulica de fundo) não '
        'substituem a verificação da estabilidade global nem a da ruptura de fundo em argila; esta '
        'pendência não muda o estado delas.')
    return dict(verificacao=NOME, estado=EST.VERIFICACAO_EXTERNA, valor=None, limite=None,
                detalhe=DETALHE, fonte=FONTE, memoria=memoria, externa=True)
