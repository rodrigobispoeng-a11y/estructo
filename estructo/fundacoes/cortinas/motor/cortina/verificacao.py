"""Verificação completa de um trecho CORTINA no formato de `checks` do muro (item 8.19; D-105 a
D-107). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa.

Só COMPÕE as funções dos itens 8.4–8.17 (cada uma com a norma/livro citados no próprio módulo); não
há fórmula nova aqui. Duas listas, como o muro (`estabilidade.verificar_trecho` /
`dimensionamento.dimensionar_trecho`):

- `verificar_cortina(project, i)` — checks GEOTÉCNICOS, nesta ordem: espaçamento real (8.22a; D-118 —
  JUSTAPOSTA s real >= D, ESPACADA s real > D, SECANTE 2·s real >= max(D, Dp)), ficha adotada e contraforça de
  Blum (8.4/8.5; D-65, D-66, D-88), ruptura hidráulica de fundo (8.8; D-75, D-91), vedação /
  arqueamento (8.14; D-69), sobreposição das secantes no pé (8.15; D-70, D-97) e deslocamento do
  topo (8.17; D-77, D-99, D-147 — "Atende" com `aviso` até 3× o limite; acima, "Não atende (ELS)",
  salvo com "deslocamento não governa"). A estabilidade global e a ruptura
  de fundo em argila (8.9) vão em `externas`, FORA de `checks` e do pior estado (D-62, D-81).
- `dimensionar_cortina(project, i)` — checks ESTRUTURAIS (com `elemento`), nesta ordem: processo
  executivo (8.13, 8.33; NBR 6122:2022, 8.6.3 e Tabela 4 — D-71, D-95, D-145), flexão da seção circular (8.10;
  NBR 6118:2026 17.2.2), cortante e espiral (8.11; 17.4, 18.4.3), fissuração ELS-W (8.12; 17.3.3.2),
  vedação de concreto projetado como laje (8.14; D-96) e viga de coroamento (8.16; D-78, D-98).

Regras da composição (D-105):
1. Espaçamento REAL do trecho (`geometria.geometria_trecho`, D-82/D-89) em tudo — os mesmos números
   das funções `*_projeto` dos itens; a ficha de projeto é calculada UMA vez e reaproveitada em
   esforços, ruptura hidráulica, secante e deslocamento; a ficha/esforços de SERVIÇO (q·ψ1) uma vez
   para a fissuração e o deslocamento (com q = 0 são os de projeto).
2. Cada check é o dict do item, intacto, com `origem` (etapa), `grupo` ('geotecnia'/'estrutura') e a
   `memoria` resumida mínima: a do item e, no fim, as hipóteses da ficha (inclui Weißenbach "a
   conferir"), as limitações da ruptura hidráulica (D-91) e, quando o item não traz memória, o
   próprio detalhe. A flexão é verificada SEM a sugestão n × Ø do 8.10 (cara: até ~2 s; a sugestão
   completa — flexão, ELS-W, espiral, viga — é o pré-dimensionamento do item 8.18).
3. Nenhuma exceção para entrada válida: qualquer erro de uma etapa (dado faltando → ValueError, ou
   falha interna) vira check "Não verificado" com a mensagem, no lugar dos checks daquela etapa; as
   etapas que dependem dela também ficam "Não verificado" dizendo de qual dependem; as independentes
   continuam calculadas.

API: `analisar_cortina(project, i)` (as duas listas com uma base comum), `verificar_cortina`,
`dimensionar_cortina`, `resumo(base)` (números principais, só tipos simples — para a tela),
`ROTULOS_ELEMENTO`.
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import viga_alivio as VA
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import conferencia as CF
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import externa as EX
from estructo.fundacoes.cortinas.motor.cortina import fases_descricao as DE
from estructo.fundacoes.cortinas.motor.cortina import fenda as FE
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import hidraulica as HI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import memo as MM
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as DT_V
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import secante as SE
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina import vedacao as VE
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG
from estructo.fundacoes.cortinas.motor import dimensionamento as DM

ATENDE, NAO_ATENDE = EST.ATENDE, EST.NAO_ATENDE
NAO_VERIFICADO, NAO_APLICAVEL = EST.NAO_VERIFICADO, EST.NAO_APLICAVEL

# rótulo do elemento na lista única da tela (faixa de pendências, selos): "estaca · Flexão …"
ROTULOS_ELEMENTO = {SC.ELEMENTO: 'estaca', VE.ELEMENTO: 'vedação',
                    VG.ELEMENTO: 'viga de coroamento'}

# etapas da base comum: rótulo usado nas mensagens de dependência
_ETAPAS = {'geometria': 'geometria em planta (espaçamento real)',
           'ficha': 'ficha da cortina',
           'esforcos': 'esforços da estaca (a partir da ficha)',
           'ficha_servico': 'ficha de serviço (q·ψ1)',
           'esforcos_servico': 'esforços de serviço (a partir da ficha de serviço)',
           'vedacao': 'vedação (espaçamento real)',
           'trava_fenda': "trava de coerência das fendas (c' = 0 no ativo, sem água na fenda)",
           'apoios': 'viga sobre molas com apoios da fase (item 8.37b)'}

FONTE_MURO = 'MuroCalc — verificação da cortina (item 8.19)'

# D-91, "Limitações" (revisão do 8.8): aviso na memória da ruptura hidráulica
LIMITACAO_HIDRAULICA = (
    'Limitação (D-91): perda de carga linear com cortina isolada em escavação larga e solo '
    'homogêneo; fica CONTRA a segurança em escavação estreita com duas paredes (largura < ~2·D_f), '
    'camada menos permeável no fundo do lado escavado e anisotropia (kh > kv) — nesses casos, rede '
    'de fluxo ou ábacos de Marsland / CIRIA C580. O FS incide sobre o gradiente médio; critérios '
    'pelo gradiente de saída local pedem 3 a 4.')


# item 8.40d (D-161): Coulomb no passivo com δ = 0 cai em Rankine: δp = mín(δ; φ'/3) = 0 (D-79)
AVISO_DELTA_ZERO = ("δ do solo = 0: o passivo fica com Rankine, embora Critérios peça Coulomb com δ ≤ φ'/3; informe δ "
                    "em Solo e cargas, se for o caso")
AVISO_DELTA_ZERO_ARGILA = ("δ do solo = 0: o passivo fica com Rankine, embora Critérios peça Coulomb com δ ≤ φ'/3; com camada "
                           "de φ' = 0 o δ único do trecho tem de ser 0 (não pode passar do φ' da camada)")

# item 8.32 (D-144): ficha sem empuxo líquido (caso T1-D da especificação MELHORIAS_CORTINAS)
AVISO_SEM_EMPUXO = ('sem empuxo líquido: o equilíbrio não pede ficha — considerar pressão mínima '
                    '(CIRIA C580, 5 kPa/m) e ficha mínima construtiva')

# item 8.38 (MELHORIAS_CORTINAS P7.1 e P7.2; D-154): avisos que não reprovam
Q_MIN_USUAL = 20.          # kPa: sobrecarga acidental mínima, NBR 11682:2009, 7.3.3 (D-169, decisão do engenheiro)
AVISO_SOBRECARGA = ('Sobrecarga q = {q} kPa < 20 kPa: abaixo da sobrecarga acidental mínima da NBR 11682:2009 (7.3.3); '
                    'valor menor deve ser justificado pelo engenheiro geotécnico; com tráfego, considerar mais.')
AVISO_COESAO_FINAL = ("Coesão no empuxo ativo da fase final{fase} (c' até {c} kPa): coesão de longo prazo "
                      "depende de ensaio inundado; verificar perda por sucção e desestruturação.")
# item 8.38 (P7.6; D-154): status separado no cabeçalho do trecho de cortina
GRUPOS_STATUS = (('geotecnia', 'Geotecnia'), ('elu', 'Estrutura ELU'), ('els', 'Estrutura ELS'),
                 ('deslocamento', 'Deslocamento'))
AVISO_STATUS = 'Aviso'


def aviso_sobrecarga(segment):
    """P7.1 (D-154, D-169): texto do aviso quando a sobrecarga do trecho q < 20 kPa (inclusive q = 0), NBR 11682:2009, 7.3.3;
    None com q ≥ 20 kPa. Não reprova."""
    q = float((segment.get('soil') or {}).get('q') or 0.)
    # item 8.78b: no sistema dos textos (o "20 kPa" fixo e o q do trecho)
    modelo = _U.texto_fixo(AVISO_SOBRECARGA).replace('{q} kPa', '{q} ' + _U.ut('pressao'))
    return modelo.format(q=_txt(_U.vt(q, 'pressao'), 2)) if q < Q_MIN_USUAL - 1e-9 else None


def aviso_coesao_final(segment):
    """P7.2 (D-154): aviso quando c' > 0 é USADO no empuxo ativo da fase FINAL — trecho sem fases (a
    fase padrão é a final) ou trecho derivado da fase final (`segmento_fase`): `coesao_ativo` efetivo
    ligado (critério da fase ≠ zero, fração > 0; repouso/intermediário já o desligam) e alguma camada com c' > 0, Rankine ou Coulomb (item 8.46d). None nos demais."""
    fz = segment.get('_fase')
    if fz is not None and not fz.get('final'):
        return None
    cc = segment['criteria']['cortina']
    if not cc.get('coesao_ativo'):
        return None
    if fz is not None and (fz.get('tipo_empuxo') or 'ativo') != 'ativo':
        return None
    try:
        cs = [float(k.get('c') or 0.) for k in PR.camadas_trecho(segment)]
    except Exception:                 # noqa: BLE001 — o aviso nunca quebra a análise
        cs = [float((segment.get('soil') or {}).get('c') or 0.)]
    cmax = max(cs or [0.])
    if cmax <= 1e-9:
        return None
    fr = 1. if fz is None else float(fz.get('fracao_ativo', 1.) or 1.)
    nome = '' if fz is None or not fz.get('nome') else f' "{fz["nome"]}"'
    return AVISO_COESAO_FINAL.replace('{c} kPa', '{c} ' + _U.ut('pressao')).format(
        fase=nome, c=_txt(_U.vt(fr * cmax, 'pressao'), 2))


def _avisos_fenda(seg):
    """Item 8.41d: das hipóteses das pressões, as que pedem conferência: φ' pequeno, tratado como drenado, e empuxo nulo em camada drenada sem a pressão mínima."""
    return [h for h in PR.pressoes_trecho(seg).hipoteses
            if h.startswith("Camada com φ'") or (h.startswith('Zonas de tração em camada com') and 'nulo' in h)]


def _estado_grupo(cks, avisos=()):
    """Estado de um grupo do status (P7.6; D-154): Não atende > Não verificado > Aviso (check com
    aviso ou aviso do grupo) > Atende; só checks "Não aplicável" (ou nenhum) → Não aplicável."""
    est = [k['estado'] for k in cks]
    if NAO_ATENDE in est:
        return NAO_ATENDE
    if NAO_VERIFICADO in est:
        return NAO_VERIFICADO
    validos = [k for k in cks if k['estado'] != NAO_APLICAVEL]
    if not validos and not avisos:
        return NAO_APLICAVEL
    if avisos or any(k.get('aviso') for k in validos):
        return AVISO_STATUS
    return ATENDE


def status_cortina(geo_checks, est_checks, avisos_geo=(), avisos_est=(), avisos_des=()):
    """Status separado do trecho de cortina (MELHORIAS_CORTINAS P7.6; D-154), só leitura dos checks:
    - Geotecnia: checks geotécnicos menos o deslocamento (ficha/passivo, espaçamento, ruptura
      hidráulica, arqueamento, secantes) + os avisos do grupo (`avisos_geo`);
    - Estrutura ELU: checks estruturais menos a fissuração (processo, flexão, cortante, vedação, viga) + os
      avisos do grupo (`avisos_est`);
    - Estrutura ELS: fissuração (ELS-W);
    - Deslocamento: o check do deslocamento (topo ou máximo da estaca) + os avisos dele (`avisos_des`: modelos divergentes,
      molas estimadas, falha da viga).
    Devolve {chave: {rotulo, estado, n, avisos}} na ordem de `GRUPOS_STATUS`."""
    grupos = dict(geotecnia=[k for k in geo_checks if k.get('origem') != 'deslocamento'],
                  deslocamento=[k for k in geo_checks if k.get('origem') == 'deslocamento'],
                  elu=[k for k in est_checks if k.get('origem') != 'fissuracao'],
                  els=[k for k in est_checks if k.get('origem') == 'fissuracao'])
    out = {}
    for chave, rot in GRUPOS_STATUS:
        av = list({'geotecnia': avisos_geo, 'elu': avisos_est, 'deslocamento': avisos_des}.get(chave, ()))
        out[chave] = dict(rotulo=rot, estado=_estado_grupo(grupos[chave], av), n=len(grupos[chave]),
                          avisos=av)
    return out


ORIGENS_ARMADURA_ESTACA = ('flexao', 'cortante', 'fissuracao')
AVISO_ARMADURA = 'Armadura da estaca adotada não atende: '


def falhas_armadura(r):
    """Verificações da armadura da estaca que não atendem, na análise `r` (item 8.44, D-166)."""
    return falhas_de_checks(r['estrutura']['checks'])


def falhas_de_checks(checks):
    """Fases "Não verificado" entram: a armadura não ficou conferida nelas."""
    return list(dict.fromkeys(k['verificacao'] for k in checks
                              if (k.get('origem') in ORIGENS_ARMADURA_ESTACA and k['estado'] in (NAO_ATENDE, NAO_VERIFICADO))
                              or (k.get('origem') == 'fases' and k['estado'] == NAO_VERIFICADO)))


def _avisos_status(r):
    """Avisos por grupo do status (geotecnia, ELU, deslocamento; D-154): os da lista de cada um, para o quadro não dizer o
    contrário da lista. `fora_status` marca os que não são da geotecnia nem do ELU: os do deslocamento, que vão para o grupo dele,
    a fissuração, que avisa pelo próprio check, e a nota do γc da Tab. 4."""
    geo, est = r['geotecnia'], r['estrutura']
    fora_g, fora_e = geo.get('fora_status') or (), est.get('fora_status') or ()
    return ([a for a in geo['avisos'] if a not in fora_g], [a for a in est['avisos'] if a not in fora_e],
            [a for a in geo['avisos'] if a in fora_g])


def avisos_p7(avisos):
    """Os avisos do P7.1/P7.2 dentro de uma lista de avisos (quadro de status da memória)."""
    pre = (AVISO_SOBRECARGA.split('{')[0], AVISO_COESAO_FINAL.split('{')[0])
    return [a for a in avisos if a.startswith(pre)]


class _Indisponivel(Exception):
    """Etapa que depende de outra que não pôde ser calculada."""


def _msg(exc):
    if isinstance(exc, _Indisponivel):
        return str(exc)
    if isinstance(exc, ValueError):
        return f'dado faltando ou inválido — {exc}'
    return f'falha interna no cálculo ({type(exc).__name__}: {exc})'


def _req(base, chave):
    v = base.get(chave)
    if v is None:
        raise _Indisponivel(f'{_ETAPAS[chave]} indisponível: {base["erros"].get(chave, "—")}')
    return v


def _etapa(base, chave, fn):
    try:
        base[chave] = fn()
    except Exception as exc:          # noqa: BLE001 — nenhuma exceção para entrada válida (D-105)
        base[chave] = None
        base['erros'][chave] = _msg(exc)


# ============================================================================= base comum
def calcular_base(project, i):
    """Resultados intermediários compartilhados pelas duas listas (D-105 regra 1): geometria (s
    real), ficha de projeto, esforços, ficha e esforços de serviço, vedação. Erros vão para
    `erros[etapa]` (o valor fica None). ValueError só se o trecho não for CORTINA."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: a verificação da cortina exige a tipologia '
                         'CORTINA.')
    b = dict(project=project, i=i, seg=seg, erros={}, apoios=None)
    _etapa(b, 'geometria', lambda: G.geometria_trecho(project, i))
    b['s'] = b['geometria']['s'] if b['geometria'] else None
    # = ficha.ficha_projeto(project, i) (D-82, D-89)
    _etapa(b, 'ficha', lambda: FI.ficha_trecho(seg, s=_req(b, 'geometria')['s']))
    if (seg.get('_fase') or {}).get('apoios'):
        return _base_apoios(b)
    # = esforcos.esforcos_projeto(project, i)
    _etapa(b, 'esforcos', lambda: ES.esforcos_trecho(seg, ficha=_req(b, 'ficha')))
    # serviço (combinação frequente, q·ψ1; D-94, D-99): = momento_servico_projeto / deslocamento
    seg_s, psi1, q = FC._segmento_frequente(seg)
    b.update(seg_servico=seg_s, psi1=psi1, q=q)
    if q > 0:
        _etapa(b, 'ficha_servico', lambda: FI.ficha_trecho(seg_s, s=_req(b, 'geometria')['s'],
                                                                 blum_informativo=False))
        _etapa(b, 'esforcos_servico',
               lambda: ES.esforcos_trecho(seg_s, ficha=_req(b, 'ficha_servico')))
    else:                             # mesmas cargas: reaproveita a ficha e os esforços de projeto
        for k, de in (('ficha_servico', 'ficha'), ('esforcos_servico', 'esforcos')):
            b[k] = b[de]
            if de in b['erros']:
                b['erros'][k] = b['erros'][de]
    # = vedacao.vedacao_projeto(project, i)
    _etapa(b, 'vedacao', lambda: VE.verificar_vedacao(seg, s=_req(b, 'geometria')['s']))
    # item 8.32 (P1.5; D-144): trava de coerência — só com c' no ativo (None nos outros casos);
    # Mk(hipótese adotada) > Mk(c' = 0 no ativo, sem água na fenda) → aviso, sem reprovar (D-106)
    b['trava_fenda'] = None
    if FE.coesao_no_ativo(seg) and b.get('ficha') is not None and b.get('esforcos') is not None:
        _etapa(b, 'trava_fenda', lambda: FE.trava_fenda(seg, s=b['s'], ficha=b['ficha'],
                                                         esforcos=b['esforcos']))
    return b


def _base_apoios(b):
    """Item 8.37b (P2.6; D-153): trecho DERIVADO de uma fase COM apoios (`segmento_fase` com o pé
    imposto). A ficha imposta (cabeça, pé e comprimento da estaca, usados pelo processo executivo,
    pela secante, pela ruptura hidráulica e pelos desenhos) é a do trecho; os esforços, o
    deslocamento e o M de serviço vêm da viga sobre molas com apoios (`apoios.analise_fase`), no
    lugar do equilíbrio-limite em balanço. Sem trava das fendas (P1.5 é do equilíbrio-limite)."""
    seg = b['seg']

    def _ap():
        fi = _req(b, 'ficha')
        if fi.z_pe is None:
            raise ValueError('pé da estaca indefinido: ' + str(fi.mensagem))
        return AP.analise_fase(seg, _req(b, 'geometria')['s'], float(fi.z_pe))
    _etapa(b, 'apoios', _ap)
    ap = b['apoios']
    b['esforcos'] = None if ap is None else ap['esforcos']
    if ap is None:
        b['erros']['esforcos'] = b['erros']['apoios']
    seg_s, psi1, q = FC._segmento_frequente(seg)
    b.update(seg_servico=seg_s, psi1=psi1, q=q, ficha_servico=b.get('ficha'),
             esforcos_servico=b['esforcos'], trava_fenda=None)
    if ap is None:
        b['erros']['esforcos_servico'] = b['erros']['apoios']
    _etapa(b, 'vedacao', lambda: VE.verificar_vedacao(seg, s=_req(b, 'geometria')['s']))
    return b


def _ck_passivo_apoios(ap):
    """Check geotécnico da fase com apoios (D-153, 8.37b): mobilização do passivo pelas molas."""
    p = ap['passivo']
    mem = list(ap['memoria']) + [
        f"Mobilização do passivo abaixo do fundo (a ficha não é recalculada com apoios): E_p,disp = ∫(σp,e − "
        f"σ0,e) dz = {_txt(_U.vt(p['E_disp'], 'forca_estaca'), _U.ct(2))} {_U.ut('forca_estaca')} (patamar das molas para a escavação, Fp = 1); "
        f"E_p,mob = Σ reações das molas para a escavação = {_txt(_U.vt(p['E_mob'], 'forca_estaca'), _U.ct(2))} {_U.ut('forca_estaca')}; exigido "
        f"E_p,disp/E_p,mob ≥ {_txt(p['exigido'])} (Fp dos Critérios; EAB EB 14, DIN 4085)."]
    return [dict(verificacao=AP.NOME_PASSIVO, estado=p['estado'], valor=p['FS'],
                 limite=p['exigido'], detalhe=p['detalhe'], fonte=AP.FONTE, memoria=mem)]


def _aviso_delta_zero(seg, z_pe=None):
    """Aviso do item 8.40d (D-161): Coulomb no passivo, δ do solo = 0 e alguma camada com φ' > 0 entre o fundo de
    cálculo e o pé `z_pe` (None = sem limite), a única zona do passivo (em φ' = 0, Kp = 1 com qualquer δ). None se não
    se aplica."""
    cc = seg['criteria']['cortina']
    if cc['delta_passivo'] != 'coulomb_phi3' or (seg['soil'].get('delta') or 0.):
        return None
    H = seg['cortina']['H']
    zf = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'], cc['sobreescavacao_max'])
    camadas = PR.camadas_trecho(seg)
    perfil = PR._perfil(camadas, zf + sum(k.get('thickness') or 0. for k in camadas) + 1.)
    if not any(k['z1'] > zf + 1e-9 and k['phi'] > 0 and (z_pe is None or k['z0'] < z_pe) for k in perfil):
        return None
    # o φ' do bloco do solo também limita δ na validação, mesmo com camadas
    return AVISO_DELTA_ZERO_ARGILA if min(k['phi'] for k in camadas + [seg['soil']]) <= 0 else AVISO_DELTA_ZERO


def _mm(v):
    return f'{v * 1000:.1f}'.replace('.', ',')


def _deslocamento_apoios(seg, ap):
    """Check do deslocamento da fase com apoios (P5.5; D-147/D-153): só a viga com apoios (o
    método (a) não se aplica), combinação frequente, δ = máx|y| da estaca; status de
    `deslocamento.status_deslocamento`. Formato de `deslocamento.deslocamento_trecho`."""
    d = ap['deslocamento']
    sv = d['servico']
    cc = seg['criteria']['cortina']
    limite, st = d['limite'], d['status']
    lim_txt = f"H/{1 / cc['desloc_limite']:.0f}"
    mem = [f"Hipótese (MELHORIAS_CORTINAS P5.5): fase com apoios — deslocamento SÓ da viga sobre molas com "
           f"apoios (o balanço engastado no ponto de rotação não se aplica); combinação frequente "
           f"q·ψ1 = {_txt(_U.vt(d['q'], 'pressao'), 2)}·{_txt(d['psi1'])} {_U.ut('pressao')}; δ = máx|y| ao longo da estaca (com a cabeça "
           f"travada o máximo fica no vão); EI = {_txt(_U.vt(ap['EI'], 'EI'), _U.ct(0))} {_U.ut('EI')}/estaca"]
    f3 = DS.FATOR_NAO_ATENDE
    if d['delta'] is None:
        det = 'Não atende: viga sobre molas com apoios sem equilíbrio em serviço — ' + sv['mensagem']
        estado, aviso = NAO_ATENDE, False
    else:
        estado, aviso = st['estado'], st['aviso']
        mem.append(f"δ = {_mm(d['delta'])} mm em z = {_txt(d['z'])} m; limite = {_mm(limite)} mm "
                   f"({lim_txt}); 3·limite = {_mm(f3 * limite)} mm (D-147)")
        if estado == NAO_ATENDE:
            det = (f"{DS.ESTADO_ELS}: δ ≈ {_mm(d['delta'])} mm > 3·{_mm(limite)} mm (viga com "
                   'apoios); rever apoios, D ou ficha, ou marcar "deslocamento não governa" '
                   '(Critérios)')
        elif st['nao_governa_aplicado']:
            det = (f"AVISO: deslocamento estimado {_mm(d['delta'])} mm > 3·{_mm(limite)} mm — "
                   'rebaixado a aviso: deslocamento não governa (decisão do engenheiro em Critérios)')
        elif aviso:
            det = (f"AVISO: deslocamento estimado {_mm(d['delta'])} mm > {_mm(limite)} mm "
                   f"({lim_txt}), até 3× o limite (D-147)")
        else:
            det = f"δ ≈ {_mm(d['delta'])} mm ≤ {_mm(limite)} mm ({lim_txt}; viga com apoios — D-153)"
    mem.append(det)
    nao_gov = bool(st.get('nao_governa_aplicado'))
    ck = dict(elemento=DS.ELEMENTO, verificacao=AP.VERIFICACAO_DESLOCAMENTO, estado=estado, valor=d['delta'],
              limite=limite, detalhe=det, fonte=AP.FONTE_DESLOCAMENTO,
              memoria=mem, aviso=aviso, delta_a=None, delta_b=d['delta'], molas_coesivas=False,
              divergem=False, nao_governa=nao_gov, limite_nao_atende=f3 * limite)
    analise = dict(z=sv['z'], y=sv['y'], convergiu=sv['convergiu'])
    avisos = [] if estado == ATENDE and not aviso else [det]
    return dict(estado=estado, delta=d['delta'], limite=limite, aviso=aviso, avisos=avisos,
                checks=[ck], mensagem=det, metodo_a=None,
                metodo_b=dict(delta=d['delta'], analise=analise, z_fundo=ap['z_fundo'],
                              z_pe=ap['z_pe'], molas=ap['molas'], falhas=[]),
                EI=ap['EI'], rigidez=ap['rigidez'], divergem=False, nao_governa=nao_gov,
                status=st)


def _servico_apoios(ap):
    """M de serviço da fase com apoios (P6.3 com P2.6; D-153): máx|M| da viga com apoios na
    combinação frequente (q·ψ1), no formato de `fissuracao_circular._servico`."""
    sv, d = ap['servico'], ap['deslocamento']
    base = dict(esf=ap['esforcos'], psi1=d['psi1'], q=d['q'], q_freq=d['psi1'] * d['q'],
                mensagem='' if sv['convergiu'] else sv['mensagem'], M_fp=None)
    if not sv['convergiu']:
        return dict(base, estado=NAO_VERIFICADO, M_ser=None, caso=None, z=None, origem=None,
                    z_pe=None)
    return dict(base, estado=ATENDE, M_ser=sv['Mk'], z=sv['z_Mmax'], origem='viga_apoios',
                caso='viga sobre molas com apoios, combinação frequente (item 8.37b)',
                z_pe=ap['z_pe'], descricao='viga sobre molas com apoios, combinação frequente')


# ============================================================================= montagem dos checks
def _nv(nome, msg, fonte=FONTE_MURO, elemento=None):
    det = f'Não verificado: {msg}'
    ck = dict(verificacao=nome, estado=NAO_VERIFICADO, valor=None, limite=None, detalhe=det,
              fonte=fonte, memoria=[det])
    if elemento is not None:
        ck = dict(elemento=elemento, **ck)
    return ck


def _grupo(saida, origem, grupo, fn, nome, fonte=FONTE_MURO, elemento=None, extra=()):
    """Acrescenta a `saida` os checks de fn() (lista), com origem/grupo e a memória resumida; erro →
    um check "Não verificado" com o nome da etapa."""
    try:
        cks = list(fn())
    except Exception as exc:          # noqa: BLE001 — D-105 regra 3
        cks = [_nv(nome, _msg(exc), fonte, elemento)]
    for ck in cks:
        ck = dict(ck, origem=origem, grupo=grupo)
        mem = list(ck.get('memoria') or [])
        if not mem:
            mem = [ck['detalhe']]
        if ck['estado'] not in (NAO_VERIFICADO, NAO_APLICAVEL):
            mem += [x for x in (extra() if callable(extra) else extra) if x not in mem]
        ck['memoria'] = mem
        saida.append(ck)


def _verificar(b):
    seg, c = b['seg'], b['seg']['cortina']
    checks = []
    fic = b.get('ficha')
    hip_ficha = list(fic.hipoteses) if fic is not None else []
    com_apoios = bool((seg.get('_fase') or {}).get('apoios'))     # item 8.37b
    if com_apoios:
        hip_ficha = list((b.get('apoios') or {}).get('hipoteses') or [])

    # 8.22a — espaçamento REAL (D-117, D-118): JUSTAPOSTA s_real >= D, ESPACADA s_real > D,
    # SECANTE 2·s_real >= max(D, Dp); antes era só aviso da geometria (D-85 hip. 2)
    _grupo(checks, 'geometria', 'geotecnia', lambda: [_req(b, 'geometria')['check_espacamento']],
           G.NOME_ESPACAMENTO, G.FONTE_ESPACAMENTO)

    # 8.4/8.5 — ficha adotada e contraforça de Blum; fase com apoios (8.37b; D-153): a ficha é a
    # imposta (pé da envoltória/do trecho) e a verificação é a mobilização do passivo pelas molas
    if com_apoios:
        _grupo(checks, 'ficha', 'geotecnia', lambda: _ck_passivo_apoios(_req(b, 'apoios')),
               AP.NOME_PASSIVO, AP.FONTE, extra=hip_ficha)
    else:
        _grupo(checks, 'ficha', 'geotecnia', lambda: _req(b, 'ficha').checks, FI.NOME_ADOTADA,
               FI.FONTE, extra=hip_ficha)

    # 8.8 — ruptura hidráulica (= hidraulica_projeto: ficha só com NA do lado contido)
    hid = {}

    def _hid():
        f = _req(b, 'ficha') if c.get('na_contido') is not None else None
        hid['r'] = HI.hidraulica_trecho(seg, ficha=f)
        return hid['r'].checks
    _grupo(checks, 'hidraulica', 'geotecnia', _hid, HI.NOME, HI.FONTE,
           extra=lambda: list(hid['r'].hipoteses) + [LIMITACAO_HIDRAULICA])

    # 8.14 — arqueamento (o resto da vedação é estrutural)
    _grupo(checks, 'vedacao', 'geotecnia',
           lambda: [k for k in _req(b, 'vedacao')['checks'] if k['verificacao'] == VE.VERIF_ARQ],
           VE.VERIF_ARQ, VE.FONTE_ARQ, VE.ELEMENTO)

    # 8.15 — sobreposição das secantes (= secante_projeto com a ficha do projeto)
    sec = {}

    def _sec():
        f = b.get('ficha') if c['tipo'] == 'ESPACADA' else _req(b, 'ficha')
        sec['r'] = SE.verificar_secante(seg, s=_req(b, 'geometria')['s'], ficha=f)
        return sec['r']['checks']
    _grupo(checks, 'secante', 'geotecnia', _sec, SE.VERIF, SE.FONTE, SE.ELEMENTO)

    # 8.17 — deslocamento do topo (= deslocamento_projeto); item 8.35 (D-147): aviso até 3× o limite,
    # "Não atende (ELS — deslocamento)" acima, salvo `deslocamento_nao_governa`
    des = {}

    def _des():
        if com_apoios:                # P5.5 (8.37b): só a viga com apoios
            des['r'] = _deslocamento_apoios(seg, _req(b, 'apoios'))
            return des['r']['checks']
        des['r'] = DS.deslocamento_trecho(seg, ficha=_req(b, 'ficha'),
                                          s=_req(b, 'geometria')['s'],
                                          ficha_servico=_req(b, 'ficha_servico'))
        return des['r']['checks']
    # revisão do 8.37c (item 8.37d): com a viga com apoios sem solução, o check "Não verificado" leva
    # o rótulo da fase com apoios (o mesmo do indicador e do título da memória), não o "do topo"
    _grupo(checks, 'deslocamento', 'geotecnia', _des,
           AP.VERIFICACAO_DESLOCAMENTO if com_apoios else DS.VERIFICACAO,
           AP.FONTE_DESLOCAMENTO if com_apoios else DS.FONTE, DS.ELEMENTO)

    g = b.get('geometria') or {}
    # os avisos do espaçamento ajustado viraram o check acima (D-118): não se repetem
    avisos = [a for a in g.get('avisos', []) if a not in g.get('avisos_espacamento', [])]
    avisos += (sec.get('r') or {}).get('avisos', [])
    avisos += (b.get('vedacao') or {}).get('avisos', [])
    avisos += (des.get('r') or {}).get('avisos', [])
    avisos += (b.get('apoios') or {}).get('avisos', [])
    tr = b.get('trava_fenda') or {}
    if tr.get('aviso'):
        avisos.append(tr['texto'])
    # item 8.32 (D-144): sem empuxo líquido (ex.: c' no ativo sem água na fenda e sem pressão
    # mínima) a ficha fica "Não verificado" — aviso explícito, sem número inventado
    if (not com_apoios and fic is not None and fic.D_adotada is None
            and FI.MSG_SEM_EMPUXO in (fic.mensagem or '')):
        avisos.append(_U.texto_fixo(AVISO_SEM_EMPUXO))
    avisos += _avisos_fenda(seg) if fic is not None else []
    avisos += DT_V.aviso_canto_viga(b['project'], b['i'])
    aviso_delta = _aviso_delta_zero(seg, None if fic is None else fic.z_pe)
    if aviso_delta:
        avisos.append(aviso_delta)
    # item 8.38 (P7.1, P7.2; D-154): sobrecarga abaixo do usual e coesão no ativo da fase final —
    # só avisos (não reprovam, não mudam números)
    avisos += [a for a in (aviso_sobrecarga(seg), aviso_coesao_final(seg)) if a]
    return dict(checks=checks, estado=EST.pior_estado(k['estado'] for k in checks),
                externas=[EX.estabilidade_externa_cortina(seg)],
                avisos=list(dict.fromkeys(avisos)), hipoteses=hip_ficha,
                fora_status=list((des.get('r') or {}).get('avisos', [])),
                s=b['s'], geometria=b.get('geometria'), ficha=fic,
                hidraulica=hid.get('r'), secante=sec.get('r'), vedacao=b.get('vedacao'),
                deslocamento=des.get('r'), trava_fenda=b.get('trava_fenda'),
                erros=dict(b['erros']))


def _dimensionar(b):
    seg, c = b['seg'], b['seg']['cortina']
    checks = []
    proc = {}

    def _proc():
        # item 8.33 (P3; D-145): com os esforços e a ficha adotada, a nota a da Tab. 4 (comprimento
        # armado necessário × limite de introdução) e o comprimento "integral"
        fi = b.get('ficha')
        zc = getattr(fi, 'z_cabeca', None)
        comp = getattr(fi, 'comprimento', None)
        proc['r'] = PRC.verificar_processo(
            seg, esf=b.get('esforcos'), z_cabeca=zc,
            z_pe=None if zc is None or comp is None else zc + comp, comprimento_estaca=comp)
        return proc['r']['checks']
    _grupo(checks, 'processo', 'estrutura', _proc, 'Processo executivo', PRC.FONTE_TAB4,
           PRC.ELEMENTO)

    res = {}

    def _flex():
        res['flexao'] = SC.flexao_trecho(seg, esf=_req(b, 'esforcos'), sugerir=False, s=b.get('s'))
        return res['flexao']['checks']
    _grupo(checks, 'flexao', 'estrutura', _flex, 'Flexão — seção circular', SC.FONTE_FLEXAO,
           SC.ELEMENTO)

    def _cort():
        res['cortante'] = CC.cortante_trecho(seg, esf=_req(b, 'esforcos'))
        return res['cortante']['checks']
    _grupo(checks, 'cortante', 'estrutura', _cort, 'Cortante — tração diagonal (VRd3)',
           CC.FONTE_VRD3, SC.ELEMENTO)

    fz = seg.get('_fase') or {}       # item 8.37a: trecho derivado de uma fase (P2.5, P6.4)

    def _fiss():                      # = fissuracao_projeto
        if c.get('provisoria'):
            res['fissuracao'] = FC._nao_aplicavel()
        elif fz and not fz['final'] and not fz['verificar_ELS']:
            # fase de construção sem ELS pedido (P2.5: ELS-W obrigatório só na final; D-153)
            msg = (f'Fase de construção "{fz["nome"]}": ELS-W não verificado (verificar_ELS = falso; '
                   f'obrigatório só na fase final — MELHORIAS_CORTINAS P2.5, P6.4; D-153).')
            res['fissuracao'] = dict(estado=NAO_APLICAVEL, M_ser=None, wk=None, mensagem=msg,
                                     checks=[FC._check(NAO_APLICAVEL, None, None, msg, [msg])])
        elif (seg.get('_fase') or {}).get('apoios'):
            # item 8.37b (D-153): M de serviço da viga com apoios (combinação frequente)
            sv = _servico_apoios(_req(b, 'apoios'))
            fn = None
            if fz and not fz['final']:
                fn = fz['nome'] if fz['nome'] != FC.FASE_FINAL else f'{fz["nome"]} (construção)'
            res['fissuracao'] = FC._fissuracao_servico(seg, sv, fase=fn)
        else:
            # item 8.40b2 (D-160): M de serviço pelo equilíbrio-limite com Fp = 1; pé adotado só nos informativos
            fic = _req(b, 'ficha')
            sv = FC.momento_servico(_req(b, 'esforcos_servico'), b['psi1'], b['q'],
                                    seg_s=b['seg_servico'], ficha_s=FI.caracteristica(_req(b, 'ficha_servico')),
                                    z_pe=FC._z_pe_projeto(fic) if fic.eq is not None else None)
            # fase de construção (P6.4; D-152/D-153): ELS-W só como aviso
            # (nome igual ao marcador FC.FASE_FINAL não pode tornar o ELS obrigatório por engano)
            fn = None
            if fz and not fz['final']:
                fn = fz['nome'] if fz['nome'] != FC.FASE_FINAL else f'{fz["nome"]} (construção)'
            res['fissuracao'] = FC._fissuracao_servico(seg, sv, fase=fn)
        return res['fissuracao']['checks']
    _grupo(checks, 'fissuracao', 'estrutura', _fiss, FC.VERIFICACAO, FC.FONTE_FISS, SC.ELEMENTO)

    # vedação de concreto projetado como laje (sem laje, a vedação só tem o arqueamento, geotécnico)
    if c['tipo'] == 'ESPACADA' and c['vedacao']['tipo'] != 'nenhuma':
        _grupo(checks, 'vedacao', 'estrutura',
               lambda: [k for k in _req(b, 'vedacao')['checks'] if k['verificacao'] != VE.VERIF_ARQ],
               VE.VERIF_FLEX, VE.FONTE_LAJE, VE.ELEMENTO)

    vg = {}

    def _viga():
        vg['r'] = VG.verificar_viga_trecho(seg)
        return vg['r']['checks']
    _grupo(checks, 'viga', 'estrutura', _viga, 'Viga de coroamento', VG.FONTE_LARGURA,
           VG.ELEMENTO)

    avisos = list((proc.get('r') or {}).get('avisos', []))
    avisos += [x for x in (vg.get('r') or {}).get('avisos', []) if x != VG.AVISO_SEM_CARGA]
    # item 8.36 (P6.2; D-152): σs de serviço > 0,8·fyk → aviso (o wk continua valendo)
    if (res.get('fissuracao') or {}).get('aviso'):
        avisos.append(res['fissuracao']['aviso'])
    hip = []
    esf = b.get('esforcos')
    if esf is not None:
        hip += list(esf.hipoteses)
        # item 8.40b (D-158): viga sobre molas acima do equilíbrio-limite → aviso, sem mudar Mk
        if getattr(esf, 'aviso_viga', None):
            avisos.append(esf.aviso_viga)
    if vg.get('r') is not None:
        hip.append(VG.AVISO_SEM_CARGA)
    elementos = dict(estaca=dict(flexao=res.get('flexao'), cortante=res.get('cortante'),
                                 fissuracao=res.get('fissuracao'), processo=proc.get('r')),
                     vedacao=b.get('vedacao'), viga=vg.get('r'))
    return dict(checks=checks, estado=EST.pior_estado(k['estado'] for k in checks),
                avisos=list(dict.fromkeys(avisos)), pendencias=[], hipoteses=hip,
                fora_status=[a for a in ((proc.get('r') or {}).get('nota_gamma_c'),
                                         (res.get('fissuracao') or {}).get('aviso')) if a],
                elementos=elementos, esforcos=esf, erros=dict(b['erros']))


# ============================================================================= API
def verificar_cortina(project, i, base=None):
    """Checks geotécnicos do trecho CORTINA i de um projeto validado (ordem no docstring do módulo).
    Devolve {checks, estado, externas, avisos, hipoteses, s, geometria, ficha, hidraulica, secante,
    vedacao, deslocamento, erros}. `base` = `calcular_base(project, i)` já feita (reaproveita)."""
    return _verificar(calcular_base(project, i) if base is None else base)


def dimensionar_cortina(project, i, base=None):
    """Checks estruturais (com `elemento`) do trecho CORTINA i. Devolve {checks, estado, avisos,
    pendencias, hipoteses, elementos {estaca, vedacao, viga}, esforcos, erros}."""
    return _dimensionar(calcular_base(project, i) if base is None else base)


def _analisar_base(project, i):
    b = calcular_base(project, i)
    geo, est = _verificar(b), _dimensionar(b)
    return dict(geotecnia=geo, estrutura=est, base=b, resumo=resumo(b, geo, est))


def analisar_cortina(project, i, etapas=True):
    return MM.calcular('analise', [project, i, etapas], lambda: _analisar_cortina(project, i, etapas), copiar=True)


def _analisar_cortina(project, i, etapas=True):
    """As duas listas com a mesma base (ficha e esforços calculados uma vez). Devolve {geotecnia,
    estrutura, base, resumo, fases}.

    Item 8.37c (P2.7; D-153): `etapas` True (padrão) = fases com apoios pela análise incremental por
    etapas (`apoios.analise_etapas`); False = cada fase com apoios a partir do repouso (o fallback do
    P2.8, com o aviso) — para comparar. Sem `fases` não tem efeito.

    Item 8.37a (P2; D-153): trecho SEM `cortina.fases` = a fase única "balanço" (`P.FASE_PADRAO`) —
    a análise de sempre, bit a bit, e o resumo ganha `fases` (uma entrada), `quadro_fases` e
    `estado_fases`. Trecho COM fases → `_analisar_fases` (envoltória entre as fases)."""
    seg = project['segments'][i]
    if seg.get('typology') == 'CORTINA' and VA.opcoes(seg):
        r = _analisar_com_viga(project, i, etapas)        # item 8.94 (D-224)
    else:
        r = _analise_sem_viga(project, i, etapas)
    falhas = falhas_armadura(r)                      # item 8.44 (D-166)
    if falhas:
        aviso = AVISO_ARMADURA + '; '.join(falhas) + '.'
        r['estrutura']['avisos'] = list(r['estrutura']['avisos']) + [aviso]
        # cada grupo do status já responde pela própria falha: o aviso não muda o estado de outro grupo (D-154)
        r['estrutura']['fora_status'] = list(r['estrutura'].get('fora_status') or ()) + [aviso]
    # item 8.38 (P7.6; D-154): status separado — Geotecnia (ficha), ELU, ELS, Deslocamento
    DE.anotar(r['resumo'].get('fases'), seg)      # item 8.56
    r['resumo']['status'] = status_cortina(r['geotecnia']['checks'], r['estrutura']['checks'], *_avisos_status(r))
    return r


def _analise_sem_viga(project, i, etapas=True):
    """A análise do trecho sem a contribuição da viga (item 8.94): fases (`_analisar_fases`) ou o trecho como informado."""
    seg = project['segments'][i]
    if seg.get('typology') == 'CORTINA' and (seg.get('cortina') or {}).get('fases'):
        return _analisar_fases(project, i, etapas)
    r = _analisar_base(project, i)
    fase = P.fases_trecho(seg)[0]
    ent = _entrada_fase(fase, seg['cortina']['H'], r)
    r['resumo'].update(fases=[ent], estado_fases=ent['estado'],
                       quadro_fases=_quadro([fase], [ent], [r], aviso_fallback=None, notas=[]))
    r['fases'] = [dict(fase=fase, analise=None)]      # None = a própria análise (sem ciclo)
    r['resumo']['viga_carga'] = None                  # item 8.38: sem fases não há apoio na viga
    return r


# ============================================================================= item 8.94 (D-224)
# Contribuição da viga de coroamento: três rodadas com o MESMO pé — sem a viga (referência e pé, pelo equilíbrio-limite ou
# pelas fases como sempre), com a mola de EI fissurado (estaca, deslocamento, verificações) e com a mola de seção bruta
# (só a reação na viga: a maior das duas dimensiona a viga). Ver `viga_alivio`.
AVISO_VIGA_SEM_PE = ('Contribuição da viga de coroamento não calculada: a análise sem a viga não definiu o pé da estaca. '
                     'Resultados sem a contribuição.')
VERIF_SUFIXO_ALIVIO = ' (contribuição da viga)'
ROTULO_TOPO = 'Deslocamento do topo'
K_NULO = 1e-9            # kN/m/m: mola da viga "nula" — a referência sem a viga no mesmo modelo (viga sobre molas)
SUFIXO_FICHA_REF = ' (sem a viga — pé adotado)'


def _sem_alivio(project, i):
    q = dict(project, segments=list(project['segments']))
    s = copy.deepcopy(project['segments'][i])
    s['cortina']['viga']['alivio'] = dict(s['cortina']['viga'].get('alivio') or {}, ativo=False)
    q['segments'][i] = s
    return q


def _projeto_com_mola(project, i, K, z_pe, pisos=None):
    """Projeto com a mola da viga em todas as fases (a fase única "balanço" se não há fases) e o pé imposto em z_pe.
    `pisos` = por fase {Mk, Vk} (por estaca, característicos): mínimos dos esforços da estaca (`_pisos_estaca`)."""
    q = _sem_alivio(project, i)
    c = q['segments'][i]['cortina']
    ap = VA.apoio_mola(q['segments'][i], K)
    fases = copy.deepcopy(c.get('fases')) or [copy.deepcopy(P.FASE_PADRAO)]
    for k, f in enumerate(fases):
        f['apoios'] = [a for a in f.get('apoios') or () if not VA.eh_viga(a)] + [dict(ap)]
        if pisos and k < len(pisos):
            f['_piso'] = pisos[k]
    c['fases'] = fases
    c['ficha_modo'], c['ficha'] = 'imposta', float(z_pe) - float(c['H'])
    return q


def _pisos_estaca(ents_ref, ents_nulo, ents_viga):
    """Por fase, {Mk, Vk} mínimos da estaca com a viga: esforço da análise sem a viga × (com a mola da viga ÷ com a mola
    nula), as duas razões no mesmo modelo (viga sobre molas, mesmo pé). Sem referência, None (vale o modelo)."""
    out = []
    for k, ev in enumerate(ents_viga):
        e_r = ents_ref[k] if k < len(ents_ref) else {}
        e_0 = ents_nulo[k] if k < len(ents_nulo) else {}
        p = {}
        for ch in ('Mk', 'Vk'):
            a, b, c = e_r.get(ch), e_0.get(ch), ev.get(ch)
            if a is None or c is None:
                p[ch] = None
            else:
                p[ch] = abs(float(a)) * (abs(float(c)) / abs(float(b)) if b is not None and abs(float(b)) > 1e-9 else 1.)
        out.append(p)
    return out


def _reacao_viga(ent):
    return next((x for x in ent.get('reacoes') or () if x.get('tipo') == VA.TIPO and x.get('Rd_m') is not None), None)


def _y_topo(ent):
    """Deslocamento do topo da fase (combinação frequente): o da cadeia por etapas ou, em balanço, o do topo."""
    et = ent.get('etapas') or {}
    if et.get('y_topo') is not None:
        return float(et['y_topo'])
    if ent.get('rotulo_delta') == ROTULO_TOPO and ent.get('delta') is not None:
        return float(ent['delta'])
    return None


def _analisar_com_viga(project, i, etapas=True):
    """Item 8.94 (D-224): análise do trecho com a contribuição da viga de coroamento (ver o bloco acima)."""
    seg = project['segments'][i]
    op = VA.opcoes(seg)
    ref = _analise_sem_viga(_sem_alivio(project, i), i, etapas)
    z = ref['resumo'].get('z_pe')
    if z is None:
        ref['geotecnia']['avisos'] = list(ref['geotecnia']['avisos']) + [AVISO_VIGA_SEM_PE]
        ref['resumo']['viga_alivio'] = dict(calculada=False, mensagem=AVISO_VIGA_SEM_PE)
        return ref
    rk = VA.rigidez_trecho(project, i)
    # revisão do 8.94: o alívio da estaca é medido no MESMO modelo (viga sobre molas com a mola da viga × com a mola nula)
    # e aplicado ao esforço da análise sem a viga — trocar o equilíbrio-limite pela viga sobre molas não pode, sozinho,
    # reduzir Mk ou Vk (com K → 0 volta exatamente a análise sem a viga)
    r_nulo = _analisar_fases(_projeto_com_mola(project, i, K_NULO, z), i, etapas)
    r_livre = _analisar_fases(_projeto_com_mola(project, i, rk['K'], z), i, etapas)
    pisos = _pisos_estaca(ref['resumo']['fases'], r_nulo['resumo']['fases'], r_livre['resumo']['fases'])
    r = _analisar_fases(_projeto_com_mola(project, i, rk['K'], z, pisos), i, etapas)
    if rk['fator'] < VA.FATOR_REFERENCIA - 1e-9:
        rk1 = VA.rigidez_trecho(project, i, fator=VA.FATOR_REFERENCIA)
        r1 = _analisar_fases(_projeto_com_mola(project, i, rk1['K'], z), i, etapas)
    else:
        rk1, r1 = rk, r
    ents, ents1, ents0 = r['resumo']['fases'], r1['resumo']['fases'], ref['resumo']['fases']
    # ---- reação de cálculo na viga: a maior |Rd/m| entre as etapas e as duas rodadas
    q_d, fase_q, rod_q = 0., None, None
    linhas = []
    for k, e in enumerate(ents):
        e0 = ents0[k] if k < len(ents0) else {}
        e1 = ents1[k] if k < len(ents1) else {}
        rv, rv1 = _reacao_viga(e), _reacao_viga(e1)
        for x, rot in ((rv, 'fissurada'), (rv1, 'bruta')):
            if x is not None and abs(float(x['Rd_m'])) > q_d + 1e-12:
                q_d, fase_q, rod_q = abs(float(x['Rd_m'])), e['nome'], rot
        Mk0, Mk1 = e0.get('Mk'), e.get('Mk')
        alv = None if (Mk0 is None or Mk1 is None or abs(Mk0) < 1e-9) else (abs(Mk0) - abs(Mk1)) / abs(Mk0)
        linhas.append(dict(fase=e['nome'], Rd_m=None if rv is None else float(rv['Rd_m']),
                           Rk_m=None if rv is None else float(rv['Rk_m']),
                           Rd_m_bruta=None if rv1 is None else float(rv1['Rd_m']),
                           Mk_sem=Mk0, Mk_com=Mk1, Md_sem=e0.get('Md'), Md_com=e.get('Md'), alivio=alv,
                           y_topo_sem=_y_topo(e0), y_topo_com=_y_topo(e)))
    # ---- viga: esforços, armadura lateral e verificações
    v, m = seg['cortina']['viga'], seg['materials']
    L, vinc = rk['L'], rk['vinculo']
    ef = VA.esforcos_viga(q_d, L, vinc)
    c_v, pt = P.cobrimento_viga(seg), v['estribo']['diameter']
    d_h = VG.altura_util(v['b'], c_v, pt, max(v['long_sup']['diameter'], v['long_inf']['diameter']))
    fl = DM.flexao_simples(ef['M'], v['h'], d_h, m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
    As_min_h = VG.armadura_minima_face(v['b'], v['h'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])[0]
    pele_min = VG.armadura_pele_minima(v['b'], v['h'])
    lat = None
    pele = dict(v.get('pele') or P.VIGA_PELE_DISPENSADA)
    if op.get('lateral_auto', True):
        lat = VA.dimensionar_lateral(v['b'], v['h'], c_v, pt, v['long_sup'], v['long_inf'],
                                     fl['As'] if fl['As'] is not None else 1., As_min_h, pele_min)
        pele = dict(n=lat['n'], diameter=lat['diameter'])
    seg_v = copy.deepcopy(seg)
    seg_v['cortina']['viga']['pele'] = pele
    if vinc == 'biapoiada':
        txt_m = (f"M_vão = q_d·L²/8 = {_txt(_U.vt(q_d, 'forca_m'), _U.ct(2))}·{_txt(L, 3)}²/8 = "
                 f"{_txt(_U.vt(ef['M_vao'], 'momento'), _U.ct(2))} {_U.ut('momento')}; M_apoio = 0")
    else:
        txt_m = (f"M_apoio = q_d·L²/12 = {_txt(_U.vt(q_d, 'forca_m'), _U.ct(2))}·{_txt(L, 3)}²/12 = "
                 f"{_txt(_U.vt(ef['M_apoio'], 'momento'), _U.ct(2))} {_U.ut('momento')}; M_vão = q_d·L²/24 = "
                 f"{_txt(_U.vt(ef['M_vao'], 'momento'), _U.ct(2))} {_U.ut('momento')}")
    txt_m += (f"; V_d = q_d·L/2 = {_txt(_U.vt(ef['V'], 'forca'), _U.ct(2))} {_U.ut('forca')}; "
              f"Md = máx(M_vão, M_apoio) = {_txt(_U.vt(ef['M'], 'momento'), _U.ct(2))} {_U.ut('momento')} ({VA.FONTE_ESF})")
    carga = dict(q_d=q_d, L=L, n_vaos=1, fase=fase_q, apoios=[VA.ROTULO], esforcos=ef, vinculo=vinc,
                 texto_esforcos=txt_m)
    vr = VG.verificar_viga_trecho(seg_v, carga=carga)
    usuario = VG.carga_apoios_topo(seg, ents)
    est = r['estrutura']
    checks = list(est['checks'])
    novos = []
    horiz = (VG.VERIF_FLEX_H, VG.VERIF_VRD2_H, VG.VERIF_VRD3_H, VG.VERIF_S_H, VG.VERIF_AS_MIN_H)
    if usuario is None:
        _grupo(novos, 'viga', 'estrutura', lambda: vr['checks'], 'Viga de coroamento', VG.FONTE_FLEX_H, VG.ELEMENTO)
        pos = next((j for j, k in enumerate(checks) if k.get('origem') == 'viga'), len(checks))
        resto = [k for k in checks if k.get('origem') != 'viga']
        checks = resto[:pos] + [dict(k, fase=None) for k in novos] + resto[pos:]
    else:
        _grupo(novos, 'viga', 'estrutura',
               lambda: [dict(k, verificacao=k['verificacao'] + VERIF_SUFIXO_ALIVIO) for k in vr['checks']
                        if k['verificacao'] in horiz],
               'Viga de coroamento', VG.FONTE_FLEX_H, VG.ELEMENTO)
        checks += [dict(k, fase=None) for k in novos]
    av = [VA.AVISO_TORCAO]
    if VG.z_arrasamento(seg) - float(v['h']) / 2. < -1e-9:
        av.append(VA.AVISO_EIXO_ACIMA)
    if vinc == 'engastada':
        av.append(VA.AVISO_ENGASTADA.format(R=f"{_txt(_U.vt(ef['V'], 'forca'), _U.ct(1))} {_U.ut('forca')}"))
    if usuario is not None:
        av.append(VA.AVISO_APOIO_NA_VIGA.format(apoios=' e '.join(usuario['apoios'])))
    base_nome = lambda k: k['verificacao'].replace(VERIF_SUFIXO_ALIVIO, '')
    flex = next((k for k in novos if base_nome(k) == VG.VERIF_FLEX_H), None)
    passa = all(k['estado'] != NAO_ATENDE for k in novos if base_nome(k) in horiz)
    if not passa:
        av.append(VA.AVISO_NAO_PASSA.format(q=f"{_txt(_U.vt(q_d, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}", L=_txt(L, 2)))
    if lat is not None and not lat['ok']:
        av.append('Armadura lateral da viga: nenhuma pele da lista atende ao momento da contribuição; aumentar as barras de '
                  'canto ou b, ou reduzir o vão L.')
    elif lat is None and flex is not None and flex['estado'] == NAO_ATENDE:
        av.append('Armadura lateral da viga INFORMADA insuficiente para o momento da contribuição da viga: '
                  'ligar o dimensionamento automático ou aumentar a pele.')
    hip_est = [h for h in est['hipoteses'] if h != VG.AVISO_SEM_CARGA] + list(vr['avisos'][:1])
    r['estrutura'] = dict(est, checks=checks, estado=EST.pior_estado(k['estado'] for k in checks),
                          avisos=list(dict.fromkeys(list(est['avisos']) + av)), hipoteses=hip_est,
                          elementos=dict(est.get('elementos') or {}, viga=vr))
    # ---- geotecnia: a ficha é a da análise sem a viga (pé adotado), com os checks dela; a mobilização vem com a viga
    geo = r['geotecnia']
    ficha_ref = [dict(k, verificacao=k['verificacao'] + SUFIXO_FICHA_REF) for k in ref['geotecnia']['checks']
                 if k.get('origem') == 'ficha']
    hip = VA.HIPOTESE.format(vinculo=vinc, L=_txt(L, 2),
                             K=f"{_txt(_U.vt(rk['K'], 'forca_m_m'), _U.ct(0))} {_U.ut('forca_m_m')}",
                             z=_txt(VA.z_eixo(seg)), fator=_txt(rk['fator']))
    gchecks = ficha_ref + list(geo['checks'])
    r['geotecnia'] = dict(geo, checks=gchecks, estado=EST.pior_estado(k['estado'] for k in gchecks),
                          hipoteses=[hip] + list(geo['hipoteses']))
    rs = r['resumo']
    flx = vr.get('carga') or {}
    rs['viga_alivio'] = dict(
        calculada=True, K=rk['K'], K_bruta=rk1['K'], EI=rk['EI'], EI_bruta=rk1['EI'], Ecs=rk['Ecs'], Eci=rk['Eci'],
        alpha_i=rk['alpha_i'], alpha_E=rk['alpha_E'], fck=rk['fck'], Ib=rk['Ib'], b=rk['b'], h=rk['h'], fator=rk['fator'],
        L=L, L_informado=(v.get('alivio') or {}).get('L'), vinculo=vinc, coef=rk['coef'],
        z_eixo=VA.z_eixo(seg), z_pe=float(z), q_d=q_d, fase_q=fase_q, rodada_q=rod_q,
        M_vao=ef['M_vao'], M_apoio=ef['M_apoio'], M=ef['M'], V=ef['V'], d_h=d_h,
        As_nec=fl['As'], As_min=As_min_h, As_pele_min=pele_min, As_face=flx.get('As_face'),
        pele=pele, lateral_auto=lat is not None, lateral_ok=None if lat is None else lat['ok'],
        s_lateral=None if lat is None else lat['s'], cantos=(dict(v['long_sup']), dict(v['long_inf'])),
        estado=EST.pior_estado(k['estado'] for k in novos) if novos else None, passa=passa,
        linhas=linhas, avisos=av, hipotese=hip)
    r['referencia_sem_viga'] = dict(resumo=ref['resumo'])
    return r


# ============================================================================= situações de projeto
# item 8.37a — P2 da especificação MELHORIAS_CORTINAS (D-143 q.5; D-153). Cada fase SEM apoios é a
# análise de equilíbrio-limite de sempre (ficha, esforços, seção, fissuração, deslocamento) sobre um
# trecho DERIVADO: escavação até a profundidade da fase (topo do terreno contido fixo), empuxo do
# lado contido da fase (ativo / repouso K0 = 1 − sen φ', Jaky 1944 / intermediário), c' da fase no
# ativo (integral / fração / zero) e γf da fase (NBR 6118:2026, Tab. 11.1; NBR 8681:2003). Fases COM
# apoios: viga sobre molas no item 8.37b — aqui "Não verificado". Envoltória (P2.9): armadura pelos
# maiores Md e Vd, ficha = a mais funda exigida (as outras fases são verificadas com esse pé);
# fallback do P2.8 (sem análise por etapas, item 8.37c) com o aviso `AVISO_FALLBACK`.
# Item 8.37b (D-153): fases COM apoios = viga sobre molas com apoios (`apoios.analise_fase`), com o
# pé da envoltória das fases sem apoios (ou o do trecho como informado — `pe_fases_apoios`); só
# ficam "Não verificado" se o cálculo da fase não for possível (`MSG_FASE_APOIOS`).
# Item 8.37c (P2.7; D-153): análise incremental por etapas (`apoios.analise_etapas`) é o padrão — as
# fases com apoios levam a deformada e os esforços das anteriores e os apoios reagem só ao acréscimo
# após a instalação; o fallback do P2.8 (`AVISO_FALLBACK`) fica só quando a cadeia não converge, não
# se aplica (sem fase com apoios) ou a análise independente é pedida (`AVISO_ETAPAS`, com o motivo).
MSG_FASE_APOIOS = 'fase com apoios: viga sobre molas com apoios não calculada (item 8.37b)'
AVISO_FALLBACK = 'momento do balanço parcialmente incorporado — análise por etapas não realizada'
# item 8.37c (P2.7/P2.8; D-153): a análise por etapas é o padrão; sem ela (não convergiu, não se
# aplica ou independente pedida), as fases com apoios partem do repouso e o motivo vai neste aviso
AVISO_ETAPAS = ('Análise por etapas não realizada: {motivo} — fases com apoios analisadas a partir do '
                'repouso (fallback: envoltória das fases com o aviso do momento do balanço)')
# revisão 1 do 8.37c: sem fase de construção em balanço (ex.: estroncas → final) não há "momento do
# balanço" a citar
AVISO_ETAPAS_SEM_BALANCO = ('Análise por etapas não realizada: {motivo} — fases com apoios analisadas '
                            'a partir do repouso: a deformada e os esforços das fases anteriores não '
                            'entram, e cada apoio recebe a carga total da fase, não só o acréscimo '
                            'após a sua instalação')
# revisão 1 do 8.37c: hipóteses da cadeia por etapas, impressas na memória (lista do cálculo e
# seção das fases); a dos apoios bilaterais vale para toda fase com apoios
HIPOTESE_APOIOS_BILATERAIS = (
    'Hipótese adotada (apoios bilaterais): laje e estronca resistem à tração (apoio linear, sem '
    'descolamento); reação de sinal trocado gera aviso, sem refazer o cálculo com o apoio desligado. '
    'O tirante só trabalha à tração: com força negativa, sai da fase e a conta se repete (item 8.47b).')
HIPOTESES_ETAPAS = (
    'Hipótese adotada (molas do solo sem memória): na análise por etapas a mola do solo responde ao '
    'deslocamento TOTAL desde o repouso, sem descarga elástica — quando o deslocamento diminui de uma '
    'fase para a outra, a reação volta pela mesma curva elastoplástica. Equivale ao modelo '
    'elastoplástico com carregamento monotônico; não é comprovadamente conservadora em geral.',
    HIPOTESE_APOIOS_BILATERAIS,
    'Hipótese adotada (sequência): a ordem das fases na lista é a ordem executiva da obra.',
    'Hipótese adotada (identidade dos apoios): apoio do mesmo tipo na mesma cota em fases seguidas é o '
    'mesmo apoio, que continua instalado com o deslocamento de instalação; o que some de uma fase foi '
    'removido.',
    'Deslocamento de instalação y_inst dos apoios: o da cadeia com as cargas características (q pleno), '
    'usado nos esforços e nas reações; o deslocamento de serviço δ vem da cadeia na combinação '
    'frequente (q·ψ1), com o y_inst dessa combinação.')
NOTA_SEQUENCIA = 'sequência executiva é hipótese de projeto: escavar até {X} só após {Y}'
NOME_FASE = 'Situação de projeto'
_COESAO_TXT = {'integral': 'integral', 'fracao': 'fração', 'zero': 'zero'}
# revisão do 8.37c (item 8.37d): com uma referência que sobra no texto impresso depois do `limpar`
FONTE_FASES = ('NBR 8681:2003 (situações de projeto e combinações por situação); MELHORIAS_CORTINAS P2 '
               '(item 8.37a; D-153)')


AVISO_GAMMA_F = ('γf da fase "{nome}" = {gf} abaixo do γf dos Critérios = {gc} (combinação de '
                 'construção — NBR 6118:2026, Tab. 11.1; NBR 8681:2003; MELHORIAS_CORTINAS P2.5; '
                 'D-153): conferir se a fase é mesmo transitória')
AVISO_PE_PROVISORIO = ('Pé e comprimento da estaca PROVISÓRIOS: há fase com apoios não verificada '
                       '(viga sobre molas com apoios, item 8.37b, sem cálculo possível). Desenhos, '
                       'quantitativo, DXF e IFC usam o pé da envoltória das fases (D-153).')
AVISO_GAMMA_F_FINAL = ('γf informado na fase final "{nome}" = {gf} abaixo do γf dos Critérios = {gc}: '
                       'na situação permanente vale o maior, {gc} (NBR 8681:2003; NBR 6118:2026, '
                       'Tab. 11.1; D-153)')


def _txt(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def gamma_f_criterios(segment, ficha=None):
    """γf dos Critérios do trecho (`esforcos.gamma_f_trecho` SEM o γf da fase), com as fendas das
    pressões da fase (cenário de água da `ficha`). Para comparar com o γf informado na fase."""
    pc = None
    try:
        pc = PR.pressoes_trecho(segment, agua_escavado=getattr(ficha, 'agua_escavado', None))
    except Exception:                 # noqa: BLE001 — sem pressões, só NA e sobrecarga
        pc = None
    return ES.gamma_f_trecho({k: v for k, v in segment.items() if k != '_fase'}, pc)


def nota_fases(quadro, portadora):
    """Texto que identifica a fase de cada número (resumo, tela e memória; revisão do 8.37a)."""
    g = lambda k: '—' if quadro.get(k) is None else f'"{quadro[k]}"'
    return (f'Situações de projeto: Md da envoltória (fase {g("governa_M")}); Vd (fase '
            f'{g("governa_V")}); ficha/pé (fase {g("governa_ficha")}); diagramas, seção e '
            f'deslocamento mostrados da fase ' + ('—' if portadora is None else f'"{portadora}"')
            + ' (D-153).')


def z_fundo_fase(segment, fase):
    """Fundo de CÁLCULO da fase (m do topo): escavação da fase + sobreescavação dos Critérios
    (`pressoes.sobreescavacao`, D-76) sobre a profundidade da fase."""
    Hf = profundidade_fase(segment, fase)
    cc = segment['criteria']['cortina']
    return Hf + PR.sobreescavacao(Hf, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                                  cc['sobreescavacao_max'])


def pe_fases_apoios(segment, fases, z_env):
    """Pé das fases COM apoios (item 8.37b; D-153): o da envoltória das fases sem apoios `z_env` se
    ele fica abaixo do fundo de cálculo de TODAS as fases com apoios; senão None = o pé do trecho
    como informado (hipótese conservadora: a ficha não é recalculada por equilíbrio-limite com
    apoios; a mobilização do passivo é verificada pelas molas)."""
    zfs = [z_fundo_fase(segment, f) for f in fases if f['apoios']]
    if z_env is None or not zfs:
        return None
    return float(z_env) if z_env > max(zfs) + 1e-9 else None


PASSO_PE_TIRANTES = .05     # m, busca da ficha com várias linhas (item 8.47e)
AVISO_TIRANTES_SUPERIORES = ('Força nos tirantes superiores após protensão das linhas inferiores pode estar subestimada (modelo sem mola do lado contido); '
                             'verificação usa no mínimo P0.')


def _fp_exigido(segment):
    cc = segment['criteria']['cortina']
    return float(cc['gamma_ficha'] if cc.get('seguranca', 'Fp') == 'gamma_ficha' else cc['Fp'])


def _mobilizacao_atende(segment, fases, s, z, Fp):
    """Na cadeia por etapas com o pé em z, toda fase com apoios tem equilíbrio e passivo mobilizado ≤ disponível/Fp (EAB EB 14; DIN 4085)."""
    apk = [k for k, f in enumerate(fases) if f['apoios']]
    try:
        # estado-limite: o lado contido no ativo (D-180): a ficha não depende da mola de serviço
        cad = AP.analise_etapas([segmento_fase(segment, fases[k], z_pe=z) for k in range(max(apk) + 1)], s, z, dois_lados=False)
    except ValueError:
        return False
    if not cad['convergiu']:
        return False
    for k in apk:
        for ca in cad['fases'][k]['cadeias']:
            if ca['elu']['mob_pos'] > 1e-9 and float(ca['m']['lim_pos_ref'].resultante(0., z)) / ca['elu']['mob_pos'] < Fp - 1e-9:
                return False
    return True


def pe_tirantes(segment, s=None):
    """Pé exigido pelas fases com tirantes (item 8.47e): uma linha em cada fase, apoio livre; senão, a menor ficha, em passos de 5 cm, que atende à mobilização do passivo. Devolve dict(z_pe, fase, metodo) ou None."""
    fases = P.fases_trecho(segment)
    apk = [k for k, f in enumerate(fases) if f['apoios']]
    if not apk or not segment['cortina'].get('linhas_tirante'):
        return None
    s = float(segment['cortina']['s'] if s is None else s)
    Fp = _fp_exigido(segment)
    if all(len(fases[k]['apoios']) == 1 and fases[k]['apoios'][0].get('linha') for k in apk):
        melhor = None
        for k in apk:
            sg = segmento_fase(segment, fases[k])
            d = PR.caso_duplo_trecho(sg)
            for cen in (d.get('cenarios') or (None,)) if d.get('duplo') else (None,):
                pc = PR.pressoes_trecho(sg, z_max=max(4. * float(segment['cortina']['H']), 40.), agua_escavado=cen)
                # por estaca, com a largura de cálculo do passivo (item 8.6); na JUSTAPOSTA, o mesmo que por metro
                pc = LG.por_estaca(pc, LG.larguras(sg['cortina'], s, sg['criteria']['cortina'].get('passivo_3d')))
                z = TI.apoio_livre(pc, float(fases[k]['apoios'][0]['cota']), Fp)['z_pe']
                if z is not None and (melhor is None or z > melhor['z_pe']):
                    melhor = dict(z_pe=z, fase=fases[k]['nome'], metodo='apoio livre')
        # D-175, a confirmar: o maior entre o apoio livre e a mobilização do passivo na viga, para a ficha calculada não reprovar na própria verificação
        if melhor is not None and _mobilizacao_atende(segment, fases, s, melhor['z_pe'], Fp):
            return melhor
    else:
        melhor = None
    z_f = max(z_fundo_fase(segment, fases[k]) for k in apk)
    H = float(segment['cortina']['H'])
    n0 = int(math.ceil(max(z_f, melhor['z_pe'] if melhor else 0.) / PASSO_PE_TIRANTES)) + 1
    n1 = int(math.ceil((z_f + max(2. * H, 10.)) / PASSO_PE_TIRANTES))
    n1 = max(n1, n0)
    if not _mobilizacao_atende(segment, fases, s, n1 * PASSO_PE_TIRANTES, Fp):
        return melhor
    while n1 - n0 > 0:
        m = (n0 + n1) // 2
        if _mobilizacao_atende(segment, fases, s, m * PASSO_PE_TIRANTES, Fp):
            n1 = m
        else:
            n0 = m + 1
    return dict(z_pe=n1 * PASSO_PE_TIRANTES, fase=fases[apk[-1]]['nome'], metodo='mobilização do passivo')


def pe_trecho(project, i, s=None):
    """Pé do trecho como informado (sem `fases`: a ficha do trecho; com ficha imposta, a imposta)."""
    seg = copy.deepcopy(P.com_etapa_final(project['segments'][i]))    # item 8.53a: o NA e a sobrecarga da etapa final
    seg['cortina'].pop('fases', None)
    fi = FI.ficha_trecho(seg, s=s, blum_informativo=False)
    return None if fi.z_pe is None else float(fi.z_pe)


def pe_envoltoria_fases(project, i, s=None):
    """Pé da envoltória das fases SEM apoios do trecho CORTINA i (m do topo do terreno contido; o
    mesmo critério de `_analisar_fases`: o maior H_f + D necessária) e a fase que o exige:
    dict(z_pe, fase) — ou None sem `fases`, com ficha imposta (o pé já é o imposto), sem fase
    calculável ou com alguma fase sem solução de equilíbrio. `s` = espaçamento de cálculo (o real em
    `detalhamento.contexto`). Só a ficha de cada fase (sem esforços).
    Item 8.37b (D-153): com fase COM apoios, se o pé das fases sem apoios não passa do fundo de
    cálculo dela (`pe_fases_apoios`), None — a estaca vai ao pé do trecho como informado, o mesmo
    da análise."""
    seg = project['segments'][i]
    c = seg.get('cortina') or {}
    if not c.get('fases') or c.get('ficha_modo') != 'calculada':
        return None
    melhor = None
    for f in P.fases_trecho(seg):
        if f['apoios']:
            continue
        fi = FI.ficha_trecho(segmento_fase(seg, f), s=s, blum_informativo=False)
        if fi.D_necessaria is None:
            return None
        z = profundidade_fase(seg, f) + float(fi.D_necessaria)
        if melhor is None or z > melhor['z_pe']:
            melhor = dict(z_pe=z, fase=f['nome'])
    fs = P.fases_trecho(seg)
    # item 8.47e: com tirantes, o pé é o maior entre o das fases em balanço e o exigido pelos tirantes
    tir = pe_tirantes(seg, s)
    if tir is not None:
        return tir if melhor is None or tir['z_pe'] > melhor['z_pe'] else melhor
    if melhor is not None and any(f['apoios'] for f in fs) and \
            pe_fases_apoios(seg, fs, melhor['z_pe']) is None:
        return None
    return melhor


def profundidade_fase(segment, fase):
    """Profundidade da escavação da fase (m, do topo do terreno contido): `cota_escavacao` ou H."""
    ce = fase.get('cota_escavacao')
    return float(segment['cortina']['H']) if ce is None else float(ce)


def segmento_fase(segment, fase, z_pe=None):
    """Trecho DERIVADO da fase (cópia; item 8.37a, D-153):
    - escavação até a profundidade da fase: H_f = cota_escavacao e base_level + (H − H_f) — o topo do
      terreno contido, os NA (cotas) e o arrasamento ficam; ficha imposta do trecho → mesmo pé
      (D + H − H_f); `z_pe` (m do topo) impõe o pé da envoltória (ficha = z_pe − H_f);
    - coesão no ativo: 'integral' → `coesao_ativo`; 'fracao' → `coesao_ativo` com a fração (0 = zero);
      'zero' → sem c'; None → na construção, o padrão global `coesao_fases_construcao` (8.76b) e, na final, o
      `coesao_ativo` dos Critérios; repouso/intermediário → c' desprezado no
      lado contido (conservador, D-153);
    - `_fase` (chave interna, nunca gravada): nome, final, verificar_ELS, tipo_empuxo, fracao_ativo e
      gamma_f (None = o γf dos Critérios) — lidos por `pressoes.pressoes_trecho`,
      `esforcos.gamma_f_trecho` e a fissuração (ELS-W só aviso na construção, P6.4).
    A fase padrão (H, ativo, coesão e γf dos Critérios) dá um trecho com os mesmos dados de cálculo."""
    s = copy.deepcopy(segment)
    c = s['cortina']
    c.pop('fases', None)
    # item 8.53a (D-183): NA e sobrecarga da etapa, com a herança resolvida em `fases_trecho`
    ef = fase.get('_ef')
    if ef:
        c['na_contido'], c['na_escavado'] = ef['na_contido'], ef['na_escavado']
        s['soil']['q'] = ef['q']
    H, Hf = float(c['H']), profundidade_fase(segment, fase)
    if Hf != H:
        s['base_level'] = segment['base_level'] + (H - Hf)
        c['H'] = Hf
        if c.get('ficha_modo') == 'imposta' and c.get('ficha') is not None:
            c['ficha'] = c['ficha'] + (H - Hf)
    if z_pe is not None:
        c['ficha_modo'], c['ficha'] = 'imposta', float(z_pe) - Hf
    cc = s['criteria']['cortina']
    cr, fracao = fase.get('criterio_coesao'), 1.
    if cr is None and not fase.get('final') and P.FASES_COESAO_876:
        # item 8.76b (D-208): construção sem escolha → o padrão global dos Critérios (inteiro, fração 0,5 ou zero)
        cr = cc.get('coesao_fases_construcao', 'integral')
        if cr == 'fracao' and fase.get('fracao_coesao') is None:
            fase = dict(fase, fracao_coesao=P.FRACAO_COESAO_CONSTRUCAO)
    if cr == 'integral':
        cc['coesao_ativo'] = True
    elif cr == 'fracao':
        fr = float(fase.get('fracao_coesao') or 0.)
        cc['coesao_ativo'] = fr > 0
        fracao = fr if fr > 0 else 1.
    elif cr == 'zero':
        cc['coesao_ativo'] = False
    tipo = fase.get('tipo_empuxo') or 'ativo'
    if tipo != 'ativo':
        cc['coesao_ativo'] = False
    s['_fase'] = dict(nome=fase['nome'], final=bool(fase.get('final')),
                      verificar_ELS=bool(fase.get('verificar_ELS', True)), tipo_empuxo=tipo,
                      fracao_ativo=fracao, gamma_f=fase.get('gamma_f'),
                      apoios=copy.deepcopy(fase.get('apoios') or []), piso=copy.deepcopy(fase.get('_piso')))
    return s


def projeto_fase(project, i, fase, z_pe=None):
    """Projeto com o trecho i trocado pelo trecho derivado da fase (`segmento_fase`)."""
    segs = list(project['segments'])
    segs[i] = segmento_fase(segs[i], fase, z_pe)
    return dict(project, segments=segs)


def _estado_analise(an):
    return EST.pior_estado(k['estado'] for k in an['geotecnia']['checks'] + an['estrutura']['checks'])


def _entrada_fase(fase, H, an=None, pe_envoltoria=False):
    """Linha da fase no resumo (só tipos simples)."""
    ce = fase.get('cota_escavacao')
    ent = dict(nome=fase['nome'], final=bool(fase.get('final')),
               cota_escavacao=float(H if ce is None else ce), n_apoios=len(fase.get('apoios') or []),
               tipo_empuxo=fase.get('tipo_empuxo') or 'ativo',
               criterio_coesao=fase.get('criterio_coesao'),
               fracao_coesao=_f(fase.get('fracao_coesao')), verificar_ELS=bool(fase.get('verificar_ELS')),
               calculada=an is not None, pe_envoltoria=bool(pe_envoltoria), gamma_f=None,
               Mk=None, Md=None, Vk=None, Vd=None, ficha=None, D_necessaria=None, z_pe=None,
               comprimento=None, reacoes=None,
               # item 8.37d (tela): deslocamento da fase (o do resumo da análise da fase), só leitura
               delta=None, limite_delta=None, reprovadas=[], T_max=None, fs_kranz=None,
               rotulo_delta=AP.ROTULO_DESLOCAMENTO if fase.get('apoios') else ROTULO_TOPO)
    if an is None:
        ent.update(estado=NAO_VERIFICADO, gamma_f=_f(fase.get('gamma_f')),
                   mensagem=f'Não verificado: {MSG_FASE_APOIOS}.')
        return ent
    rs, fi = an['resumo'], an['base'].get('ficha')
    ent.update({k: rs.get(k) for k in ('Mk', 'Md', 'Vk', 'Vd', 'ficha', 'z_pe', 'comprimento',
                                       'gamma_f')})
    ent['D_necessaria'] = None if fi is None else _f(fi.D_necessaria)
    des = rs.get('deslocamento') or {}
    ent.update(delta=des.get('delta'), limite_delta=des.get('limite'),
               rotulo_delta=des.get('rotulo') or ent['rotulo_delta'])
    ent['estado'] = _estado_analise(an)
    # item 8.56: o quadro de cada fase
    ent['reprovadas'] = [c_['verificacao'] for c_ in an['geotecnia']['checks'] + an['estrutura']['checks'] if c_['estado'] == 'Não atende']
    ts_ = [x['T'] for x in rs.get('reacoes') or () if x.get('T') is not None and not x.get('frouxo')]
    ent['T_max'] = max(ts_) if ts_ else None
    if fase.get('apoios'):
        # item 8.37b (D-153): a ficha é a imposta (pé da envoltória ou do trecho), sem D necessária
        ent['D_necessaria'] = None
        ent['reacoes'] = rs.get('reacoes')
        ent['mensagem'] = (f'viga sobre molas com apoios, pé z = {_txt(ent["z_pe"] or 0.)} m'
                           f' — {ent["estado"]}')
        return ent
    ent['mensagem'] = ('equilíbrio-limite em balanço' +
                       (' com o pé da envoltória das fases (ficha imposta)' if pe_envoltoria else '')
                       + f' — {ent["estado"]}')
    return ent


def _arg(ents, chave):
    """Índice da fase de maior `chave` entre as calculadas (empate: a primeira); None sem valores."""
    com = [k for k, e in enumerate(ents) if e.get(chave) is not None]
    return max(com, key=lambda k: ents[k][chave]) if com else None


def _z_pe_exigido(an, H_f):
    """Pé EXIGIDO pela fase (m do topo): H_f + D necessária; None sem solução ou sem ficha."""
    fi = an['base'].get('ficha')
    if fi is None or fi.D_necessaria is None:
        return None
    return H_f + float(fi.D_necessaria)


def _quadro(fases, ents, ans, aviso_fallback, notas, k_ficha=0):
    """Quadro-resumo das fases (P2 "Memória"): fase que governa M, V e a ficha, Md, Vd, pé, estado."""
    kM, kV = _arg(ents, 'Md'), _arg(ents, 'Vd')
    nome = lambda k: None if k is None else ents[k]['nome']
    return dict(governa_M=nome(kM), governa_V=nome(kV), governa_ficha=nome(k_ficha),
                Mk=None if kM is None else ents[kM]['Mk'], Md=None if kM is None else ents[kM]['Md'],
                Vk=None if kV is None else ents[kV]['Vk'], Vd=None if kV is None else ents[kV]['Vd'],
                z_pe=None if k_ficha is None else ents[k_ficha]['z_pe'],
                ficha=None if k_ficha is None else ents[k_ficha]['ficha'],
                estado=EST.pior_estado(e['estado'] for e in ents),
                nao_verificadas=[e['nome'] for e in ents if not e['calculada']],
                aviso_fallback=aviso_fallback, notas_sequencia=list(notas))


def _nota_sequencia(segment, fase):
    """Nota obrigatória do P2.10 para a fase com apoios: escavar até a profundidade da fase só após os
    apoios ACIMA do fundo dela (o apoio no próprio fundo — piso — vem depois da escavação)."""
    prof = profundidade_fase(segment, fase)
    ap = sorted((a for a in fase.get('apoios') or () if a['cota'] < prof - 1e-9),
                key=lambda a: a['cota'])
    if not ap:
        return None
    Y = 'a execução de ' + ' e '.join(f'{AP.tipo_txt(a["tipo"])} em z = {_txt(a["cota"])} m' for a in ap)
    X = f'{_txt(prof)} m de profundidade (fase "{fase["nome"]}")'
    return NOTA_SEQUENCIA.format(X=X, Y=Y)


def _ck_nao_verificada(fase, grupo, msg=None):
    mec = bool(msg) and 'Não atende — mecanismo' in msg
    det = msg if mec else f'Não verificado: {MSG_FASE_APOIOS}' + (f' — {msg}.' if msg else '.')
    ck = dict(verificacao=f'{NOME_FASE} — fase {fase["nome"]}', estado=NAO_ATENDE if mec else NAO_VERIFICADO, valor=None,
              limite=None, detalhe=det, fonte=FONTE_FASES, memoria=[det], origem='fases',
              grupo=grupo, fase=fase['nome'])
    if grupo == 'estrutura':
        ck = dict(elemento=SC.ELEMENTO, **ck)
    return ck


def _juntar_checks(itens, grupo, multi):
    """Checks de todas as fases calculadas, com `fase`; os IDÊNTICOS em todas (mesma verificação,
    elemento, estado e detalhe — ex.: espaçamento, viga) entram uma vez, com fase None; os demais com
    o nome da fase no rótulo (se houver mais de uma fase)."""
    sig = lambda ck: (ck.get('verificacao'), ck.get('elemento'), ck['estado'], ck.get('detalhe'))
    comuns = set()
    if len(itens) > 1:
        comuns = set.intersection(*({sig(ck) for ck in an[grupo]['checks']} for _, an in itens))
    out, vistos = [], set()
    for f, an in itens:
        for ck in an[grupo]['checks']:
            s = sig(ck)
            if s in comuns:
                if s not in vistos:
                    vistos.add(s)
                    out.append(dict(ck, fase=None))
                continue
            ck2 = dict(ck, fase=f['nome'])
            if multi:
                ck2['verificacao'] = f'{ck["verificacao"]} — fase {f["nome"]}'
            out.append(ck2)
    return out


def _camadas_ate(segment, z_pe):
    """(camada, z do topo) das camadas que começam acima de z_pe."""
    z, out = 0., []
    for k in PR.camadas_trecho(segment):
        if z_pe is None or z < z_pe:
            out.append((k, z))
        z += float(k.get('thickness') or 0.)
    return out


def _analisar_fases(project, i, etapas=True):
    """Envoltória das fases do trecho (item 8.37a; ver o bloco acima). Item 8.37b: fases com apoios
    pela viga sobre molas com apoios, com o pé da envoltória das fases sem apoios ou o do trecho.
    Item 8.37c (P2.7; D-153): com `etapas`, as fases com apoios vêm da cadeia por etapas
    (`apoios.analise_etapas`: as fases na ordem da lista até a última com apoios, todas com o pé
    das fases com apoios; as sem apoios entram na cadeia como viga sobre molas sem apoios só para
    levar a deformada adiante — o ELU delas continua pelo equilíbrio-limite). Sem convergência (ou
    sem `etapas`): fallback do P2.8 com `AVISO_ETAPAS` e `AVISO_FALLBACK`."""
    seg = project['segments'][i]
    H = float(seg['cortina']['H'])
    fases = P.fases_trecho(seg)
    n = len(fases)
    Hf = [profundidade_fase(seg, f) for f in fases]
    eq = [k for k in range(n) if not fases[k]['apoios']]          # equilíbrio-limite (8.37a)
    apk = [k for k in range(n) if fases[k]['apoios']]             # viga com apoios (8.37b)
    ans = [None] * n
    for k in eq:
        ans[k] = _analisar_base(projeto_fase(project, i, fases[k]), i)
    pe_env = [False] * n
    calculada = seg['cortina'].get('ficha_modo') == 'calculada'

    # --- ficha (P2.9): a fase que exige o pé mais fundo governa; sem solução, governa a que falhou
    zs = {k: _z_pe_exigido(ans[k], Hf[k]) for k in eq}
    sem = [k for k in eq if zs[k] is None and ans[k]['base'].get('ficha') is not None
           and ans[k]['base']['ficha'].estado == NAO_ATENDE]
    com = [k for k in eq if zs[k] is not None]
    k_ficha = sem[0] if sem else (max(com, key=lambda k: zs[k]) if com else
                                  (eq[0] if eq else None))
    z_env = zs[k_ficha] if (calculada and not sem and com) else None

    # --- item 8.37b (D-153): pé das fases com apoios — o da envoltória se abaixo do fundo de cálculo
    # delas; senão o do trecho como informado (conservador)
    z_ap, pe_origem, erro_pe = None, None, None
    if apk:
        z_ap = pe_fases_apoios(seg, fases, z_env)
        pe_origem = 'envoltoria'
        if z_ap is None:
            pe_origem = 'trecho'
            try:
                z_ap = pe_trecho(project, i, s=G.geometria_trecho(project, i)['s'])
            except Exception as exc:      # noqa: BLE001 — D-105 regra 3
                z_ap, erro_pe = None, _msg(exc)
            if z_ap is None and erro_pe is None:
                erro_pe = 'pé do trecho como informado indefinido (ficha sem solução) — informe a ficha'
    # pé final da estaca: o da envoltória ou, com fase com apoios no pé do trecho (mais fundo), esse
    z_fim = z_env
    if (apk and pe_origem == 'trecho' and z_ap is not None and calculada and not sem
            and (z_env is None or z_ap > z_env + 1e-6)):
        z_fim = z_ap
        k_ficha = apk[0]
    # item 8.47e: com tirantes, a ficha calculada é a maior entre as fases em balanço e a pedida pelos tirantes
    pe_tir = None
    if apk and calculada and not sem:
        try:
            pe_tir = pe_tirantes(seg, G.geometria_trecho(project, i)['s'])
        except Exception:                 # noqa: BLE001 — D-105 regra 3
            pe_tir = None
    if pe_tir is not None:
        z_ap = pe_tir['z_pe'] if z_env is None else max(z_env, pe_tir['z_pe'])
        pe_origem = 'tirantes'
        z_fim = z_ap
        if z_env is None or pe_tir['z_pe'] > z_env + 1e-6:
            k_ficha = next(k for k in apk if fases[k]['nome'] == pe_tir['fase'])
    # as outras fases verificadas com o MESMO pé (a estaca é uma só) — ficha calculada, todas com pé
    if z_fim is not None:
        for k in com:
            if (k != k_ficha or z_fim != z_env) and zs[k] < z_fim - 1e-6:
                ans[k] = _analisar_base(projeto_fase(project, i, fases[k], z_pe=z_fim), i)
                pe_env[k] = True
    # --- item 8.37c (P2.7; D-153): análise incremental por etapas (padrão) — a fase k parte da
    # deformada e dos esforços da fase k − 1; cada apoio só reage ao acréscimo após a instalação
    cadeia, motivo_et, msg_mec = None, None, None
    if apk and z_ap is not None:
        if not etapas:
            motivo_et = 'análise independente pedida (cada fase com apoios a partir do repouso)'
        else:
            try:
                segs_et = [segmento_fase(seg, fases[k], z_pe=z_ap) for k in range(max(apk) + 1)]
                cad = AP.analise_etapas(segs_et, G.geometria_trecho(project, i)['s'], z_ap)
                if cad['convergiu']:
                    cadeia = cad
                elif cad.get('mecanismo'):
                    msg_mec = cad['mensagem']       # sem número: não cai na análise a partir do repouso
                else:
                    motivo_et = f'a cadeia por etapas não convergiu — {cad["mensagem"]}'
            except Exception as exc:      # noqa: BLE001 — D-105 regra 3: fallback, nunca exceção
                motivo_et = f'a cadeia por etapas não se aplica — {_msg(exc)}'
    msg_nc = {}
    for k in apk:
        if z_ap is None:
            msg_nc[k] = erro_pe
            continue
        if msg_mec:
            msg_nc[k] = msg_mec
            continue
        try:
            pf = projeto_fase(project, i, fases[k], z_pe=z_ap)
            if cadeia is not None:
                pf['segments'][i]['_fase']['etapa'] = AP.Etapa(cadeia['fases'][k])
            ans[k] = _analisar_base(pf, i)
        except Exception as exc:          # noqa: BLE001 — D-105 regra 3
            ans[k], msg_nc[k] = None, _msg(exc)
    calc = [k for k in range(n) if ans[k] is not None]
    if k_ficha is None and calc:
        k_ficha = calc[0]

    ents = [_entrada_fase(f, H, ans[k], pe_env[k]) for k, f in enumerate(fases)]
    # item 8.37c: modelo de cada fase e, nas fases da cadeia, os números dela (nas sem apoios só
    # informativos: a deformada levada adiante; o ELU é o do equilíbrio-limite)
    for k, f in enumerate(fases):
        ents[k]['modelo'] = (('etapas' if cadeia is not None else 'independente') if f['apoios']
                             else 'equilibrio')
        ents[k]['etapas'] = None
        if cadeia is not None and k < len(cadeia['fases']):
            cads = cadeia['fases'][k]['cadeias']
            g = max(cads, key=lambda x: x['elu']['Mk'])
            ents[k]['etapas'] = dict(anterior=g['anterior'], Mk=float(g['elu']['Mk']),
                                     z_Mmax=float(g['elu']['z_Mmax']),
                                     delta=float(max(abs(v) for v in g['sv']['y'])),
                                     y_topo=float(g['sv']['y'][0]),
                                     dy_max=float(g['sv']['dy_max']))
        if f['apoios'] and ans[k] is not None:
            ents[k]['mensagem'] = ents[k]['mensagem'].replace(
                'viga sobre molas com apoios', 'viga sobre molas com apoios'
                + (' (análise por etapas)' if cadeia is not None else ' (a partir do repouso)'), 1)

    # --- γf da fase abaixo do γf dos Critérios (revisão do 8.37a; D-153 hip. 5): nunca em silêncio
    avisos_gf = []
    for k in calc:
        if fases[k].get('gamma_f') is None:
            continue
        sf = segmento_fase(seg, fases[k])
        gc = gamma_f_criterios(sf, ans[k]['base'].get('ficha'))
        ents[k]['gamma_f_criterios'] = gc
        if fases[k]['final'] and float(fases[k]['gamma_f']) < gc - 1e-9:
            avisos_gf.append(AVISO_GAMMA_F_FINAL.format(nome=fases[k]['nome'],
                                                        gf=_txt(float(fases[k]['gamma_f'])),
                                                        gc=_txt(gc)))
        elif float(fases[k]['gamma_f']) < gc - 1e-9:
            avisos_gf.append(AVISO_GAMMA_F.format(nome=fases[k]['nome'],
                                                  gf=_txt(float(fases[k]['gamma_f'])), gc=_txt(gc)))

    # --- fallback do P2.8 (sem análise por etapas — item 8.37c) e notas do P2.10
    construcao_balanco = any(not fases[k]['final'] for k in calc if not fases[k]['apoios'])
    tem_final = any(f['final'] for f in fases)
    # item 8.37c: com a análise por etapas feita, o aviso do fallback sai (P2.8 é só fallback)
    aviso_fb = (AVISO_FALLBACK if construcao_balanco and tem_final and n > 1 and cadeia is None
                else None)
    aviso_et = None if motivo_et is None else (
        AVISO_ETAPAS if construcao_balanco else AVISO_ETAPAS_SEM_BALANCO).format(motivo=motivo_et)
    # item 8.37c (D-153): com a ordem da lista = ordem executiva, a fase cuja profundidade já foi
    # alcançada por uma fase ANTERIOR (ex.: balanço até o fundo e lajes de baixo para cima) não pede
    # os apoios antes de escavar — sem a nota (ela diria uma sequência que o projeto não segue)
    notas = [t for t in (_nota_sequencia(seg, f) for k, f in enumerate(fases) if f['apoios']
                         and not any(Hf[j] >= Hf[k] - 1e-9 for j in range(k))) if t]
    if pe_tir is not None:
        notas.append(f'Ficha com tirantes ({pe_tir["metodo"]}, fase "{pe_tir["fase"]}"): pé exigido z = {_txt(pe_tir["z_pe"])} m; adotado z = {_txt(z_ap)} m, o maior entre os tirantes e as fases em balanço (item 8.47e).')

    # --- análise "portadora" (estrutura de dados da tela/memória): a fase final se calculada; senão
    # a que governa M; sem nenhuma fase calculada, o trecho como informado (só para a geometria —
    # os checks e os números vêm só das fases)
    # item 8.37b: a portadora é uma fase em balanço sempre que houver (a memória por fase é do
    # 8.37c); só fases com apoios → a final (ou a primeira calculada)
    calc_eq = [k for k in calc if not fases[k]['apoios']]
    k_fin = next((k for k in calc_eq if fases[k]['final']), None)
    kM = _arg([e if k in calc_eq else dict(e, Md=None) for k, e in enumerate(ents)], 'Md')
    kp = k_fin if k_fin is not None else (kM if kM is not None else (calc_eq[0] if calc_eq else None))
    if kp is None and calc:
        kp = next((k for k in calc if fases[k]['final']), calc[0])
    port = ans[kp] if kp is not None else _analisar_base(project, i)
    multi = n > 1
    itens = [(fases[k], ans[k]) for k in calc]
    nv = [k for k in range(n) if ans[k] is None]
    checks_geo = _juntar_checks(itens, 'geotecnia', multi) + [
        _ck_nao_verificada(fases[k], 'geotecnia', msg_nc.get(k)) for k in nv]
    checks_est = _juntar_checks(itens, 'estrutura', multi) + [
        _ck_nao_verificada(fases[k], 'estrutura', msg_nc.get(k)) for k in nv]
    # --- item 8.38 (P7.5; D-154): cortina travada no topo — a viga de coroamento recebe a reação de
    # cálculo do apoio na altura da viga (envoltória das fases) e é dimensionada à flexão horizontal
    # entre as estacas armadas (vão = largura tributária da reação); sem apoio na viga, como antes
    carga_vg, viga_r = VG.carga_apoios_topo(seg, ents), {}
    if carga_vg is not None:
        kc = next(k for k, e in enumerate(ents) if e['nome'] == carga_vg['fase'])
        apb = ans[kc]['base'].get('apoios') or {}
        gk = ans[kc]['base'].get('geometria') or {}
        carga_vg.update(L=float(apb['largura_tributaria']),
                        n_vaos=max(int(gk.get('n_armadas') or 2) - 1, 1))
        # item 8.47g: tirante na altura da viga é carga pontual a cada s_t, não uniforme; os demais apoios seguem uniformes
        rsv = [r for r in VG.apoios_na_viga(ents[kc].get('reacoes'), carga_vg['z_arr']) if r.get('Rd_m') is not None]
        lts = seg['cortina'].get('linhas_tirante') or []
        pont = [(abs(float(r['Rd_m'])) * float(lts[r['linha'] - 1]['s_t']), float(lts[r['linha'] - 1]['s_t'])) for r in rsv if r.get('linha')]
        if pont:
            carga_vg['pontuais'] = pont
            carga_vg['q_d'] = abs(float(sum(r['Rd_m'] for r in rsv if not r.get('linha'))))
        novos = []

        def _vg():
            viga_r['r'] = VG.verificar_viga_trecho(seg, carga=carga_vg)
            return viga_r['r']['checks']
        _grupo(novos, 'viga', 'estrutura', _vg, 'Viga de coroamento', VG.FONTE_FLEX_H, VG.ELEMENTO)
        pos = next((j for j, k in enumerate(checks_est) if k.get('origem') == 'viga'), len(checks_est))
        resto = [k for k in checks_est if k.get('origem') != 'viga']
        checks_est = resto[:pos] + [dict(k, fase=None) for k in novos] + resto[pos:]
    avisos_geo = [a for _, an in itens for a in an['geotecnia']['avisos']]
    avisos_geo += ([aviso_fb] if aviso_fb else []) + ([aviso_et] if aviso_et else []) + notas
    # item 8.47d: verificações das linhas de tirantes, com a força máxima entre as fases
    if seg['cortina'].get('linhas_tirante'):
        zpe = max((e['z_pe'] for e in ents if e.get('z_pe') is not None), default=None)
        phis = [float(k['phi']) for k, z0 in _camadas_ate(seg, zpe)]
        rti = TI.verificar_trecho(seg, ents, zpe, min(phis)) if zpe is not None and phis else dict(checks=[], avisos=[])
        # item 8.47f: Kranz por linha, nas fases em que ela está
        lts_k = seg['cortina']['linhas_tirante']
        for j, lin in enumerate(lts_k):
            casos = []
            for k in apk:
                apb = (ans[k] or {}).get('base', {}).get('apoios') if ans[k] else None
                rs = [r for r in (apb or {}).get('reacoes', ()) if r.get('linha') == j + 1 and r.get('Rk_m') is not None]
                if rs and apb['elu']['convergiu']:
                    zt = TI.pe_teorico(apb['elu'], apb['z_fundo'], apb['z_pe'])
                    outras = [(r['linha'], lts_k[r['linha'] - 1], max(TI.forca_tirante(lts_k[r['linha'] - 1], r['Rk_m']), float(lts_k[r['linha'] - 1]['P0']))) for r in apb['reacoes'] if r.get('linha') and r['linha'] != j + 1 and r.get('Rk_m') is not None]
                    casos.append(dict(fase=fases[k]['nome'], T=max(TI.forca_tirante(lin, rs[0]['Rk_m']), float(lin['P0'])), z_t=zt, outras=outras, q=fases[k]['_ef']['q'], na_contido=fases[k]['_ef']['na_contido'],
                                      E_A=float(apb['pc'].ativo.resultante(0., zt)) / float(apb['largura_tributaria'])))
            ck = TI.verificar_kranz(seg, lin, j + 1, casos)
            if ck:
                rti['checks'].append(ck)
                for e_ in ents:         # item 8.56: o menor FS de Kranz de cada fase
                    fs_ = ck['por_fase'].get(e_['nome'])
                    if fs_ is not None and (e_.get('fs_kranz') is None or fs_ < e_['fs_kranz']):
                        e_['fs_kranz'] = fs_
            # item 8.47g: longarina da linha, ou a viga de coroamento se a linha está na altura dela, com as cargas pontuais
            Rds = [r['Rd_m'] for e in ents for r in e.get('reacoes') or () if r.get('linha') == j + 1 and r.get('Rd_m') is not None]
            # a linha na altura da viga carrega a própria viga, com as barras dela (`viga_coroamento._checks_carga`, cargas pontuais)
            if Rds and float(lin['z']) > VG.z_arrasamento(seg) + 1e-3:
                gm = next((ans[k]['base'].get('geometria') for k in calc if ans[k]['base'].get('geometria')), {})
                L_v = float(next((ans[k]['base']['apoios']['largura_tributaria'] for k in apk if ans[k] and ans[k]['base'].get('apoios')), float(seg['cortina']['s'])))
                rti['checks'] += TI.verificar_longarina(seg, lin, j + 1, max(abs(x) for x in Rds), L_v, max(int(gm.get('n_armadas') or 2) - 1, 1), dict(nome='Longarina', **TI.secao_longarina(lin, seg)))
        for ck in rti['checks']:
            g = ck.pop('grupo_tirante')
            (checks_est if g == 'estrutura' else checks_geo).append(dict(ck, origem='tirantes', grupo=g, fase=None))
        avisos_geo += rti['avisos']
        # item 8.56: cada fase responde pelas linhas que estão nela, com a força dela. O estado do trecho continua o da envoltória, em `rti`
        if zpe is not None and phis:
            crit_ = seg['criteria']['cortina']['tirantes']
            for e_ in ents:
                for x_ in e_.get('reacoes') or ():
                    if not x_.get('linha') or x_.get('T') is None:
                        continue
                    lin_ = lts_k[x_['linha'] - 1]
                    for c_ in TI.verificar_linha(lin_, x_['linha'], max(float(x_['T']), float(lin_['P0'])), crit_, zpe, min(phis))['checks']:
                        if c_['estado'] == 'Não atende' and c_['verificacao'] not in e_['reprovadas']:
                            e_['reprovadas'].append(c_['verificacao'])
                    if e_.get('fs_kranz') is not None and e_['fs_kranz'] < TI.fs_kranz_exigido(lin_, seg['criteria']['cortina']['talude']) - 1e-9:
                        nome_k = f"Tirante linha {x_['linha']}: estabilidade interna (Kranz)"
                        if nome_k not in e_['reprovadas']:
                            e_['reprovadas'].append(nome_k)
        # D-180: com duas ou mais linhas, a protensão das de baixo alivia as de cima além do que o GEO5 mostra
        if len(seg['cortina']['linhas_tirante']) >= 2 and not (cadeia is not None and cadeia.get('dois_lados')):
            avisos_geo.append(AVISO_TIRANTES_SUPERIORES)
    linhas_tirante = list(seg['cortina'].get('linhas_tirante') or [])
    if nv:
        # fase com apoios sem cálculo possível (8.37b): pé e comprimento provisórios
        avisos_geo.append(AVISO_PE_PROVISORIO)
    avisos_est = [a for _, an in itens for a in an['estrutura']['avisos']] + avisos_gf
    rot = lambda f: (f'fase "{f["nome"]}"' + (' (final)' if f['final'] else ' (construção)') +
                     f': escavação {_txt(profundidade_fase(seg, f))} m, empuxo {f["tipo_empuxo"]}, '
                     f'c\' {_COESAO_TXT.get(f.get("criterio_coesao"), "dos Critérios")}'
                     + (f' {_txt(f["fracao_coesao"])}' if f.get('criterio_coesao') == 'fracao' else '')
                     + (f', γf {_txt(f["gamma_f"])}' if f.get('gamma_f') is not None
                        else ', γf dos Critérios')
                     + (f', {len(f["apoios"])} apoio(s) — viga sobre molas com apoios'
                        if f['apoios'] else '')
                     # item 8.53a: NA e sobrecarga da etapa
                     + (f', q {_txt(_U.vt(f["_ef"]["q"] or 0., "pressao"), _U.ct(2))} {_U.ut("pressao")}' if f.get('q') is not None else '')
                     + (f', NA contido na cota {_txt(f["_ef"]["na_contido"])}' if f.get('na_contido') is not None else '')
                     + (f', NA escavado na cota {_txt(f["_ef"]["na_escavado"])}' if f.get('na_escavado') is not None else ''))
    hip_fases = [('Situações de projeto (MELHORIAS_CORTINAS P2): '
                  + '; '.join(rot(f) for f in fases) + '. Envoltória: armadura pelos maiores Md e Vd '
                  'das fases calculadas; ficha = a mais funda exigida, as outras fases verificadas com '
                  'o mesmo pé.')]
    if cadeia is not None and cadeia.get('dois_lados'):
        hip_fases.append("Linhas de tirantes: esforços e forças pelas molas dos dois lados a partir do repouso, K0 = 1 − sen φ', entre ativo e passivo, guardando a deformação plástica entre as etapas. Ficha e mobilização do passivo em estado-limite, com o lado contido no ativo.")
    if apk and z_ap is not None:
        hip_fases.append(
            f'Fases com apoios (item 8.37b; D-153): estaca até o pé z = {_txt(z_ap)} m — '
            + ('o da envoltória das fases sem apoios (abaixo do fundo de cálculo das fases com '
               'apoios)' if pe_origem == 'envoltoria' else
               'o pé do trecho como informado (hipótese conservadora: sem fase em balanço calculada, '
               'ou o pé da envoltória das fases em balanço não passa do fundo de cálculo das fases '
               'com apoios)')
            + '; a ficha NÃO é recalculada por equilíbrio-limite com apoios — a mobilização do '
              'passivo é verificada pelas molas (E_p,disp/E_p,mob ≥ Fp).')
    if cadeia is not None:
        hip_fases.append(
            'Análise incremental por etapas (MELHORIAS_CORTINAS P2.7): as fases na ordem da lista, até a '
            'última com apoios, com o mesmo pé; a fase k parte da deformada e dos esforços da fase k − 1; '
            'o apoio que entra na fase k só reage ao deslocamento posterior à sua instalação (laje '
            'rígida: y = y_inst; estronca/tirante: R = P0 + K·(y − y_inst), pré-carga travada na '
            'instalação); cada fase resolvida com a carga TOTAL e as molas do solo pelo deslocamento '
            'total — igual à soma dos incrementos com molas lineares; com o patamar, o limite do '
            'passivo vale no deslocamento total (Ou, 2006, cap. 7). Fases sem apoios: na cadeia, viga '
            'sobre molas sem apoios só para levar a deformada adiante; o ELU e a ficha delas continuam '
            'pelo equilíbrio-limite. Envoltória com os esforços acumulados.')
    hip_cad = (list(HIPOTESES_ETAPAS[1:] if cadeia.get('dois_lados') else HIPOTESES_ETAPAS) if cadeia is not None else
               ([HIPOTESE_APOIOS_BILATERAIS] if apk else []))
    hip_fases += hip_cad
    quadro = _quadro(fases, ents, ans, aviso_fb, notas, k_ficha)
    quadro.update(etapas=cadeia is not None, motivo_etapas=motivo_et, hipoteses=hip_cad)
    nota = nota_fases(quadro, None if kp is None else fases[kp]['nome'])
    hip_fases.insert(0, nota)
    hip_geo = list(dict.fromkeys(hip_fases + [h for _, an in itens for h in an['geotecnia']['hipoteses']]))
    hip_est = list(dict.fromkeys([h for _, an in itens for h in an['estrutura']['hipoteses']]))
    if viga_r.get('r') is not None:       # item 8.38 (P7.5): a viga deixa de ser "sem carga"
        hip_est = [h for h in hip_est if h != VG.AVISO_SEM_CARGA] + list(viga_r['r']['avisos'][:1])
    geo = dict(port['geotecnia'], checks=checks_geo,
               estado=EST.pior_estado(k['estado'] for k in checks_geo),
               avisos=list(dict.fromkeys(avisos_geo)), hipoteses=hip_geo,
               fora_status=[a for _, an in itens for a in an['geotecnia'].get('fora_status') or ()])
    est = dict(port['estrutura'], checks=checks_est,
               estado=EST.pior_estado(k['estado'] for k in checks_est),
               avisos=list(dict.fromkeys(avisos_est)), hipoteses=hip_est,
               fora_status=[a for _, an in itens for a in an['estrutura'].get('fora_status') or ()])
    if viga_r.get('r') is not None:       # item 8.38: memória e tela leem a viga carregada
        est['elementos'] = dict(est.get('elementos') or {}, viga=viga_r['r'])
    rs = dict(port['resumo'])
    if not calc:
        rs.update(Mk=None, Md=None, Vk=None, Vd=None, ficha=None, z_pe=None, comprimento=None,
                  diagramas=dict(pressoes=None, esforcos=None, deslocada=None), deslocamento=None)
    else:
        rs.update(Mk=quadro['Mk'], Md=quadro['Md'], Vk=quadro['Vk'], Vd=quadro['Vd'])
        # a ficha mostrada é medida do fundo final, H do trecho, não do fundo da fase portadora
        zpes = [e['z_pe'] for e in ents if e.get('z_pe') is not None]
        if zpes and kp is not None and abs(Hf[kp] - H) > 1e-9:
            rs.update(ficha=max(zpes) - H, z_pe=max(zpes))
    # H da fase portadora fica em `H` (é o dos diagramas); o do trecho em `H_trecho`
    rs.update(fases=ents, quadro_fases=quadro, estado_fases=quadro['estado'], H_trecho=H,
              fase_portadora=None if kp is None else fases[kp]['nome'], nota_fases=nota,
              # item 8.37b: reações dos apoios por fase (viga de coroamento, item 8.38)
              reacoes_fases=[dict(fase=e['nome'], reacoes=e['reacoes']) for e in ents
                             if e.get('reacoes')],
              # item 8.38 (P7.5; D-154): carga e esforços da viga de coroamento travada (None = sem
              # apoio na viga: só verificações construtivas)
              viga_carga=None if viga_r.get('r') is None else dict(viga_r['r']['carga']))
    return dict(geotecnia=geo, estrutura=est, base=port['base'], resumo=rs, linhas_tirante=linhas_tirante,
                fases=[dict(fase=f, analise=ans[k]) for k, f in enumerate(fases)])


def _f(v):
    return None if v is None else float(v)


# item 8.22: nº máximo de pontos da deslocada (Winkler, até 3 000 nós do MDF) guardados no resumo
PONTOS_DESLOCADA = 160


def _pts(pontos):
    """[(z, v)] → [[z, v]] de floats (serializável)."""
    return [[float(z), float(v)] for z, v in pontos]


def _diagrama_pressoes(base):
    """Pressões por estaca armada (kN/m por estaca, as da ficha — item 8.6) do cenário de água que
    governa a ficha (D-108), de 0 ao pé desenhado: ativo (σa·b), água líquida (u_c − u_e), passivo
    reduzido do lado escavado (−σp/Fp, Fp do equilíbrio de projeto; no modo γ, Fp = 1) e a pressão
    líquida FINAL do equilíbrio adotado (`Equilibrio.liquida`, com a inversão abaixo do ponto de
    rotação; Blum: p_sup até z0 e a contraforça C concentrada em z0). Só leitura dos diagramas já
    calculados por `pressoes`/`largura`/`ficha` — nenhuma fórmula nova."""
    from estructo.fundacoes.cortinas.motor.cortina import largura as LG
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    fi = base['ficha']
    eq = fi.eq
    z_pe = fi.z_pe if fi.z_pe is not None else eq.z_pe
    seg = base['seg']
    cc = seg['criteria']['cortina']
    H = seg['cortina']['H']
    z_f = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                                cc['sobreescavacao_max'])
    z_fim = max(z_pe, eq.z_pe, z_f + .1)
    # EC7 DA1-C2 (D-164): pressões do mesmo equilíbrio da ficha, nos parâmetros de cálculo
    calc = getattr(fi, 'parametros_calculo', False)
    pc = PR.pressoes_trecho(FI._segmento_ec7(seg) if calc else seg, z_max=z_fim, agua_escavado=fi.agua_escavado)
    if fi.largura is not None:
        pc = LG.por_estaca(pc, fi.largura)
    blum = isinstance(eq, FI.EquilibrioBlum)
    return dict(unidade=pc.unidade_forca, Fp=float(eq.Fp), z_fundo=float(pc.z_fundo),
                z0=float(eq.z0), z_pe=float(z_pe), z_pe_eq=float(eq.z_pe),
                ativo=_pts(pc.ativo.pontos()),
                agua=_pts((pc.u_contido - pc.u_escavado).pontos()),
                passivo=_pts((pc.passivo_reduzido(eq.Fp) * -1.).pontos()),
                liquida=_pts(eq.liquida.pontos()),
                contraforca=float(eq.C) if blum else None,
                metodo=fi.metodo_adotado, agua_escavado=fi.agua_escavado,
                ec7=cc['seguranca'] == P.SEGURANCA_EC7, parametros_calculo=calc,
                esforcos_caracteristicos=getattr(fi, 'base_caracteristica', None) is not None)


def _diagrama_pressoes_apoios(ap):
    """Pressões da fase com apoios (item 8.37b), por estaca, no formato de `_diagrama_pressoes`:
    empuxo da fase (lado contido), água líquida, patamar das molas para a escavação (−(σp,e − σ0,e),
    como "passivo") e a carga aplicada à viga (o "líquido": empuxo acima do fundo + água + a
    diferença das pressões iniciais abaixo — D-153). Só leitura."""
    pc, L, zf = ap['pc'], ap['z_pe'], ap['z_fundo']
    return dict(unidade=pc.unidade_forca, Fp=1., z_fundo=float(zf), z0=float(zf), z_pe=float(L),
                z_pe_eq=float(L), ativo=_pts(DS._janela(pc.ativo, 0., L).pontos()),
                agua=_pts(DS._janela(pc.u_contido - pc.u_escavado, 0., L).pontos()),
                passivo=_pts((ap['lim_pos'] * -1.).pontos()),
                liquida=_pts(ap['carga'].pontos()), contraforca=None, metodo='viga_apoios',
                agua_escavado=pc.agua_escavado)


def _diagrama_esforcos(esf):
    """M(z) do caso que governa Mk e V(z) do caso que governa Vk, por estaca armada (item 8.7,
    `EsforcosCortina.estaca`), valores CARACTERÍSTICOS; Mmáx/Vmáx com sinal e profundidade."""
    e = esf.estaca
    cM, cV = esf.caso(esf.caso_M), esf.caso(esf.caso_V)
    return dict(z=[float(z) for z in e['z']], M=[float(m) for m in e['M']],
                z_V=[float(z) for z in e['z_caso_V']], V=[float(v) for v in e['V_caso_V']],
                # item 8.34 (D-146): na opção C os casos são de cálculo; e['Mmax'] já vem ÷ γf
                Mmax=float(e.get('Mmax', cM.Mmax)), z_Mmax=float(cM.z_Mmax),
                Vmax=float(e.get('Vmax', cV.Vmax)),
                z_Vmax=float(cV.z_Vmax), caso_M=cM.descricao, caso_V=cV.descricao,
                gamma_f=float(esf.gamma_f))


def _diagrama_deslocada(des):
    """Deslocada da viga sobre apoio elástico (método (b), Winkler; item 8.17), no máximo
    PONTOS_DESLOCADA pontos da malha do MDF (sempre o topo e o pé), e os números do método (a)."""
    mb = des.get('metodo_b') or {}
    v = mb.get('analise') or {}
    z, y = v.get('z') or [], v.get('y') or []
    if v.get('convergiu') and z:
        passo = max(1, -(-len(z) // PONTOS_DESLOCADA))
        idx = list(range(0, len(z), passo))
        if idx[-1] != len(z) - 1:
            idx.append(len(z) - 1)
        z, y = [float(z[k]) for k in idx], [float(y[k]) for k in idx]
    else:
        z, y = [], []
    ma = des.get('metodo_a') or {}
    return dict(z=z, y=y, delta_b=_f(mb.get('delta')), delta_a=_f(ma.get('delta')),
                z0_a=_f(ma.get('z0')), z_fundo=_f(mb.get('z_fundo')))


def _etapa_resumo(out, dia, chave, fn):
    try:
        dia[chave] = fn()
    except Exception as exc:          # noqa: BLE001 — o resumo da tela nunca quebra (D-105 regra 3)
        dia[chave] = None
        out['erros'][f'diagrama_{chave}'] = _msg(exc)


def resumo(base, geo=None, est=None):
    """Números principais do trecho, só com tipos simples (serializável — a tela guarda em cache):
    s real e informado, nº de estacas, ficha (método adotado, D, comprimento, pé), Mk/Md/Vk/Vd por
    estaca. None onde a etapa falhou.

    Item 8.22 (com `geo`/`est` de `verificar_cortina`/`dimensionar_cortina`, como em
    `analisar_cortina`): tipo, D, H, z do fundo de cálculo e do ponto de rotação, armadura da estaca
    (n × Ø, As, MRd da flexão), deslocamento do topo (δ adotado, limite, aviso, δ_a, δ_b) e
    `diagramas` (pressões, esforços e deslocada por profundidade — `_diagrama_*`), só leitura dos
    resultados já calculados (as funções dos itens 8.3–8.17)."""
    g, fi, esf = base.get('geometria'), base.get('ficha'), base.get('esforcos')
    c = base['seg']['cortina']
    out = dict(s=_f(base.get('s')), s_informado=_f(c['s']),
               n_estacas=None, n_armadas=None, metodo_ficha=None, regra_ficha=None, ficha=None,
               ficha_blum_informativo=None,
               comprimento=None,
               z_pe=None, estado_ficha=None, Mk=None, Md=None, Vk=None, Vd=None,
               erros=dict(base['erros']))
    if g:
        out.update(n_estacas=int(g['n']), n_armadas=int(g['n_armadas']))
    if fi is not None:
        # regra_ficha = escolha dos Critérios ('maior'/'completo'/'blum', D-65; item 8.22a, ajuda
        # do indicador da tela); metodo_ficha = o método que governou
        # item 8.29 (D-138): na regra 'completo', a ficha de Blum só informativa (não governa)
        bi = getattr(fi, 'blum_informativo', None)
        out['ficha_blum_informativo'] = None if bi is None else _f(bi.D_necessaria)
        out.update(metodo_ficha=fi.metodo_adotado, regra_ficha=getattr(fi, 'metodo', None),
                   ficha=_f(fi.D_adotada),
                   comprimento=_f(fi.comprimento), z_pe=_f(fi.z_pe), estado_ficha=fi.estado)
    if esf is not None and esf.estaca is not None:
        out.update({k: _f(esf.estaca[k]) for k in ('Mk', 'Md', 'Vk', 'Vd')})
    if geo is None and est is None:
        return out
    # ---- item 8.22: KPIs e diagramas de Resultados
    a = c['armadura']
    fl = ((est or {}).get('elementos') or {}).get('estaca', {}).get('flexao') or {}
    out.update(tipo=c['tipo'], D=_f(c['D']), H=_f(c['H']), gamma_f=_f(getattr(esf, 'gamma_f', None)),
               z_Mmax=_f(getattr(esf, 'z_Mmax', None)), z_Vmax=_f(getattr(esf, 'z_Vmax', None)),
               z0=_f(fi.z0) if fi is not None and fi.eq is not None else None,
               armadura=dict(n=int(a['n']), diameter=_f(a['diameter']), As=_f(fl.get('As')),
                             MRd=_f(fl.get('MRd')), espiral_diameter=_f(a['espiral']['diameter']),
                             espiral_passo=_f(a['espiral']['passo'])))
    ap = base.get('apoios')
    if (base['seg'].get('_fase') or {}).get('apoios'):
        # item 8.37b (D-153): fase com apoios — ficha imposta, sem ponto de rotação
        out.update(metodo_ficha='viga_apoios', ficha_blum_informativo=None, z0=None,
                   estado_ficha=(ap or {}).get('passivo', {}).get('estado', NAO_VERIFICADO),
                   reacoes=None if ap is None else [dict(r) for r in ap['reacoes']])
    des = (geo or {}).get('deslocamento')
    out['deslocamento'] = None if des is None else dict(
        delta=_f(des.get('delta')), limite=_f(des.get('limite')), aviso=bool(des.get('aviso')),
        delta_a=_f((des.get('metodo_a') or {}).get('delta')),
        delta_b=_f((des.get('metodo_b') or {}).get('delta')), estado=des.get('estado'),
        # item 8.35 (P5; D-147): status com 3× o limite, decisão "não governa" e divergência (a)×(b)
        nao_governa=bool(des.get('nao_governa')), divergem=bool(des.get('divergem')),
        limite_nao_atende=_f(None if des.get('limite') is None else
                             DS.FATOR_NAO_ATENDE * des['limite']),
        # item 8.37b (revisão 2; D-153): o resumo diz de qual modelo vem δ — a tela não decide
        modelo='viga_apoios' if ap is not None else 'balanco',
        rotulo=AP.ROTULO_DESLOCAMENTO if ap is not None else ROTULO_TOPO)
    dia = dict(pressoes=None, esforcos=None, deslocada=None)
    out['diagramas'] = dia
    out['interfaces'] = PR.interfaces_camadas(base['seg'], None if fi is None or fi.eq is None else (fi.z_pe if fi.z_pe is not None else fi.eq.z_pe))   # item 8.42
    if ap is not None:
        _etapa_resumo(out, dia, 'pressoes', lambda: _diagrama_pressoes_apoios(ap))
    elif fi is not None and fi.eq is not None:
        _etapa_resumo(out, dia, 'pressoes', lambda: _diagrama_pressoes(base))
    if esf is not None and esf.estaca is not None:
        _etapa_resumo(out, dia, 'esforcos', lambda: _diagrama_esforcos(esf))
    if des is not None and des.get('metodo_b') is not None:
        _etapa_resumo(out, dia, 'deslocada', lambda: _diagrama_deslocada(des))
    # item 8.37g (D-156): conferência da ficha na forma do cálculo manual (só leitura)
    _etapa_resumo(out, out, 'conferencia', lambda: CF.conferencia(base))
    return out
