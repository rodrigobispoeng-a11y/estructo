"""Trava de coerência das fendas de tração (item 8.32, P1.5 da especificação
`docs/MELHORIAS_CORTINAS.md`; D-144). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa.

Com c' no empuxo ativo, a hipótese de fenda (água até `z_fenda_max`, MEFP) pode deixar o solo
coesivo MAIS desfavorável que o mesmo solo sem coesão — no T1 da especificação, com a fenda cheia
até z_c = 9,53 m, Mk = 532 kN·m contra 244 kN·m com c' = 0 no ativo e sem água na fenda. A trava
calcula também esse caso de referência (c' = 0 no ativo, sem água na fenda; o resto dos critérios
igual, inclusive o c' do passivo) e, se Mk(adotado) > Mk(referência), emite o aviso
`AVISO_TRAVA`. O aviso não reprova (D-106): não muda o estado de nenhum check.

Só COMPÕE `ficha.ficha_trecho` e `esforcos.esforcos_trecho` (Das, 7ª ed., cap. 9; Bowles, 5ª ed.,
cap. 13 — fórmulas citadas nesses módulos); nenhuma fórmula nova.
"""
import copy

from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI

AVISO_TRAVA = "hipótese de fenda governa acima do caso sem coesão — rever z_fenda_max"
CASO_REFERENCIA = "c' = 0 no ativo, sem água na fenda"


def coesao_no_ativo(segment):
    """O c' entra no ativo só com `coesao_ativo` e alguma camada com c' > 0 (`pressoes.pressoes`; Rankine ou Coulomb, item 8.46d)."""
    cc = segment['criteria']['cortina']
    if not cc.get('coesao_ativo'):
        return False
    so = segment['soil']
    camadas = so.get('layers') or [so]
    return any((k.get('c') or 0.) > 0 for k in camadas)


def segmento_referencia(segment):
    """Cópia do trecho com c' = 0 no ativo (`coesao_ativo` False) e sem água na fenda."""
    seg = copy.deepcopy(segment)
    seg['criteria']['cortina'].update(coesao_ativo=False, z_fenda_max='sem_agua')
    return seg


def _num(x, attr):
    return None if x is None else getattr(x, attr, None)


def trava_fenda(segment, s=None, ficha=None, esforcos=None):
    """Trava do P1.5. `ficha`/`esforcos` = os do trecho (calculados se None); `s` = espaçamento real.
    None se o c' não entra no ativo (a trava não se aplica). Senão dict(D, Mk — hipótese adotada;
    D_ref, Mk_ref — caso de referência; aviso (bool); texto (o aviso com os números, ou None);
    caso_ref). Mk por estaca armada (kN·m), característico, como `EsforcosCortina.Mk`."""
    if not coesao_no_ativo(segment):
        return None
    if ficha is None:
        ficha = FI.ficha_trecho(segment, s=s)
    if esforcos is None:
        esforcos = ES.esforcos_trecho(segment, ficha=ficha)
    ref = segmento_referencia(segment)
    fi0 = FI.ficha_trecho(ref, s=s, blum_informativo=False)
    es0 = ES.esforcos_trecho(ref, ficha=fi0)
    Mk, Mk0 = _num(esforcos, 'Mk'), _num(es0, 'Mk')
    aviso = Mk is not None and Mk0 is not None and Mk > Mk0 * (1 + 1e-9)
    txt = None
    if aviso:
        n = lambda v: f"{_U.vt(v, 'momento'):.{_U.ct(1)}f}".replace('.', ',')
        txt = (f"Trava de coerência das fendas: {AVISO_TRAVA} (Mk = {n(Mk)} {_U.ut('momento')} por estaca com a "
               f"hipótese adotada; {n(Mk0)} {_U.ut('momento')} com {CASO_REFERENCIA}). O aviso não reprova.")
    return dict(D=_num(ficha, 'D_adotada'), Mk=Mk, D_ref=_num(fi0, 'D_adotada'), Mk_ref=Mk0,
                aviso=bool(aviso), texto=txt, caso_ref=CASO_REFERENCIA)
