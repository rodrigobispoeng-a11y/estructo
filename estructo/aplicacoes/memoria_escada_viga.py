"""U.15m (28/11/2026): memória de cálculo da viga inclinada das escadas espinha de peixe e em balanço (D-575), passo a
passo no estilo das memórias do CYPE 3D, com o passo que não atende apontado. Sem Qt.

Nada é recalculado aqui: os números saem de `escada_viga_calculo.ResultadoVigaEscada`, o mesmo resultado que arma o
detalhe (`escada_viga._dimensionar`). Escrita em tf, tf·m e tf/m (decisão do Eng. Rodrigo); o motor trabalha em kN,
kN·cm e cm.
"""
from __future__ import annotations

from estructo import memoria as me
from estructo.modelo import escadas as es
from estructo.unidades import KN_POR_TF

NORMA = "NBR 6118:2023"
CATEGORIA = "Escadas"


def _br(v: float, casas: int = 2) -> str:
    t = f"{v:.{casas}f}"
    if t.lstrip("-").strip("0.") == "":
        t = t.lstrip("-")
    return t.replace(".", ",")


def _tf(v_kn: float, casas: int = 2) -> str:
    return _br(v_kn / KN_POR_TF, casas)


def _sit(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


def _dados(escada, r) -> me.Secao:
    pares = [("Tipo", es.tipo(escada)),
             ("Viga (bw × h)", f"{_br(float(escada.viga_b) * 100, 0)} × {_br(es.altura_da_viga(escada) * 100, 0)} cm"),
             ("Largura da escada", f"{_br(float(escada.largura) * 100, 0)} cm"),
             ("Esquema", "viga biapoiada entre os eixos dos apoios do corte A-A, torção travada nos dois apoios")]
    return me.Secao("Dados da viga da escada", [me.ChaveValor(pares)])


def _cargas(r) -> me.Secao:
    pd = 1.4 * (r.g + r.q)
    pares = [("Vão em planta ℓ", f"{_br(r.vao)} m"),
             ("g (permanente)", f"{_tf(r.g)} tf/m"), ("q (acidental)", f"{_tf(r.q)} tf/m"),
             ("pd = 1,4·(g + q)", f"{_tf(pd)} tf/m"),
             ("Md = pd·ℓ²/8", f"{_tf(r.md)} tf·m"), ("Vd = pd·ℓ/2", f"{_tf(r.vd)} tf"),
             ("m_td (torção distribuída)", f"{_tf(r.mtd)} tf·m/m"), ("Td = m_td·ℓ/2", f"{_tf(r.td)} tf·m")]
    return me.Secao("Cargas e esforços de cálculo (NBR 8681; 11.7.1)", [me.ChaveValor(pares)])


def _flexao(r) -> me.Secao:
    f = r.flexao
    total = f.as_adotada + f.as_comp
    v = me.Verificacao(
        "Armadura longitudinal de flexão", total, f.as_max, "cm²", f"{NORMA}, 17.3.5.2", _sit(f.ok),
        expressao="As = máx(As,calc; As,mín); As + As′ ≤ As,máx = 0,04·Ac",
        calculo=(f"Md = {_tf(f.md_knm)} tf·m; d = {_br(f.d, 1)} cm; x/d = {_br(f.x_d, 3)}; "
                 f"As,calc = {_br(f.as_calc)} cm²; As,mín = {_br(f.as_min)} cm² → As = {_br(f.as_adotada)} cm²"
                 f"{f'; As′ = {_br(f.as_comp)} cm²' if f.as_comp > 1e-9 else ''} "
                 f"{'≤' if f.ok else '>'} As,máx = {_br(f.as_max)} cm²"))
    return me.Secao("Flexão (17.2.2 e 17.3.5.2)", [v])


def _cortante_torcao(r) -> me.Secao:
    c, t, e = r.cortante, r.torcao, r.estribos
    blocos = [me.Verificacao(
        "Compressão da biela", c.vsd, c.vrd2, "kN", f"{NORMA}, 17.4.2.2", _sit(c.vsd <= c.vrd2 + 1e-9),
        expressao="VSd ≤ VRd2 = 0,27·αv2·fcd·bw·d",
        calculo=f"VSd = {_tf(c.vsd)} tf {'≤' if c.vsd <= c.vrd2 + 1e-9 else '>'} VRd2 = {_tf(c.vrd2)} tf")]
    if t is not None:
        ok = t.interacao <= 1.0 + 1e-9
        blocos.append(me.Verificacao(
            "Interação cortante e torção", t.interacao, 1.0, "", f"{NORMA}, 17.7.2.2", _sit(ok),
            expressao="VSd/VRd2 + TSd/TRd2 ≤ 1",
            calculo=(f"{_tf(t.vsd)}/{_tf(t.vrd2)} + {_tf(t.tsd / 100.0)}/{_tf(t.trd2 / 100.0)} "
                     f"= {_br(t.interacao, 3)} {'≤' if ok else '>'} 1 (tf e tf·m)")))
    ok_s = e.s <= min(e.s_calc, e.s_max) + 1e-9
    a90 = f" + A90/s = {_br(t.a90, 4)}" if t is not None else ""
    blocos.append(me.Verificacao(
        "Estribos (cortante e torção)", e.s, min(e.s_calc, e.s_max), "cm", f"{NORMA}, 17.7.2.3 e 18.3.3.2", _sit(ok_s),
        expressao="por ramo: Asw/(n·s) + A90/s; s ≤ mín(s,calc; s,máx)",
        calculo=(f"Asw/(n·s) = {_br(c.asw / e.ramos, 4)}{a90} = {_br(e.por_ramo, 4)} cm²/cm por ramo → "
                 f"s,calc = {_br(e.s_calc, 1)} cm; s,máx = {_br(e.s_max, 1)} cm; adotado {e.texto()} "
                 f"(s = {_br(e.s, 1)} cm)")))
    titulo = "Força cortante e torção (17.4, 17.5 e 17.7)" if t is not None else "Força cortante (17.4)"
    return me.Secao(titulo, blocos)


def _longitudinal(r) -> me.Secao:
    pares = [("Face inferior: As + ΔAsl", f"{_br(r.as_inferior)} cm²"),
             ("Face superior: ΔAsl", f"{_br(r.as_superior)} cm²"),
             ("Cada face lateral: máx(ΔAsl; pele)", f"{_br(r.as_lateral)} cm²")]
    blocos = [me.ChaveValor(pares)]
    if r.pele is None:
        blocos.append(me.Paragrafo("Armadura de pele dispensada: h ≤ 60 cm (17.3.5.2.3)."))
    return me.Secao("Armadura longitudinal total (17.5.1.6 b e 17.3.5.2.3)", blocos)


HIPOTESE_LIGACAO = ("Ligação do degrau: força de 2,5 kN na ponta do degrau ou a acidental em metade da largura, sem descontar o "
                    "peso que alivia; junta lisa, sem coesão nem compressão (D-2722, HIPÓTESES CONSERVADORAS).")


def ligacao(g: dict) -> me.Secao:
    """K.10k2 (D-2722): a ligação do degrau com a viga, do `geo["ligacao"]` do arranjo."""
    r, ef = g["calculo"], g["as_ef_ramo"]
    ok, ok_a = r.as_ramo <= ef + 1e-9, g["ancorado"] >= g["lb_nec"] - 1e-9
    if not g["n_u"]:
        return me.Secao("Ligação do degrau com a viga (D-2722)", [me.Verificacao(
            "Armadura de ligação por ramo", r.as_ramo, 0.0, "cm²", f"NBR 6120; {NORMA}, 17.4.1.1.1 e 18.3.7", me.NAO_ATENDE,
            observacao="os U não cabem no concreto entre as negativas do degrau e os estribos da viga; o detalhe sai sem eles")])
    return me.Secao("Ligação do degrau com a viga (D-2722)", [
        me.Verificacao(
            "Armadura de ligação por ramo", r.as_ramo, ef, "cm²", f"NBR 6120; {NORMA}, 17.4.1.1.1 e 18.3.7", _sit(ok),
            expressao="As,ramo = máx(Md/(z·fyd) + Vd/(2·μ·fyd); As,mín/2)",
            calculo=(f"Md = {_tf(r.md, 3)} tf·m; z = {_br(r.z * 100, 1)} cm; Vd = {_tf(r.vd, 3)} tf; μ = 0,6 → "
                     f"{_br(r.as_calc_ramo)} cm²; As,mín/2 = {_br(r.as_min / 2)} cm² → {_br(r.as_ramo)} cm² "
                     f"{'≤' if ok else '>'} {g['n_u']} U ø{_br(g['bitola'], 1)} = {_br(ef)} cm² por ramo")),
        me.Verificacao(
            "Ancoragem da ligação na viga", g["lb_nec"] * 100, g["ancorado"] * 100, "cm", f"{NORMA}, 9.4.2.5", _sit(ok_a),
            expressao="ℓb,nec = máx(ℓb·As,calc/As,ef; 0,3·ℓb; 10ø; 10 cm)",
            calculo=(f"ℓb,nec = {_br(g['lb_nec'] * 100, 1)} cm {'≤' if ok_a else '>'} "
                     f"{_br(g['ancorado'] * 100, 1)} cm dentro da viga"))])


def memoria_da_escada_viga(elemento_id: str, nome: str, pavimento_id: str, escada, r) -> me.Memoria:
    """A memória da viga da escada pelo `ResultadoVigaEscada` `r`; as hipóteses da D-575 vão nas hipóteses."""
    m = me.Memoria(elemento_id, nome, CATEGORIA, pavimento_id)
    m.secoes += [_dados(escada, r), _cargas(r), _flexao(r), _cortante_torcao(r), _longitudinal(r)]
    m.hipoteses.append("Viga biapoiada entre os eixos dos apoios, Vd sem a redução por cos α e a carga do lance no vão "
                       "todo (D-575, HIPÓTESES CONSERVADORAS).")
    m.hipoteses += [me.limpar(str(a)) for a in r.avisos]
    return m
