"""«Mover ponta» e «Mover ponta com traspasse» no editor de armaduras (pedido do Eng. Rodrigo, 24/11/2026 22h50). Sem Qt.

- Mover ponta: como arrastar o grip da ponta do trecho reto (estica ou encurta no alinhamento e encaixa no cobrimento
  da borda perto, `comandos_documento._encaixe_no_cobrimento`), sem traspasse.
- Mover ponta com traspasse: a ponta vai ao ponto clicado (projetado no alinhamento da barra) e passa dele o
  comprimento de traspasse ℓ0t, sem encaixe no cobrimento.

ℓ0t (NBR 6118:2023, 9.5.2.2.1) = α0t·ℓb,nec ≥ máx(0,3·α0t·ℓb; 15φ; 200 mm), de 5 em 5 cm para cima, com ℓb e ℓb,nec
de 9.4.2.4 e 9.4.2.5 (As,calc/As,ef = 1, α = 1): `pilares.armacao.traspasse_tracao_cm` com a região da barra e sem o
mínimo de n·φ da tabela do escritório (que é dos pilares, D-422).
HIPÓTESES CONSERVADORAS (D-574): α0t = 2,0 (tabela 9.4, todas as barras emendadas na mesma seção); a região de
aderência (9.3.1) é boa só onde o documento a mostra: barra do pilar (vertical) ou, na elevação da viga, pela posição
da barra (`vigas.armacao.boa_aderencia`); nos outros detalhes, má aderência; sem fck do elemento, 20 MPa (o menor fck
do concreto armado, 8.2.1), que dá o maior ℓ0t.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho import comandos_documento as cd

ALFA_0T_EDITOR = 2.0        # tabela 9.4, todas na mesma seção: decidido pelo Eng. Rodrigo em 24/11/2026 (D-574 a)
FCK_SEM_ELEMENTO = 20.0     # MPa: 8.2.1, o menor fck do concreto armado (maior ℓ0t), quando o elemento não diz o dele
SENO_45 = math.sin(math.radians(45.0))


@dataclass(frozen=True)
class Traspasse:
    comprimento: float      # m
    boa_aderencia: bool
    motivo: str             # de onde saiu a região de aderência
    fck: float              # MPa
    bitola: float           # mm

    def texto(self) -> str:
        regiao = "boa" if self.boa_aderencia else "má"
        return (f"traspasse {self.comprimento * 100:.0f} cm (ø {self.bitola:g}".replace(".", ",")
                + f", fck {self.fck:g} MPa, {regiao} aderência: {self.motivo})".replace(".", ",")
                .replace("9,3,1", "9.3.1"))


def aco_da_ancoragem(aco_ferro: str) -> str:
    """«50A» → «CA-50», «60B» → «CA-60» (as chaves de `concreto.ancoragem.FYK`); outro → «CA-50»."""
    digitos = "".join(c for c in str(aco_ferro) if c.isdigit())[:2]
    return {"25": "CA-25", "50": "CA-50", "60": "CA-60"}.get(digitos, "CA-50")


def ponta_do_corpo(ferro, ponto) -> int:
    """O índice do vértice da ponta do trecho reto mais longo (o corpo) mais perto de `ponto`."""
    pts = [tuple(map(float, q)) for q in ferro.pontos]
    if ferro.fechada or len(pts) < 2:
        raise cd.ComandoRecusado("o ferro precisa de uma ponta (estribo fechado não tem)")
    i = cd._trecho_mais_longo(pts)
    return i if math.dist(pts[i], ponto) <= math.dist(pts[i + 1], ponto) else i + 1


def regiao_de_aderencia(doc, ferro) -> tuple[bool, str]:
    """(boa, motivo) da 9.3.1 para a barra no detalhe; má quando o detalhe não mostra a posição (conservadora)."""
    from estructo.desenho.ferramentas_ferro import categoria_do_ferro
    from estructo.vigas.armacao import boa_aderencia
    corpo = cd._corpo(ferro)
    if corpo is None:
        return False, "barra sem trecho, hipótese conservadora"
    a, b, u = corpo
    if doc.tipo == "armadura_pilar" and abs(u[1]) >= SENO_45 - 1e-9:
        return True, "barra vertical do pilar, 9.3.1 a"
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    topo = ap.get("elevacao_topo")
    if doc.tipo == "armadura_viga" and topo is not None and abs(u[1]) < SENO_45:
        h = float(topo) * 100.0                                         # cm: a elevação é desenhada em metros
        c = cd.cobrimento_do_documento(doc) * 100.0
        y_meio = (a[1] + b[1]) / 2.0 * 100.0
        if 0.0 <= y_meio <= h:                                          # barra dentro da elevação (pele)
            y = y_meio
        else:                                                           # filas de ferros acima e abaixo da viga
            y = h - c if categoria_do_ferro(doc, ferro).endswith("negativo") else c
        boa = boa_aderencia(y, h)
        return boa, f"viga h = {h:.0f} cm, barra a {y:.0f} cm da face de baixo, 9.3.1 b"
    return False, "região não identificada no detalhe, hipótese conservadora"


def fck_do_documento(doc, fck=None) -> float:
    if fck is not None and float(fck) > 0:
        return float(fck)
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    for v in (ap.get("fck"), (ap.get("dados") or {}).get("fck") if isinstance(ap.get("dados"), dict) else None):
        try:
            if v is not None and float(v) > 0:
                return float(v)
        except (TypeError, ValueError):
            pass
    return FCK_SEM_ELEMENTO


def traspasse_do_ferro(doc, ferro, fck=None) -> Traspasse:
    from estructo.pilares.armacao import traspasse_tracao_cm
    boa, motivo = regiao_de_aderencia(doc, ferro)
    f = fck_do_documento(doc, fck)
    cm = traspasse_tracao_cm(f, float(ferro.bitola), aco_da_ancoragem(ferro.aco), n_phi=0, alfa_0t=ALFA_0T_EDITOR,
                             boa_aderencia=boa)
    return Traspasse(cm / 100.0, boa, motivo, f, float(ferro.bitola))


def mover_ponta(doc, ident: str, ponto_da_ponta, destino) -> cd.DiferencaDocumento:
    """«Mover ponta»: como o grip da ponta do corpo mais perto de `ponto_da_ponta` (com o encaixe no cobrimento)."""
    o = _ferro(doc, ident)
    k = ponta_do_corpo(o.ferro, ponto_da_ponta)
    return cd.mover_vertice(doc, ident, k, destino, alinhado=True)


def mover_ponta_por(doc, ident: str, ponto_da_ponta, delta_m: float) -> cd.DiferencaDocumento:
    """«Altera ponta» do TQS V26 (VIFAP, «Valor a esticar/encurtar (cm) ou pto final»): a ponta do corpo mais perto de
    `ponto_da_ponta` anda `delta_m` no alinhamento, para fora da barra (positivo estica, negativo encurta), sem encaixe
    no cobrimento (o valor é exato, como no TQS: −20 leva C 670 a 650)."""
    o = _ferro(doc, ident)
    k = ponta_do_corpo(o.ferro, ponto_da_ponta)
    alvo = ponta_com_traspasse(o.ferro, k, tuple(map(float, o.ferro.pontos[k])), float(delta_m))
    return cd.mover_vertice(doc, ident, k, alvo, alinhado=True, cobrimento=False)


def _para_fora(ferro, k: int) -> tuple[float, float]:
    """Direção unitária do alinhamento do corpo, da barra para fora pela ponta `k`."""
    _a, _b, u = cd._corpo(ferro)
    i = cd._trecho_mais_longo([tuple(map(float, q)) for q in ferro.pontos])
    return u if k == i + 1 else (-u[0], -u[1])


def ponta_com_traspasse(ferro, k: int, destino, traspasse_m: float) -> tuple[float, float]:
    """O ponto da ponta `k`: `destino` projetado no alinhamento do corpo mais `traspasse_m` para fora da barra."""
    pts = [tuple(map(float, q)) for q in ferro.pontos]
    fora = _para_fora(ferro, k)
    t = (destino[0] - pts[k][0]) * fora[0] + (destino[1] - pts[k][1]) * fora[1] + traspasse_m
    return (pts[k][0] + fora[0] * t, pts[k][1] + fora[1] * t)


def mover_ferro_por(doc, ident: str, ponto_da_ponta, delta_m: float) -> cd.DiferencaDocumento:
    """«Mover» ferro do TQS V26 (VIFM, «Selec. o ferro (extrem.)» e «Valor a mover (cm) ou ponto», 28/11/2026): o
    ferro inteiro anda `delta_m` no alinhamento do corpo, no sentido da extremidade escolhida (positivo para fora dela,
    negativo para dentro); a forma e o comprimento não mudam."""
    o = _ferro(doc, ident)
    if cd._corpo(o.ferro) is None:
        raise cd.ComandoRecusado("o ferro não tem trecho reto para dar a direção")
    fx, fy = _para_fora(o.ferro, ponta_do_corpo(o.ferro, ponto_da_ponta))
    return cd.mover(doc, [ident], fx * float(delta_m), fy * float(delta_m))


def mover_ferro_ate(doc, ident: str, ponto_da_ponta, destino) -> cd.DiferencaDocumento:
    """O mesmo «Mover» com o ponto: a extremidade escolhida vai à projeção de `destino` no alinhamento do corpo."""
    o = _ferro(doc, ident)
    if cd._corpo(o.ferro) is None:
        raise cd.ComandoRecusado("o ferro não tem trecho reto para dar a direção")
    k = ponta_do_corpo(o.ferro, ponto_da_ponta)
    p = tuple(map(float, o.ferro.pontos[k]))
    fx, fy = _para_fora(o.ferro, k)
    t = (destino[0] - p[0]) * fx + (destino[1] - p[1]) * fy
    return cd.mover(doc, [ident], fx * t, fy * t)


def mover_ponta_com_traspasse(doc, ident: str, ponto_da_ponta, destino, fck=None):
    """«Mover ponta com traspasse»: (diferença, `Traspasse`)."""
    o = _ferro(doc, ident)
    k = ponta_do_corpo(o.ferro, ponto_da_ponta)
    tr = traspasse_do_ferro(doc, o.ferro, fck)
    alvo = ponta_com_traspasse(o.ferro, k, destino, tr.comprimento)
    dif = cd.mover_vertice(doc, ident, k, alvo, alinhado=True, cobrimento=False)
    return dif, tr


def _ferro(doc, ident: str):
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None or o.ferro is None:
        raise cd.ComandoRecusado("escolha um ferro")
    return o


def ponta_mais_perto(ferro, ponto) -> str:
    """"inicio" ou "fim": a extremidade da barra mais perto do ponto clicado."""
    pts = [tuple(map(float, q)) for q in ferro.pontos]
    return "inicio" if math.dist(pts[0], ponto) <= math.dist(pts[-1], ponto) else "fim"


def dobra_na_ponta(ferro, ponta: str) -> float:
    """A medida (cm) da dobra da extremidade, 0 sem dobra (o valor entre colchetes do pedido do TQS)."""
    from estructo.desenho import forma_ferro as ff
    ts = ff.trechos(ferro)
    k = ts[0].indice if ponta == "inicio" else ts[-1].indice
    return next((t.medida_cm for t in ts if t.indice == k), 0.0) if k in cd.dobras_do_ferro(ferro) else 0.0


def _angulo_para_dentro(doc, ferro, ponta: str) -> float:
    """Direção (graus) da dobra nova, perpendicular à barra e para dentro da peça: o negativo dobra para baixo, o
    positivo para cima (como o TQS faz nas vigas); fora da viga, para a esquerda do sentido da ponta."""
    from estructo.desenho import forma_ferro as ff
    from estructo.desenho.ferramentas_ferro import categoria_do_ferro
    u = ff.direcao_da_ponta(ferro, ponta)
    cands = ((-u[1], u[0]), (u[1], -u[0]))
    cat = categoria_do_ferro(doc, ferro)
    if cat == "negativo":
        d = min(cands, key=lambda c: c[1])
    elif cat == "positivo":
        d = max(cands, key=lambda c: c[1])
    else:
        d = cands[0]
    return math.degrees(math.atan2(d[1], d[0]))


def alterar_dobra(doc, ident: str, ponto_da_ponta, medida_cm: float, dupla_cm: float = 0.0) -> cd.DiferencaDocumento:
    """«Altera dobra» do TQS V26 (VIFAD: «Dobra Direita ? [28]», depois «Dobra dupla ? [0]»): a dobra da extremidade
    clicada passa a `medida_cm` (pela face externa); sem dobra, nasce uma perpendicular, para dentro da peça. A
    dobra dupla (> 0) volta paralela à barra a partir da ponta da dobra."""
    o = _ferro(doc, ident)
    f = o.ferro
    ponta = ponta_mais_perto(f, ponto_da_ponta)
    if medida_cm <= 0:
        raise cd.ComandoRecusado("a dobra precisa de medida maior que zero")
    from estructo.desenho import forma_ferro as ff
    ts = ff.trechos(f)
    k = ts[0].indice if ponta == "inicio" else ts[-1].indice
    if k in cd.dobras_do_ferro(f):
        if dupla_cm > 0:
            raise cd.ComandoRecusado("a dobra dupla nasce com a dobra: apague a dobra e faça de novo")
        return cd.editar_forma_ferro(doc, ident, medidas={k: float(medida_cm)})
    if not ff.ponta_livre(f, ponta):
        raise cd.ComandoRecusado("essa ponta tem gancho: não recebe dobra")
    dobras = [(ponta, _angulo_para_dentro(doc, f, ponta), float(medida_cm))]
    if dupla_cm > 0:
        u = ff.direcao_da_ponta(f, ponta)
        dobras.append((ponta, math.degrees(math.atan2(-u[1], -u[0])), float(dupla_cm)))
    return cd.editar_forma_ferro(doc, ident, dobras=dobras)
