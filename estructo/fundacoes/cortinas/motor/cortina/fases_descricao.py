"""Item 8.56 (decisão do Eng. Rodrigo, 02/11/2026; D-189): a sequência executiva por fase, em texto, para a elevação, o corte, os Resultados, o DXF e a memória.

Sai dos dados da fase, comparando com a anterior; `descricao` informada na fase tem prioridade. Só texto: nada aqui entra no cálculo. A primeira fase leva também a execução das estacas: a cortina sem escavação não é uma situação calculável, e a numeração segue a das fases calculadas."""
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ESTACAS = 'Execução das estacas e da viga de coroamento'
NOME_APOIO = {'laje': 'laje ou viga de travamento', 'estronca': 'estronca', 'tirante': 'tirante'}
ARTIGO = {'tirante': 'do'}


def cota_txt(v):
    return '±0,00' if abs(v) < .005 else f'{v:+.2f}'.replace('.', ',')


def _num(v, c=0):
    return f'{v:.{c}f}'.replace('.', ',')


def _prof(f, H):
    return float(H if f.get('cota_escavacao') is None else f['cota_escavacao'])


def _linhas_de(f):
    return {a['linha'] for a in f.get('apoios') or () if a.get('linha')}


def _outros_de(f):
    return {(a.get('tipo'), round(float(a['cota']), 6)) for a in f.get('apoios') or () if not a.get('linha')}


def _alvo(fases, k, lts, H, prof):
    """Para o que se escava na fase k: o fundo; ou o que entra nela ou na seguinte, no nível escavado."""
    if prof >= H - 1e-6:
        return 'fundo'
    ant = fases[k - 1] if k else {}
    for j in (k, k + 1):
        if j >= len(fases):
            break
        ref = fases[j - 1] if j else {}
        # só o que fica no nível escavado ou acima: o que está abaixo não é a razão desta escavação
        novas = sorted(n for n in _linhas_de(fases[j]) - _linhas_de(ref) if float(lts[n - 1]['z']) <= prof + 1e-6)
        if novas:
            return ('próxima linha de tirantes ' if len(novas) == 1 else 'próximas linhas de tirantes ') + ', '.join(f'L{n}' for n in novas)
        outros = sorted((x for x in _outros_de(fases[j]) - _outros_de(ref) if x[1] <= prof + 1e-6), key=lambda x: x[1])
        if outros:
            return NOME_APOIO.get(outros[0][0], outros[0][0])
    return None


def _automatica(seg, fases, k):
    c = seg['cortina']
    H, topo = float(c['H']), P.cota_topo_cortina(seg)
    lts = c.get('linhas_tirante') or []
    f, ant = fases[k], fases[k - 1] if k else None
    out = [ESTACAS] if k == 0 else []
    prof, prof0 = _prof(f, H), (_prof(ant, H) if ant else 0.)
    if prof > prof0 + 1e-6:
        alvo = _alvo(fases, k, lts, H, prof)
        out.append(f'Escavação até {cota_txt(topo - prof)}' + (f' ({alvo})' if alvo else ''))
    elif prof < prof0 - 1e-6:
        out.append(f'Reaterro até {cota_txt(topo - prof)}')
    ref = ant or {}
    for n in sorted(_linhas_de(f) - _linhas_de(ref)):
        lin = lts[n - 1]
        out.append(f'Execução da linha de tirantes L{n} ({cota_txt(topo - float(lin["z"]))}), protensão a {_num(_U.vt(float(lin["P0"]), "forca"), _U.ct(0))} {_U.ut("forca")}')
    for tipo, z in sorted(_outros_de(f) - _outros_de(ref), key=lambda x: x[1]):
        out.append(f'Execução {ARTIGO.get(tipo, "da")} {NOME_APOIO.get(tipo, tipo)} ({cota_txt(topo - z)})')
    for n in sorted(_linhas_de(ref) - _linhas_de(f)):
        out.append(f'Retirada da linha de tirantes L{n}')
    for tipo, z in sorted(_outros_de(ref) - _outros_de(f), key=lambda x: x[1]):
        out.append(f'Retirada {ARTIGO.get(tipo, "da")} {NOME_APOIO.get(tipo, tipo)} ({cota_txt(topo - z)})')
    # mudança de água e de carga, só quando informada nesta fase
    ef, ef0 = f.get('_ef') or {}, (ant or {}).get('_ef') or {}
    muda = lambda c_: f.get(c_) is not None and (ant is None or ef.get(c_) != ef0.get(c_))
    if muda('na_contido'):
        out.append(f'NA do lado contido em {cota_txt(ef["na_contido"])}')
    if muda('na_escavado'):
        out.append(f'NA do lado escavado em {cota_txt(ef["na_escavado"])}')
    if muda('q'):
        out.append(f'Sobrecarga de {_num(_U.vt(ef["q"] or 0., "pressao"), _U.ct(1))} {_U.ut("pressao")}')
    return out or ['Sem mudança na obra']


def descricoes_fases(seg):
    """[dict(numero, nome, linhas, texto, manual)] da cortina, uma por fase. `linhas`: uma por serviço; a fase que mistura escavação e tirante dá duas, sem mudar o cálculo. Sem fases: a fase única em balanço."""
    fases = P.fases_trecho(seg)
    out = []
    for k, f in enumerate(fases):
        manual = str(f.get('descricao') or '').strip()
        linhas = [x.strip() for x in manual.split('\n') if x.strip()] if manual else _automatica(seg, fases, k)
        out.append(dict(numero=k + 1, nome=f.get('nome') or '', linhas=linhas, texto='; '.join(linhas), manual=bool(manual)))
    return out


def descricoes_muro(seg):
    """Sequência do muro em L, com o que se verifica em cada fase, coerente com o item 8.50 (D-174): [dict(numero, texto, verifica)]."""
    sec = seg['section']
    tv = sec.get('travamento') or {}
    estacas = (seg.get('foundation') or {}).get('type', 'direct') != 'direct'
    base = ('Execução das estacas e da base' if estacas else 'Execução da base', '—')
    haste = ('Execução da haste e dos contrafortes' if (sec.get('contrafortes') or {}).get('enabled') else 'Execução da haste', '—')
    if not tv.get('enabled'):
        seq = [base, haste, ('Reaterro e sobrecarga', 'Estabilidade, fundação e estrutura do muro livre')]
    elif tv.get('sequencia') == 'reaterro_antes':
        seq = [base, haste, ('Reaterro', 'Muro livre: tombamento, deslizamento e haste em balanço'),
               ('Travamento do topo da haste', 'Haste travada: armadura pela envoltória das duas fases')]
    else:
        seq = [base, haste, ('Travamento do topo da haste', '—'),
               ('Reaterro e sobrecarga', 'Haste travada; tombamento e deslizamento não se aplicam')]
    return [dict(numero=k + 1, texto=t, verifica=v) for k, (t, v) in enumerate(seq)]


def anotar(resumo_fases, seg):
    """Põe a descrição nas entradas do resumo, pela ordem das fases."""
    for e, d in zip(resumo_fases or (), descricoes_fases(seg)):
        e['descricao'] = d['texto']
        e['linhas_descricao'] = d['linhas']
        e['estado_fase'] = 'Não atende' if e.get('reprovadas') else e.get('estado')     # com as linhas de tirantes presentes na fase
