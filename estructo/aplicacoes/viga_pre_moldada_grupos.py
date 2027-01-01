"""PRE.15a (D-4540): vigas pré-moldadas de mesma fôrma com uma armadura só, pela envoltória dos esforços de todas. Sem Qt.

As barras, os estribos e as pontas passam a ser os do grupo em todas as peças dele; a flecha continua sendo a de cada uma, com essa armadura.
"""
from __future__ import annotations

from dataclasses import fields, replace

from estructo.aplicacoes import igualar_pecas as ip
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_unica as pv
from estructo.vigas import ponta_pre_moldada as pt

CRITERIO = "pre_moldados_igualar_vigas"
ESFORCOS = ("elu", "freq", "montagem")          # diagramas: o grupo fica com os de todas as peças
DA_PECA = (*ESFORCOS, "vao", "torcao", "flecha")        # o que pode mudar de uma peça para outra do grupo


def igualar(edificio, armadas: list, criterios=()) -> list:
    """As mesmas peças, na mesma ordem, com a armadura do grupo nas que entram em algum."""
    def juntas(xs):
        armada = pv.armar(envoltoria([x.armada.dados for x in xs]))
        va.conferir_dobra(xs[0].peca, armada)
        # o estribo mais grosso que o da peça mudaria a altura útil da armadura da capa, já calculada para a viga inteira
        if any(x.capa is not None and armada.recuo_mm > x.armada.recuo_mm + 1e-9 for x in xs):
            raise pv.PecaNaoCoberta("o estribo do grupo desloca a armadura da capa")
        novas = [_com_a_do_grupo(edificio, x, armada, criterios) for x in xs]
        if any(n.armada.icamento.sem_dispositivo and not x.armada.icamento.sem_dispositivo for x, n in zip(xs, novas)):
            raise pv.PecaNaoCoberta("a armadura do grupo não deixa lugar para a alça")
        return novas
    return ip.igualar(armadas, pc._criterio(CRITERIO, edificio, criterios), familia=_familia, assinatura=va.assinatura,
                      massa=lambda x: massa(x.armada), armar=juntas)


def envoltoria(lista: list[pv.DadosViga]) -> pv.DadosViga:
    """Os diagramas de todas, o maior vão e a maior torção; o resto é comum a elas."""
    juntos = {c: [d for x in lista for d in getattr(x, c)] for c in ESFORCOS}
    return replace(lista[0], **juntos, vao=max(x.vao for x in lista), torcao=max(x.torcao for x in lista), flecha=None)


def _com_a_do_grupo(edificio, x, armada: pv.VigaArmada, criterios):
    flecha = pf.calcular(x.armada.dados, armada.baixo, armada.cima)
    da_peca = replace(armada, dados=replace(armada.dados, flecha=x.armada.dados.flecha), flecha=flecha, avisos=[*armada.avisos, *pf.avisos(flecha)])
    return va.com_as_alcas(edificio, x.peca, da_peca, criterios, x.capa)


def _familia(x) -> tuple:
    """Peças de mesma chave têm a mesma fôrma, os mesmos materiais e a mesma ligação com a capa: só os esforços mudam."""
    d = x.armada.dados
    return (x.peca.forma, *(ip.chave(getattr(d, f.name)) for f in fields(d) if f.name not in DA_PECA), *(bool(getattr(d, c)) for c in ESFORCOS))


def massa(a: pv.VigaArmada) -> float:
    """kg de aço da peça, sem as dobras das barras, as emendas, a pele e as alças, que não mudam a comparação."""
    d = a.dados

    def estribo(largura, altura, phi):
        return 2.0 * (largura + altura - 4.0 * d.cobrimento) * pt.area(phi)
    total = (a.baixo.area + a.cima.area) * d.comprimento
    total += sum(f.quantidade * estribo(f.largura, d.altura, a.estribo_mm) for f in a.faixas)
    for m in a.mesas:
        u0, u1 = d.secao.cima if m.onde == "cima" else d.secao.baixo
        total += m.quantidade * estribo(u1 - u0, d.secao.h_cima if m.onde == "cima" else d.secao.h_baixo, m.phi)
    for p in a.pontas:
        total += sum(x.camadas * pt.area(x.phi) * x.comprimento_cm / 100.0 for x in (p.tirante, p.costura, p.adicionais) if x is not None)
        no_dente = p.dados.dente[1] if p.dados.dente else d.altura
        for x, largura, altura in zip((p.estribos, p.suspensao), p.larguras_dos_estribos, (no_dente, d.altura)):
            total += x.quantidade * estribo(largura, altura, x.phi) if x is not None else 0.0
    return ip.KG * total
