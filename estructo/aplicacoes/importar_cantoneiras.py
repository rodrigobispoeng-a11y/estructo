"""AS.9u4: as cantoneiras do contorno dos vãos da cobertura no 3D da estrutura («Importar ligações»). Sem Qt.

Cada ponta que o cálculo verificou (`aco.ligacoes_do_requadro`) vira uma macro «Cantoneira nas almas» com a chapa e os parafusos dele; a que já existe entre as
mesmas peças se refaz com eles. A que não atende, ou que a macro não repete igual, fica de fora com o motivo.
"""
from __future__ import annotations

from estructo.aplicacoes.importar_ligacoes import Importacao, NaoVaiAo3D, _diametro
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

NAO_ATENDE = "a cantoneira não atende: veja «Ligações do contorno dos vãos» no relatório dos perfis de aço"


def tem_o_que_verificar(edificio) -> bool:
    return any(b.funcao == bm.BARROTE for b in edificio.barras_metalicas)


def parametros(c, parafuso) -> dict:
    """Os da macro para a cantoneira calculada (`ligacao_requadro.Cantoneira`); `parafuso`: (ø em m, classe, m do furo à ponta da peça)."""
    from estructo.aco.ligacao_requadro import FOLGA
    d, classe, borda = parafuso
    if classe not in lgm.CLASSES:
        raise NaoVaiAo3D(f"o parafuso {classe} não está entre os do 3D")
    medidas = {"espessura": c.espessura, "altura": c.altura, "aba_peca": c.aba_da_peca, "aba_apoio": c.aba_do_apoio, "folga": FOLGA, "entre": c.entre, "gramil": c.gramil,
               "borda_peca": borda}
    return {**lgm.padroes(lgm.CANTONEIRA), **{k: round(1000 * x, 3) for k, x in medidas.items()}, "aco": c.aco.nome, "diametro": _diametro(1000 * d), "classe": classe}


def _fica_fora(r: Importacao, x, motivo: str, ja: dict) -> None:
    if (x.nome, motivo) not in r.fora:
        r.fora.append((x.nome, motivo))
    r.antigas += [m.nome for q, a, _c in x.lugares if (m := ja.get((q, a))) is not None and m.tipo == lgm.CANTONEIRA]


def importar(edificio, resultado) -> Importacao:
    """`resultado`: o `ResultadoMetalicas` do modelo de agora."""
    from estructo.modelo import comandos as cm
    r, novas, nomes = Importacao(), [], []
    todas = ps.pecas(edificio)
    ja = {tuple(m.pecas[:2]): m for m in edificio.ligacoes_metalicas if m.tipo in lgm.DE_PONTA}
    for x in resultado.ligacoes:
        if not x.lugares or not x.ok:
            _fica_fora(r, x, x.motivo or NAO_ATENDE, ja)
            continue
        try:
            contas = [parametros(c, x.parafuso) for _p, _a, c in x.lugares]
        except NaoVaiAo3D as erro:
            _fica_fora(r, x, str(erro), ja)
            continue
        for (peca, apoio, _c), v in zip(x.lugares, contas, strict=True):
            m = ja.get((peca, apoio))
            if m is not None and m.tipo == lgm.CANTONEIRA and {**lgm.padroes(m.tipo), **m.parametros} == v and not m.problema:
                r.em_dia.append(m.nome)
                continue
            if m is None or m.tipo != lgm.CANTONEIRA:
                nomes.append(lgm.proximo_nome(edificio, lgm.CANTONEIRA, nomes))
            y = lgm.LigacaoMetalica(m.nome if m is not None and m.tipo == lgm.CANTONEIRA else nomes[-1], lgm.CANTONEIRA, [peca, apoio], v)
            if m is not None:
                y.id, y.revisao, y.criadas = m.id, m.revisao, dict(m.criadas)
            novas.append(y)
    if not novas:
        return r
    puladas: list[lgm.Pulada] = []
    try:
        dif = lgm.lancar(edificio, novas, puladas=puladas)
    except cm.ComandoRecusado:                       # nenhuma coube
        dif = cm.Diferenca("", edificio.id)
    motivos = {q.id: str(q) for q in puladas}
    r.fora += [(" em ".join(todas[i][1].nome for i in x.pecas), motivos[x.id]) for x in novas if x.id in motivos]
    r.ligacoes = [x.nome for x in novas if x.id not in motivos]
    r.lugares = len(r.ligacoes)
    if not dif.vazia:
        r.diferenca = cm.Diferenca(f"Importar {r.lugares} cantoneira{'s' if r.lugares > 1 else ''} dos vãos", edificio.id, dif.criados, dif.alterados, dif.apagados)
    return r
